# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The conductor's routines as kit commands (brief #643, ADR-0308). Read-only: GET only, posts
nothing and writes no file, but for the `--apply` and merge forms named below.

    python3 conductor.py watch [--since ISO] [--once]
    python3 conductor.py sweep

Each `watch` also prints `SWEEP late <m> min`, after its other lines, when no sweep run finished in
the last 30 minutes and a cleared pull request is open (brief #836 answer 4, ADR-0383).

`watch` polls the comments of every open issue labelled `agk-brief` and every open pull request,
and exits 0 printing one line `<number> <first line>` for each comment created after `--since`
(default: the start) whose first line starts `Question:` or `Report:` (conductor catch log row 1),
or is an owner's answer or approval: an `Answer: Q-…` or `Maintainer answer: Q-…`, or an `Approve:`
by a listed spec approver (brief #1112, ADR-0475);
`--once` reads once, printing `nothing new` when there is none. The poll interval is
`conductor_poll_seconds` of the `[flow]` table of agk.toml (60 by default); a read that fails is
printed and retried. `sweep` prints one line `#<n> <head7> <state> <age>` per open pull request,
then the default branch line (its required checks, brief #736) and any open red-branch issue.
A `Question:` or `Report:` with no comment by a listed verdict author after it, older than
`conductor_late_minutes` (30 by default), is marked `LATE` (row 13). The rules it reads are
`session.py`'s and `merge_cleared.py`'s own functions, never a copy.

Brief #854 (ADR-0388): `sweep` prints `HELD VERDICT #<n>` for a pull request whose newest author
`Report:` says ready, with green checks, no verdict on its head, and that report and the conductor's
last comment both older than 15 minutes.

Brief #669 (ADR-0322): after those lines `sweep` prints `SILENT <brief> <session> <minutes>;
re-fire: Session name: <session>. Item: brief #<brief>.` for each open `agk-brief` issue whose
newest live take (`session.live_takes`) is older than `silent_minutes` of `[flow]` (30 by
default), measured from the take comment's creation time, with no branch `claude/brief-<n>`, no
open pull request naming the brief, no pull request naming it created after the take, and no
`Progress:`, `Report:` or `Question:` comment after the take. A brief with any `Report: ...
escalate` comment is never SILENT. The sweep fires nothing; the conductor re-fires the session
with the printed line.

Brief #714 (SPEC-0049 rule 7, ADR-0324): with a `[caps]` table, after the pull request lines and
before the default branch line, `sweep` prints `OVER #<brief> <used>/<cap> tokens|hours #<pr>`
for each cap a builder pull request is past and `UNKNOWN #<brief> tokens #<pr>` for one with no
token figure (`caps.over_lines`); it marks only, and stops or changes nothing.

Brief #755 (SPEC-0050 rule 5, ADR-0325): right after the pull request lines `sweep` prints, for the
open builder pull requests (a `Brief: #n` line), `overlap: #<a> #<b> <file>` for two of different
briefs that change one file that is not shared-mechanical (a < b, the first such file sorted),
`re-prove: #<n> <file> (changed by #<m>)` for one that changes a file the default branch changed
after its merge base (the earliest merged pull request that changed it), and `BEHIND #<pr> <n>`
with the compare's `ahead_by`. It reads `GET pulls/N/files`, one `GET compare/<head>...<default>`
and, for a re-prove, `GET commits?path=`; a read that fails prints `re-prove: #<n> unknown (cannot
be read)`. With none of them nothing more is printed.

Brief #781 (SPEC-0049 rules 11 and 12, ADR-0366), GET only:

    python3 conductor.py over --pr N

prints `over #<pr> brief #<brief>`, then one count per line, `unknown` when its evidence cannot be
read and never 0, then the cause of the first matching rule of rule 12: `loop-red-heads` (the same
check red on heads in a row), `loop-file-commits` (one file in commits with no green run between),
`wander-files` (files outside the brief's `Touches:` and `Adds:` lines), `counted-hours` and
`blocked-hours` (`caps.hours_used`, up to the `over cap` report; blocked runs from a reported tool
error or refused push to the next commit), `unreadable`, `cause`. The walk stops at `unknown` when
a rule is not met and part of its evidence cannot be read; `estimate` needs at most half the
counted hours blocked (Q-781-2).

Build (b) of brief #643 (ADR-0329, catch log rows 3 and 22):

    python3 conductor.py merge-queue [--dry-run] [--max-batch N]

`merge-queue` reads the default branch's settings as `merge_cleared.py` does (`merge_cleared.ruled`)
and judges every open pull request with `merge_cleared.holds`, the same holds that command runs;
the clearing verdict's author must be a listed verdict author. A pull request whose latest verdict
does not clear its head is left out; a cleared one that is held is printed as `not queued: #<n>
<sha12>: <reason>`. The rest are merged in the order of their verdicts, at most `--max-batch N` of
them (5 by default), each through `python3 scripts/agk/merge_cleared.py --pr <n> --sha <head>` in
its own process, its line printed in full, with no wait for the default branch's run between two
merges (the check before each merge against the latest default branch is merge_cleared.py's own).
The queue stops at the first run that does not exit 0 and lists what merged; then, when anything
merged and no `stopped:` line ended it, it waits once for the default branch's run on the last
merge commit (`full_run.covered`, the batched reading of ADR-0302), polling every
`conductor_poll_seconds` for at most `merge_queue_wait_minutes` (60 by default), and prints
`<branch> green at <sha12> after the batch #a #b` (exit as the stop's code) or `stopped: <branch>
red at <sha12> after the batch #a #b` (exit 1). In local mode there is no run to wait for.
Before the holds of each open pull request that is not a draft, and before each merge after the
first, the pull request is read again until GitHub has computed its mergeable state. `--dry-run`
prints the order and merges nothing. It posts nothing and merges only through merge_cleared.py.

Brief #700 (ADR-0330, catch log rows 18 and 19): the last private routines, as commands.

    python3 conductor.py rerun --pr N [--apply]
    python3 conductor.py check-verdict FILE
    python3 conductor.py lease (--show | --take NAME | --release NAME)

`rerun` reads the pull request and the `pull_request` runs of its head (one GET each, GET by
default) and prints one line `rerun: #<n> <sha12>: run <id> (<name>) cancelled; ...` per cancelled
run, rerun only with `--apply` (`POST actions/runs/<id>/rerun`, row 18). When every run of the
head is skipped (a push to a ready pull request, row 19) it says so and prints the one step that
starts them, converting the pull request to a draft and back (`POST
repos/{owner}/{repo}/pulls/<n>/ccr/convert_to_draft`, then `.../ccr/ready_for_review`, the routes
of the runtime that session rule 7 names `(verify: the draft route is the ready route's twin, not
read from the runtime's documentation)`), and does it only with `--apply`; a draft's runs skip by
design and are left alone. Otherwise `nothing to rerun` or `no run of the head`.
`check-verdict FILE [--pr N]` prints `ok` or the rule the line breaks, exit 1 on a problem (brief
#854, ADR-0388): a first line that is not `Verdict: cleared|fix list|rejected <sha>` or `Correction:
<text>` (a `Final:` first line is read by nothing), an `Approval:` line of another shape, and the
problem of the `Final:` lines by `common.verdict_problem` (the reading `route.py` applies). Without
`--pr` it reads nothing on GitHub. With `--pr N` it also refuses a verdict on another head, a
`Final:` path the head does not have, and a fix list with no numbered item and no `Final:` line on
a pull request with no Proposed ADR (it must be `cleared`); a read that fails is an error, never
`ok`. `conductor_guard.py` runs the same check before the comment and `route.py` after it.
Brief #1441 (ADR-0602): each numbered fix item and each `MALFORMED` line written `rename <old> to
<new>` is refused when `plan_names.py` holds `<new>` (the tree, another open brief's `Adds:` or a
`Touches:` at or below it, a file an open pull request adds), naming the item, the holder and the
free name `plan_names.free` gives; `--pr N` leaves its `Brief: #n` out. The open briefs come from
`--open-briefs FILE` or the read cache (`check_brief.open_holders`), never a request; `--root DIR`
names the checkout whose default-branch tree is compared, alone when neither is there.
`lease` is the active-conductor marker, so that the hourly run and a live conductor never merge at
once: one comment on the plan issue that `plan_issue` of the `[flow]` table names (absent: the
lease is off, said as such), whose first line is `Conductor: active <time> <name>`, valid 10
minutes from `<time>` (ADR-0368; `watch` renews this checkout's at every pass, exit 3 when another
name holds it, and returns within 5 minutes with `tick`), counted only when its author is
in `verdict_authors`; `--take NAME` posts
it, or edits the newest counted `Conductor:` comment in place, unless another name holds a valid
lease (exit 3, naming the setting), and keeps NAME in the git directory as this checkout's name;
a take by the holder of a lease whose time is less than `RENEW_EVERY` (240 s) old writes nothing
and prints the lease's current end (brief #1554 answer 1, ADR-0654: no edit event per `watch`);
`--release NAME` edits it to `Conductor: released <time> <name>` for the holder; `--show` prints
`held by <name> until <time>` or `free`, and after `free` one `restart:` line (brief #2482,
ADR-1024): `due`, `wait <m> min` while a conductor's `Started:` is younger than `START_GRACE` with
no marker since, or `none (agk paused)`, then one `last:` line (brief #2607): `<name> released
<time>` or `<name> lapsed <time + 10 min>`, each `(<m> min ago)`, or `none`. `merge-queue`
refuses to run (`held`, exit 3) while a name other than this checkout's holds a valid lease.

Brief #776 build (c) (ADR-0402): `watch` ends within 5 minutes with no event with the line `tick`
(`--once` keeps `nothing new`) and the stall lines, which `sweep` prints too: `STALL #<pr> <m>m:
restart <session>` for a builder's draft with no push and no builder comment for `stall_minutes`
of `[flow]` (30), `... (owner needed posted)` when the one `Owner needed:` of a refused start is
there, `STALL #<pr>: failed check <name>` for a failed required check with no `Progress:` for 15
minutes, and `STALL conductor <name> <m> min` for a lease holder with no conductor comment for
`stall_minutes` with a review or a start due, counted from its take (`since <time>`). Another
name's `lease --take` then posts that line on the plan issue and takes the lease; a renewal never
does. `MAIN GREEN after #<n>: merge of main #<pr> (<session>) ...` ends a watch when a red-branch
issue has closed, naming the pull requests whose every failed required check finished inside it;
with none, the line is `MAIN GREEN after #<n>`.

Brief #1151 (ADR-0489): with `builder_start = "assign"`, when a poll of `watch` finds no new line
and no held review, it reads the plan as `session.py plan` does, at most once per minute across
watches (the file `agk/starts` of the git directory), and ends with `START #<brief>[ build (<x>)]
<kind>` for each `Assign` row whose brief has no `Started: cb` or `taken:` comment in the last 2
hours, a brief titled `The default branch is red` first as `START #<brief> red`; one brief is
returned again only after 10 minutes. The conductor's start rule itself is unchanged.

Brief #1163 (SPEC-0050 amendment 171, ADR-0495): a `re-prove:` line whose files are all shared
indexes ends ` light`, and

    python3 conductor.py reprove --pr N [--apply]

takes the light re-prove: when every re-prove file is a shared index and the merge is clean, it
prints `PUT repos/<repo>/pulls/<n>/update-branch expected_head_sha=<head>` (a merge commit, never
a rebase or a force-push) and, with `--apply`, makes it and posts `Report: <new head> merge of
main (light re-prove, SPEC-0050 amendment 171)`; any other re-prove file or a conflict prints
`full re-prove (...)`, exit 3, and changes nothing. Brief #2056 (ADR-0854): the supervisor's pass
runs it on each light line, and `reprove --pr N --record [--apply]` records, in local mode, a head
that lacks only its evidence record.

Brief #1071 (amendment 162, ADR-0453): `sweep` prints `HANDOVER #<pr> <minutes>m` for each open pull
request labelled `agk:handover`, counted from its newest handing-over `Report:` (`unknown` without
one), so the launcher restarts a builder for exactly those. Brief #1740 (ADR-0725): the line ends
` re-prove <file> #<m>` when a full `re-prove:` line names the pull request: the step to restart.

Brief #1282 (ADR-0543): before its `START` lines `sweep` parks each open pull request whose
owner wait passed (`[flow] owner_wait_minutes`, or at once inside `owner_rest_hours`), with one
label write and one `Parked-by: wait <Q-id>` comment, and unparks one it parked once the owner
answered, with the label removed and one `Unparked-by: answer <Q-id>` comment; it prints
`UNPARKED #<n> <Q-id>; run: python3 scripts/agk/session.py resume --pr <n>` and, once per park,
`PARKED #<n> <Q-id>`. A person's own `agk:parked` is never removed.

Brief #1322 (SPEC-0059 rule 2, ADR-0559): from the same comments, `sweep` then prints one line
`STEWARD: #<n> <Q-id>, ... waited one pass unanswered; run: python3 scripts/agk/launch.py role
--role steward --session steward-<comment id>` (with `--adapter <launch_adapter>` when `auto_start`
is on in the checkout and on the default branch) when a `Question:` has waited one conductor pass
(25 minutes) with no `Answer:`, `Maintainer answer:` or `Correction:` by a listed author and no
steward post (ending `Who: AGK steward`) after it. It is read from the comments alone.

Brief #1237 (ADR-0525): local mode restarts the conductor unattended.

    python3 conductor.py watchdog [--session NAME] [--install] [--pass] [--conductor-only]

`watchdog` is one pass, never a loop. It reads, in order: the pause of the default branch
(`agk paused; nothing started`, exit 0); `auto_start` and `launch_adapter` of the `[flow]` table,
which must be on and set in the checkout and on `origin/<default branch>` alike, as for the review
pass's starts (else nothing starts, exit 1, naming the settings); the lease on the plan issue (off:
nothing starts, exit 1; held by a live conductor: `lease held by <name> until <time>; nothing
started`, exit 0); and the machine's free memory (`common.available_memory`) against
`builder_memory_gb`, the smaller of the `[flow]` and `[capacity]` values as the plan reads it,
printed as `watchdog: memory <n> GB available, builder_memory_gb <g>|unset`. Below one builder it
starts nothing and says so (exit 1); memory that cannot be read prints `memory unknown` and the
start goes ahead, as `launch.py`'s floor does. Otherwise it calls the adapter once, as
`launch.py` does (split into words, no shell, the prompt on standard input), with `AGK_SESSION`
NAME (`conductor-local` by default), `AGK_ROLE=conductor`, `AGK_AGENT=conductor` (ADR-0662) and
`AGK_TIER=strongest`, and no `AGK_BRIEF`; the prompt names the conductor role and tells it to take
the lease under NAME first.
It posts nothing and takes no lease: the started conductor takes its own, and the lease keeps two
from running. `--install` reads nothing and runs nothing: it prints the one scheduler line for the
platform, `schtasks /Create /SC MINUTE /MO 30 ...` on Windows and a crontab line elsewhere, each a
`git fetch` of the checkout and then this pass, for the person to run. `--conductor-only` (brief
#1467, ADR-0625) skips the builder pass, so `/agk:setup restart` starts only the conductor.

Brief #1310 (ADR-0554): `watchdog --pass` is the scripted conductor pass. After the same checks it
takes or renews the lease under NAME (another live holder starts nothing, exit 0), runs
`review-queue --fingerprint`, the plan and `sweep` in the script, and starts one conductor job
through the adapter only when the fingerprint or the sweep's lines (without their ages and times)
differ from those of the last job, the plan's `Start` line starts a brief, or no job ran for 24
hours; otherwise it prints `watchdog: nothing changed; no job started`. The job does one pass and
leaves the lease to the script. Under `--pass` the lease no longer keeps two jobs apart, since the
script and its job share the name: the pass starts nothing, printing `watchdog: job <name> still
running; nothing started`, within the first lease window of its last job or while the lease was
renewed since the script's own last take (the job renews it first and as it works). What the
last job saw is kept in `<git dir>/agk/watchdog.json` only after the adapter succeeded, so a failed
job is tried again. `--install --pass` prints the scheduler line every 10 minutes. The
watchdog, the reviewer starts and `launch.py` set
`CLAUDE_CODE_ENABLE_AWAY_SUMMARY=0` for the sessions they start (verify).

Brief #1359 (ADR-0571): `watchdog --pass` starts each job on the tier its queue needs, as `AGK_TIER`
and `AGK_EFFORT`, and prints `watchdog: tier <tier>[: <why>]`. It reads each pull request that
`review-queue --all` lists for review (the pull request, its files and comments): `strongest` at
`high` when one changes a protected path class, adds or changes a spec or ADR (`docs/specs/`,
`docs/adr/`), is a first review (no verdict by a counted author yet, Q-1359-3), carries a
`Question:` or `Correction:` after its last verdict or two verdicts of different kinds on one head,
or is an intake (a title starting `Intake:`); also for a question on a brief, a queue that cannot be
read and `[models] conductor = "strongest"`, the one pin. Every other pass runs on `mid` at
`medium`, and its prompt says to post no verdict where it meets one of those or is unsure, and to
end with `escalate: #<n> <reason>` for each. Those lines, from the adapter's output or, for a
background job, from `<worktree>/.agk-session.log` once the job ended, start one strongest job at
once, printing `watchdog: escalated #<n> to strongest: <reason>`; never a step down inside a pass.
The interactive `watchdog` and the reviewer starts stay on `strongest`.

Brief #1355 (ADR-0568): after its conductor checks, `watchdog` (and `--pass`) reads each builder
session with a process record (`<parent of the checkout>/agk-<session>/.agk-session-pid`) and a
live take of its brief, and prints one line each, `watchdog: builder <name> #<brief>
ended|idle|live -> restarted|left|held (<reason>)`, posting nothing. An `ended` builder is
restarted through the adapter with `launch.py`'s resume prompt under the same name. A builder is
`idle` only when every sign of work is quiet for `[flow] idle_minutes` (60 by default, never below
`silent_minutes`): it owes the next move and posted or pushed nothing, its transcript was not
written, no local commit or file change in its worktree, no `lock.py` lock of it with a fresh
heartbeat, and two reads of its process tree 5 to 30 minutes apart (one per pass, kept in
`builders.json`) show the same processes and CPU seconds; until they agree it prints `held
(working)`, which is no NEEDS-YOU line. An idle one is stopped first, only when its worktree is
clean and pushed; a parked or handed-over one is never restarted; one restart per
session per hour, kept in `<git dir>/agk/builders.json`, and `sweep` prints `NEEDS-YOU: builder
<name> #<brief> held (<reason>)` for each held one.

Brief #2628 (ADR-1070): before it restarts an ended builder for its pull request, the pass moves
that builder's own draft files (`LEFTOVERS`, the launcher's list: `.pr-body-*.md`,
`.pr-title-*.txt`, `.pr-report-*.md`, `.pr-summary-*.md`, `.report-*.md`, `.question-*.md`,
`.summary-*.md` at the worktree's top level) to a new folder of
`<git dir>/agk/leftovers/<session>/`, only when they are the folder's only changes, and names that
folder in the start prompt; the adapter's clean-folder check is unchanged. A new brief's start does
the same in `launch.start_with`. A hold for `the adapter failed` starts again at the next pass that
finds the folder clean (after a failure with a clean folder, at most once per hour), and a hold that
stays prints one `watchdog: owner: ...` sentence, once per hold.

Brief #1391 (SPEC-0064 build (f), ADR-0589): `claim_job` posts the supervisor's claim on a job's
item, `Started: <session> <UTC> by the supervisor (<kind>)`, for `autopilot.py jobs --claim`.

Brief #1389 (SPEC-0064 build (c), ADR-0586): a builder is a short job. An ended builder with a pull
request is `left (waits for an event)` until a verdict, correction or answer newer than its own
move, an `agk:conflict` or `agk:ci-red` label, or a first failure of its last job; then one `fix`
job starts with `launch.FIX_JOB` added to the resume prompt. A job that exits with another code
than 0, or ends with no new head, post or summary edit, fails; two in a row are `held (failed
twice)` until the head or a listed author's comment changes.

Brief #1387 (SPEC-0064 build (b), ADR-0585): `watchdog --pass` is the supervisor. A pass holds the
machine's `lock.py` lock `autopilot` (another pass holding it for 120 s starts nothing, exit 0).
Before the lease it reads the open pull requests and, within 30 minutes of its last full read,
the issues and comments changed since then; with nothing changed (the lease marker's own edits
are no change) it prints `watchdog: nothing changed; no job started` and reads no plan and no
sweep. A `STEWARD:` line of the sweep starts one steward job through `launch.py role` with
`AGK_STEWARD_START=conductor` unless a steward is open (a live record of kind `steward` or a
`claude --agent steward` process) or this machine started that one within the hour. No job starts
while the queue is empty and the plan starts nothing and no question waits (`every remaining item
waits on the owner` when the sweep has a `NEEDS-YOU:` line, else `no brief is ready and nothing
waits on AGK`), or below 200 core calls left (`the GitHub limit is low`): `watchdog: quiet:
<reason>` once, kept for `agk status`. Each pass appends one health line (`autopilot.py`).

Brief #1248 (ADR-0528): a fresh reviewer gives the gating verdict, in local mode too.

    python3 conductor.py review --pr N [--start]

With `[flow] reviewer_slots` 0 or unset it prints `review: off` and nothing changes. With 1 or more
it reads the pull request, its comments and the `Review: r<k> #<n> <head>` lines by a listed verdict
author on the one open `agk-conductor` issue, and prints one line: the head has its verdict; a slot
has it (`with r<k> since <time>`, the conductor gives no verdict until `review_minutes` pass); the
fallback is due (no reviewer verdict within `review_minutes`); no slot is free; or `review: ask
Review: r<k> #<n> <head>` for a head nobody was asked about. `--start` (local mode: `auto_start` and
`launch_adapter` set in the checkout and on the default branch, not paused, above `[flow]
min_free_memory_mb`) posts that line and calls the adapter once, with `AGK_SESSION=r<k>`,
`AGK_ROLE=reviewer`, `AGK_AGENT=architect-review`, `AGK_TIER=strongest`, `AGK_PR` and `AGK_SHA`,
and a prompt naming only the slot, the pull request and the head. With slots counted,
`check-verdict --pr N` refuses a verdict without the slot's marker lines (`agent:`, `tier:`,
`session:`) unless it ends `(conductor fallback)`, and a fallback while a slot has the head, after
its verdict, or with no `Review:` line for the head.

Brief #2444 (ADR-1019): the plan issue's tracker is one marked block of its body.

    python3 conductor.py plan-body [--write] [--since-start] | --close-complete | --why NAME FILE

`plan-body` builds the block between `<!-- agk-plan-tracker -->` and `<!-- /agk-plan-tracker -->`
of the `[flow] plan_issue` body: a heading with its UTC time, then per milestone (due-date order,
undated last, then number) `- <title>: <closed> of <total> closed; due <date>` or `no due date`,
one `  - #<brief> merged #<pr>` line per merged pull request whose `Brief: #n` names an issue of
the milestone, `  - #<n> not planned`, `  - slipped: <n> open since <due>; why: <text>` (past due
with open issues; a new one says `not stated`, the owner's text is kept word for word) and `  -
complete: ready to close`. It reads the milestones, the closed pull requests since the block's
time (every page on a first run or with `--since-start`, shown as `reads: <n>`) and the issues of
the milestones, and keeps every earlier line of the block. Without `--write` it prints the block;
`--write` edits the body only when the block changed (the time line aside), keeps the text outside
the markers byte for byte (no markers: appended after a blank line), leaves a body changed between
two reads for the next pass, folds a complete milestone's lines into a count near the 65536
character limit and writes nothing above it or with one marker edited by hand. `--close-complete`
closes each complete milestone (a person's command); `--why NAME FILE` sets that milestone's slip
reason. The supervisor's pass runs `--write` at most once an hour while it holds the lease.
`[flow] plan_issue` unset or `[personal] forge = "files"`: nothing is read, the setting named.
"""

from __future__ import annotations

import base64
import contextlib
import hashlib
import io
import json
import os
import re
import secrets
import shlex
import shutil
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import tempfile
import time
import tomllib
from collections.abc import Set as AbstractSet
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import caps
import common
import kit_root
import launch
import merge_cleared
import session
import session_plan
import steward
from common import (
    CLEARED_FULL,
    FINAL_LINE,
    NOT_FIX_LIST,
    CheckError,
    cleared_items,
    covered_fix_list,
    differs_problem,
    final_accepts,
    fix_items,
    option_pairs,
    repo_root,
    root_hint,
    utf8_output,
    verdict_problem,
)
from full_run import contained_in, covered
from reviewers import approval_shas, authors_of, spec_approvers, verdict_authors

import config

USAGE = (
    "usage: conductor.py watch [--since ISO] [--once] | conductor.py sweep | "
    "conductor.py merge-queue [--dry-run] [--max-batch N] | "
    "conductor.py rerun --pr N [--apply] | conductor.py check-verdict FILE [--pr N] "
    "[--root DIR] [--open-briefs FILE] | "
    "conductor.py lease (--show | --take NAME | --release NAME) | conductor.py over --pr N | "
    "conductor.py reprove --pr N [--apply | --record [--apply]] | "
    "conductor.py watchdog [--session NAME] [--install] [--pass] [--conductor-only] | "
    "conductor.py review --pr N [--start] | "
    "conductor.py plan-body [--write] [--since-start] | --close-complete | --why NAME FILE"
)
REPROVE_REPORT = "merge of main (light re-prove, SPEC-0050 amendment 171)"
REPROVE_WAITS = 10  # reads of the pull request for the new head after update-branch
REPROVE_PAUSE = 3  # seconds between two of those reads
TRIGGERS = ("Question:", "Report:")
# What wakes `watch` (brief #1112, ADR-0475): `TRIGGERS` and an owner's answer or approval;
# `waiting_on` keeps `TRIGGERS`.
WAKES = TRIGGERS + ("Answer:", "Maintainer answer:", "Approve:")
TELLS = ("Tell:",)  # the messages to the conductor that `watch` and `sweep` read (brief #1970)
STEWARD_LISTING = "repos/{}/issues?labels=" + steward.LABEL + "&state=open&per_page=10"
QUESTION_ID = re.compile(r"Question: (Q-\S+)")
HELD_MINUTES = 15  # a ready, green head with no verdict for this long (brief #854 answer 9)
HELD_EVERY = 300  # seconds between two held-review checks of `watch` (brief #1125 answer 1)
START_EVERY = 60  # seconds between two plan reads of `watch` (brief #1151 answer 1)
START_AGAIN = 10  # minutes before a returned `START` brief is returned again (brief #1151)
START_HOURS = 2  # a `Started: cb` or `taken:` this recent holds a brief (brief #1151 answer 1)
STARTED = ("Started: cb", "taken:")
SWEEP_LATE = 30  # minutes without a finished sweep run before `SWEEP late` (brief #836 answer 4)
SWEEP_RUNS = "repos/{}/actions/workflows/merger.yml/runs?status=completed&per_page=100"
SWEEP_EVENTS = ("schedule", "workflow_dispatch", "workflow_run")
POLL = ("conductor_poll_seconds", 60)
LATE = ("conductor_late_minutes", 30)
SILENT = ("silent_minutes", 30)
STALL_SETTING = "stall_minutes"
HANDOVER_LABEL = "agk:handover"  # route.HANDOVER (amendment 162); route imports session
ALIVE = ("Progress:", "Report:", "Question:")
STALL_CHECK_MINUTES = 15  # a failed required check with no `Progress:` for this long (brief #776)
SAYS = ("Verdict:", "Assign:", "Tell:", "Correction:", "Owner needed:", "STALL ", "Conductor ")
ESCALATE = re.compile(r"Report: .*\bescalate\b")
RED_RUN = ("failure", "timed_out")
GREEN_RUN = ("success", "neutral")
BLOCKED = re.compile(
    r"(?:Question|Report): .*(?:tool error|push\b.*\brefused|refused\b.*\bpush)", re.I
)
OVER_REPORT = re.compile(r"Report: \S+ over cap\b")
OVER_KEYS = (
    "loop-red-heads",
    "loop-file-commits",
    "wander-files",
    "counted-hours",
    "blocked-hours",
)
SQUASHED = re.compile(r"\(#(\d+)\)\s*$")  # the `(#m)` that ends a merged pull request's subject


def when(text: str) -> datetime | None:
    try:
        return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    except ValueError:
        return None


def read(endpoint: str, what: str) -> list:
    found = session.pages(endpoint)
    if found is None:
        raise CheckError(f"{what} cannot be read")
    return found


def age(since: datetime, now: datetime) -> str:
    minutes = max(0, int((now - since).total_seconds() // 60))
    return f"{minutes}m" if minutes < 60 else f"{minutes // 60}h"


# --- watch (row 1) ----------------------------------------------------------------------------


def wakes(
    comment: dict,
    approvers: AbstractSet[str],
    problem: bool = False,
    apps: AbstractSet[str] | list[str] = frozenset(),
) -> bool:
    """Whether a comment's first line wakes `watch`: a `Question:` or `Report:`; an `Answer:` or
    `Maintainer answer:` that names a `Q-` id; an `Approve:` by a spec approver (brief #1112).
    On a problem issue (brief #2418 answer 3) only a spec approver's comment, never through an
    agent app, wakes: `Auto-pilot: on`, or an answer (a first line not in `NOT_ANSWERS`)."""
    first = session.first_line(comment)
    if problem:
        import front_door  # read only here: the problem issue's own lines (SPEC-0048 rule 13)
        from reviewers import via_agent

        if session.author_of(comment) not in approvers or via_agent(comment, list(apps)):
            return False
        return first == front_door.AUTO_PILOT or (
            bool(first) and not first.startswith(front_door.NOT_ANSWERS)
        )
    if not first.startswith(WAKES):
        return False
    if first.startswith(TRIGGERS):
        return True
    if first.startswith("Approve:"):
        return session.author_of(comment) in approvers
    return bool(session.ANSWER_LINE.match(first))


READS = ["full"]  # `github_reads` of this run, set once by `watch` (brief #1314, ADR-0555)
APPS: list[str] = []  # `agent_apps` of this run, set once by `watch` (brief #2418 answer 3)


def new_lines(
    repo: str,
    since: datetime,
    approvers: AbstractSet[str] = frozenset(),
    reads: str = "",
    apps: AbstractSet[str] | list[str] = frozenset(),
) -> list[str]:
    """The waking lines of the open briefs, problem issues and pull requests since `since`. With
    `reads` delta (brief #1314, ADR-0555 decision 2) one `changed_comments` read stands for every
    issue's pages: a comment created after `since` was updated after it, so the lines are the
    same; a delta that cannot be read reads every page as before. A problem issue's comments wake
    by `wakes(problem=True)` (brief #2418 answer 3)."""
    import front_door  # read only here: the problem label (SPEC-0048 rule 3)

    briefs = session.labelled(
        read(f"repos/{repo}/issues?state=open&labels={session.LABEL}", "the open briefs"),
        session.LABEL,
    )
    problems = {
        i["number"]
        for i in session.labelled(
            read(
                f"repos/{repo}/issues?state=open&labels={front_door.LABEL}",
                "the open problem issues",
            ),
            front_door.LABEL,
        )
    }
    pulls = read(f"repos/{repo}/pulls?state=open", "the open pull requests")
    numbers = sorted(
        {i["number"] for i in briefs} | problems | {p["number"] for p in pulls}, reverse=True
    )
    delta = None
    if (reads or READS[0]) == "delta":
        delta = session.changed_comments(repo, since.timestamp())
    by_issue: dict[int, list] = {}
    for c in delta or []:
        by_issue.setdefault(session.issue_of(c), []).append(c)
    lines = []
    for number in numbers:
        comments = (
            by_issue.get(number, [])
            if delta is not None
            else read(f"repos/{repo}/issues/{number}/comments", f"the comments of #{number}")
        )
        for c in sorted(comments, key=lambda c: c.get("id") or 0):
            first = session.first_line(c)
            woke = wakes(c, approvers, number in problems, apps or APPS)
            if woke and session.moment(c.get("created_at")) > since:
                lines.append(f"{number} {first}")
    if TELL_ROOT[0] is not None:  # brief #1970 answer 2: the Tells to the conductor, same delta
        lines += tell_lines(TELL_ROOT[0], repo, since, delta)
    return lines


# --- the Tells to the conductor (brief #1970, ADR-0823) ---------------------------------------

TELL_ISSUE: dict[str, int] = {}  # the `agk-conductor` issue, read once per run of `watch`
TELL_ROOT: list = [None]  # the checkout whose conductor `watch` reads the Tells of
TELL_MARK: list = []  # (id, comment id): the inbox mark `sweep` moves after it printed


def tell_issue(repo: str) -> int | None:
    """The newest open issue labelled `agk-conductor` (as `session.conductor_issue`), read once;
    None when there is none (no Tell to read); a failed read raises, naming the list."""
    if repo not in TELL_ISSUE:
        found = session.pages(f"repos/{repo}/issues?state=open&labels={session.ASSIGN_LABEL}")
        if found is None:
            raise CheckError(f"the open issues labelled {session.ASSIGN_LABEL} cannot be read")
        numbers = [i["number"] for i in session.labelled(found, session.ASSIGN_LABEL)]
        if not numbers:
            return None
        TELL_ISSUE[repo] = max(numbers)
    return TELL_ISSUE[repo]


def tell_now() -> datetime:
    return datetime.now(UTC)


def conductor_id(root) -> str | None:
    """Answer 1: the lease name, else `AGK_SESSION` when `AGK_ROLE` is `conductor`."""
    if name := own_name(root):
        return name
    if os.environ.get("AGK_ROLE") == "conductor":
        return os.environ.get("AGK_SESSION") or None
    return None


def told(comment: dict, me: str, allowed: set[str]) -> str | None:
    """The comment's `Tell: <me> <message>` line by a listed author: a first word of `TELLS`."""
    if not session.first_line(comment).startswith(TELLS):
        return None
    return session.tell_line(comment, me, allowed)


def reply_to(repo: str) -> str:
    """The session of the live `Started: steward` marker (`steward.live_run`), else `none`."""
    try:
        listed = read(STEWARD_LISTING.format(repo), "the steward issue")
        numbers = [i["number"] for i in listed if "pull_request" not in i and "number" in i]
        if not numbers:
            return "none"
        notes = read(f"repos/{repo}/issues/{max(numbers)}/comments", "the steward notes")
    except CheckError:
        return "none"
    found = steward.live_run(notes, tell_now())
    return found[0] if found else "none"


def signed(comment: dict) -> bool:
    lines = str(comment.get("body") or "").splitlines()
    return any(x.strip() == STEWARD_WHO for x in lines)  # the steward's own, never `Who: AGK`


def tell_lines(root, repo: str, since: datetime | None = None, delta: list | None = None) -> list:
    """The one reader of the Tells to the conductor's id by a listed author (answer 8). With
    `since` (`watch`, answer 2): `<issue> Tell: <id> <message>` for each created after it, from
    `delta` when given, else one `since` GET; silent when nothing can be read. Without (`sweep`,
    answer 3): `TELL <comment id> reply-to <session>: <line>` for each unread one, oldest first;
    `sweep` moves the inbox mark only after it printed them (`tell_mark`). `reply-to` names the
    live steward only for a Tell signed `Who: AGK steward`; any other names none (Q-CT-1). A
    name, author or read problem is one `TELL:` line."""
    root = Path(root)
    if common.personal_table(root) is not None:
        return []  # answer 5: personal mode has no agk-conductor issue
    try:
        issue = tell_issue(repo)
    except CheckError as exc:
        return [] if since is not None else [f"TELL: {exc}"]
    if issue is None:
        return []  # no agk-conductor issue: no Tell to read
    me = conductor_id(root)
    allowed = {
        a.lstrip("@").lower()
        for a in session.counted_authors(session.verdict_authors(root), None) or []
    }
    if since is not None:
        if not me or not allowed:
            return []
        try:
            comments = (
                [c for c in delta if session.issue_of(c) == issue]
                if delta is not None
                else read(
                    f"repos/{repo}/issues/{issue}/comments?since={since.strftime(TIME)}",
                    f"the comments of #{issue}",
                )
            )
        except CheckError:
            return []
        return [
            f"{issue} {line}"
            for c in sorted(comments, key=lambda c: c.get("id") or 0)
            if session.moment(c.get("created_at")) > since and (line := told(c, me, allowed))
        ]
    if not me:
        return ["TELL: no conductor name (lease)"]
    if not allowed:
        return ["TELL: no listed author (verdict_authors)"]
    try:
        unread = session.unread_comments(root, me)
        found = [(c, x) for c, _ in unread if (x := told(c, me, allowed))]
    except CheckError as exc:
        return [f"TELL: {str(exc).removeprefix('tell: ')}"]
    if found:
        TELL_MARK[:] = [(me, found[-1][0].get("id", 0))]
    steward_run = reply_to(repo) if any(signed(c) for c, _ in found) else "none"
    return [
        f"TELL {c.get('id', 0)} reply-to {steward_run if signed(c) else 'none'}: {line}"
        for c, line in found
    ]


def tell_mark(root) -> None:
    """Move the inbox mark past the Tells `sweep` printed (fix list item 1: never before)."""
    for me, cid in TELL_MARK:
        session.move_mark(root, me, cid)
    TELL_MARK.clear()


def renew_lease(root) -> int:
    """Renew this checkout's lease, if it took one; nonzero when another name holds it."""
    name = own_name(root)
    if name is None or plan_issue(root) is None:
        return 0
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = lease(root, "--take", name, takeover=False)
    if code:
        print(out.getvalue().strip(), flush=True)
    return code


def cleared_open(repo: str, authors: list[str]) -> bool:
    """True when an open, non-draft pull request's latest verdict by one of AUTHORS, the trusted
    verdict authors (brief #1709), clears its current head; no author clears nothing."""
    for pull in read(f"repos/{repo}/pulls?state=open", "the open pull requests"):
        if pull.get("draft") is not False:
            continue
        comments = read(f"repos/{repo}/issues/{pull['number']}/comments", "the comments")
        if merge_cleared.judge(comments, str(pull["head"]["sha"]), authors)[0] == "cleared":
            return True
    return False


def sweep_late(root, repo: str) -> list[str]:
    """`SWEEP late <m> min` when no sweep run finished in the last 30 minutes and a cleared pull
    request is open (brief #836 answer 4), by the sweep's own gate; a failed read is silent."""
    try:
        merge_cleared.github_mode(merge_cleared.default_ref(root)[1])
        found = read_one(SWEEP_RUNS.format(repo), "the sweep runs").get("workflow_runs")
        ended = [
            when(str(r.get("updated_at")))
            for r in (found if isinstance(found, list) else [])
            if r.get("event") in SWEEP_EVENTS
            and r.get("conclusion") not in ("cancelled", "skipped")
        ]
        newest = max((t for t in ended if t), default=None)
        now = datetime.now(UTC)
        minutes = SWEEP_LATE if newest is None else int((now - newest).total_seconds() // 60)
        if minutes < SWEEP_LATE or not cleared_open(repo, merge_cleared.trusted_at(root)):
            return []
    except (merge_cleared.Nothing, merge_cleared.Unreadable, CheckError, OSError):
        return []
    return [f"SWEEP late {minutes} min"]


def watch(root, since: datetime, once: bool) -> int:
    TELL_ROOT[0] = root  # `new_lines` reads the Tells of this checkout's conductor (brief #1970)
    try:
        return watch_loop(root, since, once)
    finally:
        TELL_ROOT[0] = None
        TELL_ISSUE.clear()


def watch_loop(root, since: datetime, once: bool) -> int:
    repo = session.repo_name(root)
    interval = session.flow_int(root, POLL[0], POLL[1], 0)
    READS[0] = session.github_reads(root)
    APPS[:] = common.agent_apps(Path(root))  # brief #2418 answer 3: a problem issue's app rule
    print(f"reads: {READS[0]}", file=sys.stderr, flush=True)  # once (brief #1314 answer 5)
    started = time.monotonic()
    renewed: float | None = None
    while True:
        lines: list[str] = []
        try:
            if renewed is None or time.monotonic() - renewed >= RENEW_EVERY:
                if code := renew_lease(root):
                    return code
                renewed = time.monotonic()
            approvers = {a.lstrip("@").lower() for a in spec_approvers(Path(root))}
            lines = new_lines(repo, since, approvers) + green_lines(root, repo, since)
            lines = lines or held_lines(root, repo)
            lines = lines + start_lines(root, repo)  # with every return (brief #1179, ADR-0500)
        except CheckError as exc:
            if once:
                raise
            print(f"error: {exc}; retrying", file=sys.stderr, flush=True)
        if lines or once or time.monotonic() - started + interval >= WATCH_BOUND:
            ticked = not lines and not once
            said = lines or ["tick" if ticked else "nothing new"]
            said += stall_report(root, repo) if ticked else []
            print("\n".join(said + sweep_late(root, repo)))
            return 0
        time.sleep(interval)


def held_mark(root) -> Path | None:
    """The file of the git directory that holds the held-review marks of `watch` (never tracked)."""
    try:
        found = lease_mark(root)
    except OSError:
        return None
    return found.with_name("held") if found else None


def held_lines(root, repo: str) -> list[str]:
    """The `HELD VERDICT #<n>` lines of the open, ready pull requests (brief #1125, ADR-0482), read
    at most once per HELD_EVERY; one pull request is returned again only after HELD_MINUTES."""
    mark, now = held_mark(root), datetime.now(UTC)
    if mark is None:  # no checkout to keep the marks in: no check, so reads stay few
        return []
    try:
        marks = json.loads(mark.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        marks = {}
    marks = marks if isinstance(marks, dict) else {}
    checked = when(str(marks.get("checked")))
    if checked is not None and now - checked < timedelta(seconds=HELD_EVERY):
        return []
    found = marks.get("said")
    said: dict = found if isinstance(found, dict) else {}
    keep = {"checked": stamp_of(now), "said": said}
    write_held(mark, keep)
    authors = verdict_authors(root)
    pulls = read(f"repos/{repo}/pulls?state=open", "the open pull requests")
    lines: list[str] = []
    held: dict = {}
    for pull in sorted(pulls, key=lambda p: p["number"]):
        line = None if pull.get("draft") else held_verdict_line(root, repo, pull, authors, now)
        if line is None:
            continue
        number = str(pull["number"])
        before = when(str(said.get(number)))
        if before is not None and now - before < timedelta(minutes=HELD_MINUTES):
            held[number] = said[number]
            continue
        held[number] = stamp_of(now)
        lines.append(line)
    write_held(mark, {"checked": keep["checked"], "said": held})
    return lines


def write_held(mark: Path, marks: dict | list) -> None:
    with contextlib.suppress(OSError):  # an unwritten mark only makes the next check come sooner
        mark.parent.mkdir(parents=True, exist_ok=True)
        mark.write_text(json.dumps(marks, sort_keys=True), encoding="utf-8")


def start_mark(root) -> Path | None:
    """The file of the git directory that holds the start marks of `watch` (never tracked)."""
    try:
        found = lease_mark(root)
    except OSError:
        return None
    return found.with_name("starts") if found else None


def started(repo: str, number: int, now: datetime) -> bool:
    """Whether a `Started: cb` or `taken:` comment on the brief is newer than START_HOURS."""
    comments = read(f"repos/{repo}/issues/{number}/comments", f"the comments of #{number}")
    edge = now - timedelta(hours=START_HOURS)
    return any(
        session.first_line(c).startswith(STARTED) and session.moment(c.get("created_at")) > edge
        for c in comments
    )


def start_lines(root, repo: str, now: datetime | None = None) -> list[str]:
    """The `START #<brief>[ build (<x>)] <kind>` lines (brief #1151, ADR-0489): one per `Assign`
    row of the plan whose brief nobody started, a red-branch brief first as `START #<brief> red`,
    read at most once per START_EVERY; one brief is returned again only after START_AGAIN. `watch`
    adds them to every return and `sweep` prints them last (brief #1179, ADR-0500)."""
    now = now or datetime.now(UTC)
    mark = start_mark(root)
    if mark is None or session.builder_start(root) != "assign":
        return []  # no checkout to keep the marks in, or a conductor that assigns nothing
    try:
        marks = json.loads(mark.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        marks = {}
    marks = marks if isinstance(marks, dict) else {}
    checked = when(str(marks.get("checked")))
    if checked is not None and now - checked < timedelta(seconds=START_EVERY):
        return []
    found = marks.get("said")
    said: dict = found if isinstance(found, dict) else {}
    keep = {"checked": stamp_of(now), "said": said}
    write_held(mark, keep)
    try:
        rows = session_plan.build(root).get("assign") or []
    except CheckError:
        return []  # tried again after START_EVERY
    red = [r for r in rows if r.get("title") == session.RED_TITLE]
    lines: list[str] = []
    kept: dict = {}
    for r in red + [r for r in rows if r not in red]:
        build = f" build ({r['build']})" if r.get("build") else ""
        key = f"{r['brief']} ({r['build']})" if build else str(r["brief"])
        before = when(str(said.get(key)))
        if before is not None and now - before < timedelta(minutes=START_AGAIN):
            kept[key] = said[key]
            continue
        if started(repo, r["brief"], now):
            continue
        kept[key] = stamp_of(now)
        lines.append(f"START #{r['brief']}{build} {'red' if r in red else r.get('kind')}")
    write_held(mark, {"checked": keep["checked"], "said": kept})
    return lines


# --- ticks and stalls (brief #776 build (c), ADR-0402) ----------------------------------------


def minutes_since(moment: datetime, now: datetime) -> int:
    return max(0, int((now - moment).total_seconds() // 60))


def failed_checks(root, repo: str, head: str) -> list[dict]:
    """The required check runs of a head that failed, by the router's own `judged`; none when
    they cannot be read, since unknown is never a stall."""
    from route import FAILED_RUN, judged  # route imports session

    found = session.gh(f"repos/{repo}/commits/{head}/check-runs?per_page=100")
    checks = found.get("check_runs") if isinstance(found, dict) else None
    if not isinstance(checks, list):
        return []
    runs, _, _ = judged(checks, [], session.required_checks(root), wait=False)
    return [r for r in runs if r.get("conclusion") in FAILED_RUN]


def taker(root, repo: str, brief: int, pulls: list) -> str:
    """The session of the newest live take of a brief, `unknown` without one."""
    comments = session.pages(f"repos/{repo}/issues/{brief}/comments") or []
    hours = session.flow_int(root, "claim_hours", session.CLAIM_HOURS, 5)
    takes = session.live_takes(comments, brief, pulls, hours)
    return max(takes, key=lambda t: t[:2])[2] if takes else "unknown"


def stall_line(root, repo: str, pull: dict, pulls: list, limit: int, now) -> str | None:
    """The `STALL` line of a builder's draft, else None: a failed required check with no
    `Progress:` for 15 minutes, or no push and no builder comment for `stall_minutes`. A draft
    whose newest comment is a `Question:` waits for its answer; a head that cannot be read is
    never a stall."""
    brief = session.brief_number(pull)
    if not pull.get("draft") or brief is None:
        return None
    number, head = pull["number"], str(pull["head"]["sha"])
    comments = read(f"repos/{repo}/issues/{number}/comments", f"the comments of #{number}")
    ordered = sorted(comments, key=lambda c: c.get("id") or 0)
    if ordered and session.first_line(ordered[-1]).startswith("Question:"):
        return None
    commit = session.gh(f"repos/{repo}/commits/{head}")
    detail = commit.get("commit") if isinstance(commit, dict) else None
    pushed = when(str(((detail or {}).get("committer") or {}).get("date")))
    if pushed is None:
        return None
    alive = [c for c in ordered if session.first_line(c).startswith(ALIVE)]
    moments = [session.moment(c.get("created_at")) for c in alive]
    progress = [
        session.moment(c.get("created_at"))
        for c in alive
        if session.first_line(c).startswith("Progress:")
    ]
    failed = failed_checks(root, repo, head)
    if failed and minutes_since(max([pushed, *progress]), now) >= STALL_CHECK_MINUTES:
        return f"STALL #{number}: failed check {sorted(str(r.get('name')) for r in failed)[0]}"
    last = max([pushed, *moments])
    idle = minutes_since(last, now)
    if idle < limit:
        return None
    asked = any(
        session.first_line(c).startswith("Owner needed:")
        and session.moment(c.get("created_at")) >= last
        for c in ordered
    )
    note = " (owner needed posted)" if asked else ""
    return f"STALL #{number} {idle}m: restart {taker(root, repo, brief, pulls)}{note}"


def stall_lines(root, repo: str, pulls: list, now: datetime) -> list[str]:
    limit = session.flow_int(root, STALL_SETTING, session_plan.STALL_MINUTES, 4)
    found = (stall_line(root, repo, p, pulls, limit, now) for p in pulls)
    return [x for x in found if x]


def review_or_start_due(root, repo: str, authors: list[str]) -> bool:
    """Whether a ready pull request has no verdict on its head, or the plan has work to hand
    out. A plan or a pull request that cannot be read says nothing is due."""
    try:
        for pull in read(f"repos/{repo}/pulls?state=open", "the open pull requests"):
            if pull.get("draft"):
                continue
            number, head = pull["number"], str(pull["head"]["sha"])
            comments = read(f"repos/{repo}/issues/{number}/comments", f"the comments of #{number}")
            me = str((pull.get("user") or {}).get("login") or "").lower()
            ready = [
                c
                for c in comments
                if session.author_of(c) == me and session.first_line(c).startswith("Report:")
            ]
            newest = max(ready, key=lambda c: c.get("id") or 0, default=None)
            counted = session.counted_authors(authors, me)
            if (
                newest is not None
                and session_plan.WAITING_REPORT.match(session.first_line(newest))
                and session.verdict_line(comments, 0, head, counted) is None
            ):
                return True
        plan = session_plan.build(root)
    except CheckError:
        return False
    return bool(plan["start"] or plan.get("assign"))


def lease_stall(root, repo: str, comments: list, authors: list[str], now) -> tuple[str, int] | None:
    """(holder, minutes) when the lease's holder has said nothing for `stall_minutes`, counted
    from the later of its take and its last conductor comment, with a review or a start due."""
    holder, found = lease_holder(comments, authors, now), lease_comment(comments, authors)
    if holder is None or found is None:
        return None
    floor = when(found[1].group(4) or found[1].group(2))
    if floor is None:
        return None
    spoken = session.pages(f"repos/{repo}/issues/comments?since={stamp_of(floor)}")
    if spoken is None:
        return None
    listed = {a.lstrip("@").lower() for a in authors}
    times = [
        session.moment(c.get("created_at"))
        for c in spoken
        if session.author_of(c) in listed and session.first_line(c).startswith(SAYS)
    ]
    minutes = minutes_since(max([floor, *times]), now)
    limit = session.flow_int(root, STALL_SETTING, session_plan.STALL_MINUTES, 4)
    if minutes < limit or not review_or_start_due(root, repo, authors):
        return None
    return holder[0], minutes


def conductor_stall(root, repo: str, now: datetime) -> list[str]:
    issue = plan_issue(root)
    if issue is None:
        return []
    found = lease_stall(root, repo, plan_comments(repo, issue), verdict_authors(root), now)
    return [f"STALL conductor {found[0]} {found[1]} min"] if found else []


def stall_report(root, repo: str) -> list[str]:
    """The `STALL` lines of a tick or a sweep; what cannot be read adds none."""
    now, lines = datetime.now(UTC), []
    try:
        pulls = read(f"repos/{repo}/pulls?state=open", "the open pull requests")
        lines += stall_lines(root, repo, sorted(pulls, key=lambda p: p["number"]), now)
    except CheckError as exc:
        print(f"error: {exc}", file=sys.stderr, flush=True)
    try:
        lines += conductor_stall(root, repo, now)
    except CheckError as exc:
        print(f"error: {exc}", file=sys.stderr, flush=True)
    return lines


def green_lines(root, repo: str, since: datetime) -> list[str]:
    """One `MAIN GREEN` line per red-branch issue closed since the watch began, naming the open
    pull requests whose every failed required check finished while it was open, and `MAIN GREEN
    after #<n>` alone when none did, which still ends the watch; a read that fails is no event."""
    closed = session.pages(f"repos/{repo}/issues?state=closed&since={stamp_of(since)}") or []
    red = [
        i
        for i in closed
        if i.get("closed_at") and session.is_red(i) and session.moment(i["closed_at"]) > since
    ]
    pulls = (session.pages(f"repos/{repo}/pulls?state=open") or []) if red else []
    lines = []
    for issue in red:
        opened, shut = session.moment(issue.get("created_at")), session.moment(issue["closed_at"])
        named_pulls = []
        for pull in sorted(pulls, key=lambda p: p["number"]):
            failed = failed_checks(root, repo, str(pull["head"]["sha"]))
            ended = [when(str(r.get("completed_at"))) for r in failed]
            if failed and all(e is not None and opened <= e <= shut for e in ended):
                brief = session.brief_number(pull)
                who = taker(root, repo, brief, pulls) if brief is not None else "unknown"
                named_pulls.append(f"#{pull['number']} ({who})")
        names = " ".join(named_pulls)
        tail = f": merge of main {names}" if named_pulls else ""
        lines.append(f"MAIN GREEN after #{issue['number']}{tail}")
    return lines


# --- sweep (row 13) ---------------------------------------------------------------------------


def waiting_on(comments: list, allowed: set[str]) -> dict | None:
    """The newest `Question:` or `Report:` after the last comment by a listed verdict author."""

    def order(c: dict) -> tuple[str, int]:
        return str(c.get("created_at") or ""), c.get("id") or 0

    floor = max((order(c) for c in comments if session.author_of(c) in allowed), default=("", 0))
    asked = [
        c
        for c in comments
        if order(c) > floor
        and session.author_of(c) not in allowed
        and session.first_line(c).startswith(TRIGGERS)
    ]
    return max(asked, key=order, default=None)


def verdict_state(pull: dict, comments: list, authors: list[str], approvers: list[str]) -> str:
    head = str(pull["head"]["sha"])
    counted = session.counted_authors(authors, (pull.get("user") or {}).get("login"))
    mark = session.last_verdict(comments, counted)
    match = session.HEAD_VERDICT.fullmatch(session.first_line(mark)) if mark else None
    if not match:
        return "ready: no verdict"
    kind, sha = match.group(1), match.group(2) or ""
    on_head = bool(sha) and head.startswith(sha)
    if kind == "cleared" and not on_head:
        return "cleared, head moved"
    if not on_head:
        return "ready: no verdict"
    if kind == "cleared" and merge_cleared.unapproved(pull, comments, head, approvers):
        asked = sorted(set(merge_cleared.APPROVAL.findall(str(pull.get("body") or ""))))
        approved = approval_shas(comments, [], approvers) if asked else {}
        missing = [s for s in asked if not any(head.startswith(x) for x in approved.get(s, []))]
        return f"waiting: Approve {', '.join(missing) or 'label'} at {head[:7]}"
    return f"{kind} on {head[:7]}"


def pull_line(root, repo: str, pull: dict, authors, approvers, late: int, now) -> str:
    number, head = pull["number"], str(pull["head"]["sha"])
    comments = read(f"repos/{repo}/issues/{number}/comments", f"the comments of #{number}")
    waiting = waiting_on(comments, {a.lower() for a in authors})
    question = waiting if waiting and session.first_line(waiting).startswith("Question:") else None
    if question:
        found = QUESTION_ID.match(session.first_line(question))
        since = session.moment(question.get("created_at"))
        state = f"blocked: Question {found.group(1) if found else '?'} unanswered"
        text = f"{state} {age(since, now)}"
    else:
        if pull.get("draft"):
            state = "draft"
        else:
            checks, _ = session.check_state(repo, root, head)
            state = {"red": "red", "running": "checks pending"}.get(checks) or verdict_state(
                pull, comments, authors, approvers
            )
        text = f"{state} {age(session.moment(pull.get('created_at')), now)}"
    if waiting and (now - session.moment(waiting.get("created_at"))).total_seconds() > late * 60:
        text += " LATE"
    return f"#{number} {head[:7]} {text}"


def handover_line(repo: str, pull: dict, now, step: str | None = None) -> str:
    """`HANDOVER #<pr> <minutes>m` from the newest handing-over `Report:` of the pull request's
    author, or `unknown` (amendment 162 item 4); the label is the router's, never recounted. With
    STEP (`<file> #<m>` of a full `re-prove:` line, `reprove_steps`), it ends ` re-prove <step>`
    (brief #1740 answer 3, ADR-0725)."""
    from route import handover_reason  # route imports session

    number = pull["number"]
    comments = read(f"repos/{repo}/issues/{number}/comments", f"the comments of #{number}")
    me = str((pull.get("user") or {}).get("login") or "").lower()
    said = [
        session.moment(c.get("created_at"))
        for c in comments
        if session.author_of(c) == me and handover_reason(session.first_line(c)) is not None
    ]
    when = max((t for t in said if t is not None), default=None)
    minutes = f"{max(0, int((now - when).total_seconds() // 60))}m" if when else "unknown"
    return f"HANDOVER #{number} {minutes}" + (f" re-prove {step}" if step else "")


REPROVE_LINE = re.compile(r"re-prove: #(\d+) (\S+) \(changed by #(\d+)\)$")  # a full one


def reprove_steps(lines: list[str]) -> dict[int, str]:
    """{pull request: `<file> #<m>`} of the full `re-prove:` lines of `proof_lines`; a light or an
    unknown one names no step (brief #1740 answer 3)."""
    found = (REPROVE_LINE.match(line) for line in lines)
    return {int(m.group(1)): f"{m.group(2)} #{m.group(3)}" for m in found if m}


def held_verdict_line(root, repo: str, pull: dict, authors, now) -> str | None:
    """`HELD VERDICT #<n>` when a ready head waits with no verdict (brief #854 answer 9): the newest
    `Report:` of the pull request's author says ready, its checks are green, no verdict names the
    head, and that report and the conductor's last comment are older than HELD_MINUTES."""
    if pull.get("draft"):
        return None
    number, head = pull["number"], str(pull["head"]["sha"])
    comments = read(f"repos/{repo}/issues/{number}/comments", f"the comments of #{number}")
    me = str((pull.get("user") or {}).get("login") or "").lower()
    reports = [
        c
        for c in comments
        if session.author_of(c) == me and session.first_line(c).startswith("Report:")
    ]
    newest = max(reports, key=lambda c: c.get("id") or 0, default=None)
    if newest is None or not session_plan.WAITING_REPORT.match(session.first_line(newest)):
        return None
    if session.verdict_line(comments, 0, head, session.counted_authors(authors, me)) is not None:
        return None
    allowed = {a.lstrip("@").lower() for a in authors}
    spoken = [newest] + [
        c
        for c in comments
        if session.author_of(c) in allowed and not session.first_line(c).startswith(ALIVE)
    ]
    if any(
        now - session.moment(c.get("created_at")) <= timedelta(minutes=HELD_MINUTES) for c in spoken
    ):
        return None
    if session.check_state(repo, root, head)[0] != "green":
        return None
    return f"HELD VERDICT #{number}"


def named(pull: dict, number: int) -> bool:
    ref = str((pull.get("head") or {}).get("ref") or "")
    return session.brief_number(pull) == number or ref == f"claude/brief-{number}"


def silent_line(root, repo: str, issue: dict, pulls: list, every, wait: int, now) -> str | None:
    """Brief #669: the SILENT line of a taken brief whose builder left no trace, else None."""
    number = issue["number"]
    comments = read(f"repos/{repo}/issues/{number}/comments", f"the comments of #{number}")
    hours = session.flow_int(root, "claim_hours", session.CLAIM_HOURS, 5)
    takes = session.live_takes(comments, number, pulls, hours)
    if not takes:
        return None
    when, cid, who = max(takes, key=lambda t: t[:2])[:3]
    minutes = int((now - when).total_seconds() // 60)
    if minutes <= wait or any(ESCALATE.match(session.first_line(c)) for c in comments):
        return None
    if any(
        (session.moment(c.get("created_at")), c.get("id") or 0) > (when, cid)
        and session.first_line(c).startswith(ALIVE)
        for c in comments
    ):
        return None
    if any(named(p, number) for p in pulls):
        return None
    branch = f"claude/brief-{number}"
    refs = read(f"repos/{repo}/git/matching-refs/heads/{branch}", f"the branch of #{number}")
    if any(r.get("ref") == f"refs/heads/{branch}" for r in refs if isinstance(r, dict)):
        return None
    if any(named(p, number) and session.moment(p.get("created_at")) >= when for p in every()):
        return None
    return f"SILENT {number} {who} {minutes}; re-fire: Session name: {who}. Item: brief #{number}."


def branch_line(root, repo: str, branch: str) -> str:
    """`<branch>: <state> at <sha7>` of the default branch's head, from the newest run of each
    check of `required_checks` (brief #736): `failure` when one failed, `pending` while one has not
    finished, `success` when all that reported passed, `no run` when none reported. The runs are
    judged by the router's own `judged` with no wait for a name that never runs on the branch; a
    run of another workflow (a skipped `agk-route`) never sets it."""
    from route import FAILED_RUN, FAILED_STATUS, judged, listing  # route imports session

    info = session.gh(f"repos/{repo}/branches/{branch}")
    commit = info.get("commit") if isinstance(info, dict) else None
    head = str(commit.get("sha") or "") if isinstance(commit, dict) else ""
    if not head:
        raise CheckError("the head of the default branch cannot be read")
    checks = listing(f"repos/{repo}/commits/{head}/check-runs", "check_runs")
    status = session.gh(f"repos/{repo}/commits/{head}/status")
    if checks is None or not isinstance(status, dict):
        raise CheckError("the checks of the default branch cannot be read")
    runs, statuses, _ = judged(
        checks, status.get("statuses") or [], session.required_checks(root), wait=False
    )
    runs = [r for r in runs if r.get("conclusion") != "skipped"]  # a skipped run reported nothing
    if not runs and not statuses:
        state = "no run"
    elif any(r.get("conclusion") in FAILED_RUN for r in runs) or any(
        s.get("state") in FAILED_STATUS for s in statuses
    ):
        state = "failure"
    elif any(r.get("status") != "completed" for r in runs) or any(
        s.get("state") == "pending" for s in statuses
    ):
        state = "pending"
    else:
        state = "success"
    return f"{branch}: {state} at {head[:7]}"


def paths_of(files: list) -> set[str]:
    """The paths a list of changed files names: each file, and a renamed file's old name."""
    found: set[str] = set()
    for item in files:
        if isinstance(item, dict):
            found.add(str(item.get("filename")))
            if item.get("status") == "renamed" and item.get("previous_filename"):
                found.add(str(item["previous_filename"]))
    return found


def changed_by(repo: str, branch: str, path: str, compare: dict) -> int | None:
    """The earliest merged pull request of the default branch after the merge base that changed
    PATH: the oldest commit of the compare that `commits?path=` lists, numbered by its subject's
    `(#m)` or by `commits/<sha>/pulls`; None when it cannot be read or named."""
    since = ((compare.get("merge_base_commit") or {}).get("commit") or {}).get("committer") or {}
    query = f"sha={quote(branch)}&path={quote(path)}"
    if since.get("date"):
        query += f"&since={quote(str(since['date']))}"
    touched = session.pages(f"repos/{repo}/commits?{query}")
    if touched is None:
        return None
    shas = {str(c.get("sha")) for c in touched if isinstance(c, dict)}
    for commit in compare.get("commits") or []:
        sha = str(commit.get("sha"))
        if sha not in shas:
            continue
        subject = str((commit.get("commit") or {}).get("message") or "").partition("\n")[0]
        if found := SQUASHED.search(subject):
            return int(found.group(1))
        pulls = session.gh(f"repos/{repo}/commits/{sha}/pulls")
        merged = [p for p in pulls or [] if isinstance(p, dict) and p.get("merged_at")]
        return int(merged[0]["number"]) if merged else None
    return None


def proof_lines(root, repo: str, pulls: list, branch: str) -> list[str]:
    """SPEC-0050 rule 5 (brief #755): `overlap:`, `re-prove:` and `BEHIND` lines of the open builder
    pull requests, from `GET pulls/N/files` and one `GET compare/<head>...<branch>` each. An
    `overlap:` leaves out the files of the table of rule 3 (amendment 141 item 8)."""
    shared = session_plan.exempt(root)
    indexes = set(session_plan.shared_indexes(root))
    mine: dict[int, set[str]] = {}
    brief: dict[int, int] = {}
    reprove: list[str] = []
    behind: list[str] = []
    for pull in sorted(pulls, key=lambda p: p["number"]):
        number = session.brief_number(pull)
        if number is None:
            continue
        n, head = pull["number"], str(pull["head"]["sha"])
        files = session.pages(f"repos/{repo}/pulls/{n}/files")
        compare = session.gh(f"repos/{repo}/compare/{head}...{branch}")
        if files is None or not isinstance(compare, dict):
            reprove.append(f"re-prove: #{n} unknown (cannot be read)")
            continue
        mine[n], brief[n] = paths_of(files), number
        both = sorted(mine[n] & paths_of(compare.get("files") or []))
        if both:
            by = changed_by(repo, branch, both[0], compare)
            light = " light" if all(p in indexes for p in both) else ""  # amendment 171
            reprove.append(
                f"re-prove: #{n} {both[0]} (changed by #{by}){light}"
                if by
                else f"re-prove: #{n} unknown (cannot be read)"
            )
        ahead = compare.get("ahead_by")
        if isinstance(ahead, int) and not isinstance(ahead, bool) and ahead > 0:
            behind.append(f"BEHIND #{n} {ahead}")
    overlap = []
    for a in sorted(mine):
        for b in sorted(x for x in mine if x > a and brief[x] != brief[a]):
            both = sorted(p for p in mine[a] & mine[b] if not any(r.fullmatch(p) for r in shared))
            if both:
                overlap.append(f"overlap: #{a} #{b} {both[0]}")
    return overlap + reprove + behind


# --- the owner's waits (brief #1282, ADR-0543) --------------------------------------------------


def parked_mark(root) -> Path | None:
    """The file of the git directory that holds the parks `sweep` has listed (never tracked)."""
    try:
        found = lease_mark(root)
    except OSError:
        return None
    return found.with_name("parked") if found else None


# Each label that means a wait on the owner, and what `sweep` says of it on every pass (#2644).
OWNER_WAITING = {
    "agk:parked": "parked by a person",  # its own park names the item instead
    "agk:question": "waits for an answer",
    "agk:approve": "waits for an approval",
    "agk:owner-merge": "waits for the owner's merge",
}


def owner_wait_line(pull: dict, comments: list) -> str | None:
    """`NEEDS-YOU: pull request #<n> <what>` for an open pull request whose label shows a wait on
    the owner, else None (brief #2644, ADR-1074): `waits for <key>` for the unanswered park of
    `session.own_park`, `parked by a person` for `agk:parked` with no `Parked-by:`, and the words
    of `OWNER_WAITING` for any other label. A park with a newer `Unparked-by:` says nothing."""
    names = session.labels_of(pull)
    if "agk:parked" in names:
        if own := session.own_park(comments):
            return f"NEEDS-YOU: pull request #{pull['number']} waits for {own[0]}"
        if any(session.PARKED_BY.match(session.first_line(c)) for c in comments):
            names = names - {"agk:parked"}  # answered: only another label still waits
    what = next((words for label, words in OWNER_WAITING.items() if label in names), None)
    return f"NEEDS-YOU: pull request #{pull['number']} {what}" if what else None


def owner_lines(
    root, repo: str, pulls: list, settings: dict, authors, approvers, now, kept=None, waiting=None
) -> list:
    """The owner-wait lines of `sweep` (brief #1282 answers 3 and 4): it parks each open pull
    request whose owner wait has passed (`session.park_pull`) and unparks each one this rule parked
    once the owner answered (`session.unpark_pull`), then prints `PARKED #<n> <key>` once per park,
    by its `Parked-by:` comment, and `UNPARKED #<n> <key>; run: ... resume --pr <n>`. WAITING, when
    given, gets the `owner_wait_line` of each pull request that still waits (brief #2644)."""
    listed = {a.lstrip("@").lower() for a in authors or []}
    answerers = listed | {a.lstrip("@").lower() for a in approvers or []}
    mark = parked_mark(root)
    try:
        said = json.loads(mark.read_text(encoding="utf-8")) if mark else []
    except (OSError, ValueError):
        said = []
    said = [x for x in said if isinstance(x, int)] if isinstance(said, list) else []
    parks: list[str] = []
    unparks: list[str] = []
    listed_now: list[int] = []
    for pull in sorted(pulls, key=lambda p: p["number"]):
        number = pull["number"]
        comments = read(f"repos/{repo}/issues/{number}/comments", f"the comments of #{number}")
        if kept is not None:
            kept[number] = comments  # read once: the steward's start reads them too (#1322)
        found = session.owner_apply(
            repo, number, settings, listed, answerers, now, seen=(pull, comments),
            carried=session.carried_check(root),
        )  # fmt: skip  # brief #1534 answer 1: decided on a fresh read; #1616 answer 2
        if found and found[0] != "park":
            unparks.append(unparked_line(number, found[1]))
            continue
        if found:
            comments = read(f"repos/{repo}/issues/{number}/comments", f"the comments of #{number}")
            pull = {**pull, "labels": [*(pull.get("labels") or []), {"name": "agk:parked"}]}
        own = session.own_park(comments) if "agk:parked" in session.labels_of(pull) else None
        if own is not None:
            cid = int(own[1].get("id") or 0)
            listed_now.append(cid)
            if cid not in said:
                parks.append(f"PARKED #{number} {own[0]}")
        if waiting is not None and (line := owner_wait_line(pull, comments)):
            waiting.append(line)
    if mark is not None:
        write_held(mark, sorted(set(listed_now)))
    return unparks + parks


def unparked_line(number: int, key: str) -> str:
    return f"UNPARKED #{number} {key}; run: python3 scripts/agk/session.py resume --pr {number}"


def owner_pass(root, repo: str, now: datetime) -> list[str]:
    """The supervisor's owner step (brief #1534 answer 6), run while a job still runs: nothing
    when nothing changed since the last full read, in personal mode or on a member's machine;
    else `session.owner_apply` on each open pull request whose label shows a wait on the owner
    (`OWNER_WAITING`), from the pulls page `change_reads` already read. It moves no read mark."""
    if common.personal_table(Path(root)) is not None:
        return []
    quiet, _ = change_reads(root, repo, pass_state(root), now)
    if quiet or refused_here(root):
        return []
    pulls = session.pages(f"repos/{repo}/pulls?state=open") or []
    try:
        settings = session.owner_wait_settings(Path(root))
    except CheckError:
        return []
    listed = {a.lstrip("@").lower() for a in verdict_authors(root) or []}
    answerers = listed | {a.lstrip("@").lower() for a in spec_approvers(root) or []}
    lines = []
    for pull in sorted(pulls, key=lambda p: p.get("number", 0)):
        number = pull.get("number")
        if not session.labels_of(pull) & OWNER_WAITING.keys() or not isinstance(number, int):
            continue
        found = session.owner_apply(repo, number, settings, listed, answerers, now,
                                    carried=session.carried_check(root))  # fmt: skip
        if found:
            park = found[0] == "park"
            lines.append(
                f"PARKED #{number} {found[1]}" if park else unparked_line(number, found[1])
            )
    return lines


STEWARD_PASS = timedelta(minutes=25)  # one conductor pass: its wake-up timer is at most 25 minutes
STEWARD_WHO = "Who: AGK steward"


def waiting_questions(comments: list, answerers: set[str]) -> list[tuple[str, int]]:
    """(Q id, comment id) of each `Question: Q-...` with no `Answer:`, `Maintainer answer:` or
    `Correction:` by an answerer after it that names its Q id or names none, and no steward post
    (one ending `Who: AGK steward`) after it: the steward has taken it (SPEC-0059 rule 2)."""
    open_items: dict[str, int] = {}
    for c in session.in_order(comments):
        line, body = session.first_line(c), str(c.get("body") or "")
        if line.startswith("Question: ") and (found := session.QUESTION_ID.search(line)):
            open_items[found.group(0)] = int(c.get("id") or 0)
        elif session.author_of(c) in answerers and line.startswith(
            ("Answer:", "Maintainer answer:", "Correction:")
        ):
            for qid in session.QUESTION_ID.findall(body) or list(open_items):
                open_items.pop(qid, None)
        if STEWARD_WHO in (x.strip() for x in body.splitlines()):
            open_items.clear()
    return sorted(open_items.items(), key=lambda kv: kv[1])


def steward_lines(root, kept: dict, answerers: set[str], now) -> list[str]:
    """One `STEWARD:` line when a question has waited one conductor pass (`STEWARD_PASS`) with no
    answer and no steward post after it (SPEC-0059 rule 2, brief #1322). Read from the comments
    alone, so every sweep of the same comments prints the same line; the session is named by the
    oldest waiting question, and a second start of a running steward writes nothing (ADR-0557)."""
    due = []
    for number, comments in sorted(kept.items()):
        when = {int(c.get("id") or 0): session.moment(c.get("created_at")) for c in comments}
        for qid, cid in waiting_questions(comments, answerers):
            if when.get(cid) is not None and now - when[cid] >= STEWARD_PASS:
                due.append((number, qid, cid))
    if not due:
        return []
    asks = ", ".join(f"#{n} {q}" for n, q, _ in due)
    name = f"steward-{min(c for *_, c in due)}"
    adapter = configured_start_adapter(root)
    run = f"python3 scripts/agk/launch.py role --role steward --session {name}"
    run += f" --adapter {shlex.quote(adapter)}" if adapter else ""
    return [f"STEWARD: {asks} waited one pass unanswered; run: {run}"]


def configured_start_adapter(root) -> str | None:
    """The start adapter (`launch.start_adapter`, brief #2548) when `auto_start` is on with it in
    the checkout and on the default branch alike, else None."""
    try:
        here = launch.start_settings(Path(root))
        there = launch.start_settings(Path(root), f"origin/{launch.default_branch(Path(root))}")
    except (CheckError, OSError):
        return None
    return here[1] if here == there and here[0] is True and here[1] else None


def main_folder_lines(root) -> list[str]:
    """`MAIN-FOLDER: on <branch>, <n> untracked` when the main folder of a clone that several
    sessions share is off the default branch or holds untracked files (brief #1301, ADR-0551);
    the conductor's report lists it under `Needs a fix`. Local git only, never fails the sweep."""
    line = common.main_folder_line(Path(root))
    return [f"MAIN-FOLDER: {line}"] if line else []


def sweep(root) -> int:
    repo = session.repo_name(root)
    authors, approvers = verdict_authors(root), spec_approvers(root)
    late = session.flow_int(root, LATE[0], LATE[1], 0)
    now = datetime.now(UTC)
    TELL_MARK.clear()  # only this sweep's printed Tells move the mark
    # Brief #1314 build (b), ADR-0555 decision 3: the store answers each unchanged brief's comments
    # for the per-brief loops below (`silent_line`, `slot_lines`, the caps' brief pages); the open
    # issues are listed first after the pull requests, so the store has their counts.
    session.STORE.begin(root, repo)
    pulls = read(f"repos/{repo}/pulls?state=open", "the open pull requests")
    issues = read(f"repos/{repo}/issues?state=open", "the open issues")
    lines = [
        pull_line(root, repo, p, authors, approvers, late, now)
        for p in sorted(pulls, key=lambda p: p["number"])
    ] or ["no open pull request"]
    info = session.gh(f"repos/{repo}")
    branch = info.get("default_branch") if isinstance(info, dict) else None
    if not branch:
        raise CheckError("the default branch cannot be read")
    proved = proof_lines(root, repo, pulls, branch)
    lines += proved
    steps = reprove_steps(proved)
    lines += caps.over_lines(root, repo, pulls, {a.lower() for a in authors}, now)
    lines += [x for p in pulls if (x := held_verdict_line(root, repo, p, authors, now))]
    lines += [
        handover_line(repo, p, now, steps.get(p["number"]))
        for p in pulls
        if session.label_of(p) == HANDOVER_LABEL
    ]
    lines.append(branch_line(root, repo, branch))
    lines += main_folder_lines(root)
    lines += [f"red-branch issue: #{i['number']}" for i in issues if session.is_red(i)]
    wait = session.flow_int(root, SILENT[0], SILENT[1], 0)
    cache: list = []

    def every() -> list:  # every pull request, read once and only when a brief needs it
        if not cache:
            cache.append(read(f"repos/{repo}/pulls?state=all", "the pull requests"))
        return cache[0]

    for issue in sorted(session.labelled(issues, session.LABEL), key=lambda i: i["number"]):
        if found := silent_line(root, repo, issue, pulls, every, wait, now):
            lines.append(found)
    lines += slot_lines(root, repo, issues, every, now)
    lines += stall_report(root, repo)
    lines += unacted_lines(root, repo, now, issues, pulls)
    lines += problem_lines(root, repo, issues, now)  # brief #2418 answer 2
    lines += person_wait_lines(root, repo, issues, pulls)  # brief #2630 answer 1
    lines += status_lines(root, pulls, now)  # brief #2428 answer 3 (SPEC-0010 rule 28)
    try:  # a bad value is refused in one line naming the setting; every other line still prints
        waits = session.owner_wait_settings(Path(root))
    except CheckError as refused:
        lines.append(f"owner waits: {refused}")
        for p in sorted(pulls, key=lambda p: p["number"]):  # brief #2644: a wait still shows
            n = p["number"]
            said = read(f"repos/{repo}/issues/{n}/comments", f"the comments of #{n}")
            lines += [found] if (found := owner_wait_line(p, said)) else []
    else:
        kept: dict = {}
        waiting: list = []  # brief #2644: said on every pass, beside the once-only `PARKED`
        lines += owner_lines(root, repo, pulls, waits, authors, approvers, now, kept, waiting)
        lines += waiting
        answerers = {a.lstrip("@").lower() for a in [*(authors or []), *(approvers or [])]}
        lines += steward_lines(root, kept, answerers, now)  # SPEC-0059 rule 2 (brief #1322)
    lines += tell_lines(root, repo)  # brief #1970 answer 3: each unread Tell to the conductor
    lines += start_lines(root, repo, now)  # ready work after a review or a merge (ADR-0500)
    lines += held_builder_lines(root)  # builders the watchdog held on this machine (ADR-0568)
    lines += extra_conductor_lines(root)  # brief #1409: the extra conductors of this machine
    lines += supervisor_sweep_lines(root, now)  # brief #2492 answer 5: both sides of a laptop
    print("\n".join(lines), flush=True)
    tell_mark(root)  # after the print: a sweep that ends early leaves its Tells unread
    return 0


def problem_lines(root, repo: str, issues: list, now: datetime) -> list[str]:
    """`PROBLEM #<n> <line>` for each open `agk-problem` issue, the line of
    `front_door.issue_line` (SPEC-0048 rules 1, 3 and 13; brief #2418 answer 2), and
    `NEEDS-YOU: problem #<n> <what>` when it waits on the person. None in personal mode (rule 13:
    the vision door only). A read that fails is `unknown`; every other line still prints."""
    import front_door  # read only here: the one reader of a problem issue's phase

    problems = sorted(session.labelled(issues, front_door.LABEL), key=lambda i: i["number"])
    if not problems:
        return []
    try:
        if common.personal_table(Path(root)) is not None:
            return []
        broken = False
    except CheckError:
        broken = True
    today, lines = now.date(), []
    for issue in problems:
        n = issue["number"]
        comments = None if broken else session.pages(f"repos/{repo}/issues/{n}/comments")
        try:
            if comments is None:
                raise CheckError("cannot be read")
            line = front_door.issue_line(str(n), issue, comments, Path(root), today)
        except (CheckError, front_door.Refusal):
            lines.append(f"PROBLEM #{n} unknown (cannot be read)")
            continue
        lines.append(f"PROBLEM {line}")
        wait = line.split("; waits for ", 1)[-1]
        if (
            ": phase 1 the entry;" in line
            or wait.startswith("the person's answer to round")
            or wait == "the go"
        ):
            lines.append(f"NEEDS-YOU: problem #{n} {wait}")
    return lines


# --- a builder waiting on a person after a refused command (brief #2630, ADR-1071) -------------

REFUSED_COMMAND = re.compile(r"refused command[^`\n]*`([^`\n]+)`", re.IGNORECASE)
NEEDS_PERSON = "needs a person"
ANSWER_HEADS = ("Answer:", "Maintainer answer:")
WAIT_WIDTH = 120  # brief #2630 answer 2: a longer command is cut at a word with `...`


def cut_command(command: str) -> str:
    """The command whole, or cut at a word so that it and its `...` fit in `WAIT_WIDTH`."""
    command = " ".join(command.split())
    if len(command) <= WAIT_WIDTH:
        return command
    head = command[: WAIT_WIDTH - 3]
    if command[WAIT_WIDTH - 3] != " " and " " in head:
        head = head.rsplit(" ", 1)[0]
    return head.rstrip() + "..."


def person_wait(comments: list, pushed: list[str]) -> str | None:
    """The refused command of the newest `Question:` when it names one, its newest answer says it
    needs a person and no `Report:` or push (`pushed`, ISO times) came after it; else None."""
    ordered = sorted(comments, key=lambda c: (str(c.get("created_at") or ""), c.get("id") or 0))
    asks = [i for i, c in enumerate(ordered) if session.first_line(c).startswith("Question:")]
    if not asks:
        return None
    ask = ordered[asks[-1]]
    found = REFUSED_COMMAND.search(str(ask.get("body") or ""))
    if not found:
        return None
    after = ordered[asks[-1] + 1 :]
    answers = [c for c in after if session.first_line(c).startswith(ANSWER_HEADS)]
    if not answers or NEEDS_PERSON not in str(answers[-1].get("body") or "").lower():
        return None
    since = str(ask.get("created_at") or "")
    if any(session.first_line(c).startswith("Report:") for c in after):
        return None
    if any(when > since for when in pushed):
        return None
    return cut_command(found.group(1))


def person_wait_lines(root, repo: str, issues: list, pulls: list) -> list[str]:
    """`NEEDS-YOU: brief #<n> <the refused command>` for each open brief, or open pull request,
    whose newest `Question:` names a refused command and whose newest answer says a person is
    needed, until a later push or `Report:` (brief #2630 answers 1 and 2). The brief's comments and
    those of its open pull requests count together; a push is a pull request opened, or a commit
    made, after the question. None in personal mode, as `problem_lines`."""
    briefs = sorted(session.labelled(issues, session.LABEL), key=lambda i: i["number"])
    if not briefs and not pulls:
        return []
    try:
        if common.personal_table(Path(root)) is not None:
            return []
    except CheckError:
        return []
    units: dict[str, list] = {f"brief #{i['number']}": [i["number"]] for i in briefs}
    for p in sorted(pulls, key=lambda p: p["number"]):
        n = session.brief_number(p)
        key = f"brief #{n}" if n else f"pull request #{p['number']}"
        units.setdefault(key, []).append(p)
    lines = []
    for key, parts in units.items():
        comments: list = []
        for part in parts:
            number = part if isinstance(part, int) else part["number"]
            comments += read(f"repos/{repo}/issues/{number}/comments", f"the comments of #{number}")
        if not comments or person_wait(comments, []) is None:
            continue  # the pushes are read only for a brief that still waits on a person
        pushed = []
        for p in (x for x in parts if isinstance(x, dict)):
            pushed.append(str(p.get("created_at") or ""))
            for c in session.pages(f"repos/{repo}/pulls/{p['number']}/commits") or []:
                made = ((c.get("commit") or {}).get("committer") or {}).get("date")
                pushed.append(str(made or ""))
        if command := person_wait(comments, pushed):
            lines.append(f"NEEDS-YOU: {key} {command}")
    return lines


# --- over: the counts of an overrun and its cause (brief #781, SPEC-0049 rule 12) ---------------


def head_runs(repo: str, commits: list) -> list | None:
    """The finished, not skipped check runs of each commit, or None when one cannot be read."""
    from route import listing  # route imports session

    found = []
    for c in commits:
        runs = listing(f"repos/{repo}/commits/{c.get('sha')}/check-runs", "check_runs")
        if not isinstance(runs, list):
            return None
        found.append([r for r in runs if r.get("conclusion") not in (None, "skipped")])
    return found


def red_heads(runs: list) -> int:
    """The longest run of heads in a row on which one check failed; no finished run, no head."""
    best = 0
    streak: dict[str, int] = {}
    for ran in filter(None, runs):
        red = {r.get("name") for r in ran if r.get("conclusion") in RED_RUN}
        streak = {name: streak.get(name, 0) + 1 for name in red}
        best = max([best, *streak.values()])
    return best


def file_commits(repo: str, commits: list, runs: list) -> int | str:
    """The most commits that changed one file with no green run between; merges change none."""
    best = 0
    seen: dict[str, int] = {}
    for c, ran in zip(commits, runs, strict=True):
        if len(c.get("parents") or []) < 2:
            detail = session.gh(f"repos/{repo}/commits/{c.get('sha')}")
            if not isinstance(detail, dict) or not isinstance(detail.get("files"), list):
                return caps.UNKNOWN
            for f in detail["files"]:
                seen[f.get("filename")] = seen.get(f.get("filename"), 0) + 1
            best = max([best, *seen.values()])
        if ran and all(r.get("conclusion") in GREEN_RUN for r in ran):
            seen = {}
    return best


def wander_files(repo: str, number: int, body: object) -> int | str:
    """The files of the pull request outside the brief's lines, or `unknown`."""
    globs = session.touches_of(body) if isinstance(body, str) else []
    files = session.pages(f"repos/{repo}/pulls/{number}/files")
    if not globs or files is None:
        return caps.UNKNOWN
    rules = [session.glob_regex(g) for g in globs]
    return sum(not any(r.fullmatch(f.get("filename", "")) for r in rules) for f in files)


def build_end(comments: list, login: str, now: datetime) -> datetime:
    """The builder's `over cap` report ends the build: a person's time is not the builder's."""
    said = [c for c in comments if session.author_of(c) == login.lower()]
    ends = [
        session.moment(c.get("created_at"))
        for c in said
        if OVER_REPORT.match(session.first_line(c))
    ]
    return max(ends, default=now)


def blocked_spans(comments: list, login: str, pushes: list[datetime], end: datetime) -> dict:
    """{the next push or the end: the earliest report of a block before it}."""
    spans: dict[datetime, datetime] = {}
    for c in comments:
        said = session.moment(c.get("created_at"))
        if (
            session.author_of(c) == login.lower()
            and said <= end
            and BLOCKED.match(session.first_line(c))
        ):
            stop = min((p for p in pushes if p > said), default=end)
            spans[stop] = min(spans.get(stop, said), said)
    return spans


def hours_of(repo_data: tuple, login: str, allowed: set[str], opened: str, commits, now) -> tuple:
    """(counted, blocked) hours, each `unknown` when its evidence cannot be read (rules 6, 12)."""
    brief, pull = repo_data
    if not isinstance(brief, list) or not isinstance(pull, list):
        return caps.UNKNOWN, caps.UNKNOWN
    end = build_end(pull, login, now)

    def upto(moment: datetime) -> Decimal | str:  # caps.hours_used on what had happened by then
        early = [
            [c for c in side if session.moment(c.get("created_at")) <= moment]
            for side in (brief, pull)
        ]
        return caps.hours_used(early[0], early[1], login, allowed, opened, moment)

    counted = upto(end)
    if commits is None or not isinstance(counted, Decimal):
        return counted, caps.UNKNOWN
    pushes = [
        when(str(((c.get("commit") or {}).get("committer") or {}).get("date"))) for c in commits
    ]
    known = [p for p in pushes if p is not None]
    if len(known) != len(pushes):
        return counted, caps.UNKNOWN
    blocked = Decimal("0.0")
    for stop, start in blocked_spans(pull, login, known, end).items():
        high, low = upto(stop), upto(start)
        if not isinstance(high, Decimal) or not isinstance(low, Decimal):
            return counted, caps.UNKNOWN
        blocked += high - low
    return counted, min(blocked, counted)


def cause_of(red, files, wander, counted, blocked) -> str:
    """Rule 12: the first rule met, in order; evidence that cannot be read stops the walk."""
    if (red != caps.UNKNOWN and red >= 2) or (files != caps.UNKNOWN and files >= 3):
        return "loop"
    if caps.UNKNOWN in (red, files, wander):
        return caps.UNKNOWN
    if wander:
        return "wander"
    if caps.UNKNOWN in (counted, blocked):
        return caps.UNKNOWN
    return "blocked" if blocked * 2 > counted else "estimate"


def over(root, number: int) -> int:
    """`over --pr N`: the counts of rule 12, one line each, and the cause; GET only."""
    repo = session.repo_name(root)
    pull = session.gh(f"repos/{repo}/pulls/{number}")
    pull = pull if isinstance(pull, dict) else {}
    brief = session.brief_number(pull) if pull else None
    commits = session.pages(f"repos/{repo}/pulls/{number}/commits") if pull else None
    runs = head_runs(repo, commits) if commits is not None else None
    red = red_heads(runs) if runs is not None else caps.UNKNOWN
    known = commits is not None and runs is not None
    files = file_commits(repo, commits or [], runs or []) if known else caps.UNKNOWN
    issue = session.gh(f"repos/{repo}/issues/{brief}") if brief else None
    body = issue.get("body") if isinstance(issue, dict) else None
    wander = wander_files(repo, number, body) if pull else caps.UNKNOWN
    login = str((pull.get("user") or {}).get("login") or "")
    said = (
        session.pages(f"repos/{repo}/issues/{brief}/comments") if brief else None,
        session.pages(f"repos/{repo}/issues/{number}/comments") if pull else None,
    )
    allowed = {a.lower() for a in verdict_authors(root)}
    opened = str(pull.get("created_at"))
    counted, blocked = hours_of(said, login, allowed, opened, commits, datetime.now(UTC))
    counts = (red, files, wander, counted, blocked)
    print(f"over #{number} brief {f'#{brief}' if brief else caps.UNKNOWN}")
    for key, value in zip(OVER_KEYS, counts, strict=True):
        print(f"{key} {value}")
    print(f"unreadable {counts.count(caps.UNKNOWN)}")
    print(f"cause {cause_of(*counts)}")
    return 0


# --- the pool: every slot in the report, the health issues (brief #776 answer 5, ADR-0368) --------


def slot_state(comments: list, name: str, allowed: set[str], now: datetime) -> tuple[bool, str]:
    """(whether the slot has a valid lease, the time it died or `no lease yet`)."""
    found = session.slot_marker(comments, name, allowed)
    if found is None:
        return False, "no lease yet"
    if session.slot_holder(found, now):
        return True, ""
    stamp = when(found[1].group(2)) or now
    if found[1].group(1) == "active":
        stamp += timedelta(minutes=session.SLOT_MINUTES)
    return False, stamp_of(stamp)


def assignments(root, repo: str) -> tuple[list, set[str], list[str]]:
    """The comments of the assignments issue, the listed authors and the names of the slots."""
    issue = session.conductor_issue(repo)
    comments = read(f"repos/{repo}/issues/{issue}/comments", f"the comments of #{issue}")
    allowed = {a.lstrip("@").lower() for a in verdict_authors(root)}
    return comments, allowed, [f"s{n + 1}" for n in range(session.builder_slots(root))]


def slot_lines(root, repo: str, issues: list, every, now: datetime) -> list[str]:
    """One line per slot: working (brief), idle, or dead since when; none with `start`."""
    if session.builder_start(root) != "assign":
        return []
    comments, allowed, names = assignments(root, repo)
    hours = session.flow_int(root, "claim_hours", session.CLAIM_HOURS, 1)
    takes: dict[str, int] = {}
    for item in sorted(session.labelled(issues, session.LABEL), key=lambda i: i["number"]):
        number = item["number"]
        said = read(f"repos/{repo}/issues/{number}/comments", f"the comments of #{number}")
        for take in session.live_takes(said, number, every(), hours):
            takes.setdefault(take[2], number)
    lines = []
    for name in names:
        alive, since = slot_state(comments, name, allowed, now)
        if not alive:
            state = "dead (no lease yet)" if since == "no lease yet" else f"dead since {since}"
        else:
            state = f"working (#{takes[name]})" if name in takes else "idle"
        lines.append(f"slot {name}: {state}{last_run(comments, name, allowed, ', ')}")
    return lines


def last_run(comments: list, name: str, allowed: set[str], lead: str) -> str:
    """`<lead>last run <hh:mm> decided <...>` from the slot's marker (brief #998, ADR-0425), or
    nothing when the marker records no run."""
    found = session.slot_marker(comments, name, allowed)
    log = session.slot_log(found[0]) if found else None
    start = when(log[0]) if log else None
    return f"{lead}last run {start:%H:%M} decided {log[2]}" if log and start else ""


UNACTED_MINUTES = 75  # brief #998 answer 2: past one hourly run of the slot and its margin


def acted(decided: str, match) -> bool:
    """Whether a run's decision is the assignment `match`: `assign #b ...` or `follow-up pr #n`."""
    if match.group(5):
        return decided.startswith(f"follow-up pr #{match.group(5)} ")
    return decided == f"assign {match.group(2)}"


def stale_brief(repo: str, line: dict, match, issues: list | None, pulls: list | None) -> bool:
    """Brief #1020 answer 2: an `Assign:` of a brief that is closed (not among the open `issues`),
    that a slot took after the line, or that an open pull request names, by
    `session_plan.assign_spent`; False when the open issues were not read. The brief's comments
    are read only while it is open; when they cannot be read, the take test finds nothing."""
    if issues is None:
        return False
    number, build = int(match.group(3)), match.group(4)
    known = {i["number"] for i in issues if isinstance(i.get("number"), int)}
    said = session.pages(f"repos/{repo}/issues/{number}/comments") if number in known else []
    takes = session.all_takes(said or [])
    cid = line.get("id", 0)
    return session_plan.assign_spent(number, build, cid, known, takes, pulls or [])


def spent_line(
    repo: str, name: str, line: dict, match, issues: list | None = None, pulls: list | None = None
) -> bool | None:
    """Whether an `Assign:` was acted on since: a later `taken:` of the slot for a brief, a later
    `Report:` on the pull request for a follow-up; None when that cannot be read. A brief's line
    that `stale_brief` finds spent by the open issues and pull requests is spent (brief #1020)."""
    if match.group(5):
        try:
            return session.reports_after(repo, int(match.group(5)), line.get("id", 0))
        except CheckError:
            return None
    if stale_brief(repo, line, match, issues, pulls):
        return True
    return session.spent(repo, name, line)


def unacted_lines(
    root, repo: str, now: datetime, issues: list | None = None, pulls: list | None = None
) -> list[str]:
    """One `UNACTED:` line per slot whose newest `Assign:` no run acted on (brief #998, ADR-0425):
    a run started after it and decided otherwise, or none started after it within 75 minutes; a
    spent assignment, `none`, or what cannot be read adds no line. None with `start`. With the
    open `issues` and open `pulls`, a line whose brief is closed, taken by a slot after it or named
    by an open pull request is spent (brief #1020)."""
    if session.builder_start(root) != "assign":
        return []
    comments, allowed, names = assignments(root, repo)
    lines = []
    for name in names:
        said = [(c, m) for c in comments if (m := session.assign_line(c, name, allowed))]
        if not said:
            continue
        line, match = max(said, key=lambda x: x[0].get("id", 0))
        posted = when(str(line.get("created_at")))
        if match.group(2) == "none" or posted is None:
            continue
        found = session.slot_marker(comments, name, allowed)
        log = session.slot_log(found[0]) if found else None
        start = when(log[0]) if log else None
        if log is not None and start is not None and start >= posted:
            if acted(log[2], match):
                continue
        elif now - posted <= timedelta(minutes=UNACTED_MINUTES):
            continue
        if spent_line(repo, name, line, match, issues, pulls) is not False:
            continue
        minutes = int((now - posted).total_seconds() // 60)
        tail = last_run(comments, name, allowed, "; ") or "; no run recorded"
        lines.append(f"UNACTED: {session.first_line(line)} ({minutes} min{tail})")
    return lines


NO_CONDUCTOR, POOL_DOWN = "No live conductor", "Builder pool down"


def pool_state(root, repo: str) -> list[tuple[str, bool, bool, str]]:
    """(title, whether the leases are down, whether work waits, the issue's text) of each health
    issue; none with `builder_start = "start"`, and no conductor row while its lease is off."""
    if session.builder_start(root) != "assign":
        return []
    days = timedelta(days=slot_active_days(root))
    now = datetime.now(UTC)
    briefs = session.labelled(
        read(f"repos/{repo}/issues?state=open&labels={session.LABEL}", "the open briefs"),
        session.LABEL,
    )
    ready = [p for p in read(f"repos/{repo}/pulls?state=open", "the open pull requests")
             if not p.get("draft")]  # fmt: skip
    rows = []
    issue = plan_issue(root)
    if issue is not None:
        down = lease_holder(plan_comments(repo, issue), verdict_authors(root), now) is None
        text = (
            f"No conductor holds a valid lease on #{issue} (setting: {PLAN_ISSUE} in the flow "
            "table of agk.toml) while work waits. This issue closes when the lease is back."
        )
        rows.append((NO_CONDUCTOR, down, bool(briefs or ready), text))
    comments, allowed, names = assignments(root, repo)
    window = timedelta(minutes=session.flow_int(root, SEEN, SLOT_SEEN_MINUTES, 1))
    dead, retired, counted = [], [], 0
    for name in names:
        seen = slot_seen(comments, name, allowed)
        said = f"{name} ({f'last seen {stamp_of(seen)}' if seen else 'never'})"
        alive = slot_state(comments, name, allowed, now)[0]
        if not alive and (seen is None or now - seen >= days):
            retired.append(said)  # never ran, or not this week: not counted (ADR-0498)
            continue
        counted += 1
        if not alive and seen is not None and now - seen >= window:
            dead.append(said)
    text = (
        f"Slots not seen within the window: {', '.join(dead) or 'none'}, of {counted} counted. "
        f"Retired (not seen within {ACTIVE} days, not counted): {', '.join(retired) or 'none'} "
        f"(settings: builder_slots, {SEEN} and {ACTIVE} in the flow table of agk.toml). This "
        "issue closes when the slots run again."
    )
    rows.append((POOL_DOWN, len(dead) * 3 > counted, bool(briefs), text))
    return rows


SEEN, SLOT_SEEN_MINUTES = "slot_seen_minutes", 90  # one hourly run plus margin (ADR-0412)
ACTIVE, SLOT_ACTIVE_DAYS = "slot_active_days", 7  # a slot that ran this week counts (ADR-0498)


def slot_active_days(root) -> int:
    """`slot_active_days` of the `[flow]` table, 7 when unset: a positive whole number of days, or
    refused naming the setting, never the value (brief #1172, ADR-0498)."""
    value = session.flow_value(root, ACTIVE, SLOT_ACTIVE_DAYS, 1)
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise CheckError(f"setting: flow.{ACTIVE} must be a whole number of days, 1 or more")
    return value


def slot_seen(comments: list, name: str, allowed: set[str]) -> datetime | None:
    """The time on the slot's lease marker by a listed author: it is edited in place by `taken`,
    `renewed` and `released`, so it is the newest of the three; None when it has none."""
    found = session.slot_marker(comments, name, allowed)
    return when(found[1].group(2)) if found else None


# --- merge-queue (rows 3 and 22; brief #643 build (b), ADR-0329) ------------------------------

BATCH = 5  # merges in one batch unless --max-batch says otherwise
BATCH_SIZE = re.compile(r"[1-9][0-9]?")
WAIT = ("merge_queue_wait_minutes", 60)  # the one wait for the default branch's run, at the end
SETTLE, PAUSE = 10, 3.0  # reads of a pull request until GitHub knows its mergeable state
MERGED = re.compile(r"merge-cleared #\d+ [0-9a-f]{12}: merged ([0-9a-f]{12})")
STOPPED = "merge-cleared: stopped:"  # merge_cleared.py's own red line (SPEC-0039 rule 6)
RUNS = "repos/{}/actions/workflows/governance.yml/runs?branch={}&event=push&per_page=100"
NOT_LISTED = (
    "the verdict's author is not a listed verdict author "
    "(setting: verdict_authors in config/reviewers.yaml)"
)


def settle(repo: str, number: int) -> None:
    """Read the pull request again, at most SETTLE times a PAUSE apart, while GitHub says its
    mergeable state is `unknown` (it computes the state in the background after a read; a hold
    would read `unknown` as a conflict). What it says then is merge_cleared.py's to judge."""
    for _ in range(SETTLE):
        pull = merge_cleared.read_json(f"repos/{repo}/pulls/{number}", dict, "the pull request")
        if pull.get("mergeable_state") != "unknown":
            return
        time.sleep(PAUSE)


def queued(root, repo: str, rules: merge_cleared.Rules) -> tuple[list[tuple[int, str]], list[str]]:
    """The open pull requests to merge, as (number, head) in the order of their clearing verdicts,
    and one `not queued:` line for each cleared one that a hold or an unlisted author keeps out."""
    authors = authors_of(rules.people)
    branch = str(rules.data.get("default_branch", "main"))
    found, kept_out = [], []
    for pull in read(f"repos/{repo}/pulls?state=open", "the open pull requests"):
        number, sha = int(pull["number"]), str((pull.get("head") or {}).get("sha") or "")
        try:
            if not pull.get("draft"):
                settle(repo, number)
            _, verdict, *_ = merge_cleared.holds(root, repo, number, sha, rules)
            counted = session.counted_authors(authors, session.author_of(pull)) or []
            if merge_cleared.login(verdict) not in {a.lstrip("@").lower() for a in counted}:
                raise merge_cleared.Held(NOT_LISTED)
        except merge_cleared.NotCleared:
            continue
        except (merge_cleared.Held, merge_cleared.Refused) as exc:
            why = str(exc)
            due = reprove_hold(root, branch, number, sha) if merge_cleared.owner_only(why) else None
            kept_out.append(kept_out_line(number, sha, why, due))
            continue
        found.append((merge_cleared.stamp(verdict), number, sha))
    return [(number, sha) for _, number, sha in sorted(found)], kept_out


def reprove_hold(root, branch: str, number: int, sha: str) -> str | None:
    """`merge_cleared.reprove_check`'s re-prove hold of SHA on the default branch BRANCH as just
    fetched (with `refs/pull/<n>/head`), read with local git: `re-prove (rule 6 of SPEC-0050)`,
    `re-prove (unknown)` when a read fails, or None (brief #1740 answer 4, ADR-0725)."""
    try:
        base = merge_cleared.fetched_base(root, branch, number, sha)
    except merge_cleared.Held as exc:  # a shallow checkout that stays shallow (brief #2058)
        return str(exc)
    files = session_plan.reprove_files(root, base, sha) if base else None
    if files is None:
        return merge_cleared.REPROVE_UNKNOWN
    return merge_cleared.REPROVE if files else None


def kept_out_line(number: int, sha: str, reason: str, reprove: str | None = None) -> str:
    """One `not queued:` line; for a hold only the owner lifts (a release or a protected class) it
    names the owner's merge through the kit, `merge_cleared.py --pr <n> --owner`, which merges
    only a passing would-be merge (brief #1358 answer 2, ADR-0570), never the GitHub button. A
    re-prove hold (REPROVE, from `reprove_hold`) is named instead, with no owner command: the
    owner's merge would be held (brief #1740 answer 4, ADR-0725)."""
    if reprove:
        return f"not queued: #{number} {sha[:12]}: {reprove}"
    line = f"not queued: #{number} {sha[:12]}: {reason}"
    if merge_cleared.owner_only(reason):
        line += "; the owner merges with " + merge_cleared.OWNER_COMMAND.format(number)
    return line


def run_merge(root, number: int, sha: str) -> tuple[int, str]:
    """`python3 scripts/agk/merge_cleared.py --pr N --sha SHA`, the project's own file beside this
    one, as its own process; its line is printed in full. (Its exit code, its standard output.)"""
    script = Path(__file__).resolve().parent / "merge_cleared.py"
    proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(script), "--pr", str(number), "--sha", sha],
        cwd=root,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    print(proc.stdout, end="", flush=True)
    return proc.returncode, proc.stdout


def full_sha(root, short: str) -> str | None:
    code, found = merge_cleared.git_out(root, "rev-parse", "--verify", "-q", f"{short}^{{commit}}")
    return found if code == 0 and merge_cleared.SHA.fullmatch(found) else None


def branch_state(root, repo: str, branch: str, sha: str) -> str:
    """`green`, `red` or `pending` for the default branch's commit SHA: its last 100 push runs of
    governance.yml, read as ADR-0302 reads them (a run replaced while it waited is covered by the
    next completed run on a later commit that contains it)."""
    merge_cleared.git_out(root, "fetch", "-q", "origin", branch)
    data = session.gh(RUNS.format(repo, branch))
    listed = data.get("workflow_runs") if isinstance(data, dict) else None
    if not isinstance(listed, list):
        raise CheckError("the runs of the default branch cannot be read")
    return covered(sha, listed, contained_in(root))[0]


def batch_run(root, repo: str, branch: str, sha: str, minutes: int) -> str:
    """The one wait at the end: the state of SHA, polled until it is not `pending` or MINUTES
    have passed; a read that fails is printed and tried again."""
    interval = session.flow_int(root, POLL[0], POLL[1], 0)
    end = time.monotonic() + minutes * 60
    while True:
        try:
            state = branch_state(root, repo, branch, sha)
        except CheckError as exc:
            print(f"error: {exc}; retrying", file=sys.stderr, flush=True)
            state = "pending"
        if state != "pending" or time.monotonic() >= end:
            return state
        time.sleep(interval)


def merge_queue(root, dry: bool, limit: int) -> int:
    rules = merge_cleared.ruled(root)
    repo = merge_cleared.repo_of(root)
    if (issue := plan_issue(root)) is not None:
        comments = plan_comments(repo, issue)
        holder = lease_holder(comments, authors_of(rules.people), datetime.now(UTC))
        if holder and holder[0] != own_name(root):
            raise merge_cleared.Held(
                f"another conductor holds the lease until {stamp_of(holder[1])} {LEASE_SETTING}"
            )
    order, kept_out = queued(root, repo, rules)
    if kept_out:
        print("\n".join(kept_out))
    batch, rest = order[:limit], order[limit:]
    if dry or not batch:
        for place, (number, sha) in enumerate(batch, 1):
            print(f"merge-queue: {place}. #{number} {sha[:12]}")
        if rest:
            print(f"merge-queue: {len(rest)} more wait for the next batch")
        if not batch:
            print("merge-queue: nothing to merge")
        return 0
    merged: list[tuple[int, str]] = []
    code, red = 0, False
    for place, (number, sha) in enumerate(batch):
        if place:
            settle(repo, number)
        code, out = run_merge(root, number, sha)
        if found := MERGED.search(out):
            merged.append((number, found.group(1)))
        elif out.startswith(STOPPED):
            merged.append((number, ""))
            red = True
        if code != 0:
            break
    names = " ".join(f"#{n}" for n, _ in merged)
    if code != 0:
        print(f"merge-queue: stopped at #{number} (exit {code}); merged: {names or 'none'}")
    elif rest:
        print(f"merge-queue: {len(rest)} more wait for the next batch")
    if not merged or red:
        return code
    issues = merge_cleared.read_pages(f"repos/{repo}/issues?state=open", "the open issues")
    if merge_cleared.local_mode(rules.data, issues):
        print(f"merge-queue: local mode, no run of the default branch to wait for; batch {names}")
        return code
    branch = str(rules.data.get("default_branch", "main"))
    last = full_sha(root, merged[-1][1])
    if last is None:
        raise CheckError("the merge commit of the last merge cannot be read")
    minutes = session.flow_int(root, WAIT[0], WAIT[1], 0)
    state = batch_run(root, repo, branch, last, minutes)
    if state == "green":
        print(f"merge-queue: {branch} green at {last[:12]} after the batch {names}")
        return code
    if state == "red":
        print(f"merge-queue: stopped: {branch} red at {last[:12]} after the batch {names}")
        return 1
    print(
        f"merge-queue: the run of {branch} at {last[:12]} has not ended after {minutes} minutes; "
        f"batch {names}"
    )
    return code or 3


# --- rerun (rows 18 and 19), check-verdict and lease (brief #700, ADR-0330) --------------------

PR_NUMBER = re.compile(r"[1-9][0-9]{0,9}")
NAME = re.compile(r"[A-Za-z0-9._][A-Za-z0-9._-]*")  # a conductor's name, never an option
HEAD_RUNS = "repos/{}/actions/runs?event=pull_request&head_sha={}&per_page=100"
DRAFT_STEP = ("ccr/convert_to_draft", "ccr/ready_for_review")  # the runtime's routes (verify)
ADR_FILE = re.compile(r"docs/adr/\d{4}-[^/]+\.md")
VERDICT_SHAPE = "the first line is not `Verdict: cleared|fix list|rejected <sha>` (session rule 1)"
CORRECTION_EMPTY = (
    "a Correction: line needs its text: 'Correction: <what was wrong>; <what stands>'"
)
APPROVAL_SHAPE = (
    "SPEC-0032 rule 5: an Approval: line reads 'Approval: SPEC-<n> <path> Draft -> Approved, "
    'waiting for a person: post "Approve: SPEC-<n>"\''
)
FINAL_PATH = "SPEC-0021 rule 2: a Final: line names a path that does not exist on the head"
NO_ITEMS = (
    "brief #854 answer 1: a fix list with no numbered item and no Final: line on a pull request "
    "with no Proposed ADR gives the builder nothing to do; the verdict is `cleared`"
)
OTHER_HEAD = "session rule 1: the verdict names a head that is not the pull request's current head"
FINAL_OUTSIDE = (  # brief #2001 answer 3
    "SPEC-0021 rule 3a: a cleared verdict's Final: line accepts an ADR this pull request does not "
    "add or change"
)
FIX_LIST_EMPTY = (  # brief #2001 answer 4
    "SPEC-0021 rule 1: a fix list with no numbered item and no Final: line gives the builder "
    "nothing to do; post `Verdict: cleared <head>`"
)
CLEARED_ITEMS = (
    "SPEC-0021 rule 9: a cleared verdict carries no numbered item; post them as "
    "`Verdict: fix list <head>`, or leave them out"
)
FIX_LIST_ACCEPTS = (
    "SPEC-0021 rule 1: a fix list whose only content is ADR acceptance Final: lines gives the "
    "builder nothing to do; post `Verdict: cleared <head>` with the same `Final:` lines"
)
PLAN_ISSUE = "plan_issue"
LEASE_SETTING = f"(setting: {PLAN_ISSUE} in the flow table of agk.toml)"
LEASE_OFF = f"lease: off {LEASE_SETTING}"
LEASE_MINUTES = 10  # ADR-0368: a dead holder is replaced by the next staggered start
START_GRACE = LEASE_MINUTES + 5  # brief #2482 (Q-2482-1): a start this young may still take it
START_LINE = re.compile(r"Started: (?!cb|steward)(\S+)(?: (.*))?")  # a conductor's start only
START_STAMP = re.compile(r"(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2})(:\d{2})?(?:Z| UTC)")
WATCH_BOUND = 300  # seconds: `watch` returns by then with `tick` (ADR-0368, ADR-0402)
RENEW_EVERY = 240  # seconds between renewals during one watch
LEASE_LINE = re.compile(
    r"Conductor: (active|released) (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z) (\S+)"
    r"(?: since (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z))?(?: token (?P<token>[0-9a-f]{16}))?"
    r"(?P<tools>; tools: gitleaks missing)?"
)  # brief #2439 answer 1 (ADR-1014): the token names the session; the old form has none
TOKEN = re.compile(r"[0-9a-f]{16}")
LEASE_ENV = "AGK_LEASE_SESSION"  # the pass's token, given to the job it starts
TOOLS_MARK = "; tools: gitleaks missing"  # brief #2006 answer 1 (ADR-0830)
TOOLS_LINE = (
    "lease: tools: gitleaks is missing; a light re-prove asks the builder for its record "
    "(tool: gitleaks)"
)
TIME = "%Y-%m-%dT%H:%M:%SZ"


def read_one(endpoint: str, what: str) -> dict:
    found = session.gh(endpoint)
    if not isinstance(found, dict):
        raise CheckError(f"{what} cannot be read")
    return found


def post(endpoint: str, what: str, *extra: str, method: str = "POST") -> None:
    """One write; a comment's body ends with `Who: AGK conductor` (brief #1289, ADR-0546)."""
    fields = common.who_fields(endpoint, method, extra, role="conductor")
    if session.gh(endpoint, *fields, method=method) is None:
        raise CheckError(what)


def claim_job(repo: str, job: dict, when: str) -> bool:
    """The supervisor's claim on a job's item before it starts (brief #1391, ADR-0589): one
    `Started: <session> <UTC> by the supervisor (<kind>)`; False when it cannot be posted."""
    body = f"Started: {job['session']} {when} by the supervisor ({job['kind']})"
    try:
        post(f"repos/{repo}/issues/{job['item']}/comments", "the claim", "-f", f"body={body}")
    except CheckError:
        return False
    return True


def reprove(root, number: int, apply: bool, record: bool = False) -> int:
    """SPEC-0050 amendment 171 (brief #1163): the light re-prove of pull request NUMBER. It reads
    the pull request (GET), fetches its base branch and `refs/pull/<n>/head`, and judges with
    `session_plan.reprove_kind`; only `light` goes on: it prints the one update it would make and,
    with APPLY, makes it (`PUT pulls/<n>/update-branch` pinned by `expected_head_sha`), reads the
    new head and posts `Report: <new head> merge of main (light re-prove, ...)`. A full re-prove or
    a conflict exits 3 and writes nothing; a refused or unreadable step is an error (exit 1).
    RECORD is brief #2056's evidence-only record (`evidence_record`)."""
    if personal_forge(root):  # brief #1969 answer 5: no pull request in personal mode
        raise CheckError("reprove: personal mode has no pull request (setting: forge)")
    if record:
        return evidence_record(root, number, apply)
    repo = session.repo_name(root)
    pull = read_one(f"repos/{repo}/pulls/{number}", "the pull request")
    head = str((pull.get("head") or {}).get("sha") or "")
    branch = str((pull.get("base") or {}).get("ref") or "")
    if not re.fullmatch(r"[0-9a-f]{40}", head) or not branch:
        raise CheckError("the pull request cannot be read")
    lead = f"reprove: #{number} {head[:12]}:"
    fetched = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "fetch", "-q", "origin", branch, f"refs/pull/{number}/head"],
        cwd=root, capture_output=True, text=True, encoding="utf-8",
    )  # fmt: skip
    if fetched.returncode != 0:
        raise CheckError("the default branch or the head cannot be fetched")
    kind, files = session_plan.reprove_kind(root, f"refs/remotes/origin/{branch}", head)
    if kind is None:
        raise CheckError("the re-prove state cannot be read")
    if kind == "none":
        print(f"{lead} not in the re-prove state; nothing to update")
        return 0
    if kind != "light":
        other = [f for f in files if f not in session_plan.shared_indexes(root)]
        why = "conflict" if kind == "conflict" else f"{other[0]} is not a shared index"
        print(f"{lead} full re-prove ({why}); the builder merges the default branch")
        return merge_cleared.EXIT_HELD
    if on_fork(pull):  # brief #2056 edge 7: the branch is not this repository's
        raise CheckError(f"{lead} the head is on a fork; nothing updated")
    step = f"PUT repos/{repo}/pulls/{number}/update-branch expected_head_sha={head}"
    print(
        f"{lead} light ({', '.join(files)}); the step: {step}"
        + ("" if apply else "; add --apply to do it")
    )
    if not apply:
        return 0
    local = reprove_local(root, repo)  # brief #1969: refuses a malformed execution before the PUT
    if session.paused_default(root):
        print("reprove: agk paused; nothing updated")
        return 0
    endpoint = f"repos/{repo}/pulls/{number}/update-branch"
    post(endpoint, "update-branch was refused", "-f", f"expected_head_sha={head}", method="PUT")
    new = head
    for _ in range(REPROVE_WAITS):
        found = session.gh(f"repos/{repo}/pulls/{number}")
        new = (
            str(((found or {}).get("head") or {}).get("sha") or "")
            if isinstance(found, dict)
            else ""
        )
        if new and new != head:
            break
        time.sleep(REPROVE_PAUSE)
    if not re.fullmatch(r"[0-9a-f]{40}", new) or new == head:
        raise CheckError("the branch was updated but its new head cannot be read; no Report posted")
    report, code = f"Report: {new} {REPROVE_REPORT}", 0
    if local:
        body = str(pull.get("body") or "")
        lines, line = reprove_record(root, number, new, body, RECORD_NOTE, old=head)
        found = session.gh(f"repos/{repo}/pulls/{number}")
        if not isinstance(found, dict):
            print(f"{lead} the pull request cannot be read after the record; nothing posted")
            return merge_cleared.EXIT_HELD
        now = str((found.get("head") or {}).get("sha") or "")
        if now != new:
            print(f"{lead} head moved after the update; nothing posted")
            return merge_cleared.EXIT_HELD
        report, code = report + "\n\n" + lines, (0 if line.startswith(new) else EXIT_HELD)
        print(f"{lead} Local evidence: {line}")
    post(
        f"repos/{repo}/issues/{number}/comments",
        "the Report cannot be posted",
        "-f",
        "body=" + report,
    )
    print(f"{lead} updated to {new[:12]}; Report posted")
    return code


EXIT_HELD = merge_cleared.EXIT_HELD
RECORD_NOTE = "(the conductor's light re-prove record)"
EVIDENCE_NOTE = "(the conductor's evidence record)"  # brief #2056 answer 4 (ADR-0854)
AUTHOR_EVIDENCE = re.compile(r"Evidence: .*?\bhead ([0-9a-f]{7,40})(?![0-9A-Za-z])")


def on_fork(pull: dict) -> bool:
    """The head's repository differs from the base's, as the pull request names them."""
    names = [((pull.get(k) or {}).get("repo") or {}).get("full_name") for k in ("head", "base")]
    return all(names) and names[0] != names[1]


def evidence_record(root, number: int, apply: bool) -> int:
    """Brief #2056 answer 4 (ADR-0854): in local mode, record a head that lacks only its evidence
    record, with no update-branch: the head is not in the re-prove state, no trusted comment holds
    an agreeing `Local evidence:` line for it, and (a) its author posted an `Evidence:` line naming
    it, or (b) its tree equals an earlier evidenced head's. Neither: the builder records it (exit
    3, `Q-RP-1`). With APPLY the record of ADR-0818 runs on the head and the Report is posted."""
    repo = session.repo_name(root)
    pull = read_one(f"repos/{repo}/pulls/{number}", "the pull request")
    head = str((pull.get("head") or {}).get("sha") or "")
    branch = str((pull.get("base") or {}).get("ref") or "")
    if not re.fullmatch(r"[0-9a-f]{40}", head) or not branch:
        raise CheckError("the pull request cannot be read")
    if not reprove_local(root, repo):
        raise CheckError("reprove: --record runs only in local mode (setting: execution)")
    lead = f"reprove: #{number} {head[:12]}:"
    if git_code(root, "fetch", "-q", "origin", branch, f"refs/pull/{number}/head"):
        raise CheckError("the default branch or the head cannot be fetched")
    kind, _ = session_plan.reprove_kind(root, f"refs/remotes/origin/{branch}", head)
    if kind is None:
        raise CheckError("the re-prove state cannot be read")
    if kind != "none":
        print(f"{lead} in the re-prove state ({kind}); not an evidence-only head")
        return EXIT_HELD
    comments = session.pages(f"repos/{repo}/issues/{number}/comments")
    if comments is None:
        raise CheckError("the comments cannot be read")
    author = str((pull.get("user") or {}).get("login") or "").lower()
    trusted = {a.lower() for a in verdict_authors(root)} | ({author} - {""})
    bodies = [
        (str((c.get("user") or {}).get("login") or "").lower(), str(c.get("body") or ""))
        for c in comments
        if isinstance(c, dict)
    ]
    evidenced = {s for who, text in bodies if who in trusted for s in agreeing_shas(text)}
    if any(head.startswith(s) for s in evidenced):
        print(f"{lead} nothing to record")
        return 0
    case = evidence_case(root, head, author, bodies, evidenced)
    if case is None:
        print(f"{lead} the builder records it (rule 4)")
        return EXIT_HELD
    print(
        f"{lead} evidence only ({case}); the step: the head's own quick prepush record and the "
        "conductor's evidence check" + ("" if apply else "; add --apply to do it")
    )
    if not apply:
        return 0
    if session.paused_default(root):
        print("reprove: agk paused; nothing updated")
        return 0
    lines, line = reprove_record(root, number, head, str(pull.get("body") or ""), EVIDENCE_NOTE)
    found = session.gh(f"repos/{repo}/pulls/{number}")
    if str(((found or {}).get("head") or {}).get("sha") or "") != head:
        print(f"{lead} head moved after the record; nothing posted")
        return EXIT_HELD
    report = f"Report: {head} evidence record {EVIDENCE_NOTE}\n\n{lines}"
    post(
        f"repos/{repo}/issues/{number}/comments",
        "the Report cannot be posted",
        "-f",
        "body=" + report,
    )
    print(f"{lead} Local evidence: {line}")
    return 0 if line.startswith(head) else EXIT_HELD


def agreeing_shas(text: str) -> set[str]:
    """The heads TEXT names in a `Local evidence:` line with an agreeing `Evidence check:` line."""
    agree = {m.group(2) for m in merge_cleared.EVIDENCE.finditer(text) if m.group(1) == "agrees"}
    named = {
        m.group(1)
        for x in text.splitlines()
        if (m := merge_cleared.LOCAL_EVIDENCE.match(x.strip()))
    }
    return {s for s in named if s[:12] in agree}


def evidence_case(root, head: str, author: str, bodies: list, evidenced: set[str]) -> str | None:
    """`a` when the author named HEAD in an `Evidence:` line, `b` when HEAD's tree equals an
    evidenced earlier head's, else None."""
    for who, text in bodies:
        for x in text.splitlines():
            m = AUTHOR_EVIDENCE.match(x.strip())
            if who == author and m and head.startswith(m.group(1)):
                return "a: the author's Evidence line"
    try:
        tree = git_text(root, "rev-parse", f"{head}^{{tree}}")
    except CheckError:
        return None
    for sha in sorted(evidenced):
        with contextlib.suppress(CheckError):
            if git_text(root, "rev-parse", f"{sha}^{{tree}}") == tree:
                return f"b: the tree of {sha[:12]}"
    return None


def personal_forge(root) -> bool:
    """`forge = "files"` at the top level or in `[personal]` of the checkout's agk.toml."""
    try:
        data = tomllib.loads((Path(root) / "agk.toml").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return False
    personal = data.get("personal")
    return data.get("forge") == "files" or (
        isinstance(personal, dict) and personal.get("forge") == "files"
    )


def reprove_local(root, repo: str) -> bool:
    """Brief #1969 answer 5: local mode as `merge_cleared.local_mode` reads it from the default
    branch as last fetched and the open issues; a malformed `execution` is refused (the setting)."""
    _, data = merge_cleared.default_ref(Path(root))
    value = data.get("execution", "hosted")
    if not isinstance(value, str) or value not in merge_cleared.EXECUTIONS:
        raise CheckError(f"reprove: {merge_cleared.EXECUTION}")
    if value == "local":
        return True
    issues = session.pages(f"repos/{repo}/issues?state=open")
    if issues is None:
        raise CheckError("the open issues cannot be read")
    return merge_cleared.local_mode(data, issues)


def reprove_run(argv: list[str], cwd: Path) -> tuple[int, str]:
    """One kit script run in the scratch worktree: (its exit code, its output)."""
    done = subprocess.run(  # nosec B603 - fixed argument list from the kit, no shell
        argv, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )  # fmt: skip
    return done.returncode, done.stdout + done.stderr


def failed_step(path: Path) -> str:
    """The first step of the record at PATH that did not pass, else `prepush` alone."""
    try:
        steps = json.loads(path.read_text(encoding="utf-8")).get("steps") or []
    except (OSError, ValueError, AttributeError):
        return "prepush"
    bad = [s.get("name") for s in steps if isinstance(s, dict) and s.get("outcome") != "ok"]
    return f"prepush step {bad[0]}" if bad and isinstance(bad[0], str) else "prepush"


NO_GITLEAKS = "gitleaks is not installed (tool: gitleaks)"
NOT_CARRIED = "gitleaks is not installed and the scan does not carry (tool: gitleaks)"
CARRIED_NOTE = "(secret scan carried)"  # brief #2201 answer 2


def reprove_record(
    root, number: int, new: str, body: str, note: str, old: str | None = None
) -> tuple[str, str]:
    """Brief #1969 answers 1, 2 and 4: (the lines the Report gains, the `Local evidence:` value:
    `<new> <Evidence check line> ...` on a passing record, else `none (<step or reason>)`). Every
    failure after the update, a folder, a write or the kit's resolution included, is a `none`.
    Brief #2201 answer 2: without gitleaks, the light re-prove's OLD head with a record in the
    shared folder makes the head's prepush run with `--carry-scan OLD`; else today's `none`."""
    if prepush_defer_line() in [x.strip() for x in body.splitlines()]:
        return none_line("Secret-scan deferred; not a ready record in local mode")
    missing = shutil.which("gitleaks") is None
    if missing and old is None:
        return none_line(NO_GITLEAKS)
    try:
        git_dir = Path(git_text(root, "rev-parse", "--absolute-git-dir"))
        shared = Path(git_text(root, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    except CheckError:
        return none_line(NO_GITLEAKS if missing else "the clone's git folder cannot be read")
    carry = old if missing else None
    scratch = git_dir / "agk" / f"reprove-{number}"
    text, home = (
        scratch.with_name(f"reprove-{number}.body"),
        scratch.with_name(f"reprove-{number}.home"),
    )
    try:
        return record_in(root, scratch, text, home, shared, (number, new, body, note, carry))
    except OSError:
        return none_line("the scratch folder or the body file cannot be written")
    except (CheckError, kit_root.Refused) as exc:
        return none_line(f"the kit cannot be resolved: {setting_of(str(exc))}")
    finally:
        git_code(root, "worktree", "remove", "--force", str(scratch))
        git_code(root, "worktree", "prune")
        for done in (text, comments_file(scratch)):
            with contextlib.suppress(OSError):
                done.unlink(missing_ok=True)
        shutil.rmtree(home, ignore_errors=True)


def setting_of(message: str) -> str:
    """The `(setting: ...)` of a refusal, never the rest of its text."""
    found = re.search(r"\(setting: [^)]*\)", message)
    return found.group(0) if found else "(setting: layout)"


def has_testing(tree: Path) -> bool:
    """Whether TREE's agk.toml has a `[testing]` table (brief #2217 answer 3, ADR-0918): without
    one a quick record runs no test, so the re-prove record is the full prepush run."""
    try:
        return isinstance(
            tomllib.loads((tree / "agk.toml").read_text("utf-8")).get("testing"), dict
        )
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return True  # as before: prepush itself refuses an agk.toml it cannot read


def record_in(root, scratch, text, home, shared, facts: tuple) -> tuple[str, str]:
    """The record step of answer 1 (review item 1): the head's own `prepush.py` runs in the scratch
    worktree with only `PATH` and a scratch `HOME` (`env -i`, as the bounded governance run), and
    the check is the conductor's own `evidence.py`, from the checkout of the default branch.
    FACTS: (the pull request's number, the head, its body, the note of its `Local evidence:`, the
    old head whose scan the record carries or None, brief #2201)."""
    number, new, body, note, carry = facts
    scratch.parent.mkdir(parents=True, exist_ok=True)
    saved, old = "", shared / "agk-evidence" / f"{carry}.json"
    if carry is not None and not old.is_file():
        text.write_text(body, encoding="utf-8")  # brief #2335 answer 2: save it first, checked
        saved, why = save_old(root, old, (number, carry, text))
        if why is not None:
            return none_line(why)
    given = brief_comments(root, scratch, body)
    if given is False:
        return none_line(COMMENTS_UNREAD)
    git_code(root, "worktree", "remove", "--force", str(scratch))
    fetch = ["fetch", "-q", "origin", f"refs/pull/{number}/head"]
    made = [*common.CHECKOUT, "worktree", "add", "-q", "--detach", str(scratch), new]
    if git_code(root, *fetch) or git_code(root, *made):
        return none_line("the scratch worktree of the head cannot be made")
    text.write_text(body, encoding="utf-8")
    home.mkdir(exist_ok=True)
    sandbox = ["env", "-i", f"PATH={os.environ.get('PATH', '')}", f"HOME={home}"]
    kit = kit_root.kit_dir(scratch)
    quick = ["--quick"] if has_testing(scratch) else []  # brief #2217 answer 3: else the full run
    run = [sys.executable, str(kit / "prepush.py"), *quick, "--record", "--body", str(text)]
    run += ["--brief-comments", str(given)] if given else []
    run += ["--carry-scan", carry] if carry else []
    code, out = reprove_run([*sandbox, *run], scratch)
    record = shared / "agk-evidence" / f"{new}.json"
    evidence = [x.strip() for x in out.splitlines() if x.startswith("Evidence: ")]
    if code != 0 or not evidence or not record.is_file():
        step = failed_step(record)
        return none_line(NOT_CARRIED if carry and step.endswith("secret-scan") else step)
    own = kit_root.kit_dir(Path(root))
    check = [sys.executable, str(own / "evidence.py"), "check", "--head", new, "--body", str(text)]
    code, out = reprove_run(check, Path(root))
    lead = f"Evidence check: agrees, head {new[:12]}"
    agrees = [x.strip() for x in out.splitlines() if x.startswith(lead)]
    if code != 0 or not agrees or digest(evidence[-1]) != digest(agrees[-1]):
        return none_line("evidence differs")
    line = f"{new} {agrees[-1]} {note}" + (f" {CARRIED_NOTE}" if carry else "") + saved
    data = record.read_text(encoding="utf-8").rstrip("\n")
    return f"{evidence[-1]}\nLocal evidence: {line}\n\n```json\n{data}\n```", line


COMMENTS_UNREAD = "the brief's comments cannot be read"


def comments_file(scratch: Path) -> Path:
    """The file beside the scratch worktree that holds the brief's comments (brief #2353)."""
    return scratch.with_name(f"{scratch.name}.comments.json")


def brief_comments(root, scratch: Path, body: str) -> Path | None | bool:
    """Brief #2353 answer 1 (ADR-0973): the head's prepush runs under `env -i`, where no GitHub
    sign-in reaches its read of the brief's comments, so the conductor reads them first with
    `prepush.github_comments`, outside the sandbox, and writes them to a regular file the run gets
    as `--brief-comments`. Returns that file; None when the body names no brief (no read, no
    option); False when the read fails (the re-prove ends `none`, never a pass)."""
    import prepush  # read only here: the brief line and the read of prepush itself

    number = prepush.brief_number(body)
    if number is None:
        return None
    found = prepush.github_comments(Path(root), number)
    if found is None:
        return False
    path = comments_file(scratch)
    path.write_text(json.dumps(found), encoding="utf-8")
    return path


SAVED_LINE = re.compile(r"evidence: record saved from (.+), record ([0-9a-f]{12})")


def save_old(root, path: Path, facts: tuple) -> tuple[str, str | None]:
    """Brief #2335 answers 2 and 3 (ADR-0966): the conductor's own `evidence.py save --head OLD
    --pr N --body FILE`, from the checkout of the default branch, when the shared folder lacks the
    old head's record at PATH. FACTS: (the pull request's number, OLD, the body file). Returns
    (the note the `Local evidence:` line gains, None) when PATH now holds the record, else ("",
    the reason of the `none` line). A saved digest that is not the save's own `Evidence check:`
    line's, or not the saved file's, removes the file it saved: `evidence differs`."""
    import evidence  # read only here: the save's fixed lines (brief #2335)

    number, old, text = facts
    own = kit_root.kit_dir(Path(root))
    run = [sys.executable, str(own / "evidence.py"), "save", "--head", old, "--pr", str(number)]
    code, out = reprove_run([*run, "--body", str(text)], Path(root))
    lines = [x.strip() for x in out.splitlines()]
    if code == 0 and evidence.SAVE_HELD in lines and path.is_file():
        return "", None  # edge 6: a file appeared meanwhile; the carry reads the folder's file
    said = [m for x in lines if (m := SAVED_LINE.fullmatch(x))]
    if code == 3 and (evidence.NO_PR_RECORD in lines or evidence.NO_SHARED in lines):
        return "", NO_GITLEAKS  # answer 8: no record anywhere, today's handover
    if code != 0 or not said:
        why = "evidence differs" if code == 1 else save_named(out)
        return "", f"the old head's record cannot be saved: {why}"
    lead = f"Evidence check: agrees, head {old[:12]}"
    agrees = [x for x in lines if x.startswith(lead)]
    try:
        held = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
    except OSError:
        held = None
    if not agrees or digest(agrees[-1]) != said[-1].group(2) or held != said[-1].group(2):
        with contextlib.suppress(OSError):
            path.unlink(missing_ok=True)  # the save made it: the folder lacked it before
        return "", "evidence differs"
    return f" (old record saved from {said[-1].group(1)})", None


def save_named(out: str) -> str:
    """The option or setting a failed save names, never a value."""
    found = re.findall(r"\((?:option|setting): ([^)\s]+)", out)
    return found[-1] if found else "evidence.py save"


def digest(line: str) -> str | None:
    """The `record <sha12>` of an `Evidence:` or `Evidence check:` line."""
    found = re.search(r"\brecord ([0-9a-f]{12})", line)
    return found.group(1) if found else None


def none_line(reason: str) -> tuple[str, str]:
    return f"Local evidence: none ({reason})", f"none ({reason})"


def prepush_defer_line() -> str:
    import prepush  # read only here: prepush's one deferral line (ADR-0327)

    return prepush.DEFER_LINE


def git_code(root, *args: str) -> int:
    return subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8"
    ).returncode  # fmt: skip


def git_text(root, *args: str) -> str:
    done = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8"
    )  # fmt: skip
    if done.returncode != 0 or not done.stdout.strip():
        raise CheckError("the clone's git folder cannot be read")
    return done.stdout.strip()


def rerun(root, number: int, apply: bool) -> int:
    repo = session.repo_name(root)
    pull = read_one(f"repos/{repo}/pulls/{number}", "the pull request")
    head = str((pull.get("head") or {}).get("sha") or "")
    data = read_one(HEAD_RUNS.format(repo, head), "the runs of the head")
    listed = data.get("workflow_runs")
    if not isinstance(listed, list):
        raise CheckError("the runs of the head cannot be read")
    runs = [r for r in listed if isinstance(r, dict) and r.get("event") == "pull_request"]
    lead = f"rerun: #{number} {head[:12]}:"
    cancelled = [r for r in runs if r.get("conclusion") == "cancelled"]
    for run in cancelled:
        rid, name = run.get("id"), run.get("name")
        if apply:
            post(f"repos/{repo}/actions/runs/{rid}/rerun", f"run {rid} cannot be rerun")
        done = "rerun" if apply else "add --apply to rerun it"
        print(f"{lead} run {rid} ({name}) cancelled; {done}")
    if cancelled:
        return 0
    if runs and all(r.get("conclusion") == "skipped" for r in runs):
        if pull.get("draft"):
            print(
                f"{lead} every run of the head skipped; the pull request is a draft, whose runs "
                "skip until it is marked ready"
            )
            return 0
        steps = [f"POST repos/{repo}/pulls/{number}/{route}" for route in DRAFT_STEP]
        print(
            f"{lead} every run of the head skipped (a push to a ready pull request); the step: "
            f"{steps[0]}, then {steps[1]}" + ("" if apply else "; add --apply to do it")
        )
        if apply:
            for route in DRAFT_STEP:
                post(f"repos/{repo}/pulls/{number}/{route}", f"the step {route} was refused")
            print(f"{lead} converted to draft and back; its runs start")
        return 0
    print(f"{lead} {'nothing to rerun' if runs else 'no run of the head'}")
    return 0


def line_problem(body: str, root=None) -> str | None:
    """The rule a `Verdict:`, `Final:`, `Correction:` or `Owner needed:` comment breaks, read from
    its text alone; an `Owner needed:` carries its decision packet (brief #2097, ADR-0872)."""
    from route import ASKED  # route imports merge_cleared, which this module imports

    text = body.strip()
    first = text.splitlines()[0].strip() if text else ""
    if first.startswith("Owner needed:"):
        import steward_owner  # noqa: PLC0415 - read only for an owner ask

        return steward_owner.packet_check(root, text)
    if first.startswith("Final:"):
        return NOT_FIX_LIST
    if first.startswith("Correction:"):
        return None if first[len("Correction:") :].strip() else CORRECTION_EMPTY
    if not session.VERDICT.fullmatch(first):
        return VERDICT_SHAPE
    for line in text.splitlines():
        if line.strip().startswith("Approval:") and not ASKED.fullmatch(line.strip()):
            return APPROVAL_SHAPE
    return verdict_problem(text)


def adr_is_proposed(repo: str, path: str, head: str) -> bool:
    record = read_one(f"repos/{repo}/contents/{quote(path)}?ref={head}", "the ADR on the head")
    try:
        text = base64.b64decode(record["content"]).decode("utf-8")
    except (KeyError, TypeError, ValueError) as exc:
        raise CheckError("the ADR on the head cannot be read") from exc
    return "- Status: Proposed" in text.splitlines()


def head_problem(
    repo: str, number: int, body: str, head: str, files: list | None = None
) -> str | None:
    """The rule a verdict that names HEAD breaks against the pull request (brief #854 answer 1), or
    None. It reads only what the verdict needs; a read that fails is a CheckError, never `ok`."""
    text = body.strip()
    finals = [m.group(1) for m in map(FINAL_LINE.fullmatch, text.splitlines()) if m]
    if finals:
        tree = read_one(f"repos/{repo}/git/trees/{head}?recursive=1", "the files of the head")
        listed = tree.get("tree")
        if not isinstance(listed, list) or tree.get("truncated"):
            raise CheckError("the files of the head cannot be read")
        have = {str(x.get("path")) for x in listed if isinstance(x, dict)}
        if any(path not in have for path in finals):
            return FINAL_PATH
        if CLEARED_FULL.fullmatch(text.splitlines()[0].strip()) is None:
            return None
        if files is None:
            files = read(f"repos/{repo}/pulls/{number}/files", "the files of the pull request")
        changed = ("added", "modified")
        touched = {str(f.get("filename")) for f in files if f.get("status") in changed}
        return FINAL_OUTSIDE if any(path not in touched for path in finals) else None
    if not text.startswith("Verdict: fix list") or fix_items(text):
        return None
    if files is None:
        files = read(f"repos/{repo}/pulls/{number}/files", "the files of the pull request")
    adrs = [
        str(f.get("filename"))
        for f in files
        if ADR_FILE.fullmatch(str(f.get("filename"))) and f.get("status") != "removed"
    ]
    return None if any(adr_is_proposed(repo, path, head) for path in adrs) else NO_ITEMS


def full_problem(repo: str, number: int, body: str, root=None) -> str | None:
    """`line_problem`, then for a verdict the reads of pull request NUMBER: the check that
    `check-verdict --pr` and the guard run before a post, the reviewer's gate last (ADR-0528). A
    read that fails is a CheckError."""
    if body.strip().startswith("Owner needed:"):
        if problem := line_problem(body, root):  # the packet first, before any read
            return problem
        issue = session.gh(f"repos/{repo}/issues/{number}")
        if isinstance(issue, dict) and "pull_request" not in issue:
            return None  # a plain issue: the text check only (brief #2097 answer 3)
        return (
            size_ask_problem(repo, number, body, root)
            or closing_problem(repo, number, body, root)
            or filed_problem(repo, number, body, root)
        )
    problem = line_problem(body)
    if problem or not body.strip().startswith("Verdict:"):
        return problem
    pull = read_one(f"repos/{repo}/pulls/{number}", "the pull request")
    head = str((pull.get("head") or {}).get("sha") or "")
    if not head:
        raise CheckError("the pull request cannot be read")
    named = session.VERDICT.fullmatch(body.strip().splitlines()[0].strip())
    if named is None or not head.startswith(named.group(2)):
        return OTHER_HEAD
    return (
        head_problem(repo, number, body, head)
        or form_problem(body)
        or size_problem(repo, number, pull, body, root)
        or gate_problem(root, repo, number, head, body)
    )


def form_problem(body: str) -> str | None:
    """Brief #2001 answer 4, before a post only: a `Verdict: fix list` that gives the builder
    nothing to do, with no numbered item and no `Final:` line, or with only ADR acceptance lines
    (post `Verdict: cleared <head>` with them), and a verdict whose `Differs:` lines do not match
    its evidence check (brief #2006 answer 3). A posted one is still read (`verdict_problem`)."""
    text = body.strip()
    if cleared_items(text):  # the fix list on 12129d1, item 2
        return CLEARED_ITEMS
    if problem := differs_problem(text):  # brief #2006 answer 3
        return problem
    if not text.startswith("Verdict: fix list") or fix_items(text):
        return None
    if not any(line.startswith("Final:") for line in text.splitlines()):
        return FIX_LIST_EMPTY
    covered = covered_fix_list(text)
    return FIX_LIST_ACCEPTS if covered is not None and final_accepts(covered[1]) else None


SIZE_LENS = re.compile(r"(?m)^\s*(?:-\s*)?Size:\s*(.*)$")
SIZE_SETTING = "(setting: Size:)"


def size_of(repo: str, number: int, pull: dict, verdict: str | None, root):
    """(line, counted, accepted) of `rules.py size` for pull request NUMBER (brief #1788)."""
    import rules  # noqa: PLC0415 - read only for a size line or a size ask

    files = read(f"repos/{repo}/pulls/{number}/files", "the files of the pull request")
    found = re.search(r"(?m)^Brief: #(\d+)", str(pull.get("body") or ""))
    brief = read_one(f"repos/{repo}/issues/{found.group(1)}", "the brief") if found else {}
    base = Path(root) if root is not None else repo_root()
    return rules.size_line(pull, files, str(brief.get("body") or ""), verdict, base)


def size_problem(repo: str, number: int, pull: dict, body: str, root) -> str | None:
    """Brief #1788 answer 4: a `Size:` lens line that states another count than `rules.py size`,
    or says `accepted by standing ruling` when the ruling does not accept."""
    lens = SIZE_LENS.search(body)
    if lens is None:
        return None
    line, counted, accepted = size_of(repo, number, pull, body, root)
    stated = re.search(r"\d+", lens.group(1))
    if counted is not None and (stated is None or int(stated.group(0)) != counted):
        return (
            f"brief #1788 answer 4: state the size as `rules.py size` does: {line} {SIZE_SETTING}"
        )
    if "accepted by standing ruling" in lens.group(1) and not accepted:
        return f"brief #1788 answer 4: the standing ruling does not accept: {line} {SIZE_SETTING}"
    return None


def size_ask_problem(repo: str, number: int, body: str, root) -> str | None:
    """Brief #1788 answer 4: an `Owner needed:` that asks about a size the ruling accepts."""
    import rules  # noqa: PLC0415 - read only for an owner ask

    if not re.search(r"\bsize\b", body, re.I):
        return None
    pull = read_one(f"repos/{repo}/pulls/{number}", "the pull request")
    notes = read(f"repos/{repo}/issues/{number}/comments", "the comments of the pull request")
    allowed = listed(root if root is not None else repo_root()) if notes else set()
    said = [
        str(c.get("body") or "")
        for c in notes
        if session.VERDICT.fullmatch(session.first_line(c)) and session.author_of(c) in allowed
    ]
    accepted = size_of(repo, number, pull, said[-1] if said else None, root)[2]
    return f"{rules.SIZE_ASK} {SIZE_SETTING}" if accepted else None


FILED_REFUSED = (
    "refused: amendment {} was approved at filing on brief #{}; no ask (setting: Spec fit:)"
)
AMENDMENT_ASK = re.compile(r"Maintainer answer: amendment (\d+) approved")


def filed_problem(repo: str, number: int, body: str, root) -> str | None:
    """Brief #2002 answer 6 (ADR-0828): an `Owner needed:` that asks `Maintainer answer: amendment
    <m> approved` when the pull request's `Brief: #<b>` issue holds that approval by a spec
    approver (the solo exact form) whose `Text:` digest is the digest of the items of the
    amendment file at the head. No `Brief:` line, a brief or file that cannot be read, another
    digest or a later `Correction:` naming it: the ask is allowed, as before."""
    import check_amendments  # noqa: PLC0415 - read only for an owner ask
    import reviewers  # noqa: PLC0415

    asked = []
    for raw in body.splitlines()[1:]:
        line = raw.strip()
        line = line[1:-1].strip() if len(line) > 1 and line[0] == line[-1] == "`" else line
        if found := AMENDMENT_ASK.fullmatch(line):
            asked.append(int(found.group(1)))
    if not asked:
        return None
    base = root if root is not None else repo_root()
    try:
        pull = read_one(f"repos/{repo}/pulls/{number}", "the pull request")
        brief = re.search(r"(?m)^Brief: #(\d+)", str(pull.get("body") or ""))
        head = str((pull.get("head") or {}).get("sha") or "")
        if brief is None or not head:
            return None
        notes = [c for c in read(f"repos/{repo}/issues/{brief.group(1)}/comments", "the brief")
                 if isinstance(c, dict)]  # fmt: skip
        for m in asked:
            path = quote(check_amendments.amendment_path(f"amendment {m}"))
            record = read_one(f"repos/{repo}/contents/{path}?ref={head}", "the amendment")
            text = base64.b64decode(record["content"]).decode("utf-8")
            want = check_amendments.items_digest(text)
            solo = reviewers.solo_person(base) is not None
            if check_amendments.filing_approval(
                notes, reviewers.spec_approvers(base), m, want, solo
            ):
                return FILED_REFUSED.format(m, brief.group(1))
    except (CheckError, KeyError, TypeError, ValueError):
        return None
    return None


CLOSING_REFUSED = "refused: an Owner needed: names no line that closes it (setting: Owner needed:)"


def closing_problem(repo: str, number: int, body: str, root) -> str | None:
    """Brief #1784 answer 2 (ADR-0747): an `Owner needed:` holding no line that closes an item it
    opens (`session.closing_line`, read by `open_owner_items`), or an approval line of its own."""
    from route import APPROVAL_LINE  # route imports merge_cleared, which this module imports

    lines = {line.strip() for line in body.splitlines()[1:]}
    if any(APPROVAL_LINE.fullmatch(line) for line in lines):
        return None
    pull = {**read_one(f"repos/{repo}/pulls/{number}", "the pull request"), "number": number}
    notes = list(read(f"repos/{repo}/issues/{number}/comments", "the comments of the pull request"))
    people = session.owner_people(root if root is not None else repo_root(), pull)
    ask = {"id": 1 << 62, "user": {"login": min(people[0], default="")}, "body": body,
           "created_at": datetime.now(UTC).strftime(TIME)}  # fmt: skip
    found = session.open_owner_items(pull, [*notes, ask], *people)
    wanted = {session.closing_line(key, pull, [*notes, ask]) for key in found}
    return None if not found or lines & wanted else CLOSING_REFUSED


RENAME = re.compile(r"\brename\s+`?([^\s`]+?)`?\s+to\s+`?([^\s`]+?)`?(?=[\s,;:)]|\.(?:\s|$)|$)")
RENAME_HELD = (
    "brief #1441 answer 1: {where} renames to {new}, held by {who} ({theirs}); free: {free}"
)


def rename_lines(body: str) -> list[tuple[str, str]]:
    """(where, text) of each numbered fix item and each `MALFORMED` line of a verdict."""
    out = [(f"item {item.split('.')[0]}", item) for item in fix_items(body)]
    return out + [
        ("a MALFORMED line", line.strip())
        for line in body.splitlines()
        if line.strip().startswith("MALFORMED:")
    ]


def rename_problems(body: str, h, own: int | None = None) -> list[str]:
    """Brief #1441 answers 1 and 2: each `rename <old> to <new>` whose `<new>` the plan holds,
    naming where it is, the holder and the free name `plan_names.free` gives at the holder's level;
    the pull request's own brief OWN holds nothing."""
    import plan_names  # noqa: PLC0415 - read only for a verdict that renames

    out = []
    rest = plan_names.Holders(
        h.tree,
        [b for b in h.briefs if b.get("number") != own],
        [p for p in h.pulls if p.get("brief") != own],
    )
    for where, text in rename_lines(body):
        for _, new in RENAME.findall(text):
            who = plan_names.holder_of(new, h, own)
            if who is None:
                continue
            try:
                name = plan_names.free(plan_names.rename_base(new, who[1]), rest)
            except CheckError:
                name = "none from this entry; name one with plan_names.py next"
            out.append(
                RENAME_HELD.format(where=where, new=new, who=who[0], theirs=who[1], free=name)
            )
    return out


def verdict_holders(root, opened: str | None):
    """The tree of the default branch, and the open briefs and pull requests from OPENED or the
    read cache, never by a request (brief #1441 answer 1)."""
    import check_brief  # noqa: PLC0415 - read only for a verdict that renames

    h = check_brief.open_holders(Path(root), opened)
    try:
        ref = f"origin/{session_plan._default_branch(root)}"
    except (CheckError, OSError, KeyError, ValueError):
        ref = None
    h.tree = session_plan.tree_files(root, ref)
    return h


def own_brief(root, number: int | None) -> int | None:
    """The `Brief: #n` of pull request NUMBER (answer 2), None without one."""
    if number is None:
        return None
    pull = read_one(f"repos/{session.repo_name(root)}/pulls/{number}", "the pull request")
    found = re.search(r"(?m)^Brief: #(\d+)", str(pull.get("body") or ""))
    return int(found.group(1)) if found else None


def check_verdict(
    path: str, root=None, number: int | None = None, opened: str | None = None
) -> int:
    try:
        body = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise CheckError("the verdict file cannot be read") from exc
    problem = (
        line_problem(body)
        if number is None
        else full_problem(session.repo_name(root), number, body, root)
    )
    if problem is None and any(RENAME.search(t) for _, t in rename_lines(body)):
        found = rename_problems(body, verdict_holders(root, opened), own_brief(root, number))
        problem = found[0] if found else None
    print("ok" if problem is None else problem)
    return 0 if problem is None else 1


def plan_issue(root) -> int | None:
    """The plan issue of `[flow] plan_issue`, None when the lease is off."""
    value = session.flow_value(root, PLAN_ISSUE, None, 0)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise CheckError(f"{PLAN_ISSUE} of the flow table must be an issue number, 1 or more")
    return value


def plan_comments(repo: str, issue: int) -> list:
    return read(f"repos/{repo}/issues/{issue}/comments", f"the comments of #{issue}")


def lease_comment(comments: list, authors: list[str]) -> tuple[dict, re.Match] | None:
    """The newest `Conductor:` marker by a listed verdict author and its reading, else None."""
    listed = {a.lstrip("@").lower() for a in authors}
    found = None
    for c in sorted(comments, key=lambda c: (str(c.get("created_at") or ""), c.get("id") or 0)):
        if merge_cleared.login(c) not in listed:
            continue
        if match := LEASE_LINE.fullmatch(session.first_line(c)):
            found = (c, match)
    return found


def lease_holder(comments: list, authors: list[str], now: datetime) -> tuple[str, datetime] | None:
    """(name, end) of a valid active lease, else None (no marker, released or expired)."""
    found = lease_comment(comments, authors)
    if found is None or found[1].group(1) != "active":
        return None
    start = when(found[1].group(2))
    if start is None:
        return None
    end = start + timedelta(minutes=LEASE_MINUTES)
    return (found[1].group(3), end) if now < end else None


def stamp_of(moment: datetime) -> str:
    return moment.strftime(TIME)


def start_of(comment: dict, rest: str) -> datetime | None:
    """A conductor start's time: the earlier of its readable stamp and its comment's time (a
    launcher may stamp the minute ahead), the comment's time alone when the stamp is unreadable."""
    posted = when(str(comment.get("created_at") or ""))
    found = START_STAMP.match(rest)
    if found is None:
        return posted
    stamp = when(f"{found.group(1)}T{found.group(2)}{found.group(3) or ':00'}Z")
    moments = [m for m in (stamp, posted) if m]
    return min(moments) if moments else None


def restart_line(comments: list, authors: list[str], now: datetime) -> str:
    """Brief #2482 answer 1 (ADR-1024): the `restart:` line of a free lease, from the newest
    `Started:` of a conductor by a listed verdict author: due when none, or when a marker was
    stamped at or after it (any name); wait while it is younger than START_GRACE; else due."""
    listed = {a.lstrip("@").lower() for a in authors}
    start = None
    for c in sorted(comments, key=lambda c: (str(c.get("created_at") or ""), c.get("id") or 0)):
        found = START_LINE.fullmatch(session.first_line(c))
        if found and merge_cleared.login(c) in listed:
            moment = start_of(c, found.group(2) or "")
            start = (found.group(1), moment) if moment else start
    marker = lease_comment(comments, authors)
    taken = when(marker[1].group(2)) if marker else None
    if start is None or (taken is not None and taken >= start[1]):
        return "restart: due (no live start)"
    age = max(now - start[1], timedelta(0))
    named, minutes = f"start {start[0]} {stamp_of(start[1])}", int(age.total_seconds() // 60)
    if age < timedelta(minutes=START_GRACE):
        return f"restart: wait {START_GRACE - minutes} min ({named} has not taken the lease)"
    return f"restart: due ({named} took no lease in {minutes} min)"


def last_line(comments: list, authors: list[str], now: datetime) -> str:
    """Brief #2607 answer 1: the `last:` line of a free lease, from the marker `lease_holder`
    reads: `released` at its stamp, `lapsed` at its stamp plus LEASE_MINUTES, in whole minutes
    rounded down and never negative; `last: none` with no marker by a listed author."""
    marker = lease_comment(comments, authors)
    if marker is None:
        return "last: none"
    kind, name = marker[1].group(1), marker[1].group(3)
    moment = when(marker[1].group(2))
    if moment is None:
        return f"last: {name} unreadable time"
    if kind == "active":
        kind, moment = "lapsed", moment + timedelta(minutes=LEASE_MINUTES)
    minutes = int(max(now - moment, timedelta(0)).total_seconds() // 60)
    return f"last: {name} {kind} {stamp_of(moment)} ({minutes} min ago)"


def lease_mark(root) -> Path | None:
    """The file of the git directory that holds this checkout's conductor name (never tracked)."""
    code, found = merge_cleared.git_out(root, "rev-parse", "--git-dir")
    if code != 0 or not found:
        return None
    base = Path(found) if Path(found).is_absolute() else Path(root) / found
    return base / "agk" / "lease"


def mark_words(root) -> list[str]:
    """The words of this checkout's lease mark: `<name> [<token>]`, empty when there is none."""
    mark = lease_mark(root)
    try:
        return mark.read_text(encoding="utf-8").split() if mark else []
    except OSError:
        return []


def own_name(root) -> str | None:
    words = mark_words(root)
    return words[0] if words else None


def own_token(root) -> str | None:
    """Brief #2439 answer 1: this session's token: the one the supervisor's pass gave its job
    (`AGK_LEASE_SESSION`), else the mark's; None when this checkout never took the lease."""
    given = os.environ.get(LEASE_ENV, "")
    if TOKEN.fullmatch(given):
        return given
    words = mark_words(root)
    return words[1] if len(words) > 1 and TOKEN.fullmatch(words[1]) else None


def owns(found, name: str | None, root) -> bool:
    """Brief #2439 answer 2: the marker is this session's: its name is NAME and its token is this
    session's; an old marker without a token is this checkout's only when the mark names NAME."""
    if found is None or name is None or found[1].group(3) != name:
        return False
    token = found[1].group("token")
    return token == own_token(root) if token else own_name(root) == name


def keep_mark(root, name: str | None) -> str:
    """Write `<name> <token>` into the mark, the token made on the first take; return the token."""
    token = own_token(root) or secrets.token_hex(8)
    mark = lease_mark(root)
    if mark is not None:
        mark.parent.mkdir(parents=True, exist_ok=True)
        mark.write_text(f"{name} {token}\n", encoding="utf-8")
    return token


def write_marker(repo: str, issue: int, found, text: str) -> None:
    """Edit the marker comment in place, or post the first one."""
    if found is None:
        post(f"repos/{repo}/issues/{issue}/comments", "the lease cannot be written", "-f", text)
    else:
        post(
            f"repos/{repo}/issues/comments/{found[0].get('id')}",
            "the lease cannot be written",
            "-f",
            text,
            method="PATCH",
        )


def fresh_own(holder, found, name: str | None, now: datetime, root) -> bool:
    """NAME holds a valid lease whose own time is less than RENEW_EVERY seconds old (brief #1554
    answer 1): a free, lapsed or stalled lease, or another session's, is never fresh."""
    if not holder or found is None or holder[0] != name:
        return False
    if not (found[1].group("token") and owns(found, name, root)):
        return False  # brief #2439: an old marker is rewritten once, so it gains a token
    start = when(found[1].group(2))
    return start is not None and (now - start).total_seconds() < RENEW_EVERY


def lease_tools(root, repo: str) -> str | None:
    """Brief #2006 answer 1 (ADR-0830): `TOOLS_LINE` when gitleaks is not on PATH in local mode
    (`reprove_local`), the refusal of a malformed setting as one line, else None. The take still
    succeeds: the conductor's reviews need no scanner; a default branch not fetched says nothing."""
    if shutil.which("gitleaks") is not None:
        return None
    try:
        return TOOLS_LINE if reprove_local(root, repo) else None
    except merge_cleared.Refused:
        return None
    except CheckError as err:
        return f"lease: tools: not checked: {err}"


def lease(root, mode: str, name: str | None, takeover: bool = True) -> int:
    issue = plan_issue(root)
    if issue is None:
        print(LEASE_OFF)
        return 0 if mode == "--show" else 1
    repo = session.repo_name(root)
    comments, authors = plan_comments(repo, issue), verdict_authors(root)
    now = datetime.now(UTC)
    holder = lease_holder(comments, authors, now)
    if mode == "--show":
        if holder:
            print(f"lease: held by {holder[0]} until {stamp_of(holder[1])}")
        else:
            print("lease: free")
            paused = session.paused_default(root)
            print("restart: none (agk paused)" if paused else restart_line(comments, authors, now))
            print(last_line(comments, authors, now))  # brief #2607: third, so lines 1-2 stay
        return 0
    found = lease_comment(comments, authors)
    if holder and not owns(found, name, root):
        relay = mode == "--take" and takeover
        stalled = lease_stall(root, repo, comments, authors, now) if relay else None
        if stalled is None:
            other = " in another session" if holder[0] == name else ""  # brief #2439 answer 2
            print(f"lease: held by {holder[0]}{other} until {stamp_of(holder[1])} {LEASE_SETTING}")
            return merge_cleared.EXIT_HELD
        line = f"body=STALL conductor {stalled[0]} {stalled[1]} min"
        post(f"repos/{repo}/issues/{issue}/comments", "the stall line cannot be posted", "-f", line)
        holder = None
    mark = lease_mark(root)
    if mode == "--take" and holder and fresh_own(holder, found, name, now, root):
        # brief #1554 answer 1 (ADR-0654): the holder's take of a lease written less than
        # RENEW_EVERY ago writes nothing, so a new `watch` start makes no edit event; an old
        # marker without a token is renewed below, so it gains one (brief #2439 answer 1)
        keep_mark(root, name)
        print(f"lease: taken by {name} until {stamp_of(holder[1])}")
        return 0
    if mode == "--take":
        taken = found[1].group(4) or found[1].group(2) if holder and found else stamp_of(now)
        # brief #2006 answer 1: a fresh take says a missing scanner once; a renew of a marked lease
        # checks the tool again and keeps the mark only while it is still missing
        kept = bool(holder and found and found[1].group("tools"))
        tools = lease_tools(root, repo) if kept or not holder else None
        suffix = TOOLS_MARK if tools == TOOLS_LINE else ""
        token = keep_mark(root, name)
        text = f"body=Conductor: active {stamp_of(now)} {name} since {taken} token {token}{suffix}"
        write_marker(repo, issue, found, text)
        print(f"lease: taken by {name} until {stamp_of(now + timedelta(minutes=LEASE_MINUTES))}")
        if tools and not holder:
            print(tools)
        return 0
    if holder:  # --release by the holder
        write_marker(repo, issue, found, f"body=Conductor: released {stamp_of(now)} {name}")
        print(f"lease: released by {name}")
    else:
        print("lease: free")
    if mark is not None and mark.exists():
        mark.unlink()
    return 0


# --- watchdog (brief #1237, ADR-0525) ---------------------------------------------------------

WATCHDOG_NAME = "conductor-local"
WATCHDOG_TASK = "AGK conductor watchdog"
WATCHDOG_MINUTES = 30
WATCHDOG_SETTINGS = "(settings: auto_start and launch_adapter in the flow table of agk.toml)"
WATCHDOG_PROMPT = (
    "You are the AGK conductor {name} for repository {repo}, started by the local watchdog "
    "(`python3 scripts/agk/conductor.py watchdog`) because no conductor held the lease. Your role "
    "is `.claude/agents/conductor.md` on the default branch: read it, `CLAUDE.md`, "
    "`constitution/principles.md` and `config/session-rules.md` first and follow them exactly. "
    "Renew the lease and release it as the role says; after the take, run "
    "`python3 scripts/agk/session.py queue --role conductor` before anything else "
    "(session rule 11).\n" + launch.CONDUCTOR_NOTE
)


# --- plan-body (brief #2444, ADR-1019) --------------------------------------------------------

PLAN_OPEN = "<!-- agk-plan-tracker -->"
PLAN_CLOSE = "<!-- /agk-plan-tracker -->"
PLAN_HEAD = re.compile(r"## Tracker \(kept by conductor\.py plan-body, (\S+)\)")
PLAN_MILESTONE = re.compile(r"- (.+): \d+ of \d+ closed; (?:due \d{4}-\d{2}-\d{2}|no due date)")
PLAN_KEPT = re.compile(r"  - (#[1-9]\d* (?:merged #[1-9]\d*|not planned))")
PLAN_FOLDED = re.compile(r"  - ([1-9]\d*) merged \(listed in the closed milestone\)")
PLAN_WHY = re.compile(r"  - slipped: .*?; why: (.*)")
PLAN_LIMIT = 65536  # GitHub's limit on an issue body, in characters
PLAN_EVERY = timedelta(hours=1)
PLAN_OFF = "plan-body: no plan issue (setting: flow.plan_issue)"


def plan_args(args: list[str]) -> tuple[bool, bool, bool, tuple[str, str] | None] | None:
    """(`--write`, `--since-start`, `--close-complete`, (`--why` NAME, FILE)); None otherwise."""
    rest = args[1:]
    if rest == ["--close-complete"]:
        return False, False, True, None
    if len(rest) == 3 and rest[0] == "--why" and rest[1].strip() and rest[2]:
        return False, False, False, (rest[1], rest[2])
    if len(set(rest)) == len(rest) and set(rest) <= {"--write", "--since-start"}:
        return "--write" in rest, "--since-start" in rest, False, None
    return None


def plan_split(body: str) -> tuple[str, str, str] | None:
    """(before, block, after) of the marked block; None with no marker at all."""
    opens, closes = body.count(PLAN_OPEN), body.count(PLAN_CLOSE)
    if opens == closes == 0:
        return None
    start, end = body.find(PLAN_OPEN), body.find(PLAN_CLOSE)
    if opens != 1 or closes != 1 or end < start:
        raise CheckError("the tracker markers were edited by hand; nothing written")
    end += len(PLAN_CLOSE)
    return body[:start], body[start:end], body[end:]


def plan_kept(block: str) -> tuple[datetime | None, dict, dict, dict]:
    """The block's time and, per milestone title, its kept lines, folded count and slip reason."""
    since, title = None, None
    lines: dict[str, set[str]] = {}
    folded: dict[str, int] = {}
    whys: dict[str, str] = {}
    for line in block.splitlines():
        if found := PLAN_HEAD.fullmatch(line):
            since = when(found.group(1))
        elif found := PLAN_MILESTONE.fullmatch(line):
            title = found.group(1)
        elif title is not None and (found := PLAN_KEPT.fullmatch(line)):
            lines.setdefault(title, set()).add(found.group(1))
        elif title is not None and (found := PLAN_FOLDED.fullmatch(line)):
            folded[title] = int(found.group(1))
        elif title is not None and (found := PLAN_WHY.fullmatch(line)):
            whys[title] = found.group(1)
    return since, lines, folded, whys


def plan_pulls(repo: str, since: datetime | None) -> tuple[list, int]:
    """The merged pull requests updated since SINCE (every closed page with None), and the pages
    read: newest updated first, stopping at the first older one."""
    found: list = []
    page = 0
    while True:
        page += 1
        chunk = session.gh(
            f"repos/{repo}/pulls?state=closed&sort=updated&direction=desc"
            f"&per_page={session.PAGE}&page={page}"
        )
        if not isinstance(chunk, list):
            raise CheckError("the closed pull requests cannot be read")
        for item in chunk:
            seen = when(str(item.get("updated_at") or ""))
            if since is not None and seen is not None and seen < since:
                return found, page
            if item.get("merged_at"):
                found.append(item)
        if len(chunk) < session.PAGE:
            return found, page


def plan_briefs(repo: str, since: datetime | None) -> dict[int, tuple[str, str | None]]:
    """Issue number -> (milestone title, state reason) of the open issues of a milestone and the
    closed ones updated since SINCE; pull requests are left out."""
    stamp = "" if since is None else f"&since={stamp_of(since)}"
    found: dict[int, tuple[str, str | None]] = {}
    for state, extra in (("open", ""), ("closed", stamp)):
        query = f"repos/{repo}/issues?state={state}&milestone=*&sort=updated{extra}"
        for item in read(query, f"the {state} issues"):
            mark = item.get("milestone")
            if "pull_request" in item or not isinstance(mark, dict) or not mark.get("title"):
                continue
            reason = item.get("state_reason") if state == "closed" else None
            found[int(item["number"])] = (str(mark["title"]), reason)
    return found


def plan_order(line: str) -> tuple[int, str]:
    found = re.match(r"#(\d+)", line)
    return (int(found.group(1)) if found else 0), line


def plan_done(item: dict) -> bool:
    return not item.get("open_issues") and bool(item.get("closed_issues"))


def plan_block(milestones: list, kept: tuple, stamp: str, fold: bool) -> str:
    """The block of answers 1, 3, 4 and 8 from the milestones and the kept lines."""
    lines, folded, whys = kept

    def order(item: dict) -> tuple:
        due = str(item.get("due_on") or "")
        return (not due, due, int(item.get("number") or 0))

    out = [PLAN_OPEN, f"## Tracker (kept by conductor.py plan-body, {stamp})", ""]
    for item in sorted(milestones, key=order):
        title = str(item.get("title") or "")
        shut, still = int(item.get("closed_issues") or 0), int(item.get("open_issues") or 0)
        due = str(item.get("due_on") or "")[:10]
        out.append(
            f"- {title}: {shut} of {shut + still} closed; "
            + (f"due {due}" if due else "no due date")
        )
        own = sorted(lines.get(title, ()), key=plan_order)
        done = plan_done(item) or item.get("state") == "closed"
        if (fold and done) or title in folded:
            merged = folded.get(title, 0) + sum(" merged " in line for line in own)
            own = [line for line in own if " merged " not in line]
            out.append(f"  - {merged} merged (listed in the closed milestone)")
        out += [f"  - {line}" for line in own]
        if due and due < stamp[:10] and still:
            why = whys.get(title, "not stated")
            out.append(f"  - slipped: {still} open since {due}; why: {why}")
        if plan_done(item) and item.get("state") != "closed":
            out.append("  - complete: ready to close")
    return "\n".join([*out, PLAN_CLOSE])


def plan_same(old: str, new: str) -> bool:
    """The two blocks are equal, their time lines aside."""

    def strip(text: str) -> list[str]:
        return [line for line in text.splitlines() if not PLAN_HEAD.fullmatch(line)]

    return strip(old) == strip(new)


def plan_why(path: str) -> str:
    try:
        text = Path(path).read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError) as exc:
        raise CheckError(
            f"plan-body: the why file cannot be read ({exc.__class__.__name__})"
        ) from None
    if not text or "\n" in text or len(text) > 300:
        raise CheckError("plan-body: the why file must hold one line of 1 to 300 characters")
    return text


def close_complete(repo: str, milestones: list) -> int:
    """Answer 4 (Q-B32-1): a person's command closes each open milestone with nothing open."""
    done = [m for m in milestones if m.get("state") == "open" and plan_done(m)]
    for item in done:
        post(
            f"repos/{repo}/milestones/{item['number']}",
            f"milestone {item.get('title')} cannot be closed",
            "-f",
            "state=closed",
            method="PATCH",
        )
        print(f"plan-body: closed milestone {item.get('title')}")
    if not done:
        print("plan-body: no complete milestone")
    return 0


def plan_body(
    root,
    write: bool = False,
    since_start: bool = False,
    close: bool = False,
    why: tuple[str, str] | None = None,
    now: datetime | None = None,
) -> int:
    """Brief #2444 answers 1 to 8: print the tracker block, or write it with `--write`."""
    if personal_forge(root):
        print("plan-body: not run (setting: personal.forge)")
        return 0
    issue = plan_issue(root)
    if issue is None:
        print(PLAN_OFF)
        return 0
    repo, now = session.repo_name(root), now or datetime.now(UTC)
    milestones = read(f"repos/{repo}/milestones?state=all", "the milestones")
    if close:
        return close_complete(repo, milestones)
    plan = read_one(f"repos/{repo}/issues/{issue}", f"the plan issue #{issue}")
    body = str(plan.get("body") or "")
    try:
        parts = plan_split(body)
    except CheckError as exc:
        print(f"plan-body: {exc}")
        return 1
    since, lines, folded, whys = plan_kept(parts[1] if parts else "")
    if why is not None:
        if why[0] not in {str(m.get("title")) for m in milestones}:
            raise CheckError("plan-body: --why names no milestone of the repository")
        whys[why[0]], write = plan_why(why[1]), True
    since = None if since_start or since is None else since
    pulls, pages = plan_pulls(repo, since)
    briefs = plan_briefs(repo, since)
    for item in pulls:
        number = session.brief_number(item)
        if number in briefs:
            lines.setdefault(briefs[number][0], set()).add(f"#{number} merged #{item['number']}")
    for number, (title, reason) in briefs.items():
        if reason == "not_planned":
            lines.setdefault(title, set()).add(f"#{number} not planned")
    gap = "" if not body else "\n" if body.endswith("\n") else "\n\n"  # a blank line before it
    before, after = (parts[0], parts[2]) if parts else (body + gap, "")
    for fold in (False, True):
        block = plan_block(milestones, (lines, folded, whys), stamp_of(now), fold)
        new = before + block + after
        if len(new) <= PLAN_LIMIT:
            break
    else:
        print("plan-body: the body would pass the limit")
        return 1
    if since is None:
        print(f"reads: {pages}")
    if not write:
        print(block)
        return 0
    if parts is not None and plan_same(parts[1], block):
        print(f"plan-body: unchanged; nothing written to #{issue}")
        return 0
    again = read_one(f"repos/{repo}/issues/{issue}", f"the plan issue #{issue}")
    if again.get("updated_at") != plan.get("updated_at"):
        print(f"plan-body: #{issue} changed while it was read; left for the next pass")
        return 0
    post(f"repos/{repo}/issues/{issue}", "the plan body cannot be written", "-f", f"body={new}",
         method="PATCH")  # fmt: skip
    print(f"plan-body: written to #{issue}")
    return 0


def plan_pass(root, state: dict, now: datetime) -> None:
    """Answer 5: the lease holder's pass runs `plan-body --write` at most once an hour."""
    last = when(str(state.get("plan_at") or ""))
    if plan_issue(root) is None or (last is not None and now - last < PLAN_EVERY):
        return
    state["plan_at"] = stamp_of(now)
    try:
        code, said = session.quietly(plan_body, root, True)
    except (CheckError, merge_cleared.Unreadable) as exc:
        code, said = 1, f"plan-body: {exc}"
    last_line = said.splitlines()[-1] if said else f"plan-body: exit {code}"
    print(f"watchdog: {last_line}")


def watchdog_args(args: list[str]) -> tuple[str, bool, bool, bool] | None:
    """(NAME, `--install` given, `--pass` given, `--conductor-only` given) for `watchdog
    [--session NAME] [--install] [--pass] [--conductor-only]`; None otherwise."""
    rest, name, install, scripted, only = args[1:], WATCHDOG_NAME, False, False, False
    while rest:
        if rest[0] == "--install" and not install:
            install, rest = True, rest[1:]
        elif rest[0] == "--conductor-only" and not only:
            only, rest = True, rest[1:]
        elif rest[0] == "--pass" and not scripted:
            scripted, rest = True, rest[1:]
        elif rest[0] == "--session" and len(rest) > 1 and NAME.fullmatch(rest[1]):
            name, rest = rest[1], rest[2:]
        else:
            return None
    return name, install, scripted, only


def install_line(root, name: str, platform: str, scripted: bool = False) -> str:
    """The one scheduler line that runs a watchdog pass every 30 minutes (a scripted pass every
    10, ADR-0554); printed, never run."""
    named = "" if name == WATCHDOG_NAME else f" --session {name}"
    named += " --pass" if scripted else ""
    minutes = JOB_MINUTES if scripted else WATCHDOG_MINUTES
    folder = str(Path(root).resolve())
    if platform == "win32":
        run = (
            f'cmd /c cd /d \\"{folder}\\" && git fetch -q origin && '
            f"python scripts\\agk\\conductor.py watchdog{named}"
        )
        return f'schtasks /Create /SC MINUTE /MO {minutes} /TN "{WATCHDOG_TASK}" /TR "{run}" /F'
    return (
        f"*/{minutes} * * * * cd {shlex.quote(folder)} && git fetch -q origin && "
        f"python3 scripts/agk/conductor.py watchdog{named}"
    )


def builder_memory(root) -> int | None:
    """`builder_memory_gb` as the plan reads it: the smaller of `[flow]` and `[capacity]`."""
    flow_max = session.flow_int(root, "max_builders", session.MAX_BUILDERS, 1)
    return session_plan.ceilings(root, flow_max)["builder_memory_gb"]


def memory_line(root) -> tuple[str, bool]:
    """(the printed line, whether the memory allows one more session)."""
    per = builder_memory(root)
    free = common.available_memory()
    shown = "unknown" if free is None else f"{free // session_plan.GIB} GB available"
    line = f"watchdog: memory {shown}, builder_memory_gb {per if per else 'unset'}"
    return line, not (per and free is not None and free < per * session_plan.GIB)


def watchdog(root, name: str, scripted: bool = False, only: bool = False) -> int:
    """One pass: start the conductor through the adapter when its lease is free or expired; with
    `scripted` (`--pass`), the scripted pass of ADR-0554; with `only`, no builder pass."""
    if session.paused_default(root):
        print("watchdog: agk paused; nothing started")
        return 0
    branch = launch.default_branch(root)
    try:  # brief #2548: the adapter the supervisor reads, refused naming its setting
        here = launch.start_settings(root)
        main_ = launch.start_settings(root, f"origin/{branch}")
    except CheckError as exc:
        print(f"watchdog: nothing started: {exc}")
        return 1
    if not (here[0] and here[1]) or here != main_:
        print(f"watchdog: nothing started: no adapter to start a conductor {WATCHDOG_SETTINGS}")
        return 1
    issue = plan_issue(root)
    if issue is None:
        print(f"watchdog: nothing started: {LEASE_OFF}")
        return 1
    repo = session.repo_name(root)
    try:  # brief #2492 answer 1: each side of a laptop with WSL starts jobs with its own adapter
        own, setting = launch.side_adapter(Path(root))
    except CheckError as exc:
        print(f"watchdog: nothing started: {exc}")
        return 1
    if setting is not None and own is None:
        print(f"watchdog: nothing started: this side has no adapter (setting: {setting})")
        return 1
    adapter = own or here[1]
    if not scripted:
        code = watchdog_once(root, name, repo, adapter, issue)
        if not only:  # brief #1355 (ADR-0568): the builders after the conductor
            builder_pass(root, repo, adapter)
        return code
    with autopilot_lock(root) as mine:  # brief #1387: two passes of a machine never overlap
        if not mine:
            print(f"watchdog: another pass holds the lock {AUTOPILOT_LOCK}; nothing started")
            return 0
        works, said = launch.side_pass(Path(root), repo, spend=side_spend(root))  # brief #2492
        if said:
            print(f"watchdog: {said}")
        if not works:
            return 0
        code = watchdog_pass(root, name, repo, adapter)
        if not only:
            builder_pass(root, repo, adapter)
        return code


def side_spend(root) -> int | None:
    """This side's tokens of the UTC day for its heartbeat, read only on a laptop with two sides
    (brief #2492 answer 6); None elsewhere or when unknown."""
    import autopilot  # imported here: autopilot imports this module

    try:
        if launch.supervisor_side() is None or config.autopilot_settings(root)["primary"] is None:
            return None
    except CheckError:
        return None
    return autopilot.own_spend(Path(root), datetime.now(UTC).date())


def supervisor_sweep_lines(root, now: datetime) -> list[str]:
    """The `supervisor:` line of `agk status`, in the sweep too (brief #2492 answer 5); [] on a
    machine without two sides or when it cannot be read."""
    import autopilot  # imported here: autopilot imports this module

    try:
        return autopilot.supervisor_lines(Path(root), now)
    except (CheckError, OSError):
        return []


def refused_here(root) -> bool:
    """Brief #1449 (ADR-0607): True, with its one line printed, when this machine's login
    is not a listed verdict author: the kit starts no conductor here; builders still run."""
    refused = launch.conductor_refusal(Path(root))
    if refused:
        print(f"watchdog: {refused}")
    return refused is not None


def watchdog_once(root, name: str, repo: str, adapter: str, issue: int) -> int:
    """Start the conductor through the adapter when its lease is free or expired (ADR-0525)."""
    holder = lease_holder(plan_comments(repo, issue), verdict_authors(root), datetime.now(UTC))
    if holder is not None:
        print(f"watchdog: lease held by {holder[0]} until {stamp_of(holder[1])}; nothing started")
        return 0
    print("watchdog: lease free")
    if refused_here(root):
        return 0
    line, allowed = memory_line(root)
    print(line)
    if not allowed:
        print(
            "watchdog: nothing started: free memory is below one builder "
            "(setting: builder_memory_gb)"
        )
        return 1
    if not conductor_gate(root):  # brief #1409: one conductor per machine
        return 0
    env = {k: v for k, v in os.environ.items() if k not in ("AGK_BRIEF", "AGK_BUILD")}
    env.update(launch.QUIET, **JOB_RECORD)
    env.update(AGK_SESSION=name, AGK_ROLE="conductor", AGK_AGENT="conductor", AGK_TIER="strongest")
    try:
        done = subprocess.run(  # nosec B603 - the person's own command, split, no shell
            shlex.split(adapter),
            input=WATCHDOG_PROMPT.format(name=name, repo=repo),
            text=True,
            encoding="utf-8",
            env=env,
            capture_output=True,
            cwd=root,
        )
    except OSError:
        print(f"FAIL conductor: the adapter cannot be run for {name}", file=sys.stderr)
        return 1
    if done.returncode != 0:
        print(f"FAIL conductor: the adapter failed for {name}", file=sys.stderr)
        return 1
    print(f"watchdog: started {name}")
    return 0


# --- the scripted pass: a model only when there is work (brief #1310 answer 3, ADR-0554) ---------

JOB_MINUTES = 10
JOB_DAY = timedelta(hours=24)  # one job a day still posts the conductor's report
JOB_STATE = "watchdog.json"  # beside the lease mark, in the git directory: never tracked
AGE = re.compile(r"\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?Z|\b\d+(?:s|m|h|d|min| min)\b")
JOB_PROMPT = (
    "You are the AGK conductor {name} for repository {repo}, started by the local watchdog's "
    "scripted pass (`python3 scripts/agk/conductor.py watchdog --pass`) because {why}. Your role "
    "is `.claude/agents/conductor.md` on the default branch: read it, `CLAUDE.md`, "
    "`constitution/principles.md` and `config/session-rules.md` first and follow them exactly. "
    "The watchdog holds the lease under {name} between passes: renew it first with "
    "`python3 scripts/agk/conductor.py lease --take {name}`, again before a step that may pass 10 "
    "minutes, and do not release it while work remains: while you renew it the watchdog starts "
    "no other job. "
    "Do one pass: `python3 scripts/agk/session.py queue --role conductor`, then "
    "`python3 scripts/agk/session.py review-queue --all` and the pass on its "
    "lines, then the plan's starts and the sweep's lines; schedule no wake, start no loop, and "
    "end when the pass is done.\n" + launch.CONDUCTOR_NOTE
)


def pass_state_file(root) -> Path | None:
    mark = lease_mark(root)
    return None if mark is None else mark.parent / JOB_STATE


def pass_state(root) -> dict:
    """The fingerprint, sweep digest and time of the last job started (an empty dict when none)."""
    found = pass_state_file(root)
    try:
        data = json.loads(found.read_text(encoding="utf-8")) if found else {}
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def pass_facts(root) -> tuple[str, bool, str, str]:
    """(the review queue's fingerprint, whether the plan starts a brief, the digest of the sweep's
    lines without their ages and times, the sweep's text), each run as the script it is;
    CheckError when one fails."""
    code, said = session.quietly(session.review_queue, root, "--fingerprint")
    if code or not said.startswith("fingerprint "):
        raise CheckError("the review queue cannot be read")
    code, planned = session.quietly(session_plan.plan, root, False, False, False)
    if code not in (0, 1):
        raise CheckError("the plan cannot be read")
    starts = any(re.match(r"Start [1-9]\d*:", line) for line in planned.splitlines())
    code, swept = session.quietly(sweep, root)
    if code:
        raise CheckError("the sweep cannot be read")
    lines = sorted(AGE.sub("", line).strip() for line in swept.splitlines() if line.strip())
    digest = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()
    return said.split()[1], starts, digest, swept


def keep_state(root, state: dict) -> None:
    found = pass_state_file(root)
    if found is not None:
        found.parent.mkdir(parents=True, exist_ok=True)
        found.write_text(json.dumps(state) + "\n", encoding="utf-8")


# --- the tier of a pass (brief #1359, ADR-0571) ---------------------------------------------

STRONG = ("strongest", "high")
ROUTINE = ("mid", "medium")
SPEC_OR_ADR = ("docs/specs/", "docs/adr/")
QUEUED = re.compile(r"#(\d+) [0-9a-f]{0,40} ?review: ")
BRIEF_ASKED = re.compile(r"#(\d+) question on a brief")
ESCALATION = re.compile(r"escalate: #(\d+) (\S.*)")
JOB_LOG = ".agk-session.log"  # the POSIX adapter's log of a background job, in its worktree
TIER_NOTE = (
    "You run this pass on the `{tier}` tier at `{effort}` effort: name it in the `Read:` line of "
    "each verdict you post as `tier: {tier}`.\n"
)
MID_NOTE = (
    "On the `mid` tier, post no verdict on a pull request that changes a protected path class, "
    "adds or changes a spec or ADR, is a first review (no verdict on it yet), carries "
    "a `Question:`, a `Correction:` or a disagreement between verdicts, or is an intake, nor on "
    "one whose verdict you are unsure of: end your pass with one line `escalate: #<n> <reason>` "
    "for each, and the watchdog runs one strongest pass for them at once.\n"
)


def pass_classes(root) -> list[str]:
    """The protected path classes of `config/protected-paths.txt` (none when it cannot be read)."""
    try:
        text = (Path(root) / "config" / "protected-paths.txt").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    return [x.strip() for x in text.splitlines() if x.strip() and not x.startswith("#")]


def queued_items(root, repo: str) -> list[dict]:
    """The queue a job is handed: each pull request `review-queue --all` lists for review, with its
    title, author, changed paths and comments, and each question on a brief;
    CheckError when one cannot be read."""
    code, listed = session.quietly(session.review_queue, root, "--all")
    if code:
        raise CheckError("the review queue cannot be read")
    found: list[dict] = []
    for line in (x.strip() for x in listed.splitlines()):
        if asked := BRIEF_ASKED.fullmatch(line):
            found.append({"number": int(asked.group(1)), "brief_question": True})
            continue
        if not (queued := QUEUED.match(line)):
            continue
        n = int(queued.group(1))
        pr = session.gh(f"repos/{repo}/pulls/{n}")
        files = session.pages(f"repos/{repo}/pulls/{n}/files")
        said = session.pages(f"repos/{repo}/issues/{n}/comments")
        if not isinstance(pr, dict) or files is None or said is None:
            raise CheckError(f"#{n} cannot be read")
        found.append(
            {
                "number": n,
                "title": str(pr.get("title") or ""),
                "author": str((pr.get("user") or {}).get("login") or ""),
                "paths": [str(f.get("filename") or "") for f in files if isinstance(f, dict)],
                "comments": said,
            }
        )
    return found


def strongest_reasons(one: dict, classes: list[str], authors: list[str]) -> list[str]:
    """Why one queued item needs the strongest tier (brief #1359 answer 1); [] for a routine one."""
    n = one["number"]
    if one.get("brief_question"):
        return [f"#{n} question on a brief"]
    paths, out = one.get("paths") or [], []
    if any(p == c or (c.endswith("/") and p.startswith(c)) for p in paths for c in classes):
        out.append(f"#{n} changes a protected path class")
    if any(p.startswith(SPEC_OR_ADR) for p in paths):
        out.append(f"#{n} adds or changes a spec or ADR")
    counted = session.counted_authors(authors, one.get("author")) or []
    allowed = {a.lstrip("@").lower() for a in counted}
    said = sorted(
        one.get("comments") or [], key=lambda c: (str(c.get("created_at") or ""), c.get("id") or 0)
    )
    marks = [
        (c, m)
        for c in said
        if session.author_of(c) in allowed
        and (m := session.HEAD_VERDICT.fullmatch(session.first_line(c)))
    ]
    if not marks:  # Q-1359-3: every first review stays on the strongest tier
        out.append(f"#{n} first review")
    after = said[said.index(marks[-1][0]) + 1 :] if marks else said
    for kind in ("Question:", "Correction:"):
        if any(session.first_line(c).startswith(kind) for c in after):
            out.append(f"#{n} carries a {kind}")
    kinds: dict[str, set[str]] = {}
    for _, m in marks:
        if m.group(2):
            kinds.setdefault(m.group(2)[:7], set()).add(m.group(1))
    if any(len(v) > 1 for v in kinds.values()):
        out.append(f"#{n} disagreement between verdicts")
    if str(one.get("title") or "").startswith("Intake:"):
        out.append(f"#{n} is an intake")
    return out


def tier_for_pass(root, repo: str, items: list | None = None) -> tuple[str, str, list[str]]:
    """(tier, effort, why) of the next job: the pin, else `strongest` at `high` when any queued
    item needs it or the queue cannot be read, else `mid` at `medium` (brief #1359 answers 1-3).
    ITEMS is the queue the supervisor already read (brief #1387), else it is read here."""
    try:
        if config.conductor_pin(root):
            return (*STRONG, ["pinned by [models] conductor"])
    except CheckError as exc:
        return (*STRONG, [str(exc)])
    try:
        items = queued_items(root, repo) if items is None else items
    except CheckError:
        return (*STRONG, ["the queue cannot be read"])
    classes, authors = pass_classes(root), verdict_authors(root)
    why = [r for one in items for r in strongest_reasons(one, classes, authors)]
    return (*(STRONG if why else ROUTINE), why)


def escalations(text: str) -> list[tuple[str, str]]:
    """The `escalate: #<n> <reason>` lines a mid job ended with, in order."""
    found = (ESCALATION.fullmatch(x.strip()) for x in (text or "").splitlines())
    return [(m.group(1), m.group(2).strip()) for m in found if m]


def logged_escalations(root, name: str, state: dict) -> list[tuple[str, str]]:
    """The escalations in the log of the last job when it ran on `mid` and the log is newer than
    its start (a background job of the POSIX adapter; the Windows adapter keeps none, Q-1359-2)."""
    start = when(str(state.get("job_at") or ""))
    found = launch.worktree_of(Path(root), name) / JOB_LOG
    if state.get("tier") != "mid" or start is None:
        return []
    try:
        if found.stat().st_mtime < start.timestamp():
            return []
        return escalations(found.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return []


def start_job(root, adapter: str, name: str, repo: str, why: str, tier: tuple) -> str | None:
    """Call the adapter once for one conductor job on TIER (tier, effort); its standard
    output, or None when it cannot be run or fails."""
    env = {k: v for k, v in os.environ.items() if k not in ("AGK_BRIEF", "AGK_BUILD")}
    env.update(launch.QUIET, **JOB_RECORD)
    env.update(AGK_SESSION=name, AGK_ROLE="conductor", AGK_AGENT="conductor")
    env.update(AGK_TIER=tier[0], AGK_EFFORT=tier[1])
    if token := own_token(root):  # brief #2439 answer 4: the job renews the pass's own lease
        env[LEASE_ENV] = token
    prompt = JOB_PROMPT.format(name=name, repo=repo, why=why)
    prompt += TIER_NOTE.format(tier=tier[0], effort=tier[1])
    prompt += MID_NOTE if tier[0] == "mid" else ""
    try:
        done = subprocess.run(  # nosec B603 - the person's own command, split, no shell
            shlex.split(adapter),
            input=prompt,
            text=True,
            encoding="utf-8",
            env=env,
            capture_output=True,
            cwd=root,
        )
    except OSError:
        print(f"FAIL conductor: the adapter cannot be run for {name}", file=sys.stderr)
        return None
    if done.returncode != 0:
        print(f"FAIL conductor: the adapter failed for {name}", file=sys.stderr)
        return None
    return done.stdout or ""


def escalate(root, adapter: str, name: str, repo: str, found: list) -> bool:
    """One strongest job for the escalations of a mid pass (brief #1359 answer 2)."""
    for n, reason in found:
        print(f"watchdog: escalated #{n} to strongest: {reason}")
    named = "; ".join(f"#{n} ({reason})" for n, reason in found)
    why = f"a mid pass escalated {named}: review these first"
    return start_job(root, adapter, name, repo, why, STRONG) is not None


def job_running(root, repo: str, name: str, state: dict, now: datetime) -> bool:
    """Whether the last job may still run (fix list comment 6889113783 item 2): within its first
    lease window, or while the lease under its name was renewed since the script's own last take
    (the job renews it as it works and never releases it; it lapses `LEASE_MINUTES` after the job
    ends)."""
    start = when(str(state.get("job_at") or ""))
    if start is None:
        return False
    if now < start + timedelta(minutes=LEASE_MINUTES):
        return True
    issue = plan_issue(root)
    holder = (
        None
        if issue is None
        else lease_holder(plan_comments(repo, issue), verdict_authors(root), now)
    )
    return (
        holder is not None and holder[0] == name and stamp_of(holder[1]) != state.get("own_until")
    )


# --- the supervisor (brief #1387, SPEC-0064 build (b), ADR-0585) -----------------------------

AUTOPILOT_LOCK = "autopilot"  # the machine's lock.py lock: two passes never overlap (rule 2)
AUTOPILOT_WAIT = 120  # seconds a pass waits for another pass of this machine, then starts nothing
FULL_EVERY = timedelta(minutes=30)  # a full read at least this often, for the waits that age
LOW_LIMIT = 200  # GitHub's core calls left below which a pass starts nothing (rule 12)
STEWARD_SESSION = re.compile(r"^STEWARD: .*--session (\S+)", re.M)


@contextlib.contextmanager
def autopilot_lock(root):
    """Hold the lock `autopilot` for one pass; yields whether it was taken within the wait."""
    import socket
    import uuid

    import lock

    try:
        held = lock.lock_folder(Path(root), AUTOPILOT_LOCK)
        limit = lock.stale_minutes(Path(root))
    except lock.Usage:
        print("watchdog: the lock autopilot cannot be read (setting: lock_dir)", file=sys.stderr)
        yield False
        return
    owner = {"session": os.environ.get("AGK_SESSION") or AUTOPILOT_LOCK, "pid": os.getpid(),
             "host": socket.gethostname(), "started": stamp_of(datetime.now(UTC)),
             "token": uuid.uuid4().hex}  # fmt: skip
    with contextlib.redirect_stdout(sys.stderr):
        taken = lock.take(held, AUTOPILOT_LOCK, owner, limit, AUTOPILOT_WAIT)
    try:
        yield taken is not None
    finally:
        if taken is not None:
            lock.clear_if_same(taken, owner["token"])


def pulls_digest(pulls: list) -> str:
    """The open pull requests' numbers, heads, drafts and labels, as one digest."""
    rows = sorted(
        (p.get("number") or 0, str((p.get("head") or {}).get("sha") or ""), bool(p.get("draft")),
         sorted(str(x.get("name")) for x in p.get("labels") or [] if isinstance(x, dict)))
        for p in pulls if isinstance(p, dict)
    )  # fmt: skip
    return hashlib.sha256(json.dumps(rows).encode("utf-8")).hexdigest()


def change_reads(root, repo: str, state: dict, now: datetime) -> tuple[bool, str | None]:
    """(whether nothing changed since the last full read, the open pull requests' digest): the
    issues and comments changed since then, but the lease marker's own edits, and the open pull
    requests (brief #1387 answer 1). Never quiet after `FULL_EVERY`, before a first full read,
    when the 24-hour job is due outside a stop rule, or when a read fails."""
    found = session.pages(f"repos/{repo}/pulls?state=open")
    digest = None if found is None else pulls_digest(found)
    seen, last = when(str(state.get("seen_at") or "")), when(str(state.get("job_at") or ""))
    due = state.get("quiet") is None and (last is None or now - last >= JOB_DAY)
    if digest is None or digest != state.get("pulls") or seen is None or due:
        return False, digest
    if now - seen >= FULL_EVERY:
        return False, digest
    since = seen.timestamp()
    issues = session.pages(
        f"repos/{repo}/issues?state=all&since={session.stamp_iso(since - session.SKEW)}"
    )
    comments = session.changed_comments(repo, since)
    if issues is None or comments is None:
        return False, digest
    plan = plan_issue(root)
    moved = [i for i in issues if isinstance(i, dict) and i.get("number") != plan]
    said = [c for c in comments if not LEASE_LINE.fullmatch(session.first_line(c))]
    return not moved and not said, digest


def stop_reason(root, repo: str, starts: bool, steward: str | None, swept: str):
    """(the stop rule that holds or None, the queue read for the tier) (rule 12, brief #1387
    answer 3); paused and memory are the pass's own checks. A queue that cannot be read is no
    stop. No job of this build is an owner-only step, so the owner's rest hours stop none."""
    try:
        items = queued_items(root, repo)
    except CheckError:
        items = None
    if items == [] and not starts and not steward:
        if any(x.strip().startswith("NEEDS-YOU:") for x in swept.splitlines()):
            return "every remaining item waits on the owner", items
        return "no brief is ready and nothing waits on AGK", items
    rate = session.rate_state()
    if rate is not None and rate[0] is not None and rate[0] < LOW_LIMIT:
        return "the GitHub limit is low", items
    return None, items


def steward_due(state: dict, swept: str, now: datetime) -> str | None:
    """The session of the `STEWARD:` line, unless this machine started it within the hour."""
    found = STEWARD_SESSION.search(swept)
    at = when(str(state.get("steward_at") or ""))
    if not found or (state.get("steward") == found[1] and at and now - at < RESTART_GAP):
        return None
    return found[1]


def open_steward(root) -> bool:
    """A live steward of this machine: a job record of kind `steward`, or a person's own
    `claude --agent steward` process (rule 6)."""
    import autopilot  # imported here: autopilot imports this module

    for worktree, record in local_records(root):
        alive = not launch.exited(worktree, record) and launch.process_alive(record["pid"])
        if record.get("kind") == "steward" and alive:
            return True
    table = autopilot.claude_processes() or []
    return any(autopilot.is_claude(args) and "--agent steward" in args for _, _, args in table)


def start_steward(root, adapter: str, name: str) -> bool:
    """One steward job through `launch.py role`, marked `AGK_STEWARD_START=conductor`, which
    answers from evidence only and relays and approves nothing (SPEC-0063 rule 4)."""
    args = ["role", "--role", "steward", "--session", name, "--adapter", adapter]
    return launch.role_main(args, root=Path(root), extra={"AGK_STEWARD_START": "conductor"}) == 0


def record_health(started: dict, now: datetime) -> None:
    """The pass's one line in the temp folder's health file (rule 10); never fails the pass."""
    import autopilot  # imported here: autopilot imports this module

    with contextlib.suppress(OSError, CheckError):
        autopilot.append_health({"started": started}, now)


CLEARED_WHY = "a cleared head is not merged"  # brief #2058 answer 3
CLEARED_LINE = re.compile(r"#([1-9]\d*) ([0-9a-f]{7}) cleared, not merged")


def cleared_due(root, repo: str, state: dict) -> dict[str, str] | None:
    """The `cleared, not merged` heads of the review queue (`session.review_queue --all`), as
    {number: "<head7> <default-branch commit>"}, when one differs from what STATE kept for it
    (brief #2058 answer 3, ADR-0856), so a held cleared head is retried once per new head or
    default-branch commit, never every pass; None when none differs, or when the queue or the
    default branch's commit cannot be read."""
    try:
        code, said = session.quietly(session.review_queue, root, "--all")
    except CheckError:
        return None
    lines = [m for line in said.splitlines() if (m := CLEARED_LINE.fullmatch(line.strip()))]
    if code or not lines:
        return None
    found = session.gh(f"repos/{repo}/commits/{launch.default_branch(root)}")
    base = found.get("sha") if isinstance(found, dict) else None
    if not isinstance(base, str) or not base:
        return None
    seen = {m.group(1): f"{m.group(2)} {base}" for m in lines}
    kept = state.get("cleared")
    if not isinstance(kept, dict):
        kept = {}
    return seen if any(kept.get(n) != v for n, v in seen.items()) else None


def release_idle(root, name: str) -> None:
    """Release the lease this pass took and started no conductor job under (brief #2526
    answer 3); a refusal (another holder took it meanwhile) or a failed read is printed and
    changes no exit. Kept while a conductor of this name runs here: a job of an earlier pass
    shares its token (`LEASE_ENV`) and may still rely on it (ADR-1031 decision 3)."""
    if any(found[0] == name for found in launch.live_conductors(Path(root))):
        print(f"watchdog: lease kept: conductor {name} still runs on this machine")
        return
    try:
        code, said = session.quietly(lease, root, "--release", name)
    except CheckError as exc:
        code, said = 1, str(exc)
    print("watchdog: lease released (no job started)" if code == 0
          else f"watchdog: lease not released: {said}")  # fmt: skip


REVIEW_WHY = "a pull request waits for a verdict (#{n}, {k} waiting)"  # brief #2526 answer 2


def pass_reviews(root, repo: str, now: datetime) -> list[int]:
    """The pull requests `review_due` finds waiting for a verdict, read within the pass, when
    `[autopilot] mode` lets a review job start (an owner job: the budget never stops it); []
    with the line said when a read fails or the mode is `off` (brief #2526 answers 2 and 5)."""
    import autopilot  # imported here: autopilot imports this module

    try:
        due = review_due(*review_records(root, repo))
        allowed, why = autopilot.job_allowed(Path(root), "review", now) if due else (True, "")
    except CheckError as exc:
        print(f"watchdog: no review reason: {exc}")
        return []
    if not allowed:
        print(f"watchdog: review not started: {why}")
        return []
    return due


def watchdog_pass(root, name: str, repo: str, adapter: str) -> int:
    """Hold the lease, run the scripts of the pass, start one conductor job only when needed and
    never a second one while the last may still run; start the steward job of a waiting question
    (brief #1387); start nothing while nothing changed or a stop rule holds."""
    state, now = pass_state(root), datetime.now(UTC)
    if job_running(root, repo, name, state, now):
        for line in owner_pass(root, repo, now):  # brief #1534 answer 6: the safety net
            print(line)
        print(f"watchdog: job {name} still running; nothing started")
        return 0
    quiet, digest = change_reads(root, repo, state, now)
    if quiet and after_merge_due(root, state):  # brief #2413 answer 10: a new tip is a change
        quiet = False
    if quiet and status_due(root, state, now):  # brief #2428 answer 2: a run waits on a new tip
        quiet = False
    if quiet:  # brief #1387 answer 1: no lease, no plan, no sweep and no model
        print("watchdog: nothing changed; no job started")
        record_health({}, now)
        return 0
    if refused_here(root):  # before the lease: a member's machine posts no marker
        record_health({}, now)
        return 0
    code, said = session.quietly(lease, root, "--take", name, False)
    if code:
        if plan_issue(root) is None:  # brief #2449 answer 7: personal mode needs no lease
            pass_scan(root, repo, name, state, now, leased=False)
            keep_state(root, state)
        print(f"watchdog: {said}; nothing started")
        return 0 if code == merge_cleared.EXIT_HELD else 1
    started: dict[str, int] = {}
    try:
        issue = plan_issue(root)
        holder = (
            None
            if issue is None
            else lease_holder(plan_comments(repo, issue), verdict_authors(root), now)
        )
        state["own_until"] = stamp_of(holder[1]) if holder else None  # the script's own take
        if holder and holder[0] == name:  # brief #2444 answer 5: only the lease holder writes
            plan_pass(root, state, now)
            after_merge_pass(root, repo, state)  # brief #2413: a person's merge, events or off
            pass_scan(root, repo, name, state, now)  # brief #2449: where no workflow scans
        keep_state(root, state)
        try:
            fingerprint, starts, swept, sweep_text = pass_facts(root)
        except CheckError as exc:
            print(f"watchdog: nothing started: {exc}")
            return 1
        pass_status(root, state, sweep_text)  # brief #2428 answer 2: detached, never waited on
        keep_state(root, state)
        read = {"seen_at": stamp_of(now), "pulls": digest}
        last = when(str(state.get("job_at") or ""))
        logged = logged_escalations(root, name, state) if not state.get("log_read") else []
        steward = steward_due(state, sweep_text, now)
        waiting = pass_reviews(root, repo, now)  # brief #2526 answer 2
        early = None
        if light_numbers(sweep_text):  # brief #2056 answer 2: before the `why` test, no model
            early = stop_reason(root, repo, starts or bool(waiting), steward, sweep_text)
            if early[0] is None:
                pass_reprove(root, repo, state, sweep_text)
                keep_state(root, state)
        cleared = cleared_due(root, repo, state)
        review = REVIEW_WHY.format(n=waiting[0], k=len(waiting)) if waiting else ""
        why = [
            text
            for text, yes in (
                ("the queue changed", fingerprint != state.get("fingerprint")),
                ("the plan starts a brief", starts),
                ("a sweep line changed", swept != state.get("sweep")),
                ("no job ran for 24 hours", last is None or now - last >= JOB_DAY),
                (CLEARED_WHY, cleared is not None),
                (review, bool(waiting)),
            )
            if yes
        ]
        if not why and not logged and not steward:
            if state.get("tier") == "mid" and not state.get("log_read"):
                state["log_read"] = True  # the last job ended without an escalation
            state.update(read)
            keep_state(root, state)
            print("watchdog: nothing changed; no job started")
            record_health({}, now)
            return 0
        stop, items = early or stop_reason(root, repo, starts or bool(waiting), steward, sweep_text)
        if stop:  # rule 12: said once, checked again on every pass
            said_before = stop == state.get("quiet")
            print("watchdog: no job started; the stop rule still holds" if said_before
                  else f"watchdog: quiet: {stop}")  # fmt: skip
            state.update(read, quiet=stop)
            keep_state(root, state)
            record_health({}, now)
            return 0
        state.pop("quiet", None)
        line, allowed = memory_line(root)
        print(line)
        if not allowed:
            print(
                "watchdog: nothing started: free memory is below one builder "
                "(setting: builder_memory_gb)"
            )
            return 1
        if (why or logged) and conductor_gate(root, now):  # brief #1409: one per machine
            code = conductor_job(root, name, repo, adapter, (state, now, why, logged, items))
            if code:
                return code
            state.update(fingerprint=fingerprint, sweep=swept)
            if cleared is not None:  # kept only once a job was started on it (brief #2058)
                state.update(cleared=cleared)
            started["conductor"] = 1
        if steward:
            if open_steward(root):
                print("watchdog: steward open; no steward job started")
            elif start_steward(root, adapter, steward):
                print(f"watchdog: steward job started {steward}")
                state.update(steward=steward, steward_at=stamp_of(now))
                started["steward"] = 1
        state.update(read)
        keep_state(root, state)
        record_health(started, now)
        return 0
    finally:  # brief #2526 answer 3: the lease is never kept idle, whatever path ended the pass
        if "conductor" not in started:
            release_idle(root, name)


# --- the local dependency scan (SPEC-0054 rule 6, amendment 206 item 4; brief #2449) ----------

SCAN_TITLE = "Known weaknesses in pinned components"  # SPEC-0054 rule 8
SCAN_LABEL = "agk-supply-chain"
SCAN_CLEAN = "critical 0, high 0, medium 0, low 0, unknown 0"
SIDECAR_SCAN = "supply-chain.md"  # personal mode: the body stays in the sidecar, nothing posted
SCANNER_FAILED = "the scanner failed"  # a run that started and gave no result
SCAN_RETRY = timedelta(hours=1)  # a failed run holds the heavy lock: not again on every pass


def scan_place(root) -> str | None:
    """Where the pass scans: `personal`, `local` (`execution = "local"` or the clean layout), or
    None where a workflow runs the scan (`hosted`, `hybrid`, `pool`: build (d)'s step)."""
    if personal_forge(root):
        return "personal"
    try:
        data = tomllib.loads((Path(root) / "agk.toml").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    kit = data.get("kit")
    plugin = isinstance(kit, dict) and kit.get("layout") == "plugin"
    return "local" if data.get("execution") == "local" or plugin else None


def run_scan(root, name: str, folder: Path) -> tuple[int, str]:
    """`sbom.py scan` under the heavy lock (never beside a builder's proof; a held lock waits at
    most a minute and the scan stays due), writing `result.json` and `bom.json` in FOLDER."""
    here = Path(__file__).resolve().parent
    argv = [sys.executable, str(here / "lock.py"), "run", "--name", "heavy", "--session", name,
            "--timeout", "60", "--", sys.executable, str(here / "sbom.py"), "scan",
            "--out", str(folder / "result.json"), "--bom", str(folder / "bom.json")]  # fmt: skip
    try:
        done = subprocess.run(  # nosec B603 - fixed argument list, no shell
            argv,
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=1200,
        )
    except (OSError, subprocess.SubprocessError):
        return 1, SCANNER_FAILED
    lines = done.stdout.strip().splitlines()
    if done.returncode == 0:
        return 0, lines[-1] if lines else ""
    said = next((x for x in reversed(lines) if x.startswith("not run: ")), None)
    if said is None and any(x.startswith("lock heavy: not taken") for x in lines):
        return done.returncode, "the heavy lock is held"
    return done.returncode, said.removeprefix("not run: ") if said else SCANNER_FAILED


def keep_scan_issue(
    repo: str, body: str, folder: Path, clean: bool = False, unreadable: bool = False
) -> tuple[bool, str]:
    """Rule 8 by REST: edit the lowest open issue of the label and title in place, else open one
    for findings; with no finding (CLEAN) or an UNREADABLE result none is opened, each said as
    what it is, and the pass never closes one. The body goes in a file of FOLDER: a command line
    has a length limit (32767 characters on Windows). Returns whether GitHub could be read and
    written, and the pass's line."""
    start = "scan: the result cannot be read; " if unreadable else "scan: "
    found = session.gh(f"repos/{repo}/issues?labels={SCAN_LABEL}&state=open&per_page=100")
    if not isinstance(found, list):
        return False, f"{start}the issue cannot be read; nothing posted"
    numbers = sorted(
        i["number"] for i in found
        if isinstance(i, dict) and i.get("title") == SCAN_TITLE and "pull_request" not in i
        and isinstance(i.get("number"), int)
    )  # fmt: skip
    if numbers:
        args = ["--method", "PATCH", f"repos/{repo}/issues/{numbers[0]}"]
    elif unreadable:
        return True, f"{start}nothing posted"
    elif clean:
        return True, f"{start}no known weakness; no issue opened"
    else:
        args = ["--method", "POST", f"repos/{repo}/issues", "-f", f"title={SCAN_TITLE}",
                "-f", f"labels[]={SCAN_LABEL}"]  # fmt: skip
    kept = folder / "issue.md"
    kept.write_bytes(body.encode("utf-8"))
    if merge_cleared.write_once([*args, "-F", f"body=@{kept}"])[0]:
        return False, f"{start}the issue cannot be written"
    return True, f"{start}issue {'#' + str(numbers[0]) + ' edited' if numbers else 'opened'}"


def scan_waits(state: dict, now: datetime) -> bool:
    """Whether the last scan failed (no result, an unreadable one, or an issue not read or written)
    less than SCAN_RETRY ago (a time ahead of NOW, a clock set back, holds nothing)."""
    failed = when(str(state.get("scan_failed") or ""))
    return failed is not None and timedelta(0) <= now - failed < SCAN_RETRY


def pass_scan(root, repo: str, name: str, state: dict, now: datetime, leased: bool = True) -> None:
    """Brief #2449: one scan when due (seven days, or a lock change), only where no workflow runs
    it; the result goes to rule 8's issue, or the sidecar in personal mode. A scan not run posts
    nothing and stays due; after a failed run, an unreadable result or an issue that cannot be read
    or written it stays due and starts again only SCAN_RETRY later. Without the lease (no plan
    issue) only personal mode scans."""
    import sbom  # imported here: the pass reads it only when a scan may be due

    place = scan_place(root)
    if place is None or session.paused_default(root):
        return
    if not leased and place != "personal":
        if not state.get("scan_off"):
            print("scan: not run (setting: flow.plan_issue)")
            state["scan_off"] = True
        return
    try:
        digest = sbom.lock_digest(Path(root))
    except CheckError:
        print("scan: not run: the lock files cannot be read")
        return
    if not sbom.scan_due(state.get("scan"), now, digest) or scan_waits(state, now):
        return
    with tempfile.TemporaryDirectory() as made:
        folder = Path(made)
        code, said = run_scan(root, name, folder)
        if code:
            if said == SCANNER_FAILED:  # a missing or other scanner returns at once: no wait
                state["scan_failed"] = stamp_of(now)
            print(f"scan: not run: {said}")
            return
        code, body = sbom.findings(str(folder / "result.json"), str(folder / "bom.json"))
        clean = code == 0 and body.split("\n", 1)[0] == SCAN_CLEAN
        if clean:
            short = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
                ["git", "rev-parse", "--short", "HEAD"],
                cwd=root,
                capture_output=True,
                text=True,
                encoding="utf-8",
            ).stdout.strip()
            body = f"no known weakness at {short}\n\n{body}"
        body = sbom.cut_body(body)
        if place == "personal":
            (Path(root) / SIDECAR_SCAN).write_text(body + "\n", encoding="utf-8")
            kept, line = True, f"scan: kept in the sidecar's {SIDECAR_SCAN}"
        else:
            kept, line = keep_scan_issue(repo, body, folder, clean=clean, unreadable=code != 0)
    if code == 0 and kept:
        state["scan"] = {"at": stamp_of(now), "locks": digest}
        state.pop("scan_failed", None)
    else:  # an unreadable result, or a finding not posted: due again in an hour
        state["scan_failed"] = stamp_of(now)
    print(line)


LIGHT_LINE = re.compile(r"re-prove: #([1-9]\d*) \S+ \(changed by #[1-9]\d*\) light")


def light_numbers(swept: str) -> list[int]:
    """The pull requests of the sweep's light `re-prove:` lines (SPEC-0050 amendment 171)."""
    found = {
        int(m[1]) for x in swept.splitlines() if (m := LIGHT_LINE.fullmatch(AGE.sub("", x).strip()))
    }
    return sorted(found)


def default_tip(root) -> str:
    """The last fetched tip of the default branch, or "" when it cannot be read."""
    try:
        return git_text(
            root, "rev-parse", f"refs/remotes/origin/{session.load_config(root)['default_branch']}"
        )
    except (CheckError, KeyError, OSError):
        return ""


# --- the after-merge step of the pass (brief #2413, ADR-0653 decision 5, amendment 190) -------

AFTER_MERGE_KEY = "after_merge"  # the default branch tip the step last checked, in the pass state
AFTER_MERGE_VALUES = ("events", "off")
AFTER_MERGE_LINE = "watchdog: after-merge: "
PERSON_RUN = "python3 scripts/agk/failures.py run --on default"


def after_merge_mode(root) -> str | None:
    """`events` or `off` when the step runs (brief #2413 answer 1): `actions` of agk.toml at
    `origin/<default branch>`, read by `config.actions_mode`; None under `full`, absent, a refused
    value (personal mode refuses any) or an unreadable setting, so the step does nothing."""
    try:
        branch = session.load_config(root)["default_branch"]
        value = config.actions_mode(Path(root), f"origin/{branch}")
    except (CheckError, KeyError, OSError):
        return None
    return value if value in AFTER_MERGE_VALUES else None


def after_merge_due(root, state: dict) -> bool:
    """Whether a new default-branch tip waits for the step (brief #2413 answer 10): one local git
    read, no GitHub call, so the pass's quiet test never sleeps through a person's merge."""
    if after_merge_mode(root) is None:
        return False
    tip = default_tip(root)
    return bool(tip) and tip != state.get(AFTER_MERGE_KEY)


def persons_merges(root, kept: str, tip: str) -> list[str] | None:
    """The first-parent commits after KEPT up to TIP, oldest first, whose message lacks
    `common.MERGED_BY` (a person's merge: the button, a phone, an admin's bypass, a direct push);
    None when KEPT is not an ancestor of TIP (a rewritten default branch) or git cannot read it."""
    if git_code(root, "merge-base", "--is-ancestor", kept, tip):
        return None
    try:
        text = git_text(root, "log", "--first-parent", "--reverse", "--format=%H%x00%B%x1e",
                        f"{kept}..{tip}")  # fmt: skip
    except CheckError:
        return []
    found = []
    for entry in text.split("\x1e"):
        sha, _, message = entry.strip().partition("\x00")
        if sha and common.MERGED_BY not in message:
            found.append(sha)
    return found


def merged_pull(repo: str, sha: str, branch: str) -> dict | None:
    """The merged pull request of SHA into BRANCH (`GET repos/{repo}/commits/{sha}/pulls`), {} for a
    direct push, None when GitHub refuses the read."""
    found = session.gh(f"repos/{repo}/commits/{sha}/pulls")
    if not isinstance(found, list):
        return None
    for item in found:
        base = item.get("base") if isinstance(item, dict) else None
        ref = base.get("ref") if isinstance(base, dict) else branch
        if isinstance(item, dict) and item.get("merged_at") and ref == branch:
            return item
    return {}


def close_red_green(repo: str, tip: str) -> None:
    """After a green run on TIP: each open red-branch issue gets one comment naming the commit and
    is closed as completed (Q-1555d-2: SPEC-0032 rule 7, "closes it when the default branch is green
    again"); a failed write is one line, retried on the next merge."""
    found = session.pages(f"repos/{repo}/issues?state=open&labels=agk-brief")
    if found is None:
        print(f"{AFTER_MERGE_LINE}the open issues cannot be read; the red-branch issue stays")
        return
    line = (
        f"The default branch is green again: governance passed on {tip} "
        f"({merge_cleared.commit_url(repo, tip)}), checked by the supervisor's after-merge pass."
    )
    for issue in merge_cleared.red_issues([i for i in found if isinstance(i, dict)]):
        endpoint = f"repos/{repo}/issues/{issue['number']}"
        args = ["--method", "PATCH", endpoint, "-f", "state=closed", "-f", "state_reason=completed"]
        posted = ["--method", "POST", f"{endpoint}/comments", "-f", f"body={line}"]
        if merge_cleared.write_once(posted)[0] or merge_cleared.write_once(args)[0]:
            print(f"{AFTER_MERGE_LINE}#{issue['number']} cannot be closed")
        else:
            print(f"{AFTER_MERGE_LINE}#{issue['number']} closed: the default branch is green")


def after_merge_pass(root, repo: str, state: dict) -> None:
    """Brief #2413 (ADR-0653 decision 5, amendment 190 item 2): under `actions = "events"` or
    `"off"`, on the lease holder's machine, unless paused: the health issues once per pass; for the
    person's merges between the kept tip and the fetched tip, each one's brief closed by
    `route.finish_brief` and one `merge_cleared.governance` run on the tip under the
    `merge-cleared` lock, red opening or updating the red-branch issue and green closing it. The
    first pass and a rewritten branch keep the tip and check nothing; the tip is kept only after
    the run finished, so an interrupted run is tried again on the next pass."""
    if after_merge_mode(root) is None:
        state.pop(AFTER_MERGE_KEY, None)
        return
    if session.paused_default(root):
        print(f"{AFTER_MERGE_LINE}agk paused; nothing checked")
        return
    import route  # imported here: route imports conductor's importers

    route.route_health(Path(root), repo, route.Labels(repo), False)
    tip, kept = default_tip(root), state.get(AFTER_MERGE_KEY)
    if not tip or tip == kept:
        return
    if not kept:  # Q-1555d-1: a pass never runs history
        state[AFTER_MERGE_KEY] = tip
        print(f"{AFTER_MERGE_LINE}tip {tip[:12]} kept; nothing checked")
        return
    merges = persons_merges(root, str(kept), tip)
    if merges is None:
        state[AFTER_MERGE_KEY] = tip
        print(f"{AFTER_MERGE_LINE}the default branch was rewritten; tip {tip[:12]} kept, nothing "
              f"checked; run `{PERSON_RUN}` to check it")  # fmt: skip
        return
    if not merges:
        state[AFTER_MERGE_KEY] = tip
        return
    data = session.load_config(root)
    branch = str(data.get("default_branch", "main"))
    body = ""
    for sha in merges:
        pull = merged_pull(repo, sha, branch)
        if pull is None:
            print(
                f"{AFTER_MERGE_LINE}{sha[:12]}: the pull request cannot be read; "
                "brief close skipped"
            )
            continue
        if sha == merges[-1]:
            body = str(pull.get("body") or "")
        number = pull.get("number")
        if isinstance(number, int):
            try:
                route.finish_brief(repo, number, False)
            except CheckError as exc:
                print(f"{AFTER_MERGE_LINE}#{number}: {exc}; brief close skipped")
    try:
        wait = merge_cleared.after_merge_seconds(data)
        with merge_cleared.merge_lock(Path(root)):
            step = merge_cleared.governance(Path(root), branch, tip, wait, body, repo)
    except Exception as exc:  # the run did not finish: the tip stays for the next pass
        print(f"{AFTER_MERGE_LINE}governance not finished on {tip[:12]} ({type(exc).__name__})")
        return
    if step is not None:
        filed = merge_cleared.file_red(repo, step, tip)
        print(f"{AFTER_MERGE_LINE}red on {tip[:12]} ({step}); the red-branch issue "
              f"{'opened or updated' if filed else 'cannot be written'}")  # fmt: skip
    else:
        print(f"{AFTER_MERGE_LINE}green on {tip[:12]}")
        close_red_green(repo, tip)
    state[AFTER_MERGE_KEY] = tip


def pass_reprove(root, repo: str, state: dict, swept: str) -> None:
    """Brief #2056 answer 2 (ADR-0854): the light re-prove of each light line, once per pull
    request, head and default branch tip (`state["reprove"]`), unless the kit is paused or the
    sweep names a red-branch issue. An exit 3 is the re-prove handover's; an error is printed."""
    if session.paused_default(root):
        print("watchdog: reprove: agk paused; nothing updated")
        return
    if any(x.strip().startswith("red-branch issue:") for x in swept.splitlines()):
        print("watchdog: reprove: the default branch is red; nothing updated")
        return
    kept = state.get("reprove")
    tried = dict(kept) if isinstance(kept, dict) else {}
    tip = default_tip(root)
    for n in light_numbers(swept):
        pull = session.gh(f"repos/{repo}/pulls/{n}")
        head = (
            str(((pull or {}).get("head") or {}).get("sha") or "") if isinstance(pull, dict) else ""
        )
        if not head:
            print(f"watchdog: reprove #{n}: the pull request cannot be read")
            continue
        if tried.get(str(n)) == f"{head} {tip}":
            continue
        tried[str(n)] = f"{head} {tip}"
        try:
            code, said = session.quietly(reprove, root, n, True)
        except (CheckError, merge_cleared.Held) as exc:
            code, said = 1, str(exc)
        print(f"watchdog: reprove #{n}: {said.splitlines()[-1] if said else f'exit {code}'}")
    state["reprove"] = tried


# --- requirement statuses follow their proof (brief #2428, ADR-0999, SPEC-0010 rule 28) --------

STATUS_LINE = "watchdog: status: "
STATUS_KEY = "status_run"  # the pass state: the pid and tip of the last run started
STATUS_RUN = "python3 scripts/agk/req_status.py report --save"
STATUS_TITLE = "Requirement status:"  # the conductor's one status-only pull request
STATUS_LOG = "req-status.log"
NOT_ON_TIP = "the main folder is not on the default branch tip"


def status_gate(root) -> tuple[int, str | None]:
    """(`[flow] status_hours`, the reason no run or line is due, or None). CheckError on a refused
    `status_hours`, naming the setting. No `[proof]` table: nothing can be proved, so nothing is
    due (brief #2428 answer 8)."""
    hours = config.status_hours(Path(root))
    if hours == 0:
        return hours, "off (setting: flow.status_hours)"
    try:
        if common.personal_table(Path(root)) is not None:
            return hours, "personal mode"
        if not common.proof_areas(Path(root)):
            return hours, "no [proof] table"
    except CheckError as exc:
        return hours, str(exc)
    if session.paused_default(root):
        return hours, "agk paused"
    return hours, None


def status_save(root) -> dict:
    """The last saved `req_status.py report --save` of this checkout, {} when none is readable."""
    import req_status  # read only here: the name of its saved file

    mark = lease_mark(root)
    if mark is None:
        return {}
    try:
        data = json.loads((mark.parent / req_status.SAVE_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def status_fresh(save: dict, hours: int, now: datetime) -> bool:
    """Whether the saved run is newer than `hours`."""
    at = when(str(save.get("time") or ""))
    return at is not None and now - at < timedelta(hours=hours)


def status_tried(state: dict, tip: str) -> bool:
    """Whether the pass already started a run for TIP (one attempt per tip, as `after_merge_due`
    keeps its tip): a run that fails before its save is not started again on that tip."""
    kept = state.get(STATUS_KEY)
    return isinstance(kept, dict) and kept.get("tip") == tip


def status_due(root, state: dict, now: datetime | None = None) -> bool:
    """Whether a status run waits for the pass and `pass_status` would start it (fix list on
    1d754c2): a fetched tip that the main folder holds clean, that no save names, that the pass has
    not tried yet, and no save newer than `status_hours`. Local reads only, no GitHub call."""
    try:
        hours, skip = status_gate(root)
    except CheckError:
        return False
    if skip:
        return False
    tip, save = default_tip(Path(root)), status_save(root)
    if not tip or save.get("head") == tip or status_tried(state, tip):
        return False
    return not status_fresh(save, hours, now or datetime.now(UTC)) and on_tip(root, tip)


def status_start(root, popen=subprocess.Popen) -> int:
    """`lock.py run --name heavy -- <python> req_status.py report --save`, detached as
    `lock.start_runner` starts the queue runner, its output appended to `req-status.log` beside the
    lease mark; never waited on."""
    here = Path(__file__).resolve().parent
    argv = [sys.executable, str(here / "lock.py"), "run", "--name", "heavy", "--",
            sys.executable, str(here / "req_status.py"), "report", "--save"]  # fmt: skip
    if os.name == "nt":
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
            subprocess, "CREATE_NEW_PROCESS_GROUP", 0
        )
        detach: dict = {"creationflags": flags}
    else:
        detach = {"start_new_session": True}
    mark = lease_mark(root)
    folder = mark.parent if mark is not None else Path(root)
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / STATUS_LOG, "ab") as log:
        proc = popen(  # nosec B603 - fixed argument list from sys.executable, no shell
            argv, cwd=root, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
            **detach,
        )  # fmt: skip
    return proc.pid


def on_tip(root, tip: str) -> bool:
    """The main folder's HEAD is TIP and no tracked file differs."""
    code, head = merge_cleared.git_out(root, "rev-parse", "HEAD")
    if code or head.strip() != tip:
        return False
    code, changed = merge_cleared.git_out(root, "status", "--porcelain", "--untracked-files=no")
    return code == 0 and not changed.strip()


def pass_status(root, state: dict, swept: str, now: datetime | None = None, start=None) -> None:
    """Brief #2428 answer 2 (ADR-0999): start one `req_status.py report --save` in the background
    under the heavy lock on a new default-branch tip that the main folder holds, at most once every
    `[flow] status_hours`, unless off, personal, paused, red, or an earlier run still lives; one
    `watchdog: status:` line either way. It reads no GitHub and never waits."""
    now = now or datetime.now(UTC)
    try:
        hours, skip = status_gate(root)
    except CheckError as exc:
        print(f"{STATUS_LINE}{exc}")
        return
    if skip or any(x.strip().startswith("red-branch issue:") for x in swept.splitlines()):
        print(f"{STATUS_LINE}{skip or 'the default branch is red'}")
        return
    tip = default_tip(Path(root))
    save = status_save(root)
    kept = state.get(STATUS_KEY)
    pid = kept.get("pid") if isinstance(kept, dict) else None
    reason = (
        ("the default branch tip cannot be read" if not tip else None)
        or (NOT_ON_TIP if not on_tip(root, tip) else None)
        or (f"already run on {tip[:7]}" if save.get("head") == tip else None)
        or ("the last run is newer than status_hours" if status_fresh(save, hours, now) else None)
        or ("a status run still lives"
            if isinstance(pid, int) and launch.process_alive(pid) else None)
        or (f"already started on {tip[:7]}" if status_tried(state, tip) else None)
    )  # fmt: skip
    if reason:
        print(f"{STATUS_LINE}{reason}")
        return
    state[STATUS_KEY] = {"pid": (start or status_start)(root), "tip": tip}
    print(f"{STATUS_LINE}started on {tip[:7]}")


def status_lines(root, pulls: list, now: datetime) -> list[str]:
    """Brief #2428 answer 3: from the saved run on the current default tip, `STATUS-DUE:` while no
    `Requirement status:` pull request is open and `NEEDS-YOU:` for each `done` whose proof fails;
    `STATUS-CHECK due` when no run is newer than the setting and none names the tip. No test run,
    no call; a refused setting is its one line."""
    try:
        hours, skip = status_gate(root)
    except CheckError as exc:
        return [str(exc)]
    if skip:
        return []
    tip = default_tip(Path(root))
    if not tip:
        return []
    save, lines = status_save(root), []
    if save.get("head") == tip:
        due = [str(x) for x in save.get("to-done") or []]
        titled = any(str(p.get("title") or "").startswith(STATUS_TITLE) for p in pulls)
        if due and not titled:
            reqs = " ".join(f"--req {x}" for x in due)
            lines.append(
                f"STATUS-DUE: {' '.join(due)} planned -> done on {tip[:7]}; run: python3 "
                f"scripts/agk/req_status.py apply {reqs} in one status-only pull request"
            )
        kept = save.get("failing")
        failing: dict = kept if isinstance(kept, dict) else {}
        for rid in save.get("proof-fails") or []:
            files = ", ".join(str(f) for f in failing.get(rid) or [])
            lines.append(f"NEEDS-YOU: {rid} done but proof fails ({files})")
    elif not status_fresh(save, hours, now):
        lines.append(f"STATUS-CHECK due; run: {STATUS_RUN}")
    return lines


def conductor_job(root, name: str, repo: str, adapter: str, facts: tuple) -> int:
    """The conductor job of a pass (ADR-0554, ADR-0571): the escalations of the last mid job
    first, else one job on the tier the queue needs; STATE gets what the job was started on."""
    state, now, why, logged, items = facts
    seen = {"job_at": stamp_of(now), "log_read": True}
    if logged:  # brief #1359 answer 2: the escalations of the last mid job, before anything else
        if not escalate(root, adapter, name, repo, logged):
            return 1
        state.update(seen, tier=STRONG[0])
        print(f"watchdog: job started {name} on strongest at high: escalated by a mid pass")
        return 0
    tier, effort, needs = tier_for_pass(root, repo, items)
    print(f"watchdog: tier {tier}: {'; '.join(needs)}" if needs else f"watchdog: tier {tier}")
    output = start_job(root, adapter, name, repo, ", ".join(why), (tier, effort))
    if output is None:  # the state stays, so the next pass tries again
        return 1
    print(f"watchdog: job started {name} on {tier} at {effort}: {', '.join(why)}")
    found = escalations(output) if tier == "mid" else []
    if found and not escalate(root, adapter, name, repo, found):
        return 1
    state.update(seen, tier=STRONG[0] if found else tier, log_read=tier != "mid" or bool(found))
    return 0


# --- the watchdog keeps builders alive (brief #1355, ADR-0568) ------------------------------

BUILDER_STATE = "builders.json"  # beside the lease mark, in the git directory: never tracked
RESTART_GAP = timedelta(hours=1)
OWED = ("Verdict:", "Correction:", "Answer:", "Maintainer answer:")
OVER_CAP = "over cap "  # session rule 32: the pull request then waits for a person
RULING = ("Maintainer answer:",)  # the line by which a person rules on it (brief #2650)
FINAL_FORMS = ("handing over:", OVER_CAP)
FINAL = re.compile(rf"Report: \S+ ({'|'.join(FINAL_FORMS)})")
ANY_AGE = 24 * 365 * 50  # hours: `session.live_takes` with no take left out for its age
NO_ROOM = "no room: max_builders or builder_memory_gb"
IDLE = ("idle_minutes", 60)
QUIET = timedelta(minutes=5)  # a fresh lock heartbeat, and the least gap of the two reads
READ_LATE = timedelta(minutes=30)  # an earlier read older than this starts the two reads again
WORKING = "working"
BRIEF_CLOSED = "brief closed"  # brief #2634 (ADR-1072)


def idle_minutes(root) -> int:
    """`[flow] idle_minutes` (60 by default), never below `silent_minutes` (ADR-0568 decision 2)."""
    silent = session.flow_int(root, SILENT[0], SILENT[1], 0)
    return max(session.flow_int(root, IDLE[0], IDLE[1], 0), silent)


def builder_state(alive, exited, own, owed, now, quiet: int, has_pr: bool, busy=()) -> str:
    """`ended`, `idle` or `live` (ADR-0568 decisions 1 and 2). OWN is the builder's newest move
    (its record, take, posts or push), OWED the newest line it owes an answer to, or None; BUSY
    the signs of work its machine shows (`busy_signs`): any one of them is `live`."""
    if not alive or exited:
        return "ended"
    if busy:
        return "live"
    wait = timedelta(minutes=quiet)
    if not has_pr:
        return "idle" if now - own >= wait else "live"
    return "idle" if owed is not None and owed > own and now - owed >= wait else "live"


def gap_holds(last, now, short: bool, job: dict | None) -> bool:
    """One restart per hour (SPEC-0064 rule 9's back-off): an idle builder, one with no pull
    request, an older record with no job and a short job whose last run failed wait out the hour
    since LAST; a short job after one with progress starts in the pass its event appears (rule 2,
    brief #2057, ADR-0855)."""
    if last is None or now - last >= RESTART_GAP:
        return False
    return not short or job is None or job.get("fails", 0) >= 1


def builder_action(
    state: str, *, final, parked, recent, room, safe, checked=True, closed=False
) -> tuple[str, str | None]:
    """(`restart`, `left` or `held`, the reason) for one session (ADR-0568 decisions 2 and 3);
    CHECKED is whether two reads 5 minutes apart found the same quiet process tree, CLOSED whether
    its brief is closed: finished work is never restarted (brief #2634, ADR-1072)."""
    if state == "live":
        return "left", None
    if closed:
        return "left", BRIEF_CLOSED
    if parked or final:
        return "left", "parked" if parked else "final report"
    if recent:
        return "held", "restarted within the hour"
    if state == "idle" and not safe:
        return "held", "unpushed work"
    if state == "idle" and not checked:
        return "held", WORKING
    if not room:
        return "held", NO_ROOM
    return "restart", None


# --- builders as short jobs (brief #1389, SPEC-0064 build (c), ADR-0586) -----------------------

EVENT_LABELS = ("agk:conflict", "agk:ci-red")  # a merge of main or conflict need, a red check
WAITS = "waits for an event"
FAILED_TWICE = "failed twice"


def job_ended(job: dict | None, facts: dict, code: str | None) -> None:
    """Count the end of the job the supervisor started, once: a job that exits with a code other
    than 0, or ends with no progress (no push, no post and no change of its summary), is a
    failure; a job with progress clears the count (rule 9)."""
    if not job or not job.get("open"):
        return
    job["open"] = False
    failed = code not in (None, "0") or facts.get("mark") == job.get("mark")
    job["fails"] = job.get("fails", 0) + 1 if failed else 0


def job_gate(job: dict | None, facts: dict, now) -> tuple[str, str | None] | None:
    """For an ended builder with a pull request: `held (failed twice)` until its head or a listed
    author's comment changes, `left (waits for an event)` while it owes nothing; None when its
    event is there (a verdict, a correction or an answer newer than its own move, a size raised
    after its over-cap report, a conflict or red-check label, or its last job failed once), so the
    next job starts (rules 4 and 9)."""
    owed = facts.get("owed")
    if job and job.get("fails", 0) >= 2:
        moved = facts.get("head") != job.get("head") or (
            owed is not None and stamp_of(owed) > str(job.get("owed") or "")
        )
        if not moved:
            return "held", FAILED_TWICE
        job["fails"] = 0
    if job and job.get("fails", 0) == 1:  # the event it was started on is still not served
        return None
    if owed is not None and owed > facts["own"]:
        return None
    if facts.get("raised"):
        return None
    if any(x in EVENT_LABELS for x in facts.get("labels") or []):
        return None
    return "left", WAITS


def job_started(facts: dict, before: dict | None) -> dict:
    """What a started job is measured against when it ends (rule 9)."""
    owed = facts.get("owed")
    return {"open": True, "head": facts.get("head"), "mark": facts.get("mark"),
            "owed": stamp_of(owed) if owed else None,
            "fails": (before or {}).get("fails", 0)}  # fmt: skip


def worktree_safe(worktree: Path) -> bool:
    """Nothing to lose: the worktree is clean and every commit of its head is on a remote."""

    def git_out(*args: str) -> str | None:
        try:
            done = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
                ["git", "-C", str(worktree), *args],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )  # fmt: skip
        except OSError:
            return None
        return done.stdout if done.returncode == 0 else None

    if not Path(worktree).is_dir():
        return False
    changes = git_out("status", "--porcelain", "--untracked-files=all")
    unpushed = git_out("rev-list", "HEAD", "--not", "--remotes")
    return changes == "" and unpushed == ""


def transcript_folder(worktree: Path) -> Path:
    """The runtime's transcript folder of a session started in WORKTREE: `projects/<the folder's
    path, every character other than a letter or digit a dash>` under `CLAUDE_CONFIG_DIR`, else
    `~/.claude` (verify: the runtime's layout on POSIX and on Windows)."""
    base = os.environ.get("CLAUDE_CONFIG_DIR") or str(Path.home() / ".claude")
    return Path(base) / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(Path(worktree).resolve()))


def newest_write(folder: Path, skip: AbstractSet[str] = frozenset()) -> float | None:
    """The newest modification time of a file below FOLDER, never inside `.git`; None for none."""
    newest_ = None
    for top, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in files:
            if name in skip:
                continue
            with contextlib.suppress(OSError):
                moment = (Path(top) / name).stat().st_mtime
                newest_ = moment if newest_ is None else max(newest_, moment)
    return newest_


def lock_base(root) -> Path:
    """The folder of the heavy-step locks (`lock_dir` of agk.toml, else the temp folder)."""
    import lock

    return lock.lock_folder(Path(root), "x").parent


def holds_fresh_lock(root, name: str, tree: AbstractSet[int], now) -> bool:
    """A `lock.py` lock of session NAME, or of a process of its tree, with a heartbeat younger
    than 5 minutes; a lock folder that cannot be read counts as held (ADR-0568 decision 2)."""
    import lock

    try:
        folders = sorted(lock_base(root).glob("agk-lock-*"))
    except (OSError, lock.Usage):
        return True
    for held in folders:
        owner = lock.read_owner(held) if held.is_dir() else None
        if owner is None:
            continue
        ours = owner.get("session") == name or bool(set(lock.holder_pids(owner)) & set(tree))
        beat = lock.beat_minutes(owner, now)
        if ours and beat is not None and beat < QUIET.total_seconds() / 60:
            return True
    return False


def busy_signs(root, worktree: Path, record: dict, table, now, quiet: int) -> list[str]:
    """The signs of work that one read shows within QUIET minutes (ADR-0568 decision 2): a
    transcript write, a local commit, a file change in the worktree (the adapter's record and
    exit file are not one), and a lock with a fresh heartbeat. The process tree's CPU use is
    the two reads' part (`watch_builders`)."""
    since = (now - timedelta(minutes=quiet)).timestamp()
    found = []
    written = newest_write(transcript_folder(worktree))
    if written is not None and written >= since:
        found.append("transcript")
    with contextlib.suppress(OSError):
        done = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
            ["git", "-C", str(worktree), "log", "-1", "--format=%ct"],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )  # fmt: skip
        stamp = done.stdout.strip()
        if done.returncode == 0 and stamp.isdigit() and int(stamp) >= since:
            found.append("commit")
    changed = newest_write(Path(worktree), {launch.RECORD_FILE, launch.EXIT_FILE})
    if changed is not None and changed >= since:
        found.append("files")
    tree = launch.tree_cpu(record["pid"], table or {})
    if holds_fresh_lock(root, record["session"], set(tree), now):
        found.append("lock")
    return found


def two_reads(checks: dict, name: str, cpu: dict | None, now) -> bool:
    """Whether an earlier read, 5 to 30 minutes ago, found the same CPU seconds for the same
    processes of the tree; keeps this read for the next pass when it did not."""
    found = checks.get(name)
    before: dict = found if isinstance(found, dict) else {}
    then = when(str(before.get("at") or ""))
    same = (
        cpu is not None
        and then is not None
        and QUIET <= now - then <= READ_LATE
        and before.get("cpu") == cpu
    )
    if not same:
        checks[name] = {"at": stamp_of(now), "cpu": cpu}
    return same


def builder_file(root) -> Path | None:
    mark = lease_mark(root)
    return None if mark is None else mark.parent / BUILDER_STATE


# --- a builder's own leftovers before its restart (brief #2628, ADR-1070) ----------------------

# The leftover names and the move are the launcher's, so a new brief's start and this restart
# read one list (brief #2628 answer 1); the restart moves first, then reads the folder for the hold.
LEFTOVERS = launch.LEFTOVERS
LEFTOVERS_KEPT = launch.LEFTOVERS_KEPT
is_leftover = launch.is_leftover
folder_changes = launch.folder_changes
leftover_folder = launch.leftover_folder
keep_leftovers = launch.keep_leftovers
ADAPTER_FAILED = "the adapter failed"
OWNER_HOLD = (
    "watchdog: owner: builder {name} could not restart for {item} because its folder "
    "holds changes the kit did not make; once that folder is clean the next pass restarts it."
)


def retry_due(before: dict, worktree: Path, now) -> bool:
    """After a hold for a failed start, the next start waits for a clean folder, and after a
    failure with a clean folder for the hour (brief #2628 answer 1)."""
    if before.get("reason") != ADAPTER_FAILED:
        return True
    if folder_changes(worktree) != []:
        return False
    last = when(str(before.get("at") or ""))  # the hour is gap_holds' (brief #2057)
    return bool(before.get("dirty")) or not gap_holds(last, now, False, None)


def builder_memo(root) -> dict:
    found = builder_file(root)
    try:
        data = json.loads(found.read_text(encoding="utf-8")) if found else {}
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def keep_builder_memo(root, memo: dict) -> None:
    found = builder_file(root)
    if found is not None:
        found.parent.mkdir(parents=True, exist_ok=True)
        found.write_text(json.dumps(memo, sort_keys=True) + "\n", encoding="utf-8")


def held_builder_lines(root) -> list[str]:
    """The NEEDS-YOU line of each builder the watchdog held on this machine (ADR-0568); none when
    the root is not a git checkout (the sweep's tests run on a fake root)."""
    try:
        held = builder_memo(root).get("held") or {}
    except OSError:
        return []
    return [
        f"NEEDS-YOU: builder {name} #{item.get('brief')} held ({item.get('reason')})"
        for name, item in sorted(held.items())
        if isinstance(item, dict)
    ]


def local_records(root) -> list[tuple[Path, dict]]:
    """(worktree, record) of each session worktree beside the checkout that has a record."""
    parent = Path(root).resolve().parent
    found = []
    for worktree in sorted(parent.glob("agk-*")):
        record = launch.read_record(worktree)
        if record is not None and worktree.name == f"agk-{record['session']}":
            found.append((worktree, record))
    return found


def newest(comments: list, prefixes: tuple[str, ...]) -> datetime | None:
    times = [
        session.moment(c.get("created_at"))
        for c in comments
        if session.first_line(c).startswith(prefixes)
    ]
    return max(times, default=None)


def review_due(pulls: list, comments: dict) -> list[int]:
    """The one review rule (brief #2526 answer 1, ADR-1031): the open non-draft pull requests
    whose newest `Report:` is newer than every OWED line, oldest `Report:` first; a `Report:` in
    the same second as a verdict is not due. `autopilot.pick`, its status and the pass use it."""
    due = []
    for pull in pulls:
        if not isinstance(pull, dict) or pull.get("draft") or pull.get("state", "open") != "open":
            continue
        said = comments.get(pull.get("number")) or []
        report, owed = newest(said, ("Report:",)), newest(said, OWED)
        if report and (owed is None or report > owed):
            due.append((report, pull["number"]))
    return [n for _, n in sorted(due)]


def review_records(root, repo: str | None = None) -> tuple[list, dict]:
    """The open pull requests and the comments of each non-draft one, for `review_due`: the files
    forge's records in personal mode, else one comments read per open non-draft pull request
    (brief #2526, Q-B30-1); CheckError naming the read that failed."""
    if personal_forge(root):
        import autopilot  # imported here: autopilot imports this module

        records = autopilot.forge_records(Path(root))
        return records[0], records[2]
    repo = repo or session.repo_name(root)
    pulls = session.pages(f"repos/{repo}/pulls?state=open")
    if pulls is None:
        raise CheckError("the open pull requests cannot be read")
    said = {}
    for pull in pulls:
        if isinstance(pull, dict) and not pull.get("draft"):
            n = pull.get("number")
            if (found := session.pages(f"repos/{repo}/issues/{n}/comments")) is None:
                raise CheckError(f"the comments of #{n} cannot be read")
            said[n] = found
    return pulls, said


def owed_of(comments: list, sha: str, authors: list[str] | None) -> datetime | None:
    """The newest line the builder owes an answer to, leaving out a verdict that clears the head
    SHA and, when the newest verdict is one, every older verdict (`merge_cleared.builder_owed`,
    brief #1879, Q-1391-1)."""
    return newest(merge_cleared.builder_owed(comments, sha, authors), OWED)


def final_report(
    line: str, at: datetime, owed: datetime | None, ruled: datetime | None, raised: bool = False
) -> bool:
    """Whether the `Report:` first line LINE, posted AT, ends its builder's work: a hand-over only
    while no owed line is newer (brief #2645, ADR-1075), an `over cap` one only while no person's
    ruling is: the answer RULED, or the brief's size RAISED (brief #2650, ADR-1077)."""
    form = FINAL.match(line)
    if form is None:
        return False
    if form.group(1) == OVER_CAP and raised:
        return False
    lifts = ruled if form.group(1) == OVER_CAP else owed
    return lifts is None or lifts <= at


def size_raised(root, repo: str, pull: dict, said: list, last: dict) -> bool:
    """Whether the brief's `Size:` now gives a cap at or above the figure of LAST, the newest
    report, an `over cap` one by the pull request's own author: `session.parked`, the rule by which
    `session.py next` offers it again (SPEC-0049 rule 10). One GET of the brief."""
    if session.author_of(last) != session.author_of(pull):
        return False
    if not session.OVER_CAP.fullmatch(session.first_line(last)):  # no figure to compare
        return False
    return not session.parked(root, repo, pull, said)


def closed_over_cap(repo: str, number: int, take: tuple, now) -> bool:
    """Whether a person closed, unmerged, the pull request of brief NUMBER whose builder stopped
    over its cap after TAKE: closing it is a ruling that starts nothing, whatever the take's age
    (brief #2650, ADR-1077). Only the take's own account counts, for the pull request and for its
    newest report. Read only for a builder with no open pull request."""
    hours = int((now - take[0]).total_seconds() // 3600) + 1  # such a one closed after the take
    pulls = session.recent_pulls(repo, hours)
    if pulls is None:
        raise CheckError("the closed pull requests cannot be read")
    mine = {str(take[3]).lower()}
    for pull in pulls:
        if pull.get("state") == "open" or pull.get("merged_at") or not named(pull, number):
            continue
        if session.author_of(pull).lower() not in mine:
            continue
        said = read(f"repos/{repo}/issues/{pull['number']}/comments", "the pull request's comments")
        reports = [
            c
            for c in session.in_order(said_by(said, mine))
            if session.first_line(c).startswith("Report:")
        ]
        form = FINAL.match(session.first_line(reports[-1])) if reports else None
        if form is None or form.group(1) != OVER_CAP:
            continue
        if session.moment(reports[-1].get("created_at")) > take[0]:
            return True
    return False


def said_by(comments: list, people: AbstractSet[str]) -> list:
    """The COMMENTS by an account of PEOPLE (lower case): only a listed account's line lifts a
    hand-over, since anyone may comment on a public repository (brief #2645, ADR-1075)."""
    return [c for c in comments if session.author_of(c).lower() in people]


def handed_at(comments: list, take: tuple) -> datetime | None:
    """When the account of TAKE last handed over blocked on the brief, before any newer take, or
    None. `session.stopped_takes` gives the first such report; a builder restarted on its answer
    keeps its take and may block again (brief #2645)."""
    after = min((t[0] for t in session.all_takes(comments) if t[:2] > take[:2]), default=None)
    times = [
        session.moment(c.get("created_at"))
        for c in said_by(comments, {str(take[3]).lower()})
        if session.BLOCKED_REPORT.fullmatch(
            session.plain(str(c.get("body") or "")).split("\n", 1)[0].strip()
        )
    ]
    return max((t for t in times if t >= take[0] and (after is None or t < after)), default=None)


def answered_takes(
    comments: list, number: int, pulls: list, hours: int, now, owed: datetime | None
) -> list[tuple]:
    """The newest take of the brief, older than HOURS, whose builder handed over blocked there with
    no pull request and got the listed line OWED after its newest hand-over, less than HOURS ago:
    the take's age counts from the answer (brief #2645, ADR-1075); none once another session took
    the brief."""
    last = session.live_takes(comments, number, pulls, ANY_AGE)[-1:]
    if owed is None or now - owed >= timedelta(hours=hours):
        return []
    if not session.blocked_take(comments, last):
        return []
    handed = handed_at(comments, last[0])
    return last if handed is not None and owed > handed else []


def builder_facts(root, repo: str, record: dict, pulls: list, now) -> dict | None:
    """What GitHub says of one recorded session: None when it holds no live take of its brief."""
    number, name = record["brief"], record["session"]
    if number is None:
        return None
    comments = read(f"repos/{repo}/issues/{number}/comments", f"the comments of #{number}")
    hours = session.flow_int(root, "claim_hours", session.CLAIM_HOURS, 5)
    live = session.live_takes(comments, number, pulls, hours)
    people = session.owner_people(root, {})[1]  # whose answers count: brief #2645, ADR-1075
    answer = newest(said_by(comments, people), OWED)
    live = live or answered_takes(comments, number, pulls, hours, now, answer)
    takes = [t for t in live if t[2] == name]
    if not takes:
        return None
    started = session.moment(record["started_utc"])
    own = max([started, *(t[0] for t in takes)])
    pull = next((p for p in pulls if named(p, number)), None)
    facts = {"pr": None, "own": own, "owed": None, "final": False, "parked": False}
    if pull is None:
        # its hand-over is on the brief, and final by the same rule (brief #2645)
        handed = handed_at(comments, takes[-1])
        waits = handed is not None and (answer is None or answer <= handed)
        waits = waits or closed_over_cap(repo, number, takes[-1], now)
        return {**facts, "own": max([own, newest(comments, ALIVE) or own]), "final": waits}
    said = read(f"repos/{repo}/issues/{pull['number']}/comments", "the pull request's comments")
    sha = str((pull.get("head") or {}).get("sha") or "")
    commit = session.gh(f"repos/{repo}/commits/{sha}") if sha else None
    pushed = ((commit or {}).get("commit") or {}).get("committer") or {}
    moves = [own, newest(said, ALIVE)]
    if pushed.get("date"):
        moves.append(session.moment(pushed["date"]))
    reports = [c for c in session.in_order(said) if session.first_line(c).startswith("Report:")]
    summaries = [
        str(c.get("updated_at") or "")
        for c in said
        if session.SUMMARY.fullmatch(session.first_line(c))
    ]
    last = reports[-1] if reports else {}
    said_at = session.moment(last.get("created_at")) if last else now
    handed_over = FINAL.match(session.first_line(last)) is not None
    heard = said_by(said, people) if handed_over else said
    owed = owed_of(heard, sha, verdict_authors(root))
    line, own = session.first_line(last), max(x for x in moves if x is not None)
    ruled = newest(said_by(said, people), RULING)
    raised = False
    if handed_over and final_report(line, said_at, owed, ruled):  # the GET only when it decides
        raised = size_raised(root, repo, pull, said, last)
    return {
        "head": sha,  # brief #1389: the head, labels and the mark of progress of the next job
        "labels": session.labels_of(pull),
        "mark": f"{sha}|{newest(said, ALIVE)}|{max(summaries, default='')}",
        "pr": pull["number"],
        "own": own,
        "owed": owed,
        "final": bool(last) and final_report(line, said_at, owed, ruled, raised),
        "raised": raised and own <= said_at,  # an event until the builder's next move
        "parked": session.PARKED_LABEL in session.labels_of(pull)
        or session.own_park(said) is not None,
        "author": session.author_of(pull) if isinstance(pull.get("user"), dict) else None,
    }


# --- a closed brief and a take no live builder works on (brief #2634, ADR-1072) -----------------

TAKE_RELEASED = "watchdog: take of #{number} by {name} released: no builder works on it"
RELEASE_WHY = "The watchdog released this take: no live builder of this name works on the brief."


def brief_closed(repo: str, number: int) -> bool:
    """Whether brief NUMBER is closed, for any reason: one read per restart candidate. A read that
    fails is not closed, so the restart goes on as before (answer 2)."""
    found = session.gh(f"repos/{repo}/issues/{number}")
    return isinstance(found, dict) and found.get("state") == "closed"


def drop_record(worktree: Path, memo: dict, name: str) -> None:
    """Forget an ended builder: its process record, its exit file and what the memo kept of it."""
    with contextlib.suppress(OSError):
        for file in (launch.RECORD_FILE, launch.EXIT_FILE):
            (Path(worktree) / file).unlink(missing_ok=True)
    for kept in ("restarts", "held", "checks", "jobs"):
        memo.get(kept, {}).pop(name, None)


def dead_takes(comments: list, live: list, name: str, login: str) -> list[tuple]:
    """The takes of LIVE by builder NAME that a release of LOGIN frees (a release counts only from
    the take's own account), none while the builder waits for an answer: its blocked hand-over
    (brief #2337) or a `Question:` newer than the take."""
    blocked, asked = session.stopped_takes(comments), newest(comments, ("Question:",))
    return [
        t
        for t in live
        if t[2] == name
        and str(t[3]).lower() == login
        and t[1] not in blocked
        and (asked is None or asked <= t[0])
    ]


def release_dead_takes(root, repo: str, ended: list, pulls: list, now) -> tuple[list[str], set]:
    """(one line per released take, the names whose take waits for a later pass) for the ENDED
    builders (worktree, record), which no process works for: a take of such a name on another
    open brief with no open pull request is released, so the brief is ready again (answer 1).
    A take younger than one pass and a folder with a sign of work within one pass are kept
    (answer 2), and a read or post that fails releases nothing and waits."""
    if not ended:
        return [], set()
    everyone = {record["session"] for _, record in ended}
    try:
        minutes = max(config.autopilot_settings(root)["interval_minutes"], JOB_MINUTES)
        hours = session.flow_int(root, "claim_hours", session.CLAIM_HOURS, 5)
        label = session.TAKEN_LABEL
        listing = f"repos/{repo}/issues?state=open&labels={session.LABEL},{label}"
        briefs = [
            i["number"]
            for i in read(listing, "the taken briefs")
            if "pull_request" not in i and not any(named(p, i["number"]) for p in pulls)
        ]
        said = {n: read(f"repos/{repo}/issues/{n}/comments", f"#{n}") for n in briefs}
    except CheckError:
        return [], everyone
    live = {n: session.live_takes(said[n], n, pulls, hours) for n in briefs}
    if not any(t[2] in everyone for takes in live.values() for t in takes):
        return [], set()
    login = common.signed_in_login(Path(root))
    if login is None:
        return [], everyone
    there = {job.get("session") for _, job in launch.other_side_jobs(Path(root), repo, now)}
    table, lines, waits = launch.process_table(), [], set()
    for worktree, record in ended:
        name = record["session"]
        found = {
            n: takes
            for n in briefs
            if n != record["brief"] and (takes := dead_takes(said[n], live[n], name, login))
        }
        if not found:
            continue
        if name in there or busy_signs(root, worktree, record, table, now, minutes):
            waits.add(name)
            continue
        for number, takes in found.items():
            young = any(now - t[0] < timedelta(minutes=minutes) for t in takes)
            if young or launch.has_process(worktree):  # read again: a start since the pass began
                waits.add(name)
                continue
            for build in sorted({t[5] or "" for t in takes}):
                line = f"released: {name}" + (f" build ({build})" if build else "")
                try:
                    post(f"repos/{repo}/issues/{number}/comments", "the release",
                         "-f", f"body={line}\n\n{RELEASE_WHY}")  # fmt: skip
                except CheckError:
                    waits.add(name)
                    break
            else:
                if all(t in takes for t in live[number]):  # the label is a hint (ADR-0529)
                    place = f"repos/{repo}/issues/{number}/labels/{quote(label, safe='')}"
                    session.gh(place, method="DELETE")
                lines.append(TAKE_RELEASED.format(number=number, name=name))
    return lines, waits


def stopped(pid: int) -> bool:
    launch.stop_tree(pid)
    for _ in range(50):
        if not launch.process_alive(pid):
            return True
        time.sleep(0.2)
    return False


def watch_builders(root, repo: str, adapter: str, now=None) -> list[str]:
    """One line per recorded builder session, restarting an ended or idle one (ADR-0568)."""
    now = now or datetime.now(UTC)
    records = local_records(root)
    if not records:
        return []
    pulls = read(f"repos/{repo}/pulls?state=open", "the open pull requests")
    quiet = idle_minutes(root)
    limit = launch.max_builders(Path(root))
    memo = builder_memo(root)
    restarts, held = memo.setdefault("restarts", {}), memo.setdefault("held", {})
    checks, jobs = memo.setdefault("checks", {}), memo.setdefault("jobs", {})
    table = launch.process_table()
    running = sum(
        1 for w, r in records if not launch.exited(w, r) and launch.process_alive(r["pid"])
    )
    lines = []
    ended = {  # brief #2634: the builders no process works for, by name
        r["session"]: (w, r)
        for w, r in records
        if r["brief"] is not None and not launch.has_process(w)
    }
    finished = []  # the ended builders whose brief is closed
    for worktree, record in records:
        name, number = record["session"], record["brief"]
        facts = builder_facts(root, repo, record, pulls, now)
        if facts is None:
            continue
        alive = launch.process_alive(record["pid"])
        args = (alive, launch.exited(worktree, record), facts["own"], facts["owed"], now, quiet)
        state = builder_state(*args, facts["pr"] is not None)
        if state == "idle":
            busy = busy_signs(root, worktree, record, table, now, quiet)
            state = builder_state(*args, facts["pr"] is not None, busy)
        checked = False
        if state == "idle":
            cpu = None if table is None else launch.tree_cpu(record["pid"], table)
            shown = None if cpu is None else {str(p): c for p, c in sorted(cpu.items())}
            checked = two_reads(checks, name, shown, now)
        else:
            checks.pop(name, None)
        closed = state != "live" and brief_closed(repo, number)  # brief #2634: read before a start
        if closed and state == "ended":
            finished.append((worktree, name))
        last = when(str(restarts.get(name) or ""))
        room = (running - (state == "idle") < limit) and memory_line(root)[1]
        short = state == "ended" and facts["pr"] is not None  # brief #1389: one job per event
        if short:  # counted first: the hour holds only after a failed job (brief #2057)
            exit_code = launch.fields_of(worktree / launch.EXIT_FILE).get("exit_code")
            job_ended(jobs.get(name), facts, exit_code)
        action, why = builder_action(
            state,
            final=facts["final"],
            parked=facts["parked"],
            recent=gap_holds(last, now, short, jobs.get(name)),
            room=room,
            safe=state != "idle" or worktree_safe(worktree),
            checked=checked,
            closed=closed,
        )
        if short and (action == "restart" or why == "restarted within the hour"):
            action, why = job_gate(jobs.get(name), facts, now) or (action, why)
        found = held.get(name)
        before = found if isinstance(found, dict) else {}
        kept, failure, stays = None, None, False
        if action == "restart" and state == "ended" and facts["pr"] is not None:
            kept = keep_leftovers(root, worktree, name, now)  # brief #2628: never a running one
        if action == "restart" and not retry_due(before, worktree, now):
            action, why, stays = "held", ADAPTER_FAILED, True
        if action == "restart" and not memory_floor(root):  # brief #1409 answer 5
            action, why = "held", f"setting: {launch.MEMORY_SETTING}"
        if action == "restart" and state == "idle" and not stopped(record["pid"]):
            action, why = "held", "the process did not stop"
        if action == "restart":
            prompt = launch.resume_for(name, number, None, facts["pr"], facts.get("author"))
            prompt += launch.FIX_JOB if short else ""
            prompt += LEFTOVERS_KEPT.format(folder=kept) if kept else ""
            kinds = [("fix", facts["pr"])] if short else None
            code, _ = session.quietly(
                launch.start_with, adapter, [(name, number, None)], [prompt], None, Path(root),
                kinds,
            )  # fmt: skip
            action, why = ("restarted", None) if code == 0 else ("held", ADAPTER_FAILED)
            if code != 0:  # brief #2628: kept for the retry, which waits for a clean folder
                failure = {"at": stamp_of(now), "dirty": folder_changes(worktree) != []}
                stays = before.get("reason") == ADAPTER_FAILED
            if code == 0:
                restarts[name] = stamp_of(now)
                running += state == "ended"
                if short:
                    jobs[name] = job_started(facts, jobs.get(name))
        if action == "restarted":
            ended.pop(name, None)
            checks.pop(name, None)
        if action == "held" and why != WORKING:  # a working builder needs no one
            entry = {"brief": number, "reason": why}
            if why == ADAPTER_FAILED:  # brief #2628: when it failed, and the owner told once
                if before.get("reason") == ADAPTER_FAILED:
                    entry.update({k: before[k] for k in ("at", "dirty", "told") if k in before})
                entry.update(failure or {})
                if stays and not entry.get("told"):
                    item = f"pull request #{facts['pr']}" if facts["pr"] else f"brief #{number}"
                    lines.append(OWNER_HOLD.format(name=name, item=item))
                    entry["told"] = True
            held[name] = entry
        else:
            held.pop(name, None)
        lines.append(
            f"watchdog: builder {name} #{number} {state} -> {action}" + (f" ({why})" if why else "")
        )
    freed, waits = release_dead_takes(root, repo, list(ended.values()), pulls, now)
    for worktree, name in finished:  # the record names the builder until its last take is freed
        if name not in waits and not launch.has_process(worktree):  # never a new start's record
            drop_record(worktree, memo, name)
    keep_builder_memo(root, memo)
    return lines + freed


def builder_pass(root, repo: str, adapter: str) -> None:
    """Print the builder lines after the conductor's checks; a read that fails is one line."""
    try:
        lines = watch_builders(root, repo, adapter)
    except CheckError as exc:
        lines = [f"watchdog: builders not read: {exc}"]
    if lines:
        print("\n".join(lines))


# --- one conductor per machine (brief #1409, ADR-0592) --------------------------------------

JOB_RECORD = {"AGK_JOB_KIND": "conductor", "AGK_ITEM": "", "AGK_HEAD": ""}  # the record's kind
ONE_CONDUCTOR = "watchdog: conductor {name} is running on this machine; nothing started"
ONE_CONDUCTOR_THERE = "watchdog: conductor {name} is running on the {side} side; nothing started"


def memory_floor(root) -> bool:
    """Whether free memory is at `[flow] min_free_memory_mb` or above, read now (answer 5)."""
    try:
        return launch.memory_allows(Path(root))
    except CheckError:
        return False


def conductor_gate(root, now=None) -> bool:
    """Whether a conductor may start on this machine (brief #1409 answers 1, 2 and 5): free
    memory at the floor and no live conductor, or the one live conductor started by the kit was
    idle by ADR-0568's signs (two quiet reads of its process tree), stopped at most once an hour.
    Prints one line when it starts nothing; a person's own conductor is never stopped."""
    now = now or datetime.now(UTC)
    if not memory_floor(root):
        print(f"watchdog: conductor not started: free memory below {launch.MEMORY_SETTING}")
        return False
    elsewhere = launch.other_side_jobs(Path(root), now=now)
    there = [(sd, j) for sd, j in elsewhere if j.get("kind") == "conductor"]
    if there:  # brief #2492 answer 3: one conductor across both sides of a laptop
        print(ONE_CONDUCTOR_THERE.format(name=there[0][1]["session"], side=there[0][0]))
        return False
    alive = launch.live_conductors(root)
    if not alive:
        return True
    name, pid, worktree, record = alive[0]
    if len(alive) > 1 or worktree is None or record is None:
        print(ONE_CONDUCTOR.format(name=name))
        return False
    memo = builder_memo(root)
    mine = memo.setdefault("conductor", {})
    quiet = idle_minutes(root)
    table = launch.process_table()
    young = now - session.moment(record["started_utc"]) < timedelta(minutes=quiet)
    busy = busy_signs(root, worktree, record, table, now, quiet)
    cpu = None if table is None else launch.tree_cpu(pid, table)
    shown = None if cpu is None else {str(p): c for p, c in sorted(cpu.items())}
    checked = two_reads(mine.setdefault("checks", {}), name, shown, now)
    last = when(str(mine.get("stopped_at") or ""))
    if young or busy or not checked:
        why = "left (working)"
    elif last is not None and now - last < RESTART_GAP:
        why = "idle -> held (stopped within the hour)"
    elif not worktree_safe(worktree):
        why = "idle -> held (unpushed work)"
    elif not stopped(pid):
        why = "idle -> held (the process did not stop)"
    else:
        mine["stopped_at"] = stamp_of(now)
        mine["checks"].pop(name, None)
        keep_builder_memo(root, memo)
        print(f"watchdog: conductor {name} idle -> stopped; one starts in its place")
        return True
    keep_builder_memo(root, memo)
    print(f"watchdog: conductor {name} {why}")
    print(ONE_CONDUCTOR.format(name=name))
    return False


def stop_command(pids: list[int]) -> str:
    """The one line a person runs to close the extra conductors (answer 4)."""
    if sys.platform == "win32":
        return "taskkill /T /F " + " ".join(f"/PID {p}" for p in pids)
    return f"pkill -TERM -P {','.join(map(str, pids))}; kill {' '.join(map(str, pids))}"


def extra_conductor_lines(root, holder: str | None = None) -> list[str]:
    """One `NEEDS-YOU:` line when this machine runs more than one conductor: keep the lease
    holder (else the first), close the others; names only, never a stop (answer 4)."""
    try:
        alive = launch.live_conductors(root)
    except (OSError, CheckError):
        return []
    if len(alive) < 2:
        return []
    if holder is None:
        with contextlib.suppress(CheckError, OSError):
            issue = plan_issue(root)
            repo = session.repo_name(root)
            held = issue and lease_holder(
                plan_comments(repo, issue), verdict_authors(root), datetime.now(UTC)
            )
            holder = held[0] if held else None
    names = [a[0] for a in alive]
    keep = holder if holder in names else names[0]
    close = [a for a in alive if a[0] != keep]
    return [
        f"NEEDS-YOU: {len(alive)} conductors on this machine: keep {keep}, close "
        f"{', '.join(a[0] for a in close)}; stop with: {stop_command([a[1] for a in close])}"
    ]


# --- the reviewer at the gate (brief #1248, ADR-0528) ---------------------------------------

REVIEW_AGENT = "architect-review"
FULL_HEAD = re.compile(r"[0-9a-f]{40}")
FALLBACK_END = " (conductor fallback)"
SLOTS_SETTING = "(setting: reviewer_slots in the flow table of agk.toml)"
WAIT_SETTING = "(setting: review_minutes in the flow table of agk.toml)"
REVIEW_START_SETTINGS = (
    "(settings: auto_start and launch_adapter in the flow table of agk.toml, for a reviewer start)"
)
MARKER = re.compile(r"(agent|tier|session): (\S+)")
GATE_MARKERS = (
    "with reviewer slots counted, a gating verdict carries the slot's marker lines (agent:, tier:, "
    f"session:) or ends (conductor fallback) {SLOTS_SETTING}"
)
GATE_UNASKED = f"no reviewer slot was asked for this head, so no fallback yet {SLOTS_SETTING}"
GATE_WAIT = (
    f"a reviewer slot has this head; the conductor gives no verdict meanwhile {WAIT_SETTING}"
)
GATE_ANSWERED = f"a reviewer slot gave this head's verdict; no fallback {SLOTS_SETTING}"
REVIEW_PROMPT = (
    "You are reviewer slot {slot} of repository {repo}, started by `python3 "
    "scripts/agk/conductor.py review --start` for one head: pull request #{pr} at {sha}. "
    "You are the `architect-review` agent (`.claude/agents/architect-review.md`); read it, "
    "`CLAUDE.md` and `constitution/principles.md` first and follow them. You never saw the "
    "build. Run `git fetch origin` and `git checkout --detach {sha}`, save the bundle with "
    "`python3 scripts/agk/review_bundle.py --pr {pr} --sha {sha} > <scratch>/bundle.md`, "
    "where <scratch> is the folder `agk-review-{slot}` in the system temp folder, and read "
    "only that file. Write the verdict to `<scratch>/v.md` with the marker lines "
    "`agent: architect-review`, `tier: strongest` and `session: {slot}`, check it with "
    "`python3 scripts/agk/conductor.py check-verdict <scratch>/v.md --pr {pr}`, post it on "
    "pull request #{pr}, then run `python3 scripts/agk/session.py slot --release {slot}` and "
    "end. Review nothing else.\n"
)


def review_args(args: list[str]) -> tuple[int, bool] | None:
    """(number, `--start` given) for `review --pr N [--start]`; None otherwise."""
    if args[:2] == ["review", "--pr"] and len(args) in (3, 4) and PR_NUMBER.fullmatch(args[2]):
        if args[3:] in ([], ["--start"]):
            return int(args[2]), args[3:] == ["--start"]
    return None


def listed(root) -> set[str]:
    return {
        a.lstrip("@").lower() for a in session.counted_authors(verdict_authors(root), None) or []
    }


def review_asks(repo: str, allowed: set[str]) -> list[tuple[datetime, str, int, str]]:
    """(time, slot, pull request, head) of each `Review:` line by a listed author on the one open
    `agk-conductor` issue, oldest first."""
    issue = session.conductor_issue(repo)
    found = []
    for c in read(f"repos/{repo}/issues/{issue}/comments", "the conductor issue"):
        match = session.REVIEW.fullmatch(session.first_line(c))
        if match and session.author_of(c) in allowed:
            when_ = session.moment(c.get("created_at"))
            found.append((when_, match.group(1), int(match.group(2)), match.group(3)))
    return sorted(found)


def verdicts_on(comments: list, head: str, allowed: set[str]) -> list[str]:
    """The bodies of the verdicts by a listed author that name HEAD."""
    return [
        str(c.get("body") or "")
        for c in comments
        if session.author_of(c) in allowed
        and (v := session.VERDICT.fullmatch(session.first_line(c)))
        and head.startswith(v.group(2))
    ]


def marked(body: str, count: int) -> bool:
    """Whether BODY carries the reviewer slot's marker lines once each: `agent: architect-review`,
    `tier: strongest` and `session: r<k>` with k from 1 to COUNT (ADR-0528 decision 2)."""
    lines = [m for m in map(MARKER.fullmatch, (x.strip() for x in body.splitlines())) if m]
    found: dict[str, list[str]] = {}
    for m in lines:
        found.setdefault(m.group(1), []).append(m.group(2))
    slot = found.get("session", [""])
    return (
        found.get("agent") == [REVIEW_AGENT]
        and found.get("tier") == ["strongest"]
        and len(slot) == 1
        and bool(session.REVIEWER_NAME.fullmatch(slot[0]))
        and int(slot[0][1:]) <= count
    )


def gate_problem(root, repo: str, number: int, head: str, body: str) -> str | None:
    """The reviewer's gate of ADR-0528 decision 2, or None: off while `reviewer_slots` is 0 (or no
    checkout is found, which has no agk.toml to set it)."""
    if root is None:
        try:
            root = repo_root()
        except CheckError:
            return None
    count = session.reviewer_slots(root)
    if not count:
        return None
    first = body.strip().splitlines()[0].strip()
    if not first.endswith(FALLBACK_END):
        return None if marked(body, count) else GATE_MARKERS
    allowed = listed(root)
    said = read(f"repos/{repo}/issues/{number}/comments", "the comments of the pull request")
    if any(marked(b, count) for b in verdicts_on(said, head, allowed)):
        return GATE_ANSWERED
    asks = [a for a in review_asks(repo, allowed) if a[2] == number and a[3] == head]
    if not asks:
        return GATE_UNASKED
    if datetime.now(UTC) - asks[-1][0] < timedelta(minutes=session.review_minutes(root)):
        return GATE_WAIT
    return None


def free_slot(repo: str, asks: list, count: int, minutes: int, allowed: set[str]) -> str | None:
    """The first of `r1` to `r<count>` whose newest `Review:` line is past MINUTES or names a head
    that has its verdict; None when every slot has a head."""
    now = datetime.now(UTC)
    newest = {slot: (n, sha, t) for t, slot, n, sha in asks}
    for k in range(1, count + 1):
        held = newest.get(f"r{k}")
        if held is None or now - held[2] >= timedelta(minutes=minutes):
            return f"r{k}"
        said = read(f"repos/{repo}/issues/{held[0]}/comments", "the comments of a pull request")
        if verdicts_on(said, held[1], allowed):
            return f"r{k}"
    return None


def start_reviewer(root, repo: str, slot: str, number: int, head: str) -> int:
    """Call the adapter once for one reviewer session, as `launch.py` does (no shell)."""
    env = {k: v for k, v in os.environ.items() if k not in ("AGK_BRIEF", "AGK_BUILD")}
    env.update(launch.QUIET)
    env.update(
        AGK_SESSION=slot,
        AGK_ROLE="reviewer",
        AGK_AGENT=REVIEW_AGENT,
        AGK_TIER="strongest",
        AGK_PR=str(number),
        AGK_SHA=head,
    )
    adapter = launch.start_adapter(root) or ""  # brief #2548: the adapter the supervisor reads
    try:
        done = subprocess.run(  # nosec B603 - the person's own command, split, no shell
            shlex.split(adapter),
            input=REVIEW_PROMPT.format(slot=slot, repo=repo, pr=number, sha=head),
            text=True,
            encoding="utf-8",
            env=env,
            capture_output=True,
            cwd=root,
        )
    except OSError:
        print(f"FAIL conductor: the adapter cannot be run for {slot}", file=sys.stderr)
        return 1
    if done.returncode != 0:
        print(f"FAIL conductor: the adapter failed for {slot}", file=sys.stderr)
        return 1
    print(f"review: started {slot} for #{number} {head[:12]}")
    return 0


def review(root, number: int, start: bool) -> int:
    """`review --pr N [--start]` (ADR-0528 decision 3): one line on who gives the head's verdict;
    with `--start` in local mode, the `Review:` line and one reviewer session by the adapter."""
    count = session.reviewer_slots(root)
    if not count:
        print(f"review: off {SLOTS_SETTING}; the conductor gives the verdict as before")
        return 0
    minutes = session.review_minutes(root)
    repo = session.repo_name(root)
    pull = read_one(f"repos/{repo}/pulls/{number}", "the pull request")
    head = str((pull.get("head") or {}).get("sha") or "")
    if not FULL_HEAD.fullmatch(head):
        raise CheckError("the pull request cannot be read")
    allowed = listed(root)
    said = read(f"repos/{repo}/issues/{number}/comments", "the comments of the pull request")
    lead = f"review: #{number} {head[:12]}"
    if verdicts_on(said, head, allowed):
        print(f"{lead} has its verdict")
        return 0
    asks = review_asks(repo, allowed)
    mine = [a for a in asks if a[2] == number and a[3] == head]
    if mine:
        since = mine[-1][0]
        until = since + timedelta(minutes=minutes)
        if datetime.now(UTC) < until:
            print(
                f"{lead} with {mine[-1][1]} since {stamp_of(since)}; the conductor gives no "
                f"verdict until {stamp_of(until)}"
            )
        else:
            print(
                f"{lead} fallback: no reviewer verdict within review_minutes; the conductor may "
                f"post its verdict ending (conductor fallback) {WAIT_SETTING}"
            )
        return 0
    slot = free_slot(repo, asks, count, minutes, allowed)
    if slot is None:
        print(f"{lead} waits: no reviewer slot is free {SLOTS_SETTING}")
        return 0
    line = f"Review: {slot} #{number} {head}"
    if not start:
        print(f"review: ask {line}")
        return 0
    if session.paused_default(root):
        print("review: agk paused; nothing started")
        return 0
    branch = launch.default_branch(root)
    here = launch.start_settings(root)  # brief #2548
    if not (here[0] and here[1]) or here != launch.start_settings(root, f"origin/{branch}"):
        print(f"review: nothing started: no adapter to start a reviewer {REVIEW_START_SETTINGS}")
        return 1
    if not launch.memory_allows(root):
        return 1
    issue = session.conductor_issue(repo)
    post(
        f"repos/{repo}/issues/{issue}/comments",
        "the Review: line was refused",
        "-f",
        f"body={line}",
    )
    return start_reviewer(root, repo, slot, number, head)


def routine_args(args: list[str]) -> tuple | None:
    """(`rerun`, number, apply), (`check-verdict`, path) or (`lease`, mode, name) for the forms
    of brief #700; None for any other form."""
    if args[:2] == ["rerun", "--pr"] and len(args) in (3, 4) and PR_NUMBER.fullmatch(args[2]):
        if args[3:] in ([], ["--apply"]):
            return ("rerun", int(args[2]), args[3:] == ["--apply"])
    if args[:1] == ["check-verdict"] and len(args) % 2 == 0 and args[1] and args[1][0] != "-":
        flags = dict(option_pairs(args[2:], strict=True))
        if len(flags) * 2 == len(args) - 2 and set(flags) <= {"--pr", "--root", "--open-briefs"}:
            if "--pr" not in flags or PR_NUMBER.fullmatch(flags["--pr"]):
                number = int(flags["--pr"]) if "--pr" in flags else None
                opened = flags.get("--open-briefs")
                return ("check-verdict", args[1], number, flags.get("--root"), opened)
    if args[:1] == ["lease"]:
        if args[1:] == ["--show"]:
            return ("lease", "--show", None)
        if len(args) == 3 and args[1] in ("--take", "--release") and NAME.fullmatch(args[2]):
            return ("lease", args[1], args[2])
    if args[:2] == ["over", "--pr"] and len(args) == 3 and PR_NUMBER.fullmatch(args[2]):
        return ("over", int(args[2]))
    if args[:2] == ["reprove", "--pr"] and len(args) in (3, 4, 5) and PR_NUMBER.fullmatch(args[2]):
        tail = args[3:]  # brief #2056: `--record` and `--record --apply` (ADR-0854)
        if tail in ([], ["--apply"], ["--record"], ["--record", "--apply"]):
            return ("reprove", int(args[2]), tail[-1:] == ["--apply"], tail[:1] == ["--record"])
    return None


def queue_args(args: list[str]) -> tuple[bool, int] | None:
    """(`--dry-run` given, the batch size) for `merge-queue [--dry-run] [--max-batch N]`; None
    for any other form."""
    rest = args[1:]
    dry = rest[:1] == ["--dry-run"]
    rest = rest[1:] if dry else rest
    if not rest:
        return dry, BATCH
    if len(rest) == 2 and rest[0] == "--max-batch" and BATCH_SIZE.fullmatch(rest[1]):
        return dry, int(rest[1])
    return None


def main(argv: list[str] | None = None, root: Path | None = None) -> int:
    utf8_output()
    args = sys.argv[1:] if argv is None else argv
    since = datetime.now(UTC)
    if args[:1] == ["watch"] and len(args) >= 3 and args[1] == "--since":
        parsed = when(args[2])
        if parsed is None:
            print(f"{USAGE}\n--since takes a time such as 2026-11-06T10:00:00Z", file=sys.stderr)
            return 2
        since, args = parsed, ["watch", *args[3:]]
    queue = queue_args(args) if args[:1] == ["merge-queue"] else None
    routine = routine_args(args)
    plain = args in (["sweep"], ["watch"], ["watch", "--once"])
    guard = watchdog_args(args) if args[:1] == ["watchdog"] else None
    gate = review_args(args)
    tracker = plan_args(args) if args[:1] == ["plan-body"] else None
    if queue is None and routine is None and guard is None and gate is None and not plain:
        if tracker is not None:
            try:
                return plan_body(repo_root() if root is None else root, *tracker)
            except merge_cleared.Unreadable as exc:
                print(f"FAIL conductor: GitHub cannot be read ({exc})", file=sys.stderr)
                return merge_cleared.EXIT_UNREADABLE
            except CheckError as exc:
                print(f"FAIL conductor: {exc}", file=sys.stderr)
                return 1
        print(USAGE, file=sys.stderr)
        return 2
    if routine is not None and routine[0] == "check-verdict" and routine[3]:
        root = Path(routine[3])  # brief #1441: `--root DIR`
    try:
        root = repo_root() if root is None else root
        if guard is not None and guard[1]:  # brief #1452: inside the one refusal line
            print(install_line(root, guard[0], sys.platform, guard[2]))
            return 0
        if queue is not None:
            return merge_queue(root, *queue)
        if routine is not None:
            if routine[0] == "rerun":
                return rerun(root, routine[1], routine[2])
            if routine[0] == "check-verdict":
                return check_verdict(routine[1], root, routine[2], routine[4])
            if routine[0] == "over":
                return over(root, routine[1])
            if routine[0] == "reprove":
                return reprove(root, routine[1], routine[2], routine[3])
            return lease(root, routine[1], routine[2])
        if guard is not None:
            return watchdog(root, guard[0], guard[2], guard[3])
        if gate is not None:
            return review(root, *gate)
        if args == ["sweep"]:
            return sweep(root)
        return watch(root, since, args[1:] == ["--once"])
    except merge_cleared.Held as exc:
        print(f"{args[0]}: held: {exc}")
        return merge_cleared.EXIT_HELD
    except merge_cleared.Unreadable as exc:
        print(f"FAIL conductor: GitHub cannot be read ({exc})", file=sys.stderr)
        return merge_cleared.EXIT_UNREADABLE
    except CheckError as exc:
        print(f"FAIL conductor: {exc}{root_hint(Path.cwd())}", file=sys.stderr)  # ADR-0610
        return 1


if __name__ == "__main__":
    sys.exit(main())
