# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""Enter and leave local mode with one command (brief 371, ADR-0213), and switch which kit jobs
run (brief #2412, ADR-0653 decision 4).

Usage: python3 scripts/agk/local_mode.py enter|leave [--write] [--since YYYY-MM-DD]
                                         [--repo OWNER/REPO] [--api-dir DIR]
       python3 scripts/agk/local_mode.py actions full|events|off [--write]
                                         [--repo OWNER/REPO] [--api-dir DIR]

Standard library only. `enter` lists every active workflow of the repository, the kit's and the
project's, with the one `gh api --method PUT .../actions/workflows/<id>/disable` call for each.
When every workflow is already `disabled_manually` (brief #982), `enter` takes the day of the
earliest of them as the start, opens the record issue in the form `leave` reads with `--write` when
none is open (the dry run prints the call), and prints the exact `leave --since` command. With
active workflows (brief #2216), `enter --write` disables them and then opens the record issue
`Local mode since <today>` the same way; a disable refused leaves it unopened.
`leave` takes the start of local mode from `--since` (midnight UTC) or from the day of the one open
record issue (`Local mode since YYYY-MM-DD`), lists every workflow disabled by hand since then with
its `enable` call (one disabled before it is left as it is), the pull requests merged into the
default branch since then, and the state of the catch-up run: the latest run of each check of
`required_checks` on the head of the default branch that started after local mode began. It is a
dry run by default and changes nothing; `--write` makes the calls, one line per workflow, and
reports a refused call while it still makes the rest. `gh` holds the credential and this script
holds none: a person runs `--write` with a token that may change workflows, and `--write` is refused
inside an agent session (session rule 30).

`actions <value>` reads the setting `actions` of agk.toml at `origin/<default branch>` and refuses
as `config.actions_mode` does; it prints the enable or disable of each installed kit workflow
(`config.KIT_WORKFLOWS`, matched by path) out of step with the value, `in step: <file>` for the
rest, and the call of the repository variable AGK_ACTIONS: for `events` or `off` a PATCH when it
exists, else the POST that creates it; for `full` the DELETE (Q-1555c-1: unset reads `full`). A
workflow that is not the kit's is never touched. `--write` makes the calls and is also refused
while the value differs from the setting on the default branch: the pull request first, then the
switch. `enter` also sets the variable to `off`; `leave` enables, of the kit's workflows, only
those the setting keeps, and sets the variable back to the setting (deletes it for `full`). An
organisation variable of the same name is never touched.

Recorded responses (`--api-dir`) stand in for `gh`: `<name>.json` answers a read, `<name>.status`
holds the HTTP status of a refused one; each write is appended to `calls.log` and is refused when
`put-<id>-<verb>.status` (or `post-variable`, `patch-variable`, `delete-variable`) exists.

Exit: 0 done; 3 a call was refused or the catch-up is red; 4 the start, the merges or the catch-up
is unknown (a read did not answer); 1 refused (the workflows cannot be read, a setting is invalid,
or `--write` inside an agent session); 2 usage.
"""

from __future__ import annotations

import json
import os
import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from common import CheckError, load_config, repo_root, required_checks, run, utf8_output

import config

NAME = "local-mode"
USAGE = (
    "usage: local_mode.py enter|leave [--write] [--since YYYY-MM-DD] [--repo OWNER/REPO] "
    "[--api-dir DIR]\n"
    "       local_mode.py actions full|events|off [--write] [--repo OWNER/REPO] [--api-dir DIR]"
)
PAGE = 100
GUIDE = "docs/guides/local-mode.md"
VERBS = {
    "enter": ("active", "disable", "disabled"),
    "leave": ("disabled_manually", "enable", "enabled"),
}
SWITCH = "actions"
VARIABLE = config.ACTIONS_VARIABLE
# The variables API (verify: the forms, a 404 on an unset name, brief #2412): POST creates,
# PATCH updates, DELETE removes.
VARIABLES = "/repos/{repo}/actions/variables"
OK_CONCLUSIONS = {"success", "neutral", "skipped"}
# Set in the shell of an agent session (verify); `--write` is refused while it is set, so a session
# never disables or enables a workflow (session rule 30).
SESSION_SETTING = "CLAUDECODE"


def reason_of(status: int) -> str:
    """The reason class of a read that did not answer: refused, missing or unreadable."""
    if status in (401, 403):
        return "refused"
    if status in (404, 410):
        return "missing"
    return "unreadable"


def origin_repo() -> str:
    from metrics import origin_repo as read_origin

    return read_origin()


# --- the sources ------------------------------------------------------------------------------


class ApiDir:
    """Recorded responses; writes are logged, never made."""

    def __init__(self, path: Path, repo: str) -> None:
        self.path = path
        self.repo = repo

    def get(self, name: str, endpoint: str, until: Any = None) -> tuple[int, Any]:
        status = self.path / f"{name}.status"
        if status.is_file():
            text = status.read_text(encoding="utf-8").strip()
            return (int(text) if text.isdigit() else 0), None
        file = self.path / f"{name}.json"
        if not file.is_file():
            return 404, None
        try:
            return 200, json.loads(file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise CheckError(f"{name}.json in --api-dir is not JSON (path class api-dir)") from None

    def put(self, name: str, endpoint: str) -> int:
        with (self.path / "calls.log").open("a", encoding="utf-8") as log:
            log.write(f"PUT {endpoint.replace('{repo}', self.repo)}\n")
        status = self.path / f"{name}.status"
        if status.is_file():
            text = status.read_text(encoding="utf-8").strip()
            return int(text) if text.isdigit() else 0
        return 204

    def post(self, name: str, endpoint: str, title: str, body: str) -> int:
        with (self.path / "calls.log").open("a", encoding="utf-8") as log:
            log.write(f"POST {endpoint.replace('{repo}', self.repo)} title={title}\n")
        status = self.path / f"{name}.status"
        if status.is_file():
            text = status.read_text(encoding="utf-8").strip()
            return int(text) if text.isdigit() else 0
        return 201

    def send(self, name: str, method: str, endpoint: str, *fields: str) -> int:
        line = " ".join((method, endpoint.replace("{repo}", self.repo), *fields))
        with (self.path / "calls.log").open("a", encoding="utf-8") as log:
            log.write(line + "\n")
        status = self.path / f"{name}.status"
        if status.is_file():
            text = status.read_text(encoding="utf-8").strip()
            return int(text) if text.isdigit() else 0
        return 204


class Gh:
    """Live calls through `gh api`: reads with GET, paged by hand; writes with PUT."""

    def __init__(self, repo: str) -> None:
        self.repo = repo

    def call(self, method: str, endpoint: str, *fields: str) -> tuple[int, str]:
        try:
            proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
                ["gh", "api", "--method", method, endpoint, *fields],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
        except OSError:
            return 0, ""
        if proc.returncode != 0:
            match = re.search(r"\(HTTP (\d{3})\)", proc.stderr or "")
            return (int(match.group(1)) if match else 0), ""
        return 200, proc.stdout

    def one(self, endpoint: str) -> tuple[int, Any]:
        status, text = self.call("GET", endpoint)
        if status != 200:
            return status, None
        try:
            return 200, json.loads(text)
        except ValueError:
            return 0, None

    def get(self, name: str, endpoint: str, until: Any = None) -> tuple[int, Any]:
        endpoint = endpoint.replace("{repo}", self.repo)
        if name == "workflows":
            return self.keyed(endpoint, "workflows")
        if name == "check-runs":
            return self.keyed(endpoint, "check_runs")
        if name in ("pulls", "issues"):
            return self.listed(endpoint, until)
        return self.one(endpoint)

    def keyed(self, endpoint: str, key: str) -> tuple[int, Any]:
        out: dict = {"total_count": 0, key: []}
        sep = "&" if "?" in endpoint else "?"
        page = 1
        while True:
            status, chunk = self.one(f"{endpoint}{sep}per_page={PAGE}&page={page}")
            if status != 200 or not isinstance(chunk, dict):
                return status, None
            out["total_count"] = chunk.get("total_count", 0)
            items = chunk.get(key) or []
            out[key] += items
            if len(items) < PAGE or len(out[key]) >= out["total_count"]:
                return 200, out
            page += 1

    def listed(self, endpoint: str, until: Any) -> tuple[int, Any]:
        out: list = []
        page = 1
        while True:
            status, chunk = self.one(f"{endpoint}&per_page={PAGE}&page={page}")
            if status != 200 or not isinstance(chunk, list):
                return status, None
            out += chunk
            if len(chunk) < PAGE or (until and until(chunk)):
                return 200, out
            page += 1

    def put(self, name: str, endpoint: str) -> int:
        status, _ = self.call("PUT", endpoint.replace("{repo}", self.repo))
        return 204 if status == 200 else status

    def post(self, name: str, endpoint: str, title: str, body: str) -> int:
        fields = ("-f", f"title={title}", "-f", f"body={body}")
        status, _ = self.call("POST", endpoint.replace("{repo}", self.repo), *fields)
        return 201 if status == 200 else status

    def send(self, name: str, method: str, endpoint: str, *fields: str) -> int:
        pairs = [part for field in fields for part in ("-f", field)]
        status, _ = self.call(method, endpoint.replace("{repo}", self.repo), *pairs)
        return 204 if status == 200 else status


# --- reading ----------------------------------------------------------------------------------


def stamp(text: Any) -> datetime | None:
    if not isinstance(text, str) or not text:
        return None
    try:
        value = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def iso(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def file_of(wf: dict) -> str:
    return str(wf.get("path") or wf.get("name") or "unknown").rsplit("/", 1)[-1]


def workflows(src: Any) -> list[dict]:
    status, data = src.get("workflows", "/repos/{repo}/actions/workflows")
    if status != 200 or not isinstance(data, dict):
        raise CheckError(
            f"the workflows cannot be read ({reason_of(status)}; path class: repository)"
        )
    items = [w for w in data.get("workflows") or [] if isinstance(w, dict)]
    return sorted(items, key=lambda w: w.get("id") or 0)


def merges(src: Any, branch: str, since: datetime) -> tuple[list[dict] | None, str | None]:
    """The pull requests merged into `branch` at or after `since`, oldest first, or a reason."""

    def older(chunk: list) -> bool:
        last = stamp(chunk[-1].get("updated_at")) if chunk else None
        return last is not None and last < since

    status, pulls = src.get(
        "pulls",
        f"/repos/{{repo}}/pulls?state=closed&base={branch}&sort=updated&direction=desc",
        older,
    )
    if status != 200 or not isinstance(pulls, list):
        return None, reason_of(status)
    found = []
    for item in pulls:
        merged = stamp(item.get("merged_at"))
        base = (item.get("base") or {}).get("ref")
        if merged is None or merged < since or (base is not None and base != branch):
            continue
        found.append(item)
    found.sort(key=lambda p: (stamp(p.get("merged_at")), p.get("number") or 0))
    return found, None


RECORD_TITLE = "Local mode since"


def record_start(src: Any) -> tuple[datetime | None, str]:
    """The start of local mode from the one open record issue: midnight UTC of the day its title
    names (`Local mode since YYYY-MM-DD`), else of the day it was opened; the oldest such issue
    when several are open. Midnight, because the guide disables the workflows before it opens the
    issue. None and the reason when there is none or the issues cannot be read."""
    status, issues = src.get("issues", "/repos/{repo}/issues?state=open&sort=created&direction=asc")
    if status != 200 or not isinstance(issues, list):
        return None, f"the open issues cannot be read: {reason_of(status)}"
    found = []
    for item in issues:
        title = str(item.get("title") or "") if isinstance(item, dict) else ""
        if "pull_request" in item or not title.startswith(RECORD_TITLE):
            continue
        named = re.match(rf"{RECORD_TITLE} (\d{{4}}-\d{{2}}-\d{{2}})\b", title)
        day: datetime | None = None
        if named:
            try:
                day = datetime.strptime(named.group(1), "%Y-%m-%d").replace(tzinfo=UTC)
            except ValueError:
                day = None
        if day is None and (opened := stamp(item.get("created_at"))) is not None:
            day = opened.replace(hour=0, minute=0, second=0, microsecond=0)
        if day is not None:
            found.append((day, item.get("number") or 0))
    if not found:
        return None, "no open local-mode record issue"
    day, number = min(found)
    return day, f"the record issue #{number}"


@dataclass
class CatchUp:
    lines: list[str]
    red: bool
    unknown: bool = False


def catch_up(src: Any, branch: str, since: datetime, required: list[str]) -> CatchUp:
    """The latest run of each required check on the head of `branch` since local mode began; a
    listed name also covers its matrix runs `name (<anything>)`, each judged (brief #2597)."""
    from route import latest_runs, listed_as

    names = set(required)
    status, head = src.get("commit", f"/repos/{{repo}}/commits/{branch}")
    sha = head.get("sha") if status == 200 and isinstance(head, dict) else None
    if not isinstance(sha, str) or not sha:
        return CatchUp(
            [f"catch-up: unknown (the default branch cannot be read: {reason_of(status)})"],
            False,
            True,
        )
    status, data = src.get("check-runs", f"/repos/{{repo}}/commits/{sha}/check-runs")
    if status != 200 or not isinstance(data, dict):
        return CatchUp(
            [f"catch-up: unknown (the check runs cannot be read: {reason_of(status)})"],
            False,
            True,
        )
    runs = [
        r
        for r in data.get("check_runs") or []
        if isinstance(r, dict)
        and listed_as(r.get("name"), names)
        and r.get("head_sha", sha) == sha
        and (s := stamp(r.get("started_at"))) is not None
        and s >= since
    ]
    latest: dict[str, list[dict]] = {}
    for r in latest_runs(runs):
        latest.setdefault(str(listed_as(r.get("name"), names)), []).append(r)
    if not latest:
        return CatchUp(["catch-up: not run yet"], False)
    lines, failed, done = [], [], True
    for name in required:
        items = latest.get(name)
        if not items:
            lines.append(f"catch-up {name}: not run yet")
            done = False
        elif any(x.get("status") != "completed" for x in items):
            lines.append(f"catch-up {name}: running on {sha[:7]}")
            done = False
        else:
            ends = [str(x.get("conclusion") or "unknown") for x in items]
            conclusion = next((c for c in ends if c not in OK_CONCLUSIONS), ends[0])
            lines.append(f"catch-up {name}: {conclusion} on {sha[:7]}")
            if conclusion not in OK_CONCLUSIONS:
                failed.append(name)
    if failed:
        lines.append(
            f"catch-up: red on {sha[:7]} ({', '.join(failed)}): file a priority-0 brief that names "
            "the failing run and the merges above"
        )
    elif done:
        lines.append("catch-up: green")
    return CatchUp(lines, bool(failed))


# --- the command ------------------------------------------------------------------------------


def call_line(repo: str, wid: Any, verb: str) -> str:
    return f"gh api --method PUT repos/{repo}/actions/workflows/{wid}/{verb}"


def act(
    src: Any, repo: str, chosen: list[dict], verb: str, done: str, write: bool
) -> tuple[list[str], int]:
    lines, refused = [], 0
    for wf in chosen:
        wid, name = wf.get("id"), file_of(wf)
        line = call_line(repo, wid, verb)
        if not write:
            lines.append(f"  {name} (id {wid}): {line}")
            continue
        status = src.put(f"put-{wid}-{verb}", f"/repos/{{repo}}/actions/workflows/{wid}/{verb}")
        if status in (200, 204):
            lines.append(f"{done} {name} (id {wid})")
        else:
            refused += 1
            shown = f"HTTP {status}" if status else "no answer"
            lines.append(
                f"refused {name} (id {wid}): {shown}; a person whose token may change "
                f"workflows runs: {line}"
            )
    return lines, refused


RECORD_BODY = (
    "Actions is blocked; the workflows are off for local mode. One comment per merge: "
    "Local merge: #<n> <head sha> <evidence>."
)


def variable_step(src: Any, repo: str, value: str, write: bool) -> tuple[list[str], int, bool]:
    """The call that brings AGK_ACTIONS to VALUE (unset for `full`, Q-1555c-1), printed or made.
    (lines, refused calls, unknown): a read that does not answer changes nothing."""
    status, data = src.get("variable", f"{VARIABLES}/{VARIABLE}")
    if status == 200 and isinstance(data, dict):
        current: str | None = str(data.get("value"))
    elif status == 404:
        current = None
    else:
        return (
            [
                f"variable {VARIABLE}: unknown (it cannot be read: {reason_of(status)}); "
                "nothing is changed"
            ],
            0,
            True,
        )
    named = f"{VARIABLES}/{VARIABLE}"
    fields: tuple[str, ...]
    if value == "full" and current is None:
        return [f"in step: variable {VARIABLE} (unset reads full)"], 0, False
    if value == "full":
        name, method, endpoint, fields = "delete-variable", "DELETE", named, ()
    elif current == value:
        return [f"in step: variable {VARIABLE}"], 0, False
    elif current is None:
        fields = (f"name={VARIABLE}", f"value={value}")
        name, method, endpoint = "post-variable", "POST", VARIABLES
    else:
        name, method, endpoint, fields = "patch-variable", "PATCH", named, (f"value={value}",)
    shown = endpoint.replace("{repo}", repo).lstrip("/")
    line = " ".join(
        ["gh api --method", method, shown, *[part for field in fields for part in ("-f", field)]]
    )
    if not write:
        return [f"  variable {VARIABLE}: {line}"], 0, False
    status = src.send(name, method, endpoint, *fields)
    if status in (200, 201, 204) or (method == "DELETE" and status == 404):
        return [f"{'deleted' if method == 'DELETE' else 'set'} variable {VARIABLE}"], 0, False
    answer = f"HTTP {status}" if status else "no answer"
    return (
        [
            f"refused variable {VARIABLE}: {answer}; a person whose token may change variables "
            f"runs: {line}"
        ],
        1,
        False,
    )


def switch_of(value: str, write: bool, repo: str, src: Any) -> int:
    """`actions <value>` (brief #2412 answers 2 to 4): the kit's workflows and the variable for
    VALUE. Refused, before any read, as `config.actions_mode` refuses the setting or the value,
    and with `--write` while the value differs from the setting on the default branch."""
    root = repo_root()
    branch = str(load_config(root).get("default_branch") or "main")
    ref = f"origin/{branch}"
    setting = config.actions_mode(root, ref)
    config.actions_mode(root, ref, value)
    differs = value != setting
    if write and differs:
        raise CheckError(
            "the value differs from the setting on the default branch: set actions in agk.toml "
            "by a pull request first (setting: actions)"
        )
    keep = config.actions_kept(value)
    kit = [w for w in workflows(src) if file_of(w) in config.KIT_WORKFLOWS]
    on = [w for w in kit if file_of(w) in keep and w.get("state") != "active"]
    off = [w for w in kit if file_of(w) not in keep and w.get("state") == "active"]
    out = [
        f"agk local mode: {SWITCH} {value} {repo}"
        + ("" if write else " (dry run: nothing is changed; --write makes the calls)")
    ]
    if differs:
        out.append(
            "the setting on the default branch differs: --write is refused until a pull request "
            "sets it (setting: actions)"
        )
    out += [f"in step: {file_of(w)}" for w in kit if w not in on and w not in off]
    lines, refused = act(src, repo, on, "enable", "enabled", write)
    more, also = act(src, repo, off, "disable", "disabled", write)
    var_lines, var_refused, unknown = variable_step(src, repo, value, write)
    out += lines + more + var_lines
    if value == "full" and on:
        out.append(
            "next: push a new head to each open pull request whose head never ran, so its "
            "checks run"
        )
    if not write and (on or off or any(v.startswith("  ") for v in var_lines)):
        out.append(
            f"a person whose token may change workflows and variables runs these; see {GUIDE}"
        )
    sys.stdout.write("\n".join(out) + "\n")
    if refused or also or var_refused:
        return 3
    return 4 if unknown else 0


def adopt_off(src: Any, repo: str, every: list[dict], write: bool) -> tuple[list[str], int]:
    """Brief #982: every workflow already off by hand. The start is midnight UTC of the earliest
    of them; with `--write` the record issue is opened unless one is open. (lines, exit)."""
    days = [d for d in (stamp(w.get("updated_at")) for w in every) if d is not None]
    if not days:
        return ["already off: the day the workflows were turned off cannot be read"], 4
    day = min(days).astimezone(UTC).strftime("%Y-%m-%d")
    lines = [f"already off: {len(every)} workflows disabled by hand, the earliest on {day}"]
    more, code = open_record(src, repo, day, write)
    lines += more
    lines.append(f"leave: python3 scripts/agk/local_mode.py leave --since {day}")
    return lines, code


def open_record(src: Any, repo: str, day: str, write: bool) -> tuple[list[str], int]:
    """The record issue `Local mode since DAY`, opened with `--write` unless one is open; the dry
    run prints the call. The one form both `adopt_off` and the switch use (brief #2216). (lines,
    exit: 0, 3 a refused post, 4 the open issues cannot be read)."""
    title = f"{RECORD_TITLE} {day}"
    lines: list[str] = []
    code = 0
    start, found = record_start(src)
    if start is not None:
        lines.append(f"record: {found} is open; no second one is opened")
    elif not found.startswith("no open"):
        lines.append(f"record: unknown ({found}); nothing is opened")
        code = 4
    elif not write:
        lines.append(
            f'record: gh api --method POST repos/{repo}/issues -f title="{title}" '
            f'-f body="{RECORD_BODY}"'
        )
    else:
        status = src.post("post-issues", "/repos/{repo}/issues", title, RECORD_BODY)
        if status in (200, 201):
            lines.append(f"recorded: {title}")
        else:
            lines.append(f"refused record: {f'HTTP {status}' if status else 'no answer'}")
            code = 3
    return lines, code


def main_of(command: str, write: bool, since_arg: datetime | None, repo: str, src: Any) -> int:
    root = repo_root()
    branch = str(load_config(root).get("default_branch") or "main")
    required = required_checks(root) if command == "leave" else []
    # leave restores the setting of the default branch (brief #2412 answer 5); enter sets off
    value = config.actions_mode(root, f"origin/{branch}") if command == "leave" else "off"
    state, verb, done = VERBS[command]
    every = workflows(src)
    chosen = [w for w in every if w.get("state") == state]
    out = [
        f"agk local mode: {command} {repo}"
        + ("" if write else " (dry run: nothing is changed; --write makes the calls)")
    ]
    left: list[str] = []
    pulls_lines: list[str] = []
    since: datetime | None = since_arg
    unknown = False
    if command == "leave":
        since_from = "--since"
        if since is None:
            since, since_from = record_start(src)
        for wf in every:
            other = str(wf.get("state") or "")
            if other.startswith("disabled") and other != state:
                left.append(f"left as is: {file_of(wf)} (id {wf.get('id')}, {other})")
        if since is None:
            unknown = True
            for wf in chosen:
                left.append(
                    f"left as is: {file_of(wf)} (id {wf.get('id')}, the start of local mode "
                    "is unknown)"
                )
            chosen = []
            pulls_lines.append(
                f"local mode since: unknown ({since_from}; give --since YYYY-MM-DD, the day "
                "local mode began)"
            )
            pulls_lines.append("merged on local evidence: unknown (the start is unknown)")
        else:
            kept = []
            keep = config.actions_kept(value)
            for wf in chosen:
                changed = stamp(wf.get("updated_at"))
                if file_of(wf) in config.KIT_WORKFLOWS and file_of(wf) not in keep:
                    left.append(
                        f"left as is: {file_of(wf)} (id {wf.get('id')}, the setting actions "
                        "keeps it off)"
                    )
                elif changed is not None and changed >= since:
                    kept.append(wf)
                else:
                    left.append(
                        f"left as is: {file_of(wf)} (id {wf.get('id')}, disabled before local mode)"
                    )
            chosen = kept
            pulls_lines.append(f"local mode since: {iso(since)} ({since_from})")
            found, reason = merges(src, branch, since)
            if found is None:
                unknown = True
                pulls_lines.append(
                    "merged on local evidence: unknown "
                    f"(the pull requests cannot be read: {reason})"
                )
            else:
                pulls_lines.append(f"merged on local evidence: {len(found)}")
                for item in found:
                    sha = str(item.get("merge_commit_sha") or "")[:7] or "-------"
                    pulls_lines.append(
                        f"  #{item.get('number')} {iso(stamp(item.get('merged_at')))} {sha} "
                        f"{item.get('title') or ''}".rstrip()
                    )
    label = "active workflows" if command == "enter" else "workflows disabled for local mode"
    out.append(f"{label}: {len(chosen)}")
    lines, refused = act(src, repo, chosen, verb, done, write)
    if command == "leave" and since is None:
        lines.append(f"variable {VARIABLE}: left as is (the start is unknown)")
    else:
        var_lines, var_refused, var_unknown = variable_step(src, repo, value, write)
        lines += var_lines
        refused += var_refused
        unknown = unknown or var_unknown
    red = False
    adopted = 0
    if command == "enter":
        out += lines
        if not write and chosen:
            out.append(f"a person whose token may change workflows runs these; see {GUIDE}")
        if every and all(w.get("state") == "disabled_manually" for w in every):
            more, adopted = adopt_off(src, repo, every, write)
            out += more
        elif chosen and refused:  # a workflow still on: not local mode yet, so no record
            out.append("record: not opened (a workflow is still active)")
        elif chosen:  # brief #2216: the switch opens its own record, as the guide says
            more, adopted = open_record(src, repo, datetime.now(UTC).strftime("%Y-%m-%d"), write)
            out += more
        elif write:
            out.append(f"next: open the record issue, as {GUIDE} says")
    else:
        out += lines + left + pulls_lines  # the merges were read before any workflow was enabled
        if since is None:
            out.append("catch-up: unknown (the start is unknown)")
        else:
            result = catch_up(src, branch, since, required)
            out += result.lines
            red = result.red
            unknown = unknown or result.unknown
    sys.stdout.write("\n".join(out) + "\n")
    if refused or red or adopted == 3:
        return 3
    return 4 if unknown or adopted == 4 else 0


def parse_args(args: list[str]) -> dict | None:
    if not args or args[0] not in (*VERBS, SWITCH):
        return None
    options: dict = {"command": args[0], "write": False, "since": None, "repo": None, "api": None}
    i = 1
    if args[0] == SWITCH:
        if len(args) < 2 or args[1] not in config.ACTIONS_VALUES:
            return None
        options["value"] = args[1]
        i = 2
    while i < len(args):
        arg = args[i]
        if arg == "--write":
            options["write"] = True
            i += 1
        elif arg in ("--since", "--repo", "--api-dir") and i + 1 < len(args):
            value = args[i + 1]
            if arg == "--since":
                if options["command"] != "leave" or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                    return None
                try:
                    options["since"] = datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=UTC)
                except ValueError:
                    return None
            else:
                options[{"--repo": "repo", "--api-dir": "api"}[arg]] = value
            i += 2
        else:
            return None
    return options


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    options = parse_args(list(sys.argv[1:] if argv is None else argv))
    if options is None:
        print(USAGE, file=sys.stderr)
        return 2
    if options["write"] and os.environ.get(SESSION_SETTING):
        raise CheckError(
            "--write is refused inside an agent session; a person runs it in their own terminal "
            f"(environment setting: {SESSION_SETTING})"
        )
    name = options["repo"] or origin_repo()
    src: Any = ApiDir(Path(options["api"]), name) if options["api"] else Gh(name)
    if options["command"] == SWITCH:
        return switch_of(options["value"], options["write"], name, src)
    return main_of(options["command"], options["write"], options["since"], name, src)


if __name__ == "__main__":
    sys.exit(run(NAME, main))
