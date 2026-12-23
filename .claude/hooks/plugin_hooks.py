#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The plugin's one hook: the six guards from the plugin (SPEC-0071 rule 4, #1454, ADR-0612).

`.claude-plugin/plugin.json` registers it as `plugin_hooks.py pre` (PreToolUse), `plugin_hooks.py
stop` (Stop) and `plugin_hooks.py permission` (PermissionRequest). It runs the guard of this folder,
the plugin's own copy, with the hook's input on its stdin, and passes back a refusal unchanged:

- the data guard (PreToolUse), the relay guard (Bash and PowerShell, brief #2354, ADR-0972) and
  `stop_check.py` (Stop) only for a project that does not register them itself: `[kit] layout =
  "plugin"` in its `agk.toml`, or an `agk.toml` with no own copy of the guard. An installed project,
  the kit's own repository and a project with no `agk.toml` keep `.claude/settings.json` as today,
  so nothing runs twice;
- the agent's guard when the hook's `agent_type` names a guarded role (`ROLE_GUARDS`) in any
  spelling but the project's own agent file, on a tool the agents' matcher names: a recorded run
  (ADR-0612) showed that a plugin agent's own frontmatter hooks do not fire, in either layout;
- the large-read nudge (brief #2326 build (b), ADR-0982) last, only for a project that does not
  register it itself, as the data guard; it adds a line of context, never a denial, and fails
  open: a nudge that is missing or crashes adds nothing;
- the safety floor (brief #2218, ADR-0919) only for a clean project: a Bash or PowerShell command
  any part of which matches a `Bash(...)` entry of the deny list of the plugin's own
  `.claude/settings.json` is refused in every session, naming its class (`git history`, `direct
  merge`), never the command. The conductor's merge path matches no deny entry, so it passes.

A cloud session (brief #2490, ADR-1025): its folder is a workspace of clones whose project settings
and agent frontmatter hooks never load. So the role comes from the input's `agent_type` or, when
that is empty or the session runs in the cloud (`CLAUDE_CODE_REMOTE=true`), also from `AGK_AGENT`
(both guards run when they differ, and a refusal names both roles); under `CLAUDE_CODE_REMOTE=true`
every guard a project registers runs from the plugin, the floor too; an unknown `AGK_AGENT` refuses
every call naming the setting. The command `agk-guard-canary` is refused in every session with
`guard active: <role or none>, project <path or none>`: the one-call proof a job runs guarded.
A job (brief #2551, ADR-1037) is a session no person sits at: `AGK_JOB_KIND` set (the supervisor
started it), print mode, or the cloud. Its data, relay and role guards run from the plugin beside
the project's copies, which the job can edit; a refusal from either blocks the call. An edit of a
file that holds its own rules (`permission_answer.RULE_FILES`) is refused, naming the path class
`settings`. `plugin_hooks.py permission` (PermissionRequest) gives `permission_answer.py`'s answer:
`allow` for an edit inside the worktree, else nothing, on any error too.
`AGK_AGENT=launcher` (brief #2521, ADR-1029) is the cloud launcher's role, with no agent file: its
guard is `conductor_guard.py --launcher`, which allows only the launcher's own steps.

The project is `AGK_PROJECT` when set (a git clone holding `agk.toml`, else refused naming the
setting); else the git top level of `CLAUDE_PROJECT_DIR` (or the input's `cwd`); in the cloud, a
folder that is no git repository is a workspace whose one clone holding `agk.toml` is the project,
and with none or several any role of the session (the builder too) is refused naming `AGK_PROJECT`,
as is a role in the cloud whose folder's project holds no `agk.toml`. It fails closed:
input it cannot read, or a guard that is missing, crashes or passes the budget, denies a
PreToolUse call (or blocks a stop once) with the line `DENY`, never the guard's message.
Brief #2608 (ADR-1059): the git call and the guards of one PreToolUse call share `HOOK_SECONDS`
from the start of `main`, one under the registered timeout; a guard that would start with under
`LEAST_SECONDS` left is denied as its timeout. `DENY` names one cause (`<guard> timeout`,
`<guard> crash`, `<guard> missing`, `hook input`, `setting agk.toml`, `setting plugin settings`),
never a path, and each denial is kept in the refusal log (`guard_logs.record_refusal`, hook
`plugin hooks`) of the project the hook found, or of today's folder before it is found.
Standard library; no network.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import tomllib
from pathlib import Path
from time import monotonic

HOOKS = Path(__file__).resolve().parent
# the agents' matcher; PowerShell reaches the role's guard, which refuses it (brief #1763)
AGENT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit", "Bash", "PowerShell"}
ROLE_GUARDS = {
    "architect": ("architect_guard.py",),
    "architect-review": ("architect_guard.py", "--review"),
    "conductor": ("conductor_guard.py",),
    "launcher": ("conductor_guard.py", "--launcher"),  # brief #2521 (ADR-1029): no agent file
    "shadow": ("conductor_guard.py", "--shadow"),
    "steward": ("steward_guard.py",),
}
# brief #2608 (ADR-1059): the git call and every guard of one call share one budget, one under
# the registered `"timeout": 10` (Q-1214b-1); a guard is not started with under LEAST_SECONDS left
HOOK_SECONDS = 9.0
LEAST_SECONDS = 1.0
DENY = "plugin hooks: cannot-judge ({}): ask the person to run it"
CAUSES = ("hook input", "setting agk.toml", "setting plugin settings")  # beside `<guard> <kind>`
CAUSE = re.compile(r"[a-z_]+\.py (?:timeout|crash|missing)|hook input|setting agk\.toml|"
                   r"setting plugin settings")  # fmt: skip
UNREADABLE = {"agk.toml": "setting agk.toml", "settings": "setting plugin settings"}
SCRIPTS = HOOKS.parents[1] / "scripts" / "agk"  # the refusal log's writer (ADR-0593)
FLOOR_TOOLS = {"bash", "powershell"}
PARTS = re.compile(r"&&|\|\||[;|&\n]")  # the parts of a compound line, each matched alone
FLOOR_CLASSES = (
    ("merge", "direct merge"),
    ("git push", "git history"),
    ("git reset", "git history"),
)
REMOTE = "CLAUDE_CODE_REMOTE"  # `true` in a cloud session (common.REMOTE_RUNTIME, brief #2490)
ENTRYPOINT = "CLAUDE_CODE_ENTRYPOINT"  # `sdk-cli` in print mode (measured on 2.1.353; verify)
JOB_GUARDS = {"data_guard.py", "relay_guard.py"}  # a job runs the plugin's copies too
ROLES = (*ROLE_GUARDS, "builder")  # the values `AGK_AGENT` may hold (SPEC-0066 rule 5)
CANARY = "agk-guard-canary"
SETTING = "plugin hooks: refused (setting: {}): {}; set it in the session's environment"
RULES_REFUSED = (
    "plugin hooks: refused (path class settings): a job never changes the files that hold its own "
    "permissions and hooks; a person changes them"
)
REFUSED = (
    "plugin hooks: refused ({}): a command of the kit's deny list (path class .claude/, the "
    "plugin's settings); a person runs it in their own terminal"
)


class Unreadable(ValueError):
    """`agk.toml` or the plugin's settings cannot be read: the hook fails closed."""


class Setting(ValueError):
    """A session setting (`AGK_AGENT`, `AGK_PROJECT`) the hook refuses, naming it only."""

    def __init__(self, name: str, why: str) -> None:
        super().__init__(SETTING.format(name, why))


def remote() -> bool:
    """True in a Claude cloud session, whose project settings never load (brief #2490)."""
    return os.environ.get(REMOTE) == "true"


def job() -> bool:
    """True in a session no person sits at (brief #2551): the supervisor's, print mode or the
    cloud, where a hook cannot tell a person's session from a task's."""
    started = bool(os.environ.get("AGK_JOB_KIND"))
    return started or os.environ.get(ENTRYPOINT, "").startswith("sdk") or remote()


def env_role() -> str | None:
    """The role `AGK_AGENT` names, or None when unset; `Setting` for any other value."""
    value = os.environ.get("AGK_AGENT") or ""
    if not value:
        return None
    if value not in ROLES:
        raise Setting("AGK_AGENT", "not a role of the kit")
    return value


def agent_role(payload: dict) -> str | None:
    """The kit role the input's `agent_type` names in any spelling, or None."""
    role = str(payload.get("agent_type") or "").rsplit(":", 1)[-1]
    return role if role in ROLES else None


def roles(payload: dict) -> list[str]:
    """The session's roles, the agent type's first: `AGK_AGENT` counts when the input names no
    agent, and always in the cloud, where a subagent stays under its session's role."""
    found = [r for r in (agent_role(payload),) if r]
    own = env_role()
    if own and own not in found and (remote() or not payload.get("agent_type")):
        found.append(own)
    return found


def agk_clone(path: Path) -> bool:
    return (path / ".git").exists() and (path / "agk.toml").is_file()


def find_project(start: Path, guarded: bool) -> Path:
    """The project of answer 2 (brief #2490): `AGK_PROJECT`, the git top level, or in the cloud
    the one AGK clone of a workspace folder. `guarded`: the session holds a role (answer 8)."""
    named = os.environ.get("AGK_PROJECT") or ""
    if named:
        path = Path(named)
        if not agk_clone(path):
            raise Setting("AGK_PROJECT", "not a git clone holding agk.toml")
        return path
    root = project_root(start)
    if not remote():
        return root  # a laptop, as today
    if root != start or (start / ".git").exists() or (start / "agk.toml").is_file():
        if guarded and not (root / "agk.toml").is_file():  # a role would lose its guards
            raise Setting("AGK_PROJECT", "the session's folder holds no AGK project")
        return root  # a project folder, as today
    try:
        found = [c for c in sorted(start.iterdir()) if c.is_dir() and agk_clone(c)]
    except OSError:
        found = []
    if len(found) == 1:
        return found[0]
    if guarded:
        raise Setting("AGK_PROJECT", "the workspace holds no single AGK project")
    return start


def canary(payload: dict) -> bool:
    """True when a part of the Bash or PowerShell command is `agk-guard-canary`."""
    if str(payload.get("tool_name") or "").casefold() not in FLOOR_TOOLS:
        return False
    tool_input = payload.get("tool_input")
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if not isinstance(command, str):
        return False
    return any(part.split()[:1] == [CANARY] for part in PARTS.split(command))


def clean_layout(root: Path) -> bool:
    """True for `[kit] layout = "plugin"`; `Unreadable` when the project's `agk.toml` is."""
    path = root / "agk.toml"
    if not path.is_file():
        return False
    try:
        kit = tomllib.loads(path.read_text(encoding="utf-8")).get("kit", {})
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        raise Unreadable("agk.toml") from None
    return isinstance(kit, dict) and kit.get("layout") == "plugin"


def deny_patterns() -> list[tuple[re.Pattern, str]]:
    """The `Bash(...)` deny entries of the plugin's own settings, as (pattern, class): `:*` is a
    prefix, `*` any text, as the runtime reads them (verify)."""
    try:
        data = json.loads((HOOKS.parent / "settings.json").read_text(encoding="utf-8"))
        rules = data["permissions"]["deny"]
    except (OSError, ValueError, KeyError, TypeError):
        raise Unreadable("settings") from None
    found = []
    for rule in rules:
        if not (isinstance(rule, str) and rule.startswith("Bash(") and rule.endswith(")")):
            continue
        body = rule[5:-1]
        body = body[:-2] + "*" if body.endswith(":*") else body
        text = " ".join(body.split())
        pattern = re.compile(".*".join(re.escape(p) for p in text.split("*")), re.DOTALL)
        name = next((c for key, c in FLOOR_CLASSES if key in text), "deny list")
        found.append((pattern, name))
    return found


def floor(payload: dict) -> str | None:
    """The class of the first part of the command the deny list holds, or None."""
    tool = str(payload.get("tool_name") or "").casefold()
    if tool not in FLOOR_TOOLS:
        return None
    tool_input = payload.get("tool_input")
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if not isinstance(command, str):
        return None
    patterns = deny_patterns()
    for part in PARTS.split(command):
        part = " ".join(part.split())
        if not part:
            continue
        for pattern, name in patterns:
            if pattern.fullmatch(part):
                return name
    return None


DEADLINE: list[float] = []  # the end of this call's budget, set once by `main`
FOUND: list[Path] = []  # the project `main` found; empty before it is known (today's folder)


def left() -> float:
    """The seconds of the hook's budget left (brief #2608 answer 1 (a))."""
    return (DEADLINE[0] if DEADLINE else monotonic() + HOOK_SECONDS) - monotonic()


def project_root(start: Path) -> Path:
    """The git top level of `start`, as `kit_root.project_root` (SPEC-0071 rule 2)."""
    try:
        out = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
            ["git", "rev-parse", "--show-toplevel"],
            cwd=start,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=max(left(), 0.01),  # brief #2608: it counts against the budget
        )
    except (OSError, subprocess.TimeoutExpired):
        return start
    top = out.stdout.strip()
    return Path(top) if out.returncode == 0 and top else start


def project_runs_own(root: Path, guard: str) -> bool:
    """True when the project's own `.claude/settings.json` runs `guard` (the installed layout)."""
    path = root / "agk.toml"
    if not path.is_file():
        return True  # not an agk project: the plugin adds no guard of its own
    if remote():
        return False  # a cloud session loads no project settings (brief #2490 answer 3)
    if guard in JOB_GUARDS and job():
        return False  # a job can edit the project's copy (brief #2551 answer 3)
    try:
        kit = tomllib.loads(path.read_text(encoding="utf-8")).get("kit", {})
        clean = isinstance(kit, dict) and kit.get("layout") == "plugin"
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        clean = False  # unreadable: the own copy below decides
    return not clean and (root / ".claude" / "hooks" / guard).is_file()


def agent_guard(agent: str, root: Path) -> tuple[str, ...] | None:
    """The guard of a role in any spelling (`agk:conductor`, `conductor`). A bare name is the
    project's own agent when its file exists, whose frontmatter hook runs the guard already."""
    role = agent.rsplit(":", 1)[-1]
    if role not in ROLE_GUARDS:
        return None
    own = (root / ".claude" / "agents" / f"{role}.md").is_file()
    # the cloud loads no frontmatter hook, and a job can edit the project's copy (brief #2551)
    if ":" not in agent and own and not job():
        return None
    return ROLE_GUARDS[role]


def plan(event: str, payload: dict, root: Path) -> list[tuple[str, ...]]:
    """The guards to run, in order, each as (file, *arguments)."""
    if event == "stop":
        return [] if project_runs_own(root, "stop_check.py") else [("stop_check.py",)]
    runs = [] if project_runs_own(root, "data_guard.py") else [("data_guard.py",)]
    tool_name = str(payload.get("tool_name") or "").casefold()
    if tool_name in FLOOR_TOOLS and not project_runs_own(root, "relay_guard.py"):  # brief #2354
        runs.append(("relay_guard.py",))
    tool = str(payload.get("tool_name") or "")
    if not (tool in AGENT_TOOLS or tool.casefold() == "powershell"):  # brief #1763
        return runs
    agent = agent_guard(str(payload.get("agent_type") or ""), root)
    if agent:
        runs.append(agent)
    for role in roles(payload)[1 if agent_role(payload) else 0 :]:  # AGK_AGENT, brief #2490
        guard = ROLE_GUARDS.get(role)  # `builder` runs no role guard
        if guard and guard not in runs:
            runs.append(guard)
    return runs


def answers():
    """The plugin's own `permission_answer.py`, as a module."""
    path = HOOKS / "permission_answer.py"
    spec = importlib.util.spec_from_file_location("permission_answer", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def own_rules(payload: dict) -> bool:
    """True when the call edits a file that holds the session's rules (brief #2551 answer 3)."""
    if str(payload.get("tool_name") or "") not in AGENT_TOOLS - {"Bash", "PowerShell"}:
        return False
    module = answers()
    found = module.edited(payload)
    return found is not None and module.rule_file(found[0])


def read_nudge(payload: dict, root: Path) -> str | None:
    """The nudge's hook output for this call, or None; it fails open (brief #2326 build (b))."""
    if project_runs_own(root, "read_nudge.py"):
        return None
    try:
        spec = importlib.util.spec_from_file_location("read_nudge", HOOKS / "read_nudge.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        line = module.nudge(payload, root, os.environ.get("AGK_KIND"))
        return module.output(line) if line else None
    except (Exception, SystemExit):  # noqa: BLE001 - fails open: it never denies
        return None


def refuse(reason: str) -> int:
    """A PreToolUse denial with its reason."""
    out = {"hookEventName": "PreToolUse", "permissionDecision": "deny"}
    print(json.dumps({"hookSpecificOutput": {**out, "permissionDecisionReason": reason}}))
    return 0


def keep(payload: object, cause: str) -> bool:
    """Brief #2608 answer 1 (c): the denial is one line of the refusal log (ADR-0593), its cause
    the reason; a log that cannot be written, or no kit scripts beside the hook, changes nothing.
    Once the project is found (`FOUND`), the line goes to that project's log: in a cloud workspace
    the session's folder is no clone, and `AGK_PROJECT` may name another clone than `cwd`."""
    try:
        if FOUND:
            os.environ["CLAUDE_PROJECT_DIR"] = str(FOUND[0])  # the log writer reads it first
        sys.path.insert(0, str(SCRIPTS))
        import guard_logs  # noqa: PLC0415 - the kit's own folder, only when something is denied

        named = agent_role(payload) if isinstance(payload, dict) else None
        own = os.environ.get("AGK_AGENT") or ""
        role = named or (own if own in ROLES else "unknown")
        return guard_logs.record_refusal(payload, "plugin hooks", cause, role)
    except Exception:  # noqa: BLE001 - keeping the line never changes the decision
        return False


def deny(event: str, payload: object, cause: str) -> int:
    """The fixed line naming its cause, never a path, command or guard message (brief #2608): a
    PreToolUse denial, or a blocked stop (once, as `stop_check.py`); each one is kept."""
    line = DENY.format(cause if CAUSE.fullmatch(cause) else "hook input")
    if event == "pre":
        keep(payload, cause)
        return refuse(line)
    if not (isinstance(payload, dict) and payload.get("stop_hook_active")):
        keep(payload, cause)
        print(json.dumps({"decision": "block", "reason": line}))
    return 0


def name_roles(out: bytes, both: str) -> bytes:
    """A guard's refusal with the two roles of a mismatch appended (brief #2490 answer 1)."""
    if not both:
        return out
    try:
        data = json.loads(out.decode("utf-8"))
        data["hookSpecificOutput"]["permissionDecisionReason"] += both
    except (ValueError, KeyError, TypeError):
        return out
    return (json.dumps(data) + "\n").encode("utf-8")


def main(argv: list[str]) -> int:
    DEADLINE[:] = [monotonic() + HOOK_SECONDS]  # brief #2608 answer 1 (a): from the start
    FOUND.clear()
    event = argv[0] if argv else ""
    raw = sys.stdin.buffer.read()
    if event == "permission":  # brief #2551: never an allow, and never a refusal, on an error
        try:
            return answers().answer(raw)
        except (Exception, SystemExit):  # noqa: BLE001 - the prompt stands
            return 0
    payload = None
    try:
        payload = json.loads(raw.decode("utf-8"))
        if event not in ("pre", "stop") or not isinstance(payload, dict):
            raise ValueError("input")
        start = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or ".")
        try:
            held = roles(payload)
            root = find_project(start, bool(held))  # any role, the builder too
            FOUND[:] = [root]  # a denial from here on is kept in this project's log
        except Setting as refused:
            return refuse(str(refused)) if event == "pre" else 0
        if event == "pre" and canary(payload):  # brief #2490 answer 4: the one-call proof
            where = str(root) if (root / "agk.toml").is_file() else "none"
            return refuse(f"guard active: {' and '.join(held) or 'none'}, project {where}")
        if event == "pre" and job() and (root / "agk.toml").is_file() and own_rules(payload):
            return refuse(RULES_REFUSED)
        if event == "pre" and str(payload.get("tool_name") or "").casefold() in FLOOR_TOOLS:
            cloud = remote() and (root / "agk.toml").is_file()  # brief #2490 answer 3
            refused = floor(payload) if clean_layout(root) or cloud else None  # brief #2218
            if refused:
                return refuse(REFUSED.format(refused))
        runs = plan(event, payload, root)
    except Unreadable as unreadable:
        return deny(event if event == "stop" else "pre", payload, UNREADABLE[str(unreadable)])
    except (ValueError, UnicodeDecodeError, OSError):
        return deny(event if event == "stop" else "pre", payload, "hook input")
    both = f" (roles: agent {held[0]}, AGK_AGENT {held[1]})" if len(held) == 2 else ""
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(root)}  # each guard sees the top level
    for guard, *args in runs:
        script = HOOKS / guard
        if not script.is_file():
            return deny(event, payload, f"{guard} missing")
        seconds = left() if event == "pre" else None  # the Stop event: no limit, as today
        if seconds is not None and seconds < LEAST_SECONDS:
            return deny(event, payload, f"{guard} timeout")  # brief #2608: not started at all
        try:
            proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
                [sys.executable, str(script), *args],
                input=raw,
                capture_output=True,
                env=env,
                timeout=seconds,
            )
        except subprocess.TimeoutExpired:
            return deny(event, payload, f"{guard} timeout")
        except OSError:
            return deny(event, payload, f"{guard} crash")
        if proc.returncode != 0:  # a crash: its message may name a path, so it is not passed on
            return deny(event, payload, f"{guard} crash")
        if proc.stdout.strip():  # a refusal: passed back unchanged, naming both roles if two
            sys.stdout.buffer.write(name_roles(proc.stdout, both))
            return 0
        sys.stderr.buffer.write(proc.stderr)
    if event == "pre" and (added := read_nudge(payload, root)):
        print(added)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
