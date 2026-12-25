# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""`launch.py prompts`: the prompts of a confirmed plan, and the adapter that starts the sessions.

    python3 launch.py prompts --plan FILE|- [--resume] [--adapter COMMAND]

Brief 247 build (b); SPEC-0034 rule 16. `FILE` is the plan that `session.py plan --json` printed
(`-` reads standard input). The script prints one ready-to-paste prompt for each session to start,
separated by a line of dashes. With `--adapter COMMAND` it calls that command once for each session
instead, with the prompt on its standard input and the session and the brief in the environment
(`AGK_SESSION`, `AGK_BRIEF` and, for a brief built in parts, `AGK_BUILD`); the command is split
into words and run without a shell. It starts nothing on its own: the person confirms the plan
first (the skill asks), it creates no recurring task, holds no credential and makes no network
call. What an adapter prints is its own and is never echoed. The title of a brief is data written
in an issue and is never put in a prompt: the session reads the brief itself.

Brief 331 (ADR-0190): a plan whose `start` list is longer than its `capacity.slots`, or that names
one brief (with its build) or one session twice, is refused before anything is printed or started;
a failing adapter is reported once, with a `not started:` line for each session after it, and
never called again. With `--adapter` a plan without a valid `capacity.slots` starts nothing, and
no run starts or prints more than `[flow] max_builders` (3 by default) of the folder it runs in;
each session past it gets a `not started:` line. `launch_settings` reads `auto_start` and
`launch_adapter` of the `[flow]` table of agk.toml, in the checkout or at a commit. Brief #2548
(ADR-1036): `start_settings` gives `auto_start` with `start_adapter`, the adapter read where the
supervisor reads it (`adapter_of`: `[autopilot] adapter` when that table exists, else `[flow]
launch_adapter`), the two settings by which the conductor's review pass starts the planned
sessions itself (its guard reads them through this function, in the checkout and on the default
branch).

Brief 402 (ADR-0219): with `--resume` it reads the plan's list `running` instead of `start`, one
entry per session that holds work (a live take or an open builder pull request: `session`,
`brief`, and optionally `build`, `pull_request` and `author`), and prints for each one a prompt of
one line that starts `You are session <id>`, names its brief and pull request, and tells it to run
`session.py queue --role builder --author <login>` and `session.py inbox --session <id>` first
(session rule 11), then carry on from GitHub alone. No running session prints nothing (exit 0).
With `--adapter` the adapter is called once per running session, as for a start; `max_builders`
still caps the run, and `capacity.slots` is not required (the running sessions hold their slots).

Brief 612 (ADR-0298): with `[flow] min_free_memory_mb` set (a whole number of MiB, 1 or more),
`--adapter`, starting or resuming, first reads the machine's free memory with
`common.available_memory` (standard library, no network). Below the floor it starts nothing,
prints `launch: not started: free memory below [flow] min_free_memory_mb` and exits 1; when the
memory cannot be read it prints one note naming the setting and starts as before. Unset, the
memory is not read. Printing the prompts starts nothing, so the floor does not apply there.

Brief 709 (SPEC-0045 rules 5 to 7, ADR-0289): each entry's `kind` (`design`, `build` or `small`,
which `session.py plan --json` writes from the brief; a running entry may also be `mechanical`;
none is `design`, the highest) is mapped by `config.model_settings` to a tier and an effort, which
every prompt names with the tier's model name from `[models.names]` when the project has one, and
the adapter gets as `AGK_KIND`, `AGK_TIER`, `AGK_EFFORT` and `AGK_MODEL`. A `small` or `mechanical`
prompt names the lean reading list instead of today's line. A running entry's `escalated_from`
(the tier it stopped on, never `strongest`) resumes it one tier up, at least at `build`'s effort.

Brief #1322 (SPEC-0059 rule 2, ADR-0559): `role --role steward|conductor --session ID [--adapter
COMMAND]` starts one role session: the steward (the conductor's start when a question waits) or the
conductor (the steward's start when the plan is ready). It prints the role's prompt, or with
`--adapter` calls the adapter once as above, with `AGK_SESSION`, `AGK_ROLE`, `AGK_AGENT`, the
`design` kind, tier and effort, and no `AGK_BRIEF`. A start that the adapter or the memory floor
refuses prints `stuck: <role> <session> not started (<why>)`, never silent (exit 1).

Brief #1355 (ADR-0568): both adapters write `<worktree>/.agk-session-pid` (`session=`, `pid=`,
`started_utc=`, `brief=`) before the session's first turn, beside the exit file. Before each
adapter call a session whose record shows a live process is refused, naming the session and never
a path: `launch: not started: session <name> is still running (one session per name)` (exit 1).
`read_record`, `exited`, `process_alive` and `stop_tree` are the watchdog's reads of that record.

Brief #1386 (SPEC-0064 rule 3, ADR-0584): each adapter call also gets `AGK_JOB_KIND` (`build` for a
start, `fix` for a resume of a pull request, `build` for one without, the role for `role`),
`AGK_ITEM` (`#<brief or pull request>`, empty for a role) and `AGK_HEAD` (empty until a supervisor
knows it), which the adapters add to the record as `kind=`, `item=` and `head=`; `read_record`
reads them, leaving out a field that is absent or not of its form.

SPEC-0066 rule 5 (brief #1582, ADR-0662): every adapter call also gets `AGK_AGENT`, the agent the
adapters pass as `--agent`: `builder` for `start_with`'s builder and fix jobs, the role for `role`.
`ROLE_PROMPT` says which agent the session runs as; it no longer asks it to start itself.

Brief #1387 (ADR-0585): the supervisor's pass calls `role_main` with its checkout and
`AGK_STEWARD_START=conductor`, which the adapter gets and the prompt names: answer from evidence
only, relay nothing and approve nothing.

Brief #1388 (SPEC-0064 rules 3 and 5, ADR-0588): each adapter call also gets `AGK_SHOW_JOBS`
(`true` or `false`), from `show_jobs` of the `[autopilot]` table (false when unset); both adapters
run a job in the background with its log, and only with `true` show it in a tab that closes when it
ends. A value of another kind is refused naming the setting.

Brief #2433 (SPEC-0053 rules 5 to 8, ADR-0344): `prompts --resume` and `role` take
`--fallback SESSION=LABEL`, the label that failed, once per session. That session starts on
`config.next_provider` of its own tier (the escalated tier when `escalated_from` is set), the label
`session.py fallback` prints: its kind line names that model and the `Fallback:` sentence, and the
adapter gets it as `AGK_MODEL` with `AGK_FALLBACK=1`. With no provider left it is not started
(`not started: <session> no provider left: <kind> <tier>`, exit 1) and the others start as before.
A pair for no running session, a malformed pair, a second pair for one session and a label outside
the tier's list are refused naming `--fallback`, never the value. Without it nothing changes.

Brief #2492 (SPEC-0064 rule 2, amendment 327, ADR-1027): on a Windows laptop with WSL 2 a
supervisor runs on each side. `supervisor_side` is `wsl` under WSL, `windows` on win32, else None;
`autopilot_adapter` and `side_adapter` read that side's `[autopilot] adapter_<side>`, else
`adapter`. `side_pass` is the start of each pass: it writes this side's heartbeat to
`supervisor-<owner>-<repo>.json` in the shared folder (`shared_folder`, the Windows user's local
application folder, `agk`), mirrors this side's live job records to
`jobs-<owner>-<repo>-<side>.json` there, and tells a standby to start nothing while `[autopilot]
primary` passed within three intervals. `other_side_jobs` reads the other side's mirror, so
`conductor_gate` and `start_with` refuse a second conductor or a second session of a name across
both sides.

Brief #2628 (ADR-1070): before each adapter call, `start_with` moves the ended builder's own draft
files (`LEFTOVERS`: `.pr-body-*.md`, `.pr-title-*.txt`, `.pr-report-*.md`, `.pr-summary-*.md`,
`.report-*.md`, `.question-*.md`, `.summary-*.md` at the top level of its reused folder
`agk-<session>`) to a new folder `<git dir>/agk/leftovers/<session>/<UTC second>`, only when they
are that folder's only changes, and names the kept folder in the prompt, so a new brief's start in
a reused folder passes the adapters' clean-folder check, which is unchanged. Any other change moves
nothing and the adapter refuses as before; a session with a live process is never touched.
"""

from __future__ import annotations

import fnmatch
import json
import os
import re
import shlex
import shutil
import signal
import subprocess  # nosec B404 - fixed argument lists, no shell
import sys
import tomllib
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import common
from common import (
    CheckError,
    available_memory,
    conductor_lease_held,
    conductor_refusal,
    installed_version,
    option_pairs,
    utf8_output,
)

import config

NAME = "launch"
USAGE = (
    "usage: launch.py prompts --plan FILE|- [--resume [--fallback SESSION=LABEL ...]]"
    " [--adapter COMMAND | --job]"
)
SEPARATOR = "-" * 72
SESSION_ID = re.compile(r"[A-Za-z0-9._-]+")
LOGIN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,38}")  # a GitHub login, managed ones too (ADR-0563)

FULL_READING = "Read CLAUDE.md and config/session-rules.md first and follow them in full."
LEAN_READING = (
    "Read only CLAUDE.md, constitution/principles.md, config/core-rules.md, the brief or the "
    "follow-up message and the files they name (a lean session, SPEC-0045 rule 7); still run "
    "`doctor.py --paused` (session rule 33) and `prepush.py` (session rule 31) as they say."
)
KINDS = ("design", "build", "small")  # a brief's kinds (rule 4); `mechanical` is a follow-up's
FOLLOW_UP_KINDS = (*KINDS, "mechanical")
LEAN_KINDS = ("small", "mechanical")
# Recaps off for agent sessions (brief #1310 answer 4, ADR-0554; verify: the runtime's variable)
QUIET = {"CLAUDE_CODE_ENABLE_AWAY_SUMMARY": "0"}
BUILDER_AGENT = "builder"  # `.claude/agents/builder.md`: every builder start (ADR-0662)
TIERS = config.MODEL_TIERS  # strongest first
EFFORTS = config.MODEL_EFFORTS  # lowest first
KIND_LINE = "Kind: {kind}; tier: {tier}; effort: {effort}{model}. {stop}"
STOP_BELOW = (
    "You run below `strongest`: when the same check fails in two runs in a row, a conflict cannot "
    "be resolved or a change would touch a protected class the brief's `Touches:` does not name, "
    "stop, push nothing more and post `Report: <head> escalate <reason>` (session rule 21)."
)
STOP_TOP = "You never escalate: when blocked, ask with `Question:` (session rule 21)."
FALLBACK_LINE = (  # brief #2433 answer 2, SPEC-0053 rule 6
    "You run on a fallback provider: every `Report:` you post carries the line "
    "`Fallback: <kind> <tier> <label>` (session rule 17)."
)
FALLBACK_REFUSED = "a fallback is refused (option --fallback)"
NONE_LEFT = "not started: {session} no provider left: {kind} {tier}"
Run = tuple[str, str, str, str | None]  # kind, tier, effort, the project's model name or None
DESIGN: Run = (
    "design",
    config.MODEL_DEFAULTS["design"][0],
    config.MODEL_DEFAULTS["design"][1],
    None,
)

PROMPT = """\
You are session {session}, a builder of this repository. You work through pull requests only.
{reading}
Your work is {work}: take it with
    python3 scripts/agk/session.py claim --session {session} --brief {brief}{flag}
If that prints a skip, stop and say why. Otherwise read the brief on GitHub (its issue), build it
from a fresh origin/<default branch> on its own branch, and open one pull request. Its body names
the brief with `Brief: #{brief}`{build_line};
the pull request that finishes the brief (its only one, or the one
of its last build) also carries `Finishes: #{brief}`, so the brief closes when it merges. When your
work is done, run
    python3 scripts/agk/session.py after --session {session}
and do what it says. Report on your pull request; ask on it; never merge.
{kind_line}
"""


RESUME = (
    "You are session {session}, a builder of this repository, and you resume your work: {work}, "
    "{where}. {reading} Then run "
    "`python3 scripts/agk/session.py queue --role builder{author}; "
    "python3 scripts/agk/session.py inbox --session {session}` (session rule 11) and carry on "
    "from what they and GitHub show: {carry} {kind_line} When your work is done, run "
    "`python3 scripts/agk/session.py after --session {session}` and do what it says. "
    "Report on your pull request; ask on it; never merge.\n"
)
CARRY_PR = (
    "run `python3 scripts/agk/session.py resume --pr {pr}` and continue from its `next:` step on "
    "the same branch and the same pull request (session rule 9); never open a second one."
)
FIX_JOB = (  # brief #1389 (ADR-0586): the supervisor's next job of a pull request
    "This is one short job (SPEC-0064 rule 4): resume from the working summary, the newest "
    "verdict and the diff it names, do only the step its event asks (a fix list, a merge of main "
    "or a conflict, a red check, an answer), push, refresh the working summary with its fixed "
    "sections, post your `Report:` and end; never run `session.py watch` and never wait: the "
    "supervisor starts the next job on its event.\n"
)
BUILD_JOB = (  # brief #2057 (ADR-0855): every build start the kit makes says it is one job
    "This is one short job (SPEC-0064 rule 4): take the brief, build it to tests green and ready "
    "for review, push, refresh the working summary with its fixed sections, post your `Report:` "
    "and end; never run `session.py watch` and never wait: the supervisor starts the next job on "
    "its event.\n"
)
JOB_TEXTS = {"build": BUILD_JOB, "fix": FIX_JOB}


def with_job(prompt: str, kind: str) -> str:
    """PROMPT with the job line of KIND added once; a kind with no line is left as it is."""
    text = JOB_TEXTS.get(kind)
    return prompt if text is None or text in prompt else prompt + text


def job_text(prompt: str, kind: str, item: int) -> str:
    """The `--job` text of a start with no adapter: the job first, as the environment would say."""
    head = f"Job: {kind} #{item} (AGK_JOB_KIND {kind}, AGK_ITEM #{item})\n"
    return head + with_job(prompt, kind)


CARRY_TAKE = (
    "the brief is already yours, so do not take it again; read it on GitHub, build it from a "
    "fresh origin/<default branch> on its own branch and open one pull request that names it "
    "with `Brief: #{brief}`{build_line}."
)
BUILD_LINE = " and the build with one line `Build: ({build})`"  # brief #2448 answer 2


def read_plan(source: str) -> dict:
    try:
        text = (
            sys.stdin.buffer.read().decode("utf-8")
            if source == "-"
            else Path(source).read_text(encoding="utf-8")
        )
        plan = json.loads(text)
    except (OSError, UnicodeDecodeError, ValueError):
        raise CheckError("the plan cannot be read as JSON (option --plan)") from None
    if not isinstance(plan, dict) or not isinstance(plan.get("start"), list):
        raise CheckError("the plan has no list `start` (field start)")
    return plan


BRANCH = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]*")  # a branch name git reads as nothing else
MAX_BUILDERS = 3  # the default of `[flow] max_builders`, as `session.py` reads it


def flow_of(text: str | None) -> dict:
    """The `[flow]` table of an agk.toml text ({} when there is no file or no table)."""
    if text is None:
        return {}
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        raise CheckError("agk.toml cannot be read") from None
    table = data.get("flow", {})
    return table if isinstance(table, dict) else {}


def checkout_text(root: Path) -> str | None:
    try:
        return (Path(root) / "agk.toml").read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError):
        raise CheckError("agk.toml cannot be read") from None


def text_at(root: Path, ref: str) -> str | None:
    """agk.toml as it stands at REF (None when REF has none); a REF git cannot read is refused."""
    found = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "rev-parse", "--verify", "-q", f"{ref}^{{commit}}"],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if found.returncode != 0:
        raise CheckError("the default branch cannot be read (setting default_branch)")
    shown = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "show", f"{found.stdout.strip()}:agk.toml"],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return shown.stdout if shown.returncode == 0 else None


def launch_settings(root: Path, ref: str | None = None) -> tuple[bool, str | None]:
    """(`auto_start`, `launch_adapter`) of the `[flow]` table of agk.toml, in the checkout or, with
    REF, as it stands at that commit: off and none when unset (an empty `launch_adapter` is unset);
    a value of the wrong kind is refused naming the setting, never the value."""
    return flow_values(flow_of(checkout_text(root) if ref is None else text_at(root, ref)))


def flow_values(table: dict) -> tuple[bool, str | None]:
    """(`auto_start`, `launch_adapter`) of a `[flow]` TABLE as read, refused as `launch_settings`
    says: the one place that reads the old key (brief #2548)."""
    auto = table.get("auto_start", False)
    if not isinstance(auto, bool):
        raise CheckError("auto_start of the flow table must be true or false")
    adapter = table.get("launch_adapter")
    if adapter == "":  # "" is unset, as `unused_code = ""` is off
        adapter = None
    if adapter is not None and (not isinstance(adapter, str) or not adapter.strip()):
        raise CheckError("launch_adapter of the flow table must be a command (a non-empty string)")
    return auto, adapter


def settings_at(root: Path, ref: str | None = None) -> dict:
    """The settings as written in the checkout (agk.toml, else `[tool.agk]`) or, with REF, agk.toml
    at that commit ({} when it has none); a file that cannot be read is refused."""
    try:
        if ref is None:
            return common.settings_file(Path(root))
        text = text_at(root, ref)
        return {} if text is None else tomllib.loads(text)
    except (OSError, UnicodeDecodeError, ValueError):
        raise CheckError("agk.toml cannot be read") from None


def adapter_of(source: dict, side: str | None = "") -> tuple[str | None, str]:
    """(the session adapter of the settings SOURCE, the setting it is read from), the one rule
    (brief #1480, ADR-0628; brief #2492; brief #2548): with an `[autopilot]` table its `adapter`
    (`autopilot.adapter`), on a side of a laptop with WSL the side's own adapter first, and never
    `[flow] launch_adapter`; without one that old key (`flow.launch_adapter`, Q-C3-1). SIDE ""
    reads this machine's side. A refused value names the setting, never the value."""
    if "autopilot" not in source:
        flow = source.get("flow")
        return flow_values(flow if isinstance(flow, dict) else {})[1], "flow.launch_adapter"
    found = config.autopilot_of(source)
    side = supervisor_side() if side == "" else side
    table = source["autopilot"]
    if side is not None and any(k in table for k in SIDE_KEYS):
        return found[f"adapter_{side}"] or found["adapter"], f"autopilot.adapter_{side}"
    return found["adapter"], "autopilot.adapter"


def autopilot_adapter(root: Path, side: str | None = "") -> tuple[str | None, str]:
    """(the adapter the autopilot starts jobs with, the setting it is read from), by `adapter_of`
    in the checkout."""
    return adapter_of(settings_at(root), side)


def start_adapter(root: Path, ref: str | None = None, side: str | None = "") -> str | None:
    """The adapter the conductor's start runs, read where the supervisor reads it (`adapter_of`),
    in the checkout or, with REF, at that commit (brief #2548, ADR-1036)."""
    return adapter_of(settings_at(root, ref), side)[0]


def start_settings(root: Path, ref: str | None = None) -> tuple[bool, str | None, str]:
    """(`auto_start` of `[flow]`, read as before, the start adapter, the setting it is read from),
    in the checkout or at REF: what the conductor's guard and its starts compare in the checkout
    and on the default branch, so an `[autopilot]` table in one place only never agrees (brief
    #2548 answer 5)."""
    adapter, setting = adapter_of(settings_at(root, ref))
    return launch_settings(root, ref)[0], adapter, setting


# --- two sides of one laptop (brief #2492, SPEC-0064 rule 2, amendment 327, ADR-1027) --------

PROC_VERSION = Path("/proc/version")  # names Microsoft inside WSL `(verify)`
SIDE_WAIT = 3  # intervals: a standby works once the primary's heartbeat is older (Q-2492-1)
SIDE_KEYS = ("adapter_windows", "adapter_wsl", "primary")
OTHER_SIDE = {"wsl": "windows", "windows": "wsl"}
STILL_RUNNING_THERE = (
    "launch: not started: session {name} is still running on the {side} side (one session per name)"
)


def supervisor_side(env=None, platform: str | None = None, version: Path | None = None):
    """`wsl` under WSL (`WSL_DISTRO_NAME` set, or `/proc/version` names Microsoft), `windows` on
    win32, else None: Linux and macOS have no side and read `adapter` alone."""
    env = os.environ if env is None else env
    platform = platform or sys.platform
    if platform == "win32":
        return "windows"
    if platform != "linux":
        return None
    if str(env.get("WSL_DISTRO_NAME", "")).strip():
        return "wsl"
    try:
        text = (version or PROC_VERSION).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    return "wsl" if "microsoft" in text.lower() else None


def side_adapter(root: Path, side: str | None = "") -> tuple[str | None, str | None]:
    """(this side's adapter, `autopilot.adapter_<side>`) when the `[autopilot]` table sets any of
    `adapter_windows`, `adapter_wsl` or `primary` and this machine has a side: the side's own
    adapter, else `adapter`, else None. (None, None) otherwise, where today's reading holds. SIDE
    "" reads this machine's side."""
    side = supervisor_side() if side == "" else side
    if side is None:
        return None, None
    try:
        source = settings_at(root)
    except CheckError:
        return None, None
    table = source.get("autopilot")
    if not isinstance(table, dict) or not any(k in table for k in SIDE_KEYS):
        return None, None
    return adapter_of(source, side)


SHARED: dict = {}  # the shared folder, read once a process


def shared_folder(side: str | None = "") -> Path | None:
    """`agk` in the Windows user's local application folder, which both sides reach (Q-2492-2):
    `%LOCALAPPDATA%` on Windows; inside WSL the same folder through `cmd.exe` and `wslpath`
    `(verify: the interop path when Windows drives are mounted elsewhere)`. None when it cannot be
    read."""
    side = supervisor_side() if side == "" else side
    if side in SHARED:
        return SHARED[side]
    found = None
    if side == "windows" and os.environ.get("LOCALAPPDATA"):
        found = Path(os.environ["LOCALAPPDATA"]) / "agk"
    elif side == "wsl":
        try:
            shown = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
                ["cmd.exe", "/c", "echo %LOCALAPPDATA%"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20,
            )  # fmt: skip
            folder = shown.stdout.strip()
            path = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
                ["wslpath", "-u", folder],
                capture_output=True, text=True, encoding="utf-8", timeout=20,
            )  # fmt: skip
            if shown.returncode == 0 and path.returncode == 0 and path.stdout.strip():
                found = Path(path.stdout.strip()) / "agk"
        except (OSError, subprocess.SubprocessError):
            found = None
    SHARED[side] = found
    return found


def slug_of(repo: str) -> str:
    return repo.replace("/", "-")


def read_json(path: Path) -> dict | None:
    """The saved object, {} when the file is absent, None when it cannot be read."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def write_json(path: Path, data: dict) -> bool:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(f"{path.name}.{os.getpid()}.part")
        part.write_text(json.dumps(data, sort_keys=True), encoding="utf-8")
        os.replace(part, path)
    except OSError:
        return False
    return True


def stamp_utc(when: datetime) -> str:
    return when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def side_turn(
    primary: str | None, side: str | None, beats: dict | None, interval: int, now: datetime,
    running: int = 0,
) -> tuple[bool, str | None, str]:  # fmt: skip
    """(this side works, the line it prints, its state) for one pass (brief #2492 answer 2). No
    primary or no side: today's single supervisor. The primary works. The standby starts nothing
    while the primary passed within SIDE_WAIT intervals (a time ahead of now counts as live), nor
    while the heartbeat folder cannot be read; it takes over when the primary is quieter, or after
    one wait when no heartbeat of it was ever read, and yields at its first pass after the primary
    passes again, never stopping a running job."""
    if primary is None or side is None:
        return True, None, "single"
    if side == primary:
        return True, None, "primary"
    if beats is None:
        return False, "standby: the heartbeat folder cannot be read; nothing started", "standby"
    wait = timedelta(minutes=SIDE_WAIT * interval)
    theirs, mine = beats.get(primary) or {}, beats.get(side) or {}
    last = utc_of(theirs.get("utc"))
    if last is None:
        since = utc_of(mine.get("waiting_since"))
        since = now if since is None else since.replace(tzinfo=UTC)
        if now - since < wait:
            return False, f"standby: no heartbeat of {primary} yet; nothing started", "standby"
        return True, f"takeover: {primary} silent since this side's first pass", "takeover"
    quiet = now - last.replace(tzinfo=UTC)
    gone = max(0, int(quiet.total_seconds() // 60))
    if quiet < wait:
        if mine.get("state") == "takeover" and running:
            return False, f"standby: {primary} live; yielding as {running} job(s) end", "takeover"
        return False, f"standby: {primary} live, last pass {gone} min ago", "standby"
    return True, f"takeover: {primary} silent {gone} min", "takeover"


def live_records(root: Path) -> list[dict]:
    """This side's job records whose process is there (rule 3), as saved in the mirror."""
    found = []
    for worktree in sorted(Path(root).resolve().parent.glob("agk-*")):
        record = read_record(worktree)
        if record is None or worktree.name != f"agk-{record['session']}":
            continue
        if exited(worktree, record) or not process_alive(record["pid"]):
            continue
        found.append({k: record.get(k) for k in ("session", "kind", "item", "pid", "started_utc")})
    return found


def side_pass(
    root: Path, repo: str, now: datetime | None = None, spend: int | None = None
) -> tuple[bool, str | None]:
    """The start of a pass on a laptop with two sides (brief #2492 answers 2 and 3): write this
    side's heartbeat and job mirror to the shared folder and say whether this side works. SPEND,
    this side's spend of the UTC day, is saved with the heartbeat so that the other side counts
    one `daily_budget` for the laptop (answer 6); None saves none."""
    now = now or datetime.now(UTC)
    settings = config.autopilot_settings(root)
    side, primary = supervisor_side(), settings["primary"]
    if side is None or primary is None:
        return True, None
    folder = shared_folder(side)
    path = None if folder is None else folder / f"supervisor-{slug_of(repo)}.json"
    beats = None if path is None else read_json(path)
    jobs = live_records(root)
    works, line, state = side_turn(
        primary, side, beats, settings["interval_minutes"], now, len(jobs)
    )
    if folder is None or path is None or beats is None:
        if side == primary:  # the folder unread: the primary still works, and says why
            line = "supervisor: the heartbeat folder cannot be written; working as primary"
        return works, line
    mine = dict(beats.get(side) or {})
    mine.update(side=side, utc=stamp_utc(now), pid=os.getpid(), state=state)
    mine["version"] = installed_version(root) or "unknown"
    if (beats.get(primary) or {}).get("utc"):  # the second fix list, item 1: the wait is kept
        mine.pop("waiting_since", None)  # until a primary heartbeat is read, whatever the state
    else:
        mine.setdefault("waiting_since", stamp_utc(now))
    if spend is None:
        mine.pop("spend", None)
        mine.pop("spend_day", None)
    else:
        mine.update(spend=spend, spend_day=str(now.date()))
    beats[side] = mine
    wrote = write_json(path, beats)
    wrote = write_json(folder / f"jobs-{slug_of(repo)}-{side}.json",
                       {"utc": stamp_utc(now), "jobs": jobs}) and wrote  # fmt: skip
    if not wrote:
        line = (line + "; " if line else "") + "the heartbeat folder cannot be written"
    return works, line


def other_side_jobs(root: Path, repo: str | None = None, now: datetime | None = None) -> list:
    """(side, record) of each job the other side's mirror holds, read only while that mirror was
    written within SIDE_WAIT intervals (a silent side's mirror is stale; the GitHub lease and the
    claim's `started twice` stay the last guard). [] with no side, no primary or no mirror."""
    side = supervisor_side()
    if side is None:
        return []
    try:
        settings = config.autopilot_settings(root)
        if settings["primary"] is None:  # no mirror to read: no git or Windows call (#2554)
            return []
        repo = repo or origin_repo(root)
    except CheckError:
        return []
    folder = shared_folder(side)
    if folder is None or repo is None:
        return []
    there = OTHER_SIDE[side]
    data = read_json(folder / f"jobs-{slug_of(repo)}-{there}.json") or {}
    written = utc_of(data.get("utc"))
    now = now or datetime.now(UTC)
    wait = timedelta(minutes=SIDE_WAIT * settings["interval_minutes"])
    if written is None or now - written.replace(tzinfo=UTC) >= wait:
        return []
    saved = data.get("jobs")
    jobs = saved if isinstance(saved, list) else []
    return [(there, j) for j in jobs if isinstance(j, dict) and SESSION_ID.fullmatch(
        str(j.get("session") or ""))]  # fmt: skip


def other_side_spend(root: Path, day) -> int | None:
    """The other side's spend of DAY as saved with its heartbeat (brief #2492 answer 6): 0 when it
    saved none for that day; None when this machine has no second side or the folder is unread."""
    side = supervisor_side()
    if side is None:
        return None
    try:
        primary = config.autopilot_settings(root)["primary"]
    except CheckError:
        return None
    if primary is None:  # no heartbeat to read: no git or Windows call (#2554)
        return None
    folder, repo = shared_folder(side), origin_repo(root)
    if folder is None or repo is None:
        return None
    beats = read_json(folder / f"supervisor-{slug_of(repo)}.json")
    if beats is None:
        return None
    theirs = beats.get(OTHER_SIDE[side]) or {}
    spend = theirs.get("spend")
    fits = isinstance(spend, int) and not isinstance(spend, bool) and spend >= 0
    return spend if fits and theirs.get("spend_day") == str(day) else 0


def origin_repo(root: Path) -> str | None:
    """`owner/repo` of the remote origin, or None."""
    done = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "-C", str(root), "remote", "get-url", "origin"],
        capture_output=True, text=True, encoding="utf-8",
    )  # fmt: skip
    match = re.search(r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?/?$", done.stdout.strip())
    return match.group(1) if done.returncode == 0 and match else None


def show_jobs(root: Path) -> bool:
    """`[autopilot] show_jobs` of the checkout's agk.toml (false when unset), true or false."""
    text = checkout_text(root)
    try:
        table = tomllib.loads(text).get("autopilot", {}) if text is not None else {}
    except tomllib.TOMLDecodeError:
        raise CheckError("agk.toml cannot be read") from None
    value = table.get("show_jobs", False) if isinstance(table, dict) else False
    if not isinstance(value, bool):
        raise CheckError("show_jobs of the autopilot table must be true or false")
    return value


def default_branch(root: Path) -> str:
    """`default_branch` of the checkout's agk.toml ("main" when unset), a plain branch name."""
    text = checkout_text(root)
    try:
        name = tomllib.loads(text).get("default_branch", "main") if text is not None else "main"
    except tomllib.TOMLDecodeError:
        raise CheckError("agk.toml cannot be read") from None
    if not isinstance(name, str) or not BRANCH.fullmatch(name) or ".." in name:
        raise CheckError("default_branch must be a branch name (setting default_branch)")
    return name


def max_builders(root: Path) -> int:
    """`[flow] max_builders` of the checkout's agk.toml (3 when unset), a whole number 1 or up."""
    value = flow_of(checkout_text(root)).get("max_builders", MAX_BUILDERS)
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise CheckError("max_builders of the flow table must be a whole number, 1 or more")
    return value


MIB = 1024**2
MEMORY_SETTING = "[flow] min_free_memory_mb"


def min_free_memory_mb(root: Path) -> int | None:
    """`[flow] min_free_memory_mb` of the checkout's agk.toml (None when unset), a whole number
    1 or up; any other value is refused naming the setting, never the value."""
    value = flow_of(checkout_text(root)).get("min_free_memory_mb")
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise CheckError("min_free_memory_mb of the flow table must be a whole number, 1 or more")
    return value


def memory_allows(root: Path) -> bool:
    """False, with one line naming the setting, when free memory is below the floor (brief 612);
    True when the floor is unset, met, or the memory cannot be read (then with one note)."""
    floor = min_free_memory_mb(root)
    if floor is None:
        return True
    free = available_memory()
    if free is None:
        print(
            f"launch: note: free memory cannot be read; started without {MEMORY_SETTING}",
            file=sys.stderr,
        )
        return True
    if free < floor * MIB:
        print(f"launch: not started: free memory below {MEMORY_SETTING}", file=sys.stderr)
        return False
    return True


def within_capacity(plan: dict, count: int, required: bool = False) -> None:
    """A plan starts at most `capacity.slots` sessions (brief 331); with an adapter
    (REQUIRED) a plan without a valid `capacity.slots` starts nothing."""
    if "capacity" not in plan and not required:
        return
    capacity = plan.get("capacity")
    slots = capacity.get("slots") if isinstance(capacity, dict) else None
    if isinstance(slots, bool) or not isinstance(slots, int) or slots < 0:
        raise CheckError("the plan's capacity has no valid slots (field capacity)")
    if count > slots:
        raise CheckError("the plan starts more sessions than its slots (field capacity)")


def sessions(plan: dict, what: str = "a session to start") -> list[tuple[str, int, str | None]]:
    found: list[tuple[str, int, str | None]] = []
    for item in plan["start"]:
        name = item.get("session") if isinstance(item, dict) else None
        number = item.get("brief") if isinstance(item, dict) else None
        if not isinstance(name, str) or not SESSION_ID.fullmatch(name):
            raise CheckError(f"{what} has no valid name (field session)")
        if isinstance(number, bool) or not isinstance(number, int) or number < 1:
            raise CheckError(f"{what} has no valid brief number (field brief)")
        build = item.get("build") if "build" in item else None
        if "build" in item and (not isinstance(build, str) or not SESSION_ID.fullmatch(build)):
            raise CheckError(f"{what} has no valid build name (field build)")
        if any(name == other for other, _, _ in found):
            raise CheckError(f"{what} is named twice (field session)")
        if any((number, build) == (n, b) for _, n, b in found):
            raise CheckError("a brief to start is named twice (field brief)")
        found.append((name, number, build))
    return found


Running = tuple[str, int, str | None, int | None, str | None]


def running_sessions(plan: dict) -> list[Running]:
    """(session, brief, build, pull request, author) of each entry of the plan's `running` list,
    in its order; no list (or `null`) is no running session."""
    items = plan.get("running")
    if items is None:
        return []
    if not isinstance(items, list):
        raise CheckError("the plan's running sessions are not a list (field running)")
    found: list[Running] = []
    for item in items:
        if not isinstance(item, dict):
            raise CheckError("a running session has no valid name (field session)")
        name, number, build = sessions({"start": [item]}, "a running session")[0]
        pr = item.get("pull_request")
        if "pull_request" in item and (isinstance(pr, bool) or not isinstance(pr, int) or pr < 1):
            raise CheckError("a running session has no valid pull request (field pull_request)")
        author = item.get("author")
        if "author" in item and (not isinstance(author, str) or not LOGIN.fullmatch(author)):
            raise CheckError("a running session has no valid author (field author)")
        if any(name == other[0] for other in found):
            raise CheckError("a running session is named twice (field session)")
        found.append((name, number, build, pr, author))
    return found


def reading_of(run: Run) -> str:
    return LEAN_READING if run[0] in LEAN_KINDS else FULL_READING


def kind_line(run: Run, fallback: bool = False) -> str:
    kind, tier, effort, model = run
    stop = STOP_TOP if tier == TIERS[0] else STOP_BELOW
    shown = f"; model: {model}" if model else ""
    line = KIND_LINE.format(kind=kind, tier=tier, effort=effort, model=shown, stop=stop)
    return f"{line} {FALLBACK_LINE}" if fallback else line


def fallback_pairs(args: list[str]) -> tuple[list[str], dict[str, str]]:
    """Brief #2433 answer 2: ARGS without its `--fallback SESSION=LABEL` items, and the pairs. A
    pair without a session name or a plain label, or a second one for a session, is refused."""
    rest: list[str] = []
    pairs: dict[str, str] = {}
    items = iter(args)
    for word in items:
        if word != "--fallback":
            rest.append(word)
            continue
        session, sep, label = next(items, "").partition("=")
        if not (sep and SESSION_ID.fullmatch(session) and config.MODEL_LABEL.fullmatch(label)):
            raise CheckError(FALLBACK_REFUSED)
        if session in pairs:
            raise CheckError(FALLBACK_REFUSED)
        pairs[session] = label
    return rest, pairs


def on_fallback(names: list[str], runs: list[Run], pairs: dict[str, str]) -> list[Run | None]:
    """Each run with its next label of the same tier where PAIRS names its session, None when no
    provider is left (SPEC-0053 rules 4 and 7); `session.py fallback` reads the same function."""
    found: list[Run | None] = []
    for name, run in zip(names, runs, strict=True):
        if name not in pairs:
            found.append(run)
            continue
        label = config.next_provider(Path.cwd(), run[1], pairs[name], "--fallback")
        found.append((*run[:3], label) if label else None)
    return found


def runs_of(items: list, kinds: tuple[str, ...], what: str) -> list[Run]:
    """The kind, tier, effort and model name of each entry (brief 709): no kind is `design`; an
    `escalated_from` (running entries only) is one tier up, never below the kind's own tier, at
    least at `build`'s effort; the table and names come from the checkout's agk.toml."""
    settings = config.model_settings(Path.cwd())
    names = config.model_names(Path.cwd())
    found: list[Run] = []
    for item in items:
        kind = item.get("kind", "design")
        if not isinstance(kind, str) or kind not in kinds:
            raise CheckError(f"{what} has no valid kind (field kind)")
        tier, effort = settings[kind]["tier"], settings[kind]["effort"]
        if "escalated_from" in item:
            was = item["escalated_from"]
            if kinds is KINDS or not isinstance(was, str) or was not in TIERS[1:]:
                raise CheckError(f"{what} has no valid escalation (field escalated_from)")
            tier = TIERS[min(TIERS.index(tier), TIERS.index(was) - 1)]
            effort = EFFORTS[max(EFFORTS.index(effort), EFFORTS.index(settings["build"]["effort"]))]
        found.append((kind, tier, effort, names.get(tier)))
    return found


def resume_for(
    session: str,
    brief: int,
    build: str | None,
    pr: int | None,
    author: str | None,
    run: Run = DESIGN,
    fallback: bool = False,
):
    """The one-line prompt that resumes a running session from GitHub alone (brief 402); FALLBACK
    adds the `Fallback:` sentence (brief #2433)."""
    work = f"build ({build}) of brief #{brief}" if build else f"brief #{brief}"
    where = f"pull request #{pr}" if pr else "no pull request yet"
    line = BUILD_LINE.format(build=build) if build else ""
    carry = CARRY_PR.format(pr=pr) if pr else CARRY_TAKE.format(brief=brief, build_line=line)
    return RESUME.format(
        session=session,
        work=work,
        where=where,
        author=f" --author {author}" if author else "",
        carry=carry,
        reading=reading_of(run),
        kind_line=kind_line(run, fallback),
    )


def prompt_for(session: str, brief: int, build: str | None = None, run: Run = DESIGN) -> str:
    work = f"build ({build}) of brief #{brief}" if build else f"brief #{brief}"
    flag = f" --build {build}" if build else ""
    return PROMPT.format(
        session=session,
        brief=brief,
        work=work,
        flag=flag,
        build_line=BUILD_LINE.format(build=build) if build else "",
        reading=reading_of(run),
        kind_line=kind_line(run),
    )


# --- one session per name (brief #1355, ADR-0568) -----------------------------------------

RECORD_FILE = ".agk-session-pid"  # written by the adapter before the first turn; never tracked
EXIT_FILE = ".agk-session-exit"
JOB_KINDS = ("review", "build", "fix", "steward", "conductor")  # SPEC-0064 rule 3
ITEM = re.compile(r"#[1-9]\d*")
HEAD = re.compile(r"[0-9a-f]{7,40}")
STILL_RUNNING = "launch: not started: session {name} is still running (one session per name)"


def worktree_of(root: Path, session: str) -> Path:
    """The adapters' worktree of a session: `agk-<session>` beside the checkout."""
    return Path(root).resolve().parent / f"agk-{session}"


def utc_of(text: object) -> datetime | None:
    try:
        return datetime.strptime(str(text), "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return None


def fields_of(path: Path) -> dict[str, str]:
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError):
        return {}
    return dict(x.strip().split("=", 1) for x in lines if "=" in x)


def read_record(worktree: Path) -> dict | None:
    """The process record of a worktree, or None when there is none or it cannot be read."""
    found = fields_of(Path(worktree) / RECORD_FILE)
    pid, brief = found.get("pid", ""), found.get("brief", "")
    name = found.get("session", "")
    if not (pid.isdigit() and SESSION_ID.fullmatch(name) and utc_of(found.get("started_utc"))):
        return None
    record: dict = {
        "session": name,
        "pid": int(pid),
        "started_utc": found["started_utc"],
        "brief": int(brief) if brief.isdigit() else None,
    }
    # Brief #1386: a job field of its form only, so a #1355 record reads as before.
    if found.get("kind") in JOB_KINDS:
        record["kind"] = found["kind"]
    for key, form in (("item", ITEM), ("head", HEAD)):
        if form.fullmatch(found.get(key, "")):
            record[key] = found[key]
    return record


def exited(worktree: Path, record: dict) -> bool:
    """Whether the exit file is not older than the record: the recorded session ended."""
    ended = utc_of(fields_of(Path(worktree) / EXIT_FILE).get("ended_utc"))
    started = utc_of(record.get("started_utc"))
    return ended is not None and started is not None and ended >= started


def process_alive(pid: int) -> bool:
    """Whether a process of that id exists (verify: an id can be reused after its process ends)."""
    if pid < 1:
        return False
    if sys.platform == "win32":
        done = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
            ["tasklist", "/FI", f"PID eq {pid}", "/NH", "/FO", "CSV"],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )  # fmt: skip
        return f'"{pid}"' in done.stdout
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def has_process(worktree: Path) -> bool:
    """The worktree's record names a process that is there and has not written its exit file."""
    record = read_record(worktree)
    return record is not None and not exited(worktree, record) and process_alive(record["pid"])


WINDOWS_TABLE = (
    "Get-CimInstance Win32_Process | ForEach-Object { '{0} {1} {2}' -f $_.ProcessId, "
    "$_.ParentProcessId, [int64](($_.KernelModeTime + $_.UserModeTime) / 10000000) }"
)


def cpu_seconds(text: str) -> int | None:
    """Whole CPU seconds of `[[dd-]hh:]mm:ss[.cc]` (ps) or of a bare count (Windows)."""
    days, _, clock = text.rpartition("-")
    parts = clock.split(":")
    if (days and not days.isdigit()) or len(parts) > 3:
        return None
    try:
        total = 0.0
        for part in parts:
            total = total * 60 + float(part)
    except ValueError:
        return None
    return int(total) + int(days or 0) * 86400


def process_table(run=subprocess.run, platform: str | None = None) -> dict | None:
    """{pid: (parent pid, CPU seconds)} of every process, or None when it cannot be read (verify:
    `ps -o time=` on POSIX, `Get-CimInstance Win32_Process` through PowerShell on Windows)."""
    if (platform or sys.platform) == "win32":
        words = ["powershell", "-NoProfile", "-Command", WINDOWS_TABLE]
    else:
        words = ["ps", "-A", "-o", "pid=,ppid=,time="]
    try:
        done = run(words, capture_output=True, text=True, encoding="utf-8")
    except OSError:
        return None
    if done.returncode != 0:
        return None
    table = {}
    for line in done.stdout.splitlines():
        parts = line.split()
        cpu = cpu_seconds(parts[2]) if len(parts) == 3 else None
        if cpu is not None and parts[0].isdigit() and parts[1].isdigit():
            table[int(parts[0])] = (int(parts[1]), cpu)
    return table


# --- one conductor per machine (brief #1409, ADR-0592) --------------------------------------

WINDOWS_LINES = (
    "Get-CimInstance Win32_Process | ForEach-Object { '{0} {1} {2}' -f $_.ProcessId, "
    "$_.ParentProcessId, $_.CommandLine }"
)
AGENT_CONDUCTOR = "--agent conductor"


def command_lines(run=subprocess.run, platform: str | None = None):
    """[(pid, parent pid, command line)] of every process, or None when it cannot be read (`ps`
    on POSIX, `Get-CimInstance Win32_Process` on Windows; verify: not run on Windows)."""
    if (platform or sys.platform) == "win32":
        words = ["powershell", "-NoProfile", "-Command", WINDOWS_LINES]
    else:
        words = ["ps", "-A", "-o", "pid=,ppid=,args="]
    try:
        done = run(words, capture_output=True, text=True, encoding="utf-8", check=False)
    except OSError:
        return None
    if done.returncode:
        return None
    table = []
    for line in done.stdout.splitlines():
        parts = line.split(None, 2)
        if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            table.append((int(parts[0]), int(parts[1]), parts[2] if len(parts) > 2 else ""))
    return table


def is_claude(args: str) -> bool:
    """A command line whose program (or first argument) is `claude` or `claude.exe`."""
    names = (re.split(r"[\\/]", w.strip('"'))[-1].lower() for w in args.split()[:2])
    return any(n in ("claude", "claude.exe") for n in names)


def outside_trees(table: list[tuple[int, int, str]], roots: set[int]) -> list[int]:
    """The `claude` processes of TABLE outside the process tree of every pid of ROOTS."""
    parent = {pid: ppid for pid, ppid, _ in table}

    def recorded(pid: int) -> bool:
        seen: set[int] = set()
        while pid not in seen and pid > 1:
            if pid in roots:
                return True
            seen.add(pid)
            pid = parent.get(pid, 0)
        return False

    return [pid for pid, _, args in table if is_claude(args) and not recorded(pid)]


def conductor_record(record: dict) -> bool:
    """A job record of a conductor: kind `conductor`, or, written before the kind, a name with
    `conductor` in it (the extras of brief #1409 carry none)."""
    kind = record.get("kind")
    return kind == "conductor" or (kind is None and "conductor" in record["session"])


def live_conductors(root: Path) -> list[tuple[str, int, Path | None, dict | None]]:
    """(name, pid, worktree, record) of each live conductor of this machine: a job record of a
    conductor beside the checkout whose process is there, then each `claude --agent conductor`
    process outside every recorded tree as `process <pid>`, with no worktree or record."""
    found: list[tuple[str, int, Path | None, dict | None]] = []
    roots: set[int] = set()
    for worktree in sorted(Path(root).resolve().parent.glob("agk-*")):
        record = read_record(worktree)
        if record is None or worktree.name != f"agk-{record['session']}":
            continue
        if exited(worktree, record) or not process_alive(record["pid"]):
            continue
        roots.add(record["pid"])
        if conductor_record(record):
            found.append((record["session"], record["pid"], worktree, record))
    table = command_lines() or []
    outside = set(outside_trees(table, roots))
    found += [
        (f"process {pid}", pid, None, None)
        for pid, _, args in table
        if pid in outside and AGENT_CONDUCTOR in args
    ]
    return found


def tree_cpu(pid: int, table: dict) -> dict[int, int]:
    """{pid: CPU seconds} of PID and every process below it in TABLE."""
    found: dict[int, int] = {}
    todo = [pid]
    while todo:
        current = todo.pop()
        if current in table and current not in found:
            found[current] = table[current][1]
            todo += [p for p, (parent, _) in table.items() if parent == current]
    return found


def stop_tree(pid: int, run=subprocess.run, platform: str | None = None) -> None:
    """Stop the process PID and every process below it, and nothing else (ADR-0568 decision 3)."""
    if (platform or sys.platform) == "win32":
        run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            capture_output=True, text=True, encoding="utf-8",
        )  # fmt: skip
        return
    table = run(
        ["ps", "-A", "-o", "pid=,ppid="], capture_output=True, text=True, encoding="utf-8"
    ).stdout
    children: dict[int, list[int]] = {}
    for line in table.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            children.setdefault(int(parts[1]), []).append(int(parts[0]))
    tree, todo = [], [pid]
    while todo:
        tree.append(todo.pop())
        todo += [c for c in children.get(tree[-1], []) if c not in tree]
    for found in tree:
        try:
            os.kill(found, signal.SIGTERM)
        except OSError:
            continue


def work_text(session: str, brief: int, build: str | None) -> str:
    return f"{session} #{brief}" + (f" build ({build})" if build else "")


def not_started(rest: list[tuple[str, int, str | None]]) -> None:
    """A refused adapter is reported, never retried: name each session it did not start."""
    for session, brief, build in rest:
        print(f"not started: {work_text(session, brief, build)}", file=sys.stderr)


# --- a builder's own leftovers before a start in its reused folder (brief #2628, ADR-1070) ------

LEFTOVERS = (
    ".pr-body-*.md", ".pr-title-*.txt", ".pr-report-*.md", ".pr-summary-*.md", ".report-*.md",
    ".question-*.md", ".summary-*.md",
)  # fmt: skip
LEFTOVERS_KEPT = (
    "\nThe draft files your last job left in its folder were moved to {folder} before this start; "
    "read them there when you need them.\n"
)


def is_leftover(name: str) -> bool:
    """Whether NAME, a path below a builder's worktree, is a draft file the kit's builder writes
    at the folder's top level (`LEFTOVERS`)."""
    return "/" not in name and any(fnmatch.fnmatchcase(name, p) for p in LEFTOVERS)


def folder_changes(worktree: Path) -> list[str] | None:
    """The changes of WORKTREE as the adapters' clean-folder check reads them (`git status
    --porcelain --untracked-files=all`), one line each; None when git cannot read them."""
    try:
        done = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
            ["git", "-C", str(worktree), "status", "--porcelain", "--untracked-files=all"],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )  # fmt: skip
    except OSError:
        return None
    return done.stdout.splitlines() if done.returncode == 0 else None


def leftover_folder(root: Path, name: str) -> Path | None:
    """The kept folder of session NAME's leftovers, `<git dir>/agk/leftovers/<name>` of the
    checkout ROOT: outside every worktree and never tracked; None outside a git checkout."""
    try:
        done = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
            ["git", "-C", str(root), "rev-parse", "--git-dir"],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )  # fmt: skip
    except OSError:
        return None
    found = done.stdout.strip()
    if done.returncode != 0 or not found:
        return None
    base = Path(found) if Path(found).is_absolute() else Path(root) / found
    return base / "agk" / "leftovers" / name


def keep_leftovers(root: Path, worktree: Path, name: str, now: datetime) -> Path | None:
    """Move the builder's own draft files out of its git WORKTREE when they are its only changes,
    into a new folder of `leftover_folder` named by the UTC second (a second move in the same
    second gets `-2`, `-3`, ...); the folder it made, or None when nothing moved. Any other change
    moves nothing: the adapter's check then refuses as before (brief #2628 answers 1 and 2)."""
    if not (Path(worktree) / ".git").exists():
        return None
    lines = folder_changes(worktree)
    base = leftover_folder(root, name) if lines else None
    if not lines or base is None:
        return None
    names = [x[3:] for x in lines if x.startswith("?? ")]
    if len(names) != len(lines) or not all(is_leftover(x) for x in names):
        return None
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    target, count = base / stamp, 1
    while target.exists():
        count += 1
        target = base / f"{stamp}-{count}"
    target.mkdir(parents=True)
    for found in names:
        shutil.move(str(Path(worktree) / found), str(target / found))
    return target


def start_with(
    adapter: str,
    found: list[tuple[str, int, str | None]],
    prompts: list[str] | None = None,
    runs: list[Run] | None = None,
    root: Path | None = None,
    jobs: list[tuple[str, int] | None] | None = None,
    fallbacks: list[bool] | None = None,
) -> int:
    """Call the adapter once for each session; stop at the first one that fails; a session whose
    record shows a live process is refused and the others still start (brief #1355). PROMPTS, when
    given, are the prompts of the sessions in order (the resume prompts of brief 402); RUNS are
    their kinds, tiers, efforts and model names (brief 709), `design` when not given; JOBS are their
    job kinds and items (brief #1386), `build` of the brief when not given; FALLBACKS mark the
    sessions started on a fallback provider, which get `AGK_FALLBACK=1` (brief #2433)."""
    words = shlex.split(adapter)
    if not words:
        raise CheckError("the adapter is empty (option --adapter)")
    refused = 0
    shown = "true" if show_jobs(root or Path.cwd()) else "false"
    fast = config.model_names(root or Path.cwd()).get("fast")  # the reader's model (#2326 (b))
    elsewhere = other_side_jobs(root or Path.cwd())
    for index, (session, brief, build) in enumerate(found):
        if has_process(worktree_of(root or Path.cwd(), session)):
            print(STILL_RUNNING.format(name=session), file=sys.stderr)
            refused = 1
            continue
        there = next((sd for sd, j in elsewhere if j.get("session") == session), None)
        if there is not None:  # brief #2492 answer 3: the other side of this laptop runs it
            print(STILL_RUNNING_THERE.format(name=session, side=there), file=sys.stderr)
            refused = 1
            continue
        here = root or Path.cwd()  # brief #2628: the ended builder's own drafts move aside first
        kept = keep_leftovers(here, worktree_of(here, session), session, datetime.now(UTC))
        env ={**os.environ, **QUIET, "AGK_SESSION": session, "AGK_BRIEF": str(brief)}
        env["AGK_AGENT"] = BUILDER_AGENT  # SPEC-0066 rule 5 (ADR-0662): every start names its agent
        if build:
            env["AGK_BUILD"] = build
        job_kind, item = (jobs[index] if jobs else None) or ("build", brief)
        env.update({"AGK_JOB_KIND": job_kind, "AGK_ITEM": f"#{item}", "AGK_HEAD": ""})
        env["AGK_SHOW_JOBS"] = shown
        run = runs[index] if runs else DESIGN
        kind, tier, effort, model = run
        env.update({"AGK_KIND": kind, "AGK_TIER": tier, "AGK_EFFORT": effort})
        if model:
            env["AGK_MODEL"] = model
        env.pop("AGK_FALLBACK", None)
        if fallbacks and fallbacks[index]:
            env["AGK_FALLBACK"] = "1"
        env.pop("AGK_MODEL_FAST", None)
        if fast:
            env["AGK_MODEL_FAST"] = fast
        text = with_job(
            prompts[index] if prompts else prompt_for(session, brief, build, run), job_kind
        )
        text += LEFTOVERS_KEPT.format(folder=kept) if kept else ""
        try:
            done = subprocess.run(  # nosec B603 - the person's own command, split, no shell
                words,
                input=text,
                text=True,
                encoding="utf-8",
                env=env,
                capture_output=True,
                cwd=root,
            )
        except OSError:
            print(f"FAIL {NAME}: the adapter cannot be run for {session}", file=sys.stderr)
            not_started(found[index + 1 :])
            return 1
        if done.returncode != 0:
            print(f"FAIL {NAME}: the adapter failed for {session}", file=sys.stderr)
            not_started(found[index + 1 :])
            return 1
        print(f"started {work_text(session, brief, build)}")
    return refused


ROLES = ("steward", "conductor")
ROLE_PROMPT = (
    "You are session {session}, the {role} of this repository, running as the `{role}` agent: "
    "the adapter started you as `claude --agent {role}` (SPEC-0066 rule 5). Follow "
    "`.claude/agents/{role}.md`. Read CLAUDE.md, constitution/principles.md and "
    "config/core-rules.md first. {kind_line}\n"
)


CONDUCTOR_NOTE = (  # brief #2439 answer 3 (ADR-1014): every conductor takes the lease first
    "One conductor at a time: first run `python3 scripts/agk/conductor.py lease --take {name}`, "
    "before any other step, and again at each turn; when it is refused, another conductor holds "
    "the lease: release nothing, print "
    "`close-tab: {name}: another conductor holds the lease; this session ends` and end. When "
    "your pass finds nothing to do, run `python3 scripts/agk/conductor.py lease --release {name}` "
    "and end.\n"
)


SUPERVISED = (
    "The supervisor started you (`AGK_STEWARD_START=conductor`, SPEC-0063 rule 4): answer from "
    "evidence only; relay nothing and approve nothing.\n"
)


def role_main(args: list[str], root: Path | None = None, extra: dict | None = None) -> int:
    """`role --role steward|conductor --session ID [--adapter COMMAND] [--fallback SESSION=LABEL]`
    (brief #1322, brief #2433); ROOT and EXTRA (the supervisor's `AGK_STEWARD_START`, brief
    #1387) for a start from a pass."""
    known = {"--role", "--session", "--adapter", "--fallback"}
    opts = dict(option_pairs(args[1:], strict=False))
    if (
        len(args[1:]) % 2
        or len(opts) != len(option_pairs(args[1:], strict=False))
        or not {"--role", "--session"} <= set(opts) <= known
        or opts["--role"] not in ROLES
        or not SESSION_ID.fullmatch(opts["--session"])
    ):
        print("usage: launch.py role --role steward|conductor --session ID [--adapter COMMAND]"
              " [--fallback SESSION=LABEL]", file=sys.stderr)  # fmt: skip
        return 2
    role, session = opts["--role"], opts["--session"]
    here = root or Path.cwd()
    run, model, stuck = DESIGN, None, f"stuck: {role} {session} not started"
    if "--fallback" in opts:
        try:
            _, pairs = fallback_pairs(["--fallback", opts["--fallback"]])
            if set(pairs) != {session}:
                raise CheckError(FALLBACK_REFUSED)
            label = config.next_provider(here, DESIGN[1], pairs[session], "--fallback")
        except CheckError as exc:
            print(f"FAIL {NAME}: {exc}", file=sys.stderr)
            return 2
        if label is None:
            print(f"{stuck} (no provider left: {DESIGN[0]} {DESIGN[1]})")
            return 1
        run, model = (*DESIGN[:3], label), label
    fallback = model is not None
    prompt = ROLE_PROMPT.format(session=session, role=role, kind_line=kind_line(run, fallback))
    prompt += SUPERVISED if (extra or {}).get("AGK_STEWARD_START") == "conductor" else ""
    prompt += CONDUCTOR_NOTE.format(name=session) if role == "conductor" else ""
    if "--adapter" not in opts:
        print(prompt, end="")
        return 0
    words = shlex.split(opts["--adapter"])
    if not words:
        print(f"{stuck} (the adapter is empty)")
        return 1
    try:
        allowed = memory_allows(here)
    except CheckError:
        allowed = False
    if not allowed:
        print(f"{stuck} (setting: flow.min_free_memory_mb)")
        return 1
    if has_process(worktree_of(here, session)):
        print(f"{stuck} (one session per name)")
        return 1
    if role == "conductor":  # brief #1409: one conductor per machine, any name
        if alive := live_conductors(here):
            print(f"{stuck} (conductor {alive[0][0]} is running on this machine)")
            return 1
        if refused := conductor_refusal(here):  # brief #1449: a verdict author's machine only
            print(f"{stuck} ({refused})")
            return 1
        if held := conductor_lease_held(here, session):  # brief #2439 answer 4: any machine
            print(f"{stuck} ({held})")
            return 1
    try:
        shown = "true" if show_jobs(here) else "false"
    except CheckError:
        print(f"{stuck} (setting: autopilot.show_jobs)")
        return 1
    env = {k: v for k, v in os.environ.items() if k not in ("AGK_BRIEF", "AGK_BUILD")}
    env.update(QUIET, AGK_SESSION=session, AGK_ROLE=role, AGK_AGENT=role)
    env.update(AGK_JOB_KIND=role, AGK_ITEM="", AGK_HEAD="", AGK_SHOW_JOBS=shown)
    env.update(AGK_KIND=DESIGN[0], AGK_TIER=DESIGN[1], AGK_EFFORT=DESIGN[2])
    env.pop("AGK_FALLBACK", None)
    if model is not None:
        env.update(AGK_MODEL=model, AGK_FALLBACK="1")
    env.update(extra or {})
    print(common.merge_scratch_rules(here), file=sys.stderr)  # brief #2525: before the adapter
    try:
        done = subprocess.run(  # nosec B603 - the person's own command, split, no shell
            words, input=prompt, text=True, encoding="utf-8", env=env, capture_output=True,
            cwd=here,
        )  # fmt: skip
    except OSError:
        print(f"{stuck} (the adapter cannot be run)")
        return 1
    if done.returncode != 0:
        print(f"{stuck} (the adapter failed)")
        return 1
    print(f"started {role} {session}")
    return 0


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["role"]:
        return role_main(args)
    try:
        args, fallbacks = fallback_pairs(args)
    except CheckError as exc:
        print(f"FAIL {NAME}: {exc}", file=sys.stderr)
        return 2
    resume = args.count("--resume") == 1 and args[:1] == ["prompts"]
    if resume:
        args.remove("--resume")
    job = args.count("--job") == 1 and args[:1] == ["prompts"]  # brief #2057: no adapter
    if job:
        args.remove("--job")
    opts = dict(option_pairs(args[1:], strict=False))
    if (
        args[:1] != ["prompts"]
        or len(args[1:]) % 2
        or "--plan" not in opts
        or not set(opts) <= {"--plan", "--adapter"}
        or len(opts) != len(option_pairs(args[1:], strict=False))
    ):
        print(USAGE, file=sys.stderr)
        return 2
    if job and "--adapter" in opts:
        print(
            f"{USAGE}\nFAIL {NAME}: an adapter start is always a job (option --job)",
            file=sys.stderr,
        )
        return 2
    if resume:
        return resume_main(opts, job, fallbacks)
    if fallbacks:
        print(f"FAIL {NAME}: {FALLBACK_REFUSED}", file=sys.stderr)
        return 2
    try:
        plan = read_plan(opts["--plan"])
        found = sessions(plan)
        within_capacity(plan, len(found), required="--adapter" in opts)
        limit = max_builders(Path.cwd())
        if not found:
            print("no session to start")
            return 0
        runs = runs_of(plan["start"][:limit], KINDS, "a session to start")
        found, beyond = found[:limit], found[limit:]
        if "--adapter" in opts and not memory_allows(Path.cwd()):
            return 1
        if "--adapter" in opts:
            code = start_with(opts["--adapter"], found, runs=runs)
        else:
            texts = [prompt_for(s, b, x, r) for (s, b, x), r in zip(found, runs, strict=True)]
            if job:  # brief #2057: a start with no adapter is told its job as the adapter tells it
                texts = [job_text(t, "build", b) for t, (_, b, _) in zip(texts, found, strict=True)]
            print((SEPARATOR + "\n").join(texts), end="")
            code = 0
    except CheckError as exc:
        print(f"FAIL {NAME}: {exc}", file=sys.stderr)
        return 2
    if code == 0:
        for session, brief, build in beyond:
            print(f"not started: {work_text(session, brief, build)} (max_builders is {limit})")
    return code


def resume_main(opts: dict, job: bool = False, fallbacks: dict[str, str] | None = None) -> int:
    """`prompts --resume`: one resume prompt (or one adapter call) per running session; FALLBACKS
    restart sessions on the next provider of their tier (brief #2433)."""
    pairs = fallbacks or {}
    left: list[str] = []
    try:
        plan = read_plan(opts["--plan"])
        found = running_sessions(plan)
        if set(pairs) - {item[0] for item in found}:
            raise CheckError(FALLBACK_REFUSED)
        limit = max_builders(Path.cwd())
        if not found:
            return 0
        runs = runs_of(plan["running"][:limit], FOLLOW_UP_KINDS, "a running session")
        found, beyond = found[:limit], found[limit:]
        moved = on_fallback([item[0] for item in found], runs, pairs)
        for item, run, new in zip(found, runs, moved, strict=True):
            if new is None:
                left.append(NONE_LEFT.format(session=item[0], kind=run[0], tier=run[1]))
        found, runs = (
            [x for x, new in zip(found, moved, strict=True) if new],
            [new for new in moved if new],
        )
        marks = [item[0] in pairs for item in found]
        prompts = [
            resume_for(*item, run, mark) for item, run, mark in zip(found, runs, marks, strict=True)
        ]
        for line in left:
            print(line, file=sys.stderr)
        if "--adapter" in opts and not memory_allows(Path.cwd()):
            return 1
        if "--adapter" in opts:
            jobs = [("fix", item[3]) if item[3] else None for item in found]
            code = start_with(
                opts["--adapter"], [x[:3] for x in found], prompts, runs, jobs=jobs, fallbacks=marks
            )
        else:
            if job:  # brief #2057: a running session with a pull request is a fix job of it
                kinds = [("fix", x[3]) if x[3] else ("build", x[1]) for x in found]
                prompts = [job_text(p, k, n) for p, (k, n) in zip(prompts, kinds, strict=True)]
            print((SEPARATOR + "\n").join(prompts), end="")
            code = 0
    except CheckError as exc:
        print(f"FAIL {NAME}: {exc}", file=sys.stderr)
        return 2
    if code == 0:
        for session, brief, build, _, _ in beyond:
            print(f"not started: {work_text(session, brief, build)} (max_builders is {limit})")
    return 1 if left and code == 0 else code


if __name__ == "__main__":
    sys.exit(main())
