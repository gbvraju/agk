# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""What a builder session reads from GitHub: its verdicts and its next brief (SPEC-0030).

    python3 session.py watch --pr N [--interval S] [--timeout S]
    python3 session.py watch --merged N [--interval S] [--timeout S]
    python3 session.py next --session ID
    python3 session.py queue --role conductor|builder|person|merger [--author LOGIN]
    python3 session.py review-queue [--all | --fingerprint]
    python3 session.py resume --pr N
    python3 session.py summary --pr N --file FILE
    python3 session.py ids [--exclude-pr N]
    python3 session.py demand
    python3 session.py push-check
    python3 session.py slot (--take | --renew | --release | --next) SLOT

`watch` polls with `gh api --method GET` and exits 0 with one line: `verdict <kind> <sha> (comment
<id>)` for a verdict by a listed author that names a prefix of the current head and is newer than
the newest comment seen at the start, `merged #N` or `closed #N`; with `--timeout` and no event it
prints `timeout` and exits 3. `--pr` also ends with `conflict #N` when the pull request
conflicts with its base (`mergeable_state` dirty), since CI does not start on it.
`--merged N` waits on that pull request alone and ignores comments. `--pr` also ends with
`correction #n (comment id): <first line>` on a `Correction:` comment by a listed author, newer
than the start, on the pull request or on the brief named by its `Brief: #n` line (SPEC-0032 rule
10), and with `label <name>` (or `label none`) when the `agk:` label that the router sets
(SPEC-0032) changes from the one it read at its first poll. Brief #1112 (ADR-0475): `--pr` also
ends with `answer <Q-id> (comment <id>)` on an `Answer: Q-…` or `Maintainer answer: Q-…` by a
listed verdict author or spec approver that names a Q id of an earlier `Question:` by the pull
request's author, and with `approve <head7> SPEC-nnnn` on a new `Approve: <sha> SPEC-nnnn` by a
spec approver that names the current head. It prints its event and exits (no
loop): each event is one wake. `queue` prints `#N <label>` for each open pull request whose router
label belongs to the role (conductor: `agk:review`, `agk:ci-red`, not drafts; builder:
`agk:handover` first (amendment 162), then `agk:build`, `agk:fix`, `agk:conflict`, `agk:ci-red`,
`agk:reprove` (brief #1740), of
`--author` when given; person: `agk:question`, `agk:approve`, `agk:owner-merge`, `agk:parked`;
merger: `agk:merge-ready`, `agk:ready`), or `empty`, so a session that starts or restarts resumes
from GitHub with one GET.
`review-queue` (brief 306) prints, read-only, the open pull requests that need a conductor's verdict
and why, one line `#N <head7> review: <reason>; ...` each, or `empty`: a pull request labelled
`agk:review`; one with a `Question:`, `Report:`, `Correction:` or `Maintainer answer:` comment
created or edited after the last verdict; one whose head differs from the last verdict's (or with
none yet); one whose checks are green under a stale `agk:ci-running` label. Never twice on one head:
a verdict that names the head, with no such comment after it, skips the pull request whatever its
label; a draft and checks still running (whatever the label) skip it too, except that a draft with a
`Question:` comment created or edited after the last verdict is listed with the reason `question
on a draft`, whatever its head, label or checks (brief 350). Brief 408: after the pull requests
it lists each `Request: <session> ...` on the one open `agk-conductor` issue with no
`Assign: <session> ...` by a listed author after it, as `request <session> (comment <id>)
waiting <minutes>m`, and each open `agk-brief` issue with a live `taken:`, no open pull request
with its `Brief: #n` line and a `Question:` comment created or edited after the brief's last
comment by a listed author (a session's own `Question:`, `taken:`, `released:` and `taken over:`
lines are no answer), as `#<brief> question on a brief`. Required checks that
have not reported skip it under `agk:ci-running` and add the reason `checks not reported` under
any other label. `--all` adds a line `#N <head7> skip: <why>`
for each other open pull request; `--fingerprint` prints only `fingerprint <sha256>` of the heads,
labels, draft flags, comment times (a draft's too), check states, and the waiting requests and
brief questions (their ids and times, never the minutes waited), which changes only when the
queue does, so a loop wakes the conductor only then. With `[flow] auto_merge = true` on the
default branch (brief #531, SPEC-0039 rule 9), a pull request that would be skipped for a verdict
on its head, whose latest `Verdict:` comment is exactly `Verdict: cleared <its full head>`, is
listed as `#N <head7> cleared, not merged`, and the conductor runs `merge_cleared.py` for it again.
Brief #1251 build (b) (ADR-0548): every GET goes through a read cache, one file per repository in
the temp folder (`AGK_READ_CACHE` names another folder, `off` turns it off), that sends the last
ETag as `If-None-Match` and reuses the kept body on a 304, which GitHub does not count against its
rate limit; the waits read comments `since` the newest seen, merged by id, and back off from
`--interval` to 300 s while nothing changes; `plan --if-changed` reuses the last plan while the
newest change on GitHub, the commit and `agk.toml` are the same (30 minutes at most); `rollover`
moves the `agk-conductor` issue past 500 comments to a new one, linked `Continued in #<n>`, which a
wait follows, and every reader takes the newest open issue with that label.
A wait never goes silent (brief #210): when GitHub cannot be read for 5 polls in a row it prints
`error: <what> cannot be read` and exits 4, and `--assign` prints `waiting on #<issue> since
<id>` when it starts. `--assign` also takes at once the newest `Assign:` for the session posted
between its previous `Request:` and its current one, unless the session has a `taken:` on any
brief after it (brief #252). When `gh` says it could not connect, the line is
`github-unreachable: <what> cannot be read; local head <sha> not pushed; next: push, then post the
Report:/Question:`; a rate limit is waited out to the reset time that GitHub reports and does
not end a wait (answer 6).
`next` prints the first free `agk-brief` issue and the line `take it with: session.py claim
--session ID --brief N`, and posts nothing (brief #440, ADR-0236); `claim`, `next --take` and
`after` take it with the one comment `taken: <ID> <YYYY-MM-DD>`, the only POST of this script
besides `taken over:` and `tell`; with none left `next` prints `no brief` and exits 1. This
is the only script that calls GitHub; no check does. Messages name the rule, never a value.
SPEC-0034: `next` takes nothing and prints `full <open>/<max>` when `max_builders` builder pull
requests are open (rule 1), skips a brief whose `Touches:` overlaps an open builder pull request or
a taken brief and orders the rest by `Priority:` (rule 3), writes the numbers it reserves into its
take (`reserves ADR-0124`, rule 4) and frees a take after `claim_hours` or a `released:` comment
(rule 5). `ids` prints the next free numbers as one JSON line (rule 4), `demand` how many sessions
a launcher may start (rule 6) and `push-check` the files in which the head conflicts with the
default branch (rule 7b, exit 1).
Brief #327: `tell --session ID --text MESSAGE` posts one comment `Tell: <ID> <message>` on the one
open `agk-conductor` issue (one line of at most 300 characters, never starting with `Approve:`,
`Confirmed:` or `Verdict:`; a refusal names the rule, never the text); `inbox --session ID` (GET
only) prints the `Tell:` lines for the session by a listed verdict author since its last
`Request:` or since the inbox last printed one, and keeps that mark in the git directory;
`watch --assign` prints each new `Tell:` line for the session while it waits.
Brief #348 build (c) (Q-348-2, ADR-0218): while `agk.toml` of the default branch sets
`paused = true`, `claim`, `next`, `queue`, `watch` (all three forms) and `after` (which may take a
brief) print one line that starts `agk paused` and names the setting, read and write nothing on
GitHub and exit 5. The default branch is the ref `origin/<default_branch>`, which session rule 33's
fetch keeps current, never the session's own branch; without that ref the checkout's `agk.toml` is
read.
Brief #424 (ADR-0229): `mine --session ID (--pr N | --brief N)` (GET only) prints `mine` and exits 0
when the session holds a live take of the brief (any build of it), for a pull request the brief
that its `Brief: #n` line names; otherwise it prints `not mine: #<brief> belongs to <session>` (the
oldest live take of another session), `not mine: #<brief> has no live take`, or, for a pull request
without that line, `not mine: #<pr> names no brief`, and exits 1. A read that fails exits 2.
Brief #548 (ADR-0272): `tidy [--apply] [--json]` lists each linked worktree and local branch as
`remove <path> <branch> #<pr> merged|closed` or `kept: <reason> (<path> <branch>)`, and with
`--apply` removes the candidates: a builder branch (`[tidy] branch_prefix` and a number) whose pull
requests (one GET each) are all merged or closed, whose tip is the newest one's head, with a clean,
unlocked worktree holding no ignored file outside the `[tidy] caches` and unchanged for
`[tidy] min_idle_minutes` (60), that is neither the current one nor the main clone, and that no
live lock or queue record names. A read failure keeps
the item; never `--force`, never a remote branch; refused while paused.
With `--helpers` (brief #2297, ADR-0952) only the steward's helper worktrees (`agk-setup-settings`,
`agk-vision`, `agk-design`, `agk-proto`) are candidates, on any branch, merged only, no idle wait.
Brief #623 (SPEC-0045 rule 4, ADR-0289): `kind --brief N` (GET only, posts nothing) prints one line
`kind: <kind>` from the brief's `Size:` and `Touches:` lines alone: `design` for a missing, repeated
or unreadable line, a brief that cannot be read, or a glob that may match a design path (`**`, the
requirements, specs, ADRs, constitution, `.github/`, the reviewers file, the hooks, the merge path
or a guard file, Q-S0045-4); `small` for `Size: S` whose every glob may match no protected class of
`config/protected-paths.txt` but the test folders; `build` otherwise. Never `review` or
`mechanical`. Amendment 165 (brief #1099, ADR-0470): a glob of the brief's own new ADR (an `ADR-<n>`
of its one `Reserved:` line, not yet in `docs/adr/`) is not a design path.
Brief #1099 (SPEC-0045 rules 3 and 5, ADR-0470): `route --brief N` (GET only, posts nothing) prints
`route: <tier> <effort> task <label>` (or `flag`, or `slots <s...>`) for the tier of the brief's
kind, with ` via <tier>` when that tier has no route of its own, or `route: none` with no
`[models.routes]` table, when the caller uses today's one route.
Brief #700 (ADR-0330): `prompt --brief N [--session ID] [--follow-up TEXT]` (GET only, two reads:
the brief and its comments) prints the builder's standing prompt from the kit's files, so that a
project's scheduled builder and the conductor's re-fire use one text and nothing is kept by hand:
the item line with the brief's reserved numbers (its `Reserved:` lines and the `reserves` of its
takes; `none` without any) and the session name when given, the files to read first, the
secret-scan deferral line of `prepush.py`, the session rules that bind a builder quoted from
`config/session-rules.md` (`BUILDER_RULES`; a number the project's file lacks is a note on stderr),
and the body lines of CLAUDE.md item 7 read from `config/core-rules.md` (a file without the item
fails). `--follow-up TEXT` (one line, never a verdict) replaces the stop on an existing pull
request with the follow-up for it. The title of a brief never goes into the prompt.

Brief #1282 (ADR-0543): `watch --pr N` parks the pull request when its owner wait passed (a
`Question:` for the maintainers, an `Owner needed:` or `agk:approve` unanswered (never an
`owner-merge` item, brief #1733) for `[flow] owner_wait_minutes`, or at once inside
`owner_rest_hours` at `owner_utc_offset`): one label write `agk:parked`, one comment
`Parked-by: wait <Q-id>`, and it prints `parked #<n> <Q-id>` and the `next:` line that names
the builder's hand-over and `session.py after`. A parked pull request holds no builder slot, and
`next` offers an unparked one (an `Unparked-by:` its author has not spoken after) before stalled
pull requests and new briefs.

Brief #1733 (ADR-0722): an `owner-merge` item (the conductor's `Owner needed:` naming
`merge_cleared.OWNER_COMMAND` for the pull request on a cleared head, or the label) is never
parked: `watch --pr N` prints `owner-merge #<n>` and the same `next:` hand-over line, and writes
nothing; a pull request labelled `agk:owner-merge` holds no builder slot.

Brief #1567 (ADR-0657): on the owner's own pull request (a `Flow: owner change` line and no live
take of its brief newer than the `Owner needed:` and not handed over, or a spec approver's with no
take ever), the author's ready `Report:` on the current head ends an `owner-needed` park, with one
`Unparked-by: report <sha12>`; never a Q id.

Brief #1784 (ADR-0747): `ask-lines --pr N` (GET only) prints `<key>: <line>`, the one line
(`closing_line`) that closes each open owner item, or `none`. A `Question: Q-<id> for the
maintainers (not blocking): ...` that the newest verdict on the head also calls not blocking is
item `nb:<Q-id>`: listed, never parked; a park written for it is lifted with one
`Unparked-by: not-blocking Q-<id>`.

Brief #2137 (ADR-0885): `Owner ask withdrawn: <comment id>: <reason>`, by the listed author of that
`Owner needed:`, closes it in the router and the owner wait; a park held only by it is lifted with
one `Unparked-by: withdrawn <comment id>`, the withdrawal's id.

Brief #1968 (ADR-0815): an owner-wait park holds until every Q id its `Owner needed:` asks is
answered after it, an approval ask is the wait's item from the comments (never from the
`agk:approve` label the park makes the router remove), and `ask-lines` prints one line per open id.

Brief #1310 (ADR-0554): `watch --pr N` and `watch --assign ID` take `--until-event`: they return
only on an event, printing every event line of one read, or after `[flow] wake_minutes` (110 by
default) with `renew: no event` (exit 0); a slot's lease is renewed by the wait every 240 s, so
the 300 s bound of a slot's `watch --assign` is lifted. `summary --pr N --file FILE` posts the pull
request's one working summary, `Summary: <head>` and the file (at most `[flow] summary_lines`
lines, 25 by default), and edits it in place on the next run; `resume --pr N` prints it with the
command for the diff since its head, or the newest `Report:` of the author when there is none.

Brief #1389 (ADR-0586): `summary` refuses a file with no line that starts with one of its fixed
sections, `Decisions and why:`, `Alternatives rejected:`, `Risks:`, `How to run the tests:` and
`Where it is stuck:`, naming the section and posting nothing.
"""

from __future__ import annotations

import atexit
import contextlib
import hashlib
import http.client
import io
import json
import math
import os
import re
import secrets
import shutil
import ssl
import stat
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import tempfile
import time
import tomllib
from collections.abc import Callable, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import usage  # brief #2435: the measured Report line
from check_specs import CONTEXTS, CONTEXTS_PREFIX, CONTEXTS_RULE, contexts_problems
from common import (
    PAUSED_LINE,
    UNREACHABLE,
    CheckError,
    _verify,
    agent_apps,
    config_source,
    covered_fix_list,
    final_accepts,
    git,
    load_config,
    main_folder_refusal,
    next_free_ids,
    option_pairs,
    paused,
    personal_table,
    repo_root,
    required_checks,
    root_hint,
    shared_main,
    show,
    utf8_output,
    who_fields,
    without_who,
)
from facts import ORIGIN
from metrics import (
    SIGNALS_DIR,
    SIGNALS_FILE,
    author_of,
    counted_authors,
    latest_verdict_body,
)
from reviewers import (  # Q-1784-1: the sidecar answer reader
    APPROVE,
    derived_only,
    solo_person,
    spec_approvers,
    verdict_authors,
)

from config import (
    BRIEF_CODE_PATHS,
    MODEL_KINDS,
    REVIEW_MINUTES,
    ProviderRefused,
    brief_code_paths,
    brief_study_fails_from,
    capacity_settings,
    caps_settings,
    model_routes,
    model_settings,
    next_provider,
    owner_wait_settings,
    route_of,
)

NAME = "session"
USAGE = (
    "usage: session.py watch (--pr N [--since ID] [--session ID] | --merged N | --assign ID)\n"
    "                        [--interval S] [--timeout S] [--until-event]\n"
    "       session.py next --session ID [--take]\n"
    "       session.py claim --session ID --brief N [--build X]\n"
    "       session.py claim --session ID --brief N --record-only --pr P\n"
    "       session.py after --session ID\n"
    "       session.py queue --role conductor|builder|person|merger [--author LOGIN]\n"
    "       session.py review-queue [--all | --fingerprint]\n"
    "       session.py resume --pr N\n"
    "       session.py summary --pr N --file FILE\n"
    "       session.py report --pr N --file FILE\n"
    "       session.py ids [--exclude-pr N]\n"
    "       session.py demand\n"
    "       session.py plan [--json] [--record] [--if-changed] | plan --what-if DIR\n"
    "       session.py push-check\n"
    "       session.py slot (--take | --renew | --release | --next) SLOT\n"
    "       session.py tell --session ID --text MESSAGE\n"
    "       session.py rollover\n"
    "       session.py inbox --session ID\n"
    "       session.py mine --session ID (--pr N | --brief N)\n"
    "       session.py kind --brief N\n"
    "       session.py route --brief N\n"
    "       session.py prompt --brief N [--session ID] [--follow-up TEXT]\n"
    "       session.py tidy [--apply] [--json] [--helpers]\n"
    "       session.py fallback --kind KIND [--after LABEL]\n"
    "       session.py ask-lines --pr N"
)
COMMANDS = (
    "watch",
    "summary",
    "report",
    "next",
    "claim",
    "after",
    "queue",
    "review-queue",
    "resume",
    "ids",
    "demand",
    "plan",
    "push-check",
    "slot",
    "tell",
    "rollover",
    "inbox",
    "mine",
    "kind",
    "route",
    "prompt",
    "tidy",
    "fallback",
    "ask-lines",
)
PAGE = 100
NETWORK_RETRIES = 2  # a GET that could not connect is tried again at most twice (ADR-1047)
NETWORK_WAIT = 0.5  # seconds before each such try: a failing read gains about one second
PAUSED_EXIT = 5
PAUSED_COMMANDS = frozenset({"claim", "next", "queue", "watch", "after", "slot", "rollover"})
PAUSED_REFUSAL = (
    f"{PAUSED_LINE} (setting: paused in agk.toml of the default branch): session.py claims, takes,"
    " lists and waits on nothing; remove the line `paused = true` to resume"
)
LABEL = "agk-brief"
HOLD = re.compile(r"Hold: #(\d+) +(\S.*)")  # amendment 142: the owner's hold of a brief
RELEASE = re.compile(r"Release: #(\d+)(?: .*)?")
HELD_PREFIX = "held by the owner: "
STALE_LABEL = "agk-stale"
STALE_LINE = "Status: stale"
PARKED_LABEL = "agk:parked"
PARKED_PREFIX = "Parked:"
MAX_BUILDERS = 3
CLAIM_HOURS = 4
FALLBACK = r"(?: \(conductor fallback\))?"  # ADR-0431 decision 3: read as the same verdict
VERDICT = re.compile(rf"Verdict: (cleared|fix list|rejected) ([0-9a-f]{{7,40}}){FALLBACK}")
NUMBER = r"(?:REQ-\d{3}|SPEC-\d{4}|ADR-\d{4})"
BUILD = r"(?: build \(([A-Za-z0-9._-]+)\))?"
RUN_MARK = r"[0-9a-f]{12}"  # the run a take names (brief #2239, ADR-0922); optional for old takes
TAKE = re.compile(
    rf"taken: (\S+) (\d{{4}}-\d{{2}}-\d{{2}}){BUILD}(?: run (?P<run>{RUN_MARK}))?(?: retakes)?"
    rf"(?: reserves (?P<reserves>{NUMBER}(?:, {NUMBER})*))?"
)
# Brief #2330 (ADR-0964, amendment 297): a take that records one head of pull request P and
# changes no file. TAKE never reads it, so it holds no `Touches:` overlap of its own.
RECORD_TAKE = re.compile(
    r"taken: (\S+) (\d{4}-\d{2}-\d{2}) record-only #(\d+) at (?P<head>[0-9a-f]{12})"
)
RECORD_OPTION = "(option: --record-only)"
RECORD_ONLY_REFUSED = (
    f"record-only needs an open pull request of this brief with no record {RECORD_OPTION}"
)
RECORD_CI = "CI is the evidence (setting: execution)"
RECORD_PUSH = f"refused: a record-only take pushes no new commit {RECORD_OPTION}"
SILENT_MINUTES = 30  # `[flow] silent_minutes`, the window of a second run (conductor.SILENT)
FOOTER = re.compile(r"\n+---\n_Generated by \[Claude Code\]\([^)\n]*\)_\s*$")
RULES_FILE = "config/session-rules.md"
RELEASED = re.compile(rf"released: (\S+){BUILD}")
# Brief #2337 (ADR-0968, amendment 298): a builder that stopped blocked with no pull request.
BLOCKED_REPORT = re.compile(r"Report: none handing over: blocked: \S.*")
ASSIGN = re.compile(
    r"Assign: (\S+) (none|#(\d+)(?: build \(([A-Za-z0-9._-]+)\))?"
    r"(?: pr #(\d+) (fix list|merge of main))?)"
)
REVIEW = re.compile(r"Review: (r[1-9]\d*) #([1-9]\d*) ([0-9a-f]{40})")  # ADR-0431 decision 2
ASSIGN_LABEL = "agk-conductor"
TELL = re.compile(r"Tell: (\S+) (.+)")
TELL_LIMIT = 300
TELL_REFUSED = re.compile(r"\s*(?:Approve|Confirmed|Verdict):", re.IGNORECASE)
ZERO_WIDTH = re.compile("[\u200b-\u200f\u2060\ufeff]")  # read as nothing before the start check
ASSIGN_MODES = ("conductor", "next")
BRIEF_LINE = re.compile(r"Brief: #(\d+)")
TOUCHES = re.compile(r"Touches: (.+)")
ADDS = re.compile(r"Adds: (.+)")
BROAD = re.compile(r"Broad: \S.*")
SENTENCE = re.compile(r'Sentence: "(.*)"')
DEPENDS = re.compile(r"Depends-on: #(\d+)")
SIZE = re.compile(r"Size: [SML]")
WAVE = re.compile(r"Wave: ([1-9]\d*)")
MILESTONE_WAVE = re.compile(r"Wave ([1-9]\d*)\b")
NUMBERED = re.compile(r"(\d+)\.\s+\S")
ADVANCES = re.compile(r"Advances: (new|REQ-\d{3}(?:, REQ-\d{3})*)")
PRIORITY = re.compile(r"Priority: ([0123])")  # 0 is valid in a brief only with `Measured:`
MEASURED = re.compile(r"Measured: (?=.*\bbefore\b)(?=.*\bafter\b)\S.*")
CORRECTION = re.compile(r"Correction:.*")
RED_TITLE = "The default branch is red"
ROUTER_LOGIN = "github-actions[bot]"  # the author of an issue opened with the job's token
ROUTER_PAIR = ("Advances: none", "Priority: 0")  # written only by the router (SPEC-0032 rule 7)
SESSION_ID = re.compile(r"[A-Za-z0-9._-]+")
STATE_PREFIX = "agk:"
UNSET = object()
ROLES = {  # amendment 150 item 4; agk:ready is the merger's until the next release (ADR-0385)
    "conductor": ("agk:review", "agk:ci-red"),
    "builder": (
        "agk:handover",
        "agk:build",
        "agk:fix",
        "agk:conflict",
        "agk:ci-red",
        "agk:reprove",  # brief #1740 (ADR-0725): a cleared head in SPEC-0050 rule 6's state
    ),
    "person": ("agk:question", "agk:approve", "agk:owner-merge", "agk:parked"),
    "merger": ("agk:merge-ready", "agk:ready"),
}
TAKEOVER = re.compile(r"taken over: (\S+) (\d{4}-\d{2}-\d{2})")
HEAD_VERDICT = re.compile(
    rf"Verdict: (cleared|fix list|rejected)(?: ([0-9a-f]{{7,40}}))?{FALLBACK}"
)
BUILDER_LABELS = frozenset(ROLES["builder"])
WAITING_LABELS = frozenset({*ROLES["person"], *ROLES["merger"]})
STALL_HOURS = 4
SAFE_REF = re.compile(r"[A-Za-z0-9._/-]+")
PROGRESS = re.compile(  # the step, then the usage ending of session rule 8 (SPEC-0049 rule 4)
    r"Progress: ([0-9a-f]{7,40}) done (\d+)/(\d+); next: (\S.*?)"
    r"(?:; Usage: (?:\d+ tokens(?: \([a-z0-9 ,]+\))?|not shown(?: \([a-z-]+\))?))?"
)
OVER_CAP = re.compile(r"Report: \S+ over cap (\d+(?:\.\d+)?)/\d+ (tokens|hours)\b.*")


LAST_ERROR = ""  # what `gh` said about the last failed call (empty after a good one)
CALLS = 0  # the `gh api` calls this run made (brief #1251 answer 5, ADR-0529)
CACHED = 0  # of them, the ones answered from the read cache (brief #1251 build (b))
MEMO: dict | None = None  # within one plan run, each GET read once (ADR-0529 decision 2)
RATE_LIMIT = re.compile(r"rate limit|HTTP 429", re.IGNORECASE)
HTTP_STATUS = re.compile(r"\(HTTP \d{3}\)")  # what `gh` adds when GitHub answered with a status
RATE_WAITS = 5  # rate limits waited out for one call before it counts as failed
RESET_SLACK = 1.0  # seconds after the reset time that GitHub reports
SECONDARY_WAIT = 60.0  # a secondary limit with no retry-after: 60 s, doubled per try (ADR-0565)
SECONDARY_CAP = 900.0  # a secondary wait is capped at 15 minutes, then the call fails
WRITE_GAP = 1.0  # seconds between two mutating calls of one process (brief #1335 answer 2)
WRITES = 0  # the mutating calls this run made (brief #1335 answer 3)
LAST_WRITE: float | None = None  # the monotonic time of the last mutating call
MUTATING = frozenset({"POST", "PATCH", "PUT", "DELETE"})
WAITS = 0  # the limits this run waited out (brief #1877 answer 2, ADR-0776)
WAITED = 0.0  # the seconds of those waits
LIMIT_SEEN: dict[str, str] = {}  # the last `x-ratelimit-*` headers a call of this run saw
RECORD_REFUSED = "github calls: the job summary cannot be written (setting: GITHUB_STEP_SUMMARY)"


LIMIT_KEYS = ("remaining", "limit")  # of the core limit that `rate_state` reads


def rate_state(limit: bool = False) -> Any:
    """The core limit that GitHub reports (`GET rate_limit` is free): (remaining, reset), the
    remaining None when not given; with LIMIT, (remaining, limit, reset), the limit None when not
    given (brief #1877 answer 1); None when it cannot be read."""
    proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["gh", "api", "--method", "GET", "rate_limit"],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    try:
        core = json.loads(proc.stdout)["resources"]["core"]
        left, most = (None if (v := core.get(k)) is None else float(v) for k in LIMIT_KEYS)
        return (left, most, float(core["reset"])) if limit else (left, float(core["reset"]))
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def count_call(method: str = "GET") -> None:
    """Brief #1877 answer 2 (ADR-0776): one GitHub call made outside `gh` (the router's writes and
    searches, the merger's direct calls), counted as `gh` counts its own."""
    global CALLS, WRITES
    CALLS += 1
    WRITES += method.upper() in MUTATING


def argv_method(argv: Sequence[str]) -> str:
    """The method of a `gh api ARGV`: the named one, POST for GraphQL or a field, else GET."""
    for flag in ("--method", "-X"):
        if flag in argv[:-1]:
            return str(argv[argv.index(flag) + 1]).upper()
    fields = {"-f", "-F", "--field", "--raw-field", "--input"}
    return "POST" if "graphql" in argv or fields.intersection(argv) else "GET"


def limit_figure(value: Any) -> str:
    found = number(None if value is None else str(value))
    return "unknown" if found is None else str(int(found))


def call_record() -> None:
    """Brief #1877 answer 1 (ADR-0776): in GitHub Actions, after at least one call, one line of
    counts and times in the log and the job summary; never an endpoint, a token or a body, and
    never a change of the exit code."""
    if os.environ.get("GITHUB_ACTIONS") != "true" or CALLS <= 0:
        return
    seen = LIMIT_SEEN
    left, most, reset = (seen.get(f"x-ratelimit-{k}") for k in ("remaining", "limit", "reset"))
    if left is None:
        try:
            state = rate_state(limit=True)
        except OSError:  # no `gh` to ask
            state = None
        if state is not None:
            left, most, reset = state
    at = number(None if reset is None else str(reset))
    when = "unknown" if at is None else f"{datetime.fromtimestamp(at, UTC):%H:%M}Z"
    place = " / ".join(os.environ.get(k) or "unknown" for k in ("GITHUB_WORKFLOW", "GITHUB_JOB"))
    line = (
        f"github calls: {place}: {CALLS} calls ({CACHED} cached, {WRITES} writes, {WAITS} waits,"
        f" {math.ceil(WAITED)} s waited); limit {limit_figure(left)} of {limit_figure(most)} left,"
        f" resets {when}"
    )
    print(line, file=sys.stderr, flush=True)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        try:
            with open(summary, "a", encoding="utf-8") as out:
                out.write(line + "\n")
        except OSError:
            print(RECORD_REFUSED, file=sys.stderr, flush=True)


def number(text: str | None) -> float | None:
    try:
        return float(text) if text is not None else None
    except ValueError:
        return None


def rate_wait(headers: dict[str, str], tries: int) -> tuple[float, str] | None:
    """Brief #1335 answer 1 (ADR-0565): the seconds to wait and the limit's kind, or None (the
    call fails). `retry-after` when positive; else the reset time when `x-ratelimit-remaining` is
    0; else 60 s doubled per further try. With no header, `GET rate_limit` answers the same."""
    left, reset = number(headers.get("x-ratelimit-remaining")), headers.get("x-ratelimit-reset")
    if not headers:
        state = rate_state()
        if state is None:
            return None
        left, reset = (0.0 if state[0] is None else state[0]), str(state[1])
    kind = "primary" if left == 0 else "secondary"
    retry = number(headers.get("retry-after"))
    if retry is not None and retry > 0:
        return retry, kind
    if left == 0 and (at := number(reset)) is not None:
        return max(0.0, at - time.time()) + RESET_SLACK, kind
    return SECONDARY_WAIT * 2**tries, "secondary"


def pace(method: str) -> None:
    """Brief #1335 answers 2 and 3: a mutating call waits until WRITE_GAP after the last one and
    is counted; a read is never delayed."""
    global LAST_WRITE
    if method not in MUTATING:
        return
    if LAST_WRITE is not None and (gap := WRITE_GAP - (time.monotonic() - LAST_WRITE)) > 0:
        time.sleep(min(gap, WRITE_GAP))  # brief #1336: bounded, whatever clock set LAST_WRITE
    LAST_WRITE = time.monotonic()


# --- one connection per command (brief #1336, ADR-0566) ----------------------------------------

TRANSPORT_SETTING = "github_transport"
TRANSPORTS = ("gh", "direct")
TRANSPORT_DEFAULT = "gh"  # answer 7: "direct" becomes the default only after its gates
DIRECT_OFF = "github: direct transport unavailable, using gh"
PROXY_VARS = ("HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy")
API_HEADERS = {  # (verify: gh's own defaults)
    "Accept": "application/vnd.github+json",
    # built from parts: an installed file holds no literal date (ADR-0112, brief #1366)
    "X-GitHub-Api-Version": "-".join(("2022", "11", "28")),
    "User-Agent": "agk-session",
}
DIRECT_TIMEOUT = 30.0
RUN: Callable[[list[str]], Any] | None = None  # another command's `gh api` caller (answer 3)


def run_gh(argv: list[str]) -> Any:
    """`gh api ARGV`, through RUN when a command set one (merge_cleared.py's `gh_api`)."""
    if RUN is not None:
        return RUN(argv)
    return subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["gh", "api", *argv], capture_output=True, text=True, encoding="utf-8"
    )


def transport_setting(start: Path | None = None) -> str:
    """`github_transport` of the flow table of the nearest agk.toml at or above START (the
    working folder): `gh` or `direct`; unset, unreadable or any other value is `gh`, the last with
    one line naming the setting."""
    here = (start or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        if (folder / "agk.toml").is_file():
            try:
                value = flow_value(folder, TRANSPORT_SETTING, TRANSPORT_DEFAULT, 1)
            except CheckError:
                return "gh"
            if value in TRANSPORTS:
                return value
            print(f"github: {TRANSPORT_SETTING} of the [flow] table must be gh or direct; using gh",
                  file=sys.stderr)  # fmt: skip
            return "gh"
        if (folder / ".git").exists():
            break
    return TRANSPORT_DEFAULT


class Direct:
    """Answer 1: the plain GETs of one process over one kept-alive HTTPS connection. The token is
    read once from `gh auth token` and kept on this object alone (answer 2); every failure that
    is not GitHub's own answer turns the process back to `gh api` with DIRECT_OFF, once."""

    def __init__(self) -> None:
        self.mode: Any = UNSET  # "direct" or "gh", once read
        self.conn: Any = None
        self.token: str | None = None
        self.host = ""
        self.base = ""
        self.opened = 0  # connections made by this process

    @staticmethod
    def connect(host: str) -> Any:
        return http.client.HTTPSConnection(
            host, timeout=DIRECT_TIMEOUT, context=ssl.create_default_context()
        )

    @staticmethod
    def read_token(host: str) -> str:
        proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
            ["gh", "auth", "token", "--hostname", host],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=DIRECT_TIMEOUT,
        )
        return proc.stdout.strip() if proc.returncode == 0 else ""

    def off(self) -> None:
        if self.mode == "direct":
            print(DIRECT_OFF, file=sys.stderr)
        self.mode, self.token = "gh", None
        self.close()

    def close(self) -> None:
        if self.conn is not None:
            with contextlib.suppress(Exception):
                self.conn.close()
        self.conn = None

    def ready(self) -> bool:
        if self.mode is UNSET:
            self.mode = transport_setting()
            if self.mode == "direct":
                self.start()
        return self.mode == "direct"

    def start(self) -> None:
        if any(os.environ.get(name) for name in PROXY_VARS):
            return self.off()
        signed = os.environ.get("GH_HOST") or "github.com"
        self.host, self.base = (
            ("api.github.com", "") if signed == "github.com" else (signed, "/api/v3")
        )
        try:
            self.token = self.read_token(signed) or None
        except (OSError, subprocess.TimeoutExpired):
            self.token = None
        if self.token is None or not re.fullmatch(r"[A-Za-z0-9._-]+", self.host):
            self.off()

    def ask(self, path: str, headers: dict[str, str]) -> tuple[int, str, list, bytes]:
        if self.conn is None:
            self.conn = self.connect(self.host)
            self.opened += 1
        self.conn.request("GET", path, headers=headers)
        found = self.conn.getresponse()
        body = found.read()
        if found.getheader("content-length") not in (None, str(len(body))):
            raise http.client.IncompleteRead(b"")
        return found.status, str(found.reason or ""), list(found.getheaders()), body

    def get(self, endpoint: str, etag: str | None) -> Any:
        """The answer in the form `gh api -i` prints (a CompletedProcess), or None: ask `gh`."""
        if endpoint.startswith(("http:", "https:", "/")) or not self.ready():
            return None
        headers = {**API_HEADERS, "Authorization": f"Bearer {self.token}"}
        if etag:
            headers["If-None-Match"] = etag
        path = f"{self.base}/{quote(endpoint, safe='/?&=,:+@%')}"
        for attempt in (0, 1):  # a kept-alive connection the server dropped is opened once again
            try:
                status, reason, pairs, body = self.ask(path, headers)
                break
            except (OSError, http.client.HTTPException, ValueError):
                self.close()
                if attempt:
                    self.off()
                    return None
        if status == 401 or (300 <= status < 400 and status != 304):
            self.off()  # a redirect is never followed: the token reaches no other host
            return None
        text = body.decode("utf-8", errors="replace")
        head = "".join(f"{name}: {value}\r\n" for name, value in pairs)
        out = f"HTTP/1.1 {status} {reason}\r\n{head}\r\n{text}"
        if 200 <= status < 300:
            return subprocess.CompletedProcess([], 0, out, "")
        try:
            message = str(json.loads(text).get("message") or reason)
        except (ValueError, AttributeError):
            message = reason
        return subprocess.CompletedProcess([], 1, out, f"gh: {message} (HTTP {status})\n")


DIRECT = Direct()
atexit.register(DIRECT.close)


# --- the read cache with conditional requests (brief #1251 build (b) answer 3, ADR-0548) -------

CACHE_ENV = "AGK_READ_CACHE"  # a folder for the cache, or `off`; else the temp folder's
CACHE_DIR = "agk-read-cache"
CACHE_KEPT = 4000  # entries kept per repository, the newest by the time they were read
# brief #2609 (ADR-1060): the bounds of the one bounded writer, constants as CACHE_KEPT (Q-1211b-1)
CACHE_BYTES = 32 * 1024 * 1024  # serialized JSON per file; the oldest entries go first
ENTRY_BYTES = 2 * 1024 * 1024  # a body over this is never kept, as one without an ETag
CACHE_SAVE_GAP = 30.0  # monotonic seconds between two saves while a run reads; exit saves the rest
CACHE_SAVE_SECONDS = 10.0  # a save that took longer turns the cache off for the rest of the run
CACHE_DROPPED = (
    f"read cache: a file over its bound was dropped ({CACHE_ENV} names the folder, or off)"
)
CACHE_SLOW = f"read cache: off for this run, a save took too long ({CACHE_ENV})"
CACHE_UNUSABLE = f"read cache: off ({CACHE_ENV}: the folder cannot be used)"
CACHE_SAID: set[str] = set()  # each line once per process
REPO_OF = re.compile(r"repos/([A-Za-z0-9._-]+)/([A-Za-z0-9._-]+)(?:/|\?|$)")
STATUS = re.compile(r"HTTP/[0-9.]+ (\d{3})")
COMMENTS_OF = re.compile(r"repos/[^/]+/[^/]+/issues/(\d+)/comments\?")
SKEW = 120  # seconds taken off a `since` stamp: the local clock and GitHub's may differ


def private_folder(path: Path) -> bool:
    """Whether a cache folder is safe to read bodies from: a real folder, not a link, and on POSIX
    owned by this user and not writable by its group or others. The default folder sits in the
    temp folder, which every user of the machine shares, so a folder another user made first, or
    one opened to others, could hand this user bodies it never read (finding 2 on 729b5a8)."""
    try:
        found = path.lstat()
    except OSError:
        return False
    if not stat.S_ISDIR(found.st_mode):
        return False
    getuid = getattr(os, "getuid", None)
    if getuid is None:  # Windows: the user's own temp folder, no POSIX owner to compare
        return True
    return found.st_uid == getuid() and not found.st_mode & (stat.S_IWGRP | stat.S_IWOTH)


def cache_say(line: str) -> None:
    """One `read cache:` line to standard error, once per process; it names the setting only."""
    if line not in CACHE_SAID:
        CACHE_SAID.add(line)
        print(line, file=sys.stderr)


def cache_size(value: Any) -> int:
    """The serialized size of a body, as the bounded writer counts it."""
    return len(json.dumps(value))


def cache_read(path: Path) -> tuple[dict, bool]:
    """The one reader of the read cache's and the comment store's files (brief #2609 answer 1
    (d)): the file's data, `{}` when it is absent or unreadable; a file over twice CACHE_BYTES is
    never parsed but read as empty, with one line, and the second value is then True."""
    try:
        if path.stat().st_size > 2 * CACHE_BYTES:
            cache_say(CACHE_DROPPED)
            return {}, True
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}, False
    return (data if isinstance(data, dict) else {}), False


def cache_age(value: Any) -> float:
    """How new an item of a cache file is: an entry's read time, an issue's newest comment id."""
    if isinstance(value, dict):
        found = value.get("at")
        return float(found) if isinstance(found, (int, float)) else 0.0
    if isinstance(value, list):
        ids = [c.get("id") for c in value if isinstance(c, dict)]
        return float(max((i for i in ids if isinstance(i, int)), default=0))
    return 0.0


def cache_write(cache: ReadCache, path: Path, data: dict, part: str, began: float) -> dict:
    """The one bounded writer (brief #2609, ADR-1060): DATA with the newest items of DATA[PART]
    that fit within CACHE_BYTES of serialized JSON and CACHE_KEPT items, written by a temp file and
    an atomic rename and returned. A file that cannot be written is left (the cache only saves
    calls). When the save, from BEGAN on, took longer than CACHE_SAVE_SECONDS, CACHE is off for
    the rest of the process, with one line naming the setting."""
    found = data.get(part)
    items: dict = found if isinstance(found, dict) else {}
    rest = {k: v for k, v in data.items() if k != part}
    head = json.dumps(rest)[:-1] + (", " if rest else "") + json.dumps(part) + ": {"
    pieces: list[str] = []
    total = len(head) + 2
    kept: dict = {}
    for key in sorted(items, key=lambda k: cache_age(items[k]), reverse=True):
        piece = f"{json.dumps(str(key))}: {json.dumps(items[key])}"
        size = len(piece) + (2 if pieces else 0)
        if len(pieces) >= CACHE_KEPT or total + size > CACHE_BYTES:
            break
        pieces.append(piece)
        kept[key] = items[key]
        total += size
    text = head + ", ".join(pieces) + "}}"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle, temp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            out.write(text)
        os.replace(temp, path)
    except OSError:
        pass
    if time.monotonic() - began > CACHE_SAVE_SECONDS:
        cache.place = None
        cache_say(CACHE_SLOW)
    return {**rest, part: kept}


class ReadCache:
    """Each GET's last body and ETag, in one file per repository in the user's temp folder (never
    in the checkout): a request sends `If-None-Match` and a `304` reuses the cached body, which
    GitHub does not count against the rate limit. A body without an ETag is never kept, so a
    double or a forge that sends none reads as before. `unchanged` names, for one plan pass, the
    issues whose comments a repository-wide `since` read showed unchanged: their cached comment
    pages read with no request at all when they were read after that `since` stamp."""

    def __init__(self) -> None:
        self.files: dict[str, dict] = {}
        self.dirty: set[tuple[str, str]] = set()
        self.unchanged: tuple[float, set[int]] | None = None  # (since stamp, changed issues)
        self.place: Any = UNSET  # the folder, once checked: a Path, or None for no cache
        self.saved: float | None = None  # the monotonic time of the last save (brief #2609)
        self.dropped: set[str] = set()  # files over twice the bound, replaced at the next save

    def folder(self) -> Path | None:
        """The cache folder, made with mode 0700, or None (no cache, every GET asked as before)
        when it is `off`, cannot be made, or is not this user's own (finding 2 on 729b5a8); the
        last two say so once, naming the setting and never the folder (brief #2609 answer 3)."""
        if self.place is UNSET:
            named = os.environ.get(CACHE_ENV, "")
            if named.lower() == "off":
                self.place = None
                return None
            path = Path(named) if named else Path(tempfile.gettempdir()) / CACHE_DIR
            try:
                path.mkdir(mode=0o700, parents=True, exist_ok=True)
                made = True
            except OSError:
                made = False
            self.place = path if made and private_folder(path) else None
            if self.place is None:
                cache_say(CACHE_UNUSABLE)
        return self.place

    def path(self, endpoint: str) -> Path | None:
        found, folder = REPO_OF.match(endpoint), self.folder()
        if found is None or folder is None:
            return None
        return folder / f"{found.group(1)}__{found.group(2)}.json"

    def load(self, path: Path) -> dict:
        key = str(path)
        if key not in self.files:
            data, over = cache_read(path)
            if over:
                self.dropped.add(key)
            found = data.get("entries")
            data["entries"] = found if isinstance(found, dict) else {}
            self.files[key] = data
        return self.files[key]

    def entry(self, endpoint: str) -> dict | None:
        path = self.path(endpoint)
        if path is None:
            return None
        found = self.load(path)["entries"].get(endpoint)
        return found if isinstance(found, dict) and "etag" in found else None

    def keep(self, endpoint: str, etag: str, body: Any) -> None:
        path = self.path(endpoint)
        if path is not None and cache_size(body) <= ENTRY_BYTES:  # brief #2609 answer 1 (b)
            self.load(path)["entries"][endpoint] = {"etag": etag, "body": body, "at": time.time()}
            self.dirty.add((str(path), endpoint))
            self.soon()

    def soon(self) -> None:
        """Save at most once each CACHE_SAVE_GAP while a run reads (brief #2609 answer 1 (c)); the
        exit save writes the rest. A clock that went back counts as a gap passed."""
        now = time.monotonic()
        if self.saved is None or not 0 <= now - self.saved < CACHE_SAVE_GAP:
            self.save()

    def confirm(self, endpoint: str) -> None:
        """A 304: the cached body is current now."""
        path, found = self.path(endpoint), self.entry(endpoint)
        if path is not None and found is not None:
            found["at"] = time.time()
            self.dirty.add((str(path), endpoint))

    def meta(self, endpoint: str, key: str) -> Any:
        path = self.path(endpoint)
        return None if path is None else self.load(path).get(key)

    def set_meta(self, endpoint: str, key: str, value: Any) -> None:
        """A note beside the entries (the last plan's stamp); kept only beside entries."""
        path = self.path(endpoint)
        if path is not None and self.load(path)["entries"]:
            self.load(path)[key] = value
            self.dirty.add((str(path), f"\0{key}"))
            self.soon()

    def fresh(self, endpoint: str) -> Any:
        """The cached body of an issue's comment page that the pass's `since` read showed
        unchanged and that was read after its stamp, else UNSET (ADR-0548 decision 2)."""
        found = COMMENTS_OF.match(endpoint)
        if self.unchanged is None or found is None:
            return UNSET
        stamp, changed = self.unchanged
        entry = self.entry(endpoint)
        if int(found.group(1)) in changed or entry is None or entry.get("at", 0) < stamp:
            return UNSET
        return entry["body"]

    def save(self) -> None:
        """Write what changed, over what another run wrote meanwhile; a file that cannot be
        written is left (the cache only saves calls, it never decides). Each file goes through the
        one bounded writer, within CACHE_BYTES and CACHE_KEPT (brief #2609, ADR-1060); a file read
        as over its bound is replaced by the bounded set even when nothing of it changed."""
        self.saved = time.monotonic()
        by_file: dict[str, list[str]] = {path: [] for path in self.dropped}
        for path, key in self.dirty:
            by_file.setdefault(path, []).append(key)
        self.dirty, self.dropped = set(), set()
        for path, keys in by_file.items():
            if self.place is None:  # a slow save turned the cache off for this run
                return
            began = time.monotonic()
            mine = self.files[path]
            theirs, _ = cache_read(Path(path))
            found = theirs.get("entries")
            entries: dict = found if isinstance(found, dict) else {}
            for key in keys:
                if key.startswith("\0"):
                    theirs[key[1:]] = mine.get(key[1:])
                elif key in mine["entries"]:
                    entries[key] = mine["entries"][key]
            theirs["entries"] = entries
            self.files[path] = cache_write(self, Path(path), theirs, "entries", began)
        self.saved = time.monotonic()


CACHE = ReadCache()
atexit.register(call_record)  # brief #1877: runs after CACHE.save (atexit runs last-first)
atexit.register(CACHE.save)  # the 304s' new read times


STORE_SCHEMA = 1
WHOLE_PAGE = re.compile(r"repos/([^/?]+/[^/?]+)/issues/(\d+)/comments$")
OPEN_LISTING = re.compile(r"repos/([^/?]+/[^/?]+)/issues\?(?:.*&)?state=open(?:&|$)")
READS_MODES = ("delta", "full")


class CommentStore:
    """Brief #1314 answer 1, ADR-0555 decision 3: for each open brief, the full list of its
    comments, kept beside the read cache and made current by one `changed_comments` read. A brief
    is answered from it only when this run's open listing shows its `comments` count and that
    count is 0 or the stored list's length; anything else is read from GitHub as before."""

    def __init__(self) -> None:
        self.repo: str | None = None  # active for this repository once `begin` made it current
        self.issues: dict[int, list] = {}
        self.counts: dict[int, int] = {}
        self.stamp = 0.0

    def file(self, repo: str) -> Path | None:
        folder, found = CACHE.folder(), REPO_OF.match(f"repos/{repo}/")
        if folder is None or found is None:
            return None
        return folder / f"{found.group(1)}__{found.group(2)}.comments.json"

    def begin(self, root, repo: str) -> None:
        """Load the store and merge the delta since its stamp; with `github_reads = "full"`, no
        cache folder or a delta that cannot be read, the store stays off (every read as before)."""
        path = self.file(repo) if github_reads(root) == "delta" else None
        if path is None:
            return
        began = time.time()
        data, _ = cache_read(path)  # a file over twice the bound reads as empty (brief #2609)
        issues: dict[int, list] = {}
        kept, stamp = data.get("issues"), data.get("stamp")
        if (
            data.get("schema") == STORE_SCHEMA
            and isinstance(kept, dict)
            and isinstance(stamp, (int, float))
            and not isinstance(stamp, bool)
        ):
            delta = changed_comments(repo, float(stamp))
            if delta is None:
                return
            issues = {int(k): v for k, v in kept.items() if k.isdigit() and isinstance(v, list)}
            for comment in delta:
                number = issue_of(comment)
                if number in issues:
                    rest = [c for c in issues[number] if c.get("id") != comment["id"]]
                    issues[number] = sorted(rest + [comment], key=lambda c: c.get("id") or 0)
        self.repo, self.issues, self.counts, self.stamp = repo, issues, {}, began
        atexit.register(self.save, path)

    def answer(self, endpoint: str) -> list | None:
        found = WHOLE_PAGE.fullmatch(endpoint)
        if self.repo is None or found is None or found.group(1) != self.repo:
            return None
        number = int(found.group(2))
        count = self.counts.get(number)
        if count == 0:
            return []
        held = self.issues.get(number)
        return list(held) if held is not None and len(held) == count else None

    def note(self, endpoint: str, found: list) -> None:
        """A full read of an issue's comments is stored; an open listing gives the counts."""
        if self.repo is None:
            return
        if (whole := WHOLE_PAGE.fullmatch(endpoint)) and whole.group(1) == self.repo:
            self.issues[int(whole.group(2))] = found
        elif (listing := OPEN_LISTING.match(endpoint)) and listing.group(1) == self.repo:
            for item in found:
                count, number = item.get("comments"), item.get("number")
                if "pull_request" not in item and _whole(number) and _whole(count):
                    self.counts[number] = count

    def forget(self, endpoint: str) -> None:
        """A comment posted or changed by this run: its issue is read from GitHub again."""
        if self.repo is not None and (found := re.search(r"/issues/(\d+)/comments", endpoint)):
            self.issues.pop(int(found.group(1)), None)
            self.counts.pop(int(found.group(1)), None)

    def save(self, path: Path) -> None:
        """The store, whole, by write and rename; only the briefs the open listing showed are
        kept once one was read. A file that cannot be written is left (it only saves calls). It
        goes through the one bounded writer, the briefs with the newest comments kept first (brief
        #2609, ADR-1060); with the read cache turned off for the run it is not written."""
        if CACHE.place is None:
            return
        began = time.monotonic()
        keep = {n: c for n, c in self.issues.items() if not self.counts or n in self.counts}
        data = {"schema": STORE_SCHEMA, "stamp": self.stamp, "issues": keep}
        cache_write(CACHE, path, data, "issues", began)


def _whole(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def issue_of(comment: dict) -> int:
    """The number of the issue or pull request a comment of the delta is on, 0 when none."""
    found = ISSUE_OF.search(str(comment.get("issue_url") or ""))
    return int(found.group(1)) if found else 0


STORE = CommentStore()


def github_reads(root) -> str:
    """`github_reads` of the flow table (ADR-0555 decision 4): `delta`, the default, or `full`."""
    value = flow_value(Path(root), "github_reads", "delta", 1)
    if value not in READS_MODES:
        raise CheckError("rule 1: github_reads of the [flow] table must be delta or full")
    return value


def split_response(text: str) -> tuple[int | None, dict[str, str], str]:
    """`gh api -i` output: the status, the headers (lower-case names) and the body. Output that
    does not start with a status line is all body (status None): what a `gh` without `-i`, or a
    double, prints. `(verify)`: `gh api -i` prints `HTTP/<v> <code> <text>`, the headers and a
    blank line before the body, and on a 304 prints them and exits non-zero with `HTTP 304`."""
    found = STATUS.match(text)
    if found is None:
        return None, {}, text
    for sep in ("\r\n\r\n", "\n\n"):
        if sep in text:
            head, body = text.split(sep, 1)
            break
    else:
        head, body = text, ""
    headers = {}
    for line in head.splitlines()[1:]:
        name, _, value = line.partition(":")
        headers[name.strip().lower()] = value.strip()
    return int(found.group(1)), headers, body


def gh(endpoint: str, *extra: str, method: str = "GET") -> Any:
    """One `gh api` call; a failed or unreadable call is None. A rate limit is not a failure
    (brief #210 answer 6): the call waits until the reset time that GitHub reports and retries.
    A GET that got no answer (a timeout, a refused connection) is tried NETWORK_RETRIES more
    times, NETWORK_WAIT apart; a write never is (brief #2576, ADR-1047). A GET goes through the
    read cache: `If-None-Match` with the last ETag, the cached body on a 304 (counted in CACHED),
    and no request at all for a comment page that the plan's `since` read showed unchanged (brief
    #1251 build (b), ADR-0548)."""
    global LAST_ERROR, CALLS, CACHED, WAITS, WAITED
    key = (endpoint, *extra)
    if MEMO is not None and method == "GET" and key in MEMO:
        return MEMO[key]
    cacheable = method == "GET" and not extra
    if cacheable and (kept := CACHE.fresh(endpoint)) is not UNSET:
        CALLS += 1
        CACHED += 1
        if MEMO is not None:
            MEMO[key] = kept
        return kept
    global WRITES
    entry = CACHE.entry(endpoint) if cacheable else None
    headed = cacheable  # `-i`: a limit's headers come with the read (ADR-0565 decision 1)
    asked = ["-i"] if headed else []
    WRITES += method in MUTATING
    if entry is not None:
        asked += ["-H", f"If-None-Match: {entry['etag']}"]
    if method != "GET":
        STORE.forget(endpoint)
        forget_read(endpoint)
    fields = who_fields(endpoint, method, extra)  # a comment ends `Who: AGK` (ADR-0546)
    tries = attempt = dropped = 0
    while True:
        CALLS += 1
        pace(method)
        etag = None if entry is None else str(entry["etag"])
        proc = DIRECT.get(endpoint, etag) if cacheable else None
        if proc is None:  # brief #1336: the direct transport is off, or fell back for this call
            proc = run_gh(["--method", method, endpoint, *fields, *asked])
        status, headers, text = split_response(proc.stdout) if headed else (None, {}, "")
        if "x-ratelimit-remaining" in headers:  # brief #1877 answer 1: the last limit seen
            LIMIT_SEEN.update({k: v for k, v in headers.items() if k.startswith("x-ratelimit-")})
        if status == 304 and entry is not None:
            LAST_ERROR = ""
            CACHED += 1
            CACHE.confirm(endpoint)
            if MEMO is not None:
                MEMO[key] = entry["body"]
            return entry["body"]
        LAST_ERROR = proc.stderr if proc.returncode != 0 else ""
        if proc.returncode == 0:
            text = text if headed else proc.stdout
            try:
                found = json.loads(text) if text.strip() else {}
            except ValueError:
                return None
            if cacheable and headers.get("etag"):
                CACHE.keep(endpoint, headers["etag"], found)
            if MEMO is not None and method == "GET":
                MEMO[key] = found
            return found
        if method == "GET" and dropped < NETWORK_RETRIES and not_connected(status, proc.stderr):
            dropped += 1  # brief #2576 (ADR-1047): a write is never sent twice
            time.sleep(NETWORK_WAIT)
            continue
        limited = RATE_LIMIT.search(proc.stderr) or status == 429
        wait = rate_wait(headers if status else {}, tries) if limited else None
        if wait is None or attempt == RATE_WAITS:
            return None
        attempt += 1
        seconds, kind = wait
        tries += kind == "secondary"
        capped = kind == "secondary" and seconds > SECONDARY_CAP
        seconds = min(seconds, SECONDARY_CAP) if kind == "secondary" else seconds
        print(f"github: limited, waiting {math.ceil(seconds)} s ({wait_kind(kind, seconds)})",
              file=sys.stderr)  # fmt: skip
        WAITS, WAITED = WAITS + 1, WAITED + seconds  # brief #1877 answer 2
        time.sleep(seconds)
        if capped:
            return None  # brief #1335 answer 4: the caller's unreadable path runs


def not_connected(status: int | None, stderr: str) -> bool:
    """Brief #2576 answer 1: the call got no answer from GitHub (a timeout, a refused or reset
    connection), as `gh` says it; an HTTP status, a 404 or a 403, is GitHub's answer."""
    return status is None and not HTTP_STATUS.search(stderr) and bool(UNREACHABLE.search(stderr))


def wait_kind(kind: str, seconds: float) -> str:
    """Brief #1435 answer 5: a primary wait names its end in the machine's local time."""
    if kind != "primary":
        return kind
    return f"primary, until {datetime.fromtimestamp(time.time() + seconds):%H:%M} local"


def forget_read(endpoint: str) -> None:
    """A write ends this run's memo of what it changed (brief #1435 answer 2): the GETs of the
    endpoint written, and for a comment posted, that issue's comment pages leave the pass's
    unchanged set, so that a take posted is read back from GitHub."""
    if MEMO is not None:
        for key in [k for k in MEMO if str(k[0]).split("?")[0] == endpoint.split("?")[0]]:
            del MEMO[key]
    if CACHE.unchanged is not None and (found := re.search(r"/issues/(\d+)/comments", endpoint)):
        CACHE.unchanged[1].add(int(found.group(1)))


def pages(endpoint: str) -> list | None:
    if (held := STORE.answer(endpoint)) is not None:  # ADR-0555 decision 3
        return held
    sep = "&" if "?" in endpoint else "?"
    found: list = []
    page = 1
    while True:
        chunk = gh(f"{endpoint}{sep}per_page={PAGE}&page={page}")
        if not isinstance(chunk, list):
            return None
        found += chunk
        if len(chunk) < PAGE:
            STORE.note(endpoint, found)
            return found
        page += 1


STAMP_NOTE = "plan_pass"  # the read cache's note of when the last plan began (ADR-0548)
ISSUE_OF = re.compile(r"/issues/(\d+)$")


def stamp_iso(seconds: float) -> str:
    return datetime.fromtimestamp(seconds, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def changed_since_pass(repo: str) -> None:
    """Brief #1251 build (b) answer 3: one repository-wide `issues/comments?since=<last plan>`
    read names the issues whose comments changed since the last plan began; the comment pages of
    every other issue, cached after that stamp, are then read with no request. Without a stamp,
    or when the read fails, every page is asked as before (with its ETag)."""
    CACHE.unchanged = None
    stamp = CACHE.meta(f"repos/{repo}/", STAMP_NOTE)
    if not isinstance(stamp, (int, float)):
        return
    found = changed_comments(repo, stamp)
    if found is None:
        return  # unreadable, or a comment that names no issue: read every page
    changed = {issue_of(c) for c in found}
    CACHE.unchanged = (stamp - SKEW, changed)


def changed_comments(repo: str, since: float) -> list | None:
    """Brief #1314 answer 1, ADR-0555 decision 1: the comments on the repository's issues and
    pull requests created or edited since `since` less SKEW, every page read, each comment once
    (its copy with the newest `updated_at`). None when a page cannot be read or a comment names
    no id or no issue: the caller then reads as before."""
    query = f"since={stamp_iso(since - SKEW)}&sort=updated&direction=asc"
    found = pages(f"repos/{repo}/issues/comments?{query}")
    if found is None:
        return None
    newest: dict[int, dict] = {}
    for comment in found:
        cid = comment.get("id") if isinstance(comment, dict) else None
        if not isinstance(cid, int) or isinstance(cid, bool) or not issue_of(comment):
            return None
        kept, edited = newest.get(cid), str(comment.get("updated_at") or "")
        if kept is None or edited >= str(kept.get("updated_at") or ""):
            newest[cid] = comment
    return list(newest.values())


def end_pass(repo: str, began: float) -> None:
    """The plan's stamp for the next pass's `since` read; the pass's skips end with it."""
    CACHE.unchanged = None
    CACHE.set_meta(f"repos/{repo}/", STAMP_NOTE, began)


def repo_name(root) -> str:
    match = ORIGIN.search(git(root, "remote", "get-url", "origin", check=False).strip())
    if shutil.which("gh") is None:
        raise CheckError("rule 5: gh is not installed")
    if not match:
        raise CheckError("rule 2: the remote origin is not a GitHub repository")
    return match.group(1)


def moment(text: Any) -> datetime:
    try:
        return datetime.strptime(str(text), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    except ValueError:
        return datetime.now(UTC)


# --- watch (rule 2) ---------------------------------------------------------------------------


def newest(comments: list | None) -> int | None:
    if comments is None:
        return None
    return max((c["id"] for c in comments if isinstance(c.get("id"), int)), default=0)


def verdict_line(comments: list, seen: int, head: str, authors: list[str] | None) -> str | None:
    allowed = {a.lstrip("@").lower() for a in authors or []}
    for comment in sorted(comments, key=lambda c: c.get("id", 0)):
        body = comment.get("body")
        if not isinstance(body, str) or comment.get("id", 0) <= seen:
            continue
        match = VERDICT.fullmatch(body.splitlines()[0].strip()) if body.strip() else None
        if match and author_of(comment) in allowed and head.startswith(match.group(2)):
            return f"verdict {match.group(1)} {match.group(2)} (comment {comment['id']})"
    return None


def report_floor(comments: list, author: str | None) -> int:
    """The id of the newest comment whose first line starts `Report:` by the pull request's author:
    what the session had said when it last pushed (0 without one)."""
    me = (author or "").lstrip("@").lower()
    found = [
        c.get("id", 0)
        for c in comments
        if isinstance(c.get("body"), str)
        and c["body"].startswith("Report:")
        and author_of(c) == me
        and isinstance(c.get("id"), int)
    ]
    return max(found, default=0)


def missed_verdict(comments: list, floor: int, head: str, authors: list[str] | None) -> str | None:
    """The latest verdict by a listed author, when it is newer than `floor` and names `head`: the
    event a watch started after it would never see (brief #210 (b)). A verdict that names a
    previous head, or that comes before the floor, is not one."""
    allowed = {a.lstrip("@").lower() for a in authors or []}
    latest = None
    for comment in sorted(comments, key=lambda c: c.get("id", 0)):
        body = comment.get("body")
        match = (
            VERDICT.fullmatch(body.splitlines()[0].strip())
            if isinstance(body, str) and body.strip()
            else None
        )
        if match and author_of(comment) in allowed:
            latest = (comment.get("id", 0), match)
    if latest and latest[0] > floor and head.startswith(latest[1].group(2)):
        return f"verdict {latest[1].group(1)} {latest[1].group(2)} (comment {latest[0]})"
    return None


def builder_verdicts(comments: list, head: str, authors: list[str] | None) -> list:
    """COMMENTS for the watch's verdict lines without a listed author's rule 3a fix list on exactly
    HEAD, which is the merger's to apply and no builder event (brief #1879 answer 2,
    `merge_cleared.accepted_adrs`), and without every listed verdict when the newest is one, since
    only the newest counts; a `Verdict: cleared` stays the watch's event (session rule 1)."""
    import merge_cleared  # merge_cleared imports this module

    allowed = {a.lstrip("@").lower() for a in authors or []}
    listed = [c for c in comments if author_of(c) in allowed and VERDICT.fullmatch(first_line(c))]
    quiet = [
        c
        for c in listed
        if first_line(c).startswith("Verdict: fix list")  # a cleared one ends it (brief #2001)
        and merge_cleared.accepted_adrs(c, head) is not None
    ]
    if not quiet:
        return comments
    latest = max(listed, key=lambda c: c.get("id", 0))
    gone = listed if latest in quiet else quiet
    return [c for c in comments if c not in gone]


CLEARED_LABELS = ("agk:merge-ready", "agk:owner-merge")


def cleared_label(now: str, comments: list | None, pr: dict, root) -> bool:
    """Brief #2001 answer 5: the label NOW is the router's cleared state and the newest listed
    verdict clears the head (`merge_cleared.clears_head`), so it owes the builder nothing."""
    import merge_cleared  # merge_cleared imports this module

    if now not in CLEARED_LABELS or not comments:
        return False
    authors = counted_authors(verdict_authors(root), (pr.get("user") or {}).get("login"))
    allowed = {a.lstrip("@").lower() for a in authors or []}
    listed = [c for c in comments if author_of(c) in allowed and VERDICT.fullmatch(first_line(c))]
    head = str((pr.get("head") or {}).get("sha") or "")
    latest = max(listed, key=lambda c: c.get("id", 0)) if listed else None
    return latest is not None and bool(head) and merge_cleared.clears_head(latest, head)


def label_of(pr: dict) -> str:
    """The router's label of a pull request (SPEC-0032 rule 2), `none` without one."""
    names = sorted(
        str(x.get("name"))
        for x in pr.get("labels") or []
        if isinstance(x, dict) and str(x.get("name")).startswith(STATE_PREFIX)
    )
    return ",".join(names) or "none"


def correction_line(
    comments: list, seen: int, authors: list[str] | None, number: int
) -> str | None:
    """`correction #n (comment id): <first line>` for the first `Correction:` comment by a listed
    author newer than `seen` (SPEC-0032 rule 10); the first line is cut at 200 characters."""
    allowed = {a.lstrip("@").lower() for a in authors or []}
    for comment in sorted(comments, key=lambda c: c.get("id", 0)):
        body = comment.get("body")
        if not isinstance(body, str) or comment.get("id", 0) <= seen or not body.strip():
            continue
        first = body.splitlines()[0].strip()
        if CORRECTION.fullmatch(first) and author_of(comment) in allowed:
            return f"correction #{number} (comment {comment['id']}): {first[:200]}"
    return None


def answer_line(
    comments: list, seen: int, own: str | None, answerers: AbstractSet[str]
) -> str | None:
    """`answer <Q-id> (comment <id>)` for the first `Answer: Q-…` or `Maintainer answer: Q-…` newer
    than `seen`, by one of `answerers`, that names a Q id of an earlier `Question:` by `own`, the
    pull request's author (brief #1112 answer 2, ADR-0475)."""
    me = (own or "").lstrip("@").lower()
    asked: dict[str, int] = {}
    for comment in sorted(comments, key=lambda c: c.get("id", 0)):
        first, cid = first_line(comment), comment.get("id", 0)
        if me and author_of(comment) == me and first.startswith("Question:"):
            for q in QUESTION_ID.findall(str(comment.get("body") or "")):
                asked.setdefault(q, cid)
            continue
        match = ANSWER_LINE.match(first)
        if (
            match
            and cid > seen
            and author_of(comment) in answerers
            and asked.get(match.group(1), cid) < cid
        ):
            return f"answer {match.group(1)} (comment {cid})"
    return None


def approve_line(comments: list, seen: int, head: str, approvers: AbstractSet[str]) -> str | None:
    """`approve <head7> SPEC-nnnn` for the first `Approve: <sha> SPEC-nnnn` newer than `seen`, by a
    spec approver, whose sha names the current head (brief #1112 answer 2, ADR-0475)."""
    for comment in sorted(comments, key=lambda c: c.get("id", 0)):
        match = APPROVE.match(first_line(comment))
        if (
            match
            and comment.get("id", 0) > seen
            and author_of(comment) in approvers
            and head
            and head.startswith(match.group(1))
        ):
            return f"approve {head[:7]} {match.group(2)}"
    return None


FAILED_POLLS = 5  # polls in a row that cannot read GitHub before a wait ends with an error
EXIT_UNREADABLE = 4


def local_head(root) -> str:
    """`local head <sha> not pushed` (or `pushed`; `none` without a commit): what is true."""
    head = git(root, "rev-parse", "--short=7", "HEAD", check=False).strip()
    if not head:
        return "local head none"
    ahead = git(root, "rev-list", "--count", "@{upstream}..HEAD", check=False).strip()
    return f"local head {head} {'pushed' if ahead == '0' else 'not pushed'}"


BACKOFF_CAP = 300.0  # seconds: a quiet wait's longest poll interval (brief #1251 answer 3b)
CONTINUED = re.compile(r"Continued in #([1-9]\d*)\b.*")  # the roll-over's link (answer 3c)


def backoff(current: float, base: float, changed: bool) -> float:
    """The next poll interval: the base after a change, else double, up to BACKOFF_CAP (never
    under the base, never over it when the base is longer; brief #1251 answer 3b)."""
    if changed:
        return base
    return min(max(base, BACKOFF_CAP), max(base, current * 2))


class Thread:
    """The comments of one issue or pull request as a wait reads them (brief #1251 answer 3b):
    whole once, then only `since=<newest created_at seen>`, merged by id, so that a comment of the
    same second is never missed and an edited one replaces its old text. Each read goes through
    the read cache, so an unchanged poll is a 304. `tail` reads only the last page first, for a
    wait that needs the newest id alone. `changed` says whether the last read found anything new."""

    def __init__(self, path: str, tail: int | None = None) -> None:
        self.path, self.tail = path, tail
        self.items: dict[int, dict] | None = None
        self.changed = False

    def cursor(self) -> str | None:
        times = [str(c.get("created_at") or "") for c in (self.items or {}).values()]
        return max((t for t in times if t), default=None)

    def read(self) -> list | None:
        since = self.cursor() if self.items is not None else None
        if self.items is None and self.tail:
            last = max(1, -(-self.tail // PAGE))
            found = gh(f"{self.path}?per_page={PAGE}&page={last}")
            found = found if isinstance(found, list) and found else pages(self.path)
        else:
            found = pages(f"{self.path}?since={since}" if since else self.path)
        if found is None:
            return None
        before = dict(self.items or {})
        items = dict(before)
        for comment in found:
            if isinstance(comment, dict) and isinstance(comment.get("id"), int):
                items[comment["id"]] = comment
        self.changed = self.items is None or items != before
        self.items = items
        return [items[k] for k in sorted(items)]

    def moved(self, seen: int, allowed: AbstractSet[str]) -> int | None:
        """The issue a `Continued in #<n>` by a listed author newer than `seen` points to."""
        items = self.items or {}
        for cid in sorted(items):
            match = CONTINUED.fullmatch(first_line(items[cid])) if cid > seen else None
            if match and author_of(items[cid]) in allowed:
                return int(match.group(1))
        return None


class Reads:
    """Polls in a row in which GitHub could not be read (brief #210): the fifth ends the wait, so
    a wait never goes silent; one failure is retried. When `gh` says it could not connect, the one
    line is `github-unreachable: ...` (answer 6: the only channel left is the session's output);
    otherwise `error: <what> cannot be read`."""

    def __init__(self, root=None) -> None:
        self.bad = 0
        self.root = root

    def good(self) -> None:
        self.bad = 0

    def failed(self, what: str) -> bool:
        self.bad += 1
        if self.bad < FAILED_POLLS:
            return False
        if UNREACHABLE.search(LAST_ERROR):
            print(
                f"github-unreachable: {what} cannot be read; {local_head(self.root)}; "
                "next: push, then post the Report:/Question:",
                flush=True,
            )
        else:
            print(f"error: {what} cannot be read", flush=True)
        return True


# --- the wait until an event (brief #1310, ADR-0554) ---------------------------------------------

WAKE_MINUTES = 110  # below the runtime's 2-hour background limit (verify)
RENEW_NO_EVENT = "renew: no event"
SUMMARY_LINES = 25
SUMMARY_SETTING = "(setting: summary_lines in the flow table of agk.toml)"
SUMMARY = re.compile(r"Summary: ([0-9a-f]{7,40})(?: .*)?")
SECTIONS = (  # brief #1389 (Q-S0064-1 as ruled, ADR-0586): each a line that starts with it
    "Decisions and why:",
    "Alternatives rejected:",
    "Risks:",
    "How to run the tests:",
    "Where it is stuck:",
)


def missing_section(text: str) -> str | None:
    """The first fixed section of the working summary that no line starts with, else None."""
    starts = [line.strip().lower() for line in text.splitlines()]
    return next((s for s in SECTIONS if not any(x.startswith(s.lower()) for x in starts)), None)


def wake_bound(root, args: dict[str, str], limit: float | None) -> tuple[float | None, bool]:
    """(the limit of a wait, whether it is the wake bound): with `--until-event` the wait returns by
    `[flow] wake_minutes` at the latest, else it keeps the limit it was given."""
    if "--until-event" not in args:
        return limit, False
    wake = float(flow_int(root, "wake_minutes", WAKE_MINUTES, 18) * 60)
    if limit is not None and limit < wake:
        return limit, False
    return wake, True


class Renewal:
    """A slot's lease renewed by the wait itself every `RENEW_EVERY` seconds (ADR-0554): `due()`
    gives None to go on, or the exit the wait ends with (refused, or GitHub unreadable)."""

    def __init__(self, root, me: str | None, on: bool) -> None:
        self.root, self.me = root, me
        self.held = bool(on and me and is_slot(root, me) and slot_run(root, me))
        self.renewed: float | None = None
        self.reads = Reads(root)

    def due(self) -> int | None:
        if not self.held or (
            self.renewed is not None and time.monotonic() - self.renewed < RENEW_EVERY
        ):
            return None
        try:
            code, said = quietly(slot_lease, self.root, "--renew", self.me)
        except CheckError:
            return EXIT_UNREADABLE if self.reads.failed("the slot's lease") else None
        self.reads.good()
        if code:
            print(said, flush=True)
            return code
        self.renewed = time.monotonic()
        return None

    def nap(self, pause: float) -> float:
        """The pause, cut so that the wait is awake when the next renewal is due."""
        if not self.held or self.renewed is None:
            return pause
        return max(1.0, min(pause, RENEW_EVERY - (time.monotonic() - self.renewed)))


def watch(root, args: dict[str, str]) -> int:
    repo = repo_name(root)
    number = args.get("--pr") or args["--merged"]
    only_merge = "--merged" in args
    interval = float(args.get("--interval", 60))
    given = float(args["--timeout"]) if "--timeout" in args else None
    limit, woken = wake_bound(root, args, given)
    every = "--until-event" in args  # every event line of one read is printed (ADR-0554)
    renewal = Renewal(root, args.get("--session"), every)
    started = time.monotonic()

    def late() -> bool:
        return limit is not None and time.monotonic() - started >= float(limit)

    def ended() -> int:
        print(RENEW_NO_EVENT if woken else "timeout")
        return 0 if woken else 3

    def shown(lines: list[str | None]) -> bool:
        found = list(dict.fromkeys(x for x in lines if x))
        for line in found if every else found[:1]:
            print(line)
        return bool(found)

    seen = 0
    label: Any = UNSET
    brief_seen: Any = UNSET
    reads = Reads(root)
    since = int(args.get("--since", 0))
    first = True
    floor = 0
    told = Told(root, repo, args["--session"], interval) if "--session" in args else None
    waits = None if only_merge else owner_wait_settings(root)  # refused before any read (#1282)
    if told is not None and told.start() is not None:
        return EXIT_UNREADABLE
    thread = Thread(f"repos/{repo}/issues/{number}/comments")
    brief_thread: Thread | None = None
    pause, last_state = interval, None
    if not only_merge:
        while (found := newest(thread.read())) is None:
            if reads.failed(f"the comments of #{number}"):
                return EXIT_UNREADABLE
            if (code := renewal.due()) is not None:
                return code
            if late():
                return ended()
            time.sleep(interval)
        reads.good()
        seen = found
    while True:
        if (code := renewal.due()) is not None:
            return code
        pr = gh(f"repos/{repo}/pulls/{number}")
        if not isinstance(pr, dict):
            if reads.failed(f"pull request #{number}"):
                return EXIT_UNREADABLE
        else:
            if pr.get("merged_at"):
                print(f"merged #{number}")
                return 0
            if pr.get("state") == "closed":
                print(f"closed #{number}")
                return 0
            if pr.get("mergeable_state") == "dirty" and not only_merge:
                print(f"conflict #{number}")
                return 0
            comments = None if only_merge else thread.read()
            if comments is None and not only_merge:
                if reads.failed(f"the comments of #{number}"):
                    return EXIT_UNREADABLE
            else:
                reads.good()
            if comments is not None:
                own = (pr.get("user") or {}).get("login")
                authors = counted_authors(verdict_authors(root), own)
                approvers = {a.lstrip("@").lower() for a in spec_approvers(root)}
                answerers = approvers | {a.lstrip("@").lower() for a in verdict_authors(root) or []}
                head = str((pr.get("head") or {}).get("sha") or "")
                heard = builder_verdicts(comments, head, authors)  # brief #1879
                if first:  # what landed after the last Report: and before this watch started
                    first = False
                    floor = max(report_floor(comments, own), since)
                    if shown(
                        [
                            missed_verdict(heard, floor, head, authors),
                            correction_line(comments, floor, authors, int(number)),
                            answer_line(comments, floor, own, answerers),
                        ]
                    ):
                        return 0
                if shown(
                    [
                        verdict_line(heard, seen, head, authors),
                        correction_line(comments, seen, authors, int(number)),
                        answer_line(comments, seen, own, answerers),
                        approve_line(comments, max(seen, since), head, approvers),
                    ]
                ):
                    return 0
                if waits is not None and (parked_line := owner_park(repo, pr, comments, waits,
                                                                    root, args)):  # fmt: skip
                    print(parked_line)
                    return 0
                brief = brief_number(pr)
                if brief is not None:
                    if brief_thread is None or not brief_thread.path.endswith(f"/{brief}/comments"):
                        brief_thread = Thread(f"repos/{repo}/issues/{brief}/comments")
                    said = brief_thread.read()
                    if said is not None and brief_seen is UNSET:
                        brief_seen = newest(said)
                        line = correction_line(said, floor, authors, brief)
                        if line:
                            print(line)
                            return 0
                    elif said is not None:
                        line = correction_line(said, brief_seen, authors, brief)
                        if line:
                            print(line)
                            return 0
            if not only_merge:
                now = label_of(pr)
                if label is UNSET:
                    label = now
                elif now != label and not cleared_label(now, comments, pr, root):
                    print(f"label {now}")
                    return 0
                label = now
        if told is not None and (code := told.poll()) is not None:
            return code
        if late():
            return ended()
        state = (
            json.dumps(pr, sort_keys=True, default=str) if isinstance(pr, dict) else None,
            thread.changed,
            brief_thread is not None and brief_thread.changed,
            told is not None and told.changed,
        )
        quiet = last_state is not None and state[0] == last_state[0] and not any(state[1:])
        pause, last_state = backoff(pause, interval, not quiet), state
        left = None if limit is None else limit - (time.monotonic() - started)
        time.sleep(renewal.nap(pause if left is None else min(pause, max(1.0, left))))  # #1368


class Told:
    """The `Tell:` lines of `watch --pr N --session ID` (brief #368 answer 1): the watch also ends,
    with `tell <message>`, on a `Tell: <ID> ...` by a listed author on the one open `agk-conductor`
    issue that is newer than the start. Its own count of unread polls (session rule 21)."""

    def __init__(self, root, repo: str, me: str, interval: float) -> None:
        self.me, self.interval, self.repo = me, interval, repo
        self.issue: int | None = None
        self.path = ""
        self.allowed = {a.lstrip("@").lower() for a in counted_authors(verdict_authors(root), None)}
        self.reads = Reads(root)
        self.seen = 0
        self.thread: Thread | None = None
        self.changed = False

    def start(self) -> int | None:
        """Find the open `agk-conductor` issue (the newest, when a roll-over left two; brief #1251
        answer 3c) and read its baseline: an unread baseline would make an old line look new. Only
        its last page is read (the newest id is all it needs); a failed read is retried and the
        fifth in a row ends the watch (session rule 21); without such an issue the watch says so
        in one line and goes on watching the pull request (the verdict on e90f60b, item 1)."""
        listing = f"repos/{self.repo}/issues?state=open&labels={ASSIGN_LABEL}"
        while (found := pages(listing)) is None:
            if self.reads.failed(f"the open issues labelled {ASSIGN_LABEL}"):
                return EXIT_UNREADABLE
            time.sleep(self.interval)
        self.reads.good()
        issues = [i for i in found if "pull_request" not in i and isinstance(i.get("number"), int)]
        if not issues:
            print(f"messages: not read (no open issue labelled {ASSIGN_LABEL})", flush=True)
            return None
        chosen = max(issues, key=lambda i: i["number"])
        self.issue = chosen["number"]
        count = chosen.get("comments")
        self.thread = Thread(
            f"repos/{self.repo}/issues/{self.issue}/comments",
            tail=count if isinstance(count, int) and count > 0 else None,
        )
        while (comments := self.thread.read()) is None:
            if self.reads.failed(f"the comments of #{self.issue}"):
                return EXIT_UNREADABLE
            time.sleep(self.interval)
        self.reads.good()
        self.seen = newest(comments) or 0
        return None

    def poll(self) -> int | None:
        """0 after printing a new `tell` line, EXIT_UNREADABLE on five unread polls, or None. A
        `Continued in #<n>` by a listed author moves the reads to the new issue (answer 3c)."""
        self.changed = False
        if self.issue is None or self.thread is None:
            return None
        comments = self.thread.read()
        if comments is None:
            return EXIT_UNREADABLE if self.reads.failed(f"the comments of #{self.issue}") else None
        self.reads.good()
        self.changed = self.thread.changed
        for comment in comments:
            line = tell_line(comment, self.me, self.allowed)
            match = TELL.fullmatch(line) if line and comment.get("id", 0) > self.seen else None
            if match:
                print(f"tell {match.group(2)}", flush=True)
                return 0
        moved = self.thread.moved(self.seen, self.allowed)
        if moved is not None and moved != self.issue:
            self.issue, self.changed = moved, True
            self.thread = Thread(f"repos/{self.repo}/issues/{moved}/comments")
            return self.poll()
        return None


# --- the shape of a brief (rule 4) ------------------------------------------------------------


def brief_problems(body: str | None, limits: dict[str, int] | None = None) -> list[str]:
    """What rule 4 finds wrong with an issue body; it never repeats the sentence. `limits` is
    `config.brief_code_paths(root)`, the defaults when None (amendment 168)."""
    lines = (body or "").splitlines()
    problems: list[str] = []
    sentences = [m for m in (SENTENCE.fullmatch(x.rstrip()) for x in lines) if m]
    if len(sentences) != 1:
        problems.append("rule 4: exactly one line Sentence: with the sentence in quotation marks")
    elif not 1 <= len(sentences[0].group(1)) <= 300:
        problems.append("rule 4: the Sentence is not 1 to 300 characters")
    heads = [i for i, x in enumerate(lines) if x.startswith("Answers") and x.rstrip().endswith(":")]
    if len(heads) != 1:
        problems.append("rule 4: exactly one line that starts Answers and ends with a colon")
    else:
        numbers = [int(m.group(1)) for m in map(NUMBERED.match, lines[heads[0] + 1 :]) if m]
        if numbers != list(range(1, len(numbers) + 1)) or not numbers:
            problems.append("rule 4: the Answers items are not numbered 1, 2, ... without a gap")
    for line in lines:
        if line.startswith("Depends-on") and not DEPENDS.fullmatch(line.rstrip()):
            problems.append("rule 4: a Depends-on line is not Depends-on: #n")
    if sum(1 for x in lines if SIZE.fullmatch(x.rstrip())) != 1:
        problems.append("rule 4: exactly one line Size: S, Size: M or Size: L")
    else:
        problems += size_problems(lines, BRIEF_CODE_PATHS if limits is None else limits)
    return problems + line_problems(lines)


NOT_CODE = ("tests/", "docs/", "changelog.d/")  # amendment 168: none is a code path


def size_problems(lines: list[str], limits: dict[str, int]) -> list[str]:
    """Amendment 168 of rule 4 (brief #1121, ADR-0479): `Size: S` and `Size: M` allow at most
    `limits` code paths, a `Touches:` entry outside tests, docs, changelog fragments and
    `kit/hashes.json`; a `Broad:` line lifts that limit. `Size: L` is refused with `Wave:`."""
    size = next(x.rstrip()[-1] for x in lines if SIZE.fullmatch(x.rstrip()))
    if size == "L":
        if any(x.startswith("Wave:") for x in lines):
            return ["rule 4: Size L is refused for a planned build (Wave:): split the brief"]
        return []
    if any(x.startswith("Broad:") for x in lines):
        return []
    touches = [x.rstrip()[len("Touches:") :] for x in lines if x.startswith("Touches:")][:1]
    entries = {e.strip() for t in touches for e in t.split(",") if e.strip()}
    code = len({e for e in entries if not e.startswith(NOT_CODE) and e != "kit/hashes.json"})
    if code <= limits[size]:
        return []
    return [
        f"rule 4: Size {size} allows at most {limits[size]} code paths, Touches names {code}:"
        " split the brief or raise Size"
    ]


def contexts_line_problems(body: str | None) -> list[str]:
    """Amendment 142: the one `Contexts:` line of a brief; the router's red-branch brief, a fixed
    repair of the default branch and no design, needs none (SPEC-0032 rule 7)."""
    text = (body or "").splitlines()
    if all(any(x.rstrip() == pair for x in text) for pair in ROUTER_PAIR):
        return []
    lines = [x for x in text if x.startswith(CONTEXTS_PREFIX)]
    if len(lines) != 1:
        return [f"{CONTEXTS_RULE}: exactly one line Contexts: listing {', '.join(CONTEXTS)}"]
    return contexts_problems(lines[0][len(CONTEXTS_PREFIX) :])


def line_problems(lines: list[str]) -> list[str]:
    """SPEC-0034 rule 2: the Advances, Touches and Priority lines (never the sentence)."""
    problems: list[str] = []
    advances = [x.rstrip() for x in lines if x.startswith("Advances")]
    priority = [x.rstrip() for x in lines if x.startswith("Priority")]
    pair = advances == [ROUTER_PAIR[0]] and priority == [ROUTER_PAIR[1]]
    if not pair and (len(advances) != 1 or not ADVANCES.fullmatch(advances[0])):
        problems.append(
            "rule 2: exactly one line Advances: REQ-n (comma-separated) or Advances: new"
        )
    touches = [x.rstrip() for x in lines if x.startswith("Touches")]
    globs = touches[0][len("Touches:") :].split(",") if touches[:1] else []
    if (
        len(touches) != 1
        or not touches[0].startswith("Touches:")
        or not all(g.strip() for g in globs)
    ):
        problems.append("rule 2: exactly one line Touches: with path globs separated by commas")
    adds = [x for x in lines if x.startswith("Adds:")]
    if (
        len(adds) > 1
        or not all(ADDS.fullmatch(x.rstrip()) for x in adds)
        or not all(g.strip() for x in adds for g in x[len("Adds:") :].split(","))
    ):
        problems.append("rule 4: at most one line Adds: with paths separated by commas")
    problems += none_problems(lines)
    broad = [x for x in lines if x.startswith("Broad:")]
    if len(broad) > 1 or not all(BROAD.fullmatch(x.rstrip()) for x in broad):
        problems.append("rule 4: at most one line Broad: with its reason")
    if not pair and (len(priority) > 1 or any(not PRIORITY.fullmatch(x) for x in priority)):
        problems.append("rule 2: at most one line Priority: 0, 1, 2 or 3")
    return problems + measured_problems(lines, pair, priority)


def measured_problems(lines: list[str], pair: bool, priority: list[str]) -> list[str]:
    """SPEC-0032 rule 9: a cause is measured, not reasoned. A `Measured:` line holds the command run
    and the output before and after a change that turns it green; a `Priority: 0` brief needs
    exactly one, except the brief the router writes for a red default branch (it names no cause)."""
    measured = [x.rstrip() for x in lines if x.startswith("Measured")]
    problems: list[str] = []
    if len(measured) > 1 or any(not MEASURED.fullmatch(x) for x in measured):
        problems.append(
            "rule 9: at most one line Measured: with the command and the output before and after"
        )
    elif not measured and not pair and priority == ["Priority: 0"]:
        problems.append(
            "rule 9: a Priority: 0 brief needs one line Measured: with the command and the output"
            " before and after a change that turns it green"
        )
    return problems


def wave_problems(body: str | None, known: set[int] | None = None) -> list[str]:
    """Amendment 140 of SPEC-0030 rule 4: the `Wave:` line of a brief of a repository with a plan
    issue; `known` is the plan's waves, None when they cannot be read (the shape is then enough)."""
    wave = wave_of(body)
    if wave is None:
        return ["rule 4: exactly one line Wave: n (setting: plan_issue)"]
    if known and wave not in known:
        return ["rule 4: the Wave line names a wave the plan does not have"]
    return []


def wave_of(body: str | None) -> int | None:
    """The wave a brief's one good `Wave:` line names, None without one."""
    lines = [x.rstrip() for x in (body or "").splitlines() if x.startswith("Wave:")]
    found = WAVE.fullmatch(lines[0]) if len(lines) == 1 else None
    return int(found.group(1)) if found else None


def plan_issue_set(root) -> bool:
    """`plan_issue` of the `[flow]` table is set, so every brief needs a wave of that plan."""
    table = config_source(root).get("flow")
    return isinstance(table, dict) and table.get("plan_issue") is not None


def plan_waves(repo: str) -> set[int] | None:
    """The waves of the plan: the milestones titled `Wave <n>`; None when they cannot be read."""
    found = pages(f"repos/{repo}/milestones?state=all")
    if found is None:
        return None
    titles = (MILESTONE_WAVE.match(str(m.get("title"))) for m in found if isinstance(m, dict))
    return {int(t.group(1)) for t in titles if t} or None


def advances_ids(body: str) -> list[str]:
    """The requirement ids a brief that passed `brief_problems` advances (empty for `new`)."""
    for line in body.splitlines():
        found = ADVANCES.fullmatch(line.rstrip())
        if found:
            return [] if found.group(1) == "new" else found.group(1).split(", ")
    return []


def depends_on(body: str) -> list[int]:
    found = (DEPENDS.fullmatch(x.rstrip()) for x in body.splitlines())
    return [int(m.group(1)) for m in found if m]


# --- the flow table (SPEC-0034 rules 1 and 5) ------------------------------------------------


def flow_value(root, key: str, default: Any, rule: int) -> Any:
    """A value of the `[flow]` table of agk.toml, `default` when it is not set."""
    try:
        data = tomllib.loads((root / "agk.toml").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise CheckError(f"rule {rule}: agk.toml cannot be read") from exc
    table = data.get("flow", {})
    return table.get(key, default) if isinstance(table, dict) else default


def flow_int(root, key: str, default: int, rule: int) -> int:
    """A whole number, 1 or more, of the `[flow]` table of agk.toml; names the setting only."""
    value = flow_value(root, key, default, rule)
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise CheckError(f"rule {rule}: {key} of the flow table must be a whole number, 1 or more")
    return value


# --- the claims (SPEC-0034 rule 5) ------------------------------------------------------------


def brief_number(pr: dict) -> int | None:
    """The `n` of the line `Brief: #n` of a pull request body (a builder one), else None."""
    for line in str(pr.get("body") or "").splitlines():
        if found := BRIEF_LINE.fullmatch(line.rstrip()):
            return int(found.group(1))
    return None


def plain(body: str) -> str:
    """The body of a comment without the attribution footer that the server adds (`---` and a
    `Generated by` line) and without its last `Who:` line (brief #1289, ADR-0546), so that a take
    or a release written alone on its lines is still read."""
    return without_who(FOOTER.sub("", body)).strip()


def all_takes(comments: list) -> list[tuple]:
    """(when, id, session, login, reserves, released, build) of every take comment, oldest first.

    A `released:` frees a take only when the same account posted it, for the build it names or
    for every build when it names none. A release is read from the first line of the comment
    alone, so a reason may follow on the lines after it; a take is read from the whole body
    (brief #1026, ADR-0437)."""
    takes, releases = [], []
    for c in comments:
        text = plain(c["body"]) if isinstance(c.get("body"), str) else ""
        when, cid = moment(c.get("created_at")), c.get("id", 0)
        if found := TAKE.fullmatch(text):
            reserves = tuple(found["reserves"].split(", ")) if found["reserves"] else ()
            takes.append((when, cid, found.group(1), author_of(c), reserves, found.group(3)))
        elif found := RELEASED.fullmatch(text.split("\n", 1)[0].strip()):
            releases.append((when, cid, found.group(1), author_of(c), found.group(2)))

    def freed(t: tuple) -> bool:
        return any(
            (w, i) > t[:2] and (s, a) == (t[2], t[3]) and b in (None, t[5])
            for w, i, s, a, b in releases
        )

    return sorted((*t[:5], freed(t), t[5]) for t in takes)


def stopped_takes(comments: list) -> dict[int, tuple]:
    """Brief #2337 answer 1: take comment id -> (when, id) of the `Report: none handing over:
    blocked: <what>` first line that its own account posted after it, before any newer take."""
    events = []
    for c in comments:
        text = plain(c["body"]) if isinstance(c.get("body"), str) else ""
        key = (moment(c.get("created_at")), c.get("id", 0))
        if TAKE.fullmatch(text):
            events.append((key, "take", author_of(c)))
        elif BLOCKED_REPORT.fullmatch(text.split("\n", 1)[0].strip()):
            events.append((key, "report", author_of(c)))
    events.sort(key=lambda e: e[0])
    found = {}
    for i, (key, kind, login) in enumerate(events):
        if kind != "take":
            continue
        for later, what, by in events[i + 1 :]:
            if what == "take":
                break
            if by == login:
                found[key[1]] = later
                break
    return found


def blocked_take(comments: list, live: list) -> bool:
    """Brief #2337 answer 1 (ADR-0968): whether the brief's one live take is blocked: its account
    handed over blocked with no pull request after it and no take is newer than that Report
    (Q-2337-1: two live takes are never read as blocked)."""
    if len(live) != 1:
        return False
    report = stopped_takes(comments).get(live[0][1])
    return report is not None and not any(t[:2] > report for t in all_takes(comments))


def live_takes(comments: list, number: int, prs: list, hours: int) -> list[tuple]:
    """(when, id, session, login, reserves, build) of every live take, oldest first.

    A take is live until a `released:` comment of its session, and for `hours` hours or while an
    open pull request has the line `Brief: #<number>` (or a merged one for `hours` hours after its
    merge, the next build of the brief; SPEC-0034 rule 5). A take made before the merge of a pull
    request that finishes the brief is not live (brief #2309, ADR-0955)."""
    now = datetime.now(UTC)
    done = finished_at(prs, number)
    named = any(
        brief_number(pr) == number
        and (
            pr.get("state") == "open"
            or (
                pr.get("merged_at")
                and now - moment(pr["merged_at"]) < timedelta(hours=hours)
                and (done is None or moment(pr["merged_at"]) > done)
            )
        )
        for pr in prs
    )
    return [
        (*t[:5], t[6])
        for t in all_takes(comments)
        if not t[5]
        and (done is None or t[0] > done)
        and (named or now - t[0] < timedelta(hours=hours))
    ]


def finishers(prs: list, number: int) -> list[dict]:
    """The merged pull requests of PRS whose body finishes brief NUMBER (`route.closing_brief`,
    brief #2309): its line `Finishes: #n`, or `Closes #n` beside `Brief: #n`."""
    import route  # here: route.py imports this module

    return [
        pr
        for pr in prs
        if isinstance(pr, dict)
        and pr.get("merged_at")
        and f"#{number}" in str(pr.get("body") or "")
        and route.closing_brief(pr.get("body")) == number
    ]


def finished_at(prs: list, number: int) -> datetime | None:
    """The newest merge of a pull request of PRS that finishes brief NUMBER, else None."""
    return max((moment(pr["merged_at"]) for pr in finishers(prs, number)), default=None)


# --- next (SPEC-0030 rule 3; SPEC-0034 rules 1, 3 and 4) -------------------------------------


@dataclass
class Survey:
    repo: str
    me: str
    max_builders: int
    hours: int
    prs: list  # every pull request, any state
    builders: list  # the open ones with a line `Brief: #n`
    comments: dict = field(default_factory=dict)  # brief number -> its comments
    skipped: list = field(default_factory=list)  # (brief number, why)
    held: list = field(
        default_factory=list
    )  # (brief number, globs) of taken briefs, no pull request
    opened: list = field(
        default_factory=list
    )  # (brief number, globs): taken, its pull request open
    free: list = field(default_factory=list)  # the briefs left, in the order of rule 3
    files: dict = field(default_factory=dict)  # pull request number -> its changed files
    briefs: dict = field(default_factory=dict)  # brief number -> its issue
    fixes: dict = field(default_factory=dict)  # red-branch fix brief -> its alarm (brief #1052)
    gone: dict = field(default_factory=dict)  # session -> hours since its last post (plan only)
    posts: dict = field(default_factory=dict)  # pull request number -> its comments (plan only)
    recent: bool = False  # the closed pull requests are those of a window only (ADR-0529)
    unread: list = field(default_factory=list)  # briefs whose comments the walk left (plan only)
    closed: list | None = None  # every closed pull request, read once when needed (plan only)


@dataclass
class Walk:
    """How the plan reads (brief #1251 answer 1, ADR-0529): the briefs that pass the listing in
    `key` order, comments only until `want` are free; pull requests of `hours` back."""

    key: Callable
    want: int
    hours: int


def is_stale(brief: dict) -> bool:
    """A brief the conductor marked stale: the line `Status: stale` or the label `agk-stale`."""
    lines = (x.rstrip() for x in str(brief.get("body") or "").splitlines())
    labels = {str(x.get("name")) for x in brief.get("labels") or [] if isinstance(x, dict)}
    return STALE_LABEL in labels or STALE_LINE in lines


def is_parked(brief: dict) -> bool:
    """A parked brief (#615, ADR-0301): the label `agk:parked` or a `Parked:` line in its body."""
    lines = (x.strip() for x in str(brief.get("body") or "").splitlines())
    labels = {str(x.get("name")) for x in brief.get("labels") or [] if isinstance(x, dict)}
    return PARKED_LABEL in labels or any(x.startswith(PARKED_PREFIX) for x in lines)


def hold_state(root, comments: list, number: int) -> tuple[str | None, list[str]]:
    """Amendment 142: (the reason of the brief's live hold or None, the logins of a `Hold:` by
    someone not in `spec_approvers`). The latest `Hold:` or `Release:` by an approver decides."""
    lines = [
        (moment(c.get("created_at")), c.get("id", 0), author_of(c), m)
        for c in comments
        if (m := HOLD.fullmatch(first_line(c)) or RELEASE.fullmatch(first_line(c)))
        and int(m.group(1)) == number
    ]
    if not lines:
        return None, []
    approvers = set(spec_approvers(root))
    latest: re.Match | None = None
    ignored: list[str] = []
    for _, _, login, found in sorted(lines, key=lambda x: x[:2]):
        if login in approvers:
            latest = found
        elif found.re is HOLD and login not in ignored:
            ignored.append(login)
    return (latest.group(2) if latest is not None and latest.re is HOLD else None), ignored


def judge(
    repo: str,
    brief: dict,
    me: str,
    prs: list,
    hours: int,
    shape: Callable = lambda body, _number=None, _filed=None: brief_problems(body),
    root=None,
    known_open: set[int] | None = None,
    read: bool = True,
) -> tuple[str | None, list | None]:
    """Why the brief is not for this session (or None when it is free), and its comments.

    With `known_open` (the plan, ADR-0529) a dependency is open when that set holds it, else
    closed; with `read` false the comments are not read and (None, None) says the listing alone
    found nothing against the brief."""
    if is_stale(brief):
        return "stale", []
    if is_parked(brief):
        return "parked", []
    problems = (
        []
        if is_red(brief)  # #854
        else shape(brief.get("body"), brief.get("number"), brief.get("created_at"))
    )
    if problems:
        return problems[0], []
    for dep in depends_on(brief["body"]):
        if known_open is not None:  # ADR-0529: judged from the listings, no GET per dependency
            if dep in known_open:
                return f"depends on #{dep}, which is open", []
            continue
        issue = gh(f"repos/{repo}/issues/{dep}")
        if not isinstance(issue, dict) or "state" not in issue:
            return f"depends on #{dep}, which cannot be read", []
        if issue["state"] != "closed":
            return f"depends on #{dep}, which is open", []
    if not read:
        return None, None
    comments = pages(f"repos/{repo}/issues/{brief['number']}/comments")
    if comments is None:
        return "its comments cannot be read", []
    if root is not None and (reason := hold_state(root, comments, brief["number"])[0]):
        return HELD_PREFIX + reason, comments
    takes = live_takes(comments, brief["number"], prs, hours)
    if takes and not any(t[2] == me for t in takes):
        return f"taken by {takes[0][2]}", comments
    return None, comments


def line_entries(body: str, line: re.Pattern) -> list[str]:
    """The comma-separated entries of the first line of a brief that LINE matches; a line whose
    only entry is `none`, in any case, gives none (brief #1660, ADR-0691)."""
    for text in body.splitlines():
        if found := line.fullmatch(text.rstrip()):
            entries = [g.strip() for g in found.group(1).split(",")]
            return [] if [e.lower() for e in entries] == ["none"] else entries
    return []


def none_problems(lines: list[str]) -> list[str]:
    """Brief #1660: `none` beside a path, or with punctuation, is refused naming the line."""
    out = []
    for key, rule in (("Adds:", "rule 4"), ("Touches:", "rule 2")):
        for text in (x for x in lines if x.startswith(key)):
            entries = [e.strip() for e in text[len(key) :].split(",")]
            word = [e for e in entries if re.fullmatch(r"none\W*", e, re.I)]
            if word and [e.lower() for e in entries] != ["none"]:
                out.append(
                    f"{rule}: the {key} line names none beside a path or with punctuation; "
                    f"write {key} none alone"
                )
    return out


def touches_of(body: str) -> list[str]:
    """What a brief works on: its `Touches:` and `Adds:` lines as one list (amendment 141 item 1).
    Only the two refusals of `session_plan.touch_problems` read the lines apart."""
    return line_entries(body, TOUCHES) + line_entries(body, ADDS)


def priority_of(body: str) -> int:
    for line in body.splitlines():
        if found := PRIORITY.fullmatch(line.rstrip()):
            return int(found.group(1))
    return 2


def brief_shape(root, repo: str, s: Survey | None = None) -> Callable:
    """What this repository refuses in a brief body: rule 4, and the wave with a plan issue. With
    the survey S and a brief's number, an `Adds:` refusal is read again against the files the
    brief's own merged pull requests added (brief #1717). From `[flow] brief_study_fails_from`,
    a brief filed on or after it (its `created_at`, else today) also fails its study lines, each
    as `rule 4: study: ...` (brief #1815 answer 4); the setting is read, and refused, here."""
    import common
    from brief_study import study_failures
    from session_plan import ADDS_EXISTS, own_added, touch_problems, touch_rules

    # The default branch's files, never the main folder's (brief #1301, ADR-0551).
    rules = touch_rules(root, f"origin/{load_config(Path(root))['default_branch']}")
    known = plan_waves(repo) if plan_issue_set(root) else None
    waves = plan_issue_set(root)
    limits = brief_code_paths(root)
    study_day = brief_study_fails_from(Path(root))
    today = common.utc_day()

    def shape(body: str | None, number: int | None = None, filed: object = None) -> list[str]:
        found = brief_problems(body, limits) + (wave_problems(body, known) if waves else [])
        if found:
            return found
        found = touch_problems(str(body), rules)
        if s is not None and isinstance(number, int) and number > 0:
            if any(p.endswith(ADDS_EXISTS) for p in found):
                found = touch_problems(str(body), rules, own_added(s, number))
        if found or study_day is None:
            return found
        return [f"rule 4: {p}" for p in study_failures(str(body), Path(root), filed, today)]

    return shape


TAKEN_LABEL = "agk:taken"  # a take shown in the issue listing (brief #1251 answer 2, ADR-0529)


def has_label(issue: dict, name: str) -> bool:
    return name in {str(x.get("name")) for x in issue.get("labels") or [] if isinstance(x, dict)}


def recent_pulls(repo: str, hours: int) -> list | None:
    """The open pull requests and the closed ones updated in the last `hours` (ADR-0529 decision
    4): `state=open`, then `state=closed` by `sort=updated`, newest first, until a page reaches
    past the window. A pull request whose update time cannot be read is kept."""
    opened = pages(f"repos/{repo}/pulls?state=open")
    if opened is None:
        return None
    found = [p for p in opened if isinstance(p, dict) and p.get("state") == "open"]
    seen = {p.get("number") for p in found}
    cutoff = datetime.now(UTC) - timedelta(hours=hours)

    def old(p: dict) -> bool:
        when = str(p.get("updated_at") or "")
        return bool(when) and moment(when) < cutoff

    page = 1
    while True:
        endpoint = f"repos/{repo}/pulls?state=closed&sort=updated&direction=desc"
        chunk = gh(f"{endpoint}&per_page={PAGE}&page={page}")
        if not isinstance(chunk, list):
            return None
        for p in chunk:
            if isinstance(p, dict) and p.get("state") != "open" and p.get("number") not in seen:
                if not old(p):
                    found.append(p)
                    seen.add(p.get("number"))
        if len(chunk) < PAGE or any(isinstance(p, dict) and old(p) for p in chunk):
            return found
        page += 1


def survey(
    root,
    repo: str,
    me: str,
    issues: list | None = None,
    walk: Walk | None = None,
    prs_read: list | None = None,
) -> Survey:
    """Everything `next`, `demand` and `ids` read: the pull requests, the briefs and their takes.
    `prs_read`, when given, are the recent pull requests a claim already read (brief #1435).

    While the default branch is red only its brief is left (SPEC-0032 rule 7), with each fix brief
    of it (`session_plan.fix_briefs`, brief #1052) in `fixes`."""
    limit = flow_int(root, "max_builders", MAX_BUILDERS, 1)
    hours = flow_int(root, "claim_hours", CLAIM_HOURS, 5)
    issues = pages(f"repos/{repo}/issues?state=open&labels={LABEL}") if issues is None else issues
    if issues is None:
        raise CheckError("rule 3: the open briefs cannot be read")
    everything = issues
    red = {i["number"] for i in issues if is_red(i)}
    issues = [i for i in issues if i["number"] in red] if red else issues
    # The red-branch brief goes before the capacity and the overlap, and no pull request is read.
    walk = None if red else walk
    prs: list | None = []
    if red:
        prs = []
    elif walk is not None:
        prs = recent_pulls(repo, max(walk.hours, hours))
    elif prs_read is not None:
        prs = prs_read
    else:
        prs = pages(f"repos/{repo}/pulls?state=all")
    if prs is None:
        raise CheckError("rule 1: the pull requests cannot be read")
    builders = [p for p in prs if p.get("state") == "open" and brief_number(p) is not None]
    found = Survey(
        repo, me, limit, hours, prs, builders, recent=walk is not None or prs_read is not None
    )
    found.briefs = {i["number"]: i for i in issues if "pull_request" not in i}
    named = {brief_number(p) for p in prs if p.get("state") == "open"}
    shape = brief_shape(root, repo, found)
    known_open = None
    if walk is not None:
        known_open = {i["number"] for i in everything if isinstance(i.get("number"), int)}
        known_open |= {p["number"] for p in prs if p.get("state") == "open" and "number" in p}

    # Brief #2309 (ADR-0955): a listed brief that a merged pull request read here finished, with
    # no open pull request, is closed though the listing lags: it holds nothing and is not offered.
    finished = {
        i["number"]: pr["number"]
        for i in issues
        if i["number"] not in named and (pr := next(iter(finishers(prs, i["number"])), None))
    }
    want = 0
    if walk is not None:  # the free slots: the ceiling less the running work the listings show
        labelled = {i["number"] for i in issues if has_label(i, TAKEN_LABEL)} - set(finished)
        running = labelled | (named - {None})
        want = max(1, walk.want - len(running))

    def order(briefs: list) -> list:
        listed = [i for i in briefs if "pull_request" not in i]
        if walk is None:
            return sorted(listed, key=lambda i: i["number"])
        return sorted(listed, key=walk.key)

    def sort(briefs: list, pulls: list) -> None:
        for brief in order(briefs):
            if walk is not None:  # ADR-0529: comments only while the free slots are not filled
                must = has_label(brief, TAKEN_LABEL) or brief["number"] in named
                if not must and len(found.free) >= want:
                    why, _ = judge(repo, brief, me, pulls, hours, shape, root, known_open, False)
                    if why is None:
                        found.unread.append(brief["number"])
                        continue
            why, comments = judge(repo, brief, me, pulls, hours, shape, root, known_open)
            comments = comments or []
            found.comments[brief["number"]] = comments
            if why is None and brief["number"] in finished:
                why = f"finished by #{finished[brief['number']]}"
            if why is None:
                found.free.append(brief)
                continue
            found.skipped.append((brief["number"], why))
            running = why.startswith("taken by") or (
                why.startswith(HELD_PREFIX)
                and any(t[2] != me for t in live_takes(comments, brief["number"], pulls, hours))
            )
            if running and brief["number"] not in named:
                live = live_takes(comments, brief["number"], pulls, hours)
                # brief #2337: a blocked take keeps its brief (and its slot) but no `Touches:`
                touches = [] if blocked_take(comments, live) else touches_of(brief["body"])
                found.held.append((brief["number"], touches))
            elif running:  # brief #2238: its `Touches:` hold while its pull request is open
                found.opened.append((brief["number"], touches_of(brief["body"])))

    sort(issues, prs)
    if red:  # brief #1052: each fix brief of the alarm goes beside it, before capacity and overlap
        from session_plan import fix_briefs  # the plan builds on this module

        read: list = []

        def pulls() -> list:
            got = pages(f"repos/{repo}/pulls?state=open")
            if got is None:
                raise CheckError("rule 1: the pull requests cannot be read")
            read.extend(p for p in got if p.get("state") == "open")
            return read

        found.fixes = fix_briefs(root, everything, found.comments, pulls)
        fixes = [i for i in everything if i["number"] in found.fixes]
        found.briefs.update({i["number"]: i for i in fixes})
        sort(fixes, read)  # a take of a fix brief lives while its open pull request does
    found.free.sort(key=lambda b: (priority_of(b["body"]), b["number"]))
    return found


def glob_regex(glob: str) -> re.Pattern:
    """A path glob: `*` and `?` stay in one directory, `**` crosses them, `dir/` is `dir/**`."""
    glob = glob + "**" if glob.endswith("/") else glob
    out, i = "", 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif glob.startswith("**", i):
            out, i = out + ".*", i + 2
        else:
            out += {"*": "[^/]*", "?": "[^/]"}.get(glob[i]) or re.escape(glob[i])
            i += 1
    return re.compile(out)


def literal(glob: str) -> str:
    return re.split(r"[*?]", glob, maxsplit=1)[0]


# Shared-mechanical without a `merge=union` mark (brief #2589, Q-2589-1 answer A, ADR-1054): every
# brief with an ADR adds a `[[signal]]` row (ADR-1018), a file of its own in the folder (brief
# #2646, ADR-1076), so the plan never holds a brief for it. The header file stays named because
# briefs filed before that name it in `Touches:`. Both names stay in `metrics` (ADR-1018).
SHARED_MECHANICAL = ("changelog.d/**", SIGNALS_FILE, f"{SIGNALS_DIR}/**")


def shared_patterns(root) -> list[str]:
    """Shared-mechanical paths (SPEC-0034 rule 7a): `SHARED_MECHANICAL` and the `merge=union`
    files."""
    found = list(SHARED_MECHANICAL)
    try:
        text = (root / ".gitattributes").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return found
    for line in text.splitlines():
        parts = line.split()
        if len(parts) > 1 and "merge=union" in parts[1:]:
            found.append(parts[0])
    return found


def pull_files(s: Survey, pr: dict) -> list:
    if pr["number"] not in s.files:
        listed = pages(f"repos/{s.repo}/pulls/{pr['number']}/files")
        if listed is None:
            raise CheckError("rule 3: the files of an open pull request cannot be read")
        s.files[pr["number"]] = listed
    return s.files[pr["number"]]


def overlap(root, s: Survey, brief: dict) -> str | None:
    """Why the `Touches:` of the brief overlap open work (rule 3), or None."""
    shared = [glob_regex(p) for p in shared_patterns(root)]
    mine = [
        g for g in touches_of(brief["body"]) if not any(r.fullmatch(literal(g)) for r in shared)
    ]
    for number, theirs in [*s.held, *s.opened]:  # brief #2238: an open pull request's brief too
        if any(literal(a).startswith(literal(b)) or literal(b).startswith(literal(a))
               for a in mine for b in theirs):  # fmt: skip
            return f"overlaps the taken brief #{number}"
    for pr in s.builders:
        paths = [str(f.get("filename")) for f in pull_files(s, pr)]
        paths = [p for p in paths if not any(r.fullmatch(p) for r in shared)]
        if any(glob_regex(g).fullmatch(p) for g in mine for p in paths):
            return f"overlaps open pull request #{pr['number']}"
    return None


RULE_LINE = re.compile(r"(?m)^\+?(\d+)\. ")


def numbers_in_use(root, s: Survey, exclude: int | None = None) -> dict[str, int]:
    """The highest requirement, spec, ADR and session-rule number taken on the default branch, by
    the files an open builder pull request adds (all but `exclude`, the caller's own, whose numbers
    the caller already holds) and by the reservations of live takes (rule 4)."""
    ref = f"origin/{load_config(root)['default_branch']}"
    base = next_free_ids(root, ref)
    rules = [int(n) for n in RULE_LINE.findall(show(root, ref, RULES_FILE) or "")]
    top = {
        "req": int(base["req"][4:]) - 1,
        "spec": int(base["spec"]) - 1,
        "adr": int(base["adr"]) - 1,
        "rule": max(rules, default=0),
    }
    for pr in s.builders:
        if pr.get("number") == exclude:
            continue
        for entry in pull_files(s, pr):
            if entry.get("filename") == RULES_FILE:
                added = [ln for ln in str(entry.get("patch") or "").splitlines() if ln[:1] == "+"]
                for n in RULE_LINE.findall("\n".join(added)):
                    top["rule"] = max(top["rule"], int(n))
            found = re.fullmatch(r"docs/(adr|specs)/(\d{4})-[^/]+\.md", str(entry.get("filename")))
            if found and entry.get("status") == "added":
                key = "adr" if found.group(1) == "adr" else "spec"
                top[key] = max(top[key], int(found.group(2)))
            if entry.get("filename") == "docs/requirements.md":
                for n in re.findall(r"(?m)^\+### REQ-(\d{3})\b", entry.get("patch") or ""):
                    top["req"] = max(top["req"], int(n))
    kinds = {"REQ": "req", "SPEC": "spec", "ADR": "adr"}
    held = [r for b in s.briefs.values() for r in brief_reserved(str(b.get("body") or "")) or []]
    for number, comments in s.comments.items():
        for live in live_takes(comments, number, s.prs, s.hours):
            held += live[4]
    for reserved in held:
        kind, _, digits = reserved.partition("-")
        top[kinds[kind]] = max(top[kinds[kind]], int(digits))
    return top


def brief_reserved(body: str) -> list[str] | None:
    """The REQ, SPEC and ADR numbers of a brief's own `Reserved:` lines, read before the first `(`;
    None for a brief with no such line (brief #854 answer 6)."""
    lines = [m for x in body.splitlines() if (m := RESERVED_LINE.fullmatch(x.strip()))]
    if not lines:
        return None
    found = [n for m in lines for n in NUMBER_RE.findall(m.group(1).split("(", 1)[0])]
    return list(dict.fromkeys(found))


def number_taken(root, s: Survey, own: list[str]) -> str | None:
    """Brief #2298 answer 4 (ADR-0953): the first of OWN that the default branch holds (an ADR or
    spec file, a requirement heading), an open pull request adds, an open brief's `Reserved:` line
    or a live take holds; None when every one is free. A draft's numbers are read at filing."""
    ref = f"origin/{load_config(root)['default_branch']}"
    _, names = run_git(root, "ls-tree", "--name-only", ref, "docs/adr/", "docs/specs/")
    reqs = show(root, ref, "docs/requirements.md") or ""
    folders = {"ADR": "docs/adr/", "SPEC": "docs/specs/"}
    for held in own:
        kind, _, digits = held.partition("-")
        if kind == "REQ" and re.search(rf"(?m)^### REQ-{digits}\b", reqs):
            return held
        start = f"{folders.get(kind)}{digits}-"
        if kind in folders and any(n.startswith(start) for n in names.split()):
            return held
    found = held_elsewhere(s, 10**9, own)  # a brief not yet filed: every open brief is earlier
    return found[0] if found else None


class ReservationHeld(Exception):
    """A number of a brief's `Reserved:` line is held elsewhere; the message names both."""


def held_elsewhere(s: Survey, number: int, own: list[str]) -> tuple[str, int] | None:
    """(a number of OWN, who holds it): an open pull request of another brief that adds it, an
    earlier open brief that reserves it (of two briefs the later yields, as in the plan), or a live
    take of another brief. A read of a pull request's files that fails stops the take."""
    from session_plan import added_numbers, pr_brief  # the plan builds on this module

    for held in own:
        for pr in s.prs:
            if (
                pr.get("state") == "open"
                and pr_brief(pr) != number
                and held in added_numbers(s, pr)
            ):
                return held, pr["number"]
        for other, brief in sorted(s.briefs.items()):
            if other < number and held in (brief_reserved(str(brief.get("body") or "")) or []):
                return held, other
        for other, comments in sorted(s.comments.items()):
            live = live_takes(comments, other, s.prs, s.hours) if other != number else []
            if any(held in take_row[4] for take_row in live):
                return held, other
    return None


def reservation(root, s: Survey, brief: dict) -> list[str]:
    """The brief's own `Reserved:` numbers, refused when held elsewhere (brief #854 answer 6);
    with no such line REQ, SPEC and ADR for `Advances: new`, else an ADR."""
    own = brief_reserved(brief["body"])
    if own is not None:
        if found := held_elsewhere(s, brief["number"], own):
            raise ReservationHeld(
                f"rule 4 of SPEC-0050: Reserved {found[0]} of #{brief['number']} "
                f"is also held by #{found[1]}"
            )
        return own
    try:
        top = numbers_in_use(root, s)
    except CheckError:
        print("note: the numbers cannot be counted, none is reserved (rule 4)", file=sys.stderr)
        return []
    ids = [f"ADR-{top['adr'] + 1:04d}"]
    if "Advances: new" in [x.rstrip() for x in brief["body"].splitlines()]:
        ids = [f"REQ-{top['req'] + 1:03d}", f"SPEC-{top['spec'] + 1:04d}", *ids]
    return ids


def run_mark(root, number: int, build: str | None) -> str | None:
    """Brief #2239 answer 1 (ADR-0922): this clone's mark for the brief and build, a random hex
    token of 12 characters made once and kept under its git folder (never tracked, never pushed);
    None outside a git work tree, where a take is posted unmarked as before."""
    found = git(root, "rev-parse", "--git-dir", check=False).strip()
    if not found:
        return None
    base = Path(found) if Path(found).is_absolute() else Path(root) / found
    path = base / "agk" / (f"run-{number}" + (f"-{build}" if build else ""))
    with contextlib.suppress(OSError, UnicodeDecodeError):
        if re.fullmatch(RUN_MARK, kept := path.read_text(encoding="utf-8").strip()):
            return kept
    mark = secrets.token_hex(6)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(mark + "\n", encoding="utf-8")
    except OSError:
        return None
    return mark


def take_marks(comments: list) -> dict:
    """Comment id -> the run mark its take names (brief #2239), for the takes that name one."""
    found = {}
    for c in comments:
        text = plain(c["body"]) if isinstance(c.get("body"), str) else ""
        if (match := TAKE.fullmatch(text)) and match["run"]:
            found[c.get("id", 0)] = match["run"]
    return found


def twice(comments: list, live: list, me: str, build: str | None, run: tuple | None) -> bool:
    """Brief #2239 answers 2 and 5: whether another run holds this session's take of the brief
    and build. The holder is the run of the oldest marked live take of the same session and build
    within `[flow] silent_minutes` (a newer take of another run never refuses it); it is another
    run's when its mark differs from this clone's. An unmarked take, and every take when this
    clone has no mark, is never another run's (Q-1)."""
    if run is None or run[0] is None:
        return False
    marks, since = take_marks(comments), datetime.now(UTC) - timedelta(minutes=run[1])
    stopped = stopped_takes(comments)  # brief #2337 answer 3: a blocked take is no rival run
    inside = [
        t for t in live
        if t[2] == me and t[5] == build and t[1] in marks and t[0] > since and t[1] not in stopped
    ]  # fmt: skip
    return bool(inside) and marks[inside[0][1]] != run[0]


def take(
    s: Survey, brief: dict, reserve, build: str | None = None, gate=None, root=None
) -> str | None:
    """Post the take unless this session already holds one; the reason it was lost, or None.
    A take of a build conflicts with a take of the same build and with a take of the whole brief.
    `gate`, when given (`claim`), is asked just before the post and refuses it with its reason.
    With `root` (`claim`, `next --take`), the take names this clone's run, and a live take of the
    same name and build from another run within `[flow] silent_minutes` refuses it (brief #2239)."""
    from session_plan import holding  # the plan's reading of a take (brief #345, ADR-0195)

    number, me, comments = brief["number"], s.me, s.comments[brief["number"]]
    run = None
    if root is not None:
        window = flow_int(root, "silent_minutes", SILENT_MINUTES, 1)
        run = (run_mark(root, number, build), window)
    started = (
        f"started twice: {me} already holds this brief from another run "
        "(setting: [flow] silent_minutes)"
    )

    def rivals(found: list) -> list:
        found = holding(s, number, found)
        return [t for t in found if build is None or t[5] in (None, build)]

    live = live_takes(comments, number, s.prs, s.hours)
    # Brief #2337 answers 2 and 3: a blocked take keeps its brief from another session, posting
    # nothing; for its own session it is not its own, so a restart re-judges through the gate.
    stopped = blocked_take(comments, live)
    if stopped and live[0][2] != me:
        return f"taken by {live[0][2]}"
    own = [] if stopped else [t for t in live if t[2] == me and t[5] == build]
    if twice(comments, live, me, build, run):
        return started
    marks = take_marks(comments)
    held_here = run and run[0] and any(marks.get(t[1]) == run[0] for t in own)
    if not own or (not held_here and run and run[0] and marks.get(own[-1][1])):
        if build is not None and (other := [t for t in rivals(live) if t[2] != me]):
            return f"taken by {other[0][2]}"
        if gate is not None and (why := gate()):
            return why
        day = datetime.now(UTC).strftime("%Y-%m-%d")
        body = f"body=taken: {me} {day}" + (f" build ({build})" if build else "")
        if run and run[0]:
            body += f" run {run[0]}"
        if any(not t[5] for t in all_takes(comments)):
            body += " retakes"
        try:
            numbers = reserve()
        except ReservationHeld as exc:
            return str(exc)
        if numbers:
            body += " reserves " + ", ".join(numbers)
        if gh(f"repos/{s.repo}/issues/{number}/comments", "-f", body, method="POST") is None:
            return "the take cannot be posted"
        comments = pages(f"repos/{s.repo}/issues/{number}/comments") or []
        if twice(comments, live_takes(comments, number, s.prs, s.hours), me, build, run):
            return f"lost the take to {me}"  # answer 5: two runs in one second, the oldest wins
    oldest = rivals(live_takes(comments, number, s.prs, s.hours))
    if oldest and oldest[0][2] != me:
        return f"lost the take to {oldest[0][2]}"
    return None


def mine(root, me: str, pr_number: int | None, brief: int | None) -> int:
    """Brief #424: whether this session holds the work a message names (GET only)."""
    repo = repo_name(root)
    pull: Any = None
    if pr_number is not None:
        pull = gh(f"repos/{repo}/pulls/{pr_number}")
        if not isinstance(pull, dict) or "number" not in pull:
            raise CheckError("rule 5: the pull request cannot be read")
        brief = brief_number(pull)
        if brief is None:
            print(f"not mine: #{pr_number} names no brief")
            return 1
    comments = pages(f"repos/{repo}/issues/{brief}/comments")
    prs = pages(f"repos/{repo}/pulls?state=all")
    if comments is None or prs is None:
        raise CheckError("rule 5: the brief and the pull requests cannot be read")
    takes = live_takes(
        comments, int(brief or 0), prs, flow_int(root, "claim_hours", CLAIM_HOURS, 1)
    )
    if any(t[2] == me for t in takes):
        print("mine")
        return 0
    if pr_number is not None and (head := held_head(comments, me, pull, root)):
        print(f"mine (record only at {head})")  # brief #2330 answer 2: that head only
        return 0
    print(
        f"not mine: #{brief} belongs to {takes[0][2]}"
        if takes
        else f"not mine: #{brief} has no live take"
    )
    return 1


def record_takes(comments: list, hours: int) -> list[tuple]:
    """Brief #2330 answer 3: (when, id, session, login, pull request, sha12) of every live
    record-only take, oldest first: within `[flow] claim_hours` and not released by a later
    `released:` of the same session and account, as every take lapses (SPEC-0034 rule 5)."""
    now, found, releases = datetime.now(UTC), [], []
    for c in comments:
        text = plain(c["body"]) if isinstance(c.get("body"), str) else ""
        when, cid = moment(c.get("created_at")), c.get("id", 0)
        if hit := RECORD_TAKE.fullmatch(text):
            found.append((when, cid, hit.group(1), author_of(c), int(hit.group(3)), hit["head"]))
        elif hit := RELEASED.fullmatch(text.split("\n", 1)[0].strip()):
            releases.append((when, cid, hit.group(1), author_of(c)))
    return sorted(
        t
        for t in found
        if now - t[0] < timedelta(hours=hours)
        and not any((w, i) > t[:2] and (n, a) == t[2:4] for w, i, n, a in releases)
    )


def held_head(comments: list, me: str, pull: Any, root) -> str | None:
    """The sha12 of pull request PULL's head when ME holds the oldest live record-only take of
    that head (answers 2 and 7), else None; a head that moved is no longer held."""
    if not isinstance(pull, dict) or pull.get("state") != "open":
        return None
    head = str((pull.get("head") or {}).get("sha") or "")[:12]
    hours = flow_int(root, "claim_hours", CLAIM_HOURS, 1)
    on = [t for t in record_takes(comments, hours) if (t[4], t[5]) == (pull.get("number"), head)]
    return head if on and on[0][2] == me else None


def head_record(root, head: str) -> bool:
    """Whether the conductor's check can read a record of HEAD: the clone's shared evidence folder,
    then the note of the head on origin (`evidence.load_shared`); a bad record is none."""
    import evidence

    try:
        evidence.load_shared(Path(root), head)
    except Exception:  # noqa: BLE001 - Unreadable or Usage alike: no record the check can read
        return False
    return True


def record_mark(root) -> Path | None:
    """`<git dir>/agk/record-only`, the head a record-only take of this clone holds (answer 2)."""
    found = git(root, "rev-parse", "--absolute-git-dir", check=False).strip()
    return Path(found) / "agk" / "record-only" if found else None


def claim_record_only(root, me: str, number: int, pr_number: int) -> int:
    """Brief #2330 answer 1 (amendment 297 to SPEC-0050 rule 4): take pull request P's head for its
    record only. No overlap judgement, no reservation and no label: the take changes no file."""
    from common import execution

    if execution(root) != "local":  # answer 5: hosted, hybrid and pool have CI as the evidence
        print(f"skip #{number}: {RECORD_CI}")
        return 1
    repo = repo_name(root)
    pull = gh(f"repos/{repo}/pulls/{pr_number}")
    if not isinstance(pull, dict) or "number" not in pull:
        raise CheckError("rule 5: the pull request cannot be read")
    head = str((pull.get("head") or {}).get("sha") or "")
    if pull.get("state") != "open" or brief_number(pull) != number or len(head) < 12:
        print(f"skip #{number}: {RECORD_ONLY_REFUSED}")
        return 1
    comments = pages(f"repos/{repo}/issues/{number}/comments")
    prs = pages(f"repos/{repo}/pulls?state=all")
    if comments is None or prs is None:
        raise CheckError("rule 5: the brief and the pull requests cannot be read")
    hours = flow_int(root, "claim_hours", CLAIM_HOURS, 1)
    if full := live_takes(comments, number, prs, hours):  # answer 7: it records its own head
        print(f"skip #{number}: belongs to {full[0][2]}")
        return 1
    if head_record(root, head):
        print(f"skip #{number}: {RECORD_ONLY_REFUSED}")
        return 1
    on = [t for t in record_takes(comments, hours) if (t[4], t[5]) == (pr_number, head[:12])]
    if on and on[0][2] != me:
        print(f"skip #{number}: belongs to {on[0][2]}")
        return 1
    if not on:
        day = datetime.now(UTC).strftime("%Y-%m-%d")
        line = f"body=taken: {me} {day} record-only #{pr_number} at {head[:12]}"
        if gh(f"repos/{repo}/issues/{number}/comments", "-f", line, method="POST") is None:
            print(f"skip #{number}: the take cannot be posted")
            return 1
        comments = pages(f"repos/{repo}/issues/{number}/comments") or []
        if held_head(comments, me, pull, root) is None:
            on = [t for t in record_takes(comments, hours) if t[4] == pr_number]
            print(f"skip #{number}: lost the take to {on[0][2] if on else 'another session'}")
            return 1
    if (mark := record_mark(root)) is not None:
        with contextlib.suppress(OSError):
            mark.parent.mkdir(parents=True, exist_ok=True)
            mark.write_text(f"{pr_number} {head[:12]}\n", encoding="utf-8")
    print(f"claimed #{number} record-only #{pr_number} at {head[:12]}")
    return 0


# --- the kind of a brief (SPEC-0045 rule 4, brief #623) ---------------------------------------

# Rule 4's design paths: a directory ends with "/"; `scripts/agk/guard` is the prefix of the guard
# files there (the hooks' guards are under `.claude/hooks/`).
DESIGN_DIRS = ("docs/specs/", "docs/adr/", "constitution/", ".github/", ".claude/hooks/")
DESIGN_FILES = (
    "docs/requirements.md",
    "config/reviewers.yaml",
    "scripts/agk/merge_cleared.py",
    "scripts/agk/route.py",
)
GUARD_PREFIX = "scripts/agk/guard"
# The kit's own test folders, joined so that an installed copy names no kit test path.
TEST_CLASSES = tuple(f"{Path('tests', name).as_posix()}/" for name in ("kit", "kit_dev"))
PROTECTED_LIST = "config/protected-paths.txt"


def may_touch(glob: str, entry: str) -> bool:
    """Whether a `Touches:` glob may match a path of ENTRY (a directory ending with "/", a prefix
    or one file); counting a doubtful glob as matching never lowers a kind (Q-S0045-4)."""
    if entry.endswith("/") or entry == GUARD_PREFIX:
        start = literal(glob)
        return start.startswith(entry) or entry.startswith(start)
    return bool(glob_regex(glob).fullmatch(entry))


RESERVED_ADR = re.compile(r"\bADR-(\d{4})\b")


def own_adrs(lines: list[str], existing: frozenset[int]) -> tuple[str, ...]:
    """Amendment 165: the `docs/adr/<n>-` starts of the brief's own new ADRs, the `ADR-<n>` of
    its one `Reserved:` line with no ADR of that number yet; a repeated line names none."""
    reserved = [x for x in lines if x.startswith("Reserved:")]
    if len(reserved) != 1:
        return ()
    numbers = {int(n) for n in RESERVED_ADR.findall(reserved[0])} - existing
    return tuple(f"docs/adr/{n:04d}-" for n in sorted(numbers))


def kind_of(body: str, protected: list[str] | None, existing: frozenset[int] = frozenset()) -> str:
    """Rule 4, in order: an unreadable line or a design path gives `design`, `Size: S` touching
    only unprotected paths and the test folders gives `small`, anything else `build`. A glob of
    the brief's own new ADR (amendment 165) is not a design path; EXISTING holds the numbers of
    the ADRs already in `docs/adr/`."""
    lines = [x.rstrip() for x in body.splitlines()]
    sizes = [x for x in lines if x.startswith("Size")]
    touches = [x for x in lines if x.startswith("Touches")]
    found = TOUCHES.fullmatch(touches[0]) if len(touches) == 1 else None
    globs = [g.strip() for g in found.group(1).split(",")] if found else []
    adds = [x for x in lines if x.startswith("Adds:")]
    added = ADDS.fullmatch(adds[0]) if len(adds) == 1 else None
    if adds and not added:
        return "design"
    globs += [g.strip() for g in added.group(1).split(",")] if added else []
    if len(sizes) != 1 or not SIZE.fullmatch(sizes[0]) or not globs or not all(globs):
        return "design"
    own = own_adrs(lines, existing)
    globs = [g for g in globs if not literal(g).startswith(own or ("\0",))]
    design = (*DESIGN_DIRS, *DESIGN_FILES, GUARD_PREFIX)
    if any("guard" in g or any(may_touch(g, e) for e in design) for g in globs):
        return "design"
    if protected is None:
        return "design"  # without the list nothing shows that the brief is small
    others = [e for e in protected if e not in TEST_CLASSES]
    if sizes[0] == "Size: S" and not any(may_touch(g, e) for g in globs for e in others):
        return "small"
    return "build"


def protected_entries(root) -> list[str] | None:
    try:
        text = (root / PROTECTED_LIST).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    return [x.strip() for x in text.splitlines() if x.strip() and not x.startswith("#")]


def existing_adrs(root) -> frozenset[int]:
    """The numbers of the ADRs in the checkout's `docs/adr/` (amendment 165)."""
    found = (re.match(r"(\d{4})-", p.name) for p in (Path(root) / "docs" / "adr").glob("*.md"))
    return frozenset(int(m.group(1)) for m in found if m)


def kind_of_brief(root, number: int) -> str:
    """One GET; a brief that cannot be read gives `design`, never lower."""
    brief = gh(f"repos/{repo_name(root)}/issues/{number}")
    body = brief.get("body") if isinstance(brief, dict) else None
    if not isinstance(body, str):
        return "design"
    return kind_of(body, protected_entries(root), existing_adrs(root))


def brief_kind(root, number: int) -> int:
    """`kind --brief N`: prints `kind: <kind>`."""
    print(f"kind: {kind_of_brief(root, number)}")
    return 0


def brief_route(root, number: int) -> int:
    """`route --brief N` (SPEC-0045 rules 3 and 5, brief #1099): the route of the brief's kind's
    tier, or of the next stronger tier with `via <tier>`; `route: none` with no routes table, and
    the caller then uses today's one route. Reads `agk.toml` and one GET, posts nothing."""
    start = builder_start(root)
    routes = model_routes(root, start, builder_slots(root) if start == "assign" else 0)
    setting = model_settings(root)[kind_of_brief(root, number)]
    found = route_of(routes, setting["tier"])
    if found is None:
        print("route: none")
        return 0
    tier, route = found
    key, value = next(iter(route.items()))
    shown = {"task": f"task {value}", "flag": "flag", "slots": f"slots {' '.join(value or [])}"}[
        key
    ]
    via = f" via {tier}" if tier != setting["tier"] else ""
    print(f"route: {setting['tier']} {setting['effort']} {shown}{via}")
    return 0


# --- a build claim, the answer of the conductor and `after` (SPEC-0034 rules 1, 5 and 12) -----


def assign_mode(root) -> str:
    """`assign` of the flow table: `conductor` or `next` (the default); another value is refused."""
    value = flow_value(root, "assign", "next", 1)
    if value not in ASSIGN_MODES:
        raise CheckError("rule 1: assign of the [flow] table must be conductor or next")
    return value


def stale_view(root, s: Survey, number: int) -> None:
    """Read the open briefs and their takes, and judge which sessions are gone, as the plan does
    (brief #345, ADR-0195). A brief or its comments that cannot be read leave nobody gone: an
    old take then still holds, as before."""
    from session_plan import read_gone

    issues = pages(f"repos/{s.repo}/issues?state=open&labels={LABEL}")
    if issues is None:
        return
    for item in issues:
        if "pull_request" in item:
            continue
        s.briefs[item["number"]] = item
        if item["number"] != number:
            found = pages(f"repos/{s.repo}/issues/{item['number']}/comments")
            if found is None:
                return
            s.comments[item["number"]] = found
    read_gone(root, s)


def claim_reservation(root, s: Survey, number: int) -> list[str]:
    """The numbers a `claim` of a whole brief reserves, as `next --take` does (rule 4; the verdict
    on c26b62e of brief #440): read from a survey that sees the open builder pull requests and the
    reservations of every live take. A read that fails reserves nothing, with a note."""
    try:
        seen = survey(root, s.repo, s.me, prs_read=s.prs)
        brief = seen.briefs.get(number) or gh(f"repos/{s.repo}/issues/{number}")
        if not isinstance(brief, dict) or not isinstance(brief.get("body"), str):
            raise CheckError("rule 4: the brief cannot be read")
    except CheckError:
        print("note: the numbers cannot be counted, none is reserved (rule 4)", file=sys.stderr)
        return []
    seen.comments[number] = s.comments[number]
    return reservation(root, seen, brief)


def claim_overlap(root, s: Survey, number: int, seen: dict) -> str | None:
    """Why the brief waits for running work, by the judgement `next` and `plan` share (SPEC-0050
    rules 2 to 4), or None. It reads the open briefs and pull requests as `next` does; a read that
    fails stops the claim (CheckError) and never passes as no overlap. The survey is kept in `seen`
    for the reservation, so that the briefs are read once."""
    from session_plan import (
        ahead_lines,
        exempt,
        read_gone,
        running_conflict,
        settle_takes,
        wait_text,
    )

    shared = exempt(root)
    issues = pages(f"repos/{s.repo}/issues?state=open&labels={LABEL}")
    if issues is None:
        raise CheckError("rule 3: the open briefs cannot be read")
    briefs = [i for i in issues if "pull_request" not in i]
    brief = next((i for i in briefs if i.get("number") == number), None)
    brief = brief or gh(f"repos/{s.repo}/issues/{number}")
    if not isinstance(brief, dict) or not isinstance(brief.get("body"), str):
        raise CheckError("rule 3: the brief cannot be read")
    others = [i for i in briefs if i.get("number") != number]
    view = survey(root, s.repo, s.me, others, prs_read=s.prs)  # brief #1435: read once
    view.prs = s.prs  # the red-branch survey reads none; the overlap needs every open one
    view.builders = [p for p in s.prs if p.get("state") == "open" and brief_number(p) is not None]
    view.briefs[number], view.comments[number] = brief, s.comments[number]
    read_gone(root, view)
    freed, _ = settle_takes(view)
    view.held = [h for h in view.held if h[0] not in freed]
    seen["survey"], seen["brief"] = view, brief
    found = running_conflict(root, view, {**brief, "number": number}, shared)
    for line in [] if found else ahead_lines(view, number):  # brief #1432 answer 1
        print(line)
    return wait_text(found) if found else None


def red_first(root, s: Survey, number: int) -> tuple[bool, str | None]:
    """Whether the brief goes before the overlap while the default branch is red, and the reason
    it is refused then (brief #1368): the open red alarm itself is judged as `next` judges it
    (taken, stale, parked or held, with `next`'s line, found bug #1341), and a fix brief of it
    (`red_fix`, brief #1052) passes. A read that fails stops the claim."""
    issues = pages(f"repos/{s.repo}/issues?state=open&labels={LABEL}")
    if issues is None:
        raise CheckError("rule 3: the open briefs cannot be read")
    if any(i.get("number") == number and is_red(i) for i in issues):
        from session_plan import read_gone, settle_takes

        view = survey(root, s.repo, s.me, issues, prs_read=s.prs)  # as `next` judges the alarm
        read_gone(root, view)
        freed, skipped = settle_takes(view)
        why = next((w for n, w in skipped if n == number), None)
        return True, None if number in freed else why
    return red_fix(root, s, number, issues), None


def red_fix(root, s: Survey, number: int, issues: list | None = None) -> bool:
    """Whether the brief is a fix brief of an open red alarm (`session_plan.fix_briefs`, brief
    #1052): it is then claimed before the overlap. A read that fails stops the claim."""
    from session_plan import fix_briefs

    if issues is None:
        issues = pages(f"repos/{s.repo}/issues?state=open&labels={LABEL}")
    if issues is None:
        raise CheckError("rule 3: the open briefs cannot be read")
    comments = dict(s.comments)
    for alarm in (i for i in issues if is_red(i)):
        found = pages(f"repos/{s.repo}/issues/{alarm['number']}/comments")
        if found is None:
            raise CheckError("rule 3: the comments of the red brief cannot be read")
        comments[alarm["number"]] = found
    pulls = [p for p in s.prs if p.get("state") == "open"]
    return number in fix_briefs(root, issues, comments, pulls)


def main_folder_guard(root) -> bool:
    """True when this session may take work here; prints the refusal or warning line otherwise
    (brief #1301, ADR-0551: `shared_main`, the main folder of a clone other sessions share)."""
    found = main_folder_refusal(Path(root)) if shared_main(Path(root)) else None
    if found is None:
        return True
    print(found[0])
    return not found[1]


FOUND_BUG_LABEL = "found-bug"  # SPEC-0046 rule 4: a failure issue, a brief once promoted


def local_found_bug_refusal(root, repo: str, number: int) -> str | None:
    """Brief #2245 answer 7 (ADR-0927): with `execution = "local"` no issue workflow re-checks a
    body edited after its promotion, so `claim` reads the issue (the one extra read, local only)
    and, for one labelled `found-bug`, runs the brief check on its body; a failure is the refusal,
    naming the check. Any other execution reads nothing more."""
    from common import execution

    if execution(root) != "local":
        return None
    found = gh(f"repos/{repo}/issues/{number}")
    if not isinstance(found, dict):
        raise CheckError("rule 5: the brief cannot be read")
    if not has_label(found, FOUND_BUG_LABEL):
        return None
    import check_brief

    problems, _ = check_brief.brief_result(str(found.get("body") or ""), root, None, found)
    if problems:
        return f"the brief check refuses its body: {problems[0]} (setting: check_brief.py)"
    return None


def claim(root, me: str, number: int, build: str | None) -> int:
    """Read as the plan reads (brief #1435, ADR-0601): each GET once in the run (MEMO),
    unchanged comment pages from the cache, and the plan's `reads:` line at the end."""
    if not main_folder_guard(root):
        return 1
    from session_plan import WINDOW_DAYS, reads_line

    global MEMO
    began, start = time.monotonic(), (CALLS, CACHED, WRITES)
    MEMO = {}  # this run's reads only
    try:
        repo = repo_name(root)
        changed_since_pass(repo)  # answer 3: no request for an unchanged comment page
        STORE.begin(root, repo)  # brief #1314: unchanged briefs answered from the store (ADR-0555)
        hours = flow_int(root, "claim_hours", CLAIM_HOURS, 1)
        comments = pages(f"repos/{repo}/issues/{number}/comments")
        prs = recent_pulls(repo, max(hours, WINDOW_DAYS * 24))  # answer 1: never every one ever
        if comments is None or prs is None:
            raise CheckError("rule 5: the brief and the pull requests cannot be read")
        if reason := hold_state(root, comments, number)[0]:
            print(f"skip #{number}: {HELD_PREFIX}{reason}")
            return 1
        if why := local_found_bug_refusal(root, repo, number):  # brief #2245 answer 7
            print(f"skip #{number}: {why}")
            return 1
        s = Survey(repo, me, 0, hours, prs, [], {number: comments}, recent=True)
        if any(t[2] != me for t in live_takes(comments, number, prs, hours)):
            stale_view(root, s, number)
        seen: dict = {}

        def reserve() -> list[str]:
            if build is not None:
                return []
            if "survey" in seen:  # the survey of the overlap judgement, read once
                return reservation(root, seen["survey"], seen["brief"])
            return claim_reservation(root, s, number)

        def gate() -> str | None:
            first, why = red_first(root, s, number)  # briefs #1052, #1368: the alarm and its fix
            return why if first else claim_overlap(root, s, number, seen)

        if why := take(s, {"number": number}, reserve, build, gate, root):
            print(f"skip #{number}: {why}")
            return 1
        print(f"claimed #{number}" + (f" build ({build})" if build else ""))
        if (mark := record_mark(root)) is not None:  # a full take may push (brief #2330)
            with contextlib.suppress(OSError):
                mark.unlink(missing_ok=True)
        label = gh(
            f"repos/{repo}/issues/{number}/labels", "-f", f"labels[]={TAKEN_LABEL}", method="POST"
        )
        if label is None:  # ADR-0529 decision 3: a hint only; the take comment decides
            note = f"note: the label {TAKEN_LABEL} could not be added; the take stands"
            print(note, file=sys.stderr)
        return 0
    finally:
        MEMO, CACHE.unchanged = None, None
        spent = {"calls": CALLS - start[0], "cached": CACHED - start[1]}
        spent["writes"] = WRITES - start[2]
        print(reads_line({**spent, "seconds": round(time.monotonic() - began, 1)}), file=sys.stderr)


def conductor_issue(repo: str) -> int:
    found = pages(f"repos/{repo}/issues?state=open&labels={ASSIGN_LABEL}")
    issues = [
        i for i in found or [] if "pull_request" not in i and isinstance(i.get("number"), int)
    ]
    if not issues:
        raise CheckError(f"rule 12: an open issue labelled {ASSIGN_LABEL} is needed")
    return max(i["number"] for i in issues)  # the newest: a roll-over's (brief #1251 answer 3c)


def assign_line(comment: dict, me: str, allowed: set[str]) -> re.Match | None:
    """The `Assign: <me> ...` first line of a comment by a listed author, else None."""
    body = comment.get("body")
    first = body.splitlines()[0].strip() if isinstance(body, str) and body.strip() else ""
    match = ASSIGN.fullmatch(first)
    if match and match.group(1) == me and author_of(comment) in allowed:
        return match
    return None


def spent(repo: str, me: str, line: dict) -> bool | None:
    """Brief #252 answer 2: an early `Assign:` (a brief or `none`) is spent when this session has a
    `taken:` on any brief after it, since a session takes what it was assigned; a stale `none` of
    an earlier session of the same name is then never read as an answer. None when unreadable."""
    since = f"?since={line['created_at']}" if isinstance(line.get("created_at"), str) else ""
    found = pages(f"repos/{repo}/issues/comments{since}")
    if found is None:
        return None
    for comment in found:
        body = str(comment.get("body") or "")
        take_ = TAKE.match(body.splitlines()[0].strip() if body.strip() else "")
        if take_ and take_.group(1) == me and comment.get("id", 0) > line.get("id", 0):
            return True
    return False


def watch_assign(root, me: str, args: dict[str, str]) -> int:
    """`wait_assign`; a slot's run that ends because GitHub cannot be read releases its lease."""
    code = wait_assign(root, me, args)
    if code == EXIT_UNREADABLE and is_slot(root, me) and slot_run(root, me):
        release_slot(root, me)
    return code


def wait_assign(root, me: str, args: dict[str, str]) -> int:
    """End on the first `Assign: <me> ...` by a listed author after this session's `Request:`, or on
    the newest one posted between its previous `Request:` and that one and not yet taken (brief
    #252: the conductor may assign while the session is finishing, and need not post it twice)."""
    repo = repo_name(root)
    issue = conductor_issue(repo)
    path = f"repos/{repo}/issues/{issue}/comments"
    interval = float(args.get("--interval", 60))
    limit = float(args.get("--timeout", flow_int(root, "claim_hours", CLAIM_HOURS, 1) * 3600))
    slotted = is_slot(root, me)  # a slot returns within the bound, so that it renews in time
    if "--until-event" in args:  # the script renews the lease, so the bound is lifted (ADR-0554)
        bound, woken = wake_bound(root, args, limit)
        limit = limit if bound is None else bound
    else:
        limit, woken = (min(limit, WATCH_BOUND - interval) if slotted else limit), False
    held = slotted and bool(slot_run(root, me))
    started = time.monotonic()
    renewed: float | None = None
    renew_reads = Reads(root)  # its own count, as `take_reads` below
    reads = Reads(root)
    thread = Thread(path)  # whole once, then `since` the newest (brief #1251 answer 3b)
    pause = interval
    while (comments := thread.read()) is None:  # an unread baseline would make an old line look new
        if reads.failed(f"the comments of #{issue}"):
            return EXIT_UNREADABLE
        time.sleep(interval)
    reads.good()
    asked = sorted(
        c["id"] for c in comments if str(c.get("body") or "").startswith(f"Request: {me} ")
    )
    seen = max(asked, default=newest(comments) or 0)
    allowed = {a.lstrip("@").lower() for a in counted_authors(verdict_authors(root), None)}
    print(f"waiting on #{issue} since {seen}", flush=True)
    early = None
    if asked:  # the newest Assign between the previous Request (if any) and the current one
        floor = asked[-2] if len(asked) > 1 else 0
        window = [c for c in comments if floor < c.get("id", 0) < seen]
        lines = [(c, m) for c in window if (m := assign_line(c, me, allowed))]
        early = max(lines, key=lambda x: x[0].get("id", 0), default=None)
    found: list | None = comments
    take_reads = Reads(root)  # its own count: a readable conductor issue never resets it
    told: set[int] = set()  # the `Tell:` lines already printed (brief #327 answer 2)
    while True:
        if held and (renewed is None or time.monotonic() - renewed >= RENEW_EVERY):
            try:
                code, said = quietly(slot_lease, root, "--renew", me)
            except CheckError:
                if renew_reads.failed("the slot's lease"):
                    return EXIT_UNREADABLE
            else:
                renew_reads.good()
                if code:
                    print(said, flush=True)
                    return code
                renewed = time.monotonic()
        if found is None:
            if reads.failed(f"the comments of #{issue}"):
                return EXIT_UNREADABLE
        else:
            reads.good()
        for comment in sorted(found or [], key=lambda c: c.get("id", 0)):
            cid = comment.get("id", 0)
            if cid > seen and cid not in told and (line := tell_line(comment, me, allowed)):
                told.add(cid)
                print(line, flush=True)
        for comment in sorted(found or [], key=lambda c: c.get("id", 0)):
            match = assign_line(comment, me, allowed)
            if comment.get("id", 0) > seen and match:
                print(f"assign {match.group(2)}")
                return 0
        if early is not None:
            used = spent(repo, me, early[0])
            if used is None:
                if take_reads.failed("the comments of the briefs"):
                    return EXIT_UNREADABLE
            elif used:
                take_reads.good()
                early = None
            else:
                print(f"assign {early[1].group(2)}")
                return 0
        if time.monotonic() - started >= limit:
            print(RENEW_NO_EVENT if woken else "no event" if slotted else "assign-timeout")
            return 0
        moved = thread.moved(seen, allowed)
        if moved is not None and moved != issue:  # a roll-over (brief #1251 answer 3c)
            issue, thread = moved, Thread(f"repos/{repo}/issues/{moved}/comments")
            found = thread.read()
            continue
        pause = backoff(pause, interval, thread.changed)
        nap = min(pause, max(1.0, limit - (time.monotonic() - started)))  # never past it (#1368)
        if held and renewed is not None and woken:  # awake for the next renewal (ADR-0554)
            nap = max(1.0, min(nap, RENEW_EVERY - (time.monotonic() - renewed)))
        time.sleep(nap)
        found = thread.read()


# --- builder slots: the setting, the lease and the next step (brief #776, ADR-0362) ---------------

BUILDER_STARTS = ("start", "assign")
SLOT_SETTING = "(setting: builder_start in the flow table of agk.toml)"
SLOT_NAME = re.compile(r"s([1-9]\d*)")
REVIEWER_NAME = re.compile(r"r[1-9]\d*")  # a reviewer slot (brief #1013, ADR-0431)
SHADOW_NAME = "s-shadow"  # the shadow slot (brief #1014, ADR-0432)
SHADOW_SAMPLE = 5  # one head in five (brief #1014 answer 1)
SHADOW_ASK = re.compile(r"Shadow: (s-shadow) #([1-9]\d*) ([0-9a-f]{40})")
SHADOW_DONE = re.compile(r"Shadow: #([1-9]\d*) ([0-9a-f]{7,40}) (?:cleared|fix list|rejected)")
SHADOW_LABEL = "agk-shadow"
PUSHED = "stop: reviewer pushed this branch"
SLOT_LINE = re.compile(
    r"Slot: (active|released) (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z) (\S+) (\S+)"
)
POOL_STOP = re.compile(r"Pool: stop(?: .*)?")
SLOT_RAN = re.compile(
    r"last run: (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z) to (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)"
)
SLOT_DECIDED = re.compile(r"decided: (.+)")
SLOT_MINUTES = 10  # ADR-0368: a dead holder is replaced by the next staggered start
WATCH_BOUND = 300  # seconds: a slot's `watch --assign` returns by then with no event (ADR-0368)
RENEW_EVERY = 240  # seconds between renewals during one watch
SLOT_IDLE_MINUTES = 10
SLOT_ENDS = 3  # the exit of a run that must end: no slots, or its slot is another run's


REVIEWER_SETTING = "(setting: reviewer_slots in the flow table of agk.toml)"
REVIEW_WAIT_SETTING = "(setting: review_minutes in the flow table of agk.toml)"


def reviewer_slots(root) -> int:
    """`[flow] reviewer_slots` (brief #1248 answer 1, ADR-0528): a whole number, 0 when unset; 0
    keeps the conductor's verdict as today, 1 or more puts the slots `r1` to `r<count>` at the
    gate."""
    value = flow_value(root, "reviewer_slots", 0, 1)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise CheckError(
            "rule 1: reviewer_slots of the flow table must be a whole number, 0 or more"
        )
    return value


def review_minutes(root) -> int:
    """How long a reviewer slot has a head before the conductor's fallback (ADR-0528 decision 2):
    `[flow] review_minutes`, else `[capacity] review_minutes`, else 15."""
    value = flow_value(root, "review_minutes", None, 1)
    if value is None:
        table = capacity_settings(root)
        return table["review_minutes"] if table else REVIEW_MINUTES
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise CheckError(
            "rule 1: review_minutes of the flow table must be a whole number, 1 or more"
        )
    return value


def builder_start(root) -> str:
    """`builder_start` of the flow table: `start` (the default) or `assign`."""
    value = flow_value(root, "builder_start", "start", 1)
    if value not in BUILDER_STARTS:
        raise CheckError("rule 1: builder_start of the [flow] table must be start or assign")
    return value


def builder_slots(root) -> int:
    """`builder_slots` of the flow table, by default `max_builders`."""
    return flow_int(root, "builder_slots", flow_int(root, "max_builders", MAX_BUILDERS, 1), 1)


def slot_marker(comments: list, name: str, allowed: set[str]) -> tuple[dict, re.Match] | None:
    """The oldest `Slot:` marker of a slot by a listed author: two first takes at once post two
    markers, and the oldest decides."""
    for comment in sorted(comments, key=lambda c: c.get("id", 0)):
        match = SLOT_LINE.fullmatch(first_line(comment))
        if match and match.group(3) == name and author_of(comment) in allowed:
            return comment, match
    return None


def slot_holder(found: tuple[dict, re.Match] | None, now: datetime) -> tuple[str, str] | None:
    """(run, end time) of a valid active marker, else None (none, released or expired)."""
    if found is None or found[1].group(1) != "active":
        return None
    end = moment(found[1].group(2)) + timedelta(minutes=SLOT_MINUTES)
    return (found[1].group(4), end.strftime("%Y-%m-%dT%H:%M:%SZ")) if now < end else None


def slot_log(comment: dict) -> tuple[str, str, str] | None:
    """(start, end, decision) of the last run a slot's marker records (brief #998, ADR-0425): the
    lines after its first, `last run: <start> to <end>` and `decided: <line>`; None without them."""
    lines = [x.strip() for x in str(comment.get("body") or "").splitlines()[1:]]
    ran = next((m for x in lines if (m := SLOT_RAN.fullmatch(x))), None)
    said = next((m for x in lines if (m := SLOT_DECIDED.fullmatch(x))), None)
    return (ran.group(1), ran.group(2), said.group(1) if said else "none") if ran else None


def slot_mark(root, name: str) -> Path:
    """The file in the git directory that holds this checkout's run name for a slot."""
    return inbox_mark(root, name).with_name(f"slot-{name}")


def slot_run(root, name: str) -> str:
    """This checkout's run name for the slot, empty when it has taken none."""
    mark = slot_mark(root, name)
    words = mark.read_text(encoding="utf-8").split() if mark.exists() else []
    return words[0] if words else ""


def slot_start(root, name: str) -> str:
    """The UTC start of this checkout's run of the slot, recorded by its take; empty when none."""
    mark = slot_mark(root, name)
    words = mark.read_text(encoding="utf-8").split() if mark.exists() else []
    return words[1] if len(words) > 1 else ""


def log_lines(found, start: str, stamp: str, decided: str | None, mode: str) -> str:
    """The marker's log lines after its first (ADR-0425): a decision writes the run's start, now
    and the decision; a release closes the run and keeps its decision; otherwise they are kept."""
    old = slot_log(found[0]) if found else None
    if decided is not None:
        return f"\nlast run: {start or stamp} to {stamp}\ndecided: {decided}"
    if mode == "--release" and start:
        kept = old[2] if old and old[0] == start else "none"
        return f"\nlast run: {start} to {stamp}\ndecided: {kept}"
    return f"\nlast run: {old[0]} to {old[1]}\ndecided: {old[2]}" if old else ""


def slot_lease(root, mode: str, name: str, decided: str | None = None) -> int:
    """Take, renew or release a slot's lease: one marker comment per slot on the one open
    `agk-conductor` issue, edited in place, valid 10 minutes; this checkout's run name is kept in
    the git directory. A run that finds the slot another's exits 3 and writes nothing. `--hold`
    checks that this run holds it and writes nothing; `decided` is written with the lease as the
    run's log (brief #998, ADR-0425)."""
    repo = repo_name(root)
    issue = conductor_issue(repo)
    path = f"repos/{repo}/issues/{issue}/comments"
    comments = pages(path)
    if comments is None:
        raise CheckError(f"slot: the comments of #{issue} cannot be read")
    allowed = {a.lstrip("@").lower() for a in counted_authors(verdict_authors(root), None) or []}
    now = datetime.now(UTC)
    found = slot_marker(comments, name, allowed)
    holder = slot_holder(found, now)
    mark = slot_mark(root, name)
    run = slot_run(root, name)
    if holder and holder[0] != run:
        print(f"slot: {name} held by {holder[0]} until {holder[1]} {SLOT_SETTING}")
        return SLOT_ENDS
    state, stamp = "active", now.strftime("%Y-%m-%dT%H:%M:%SZ")
    if mode == "--release":
        state = "released"
        if holder is None:
            mark.unlink(missing_ok=True)
            print(f"slot: {name} free")
            return 0
    elif mode in ("--renew", "--hold") and not (
        run and found and found[1].group(1) == "active" and found[1].group(4) == run
    ):
        print(f"slot: {name} is not held by this run {SLOT_SETTING}")
        return SLOT_ENDS
    if mode == "--hold":
        return 0
    start = stamp if mode == "--take" else slot_start(root, name)
    run = run or secrets.token_hex(4)
    log = log_lines(found, start, stamp, decided, mode)
    text = f"body=Slot: {state} {stamp} {name} {run}{log}"
    done = (
        gh(f"repos/{repo}/issues/comments/{found[0].get('id')}", "-f", text, method="PATCH")
        if found
        else gh(path, "-f", text, method="POST")
    )
    if done is None:
        raise CheckError(f"slot: the marker on #{issue} cannot be written")
    if mode == "--release":
        mark.unlink(missing_ok=True)
        print(f"slot: {name} released")
        return 0
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.write_text(f"{run} {start}\n" if start else f"{run}\n", encoding="utf-8")
    if mode == "--take":
        again = pages(path)  # two runs at the same moment: the marker read back decides
        if again is None:
            raise CheckError(f"slot: the comments of #{issue} cannot be read")
        won = slot_marker(again, name, allowed)
        if won is None or won[1].group(4) != run:
            mark.unlink(missing_ok=True)
            print(f"slot: {name} held by another run {SLOT_SETTING}")
            return SLOT_ENDS
    print(f"slot: {name} {'taken' if mode == '--take' else 'renewed'} by {run}")
    return 0


def owned_pulls(root, repo: str, name: str) -> list:
    """The open builder pull requests whose brief this slot has a live take of (session rule 3)."""
    prs = pages(f"repos/{repo}/pulls?state=all")
    if prs is None:
        raise CheckError("slot: the pull requests cannot be read")
    hours = flow_int(root, "claim_hours", CLAIM_HOURS, 1)
    owned = []
    for pull in sorted(prs, key=lambda p: p.get("number", 0)):
        brief = brief_number(pull)
        if brief is None or pull.get("state") != "open" or PARKED_LABEL in labels_of(pull):
            continue  # a parked pull request holds no slot (brief #1282)
        comments = pages(f"repos/{repo}/issues/{brief}/comments")
        if comments is None:
            raise CheckError(f"slot: the comments of #{brief} cannot be read")
        if any(t[2] == name for t in live_takes(comments, brief, prs, hours)):
            owned.append(pull)
    return owned


def reports_after(repo: str, number: int, floor: int) -> bool:
    """Whether pull request `number` has a `Report:` comment newer than the comment id `floor`."""
    comments = pages(f"repos/{repo}/issues/{number}/comments")
    if comments is None:
        raise CheckError(f"slot: the comments of #{number} cannot be read")
    return any(first_line(c).startswith("Report:") and c.get("id", 0) > floor for c in comments)


QUESTION_ID = re.compile(r"\bQ-\d+-\w+")
ANSWER_LINE = re.compile(r"(?:Answer|Maintainer answer): (Q-\d+-\w+)")


def answer_owed(pull: dict, comments: list, answerers: set[str]) -> bool:
    """Whether a question the pull request's author stopped on has been answered since (brief #961):
    its newest `Report:` says `escalate` or `blocked`, or its newest `Report:` or `Question:` is the
    `Question:`, and a
    later `Answer: Q-…`, `Maintainer answer: Q-…` or `Correction:` by one of `answerers` names one
    of its Q ids; a newer `Report:` by the author spends it."""
    author = author_of(pull)
    mine = sorted(
        (c for c in comments if author and author_of(c) == author), key=lambda c: c.get("id", 0)
    )
    reports = [c for c in mine if first_line(c).startswith("Report:")]
    stops = []
    if reports and re.search(r"\b(escalate|blocked)\b", first_line(reports[-1])):
        stops.append(reports[-1])
    said = [c for c in mine if first_line(c).startswith(("Report:", "Question:"))]
    if said and first_line(said[-1]).startswith("Question:"):  # the answerer may share the login
        stops.append(said[-1])
    for stop in stops:
        asked = set(QUESTION_ID.findall(str(stop.get("body") or "")))
        floor = stop.get("id", 0)
        for c in comments:
            if c.get("id", 0) <= floor or author_of(c) not in answerers:
                continue
            line = first_line(c)
            named = (
                m.group(1) in asked
                if (m := ANSWER_LINE.match(line))
                else (
                    line.startswith("Correction:")
                    and bool(asked & set(QUESTION_ID.findall(str(c.get("body") or ""))))
                )
            )
            if named and not any(r.get("id", 0) > c.get("id", 0) for r in reports):
                return True
    return False


def follow_up_owed(
    repo: str, pull: dict, allowed: set[str], approvers: AbstractSet[str] = frozenset()
) -> str | None:
    """`conflict`, `fix list` (the newest verdict, with no `Report:` after it), `answer` (an
    answered question the builder stopped on, brief #961) or None."""
    number = pull.get("number")
    full = gh(f"repos/{repo}/pulls/{number}")
    if not isinstance(full, dict):
        raise CheckError(f"slot: #{number} cannot be read")
    if full.get("mergeable_state") == "dirty":
        return "conflict"
    comments = pages(f"repos/{repo}/issues/{number}/comments")
    if comments is None:
        raise CheckError(f"slot: the comments of #{number} cannot be read")
    import merge_cleared  # merge_cleared imports this module

    head = str((full.get("head") or {}).get("sha") or "")
    verdicts = [
        (c.get("id", 0), m.group(1), c)
        for c in comments
        if author_of(c) in allowed and (m := VERDICT.match(first_line(c)))
    ]
    newest_verdict = max(verdicts, key=lambda v: v[0]) if verdicts else None
    if (
        newest_verdict
        and newest_verdict[1] == "fix list"
        and merge_cleared.accepted_adrs(newest_verdict[2], head) is None  # brief #1879
    ):
        if not reports_after(repo, int(number or 0), newest_verdict[0]):
            return "fix list"
    return "answer" if answer_owed({**pull, **full}, comments, allowed | approvers) else None


def slot_next(root, name: str) -> int:
    """One pass of a slot's loop: check the lease, decide, then renew it with the decision as the
    run's log in one edit (brief #998, ADR-0425; on `stop` the release carries it) and print the one
    next step as the last line: `stop`, `follow-up pr #n <why>` (`conflict`, `fix list` or
    `answer`), `assign #b [build (x)]`, `wait pr #n`, `take` (`next --take`, after 10 minutes with
    no `Assign:`), `wait`, or `request` (no `Request:` or `Assign:` yet)."""
    if code := slot_lease(root, "--hold", name):
        return code
    if REVIEWER_NAME.fullmatch(name):
        line = review_decide(root, name)
    else:
        line = shadow_decide(root) if name == SHADOW_NAME else slot_decide(root, name)
    if line.startswith("stop"):
        release_slot(root, name, line)  # every exit of a run releases its lease (ADR-0368)
    elif code := slot_lease(root, "--renew", name, line):
        return code
    print(line)
    return 0


def slot_decide(root, name: str) -> str:
    """The next step of a slot that holds its lease, as `slot_next` prints it."""
    repo = repo_name(root)
    issue = conductor_issue(repo)
    comments = pages(f"repos/{repo}/issues/{issue}/comments")
    if comments is None:
        raise CheckError(f"slot: the comments of #{issue} cannot be read")
    allowed = {a.lstrip("@").lower() for a in counted_authors(verdict_authors(root), None) or []}
    approvers = {a.lstrip("@").lower() for a in spec_approvers(root)}
    if any(POOL_STOP.fullmatch(first_line(c)) and author_of(c) in approvers for c in comments):
        return "stop"
    owned = owned_pulls(root, repo, name)
    for pull in owned:
        if why := follow_up_owed(repo, pull, allowed, approvers):
            return f"follow-up pr #{pull.get('number')} {why}"
    lines = [(c, m) for c in comments if (m := assign_line(c, name, allowed))]
    if lines:
        line, match = max(lines, key=lambda x: x[0].get("id", 0))
        if match.group(5):
            if not reports_after(repo, int(match.group(5)), line.get("id", 0)):
                return f"follow-up pr #{match.group(5)} {match.group(6)}"
        elif match.group(2) != "none" and not owned:
            used = spent(repo, name, line)
            if used is None:
                raise CheckError("slot: the comments of the briefs cannot be read")
            if not used:
                return f"assign {match.group(2)}"
    if owned:
        return f"wait pr #{owned[0].get('number')}"
    asked = [c for c in comments if str(c.get("body") or "").startswith(f"Request: {name} ")]
    times = [moment(c["created_at"]) for c in [*asked, *(x[0] for x in lines)]]
    if not times:
        return "request"
    if datetime.now(UTC) - max(times) >= timedelta(minutes=SLOT_IDLE_MINUTES):
        return "take"
    return "wait"


def pushed_by(messages: list[str], names: set[str]) -> bool:
    """Whether a commit message names one of `names` as a whole word (ADR-0431 decision 2)."""
    words = re.compile(
        r"(?<![A-Za-z0-9_-])(?:" + "|".join(map(re.escape, names)) + r")(?![A-Za-z0-9_-])"
    )
    return any(words.search(m) for m in messages)


def review_decide(root, name: str) -> str:
    """A reviewer slot's next step (brief #1013 answer 2): `review pr #n <sha>` for its newest
    `Review:` line by a listed author with no `Verdict:` on that head by a listed author, `wait`
    without one, `stop` on `Pool: stop`, and `stop: reviewer pushed this branch` when a commit of
    that pull request names this slot or this run."""
    repo = repo_name(root)
    issue = conductor_issue(repo)
    comments = pages(f"repos/{repo}/issues/{issue}/comments")
    if comments is None:
        raise CheckError(f"slot: the comments of #{issue} cannot be read")
    allowed = {a.lstrip("@").lower() for a in counted_authors(verdict_authors(root), None) or []}
    approvers = {a.lstrip("@").lower() for a in spec_approvers(root)}
    if any(POOL_STOP.fullmatch(first_line(c)) and author_of(c) in approvers for c in comments):
        return "stop"
    lines = [
        (c.get("id", 0), m)
        for c in comments
        if author_of(c) in allowed and (m := REVIEW.fullmatch(first_line(c))) and m.group(1) == name
    ]
    for _, match in sorted(lines, key=lambda x: x[0], reverse=True):
        number, sha = match.group(2), match.group(3)
        said = pages(f"repos/{repo}/issues/{number}/comments")
        if said is None:
            raise CheckError(f"slot: the comments of #{number} cannot be read")
        if any(
            author_of(c) in allowed
            and (v := VERDICT.fullmatch(first_line(c)))
            and sha.startswith(v.group(2))
            for c in said
        ):
            continue
        commits = pages(f"repos/{repo}/pulls/{number}/commits")
        if commits is None:
            raise CheckError(f"slot: the commits of #{number} cannot be read")
        messages = [
            str((c.get("commit") or {}).get("message") or "")
            for c in commits
            if isinstance(c, dict)
        ]
        if pushed_by(messages, {name, *filter(None, [slot_run(root, name)])}):
            return PUSHED
        return f"review pr #{number} {sha}"
    return "wait"


def shadow_sampled(sha: str) -> bool:
    """Whether the shadow reviews this head (brief #1014 answer 1, ADR-0432): the first 8 hex
    characters of its sha as a number, modulo 5, are 0; a shorter or non-hex sha never is."""
    first = sha[:8]
    if len(first) < 8 or not re.fullmatch(r"[0-9a-f]{8}", first):
        return False
    return int(first, 16) % SHADOW_SAMPLE == 0


def shadow_issue(repo: str) -> int:
    """The one open issue labelled `agk-shadow`, where the shadow posts (SPEC-0035 rule 7)."""
    found = pages(f"repos/{repo}/issues?state=open&labels={SHADOW_LABEL}")
    issues = [
        i
        for i in found or []
        if "pull_request" not in i
        and isinstance(i.get("number"), int)
        and any(
            isinstance(x, dict) and x.get("name") == SHADOW_LABEL for x in i.get("labels") or []
        )
    ]
    if len(issues) != 1:
        raise CheckError(f"slot: exactly one open issue labelled {SHADOW_LABEL} is needed")
    return issues[0]["number"]


def shadow_decide(root) -> str:
    """The shadow slot's next step (brief #1014 answer 1): `shadow pr #n <sha>` for the newest
    `Shadow: s-shadow #n <sha>` line by a listed author whose head is sampled and that no
    `Shadow: #n <sha> ...` comment on the `agk-shadow` issue answers, `wait` without one, and
    `stop` on `Pool: stop`. It reads those two issues only, never a pull request's comments, so
    it never reads a `Verdict:` line (the shadow is blind, SPEC-0035 rule 2)."""
    repo = repo_name(root)
    issue = conductor_issue(repo)
    comments = pages(f"repos/{repo}/issues/{issue}/comments")
    if comments is None:
        raise CheckError(f"slot: the comments of #{issue} cannot be read")
    allowed = {a.lstrip("@").lower() for a in counted_authors(verdict_authors(root), None) or []}
    approvers = {a.lstrip("@").lower() for a in spec_approvers(root)}
    if any(POOL_STOP.fullmatch(first_line(c)) and author_of(c) in approvers for c in comments):
        return "stop"
    asked = sorted(
        (
            (c.get("id", 0), m)
            for c in comments
            if author_of(c) in allowed
            and (m := SHADOW_ASK.fullmatch(first_line(c)))
            and shadow_sampled(m.group(3))
        ),
        key=lambda x: x[0],
        reverse=True,
    )
    if not asked:
        return "wait"
    where = shadow_issue(repo)
    posted = pages(f"repos/{repo}/issues/{where}/comments")
    if posted is None:
        raise CheckError(f"slot: the comments of #{where} cannot be read")
    done = [m for c in posted if (m := SHADOW_DONE.match(first_line(c)))]
    for _, match in asked:
        number, sha = match.group(2), match.group(3)
        if not any(d.group(1) == number and sha.startswith(d.group(2)) for d in done):
            return f"shadow pr #{number} {sha}"
    return "wait"


def quietly(act, *args) -> tuple[int, str]:
    """The exit of a lease action and what it printed, kept off a watch's own output."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = act(*args)
    return code, out.getvalue().strip()


def release_slot(root, name: str, decided: str | None = None) -> None:
    """Release the slot on a run's way out; a release that cannot be written is left to expire."""
    with contextlib.suppress(CheckError):
        quietly(slot_lease, root, "--release", name, *([] if decided is None else [decided]))


def is_slot(root, me: str) -> bool:
    """Whether this session is a slot of the pool (`builder_start = "assign"`, the name `s<n>`)."""
    return bool(SLOT_NAME.fullmatch(me)) and builder_start(root) == "assign"


def slot(root, mode: str, name: str) -> int:
    """`slot --take|--renew|--release|--next <slot>`; with `builder_start = "start"` there are no
    slots: it says so, calls nothing and exits 3, so that a slot run ends at once. A reviewer slot
    within `[flow] reviewer_slots` runs whatever `builder_start` says (ADR-0528 decision 1)."""
    count = reviewer_slots(root) if REVIEWER_NAME.fullmatch(name) else 0
    if count:  # ADR-0528 decision 1: counted reviewer slots need no builder pool
        if int(name[1:]) > count:
            raise CheckError(f"slot: the name is not one of the reviewer slots {REVIEWER_SETTING}")
        return slot_next(root, name) if mode == "--next" else slot_lease(root, mode, name)
    if builder_start(root) != "assign":
        print(f"slot: off {SLOT_SETTING}")
        return SLOT_ENDS
    if REVIEWER_NAME.fullmatch(name) or name == SHADOW_NAME:  # no count (Q-1013-1, ADR-0432)
        return slot_next(root, name) if mode == "--next" else slot_lease(root, mode, name)
    number = SLOT_NAME.fullmatch(name)
    if number is None or int(number.group(1)) > builder_slots(root):
        raise CheckError(
            "slot: the name is not one of the slots (setting: builder_slots in the flow table)"
        )
    return slot_next(root, name) if mode == "--next" else slot_lease(root, mode, name)


# --- messages to a session (brief #327) ----------------------------------------------------------


def tell_problem(text: str) -> str | None:
    """Why a message cannot be sent (brief #327 answer 1), naming the rule and never the text: it
    is one line (no line break that `str.splitlines` knows), and zero-width characters do not hide a
    refused start (the verdict on 0e12557)."""
    if not text.strip() or text.splitlines() != [text] or len(text) > TELL_LIMIT:
        return f"tell: the message is one line of 1 to {TELL_LIMIT} characters"
    if TELL_REFUSED.match(ZERO_WIDTH.sub("", text)):
        return "tell: a message never starts with Approve:, Confirmed: or Verdict:"
    return None


def tell(root, me: str, text: str) -> int:
    """Post one comment `Tell: <session> <message>` on the one open `agk-conductor` issue."""
    if problem := tell_problem(text):
        raise CheckError(problem)
    repo = repo_name(root)
    issue = conductor_issue(repo)
    body = f"body=Tell: {me} {text}"
    if gh(f"repos/{repo}/issues/{issue}/comments", "-f", body, method="POST") is None:
        raise CheckError(f"tell: the comment on #{issue} could not be posted")
    print(f"told {me} on #{issue}")
    return 0


ROLLOVER_AT = 500  # comments on the `agk-conductor` issue before it rolls over (answer 3c)


def rollover(root) -> int:
    """Brief #1251 answer 3c: when the newest open `agk-conductor` issue has more than
    ROLLOVER_AT comments, open a new one with the same title and label, link it from the old one
    with `Continued in #<new>` (which the waits follow) and close the old one. It waits, posting
    nothing, while a `Request:` there has no `Assign:` or a slot's lease there is live, since both
    are read on the newest issue."""
    repo = repo_name(root)
    found = pages(f"repos/{repo}/issues?state=open&labels={ASSIGN_LABEL}")
    issues = [
        i for i in found or [] if "pull_request" not in i and isinstance(i.get("number"), int)
    ]
    if found is None or not issues:
        raise CheckError(f"rule 12: an open issue labelled {ASSIGN_LABEL} is needed")
    old = max(issues, key=lambda i: i["number"])
    count = old.get("comments") if isinstance(old.get("comments"), int) else 0
    if count <= ROLLOVER_AT:
        print(f"rollover: #{old['number']} has {count} comments, at most {ROLLOVER_AT}; no change")
        return 0
    authors = counted_authors(verdict_authors(root), None) or []
    waiting, _ = waiting_requests(repo, authors)
    comments = pages(f"repos/{repo}/issues/{old['number']}/comments")
    if comments is None:
        raise CheckError(f"rollover: the comments of #{old['number']} cannot be read")
    allowed = {a.lstrip("@").lower() for a in authors or []}
    now = datetime.now(UTC)
    leases = [
        m.group(3)
        for c in comments
        if (m := SLOT_LINE.fullmatch(first_line(c)))
        and author_of(c) in allowed
        and slot_holder((c, m), now)
    ]
    if waiting or leases:
        why = "a Request: waits for its Assign:" if waiting else "a slot's lease is live"
        print(f"rollover: not now, {why} on #{old['number']}")
        return 0
    title = str(old.get("title") or "Conductor: assignments")
    made = gh(
        f"repos/{repo}/issues",
        "-f",
        f"title={title}",
        "-f",
        f"labels[]={ASSIGN_LABEL}",
        "-f",
        f"body=Continues #{old['number']}.",
        method="POST",
    )
    new = made.get("number") if isinstance(made, dict) else None
    if not isinstance(new, int):
        raise CheckError(f"rollover: the new issue labelled {ASSIGN_LABEL} could not be opened")
    link = f"body=Continued in #{new}"
    if gh(f"repos/{repo}/issues/{old['number']}/comments", "-f", link, method="POST") is None:
        raise CheckError(f"rollover: the link on #{old['number']} could not be posted")
    if gh(f"repos/{repo}/issues/{old['number']}", "-f", "state=closed", method="PATCH") is None:
        raise CheckError(f"rollover: #{old['number']} could not be closed")
    print(f"rolled over #{old['number']} to #{new}")
    return 0


def tell_line(comment: dict, me: str, allowed: set[str]) -> str | None:
    """The `Tell: <me> <message>` first line of a comment by a listed author, else None."""
    body = comment.get("body")
    text = plain(body) if isinstance(body, str) else ""
    first = text.splitlines()[0].strip() if text.strip() else ""
    match = TELL.fullmatch(first)
    if match and match.group(1) == me and author_of(comment) in allowed:
        return first
    return None


def last_request(comments: list, me: str) -> int:
    """The id of this session's newest `Request:` comment, 0 without one."""
    return max(
        (
            c.get("id", 0)
            for c in comments
            if str(c.get("body") or "").startswith(f"Request: {me} ")
        ),
        default=0,
    )


def inbox_mark(root, me: str) -> Path:
    """The file in the git directory that holds the id of the last message the inbox printed
    (never tracked, never pushed)."""
    found = git(root, "rev-parse", "--git-dir").strip()
    base = Path(found) if Path(found).is_absolute() else Path(root) / found
    return base / "agk" / f"inbox-{me}"


def inbox(root, me: str) -> int:
    """Print the `Tell:` lines for this session posted since its last `Request:` or since the
    inbox last printed one, oldest first, or `no message` (GET only; brief #327 answer 2)."""
    lines = unread(root, me)
    for line in lines:
        print(line)
    if not lines:
        print("no message")
    return 0


def unread(root, me: str) -> list[str]:
    """The unread `Tell:` lines of `inbox`, oldest first; the mark moves past the newest."""
    found = unread_comments(root, me)
    if found:
        move_mark(root, me, found[-1][0].get("id", 0))
    return [line for _, line in found]


def unread_comments(root, me: str) -> list[tuple[dict, str]]:
    """`unread` with each line's comment, moving no mark: the conductor's `sweep` moves it with
    `move_mark` only after it printed them (brief #1970)."""
    repo = repo_name(root)
    issue = conductor_issue(repo)
    comments = pages(f"repos/{repo}/issues/{issue}/comments")
    if comments is None:
        raise CheckError(f"tell: the comments of #{issue} cannot be read")
    mark = inbox_mark(root, me)
    try:
        read = int(mark.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        read = 0
    floor = max(read, last_request(comments, me))
    allowed = {a.lstrip("@").lower() for a in counted_authors(verdict_authors(root), None)}
    return [
        (c, line)
        for c in sorted(comments, key=lambda c: c.get("id", 0))
        if c.get("id", 0) > floor and (line := tell_line(c, me, allowed))
    ]


def move_mark(root, me: str, cid: int) -> None:
    """Write the id of the newest message printed into the inbox mark."""
    mark = inbox_mark(root, me)
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.write_text(f"{cid}\n", encoding="utf-8")


INVALID_LABEL = "agk-brief-invalid"  # the issue workflow's label of a brief that fails its check


def invalid_brief(item: object) -> bool:
    """Brief #2245 answer 4 (ADR-0927): a brief the issue workflow labelled `agk-brief-invalid`
    (a promoted found-bug issue edited after its promotion) is never offered."""
    return isinstance(item, dict) and has_label(item, INVALID_LABEL)


def is_red(item: dict) -> bool:
    """The brief the router writes while the default branch is red (SPEC-0032 rule 7): the title,
    the `Priority: 0` line and the router's token as the author, so that nobody can stop all other
    work by writing an issue of the same shape by hand."""
    lines = (x.rstrip() for x in str(item.get("body") or "").splitlines())
    author = (item.get("user") or {}).get("login")
    return (
        "pull_request" not in item
        and item.get("title") == RED_TITLE
        and author == ROUTER_LOGIN
        and ROUTER_PAIR[1] in lines
    )


def next_brief(root, me: str, taking: bool = False) -> int:
    """The work `next` would hand this session, with the same choice and reasons either way.
    Without `taking` it only shows it and posts nothing, with the command that takes it; with
    `taking` (`next --take`, and `after`) it takes it as before (brief #440, ADR-0236); taking is
    refused from the shared main folder (brief #1301)."""
    if taking and not main_folder_guard(root):
        return 1
    repo = repo_name(root)
    issues = pages(f"repos/{repo}/issues?state=open&labels={LABEL}")
    for bad in [i for i in issues or [] if invalid_brief(i)]:  # brief #2245 answer 4
        print(f"skip #{bad['number']}: {INVALID_LABEL}")
    issues = None if issues is None else [i for i in issues if not invalid_brief(i)]
    red = [i for i in issues or [] if is_red(i)]
    if not red and (found := offer_stalled(root, repo, me, taking)) is not None:
        return found
    if issues is None:
        raise CheckError("rule 3: the open briefs cannot be read")
    s = survey(root, repo, me, issues)
    running = running_builders(s.builders)  # a parked pull request holds no slot (brief #1282)
    if len(running) >= s.max_builders:
        print(f"full {len(running)}/{s.max_builders}")
        return 1
    # The plan's rules decide (brief #345, ADR-0195): a stale claim holds nothing, overlap is
    # judged by files, and a skip names the plan's reason.
    from session_plan import (
        ahead_lines,
        exempt,
        read_gone,
        running_conflict,
        settle_takes,
        wait_text,
    )

    shared = exempt(root)  # SPEC-0050 rules 2 and 3: the one list `plan` and `claim` judge with
    read_gone(root, s)
    freed, s.skipped = settle_takes(s)
    s.held = [h for h in s.held if h[0] not in freed]
    for number, reason in s.skipped:
        print(f"skip #{number}: {reason}")
    ready = [*s.free, *(s.briefs[n] for n in sorted(freed))]
    fixed = {alarm: fix for fix, alarm in sorted(s.fixes.items(), reverse=True)}
    for brief in sorted(ready, key=lambda b: (priority_of(b["body"]), b["number"])):
        if brief["number"] in fixed:  # brief #2245 answer 4: a builder takes only the fix
            print(f"skip #{brief['number']}: is fixed by #{fixed[brief['number']]}")
            continue
        waits = None if brief["number"] in s.fixes else running_conflict(root, s, brief, shared)
        why = wait_text(waits) if waits else None  # a red branch's fix: before the overlap (#1052)
        if taking:
            why = why or take(s, brief, lambda b=brief: reservation(root, s, b), root=root)
        if why:
            print(f"skip #{brief['number']}: {why}")
            continue
        for line in [] if waits else ahead_lines(s, brief["number"]):  # brief #1432
            print(line)
        print(f"brief #{brief['number']}\ntitle: {brief.get('title')}")
        print(f"address: {brief.get('html_url')}\n")
        print(brief["body"])
        if not taking:
            print(f"\ntake it with: session.py claim --session {me} --brief {brief['number']}")
        return 0
    print("default branch red" if red else "no brief")
    return 1


def after(root, me: str) -> int:
    """Where a builder goes when its work is done, by `[flow] assign` (rule 12), after the unread
    `Tell:` lines of the inbox, with its mark (brief #368 answer 2). An inbox that cannot be read
    is said in one line and never shown as an empty one; `after` then goes on."""
    mode = assign_mode(root)
    try:
        for line in unread(root, me):
            print(line)
    except CheckError as exc:
        print(exc)
    if mode == "next":
        return next_brief(root, me, True)  # a finished builder starts its next brief (answer 3)
    print(f"ask the conductor on #{conductor_issue(repo_name(root))}")
    return 0


def demand(root) -> int:
    """How many sessions a launcher may start (rule 6): min(ready, max - open), 0 when negative."""
    s = survey(root, repo_name(root), "")
    ready = sum(1 for brief in s.free if overlap(root, s, brief) is None)
    running = len(running_builders(s.builders))  # a parked pull request holds no slot (#1282)
    start = max(0, min(ready, s.max_builders - running))
    figures = {"ready": ready, "open": running, "max": s.max_builders, "start": start}
    print(json.dumps(figures))
    return 0


def ids(root, exclude: int | None = None) -> int:
    """The next free requirement, spec, ADR and session-rule numbers as one JSON line."""
    top = numbers_in_use(root, survey(root, repo_name(root), ""), exclude)
    print(
        json.dumps(
            {
                "req": f"REQ-{top['req'] + 1:03d}",
                "spec": f"{top['spec'] + 1:04d}",
                "adr": f"{top['adr'] + 1:04d}",
                "rule": top["rule"] + 1,
            }
        )
    )
    return 0


def push_check(root) -> int:
    """Try the merge of the head with the default branch (rule 7b); exit 1 naming the files."""
    mark = record_mark(root)
    with contextlib.suppress(OSError, UnicodeDecodeError):
        held = mark.read_text(encoding="utf-8").split() if mark else []
        if len(held) == 2 and not git(root, "rev-parse", "HEAD", check=False).startswith(held[1]):
            print(RECORD_PUSH)  # brief #2330 answer 2: a record-only take changes no file
            return 1
    ref = f"origin/{load_config(root)['default_branch']}"
    fetched = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "fetch", "-q", "origin", ref.split("/", 1)[1]], cwd=root, capture_output=True
    )
    tried = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "merge-tree", "--write-tree", "--name-only", "HEAD", ref],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if fetched.returncode != 0 or tried.returncode not in (0, 1):
        raise CheckError("rule 7: the merge with the default branch cannot be tried")
    if tried.returncode == 0:
        return 0
    names = (tried.stdout.split("\n\n")[0].splitlines())[1:]
    print("conflict: " + ", ".join(names))
    return 1


# --- tidy (brief #548, ADR-0272) -------------------------------------------------------------


@dataclass
class TidyItem:
    """A linked worktree with its branch, or a local branch alone (`path` None); `kept` is the
    reason it stays, None for a candidate."""

    path: str | None
    branch: str
    pr: int | None = None
    state: str = ""
    head: str = ""
    kept: str | None = None
    main: bool = False
    locked: bool = False


def run_git(cwd, *args: str) -> tuple[int, str]:
    proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8"
    )
    return proc.returncode, proc.stdout


def same_place(a: str | Path, b: str | Path) -> bool:
    """Long and 8.3 Windows forms of one folder are the same place (#508)."""
    try:
        return os.path.samefile(a, b)
    except OSError:
        return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def worktrees_of(root) -> list[TidyItem]:
    """`git worktree list --porcelain`: the first entry is the main clone."""
    code, out = run_git(root, "worktree", "list", "--porcelain")
    if code != 0:
        raise CheckError("answer 1: the worktrees cannot be read (path class: git worktree list)")
    found: list[TidyItem] = []
    for block in out.strip().split("\n\n"):
        fields = dict((line + " ").split(" ", 1) for line in block.splitlines())
        if "worktree" not in fields:
            continue
        branch = fields.get("branch", "").strip().removeprefix("refs/heads/")
        found.append(TidyItem(fields["worktree"].strip(), branch, locked="locked" in fields))
    if found:
        found[0].main = True
    return found


def running_records(base: Path, limit: int) -> list[dict]:
    """Live lock owner records (`lock.py`) and queue jobs (`heavy_queue.py`) beside the heavy
    lock; an owner file that cannot be read counts as a live record of an unknown session."""
    import heavy_queue
    import lock

    found: list[dict] = []
    for held in sorted(base.glob("agk-lock-*")):
        owner = lock.read_owner(held)
        if lock.stale_reason(owner, held, limit) is None:
            found.append(owner or {"session": ""})
    for folder in sorted(base.glob(".agk-lock-*.queue")):
        found += heavy_queue.jobs(folder)
    return found


def names_item(record: dict, item: TidyItem) -> bool:
    """A record names an item by its session (ADR-0272 decision 3, Q-548-1), a job also by its
    branch or folder; a record with no session names every item."""
    session = str(record.get("session") or "")
    if not session or record.get("branch") == item.branch:
        return True
    folder = record.get("folder")
    if folder and item.path and (same_place(folder, item.path) or item.path in str(folder)):
        return True
    names = {item.branch, item.branch.rsplit("/", 1)[-1]}
    if item.path:
        names.add(Path(item.path).name)
    digits = set(re.findall(r"\d+", session)) & set(re.findall(r"\d+", item.branch))
    return session in names or bool(item.path and session in item.path) or bool(digits)


def pull_verdict(item: TidyItem, pulls: Any, tip: str | None) -> str | None:
    """Answer 2 against the branch's pull requests; the reason kept, or None for a candidate."""
    if not isinstance(pulls, list) or not all(isinstance(p, dict) for p in pulls):
        return "could not read GitHub"
    mine = [p for p in pulls if (p.get("head") or {}).get("ref") == item.branch]
    if any(p.get("state") != "closed" for p in mine):
        return "open pull request"
    if not mine:
        return "no pull request"
    last = max(mine, key=lambda p: p.get("number") or 0)
    item.pr, item.head = last.get("number"), str((last.get("head") or {}).get("sha") or "")
    item.state = "merged" if last.get("merged_at") else "closed"
    if tip is None:
        return "could not read the branch"
    return None if tip == item.head and len(tip) == 40 else "commits after the pull request's head"


def branch_tip(root, branch: str) -> str | None:
    code, out = run_git(root, "rev-parse", "--verify", "-q", f"refs/heads/{branch}^{{commit}}")
    return out.strip() if code == 0 else None


TIDY_DEFAULTS: dict[str, Any] = {
    "branch_prefix": "claude/brief-",
    "min_idle_minutes": 60,
    "caches": ["__pycache__/", ".pytest_cache/", ".ruff_cache/", ".mypy_cache/", ".venv/",
               "node_modules/"],
}  # fmt: skip


def tidy_settings(root) -> dict:
    """The `[tidy]` table of agk.toml (the fix list of 0085062): the builders' branch prefix
    (a branch is a builder's when the prefix is followed by a number), the idle minutes, and the
    ignored folders that are caches (the list replaces the default one). A wrong value or key is
    a refusal naming the setting."""
    table = config_source(root).get("tidy")
    found = {k: list(v) if isinstance(v, list) else v for k, v in TIDY_DEFAULTS.items()}
    if table is None:
        return found
    if not isinstance(table, dict):
        raise CheckError("tidy must be a table of tidy's settings (setting: [tidy])")
    for key, value in table.items():
        if "branch_prefix" == key:
            ok = isinstance(value, str) and bool(value.strip())
        elif key == "min_idle_minutes":
            ok = isinstance(value, int) and not isinstance(value, bool) and value >= 1
        elif key == "caches":
            ok = isinstance(value, list) and all(isinstance(v, str) and v.strip() for v in value)
        else:
            raise CheckError(f"[tidy] holds only tidy's settings (setting: [tidy] {key})")
        if not ok:
            raise CheckError(f"{key} has the wrong kind of value (setting: [tidy] {key})")
        found[key] = value
    return found


def is_builder(branch: str, prefix: str) -> bool:
    return branch.startswith(prefix) and branch[len(prefix) :].isdigit()


def worktree_state(path: str, caches: list[str]) -> str | None:
    """`git status --porcelain --ignored`: anything not ignored is unsaved work, and an ignored path
    with no cache folder in it would be lost by `git worktree remove` (fix list item 1)."""
    args = ("status", "--porcelain", "-z", "--ignored=matching", "--untracked-files=all")
    code, out = run_git(path, *args)
    if code != 0:
        return "could not read the worktree"
    entries = [e for e in out.split("\0") if e]
    if any(not e.startswith("!! ") for e in entries):
        return "uncommitted files"
    names = {c.strip().strip("/") for c in caches}
    if any(not names & set(e[3:].rstrip("/").split("/")) for e in entries):
        return "ignored files"
    return None


def newest_change(path: str) -> float | None:
    """The newest of the worktree's last commit time and the change time of every file and folder
    in it (`.git` aside); None when any of it cannot be read (fix list item 3)."""
    code, out = run_git(path, "log", "-1", "--format=%ct", "HEAD")
    if code != 0 or not out.strip().isdigit():
        return None
    newest = float(out.strip())
    try:
        newest = max(newest, os.lstat(path).st_mtime)
        for folder, dirs, names in os.walk(path, onerror=raise_error):
            if Path(folder) == Path(path) and ".git" in dirs + names:
                dirs[:] = [d for d in dirs if d != ".git"]
                names = [n for n in names if n != ".git"]
            for entry in dirs + names:
                newest = max(newest, os.lstat(Path(folder) / entry).st_mtime)
    except OSError:
        return None
    return newest


def raise_error(error: OSError) -> None:
    raise error


STEWARD_HELPERS = ("agk-setup-settings", "agk-vision", "agk-design", "agk-proto")  # brief #2297


def tidy_items(
    root, read_pulls, records: list[dict], here, now=None, helpers=None
) -> list[TidyItem]:
    """Every linked worktree and local branch with its reason kept (answer 3) or none. With
    HELPERS (folder names; brief #2297 answer 5, ADR-0952) only those worktrees are candidates,
    on any branch, and only once merged; the idle wait is the builders' and does not apply."""
    settings = tidy_settings(root)
    now = time.time() if now is None else now
    items = worktrees_of(root)
    code, out = run_git(root, "for-each-ref", "--format=%(refname:short)", "refs/heads/")
    if code != 0:
        raise CheckError("answer 1: the branches cannot be read (path class: git for-each-ref)")
    held = {i.branch for i in items}
    default = load_config(root)["default_branch"]
    items += [TidyItem(None, b) for b in out.split() if b not in held]
    for item in items:
        if item.main:
            item.kept = "main clone"
        elif item.path and same_place(item.path, here):
            item.kept = "current worktree"
        elif item.locked:
            item.kept = "locked"
        elif not item.branch:
            item.kept = "no branch"
        elif item.branch == default:
            item.kept = "default branch"
        elif helpers is not None and not (item.path and Path(item.path).name in helpers):
            item.kept = "not a helper folder"
        elif helpers is None and not is_builder(item.branch, settings["branch_prefix"]):
            item.kept = "not a builder branch"
        elif item.path and (state := worktree_state(item.path, settings["caches"])):
            item.kept = state
        elif item.path and (changed := newest_change(item.path)) is None:
            item.kept = "could not read the worktree"
        elif helpers is None and item.path and now - changed < settings["min_idle_minutes"] * 60:
            item.kept = "recently active"
        elif any(names_item(r, item) for r in records):
            item.kept = "running"
        else:
            item.kept = pull_verdict(item, read_pulls(item.branch), branch_tip(root, item.branch))
            if helpers is not None and item.kept is None and item.state != "merged":
                item.kept = "closed without merging"
    return items


def removal_commands(root: str, item: TidyItem) -> list[list[str]]:
    """Answer 4: argument lists, never a shell string, the path as git listed it; never --force."""
    base = ["git", "-C", root]
    worktree = [[*base, "worktree", "remove", item.path], [*base, "worktree", "prune"]]
    return (worktree if item.path else []) + [[*base, "branch", "-D", item.branch]]


def tidy_apply(root, items: list[TidyItem]) -> list[str]:
    """Remove the candidates; a failed step keeps the item, and the tip is read again before -D."""
    lines = []
    for item in (i for i in items if i.kept is None):
        where = f"{item.path or '-'} {item.branch}"
        *trees, drop = removal_commands(str(root), item)
        if branch_tip(root, item.branch) != item.head:
            lines.append(f"kept: commits after the pull request's head ({where})")
            continue
        failed = any(run_git(None, *c[1:])[0] != 0 for c in trees)  # stops at the first failure
        if failed or branch_tip(root, item.branch) != item.head or run_git(None, *drop[1:])[0]:
            lines.append(f"kept: removal failed ({where})")
            continue
        lines.append(f"removed {where} #{item.pr} {item.state}")
    return lines


def github_pulls(repo: str):
    owner = repo.split("/", 1)[0]
    return lambda branch: gh(f"repos/{repo}/pulls?head={owner}:{quote(branch)}&state=all")


def live_records(root) -> list[dict]:
    """The records beside the heavy lock; when they cannot be read every item counts as running."""
    import lock

    try:
        return running_records(lock.lock_folder(root, "heavy").parent, lock.stale_minutes(root))
    except (lock.Usage, OSError, ValueError):
        return [{"session": ""}]


def tidy(root, apply: bool, as_json: bool, helpers: bool = False) -> int:
    items = tidy_items(
        root, github_pulls(repo_name(root)), live_records(root), repo_root(),
        helpers=STEWARD_HELPERS if helpers else None,
    )  # fmt: skip
    done = tidy_apply(root, items) if apply else []
    planned = [
        f"remove {i.path or '-'} {i.branch} #{i.pr} {i.state}" for i in items if i.kept is None
    ]
    kept = [f"kept: {i.kept} ({i.path or '-'} {i.branch})" for i in items if i.kept]
    if as_json:
        keys = ("path", "branch", "pr", "state", "kept")
        rows = [{**{k: getattr(i, k) for k in keys}, "action": "kept" if i.kept else "remove"}
                for i in items]  # fmt: skip
        print(json.dumps({"apply": apply, "items": rows, "done": done}, indent=2))
        return 0
    print(
        "\n".join((done or planned) + kept + [f"tidy: {len(planned)} finished, {len(kept)} kept"])
    )
    return 0


# --- paused (brief #348 build (c), ADR-0218) -------------------------------------------------


def paused_default(root) -> bool:
    """True when agk.toml of the default branch sets `paused = true` (Q-348-2): read at
    `origin/<default_branch>` (rule 33 fetches it), or in the checkout when that ref is absent."""
    ref = f"origin/{load_config(root)['default_branch']}"
    return paused(root, ref) if _verify(root, ref) is not None else paused(root)


# --- queue (SPEC-0032 rule 3) -----------------------------------------------------------------


def queue(root, role: str, author: str | None) -> int:
    repo = repo_name(root)
    found = pages(f"repos/{repo}/pulls?state=open")
    if found is None:
        raise CheckError("rule 3: the open pull requests cannot be read")
    me = (author or "").lstrip("@").lower()
    lines = []
    for pr in sorted(  # amendment 162 item 4: a hand-over first, for the launcher
        (p for p in found if isinstance(p.get("number"), int)),
        key=lambda p: (label_of(p) != "agk:handover", p["number"]),
    ):
        label = label_of(pr)
        if label not in ROLES[role] or (role == "conductor" and pr.get("draft")):
            continue
        if me and author_of(pr) != me:
            continue
        lines.append(f"#{pr['number']} {label}")
    print("\n".join(lines) if lines else "empty")
    return 0


# --- review-queue (brief 306) -----------------------------------------------------------------

TRIGGERS = ("Question:", "Report:", "Correction:", "Maintainer answer:")
# brief #1568 (ADR-0658): the one list of the forms of a builder's `Report: <head> <form>` that put
# a head in review; route.py (`BUILT`), session_plan.py (`WAITING_REPORT`, the conductor's review
# queue and the capacity count) and the builder prompt read it. Here, not in route.py: route.py and
# session_plan.py both import this module, and session_plan.py cannot import route.py (route.py
# imports merge_cleared.py, which imports session_plan.py).
READY_REPORTS = ("ready for review", "fix list applied", "merge of main", "CI fix")
READY_REPORT = re.compile(
    r"Report: ([0-9a-f]{7,40}) (?:" + "|".join(map(re.escape, READY_REPORTS)) + r")\b"
)
RUNNING_LABEL = "agk:ci-running"


def stamp(comment: dict) -> str:
    """When a comment last changed: its edit time, else its creation time (ISO, sortable)."""
    return str(comment.get("updated_at") or comment.get("created_at") or "")


def last_verdict(comments: list, authors: list[str] | None) -> dict | None:
    """The latest verdict comment by a counted author, by creation time then id."""
    allowed = {a.lstrip("@").lower() for a in authors or []}
    found = [
        c
        for c in comments
        if author_of(c) in allowed
        and isinstance(c.get("body"), str)
        and c["body"].strip()
        and HEAD_VERDICT.fullmatch(c["body"].splitlines()[0].strip())
    ]
    found.sort(key=lambda c: (str(c.get("created_at") or ""), c.get("id") or 0))
    return found[-1] if found else None


def since_verdict(comments: list, mark: dict) -> list[str]:
    """`<Kind>: comment <id> since the last verdict` for each trigger comment created or edited
    after the verdict `mark`."""
    floor = (str(mark.get("created_at") or ""), mark.get("id") or 0)
    out = []
    for c in sorted(comments, key=lambda c: c.get("id") or 0):
        body = c.get("body")
        if not isinstance(body, str) or not body.strip() or c is mark:
            continue
        first = body.splitlines()[0].strip()
        kind = next((t for t in TRIGGERS if first.startswith(t)), None)
        if kind and (stamp(c), c.get("id") or 0) > floor:
            out.append(f"{kind} comment {c.get('id')} since the last verdict")
    return out


def draft_question(comments: list, mark: dict | None) -> bool:
    """A `Question:` comment created or edited after the verdict `mark`, or any one when there is
    no verdict (brief 350)."""
    floor = (str(mark.get("created_at") or ""), mark.get("id") or 0) if mark else ("", 0)
    for c in comments:
        body = c.get("body")
        if c is mark or not isinstance(body, str) or not body.strip():
            continue
        if body.splitlines()[0].strip().startswith("Question:"):
            if not mark or (stamp(c), c.get("id") or 0) > floor:
                return True
    return False


def check_state(repo: str, root, head: str) -> tuple[str, list]:
    """(`green`, `red`, `running` or `missing`, the facts of the checks) of a head, as the router
    judges it: the latest run of each check and status of each context named in `required_checks`.
    `running` is a required run queued or in progress or a required status pending; `missing` is a
    required check that has not reported at all (a project whose workflows are off)."""
    from route import FAILED_RUN, FAILED_STATUS, judged, listing  # route imports this module

    checks = listing(f"repos/{repo}/commits/{head}/check-runs", "check_runs")
    status = gh(f"repos/{repo}/commits/{head}/status")
    if checks is None or not isinstance(status, dict):
        raise CheckError("rule 3: the checks of an open pull request cannot be read")
    runs, statuses, missing = judged(checks, status.get("statuses") or [], required_checks(root))
    seen = sorted(
        [[str(r.get("name")), str(r.get("status")), str(r.get("conclusion"))] for r in runs]
        + [[str(s.get("context")), str(s.get("state")), ""] for s in statuses]
    )
    if any(r.get("conclusion") in FAILED_RUN for r in runs) or any(
        s.get("state") in FAILED_STATUS for s in statuses
    ):
        return "red", seen
    done = all(r.get("status") == "completed" for r in runs) and all(
        s.get("state") != "pending" for s in statuses
    )
    if not done:
        return "running", seen
    return ("missing" if missing or not (runs or statuses) else "green"), seen


def auto_merge_on(root) -> bool:
    """`[flow] auto_merge` is on at the default branch of the remote as last fetched, read as
    `merge_cleared.py` reads it (SPEC-0039 rule 9); a setting that cannot be read is off."""
    import merge_cleared  # the one reading of the setting (brief #531)

    try:
        _, data = merge_cleared.default_ref(Path(root))
        return merge_cleared.auto_merge_setting(data) == "on"
    except CheckError:
        return False


def cleared_unmerged(comments: list, head: str) -> bool:
    """The latest `Verdict:` comment clears exactly this head, as `merge_cleared.py` reads it:
    `Verdict: cleared <head>` or a rule 3a fix list on it (brief #1879, amendment 225)."""
    import merge_cleared

    latest = merge_cleared.latest_verdict(comments)
    return latest is not None and merge_cleared.clears_head(latest, head)


def review_line(
    repo: str, root, pr: dict, authors: list[str], auto: bool = False
) -> tuple[str, list, list]:
    """(`review`, `skip` or, with AUTO (`auto_merge` on, brief #531), `cleared`, the reasons, the
    facts for the fingerprint) of one open pull request."""
    number, head = pr["number"], str((pr.get("head") or {}).get("sha") or "")
    label = label_of(pr)
    comments = pages(f"repos/{repo}/issues/{number}/comments")
    if comments is None:
        if not pr.get("draft") and local_queue(repo, root):  # brief #2456 edge: never a silent skip
            return "review", ["comments unreadable"], []
        raise CheckError("rule 3: the comments of an open pull request cannot be read")
    times = [[c.get("id"), stamp(c)] for c in sorted(comments, key=lambda c: c.get("id") or 0)]
    if pr.get("draft"):  # brief 350: only a new question lists a draft; its checks are not read
        counted = counted_authors(authors, (pr.get("user") or {}).get("login"))
        if draft_question(comments, last_verdict(comments, counted)):
            return "review", ["question on a draft"], [times]
        return "skip", ["draft"], [times]
    state, seen = check_state(repo, root, head)
    facts = [times, seen]
    if state == "running" or (label == RUNNING_LABEL and state == "missing"):
        return "skip", ["checks running"], facts
    mark = last_verdict(comments, counted_authors(authors, (pr.get("user") or {}).get("login")))
    match = HEAD_VERDICT.fullmatch(mark["body"].splitlines()[0].strip()) if mark else None
    sha = (match.group(2) or "") if match else ""
    asked = since_verdict(comments, mark) if mark else []
    if sha and head.startswith(sha) and not asked:
        if auto and cleared_unmerged(comments, head):
            return "cleared", ["not merged"], facts
        return "skip", [f"verdict on this head (comment {mark['id']})"], facts
    if not (sha and head.startswith(sha)) and local_queue(repo, root):
        held = record_hold(root, pr, comments, authors)
        if held is not None:
            return held[0], [held[1]], facts
    reasons = ["labelled agk:review"] if label == "agk:review" else []
    reasons += asked
    if not mark:
        reasons.append("no verdict yet")
    elif not (sha and head.startswith(sha)):
        reasons.append(f"head differs from the last verdict ({sha[:7] or 'no sha'})")
    if label == RUNNING_LABEL and state == "green":
        reasons.append("checks green under a stale agk:ci-running")
    if state == "missing":
        reasons.append("checks not reported")
    return "review", reasons, facts


NO_RECORD = "no evidence record for this head (the builder posts it)"
QUESTION_ONLY = "question only; no evidence record for this head"


def local_queue(repo: str, root) -> bool:
    """Local mode as the router reads it (`route.record_open`, brief #2456 answer 3)."""
    from route import record_open  # route imports this module

    return record_open(repo, Path(root))


def record_hold(root, pr: dict, comments: list, authors: list[str]) -> tuple[str, str] | None:
    """Brief #2456 answer 3 (ADR-1013): in local mode, a head that a ready `Report:` of its author
    names but whose record `route.ready_record` does not find is skipped; a builder `Question:`
    after that report keeps it listed, to be answered and not reviewed. None: judged as before."""
    from route import ready_record, reported  # route imports this module

    head = str((pr.get("head") or {}).get("sha") or "")
    me = str((pr.get("user") or {}).get("login") or "").lower()
    f = {"head": head, "comments": comments, "author": me, "authors": authors}
    f["agent_apps"] = agent_apps(root)
    if not reported(f, head) or ready_record(f, head) == "ok":
        return None
    ready = [
        c
        for c in comments
        if (m := READY_REPORT.match(first_line(c)))
        and author_of(c) == me
        and head.startswith(m.group(1))
    ]
    floor = max((c.get("id") or 0 for c in ready), default=0)
    if any(
        author_of(c) == me and first_line(c).startswith("Question:") and (c.get("id") or 0) > floor
        for c in comments
    ):
        return "review", QUESTION_ONLY
    return "skip", NO_RECORD


REQUEST = re.compile(r"Request: (\S+) \S.*")
NOT_ANSWERS = ("Question:", "taken:", "released:", "taken over:")  # a session's own lines


def first_line(comment: dict) -> str:
    body = comment.get("body")
    return body.splitlines()[0].strip() if isinstance(body, str) and body.strip() else ""


def labelled(issues: list, label: str) -> list:
    """The issues (not pull requests) of a list that carry the label."""
    return [
        i
        for i in issues
        if isinstance(i.get("number"), int)
        and "pull_request" not in i
        and label in {str(x.get("name")) for x in i.get("labels") or [] if isinstance(x, dict)}
    ]


def waiting_requests(repo: str, authors: list[str]) -> tuple[list[str], list]:
    """Brief 408 answer 1: each `Request: <session> ...` on the one open `agk-conductor` issue with
    no `Assign: <session> ...` by a listed author after it, as a line and as a fact. No such
    issue means no request (a project with `assign = "next"`); two or more fail, as
    `watch --assign` does (Q-408-2)."""
    found = pages(f"repos/{repo}/issues?state=open&labels={ASSIGN_LABEL}")
    if found is None:
        raise CheckError(f"rule 3: the open issues labelled {ASSIGN_LABEL} cannot be read")
    open_ = labelled(found, ASSIGN_LABEL)
    if not open_:
        return [], []
    chosen = max(i["number"] for i in open_)  # the newest: a roll-over's (brief #1251 answer 3c)
    comments = pages(f"repos/{repo}/issues/{chosen}/comments")
    if comments is None:
        raise CheckError(
            f"rule 3: the comments of the issue labelled {ASSIGN_LABEL} cannot be read"
        )
    allowed = {a.lstrip("@").lower() for a in authors}
    ordered = sorted((c for c in comments if isinstance(c.get("id"), int)), key=lambda c: c["id"])
    lines, facts = [], []
    now = datetime.now(UTC)
    for c in ordered:
        if not (match := REQUEST.fullmatch(first_line(c))):
            continue
        me = match.group(1)
        if any(o["id"] > c["id"] and assign_line(o, me, allowed) for o in ordered):
            continue
        minutes = max(0, int((now - moment(c.get("created_at"))).total_seconds() // 60))
        lines.append(f"request {me} (comment {c['id']}) waiting {minutes}m")
        facts.append(["request", me, c["id"], stamp(c)])  # never the minutes: they change alone
    return lines, facts


def brief_question(comments: list, allowed: set[str]) -> dict | None:
    """The newest `Question:` comment created or edited after the brief's last comment by a listed
    author, else None. A session's own lines (`Question:`, `taken:`, `released:`, `taken over:`)
    are never an answer, since a session may post as a listed author (Q-408-1)."""
    marks = [
        (str(c.get("created_at") or ""), c.get("id") or 0)
        for c in comments
        if author_of(c) in allowed and not first_line(c).startswith(NOT_ANSWERS)
    ]
    floor = max(marks, default=("", 0))
    asked = [
        c
        for c in comments
        if first_line(c).startswith("Question:") and (stamp(c), c.get("id") or 0) > floor
    ]
    return max(asked, key=lambda c: (stamp(c), c.get("id") or 0), default=None)


QUIET_NOTE = "quiet_briefs"  # the read cache's note of briefs read with no question (ADR-0553)


def quiet_briefs(repo: str, allowed: set[str]) -> dict:
    """Brief #1309 answer 1: the `updated_at` of each open brief that the last pass read and found
    with no unanswered question, kept beside the read cache; empty when the cache is off, holds
    none, or was kept for other verdict authors (what counts as an answer changed)."""
    note = CACHE.meta(f"repos/{repo}/", QUIET_NOTE)
    if not isinstance(note, dict) or note.get("authors") != sorted(allowed):
        return {}
    briefs = note.get("briefs")
    return briefs if isinstance(briefs, dict) else {}


def keep_quiet(repo: str, allowed: set[str], quiet: dict[str, str]) -> None:
    CACHE.set_meta(f"repos/{repo}/", QUIET_NOTE, {"authors": sorted(allowed), "briefs": quiet})


def in_play(issue: dict, kept: dict) -> bool | None:
    """Brief #1309 answer 1, ADR-0553: whether a brief's comments must be read to find a live take
    with an unanswered question. None: its listing shows no comment, so it holds neither. True:
    it carries the take label, or its listing does not show the count or a time, or its time is
    not the one kept from a read that found no question. False: unchanged since that read."""
    count = issue.get("comments")
    if isinstance(count, int) and not isinstance(count, bool) and count == 0:
        return None
    if has_label(issue, TAKEN_LABEL) or not isinstance(count, int):
        return True
    seen = issue.get("updated_at")
    return not (isinstance(seen, str) and kept.get(str(issue["number"])) == seen)


def brief_questions(root, repo: str, authors: list[str], prs: list) -> tuple[list[str], list]:
    """Brief 408 answer 1: each open `agk-brief` issue with a live `taken:`, no open pull request
    with its `Brief: #n` line and an unanswered `Question:`, as a line and as a fact. A brief with
    an open pull request is left to that pull request's own rules (a draft's question is listed
    there). Only the comments of a brief in play are read (brief #1309, ADR-0553, `in_play`)."""
    found = pages(f"repos/{repo}/issues?state=open&labels={LABEL}")
    if found is None:
        raise CheckError(f"rule 3: the open issues labelled {LABEL} cannot be read")
    named = {brief_number(p) for p in prs}
    allowed = {a.lstrip("@").lower() for a in authors}
    kept = quiet_briefs(repo, allowed)
    quiet: dict[str, str] = {}
    asked = []
    for issue in sorted(labelled(found, LABEL), key=lambda i: i["number"]):
        if issue["number"] in named:
            continue
        play = in_play(issue, kept)
        if play is None:
            continue
        if play is False:  # unchanged since a read that found no question: still none
            quiet[str(issue["number"])] = issue["updated_at"]
            continue
        comments = pages(f"repos/{repo}/issues/{issue['number']}/comments")
        if comments is None:
            raise CheckError("rule 3: the comments of an open brief cannot be read")
        if (question := brief_question(comments, allowed)) is not None:
            asked.append((issue["number"], comments, question))
        elif not has_label(issue, TAKEN_LABEL) and isinstance(issue.get("updated_at"), str):
            quiet[str(issue["number"])] = issue["updated_at"]
    keep_quiet(repo, allowed, quiet)
    if not asked:
        return [], []
    every = pages(f"repos/{repo}/pulls?state=all")  # a merged pull request keeps a take live
    if every is None:
        raise CheckError("rule 3: the pull requests cannot be read")
    hours = flow_int(root, "claim_hours", CLAIM_HOURS, 5)
    lines, facts = [], []
    for number, comments, question in asked:
        if live_takes(comments, number, every, hours):
            lines.append(f"#{number} question on a brief")
            facts.append(["question", number, question.get("id"), stamp(question)])
    return lines, facts


def review_queue(root, mode: str) -> int:
    """Print the pull requests that qualify for a conductor's review, and why (read-only)."""
    repo = repo_name(root)
    authors = verdict_authors(root)
    if not authors:
        raise CheckError(
            "brief 306: no verdict author is listed"
            " (setting: verdict_authors in config/reviewers.yaml)"
        )
    found = pages(f"repos/{repo}/pulls?state=open")
    if found is None:
        raise CheckError("rule 3: the open pull requests cannot be read")
    review, skip, prints = [], [], []
    auto = auto_merge_on(root)
    for pr in sorted(
        (p for p in found if isinstance(p.get("number"), int)), key=lambda p: p["number"]
    ):
        head = str((pr.get("head") or {}).get("sha") or "")
        verb, reasons, facts = review_line(repo, root, pr, authors, auto)
        line = f"#{pr['number']} {head[:7]} {verb}: {'; '.join(reasons)}"
        if verb == "cleared":  # SPEC-0039 rule 9: the conductor runs merge_cleared.py again
            line = f"#{pr['number']} {head[:7]} cleared, not merged"
        (skip if verb == "skip" else review).append(line)
        prints.append([pr["number"], head, label_of(pr), bool(pr.get("draft")), facts])
    requests, asked = waiting_requests(repo, authors)
    questions, open_questions = brief_questions(root, repo, authors, found)
    review += requests + questions
    prints += asked + open_questions
    if mode == "--fingerprint":
        text = json.dumps(prints, sort_keys=True, separators=(",", ":"))
        print("fingerprint " + hashlib.sha256(text.encode("utf-8")).hexdigest())
        return 0
    print("\n".join(review) if review else "empty")
    if mode == "--all" and skip:
        print("\n".join(skip))
    return 0


# --- a stalled pull request (SPEC-0033 rule 5) ------------------------------------------------


def stall_hours(root) -> int:
    """`stall_hours` of the flow table of agk.toml: a whole number of hours, 4 by default."""
    return flow_int(root, "stall_hours", STALL_HOURS, 5)


def waits_for_a_person(root, pr: dict, comments: list) -> bool:
    """A verdict by a listed author that clears or covers the head: the work waits for a person."""
    authors = counted_authors(verdict_authors(root), (pr.get("user") or {}).get("login"))
    body = latest_verdict_body(comments, authors)
    if covered_fix_list(body) is not None:
        return True
    match = HEAD_VERDICT.fullmatch(body.splitlines()[0].strip()) if body else None
    head = str((pr.get("head") or {}).get("sha") or "")
    return bool(
        match and match.group(1) == "cleared" and match.group(2) and head.startswith(match.group(2))
    )


def last_change(repo: str, pr: dict, comments: list) -> datetime | None:
    """The latest of the head commit and every comment (created or edited); None if unreadable."""
    sha = (pr.get("head") or {}).get("sha")
    commit = gh(f"repos/{repo}/commits/{sha}") if sha else None
    stamp = ((commit or {}).get("commit") or {}).get("committer", {}).get("date")
    if not stamp:
        return None
    moments = [moment(stamp)]
    for c in comments:
        moments += [moment(c.get(k)) for k in ("created_at", "updated_at") if c.get(k)]
    return max(moments)


def takeover_lost(comments: list, since: datetime, me: str) -> str | None:
    """The session whose `taken over:` comment since `since` is older than this session's."""
    found = sorted(
        (moment(c.get("created_at")), c.get("id", 0), m.group(1))
        for c in comments
        if isinstance(c.get("body"), str)
        and (m := TAKEOVER.fullmatch(plain(c["body"])))
        and moment(c.get("created_at")) >= since
    )
    return found[0][2] if found and found[0][2] != me else None


def parked(root, repo: str, pr: dict, comments: list | None) -> bool:
    """SPEC-0049 rule 10: the newest `Report:` of the author is an `over cap` report, and no ruling
    since puts the build under its cap: the cap of the brief's `Size:` now (a person raised it) is
    at or above the figure the report gives. Without the `[caps]` table, or when the brief or the
    table cannot be read, the pull request stays parked. GET only."""
    me = str((pr.get("user") or {}).get("login") or "").lower()
    mine = [c for c in comments or [] if author_of(c) == me]
    reports = [c for c in mine if first_line(c).startswith("Report:")]
    newest = max(reports, key=lambda c: (moment(c.get("created_at")), c.get("id", 0)), default=None)
    found = OVER_CAP.fullmatch(first_line(newest)) if newest else None
    if not found:
        return False
    import caps  # here, not at the top: caps imports this module

    brief = brief_number(pr)
    issue = gh(f"repos/{repo}/issues/{brief}") if brief is not None else None
    try:
        table = caps_settings(root)
    except CheckError:
        table = None
    if table is None or not isinstance(issue, dict) or "body" not in issue:
        return True
    _, cap = caps.cap_of(table, issue.get("body"))
    return float(found.group(1)) > cap[found.group(2)]


# --- the owner's waits (brief #1282, ADR-0543) --------------------------------------------------

PARKED_BY = re.compile(r"Parked-by: wait (\S+)")
# ADR-0747; `withdrawn <comment id>`: brief #2137 (ADR-0885)
UNPARKED_BY = re.compile(r"Unparked-by: (?:answer|report|not-blocking|withdrawn) (\S+)")
ANSWER_UNPARK = re.compile(r"Unparked-by: answer (\S+)")  # owed to a builder; a report's is not
OWNER_CHANGE = re.compile(r"^Flow: owner change\b", re.MULTILINE)  # brief #1567: a hand change
OWNER_NEEDED = "Owner needed:"
# brief #2137 (ADR-0885): the ask's author withdraws one ask by its comment id, with a reason
OWNER_WITHDRAWN = re.compile(r"Owner ask withdrawn: (\d+): \S")
OWNER_ANSWERS = ("Maintainer answer:", "Answer:", "Approve:", "Correction:")
OWNER_LABELS = {"agk:approve": "approve", "agk:owner-merge": "owner-merge"}
REPROVE_LABEL = "agk:reprove"  # route.REPROVE (brief #1740); route imports this file


def resting(settings: dict, now: datetime) -> bool:
    """Whether `now` is inside the owner's rest hours, read at the owner's fixed UTC offset; a
    range whose start is after its end crosses midnight, and its end is not included."""
    rest = settings.get("rest")
    if not rest:
        return False
    local = now.astimezone(UTC) + timedelta(minutes=int(settings.get("offset") or 0))
    minute = local.hour * 60 + local.minute
    start, end = rest
    return start <= minute < end if start < end else minute >= start or minute < end


def labels_of(pr: dict) -> set[str]:
    return {str(lab.get("name")) for lab in pr.get("labels") or [] if isinstance(lab, dict)}


def in_order(comments: list) -> list:
    return sorted(comments, key=lambda c: (moment(c.get("created_at")), c.get("id", 0)))


def for_the_maintainers(line: str) -> bool:
    """A `Question: Q-…` whose first line asks the maintainers (brief #1043, as route.py reads)."""
    return line.startswith("Question: Q-") and "for the maintainers" in line


ACCEPT_LINE = re.compile(r"Maintainer answer: accept ([0-9a-f]{40})\b")
NOT_BLOCKING = "for the maintainers (not blocking):"  # brief #1784 answer 3: the one form
AGREED = re.compile(r"does not block|not blocking", re.IGNORECASE)


def agreed_not_blocking(qid: str, verdict: str, head: str, carried=None) -> bool:
    """Brief #1784 answer 4: whether the newest verdict VERDICT, on HEAD (or on a head whose
    change `carried` holds to HEAD), names QID with `does not block` or `not blocking` on its
    `Answers:` line; no other line counts."""
    found = VERDICT.match(first_line({"body": verdict}))
    if found is None or not head:
        return False
    if not head.startswith(found.group(2)) and not carries(carried, found.group(2), head):
        return False
    answers = [x.strip() for x in verdict.splitlines()[1:] if x.strip().startswith("Answers:")]
    return any(qid in line and AGREED.search(line) for line in answers)


def closing_line(key: str, pr: dict, comments: Sequence[dict] = ()) -> str:
    """Brief #1784 answer 1 (ADR-0747): the one line that closes owner item KEY of PR: a Q id
    (or `nb:<Q-id>`) its answer, `owner-merge` the owner's merge command (run, not posted),
    `approve` the newest offered approval line, anything else the accept of the full head."""
    from route import APPROVAL_ASK  # here: route imports this file

    qid = key.removeprefix("nb:")
    if QUESTION_ID.fullmatch(qid):
        return f"Maintainer answer: {qid} <your answer>"
    if key == "owner-merge":
        return owner_command(pr.get("number"))
    if key == "approve":
        offered = [m.group(0) for c in in_order(list(comments))
                   for m in APPROVAL_ASK.finditer(str(c.get("body") or ""))]  # fmt: skip
        return offered[-1] if offered else "Approve: SPEC-<nnnn>"
    return f"Maintainer answer: accept {(pr.get('head') or {}).get('sha') or '<head sha>'}"


def closing_lines(
    key: str,
    pr: dict,
    comments: Sequence[dict],
    listed: set[str],
    answerers: set[str],
    carried=None,
    left: dict | None = None,
) -> list[str]:
    """Brief #1968 answer 5 (ADR-0815): the lines that close owner item KEY: for an ask with
    open Q ids, one `Maintainer answer: Q-<id> <your answer>` per open id in the ask's order,
    then each open approval's line; any other item `closing_line`'s one line (ADR-0747). LEFT is
    `open_owner_items`' own, read here when not given."""
    if left is None:
        left = {}
        open_owner_items(pr, list(comments), listed, answerers, carried=carried, left=left)
    ids, approvals = left.get(key, ([], []))
    if not ids:
        return [closing_line(key, pr, comments)]
    lines = [f"Maintainer answer: {qid} <your answer>" for qid in ids]
    for item in approvals:
        lines.append(
            f"Approve: {item}" if item.startswith("SPEC-")
            else f"Maintainer answer: {item} approved"
        )  # fmt: skip
    return lines


def sidecar_read(root, number: int) -> tuple[dict, list]:
    """Q-1784-1 (the steward's answer): in personal mode the sidecar's `forge/pulls/<n>.json` and
    `forge/comments-<n>.json`; an answer line counts only as `reviewers.derived_only` derives it
    (a plain comment in a sidecar answers nothing). An unreadable file reads as empty."""

    def load(name: str, empty):
        try:
            found = json.loads((Path(root) / "forge" / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return empty
        return found if isinstance(found, type(empty)) else empty

    pr, said = load(f"pulls/{number}.json", {}), load(f"comments-{number}.json", [])
    asks = [c for c in said if isinstance(c, dict) and not first_line(c).startswith(OWNER_ANSWERS)]
    return {"number": number, **pr}, asks + derived_only(said, agent_apps(root), solo_person(root))


def ask_lines(root, number: int) -> int:
    """`session.py ask-lines --pr N` (GET only): `<key>: <line>` per open owner item, or `none`."""
    fresh = sidecar_read(root, number) if personal_table(root) is not None else None
    fresh = fresh or owner_read(repo_name(root), number)
    if fresh is None:
        raise CheckError(f"the pull request #{number} cannot be read")
    pr, comments = fresh
    pr = {**pr, "number": pr.get("number", number)}
    people, left = owner_people(root, pr), dict[str, tuple]()
    found = open_owner_items(pr, comments, *people, carried=carried_check(root), left=left)
    for key, _ in sorted(found.items(), key=lambda kv: kv[1]):
        for line in closing_lines(key, pr, comments, *people, left=left):  # brief #1968 answer 5
            print(f"{key}: {line}")
    if not found:
        print("none")
    return 0


def owner_item(
    pr: dict, comments: list, listed: set[str], answerers: set[str], own: bool = False, carried=None
):
    """(key, since) of the newest open item waiting on the owner, or None (`open_owner_items`)."""
    open_items = open_owner_items(pr, comments, listed, answerers, own, carried)
    if not open_items:
        return None
    return max(open_items.items(), key=lambda kv: kv[1])


def owner_command(number) -> str:
    """The owner's merge command of `merge_cleared.py` for pull request NUMBER (`OWNER_COMMAND`,
    imported here: merge_cleared imports this file), or "" without a number (brief #1733)."""
    if not isinstance(number, int) or isinstance(number, bool):
        return ""
    from merge_cleared import OWNER_COMMAND

    return OWNER_COMMAND.format(number)


def clears_head(body: str, head: str) -> bool:
    """Whether a verdict BODY clears HEAD for an owner merge: `Verdict: cleared <head>`, or a
    covered fix list on the head whose `Final:` lines only accept ADRs (the merger's own case)."""
    found = VERDICT.match(first_line({"body": body}))
    if not head or found is None or not head.startswith(found.group(2)):
        return False
    if found.group(1) == "cleared":
        return True
    covered = covered_fix_list(body)
    return covered is not None and final_accepts(covered[1]) is not None


ASKED_LINE = re.compile(r"\W*(?:Maintainer answer: )?(Q-\d+-\w+)")


def asked_ids(body: str) -> list[str]:
    """Brief #2303 answer 1 (ADR-0954): the Q ids an `Owner needed:` asks, in order: those of its
    first line, of its `Maintainer answer: Q-<id>` closing lines and of its body lines that begin
    with a Q id (ADR-0815's listed questions); a Q id inside a sentence is a citation."""
    first, *rest = body.splitlines() or [""]
    found = [*QUESTION_ID.findall(first), *(m.group(1) for m in map(ASKED_LINE.match, rest) if m)]
    return list(dict.fromkeys(found))


def open_owner_items(
    pr: dict,
    comments: list,
    listed: set[str],
    answerers: set[str],
    own: bool = False,
    carried: Callable[[str, str], bool] | None = None,
    left: dict | None = None,
    withdrawn: dict | None = None,
) -> dict:
    """{key: since} of every open item that waits on the owner: a `Question:` for the maintainers
    (key: its Q id) until an `Answer:`, a `Maintainer answer:` or a `Correction:` naming that id by
    an answerer; an `Owner needed:` by a listed verdict author (key: its Q id while that question
    is open, else `owner-needed`, brief #1534 answer 4) until such an answer; both until an
    `Approve:`, or a `Maintainer answer:` that names no Q id, by an answerer, where an
    `accept <sha>` answer closes only when the sha is the current head (Q-1534-2); and the
    router's `agk:approve` or `agk:owner-merge` (key: `approve` or `owner-merge`), from the newest
    comment, or the pull request's creation without one. With `own` (the owner's own pull
    request, `owner_own`), a ready `Report:` of the pull request's author that names the current
    head closes an `owner-needed` item posted before it, never a Q id (brief #1567 answer 1).
    Brief #1616 (ADR-0685): an answer naming a Q id also closes every `Owner needed:` that names
    that id in its first line or body, whatever its key; an `accept <old>` closes the items too
    when `carried(old, head)` holds (`carried_check`); a check that fails carries nothing.
    Brief #1733 (ADR-0722): an `Owner needed:` naming `owner_command` of the pull request's number
    (and no approval) is a merge ask, key `owner-merge`, open while the pull request is not a
    draft and the newest verdict by a listed author clears the current head (`clears_head`); an
    answer closes it as any `Owner needed:`, but one given while an approval ask is open gives
    that approval and leaves the merge ask open.
    Brief #1735 (ADR-0723): the approvals an `Owner needed:` asks are `route.approval_ask` of its
    body and the pull request's changed files (`pr["files"]`, which `owner_read` adds; absent or
    None: unread, today's reading), so a recap inside a merge ask keeps it `owner-merge`; an
    approval line for a spec or amendment the pull request does not change closes nothing, and
    one of several asked approvals closes only its own (`route.answer_step`).
    Brief #1740 (ADR-0725): no `owner-merge` item while the pull request is labelled `agk:reprove`:
    the merge it asks for is held until the builder re-proves the head.
    Brief #1784 (ADR-0747): a question in the `NOT_BLOCKING` form is keyed `nb:<Q-id>` while the
    newest listed verdict agrees (`agreed_not_blocking`); its newest first line decides the form.
    Brief #1968 (ADR-0815): an `Owner needed:` keeps the Q ids its newest post names that no
    answerer answered after it; an answer removes its id from every open ask and an ask closes
    with its last id (and its offered approvals); an approval line closes approvals only, never
    an ask's open ids. An open ask that offers approvals is the wait's item and the label adds no
    `approve` beside it; a label-only `approve` park (`own_park`, with `agk:parked`) stays open
    until an answerer's approval, accept of the head or general answer after its `Parked-by:`.
    With `pr["settles"]` (`owner_read`, `[steward] settle_amendments` on), the settled line by a
    `pr["settlers"]` account closes that amendment's approval (ADR-0813 answer 3). LEFT, when
    given, gets {key: (open ids, open approvals)} of each open ask.
    Brief #2137 (ADR-0885): an `OWNER_WITHDRAWN` line by the listed author of an earlier
    `Owner needed:`, naming its comment id, closes that ask while it is its key's newest (its
    offered approvals too, none given); a Q id it was keyed by stays the question's. WITHDRAWN,
    when given, gets {key: the withdrawal's comment id}.
    Brief #2303 (ADR-0954): an ask's open ids are `asked_ids` of its body; a Q id it only cites
    opens nothing, and its answer still closes an ask with no open id (ADR-0685)."""
    from check_amendments import settled_key  # here, as route: read only by the owner wait
    from route import answer_step, approval_answer, approval_ask  # route imports this file

    open_items: dict[str, datetime] = {}
    command = owner_command(pr.get("number"))
    files = pr.get("files")
    merge_at: datetime | None = None  # the open merge ask (brief #1733)
    pending: set[str] = set()  # the approvals open asks offer (brief #1656, brief #1735)
    newest_verdict = ""
    asks: dict[str, list[str]] = {}  # brief #1968: the unanswered Q ids of each key's newest ask
    cites: dict[str, set[str]] = {}  # brief #2303: every Q id each key's newest ask names
    offers: dict[str, set[str]] = {}  # the approvals each key's newest ask offers
    settles = pr.get("settles") if isinstance(pr.get("settles"), dict) else None  # brief #1968
    settlers = {str(a).lstrip("@").lower() for a in pr.get("settlers") or []}
    ask_of: dict[str, tuple[str, str]] = {}  # brief #2137: an ask's comment id -> (key, author)
    newest: dict[str, str] = {}  # each key's newest ask, by comment id

    def closed(key: str) -> bool:  # brief #1968 answer 1: an ask closes with its last open item
        return not asks.get(key) and not offers.get(key, set()) & pending

    head = str((pr.get("head") or {}).get("sha") or "")
    author = str((pr.get("user") or {}).get("login") or "").lower()
    ordered = in_order(comments)
    marked: set[str] = set()  # the Q ids whose newest question is in the not-blocking form
    for c in ordered:
        line, who, when = first_line(c), author_of(c), moment(c.get("created_at"))
        body = str(c.get("body") or "")
        if who in listed and VERDICT.match(line):
            newest_verdict = body
        settled = settled_key(line, body, settles) if settles is not None else None
        if settled in pending and who in settlers:  # brief #1968 answer 4 (ADR-0813 answer 3)
            pending.discard(settled)
            for key in [k for k in offers if k in open_items and settled in offers[k]]:
                if closed(key):
                    open_items.pop(key, None)
            continue
        if (gone := OWNER_WITHDRAWN.match(line)) and who in listed:  # brief #2137 answer 1
            key, by = ask_of.get(gone.group(1), ("", ""))
            if by == who and newest.get(key) == gone.group(1):
                if key == "owner-merge":
                    merge_at = None
                elif key in open_items and not QUESTION_ID.fullmatch(key):
                    open_items.pop(key)
                asks.pop(key, None)
                kept = set().union(*(offers[k] for k in offers if k in open_items and k != key))
                pending -= offers.pop(key, set()) - kept
                newest.pop(key)
                if withdrawn is not None:
                    withdrawn[key] = str(c.get("id"))
            continue
        if line.startswith(OWNER_NEEDED) and who in listed and command and command in body:
            if not approval_ask(body, files):
                merge_at = when
                ask_of[str(c.get("id"))] = ("owner-merge", who)
                newest["owner-merge"] = str(c.get("id"))
                continue
        if for_the_maintainers(line):
            found = QUESTION_ID.search(line)
            open_items[found.group(0) if found else "question"] = when
            if found:  # brief #1784 answer 3: the newest first line for the id decides
                (marked.add if NOT_BLOCKING in line else marked.discard)(found.group(0))
        elif line.startswith(OWNER_NEEDED) and who in listed:
            found = QUESTION_ID.search(line)
            named = found.group(0) if found and found.group(0) in open_items else None
            open_items[named or "owner-needed"] = when
            asks[named or "owner-needed"] = asked_ids(body)  # brief #2303: never a citation
            cites[named or "owner-needed"] = set(QUESTION_ID.findall(body))
            offers[named or "owner-needed"] = approval_ask(body, files)
            pending |= offers[named or "owner-needed"]
            ask_of[str(c.get("id"))] = (named or "owner-needed", who)
            newest[named or "owner-needed"] = str(c.get("id"))
        elif own and who == author and (done := READY_REPORT.match(line)):
            if head and head.startswith(done.group(1)):
                open_items.pop("owner-needed", None)
        elif who not in answerers:
            continue
        elif found := ANSWER_LINE.match(line):
            qid = found.group(1)
            touched = [k for k, ids in asks.items() if qid in ids]
            touched += [k for k in cites if not asks.get(k) and qid in cites[k]]  # ADR-0685
            for key in touched:  # brief #1968 answer 1: the id leaves every open ask
                if qid in asks.get(key, []):
                    asks[key].remove(qid)
            for key in dict.fromkeys([qid, *touched]):
                if key in open_items and (key not in asks or closed(key)):
                    open_items.pop(key, None)
        elif accepted := ACCEPT_LINE.match(line):
            if head and (accepted.group(1) == head or carries(carried, accepted.group(1), head)):
                open_items.clear()
                merge_at = None if not pending else merge_at
                pending = set()
        elif line.startswith(("Maintainer answer:", "Approve:")):
            if answer_step(line, files, pending) != "all":
                continue  # misplaced, or one of several asked approvals (brief #1735)
            asking = {  # fix list item 1: an ask with open ids; Q-1968-1: one keyed by its
                k: open_items[k]  # open question's id closes as ADR-0723 (test_1735_5f_5j) reads
                for k in asks
                if asks[k] and k in open_items and (offers[k] or not QUESTION_ID.fullmatch(k))
            }
            open_items.clear()
            if approval_answer(line) is not None:  # brief #1968 answer 2, Q-PF-2: approvals only
                open_items.update(asking)
            merge_at = None if not pending else merge_at
            pending = set()
        elif line.startswith("Correction:"):
            for qid in QUESTION_ID.findall(str(c.get("body") or "")):
                open_items.pop(qid, None)
    for qid in sorted(marked & set(open_items)):
        if agreed_not_blocking(qid, newest_verdict, head, carried):
            open_items[f"nb:{qid}"] = open_items.pop(qid)
    names = labels_of(pr)
    reproving = REPROVE_LABEL in names  # brief #1740: the merge ask waits for the re-prove
    if merge_at is not None and pr.get("draft") is not True and clears_head(newest_verdict, head):
        if not reproving:
            open_items["owner-merge"] = merge_at
    offering = any(offers.get(k) for k in open_items)  # brief #1968 answer 2: the ask's item
    for label, key in OWNER_LABELS.items():
        if label in names and key not in open_items and not (reproving and key == "owner-merge"):
            if key == "approve" and offering:
                continue
            newest_post = moment(ordered[-1].get("created_at")) if ordered else None
            open_items[key] = newest_post or moment(pr.get("created_at"))
    mark = own_park(comments) if PARKED_LABEL in names else None
    if mark is not None and mark[0] == "approve" and "approve" not in open_items:
        if not approval_after(ordered, mark[1], answerers, head, carried, pr, listed):  # answer 3
            open_items["approve"] = moment(mark[1].get("created_at"))
    if left is not None:
        left.update(
            {k: (list(asks[k]), sorted(offers[k] & pending)) for k in asks if k in open_items}
        )
    return open_items


def approval_after(
    ordered: list, park: dict, answerers: set[str], head: str, carried, pr: dict, listed: set[str]
) -> bool:
    """Brief #1968 answer 3: whether an answerer posted, after the `Parked-by:` PARK, an accept
    of HEAD (or one `carried` to it), a `Maintainer answer:` or `Approve:` naming neither a Q id
    nor an approval, or an approval line (`route.approval_answer`) for a spec a listed verdict's
    `Approval:` line asks (`route.asked_for`), one a listed `Owner needed:` offers
    (`route.approval_ask`), or a spec or amendment the pull request's
    changed files (`pr["files"]`, when read) change (fix list item 2, ADR-0723 decision 3)."""
    from route import approval_answer, approval_ask, asked_for, changed_names, changes

    asked: set[str] = set()
    for c in ordered:
        line, body = first_line(c), str(c.get("body") or "")
        if author_of(c) in listed and VERDICT.match(line):
            asked |= asked_for(body)
        elif author_of(c) in listed and line.startswith(OWNER_NEEDED):
            asked |= approval_ask(body, pr.get("files"))
    names = changed_names(pr.get("files"))
    after = ordered[ordered.index(park) + 1 :] if park in ordered else []
    for c in after:
        line = first_line(c)
        if author_of(c) not in answerers:
            continue
        if accepted := ACCEPT_LINE.match(line):
            if head and (accepted.group(1) == head or carries(carried, accepted.group(1), head)):
                return True
        elif (key := approval_answer(line)) is not None:  # fix list item 2 (ADR-0723)
            if key in asked or (names is not None and changes(key, names)):
                return True
        elif line.startswith(("Maintainer answer:", "Approve:")) and not ANSWER_LINE.match(line):
            return True
    return False


def carries(carried: Callable[[str, str], bool] | None, old: str, head: str) -> bool:
    """Whether the caller's check carries an accept of OLD to HEAD; no check, or one that fails,
    carries nothing (brief #1616 answer 2)."""
    if carried is None:
        return False
    try:
        return bool(carried(old, head))
    except (CheckError, OSError, ValueError, subprocess.SubprocessError):
        return False


CARRY_STEPS = 20  # the most first-parent merges of the default branch an accept carries over
SHA_FULL = re.compile(r"[0-9a-f]{40}")


def carried_check(root, default: str | None = None, shared: list[str] | None = None):
    """The git-backed `carried(old, head)` of brief #1616 answer 2: each first-parent step from
    OLD to HEAD is `session_plan.light_merge` of the default branch (`origin/<default_branch>` as
    last fetched, else DEFAULT) with `[flow] shared_indexes` (else SHARED). It never fetches: a
    commit that is not in ROOT, a bad setting or any failed read is False."""

    def carried(old: str, head: str) -> bool:
        from session_plan import _git, light_merge, shared_indexes  # the plan builds on this

        if not (SHA_FULL.fullmatch(old) and SHA_FULL.fullmatch(head)) or not Path(root).is_dir():
            return False
        try:
            branch = config_source(Path(root)).get("default_branch", "main")
            indexes = list(shared_indexes(root) if shared is None else shared)
        except (CheckError, OSError, ValueError):
            return False
        ref = default or f"origin/{branch}"
        step, light = head, True
        for _ in range(CARRY_STEPS):
            parents = (_git(root, "rev-list", "--parents", "-n", "1", step) or "").split()[1:]
            if (
                len(parents) != 2
                or _git(root, "merge-base", "--is-ancestor", parents[1], ref) is None
            ):
                return False
            light = light and light_merge(root, parents[0], step, ref, indexes)
            step = parents[0]
            if step == old:  # brief #1784 answer 6: or the pull request's own diff is the same
                mine = own_patch(root, old, ref)
                return light or (mine is not None and mine == own_patch(root, head, ref))
        return False

    return carried


def own_patch(root, sha: str, ref: str) -> str | None:
    """Brief #1784 answer 6: `git patch-id --stable` of SHA's own diff against its merge base with
    REF; None when git fails or the diff is empty."""
    from session_plan import _git  # the plan builds on this module

    base = (_git(root, "merge-base", sha, ref) or "").strip()
    diff = _git(root, "diff", "--binary", base, sha) if base else None
    if not diff:
        return None
    proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "patch-id", "--stable"], cwd=root, input=diff, capture_output=True, text=True,
        encoding="utf-8",
    )  # fmt: skip
    return proc.stdout.split()[0] if proc.returncode == 0 and proc.stdout.split() else None


def own_park(comments: list) -> tuple[str, dict] | None:
    """(key, comment) of the newest `Parked-by: wait <key>` when no `Unparked-by:` is newer: the
    `agk:parked` label is then this rule's; else None, a person's own hold (brief #1282)."""
    ordered = in_order(comments)
    parks = [
        (i, m.group(1)) for i, c in enumerate(ordered) if (m := PARKED_BY.match(first_line(c)))
    ]
    if not parks:
        return None
    last = max((i for i, c in enumerate(ordered) if UNPARKED_BY.match(first_line(c))), default=-1)
    index, key = parks[-1]
    return (key, ordered[index]) if index > last else None


def owner_step(
    pr: dict,
    comments: list,
    settings: dict,
    now: datetime,
    listed: set[str],
    answerers: set[str],
    own: bool = False,
    carried: Callable[[str, str], bool] | None = None,
) -> tuple[str, str] | None:
    """`("park", key)` when the newest owner item has waited `minutes` since its post, or at once
    inside rest hours; `("unpark", key)` when this rule parked the pull request and no item with
    the key it parked for is still open, read over every comment, so an answer posted before the
    park ends it and an answer to another Q id does not (brief #1534 answer 3); `("repair", key)`
    when the label is gone but this rule's `Parked-by:` has no `Unparked-by:`; else None. A
    person's own `agk:parked` is never touched. `own` and `carried` as in `open_owner_items`.
    Brief #1733 (ADR-0722): an `owner-merge` item with no other owner item open is
    `("handover", "owner-merge")` at once, whatever the wait and the rest hours say; it is never
    parked, and the other items park as before. Brief #1784 (ADR-0747): an `nb:` item never parks
    and never hands over; a park for a question now `nb:` is unparked."""
    mark = own_park(comments)
    labelled = PARKED_LABEL in labels_of(pr)
    if mark is not None and (not labelled or mark[0] not in open_owner_items(
            pr, comments, listed, answerers, own, carried)):  # fmt: skip
        return ("unpark" if labelled else "repair", mark[0])
    if labelled:
        return None
    items = open_owner_items(pr, comments, listed, answerers, own, carried)
    items = {k: v for k, v in items.items() if not k.startswith("nb:")}  # brief #1784 answer 4
    merging = items.pop("owner-merge", None) is not None
    if not items:
        return ("handover", "owner-merge") if merging else None
    key, since = max(items.items(), key=lambda kv: kv[1])
    waited = now - since >= timedelta(minutes=int(settings.get("minutes", 0)))
    return ("park", key) if waited or resting(settings, now) else None


def owner_read(repo: str, number: int) -> tuple[dict, list] | None:
    """(the pull request, all its comments) read from GitHub again, never from the run's memo, the
    pass's unchanged set or the page store (an ETag still saves the body); None if unreadable.
    When a comment names an approval line, the pull request carries its changed files as `files`
    (None when unreadable: today's reading; brief #1735, ADR-0723 decision 5)."""
    global MEMO
    endpoint = f"repos/{repo}/issues/{number}/comments"
    changed = f"repos/{repo}/pulls/{number}/files"  # brief #1735: what the approvals name
    saved = MEMO, CACHE.unchanged
    MEMO, CACHE.unchanged = None, None
    try:
        STORE.forget(endpoint)
        STORE.forget(changed)
        pr = gh(f"repos/{repo}/pulls/{number}")
        comments = pages(endpoint) if isinstance(pr, dict) else None
        named = isinstance(comments, list) and names_approval(pr, comments)
        files = pages(changed) if named else None  # read only when an approval line needs them
        settled = owner_settles(repo, pr, files) if named else None  # brief #1968 answer 4
    finally:
        MEMO, CACHE.unchanged = saved
    if not isinstance(comments, list):
        return None
    if not named:
        return (pr, comments)
    return ({**pr, "files": files, **(settled or {})}, comments)


def owner_settles(repo: str, pr: dict, files, root=None) -> dict | None:
    """Brief #1968 answer 4 (ADR-0813 answer 3): with `[steward] settle_amendments` on at ROOT
    (else the checkout at or above the working folder), `{"settles": route.amendment_settles of
    the changed files at the head, "settlers": the spec approvers}`; None with the setting off, or
    with the files or the head unread, so nothing more is read."""
    import check_amendments  # here, as route: read only by the owner wait
    import route

    root = root if root is not None else checkout_root()
    head = str((pr.get("head") or {}).get("sha") or "")
    if not isinstance(files, list) or not head or not check_amendments.settle_on(root):
        return None
    return {
        "settles": route.amendment_settles(repo, files, head, root),
        "settlers": list(spec_approvers(root)),
    }


def checkout_root(start: Path | None = None) -> Path | None:
    """The nearest folder at or above START (the working folder) holding `agk.toml`, else None."""
    here = (start or Path.cwd()).resolve()
    return next((f for f in (here, *here.parents) if (f / "agk.toml").is_file()), None)


def names_approval(pr: dict, comments: list) -> bool:
    """Whether a read without the changed files (`pr` has no `files`) holds a comment that names
    an approval line, which only the files can place (brief #1735, ADR-0723 decision 5)."""
    from route import APPROVAL_ASK  # here: route imports this file

    if isinstance(pr.get("files"), list):
        return False
    return any(APPROVAL_ASK.search(str(c.get("body") or "")) for c in comments)


def owner_apply(
    repo: str,
    number: int,
    settings: dict,
    listed: set[str],
    answerers: set[str],
    now: datetime,
    *,
    seen: tuple[dict, list] | None = None,
    unpark_only: bool = False,
    carried: Callable[[str, str], bool] | None = None,
) -> tuple[str, str] | None:
    """The one owner-wait write of every caller (brief #1534 answers 1 to 3): with `seen`, the
    caller's own read only says whether a step may be due; the decision is made on a fresh read
    (`owner_read`), then written. A park is read once more after its writes, and unparked in the
    same call when an answer now closes its item. `unpark_only` (the router) never parks. Returns
    the step written, or None. `carried` is the caller's check of brief #1616 answer 2."""
    people = (listed, answerers)
    if seen is not None and not names_approval(*seen[:2]):  # brief #1735: no files in that read
        if owner_step(*seen[:2], settings, now, *people, carried=carried) is None:
            if owner_step(*seen[:2], settings, now, *people, own=True, carried=carried) is None:
                return None
    fresh = owner_read(repo, number)
    if fresh is None:
        return None
    found = owner_step(*fresh, settings, now, *people, carried=carried)
    by_report = owner_step(*fresh, settings, now, *people, own=True, carried=carried)
    reported = by_report != found and owner_own(repo, *fresh, listed)  # brief #1567: its brief
    if reported:
        found = by_report
    if found is None or found[0] == "handover" or (unpark_only and found[0] == "park"):
        return None  # brief #1733: a hand-over is the builder's, and nothing is written
    kind, key = found
    if kind != "park":
        labelled = kind == "unpark"
        if reported:  # brief #1567 answer 2: one `Unparked-by: report <sha12>`
            sha = str((fresh[0].get("head") or {}).get("sha") or "")[:12]
            done = unpark_pull(repo, number, key, labelled, why=f"report {sha}")
        elif f"nb:{key}" in open_owner_items(*fresh, *people, carried=carried):  # brief #1784
            done = unpark_pull(repo, number, key, labelled, why=f"not-blocking {key}")
        elif key in (gone := withdrawals(fresh, people, carried)):  # brief #2137 answer 4
            done = unpark_pull(repo, number, key, labelled, why=f"withdrawn {gone[key]}")
        else:
            done = unpark_pull(repo, number, key, labelled=labelled)
        return found if done else None
    if not park_pull(repo, number, key):
        return None
    again = owner_read(repo, number)
    if again is not None:
        then = owner_step(*again, settings, now, listed, answerers, carried=carried)
        if then is not None and then[0] == "unpark" and unpark_pull(repo, number, then[1]):
            return then
    return found


def withdrawals(fresh: tuple[dict, list], people: tuple[set[str], set[str]], carried) -> dict:
    """{key: comment id} of the asks withdrawn in FRESH (brief #2137 answer 4, ADR-0885)."""
    gone: dict = {}
    open_owner_items(fresh[0], fresh[1], people[0], people[1], carried=carried, withdrawn=gone)
    return gone


def owner_people(root, pr: dict) -> tuple[set[str], set[str]]:
    """(the listed verdict authors, the answerers: they and the spec approvers), lower case."""
    listed = {a.lstrip("@").lower() for a in verdict_authors(root) or []}
    return listed, listed | {a.lstrip("@").lower() for a in spec_approvers(root)}


def owner_park(repo: str, pr: dict, comments: list, settings: dict, root, args: dict) -> str | None:
    """`watch`'s park (brief #1282 answer 3): when the owner wait of the pull request has passed,
    the label and the comment, then the two lines that name the builder's hand-over and
    `session.py after`; None while it waits, or when the writes fail (the next poll retries)."""
    number = int(args.get("--pr") or 0)
    listed, answerers = owner_people(root, pr)
    head = str((pr.get("head") or {}).get("sha") or "")[:7]
    me = args.get("--session", "<ID>")
    pr = {**pr, "number": pr.get("number", number)}
    if owner_step(pr, comments, settings, datetime.now(UTC), listed, answerers) == (
        "handover",
        "owner-merge",
    ):  # brief #1733 answer 2: nothing is written; the builder hands over
        return (
            f"owner-merge #{number}\n"
            f"next: post `Report: {head} handing over: blocked: owner-merge waits for the owner`, "
            f"then run python3 scripts/agk/session.py after --session {me}"
        )
    found = owner_apply(repo, number, settings, listed, answerers, datetime.now(UTC),
                        seen=(pr, comments), carried=carried_check(root))  # fmt: skip
    if found is None or found[0] != "park":
        return None
    return (
        f"parked #{number} {found[1]}\n"
        f"next: post `Report: {head} handing over: blocked: {found[1]} waits for the owner`, "
        f"then run python3 scripts/agk/session.py after --session {me}"
    )


def park_pull(repo: str, number: int, key: str) -> bool:
    """The one label write and the one `Parked-by: wait <key>` comment (brief #1282 answer 3)."""
    labelled = gh(f"repos/{repo}/issues/{number}/labels", "-f", f"labels[]={PARKED_LABEL}",
                  method="POST")  # fmt: skip
    if labelled is None:
        return False
    body = f"body=Parked-by: wait {key}"
    return gh(f"repos/{repo}/issues/{number}/comments", "-f", body, method="POST") is not None


HANDED_OVER = re.compile(r"Report: [0-9a-f]{7,40} handing over\b")  # route.HANDING_OVER's start


def owner_own(
    repo: str, pr: dict, comments: list | None = None, listed: AbstractSet = frozenset()
) -> bool:
    """Brief #1567 answer 1 (ADR-0657): whether pull request PR is the owner's own, whose ready
    `Report:` may close an `owner-needed` wait. Its body has a `Flow: owner change` line and no
    live `taken:` that still counts names its brief, or its author is a spec approver and no
    `taken:` ever named its brief. A take no longer counts for the first (the maintainer answer
    to Q-1567-1) when it is older than the newest `Owner needed:` of a listed author on the pull
    request (COMMENTS), or when a `Report: <sha> handing over` follows it, on the brief or the pull
    request, before the next take. Sessions and the owner post as one login, so the login alone
    never decides. An unreadable brief is not the owner's. GET only."""
    body = str(pr.get("body") or "")
    author = str((pr.get("user") or {}).get("login") or "").lower()
    try:
        approvers = {a.lstrip("@").lower() for a in spec_approvers(repo_root())}
    except (CheckError, OSError):
        approvers = set()
    hand, approver = bool(OWNER_CHANGE.search(body)), author in approvers
    if not (hand or approver):
        return False
    brief = brief_number(pr)
    said = pages(f"repos/{repo}/issues/{brief}/comments") if brief is not None else []
    if not isinstance(said, list):
        return False
    takes = all_takes(said)
    if approver and not takes:
        return True
    if not hand:
        return False
    asks = [
        moment(c.get("created_at"))
        for c in comments or []
        if first_line(c).startswith(OWNER_NEEDED) and author_of(c) in listed
    ]
    since = max(asks, default=None)
    overs = [
        moment(c.get("created_at"))
        for c in [*said, *(comments or [])]
        if HANDED_OVER.match(first_line(c))
    ]
    ended = set()
    for over in overs:  # each hand-over ends the newest take before it
        before = [t for t in takes if t[0] < over]
        if before:
            ended.add(max(before)[1])
    return not [
        t
        for t in live_takes(said, brief or 0, [pr], CLAIM_HOURS)
        if t[1] not in ended and (since is None or t[0] >= since)
    ]


def unpark_pull(
    repo: str, number: int, key: str, labelled: bool = True, why: str | None = None
) -> bool:
    """The label removed and one `Unparked-by: answer <key>` comment, which marks the label as no
    longer this rule's, so a person's later `agk:parked` is never read as one (answer 4). A label
    already gone (404) counts as removed; without `labelled` only the comment is written, the
    repair of a label removed by hand (brief #1534 answer 3). With `why` the comment is
    `Unparked-by: <why>`, the owner's report (`report <sha12>`, brief #1567 answer 2)."""
    label = quote(PARKED_LABEL, safe="")
    if labelled and gh(f"repos/{repo}/issues/{number}/labels/{label}", method="DELETE") is None:
        if "HTTP 404" not in LAST_ERROR:
            return False
    body = f"body=Unparked-by: answer {key}" if why is None else f"body=Unparked-by: {why}"
    return gh(f"repos/{repo}/issues/{number}/comments", "-f", body, method="POST") is not None


def unparked_owed(pr: dict, comments: list) -> bool:
    """An `Unparked-by:` newer than every comment of the pull request's author: the owner answered
    and no builder has resumed it yet (brief #1282 answer 4). The owner's own report unpark is
    owed to the review, never to a builder (brief #1567)."""
    me = str((pr.get("user") or {}).get("login") or "").lower()
    ordered = in_order(comments)
    marks = [i for i, c in enumerate(ordered) if ANSWER_UNPARK.match(first_line(c))]
    spoke = [
        i
        for i, c in enumerate(ordered)
        if author_of(c) == me and not PARKED_BY.match(first_line(c))
        and not UNPARKED_BY.match(first_line(c))
    ]  # fmt: skip
    return bool(marks) and max(marks) > max(spoke, default=-1)


def running_builders(builders: list) -> list:
    """The builder pull requests that hold a slot: a parked one holds none (brief #1282), nor one
    that waits only on the owner's merge (brief #1733 answer 3, ADR-0722)."""
    return [p for p in builders if not labels_of(p) & {PARKED_LABEL, "agk:owner-merge"}]


def offer_stalled(root, repo: str, me: str, taking: bool = True) -> int | None:
    """Offer the first stalled pull request and, with `taking`, take it over; None when there is
    none. Without `taking` it posts nothing and prints the command that takes it over (Q-440-1)."""
    hours = stall_hours(root)
    prs = pages(f"repos/{repo}/pulls?state=open")
    if prs is None:
        print("note: the open pull requests cannot be read", file=sys.stderr)
        return None
    ordered = sorted(prs, key=lambda p: p.get("number", 0))
    answered: dict[int, list] = {}  # unparked by the owner's answer: first (brief #1282 answer 4)
    for pr in ordered:
        if PARKED_LABEL in labels_of(pr) or brief_number(pr) is None:
            continue
        said = pages(f"repos/{repo}/issues/{pr['number']}/comments")
        if said is not None and unparked_owed(pr, said):
            answered[pr["number"]] = said
    for pr in [*(p for p in ordered if p["number"] in answered), *ordered]:
        names = {lab.get("name") for lab in pr.get("labels") or []}
        number = pr["number"]
        resumed = number in answered
        if resumed:
            comments = answered.pop(number)
            changed = last_change(repo, pr, comments) or datetime.now(UTC)
            kind = "unparked"
        else:
            if names & WAITING_LABELS or not (pr.get("draft") or names & BUILDER_LABELS):
                continue
            read = pages(f"repos/{repo}/issues/{number}/comments")
            moved = last_change(repo, pr, read) if read is not None else None
            if read is None or moved is None or datetime.now(UTC) - moved < timedelta(hours=hours):
                continue
            comments, changed = read, moved
            if waits_for_a_person(root, pr, comments) or parked(root, repo, pr, comments):
                continue
            kind = "stalled"
        if not taking:
            print(f"{kind} #{number}\ntitle: {pr.get('title')}\naddress: {pr.get('html_url')}\n")
            print(f"take it over with: session.py next --session {me} --take")
            return 0
        day = datetime.now(UTC).strftime("%Y-%m-%d")
        body = f"body=taken over: {me} {day}"
        if gh(f"repos/{repo}/issues/{number}/comments", "-f", body, method="POST") is None:
            print(f"skip #{number}: the takeover cannot be posted")
            continue
        lost = takeover_lost(pages(f"repos/{repo}/issues/{number}/comments") or [], changed, me)
        if lost:
            print(f"skip #{number}: lost the takeover to {lost}")
            continue
        print(f"{kind} #{number}\ntitle: {pr.get('title')}\naddress: {pr.get('html_url')}\n")
        print(f"run: python3 scripts/agk/session.py resume --pr {number}")
        return 0
    return None


# --- resume (SPEC-0033 rule 4) ----------------------------------------------------------------


def brief_of(repo: str, number: int, body: str) -> dict | None:
    """The first `#n` of the body that is an issue labelled agk-brief."""
    seen: set[int] = set()
    for match in re.finditer(r"#(\d+)", body or ""):
        ref = int(match.group(1))
        if ref in seen or ref == number:
            continue
        seen.add(ref)
        found = gh(f"repos/{repo}/issues/{ref}")
        names = {lab.get("name") for lab in (found or {}).get("labels") or []} if found else set()
        if LABEL in names:
            return found
    return None


def resume(root, number: int) -> int:
    repo = repo_name(root)
    pr = gh(f"repos/{repo}/pulls/{number}")
    comments = pages(f"repos/{repo}/issues/{number}/comments")
    if not isinstance(pr, dict) or "head" not in pr or comments is None:
        raise CheckError("rule 4: the pull request and its comments cannot be read")
    head, ref = str(pr["head"].get("sha")), str(pr["head"].get("ref"))
    author = (pr.get("user") or {}).get("login") or ""
    kind = "draft" if pr.get("draft") else pr.get("state", "open")
    print(f'pull request #{number} "{pr.get("title")}" ({kind}) head {head} branch {ref}')
    names = [
        lab["name"] for lab in pr.get("labels") or [] if str(lab.get("name")).startswith("agk:")
    ]
    print("state: " + (", ".join(names) or "none"))
    brief = brief_of(repo, number, pr.get("body") or "")
    if brief:
        print(f'brief #{brief["number"]} "{brief.get("title")}"\n{brief.get("body")}\n')
    else:
        print("brief: none (the body of the pull request names no agk-brief issue)")
    found, problems = progress_of(comments, author)
    if problems:
        print(f"progress: unreadable ({problems[0]})")
    elif found:
        line = f"{found['head']} done {found['done']}/{found['total']}; next: {found['next']}"
        print(f"progress: {line}\ncontinue from: {found['next']}")
    else:
        print("progress: none")
    authors = counted_authors(verdict_authors(root), author)
    allowed = {a.lstrip("@").lower() for a in authors or []}
    listed = sorted(
        (c for c in comments if author_of(c) in allowed and isinstance(c.get("body"), str)),
        key=lambda c: (str(c.get("created_at") or ""), c.get("id", 0)),
    )
    last = [
        (c, m)
        for c in listed
        if (m := HEAD_VERDICT.fullmatch(c["body"].splitlines()[0].strip() if c["body"] else ""))
    ]
    if last:
        c, m = last[-1]
        names_head = bool(m.group(2) and head.startswith(m.group(2)))
        text = m.group(0).removeprefix("Verdict: ")
        print(
            f"verdict: {text} (comment {c.get('id')}) "
            + ("names" if names_head else "does not name")
            + " the head"
        )
    else:
        print("verdict: none")
    since = summary_lines_of(comments, author, head)
    print("commands:")
    if SAFE_REF.fullmatch(ref):
        print(f"  git fetch origin {ref}\n  git checkout -B {ref} {head}")
    if since and since != head:
        print(f"  git diff {since}..{head}")
    print(f"  python3 scripts/agk/session.py watch --pr {number}")
    return 0


def summary_comment(comments: list, login: str) -> dict | None:
    """The newest comment by `login` whose first line is `Summary: <head>` (ADR-0554)."""
    me = login.lstrip("@").lower()
    found = [
        c
        for c in comments
        if author_of(c) == me and isinstance(c.get("id"), int) and SUMMARY.fullmatch(first_line(c))
    ]
    return max(found, key=lambda c: c["id"], default=None)


def summary_lines_of(comments: list, author: str, head: str) -> str | None:
    """Print the working summary (or, with none, the newest `Report:` of the author) and give the
    head it was written at, from which the diff to read starts (brief #1310 answer 2)."""
    found = summary_comment(comments, author)
    if found is not None:
        named = SUMMARY.fullmatch(first_line(found))
        since = named.group(1) if named else ""
        print(f"summary (comment {found['id']}) at {since}:")
        for line in plain(str(found.get("body") or "")).splitlines()[1:]:
            print(f"  {line}" if line else "")
        return since
    print("summary: none (read the newest Report: and the diff since its head)")
    me = author.lstrip("@").lower()
    reports = [c for c in comments if author_of(c) == me and first_line(c).startswith("Report:")]
    if not reports:
        return None
    last = max(reports, key=lambda c: c.get("id", 0))
    print(f"report: {first_line(last)} (comment {last.get('id')})")
    named = re.match(r"Report: ([0-9a-f]{7,40})\b", first_line(last))
    return named.group(1) if named else None


def summary(root, number: int, file: Path) -> int:
    """Post the pull request's one working summary, or edit it in place (brief #1310 answer 2)."""
    repo = repo_name(root)
    pr = gh(f"repos/{repo}/pulls/{number}")
    comments = pages(f"repos/{repo}/issues/{number}/comments")
    if not isinstance(pr, dict) or "head" not in pr or comments is None:
        raise CheckError("the pull request and its comments cannot be read")
    try:
        text = file.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        raise CheckError("the summary file cannot be read") from None
    cap = flow_int(root, "summary_lines", SUMMARY_LINES, 18)
    if not text or len(text.splitlines()) > cap:
        print(f"summary: refused: empty or longer than the summary allows {SUMMARY_SETTING}")
        return 1
    gap = missing_section(text)
    if gap:  # brief #1389: a job ends only after its summary is accepted
        print(f"summary: refused: the section `{gap}` is missing (sections: {', '.join(SECTIONS)})")
        return 1
    head = str(pr["head"].get("sha"))
    found = summary_comment(comments, str((pr.get("user") or {}).get("login") or ""))
    body = f"body=Summary: {head}\n\n{text}"
    if found is not None:
        done = gh(f"repos/{repo}/issues/comments/{found['id']}", "-f", body, method="PATCH")
        line = f"summary: edited comment {found['id']} at {head[:7]}"
    else:
        done = gh(f"repos/{repo}/issues/{number}/comments", "-f", body, method="POST")
        line = f"summary: posted at {head[:7]}"
    if done is None:
        raise CheckError("the summary cannot be written")
    print(line)
    return 0


# --- the measured Report (brief #2435, SPEC-0045 rule 8, ADR-0835) -----------------------------

TYPED_USAGE = re.compile(r"[;,]?\s*\bUsage: .*$")  # a typed figure at the end of the first line


def report_since(repo: str, pr: dict, comments: list | None, login: str) -> tuple[str | None, bool]:
    """The time of the author's newest `Report:`, else of the author's newest `taken:` on the
    brief (SPEC-0049 rule 4), and whether a needed read failed: (None, True) when the pull
    request's comments or, for a first `Report:`, the brief's cannot be read."""
    if comments is None:
        return None, True
    me = login.lstrip("@").lower()

    def newest(items: object, prefix: str) -> str | None:
        times = [
            str(c.get("created_at") or "")
            for c in (items if isinstance(items, list) else [])
            if isinstance(c, dict) and author_of(c) == me and first_line(c).startswith(prefix)
        ]
        times = [t for t in times if usage.SINCE.fullmatch(t)]
        return max(times, default=None)

    found = newest(comments, "Report:")
    brief = brief_number(pr)
    if found is None and brief is not None:
        taken = pages(f"repos/{repo}/issues/{brief}/comments")
        if taken is None:
            return None, True
        found = newest(taken, "taken:")
    return found, False


def report(root, number: int, file: Path) -> int:
    """Post one `Report:` whose first line ends with the `Usage:` figure `usage.py --helpers`
    measures since the author's previous `Report:` and whose second line is its `Reads:` line;
    a typed figure in the file is replaced (brief #2435 answer 1)."""
    try:
        text = file.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        text = ""
    if not text.startswith("Report: "):
        print("report: refused: the file is missing, empty or not a Report: (option: --file)")
        return 2
    repo = repo_name(root)
    pr = gh(f"repos/{repo}/pulls/{number}")
    if not isinstance(pr, dict) or not isinstance(pr.get("head"), dict):
        raise CheckError("the pull request cannot be read")
    comments = pages(f"repos/{repo}/issues/{number}/comments")
    login = str((pr.get("user") or {}).get("login") or "")
    since, unread = report_since(repo, pr, comments, login)
    when = usage.stamp(since) if since else None
    env = dict(os.environ)
    used = usage.session_line(env, [], when, helpers=True)
    reads = usage.session_line(env, [], when, helpers=True, reads=True)
    if unread:
        used += " (since: unread)"
    lines = text.splitlines()
    first = TYPED_USAGE.sub("", lines[0]).rstrip()
    rest = [x for x in lines[1:] if not x.lstrip().startswith(("Usage:", "Reads:"))]
    body = "\n".join([f"{first}; {used}", reads, *rest])
    head = str(pr["head"].get("sha"))
    if gh(f"repos/{repo}/issues/{number}/comments", "-f", f"body={body}", method="POST") is None:
        print("report: not posted (the comment cannot be written)")
        return 1
    print(f"report: posted at {head[:7]}\n{used}")
    return 0


# --- the progress comment (SPEC-0033 rule 3) --------------------------------------------------


def progress_of(comments: list, login: str) -> tuple[dict | None, list[str]]:
    """The one `Progress:` comment of a pull request by `login`, and what is wrong with it.

    A comment counts when its first line starts `Progress:`. None with no problem when there is
    none; more than one, or one that is not `Progress: <head> done <n>/<m>; next: <step>` with
    1 <= m and n <= m, is a problem that names the rule and never the line."""
    me = login.lstrip("@").lower()
    found = [
        c
        for c in comments
        if author_of(c) == me
        and isinstance(c.get("body"), str)
        and c["body"].splitlines()[:1]
        and c["body"].splitlines()[0].startswith("Progress:")
    ]
    if not found:
        return None, []
    if len(found) > 1:
        return None, ["rule 3: the pull request holds more than one Progress comment"]
    match = PROGRESS.fullmatch(found[0]["body"].splitlines()[0].strip())
    done, total = (int(match.group(2)), int(match.group(3))) if match else (0, 0)
    if not match or total < 1 or done > total:
        return None, ["rule 3: the Progress comment is not of the form head, done n/m, next step"]
    return {"head": match.group(1), "done": done, "total": total, "next": match.group(4)}, []


# --- the command line -------------------------------------------------------------------------


# --- the builder's standing prompt (brief #700, ADR-0330) -------------------------------------

BUILDER_RULES = (2, 3, 7, 8, 17, 21, 27, 28, 31, 33, 34, 36)  # the session rules a builder works by
CORE_RULES_FILE = "config/core-rules.md"
RESERVED_LINE = re.compile(r"Reserved: (.+)")
NUMBER_RE = re.compile(NUMBER)
RESERVATION = re.compile(r"\b(?:ADR-\d{4}|SPEC-\d{4}|REQ-\d{3}|amendment \d+)\b")
RULE_START = re.compile(r"(\d+)\. (\S.*)")
BODY_LINE = re.compile(r"`[A-Z][A-Za-z -]*:[^`]*`")
PROMPT_HEAD = (
    "You are an AGK builder session. Repository: {repo} (clone it if it is not present).\n"
    "\n"
    "{item}\n"
    "\n"
    "Before acting, read in this order: CLAUDE.md, constitution/principles.md, "
    "config/core-rules.md, config/session-rules.md, the brief with every comment "
    "(`gh api repos/{repo}/issues/{brief}` and `/comments`), the spec and ADRs it names, "
    "docs/runs/decisions/ (one file per entry), and every file it names. Verify every name the "
    "brief cites; where it is wrong, follow the code and say so under `Decisions taken:`.\n"
    "\n"
    "The secret scan (ADR-0306, ADR-0327): when your session cannot install the scanner, every "
    "pull request body you write carries, as its own line, exactly `{defer}`, and you run "
    "`python3 scripts/agk/prepush.py --body <body file>` so the scan is deferred to the "
    "governance run, which scans your commits before any merge. Keep the line through every "
    "edit.\n"
    "\n"
    "The command forms your rules order (opening the pull request, a test run, a merge of the "
    "default branch, a read of a pull request, a draft file) are in the `Builder command forms` "
    "section of docs/guides/session-forms.md: run them as written there, each command alone, "
    "since a job nobody watches stops on any other form.\n"
    "\n"
    "Branch from origin/<default branch>: `claude/brief-{brief}`; one pull request for this brief "
    "only. Tests first: write the brief's tests by the `Writing a test` and `Refactor on green` "
    "sections of docs/guides/testing.md, record the failing count, then implement. "
    "Decisions are the reviewers': a build of an Approved spec that changes no decision writes no "
    "ADR and puts `Covered-by: ADR-nnnn` in the body; otherwise write the reserved ADR with status "
    "Proposed and never mark it Accepted yourself. The pull request body carries "
    "`Brief: #{brief}`, "
    "{lines} and `Summary:` (one plain sentence of at most 120 characters), for a take of one "
    "build of a brief built in parts (its `Builds:` line) also one line `Build: (<x>)` naming "
    "that build, and the last pull "
    "request of the brief `Finishes: #{brief}` and `Closes #{brief}`.\n"
    "\n"
    "The session rules that bind every step, quoted from config/session-rules.md:\n"
    "\n"
)
PROMPT_TAIL = (
    "\n"
    "When the pull request is ready, post `Report: <head> ready for review` on it and end your "
    "session; after a fix the router also reads "
    + ", ".join(f"`Report: <head> {form}`" for form in READY_REPORTS[1:])
    + " as ready; a blocked session posts `Question: Q-{brief}-n ...` and waits there. In local"
    " mode, post the head's record with `python3 scripts/agk/evidence.py post --pr <n> --head"
    " <head>` before that `Report:` and name its comment there (brief #2456).\n"
)
STOP_LINE = (
    "Your item, your session name and any reserved numbers are in the line above. If an open "
    "pull request from branch `claude/brief-{brief}` already exists and this is not a follow-up "
    "for it, stop and say so."
)
FOLLOW_UP_LINE = "Follow-up for the open pull request of branch `claude/brief-{brief}`: {text}"


def reservations(body: str) -> list[str]:
    """The numbers of a brief's `Reserved:` lines, each once in the line's order: `ADR-nnnn`,
    `SPEC-nnnn`, `REQ-nnn` or `amendment n`, read only before the first `(` (Q-772-9)."""
    found: list[str] = []
    for line in body.splitlines():
        if match := RESERVED_LINE.fullmatch(line.strip()):
            found += RESERVATION.findall(match.group(1).split("(", 1)[0])
    return list(dict.fromkeys(found))


# The comment authors whose take adds its `reserves` to a prompt's `Reserved:` (Q-1711-1, ADR-0729):
# the owner only, as `merge_cleared.INSIDE_ASSOCIATIONS`; team mode reads the same until Q-1731-1.
TAKE_ASSOCIATIONS = ("OWNER",)


def reserved_numbers(body: str, comments: list) -> list[str]:
    """The numbers the brief reserved: its `Reserved:` lines and the `reserves` of the takes whose
    comment's `author_association` is in `TAKE_ASSOCIATIONS` (a missing one is not), in the order
    REQ, SPEC, ADR, each once (ADR-0729)."""
    found: list[str] = []
    for line in body.splitlines():
        if match := RESERVED_LINE.fullmatch(line.strip()):
            found += NUMBER_RE.findall(match.group(1).split("(", 1)[0])
    owned = [c for c in comments if c.get("author_association") in TAKE_ASSOCIATIONS]
    for take_row in all_takes(owned):
        found += list(take_row[4])
    order = {"REQ": 0, "SPEC": 1, "ADR": 2}
    return sorted(set(found), key=lambda x: (order[x.split("-")[0]], x))


def rule_texts(root, numbers: tuple[int, ...]) -> list[str]:
    """The numbered rules of config/session-rules.md, each as one line `<n>. <text>` with its
    continuation lines joined; a number the file lacks is a note on stderr."""
    try:
        text = (root / RULES_FILE).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise CheckError(f"{RULES_FILE} cannot be read") from exc
    rules: dict[int, str] = {}
    current: int | None = None
    for line in text.splitlines():
        if match := RULE_START.fullmatch(line):
            current = int(match.group(1))
            rules[current] = match.group(2).strip()
        elif current is not None and line.startswith(" ") and line.strip():
            rules[current] += " " + line.strip()
        else:
            current = None
    for n in numbers:
        if n not in rules:
            print(f"note: session rule {n} is not in {RULES_FILE}", file=sys.stderr)
    return [f"{n}. {rules[n]}" for n in numbers if n in rules]


def body_lines(root) -> list[str]:
    """The body lines of CLAUDE.md item 7 (`Advances:`, `Build-state row:`, ...), read from
    config/core-rules.md as they are written there, in backticks."""
    try:
        text = (root / CORE_RULES_FILE).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise CheckError(f"{CORE_RULES_FILE} cannot be read") from exc
    item, inside = "", False
    for line in text.splitlines():
        if match := RULE_START.fullmatch(line):
            inside = match.group(1) == "7" and not item
            item += match.group(2) if inside else ""
        elif inside and line.startswith(" "):
            item += " " + line.strip()
        else:
            inside = False
    found = BODY_LINE.findall(item)
    if not found:
        raise CheckError(f"CLAUDE.md item 7 (the body lines) cannot be read from {CORE_RULES_FILE}")
    return found


def follow_up_problem(text: str) -> str | None:
    if not text.strip() or text.splitlines() != [text]:
        return "prompt: the follow-up is one line"
    if TELL_REFUSED.match(ZERO_WIDTH.sub("", text)):
        return "prompt: a follow-up never starts with Approve:, Confirmed: or Verdict:"
    return None


def prompt(root, number: int, me: str | None, follow_up: str | None) -> int:
    """`prompt --brief N`: the builder's standing prompt from the kit's files (GET only)."""
    from prepush import DEFER_LINE  # the one secret-scan deferral line (ADR-0327)

    if follow_up is not None and (problem := follow_up_problem(follow_up)):
        raise CheckError(problem)
    repo = repo_name(root)
    brief = gh(f"repos/{repo}/issues/{number}")
    if not isinstance(brief, dict) or not isinstance(brief.get("body"), str):
        raise CheckError(f"the brief #{number} cannot be read")
    comments = pages(f"repos/{repo}/issues/{number}/comments")
    if comments is None:
        raise CheckError(f"the comments of #{number} cannot be read")
    rules = rule_texts(root, BUILDER_RULES)
    lines = ", ".join(body_lines(root))
    reserved = ", ".join(reserved_numbers(brief["body"], comments)) or "none"
    item = (f"Session name: {me}. " if me else "") + f"Item: brief #{number}. Reserved: {reserved}."
    item += "\n" + (
        FOLLOW_UP_LINE.format(brief=number, text=follow_up)
        if follow_up is not None
        else STOP_LINE.format(brief=number)
    )
    text = PROMPT_HEAD.format(repo=repo, item=item, brief=number, defer=DEFER_LINE, lines=lines)
    text += "\n".join(rules) + "\n" + PROMPT_TAIL.format(brief=number)
    print(text, end="")
    return 0


def number_of(text: str | None) -> bool:
    return bool(text) and text.isdigit() and int(text) > 0


def number_ok(text: str) -> bool:
    try:
        return float(text) >= 0
    except ValueError:
        return False


def fallback(root, kind: str, after: str | None) -> int:
    """The next provider of a kind's own tier (SPEC-0053 rule 4): reads `agk.toml` alone, with no
    network, writes and posts nothing, and never prints a label of another tier."""
    if kind not in MODEL_KINDS:
        print(f"FAIL {NAME}: fallback is refused (option: --kind)")
        return 2
    setting = model_settings(root)[kind]
    tier = setting["tier"]
    try:
        label = next_provider(root, tier, after)  # the one function launch.py uses (brief #2433)
    except ProviderRefused:
        print(f"FAIL {NAME}: fallback is refused (option: --after)")
        return 2
    if label is None:
        print(f"no provider left: {kind} {tier}")
        return 1
    print(f"fallback: {kind} {tier} {setting['effort']} {label}")
    return 0


def refused(exc: CheckError) -> int:
    """Brief #1452 (ADR-0610): the one refusal line, with the personal-mode tail of `--root`."""
    print(f"FAIL {NAME}: {exc}{root_hint(Path.cwd())}")
    return 2


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = sys.argv[1:] if argv is None else argv
    if args[:1] == ["plan"]:
        flags = args[1:]
        what_if_dir = flags[1] if len(flags) == 2 and flags[0] == "--what-if" else None
        if what_if_dir is None and (
            set(flags) - {"--json", "--record", "--if-changed"} or len(set(flags)) != len(flags)
        ):
            print(USAGE)
            return 2
        try:
            from session_plan import plan, what_if  # the plan builds on this module

            if what_if_dir is not None:
                return what_if(repo_root(), what_if_dir)
            return plan(
                repo_root(), "--json" in flags, "--record" in flags, "--if-changed" in flags
            )
        except CheckError as exc:
            return refused(exc)
    if args[:1] == ["tidy"]:
        flags = args[1:]
        if len(set(flags)) != len(flags) or not set(flags) <= {"--apply", "--json", "--helpers"}:
            print(USAGE)
            return 2
        try:
            root = repo_root()
            if paused_default(root):
                print(PAUSED_REFUSAL)
                return PAUSED_EXIT
            return tidy(root, "--apply" in flags, "--json" in flags, "--helpers" in flags)
        except CheckError as exc:
            return refused(exc)
    if args[:1] == ["review-queue"]:
        if args[1:] not in ([], ["--all"], ["--fingerprint"]):
            print(USAGE)
            return 2
        try:
            return review_queue(repo_root(), args[1] if args[1:] else "")
        except CheckError as exc:
            return refused(exc)
    # `--take` is the one flag without a value, of `next` only (brief #440, ADR-0236).
    take_flag = args[:1] == ["next"] and args.count("--take") == 1
    if take_flag:
        args = [a for a in args if a != "--take"]
    until_flag = args[:1] == ["watch"] and args.count("--until-event") == 1  # ADR-0554
    if until_flag:
        args = [a for a in args if a != "--until-event"]
    record_flag = args[:1] == ["claim"] and args.count("--record-only") == 1  # brief #2330
    if record_flag:
        args = [a for a in args if a != "--record-only"]
    if not args or args[0] not in COMMANDS or len(args[1:]) % 2:
        print(USAGE)
        return 2
    cmd, opts = args[0], dict(option_pairs(args[1:], strict=False))
    pairs = len(option_pairs(args[1:], strict=False))
    allowed = {
        "watch": {
            "--pr",
            "--merged",
            "--assign",
            "--interval",
            "--timeout",
            "--since",
            "--session",
        },
        "next": {"--session"},
        "claim": {"--session", "--brief", "--build", "--pr"},
        "after": {"--session"},
        "queue": {"--role", "--author"},
        "resume": {"--pr"},
        "ids": {"--exclude-pr"},
        "demand": set(),
        "plan": set(),
        "push-check": set(),
        "slot": {"--take", "--renew", "--release", "--next"},
        "tell": {"--session", "--text"},
        "rollover": set(),
        "inbox": {"--session"},
        "mine": {"--session", "--pr", "--brief"},
        "kind": {"--brief"},
        "route": {"--brief"},
        "prompt": {"--brief", "--session", "--follow-up"},
        "fallback": {"--kind", "--after"},
        "summary": {"--pr", "--file"},
        "report": {"--pr", "--file"},
        "ask-lines": {"--pr"},
    }
    if not set(opts) <= allowed[cmd] or len(opts) != pairs:
        print(USAGE)
        return 2
    if until_flag:
        if "--merged" in opts:
            print(USAGE)
            return 2
        opts["--until-event"] = "1"
    if cmd == "watch":
        modes = [k for k in ("--pr", "--merged", "--assign") if k in opts]
        ok = len(modes) == 1 and (
            bool(SESSION_ID.fullmatch(opts["--assign"]))
            if "--assign" in opts
            else number_of(opts.get("--pr") or opts.get("--merged"))
        )
        ok = ok and all(number_ok(opts[k]) for k in ("--interval", "--timeout") if k in opts)
        ok = ok and ("--since" not in opts or ("--pr" in opts and opts["--since"].isdigit()))
        ok = ok and (
            "--session" not in opts
            or ("--pr" in opts and bool(SESSION_ID.fullmatch(opts["--session"])))
        )
    elif cmd == "queue":
        ok = opts.get("--role") in ROLES and (
            "--author" not in opts or bool(SESSION_ID.fullmatch(opts["--author"].lstrip("@")))
        )
    elif cmd in ("resume", "ask-lines"):
        ok = number_of(opts.get("--pr"))
    elif cmd in ("summary", "report"):
        ok = number_of(opts.get("--pr")) and "--file" in opts
    elif cmd == "claim":
        ok = bool(SESSION_ID.fullmatch(opts.get("--session", ""))) and number_of(
            opts.get("--brief")
        )
        ok = ok and bool(SESSION_ID.fullmatch(opts.get("--build", "x")))
        ok = ok and record_flag == ("--pr" in opts) and not (record_flag and "--build" in opts)
        ok = ok and number_of(opts.get("--pr", "1"))
    elif cmd == "ids":
        ok = number_of(opts.get("--exclude-pr", "1"))
    elif cmd in ("demand", "push-check", "rollover"):
        ok = True
    elif cmd == "slot":
        ok = len(opts) == 1 and all(SESSION_ID.fullmatch(v) for v in opts.values())
    elif cmd == "tell":
        ok = bool(SESSION_ID.fullmatch(opts.get("--session", ""))) and "--text" in opts
    elif cmd in ("kind", "route"):
        ok = number_of(opts.get("--brief"))
    elif cmd == "prompt":
        ok = number_of(opts.get("--brief")) and bool(
            SESSION_ID.fullmatch(opts.get("--session", "x"))
        )
    elif cmd == "fallback":
        ok = "--kind" in opts
    elif cmd == "mine":
        targets = [k for k in ("--pr", "--brief") if k in opts]
        ok = bool(SESSION_ID.fullmatch(opts.get("--session", ""))) and len(targets) == 1
        ok = ok and number_of(opts[targets[0]])
    else:
        ok = bool(SESSION_ID.fullmatch(opts.get("--session", "")))
    if not ok:
        print(USAGE)
        return 2
    try:
        root = repo_root()
        if cmd in PAUSED_COMMANDS and paused_default(root):
            print(PAUSED_REFUSAL)
            return PAUSED_EXIT
        if cmd == "queue":
            return queue(root, opts["--role"], opts.get("--author"))
        if cmd == "watch":
            return (
                watch_assign(root, opts["--assign"], opts)
                if "--assign" in opts
                else watch(root, opts)
            )
        if cmd == "claim" and record_flag:
            return claim_record_only(
                root, opts["--session"], int(opts["--brief"]), int(opts["--pr"])
            )
        if cmd == "claim":
            return claim(root, opts["--session"], int(opts["--brief"]), opts.get("--build"))
        if cmd == "after":
            return after(root, opts["--session"])
        if cmd == "resume":
            return resume(root, int(opts["--pr"]))
        if cmd == "ask-lines":
            return ask_lines(root, int(opts["--pr"]))
        if cmd == "summary":
            return summary(root, int(opts["--pr"]), Path(opts["--file"]))
        if cmd == "report":
            return report(root, int(opts["--pr"]), Path(opts["--file"]))
        if cmd == "ids":
            return ids(root, int(opts["--exclude-pr"]) if "--exclude-pr" in opts else None)
        if cmd in ("demand", "push-check"):
            return {"demand": demand, "push-check": push_check}[cmd](root)
        if cmd == "slot":
            return slot(root, *next(iter(opts.items())))
        if cmd == "tell":
            return tell(root, opts["--session"], opts["--text"])
        if cmd == "rollover":
            return rollover(root)
        if cmd == "inbox":
            return inbox(root, opts["--session"])
        if cmd == "kind":
            return brief_kind(root, int(opts["--brief"]))
        if cmd == "route":
            return brief_route(root, int(opts["--brief"]))
        if cmd == "prompt":
            return prompt(
                root, int(opts["--brief"]), opts.get("--session"), opts.get("--follow-up")
            )
        if cmd == "fallback":
            return fallback(root, opts["--kind"], opts.get("--after"))
        if cmd == "mine":
            number = {k: int(v) for k, v in opts.items() if k in ("--pr", "--brief")}
            return mine(root, opts["--session"], number.get("--pr"), number.get("--brief"))
        return next_brief(root, opts["--session"], take_flag)
    except CheckError as exc:
        return refused(exc)


if __name__ == "__main__":
    sys.exit(main())
