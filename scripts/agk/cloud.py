# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The cloud loop, planned and checked by one command (brief #2491, ADR-1026).

Usage:
    python3 scripts/agk/cloud.py plan [--json] [--task NAME] [--tasks FILE]
    python3 scripts/agk/cloud.py ids --tasks FILE
    python3 scripts/agk/cloud.py check --tasks FILE

Standard library only; no network call. `plan` prints, from `agk.toml` and the runtime templates
(`kit/templates/runtime/`), the four cloud environments (`AGK steward`, `AGK conductor`, `AGK
builder` and `AGK launcher`, brief #2521, each with `AGK_AGENT` and `AGK_PROJECT`), the one setup
script they share (the project's clone at `AGK_PROJECT`, brief #2545, brought to the default branch
each time the script runs, brief #2552, then gitleaks at the
governance workflow's pin and checksum and `config/ci-tools.txt`), and the tasks bound to them: the
launcher twice, the conductor review job, the builder strongest and mid, and the steward's own task
beside the owner's chat. `--task NAME`
prints that task's text, filled with the repository, the default branch and the plan issue; the
launcher's text names the tasks it fires by name, with their ids taken from a saved task list given
as `--tasks` (`ids` prints them).


`check` reads a saved list of the account's tasks (verify: the runtime's form, Q-2491-1) and prints
one line per finding, judging only tasks whose text names this repository: `missing:` or
`disabled:` for a task id or name a text fires, `no environment:` and `no role:` for a role task
not bound to an environment that sets `AGK_AGENT`, `role:` for one that names another role,
`stale:` for a text filled from an older template or holding a clone step, and for an environment's
setup script (`setup_script` in the saved list) without the refresh line, `old:` for a disabled AGK
task older than 14 days (offered for the owner to delete, never deleted) and `duplicate:` for two
enabled tasks of one job. It ends `cloud: ok` (exit 0) or `cloud: <n> findings` (exit 1).

The script creates, changes, fires and deletes no task: the steward does that in the owner's chat
on the owner's yes. Refusals name the setting or path class, never a value.

Exit: 0 printed or no finding, 1 refused or findings, 2 usage or an unreadable `--tasks` file.
"""

from __future__ import annotations

import hashlib
import json
import re
import shlex
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import kit_root
from common import CheckError, config_source, execution, repo_root, utc_day, utf8_output
from reviewers import approvers_of, authors_of, parse

USAGE = (
    "usage: cloud.py plan [--json] [--task NAME] [--tasks FILE] | cloud.py ids --tasks FILE"
    " | cloud.py check --tasks FILE"
)
RUNTIME = "kit/templates/runtime"
WORKFLOW = ".github/workflows/governance.yml"
REVIEWERS = "config/reviewers.yaml"
PLACEHOLDER = "@replace-me"
OLD_DAYS = 14
# Where a cloud session's clone of the project sits (verify: the runtime's clone folder, Q-2491-3).
CLONE_BASE = "/home/user"
ENVIRONMENTS = (
    ("AGK steward", "steward"),
    ("AGK conductor", "conductor"),
    ("AGK builder", "builder"),
    ("AGK launcher", "launcher"),  # brief #2521 answer 3 (ADR-1029): the launcher's own guard
)
FIRED = {
    "<conductor task>": "AGK conductor",
    "<strongest builder task>": "AGK builder strongest",
    "<mid builder task>": "AGK builder mid",
}
# name, template, environment, tier, schedule
TASKS = (
    ("AGK launcher :11", "launcher.txt", "AGK launcher", "mid", "11 * * * *"),
    ("AGK launcher :41", "launcher.txt", "AGK launcher", "mid", "41 * * * *"),
    ("AGK conductor", "conductor.txt", "AGK conductor", "strongest", None),
    ("AGK builder strongest", "builder.txt", "AGK builder", "strongest", None),
    ("AGK builder mid", "builder.txt", "AGK builder", "mid", None),
)
STEWARD_TASK = "AGK steward"
PLUGINS = ["agk"]
RUN_TIME = "at run time: the launcher's script reads [autopilot] and [flow] max_builders"
SOURCE = re.compile(
    r"^Source: kit/templates/runtime/(\S+) on (\S+) (\S+?)(?: \(template ([0-9a-f]{12})\))?,",
    re.M,
)
TRIGGER = re.compile(r"\btrig_\w+")
NAMED = re.compile(r'"(AGK [^"\n]+)"')
# A step that makes a second clone (brief #2552): the setup script makes the only one.
CLONE_STEP = re.compile(r"\bgit (?:-\S+ \S+ )*clone\b")


class Usage(Exception):
    pass


class Unreadable(Exception):
    pass


# --- settings ------------------------------------------------------------------------------------


def origin(root: Path) -> str:
    proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "remote", "get-url", "origin"],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    found = re.search(r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?/?$", proc.stdout.strip())
    if proc.returncode != 0 or not found:
        raise CheckError("the repository is unknown (path class: git remote origin)")
    return found.group(1)


def refuse_mode(source: dict, plan: bool) -> None:
    """Personal mode has no forge to run a loop on; a local-mode project's evidence lives on a
    machine, not in a cloud container (Q-B38-3), so `plan` refuses it."""
    personal = source.get("personal")
    if isinstance(personal, dict) and personal.get("forge") == "files":
        raise CheckError(
            "personal mode has no forge to run a cloud loop on (setting: personal.forge)"
        )
    if plan and execution_of(source) == "local":
        raise CheckError(
            "a local-mode project keeps its evidence on a machine, not in a cloud container "
            "(setting: execution)"
        )


def execution_of(source: dict) -> str:
    return str(source.get("execution", "hosted"))


def approvers(root: Path, mode: str) -> dict | None:
    """Team mode: the reviewer accounts of `config/reviewers.yaml`; the placeholder is refused."""
    if mode != "team":
        return None
    try:
        text = (root / REVIEWERS).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise CheckError(
            f"team mode needs the reviewer accounts (path class: {REVIEWERS})"
        ) from None
    if PLACEHOLDER in text.lower():
        raise CheckError(f"the installed placeholder is still listed (path class: {REVIEWERS})")
    try:
        data = parse(text)
    except CheckError:
        raise CheckError(
            f"the reviewer accounts cannot be read (path class: {REVIEWERS})"
        ) from None
    return {"verdict_authors": authors_of(data), "spec_approvers": approvers_of(data)}


def existing(*paths: Path | None) -> Path | None:
    return next((p for p in paths if p is not None and p.is_file()), None)


def templates_dir(root: Path) -> Path:
    """The runtime templates, where `kit_root.kit_file` finds them (the project in the installed
    layout, the plugin in a clean one)."""
    try:
        first: Path | None = kit_root.kit_file(root, f"{RUNTIME}/launcher.txt")
    except CheckError:
        first = None
    found = existing(first)
    if found is None:
        raise CheckError(f"the runtime templates are not found (path class: {RUNTIME})")
    return found.parent


def gitleaks_pin(root: Path) -> tuple[str, str] | None:
    try:
        first: Path | None = kit_root.kit_file(root, WORKFLOW)
    except CheckError:
        first = None
    path = existing(first)
    if path is None:
        return None
    text = path.read_text(encoding="utf-8")
    version = re.search(r"GITLEAKS_VERSION: (\S+)", text)
    checksum = re.search(r"GITLEAKS_SHA256: ([0-9a-f]{64})", text)
    if not version or not checksum:
        return None
    return version.group(1), checksum.group(1)


def clone_folder(repo: str) -> str:
    """The project's clone in a cloud session: `AGK_PROJECT`, the folder the setup script makes."""
    return f"{CLONE_BASE}/{repo.split('/', 1)[1]}"


def refresh_line(repo: str, branch: str) -> str:
    """The setup script's line that brings the clone at `AGK_PROJECT` to the default branch (brief
    #2552, ADR-1039): the script runs for each session, before the agent and its guard start."""
    clone = clone_folder(repo)
    ref = shlex.quote(f"origin/{branch}")
    return f"git -C {clone} fetch -q origin && git -C {clone} checkout -q --detach {ref}"


def setup_script(root: Path, repo: str, branch: str) -> str:
    clone = clone_folder(repo)
    lines = [
        "#!/bin/bash",
        "set -euo pipefail",
        # brief #2545 (ADR-1035): nothing else makes the folder AGK_PROJECT names
        f"[ -d {clone}/.git ] || git clone -q https://github.com/{repo} {clone}",
        refresh_line(repo, branch),
    ]
    pin = gitleaks_pin(root)
    if pin is None:
        lines.append(f"# gitleaks: no pin found (path class: {WORKFLOW}); install it by hand")
    else:
        version, checksum = pin
        archive = f"gitleaks_{version}_linux_x64.tar.gz"
        lines += [
            f'archive="/tmp/{archive}"',
            f'curl -sSfL -o "$archive" "https://github.com/gitleaks/gitleaks/releases/download/v{version}/{archive}"',
            f'echo "{checksum}  $archive" | sha256sum --check --strict',
            'tar -xzf "$archive" -C /usr/local/bin gitleaks',
        ]
    lines.append(
        f"python3 -m pip install -q --break-system-packages -r {clone}/config/ci-tools.txt"
    )
    return "\n".join(lines) + "\n"


# --- the saved task list -----------------------------------------------------------------------


def text_of(item: dict) -> str:
    """The task's prompt text: `prompt`, else the first user message of `job_config.ccr.events`."""
    for key in ("prompt", "text"):
        if isinstance(item.get(key), str):
            return item[key]
    ccr = (item.get("job_config") or {}).get("ccr") or {}
    parts: list[str] = []
    for event in ccr.get("events") or []:
        content = (((event or {}).get("data") or {}).get("message") or {}).get("content")
        if isinstance(content, str):
            parts.append(content)
        elif isinstance(content, list):
            parts += [c.get("text", "") for c in content if isinstance(c, dict)]
    return "\n".join(parts)


def env_of(item: dict) -> str | None:
    if item.get("environment_id"):
        return str(item["environment_id"])
    ccr = (item.get("job_config") or {}).get("ccr") or {}
    value = ccr.get("environment_id")
    return str(value) if value else None


def read_tasks(path: Path) -> tuple[list[dict], list[dict] | None]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        raise Unreadable from None
    environments = None
    if isinstance(data, dict):
        environments = data.get("environments")
        data = next(
            (data[k] for k in ("data", "triggers", "tasks") if isinstance(data.get(k), list)), None
        )
    if not isinstance(data, list) or not all(isinstance(t, dict) and t.get("id") for t in data):
        raise Unreadable
    if environments is not None and (
        not isinstance(environments, list) or not all(isinstance(e, dict) for e in environments)
    ):
        raise Unreadable
    tasks = [
        {
            "id": str(t["id"]),
            "name": str(t.get("name") or t["id"]),
            "enabled": t.get("enabled", True) is not False,
            "text": text_of(t),
            "env": env_of(t),
            "schedule": t.get("cron_expression"),
            "updated": str(t.get("updated_at") or t.get("created_at") or "")[:10],
        }
        for t in data
    ]
    return tasks, environments


def ours(tasks: list[dict], repo: str) -> list[dict]:
    return [t for t in tasks if repo.lower() in t["text"].lower()]


def ids_of(tasks: list[dict], repo: str) -> dict[str, str | None]:
    out: dict[str, str | None] = {}
    for name in FIRED.values():
        found = [t["id"] for t in ours(tasks, repo) if t["enabled"] and t["name"] == name]
        out[name] = (
            found[0] if len(found) == 1 else (f"several ({', '.join(found)})" if found else None)
        )
    return out


# --- the plan ----------------------------------------------------------------------------------


def git_out(where: Path, *args: str) -> str | None:
    proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *args], cwd=where, capture_output=True, text=True, encoding="utf-8"
    )
    return proc.stdout.strip() if proc.returncode == 0 else None


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def cloud_command(layout: str, args: str) -> str:
    """The command line of this script in the project's layout, with ARGS (`<kit>` as the runtime
    templates define it, `kit_root.py --form`, in a clean project)."""
    kit = "<kit>" if layout == "plugin" else "scripts/agk"
    return f"python3 {kit}/cloud.py {args}"


def fill(
    folder: Path,
    template: str,
    name: str,
    tier: str,
    ctx: dict,
    ids: dict[str, str | None] | None,
) -> str:
    body = (folder / template).read_text(encoding="utf-8")
    repo, branch = ctx["repository"], ctx["default_branch"]
    issue = ctx["plan_issue"]
    issue_text = f"#{issue}" if issue else "none (the owner asks go on the pull request only)"
    for placeholder, task_name in FIRED.items():
        if ids is None:
            slot = f'"{task_name}" (id: {cloud_command(ctx["kit"], "ids --tasks FILE")})'
        else:
            slot = f'"{task_name}" ({ids.get(task_name) or "id: none in the saved list"})'
        body = body.replace(placeholder, slot)
    body = (
        body.replace("<owner>/<repo>", repo)
        .replace("<default branch>", branch)
        .replace("<plan issue>", issue_text)
        .replace("<AGK_PROJECT>", clone_folder(repo))
        .replace("<repo>", repo.split("/", 1)[1])
    )
    source = (
        f"Source: {RUNTIME}/{template} on {branch} {ctx['templates_sha']} "
        f"(template {digest(folder / template)}), filled for {repo} on {ctx['today']}"
    )
    lines = [source]
    if template == "builder.txt":
        blocks = "with the two MID TIER blocks" if tier == "mid" else "no MID TIER blocks"
        lines.append(f"Tier of this task: {tier} ({blocks}).")
    if template == "launcher.txt":
        lines.append(f"Name of this task: {name}.")
    return "\n".join(lines) + "\n" + body


def build_plan(root: Path, today: str, tasks_file: Path | None) -> dict:
    source = config_source(root)
    refuse_mode(source, plan=True)
    execution(root)  # an invalid value is refused, naming the setting
    repo = origin(root)
    branch = str(source.get("default_branch", "main"))
    mode = str(source.get("review_mode", "team"))
    layout = str((source.get("kit") or {}).get("layout", "installed"))
    issue = (source.get("flow") or {}).get("plan_issue")
    folder = templates_dir(root)
    ids = None
    if tasks_file is not None:
        listed, _ = read_tasks(tasks_file)
        ids = ids_of(listed, repo)
    ctx = {
        "repository": repo,
        "default_branch": branch,
        "plan_issue": issue,
        "kit": layout,
        "today": today,
        "templates_sha": git_out(folder, "rev-parse", "--short=8", "HEAD") or "unknown",
    }
    clone = clone_folder(repo)
    rows: list[dict[str, object]] = [
        {
            "name": name,
            "template": template,
            "environment": environment,
            "tier": tier,
            "schedule": schedule or "fired by the launcher",
            "plugins": PLUGINS,
            "text": fill(folder, template, name, tier, ctx, ids),
        }
        for name, template, environment, tier, schedule in TASKS
    ]
    steward: dict[str, object] = {
        "name": STEWARD_TASK,
        "template": None,
        "environment": "AGK steward",
        "tier": "strongest",
        "schedule": "the steward task's own",
        "plugins": PLUGINS,
        "text": None,
    }
    rows.append(steward)
    return {
        **{k: ctx[k] for k in ("repository", "default_branch", "plan_issue", "kit")},
        "review_mode": mode,
        "approvers": approvers(root, mode),
        "paused": source.get("paused") is True,
        "environments": [
            {"name": name, "variables": {"AGK_AGENT": role, "AGK_PROJECT": clone}}
            for name, role in ENVIRONMENTS
        ],
        "setup_script": setup_script(root, repo, branch),
        "tasks": rows,
        "chat": "AGK steward",
        "run_time": RUN_TIME,
    }


def plan_lines(data: dict) -> list[str]:
    issue = f"#{data['plan_issue']}" if data["plan_issue"] else "none"
    out = [
        f"cloud plan for {data['repository']} (default branch {data['default_branch']})",
        f"kit: {data['kit']}; review: {data['review_mode']}; plan issue: {issue}",
    ]
    for item in data["environments"]:
        variables = " ".join(f"{k}={v}" for k, v in item["variables"].items())
        out.append(f"environment: {item['name']}: {variables}; setup script below")
    out.append(f"setup script (one for the {len(data['environments'])} environments):")
    out += [f"  {line}" for line in data["setup_script"].splitlines()]
    for row in data["tasks"]:
        what = f"template {row['template']}" if row["template"] else "its text stays the owner's"
        out.append(
            f"task: {row['name']}: environment {row['environment']}, tier {row['tier']}, "
            f"schedule {row['schedule']}, plugin {', '.join(row['plugins'])}, {what}"
        )
    out.append(f"chat: the owner's chat in {data['chat']}")
    if data["approvers"] is not None:
        names = data["approvers"]
        out.append(
            "approvers: verdict authors "
            + (", ".join(names["verdict_authors"]) or "none")
            + "; spec approvers "
            + (", ".join(names["spec_approvers"]) or "none")
        )
    out.append(data["run_time"])
    if data["paused"]:
        out.append("paused: the launcher fires nothing")
    out.append('texts: cloud.py plan --task "<name>" prints a task\'s filled text')
    return out


# --- the check ---------------------------------------------------------------------------------


def role_of(text: str) -> str | None:
    found = re.search(r"^Agent: ([\w-]+)", text, re.M)
    return found.group(1) if found else None


def tier_of(text: str) -> str | None:
    found = re.search(r"^Tier of this task: (\w+)", text, re.M) or re.search(r"\bTier: (\w+)", text)
    return found.group(1) if found else None


def stale_from(text: str, folder: Path) -> str | None:
    """The `<sha>` of a text filled from an older template than the default branch's, else None."""
    found = SOURCE.search(text)
    if not found:
        return "unknown"
    template, _branch, sha, seal = found.groups()
    path = folder / template
    if not path.is_file():
        return sha
    if seal:
        return None if seal == digest(path) else sha
    last = git_out(folder, "rev-list", "-1", "HEAD", "--", template)
    if last and git_out(folder, "merge-base", "--is-ancestor", last, sha) is not None:
        return None
    return sha


def age_days(updated: str, today: str) -> int | None:
    try:
        return (date.fromisoformat(today) - date.fromisoformat(updated)).days
    except ValueError:
        return None


def findings(
    tasks: list[dict],
    environments: list[dict] | None,
    repo: str,
    folder: Path,
    today: str,
    layout: str,
) -> list[str]:
    by_id = {t["id"]: t for t in tasks}
    mine = ours(tasks, repo)
    envs = {}
    for item in environments or []:
        for key in ("environment_id", "id", "name"):
            if item.get(key):
                envs[str(item[key])] = item
    out: list[str] = []
    seen_jobs: dict[tuple, str] = {}
    for item in mine:
        name = item["name"]
        if not item["enabled"]:
            age = age_days(item["updated"], today)
            if name.upper().startswith("AGK") and age is not None and age > OLD_DAYS:
                out.append(
                    f"old: {name} (disabled, {age} days); "
                    "the owner may delete it, nothing is deleted"
                )
            continue
        for tid in dict.fromkeys(TRIGGER.findall(item["text"])):
            target = by_id.get(tid)
            if target is None:
                out.append(f"missing: {tid} named by {name}")
            elif not target["enabled"]:
                out.append(f"disabled: {tid} named by {name}")
        for named in dict.fromkeys(NAMED.findall(item["text"])):
            hits = [t for t in mine if t["name"] == named]
            if not hits:
                out.append(f'missing: "{named}" named by {name}')
            elif not any(t["enabled"] for t in hits):
                out.append(f'disabled: "{named}" named by {name}')
        role = role_of(item["text"])
        template = SOURCE.search(item["text"])
        if role is None and template is None:
            continue
        if not item["env"]:
            out.append(f"no environment: {name}")
        elif environments is not None:
            bound = envs.get(item["env"])
            variables = (bound or {}).get("variables") or (bound or {}).get("env") or {}
            if bound is None:
                out.append(f"no environment: {name} (its environment is not in the saved list)")
            elif not variables.get("AGK_AGENT"):
                out.append(f"no role: {bound.get('name', item['env'])} of {name} sets no AGK_AGENT")
            elif role and variables.get("AGK_AGENT") != role:
                out.append(
                    f"role: {name} is {role}; its environment's AGK_AGENT names another role"
                )
        stale = stale_from(item["text"], folder)
        why = [f"from {stale}"] if stale is not None else []
        if CLONE_STEP.search(item["text"]):
            why.append("holds a clone step")
        if why:
            out.append(
                f"stale: {name} {', '.join(why)}; refresh: "
                + cloud_command(layout, 'plan --task "' + name + '"')
            )
        job = (
            template.group(1) if template else role,
            tier_of(item["text"]),
            item["env"],
            item["schedule"],
        )
        if job in seen_jobs:
            out.append(f"duplicate: {seen_jobs[job]} and {name}")
        else:
            seen_jobs[job] = name
    return out


def setup_findings(
    tasks: list[dict], environments: list[dict] | None, repo: str, branch: str, layout: str
) -> tuple[list[str], list[str]]:
    """The environments of this project whose pasted setup script lacks the refresh line (brief
    #2552 answer 3), and the names of those the saved list gives no setup script for. An
    environment is this project's when an enabled task of it is bound there, or when it has one of
    the plan's names and this project's `AGK_PROJECT`. The key `setup_script` is (verify: the
    runtime's form, Q-2552-1)."""
    used = {t["env"] for t in ours(tasks, repo) if t["enabled"] and t["env"]}
    planned = {name for name, _role in ENVIRONMENTS}
    out: list[str] = []
    unknown: list[str] = []
    for item in environments or []:
        keys = {str(item[k]) for k in ("environment_id", "id", "name") if item.get(k)}
        variables = item.get("variables") or item.get("env") or {}
        here = variables.get("AGK_PROJECT") == clone_folder(repo)
        if not keys & used and not (item.get("name") in planned and here):
            continue
        name = str(item.get("name") or item.get("environment_id") or item.get("id"))
        script = item.get("setup_script")
        if not isinstance(script, str):
            unknown.append(name)
        elif refresh_line(repo, branch) not in (x.strip() for x in script.splitlines()):
            out.append(
                f"stale: setup script of {name} does not refresh the clone; refresh: "
                + cloud_command(layout, "plan")
            )
    return out, unknown


# --- the command -------------------------------------------------------------------------------


def options(argv: list[str]) -> tuple[str, dict]:
    if not argv or argv[0] not in ("plan", "ids", "check"):
        raise Usage
    command, rest = argv[0], argv[1:]
    opts: dict = {"json": False, "task": None, "tasks": None, "today": None}
    i = 0
    while i < len(rest):
        arg = rest[i]
        if arg == "--json":
            opts["json"] = True
            i += 1
        elif arg in ("--task", "--tasks", "--today") and i + 1 < len(rest):
            opts[arg[2:]] = rest[i + 1]
            i += 2
        else:
            raise Usage
    if command in ("ids", "check") and not opts["tasks"]:
        raise Usage
    return command, opts


def main(argv: list[str]) -> int:
    utf8_output()
    try:
        command, opts = options(argv)
    except Usage:
        print(USAGE)
        return 2
    today = opts["today"] or utc_day()
    tasks_file = Path(opts["tasks"]) if opts["tasks"] else None
    try:
        root = repo_root()
        if command == "plan":
            data = build_plan(root, today, tasks_file)
            if opts["task"]:
                row = next(
                    (r for r in data["tasks"] if r["name"] == opts["task"] and r["text"]), None
                )
                if row is None:
                    print("cloud: no task of that name has a template (--task)")
                    return 2
                sys.stdout.write(row["text"])
            elif opts["json"]:
                print(json.dumps(data, indent=2))
            else:
                print("\n".join(plan_lines(data)))
            return 0
        source = config_source(root)
        refuse_mode(source, plan=False)
        repo = origin(root)
        assert tasks_file is not None  # nosec B101 - options() requires it
        listed, environments = read_tasks(tasks_file)
        if command == "ids":
            for name, tid in ids_of(listed, repo).items():
                print(f'"{name}": {tid or "none"}')
            return 0
        layout = str((source.get("kit") or {}).get("layout", "installed"))
        found = findings(listed, environments, repo, templates_dir(root), today, layout)
        branch = str(source.get("default_branch", "main"))
        behind, unknown = setup_findings(listed, environments, repo, branch, layout)
        found += behind
    except Unreadable:
        print("cloud: the task list cannot be read or is not the runtime's form (--tasks)")
        return 2
    except CheckError as exc:
        print(f"cloud: refused: {exc}")
        return 1
    if environments is None:
        print("environments: not in the saved list; AGK_AGENT not judged, nor the setup script")
    elif unknown:
        print(f"setup script: not in the saved list for {', '.join(unknown)}; not judged")
    for line in found:
        print(line)
    print("cloud: ok" if not found else f"cloud: {len(found)} findings")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
