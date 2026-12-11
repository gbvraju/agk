#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""Stop hook: run the governance checks a session's changes need and block stopping while red.

Brief #1254 (ADR-0531): with `[flow] stop_check = "changed"` (the default) the hook reads what the
session changed with local git only (`governance_map.changed_paths`). No change: it allows the stop
at once and runs nothing. Changes: it runs only the checks `governance_map.select` names, each with
this Python, in the recipe's order, stopping at the first red one; a path the map does not know, or
changes git cannot read, run the full `make -f agk.mk agk-governance` as before. `"full"` runs the
full set on every stop; `"off"` runs nothing (refused in solo review mode, and a refused setting
works as `"changed"`). Each run prints one `stop check: ...` line on standard error, and a blocking
run puts it first in its reason.

Contract (verify): the hook receives JSON on stdin (including `stop_hook_active` and `cwd`);
printing {"decision": "block", "reason": ...} with exit code 0 keeps the session going.
When `stop_hook_active` is true the hook has already blocked once in this stop sequence; it then
allows the stop so that an unfixable failure cannot loop forever (verify).

When `AGK_PR_BODY` is unset, the hook reads the body of the open pull request whose head is the
checkout's branch (one GET through `gh api`), writes it to a temporary file and runs governance
with `AGK_PR_BODY` naming it, so `check_protected_changes.py` sees its `Covered-by:` line
(brief #1029, ADR-0438). Any failure to read runs governance as before; the file is removed.

Brief #1301 (ADR-0551): in a clone that several sessions share (`common.clone_shared_by`), when
the main folder is off the default branch or holds untracked files outside the ignored paths, the
hook first prints one line `main folder: on <branch>, <n> untracked; switch back with git checkout
<default branch>` on standard error, information only: what the hook decides is unchanged.

Brief #2456 (ADR-1013): in local mode, after a green governance run, when the author's ready
`Report:` names the checkout's HEAD and `route.ready_record` finds no record of it, the hook blocks
once asking for `evidence.py post`; with `stop_hook_active` it allows the stop.

Brief #2427 (ADR-0997): a command of the map with the argument `{date}` (the front door's dated
checks) runs with the UTC date of the run in its place, read once here; the check reads no clock.
"""

from __future__ import annotations

import json
import os
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "agk"))

TAIL_LINES = 30
MAKE_GATE = ["make", "-f", "agk.mk", "agk-governance"]
TIMEOUT_SECONDS = 300
GH_TIMEOUT_SECONDS = 20


def block(reason: str) -> int:
    print(json.dumps({"decision": "block", "reason": reason}))
    return 0


def git_out(root: str, *args: str) -> str | None:
    """The stripped output of a git command, or None when it fails."""
    try:
        proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
            ["git", *args],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=GH_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    out = proc.stdout.strip()
    return out if proc.returncode == 0 and out else None


def origin_repo(url: str) -> tuple[str, str] | None:
    """Owner and repository from the last two parts of an `origin` URL (https, ssh or a proxy)."""
    path = url.rstrip("/").removesuffix(".git").replace(":", "/")
    parts = [p for p in path.split("/") if p]
    if len(parts) < 2:
        return None
    return parts[-2], parts[-1]


def gh_get(root: str, endpoint: str):
    """One `gh api` GET of ENDPOINT, parsed; None when it fails or times out."""
    try:
        proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell, a GET
            ["gh", "api", endpoint],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=GH_TIMEOUT_SECONDS,
        )
        return json.loads(proc.stdout) if proc.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError, ValueError):
        return None


OPEN_PULL: dict[str, tuple[str, dict] | None] = {}  # root -> (owner/repo, the pull request)


def open_pull(root: str) -> tuple[str, dict] | None:
    """(owner/repo, the open pull request whose head is the current branch), read with one GET per
    run and reused (brief #2456 answer 5); None when there is none or it cannot be read."""
    if root in OPEN_PULL:
        return OPEN_PULL[root]
    OPEN_PULL[root] = None
    branch = git_out(root, "symbolic-ref", "--short", "-q", "HEAD")
    url = git_out(root, "remote", "get-url", "origin")
    found = origin_repo(url) if url else None
    if not branch or not found:
        return None
    owner, repo = found
    route = f"repos/{owner}/{repo}/pulls?head={quote(owner)}:{quote(branch, safe='/')}&state=open"
    pulls = gh_get(root, route)
    if isinstance(pulls, list) and pulls and isinstance(pulls[0], dict):
        OPEN_PULL[root] = (f"{owner}/{repo}", pulls[0])
    return OPEN_PULL[root]


def pull_request_body(root: str) -> str | None:
    """The body of the open pull request whose head is the current branch, or None."""
    found = open_pull(root)
    body = found[1].get("body") if found else None
    return body if isinstance(body, str) else None


def record_ask(root: str) -> str | None:
    """Brief #2456 answer 5 (ADR-1013): in local mode outside personal mode, the block reason when
    the author's ready `Report:` names the checkout's HEAD and `route.ready_record` finds no record
    of it; else None. A read that fails prints one line naming it and never blocks."""
    try:
        import common
        import reviewers
        import route

        if isinstance(common.config_source(Path(root)).get("personal"), dict):
            return None
        found = open_pull(root)
        head = git_out(root, "rev-parse", "HEAD")
        if found is None or head is None or not route.record_open(found[0], Path(root)):
            return None
        slug, pull = found
        number = pull.get("number")
        comments: list = []
        for page in range(1, 11):
            items = gh_get(root, f"repos/{slug}/issues/{number}/comments?per_page=100&page={page}")
            if not isinstance(items, list):
                print("stop check: the pull request's comments cannot be read", file=sys.stderr)
                return None
            comments += items
            if len(items) < 100:
                break
        f = {
            "head": head,
            "comments": comments,
            "author": str((pull.get("user") or {}).get("login") or ""),
            "agent_apps": common.agent_apps(Path(root)),
            "authors": reviewers.verdict_authors(Path(root)),
        }
        if not route.reported(f, head) or route.ready_record(f, head) != "none":
            return None
    except Exception:  # noqa: BLE001 - a read that fails never blocks the stop
        print("stop check: the evidence record cannot be read", file=sys.stderr)
        return None
    return (
        "stop check: post the evidence record of this head: python3 scripts/agk/evidence.py"
        f" post --pr {number} --head {head} (session rule 30)"
    )


def body_file(root: str) -> str | None:
    """A temporary file holding the pull request body, or None (the caller removes it)."""
    body = pull_request_body(root)
    if body is None:
        return None
    try:
        handle = tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", prefix="agk-pr-body-", suffix=".md", delete=False
        )
        with handle:
            handle.write(body)
    except OSError:
        return None
    return handle.name


def settings(root: str) -> tuple[str, str, str | None]:
    """(mode, default branch, refusal line or None); the default mode when anything is wrong."""
    try:
        import config  # the installed module beside agk.mk's scripts

        cfg = config.load_config(Path(root))
        branch = cfg.get("default_branch") or "main"
    except Exception:  # noqa: BLE001 - a broken config must never stop the hook
        return "changed", "main", None
    try:
        return config.stop_check_mode(Path(root)), str(branch), None
    except config.CheckError as err:
        return "changed", str(branch), f"stop check: {err}; working as changed"


def selection(root: str, branch: str) -> tuple[list[tuple[str, ...]] | None, int | None, int]:
    """(commands, None for the full set; changed files, None when unread; size of the full set)."""
    try:
        import governance_map
    except Exception:  # noqa: BLE001 - without the map the hook runs the full set, as before
        return None, None, 0
    full = len(governance_map.CHECKS)
    paths = governance_map.changed_paths(Path(root), branch)
    if paths is None:
        return None, None, full
    return governance_map.select(paths), len(paths), full


def kit_forms(root: str, commands: list[tuple[str, ...]] | None):
    """(the full gate, the commands): today's make form and the map's paths, or in a clean project
    (`[kit] layout = "plugin"`) the gate and the scripts of the plugin (brief #1454, ADR-0612)."""
    try:
        import kit_root

        if kit_root.layout(Path(root)) != "plugin":
            return list(MAKE_GATE), commands
        kit = kit_root.kit_dir(Path(root))
        gate = kit_root.gate(Path(root))
    except Exception:  # noqa: BLE001 - today's form, which fails closed where it cannot run
        return list(MAKE_GATE), commands
    moved = None if commands is None else [(str(kit / Path(c[0]).name), *c[1:]) for c in commands]
    return gate, moved


def run_commands(root: str, env: dict, commands: list[tuple[str, ...]] | None):
    """(return code, output, failing command) of the full recipe (None) or of each command."""
    gate, commands = kit_forms(root, commands)
    if commands is None:
        proc = subprocess.run(  # nosec B603 - a fixed list: make or the plugin gate, no shell
            gate,
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=TIMEOUT_SECONDS,
        )
        failed = " ".join(gate if gate == MAKE_GATE else gate[-2:])
        return proc.returncode, proc.stdout + proc.stderr, failed
    import governance_map  # read by `selection`, which gave these commands

    today = governance_map.today_utc()  # one date per run: the check never reads a clock (ADR-0997)
    deadline = time.monotonic() + TIMEOUT_SECONDS
    for argv in (governance_map.argv(c, today) for c in commands):
        left = max(1.0, deadline - time.monotonic())
        proc = subprocess.run(  # nosec B603 - fixed argument list from the map, no shell
            [sys.executable, *argv],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=left,
        )
        if proc.returncode != 0:
            return proc.returncode, proc.stdout + proc.stderr, " ".join(argv)
    return 0, "", ""


def main_folder_note(root: str) -> None:
    """Print the main folder's state when it drifted (brief #1301); never fails the hook."""
    try:
        import common

        state = common.main_folder_state(Path(root))
    except Exception:  # noqa: BLE001 - a note must never stop the hook
        return
    if state is not None:
        branch, untracked, default = state
        print(
            f"main folder: on {branch}, {untracked} untracked; switch back with git checkout "
            f"{default}",
            file=sys.stderr,
        )


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    if payload.get("stop_hook_active"):
        return 0
    root = os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd()
    main_folder_note(root)
    mode, branch, refusal = settings(root)
    if refusal:
        print(refusal, file=sys.stderr)
    if mode == "off":
        print("stop check: off", file=sys.stderr)
        return 0
    commands, changed, full = selection(root, branch)
    if mode == "full":
        commands, changed = None, None
    if commands == []:
        print("stop check: no changes", file=sys.stderr)
        return 0
    began = time.monotonic()
    env = dict(os.environ)
    temp = None if env.get("AGK_PR_BODY") else body_file(root)
    if temp:
        env["AGK_PR_BODY"] = temp
    try:
        code, output, failed = run_commands(root, env, commands)
    except (OSError, subprocess.TimeoutExpired):
        return block("the governance checks could not run to completion; fix the environment.")
    finally:
        if temp:
            try:
                os.unlink(temp)
            except OSError:
                pass
    count = len(commands) if commands is not None else full
    seconds = f"{time.monotonic() - began:.1f} s"
    if mode == "full":
        line = f"stop check: {count} checks (full set), {seconds}"
    elif changed is None:
        line = f"stop check: {count} checks (changes not read), {seconds}"
    else:
        line = f"stop check: {count} checks for {changed} changed files, {seconds}"
    print(line, file=sys.stderr)
    if code == 0:
        ask = record_ask(root)  # brief #2456 answer 5: after a green governance run
        return block(ask) if ask else 0
    tail = "\n".join(output.splitlines()[-TAIL_LINES:])
    return block(f"{line}\n`{failed}` is red. Fix it before stopping.\n{tail}")


if __name__ == "__main__":
    sys.exit(main())
