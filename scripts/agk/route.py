# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The router: one label for the state of every pull request (SPEC-0032 rules 1, 2 and 8).

    python3 route.py                         route what the GitHub event of the job names
    python3 route.py --pr N [--dry-run]      route one pull request (a person or a test)
    python3 route.py --all [--dry-run]       route every open pull request
    python3 route.py --branch [--dry-run]    route the default branch: its red-branch brief
    python3 route.py --health [--dry-run]    the health issues alone (local mode has no job)

It runs in the workflow `agk-route.yml` on `pull_request`, `issue_comment`, `workflow_run` and
`push` to the default branch, with the job's `GITHUB_TOKEN`, from a checkout of the default
branch: it runs no code of a pull request. For each pull request to route it reads the facts with
GET (the head, the latest run of each check and the latest status of each context of the head,
`mergeable_state`, the comments, the reviews, the changed files) and sets exactly one of the
states of `STATES`, each naming its actor in its description, removing the others and the old
`agk:ready` (amendment 150, ADR-0385); `pr_state` gives the label and its actor, the first of
`STATES` that holds, except that `agk:conflict` comes before the checks, and `agk:parked`, a
person's hold, is never set or removed. A label set with the job's
token starts no workflow, so the router cannot loop. It writes labels and, for the default branch
(SPEC-0032 rule 7), the one issue `The default branch is red`: on a `push` to the default branch
or a finished workflow on it, it reads the checks of the branch's head and, when they fail, opens
or updates that issue as a brief (`Priority: 0`, `Advances: none`) that names the failing check,
the sha and the run and no cause, and closes it when the branch is green, with every open copy of
the same shape whoever wrote it (brief #916); while checks still run it does nothing.
A run woken by a finished workflow (`workflow_run`) also sweeps (brief #309): it re-reads every
open pull request labelled `agk:ci-running` that the event did not name and relabels each one whose
required checks have all finished, by the same rules, writing the label only, so a wake lost to
another event does not leave a green pull request at `agk:ci-running`.
No review, no merge, and one comment only: the reply `Correction needed:` to a verdict whose
`Final:` line it cannot read (brief 238), and one comment `Unreadable: <rule>` for another
conductor line it cannot read, which sets `agk:review` while it is the newest (brief #854). When a
pull request merges (`pull_request` closed, the job runs only for a merge), the brief its body
names with `Finishes: #n` or `Closes #n` beside `Brief: #n` is closed as completed, with one
comment that names the merge commit (brief 302, ADR-0178); apart
from the health issues below, that is the only other issue it closes. Messages name the rule,
never a value.
A covered fix list on the full head whose every `Final:` line accepts an ADR the pull request
changes (SPEC-0021 rule 3a) clears the head for the label, as `merge_cleared.py` clears it, so a
pull request merged on it ends with `agk:merge-ready` (brief #601, ADR-0293).
With `builder_start = "assign"` every run of the job also reads the conductor lease and the slot
leases and opens, updates or closes the plain issues `No live conductor` and `Builder pool down`,
labelled `agk-health` (brief #776 answer 5, ADR-0368); with `start` it reads none of them.
Brief #1116 (ADR-0476): a run of the event job that labels a pull request `agk:merge-ready`, the
state it did not have before (nor the old `agk:ready`), starts the merger workflow once for it with
`workflow_dispatch` and the input `pr`, only while `[flow] auto_merge = true` in GitHub mode (the
setting the merger reads), and not for a `Verdict:` or `Approve:` comment or an edited `Final:`,
on which the merger starts by itself. `--pr`, `--all` and `--dry-run` start nothing, and a start
that GitHub refuses prints one line and fails no routing: the merger's schedule still sweeps.
Brief #1143 (ADR-0485): a run of the event job for the default branch that reads its required
checks green when the branch turns green (this run closes the red-branch issue, or the checks
were pending or red before the run of the finished workflow that woke it) starts the merger the
same way once for every open pull request labelled `agk:merge-ready`, under the same setting, and
not twice for one that entered that state in the same run. A branch that stays green, stays red
or still runs starts nothing, and `--branch` starts nothing.
Brief #1212 (ADR-0513): while the one open local-mode record issue exists (`Local mode since ...`,
the issue `merge_cleared.py` finds, read once per run), a required check of the head that never
reported is satisfied when the newest `Report:` of the pull request's author on that head carries
the `Evidence:` line of `prepush.py` naming the head, and failed when that report records a failed
step (`prepush: stopped at ...` or `failed: step ...`); without such evidence the head is the
builder's (`agk:build`), never `agk:ci-running`. A check that reported is judged as before.
`agk:merge-ready` then also needs the verdict's `Local evidence:` and `Evidence check: agrees` for
the head, read by `merge_cleared.local_evidence`; without them a cleared head is `agk:review`.
While the checkout's agk.toml sets `paused = true` (brief #348, ADR-0196) it prints `agk paused`
and reads and writes nothing, whatever it was asked to route.
"""

from __future__ import annotations

import base64
import datetime
import json
import os
import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path
from typing import Any
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from check_amendments import amendment_key, digests, settle_on, settled_key
from common import (
    BRIEF_NUMBER,
    PAUSED_LINE,
    CheckError,
    agent_apps,
    config_source,
    covered_fix_list,
    final_accepts,
    finished_brief,
    finishes_problem,
    load_config,
    paused,
    repo_root,
    required_checks,
    utf8_output,
    verdict_problem,
    who_fields,
    without_who,
)
from merge_cleared import (
    MERGER_CREATED,
    MERGER_VARIABLE,
    OWNER_COMMAND,
    PROTECTED,
    RECORD_TITLE,
    Nothing,
    github_mode,
    local_evidence,
    local_mode,
    max_behind_setting,
    records_specs,
)
from merge_cleared import Held as EvidenceHeld  # route.py has a Held of its own
from merge_cleared import Refused as EvidenceRefused
from metrics import counted_authors, covered_head, latest_verdict_body, verdicts
from reviewers import (
    APPROVE,
    APPROVE_SHORT,
    approval_shas,
    confirmed_comments,
    first_line,
    login_of,
    person_approvals,
    solo_person,
    spec_approvers,
    specs_named_approved,
    verdict_authors,
    via_agent,
)
from session import (
    ANSWER_LINE,  # brief #1901: the owner wait's id match, one reading
    NOT_BLOCKING,  # brief #2286: the not-blocking form, one reading
    OWNER_WITHDRAWN,  # brief #2137: the withdrawal line, one reading
    QUESTION_ID,
    READY_REPORT,
    READY_REPORTS,  # noqa: F401 - route.READY_REPORTS is the one list (brief #1568)
    RED_TITLE,
    ROUTER_PAIR,
    TIDY_DEFAULTS,
    agreed_not_blocking,  # brief #2286: the owner wait's agreement, one reading
    carried_check,
    count_call,
    gh,
    is_builder,
    is_red,
    pages,
    repo_name,
    tidy_settings,
)
from session_plan import shared_indexes  # SPEC-0050 rule 3 (brief #1740)

NAME = "route"
USAGE = "usage: route.py [--pr N | --all | --branch | --health] [--dry-run]"
ROUTER_JOB = "agk-route"
MERGER_WORKFLOW = "merger.yml"  # brief #1116 (ADR-0476): started once per pull request entering
MERGE_READY = "agk:merge-ready"
MERGER_STARTS = MERGER_CREATED  # comments on which merger.yml starts by itself
# brief #1554 answer 5 (ADR-0654): the first lines agk-route.yml's job starts on, created and
# edited, from the readers below; the kit's own tests hold them equal to its `if:`
ROUTER_EDITED = ("Verdict:", "Approve:", "Final:")  # FORM_LINES' verdict, approval and status
ROUTER_CREATED = (
    "Verdict:",
    "Approve:",
    "Approval:",
    "Correction:",
    "Assign:",
    "Request:",
    "Owner needed:",
    "Question:",
    "Maintainer answer:",
    "Report:",
    "Answer:",  # OWNER_ANSWER_LINES: the steward's evidence answer unparks (brief #1534)
)
STATES = (  # (label, actor, what), amendment 150 item 1; pr_state's precedence (ADR-0385)
    ("agk:parked", "owner", "a person holds it"),
    ("agk:build", "builder", "a draft, or no ready Report: on the head"),
    ("agk:ci-running", "checks", "the required checks of the head run"),
    ("agk:ci-red", "builder", "a required check of the head failed"),
    ("agk:conflict", "builder", "a conflict with the default branch"),
    ("agk:review", "conductor", "a verdict on the reported head"),
    ("agk:fix", "builder", "the fix list on the head"),
    ("agk:question", "owner", "an answer to Owner needed:"),
    ("agk:approve", "owner", "a spec approval the head needs"),
    ("agk:owner-merge", "owner", "the merge of a cleared head only the owner may merge"),  # #1733
    ("agk:merge-ready", "merger", "the guarded merge"),
    # amendment 162 (ADR-0453): not in the order; it replaces a builder's state, see `state_of`
    ("agk:handover", "launcher", "a new builder for a pull request whose builder stopped"),
    # brief #1740 (ADR-0725): not in the order; it replaces a cleared state, see `cleared_state`
    ("agk:reprove", "builder", "merge the default branch and re-prove"),
)
ACTOR = {label: actor for label, actor, _ in STATES}
PARKED = "agk:parked"
OLD_READY = "agk:ready"  # read as agk:merge-ready until the next release (amendment 150 item 2)
LABELS = (*(label for label, _, _ in STATES if label != PARKED), OLD_READY)  # set or removed
OWNER_PATHS = PROTECTED  # the one list merge_cleared.py refuses (SPEC-0039 rule 5)
BRIEF_LINE = re.compile(r"^Brief: #\d+", re.MULTILINE)
HANDOVER = "agk:handover"
REPROVE = "agk:reprove"  # brief #1740 (ADR-0725): a cleared head in SPEC-0050 rule 6's state
CLEARED_STATES = ("agk:merge-ready", "agk:owner-merge")  # the states `agk:reprove` replaces
REPROVE_UNKNOWN = "re-prove: #{} unknown (cannot be read)"  # SPEC-0050 rule 5's form
# amendment 162 item 3; agk:reprove since brief #1740 (ADR-0725)
BUILDER_STATES = ("agk:build", "agk:ci-red", "agk:conflict", "agk:fix", REPROVE)
# brief #1101 answer 1 (ADR-0471): the owner's turn; never replaced by agk:handover
OWNER_STATES = ("agk:question", "agk:approve", "agk:owner-merge", "agk:parked")
HANDING_OVER = re.compile(r"Report: ([0-9a-f]{7,40}) handing over\b:?\s*(.*)$")  # item 2
NO_RESTART = re.compile(r"(?:to \S|done\b)")  # a successor named, or nothing left
NOT_A_BUILDER = ("Verdict:", "Answer:", "Correction:")  # lines that never clear a hand-over
BUILT = READY_REPORT  # brief #1568 (ADR-0658): the forms of `READY_REPORTS`, read in session.py
COLORS = {
    "agk:build": "c2e0c6",
    "agk:ci-running": "fbca04",
    "agk:ci-red": "d93f0b",
    "agk:conflict": "b60205",
    "agk:review": "0e8a16",
    "agk:fix": "d4c5f9",
    "agk:question": "5319e7",
    "agk:approve": "5319e7",
    "agk:owner-merge": "5319e7",
    "agk:merge-ready": "0e8a16",
    "agk:handover": "f9d0c4",
    "agk:reprove": "fef2c0",
    "agk-brief": "1d76db",
    "agk-health": "b60205",
    "agk:parked": "c5def5",
}
DESCRIPTIONS = {
    "agk-brief": "AGK: a brief a builder session can take",
    "agk-health": "AGK: the conductor or the builder pool has no valid lease",
    **{label: f"AGK: {actor} acts next: {what}" for label, actor, what in STATES},
}
FAILED_RUN = {"failure", "timed_out", "cancelled", "action_required", "startup_failure", "stale"}
FAILED_STATUS = {"failure", "error"}
NOT_REPORTED_RUN = "cancelled"  # a latest run so ended is not reported (brief #1656, ADR-0690)
APPROVAL_ASK = re.compile(r"Maintainer answer: amendment \d+ approved|Approve: SPEC-\d{4}")  # #1656
# brief #1735 (ADR-0723): the offered line, alone, and the approval an answer's first line gives
APPROVAL_LINE = re.compile(r"Approve: SPEC-(\d{4})|Maintainer answer: amendment (\d+) approved")
APPROVAL_ANSWER = re.compile(
    r"Approve: (?:[0-9a-f]{7,40} )?SPEC-(\d{4})(?!\d)|Maintainer answer: amendment (\d+) approved\b"
)
ASKED = re.compile(
    r"Approval: (SPEC-\d{4}) (\S+) Draft -> Approved, waiting for a person"
    r"(?:: post \"Approve: (SPEC-\d{4})\")?"
)
REPORT_HEAD = re.compile(r"Report: ([0-9a-f]{7,40})(?![0-9A-Za-z])")  # brief #1212
EVIDENCE_LINE = re.compile(  # the line `prepush.py --record` prints (docs/guides/local-mode.md)
    r"Evidence: prepush schema \d+, head ([0-9a-f]{12}), \d+ steps ok, record [0-9a-f]{12}\b"
)
FAILED_STEP = ("prepush: stopped at ", "failed: step ")  # a failed step of prepush or evidence.py
RECORD_OPEN: dict[str, bool] = {}  # repo -> the project is in local mode, read once per run
RECORD_SEARCH = 'repo:{repo} is:issue is:open in:title "{title}"'  # brief #1263 answer 6
OPEN_PULLS: dict[str, list | None] = {}  # repo -> the open pull requests, read once per run
WROTE_LABELS: set[str] = set()  # repos whose pull request labels this run changed
SUMMARY = re.compile(r"Summary: (\S.{0,118}\S|\S)")
PIPELINE_COUNTS = ("review", "fix", "ci-red", "conflict", "approve", "ready")
SPEC_TITLE = re.compile(r"# SPEC-\d{4}: (\S.*)")
SPEC_FILE = re.compile(r"docs/specs/(\d{4})-[^/]+\.md")


class ReadOnly(Exception):
    """The job's token cannot write (a fork's pull request gets a read-only token): skip."""


def write(endpoint: str, *extra: str, method: str, what: str = "rule 2: a label") -> None:
    """One write with `gh api`; a 403 is `ReadOnly`, any other failure a CheckError."""
    count_call(method)  # brief #1877 answer 2
    proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["gh", "api", "--method", method, endpoint, *who_fields(endpoint, method, extra, "router")],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if proc.returncode == 0 or (method == "DELETE" and "404" in proc.stderr):
        return
    if "403" in proc.stderr:
        raise ReadOnly
    raise CheckError(f"{what} cannot be written")


class Held:
    """The one commit record that `metrics.covered_head` asks its source for."""

    def __init__(self, commit: dict) -> None:
        self.commit = commit

    def get(self, key: str, endpoint: str) -> dict:
        return self.commit


# --- the decision (rule 2) --------------------------------------------------------------------


def specs_approved_by(files: list[dict]) -> set[str]:
    """The specs the pull request sets to `Approved`, from the patches of its changed files."""
    found = set()
    for item in files:
        match = SPEC_FILE.fullmatch(str(item.get("filename") or ""))
        patch = str(item.get("patch") or "")
        if match and "+- Status: Approved" in patch.splitlines():
            found.add(f"SPEC-{match.group(1)}")
    return found


approved_by_a_person = person_approvals


def asked_for(body: str) -> set[str]:
    """The specs the conductor's `Approval:` lines of a verdict ask a person to approve."""
    found = map(ASKED.fullmatch, (x.strip() for x in body.splitlines()))
    return {m.group(1) for m in found if m and m.group(3) in (None, m.group(1))}


def search_once(endpoint: str) -> dict | None:
    """One `gh api` GET of a search; None when it fails for any reason. A rate limit is a failed
    search here, never a wait (brief #1263 answer 6b): the search limit is not the core limit
    that `session.gh` waits for, and the caller falls back to paging at once."""
    count_call("GET")  # brief #1877 answer 2
    proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["gh", "api", "--method", "GET", endpoint],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if proc.returncode != 0:
        return None
    try:
        found = json.loads(proc.stdout)
    except ValueError:
        return None
    return found if isinstance(found, dict) else None


def record_issues(repo: str) -> list[dict]:
    """The open issues that may be the local-mode record issue: one search call (brief #1263
    answer 6); when the search fails or is rate-limited, today's paging of every open issue
    (answer 6b), never a failed search read as "no record issue". Issues that cannot be read
    at all are none: the router then labels as it does in CI mode."""
    query = RECORD_SEARCH.format(repo=repo, title=RECORD_TITLE)
    found = search_once("search/issues?q=" + quote(query, safe=""))
    items = found.get("items") if isinstance(found, dict) else None
    total = found.get("total_count") if isinstance(found, dict) else None
    if isinstance(items, list) and isinstance(total, int):
        return [x for x in items if isinstance(x, dict)]
    issues = pages(f"repos/{repo}/issues?state=open")
    return [x for x in issues if isinstance(x, dict)] if isinstance(issues, list) else []


def checkout_settings(root: Path | None) -> dict:
    """The checkout's agk.toml as written; {} when there is none or it cannot be read."""
    if root is None:
        return {}
    try:
        return config_source(root)
    except (OSError, ValueError):
        return {}


def record_open(repo: str, root: Path | None = None) -> bool:
    """Whether the project is in local mode, decided as `merge_cleared.local_mode` decides it
    (brief #1212 answer 1, brief #1263 answer 6): `execution = "local"` in the checkout's agk.toml
    answers without any issue read; only otherwise the record issue is looked for. Read once per
    run; the conductor's guard reads it with this function (brief #1263 answer 1)."""
    if repo not in RECORD_OPEN:
        data = checkout_settings(root)
        RECORD_OPEN[repo] = local_mode(data, []) or local_mode(data, record_issues(repo))
    return RECORD_OPEN[repo]


def open_pulls(repo: str) -> list | None:
    """The open pull requests, read once per run and reused for every pull request, the sweep, the
    merger's start and, when the run changed no label, the pipeline document (brief #1263 answer
    7); None when unreadable,
    which is not kept, so a later step reads again."""
    if OPEN_PULLS.get(repo) is None:
        OPEN_PULLS[repo] = pages(f"repos/{repo}/pulls?state=open")
    return OPEN_PULLS[repo]


def note_label(repo: str, n: int, wanted: str | None) -> None:
    """Keep the run's list of open pull requests true after pull request N was routed: its `agk:`
    labels become WANTED, or it leaves the list when it is no longer open (None)."""
    found = OPEN_PULLS.get(repo)
    if not isinstance(found, list):
        return
    for pr in list(found):
        if isinstance(pr, dict) and pr.get("number") == n:
            if wanted is None:
                found.remove(pr)
                continue
            kept = [x for x in pr.get("labels") or [] if str((x or {}).get("name")) not in LABELS]
            pr["labels"] = [*kept, {"name": wanted}]


def local_proof(f: dict, head: str) -> str:
    """`failed`, `ok` or `none` for HEAD: `ready_record`, the one reading (brief #2456 answer 1)."""
    return ready_record(f, head)


def ready_record(f: dict, head: str) -> str:
    """Brief #2456 answer 1 (ADR-1013), the one reading of "this head has its evidence record" for
    the router, the review queue and the stop hook: `failed` when the newest `Report:` of the pull
    request's author on HEAD names a failed step; `ok` when a comment by that author or an
    `agent_apps` app holds `Evidence record: <HEAD> <sha256>` and a fenced record of that digest
    for exactly HEAD (`evidence.py post`'s form), or the conductor's own record of HEAD (a
    `Report:` by a verdict author with an agreeing `Local evidence:` line, `conductor.py
    reprove`); else `none`. An `Evidence:` line in a report is a pointer, never the proof."""
    import evidence  # read only here: the record comment's one form (brief #2329)

    me = str(f.get("author") or "").lstrip("@").lower()
    comments = [c for c in f.get("comments") or [] if isinstance(c, dict)]
    newest = None
    for c in comments:
        match = REPORT_HEAD.match(first_line(c))
        if match and me and login_of(c) == me and head.startswith(match.group(1)):
            newest = c
    lines = [x.strip() for x in str((newest or {}).get("body") or "").splitlines()]
    if any(x.startswith(FAILED_STEP) for x in lines):
        return "failed"
    apps = {str(a).lower() for a in f.get("agent_apps") or ()}
    authors = {str(a).lstrip("@").lower() for a in f.get("authors") or ()}
    agrees = f"Local evidence: {head} Evidence check: agrees"
    for c in comments:
        body = str(c.get("body") or "")
        first = evidence.RECORD_FIRST.fullmatch(first_line(c))
        if first and first.group(1) == head and evidence.trusted(c, me, apps):
            data = evidence.block_of(body, first.group(2))
            try:
                if data is not None and evidence.parse(data)[0].get("head") == head:
                    return "ok"
            except evidence.Usage:
                continue
        mine = REPORT_HEAD.match(first_line(c))
        if mine and head.startswith(mine.group(1)) and login_of(c) in authors:
            if any(x.strip().startswith(agrees) for x in body.splitlines()):
                return "ok"
    return "none"


def deferred_scan(f: dict) -> bool:
    """Whether the pull request body defers the secret scan (`Secret-scan: deferred to CI`,
    ADR-0327): in local mode no CI scan follows, so such a record is no ready record, as the
    conductor's light re-prove reads it (brief #2199 answer 3, ADR-0909)."""
    import prepush  # read only here: prepush's one deferral line, as conductor.py reads it

    return prepush.DEFER_LINE in [x.strip() for x in str(f.get("body") or "").splitlines()]


def local_cleared(f: dict, comments: list[dict], authors: list[str] | None, head: str) -> bool:
    """Whether the latest verdict carries the local evidence `merge_cleared.py` needs for HEAD
    (`Local evidence:` and `Evidence check: agrees`, or `differs` with the accept answer)."""
    allowed = {str(a).lstrip("@").lower() for a in authors or []}
    body = latest_verdict_body(comments, authors)
    found = [c for c in comments if login_of(c) in allowed and c.get("body") == body]
    if not body or not found:
        return False
    approvers = [str(a).lstrip("@").lower() for a in f.get("approvers") or []]
    try:
        local_evidence(found[-1], comments, head, approvers)
    except EvidenceHeld:
        return False
    return True


def latest_runs(checks: list[dict]) -> list[dict]:
    """The latest run of each check name: the highest `id`, the later `started_at` on a tie.

    An older run of a name (a cancelled one, one a newer run replaced) is ignored, as GitHub's
    required checks ignore it; a latest run that failed or was cancelled still counts. A skipped
    run (the `push` workflows start jobs of the same names that `if:` skips) is never the latest
    while the name has a run that was not skipped; a name with only skipped runs keeps its
    newest."""
    ran = {str(r.get("name") or "") for r in checks if r.get("conclusion") != "skipped"}
    kept = [
        r for r in checks if r.get("conclusion") != "skipped" or str(r.get("name") or "") not in ran
    ]
    newest: dict[str, dict] = {}
    for run in kept:
        key = str(run.get("name") or "")
        rank = (run.get("id") or 0, str(run.get("started_at") or ""))
        held = newest.get(key)
        if held is None or rank > (held.get("id") or 0, str(held.get("started_at") or "")):
            newest[key] = run
    return list(newest.values())


def latest_statuses(statuses: list[dict]) -> list[dict]:
    """The latest status of each context (the highest `id`), as GitHub reads them."""
    newest: dict[str, dict] = {}
    for item in statuses:
        key = str(item.get("context") or "")
        held = newest.get(key)
        if held is None or (item.get("id") or 0) > (held.get("id") or 0):
            newest[key] = item
    return list(newest.values())


def listed_as(name: object, names: set[str]) -> str | None:
    """The listed name that NAME reports for, or None (brief #2597, ADR-1056): the name itself, or
    `X` for `X (<anything>)`, GitHub's name for each run of the matrix job `X`. A name that only
    begins with `X` (`X-extra`, `X(1)`) is another name."""
    text = str(name or "")
    if text in names:
        return text
    if not text.endswith(")"):
        return None
    return next((n for n in sorted(names) if text.startswith(f"{n} (")), None)


def judged(
    checks: list[dict],
    statuses: list[dict],
    required: list[str] | None,
    wait: bool = True,
    cancelled_unreported: bool = False,
) -> tuple[list[dict], list[dict], bool]:
    """(the latest runs, the latest statuses, whether a required name has not reported).

    With `required` (the `required_checks` of agk.toml) only a run named in it and a status whose
    context is named in it are judged; a check that is not listed never decides a label. Without
    it every run and status counts; a listed name also covers its matrix runs (`listed_as`). The
    router's own job is never judged. With `wait` false (the
    default branch, where a workflow such as `proof` may never run) a listed name that has not
    reported is not waited for: the head waits only for the names that have a run or a status.
    With `cancelled_unreported` (the router's labels, brief #1656 answer 2, ADR-0690) a judged
    latest run that was cancelled is left out and its name reads as not reported; the callers that
    re-run a red check keep it as red."""
    runs = [c for c in latest_runs(checks) if c.get("name") != ROUTER_JOB]
    latest = latest_statuses(statuses)
    if required is not None:
        names = {x for x in required if x != ROUTER_JOB}
        runs = [c for c in runs if listed_as(c.get("name"), names)]
        latest = [s for s in latest if listed_as(s.get("context"), names)]
    kept = [c for c in runs if not cancelled_unreported or c.get("conclusion") != NOT_REPORTED_RUN]
    dropped = len(kept) < len(runs)
    if required is None:
        return kept, latest, wait and dropped
    seen = {listed_as(c.get("name"), names) for c in kept}
    seen |= {listed_as(s.get("context"), names) for s in latest}
    return kept, latest, wait and bool(names - seen)


def final_accept_clears(body: str, head: str, files: list[dict]) -> bool:
    """Whether the latest verdict BODY is a covered fix list on the full HEAD whose every `Final:`
    line accepts an ADR that the pull request adds or modifies (SPEC-0021 rule 3a): the cases that
    `merge_cleared.py` clears (`accepted_adrs`, and the file test of `hold_list`), which the label
    reads as cleared (brief #601, ADR-0293)."""
    covered = covered_fix_list(body)
    if covered is None or not head or covered[0] != head:
        return False
    accepts = final_accepts(covered[1])
    if not accepts:
        return False
    touched = {f.get("filename") for f in files if f.get("status") in ("added", "modified")}
    return all(path in touched for path in accepts)


def description_of(label: str) -> str:
    """The GitHub description of a label the router creates (amendment 150 item 1)."""
    return DESCRIPTIONS.get(label, "AGK: the state of a pull request")


def decide(f: dict) -> str:
    """The one label of a pull request from its facts (the label of `pr_state`)."""
    return pr_state(f)[0]


def pr_state(f: dict) -> tuple[str, str]:
    """(the one state label, its actor): the first state that holds, in order (ADR-0385)."""
    label = state_of(f)
    return label, ACTOR[label]


def reported(f: dict, head: str) -> bool:
    """Whether the author's `Report:` names HEAD as ready, fixed or merged (amendment 150)."""
    me = str(f.get("author") or "").lower()
    for c in f.get("comments") or []:
        match = BUILT.match(first_line(c))
        if match and login_of(c) == me and head.startswith(match.group(1)):
            return True
    return False


def for_maintainers(line: str) -> bool:
    """A builder's question only the owner can answer: a first line that starts `Question: Q-` and
    contains `for the maintainers`, by any author (brief #1043 answer 1, ADR-0442)."""
    return line.startswith("Question: Q-") and "for the maintainers" in line


def asks_owner(f: dict, comments: list[dict], authors: list[str] | None) -> bool:
    """An `Owner needed:` by a listed verdict author with no later answer by a spec approver, which
    a new head does not close (amendment 172, ADR-0497), or a `for_maintainers` question with no
    later such answer and no later head (amendment 150 item 1, Q-846-4, ADR-0442); the two are
    kept apart, so a question never closes an `Owner needed:`; comments are in the order GitHub
    lists them."""
    return owner_ask(f, comments, authors) is not None


def owner_ask(f: dict, comments: list[dict], authors: list[str] | None) -> str | None:
    """The state of the open ask of `asks_owner`, which closes as it says: `agk:approve` when an
    open `Owner needed:` names `Maintainer answer: amendment <n> approved` or `Approve: SPEC-<n>`
    (brief #1656 answer 1, ADR-0690), `agk:question` for any other open ask, then
    `agk:owner-merge` for an open merge ask (`merge_ask`) on a pull request that is not a draft,
    whose latest trusted verdict clears the head and which was asked at or after the head's last
    push; a stale merge ask is read as absent. While an approval ask is open, the approver's answer
    gives the approval and leaves the merge ask open (brief #1733 answers 1 and 5, ADR-0722).
    Brief #1735 (ADR-0723): an approval ask is an offered line for a spec or amendment this pull
    request changes (`approval_ask`), so a recap or a quote inside a merge ask or a note asks
    nothing; an approval line for a spec the pull request does not change closes nothing, and one
    of several asked approvals closes only its own (`answer_step`).
    Brief #1901 (ADR-0788): a maintainers question is kept by its Q id (`QUESTION_ID`, else
    `question`), and an `Answer:` of `ANSWER_LINE` naming that id by an answerer of
    `session.owner_people` (the listed verdict authors and the spec approvers), after it, closes
    that question only, as the owner wait does; it closes no `Owner needed:`, approval or merge
    ask. None when no ask is open.
    Brief #1957 (ADR-0813): with `settle` (`[steward] settle_amendments` on), the steward's
    settled line (`check_amendments.settled_key`, for an amendment `settles` holds as settleable
    at the head with the line's `Text:` digest) by a spec approver closes that amendment's open
    approval only; the `Owner needed:` closes with it only when nothing else is open (no other
    approval, and no ask with no approval line or with a Q id), and questions stay open.
    Brief #2137 (ADR-0885): an `OWNER_WITHDRAWN` line by the listed author of an earlier open
    `Owner needed:`, naming its comment id, closes that ask only (a merge ask too), with the
    approvals it alone offers, giving none; questions stay open.
    Brief #2286 (ADR-0948): a question whose newest first line is in the `NOT_BLOCKING` form is
    dropped at the end when `agreed_not_blocking` agrees for the newest trusted verdict and the
    head (with the facts' `carried`, as the owner wait passes it); it stays the owner's
    `nb:<Q-id>`, and anything else fails closed."""
    approvers = {str(a).lower() for a in f.get("approvers") or []}
    listed = {str(a).lstrip("@").lower() for a in authors or []}
    pushed = str(
        (((f.get("commit") or {}).get("commit") or {}).get("committer") or {}).get("date") or ""
    )
    files = f.get("files")  # None: unread, today's reading (brief #1735 Q-1)
    owner_open = False  # an `Owner needed:`: only the owner's answer closes it (brief #1168)
    plain_open = False  # an open `Owner needed:` asking more than approvals (brief #1957)
    pending: set[str] = set()  # the approvals open asks offer (brief #1656, brief #1735)
    questions: set[str] = set()  # open maintainers questions by Q id: an answer or a newer head
    marked: set[str] = set()  # brief #2286: the Q ids whose newest question is not blocking
    answerers = approvers | {str(a).lstrip("@").lower() for a in f.get("authors") or []}
    merge_at: str | None = None  # an open merge ask, when it was posted (brief #1733)
    merge_id = merge_by = ""  # its comment id and author (brief #2137)
    open_asks: dict[str, tuple[str, set[str], bool]] = {}  # id -> (author, approvals, plain)
    for c in comments:
        line = first_line(c)
        body = str(c.get("body") or "")
        settles = f.get("settles") if f.get("settle") is True else None
        key = settled_key(line, body, settles) if isinstance(settles, dict) else None
        if key in pending and login_of(c) in approvers:  # brief #1957 answer 3 (ADR-0813)
            pending.discard(key)  # its own approval only (fix list item 1)
            owner_open = owner_open and bool(pending or plain_open)
            open_asks = open_asks if owner_open else {}
            continue
        if (gone := OWNER_WITHDRAWN.match(line)) and login_of(c) in listed:  # brief #2137
            cid = gone.group(1)
            if cid == merge_id and merge_at is not None and login_of(c) == merge_by:
                merge_at = None
            elif cid in open_asks and open_asks[cid][0] == login_of(c):
                offered = open_asks.pop(cid)[1]
                pending -= offered - set().union(*(a[1] for a in open_asks.values()))
                owner_open = bool(open_asks)
                plain_open = any(a[2] for a in open_asks.values())
            continue
        if line.startswith("Owner needed:") and login_of(c) in listed:
            asked = approval_ask(body, files)
            if merge_ask(body, f.get("number")) and not asked:
                merge_at = str(c.get("created_at") or "")
                merge_id, merge_by = str(c.get("id")), login_of(c)
                continue
            owner_open = True
            plain = not asked or QUESTION_ID.search(body) is not None
            plain_open = plain_open or plain
            pending |= asked
            open_asks[str(c.get("id"))] = (login_of(c), set(asked), plain)
        elif for_maintainers(line):
            if not pushed or str(c.get("created_at") or "") >= pushed:
                found = QUESTION_ID.search(line)
                questions.add(found.group(0) if found else "question")
                if found:  # brief #2286: the newest first line for the id decides
                    (marked.add if NOT_BLOCKING in line else marked.discard)(found.group(0))
        elif line.startswith("Answer:") and login_of(c) in answerers:
            if found := ANSWER_LINE.match(line):  # brief #1901: an evidence answer, its id only
                questions.discard(found.group(1))
        elif line.startswith(("Maintainer answer:", "Approve:")) and login_of(c) in approvers:
            if answer_step(line, files, pending) != "all":
                continue  # misplaced, or one of several asked approvals (brief #1735)
            if not pending:
                merge_at = None
            owner_open = plain_open = False
            questions, pending, open_asks = set(), set(), {}
    newest, head = latest_verdict_body(comments, authors), str(f.get("head") or "")
    carried = f.get("carried") if callable(f.get("carried")) else None
    questions -= {q for q in marked if agreed_not_blocking(q, newest, head, carried)}
    if owner_open and pending:
        return "agk:approve"
    if owner_open or questions:
        return "agk:question"
    if merge_at is not None and not f.get("draft") and (not pushed or merge_at >= pushed):
        if clears_head(f, comments, authors):
            return "agk:owner-merge"
    return None


def approval_key(found: re.Match) -> str:
    """`SPEC-<nnnn>` or `amendment <n>` of an `APPROVAL_LINE`, `APPROVAL_ASK` or answer match."""
    text = found.group(0)
    spec = re.search(r"SPEC-(\d{4})", text)
    if spec is not None:
        return f"SPEC-{spec.group(1)}"
    number = re.search(r"amendment (\d+)", text)
    return f"amendment {int(number.group(1)) if number else 0}"


def changed_names(files) -> set[str] | None:
    """The changed file names of FILES (dicts with `filename`, or names); None when unread."""
    if not isinstance(files, list):
        return None
    return {str(x.get("filename") or "") if isinstance(x, dict) else str(x) for x in files}


def changes(key: str, names: set[str]) -> bool:
    """Whether NAMES change the spec or amendment KEY names: `docs/specs/<nnnn>-*.md` or
    `docs/runs/proposed-spec-amendments-<n>.md` (brief #1735 answer 1)."""
    if key.startswith("SPEC-"):
        lead = f"docs/specs/{key[5:]}-"
        return any(n.startswith(lead) and n.endswith(".md") for n in names)
    return f"docs/runs/proposed-spec-amendments-{key.split()[1]}.md" in names


def approval_ask(body: str, files) -> set[str]:
    """The approvals an `Owner needed:` BODY asks for (brief #1735 answer 1, ADR-0723): each line
    that, stripped of spaces and of one wrapping pair of backticks, is exactly
    `Approve: SPEC-<nnnn>` or `Maintainer answer: amendment <n> approved`, for a spec or amendment
    whose file FILES (the pull request's changed files) holds. A line inside a sentence or a quote,
    or for a spec the pull request does not change, asks nothing. FILES None (unread): every
    `APPROVAL_ASK` match anywhere counts, as before (Q-1735-1)."""
    names = changed_names(files)
    if names is None:
        return {approval_key(m) for m in APPROVAL_ASK.finditer(body)}
    asked = set()
    for raw in body.splitlines():
        line = raw.strip()
        if len(line) > 1 and line[0] == line[-1] == "`":
            line = line[1:-1].strip()
        found = APPROVAL_LINE.fullmatch(line)
        if found is not None and changes(key := approval_key(found), names):
            asked.add(key)
    return asked


def approval_answer(line: str) -> str | None:
    """The spec or amendment an answer's first LINE approves (`Approve: [<sha> ]SPEC-<nnnn>` or
    `Maintainer answer: amendment <n> approved`), else None (brief #1735 answer 3)."""
    found = APPROVAL_ANSWER.match(line)
    return approval_key(found) if found is not None else None


def answer_step(line: str, files, pending: set[str]) -> str:
    """What an approver's `Approve:` or `Maintainer answer:` first LINE does (brief #1735 answers 2
    and 3, ADR-0723): `none` for an approval of a spec or amendment that FILES do not change;
    `one` when it approves one asked approval of PENDING (removed from it) and another stays
    open; else `all`, every open item closing as before. FILES None: `all`, as before."""
    key = approval_answer(line)
    names = changed_names(files)
    if key is None or names is None:
        return "all"
    if not changes(key, names):
        return "none"
    if pending - {key}:
        pending.discard(key)
        return "one"
    return "all"


def merge_ask(body: str, number) -> bool:
    """Whether an `Owner needed:` BODY names the owner's merge command of `merge_cleared.py`
    (`OWNER_COMMAND`) for pull request NUMBER (brief #1733 answer 1, ADR-0722)."""
    return isinstance(number, int) and OWNER_COMMAND.format(number) in body


def clears_head(f: dict, comments: list[dict], authors: list[str] | None) -> bool:
    """Whether the latest trusted verdict clears the head as `base_state` reads it: a cleared
    verdict naming it, a covered fix list whose `Final:` lines it accepts, or a covered head."""
    head = str(f.get("head") or "")
    listed = verdicts(comments, authors) or []
    kind, sha = listed[-1] if listed else ("", "")
    names_head = bool(sha) and head.startswith(sha)
    if names_head and kind == "cleared":
        return True
    latest = latest_verdict_body(comments, authors)
    if names_head and final_accept_clears(latest, head, f.get("files") or []):
        return True
    return covered_head(Held(f.get("commit") or {}), head, comments, authors) == "yes"


def handover_reason(line: str) -> str | None:
    """The reason of a `Report: <head> handing over: <reason>` first line, `six hours` for the
    older form with none, or None for any other line (amendment 162 item 2, ADR-0453)."""
    match = HANDING_OVER.match(line)
    if not match:
        return None
    return match.group(2).strip() or "six hours"


def handed_over(f: dict) -> dict | None:
    """The newest `Report:` by the pull request's author or a listed verdict author when it hands
    over with a reason that needs a new builder (not `to <session>` or `done`), with no later
    comment by those authors but a `Verdict:`, `Answer:` or `Correction:`, and no later push;
    else None (amendment 162 item 3). Comments are in the order GitHub lists them."""
    speakers = {str(a).lstrip("@").lower() for a in f.get("authors") or []}
    speakers.add(str(f.get("author") or "").lstrip("@").lower())
    speakers.discard("")
    newest = None
    for c in f.get("comments") or []:
        if login_of(c) not in speakers:
            continue
        line = first_line(c)
        if line.startswith("Report:"):
            newest = c
        elif newest is not None and not line.startswith(NOT_A_BUILDER):
            newest = None  # a builder spoke again after the hand-over
    reason = handover_reason(first_line(newest)) if newest is not None else None
    # reason is None whenever newest is; the first test only narrows newest for the type check
    if newest is None or reason is None or NO_RESTART.match(reason):
        return None
    pushed = str(
        (((f.get("commit") or {}).get("commit") or {}).get("committer") or {}).get("date") or ""
    )
    if pushed and pushed > str(newest.get("created_at") or ""):
        return None
    return newest


def state_of(f: dict) -> str:
    """The state of `pr_state`; a builder's state becomes `agk:handover` while its builder has
    handed over with no successor (amendment 162 item 3, ADR-0453), and an owner's state never
    does (brief #1101 answer 1, ADR-0471)."""
    label = base_state(f)
    if label in OWNER_STATES or label not in BUILDER_STATES:
        return label
    return HANDOVER if handed_over(f) is not None else label


def base_state(f: dict) -> str:
    """The first state of `STATES` that holds, before a hand-over is read; an open owner ask comes
    right after `agk:parked`, before every builder state (brief #1101 answer 1, ADR-0471)."""
    if PARKED in (f.get("labels") or ()):  # a person's hold; never set or removed (Q-846-1)
        return PARKED
    head = str(f.get("head") or "")
    comments = f.get("comments") or []
    if f.get("solo_person"):  # brief 277: the person's confirmation is the verdict and approval
        parents = (f.get("commit") or {}).get("parents") or []
        heads = {head} | ({str(parents[0].get("sha"))} if len(parents) == 1 else set())
        comments = confirmed_comments(
            comments, f.get("agent_apps") or (), f["solo_person"], heads=heads
        )
    authors = counted_authors(f.get("authors"), f.get("author"))
    ask = owner_ask(f, comments, authors)  # on a draft too (brief #1043 answer 2, ADR-0442)
    if ask is not None:
        return cleared_state(f, ask)
    plan = planning(f)
    if f.get("draft") and not plan:
        return "agk:build"
    if f.get("mergeable_state") == "dirty":  # before the checks: none start on it (Q-846-8)
        return "agk:conflict"
    listed = verdicts(comments, authors) or []
    kind, sha = listed[-1] if listed else ("", "")
    names_head = bool(sha) and head.startswith(sha)
    covered = covered_head(Held(f.get("commit") or {}), head, comments, authors) == "yes"
    brief = BRIEF_LINE.search(str(f.get("body") or ""))
    if brief and not (names_head or covered or reported(f, head)):  # Q-846-3, Q-846-7
        return "agk:build"
    checks, statuses, missing = judged(
        f.get("checks") or [], f.get("statuses") or [], f.get("required"), cancelled_unreported=True
    )
    unreported = missing or (not checks and not statuses)
    local = bool(f.get("local"))  # brief #1212: the local-mode record issue is open
    if unreported and (plan or not local):  # brief #2298: a planning head waits on its checks
        return "agk:ci-running"
    if any(c.get("status") != "completed" for c in checks) or any(
        s.get("state") == "pending" for s in statuses
    ):
        return "agk:ci-running"
    if any(c.get("conclusion") in FAILED_RUN for c in checks) or any(
        s.get("state") in FAILED_STATUS for s in statuses
    ):
        return "agk:ci-red"
    # brief #2199 (ADR-0909): in local mode a builder's ready head (a ready `Report:` names it, no
    # verdict does) carries its own record whether or not its checks reported, so no review is
    # spent only to ask for it; a head that never reported needs the record as before (#1212)
    ready = local and reported(f, head) and not (names_head or covered)
    if unreported or ready:  # local mode: the builder's evidence stands in for the checks
        proof = local_proof(f, head)
        if proof == "failed":
            return "agk:ci-red"
        if proof != "ok" or deferred_scan(f):
            return "agk:build"
    if plan and not (names_head or covered):  # brief #2298 answer 2 (amendment 293)
        return "agk:approve"
    if f.get("unreadable"):  # brief #854 answer 2: the conductor sees it at its next pass
        return "agk:review"
    flipped = specs_approved_by(f.get("files") or [])
    people = approved_by_a_person(
        comments,
        f.get("reviews") or [],
        f.get("approvers") or [],
        flipped,
        f.get("agent_apps") or (),
    )
    latest = latest_verdict_body(comments, authors)
    accepted = names_head and final_accept_clears(latest, head, f.get("files") or [])
    if names_head and kind in ("fix", "rejected") and not accepted:
        return "agk:fix"
    if names_head and asked_for(latest) - people:
        return "agk:approve"
    if (names_head and kind == "cleared") or accepted or covered:
        # brief #797 answer 4: an approval given while the spec on the head still reads Draft;
        # the merger records it in the merge instead (brief #1520, `merger`: `records_specs`)
        drafts = set(f.get("draft_specs") or ()) & specs_named_approved(
            comments, f.get("approvers") or []
        )
        if f.get("merger"):
            drafts = set()
        if (flipped - people) | drafts:
            return "agk:approve"
        files = {str(x.get("filename") or "") for x in f.get("files") or []}
        owner = any(p.startswith(OWNER_PATHS) for p in files)
        if owner:
            return cleared_state(f, "agk:owner-merge")
        if local and not local_cleared(f, comments, authors, head):
            return "agk:review"  # brief #1212: the merger needs the verdict's local evidence
        return cleared_state(f, "agk:merge-ready")
    return "agk:review"


def planning(f: dict) -> bool:
    """Brief #2298 answer 2 (ADR-0953, amendment 293): a pull request with no `Brief: #<n>` line
    whose head branch is not a builder's (`[tidy] branch_prefix` and a number) never takes a
    builder's state. Facts read without the branch are a builder's, as before."""
    branch = f.get("branch")
    if branch is None or BRIEF_LINE.search(str(f.get("body") or "")):
        return False
    prefix = f.get("builder_prefix") or TIDY_DEFAULTS["branch_prefix"]
    return not is_builder(str(branch), str(prefix))


def cleared_state(f: dict, label: str) -> str:
    """LABEL, unless it is a cleared state (`CLEARED_STATES`) and the facts' `reprove` (from
    `reprove_of`, absent or None when not read) puts the head in SPEC-0050 rule 6's state: then
    `agk:conflict` on a dirty merge, `agk:review` for the light re-prove of rule 7a (the
    conductor's `reprove --apply`), else `agk:reprove` (brief #1740 answers 1 and 2, ADR-0725)."""
    kind = f.get("reprove")
    if label not in CLEARED_STATES or kind not in ("full", "light", "behind"):
        return label
    if f.get("mergeable_state") == "dirty":
        return "agk:conflict"
    return "agk:review" if kind == "light" else REPROVE


def paths_of(files) -> set[str]:
    """The paths a list of changed files names: each file, and a renamed file's old name."""
    found: set[str] = set()
    for item in files:
        if isinstance(item, dict) and item.get("filename"):
            found.add(str(item["filename"]))
            if item.get("status") == "renamed" and item.get("previous_filename"):
                found.add(str(item["previous_filename"]))
    return found


def reprove_of(
    files, compare, indexes: list[str], limit: int | None
) -> tuple[str, list[str]] | None:
    """(`full`, `light`, `behind` or `none`, the re-prove files) of a pull request from its
    changed FILES and the COMPARE of its head with the default branch (`compare/<head>...<default>`,
    whose files and `ahead_by` are the default branch's since the merge base), SPEC-0050 rules 6
    to 8 (brief #1740 answer 1, ADR-0725): `light` when every file both change is one of INDEXES
    (`[flow] shared_indexes`), `behind` with LIMIT (`[flow] max_behind_merges`) set and more
    commits than it, else `none`. None when either cannot be read: never a clean state."""
    theirs = compare.get("files") if isinstance(compare, dict) else None
    if not isinstance(files, list) or not isinstance(theirs, list):
        return None
    both = sorted(paths_of(files) & paths_of(theirs))
    if both:
        return ("light" if all(p in indexes for p in both) else "full"), both
    if limit is None:
        return "none", []
    ahead = compare.get("ahead_by")
    if isinstance(ahead, bool) or not isinstance(ahead, int):
        return None
    return ("behind" if ahead > limit else "none"), []


def reprove_settings(root: Path) -> tuple[list[str], int | None]:
    """(`[flow] shared_indexes`, `[flow] max_behind_merges`) of the checkout, each refused as its
    own readers refuse it, naming the setting (brief #1740 answer 6)."""
    try:
        limit = max_behind_setting(checkout_settings(root))
    except EvidenceRefused as exc:
        raise CheckError(f"rule 2: {exc}") from None
    return shared_indexes(root), limit


def read_reprove(repo: str, n: int, facts: dict, root: Path) -> str | None:
    """The `reprove` fact of a pull request whose state would be cleared: one GET of the compare
    of its head with the checkout's default branch; a read that fails prints SPEC-0050 rule 5's
    `re-prove: #<n> unknown (cannot be read)` and leaves today's state (None)."""
    indexes, limit = reprove_settings(root)
    default = str(checkout_settings(root).get("default_branch") or "main")
    found = gh(f"repos/{repo}/compare/{facts['head']}...{quote(default, safe='')}")
    kind = reprove_of(facts.get("files"), found, indexes, limit)
    if kind is None:
        print(REPROVE_UNKNOWN.format(n), file=sys.stderr)
        return None
    return kind[0]


# --- reading the facts and writing the label (rules 1 and 8) ----------------------------------


def listing(endpoint: str, key: str | None = None) -> list | None:
    """A paged GET; `key` names the list inside an object (the check runs)."""
    if key is None:
        return pages(endpoint)
    found: list = []
    page = 1
    sep = "&" if "?" in endpoint else "?"
    while True:
        chunk = gh(f"{endpoint}{sep}per_page=100&page={page}")
        if not isinstance(chunk, dict) or not isinstance(chunk.get(key), list):
            return None
        found += chunk[key]
        if len(chunk[key]) < 100 or len(found) >= int(chunk.get("total_count") or 0):
            return found
        page += 1


def spec_reads_draft(repo: str, path: str, head: str) -> bool:
    """Whether the spec file at the head reads `Draft`; False when it cannot be read: the label
    only, the merge guard fails closed (brief #797 answer 4)."""
    record = gh(f"repos/{repo}/contents/{quote(path)}?ref={head}")
    try:
        text = base64.b64decode(record["content"]).decode("utf-8")
    except (KeyError, TypeError, ValueError):
        return False
    return "- Status: Draft" in text.splitlines()


def draft_specs_of(repo: str, files: list[dict], head: str) -> set[str]:
    """The specs the pull request adds or changes that still read `Draft` on the head."""
    found = set()
    for item in files:
        name = str(item.get("filename") or "")
        match = SPEC_FILE.fullmatch(name)
        if match and item.get("status") in ("added", "modified") and head:
            if spec_reads_draft(repo, name, head):
                found.add(f"SPEC-{match.group(1)}")
    return found


def settle_setting(root: Path) -> bool:
    """Whether the checkout sets `[steward] settle_amendments = true` (brief #1957, ADR-0813)."""
    return settle_on(root)


def amendment_settles(repo: str, files: list[dict], head: str, root: Path) -> dict[str, str]:
    """`check_amendments.digests` of the amendment files the pull request adds or changes, read at
    the head (fix list item 2); one GET each, only with the setting on; unreadable is absent."""
    texts: dict[str, str | None] = {}
    for item in files if settle_setting(root) and head else []:
        name = str(item.get("filename") or "")
        key = amendment_key(name)
        if key is None or item.get("status") not in ("added", "modified"):
            continue
        record = gh(f"repos/{repo}/contents/{quote(name)}?ref={head}")
        try:
            texts[key] = base64.b64decode(record["content"]).decode("utf-8")
        except (KeyError, TypeError, ValueError):
            texts[key] = None
    return digests(texts, root)


def read_facts(repo: str, n: int, root: Path) -> tuple[dict, dict] | None:
    """(the pull request, its facts); None when a fact that must be known cannot be read."""
    pr = gh(f"repos/{repo}/pulls/{n}")
    if not isinstance(pr, dict) or not isinstance(pr.get("head"), dict):
        return None
    head = str(pr["head"].get("sha") or "")
    checks = listing(f"repos/{repo}/commits/{head}/check-runs", "check_runs")
    comments = listing(f"repos/{repo}/issues/{n}/comments")
    files = listing(f"repos/{repo}/pulls/{n}/files")
    if checks is None or comments is None or files is None:
        return None
    status = gh(f"repos/{repo}/commits/{head}/status")
    reviews = listing(f"repos/{repo}/pulls/{n}/reviews")
    commit = gh(f"repos/{repo}/commits/{head}")
    facts = {
        "number": n,  # brief #1733: the merge ask names this pull request's number
        "head": head,
        "mergeable_state": pr.get("mergeable_state"),
        "checks": checks,
        "statuses": status.get("statuses", []) if isinstance(status, dict) else [],
        "comments": comments,
        "reviews": reviews or [],
        "authors": verdict_authors(root),
        "approvers": spec_approvers(root),
        "required": required_checks(root),
        "agent_apps": agent_apps(root),
        "solo_person": solo_person(root),
        "author": (pr.get("user") or {}).get("login"),
        "draft": pr.get("draft") is True,
        "body": str(pr.get("body") or ""),
        "branch": pr["head"].get("ref"),  # brief #2298: a planning change's state; unread: None
        "builder_prefix": tidy_settings(root)["branch_prefix"],
        "labels": [str(x.get("name")) for x in pr.get("labels") or []],
        "files": files,
        "draft_specs": draft_specs_of(repo, files, head),
        "merger": records_specs(checkout_settings(root)),
        "settle": settle_setting(root),  # brief #1957 (ADR-0813)
        "settles": amendment_settles(repo, files, head, root),
        "commit": commit if isinstance(commit, dict) else {},
        "local": record_open(repo, root),
        "carried": carried_check(root),  # brief #2286: an agreement on a carried head
    }
    facts["found"] = unreadable_lines(repo, n, facts)
    facts["unreadable"] = newest_is_unreadable(comments, facts["authors"], facts["found"])
    if base_state(facts) in CLEARED_STATES:  # brief #1740: the one compare, only when cleared
        facts["reprove"] = read_reprove(repo, n, facts, root)
    return pr, facts


class Labels:
    """The labels of the repository, read once, created when a label to set is missing."""

    def __init__(self, repo: str) -> None:
        self.repo = repo
        self.known: set[str] | None = None

    def ensure(self, name: str) -> None:
        if self.known is None:
            found = listing(f"repos/{self.repo}/labels")
            self.known = {str(x.get("name")) for x in found or []}
        if name not in self.known:
            write(
                f"repos/{self.repo}/labels",
                "-f",
                f"name={name}",
                "-f",
                f"color={COLORS[name]}",
                "-f",
                "description=" + description_of(name),
                method="POST",
            )
            self.known.add(name)


def apply(repo: str, n: int, current: list[str], wanted: str, labels: Labels) -> None:
    if wanted not in current or any(x in LABELS and x != wanted for x in current):
        WROTE_LABELS.add(repo)
    if wanted not in current:
        labels.ensure(wanted)
        write(f"repos/{repo}/issues/{n}/labels", "-f", f"labels[]={wanted}", method="POST")
    for name in current:
        if name in LABELS and name != wanted:
            write(f"repos/{repo}/issues/{n}/labels/{quote(name, safe='')}", method="DELETE")


CORRECTION = "Correction needed:"
ANSWERED = re.compile(r"\(verdict comment (\d+)\)")


def correct_verdicts(repo: str, n: int, comments: list[dict], authors: list[str] | None) -> None:
    """Tell the reviewer, once for each verdict comment, that a `Final:` line cannot be read.

    A `Verdict:` comment of a listed author with a problem (`verdict_problem`, brief 238) gets one
    reply that begins `Correction needed:`, gives the message and names the comment; a reply already
    there for that comment (found by its marker) means nothing new is posted. The reply is the last
    write of a routing; the label comes from `unreadable_lines` (brief #854)."""
    allowed = {a.lstrip("@").lower() for a in authors or []}
    answered = {
        m.group(1)
        for c in comments
        if str(c.get("body") or "").startswith(CORRECTION)
        for m in [ANSWERED.search(str(c.get("body")))]
        if m
    }
    for c in sorted(comments, key=lambda c: c.get("id") or 0):
        login = str((c.get("user") or {}).get("login") or "").lower()
        problem = verdict_problem(str(c.get("body") or "")) if login in allowed else None
        if problem and str(c.get("id")) not in answered:
            body = f"{CORRECTION} {problem} (verdict comment {c.get('id')})"
            write(
                f"repos/{repo}/issues/{n}/comments",
                "-f",
                f"body={body}",
                method="POST",
                what="rule 2: a correction",
            )


REFUSED = "an approval posted through an agent's app does not count; the person posts it themselves"
REFUSED_REVIEW = (
    "a review does not count as an approval while agent apps are listed, because a review cannot "
    "show which app posted it; the person posts `Approve: SPEC-<n>` as a comment from their own "
    "account"
)
ANSWERED_APPROVAL = re.compile(r"\(approval (comment|review) (\d+)\)")


def correct_approvals(
    repo: str,
    n: int,
    comments: list[dict],
    reviews: list[dict],
    approvers: list[str] | None,
    apps: list[str] | None,
    flipped: set[str] | None = None,
) -> None:
    """Tell the person, once for each comment or review, that their approval does not count
    (brief 242). A comment of a listed approver whose first line is an `Approve:` line and that
    GitHub records as posted through an app of `agent_apps` gets one reply that begins
    `Correction needed:` and names the comment. While `agent_apps` is not empty a review never
    counts, since it cannot show which app posted it (Q-242-1); a review of a listed approver that
    would have counted gets one reply that asks for the `Approve: SPEC-<n>` comment. A reply already
    there for that comment or review (found by its marker) means nothing new is posted. No label
    depends on it."""
    if not apps:
        return
    allowed = {a.lstrip("@").lower() for a in approvers or []}
    answered = {
        (m.group(1), m.group(2))
        for c in comments
        if str(c.get("body") or "").startswith(CORRECTION)
        for m in [ANSWERED_APPROVAL.search(str(c.get("body")))]
        if m
    }
    asked: list[tuple[str, dict, str]] = []
    for c in comments:
        line = first_line(c)
        if (
            (APPROVE.fullmatch(line) or APPROVE_SHORT.fullmatch(line))
            and login_of(c) in allowed
            and via_agent(c, apps)
        ):
            asked.append(("comment", c, REFUSED))
    for r in reviews:
        if login_of(r) in allowed and approval_shas(
            [], [r], list(allowed), [], flipped or set(), ()
        ):
            asked.append(("review", r, REFUSED_REVIEW))
    for kind, item, message in sorted(asked, key=lambda a: (a[0], a[1].get("id") or 0)):
        ident = str(item.get("id") or "")
        if ident and (kind, ident) not in answered:
            body = f"{CORRECTION} {message} (approval {kind} {ident})"
            write(
                f"repos/{repo}/issues/{n}/comments",
                "-f",
                f"body={body}",
                method="POST",
                what="rule 2: a correction",
            )


FORM_LINES = ("Verdict:", "Final:", "Correction:")
UNREADABLE = "Unreadable:"


def head_check(repo: str, n: int, body: str, head: str, files: list) -> str | None:
    """`conductor.head_problem`, the guard's check; a function so that a test can replace it."""
    import conductor  # conductor imports merge_cleared, which imports this file

    return conductor.head_problem(repo, n, body, head, files)


def form_lines(comments: list[dict], authors: list[str] | None) -> list[dict]:
    """The comments of a listed author whose first line is a conductor line, oldest first."""
    allowed = {a.lstrip("@").lower() for a in authors or []}
    return [
        c
        for c in sorted(comments, key=lambda c: c.get("id") or 0)
        if login_of(c) in allowed and first_line(c).startswith(FORM_LINES)
    ]


def unreadable_lines(repo: str, n: int, f: dict) -> list[tuple[dict, str]]:
    """(comment, rule) for each conductor line AGK cannot read (brief #854 answer 2), by the check
    the guard runs. A line is read as it stands now, so an edit counts. Only the newest line, when
    it is a verdict on the current head, is read against the pull request; a read that fails flags
    nothing, for the label alone depends on it and the merge guard fails closed."""
    import conductor  # conductor imports merge_cleared, which imports this file

    lines = form_lines(f.get("comments") or [], f.get("authors"))
    head = str(f.get("head") or "")
    found = []
    for comment in lines:
        body = str(comment.get("body") or "")
        problem = conductor.line_problem(body)
        if problem is None and comment is lines[-1] and first_line(comment).startswith("Verdict:"):
            named = first_line(comment).split()[-1]
            if head and head.startswith(named):
                try:
                    problem = head_check(repo, n, body, head, f.get("files") or [])
                except CheckError:
                    problem = None
        if problem:
            found.append((comment, problem))
    return found


def newest_is_unreadable(
    comments: list[dict], authors: list[str] | None, found: list[tuple[dict, str]]
) -> bool:
    """Whether the newest conductor line is one AGK cannot read; a later good line replaces it."""
    lines = form_lines(comments, authors)
    return bool(lines) and any(c.get("id") == lines[-1].get("id") for c, _ in found)


def report_unreadable(
    repo: str, n: int, comments: list[dict], found: list[tuple[dict, str]]
) -> None:
    """One comment `Unreadable: <rule>` for each line and rule, found again by its text. A line
    `correct_verdicts` already answers with `Correction needed:` gets no second comment."""
    said = {without_who(str(c.get("body") or "")) for c in comments}  # brief #1289
    for comment, problem in found:
        body = f"{UNREADABLE} {problem} (comment {comment.get('id')})"
        if body in said or verdict_problem(str(comment.get("body") or "").strip()):
            continue
        write(
            f"repos/{repo}/issues/{n}/comments",
            "-f",
            f"body={body}",
            method="POST",
            what="rule 2: a correction",
        )


def route_one(
    repo: str, n: int, root: Path, labels: Labels, dry: bool, entered: Any = None
) -> str | None:
    """Route pull request `n`; its label, or None when it is over; CheckError if unreadable."""
    got = read_facts(repo, n, root)
    if got is None:
        raise CheckError(f"rule 2: the facts of pull request #{n} cannot be read")
    pr, facts = got
    if pr.get("state") != "open" or pr.get("merged_at"):
        note_label(repo, n, None)
        return None
    wanted = decide(facts)
    current = [str(x.get("name")) for x in pr.get("labels") or []]
    if not dry:
        apply(repo, n, current, wanted, labels)
        note_label(repo, n, wanted)
        correct_verdicts(repo, n, facts.get("comments") or [], facts.get("authors"))
        report_unreadable(repo, n, facts.get("comments") or [], facts.get("found") or [])
        correct_approvals(
            repo,
            n,
            facts.get("comments") or [],
            facts.get("reviews") or [],
            facts.get("approvers"),
            facts.get("agent_apps"),
            specs_approved_by(facts.get("files") or []),
        )
    changed = [name for name in current if name in LABELS] != [wanted]
    print(f"#{n} {wanted}" + (" (changed)" if changed and not dry else ""))
    if entered is not None and not dry and entering_merge_ready(current, wanted):
        entered(n)
    return wanted


# --- the brief a merged pull request finishes (brief #302, ADR-0178) ---------------------------

FINISHED = "Finished by #{pr} (merge commit {sha})."
FINISHED_MARK = "Finished by #{pr} (merge commit "


CLOSES = re.compile(r"Closes (#\d+)")


def closing_brief(body: str | None) -> int | None:
    """The brief a body closes: its valid `Finishes: #n`, else a line `Closes #n` beside `Brief: #n`
    of the same number (brief #854 answer 3); a malformed `Finishes:` line closes nothing."""
    if finishes_problem(body) is not None:
        return None
    if (found := finished_brief(body)) is not None:
        return found
    lines = [x.strip() for x in str(body or "").splitlines()]
    brief = next((x[len("Brief:") :].strip() for x in lines if x.startswith("Brief:")), "")
    named = BRIEF_NUMBER.fullmatch(brief)
    if named and any((m := CLOSES.fullmatch(x)) and m.group(1) == brief for x in lines):
        return int(named.group(1))
    return None


def finish_brief(repo: str, n: int, dry: bool) -> int | None:
    """Close the brief that merged pull request `n` finishes; its number, or None.

    The pull request is read again with GET: only one GitHub reports as merged, whose body has a
    line `Finishes: #b` or `Closes #b` beside `Brief: #b` (the same number, `closing_brief`),
    closes issue #b,
    and only while #b is an open issue (not a pull request) labelled `agk-brief`. The router posts
    one comment on it that names the pull request and the merge commit, unless one for this pull
    request is there already, then closes it as completed, and removes its label `agk:taken`
    (brief #2309; a failed removal is one `note:` line). A brief GitHub's own `Closes #b` already
    closed, still labelled `agk-brief` and `agk:taken`, gets that one DELETE and nothing else: no
    comment, no close (brief #2315, ADR-0958). It touches no other issue."""
    pr = gh(f"repos/{repo}/pulls/{n}")
    if not isinstance(pr, dict):
        raise CheckError(f"rule 8: pull request #{n} cannot be read")
    if not (pr.get("merged") is True or pr.get("merged_at")):
        return None
    brief = closing_brief(pr.get("body"))
    if brief is None:
        return None
    issue = gh(f"repos/{repo}/issues/{brief}")
    if not isinstance(issue, dict):
        raise CheckError("rule 8: the brief a merged pull request finishes cannot be read")
    labels = {str((x or {}).get("name")) for x in issue.get("labels") or []}
    if "pull_request" in issue or "agk-brief" not in labels:
        return None
    taken = "agk:taken" in labels  # brief #2309 (ADR-0955): the close takes the take's mark
    if issue.get("state") != "open":  # brief #2315 (ADR-0958): GitHub's keyword closed it first
        if not taken:
            return None
        if dry:
            print(f"#{brief} would lose the label agk:taken")
            return brief
        untake(repo, brief)
        return brief
    if dry:
        print(f"#{brief} would be closed (finished by #{n})")
        if taken:
            print(f"#{brief} would lose the label agk:taken")
        return brief
    comments = listing(f"repos/{repo}/issues/{brief}/comments")
    if comments is None:
        raise CheckError("rule 8: the comments of the brief a pull request finishes cannot be read")
    mark = FINISHED_MARK.format(pr=n)
    if not any(str(c.get("body") or "").startswith(mark) for c in comments):
        sha = str(pr.get("merge_commit_sha") or "unknown")
        body = FINISHED.format(pr=n, sha=sha)
        where = f"repos/{repo}/issues/{brief}"
        write(f"{where}/comments", "-f", f"body={body}", method="POST", what="rule 8: the brief")
    args = ("-f", "state=closed", "-f", "state_reason=completed")
    write(f"repos/{repo}/issues/{brief}", *args, method="PATCH", what="rule 8: the brief")
    print(f"#{brief} closed (finished by #{n})")
    if taken:
        try:
            untake(repo, brief)
        except ReadOnly:
            print(f"note: the label agk:taken could not be removed from #{brief}; the close stands")
    return brief


def untake(repo: str, brief: int) -> None:
    """Remove the label `agk:taken` from a finished brief with one DELETE; a failure is one `note:`
    line (brief #2309), and `ReadOnly` goes to the caller (brief #2315 answer 3)."""
    try:
        write(f"repos/{repo}/issues/{brief}/labels/agk%3Ataken", method="DELETE")
    except CheckError:
        print(f"note: the label agk:taken could not be removed from #{brief}; the close stands")
        return
    print(f"#{brief} lost the label agk:taken")


def stale_running(repo: str, done: set[int]) -> list[int]:
    """The open pull requests labelled `agk:ci-running`, other than DONE (brief #309 answer 2)."""
    found = open_pulls(repo)
    if found is None:
        raise CheckError("rule 1: the open pull requests cannot be read for the sweep")
    return [
        int(p["number"])
        for p in found
        if isinstance(p.get("number"), int)
        and p["number"] not in done
        and "agk:ci-running" in {str(x.get("name")) for x in p.get("labels") or []}
    ]


def sweep_one(
    repo: str, n: int, root: Path, labels: Labels, dry: bool, entered: Any = None
) -> str | None:
    """Relabel one pull request left at `agk:ci-running` once its required checks have finished,
    by the same rules as `route_one`; it writes the label only, and nothing while checks run."""
    got = read_facts(repo, n, root)
    if got is None:
        raise CheckError(f"rule 2: the facts of pull request #{n} cannot be read")
    pr, facts = got
    if pr.get("state") != "open" or pr.get("merged_at"):
        return None
    wanted = decide(facts)
    if wanted == "agk:ci-running":
        return wanted
    current = [str(x.get("name")) for x in pr.get("labels") or []]
    if not dry:
        apply(repo, n, current, wanted, labels)
        note_label(repo, n, wanted)
    print(f"#{n} {wanted} (swept)")
    if entered is not None and not dry and entering_merge_ready(current, wanted):
        entered(n)
    return wanted


# --- the start of the merger (brief #1116, ADR-0476) -------------------------------------------


def entering_merge_ready(current: list[str], wanted: str) -> bool:
    """WANTED is `agk:merge-ready` and the pull request had neither it nor the old `agk:ready`."""
    return wanted == MERGE_READY and not {MERGE_READY, OLD_READY} & set(current)


def merger_on(root: Path) -> bool:
    """The merger merges here: `[flow] auto_merge = true` in GitHub mode, as merge_cleared.py
    reads it (`github_mode`); a setting it refuses starts nothing."""
    try:
        github_mode(config_source(root))
    except (Nothing, CheckError, ValueError):
        return False
    return True


def merger_starts_itself(name: str, event: dict) -> bool:
    """The comment of this event already starts merger.yml (its `issue_comment` condition)."""
    if name != "issue_comment":
        return False
    if os.environ.get(MERGER_VARIABLE) == "off":  # brief #1554 answer 4: its job does not start
        return False
    body = str((event.get("comment") or {}).get("body") or "")
    if body.startswith(MERGER_STARTS):
        return True
    return event.get("action") == "edited" and body.startswith("Final:")


def start_merger(repo: str, default: str, n: int) -> None:
    """One `workflow_dispatch` of merger.yml on the default branch with the input `pr`; a refusal
    prints one line and is not a failure of the routing."""
    endpoint = f"repos/{repo}/actions/workflows/{MERGER_WORKFLOW}/dispatches"
    try:
        write(
            endpoint,
            "-f",
            f"ref={default}",
            "-f",
            f"inputs[pr]={n}",
            method="POST",
            what="brief #1116: the start of the merger",
        )
    except (ReadOnly, CheckError):
        print(f"merger: not started for #{n} (permission actions: write on the router's job)")
        return
    print(f"#{n} merger started")


# --- the default branch (rule 7) ---------------------------------------------------------------


def branch_state(
    checks: list[dict], statuses: list[dict], required: list[str] | None = None
) -> str:
    """`pending`, `red` or `green` for the checks of the default branch's head, judged by the
    required checks of the project that have a run or a status on that head (brief 231): a listed
    check that never runs on the default branch is not waited for, and a head none of them has
    reported is `pending`."""
    checks, statuses, missing = judged(checks, statuses, required, wait=False)
    if missing or (not checks and not statuses):
        return "pending"
    if any(c.get("status") != "completed" for c in checks) or any(
        s.get("state") == "pending" for s in statuses
    ):
        return "pending"
    failed = any(c.get("conclusion") in FAILED_RUN for c in checks)
    return "red" if failed or any(s.get("state") in FAILED_STATUS for s in statuses) else "green"


def failing(
    checks: list[dict],
    statuses: list[dict],
    repo: str,
    sha: str,
    required: list[str] | None = None,
) -> tuple[str, str]:
    """(name, link) of the first failing check by name, or status, among the judged ones."""
    runs, latest, _ = judged(checks, statuses, required, wait=False)
    bad = sorted(
        (str(c.get("name") or ""), str(c.get("html_url") or c.get("details_url") or ""))
        for c in runs
        if c.get("conclusion") in FAILED_RUN
    ) + sorted(
        (str(s.get("context") or ""), str(s.get("target_url") or ""))
        for s in latest
        if s.get("state") in FAILED_STATUS
    )
    name, url = bad[0] if bad else ("", "")
    return name, url or f"https://github.com/{repo}/commit/{sha}/checks"


def one_line(text: str) -> str:
    return " ".join(str(text).split()) or "unnamed"


RED_RUNBOOK = "docs/runbooks/red-default-branch.md"  # SPEC-0056 rule 13: a path, never a value


def red_body(name: str, sha: str, url: str) -> str:
    """The red-branch brief in the shape of a brief; it names the check, the sha, the run and the
    page of steps."""
    return (
        'Sentence: "The default branch is red: the required checks of its head fail."\n'
        f"Answers:\n1. Failing check: {one_line(name)}\n2. Head: {one_line(sha)}\n"
        f"3. Run: {one_line(url)}\n"
        f"Runbook: {RED_RUNBOOK}\n"
        "Priority: 0\nAdvances: none\nTouches: **\nSize: S\n"
        "Broad: a red default branch can start in any file\n"
        "Prior: none: the router writes this brief from the failing check; the fix's own brief"
        " searches the record\n"
        "Class: a red default branch; seen 0 (counted by the fix's own brief, not by the router)\n"
    )


def red_copies(found: list[dict]) -> list[dict]:
    """Every open issue in the shape of the red-branch brief, whoever wrote it (brief #916 answer
    3): the title `RED_TITLE` and the lines `Priority: 0` and `Advances: none`, oldest first. A
    green branch closes them all, so no stale copy holds every merge; `is_red` still counts only
    the router's own (answer 4)."""

    def shaped(item: dict) -> bool:
        lines = {x.rstrip() for x in str(item.get("body") or "").splitlines()}
        return (
            "pull_request" not in item
            and item.get("title") == RED_TITLE
            and (set(ROUTER_PAIR) <= lines)
        )

    return sorted((i for i in found if shaped(i)), key=lambda i: i["number"])


def turned_green(
    state: str,
    checks: list[dict],
    statuses: list[dict],
    required: list[str] | None,
    closed: bool,
    suite: Any = None,
) -> bool:
    """The default branch turns green in this run (brief #1143 answer 1): its head is green and
    either this run closes the red-branch issue, or the head was pending or red without the
    check runs of SUITE, the check suite of the finished workflow that woke the run."""
    if state != "green":
        return False
    if closed:
        return True
    if suite is None:
        return False
    before = [
        {**c, "status": "in_progress", "conclusion": None}
        if (c.get("check_suite") or {}).get("id") == suite
        else c
        for c in checks
    ]
    return branch_state(before, statuses, required) != "green"


def route_branch(
    repo: str,
    default: str,
    labels: Labels,
    dry: bool,
    required: list[str] | None = None,
    suite: Any = None,
) -> tuple[str, bool]:
    """Open, update or close the red-branch brief from the checks of the default branch's head;
    the state and whether the branch turned green in this run (`turned_green`)."""
    tip = gh(f"repos/{repo}/branches/{default}")
    sha = str(((tip or {}).get("commit") or {}).get("sha") or "") if isinstance(tip, dict) else ""
    checks = listing(f"repos/{repo}/commits/{sha}/check-runs", "check_runs") if sha else None
    status = gh(f"repos/{repo}/commits/{sha}/status") if sha else None
    found = pages(f"repos/{repo}/issues?state=open&labels=agk-brief")
    if checks is None or found is None:
        raise CheckError("rule 7: the checks of the default branch cannot be read")
    statuses = status.get("statuses", []) if isinstance(status, dict) else []
    state = branch_state(checks, statuses, required)
    open_red = sorted((i for i in found if is_red(i)), key=lambda i: i["number"])
    print(f"default branch {state}")
    if state == "pending" or dry:
        return state, False
    issues = f"repos/{repo}/issues"
    if state == "green":
        closing = red_copies(found)
        for item in closing:
            args = ("-f", "state=closed", "-f", "state_reason=completed")
            write(f"{issues}/{item['number']}", *args, method="PATCH", what="rule 7: the issue")
        return state, turned_green(state, checks, statuses, required, bool(closing), suite)
    name, url = failing(checks, statuses, repo, sha, required)
    body = red_body(name, sha, url)
    write_red(repo, open_red, body, labels)
    return state, False


def merge_ready(repo: str) -> list[int]:
    """The open pull requests labelled `agk:merge-ready` (brief #1143 answer 1)."""
    found = open_pulls(repo)
    if found is None:
        raise CheckError("rule 7: the open pull requests cannot be read for the merger")
    return [
        int(p["number"])
        for p in found
        if isinstance(p.get("number"), int)
        and MERGE_READY in {str((x or {}).get("name")) for x in p.get("labels") or []}
    ]


def branch_suite(name: str, event: dict) -> Any:
    """The check suite of the finished workflow on the default branch that woke this run."""
    if name != "workflow_run":
        return None
    return (event.get("workflow_run") or {}).get("check_suite_id")


def write_red(repo: str, open_red: list[dict], body: str, labels: Labels) -> None:
    """Open the red-branch brief with BODY, or update the oldest of OPEN_RED (the router's own
    open ones, oldest first) when its body differs (SPEC-0032 rule 7). `merge_cleared.py` calls
    it after a red governance run (SPEC-0039 rule 6, brief #551), so there is one issue."""
    issues = f"repos/{repo}/issues"
    if open_red:
        if str(open_red[0].get("body") or "") != body:
            write(
                f"{issues}/{open_red[0]['number']}",
                "-f",
                f"body={body}",
                method="PATCH",
                what="rule 7: the issue",
            )
    else:
        labels.ensure("agk-brief")
        args = ("-f", f"title={RED_TITLE}", "-f", f"body={body}", "-f", "labels[]=agk-brief")
        write(issues, *args, method="POST", what="rule 7: the issue")


def route_health(root: Path, repo: str, labels: Labels, dry: bool) -> None:
    """Open, update or close the issues `No live conductor` and `Builder pool down` from the
    leases (brief #776 answer 5, ADR-0368). A lease that cannot be read says so and writes
    nothing: unknown is never dead, and it fails no routing."""
    import conductor  # conductor imports merge_cleared, which imports this file

    try:
        rows = conductor.pool_state(root, repo)
        found = pages(f"repos/{repo}/issues?state=open&labels=agk-health") if rows else []
    except CheckError as exc:
        print(f"health: skipped: {exc}")
        return
    if found is None:
        print("health: skipped: the open health issues cannot be read")
        return
    issues = f"repos/{repo}/issues"
    for title, down, waits, text in rows:
        same = sorted(
            (i for i in found if i.get("title") == title and "pull_request" not in i),
            key=lambda i: i["number"],
        )
        print(f"health: {title}: {'down' if down else 'ok'}{', work waits' if waits else ''}")
        if dry:
            continue
        if not down:
            for item in same:
                ended = ("-f", "state=closed", "-f", "state_reason=completed")
                target = f"{issues}/{item['number']}"
                write(target, *ended, method="PATCH", what="health: the issue")
        elif waits and not same:
            labels.ensure("agk-health")
            args = ("-f", f"title={title}", "-f", f"body={text}", "-f", "labels[]=agk-health")
            write(issues, *args, method="POST", what="health: the issue")
        elif waits and str(same[0].get("body") or "") != text:
            target = f"{issues}/{same[0]['number']}"
            write(target, "-f", f"body={text}", method="PATCH", what="health: the issue")


# --- which pull requests an event names (rule 1) ----------------------------------------------


def open_numbers(repo: str, head: str | None = None) -> list[int]:
    found = open_pulls(repo) or []
    return [
        int(p["number"])
        for p in found
        if isinstance(p.get("number"), int)
        and (head is None or (p.get("head") or {}).get("sha") == head)
    ]


def targets(name: str, event: dict, repo: str, default: str) -> list[int]:
    if name == "pull_request":
        number = (event.get("pull_request") or {}).get("number")
        return [number] if isinstance(number, int) else []
    if name == "issue_comment":
        issue = event.get("issue") or {}
        return [issue["number"]] if "pull_request" in issue and "number" in issue else []
    if name == "push":
        return open_numbers(repo) if event.get("ref") == f"refs/heads/{default}" else []
    if name == "workflow_run":
        run = event.get("workflow_run") or {}
        if run.get("head_branch") == default:
            return open_numbers(repo)
        listed = [p["number"] for p in run.get("pull_requests") or [] if "number" in p]
        return listed or open_numbers(repo, str(run.get("head_sha") or ""))
    return []


def on_default_branch(name: str, event: dict, default: str) -> bool:
    """A push to the default branch, or a finished workflow run on it (rule 7)."""
    if name == "push":
        return event.get("ref") == f"refs/heads/{default}"
    if name == "workflow_run":
        return (event.get("workflow_run") or {}).get("head_branch") == default
    return False


# --- the pipeline document (SPEC-0036 rules 2 to 5) --------------------------------------------


def summary_of(body: object) -> str:
    """The sentence of the first `Summary:` line of a pull request body, or `unknown`."""
    for line in str(body or "").splitlines():
        found = SUMMARY.fullmatch(line.strip())
        if found:
            return found.group(1)
    return "unknown"


def spec_title(repo: str, path: str, head: str) -> str:
    """The title of the spec file at the head of a pull request, or `unknown`."""
    if not re.fullmatch(r"docs/specs/\d{4}-[^/]+\.md", path) or not head:
        return "unknown"
    record = gh(f"repos/{repo}/contents/{quote(path)}?ref={head}")
    try:
        text = base64.b64decode(record["content"]).decode("utf-8")
    except (KeyError, TypeError, ValueError):
        return "unknown"
    found = SPEC_TITLE.match(text.splitlines()[0] if text else "")
    return found.group(1).strip() if found else "unknown"


def approve_items(repo: str, pr: dict, root: Path) -> list[dict]:
    n = int(pr["number"])
    url = str(pr.get("html_url") or "")
    unread = [{"number": n, "spec": "unknown", "spec_title": "unknown", "url": url}]
    comments = listing(f"repos/{repo}/issues/{n}/comments")
    if comments is None:
        return unread
    body = latest_verdict_body(comments, counted_authors(verdict_authors(root), None))
    head = str((pr.get("head") or {}).get("sha") or "")
    found = [ASKED.fullmatch(x.strip()) for x in body.splitlines() if ASKED.fullmatch(x.strip())]
    return [
        {
            "number": n,
            "spec": m.group(1),
            "spec_title": spec_title(repo, m.group(2), head),
            "url": url,
        }
        for m in found
    ] or unread


LOCAL_PIPELINE = ".agk-pipeline.json"


def pipeline_document(repo: str, root: Path) -> dict:
    """What waits for a person, from the open pull requests: the run's one read of them when it
    changed no label (brief #1263 answer 7), else a fresh read that shows the labels it wrote."""
    now = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    fresh = repo in WROTE_LABELS or OPEN_PULLS.get(repo) is None
    found = pages(f"repos/{repo}/pulls?state=open") if fresh else open_pulls(repo)
    doc: dict = {"schema": 1, "as_of": now, "ready": [], "approve": []}
    if found is None:
        doc["counts"] = {k: "unknown" for k in PIPELINE_COUNTS}
        return doc
    held = {k: [] for k in PIPELINE_COUNTS}
    for pr in found:
        names = {(x or {}).get("name") for x in pr.get("labels") or []}
        if names & {"agk:merge-ready", "agk:owner-merge"}:  # schema 1 until build (b) of #846
            names.add(OLD_READY)
        for k in PIPELINE_COUNTS:
            if f"agk:{k}" in names and isinstance(pr.get("number"), int):
                held[k].append(pr)
    doc["counts"] = {k: len(v) for k, v in held.items()}
    doc["ready"] = [
        {
            "number": p["number"],
            "summary": summary_of(p.get("body")),
            "url": str(p.get("html_url") or ""),
        }
        for p in held["ready"]
    ]
    for pr in held["approve"]:
        doc["approve"] += approve_items(repo, pr, root)
    return doc


def write_pipeline(repo: str, root: Path) -> None:
    """Write the pipeline document (rule 2); a failure is reported and fails no routing (rule 4).

    The path is `AGK_PIPELINE_FILE` (CI sets it), else the git-ignored `.agk-pipeline.json` in the
    repository root, so a run by hand leaves no untracked file (brief #1272, ADR-0538)."""
    target = Path(os.environ.get("AGK_PIPELINE_FILE") or root / LOCAL_PIPELINE)
    try:
        doc = pipeline_document(repo, root)
        target.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    except (OSError, CheckError, ValueError, KeyError, TypeError):
        print("skipped rule 4: the pipeline document was not written")


OWNER_ANSWER_LINES = ("Maintainer answer:", "Answer:", "Approve:", "Correction:")


def owner_answer_event(name: str, event: dict) -> bool:
    """A created comment on a pull request whose first line is an owner's answer (brief #1534)."""
    if name != "issue_comment" or event.get("action", "created") != "created":
        return False
    body = str((event.get("comment") or {}).get("body") or "").strip()
    line = body.splitlines()[0].strip() if body else ""
    return "pull_request" in (event.get("issue") or {}) and line.startswith(OWNER_ANSWER_LINES)


def owner_report_event(name: str, event: dict) -> bool:
    """Brief #1567 answer 2 (ADR-0657): a created ready `Report:` (`BUILT`) on a pull request
    that carries `agk:parked`: the owner's report on its own parked pull request may end the
    wait, which `session.owner_apply` decides on a fresh read. Any other comment starts nothing."""
    if name != "issue_comment" or event.get("action", "created") != "created":
        return False
    issue = event.get("issue") or {}
    labels = {str(x.get("name")) for x in issue.get("labels") or [] if isinstance(x, dict)}
    body = str((event.get("comment") or {}).get("body") or "").strip()
    line = body.splitlines()[0].strip() if body else ""
    return "pull_request" in issue and PARKED in labels and bool(BUILT.match(line))


def owner_unpark(repo: str, n: int, root: Path) -> str | None:
    """Brief #1534 answer 5 (ADR-0646, Q-1534-1): on the answer's own run, the unpark half of the
    one owner step (`session.owner_apply`): an `agk:parked` that the owner wait wrote is removed,
    with its `Unparked-by:`, when a fresh read finds its item answered; a person's own park, and
    a park whose item is still open, are left. Never parks. The line it printed, or None."""
    import session  # here, not at the top: session imports this module

    listed, answerers = session.owner_people(root, {})
    now = datetime.datetime.now(datetime.UTC)
    found = session.owner_apply(repo, n, {"minutes": 0}, listed, answerers, now, unpark_only=True,
                                carried=session.carried_check(root))  # fmt: skip  # brief #1616
    return f"#{n} unparked {found[1]} (brief #1534)" if found else None


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = list(sys.argv[1:] if argv is None else argv)
    dry = "--dry-run" in args
    rest = [a for a in args if a != "--dry-run"]
    by_number = len(rest) == 2 and rest[0] == "--pr" and rest[1].isdigit()
    if rest not in ([], ["--all"], ["--branch"], ["--health"]) and not by_number:
        print(USAGE, file=sys.stderr)
        return 2
    root = repo_root()
    RECORD_OPEN.clear()  # read once per run (brief #1212)
    OPEN_PULLS.clear()  # read once per run (brief #1263 answer 7)
    WROTE_LABELS.clear()
    try:
        if paused(root):  # brief #348 (ADR-0196): nothing is read and nothing is written
            print(PAUSED_LINE)
            return 0
    except CheckError as exc:
        print(f"FAIL {NAME}: {exc}")
        return 1
    repo = os.environ.get("GITHUB_REPOSITORY") or repo_name(root)
    path = os.environ.get("GITHUB_EVENT_PATH")
    try:
        event = json.loads(Path(path).read_text(encoding="utf-8")) if path else {}
    except (OSError, ValueError):
        event = {}
    default = (event.get("repository") or {}).get("default_branch") or load_config(root)[
        "default_branch"
    ]
    name = os.environ.get("GITHUB_EVENT_NAME", "")
    if rest == ["--all"]:
        numbers = open_numbers(repo)
    elif rest in (["--branch"], ["--health"]):
        numbers = []
    elif rest:
        numbers = [int(rest[1])]
    else:
        numbers = targets(os.environ.get("GITHUB_EVENT_NAME", ""), event, repo, default)
    try:
        required = required_checks(root)
        agent_apps(root)
    except CheckError as exc:
        print(f"FAIL {NAME}: {exc}")
        return 1
    labels = Labels(repo)
    failed = False
    starts = not rest and not dry and not merger_starts_itself(name, event) and merger_on(root)
    begun: set[int] = set()

    def enter(n: int) -> None:
        begun.add(n)
        start_merger(repo, default, n)

    entered = enter if starts else None

    unparks = (
        not rest
        and not dry
        and (
            owner_answer_event(name, event) or owner_report_event(name, event)  # brief #1567
        )
    )
    try:
        for n in dict.fromkeys(numbers):
            try:
                if unparks and (said := owner_unpark(repo, n, root)):
                    print(said)  # before the label is read, so it routes unparked
                route_one(repo, n, root, labels, dry, entered)
            except CheckError as exc:
                print(f"FAIL {NAME}: {exc}")
                failed = True
        if not rest and name == "pull_request" and event.get("action") == "closed":
            for n in dict.fromkeys(numbers):
                try:
                    finish_brief(repo, n, dry)
                except CheckError as exc:
                    print(f"FAIL {NAME}: {exc}")
                    failed = True
        if not rest and name == "workflow_run":  # the safety net of a lost wake (brief #309)
            try:
                for n in stale_running(repo, set(numbers)):
                    try:
                        sweep_one(repo, n, root, labels, dry, entered)
                    except CheckError as exc:
                        print(f"FAIL {NAME}: {exc}")
                        failed = True
            except CheckError as exc:
                print(f"FAIL {NAME}: {exc}")
                failed = True
        if rest == ["--branch"] or (not rest and on_default_branch(name, event, default)):
            try:
                _, green = route_branch(
                    repo, default, labels, dry, required, branch_suite(name, event)
                )
                if green and entered is not None:  # brief #1143 (ADR-0485)
                    for n in merge_ready(repo):
                        if n not in begun:
                            entered(n)
            except CheckError as exc:
                print(f"FAIL {NAME}: {exc}")
                failed = True
        if not rest or rest == ["--health"]:  # every event of the job (brief #776 answer 5)
            try:
                route_health(root, repo, labels, dry)
            except CheckError as exc:
                print(f"health: skipped: {exc}")
    except ReadOnly:
        print("skipped (read-only token)")
        failed = False
    if not dry:
        write_pipeline(repo, root)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
