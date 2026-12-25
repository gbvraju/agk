#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""PreToolUse guard of the conductor role (SPEC-0030 rule 6).

Contract (verify; read from the Claude Code documentation, as for the architect's
guard): the hook receives JSON on stdin with `tool_name` and `tool_input`. To deny, it prints
{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
"permissionDecisionReason": ...}} and exits 0; to allow, it prints nothing and exits 0.

Denies `Edit`, `MultiEdit` and `NotebookEdit` everywhere, `Write` outside a scratch directory, and
`Bash` unless the command is one of: a read-only `git` command; `git fetch origin`; the cloud job's
clone and update of this repository (brief #2490, Q-2490-1 A, ADR-1025): `git clone [-q] [--depth
<n>] https://github.com/<origin>[.git] <folder>`, <origin> this checkout's origin and the folder
a new absolute path outside it, `git fetch -q origin`, `git checkout -q --detach origin/<default
branch>` (the project's `default_branch`) in a clone of that origin and `cd <folder>` into one, each
a command of its own and no other form, the clone outside the project folder and one that runs no
code of its own (no hook but `*.sample`, no `.git/commondir`, an empty or absent
`.git/info/attributes`, and only the keys `git clone` writes in its git config); `gh api` with
`--method GET` or no method; the one `gh api --method POST` of a comment on an issue or pull request
of the repository named by this checkout's origin remote (`-f` fields only, or one `-F body=@<file>`
where the file is a regular file of a scratch directory); `date -u`; or a bounded
run of a pull request in a scratch worktree (SPEC-0030 rule 6, amendment 53):
`git worktree add <scratch> <sha>` where the sha is on a branch of origin (a fork head is on none),
`git worktree remove [--force] <scratch>`, and, only with the exact prefix
`env -i PATH="$PATH" HOME=<scratch>` (the run's own scratch directory, so that neither an
environment token nor the home directory's stored credentials reach the code) and, optionally, one
`AGK_BASE=<sha>` right after it, as CI sets it,
`make -C <scratch> test` or `governance`, `make -C <scratch> -f agk.mk agk-governance` or
`agk-project-test` (the kit's own file, present in a project set up with init or adopt, brief
#1264) and `python3 -I <scratch>/scripts/agk/<name>.py ...`; and the resolver's gate `python3 [-I]
<kit>/kit_root.py governance` (the architect's `governance_form`, brief #1758, ADR-0736) when it
runs in that scratch: the hook's `cwd` is the scratch, or the command starts `cd <scratch> && `.
A scratch directory is `agk-conductor-<name>` directly in the system temp directory and outside
the work tree. A POST
to anything else, a PATCH, a PUT, a DELETE, any other script and any other `make` are denied. The
judging of `git` and `gh api` is the architect's (`architect_guard.py`), which this file imports.
A comment whose first line starts `Verdict:`, `Final:` or `Correction:` is denied unless
`conductor.py check-verdict` accepts it, naming the failed rule (brief #854, ADR-0388; the reading
the router applies, brief 238): on a pull request's comment endpoint that reads the pull request
with GET, the one network read of this guard, and a read that fails is a denial. With the one
argument `--shadow` (the shadow reviewer of SPEC-0035,
`.claude/agents/shadow.md`) the comment `POST` is allowed only on the issue-comment endpoint of the
checkout's origin repository and with exactly one field: `-f body=Shadow: #<pr> <sha> cleared|fix
list|rejected` followed by anything, or `-F body=@<file>` where the file is a regular file inside a
scratch directory and its first line has that shape, so that the findings of several lines can be
posted: a verdict, a `Marks:` comment, a file elsewhere or a second field is denied. The hook
cannot tell the `agk-shadow` issue from another issue without a network call, so that choice is the
role file's (a residual of SPEC-0035). In shadow mode the one script is the shadow's own slot (brief
#1050, Q-1014-1, ADR-0444): exactly `python3 scripts/agk/session.py slot --next s-shadow` and
`... slot --release s-shadow`, the project's own regular file; another slot name, option or command
of the script and every other `python3` command stay denied. Any other argument denies everything.
Without `--shadow` the conductor may post the `Shadow: s-shadow #<pr> <sha>` line on an issue of the
origin repository as any other comment: `Shadow:` is not one of the lines its verdict check reads.
Without `--shadow` the conductor may also file a brief (brief 276, ADR-0170): the one issue creation
`gh api --method POST repos/<origin>/issues` with exactly three fields, `-f title=<text>`,
`-f labels[]=agk-brief` and `-F body=@<file>`, where the file is a regular file of a scratch
directory (no link out of it, at most 65536 characters) that `check_brief.py FILE --root <project>`
accepts, or the same creation with `-f labels[]=found-bug` in its place, a failure record whose body
needs no brief sections (brief #2245, ADR-0927). It may promote that record to a brief only with
`python3 scripts/agk/steward_owner.py promote --issue <n>`, optionally followed by `--said <scratch
file> --at <UTC time>`, the project's own regular file, which adds `agk-brief` once the brief check
passes. Any other label or a second one, another field or flag, another repository, an issue
edit, a label write, a label creation and an inline body stay denied; the shadow mode files nothing.
Without `--shadow` it may also close a fixed found-bug issue with exactly `python3|python
scripts/agk/failures.py close`, with `--issue <n>` or nothing, the project's own regular file
(brief #2247, ADR-0928); every other subcommand of that script stays denied.
Without `--shadow` the conductor may also try a wave before filing it (amendment 141 item 6):
exactly `python3 scripts/agk/session.py plan --what-if <dir>`, the dir a scratch directory.
Without `--shadow` the conductor may also read its queue (brief 284, ADR-0175) with the project's
own script, the regular file `scripts/agk/session.py` of the project directory (named relative to
the session's working directory or by its full path, never through a link): exactly
`python3 scripts/agk/session.py review-queue`, with `--all` or `--fingerprint` or neither, and
`python3 scripts/agk/session.py queue --role conductor`. Both only read GitHub (GET); every other
command of the script (`watch`, `next`, `claim`, `after`, `inbox` and the rest), another role,
another flag, another interpreter or another copy of the script, such as one in a pull request's
worktree, stays denied, and the shadow mode gets none of them.
Without `--shadow` the conductor may also send a session one message (brief 327, ADR-0187):
exactly `python3 scripts/agk/session.py tell --session <id> --text <message>`, the two options in
that order, a session ID that is not an option, and a message of one line of 1 to 300 characters
that does not start with `Approve:`, `Confirmed:` or `Verdict:` (the shape `session.py tell`
itself requires).
Without `--shadow` the conductor may also run exactly `python3 scripts/agk/session.py tidy --apply`
(brief #548, ADR-0272), which removes only finished builder worktrees and local branches with
nothing unsaved and never a remote branch; any other form of `tidy` stays denied.
Without `--shadow` the conductor may also re-plan at the end of a review pass (brief #331,
ADR-0190): exactly `python3 scripts/agk/session.py plan --json` (read-only, as the queue commands),
or the same with `--if-changed` (brief #1251 answer 6, ADR-0548: the last plan reused while nothing
changed); and `python3 scripts/agk/session.py rollover` (brief #1251 answer 3c), which opens a new
`agk-conductor` issue past 500 comments, links it from the old one and closes the old one;
and `python3 scripts/agk/launch.py prompts --plan <file>`, the project's own regular `launch.py` and
the plan a regular file of a scratch directory, which prints the prompts and starts nothing. The
same command with `--adapter <command>` after it, which starts the planned sessions, is allowed only
when the `[flow]` table of the project's agk.toml sets `auto_start = true` and a start adapter is
set (`[autopilot] adapter` when that table exists, else `[flow] launch_adapter`: brief #2548),
both in the checkout and at `origin/<default_branch>` as last fetched (no network call), with the
same adapter, and the one word after `--adapter` equals that adapter exactly; an agk.toml that
cannot be read, either setting of the wrong kind or a default branch git cannot read allows no
adapter.
Brief #1322 (SPEC-0059 rule 2, ADR-0559): exactly `python3 scripts/agk/launch.py role --role steward
--session <ID>`, which prints the steward's prompt, and the same with `--adapter <command>` after it
under the same condition as the adapter above; no other role.
Without `--shadow` the conductor may also run its read-only routines (brief #643, ADR-0308):
exactly `python3 scripts/agk/conductor.py sweep` and `python3 scripts/agk/conductor.py watch`,
with `--since <YYYY-MM-DDTHH:MM:SSZ>`, then `--once`, or both in that order, the project's own
regular file; and its merge queue (brief #643 build (b), ADR-0329): exactly
`python3 scripts/agk/conductor.py merge-queue`, with `--dry-run`, then `--max-batch <1 to 99>`, or
both in that order, the dry run always and a run that merges only when `[flow] auto_merge` reads
`on` in both places, as `merge_cleared.py` below; for that one the hook prints the same explicit
`allow` decision. Brief #700 (ADR-0330): exactly `... rerun --pr <n>`, with `--apply` after it,
`... check-verdict <path>` (with `--pr <n>` after it, brief #854) and `... lease --show`,
`... lease --take <name>` or `... lease
--release <name>` too, the same regular file. Brief #781 (ADR-0366): exactly `... over --pr <n>`,
which only reads GitHub. Brief #1248 (ADR-0528): exactly `... review --pr <n>`, which only reads,
and `... review --pr <n> --start`, which posts one `Review:` line and starts one reviewer through
the adapter, only when the adapter is configured as for `launch.py --adapter` above. Brief #2056
(ADR-0854, Q-1163-1): exactly `... reprove --pr <n>`, with `--apply`, `--record` or `--record
--apply` after it; its update-branch `PUT` is the script's own call, never a `gh api` of the
session. Every other form stays denied.
Without `--shadow` the conductor may also merge a pull request it cleared (brief #531, ADR-0265,
SPEC-0039 rule 8, the one exception to principle 2 and session rule 2): exactly
`python3 scripts/agk/merge_cleared.py --pr <n> --sha <40 lower-case hex>` (or `python`), the
project's own regular file and the two options in that order, only when `[flow] auto_merge` reads
`on` (merge_cleared.py's own reading) both in the checkout's agk.toml and at
`origin/<default_branch>` as last fetched, as `auto_start` is read. For that one command the hook
prints an explicit `allow` decision, so that the `ask` entries that hold builders back in
`.claude/settings.json` do not stop the conductor `(verify: a PreToolUse hook's allow lifts a
settings ask rule)`. `gh pr merge`, `gh api` with `PUT`, another copy, a link, another form and any
extra option stay denied.
Without `--shadow` the conductor may also move the pull request labels in local mode (brief #1263,
ADR-0534): exactly `python3|python scripts/agk/route.py --all` or `... route.py --pr <n>` (digits
only), the project's own regular file, and only while the project is in local mode as `route.py`
itself decides it (`route.record_open`, reused, no copy): `execution = "local"` in the checkout's
agk.toml, read with no network call, else the one open local-mode record issue, found with one
search call (or, when the search fails, by paging the open issues), the other network read of this
guard. In CI mode the command is refused with a message naming the setting, because the router
workflow moves the labels there; `--dry-run`, `--branch`, `--health`, another option and another
copy stay denied.
Without `--shadow` the conductor may also check a builder's local evidence record (brief #1281,
ADR-0542): exactly `python3|python scripts/agk/evidence.py check --head <7 to 40 lower-case hex>`
or `... check <RECORD> --head <hex>`, with `--sample <n>` and `--json` allowed too, each option at
most once and in any order, the project's own regular file; RECORD is an existing regular file,
named by its absolute path with no link, of a scratch directory or directly in the clone's shared
evidence folder (`<git common dir>/agk-evidence`, found with one `git rev-parse --git-common-dir`).
Without a matching record the check runs the head's governance and a sample of its tests in a
temporary worktree with the conductor's environment, so it is allowed only while the project is in
local mode, judged as for `route.py` above; in CI mode it is refused with a message naming the
setting. Brief #1566 (ADR-0656): the check may also take `--body <FILE>` once, the pull request
body the conductor read with one GET and saved with Write: an existing regular file of a scratch
directory, named by its absolute path with no link, never the shared evidence folder or elsewhere.
Brief #2329 (ADR-0963): it may also take `--pr <n>` once, the pull request whose `Evidence record:`
comment it reads when the folder and the note have none (a GET only).
Another subcommand or option, a second RECORD, a record elsewhere and another copy of the
script stay denied.
In a clean project (`[kit] layout = "plugin"`) each `python3 scripts/agk/<script>` above is also
allowed as `python3 "<plugin>/scripts/agk/<script>"`, the plugin's folder written out in full as the
resolver finds it and its regular file, with the same arguments; the two forms are the architect
guard's one table (brief #1500, ADR-0631, Q-1500-3 (a)).
A comment whose first line is `Confirmed:` (the person's one yes of solo mode, brief 277) is refused
by name in both modes: only the person posts it, from the browser or the GitHub app (session rule
29), because GitHub cannot tell a comment the person typed from one a session posted. An
`Owner lift:` (brief #2186, ADR-0908) is refused the same way: only the solo steward writes it.
A comment `POST` whose `body=@` file is not an absolute path is refused with a message that names
the likely cause (a backslash path loses its backslashes in a POSIX shell such as Git Bash), so
that the conductor writes the forward-slash form; nothing more is allowed by it.
Brief #2521 (ADR-1029, amendment 328): every cloud job also updates its clone with `git -C <folder>
fetch -q origin` and `git -C <folder> checkout -q --detach origin/<default branch>`, <folder> a
clone that the checkout above accepts (`same_repo`), since a cloud shell keeps no `cd`; a `git -C`
naming any other folder stays refused, and the bare forms stay for a laptop. With the argument
`--launcher` (the cloud launcher, `AGK_AGENT=launcher`, the supervisor of SPEC-0064 rule 13) the
guard allows exactly the launcher's steps, each alone: the clone and the two `git -C` forms;
`python3 <kit>/doctor.py --paused --ref origin/<default branch>`, `... session.py plan`, `...
autopilot.py jobs --claim`, `... session.py kind --brief <n>` and `... conductor.py sweep`, <kit>
the project's own `scripts/agk`, the plugin's folder in a clean project, or the `scripts/agk` of
such a clone, each script its regular file; `date -u [+FORMAT]`; and the one comment `POST` of
`Started: cb<brief>[<build>]r <UTC time> by the launcher (handover|silent)` given inline with one
`-f body=` on the issue-comment endpoint of the origin repository. Every other command, write and
edit is refused naming the setting `AGK_AGENT`.
Brief #2530 (ADR-1032): without `--shadow` the conductor may also run the read-only lens commands
its role file requires, each alone: exactly `python3|python scripts/agk/rules.py size --pr <n>`,
`... rules.py imports scripts/agk/<name>.py` (<name> lower-case letters, digits and `_`) and
`... session.py ask-lines --pr <n>`, the project's own regular file or the plugin's form; `--repo`,
`--api`, another command of either script and a path outside `scripts/agk/` stay refused. It may
also run exactly `git remote get-url origin`; every other `git remote` form stays refused, and the
shadow and the launcher gain neither.
Brief #2430 (ADR-1044): without `--shadow` the conductor may also run exactly `python3|python
scripts/agk/check_acceptance.py due|goals`, alone or with `--issues <file>`, a regular file of a
scratch directory, the project's own script or the plugin's form; both only read files. `--root`,
the check itself, `status` and `draft` stay refused, and the shadow and the launcher gain neither.
Brief #2617 (ADR-1068): without `--shadow` the conductor may also run, each alone, exactly
`python3|python scripts/agk/check_brief.py <file> --root <dir>`, <file> a regular file of a scratch
directory and <dir> the project folder itself, so that it reads a brief's findings before the
filing `POST` refuses it; `... checklist.py` with no option; and `... metrics.py --save-checklist`
with no other option, which reads GitHub with GET and writes one file, `agk-checklist.json` in the
git common directory; the project's own regular file or the plugin's form. Every other option of
the three stays refused, and the shadow and the launcher gain none.
The message names the rule, never the command or the path. Standard library only; no network but
the reads of `check-verdict` and of local mode (the router and the evidence check) named above.
"""

from __future__ import annotations

import json
import os
import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import tempfile
import tomllib
from pathlib import Path

from architect_guard import (
    WRITE_TOOLS,
    comment_target_ok,
    gh_api_allowed,
    gh_api_methods,
    git_allowed,
    governance_form,
    keep_refusal,
    origin_repo,
    plugin_script,
    project_root,
    tokens_of,
)

SCRIPTS = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scripts", "agk"
)
try:  # the one reading of a verdict, shared with the router (brief 238)
    sys.path.insert(0, SCRIPTS)
    import common

    READ_VERDICT = common.verdict_problem
except ImportError:  # a checkout without the scripts: the hook cannot judge a verdict
    READ_VERDICT = None
try:  # the one reading of a brief, `check_brief.py`'s (brief 276)
    import check_brief

    BRIEF_RESULT = check_brief.brief_result  # the whole check, its study included (brief #1813)
except ImportError:  # without the check no brief is filed
    BRIEF_RESULT = None
try:  # the one reading of `auto_start` and the start adapter, launch.py's (briefs #331, #2548)
    import launch

    START_SETTINGS = launch.start_settings
except ImportError:  # without it no adapter runs
    START_SETTINGS = None
try:  # the one reading of `auto_merge`, merge_cleared.py's (brief #531)
    import merge_cleared

    AUTO_MERGE = merge_cleared.auto_merge_setting
except ImportError:  # without it nothing merges
    AUTO_MERGE = None

ENV_PREFIX = 'env -i PATH="$PATH" HOME='
CD_PREFIX = re.compile(r"cd (\S+) && ")  # brief #1758: only before the resolver's gate in a scratch
KIT_MAKEFILE = "agk.mk"  # the kit's make file, in every project (brief #1264)
KIT_TARGETS = ("agk-governance", "agk-project-test")  # its two targets a scratch run may call
BASE_VAR = "AGK_BASE="  # the one variable a run may add, a sha, as CI sets it
SCRATCH_NAME = re.compile(r"agk-conductor-[A-Za-z0-9._-]+")
SHA = re.compile(r"[0-9a-f]{7,40}")
CLONE_URL = re.compile(r"https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?")
DEPTH = re.compile(r"[1-9][0-9]{0,5}")  # `--depth <n>` of the cloud job's clone (Q-2490-1 A)
SCRIPT = re.compile(r"(\w+)\.py")
WRITE_RULE = "conductor guard rule 6: the conductor writes only in a scratch directory"
BASH_RULE = "conductor guard rule 6: this command is not on the conductor's list"
LAUNCHER_RULE = (  # brief #2521 (ADR-1029): the setting, never a value
    "launcher guard: the launcher runs only its own steps (setting: AGK_AGENT)"
)
LAUNCHER_FORMS = {  # brief #2521 answer 1: the launcher's scripts and their exact arguments
    "session.py": (["plan"],),
    "autopilot.py": (["jobs", "--claim"],),
    "conductor.py": (["sweep"],),
}
LAUNCHER_STARTED = re.compile(
    r"Started: cb[1-9][0-9]{0,9}[a-z]?r \d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?Z by the launcher "
    r"\((?:handover|silent)\)"
)
POWERSHELL_RULE = "conductor guard: rule 6 denies the PowerShell tool; use Bash (tool: PowerShell)"
SHADOW_BODY = re.compile(
    r"body=Shadow: #\d+ [0-9a-f]{7,40} (?:cleared|fix list|rejected)(?:\s.*)?", re.S
)
POST_METHODS = ("--method", "-X")
FIELDS = ("-f", "--raw-field")
FILE_FIELDS = ("-F", "--field")
# the conductor's lines AGK reads (brief #854); an owner ask carries its packet (brief #2097)
FORM_LINES = ("Verdict:", "Final:", "Correction:", "Owner needed:")
# brief #2137 (ADR-0885): `Owner ask withdrawn: <comment id>: <reason>` is allowed as any comment
ISSUE_COMMENTS = re.compile(r"/?repos/([^/\s]+/[^/\s]+)/issues/(\d+)/comments")
ISSUES_ENDPOINT = re.compile(r"^/?repos/([^/\s]+)/([^/\s]+)/issues$")
BRIEF_LABEL = "labels[]=agk-brief"
FOUND_LABEL = "labels[]=found-bug"  # brief #2245 answer 5: a failure record, stage 1 (ADR-0927)
STEWARD_OWNER_SCRIPT = os.path.join("scripts", "agk", "steward_owner.py")
UTC_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?Z")
BODY_LIMIT = 65536  # GitHub's limit of an issue body; a longer file is not read in part
SESSION_SCRIPT = os.path.join("scripts", "agk", "session.py")
LAUNCH_SCRIPT = os.path.join("scripts", "agk", "launch.py")
MERGE_SCRIPT = os.path.join("scripts", "agk", "merge_cleared.py")
CONDUCTOR_SCRIPT = os.path.join("scripts", "agk", "conductor.py")
ROUTE_SCRIPT = os.path.join("scripts", "agk", "route.py")
FAILURES_SCRIPT = os.path.join("scripts", "agk", "failures.py")  # brief #2247 (ADR-0928)
RULES_SCRIPT = os.path.join("scripts", "agk", "rules.py")  # brief #2530 (ADR-1032): the lens
IMPORTS_TARGET = re.compile(r"scripts/agk/[a-z0-9_]+\.py")  # `rules.py imports <script>`
ORIGIN_URL = ["remote", "get-url", "origin"]  # brief #2530 answer 2: the one `git remote` read
ACCEPTANCE_SCRIPT = os.path.join("scripts", "agk", "check_acceptance.py")  # #2430 (ADR-1044)
BRIEF_SCRIPT = os.path.join("scripts", "agk", "check_brief.py")  # brief #2617 (ADR-1068)
REPORT_SCRIPTS = {  # brief #2617: the hourly report's two commands and their exact arguments
    os.path.join("scripts", "agk", "checklist.py"): [],
    os.path.join("scripts", "agk", "metrics.py"): ["--save-checklist"],
}
LOCK_SCRIPT = os.path.join("scripts", "agk", "lock.py")  # brief #1355 answer 4 (ADR-0568)
EVIDENCE_SCRIPT = os.path.join("scripts", "agk", "evidence.py")  # brief #1281 (ADR-0542)
EVIDENCE_FOLDER = "agk-evidence"  # the shared record folder in the git common dir (ADR-0536)
EVIDENCE_VALUES = {  # `--pr`: brief #2329 (ADR-0963), the pull request of the record comment
    "--head": SHA,
    "--sample": re.compile(r"[1-9][0-9]{0,5}"),
    "--pr": re.compile(r"[1-9][0-9]{0,6}"),
}
ROUTE_RULE = (  # brief #1263 (ADR-0534): the setting, never a value
    "conductor guard rule 6: the router runs from its workflow unless the project is in local"
    " mode (setting: execution, or the one local-mode record issue)"
)
EVIDENCE_RULE = (  # brief #1281 (ADR-0542): the setting, never a value
    "conductor guard rule 6: the evidence check runs only while the project is in local mode"
    " (setting: execution, or the one local-mode record issue)"
)
ISO_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
MERGE_PR = re.compile(r"[1-9][0-9]{0,9}")
REPROVE_TAILS = ([], ["--apply"], ["--record"], ["--record", "--apply"])  # ADR-0854
MERGE_SHA = re.compile(r"[0-9a-f]{40}")
BATCH = re.compile(r"[1-9][0-9]?")  # `--max-batch` of the merge queue (brief #643 build (b))
ALLOW_RULE = "conductor guard rule 6: the guarded merge of SPEC-0039 rule 8"
SHADOW_SLOT_FORMS = (  # the shadow's own slot (brief #1050, ADR-0444), exactly these
    ["slot", "--next", "s-shadow"],
    ["slot", "--release", "s-shadow"],
)
QUEUE_FORMS = (  # the read-only commands of the conductor's queue (brief 284), exactly these
    ["review-queue"],
    ["review-queue", "--all"],
    ["review-queue", "--fingerprint"],
    ["queue", "--role", "conductor"],
    ["plan", "--json"],  # the re-plan at the end of a pass (brief #331)
    ["plan", "--json", "--if-changed"],  # the same, reused while nothing changed (brief #1251)
    ["rollover"],  # the `agk-conductor` issue past 500 comments (brief #1251 answer 3c)
    ["tidy", "--apply"],  # finished builders, at the start and after each merge (brief #548)
)
SESSION_NAME = re.compile(r"[A-Za-z0-9._][A-Za-z0-9._-]*")  # a session ID, never an option
TELL_LIMIT = 300  # the longest message of `session.py tell` (brief 327)
TELL_REFUSED = re.compile(r"\s*(?:Approve|Confirmed|Verdict):", re.IGNORECASE)
ZERO_WIDTH = re.compile("[\u200b-\u200f\u2060\ufeff]")  # read as nothing before the start check
CONFIRMED_RULE = (
    "conductor guard rule 6: a session never posts a Confirmed: comment; print the text and the "
    "person posts it (session rule 29)"
)
MISSING_RULE = (
    "conductor guard rule 6: the comment's body file does not exist; write it with the Write tool "
    "first"
)
PATH_RULE = (
    "conductor guard rule 6: the comment's body file is not an absolute path of a scratch "
    "directory; write the path with forward slashes (a backslash path loses its backslashes in a "
    "POSIX shell)"
)


def scratch_dir(path: str) -> str | None:
    """The real path of a scratch directory (or of a path inside one), else None."""
    if not path or "\0" in path or not os.path.isabs(path):
        return None
    real = os.path.realpath(path)
    temp = os.path.realpath(tempfile.gettempdir())
    rel = os.path.relpath(real, temp)
    top = rel.split(os.sep, 1)[0]
    root = os.path.realpath(project_root())
    inside = real == root or real.startswith(root + os.sep)
    if rel.startswith("..") or not SCRATCH_NAME.fullmatch(top) or inside:
        return None
    return os.path.join(temp, top)


def exact_scratch(path: str) -> bool:
    """A scratch directory itself, with no `..` or link between it and the temp directory."""
    found = scratch_dir(path)
    return found is not None and os.path.normpath(path) == found


def on_origin_branch(sha: str) -> bool:
    """The sha is contained in a remote-tracking branch of origin; a fork's head is in none."""
    if not SHA.fullmatch(sha):
        return False
    proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "-C", project_root(), "branch", "-r", "--contains", sha, "--format=%(refname)"],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return proc.returncode == 0 and any(
        line.startswith("refs/remotes/origin/") and not line.endswith("/HEAD")
        for line in proc.stdout.splitlines()
    )


def run_allowed(words: list[str], home: str) -> bool:
    """`make -C <scratch> test|governance`, `make -C <scratch> -f agk.mk agk-governance` or
    `agk-project-test` (the kit's own file, present in a project set up with init or adopt, brief
    #1264) or
    `python3 -I <scratch>/scripts/agk/<name>.py ...`, where <scratch> is `home`, the HOME of the
    clean environment."""
    if words[0] == "make":
        if len(words) < 3 or words[1] != "-C" or words[2] != home:
            return False
        rest = words[3:]
        return rest in (["test"], ["governance"]) or rest in (
            ["-f", KIT_MAKEFILE, target] for target in KIT_TARGETS
        )
    if words[0] == "python3" and len(words) > 2 and words[1] == "-I":
        head, name = os.path.split(words[2])
        scripts, agk = os.path.split(head)
        scratch, scripts_dir = os.path.split(scripts)
        return (
            agk == "agk"
            and scripts_dir == "scripts"
            and bool(SCRIPT.fullmatch(name))
            and scratch == home
        )
    return False


CONFIG_SECTION = re.compile(r'\[([A-Za-z0-9-]+)(?:\s+"((?:[^"\\]|\\.)*)")?\]\s*(?:[#;].*)?')
CONFIG_KEY = re.compile(r"([A-Za-z][A-Za-z0-9-]*)\s*(?:=.*)?")
CLONE_KEYS = {
    ("core", None): {
        "repositoryformatversion",
        "filemode",
        "bare",
        "logallrefupdates",
        "ignorecase",
        "precomposeunicode",
    },
    ("remote", "origin"): {"url", "fetch"},
}


def config_allowed(text: str, branch: str | None) -> bool:
    """Every section and key of a clone's git config is one `git clone` writes (verdict on
    484673a8 item 1): `core.repositoryformatversion`, `core.filemode`, `core.bare`,
    `core.logallrefupdates`, `core.ignorecase`, `core.precomposeunicode`, `remote.origin.url`,
    `remote.origin.fetch`, `branch.<default branch>.remote` and `branch.<default branch>.merge`.
    Any other key or section is refused, and so is a line this reading does not parse (a key
    before any section, a key on its section's line, the `[section.sub]` form, a continued
    line), so a form git reads but this reading misses never counts as allowed."""
    allowed = dict(CLONE_KEYS)
    if branch is not None:
        allowed[("branch", branch)] = {"remote", "merge"}
    keys: set[str] | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line[0] in "#;":
            continue
        if line.endswith("\\"):
            return False
        if line.startswith("["):
            found = CONFIG_SECTION.fullmatch(line)
            if not found:
                return False
            keys = allowed.get((found.group(1).lower(), found.group(2)))
            if keys is None:
                return False
            continue
        found = CONFIG_KEY.fullmatch(line)
        if keys is None or not found or found.group(1).lower() not in keys:
            return False
    return True


def runs_no_code(real: str) -> bool:
    """The clone at `real` runs no code of its own on a checkout or a fetch (brief #2490, verdicts
    on 97514f44 and 484673a8 item 1): its `.git` is a folder with no `commondir` (which would
    send git to another folder's config), `.git/hooks` holds only `*.sample` files,
    `.git/info/attributes` is absent or empty, and every key of `.git/config` is on the
    allow-list `config_allowed` reads (no filter, `uploadpack`, `insteadOf`, `sshCommand`,
    `hooksPath`, `fsmonitor` or include). The git config outside the clone is not read."""
    git_dir = os.path.join(real, ".git")
    if os.path.islink(git_dir) or not os.path.isdir(git_dir):
        return False
    hooks = os.path.join(git_dir, "hooks")
    attributes = os.path.join(git_dir, "info", "attributes")
    try:
        if os.path.lexists(os.path.join(git_dir, "commondir")):
            return False
        if os.path.lexists(hooks):
            if os.path.islink(hooks) or not os.path.isdir(hooks):
                return False
            if any(not name.endswith(".sample") for name in os.listdir(hooks)):
                return False
        if os.path.lexists(attributes):
            if os.path.islink(attributes) or os.path.getsize(attributes) != 0:
                return False
        config = os.path.join(git_dir, "config")
        if os.path.islink(config):
            return False
        with open(config, encoding="utf-8") as fh:
            text = fh.read()
    except (OSError, UnicodeDecodeError):
        return False
    return config_allowed(text, default_branch())


def same_repo(path: object) -> bool:
    """`path`, absolute, is a clone whose origin is this project's origin repository (brief #2490,
    Q-2490-1 A): the checkout a cloud job clones and updates. The project folder and any folder
    inside it are refused, as `clone_allowed` refuses them, and so is a clone that would run code
    of its own (`runs_no_code`)."""
    if not isinstance(path, str) or "\0" in path or not os.path.isabs(path):
        return False
    own = origin_repo(project_root())
    real = os.path.realpath(path)
    root = os.path.realpath(project_root())
    if real == root or real.startswith(root + os.sep):
        return False
    return (
        own is not None
        and os.path.isdir(real)
        and origin_repo(real) == own
        and runs_no_code(real)
    )


def default_branch() -> str | None:
    """The project's `default_branch` (launch.py's reading), or None when it cannot be read."""
    if START_SETTINGS is None:
        return None
    try:
        return launch.default_branch(Path(project_root()))
    except launch.CheckError:
        return None


def clone_allowed(words: list[str]) -> bool:
    """`git clone [-q] [--depth <n>] https://github.com/<origin>[.git] <new absolute folder>`,
    <origin> this project's origin repository and the folder outside the project (Q-2490-1 A)."""
    rest = words[2:]
    if rest[:1] == ["-q"]:
        rest = rest[1:]
    if len(rest) > 1 and rest[0] == "--depth" and DEPTH.fullmatch(rest[1]):
        rest = rest[2:]
    if len(rest) != 2:
        return False
    url, dest = rest
    found = CLONE_URL.fullmatch(url)
    own = origin_repo(project_root())
    if not found or own is None or found.group(1).lower() != own:
        return False
    if "\0" in dest or not os.path.isabs(dest) or os.path.lexists(dest):
        return False
    real = os.path.realpath(dest)
    root = os.path.realpath(project_root())
    return real != root and not real.startswith(root + os.sep)


def git_judged(words: list[str], cwd: object = None) -> bool:
    """`git fetch origin`, the scratch worktree commands, the cloud job's clone and update
    (brief #2490, Q-2490-1 A), or a read-only `git` command."""
    if words[1:] in (["fetch", "origin"], ["fetch", "-q", "origin"]):
        return True
    if words[1:2] == ["-C"]:  # brief #2521 answer 2: the cloud update names its folder
        return git_c_allowed(words)
    if words[1:2] == ["clone"]:
        return clone_allowed(words)
    if words[1:2] == ["checkout"]:
        branch = default_branch()
        return (
            branch is not None
            and words[2:] == ["-q", "--detach", f"origin/{branch}"]
            and same_repo(cwd)
        )
    if len(words) > 2 and words[1] == "worktree":
        rest = words[2:]
        if len(rest) == 3 and rest[0] == "add":
            return exact_scratch(rest[1]) and on_origin_branch(rest[2])
        if rest[:1] == ["remove"] and len(rest) in (2, 3):
            return exact_scratch(rest[-1]) and rest[1:-1] in ([], ["--force"])
        return False
    return git_allowed(words)


def git_c_allowed(words: list[str]) -> bool:
    """`git -C <folder> fetch -q origin` or `git -C <folder> checkout -q --detach origin/<default
    branch>`, <folder> a clone `same_repo` accepts (brief #2521 answer 2, ADR-1029): the cloud
    update with no `cd`, which a cloud shell does not keep. Any other `git -C` form is refused."""
    if len(words) < 4 or words[1] != "-C" or not same_repo(words[2]):
        return False
    rest = words[3:]
    if rest == ["fetch", "-q", "origin"]:
        return True
    branch = default_branch()
    return branch is not None and rest == ["checkout", "-q", "--detach", f"origin/{branch}"]


def clone_script(path: str, script: str) -> bool:
    """`path` is `<folder>/scripts/agk/<name>.py`, the regular file `script` of a clone that
    `same_repo` accepts, never a link (brief #2521 answer 2: the launcher runs the clone's
    scripts)."""
    if not path or "\0" in path or not os.path.isabs(path):
        return False
    tail = os.sep + script
    if not path.endswith(tail) or os.path.islink(path) or not os.path.isfile(path):
        return False
    folder = path[: -len(tail)]
    real = os.path.realpath(path)
    return same_repo(folder) and real == os.path.join(os.path.realpath(folder), script)


def launcher_script(words: list[str], cwd: object) -> bool:
    """The launcher's scripts with their exact arguments (brief #2521 answer 1), each the project's
    own regular file, the plugin's form, or the file of a clone `same_repo` accepts."""
    if len(words) < 3 or words[0] != "python3":
        return False
    found = SCRIPT.fullmatch(os.path.basename(words[1]))
    name = f"{found.group(1)}.py" if found else ""
    rest = words[2:]
    if name == "doctor.py":
        branch = default_branch()
        if branch is None or rest != ["--paused", "--ref", f"origin/{branch}"]:
            return False
    elif name == "session.py" and rest[:2] == ["kind", "--brief"]:
        if len(rest) != 3 or not MERGE_PR.fullmatch(rest[2]):
            return False
    elif rest not in LAUNCHER_FORMS.get(name, ()):
        return False
    script = os.path.join("scripts", "agk", name)
    return own_script(words[1], cwd, script) or clone_script(words[1], script)


def launcher_post(words: list[str]) -> bool:
    """The one `Started:` comment of the launcher's step 6 (brief #2521 answer 1): `gh api --method
    POST repos/<origin>/issues/<n>/comments -f body=<one Started: line>`, exactly this form."""
    if len(words) != 7 or words[:2] != ["gh", "api"]:
        return False
    if words[2:4] not in (["--method", "POST"], ["-X", "POST"]) or words[5] not in FIELDS:
        return False
    if not ISSUE_COMMENTS.fullmatch(words[4].lstrip("/")) or not comment_target_ok(words[4]):
        return False
    body = words[6]
    return body.startswith("body=") and bool(LAUNCHER_STARTED.fullmatch(body[len("body="):]))


def launcher_bash(command: object, cwd: object) -> bool:
    """The launcher's own steps, each a command of its own (brief #2521 answer 1, ADR-1029)."""
    words = tokens_of(command) if isinstance(command, str) else None
    if not words:
        return False
    if words[0] == "git":
        return (words[1:2] == ["clone"] and clone_allowed(words)) or git_c_allowed(words)
    if words[0] == "date":  # `date -u [+FORMAT]`: the <UTC time> of the launcher's texts
        return words[1:2] == ["-u"] and all(w.startswith("+") for w in words[2:])
    if words[0] == "gh":
        return launcher_post(words)
    return launcher_script(words, cwd)


def is_post(words: list[str]) -> bool:
    """Any method the command names is `POST`, read as `gh_api_allowed` reads it (brief #531)."""
    return "POST" in gh_api_methods(words)


def shadow_post_ok(words: list[str]) -> bool:
    """In shadow mode a `POST` carries one field: a `Shadow:` body given inline with `-f`, or read
    from a file of a scratch directory with `-F body=@<file>` whose first line is a `Shadow:` line,
    on the issue-comment endpoint of the origin repository."""
    args = words[2:]
    endpoint = [a for a in args if a.startswith(("repos/", "/repos/"))]
    fields = [(a, args[i + 1]) for i, a in enumerate(args[:-1]) if a in FIELDS + FILE_FIELDS]
    others = [a for a in args if a.startswith("-") and a not in POST_METHODS + FIELDS + FILE_FIELDS]
    if len(endpoint) != 1 or not comment_target_ok(endpoint[0]) or len(fields) != 1 or others:
        return False
    flag, value = fields[0]
    if flag in FIELDS:
        return SHADOW_BODY.fullmatch(value) is not None
    return value.startswith("body=@") and shadow_file_ok(value[len("body=@") :])


def scratch_text(path: str) -> str | None:
    """The text of a regular file inside a scratch directory (no link out of it), else None."""
    if scratch_dir(path) is None or os.path.realpath(path) != os.path.normpath(path):
        return None
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read(65536) if os.path.isfile(path) else None
    except (OSError, UnicodeDecodeError):
        return None


def comment_body(words: list[str]) -> str | None:
    """The body of a comment `POST` (`-f body=...` or `-F body=@<scratch file>`), else None."""
    args = words[2:]
    if not is_post(words) or sum(1 for a in args if a.startswith(("repos/", "/repos/"))) != 1:
        return None
    for i, flag in enumerate(args[:-1]):
        value = args[i + 1]
        if flag in FIELDS and value.startswith("body="):
            return value[len("body=") :]
        if flag in FILE_FIELDS and value.startswith("body=@"):
            return scratch_text(value[len("body=@") :])
    return None


def confirmed_denial(command: object) -> str | None:
    """The reason to deny a comment whose first line is `Confirmed:` (brief 277), else None."""
    words = tokens_of(command) if isinstance(command, str) else None
    if not words or words[:2] != ["gh", "api"]:
        return None
    body = comment_body(words)
    found = body is not None and body.lstrip().startswith(("Confirmed:", "Owner lift:"))
    return CONFIRMED_RULE if found else None


def no_rate_wait() -> None:
    """Brief #2608 answer 1 (d): inside the hook a rate-limited read fails at once, since any wait
    passes the hook's budget; set for the guard's own process only, before the check is imported.
    Every other caller of `session.gh` keeps its wait."""
    try:
        import session  # noqa: PLC0415 - the kit's own folder (SCRIPTS)
    except ImportError:  # a checkout without the scripts: no read to wait in
        return
    session.RATE_WAITS = 0


def rate_limited() -> bool:
    """True when the last failed read of the check was a rate limit."""
    session = sys.modules.get("session")
    error = getattr(session, "LAST_ERROR", "") if session else ""
    return bool(session and isinstance(error, str) and session.RATE_LIMIT.search(error))


def verdict_denial(command: object) -> str | None:
    """The reason to deny a comment that `conductor.py check-verdict` would not accept, else None
    (brief #854 answer 1). A body on no issue's comment endpoint is read from its text alone."""
    words = tokens_of(command) if isinstance(command, str) else None
    if not words or words[:2] != ["gh", "api"]:
        return None
    body = comment_body(words)
    text = body.strip() if body is not None else ""
    if not text.startswith(FORM_LINES):
        return None
    if READ_VERDICT is None:  # a checkout without the scripts: the hook cannot judge a line
        return None
    import conductor  # read only for such a line: it imports most of the kit

    targets = [
        m for m in map(ISSUE_COMMENTS.fullmatch, words[2:]) if m and comment_target_ok(m.group(0))
    ]
    root = Path(project_root()) if text.startswith("Owner needed:") else None
    try:
        problem = (
            conductor.full_problem(targets[0].group(1), int(targets[0].group(2)), text, root)
            if targets
            else conductor.line_problem(text, root)
        )
    except common.CheckError as exc:
        problem = str(exc)
        if rate_limited():  # brief #2608 answer 1 (d): the conductor retries after the reset
            problem = "the pull request cannot be read (rate limit)"
    except OSError:  # no `gh` to read the pull request with: the check did not accept the line
        problem = "the pull request cannot be read"
    except Exception:  # noqa: BLE001 - fix list item 4: a check that cannot run denies
        problem = "the line cannot be checked (setting: the conductor's form lines)"
    return f"conductor guard rule 6: {problem}" if problem else None


def conductor_file_post_ok(words: list[str]) -> bool:
    """The conductor's comment `POST` of a body from a scratch file: one field, the origin's
    issue-comment endpoint."""
    args = words[2:]
    endpoint = [a for a in args if a.startswith(("repos/", "/repos/"))]
    fields = [(a, args[i + 1]) for i, a in enumerate(args[:-1]) if a in FIELDS + FILE_FIELDS]
    others = [a for a in args if a.startswith("-") and a not in POST_METHODS + FIELDS + FILE_FIELDS]
    if len(endpoint) != 1 or not comment_target_ok(endpoint[0]) or len(fields) != 1 or others:
        return False
    flag, value = fields[0]
    return (
        flag in FILE_FIELDS and value.startswith("body=@") and scratch_text(value[6:]) is not None
    )


def shadow_file_ok(path: str) -> bool:
    """A regular file inside a scratch directory whose first line is a `Shadow:` line."""
    real = scratch_dir(path)
    if real is None or os.path.realpath(path) != os.path.normpath(path) or not os.path.isfile(path):
        return False
    try:
        with open(path, encoding="utf-8") as handle:
            first = handle.readline(512).rstrip("\n")
    except (OSError, UnicodeDecodeError):
        return False
    return SHADOW_BODY.fullmatch("body=" + first) is not None


def brief_text(path: str) -> str | None:
    """The whole text of a regular file of a scratch directory (no link out of it), else None."""
    if scratch_dir(path) is None or os.path.realpath(path) != os.path.normpath(path):
        return None
    try:
        if not os.path.isfile(path):
            return None
        with open(path, encoding="utf-8") as handle:
            text = handle.read(BODY_LIMIT + 1)
    except (OSError, UnicodeDecodeError):
        return None
    return text if len(text) <= BODY_LIMIT else None


def brief_checked(text: str) -> bool:
    """`check_brief.py FILE --root <project>` accepts the text: `check_brief.brief_result`, the
    shape, the requirements, the `Screens:` line of a UI brief (SPEC-0037 rule 10, brief #460)
    and every other rule of the root, then the study (brief #1813); its warnings print nothing."""
    if BRIEF_RESULT is None:
        return False
    try:
        return not BRIEF_RESULT(text, Path(project_root()))[0]
    except check_brief.CheckError:  # an unreadable requirements file or setting files nothing
        return False


def brief_post_ok(words: list[str]) -> bool:
    """The one issue creation of the conductor (brief 276): `POST repos/<origin>/issues` with
    exactly one `-f title=<text>`, one `-f labels[]=agk-brief` and one `-F body=@<file>`, the file
    a regular file of a scratch directory that `check_brief.py` accepts; no other flag or field."""
    args = words[2:]
    endpoint: list[str] = []
    fields: list[tuple[str, str]] = []
    i = 0
    while i < len(args):
        arg = args[i]
        if arg in POST_METHODS + FIELDS + FILE_FIELDS:
            if i + 1 >= len(args):
                return False
            if arg in POST_METHODS:
                if args[i + 1].upper() != "POST":
                    return False
            else:
                fields.append((arg, args[i + 1]))
            i += 2
            continue
        if arg.startswith("--method="):
            if arg.split("=", 1)[1].upper() != "POST":
                return False
        elif arg.startswith("-"):
            return False
        else:
            endpoint.append(arg)
        i += 1
    match = ISSUES_ENDPOINT.match(endpoint[0]) if len(endpoint) == 1 else None
    own = origin_repo(project_root())
    if not match or own is None or f"{match.group(1)}/{match.group(2)}".lower() != own:
        return False
    if len(fields) != 3:
        return False
    titles = [v for f, v in fields if f in FIELDS and v.startswith("title=") and v[6:].strip()]
    labels = [v for f, v in fields if f in FIELDS and v in (BRIEF_LABEL, FOUND_LABEL)]
    bodies = [v[6:] for f, v in fields if f in FILE_FIELDS and v.startswith("body=@")]
    if len(titles) != 1 or len(labels) != 1 or len(bodies) != 1:
        return False
    text = brief_text(bodies[0])
    if labels[0] == FOUND_LABEL:  # brief #2245: the record needs no brief sections until promoted
        return text is not None
    return text is not None and brief_checked(text)


def promote_allowed(words: list[str], cwd: object) -> bool:
    """`python3|python scripts/agk/steward_owner.py promote --issue <n>`, with `--said <scratch
    file> --at <UTC time>` after it or nothing, the project's own regular file: the one route by
    which the conductor adds `agk-brief` to an open `found-bug` issue (brief #2245, ADR-0927)."""
    if len(words) not in (5, 9) or words[0] not in ("python3", "python"):
        return False
    if words[2:4] != ["promote", "--issue"] or not MERGE_PR.fullmatch(words[4]):
        return False
    if len(words) == 9 and not (
        words[5] == "--said"
        and scratch_text(words[6]) is not None
        and words[7] == "--at"
        and UTC_TIME.fullmatch(words[8])
    ):
        return False
    return own_script(words[1], cwd, STEWARD_OWNER_SCRIPT)


def close_allowed(words: list[str], cwd: object) -> bool:
    """`python3|python scripts/agk/failures.py close`, with `--issue <n>` or nothing, the project's
    own regular file: the conductor closes a fixed found-bug issue (brief #2247, ADR-0928)."""
    if words[0] not in ("python3", "python") or words[2:3] != ["close"]:
        return False
    if words[3:] and not (
        len(words) == 5 and words[3] == "--issue" and MERGE_PR.fullmatch(words[4])
    ):
        return False
    return len(words) in (3, 5) and own_script(words[1], cwd, FAILURES_SCRIPT)


def lens_allowed(words: list[str], cwd: object) -> bool:
    """The read-only lens commands of the review pass (brief #2530, ADR-1032), each alone:
    `python3|python scripts/agk/rules.py size --pr <n>`, `... rules.py imports
    scripts/agk/<name>.py` and `... session.py ask-lines --pr <n>`, the project's own regular file
    (or the plugin's form); no other command or option of either script."""
    if words[0] not in ("python3", "python") or len(words) not in (4, 5):
        return False
    rest = words[2:]
    if len(rest) == 3 and rest[1] == "--pr" and MERGE_PR.fullmatch(rest[2]):
        script = {"size": RULES_SCRIPT, "ask-lines": SESSION_SCRIPT}.get(rest[0])
    elif len(rest) == 2 and rest[0] == "imports" and IMPORTS_TARGET.fullmatch(rest[1]):
        script = RULES_SCRIPT
    else:
        return False
    return script is not None and own_script(words[1], cwd, script)


def acceptance_allowed(words: list[str], cwd: object) -> bool:
    """`python3|python scripts/agk/check_acceptance.py due|goals`, with `--issues <scratch file>`
    or nothing, the project's own regular file (or the plugin's form): the two lists the acceptance
    rule of the role file reads on the pass (brief #2430, ADR-1044)."""
    if len(words) not in (3, 5) or words[0] not in ("python3", "python"):
        return False
    if words[2] not in ("due", "goals"):
        return False
    if len(words) == 5 and not (words[3] == "--issues" and scratch_text(words[4]) is not None):
        return False
    return own_script(words[1], cwd, ACCEPTANCE_SCRIPT)


def report_allowed(words: list[str], cwd: object) -> bool:
    """The brief check and the hourly report's two commands (brief #2617, ADR-1068), each alone:
    `python3|python scripts/agk/check_brief.py <scratch file> --root <project folder>`,
    `... checklist.py` and `... metrics.py --save-checklist`, the project's own regular file (or
    the plugin's form); no other option of the three."""
    if len(words) < 2 or words[0] not in ("python3", "python"):
        return False
    rest = words[2:]
    if len(rest) == 3 and rest[1] == "--root":
        return (
            brief_text(rest[0]) is not None
            and is_project_root(rest[2], cwd)
            and own_script(words[1], cwd, BRIEF_SCRIPT)
        )
    return any(
        rest == args and own_script(words[1], cwd, script)
        for script, args in REPORT_SCRIPTS.items()
    )


def is_project_root(path: str, cwd: object) -> bool:
    """`path`, read from the session's working directory, is the project folder, never a link."""
    if not path or "\0" in path:
        return False
    base = cwd if isinstance(cwd, str) and os.path.isabs(cwd) else os.getcwd()
    full = os.path.join(base, path)
    same = os.path.realpath(full) == os.path.realpath(project_root())
    return same and not os.path.islink(full.rstrip(os.sep))


def tell_form(args: list[str]) -> bool:
    """Exactly `tell --session <id> --text <message>` with a message that `session.py tell` would
    send: one line of 1 to 300 characters (no line break that `str.splitlines` knows) that does not
    start, zero-width characters aside, with `Approve:`, `Confirmed:` or `Verdict:` (brief 327,
    ADR-0187)."""
    if len(args) != 5 or args[0] != "tell" or args[1] != "--session" or args[3] != "--text":
        return False
    text = args[4]
    if not SESSION_NAME.fullmatch(args[2]) or not text.strip() or len(text) > TELL_LIMIT:
        return False
    return text.splitlines() == [text] and not TELL_REFUSED.match(ZERO_WIDTH.sub("", text))


def what_if_form(args: list[str]) -> bool:
    """`plan --what-if <scratch folder>` (amendment 141 item 6), the conductor's filing step; it
    reads saved briefs and GitHub and posts and records nothing."""
    if len(args) != 3 or args[:2] != ["plan", "--what-if"]:
        return False
    path = args[2]
    return (
        scratch_dir(path) is not None
        and os.path.realpath(path) == os.path.normpath(path)
        and os.path.isdir(path)
    )


def own_script(path: str, cwd: object, script: str) -> bool:
    """`path` names the regular file `script` of the project directory itself, never a link, or,
    in a clean project, is the plugin's form of `script` (brief #1500, ADR-0631)."""
    if not path or "\0" in path or path.startswith("-"):
        return False
    if path.startswith("${"):
        return plugin_script(path, script)
    base = cwd if isinstance(cwd, str) and os.path.isabs(cwd) else os.getcwd()
    full = os.path.join(base, path)
    own = os.path.join(os.path.realpath(project_root()), script)
    return os.path.realpath(full) == own and os.path.isfile(own) and not os.path.islink(full)


def queue_allowed(words: list[str], cwd: object) -> bool:
    """`python3 scripts/agk/session.py review-queue [--all | --fingerprint]`, `... queue --role
    conductor`, `... plan --json [--if-changed]` (brief #331, brief #1251) or `... rollover`
    (brief #1251 answer 3c), where the script is the regular file of the
    project directory itself (brief 284), or `... tell --session <id> --text <message>` (brief
    327)."""
    if len(words) < 2 or words[0] != "python3":
        return False
    if words[2:] not in QUEUE_FORMS and not tell_form(words[2:]) and not what_if_form(words[2:]):
        return False
    return own_script(words[1], cwd, SESSION_SCRIPT)


def queue_form(rest: list[str]) -> bool | None:
    """For `merge-queue [--dry-run] [--max-batch <1 to 99>]` (brief #643 build (b), ADR-0329):
    True when it is the dry run, False when it merges; None for any other form."""
    if rest[:1] != ["merge-queue"]:
        return None
    rest = rest[1:]
    dry = rest[:1] == ["--dry-run"]
    rest = rest[1:] if dry else rest
    if rest and not (len(rest) == 2 and rest[0] == "--max-batch" and BATCH.fullmatch(rest[1])):
        return None
    return dry


def routine_allowed(words: list[str], cwd: object) -> bool:
    """`python3 scripts/agk/conductor.py sweep` or `... watch [--since <ISO>] [--once]` (brief
    #643), the project's own regular file; both only read GitHub. `... merge-queue [--dry-run]
    [--max-batch N]` (build (b)): the dry run reads only; a run that merges needs `auto_merge` on
    in both places, as `merge_allowed` does, because it merges through merge_cleared.py."""
    if len(words) < 3 or words[0] != "python3":
        return False
    rest = words[2:]
    if rest[:2] == ["watch", "--since"] and len(rest) >= 3 and ISO_TIME.fullmatch(rest[2]):
        rest = ["watch", *rest[3:]]
    queue = queue_form(rest)
    if queue is not None:
        return own_script(words[1], cwd, CONDUCTOR_SCRIPT) and (queue or auto_merge_on_both())
    if rest not in (["sweep"], ["watch"], ["watch", "--once"]) and not routine_form(rest):
        return False
    if rest[:1] == ["review"] and rest[3:] == ["--start"] and configured_adapter() is None:
        return False  # brief #1248: a reviewer start needs the adapter, as `launch.py --adapter`
    return own_script(words[1], cwd, CONDUCTOR_SCRIPT)


def routine_form(rest: list[str]) -> bool:
    """The routines of brief #700 (ADR-0330): `rerun --pr <n> [--apply]`, `check-verdict <path>`
    and `lease (--show | --take <name> | --release <name>)`, brief #781's `over --pr <n>`
    (ADR-0366), brief #1248's `review --pr <n> [--start]` (ADR-0528) and brief #2056's
    `reprove --pr <n> [--apply | --record | --record --apply]` (ADR-0854), exactly these forms."""
    if rest[:2] == ["rerun", "--pr"] and len(rest) in (3, 4) and MERGE_PR.fullmatch(rest[2]):
        return rest[3:] in ([], ["--apply"])
    if rest[:2] == ["over", "--pr"]:
        return len(rest) == 3 and bool(MERGE_PR.fullmatch(rest[2]))
    if rest[:2] == ["reprove", "--pr"] and len(rest) in (3, 4, 5) and MERGE_PR.fullmatch(rest[2]):
        return rest[3:] in REPROVE_TAILS  # brief #2056 answer 1 (ADR-0854, Q-1163-1)
    if rest[:2] == ["review", "--pr"] and len(rest) in (3, 4) and MERGE_PR.fullmatch(rest[2]):
        return rest[3:] in ([], ["--start"])  # brief #1248 (ADR-0528)
    if rest[:1] == ["check-verdict"]:
        path_ok = len(rest) > 1 and bool(rest[1]) and not rest[1].startswith("-")
        with_pr = len(rest) == 4 and rest[2] == "--pr" and bool(MERGE_PR.fullmatch(rest[3]))
        return path_ok and (len(rest) == 2 or with_pr)
    if rest[:1] == ["lease"]:
        if rest[1:] == ["--show"]:
            return True
        return (
            len(rest) == 3
            and rest[1] in ("--take", "--release")
            and bool(SESSION_NAME.fullmatch(rest[2]))
        )
    return False


def route_form(words: list[str], cwd: object) -> bool:
    """`python3|python scripts/agk/route.py --all` or `... --pr <n>`, the project's own regular
    file (brief #1263 answer 1); the mode is judged by `route_allowed`."""
    if len(words) not in (3, 4) or words[0] not in ("python3", "python"):
        return False
    rest = words[2:]
    if rest != ["--all"] and not (
        len(rest) == 2 and rest[0] == "--pr" and bool(MERGE_PR.fullmatch(rest[1]))
    ):
        return False
    return own_script(words[1], cwd, ROUTE_SCRIPT)


def shared_evidence_folder() -> str | None:
    """The real path of `<git common dir>/agk-evidence` of the project's clone, or None."""
    root = project_root()
    proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "-C", root, "rev-parse", "--git-common-dir"],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    common = proc.stdout.strip()
    if proc.returncode != 0 or not common:
        return None
    return os.path.realpath(os.path.join(root, common, EVIDENCE_FOLDER))


def evidence_record_ok(path: str) -> bool:
    """RECORD is an existing regular file of a scratch directory or directly in the clone's shared
    evidence folder, named by its absolute path with no link and no `..` on the way."""
    if not path or "\0" in path or not os.path.isabs(path):
        return False
    if os.path.realpath(path) != os.path.normpath(path) or not os.path.isfile(path):
        return False
    if scratch_dir(path) is not None:
        return True
    folder = shared_evidence_folder()
    return folder is not None and os.path.dirname(os.path.normpath(path)) == folder


def evidence_body_ok(path: str) -> bool:
    """`--body FILE` is an existing regular file of a scratch directory, named by its absolute
    path with no link and no `..` on the way (brief #1566, ADR-0656)."""
    if not path or "\0" in path or not os.path.isabs(path):
        return False
    if os.path.realpath(path) != os.path.normpath(path) or not os.path.isfile(path):
        return False
    return scratch_dir(path) is not None


def evidence_form(args: list[str]) -> bool:
    """`check [RECORD] --head <7 to 40 hex> [--sample <n>] [--pr <n>] [--body <scratch file>]
    [--json]`, each option at most once and in any order, RECORD at most one (brief #1281 answer 1,
    brief #1566, brief #2329); both forms only read."""
    if not args or args[0] != "check":
        return False
    seen: set[str] = set()
    records: list[str] = []
    i = 1
    while i < len(args):
        arg = args[i]
        if arg in seen:
            return False
        if arg in EVIDENCE_VALUES:
            if i + 1 >= len(args) or not EVIDENCE_VALUES[arg].fullmatch(args[i + 1]):
                return False
            seen.add(arg)
            i += 2
        elif arg == "--body":
            if i + 1 >= len(args) or not evidence_body_ok(args[i + 1]):
                return False
            seen.add(arg)
            i += 2
        elif arg == "--json":
            seen.add(arg)
            i += 1
        elif arg.startswith("-") or records:
            return False
        else:
            records.append(arg)
            i += 1
    return "--head" in seen and all(evidence_record_ok(r) for r in records)


def evidence_command(words: list[str], cwd: object) -> bool:
    """`python3|python scripts/agk/evidence.py check ...`, the project's own regular file, in the
    two forms of `evidence_form`; the mode is judged by `evidence_allowed`."""
    if len(words) < 3 or words[0] not in ("python3", "python"):
        return False
    return evidence_form(words[2:]) and own_script(words[1], cwd, EVIDENCE_SCRIPT)


def evidence_allowed(words: list[str], cwd: object) -> bool:
    """The evidence check while the project is in local mode only (brief #1281, Verdict on 09f9127):
    without a matching record it runs the head's governance and a test sample in a temporary
    worktree with the conductor's environment, so it is not a read."""
    return evidence_command(words, cwd) and local_mode_here()


def local_mode_here() -> bool:
    """The project is in local mode as `route.py` decides it (`route.record_open`, reused); a
    reading that fails is CI mode, so the command stays refused."""
    root = project_root()
    repo = origin_repo(root)
    if repo is None:
        return False
    try:
        import route  # read only for this command: it imports most of the kit

        return route.record_open(repo, Path(root)) is True
    except Exception:  # noqa: BLE001 - any failure of the reading fails closed
        return False


def route_allowed(words: list[str], cwd: object) -> bool:
    """The router's two forms while the project is in local mode (brief #1263, ADR-0534)."""
    return route_form(words, cwd) and local_mode_here()


def configured_adapter() -> str | None:
    """The start adapter (`launch.start_adapter`: `[autopilot] adapter` when that table exists,
    else `[flow] launch_adapter`, brief #2548) when it is set and `auto_start = true` both in the
    checkout and at `origin/<default_branch>` (as last fetched, with no network call here), with
    the same adapter, else None: turning the setting off on the default branch stops a conductor
    whose checkout is older. An agk.toml that cannot be read, a setting of the wrong kind or a
    default branch git cannot read gives None (brief #331, the verdict on 2d53a5d)."""
    if START_SETTINGS is None:
        return None
    root = Path(project_root())
    try:
        here = START_SETTINGS(root)
        there = START_SETTINGS(root, f"origin/{launch.default_branch(root)}")
    except launch.CheckError:
        return None
    if here != there or here[0] is not True:
        return None
    return here[1]


def launch_allowed(words: list[str], cwd: object) -> bool:
    """`python3 scripts/agk/launch.py prompts --plan <scratch file>`, with `--adapter <command>`
    after it only when that command is the configured `launch_adapter` (brief #331, ADR-0190), or
    the one word `--job` after it: the job text of a start with no adapter (brief #2057)."""
    if len(words) not in (5, 6, 7) or words[0] != "python3" or words[2:4] != ["prompts", "--plan"]:
        return False
    if not own_script(words[1], cwd, LAUNCH_SCRIPT) or scratch_text(words[4]) is None:
        return False
    if len(words) < 7:
        return words[5:] in ([], ["--job"])
    adapter = configured_adapter()
    return words[5] == "--adapter" and adapter is not None and words[6] == adapter


def role_allowed(words: list[str], cwd: object) -> bool:
    """`python3 scripts/agk/launch.py role --role steward --session <ID>`, with `--adapter
    <command>` after it only when that command is the configured `launch_adapter`: the conductor's
    one start of the steward (SPEC-0059 rule 2, brief #1322, ADR-0559); never another role."""
    if len(words) not in (7, 9) or words[0] != "python3" or words[2:6] != [
        "role", "--role", "steward", "--session"
    ]:  # fmt: skip
        return False
    if not SESSION_NAME.fullmatch(words[6]) or not own_script(words[1], cwd, LAUNCH_SCRIPT):
        return False
    if len(words) == 7:
        return True
    adapter = configured_adapter()
    return words[7] == "--adapter" and adapter is not None and words[8] == adapter


def stuck_check_allowed(words: list[str], cwd: object) -> bool:
    """The two read-only checks of a stuck builder (brief #1355 answer 4, ADR-0568): exactly
    `gh api rate_limit` with at most one `--jq <filter>`, and `python3|python scripts/agk/lock.py
    status [--name <name>]`, the project's own regular file; no other form of either."""
    if words[:3] == ["gh", "api", "rate_limit"]:
        rest = words[3:]
        return rest == [] or (len(rest) == 2 and rest[0] == "--jq" and bool(rest[1]))
    if len(words) not in (3, 5) or words[0] not in ("python3", "python") or words[2] != "status":
        return False
    if len(words) == 5 and not (words[3] == "--name" and SESSION_NAME.fullmatch(words[4])):
        return False
    return own_script(words[1], cwd, LOCK_SCRIPT)


def auto_merge_on_both() -> bool:
    """`[flow] auto_merge` reads `on` in the checkout's agk.toml and at `origin/<default_branch>`
    as last fetched (no network call here); anything that cannot be read is off (brief #531)."""
    if AUTO_MERGE is None or START_SETTINGS is None:
        return False
    root = Path(project_root())
    try:
        here = launch.checkout_text(root)
        there = launch.text_at(root, f"origin/{launch.default_branch(root)}")
        texts = [here, there]
        return all(x is not None and AUTO_MERGE(tomllib.loads(x)) == "on" for x in texts)
    except (launch.CheckError, tomllib.TOMLDecodeError):
        return False


def merge_allowed(words: list[str], cwd: object) -> bool:
    """`python3|python scripts/agk/merge_cleared.py --pr <n> --sha <40 hex>`, the project's own
    regular file, with `auto_merge` on in both places (brief #531, SPEC-0039 rule 8)."""
    if len(words) != 6 or words[0] not in ("python3", "python"):
        return False
    if words[2] != "--pr" or words[4] != "--sha":
        return False
    if not MERGE_PR.fullmatch(words[3]) or not MERGE_SHA.fullmatch(words[5]):
        return False
    return own_script(words[1], cwd, MERGE_SCRIPT) and auto_merge_on_both()


def guarded_merge(payload: object) -> bool:
    """The tool call is the one guarded merge command that the conductor may run, or its merge
    queue (brief #643 build (b)), which merges only through it."""
    if not isinstance(payload, dict) or payload.get("tool_name") != "Bash":
        return False
    data = payload.get("tool_input")
    command = data.get("command") if isinstance(data, dict) else None
    words = tokens_of(command) if isinstance(command, str) else None
    if not words:
        return False
    if merge_allowed(words, payload.get("cwd")):
        return True
    return queue_form(words[2:]) is not None and routine_allowed(words, payload.get("cwd"))


def body_path_not_absolute(command: object) -> bool:
    """A comment `POST` whose `body=@` file is not an absolute path (brief 284, field note)."""
    words = tokens_of(command) if isinstance(command, str) else None
    if not words or words[:2] != ["gh", "api"] or not is_post(words):
        return False
    args = words[2:]
    return any(
        flag in FILE_FIELDS
        and value.startswith("body=@")
        and not os.path.isabs(value[len("body=@") :])
        for flag, value in zip(args, args[1:], strict=False)
    )


def body_file_missing(command: object) -> bool:
    """A comment `POST` whose `body=@` file is an absolute path inside a scratch directory but no
    regular file (brief #2525 answer 4: `stall.md` posted before it was written)."""
    words = tokens_of(command) if isinstance(command, str) else None
    if not words or words[:2] != ["gh", "api"] or not is_post(words):
        return False
    args = words[2:]
    return any(
        flag in FILE_FIELDS
        and value.startswith("body=@")
        and os.path.isabs(path := value[len("body=@") :])
        and scratch_dir(path) is not None
        and not os.path.isfile(path)
        for flag, value in zip(args, args[1:], strict=False)
    )


def in_folder(where: object, home: str) -> bool:
    """`where`, an absolute path, is the scratch folder `home` itself (brief #1758)."""
    return isinstance(where, str) and os.path.isabs(where) and os.path.realpath(where) == home


def bash_allowed(command: object, shadow: bool = False, cwd: object = None) -> bool:
    if not isinstance(command, str):
        return False
    target = None
    if found := CD_PREFIX.match(command):  # `cd <scratch> && ` before the clean run (ADR-0736)
        target, command = found.group(1), command[found.end() :]
        if not command.startswith(ENV_PREFIX):
            return False
    clean = command.startswith(ENV_PREFIX)
    words = tokens_of(command[len(ENV_PREFIX) :] if clean else command)
    if not words:
        return False
    if clean:
        home, rest = words[0], words[1:]
        if rest and rest[0].startswith(BASE_VAR):  # one optional AGK_BASE=<sha>, nothing else
            if not SHA.fullmatch(rest[0][len(BASE_VAR) :]):
                return False
            rest = rest[1:]
        if not rest or not exact_scratch(home):
            return False
        if governance_form(rest, isolated=True):  # the resolver's gate, run in that scratch
            return in_folder(cwd if target is None else target, home)
        return target is None and run_allowed(rest, home)
    if words[0] == "git":  # `git remote get-url origin`: the conductor's alone (brief #2530)
        return (not shadow and words[1:] == ORIGIN_URL) or git_judged(words, cwd)
    if words[0] == "cd":  # into the cloud job's checkout of this repository (Q-2490-1 A)
        return len(words) == 2 and same_repo(words[1])
    if words[0] == "gh":
        if len(words) < 3 or words[1] != "api":
            return False
        if words[2] == "rate_limit":
            return stuck_check_allowed(words, cwd)
        if shadow and is_post(words):
            return shadow_post_ok(words)
        if is_post(words) and brief_post_ok(words):
            return True
        if is_post(words) and any(a in FILE_FIELDS for a in words[2:]):
            return conductor_file_post_ok(words)
        return gh_api_allowed(words)
    if words[0] == "date":
        return all(w == "-u" or w.startswith("+") for w in words[1:])
    if shadow and words[0] == "python3":
        return words[2:] in SHADOW_SLOT_FORMS and own_script(words[1], cwd, SESSION_SCRIPT)
    if words[0] in ("python3", "python") and not shadow:
        return (
            queue_allowed(words, cwd)
            or routine_allowed(words, cwd)
            or launch_allowed(words, cwd)
            or role_allowed(words, cwd)
            or merge_allowed(words, cwd)
            or route_allowed(words, cwd)
            or evidence_allowed(words, cwd)
            or stuck_check_allowed(words, cwd)
            or promote_allowed(words, cwd)
            or close_allowed(words, cwd)
            or lens_allowed(words, cwd)
            or acceptance_allowed(words, cwd)
            or report_allowed(words, cwd)
        )
    return False


def decide_launcher(payload: dict) -> str | None:
    """The launcher's denial text, or None to allow (brief #2521 answer 1): its own steps only."""
    tool = payload.get("tool_name")
    data = payload.get("tool_input")
    data = data if isinstance(data, dict) else {}
    if str(tool or "").casefold() == "powershell" or tool in WRITE_TOOLS:
        return LAUNCHER_RULE
    if tool == "Bash":
        return None if launcher_bash(data.get("command"), payload.get("cwd")) else LAUNCHER_RULE
    return None


def decide(payload: dict, shadow: bool = False) -> str | None:
    """A denial text, or None to allow."""
    tool = payload.get("tool_name")
    data = payload.get("tool_input")
    data = data if isinstance(data, dict) else {}
    if str(tool or "").casefold() == "powershell":  # brief #1763: one reader per tool
        return POWERSHELL_RULE
    if tool in WRITE_TOOLS:
        target = data.get("file_path")
        ok = tool == "Write" and isinstance(target, str) and scratch_dir(target) is not None
        return None if ok else WRITE_RULE
    if tool == "Bash":
        if message := confirmed_denial(data.get("command")):
            return message
        if not shadow and (message := verdict_denial(data.get("command"))):
            return message
        command = data.get("command")
        if bash_allowed(command, shadow, payload.get("cwd")):
            return None
        words = tokens_of(command) if isinstance(command, str) else None
        if not shadow and words and route_form(words, payload.get("cwd")):
            return ROUTE_RULE  # the form is right, the mode is not (brief #1263 (c))
        if not shadow and words and evidence_command(words, payload.get("cwd")):
            return EVIDENCE_RULE  # the form is right, the mode is not (brief #1281)
        if body_file_missing(command):
            return MISSING_RULE
        return PATH_RULE if body_path_not_absolute(command) else BASH_RULE
    return None


def main() -> int:
    no_rate_wait()  # brief #2608: this process is the hook's
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        payload = None
    arguments = sys.argv[1:]
    decision = "deny"
    if arguments not in ([], ["--shadow"], ["--launcher"]):  # an unknown argument fails closed
        reason = BASH_RULE
    elif arguments == ["--launcher"]:  # brief #2521 (ADR-1029): the cloud launcher's own list
        reason = decide_launcher(payload) if isinstance(payload, dict) else LAUNCHER_RULE
    else:
        shadow = arguments == ["--shadow"]
        reason = decide(payload, shadow) if isinstance(payload, dict) else BASH_RULE
        if reason is None and not shadow and guarded_merge(payload):
            decision, reason = "allow", ALLOW_RULE  # lifts the builders' ask entries (verify)
    if reason and decision == "deny":  # brief #1410: each denial is kept, redacted
        role = {"--shadow": "shadow", "--launcher": "launcher"}.get("".join(arguments), "conductor")
        keep_refusal(payload, "conductor guard", reason, role, globals())
    if reason:
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": decision,
                        "permissionDecisionReason": reason,
                    }
                }
            )
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
