# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""Per-PR metrics and the weekly report (SPEC-0007).

Standard library only. It reads the GitHub REST API with `gh api` (GET only; `gh` holds the
credential, this script holds none) or recorded JSON files (`--api-dir`), and local git objects.
It writes only to stdout. Every field is derived; nothing is typed by an agent, and a field whose
inputs are missing is `unknown`, never 0 or no (rule 10).

`--cost` (brief #1283, ADR-0544) reads no API: it reads the usage fields of this clone's local
session records, never a message's text, and prints the day's model spend by session, role, brief
and model; `--save` also writes the day's figures to `docs/runs/cost/<date>.json`.
"""

from __future__ import annotations

import json
import math
import os
import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from statistics import median
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from common import (
    DEFAULT_CONFIG,
    REQUIREMENTS,
    CheckError,
    agent_apps,
    config_source,
    covered_fix_list,
    execution,
    final_accepts,
    git,
    load_config,
    matches,
    parse_estimate,
    read_list,
    repo_root,
    run,
    show,
    test_dirs,
    utf8_output,
)
from full_run import contained_in, covered
from impact import DEFAULT_BUDGET, durations_sums, testing_table
from reviewers import confirmed_comments, solo_person, verdict_authors

from config import model_prices, model_settings

NAME = "metrics"
USAGE = (
    "usage: metrics.py [--today YYYY-MM-DD] [--repo OWNER/REPO] [--api-dir DIR] [--issues FILE] "
    "[--print-action | --print-title | --print-body [--full]]\n"
    "       metrics.py --save-checklist [--to FILE] [--days N] [--repo OWNER/REPO] "
    "[--api-dir DIR]\n"
    "       metrics.py --usage-by-kind FACTS [--before YYYY-MM-DD] [--after YYYY-MM-DD] "
    "[--reads] [--repo OWNER/REPO] [--api-dir DIR]\n"
    "       metrics.py --cost [--day YYYY-MM-DD] [--days N] [--records DIR] [--save]\n"
    "       metrics.py --report-sums FACTS [--after YYYY-MM-DD] [--model ID] [--repo OWNER/REPO] "
    "[--api-dir DIR]\n"
    "       metrics.py --signals [--today YYYY-MM-DD] [--days N] [--repo OWNER/REPO] "
    "[--api-dir DIR] [--saved FILE]\n"
    "       metrics.py --signals --draft"
)
UNKNOWN = "unknown"
NONE = "-"
PROTECTED_LIST = "config/protected-paths.txt"
NOTE = "Derived from git and the GitHub REST API; no field is typed by an agent."
WEAKENING_SET = frozenset(
    {
        "check_protected_changes",
        "check_requirements",
        "check_adrs",
        "check_specs",
        "reviewers --check-codeowners",
        "check_kit_tests",
    }
)
UNSPLIT_STEP = "Governance checks"
VERDICT = re.compile(  # an optional ` (conductor fallback)` ending is the same verdict (ADR-0431)
    r"Verdict: (?:(cleared) ([0-9a-f]{4,40})|(fix list|rejected)(?: ([0-9a-f]{4,40}))?)"
    r"(?: \(conductor fallback\))?"
)
# the kind of the two forms whose sha is optional (SPEC-0007 rule 4)
FIXED = {"fix list": "fix", "rejected": "rejected"}
HOLDS_FILE = "docs/runs/holds.jsonl"  # written by `session.py plan --record`, kept out of git
ADR_FILE = re.compile(r"docs/adr/\d{4}-[^/]+\.md")
AMENDMENT_FILE = re.compile(r"docs/runs/proposed-spec-amendments-[^/]+\.md")
TEST_PATTERN = r"^[[:space:]]*(async[[:space:]]+)?def test_"
COLUMNS = (
    "number state source opened_at closed_at hours_open_to_merge actual_hours estimated_size "
    "estimated_hours rejected rejected_verdicts "
    "review_rounds merged_head_cleared blocked_weakenings governance_failures deviations "
    "cost_class protected_classes adrs_added additions deletions changed_files tests_before "
    "tests_after project_test_seconds proof_seconds minutes pool_minutes wait_minutes reruns"
).split()
CI_FIELDS = ("minutes", "pool_minutes", "wait_minutes", "reruns")
# Brief #2423 (amendment 318): a body over BODY_LIMIT characters, a margin under GitHub's 65,536,
# keeps only CORE_COLUMNS in its table; `--print-body --full` prints every column.
BODY_LIMIT = 60000
CORE_COLUMNS = ("number", "rejected", "blocked_weakenings", "deviations", "cost_class")
OVER_LIMIT = "FAIL metrics: the body is over the body limit after shortening (limit: BODY_LIMIT)"
PAGE = 100


# --- the sources ------------------------------------------------------------------------------

ERROR_KEYS = {"message", "documentation_url", "status"}  # the body of a GitHub error answer
# `gh api`'s two error forms on stderr: `gh: <message> (HTTP 403)` and `HTTP 403: <message>`
HTTP_STATUS = re.compile(r"\(HTTP (\d{3})\)|^HTTP (\d{3}):", re.MULTILINE)
RESERVE = 300  # brief #2421 answer 2 (Q-B26a-1): core calls kept for governance
RESERVE_EVERY = 50  # calls between two reads of `rate_limit`, which GitHub does not count
RATE_LIMITED = re.compile(r"rate limit", re.IGNORECASE)


def failure_class(status: str, text: str) -> str:
    """Brief #2012 answer 3: `rate-limited` for a 429, or a 403 that GitHub says is a rate limit,
    `refused` for another 4xx, `failed` otherwise."""
    if status == "429" or (status == "403" and RATE_LIMITED.search(text)):
        return "rate-limited"
    return "refused" if len(status) == 3 and status.startswith("4") else "failed"


class ApiDir:
    """Recorded responses: one JSON file per request, named as in SPEC-0007 rule 20."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.failed: dict[str, str] = {}

    def get(self, name: str, endpoint: str, until: Any = None) -> Any:
        file = self.path / f"{name}.json"
        if not file.is_file():
            return None
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise CheckError(f"{name}.json in --api-dir is not JSON (path class api-dir)") from None
        if isinstance(data, dict) and "status" in data and set(data) <= ERROR_KEYS:
            self.failed[name] = failure_class(str(data["status"]), str(data.get("message")))
            return None  # a recorded error answer (brief #2012 answer 3)
        return data

    def why(self, name: str) -> str | None:
        """The class of a recorded read that failed, or None."""
        return self.failed.get(name)


def endpoint_kind(endpoint: str) -> str:
    """Brief #2421 answer 3: the kind of read a failed call was, named beside its class."""
    path = endpoint.split("?", 1)[0]
    if path.endswith("/logs"):
        return "log"
    if path.endswith("/jobs"):
        return "jobs"
    if "/actions/runs" in path:
        return "runs"
    for kind in ("comments", "commits"):
        if path.endswith(f"/{kind}"):
            return kind
    return "other"


class Gh:
    """Live reads: `gh api` with GET only, paged by hand. A failed read is None (unknown). Brief
    #2421 answer 2: the reader makes no call once the hour's core calls left are at `RESERVE`."""

    def __init__(self, repo: str) -> None:
        self.repo = repo
        self.seen: dict[tuple[str, str], Any] = {}
        self.failed: dict[str, str] = {}
        self.last: str | None = None  # the class of the last failed call; None after an answer
        self.calls = 0  # the counted calls made
        self.remaining: int | None = None  # the core calls left, from `rate_limit`; None: unlimited
        self.reserved_at: int | None = None  # the calls made when the reserve stopped the reader

    def gh(self, endpoint: str) -> Any:
        return subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
            ["gh", "api", "--method", "GET", endpoint],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    def room(self) -> None:
        """Read `rate_limit` (free) before the first call and every `RESERVE_EVERY` calls."""
        if self.calls % RESERVE_EVERY:
            if self.remaining is not None:
                self.remaining -= 1
            return
        proc = self.gh("rate_limit")
        try:
            data = json.loads(proc.stdout) if proc.returncode == 0 else None
        except ValueError:
            data = None
        self.remaining = remaining_of(data)

    def raw(self, endpoint: str) -> str | None:
        if endpoint == "rate_limit":
            proc = self.gh(endpoint)  # not counted and never reserved
        else:
            if self.reserved_at is None:
                self.room()
                if self.remaining is not None and self.remaining <= RESERVE:
                    self.reserved_at = self.calls
            if self.reserved_at is not None:
                self.last = f"reserved {endpoint_kind(endpoint)}"
                return None
            self.calls += 1
            proc = self.gh(endpoint)
        if proc.returncode == 0:
            self.last = None
            return proc.stdout
        status = HTTP_STATUS.search(proc.stderr or "")
        found = (status[1] or status[2]) if status else ""
        cls = failure_class(found, f"{proc.stdout} {proc.stderr}")
        self.last = f"{cls} {endpoint_kind(endpoint)}"
        return None

    def reads_line(self) -> str | None:
        """Brief #2421 answer 4: the body's line when the reserve stopped the reader, else None."""
        if self.reserved_at is None:
            return None
        return (
            f"reads: {self.calls} made; reserved after {self.reserved_at} "
            f"(rate_limit remaining {self.remaining})"
        )

    def why(self, name: str) -> str | None:
        """The class of a read that failed (brief #2012 answer 3), or None."""
        return self.failed.get(name)

    def one(self, endpoint: str) -> Any:
        out = self.raw(endpoint)
        if out is None:
            return None
        try:
            return json.loads(out)
        except ValueError:
            return None

    def get(self, name: str, endpoint: str, until: Any = None) -> Any:
        """One read per name and endpoint: the record and the testing lines read the same runs."""
        key = (name, endpoint)
        if key not in self.seen:
            self.last = None
            self.seen[key] = self.read(name, endpoint, until)
            if self.seen[key] is None:
                self.failed[name] = self.last or "failed"
        return self.seen[key]

    def read(self, name: str, endpoint: str, until: Any = None) -> Any:
        endpoint = endpoint.replace("{repo}", self.repo)
        if name == "pulls" or name.startswith(("comments-", "files-", "commits-", "checklist-")):
            return self.pages(endpoint, until)
        if name.startswith("runs-"):
            return self.keyed(endpoint, "workflow_runs")
        if name.startswith("run-jobs-"):
            return self.keyed(endpoint, "jobs")
        if name.startswith("job-log-"):
            return self.raw(endpoint)
        return self.one(endpoint)

    def keyed(self, endpoint: str, key: str) -> Any:
        """A paged response that holds its list under `key` (the Actions run and job lists)."""
        sep = "&" if "?" in endpoint else "?"
        out: dict = {"total_count": 0, key: []}
        page = 1
        while True:
            chunk = self.one(f"{endpoint}{sep}per_page={PAGE}&page={page}")
            if not isinstance(chunk, dict) or not isinstance(chunk.get(key), list):
                return None
            out["total_count"] = chunk.get("total_count", 0)
            out[key] += chunk[key]
            if len(chunk[key]) < PAGE or len(out[key]) >= out["total_count"]:
                return out
            page += 1

    def pages(self, endpoint: str, until: Any) -> Any:
        sep = "&" if "?" in endpoint else "?"
        out: list = []
        page = 1
        while True:
            chunk = self.one(f"{endpoint}{sep}per_page={PAGE}&page={page}")
            if chunk is None:
                return None
            out += chunk
            if len(chunk) < PAGE or (until and until(chunk)):
                return out
            page += 1


def origin_repo() -> str:
    env = os.environ.get("GITHUB_REPOSITORY")
    if env:
        return env
    url = git(repo_root(), "remote", "get-url", "origin", check=False).strip()
    match = re.search(r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?$", url)
    if not match:
        raise CheckError("repository unknown; pass --repo OWNER/REPO (path class: git remote)")
    return match.group(1)


# --- the window -------------------------------------------------------------------------------


def window(today: date) -> tuple[date, date]:
    """The full ISO week before the week of `today`: Monday to the next Monday (half-open)."""
    monday = today - timedelta(days=today.weekday())
    return monday - timedelta(days=7), monday


def week_label(start: date) -> str:
    year, week, _ = start.isocalendar()
    return f"{year}-W{week:02d}"


def stamp(text: str | None) -> datetime | None:
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(UTC)
    except ValueError:
        return None


def start_of(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, tzinfo=UTC)


# --- the issue --------------------------------------------------------------------------------


def marker(week: str) -> str:
    return f"<!-- agk-metrics {week} -->"


def matching(issues: list[dict], week: str) -> list[int]:
    return sorted(int(i["number"]) for i in issues if marker(week) in (i.get("body") or ""))


def choose_action(issues: list[dict], week: str) -> str:
    """`create`, or `update N` for the lowest-numbered issue of that week; never `none`."""
    found = matching(issues, week)
    return f"update {found[0]}" if found else "create"


# --- verdict comments -------------------------------------------------------------------------


def author_of(comment: dict) -> str:
    user = comment.get("user")
    login = user.get("login") if isinstance(user, dict) else None
    return login.lower() if isinstance(login, str) else ""


def counted_authors(authors: list[str] | None, own: str | None) -> list[str] | None:
    """The listed authors whose verdicts count on a pull request by `own` (SPEC-0025 rule 4).

    With two or more distinct listed authors the pull request's own author is dropped; with one
    nothing changes. Logins are compared without regard to case."""
    me = (own or "").lstrip("@").lower()
    if not authors or not me or len({a.lstrip("@").lower() for a in authors}) < 2:
        return authors
    return [a for a in authors if a.lstrip("@").lower() != me]


def verdicts(
    comments: list[dict] | None, authors: list[str] | None = None
) -> list[tuple[str, str]] | None:
    """(kind, sha) of every verdict comment, in time order; kind is cleared, fix or rejected.

    With `authors` (SPEC-0021 rule 5), only a comment by a listed author is a verdict; an empty
    list is `None` (unknown), never an empty result. Without it nothing is filtered."""
    if comments is None:
        return None
    allowed = None if authors is None else {a.lstrip("@").lower() for a in authors}
    if allowed is not None and not allowed:
        return None
    found = []
    for c in sorted(comments, key=lambda c: c.get("created_at") or ""):
        if allowed is not None and author_of(c) not in allowed:
            continue
        lines = (c.get("body") or "").splitlines()
        match = VERDICT.fullmatch(lines[0].strip()) if lines else None
        if match:
            kind = "cleared" if match.group(1) else FIXED[match.group(3)]
            found.append((kind, match.group(2) or match.group(4) or ""))
    return found


# --- the record -------------------------------------------------------------------------------


@dataclass
class Context:
    src: Any
    root: Path
    dirs: list[str]
    authors: list[str] | None = None
    solo_person: str | None = None  # brief 277: the person's confirmation counts as a verdict
    apps: tuple[str, ...] = ()


def hours_between(opened: str | None, closed: str | None) -> str:
    a, b = stamp(opened), stamp(closed)
    if a is None or b is None:
        return UNKNOWN
    value = Decimal((b - a).total_seconds()) / Decimal(3600)
    return str(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def actual_hours(commits: Any, merged_at: str | None) -> str:
    """Hours from the earliest author date among the commits to the merge (SPEC-0018 rule 3)."""
    if not isinstance(commits, list) or not commits:
        return UNKNOWN
    dates = []
    for commit in commits:
        author = (
            ((commit.get("commit") or {}).get("author") or {}) if isinstance(commit, dict) else {}
        )
        when = stamp(author.get("date"))
        if when is None:
            return UNKNOWN
        dates.append((when, author["date"]))
    return hours_between(min(dates)[1], merged_at)


def governance(ctx: Context, shas: list[str] | None) -> tuple[str, str]:
    """(blocked_weakenings, governance_failures) over the head commits of the pull request."""
    if shas is None:
        return UNKNOWN, UNKNOWN
    failures = 0
    blocked = 0
    unsplit = False
    for sha in shas:
        checks = ctx.src.get(
            f"checks-{sha}", "repos/{repo}/commits/" + sha + "/check-runs?per_page=100"
        )
        if not isinstance(checks, dict) or "check_runs" not in checks:
            return UNKNOWN, UNKNOWN
        for run_ in checks["check_runs"]:
            if run_.get("name") != "governance" or run_.get("conclusion") != "failure":
                continue
            failures += 1
            job = ctx.src.get(
                f"jobs-{run_.get('id')}", f"repos/{{repo}}/actions/jobs/{run_.get('id')}"
            )
            steps = job.get("steps") if isinstance(job, dict) else None
            if not steps:
                unsplit = True
                continue
            names = {s.get("name") for s in steps}
            if UNSPLIT_STEP in names:
                unsplit = True
                continue
            if any(
                s.get("conclusion") == "failure" and s.get("name") in WEAKENING_SET for s in steps
            ):
                blocked += 1
    return (UNKNOWN if unsplit else str(blocked)), str(failures)


def protected_classes(ctx: Context, rev: str | None, files: list[dict] | None) -> str:
    if rev is None or files is None:
        return UNKNOWN
    listing = show(ctx.root, rev, PROTECTED_LIST)
    if listing is None:
        return UNKNOWN
    entries = read_list(listing)
    found = sorted({e for f in files for e in entries if matches(f.get("filename", ""), e)})
    return ", ".join(found) if found else NONE


def count_tests(ctx: Context, sha: str | None) -> str:
    if not sha:
        return UNKNOWN
    proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "grep", "-c", "-E", TEST_PATTERN, sha, "--", *ctx.dirs],
        cwd=ctx.root,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if proc.returncode == 1:
        return "0"
    if proc.returncode != 0:
        return UNKNOWN
    total = 0
    for line in proc.stdout.splitlines():
        path, _, count = line.rpartition(":")
        if path.endswith(".py") and count.isdigit():
            total += int(count)
    return str(total)


def cost_class(merged: bool, rounds: str, hours: str) -> str:
    if not merged:
        return "L"
    if rounds == UNKNOWN or hours == UNKNOWN:
        return UNKNOWN
    n, h = int(rounds), float(hours)
    if n == 0 and h < 24:
        return "S"
    if n <= 2 and h < 72:
        return "M"
    return "L"


def latest_verdict_body(comments: list[dict], authors: list[str] | None) -> str:
    """The body of the latest verdict comment by a listed author, or an empty string."""
    allowed = {a.lstrip("@").lower() for a in authors or []}
    found = [
        c
        for c in comments
        if author_of(c) in allowed
        and isinstance(c.get("body"), str)
        and VERDICT.fullmatch(c["body"].splitlines()[0].strip() if c["body"] else "")
    ]
    found.sort(key=lambda c: str(c.get("created_at") or ""))
    return found[-1]["body"] if found else ""


def covered_head(src: Any, head: str, comments: list[dict], authors: list[str] | None) -> str:
    """SPEC-0021 rules 3 and 7: `yes` when `head` is the covered commit of the latest verdict.

    Read from the commit record alone (one parent that starts with the reviewed sha, the files and
    their patches). `unknown` when the record cannot be read, or when the commit changes
    `docs/requirements.md`: a patch does not show which section a status line is in."""
    covered = covered_fix_list(latest_verdict_body(comments, authors))
    if covered is None or not head:
        return "no"
    sha, edits = covered
    record = src.get(f"commit-{head}", "repos/{repo}/commits/" + head)
    parents = record.get("parents") if isinstance(record, dict) else None
    files = record.get("files") if isinstance(record, dict) else None
    if not isinstance(parents, list) or not isinstance(files, list):
        return UNKNOWN
    if len(parents) != 1 or not str((parents[0] or {}).get("sha", "")).startswith(sha):
        return "no"
    paths = {path for path, *_ in edits}
    if {f.get("filename") for f in files} != paths or {f.get("status") for f in files} != {
        "modified"
    }:
        return "no"
    for f in files:
        if f["filename"] == REQUIREMENTS:
            continue
        lines = [ln for ln in str(f.get("patch") or "").splitlines() if ln[:1] in ("+", "-")]
        wanted = [
            e
            for p, _, o, n in edits
            if p == f["filename"]
            for e in (f"-- Status: {o}", f"+- Status: {n}")
        ]
        if not f.get("patch"):
            return UNKNOWN
        if sorted(lines) != sorted(wanted):
            return "no"
    return UNKNOWN if REQUIREMENTS in paths else "yes"


def first_lines(comments: Any, prefix: str, authors: list[str] | None = None) -> list[dict] | None:
    """The comments whose first line starts with `prefix` (by a listed author when `authors` is
    given), oldest first; None when the comments cannot be read."""
    if not isinstance(comments, list):
        return None
    allowed = None if authors is None else {a.lstrip("@").lower() for a in authors}
    found = []
    for c in sorted(comments, key=lambda c: (c.get("created_at") or "", c.get("id") or 0)):
        body = c.get("body") if isinstance(c, dict) else None
        lines = body.splitlines() if isinstance(body, str) else []
        if lines and lines[0].startswith(prefix) and (allowed is None or author_of(c) in allowed):
            found.append(c)
    return found


# ADR-0835: the figure may end with its split by kind
REPORT_USAGE = re.compile(r"Report:.*\bUsage: (\d+) tokens(?: \([a-z0-9 ,]+\))?\s*")


def usage_of(comments: Any, login: str) -> int | str:
    """The sum of the `Usage: <n> tokens` figures that end the first line of the author's `Report:`
    comments (SPEC-0033 rule 8); `not-reported` when there is none, `unknown` when the comments
    cannot be read. Never zero for a missing figure."""
    if not isinstance(comments, list):
        return UNKNOWN
    me = (login or "").lower()
    found = []
    for c in comments:
        body = c.get("body") if isinstance(c, dict) else None
        first = body.splitlines()[0] if isinstance(body, str) and body.strip() else ""
        match = REPORT_USAGE.fullmatch(first.strip())
        if match and author_of(c) == me:
            found.append(int(match.group(1)))
    return sum(found) if found else "not-reported"


# brief #2326 answer 2 (ADR-0962): the second line of a builder's `Report:`
REPORT_READS = re.compile(r"Reads: \d+ large of \d+; carried \d+ tokens \((\d+\.\d)% of usage\)\s*")


def reads_of(comments: Any, login: str) -> list | str:
    """The `Reads:` share of each of the author's `Report:` comments that carry a `Usage:` figure,
    in order, as a Decimal percent, or None for a report without the line (`not-reported`, never
    0); `unknown` when the comments cannot be read. An empty login reads every author's (a
    `Report:` is a builder's line, session rule 17; the facts keep no author)."""
    if not isinstance(comments, list):
        return UNKNOWN
    me = (login or "").lower()
    found: list = []
    for c in comments:
        body = c.get("body") if isinstance(c, dict) else None
        rows = body.strip().splitlines() if isinstance(body, str) else []
        if not rows or not rows[0].startswith("Report:") or "Usage:" not in rows[0]:
            continue
        if me and author_of(c) != me:
            continue
        match = REPORT_READS.fullmatch(rows[1].strip()) if len(rows) > 1 else None
        found.append(Decimal(match.group(1)) if match else None)
    return found


def reads_line(kind: str, values: list | str) -> str:
    """`reads: <kind> <n> reports, median <p>%, top <p>% (<k> not-reported)`."""
    if not isinstance(values, list):
        return f"reads: {kind} unknown"
    shares = sorted(v for v in values if v is not None)
    missing = len(values) - len(shares)
    if not shares:
        return f"reads: {kind} 0 reports ({missing} not-reported)"
    mid = len(shares) // 2
    median = shares[mid] if len(shares) % 2 else (shares[mid - 1] + shares[mid]) / 2
    median = median.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return (
        f"reads: {kind} {len(shares)} reports, median {median}%, top {shares[-1]}% "
        f"({missing} not-reported)"
    )


def reads_by_kind(src: Any, records: list[dict]) -> list | str:
    """The `Reads:` shares of a kind's merged pull requests, one GET of comments each."""
    values: list = []
    for record in records:
        number = record.get("number")
        comments = (
            src.get(f"comments-{number}", f"repos/{{repo}}/issues/{number}/comments")
            if isinstance(number, int) and not isinstance(number, bool)
            else None
        )
        got = reads_of(comments, "")
        if not isinstance(got, list):
            return UNKNOWN
        values += got
    return values


# --- the sums by kind (SPEC-0045 rules 8 and 9, brief #710, ADR-0289) --------------------------

BRIEF_KINDS = ("design", "build", "small", "none")  # rule 4's kinds; `none` has no `Brief:` line
WEEK = timedelta(days=7)


def kind_of_pull(src: Any, root: Path, record: dict, seen: dict) -> str:
    """Rule 4's kind of the pull request's brief, read with one GET per brief; a body that could
    not be read, or a brief that cannot be read, gives `design`, never a lower kind."""
    from session import kind_of, protected_entries  # session imports this module

    number = record.get("brief")
    if number is None:
        return "none"
    if not isinstance(number, int) or isinstance(number, bool):
        return "design"
    if number not in seen:
        issue = src.get(f"issue-{number}", f"repos/{{repo}}/issues/{number}")
        body = issue.get("body") if isinstance(issue, dict) else None
        seen[number] = kind_of(body, protected_entries(root)) if isinstance(body, str) else "design"
    return seen[number]


def kind_line(records: list[dict]) -> str:
    """One kind: the merged pull requests, the tokens (a missing figure is `not reported`, never
    0), the mean lead time from open to merge and the fix-list verdicts per merged pull request."""
    if not records:
        return "0 merged"
    figures = [r["usage"] for r in records if type(r.get("usage")) is int]
    missing = len(records) - len(figures)
    if figures:
        per = (Decimal(sum(figures)) / len(figures)).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        tokens = f"tokens {sum(figures)} ({per} per reported pull request; {missing} not reported)"
    else:
        tokens = f"tokens not reported ({missing} not reported)"
    hours = [hours_between(r.get("created_at"), r.get("merged_at")) for r in records]
    lead = (
        "unknown"
        if UNKNOWN in hours
        else f"{tenths(sum((Decimal(h) for h in hours), Decimal(0)) / len(hours))} hours"
    )
    verdict_lists = [r.get("verdicts") for r in records]
    lists = [v for v in verdict_lists if isinstance(v, list)]
    if len(lists) == len(records):
        fixes = len([x for v in lists for x in v if isinstance(x, dict) and x.get("kind") == "fix"])
        rework = f"{Decimal(fixes) / len(records):.2f} per merged pull request"
    else:
        rework = "unknown"
    return f"{len(records)} merged; {tokens}; lead time {lead}; fix-list verdicts {rework}"


def usage_by_kind(
    src: Any, root: Path, document: Any, windows: list[tuple], reads: bool = False
) -> str:
    """The text of `--usage-by-kind`: per window, one line per kind. It reads, prints and blocks
    nothing (SPEC-0045 rule 9)."""
    pulls = document.get("pull_requests") if isinstance(document, dict) else None
    if not isinstance(pulls, list):
        return "".join(
            f"{label}: unknown (the pull requests of the facts cannot be read)\n"
            for label, *_ in windows
        )
    seen: dict = {}
    out = []
    prices = model_prices(root)  # the prices table of rule 8, {} when there is none
    tiers = model_settings(root) if prices else {}
    for label, start, end in windows:
        span = (
            "every pull request of the facts"
            if start is None
            else f"{start} to {end - timedelta(days=1)}"
        )
        out.append(f"{label}: {span}")
        chosen: dict[str, list] = {kind: [] for kind in BRIEF_KINDS}
        for record in pulls:
            if not isinstance(record, dict) or record.get("state") != "merged":
                continue
            when = stamp(record.get("merged_at"))
            if start is not None and (when is None or not start_of(start) <= when < start_of(end)):
                continue
            chosen[kind_of_pull(src, root, record, seen)].append(record)
        for kind in BRIEF_KINDS:
            if kind != "none" or chosen[kind]:
                out.append(f"{kind}: {kind_line(chosen[kind])}")
                out += [f"  #{r.get('number')} {tokens_of(r)}" for r in chosen[kind]]
                if reads and chosen[kind]:  # brief #2326 answer 2, asked with `--reads`
                    out.append(f"  {reads_line(kind, reads_by_kind(src, chosen[kind]))}")
                if prices and chosen[kind]:
                    tier = tiers.get(kind, {}).get("tier", "strongest")
                    out.append(f"  {cost_line(src, chosen[kind], tier, prices)}")
    return "\n".join(out) + "\n"


ESCALATE = re.compile(r"Report: \S+ escalate\b")


def tokens_of(record: dict) -> str:
    used = record.get("usage")
    return str(used) if type(used) is int else "not reported"


def priced_tier(src: Any, record: dict, tier: str) -> str:
    """The tier a pull request is priced at (rule 9, Q-798-9): its kind's, or `strongest` when a
    `Report:` is an `escalate` or carries a `Route:` line, or when its comments cannot be read."""
    number = record.get("number")
    if tier == "strongest" or not isinstance(number, int) or isinstance(number, bool):
        return "strongest"
    comments = src.get(f"comments-{number}", f"repos/{{repo}}/issues/{number}/comments")
    if not isinstance(comments, list):
        return "strongest"
    for c in comments:
        body = c.get("body") if isinstance(c, dict) else None
        lines = body.splitlines() if isinstance(body, str) else []
        if lines and lines[0].startswith("Report:"):
            if ESCALATE.match(lines[0]) or any(x.startswith("Route: ") for x in lines):
                return "strongest"
    return tier


def cost_line(src: Any, records: list[dict], tier: str, prices: dict) -> str:
    """One kind's cost at the prices table: a `not reported` pull request adds no cost and is
    counted; a tier with no price makes the cost `unknown`, never 0. One price for every token,
    cached or not, so the line is an upper bound (amendment 145, residual)."""
    missing = len([r for r in records if type(r.get("usage")) is not int])
    cost = Decimal(0)
    for record in records:
        if type(record.get("usage")) is not int:
            continue
        price = prices.get(priced_tier(src, record, tier))
        if price is None:
            return f"cost unknown at the prices table ({missing} not reported)"
        cost += Decimal(record["usage"]) * Decimal(str(price)) / Decimal(1_000_000)
    amount = cost.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"cost {amount} at the prices table ({missing} not reported)"


def usage_main(options: dict) -> int:
    try:
        document = json.loads(Path(options["usage"]).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise CheckError("the facts file is not readable JSON (path class: facts file)") from None
    windows = []
    if options["before"]:
        windows.append(("before", options["before"] - WEEK, options["before"]))
    if options["after"]:
        windows.append(("after", options["after"], options["after"] + WEEK))
    src = ApiDir(Path(options["api"])) if options["api"] else Gh(options["repo"] or origin_repo())
    windows = windows or [("all", None, None)]
    text = usage_by_kind(src, repo_root(), document, windows, options.get("reads", False))
    sys.stdout.write(text)
    return 0


# --- minutes, waits and re-runs (brief 376, ADR-0209) ------------------------------------------


def tenths(value: Decimal) -> str:
    return str(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def ci_fields(src: Any, shas: list[str] | None) -> dict[str, str]:
    """`minutes`, `pool_minutes`, `wait_minutes` and `reruns` of the runs of the head commits.

    The billing rule is `minutes.py`'s `job_minutes`, imported at the time of use (minutes.py
    imports this module). A field whose runs or jobs cannot be read is `unknown`, never 0."""
    from minutes import SELF_HOSTED, job_minutes

    unknown = dict.fromkeys(CI_FIELDS, UNKNOWN)
    if shas is None or not all(isinstance(s, str) and s for s in shas):
        return unknown
    runs: dict[Any, dict] = {}
    for sha in shas:
        data = src.get(f"runs-{sha}", f"repos/{{repo}}/actions/runs?head_sha={sha}")
        listed = data.get("workflow_runs") if isinstance(data, dict) else None
        if not isinstance(listed, list) or not all(isinstance(r, dict) for r in listed):
            return unknown
        for run_ in listed:
            runs.setdefault(run_.get("id"), run_)
    reruns: int | None = 0
    hosted: dict[str, int] = {}
    pool: int | None = 0
    billed = True
    wait: Decimal | None = Decimal(0)
    for rid in sorted(runs, key=str):
        run_ = runs[rid]
        attempt = run_.get("run_attempt")
        if not isinstance(attempt, int) or isinstance(attempt, bool):
            reruns = None
        elif reruns is not None and attempt > 1:
            reruns += 1
        data = src.get(f"run-jobs-{rid}", f"repos/{{repo}}/actions/runs/{rid}/jobs?filter=all")
        jobs = data.get("jobs") if isinstance(data, dict) else None
        if not isinstance(jobs, list) or not all(isinstance(j, dict) for j in jobs):
            billed, pool, wait = False, None, None
            continue
        name = str(run_.get("name") or run_.get("path") or UNKNOWN).replace("|", "/")
        hosted.setdefault(name, 0)
        for job in jobs:
            value = job_minutes(job)
            if SELF_HOSTED in (job.get("labels") or []):
                pool = None if value is None or pool is None else pool + value
            elif value is None:
                billed = False
            else:
                hosted[name] += value
        if wait is not None and jobs:
            created = stamp(run_.get("created_at"))
            starts = [t for j in jobs if (t := stamp(j.get("started_at"))) is not None]
            if created is None or not starts:
                wait = None
            else:
                seconds = max(0.0, (min(starts) - created).total_seconds())
                wait += Decimal(str(seconds)) / Decimal(60)
    out = dict(unknown)
    if billed:
        parts = ", ".join(f"{n} {m}" for n, m in sorted(hosted.items()))
        total = sum(hosted.values())
        out["minutes"] = f"{total} ({parts})" if parts else str(total)
    if pool is not None:
        out["pool_minutes"] = str(pool)
    if wait is not None:
        out["wait_minutes"] = tenths(wait)
    if reruns is not None:
        out["reruns"] = str(reruns)
    return out


def figure(value: Decimal) -> str:
    """A whole number without a decimal, any other with one decimal, round half up."""
    text = tenths(value)
    return text[:-2] if text.endswith(".0") else text


def ci_totals(records: list[dict[str, str]]) -> str:
    """The median and the largest of each of the four fields over the records where it is known;
    `unknown` when it is known for none, `-` when there is no record (answer 2)."""
    parts = []
    for name in CI_FIELDS:
        cells = [r.get(name, UNKNOWN) for r in records]
        known = sorted(Decimal(c.split(" ", 1)[0]) for c in cells if c != UNKNOWN)
        missing = len(cells) - len(known)
        if known:
            mid = len(known) // 2
            median = known[mid] if len(known) % 2 else (known[mid - 1] + known[mid]) / 2
            low, high = figure(median), figure(known[-1])
        else:
            low = high = UNKNOWN if cells else NONE
        parts.append(f"{name} median={low} largest={high} unknown={missing}")
    return "ci totals: " + "; ".join(parts)


# --- test time, backstop escapes and suites over budget (brief 427, ADR-0232) -----------------


TESTS_STEP = "Project tests"
KIT_TESTS_STEP = "Tests of the checks"  # the kit's own step, which `tests: mode ...` is printed by
LOG_STAMP = re.compile(r"^\ufeff?\d{4}-\d{2}-\d{2}T[\d:.]+Z ")
KIT_MODE = re.compile(r"tests: mode (?:selected\b.*|full \((?P<reason>.*)\))")
PROJECT_FULL = re.compile(r"project tests: full \((?P<reason>.*)\)")
PROJECT_SELECTED = "project tests: pr_tests selected"
LISTED = re.compile(r"unmapped \(no \[testing\] map entry covers it\): (?P<path>.+)")
UNNAMED = re.compile(r"unmapped: (?P<path>.+) -> 0 tests that name it")
FULL_KINDS = ("always_full", "unmapped", "share", "thorough", "other")
FULL_PATHS_SHOWN = 5
SLOWEST_SHOWN = 10  # the weekly report's slowest test files (brief #878 answer 4)
WORKERS_LINE = re.compile(r"(\d+) workers? \[\d+ items?\]")
# The printed command's `-n <k>` and `--durations-min=<s>`: with `-q` xdist prints no workers line
# (brief #2437 answers 1 and 2).
WORKERS_COMMAND = re.compile(r"-m pytest\b.*?\s-n\s+(\d+)(?:\s|$)")
DURATIONS_MIN = re.compile(r"-m pytest\b.*?\s--durations-min[= ](\d+(?:\.\d+)?)(?:\s|$)")
SHARD_JOB = "kit-suite"  # the kit's shard jobs of a push run, `kit-suite (<i>)` (ADR-1015)
SHARD_STEP = "Kit suite shard"  # each shard job's test step
TIMED_LOGS = 5  # how many of the newest default branch runs are read for a durations table
RAN = ("success", "failure")  # a step or job that ran to its end; skipped and cancelled did not
PASSED_OVER = ("skipped", "cancelled")
FAILED = ("failure", "timed_out")


def is_governance(run_: dict) -> bool:
    """A run of the governance workflow: named `governance`, or by its run name `governance
    full` or `governance edited`."""
    name = str(run_.get("name") or "")
    return name == "governance" or name.startswith("governance ")


def runs_of(src: Any, sha: Any) -> list[dict] | None:
    """The workflow runs of a commit (`runs-<sha>`), or None when they cannot be read."""
    if not isinstance(sha, str) or not sha:
        return None
    data = src.get(f"runs-{sha}", f"repos/{{repo}}/actions/runs?head_sha={sha}")
    listed = data.get("workflow_runs") if isinstance(data, dict) else None
    if not isinstance(listed, list) or not all(isinstance(r, dict) for r in listed):
        return None
    return listed


def jobs_of(src: Any, rid: Any) -> list[dict] | None:
    """The jobs of a run, every attempt (`run-jobs-<id>`), or None when they cannot be read."""
    data = src.get(f"run-jobs-{rid}", f"repos/{{repo}}/actions/runs/{rid}/jobs?filter=all")
    jobs = data.get("jobs") if isinstance(data, dict) else None
    if not isinstance(jobs, list) or not all(isinstance(j, dict) for j in jobs):
        return None
    return jobs


def newest_first(runs: list[dict]) -> list[dict]:
    def key(r: dict) -> tuple[str, int]:
        rid = r.get("id")
        return str(r.get("created_at") or ""), rid if isinstance(rid, int) else 0

    return sorted(runs, key=key, reverse=True)


def seconds_of(item: dict) -> int | None:
    """Whole seconds from `started_at` to `completed_at`, round half up; None without both."""
    a, b = stamp(item.get("started_at")), stamp(item.get("completed_at"))
    if a is None or b is None or b < a:
        return None
    return int(Decimal(str((b - a).total_seconds())).quantize(Decimal(1), ROUND_HALF_UP))


def latest_ran(items: list[dict]) -> tuple[str, dict | None]:
    """(`ran`, the latest item that ran), (`not-run`, None) when every item was skipped or
    cancelled, or (`unknown`, None) when one has not ended or has no known conclusion."""
    ran = []
    for item in items:
        conclusion = item.get("conclusion")
        if conclusion in RAN:
            ran.append(item)
        elif conclusion not in PASSED_OVER:
            return UNKNOWN, None
    if not ran:
        return "not-run", None
    return "ran", max(ran, key=lambda i: str(i.get("started_at") or ""))


def as_list(value: object) -> list:
    """VALUE when it is a list; anything else reads as none."""
    return value if isinstance(value, list) else []


def tests_step(jobs: list[dict]) -> tuple[str, int | None]:
    """The `Project tests` step of a run's jobs: (`ran`, its seconds or None), (`not-run`, None)
    or (`unknown`, None); the latest attempt that ran it counts."""
    steps = [
        s
        for j in jobs
        for s in as_list(j.get("steps"))
        if isinstance(s, dict) and s.get("name") == TESTS_STEP
    ]
    state, found = latest_ran(steps)
    return state, (seconds_of(found) if found else None)


def project_test_seconds(src: Any, runs: list[dict] | None) -> str:
    """Answer 1: the `Project tests` step of the last governance run of the head that ran it."""
    if runs is None:
        return UNKNOWN
    for run_ in newest_first([r for r in runs if is_governance(r)]):
        jobs = jobs_of(src, run_.get("id"))
        if jobs is None:
            return UNKNOWN
        state, seconds = tests_step(jobs)
        if state == UNKNOWN:
            return UNKNOWN
        if state == "ran":
            return UNKNOWN if seconds is None else str(seconds)
    return UNKNOWN


def last_proof_job(src: Any, runs: list[dict] | None) -> dict | None:
    """Answer 1: the last `proof` job of the head that ran (a draft's skipped job runs nothing);
    None when there is none or it cannot be read."""
    if runs is None:
        return None
    for run_ in newest_first([r for r in runs if r.get("name") == "proof"]):
        jobs = jobs_of(src, run_.get("id"))
        if jobs is None:
            return None
        state, job = latest_ran([j for j in jobs if j.get("name") == "proof"])
        if state == UNKNOWN:
            return None
        if state == "ran":
            return job
    return None


def proof_outcome(job: dict | None) -> str:
    """The outcome of a proof job: the one `outcome: ` step that ended success (as facts.py
    reads it), else unknown."""
    steps = job.get("steps") if isinstance(job, dict) else None
    if not isinstance(steps, list):
        return UNKNOWN
    won = [
        str(s.get("name"))[len("outcome: ") :].split(" ", 1)[0]
        for s in steps
        if isinstance(s, dict)
        and str(s.get("name") or "").startswith("outcome: ")
        and s.get("conclusion") == "success"
    ]
    return won[0] if len(won) == 1 else UNKNOWN


def testing_fields(src: Any, detail: dict) -> dict[str, str]:
    """`project_test_seconds` and `proof_seconds` of a merged pull request; `-` for a closed one."""
    if not detail.get("merged_at"):
        return {"project_test_seconds": NONE, "proof_seconds": NONE}
    runs = runs_of(src, (detail.get("head") or {}).get("sha"))
    job = last_proof_job(src, runs)
    seconds = seconds_of(job) if job else None
    return {
        "project_test_seconds": project_test_seconds(src, runs),
        "proof_seconds": UNKNOWN if seconds is None else str(seconds),
    }


def push_runs(src: Any, detail: dict) -> list[dict] | None:
    """The governance runs on the push of the merge commit to the base branch, or None."""
    runs = runs_of(src, detail.get("merge_commit_sha"))
    if runs is None:
        return None
    ref = (detail.get("base") or {}).get("ref")
    return [
        r
        for r in runs
        if is_governance(r)
        and r.get("event") == "push"
        and (not ref or r.get("head_branch") == ref)
    ]


def covering_state(src: Any, detail: dict, contains: Callable[[str, str], bool]) -> str:
    """`green`, `red` or `pending` for a merge commit with no push run of its own that was not
    cancelled (brief #621, ADR-0302): the next completed full push run of `governance.yml` on a
    later commit of the base branch that contains it, among the branch's last 100 push runs."""
    ref = (detail.get("base") or {}).get("ref")
    sha = detail.get("merge_commit_sha")
    if not isinstance(ref, str) or not ref or not isinstance(sha, str) or not sha:
        return "pending"
    data = src.get(
        f"branch-runs-{ref}",
        f"repos/{{repo}}/actions/workflows/governance.yml/runs?branch={ref}&event=push&per_page=100",
    )
    listed = data.get("workflow_runs") if isinstance(data, dict) else None
    if not isinstance(listed, list):
        return "pending"
    return covered(sha, listed, contains)[0]


def escape_of(src: Any, detail: dict, contains: Callable[[str, str], bool] | None = None) -> str:
    """Answer 2 for a merged pull request: `escape`, `red` (a red push that is not an escape),
    `green`, or `unknown` when the push run, the proof or the governance cannot be read. A push
    run that was cancelled while it waited is no result: the run that covers the merge commit
    decides (brief #621), and while none has ended the answer is `unknown`, never `green`."""
    pushes = push_runs(src, detail)
    if pushes is None:
        return UNKNOWN
    own = [r for r in pushes if r.get("conclusion") != "cancelled"]
    if own and not any(r.get("conclusion") in FAILED for r in own):
        return "green" if all(r.get("conclusion") for r in own) else UNKNOWN
    if not own:
        state = covering_state(src, detail, contains or contained_in(repo_root()))
        if state != "red":
            return "green" if state == "green" else UNKNOWN
    runs = runs_of(src, (detail.get("head") or {}).get("sha"))
    outcome = proof_outcome(last_proof_job(src, runs))
    if outcome == UNKNOWN:
        return UNKNOWN
    if outcome != "proven":
        return "red"
    governed = newest_first([r for r in runs or [] if is_governance(r)])
    if not governed or not governed[0].get("conclusion"):
        return UNKNOWN
    return "escape" if governed[0]["conclusion"] == "success" else "red"


def escapes_line(details: list[dict], src: Any) -> str:
    found: dict[str, list[str]] = {"escape": [], "red": [], UNKNOWN: []}
    for d in details:
        if not d.get("merged_at"):
            continue
        kind = escape_of(src, d)
        if kind == UNKNOWN:
            found[UNKNOWN].append(f"#{d['number']}")
        elif kind in found:
            found[kind].append(f"#{d['number']} {d.get('merge_commit_sha')}")

    def part(items: list[str]) -> str:
        return f"{len(items)} ({', '.join(items)})" if items else "0"

    return (
        f"backstop escapes: {part(found['escape'])}; red pushes not escapes: {part(found['red'])}; "
        f"unknown: {part(found[UNKNOWN])}"
    )


def budget_of(root: Path) -> tuple[int | None, str]:
    """`[testing] budget_seconds` (300 when unset), or None with the refusal naming the setting."""
    try:
        table = testing_table(root)
    except CheckError as err:
        return None, str(err)
    return (table or {}).get("budget_seconds", DEFAULT_BUDGET), ""


def over_budget_line(ctx: Context, details: list[dict]) -> str:
    """Answer 3: each governance run of the window's pull requests (their commits and, when
    merged, the push of the merge commit) whose `Project tests` step took longer than the budget;
    each run once, in pull request order."""
    budget, refusal = budget_of(ctx.root)
    if budget is None:
        return f"over budget: unknown ({refusal})"
    listed: list[str] = []
    unknown = 0
    seen: set[Any] = set()
    for d in details:
        n = d["number"]
        commits = ctx.src.get(f"commits-{n}", f"repos/{{repo}}/pulls/{n}/commits")
        if not isinstance(commits, list):
            unknown += 1
            continue
        shas = [c.get("sha") if isinstance(c, dict) else None for c in commits]
        if d.get("merged_at"):
            shas.append(d.get("merge_commit_sha"))
        for sha in shas:
            runs = runs_of(ctx.src, sha)
            if runs is None:
                unknown += 1
                continue
            governed = sorted((r for r in runs if is_governance(r)), key=lambda r: str(r.get("id")))
            for run_ in governed:
                if run_.get("id") in seen:
                    continue
                seen.add(run_.get("id"))
                jobs = jobs_of(ctx.src, run_.get("id"))
                state, seconds = tests_step(jobs) if jobs is not None else (UNKNOWN, None)
                if state == "not-run":
                    continue
                if state == UNKNOWN or seconds is None:
                    unknown += 1
                elif seconds > budget:
                    listed.append(f"#{n} run {run_.get('id')} {seconds}s")
    found = f"{len(listed)} ({', '.join(listed)})" if listed else "0"
    return f"over budget (budget_seconds {budget}): {found}; unknown: {unknown}"


def steps_of(job: dict) -> list:
    steps = job.get("steps")
    return steps if isinstance(steps, list) else []


def pr_test_step(
    jobs: list[dict], names: tuple[str, ...] = (TESTS_STEP, KIT_TESTS_STEP)
) -> tuple[str, int | None, dict | None]:
    """The step that ran a run's tests: `Project tests`, else the kit's own: (`ran`, its seconds
    or None, its job), (`not-run`, None, None) or (`unknown`, None, None)."""
    for name in names:
        pairs = [
            (j, s)
            for j in jobs
            for s in steps_of(j)
            if isinstance(s, dict) and s.get("name") == name
        ]
        state, found = latest_ran([s for _, s in pairs])
        if state == UNKNOWN:
            return UNKNOWN, None, None
        if found is not None:
            return "ran", seconds_of(found), next(j for j, s in pairs if s is found)
    return "not-run", None, None


def run_mode(log: Any) -> tuple[str, str | None, list[str]]:
    """(mode, the reason of a full run, the paths that made it full) from a job's log: `selected`,
    `full`, or `unknown` when the log is missing or states no mode."""
    if not isinstance(log, str):
        return UNKNOWN, None, []
    lines = [LOG_STAMP.sub("", ln) for ln in log.splitlines()]
    mode, reason = UNKNOWN, None
    for ln in lines:
        found = KIT_MODE.fullmatch(ln)
        if found:
            mode, reason = ("full" if found["reason"] is not None else "selected"), found["reason"]
            break
    else:
        full = next((m for m in map(PROJECT_FULL.fullmatch, lines) if m), None)
        if full:
            mode, reason = "full", full["reason"]
        elif any(ln.startswith(PROJECT_SELECTED) for ln in lines):
            mode = "selected"
    if mode != "full" or reason is None:
        return mode, None, []
    if reason.startswith("always_full ") and " matches " in reason:
        return mode, reason, [reason.rsplit(" matches ", 1)[1]]
    if not reason.startswith("profile balanced:"):
        return mode, reason, []
    named = (m["path"] for ln in lines for m in (LISTED.fullmatch(ln), UNNAMED.fullmatch(ln)) if m)
    return mode, reason, sorted(set(named))


def full_kind(reason: str | None) -> str:
    """Why a run was full, by the reason that `impact.py` gave."""
    text = reason or ""
    if text.startswith("always_full "):
        return "always_full"
    if text.startswith("profile balanced:"):
        return "unmapped"
    if text.startswith("selection "):
        return "share"  # `[testing] full_when_share` (ADR-0422 rule 3, brief #2012 answer 2)
    return "thorough" if text == "profile thorough" else "other"


def reason_word(reason: str | None) -> str:
    """The reason of a full run as the weekly report names it (brief #878 answer 5)."""
    kind = full_kind(reason)
    if kind == "always_full" and reason and " matches " in reason:
        return reason.split(" matches ", 1)[0]
    return kind


def median_minutes(values: list[int]) -> str:
    return f"{tenths(Decimal(str(median(values))) / 60)} minutes" if values else UNKNOWN


class OutOfCalls(Exception):
    """The hourly allowance ran out before a read (brief #2012 answer 3)."""


class Metered:
    """A source that counts each read as it is made and stops at the allowance (None: no limit)."""

    def __init__(self, src: Any, left: int | None) -> None:
        self.src, self.left = src, left

    def get(self, name: str, endpoint: str, until: Any = None) -> Any:
        if self.left is not None:
            if self.left <= 0:
                raise OutOfCalls
            self.left -= 1
        return self.src.get(name, endpoint, until)

    def why(self, name: str) -> str | None:
        return failed_as(self.src, name) if hasattr(self.src, "why") else None


def failed_as(src: Any, name: str) -> str:
    why = getattr(src, "why", None)
    return (why(name) if callable(why) else None) or "failed"


def tested_run(src: Any, sha: Any) -> tuple[str, Any]:
    """Brief #2012 answer 1: the latest `governance` run of event `pull_request` of SHA that ran
    its test step, other than an edited one, and that run's one log: (`ran`, (seconds, log)),
    (`none`, None) when no such run ran tests, or (`unknown`, the class of what failed)."""
    runs = runs_of(src, sha)
    if runs is None:
        return UNKNOWN, failed_as(src, f"runs-{sha}")
    for run_ in newest_first(runs):
        if not is_governance(run_) or run_.get("event") != "pull_request":
            continue
        if run_.get("name") == "governance edited":
            continue  # its test step is skipped by rule (ADR-0359)
        jobs = jobs_of(src, run_.get("id"))
        if jobs is None:
            return UNKNOWN, failed_as(src, f"run-jobs-{run_.get('id')}")
        state, took, job = pr_test_step(jobs)
        if state == "not-run":
            continue
        if state == UNKNOWN or job is None or took is None:
            return UNKNOWN, "not ended"
        name = f"job-log-{job.get('id')}"
        log = src.get(name, f"repos/{{repo}}/actions/jobs/{job.get('id')}/logs")
        return ("ran", (took, log)) if log is not None else (UNKNOWN, failed_as(src, name))
    return "none", None


def pull_tests(src: Any, detail: dict) -> tuple[str, Any]:
    """The tested run of a pull request's last head, else of its latest earlier head that has
    one (brief #2012 answer 6); the commits are read only when the last head has none."""
    head = (detail.get("head") or {}).get("sha")
    state, found = tested_run(src, head)
    if state != "none":
        return state, found
    number = detail["number"]
    commits = src.get(f"commits-{number}", f"repos/{{repo}}/pulls/{number}/commits")
    if not isinstance(commits, list):
        return UNKNOWN, failed_as(src, f"commits-{number}")
    shas = [c.get("sha") for c in commits if isinstance(c, dict)]
    for sha in reversed([x for x in shas if x and x != head]):
        state, found = tested_run(src, sha)
        if state != "none":
            return state, found
    return "none", None


def hourly_room(src: Any) -> int | None:
    """The core calls left this hour (`GET rate_limit`, which GitHub does not count), or None
    when unknown or not recorded: read as unlimited (brief #2012 answer 3). Each read of the
    section counts one call (a paged read may cost more; cached reads cost none)."""
    return remaining_of(src.get("rate_limit", "rate_limit"))


def remaining_of(data: Any) -> int | None:
    """The core `remaining` of a `rate_limit` answer, or None (unlimited) when it is not there."""
    core = data.get("resources", {}).get("core", {}) if isinstance(data, dict) else {}
    left = core.get("remaining") if isinstance(core, dict) else None
    return left if isinstance(left, int) and not isinstance(left, bool) else None


def local_execution(root: Path) -> bool:
    try:
        return execution(root) == "local"
    except CheckError:
        return False  # the setting's own check refuses it; this report reads it as hosted


def pr_tests_lines(ctx: Context, details: list[dict]) -> tuple[str, ...]:
    """Brief #773 answer 4 and brief #878 answer 5: the mode of each pull request's tests, the
    minutes of its test step, the reason of a full run and the paths behind it, the median of each
    mode; brief #2012: one log per pull request, the `share` kind, the class of a failed read and
    the hourly limit."""
    selected, seconds = 0, 0
    unknown: dict[str, int] = {}
    kinds = dict.fromkeys(FULL_KINDS, 0)
    paths: dict[str, int] = {}
    took_by_mode: dict[str, list[int]] = {"selected": [], "full": []}
    reasons: dict[str, int] = {}
    merged = [d for d in details if d.get("merged_at")]  # answer 1: merged pull requests only
    src = Metered(ctx.src, hourly_room(ctx.src))
    local = local_execution(ctx.root)
    read = 0

    def newest(d: dict) -> tuple[str, int]:
        return str(d.get("merged_at") or ""), int(d["number"])

    for d in sorted(merged, key=newest, reverse=True):
        try:
            state, found = pull_tests(src, d)
        except OutOfCalls:
            break
        read += 1
        if state == "none":
            if local:
                unknown["no CI run"] = unknown.get("no CI run", 0) + 1
            continue
        if state == UNKNOWN:
            unknown[found] = unknown.get(found, 0) + 1
            continue
        took, log = found
        mode, reason, named = run_mode(log)
        if mode == UNKNOWN:
            unknown["no mode"] = unknown.get("no mode", 0) + 1
            continue
        seconds += took
        took_by_mode[mode].append(took)
        if mode == "selected":
            selected += 1
            continue
        kinds[full_kind(reason)] += 1
        word = reason_word(reason)
        reasons[word] = reasons.get(word, 0) + 1
        for path in named:
            paths[path] = paths.get(path, 0) + 1
    if read < len(merged):
        unknown["hourly limit"] = len(merged) - read  # left unread: never a silent zero
    pulls = selected + sum(kinds.values())
    share = f"{round(100 * selected / pulls)}%" if pulls else NONE
    fulls = ", ".join(f"{k} {v}" for k, v in kinds.items())
    top = sorted(paths.items(), key=lambda kv: (-kv[1], kv[0]))[:FULL_PATHS_SHOWN]
    classes = sorted(unknown.items(), key=lambda kv: (-kv[1], kv[0]))
    missed = f" ({', '.join(f'{c} {n}' for c, n in classes)})" if classes else ""
    lines: tuple[str, ...] = (
        f"pr tests: {pulls} pull requests; selected {selected} of {pulls} ({share}); "
        f"test step {tenths(Decimal(seconds) / 60)} minutes; full: {fulls}; "
        f"unknown: {sum(unknown.values())}{missed}",
        f"pr tests full most often: {', '.join(f'{p} ({n})' for p, n in top) or 'none'}",
        "pr tests median: "
        + "; ".join(
            f"{mode} {median_minutes(took_by_mode[mode])} ({len(took_by_mode[mode])} pull requests)"
            for mode in ("selected", "full")
        ),
        "pr tests full reasons: "
        + (
            ", ".join(
                f"{w} ({n})" for w, n in sorted(reasons.items(), key=lambda kv: (-kv[1], kv[0]))
            )
            or "none"
        ),
    )
    if read < len(merged):
        lines += (f"pr tests: {read} of {len(merged)} pull requests read (hourly limit)",)
    return lines


def push_test_step(jobs: list[dict]) -> tuple[str, int | None, dict | None]:
    """A push run's test step (brief #2437 answer 5): with `kit-suite` shard jobs, the longest
    shard's, and `unknown` when a shard's step cannot be read; else `pr_test_step` as before."""
    shards = [j for j in jobs if str(j.get("name") or "").split(" (", 1)[0] == SHARD_JOB]
    if not shards:
        return pr_test_step(jobs)
    states = [pr_test_step([j], (SHARD_STEP,)) for j in shards]
    if all(state == "not-run" for state, _, _ in states):
        return "not-run", None, None
    if any(state != "ran" or took is None for state, took, _ in states):
        return UNKNOWN, None, None
    return max(states, key=lambda s: s[1] or 0)


def default_branch_runs(ctx: Context, details: list[dict]) -> tuple[list[tuple], int]:
    """Each governance push run of a merge commit whose test step ran, newest first, as (created
    at, its job's id, seconds), and how many could not be read (brief #878 answer 4)."""
    found: list[tuple] = []
    unknown = 0
    seen: set[Any] = set()
    for d in details:
        sha = d.get("merge_commit_sha") if d.get("merged_at") else None
        if not sha:
            continue
        runs = runs_of(ctx.src, sha)
        if runs is None:
            unknown += 1
            continue
        for run_ in runs:
            if not is_governance(run_) or run_.get("event") != "push" or run_.get("id") in seen:
                continue
            seen.add(run_.get("id"))
            jobs = jobs_of(ctx.src, run_.get("id"))
            state, took, job = push_test_step(jobs) if jobs is not None else (UNKNOWN, None, None)
            if state == "not-run":
                continue
            if state == UNKNOWN or took is None or job is None:
                unknown += 1
                continue
            found.append((str(run_.get("created_at")), job.get("id"), took))
    return sorted(found, key=lambda r: r[0], reverse=True), unknown


def timing_of_log(log: str, took: int) -> tuple[str, str] | None:
    """(the slowest files, the workers and their balance) of a job log with a durations table, or
    None without one. The balance is the tests' seconds over the workers' seconds of the step."""
    lines = [LOG_STAMP.sub("", ln) for ln in log.splitlines()]
    sums = durations_sums("\n".join(lines))
    if not sums:
        return None
    top = sorted(sums.items(), key=lambda kv: (-kv[1], kv[0]))[:SLOWEST_SHOWN]
    slowest = ", ".join(f"{p} {round(s)}s" for p, s in top)
    least = next((m for m in map(DURATIONS_MIN.search, lines) if m), None)
    if least is not None:
        slowest += f" (tests of {least[1]} s or more)"
    found = next((m for m in map(WORKERS_LINE.search, lines) if m), None)
    if found is None:
        found = next((m for m in map(WORKERS_COMMAND.search, lines) if m), None)
    if found is None or not took:
        return slowest, UNKNOWN
    workers = int(found[1])
    return slowest, f"{workers}, balance {round(100 * sum(sums.values()) / (workers * took))}%"


def full_suite_line(ctx: Context, details: list[dict]) -> str:
    """Brief #878 answer 4: the median of the full suite on the default branch against the budget,
    its slowest files and the workers' balance. A report, never a failure."""
    budget, refusal = budget_of(ctx.root)
    if budget is None:
        return f"full suite: unknown ({refusal})"
    runs, unknown = default_branch_runs(ctx, details)
    seconds = [took for _, _, took in runs]
    middle = round(median(seconds)) if seconds else None
    slowest, workers = UNKNOWN, UNKNOWN
    for _, jid, took in runs[:TIMED_LOGS]:
        log = ctx.src.get(f"job-log-{jid}", f"repos/{{repo}}/actions/jobs/{jid}/logs")
        timing = timing_of_log(log, took) if isinstance(log, str) else None
        if timing is not None:
            slowest, workers = timing
            break
    over = (
        "; over budget: one brief to split or speed up the slowest files, never to remove a test"
        if middle is not None and middle > budget
        else ""
    )
    shown = f"{middle}s" if middle is not None else UNKNOWN
    return (
        f"full suite: median {shown}; budget_seconds {budget}; {len(seconds)} runs; "
        f"slowest: {slowest}; workers: {workers}; unknown: {unknown}{over}"
    )


def merged_head_cleared(src: Any, head: str, comments: Any, authors: list[str] | None) -> str:
    """`yes`, `no` or `unknown` for a merged pull request (SPEC-0007 rule 8, SPEC-0021 rule 7)."""
    listed = verdicts(comments if isinstance(comments, list) else None, authors)
    if not listed:
        return UNKNOWN
    if any(k == "cleared" and head.startswith(sha) for k, sha in listed):
        return "yes"
    covered = covered_fix_list(latest_verdict_body(comments, authors))
    if covered and head and head.startswith(covered[0]) and final_accepts(covered[1]):
        return "yes"  # SPEC-0021 rule 3a: a Final line that accepts an ADR on the head clears it
    return covered_head(src, head, comments, authors)


def build_record(ctx: Context, detail: dict) -> dict[str, str]:
    n = detail["number"]
    merged = bool(detail.get("merged_at"))
    comments = ctx.src.get(f"comments-{n}", f"repos/{{repo}}/issues/{n}/comments")
    if ctx.solo_person and isinstance(comments, list):
        comments = confirmed_comments(comments, ctx.apps, ctx.solo_person)
    files = ctx.src.get(f"files-{n}", f"repos/{{repo}}/pulls/{n}/files")
    commits = ctx.src.get(f"commits-{n}", f"repos/{{repo}}/pulls/{n}/commits")
    authors = counted_authors(ctx.authors, author_of(detail))
    listed = verdicts(comments if isinstance(comments, list) else None, authors)
    head = (detail.get("head") or {}).get("sha") or ""

    hours = hours_between(detail.get("created_at"), detail.get("merged_at")) if merged else NONE
    if not merged:
        rejected = "yes"
    elif listed is None:
        rejected = UNKNOWN
    else:
        rejected = "yes" if any(k == "rejected" for k, _ in listed) else "no"
    rejected_verdicts = UNKNOWN if listed is None else str(sum(k == "rejected" for k, _ in listed))
    rounds = str(sum(k == "fix" for k, _ in listed)) if listed else UNKNOWN
    cleared = merged_head_cleared(ctx.src, head, comments, authors) if merged else NONE

    size, expected = parse_estimate(detail.get("body"))
    shas = [c.get("sha") for c in commits] if isinstance(commits, list) else None
    blocked, failures = governance(ctx, shas)
    ci = ci_fields(ctx.src, shas)

    names = (
        [(f.get("filename", ""), f.get("status", "")) for f in files]
        if isinstance(files, list)
        else None
    )
    adrs = deviations = UNKNOWN
    if names is not None:
        adrs = str(sum(1 for f, s in names if s == "added" and ADR_FILE.fullmatch(f)))
        deviations = str(sum(1 for f, s in names if s == "added" and AMENDMENT_FILE.fullmatch(f)))

    merge_sha = detail.get("merge_commit_sha") if merged else None
    rev = f"{merge_sha}^1" if merge_sha else (detail.get("base") or {}).get("sha")
    classes = protected_classes(ctx, rev, files if isinstance(files, list) else None)
    before = count_tests(ctx, rev) if merged else NONE
    after = count_tests(ctx, merge_sha) if merged else NONE

    def num(key: str) -> str:
        value = detail.get(key)
        return str(value) if isinstance(value, int) else UNKNOWN

    return {
        "number": str(n),
        "state": "merged" if merged else "closed",
        "source": "derived",
        "opened_at": detail.get("created_at") or UNKNOWN,
        "closed_at": detail.get("closed_at") or UNKNOWN,
        "hours_open_to_merge": hours,
        "actual_hours": actual_hours(commits, detail.get("merged_at")) if merged else NONE,
        "estimated_size": size,
        "estimated_hours": expected,
        "rejected": rejected,
        "rejected_verdicts": rejected_verdicts,
        "review_rounds": rounds,
        "merged_head_cleared": cleared,
        "blocked_weakenings": blocked,
        "governance_failures": failures,
        "deviations": deviations,
        "cost_class": cost_class(merged, rounds, hours),
        "protected_classes": classes,
        "adrs_added": adrs,
        "additions": num("additions"),
        "deletions": num("deletions"),
        "changed_files": num("changed_files"),
        "tests_before": before,
        "tests_after": after,
        **testing_fields(ctx.src, detail),
        **ci,
    }


# --- the report -------------------------------------------------------------------------------


def listed_in_window(pulls: list[dict], start: date, end: date) -> list[dict]:
    lo, hi = start_of(start), start_of(end)
    found = []
    for p in pulls:
        closed = stamp(p.get("closed_at"))
        if closed is not None and lo <= closed < hi:
            found.append(p)
    return sorted(found, key=lambda p: p["number"])


def totals(records: list[dict[str, str]]) -> str:
    def total(field: str) -> int:
        return sum(int(r[field]) for r in records if r[field].isdigit())

    classes = [r["cost_class"] for r in records]
    return (
        f"totals: rejected={sum(r['rejected'] == 'yes' for r in records)} "
        f"blocked_weakenings={total('blocked_weakenings')} deviations={total('deviations')} "
        f"cost S={classes.count('S')} M={classes.count('M')} L={classes.count('L')} "
        f"unknown={classes.count(UNKNOWN)}"
    )


def hold_rows(root: Path) -> list[dict]:
    """The readable lines of the record of holds, in order; an unreadable one is passed over."""
    try:
        text = (Path(root) / HOLDS_FILE).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    rows = []
    for line in text.splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not isinstance(row, dict) or not isinstance(row.get("at"), str):
            continue
        if stamp(row["at"]) is None:
            continue
        if type(row.get("brief")) is int and type(row.get("holder")) is int:
            if isinstance(row.get("file"), str):
                rows.append(row)
    return rows


def holds_line(root: Path, start: date, end: date) -> str:
    """Amendment 141 items 7 and 10: held builder-minutes per day, the false-hold rate and the entry
    with the most false holds, of the record of `session.py plan --record`. Absent, empty or silent
    on the window, it says `unknown`, never 0. A brief waiting on two holders is one builder."""
    rows = hold_rows(root)
    lo, hi = start_of(start), start_of(end)

    def in_window(row: dict) -> bool:
        at = stamp(row["at"])
        return at is not None and lo <= at < hi

    inside = [r for r in rows if in_window(r)]
    if not inside:
        return "holds: unknown"
    last: dict[tuple, int] = {}
    held: dict[tuple, dict] = {}
    for row in sorted(rows, key=lambda r: r["at"]):
        if not isinstance(row.get("minutes"), int):
            continue
        pair = (row.get("brief"), row.get("holder"))
        gone = row["minutes"] - last.get(pair, 0)
        last[pair] = row["minutes"]
        if in_window(row):
            day = held.setdefault((row.get("brief"), row["at"][:10]), {})
            day[pair[1]] = day.get(pair[1], 0) + gone
    minutes = sum(max(day.values()) for day in held.values())
    per_day = tenths(Decimal(minutes) / Decimal((end - start).days))
    marks = [r for r in inside if r.get("mark") in ("true", "false")]
    wrong = [str(r.get("file")) for r in marks if r["mark"] == "false"]
    rate = (
        f"{len(wrong)}/{len(marks)} ({round(100 * len(wrong) / len(marks))}%)" if marks else UNKNOWN
    )
    worst = "none"
    if wrong:
        name = min(set(wrong), key=lambda f: (-wrong.count(f), f))
        worst = f"{name} ({wrong.count(name)})"
    return (
        f"holds: held builder-minutes per day {per_day}; false-hold rate {rate}; "
        f"most false holds: {worst}"
    )


def stale_pack_lines(root: Path, today: date) -> list[str]:
    """SPEC-0077 rule 8 (brief #2045, ADR-0848): the stale packs in use, `packs: none stale`, or
    `packs: stale unknown (setting: ...)`; files only, never a failure."""
    import packs  # noqa: PLC0415 - only this line reads the packs

    return packs.report_lines(root, today)


def parts_report_lines(root: Path, today: date) -> list[str]:
    """SPEC-0076 rule 12 (brief #2076, ADR-0866): the old, deprecated and unread parts of
    `docs/parts.md`, then the summary; files only, never a failure."""
    from gates import parts  # noqa: PLC0415 - only this line reads the parts record

    return parts.report_lines(root, today)


# --- the signals of use (brief #2054, ADR-0852) -----------------------------------------------

SIGNALS_FILE = "config/signals.toml"  # the header and `from`; read here only (answer 9)
SIGNALS_DIR = "config/signals.d"  # one file per row (brief #2646, ADR-1076)
SIGNAL_KINDS = ("log", "comment", "run", "commit", "none")
SIGNAL_FIELDS = {
    "log": ("step", "pattern"),
    "comment": ("pattern",),
    "run": ("event",),
    "commit": ("pattern",),
    "none": ("reason",),
}
SIGNAL_PATTERNS = ("pattern", "then")
SIGNAL_CALLS = 20  # the section's GET allowance; `GET rate_limit` is not counted
SIGNAL_DAYS = 14
SIGNAL_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SIGNAL_FEATURE = re.compile(r"ADR-\d{4}|brief #\d+")
SIGNAL_EVENT = re.compile(r"[a-z_]+")
SIGNAL_SETTING = re.compile(r"(?:(?P<table>[a-z_]+)\.)?(?P<key>[a-z_]+)")
ADR_NUMBERED = re.compile(r"(\d{4})-[^/]+\.md")
ADR_DATE = re.compile(r"^- Date: (\d{4}-\d{2}-\d{2})", re.M)
ADR_TITLE = re.compile(r"^# ADR-\d{4}: (.*)$", re.M)
# Brief #2424 answer 2: the reason a drafted row carries; `signal_rows` refuses it as a reason.
DRAFT_REASON = "(verify) for the builder to state"


class SignalRefused(Exception):
    """The registry breaks a rule of answer 6; the message is the field, never its value, and the
    row's file where the row has one of its own (brief #2646)."""

    def __init__(self, field: str, file: str | None = None) -> None:
        super().__init__(f"{field}; file: {file}" if file else field)


def signal_day(value: Any, field: str) -> date:
    try:
        return date.fromisoformat(value) if isinstance(value, str) else date.fromisoformat("")
    except ValueError:
        raise SignalRefused(field) from None


def signal_setting(name: Any) -> bool:
    from config import TABLE_KEYS, TOP_KEYS  # noqa: PLC0415 - only a row's setting needs them

    found = SIGNAL_SETTING.fullmatch(name) if isinstance(name, str) else None
    if found is None:
        return False
    table, key = found["table"], found["key"]
    if table is None:
        return key in TOP_KEYS or key in DEFAULT_CONFIG
    return key in TABLE_KEYS.get(table, frozenset())


def signal_file(feature: str) -> str:
    """The file of the row of FEATURE: `ADR-1076` is `1076.toml`, `brief #7` is `brief-7.toml`."""
    return f"{SIGNALS_DIR}/{feature.removeprefix('ADR-').replace(' #', '-')}.toml"


def signal_texts(root: Path) -> tuple[str, list[tuple[str, str]]] | None:
    """(the header file's text, (file, text) of each row's file in name order), the arguments of
    `signal_rows`; None with neither the file nor the folder, as in every project."""
    head, folder = root / SIGNALS_FILE, root / SIGNALS_DIR
    if not head.is_file() and not folder.is_dir():
        return None
    texts = []
    for path in [head, *sorted(folder.glob("*.toml"))]:
        name = None if path == head else f"{SIGNALS_DIR}/{path.name}"
        try:
            texts.append((name or "", path.read_text(encoding="utf-8") if path.is_file() else ""))
        except UnicodeDecodeError:
            raise SignalRefused("file", name) from None
    return texts[0][1], texts[1:]


def signal_table(text: str, file: str | None = None) -> tuple[dict, list[dict]]:
    """(the TOML, its `[[signal]]` rows) of one text, unchecked."""
    import tomllib  # noqa: PLC0415

    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        raise SignalRefused("file", file) from None
    rows = data.get("signal", [])
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise SignalRefused("signal", file)
    return data, rows


def signal_rows(text: str, files: Iterable[tuple[str, str]] = ()) -> tuple[date, list[dict]]:
    """(`from`, the rows) of the registry: those of TEXT, then the one row of each of FILES (name,
    text), or SignalRefused naming the field (answer 6) and the row's file (brief #2646)."""
    data, rows = signal_table(text)
    since = signal_day(data.get("from"), "from")
    seen: set[str] = set()
    check_signals(rows, seen)
    rows = list(rows)
    for name, own in files:
        _, found = signal_table(own, name)
        if len(found) != 1:
            raise SignalRefused("signal", name)
        try:
            check_signals(found, seen)
        except SignalRefused as exc:
            raise SignalRefused(str(exc), name) from None
        if signal_file(found[0]["feature"]) != name:
            raise SignalRefused("feature", name)
        rows += found
    return since, rows


def check_signals(rows: list[dict], seen: set[str]) -> None:
    """Each of ROWS by the rules of answer 6, its day and patterns read; SEEN gains each id."""
    for item in rows:
        rid = item.get("id")
        if not isinstance(rid, str) or not SIGNAL_ID.fullmatch(rid) or rid in seen:
            raise SignalRefused("id")
        seen.add(rid)
        if not isinstance(item.get("feature"), str) or not SIGNAL_FEATURE.fullmatch(
            item["feature"]
        ):
            raise SignalRefused("feature")
        item["since"] = signal_day(item.get("since"), "since")
        if item.get("kind") not in SIGNAL_KINDS:
            raise SignalRefused("kind")
        needed = SIGNAL_FIELDS[item["kind"]]
        for field in (*needed, *(f for f in SIGNAL_PATTERNS if f in item and f not in needed)):
            value = item.get(field)
            if not isinstance(value, str) or not value.strip():
                raise SignalRefused(field)
            if field == "reason" and "(verify)" in value:  # brief #2424: a pasted draft
                raise SignalRefused(field)
            if field in SIGNAL_PATTERNS:
                try:
                    item[field] = re.compile(value, re.M) if len(value) <= 200 else None
                except re.error:
                    item[field] = None
                if item[field] is None:
                    raise SignalRefused(field)
        if item["kind"] == "run" and not SIGNAL_EVENT.fullmatch(item["event"]):
            raise SignalRefused("event")
        if "setting" in item and not signal_setting(item["setting"]):
            raise SignalRefused("setting")


def setting_on(source: dict, name: str) -> bool:
    table, _, key = name.rpartition(".")
    holder = source.get(table) if table else source
    return isinstance(holder, dict) and holder.get(key) is True


class SignalReads:
    """The section's reads: each once, metered by `min(hourly_room, SIGNAL_CALLS)`, the room read
    only when a first read is needed; a read not answered is (None, its class)."""

    def __init__(self, src: Any) -> None:
        self.src = src
        self.metered: Metered | None = None
        self.done: dict[str, tuple[Any, str]] = {}

    def get(self, name: str, endpoint: str, until: Any = None) -> tuple[Any, str]:
        if name not in self.done:
            if self.metered is None:
                room = hourly_room(self.src)
                self.metered = Metered(
                    self.src, min(SIGNAL_CALLS, room if room is not None else SIGNAL_CALLS)
                )
            try:
                data = self.metered.get(name, endpoint, until)
            except OutOfCalls:
                return None, "hourly limit"  # not kept: the allowance is spent for every later read
            self.done[name] = (data, "" if data is not None else failed_as(self.src, name))
        return self.done[name]


def in_days(when: Any, start: date, end: date) -> bool:
    found = stamp(when) if isinstance(when, str) else None
    return found is not None and start <= found.date() < end


def comment_count(item: dict, comments: list[dict]) -> int:
    """Comments with a line matching the pattern; with `then`, only those followed by a later
    comment of the same issue with a line matching `then` (answer 2)."""
    ordered = sorted(comments, key=lambda c: str(c.get("created_at")))
    count = 0
    for i, one in enumerate(ordered):
        if not item["pattern"].search(str(one.get("body") or "")):
            continue
        if "then" in item and not any(
            later.get("issue_url") == one.get("issue_url")
            and item["then"].search(str(later.get("body") or ""))
            for later in ordered[i + 1 :]
        ):
            continue
        count += 1
    return count


def log_count(item: dict, reads: SignalReads, start: date, end: date) -> tuple[int | None, str]:
    """Of the newest `TIMED_LOGS` governance `pull_request` runs of the window, those whose named
    step ran and whose log has a matching line."""
    data, why = reads.get(
        "signal-runs-pull_request",
        f"repos/{{repo}}/actions/runs?event=pull_request&created=%3E%3D{start}",
    )
    listed = data.get("workflow_runs") if isinstance(data, dict) else None
    if not isinstance(listed, list):
        return None, why or "failed"
    runs = [
        r
        for r in newest_first(listed)
        if is_governance(r) and in_days(r.get("created_at"), start, end)
    ]
    count, ran = 0, False
    for run_ in runs[:TIMED_LOGS]:
        jobs, why = reads.get(
            f"run-jobs-{run_.get('id')}", f"repos/{{repo}}/actions/runs/{run_.get('id')}/jobs"
        )
        if not isinstance(jobs, dict) or not isinstance(jobs.get("jobs"), list):
            return None, why or "failed"
        job = next(
            (
                j
                for j in jobs["jobs"]
                if any(
                    s.get("name") == item["step"] and s.get("conclusion") in RAN
                    for s in steps_of(j)
                )
            ),
            None,
        )
        if job is None:
            continue
        ran = True
        text, why = reads.get(
            f"job-log-{job.get('id')}", f"repos/{{repo}}/actions/jobs/{job.get('id')}/logs"
        )
        if not isinstance(text, str):
            return None, why or "failed"
        count += bool(
            item["pattern"].search("\n".join(LOG_STAMP.sub("", x) for x in text.splitlines()))
        )
    return (count, "") if ran else (None, "no step run")


def commit_count(root: Path, item: dict, start: date, end: date) -> tuple[int | None, str]:
    branch = str(load_config(root).get("default_branch") or "main")
    if not git(root, "rev-parse", "--verify", "-q", f"origin/{branch}", check=False).strip():
        return None, "failed"
    out = git(
        root,
        "log",
        "--first-parent",
        f"origin/{branch}",
        f"--since={start}T00:00:00Z",
        f"--until={end}T00:00:00Z",
        "--format=%B%x00",
        check=False,
    )
    return sum(1 for body in out.split("\0") if item["pattern"].search(body)), ""


def signal_count(ctx: dict, item: dict) -> tuple[int | None, str]:
    """(the count, '') of one row, or (None, the class of what was not read)."""
    kind, start, end, reads = item["kind"], ctx["start"], ctx["end"], ctx["reads"]
    if ctx["personal"] and kind != "commit":
        return None, "setting: forge"
    if ctx["local"] and kind in ("log", "run"):
        return None, "setting: execution"
    if kind == "commit":
        return commit_count(ctx["root"], item, start, end)
    saved = ctx["saved"]
    if saved is not None and kind in ("comment", "run"):
        days = saved.get("days")
        if not isinstance(days, int) or days < ctx["days"]:
            return None, f"saved window {days if isinstance(days, int) else 'unknown'} days"
        listed = saved.get("comments" if kind == "comment" else "runs")
        if not isinstance(listed, list):
            return None, "failed"
        listed = [
            x for x in listed if isinstance(x, dict) and in_days(x.get("created_at"), start, end)
        ]
        if kind == "comment":
            return comment_count(item, listed), ""
        return sum(1 for r in listed if r.get("event") == item["event"]), ""
    if kind == "log":
        return log_count(item, reads, start, end)
    if kind == "run":
        endpoint = (
            f"repos/{{repo}}/actions/runs?event={item['event']}&created=%3E%3D{start}&per_page=1"
        )
        data, why = reads.get(f"signal-runs-{item['event']}", endpoint)
        total = data.get("total_count") if isinstance(data, dict) else None
        ok = isinstance(total, int) and not isinstance(total, bool)
        return (total, "") if ok else (None, why or "failed")
    data, why = reads.get(
        "comments-signals", f"repos/{{repo}}/issues/comments?since={start}T00:00:00Z"
    )
    if not isinstance(data, list):
        return None, why or "failed"
    return comment_count(
        item, [c for c in data if isinstance(c, dict) and in_days(c.get("created_at"), start, end)]
    ), ""


def unrowed_adrs(root: Path, since: date, rows: list[dict]) -> list[tuple[str, str, str]]:
    """(number, day, text) of each ADR dated on or after SINCE that no row names."""
    named = {r["feature"] for r in rows}
    found = []
    folder = root / "docs" / "adr"
    for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        number = ADR_NUMBERED.fullmatch(path.name)
        text = path.read_text(encoding="utf-8", errors="replace") if number else ""
        day = ADR_DATE.search(text) if number else None
        if number and day and day[1] >= since.isoformat() and f"ADR-{number[1]}" not in named:
            found.append((number[1], day[1], text))
    return found


def unrowed(root: Path, since: date, rows: list[dict]) -> str:
    found = [f"ADR-{number}" for number, _, _ in unrowed_adrs(root, since, rows)]
    return f"signals: decisions since {since} with no row: {', '.join(found) or 'none'}"


def added_row_problems(root: Path, added: list[tuple[str, str]]) -> list[str]:
    """Brief #2424 answer 1 (ADR-1018), for `check_adrs.py`: each ADR of ADDED (number, text) dated
    on or after the registry's `from` needs a row whose `feature` is `ADR-<nnnn>`; a refused
    registry fails once, naming the field. No registry (every project): nothing is read."""
    rule = f"ADR-1018; setting: {SIGNALS_FILE}"
    try:
        texts = signal_texts(root)
        if texts is None:
            return []
        since, rows = signal_rows(*texts)
    except SignalRefused as exc:
        return [f"{SIGNALS_FILE} refused (field: {exc}; {rule})"]
    named = {r["feature"] for r in rows}
    return [
        f"ADR-{number} has no row in {signal_file(f'ADR-{number}')} ({rule})"
        for number, text in added
        if (day := ADR_DATE.search(text))
        and day[1] >= since.isoformat()
        and f"ADR-{number}" not in named
    ]


def draft_blocks(root: Path, since: date, rows: list[dict]) -> list[str]:
    """Brief #2424 answer 2: one `[[signal]]` block of kind `none` per unrowed ADR, under a comment
    that names the file to create (brief #2646)."""
    blocks = []
    for number, day, text in unrowed_adrs(root, since, rows):
        title = ADR_TITLE.search(text)
        words = re.sub(r"[^a-z0-9]+", "-", (title[1] if title else "").lower()).strip("-")
        slug = words[:40].rstrip("-") or f"adr-{number}"
        blocks.append(
            f"# {signal_file(f'ADR-{number}')}\n"
            f'[[signal]]\nid = "{slug}"\nfeature = "ADR-{number}"\nsince = "{day}"\n'
            f'kind = "none"\nreason = "{DRAFT_REASON}"\n'
        )
    return blocks


def signal_lines(
    root: Path, src: Any, end: date, days: int = SIGNAL_DAYS, saved: dict | None = None
) -> list[str]:
    """Brief #2054 answers 2, 3, 6 and 7: the section of the weekly report for the DAYS ending
    END; a row is `unknown` whenever a read it needs was not answered, never a zero."""
    try:
        texts = signal_texts(root)
        if texts is None:
            return ["signals: none declared (path class: config/)"]
        since, rows = signal_rows(*texts)
    except SignalRefused as exc:
        return [f"signals: refused (field: {exc})"]
    source = config_source(root)
    start = end - timedelta(days=days)
    ctx = {"root": root, "start": start, "end": end, "days": days, "saved": saved}
    ctx |= {
        "reads": SignalReads(src),
        "local": local_execution(root),
        "personal": "personal" in source,
    }
    tally = {"used": 0, "unused": 0, "new": 0, "unknown": 0, "none": 0}
    unused, unknown = [], []
    for item in rows:
        if item["kind"] == "none":
            tally["none"] += 1
            continue
        if item["since"] >= start:
            tally["new"] += 1
            continue
        count, why = signal_count(ctx, item)
        name = f"{item['id']} ({item['feature']})"
        if count is None:
            tally["unknown"] += 1
            unknown.append(f"unknown: {name}: unknown ({why}) ({item['kind']})")
        elif count:
            tally["used"] += 1
        else:
            tally["unused"] += 1
            off = (
                f"; off by {item['setting']}"
                if "setting" in item and not setting_on(source, item["setting"])
                else ""
            )
            unused.append(f"unused: {name}: 0 in {days} days ({item['kind']}){off}")
    other = f"; no runtime use {tally['none']}" if tally["none"] else ""
    head = (
        f"signals: {len(rows)} declared; used {tally['used']}; unused {tally['unused']}; "
        f"new {tally['new']}; unknown {tally['unknown']}{other} ({days} days to {end})"
    )
    return [head, *unused, *unknown, unrowed(root, since, rows)]


def render(
    week: str,
    start: date,
    end: date,
    records: list[dict[str, str]],
    listed: int,
    flags: list[str],
    testing: tuple[str, ...] = (),
    reads: str | None = None,
    today: date | None = None,
    full: bool = False,
) -> str:
    """The body (rule 14); over `BODY_LIMIT` and without `full`, the table keeps the core fields
    and one line says so (amendment 318); under it, byte for byte the full body."""
    text = render_table(week, start, end, records, listed, flags, testing, reads, COLUMNS, [])
    if full or len(text) <= BODY_LIMIT:
        return text
    day = (today or end).isoformat()
    note = [f"table: core fields only (body limit); metrics.py --today {day} prints every field"]
    core = CORE_COLUMNS
    return render_table(week, start, end, records, listed, flags, testing, reads, core, note)


def render_table(
    week: str,
    start: date,
    end: date,
    records: list[dict[str, str]],
    listed: int,
    flags: list[str],
    testing: tuple[str, ...],
    reads: str | None,
    columns: list[str] | tuple[str, ...],
    note: list[str],
) -> str:
    unknown_cells = sum(1 for r in records for v in r.values() if v == UNKNOWN)
    lines = [*flags, f"agk metrics {week} (window {start} to {end})", ""]
    lines += ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    lines += ["| " + " | ".join(r[c] for c in columns) + " |" for r in records]
    lines += [
        "",
        *note,
        totals(records),
        ci_totals(records),
        f"closed in window: {listed}; recorded: {len(records)}; unknown cells: {unknown_cells}",
        *testing,
        *([reads] if reads else []),  # brief #2421 answer 4: only when the reserve stopped it
        "",
        NOTE,
        marker(week),
    ]
    return "\n".join(lines) + "\n"


def report(
    ctx: Context, today: date, issues: list[dict], full: bool = False
) -> tuple[str, bool]:
    start, end = window(today)
    week = week_label(start)
    cutoff = start_of(start)

    def older(chunk: list[dict]) -> bool:
        last = stamp(chunk[-1].get("updated_at") or chunk[-1].get("closed_at"))
        return last is not None and last < cutoff

    pulls = ctx.src.get(
        "pulls",
        "repos/{repo}/pulls?state=closed&sort=updated&direction=desc",
        older,
    )
    if not isinstance(pulls, list):
        raise CheckError("cannot list pull requests (path class: the GitHub API)")
    in_window = listed_in_window(pulls, start, end)
    records = []
    details = []
    for p in in_window:
        detail = ctx.src.get(f"pull-{p['number']}", f"repos/{{repo}}/pulls/{p['number']}")
        if isinstance(detail, dict) and "number" in detail:
            records.append(build_record(ctx, detail))
            details.append(detail)
    details.sort(key=lambda d: int(d["number"]))
    testing = (
        escapes_line(details, ctx.src),
        over_budget_line(ctx, details),
        full_suite_line(ctx, details),
        *pr_tests_lines(ctx, details),
        holds_line(ctx.root, start, end),
        coverage_line(ctx.src, details),  # brief #2020 answer 4: the reports that carry a figure
        *stale_pack_lines(ctx.root, today),  # brief #2045: SPEC-0077 rule 8, never failing
        *parts_report_lines(ctx.root, today),  # brief #2076: SPEC-0076 rule 12, never failing
        *signal_lines(ctx.root, ctx.src, end),  # brief #2054: the signals of use, never failing
    )
    records.sort(key=lambda r: int(r["number"]))
    flags = []
    duplicates = matching(issues, week)
    if len(duplicates) > 1:
        ordered = ",".join(f"#{n}" for n in duplicates)
        flags.append(f"duplicate metrics issues: {ordered}; #{duplicates[0]} is the one updated")
    incomplete = len(records) != len(in_window)
    if incomplete:
        flags.append(f"INCOMPLETE: closed in window {len(in_window)}, recorded {len(records)}")
    reads_line = getattr(ctx.src, "reads_line", None)
    reads = reads_line() if callable(reads_line) else None
    body = render(
        week, start, end, records, len(in_window), flags, testing, reads, today=today, full=full
    )
    return body, incomplete


# --- command line -----------------------------------------------------------------------------


def window_tests(src: Any, root: Path, start: datetime, end: datetime) -> dict | None:
    """Brief #981 answer 2: the `pr tests:`, `pr tests median:` and `full suite:` lines that the
    weekly report writes, for the pull requests closed in the checklist's window, with the same
    GETs; None when the pull requests cannot be listed."""

    def older(chunk: list[dict]) -> bool:
        last = stamp(chunk[-1].get("updated_at") or chunk[-1].get("closed_at"))
        return last is not None and last < start

    pulls = src.get("pulls", "repos/{repo}/pulls?state=closed&sort=updated&direction=desc", older)
    if not isinstance(pulls, list):
        return None
    details = []
    for p in pulls:
        closed = stamp(p.get("closed_at")) if isinstance(p, dict) else None
        if closed is None or not start <= closed <= end:
            continue
        detail = src.get(f"pull-{p['number']}", f"repos/{{repo}}/pulls/{p['number']}")
        if isinstance(detail, dict) and "number" in detail:
            details.append(detail)
    details.sort(key=lambda d: int(d["number"]))
    ctx = Context(src, root, [])
    lines = pr_tests_lines(ctx, details)
    return {
        "pr_tests": lines[0],
        "pr_tests_median": lines[2],
        "pr_tests_limit": lines[4] if len(lines) > 4 else None,  # brief #2012 answer 8
        "full_suite": full_suite_line(ctx, details),
    }


def weekly_line(body: str, prefix: str) -> str | None:
    return next((ln for ln in body.splitlines() if ln.startswith(prefix)), None)


def save_checklist(src: Any, root: Path, repo: str, days: int, target: Path, now: str) -> None:
    """What `checklist.py` reads (brief #799, ADR-0374; brief #981, ADR-0420): GET only, one
    file, a part that cannot be read saved as null. `facts` imports this module, so it is
    imported here."""
    import facts

    end = stamp(now)
    if end is None:
        raise CheckError("the checklist's time does not read (field: saved_at)")
    start_of_window = end - timedelta(days=days)
    since = start_of_window.strftime("%Y-%m-%dT%H:%M:%SZ")
    weeks = max(1, (days + 6) // 7)
    comments = src.get("comments-checklist", f"repos/{{repo}}/issues/comments?since={since}")
    runs = src.get("runs-checklist", f"repos/{{repo}}/actions/runs?created=%3E%3D{since[:10]}")
    briefs = src.get("checklist-briefs", "repos/{repo}/issues?state=all&labels=agk-brief")
    weekly = src.get(
        "issues-checklist-metrics", "repos/{repo}/issues?state=all&labels=agk-metrics&per_page=1"
    )
    opened = src.get("checklist-open", "repos/{repo}/issues?state=open")
    weekly_body = str(weekly[0].get("body") or "") if isinstance(weekly, list) and weekly else ""
    pr_tests = weekly_line(weekly_body, "pr tests:")
    counted = re.match(r"pr tests: [1-9]", pr_tests or "")
    local_mode = isinstance(opened, list) and any(
        str(i.get("title") or "").startswith("Local mode since") for i in opened
    )
    document = {
        "saved_at": now,
        "days": days,  # the window of the comments and runs (brief #2054 answer 3)
        "facts": facts.build(root, end.date(), repo, src, weeks),
        "comments": None
        if comments is None
        else [
            {k: c.get(k) for k in ("issue_url", "body", "created_at")}
            | {"author": (c.get("user") or {}).get("login")}
            for c in comments
            if isinstance(c, dict)
        ],
        "verdict_authors": verdict_authors(root),
        "conductor_issues": None
        if not isinstance(opened, list)
        else [
            i.get("number")
            for i in opened
            if isinstance(i, dict)
            and any(
                isinstance(label, dict) and label.get("name") == "agk-conductor"
                for label in i.get("labels") or []
            )
        ],
        "runs": None
        if not isinstance(runs, dict)
        else [
            {k: r.get(k) for k in ("name", "conclusion", "created_at", "head_branch", "event")}
            for r in runs.get("workflow_runs") or []
        ],
        "briefs": None
        if not isinstance(briefs, list)
        else [
            {k: b.get(k) for k in ("number", "created_at", "closed_at", "body")}
            for b in briefs
            if "pull_request" not in b
        ],
        "pr_tests": pr_tests,
        "pr_tests_median": weekly_line(weekly_body, "pr tests median:"),
        "full_suite": weekly_line(weekly_body, "full suite:"),
        # point 3 prints unknown in local mode, so its window's reads are skipped there
        "window_tests": None
        if counted or local_mode
        else window_tests(src, root, start_of_window, end),
        "local_mode": local_mode,
    }
    target.write_text(json.dumps(document), encoding="utf-8")


def save_main(options: dict) -> int:
    import checklist

    root = repo_root()
    target = Path(options["to"]) if options["to"] else checklist.default_saved(root)
    if target is None:
        raise CheckError("the checklist file has no git directory (path class: .git)")
    repo = options["repo"] or origin_repo()
    src = ApiDir(Path(options["api"])) if options["api"] else Gh(repo)
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    save_checklist(src, root, repo, options["days"], target, now)
    print(f"saved {target}")
    return 0


# --- the day's model spend from local usage records (brief #1283, ADR-0544) -----------------

# The four token kinds of a reply and the usage field each is read from. The record layout is the
# runtime's (verify: `<CLAUDE_CONFIG_DIR or ~/.claude>/projects/**/*.jsonl`, one JSON entry a line
# with `cwd`, `gitBranch`, `sessionId`, `timestamp` and `message.id`, `message.model` and
# `message.usage`; read from this cloud runtime's own records, not from its documentation).
COST_KINDS = (
    ("input", "input_tokens"),
    ("output", "output_tokens"),
    ("cache_write", "cache_creation_input_tokens"),
    ("cache_read", "cache_read_input_tokens"),
)
COST_ROLES = ("conductor", "builder", "steward", "reviewer", "shadow", "architect")
# Entry fields that may name the session's agent (verify: none is written by the runtime read
# here, Q-1283-1); a value is used only when it is one of COST_ROLES, so no text is printed.
AGENT_FIELDS = ("agentName", "agentType", "agent")
COST_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
BRIEF_BRANCH = re.compile(r"claude/brief-(\d+)(?:-[a-z])?")
BRIEF_FOLDER = re.compile(r"brief-(\d+)")
COST_DIR = "docs/runs/cost"
COST_TOP = 5
PRICES_SETTING = "[cost] prices"


def cost_count(used: dict, field: str) -> int | None:
    value = used.get(field)
    return value if type(value) is int and value >= 0 else None


def cost_role(entry: dict, branch: str | None) -> str:
    """The role from the session's agent name, else `builder` on a builder branch, else unknown."""
    for field in AGENT_FIELDS:
        name = entry.get(field)
        if isinstance(name, str):
            low = name.strip().lower()
            if low in ("architect-review", "reviewer"):
                return "reviewer"
            if low in COST_ROLES:
                return low
    if branch and BRIEF_BRANCH.fullmatch(branch):
        return "builder"
    return UNKNOWN


def cost_reply(entry: Any) -> dict | None:
    """The usage fields of one assistant reply, or None for an entry that is no reply. Only the
    named fields are read (`.get` of a key): never the message's content, never a walk of the
    entry. A count that cannot be read is None (unknown), never 0."""
    if not isinstance(entry, dict) or entry.get("type") != "assistant":
        return None
    message = entry.get("message")
    if not isinstance(message, dict):
        return None
    mid = message.get("id")
    used = message.get("usage")
    if not isinstance(mid, str) or not mid:
        return None
    used = used if isinstance(used, dict) else {}
    model = message.get("model")
    session = entry.get("sessionId")
    branch = entry.get("gitBranch")
    branch = branch if isinstance(branch, str) and branch else None
    cwd = entry.get("cwd")
    return {
        "id": mid,
        "when": stamp(entry.get("timestamp") if isinstance(entry.get("timestamp"), str) else None),
        "cwd": cwd if isinstance(cwd, str) and cwd else None,
        "session": session if isinstance(session, str) and COST_ID.fullmatch(session) else None,
        "model": model if isinstance(model, str) and COST_ID.fullmatch(model) else UNKNOWN,
        "branch": branch,
        "role": cost_role(entry, branch),
        "tokens": {kind: cost_count(used, field) for kind, field in COST_KINDS},
    }


def cost_prices(root: Path) -> dict[str, dict[str, Decimal]]:
    """The optional `[cost] prices` table: a model to its price in USD per million tokens of each
    kind. A bad table or price is refused naming the setting, never the value."""
    try:
        table = config_source(root).get("cost", {})
    except (OSError, ValueError):
        raise CheckError("the [cost] table is refused (setting: cost)") from None
    prices = table.get("prices", {}) if isinstance(table, dict) else None
    if not isinstance(prices, dict):
        raise CheckError("the [cost] table is refused (setting: cost.prices)")
    out: dict[str, dict[str, Decimal]] = {}
    kinds = {kind for kind, _ in COST_KINDS}
    for model, row in prices.items():
        if not isinstance(row, dict) or not set(row) <= kinds:
            raise CheckError("the [cost] table is refused (setting: cost.prices)")
        out[model] = {}
        for kind, price in row.items():
            if type(price) not in (int, float) or not math.isfinite(price) or price < 0:
                raise CheckError(f"the [cost] table is refused (setting: cost.prices.{kind})")
            out[model][kind] = Decimal(str(price))
    return out


def clone_folders(root: Path) -> list[Path]:
    """The clone's own folder and each of its worktrees."""
    found = [root.resolve()]
    proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "-C", str(root), "worktree", "list", "--porcelain"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode == 0:
        for line in proc.stdout.splitlines():
            if line.startswith("worktree "):
                path = Path(line[len("worktree ") :]).resolve()
                if path not in found:
                    found.append(path)
    return found


def of_clone(cwd: str | None, folders: list[Path]) -> bool:
    if not cwd:
        return False
    try:
        path = Path(cwd).resolve()
    except (OSError, ValueError):
        return False
    return any(path == f or f in path.parents for f in folders)


def brief_of(reply: dict) -> str:
    match = BRIEF_BRANCH.fullmatch(reply["branch"] or "")
    if match is None and reply["cwd"]:
        match = BRIEF_FOLDER.search(Path(reply["cwd"]).name)
    return f"#{match.group(1)}" if match else UNKNOWN


def records_home(given: str | None) -> Path | None:
    if given:
        return Path(given)
    if os.environ.get("CLAUDE_CONFIG_DIR"):
        return Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects"
    if os.environ.get("HOME"):
        return Path(os.environ["HOME"]) / ".claude" / "projects"
    return None


def read_replies(
    home: Path | None, folders: list[Path], since: datetime
) -> tuple[list, int, int, int]:
    """(this clone's replies, each at its first entry, the replies of other folders, the lines that
    are not JSON, the record files or folders that could not be read) from the record files
    written at or after `since`. An unreadable file is counted, never passed over in silence."""
    replies: list[dict] = []
    seen: set[str] = set()
    others = broken = lost = 0
    try:
        files = sorted(home.rglob("*.jsonl")) if home and home.is_dir() else []
    except OSError:
        files, lost = [], 1
    for file in files:
        try:
            if datetime.fromtimestamp(file.stat().st_mtime, UTC) < since:
                continue
            text = file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            lost += 1
            continue
        for line in text.splitlines():
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
            except ValueError:
                broken += 1
                continue
            reply = cost_reply(entry)
            if reply is None or reply["id"] in seen:
                continue
            seen.add(reply["id"])
            if not of_clone(reply["cwd"], folders):
                others += 1
                continue
            reply["session"] = reply["session"] or file.stem
            replies.append(reply)
    return replies, others, broken, lost


def add_tokens(into: dict, tokens: dict) -> None:
    for kind, _ in COST_KINDS:
        value, have = tokens.get(kind), into.get(kind, 0)
        into[kind] = have + value if isinstance(value, int) and isinstance(have, int) else None


def total_of(tokens: dict) -> int | None:
    values = [tokens.get(kind) for kind, _ in COST_KINDS]
    known = [v for v in values if isinstance(v, int)]
    return sum(known) if len(known) == len(values) else None


def usd_of(model: str, tokens: dict, prices: dict) -> Decimal | None:
    row = prices.get(model)
    if row is None:
        return None
    usd = Decimal(0)
    for kind, _ in COST_KINDS:
        if tokens.get(kind) is None or (tokens[kind] and kind not in row):
            return None
        usd += Decimal(tokens[kind]) * row.get(kind, Decimal(0)) / Decimal(1_000_000)
    return usd


def shown(value: Any) -> str:
    if value is None:
        return UNKNOWN
    if isinstance(value, Decimal):
        return str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    return str(value)


def day_figures(day: date, replies: list[dict], prices: dict) -> dict:
    groups: dict[tuple, dict] = {}
    for r in replies:
        if r["when"] is None or r["when"].date() != day:
            continue
        key = (r["session"], r["role"], brief_of(r), r["model"])
        group: dict[str, Any] = groups.setdefault(
            key, {"replies": 0, "tokens": {}, "usd": Decimal(0)}
        )
        group["replies"] += 1
        add_tokens(group["tokens"], r["tokens"])
        if prices:
            usd = usd_of(r["model"], r["tokens"], prices)
            group["usd"] = None if usd is None or group["usd"] is None else group["usd"] + usd
    rows: list[dict] = []
    total: dict[str, Any] = {"replies": 0, "tokens": {}, "usd": Decimal(0) if prices else None}
    for key in sorted(groups):
        group = groups[key]
        row = dict(zip(("session", "role", "brief", "model"), key, strict=True))
        row |= {"replies": group["replies"], **{k: group["tokens"][k] for k, _ in COST_KINDS}}
        row["total"] = total_of(group["tokens"])
        row["usd"] = group["usd"] if prices else None
        rows.append(row)
        total["replies"] += group["replies"]
        add_tokens(total["tokens"], group["tokens"])
        if prices:
            total["usd"] = (
                None if row["usd"] is None or total["usd"] is None else total["usd"] + row["usd"]
            )
    return {"day": day.isoformat(), "rows": rows, "total": total, "priced": bool(prices)}


def ranked(rows: list[dict], key: str) -> str:
    """The top names by their total tokens, largest first; an unknown total sorts last."""
    sums: dict[str, int | None] = {}
    for row in rows:
        name, have = row[key], sums.get(row[key], 0)
        sums[name] = None if row["total"] is None or have is None else have + row["total"]

    def place(name: str) -> tuple[int, str]:
        value = sums[name]
        return (-value if value is not None else 1, name)

    order = sorted(sums, key=place)
    return ", ".join(f"{name} {shown(sums[name])}" for name in order[:COST_TOP])


def share_line(tokens: dict) -> str:
    inp, write, read = (tokens.get(k) for k in ("input", "cache_write", "cache_read"))
    if not (isinstance(inp, int) and isinstance(write, int) and isinstance(read, int)):
        return "Cache reads: unknown"
    if not inp + write + read:
        return "Cache reads: unknown"
    side = Decimal(inp + write + read)
    read_pc = tenths(Decimal(100) * read / side)
    fresh_pc = tenths(Decimal(100) * (inp + write) / side)
    return f"Cache reads: {read_pc}% of input-side tokens; fresh input {fresh_pc}%"


def render_day(figures: dict, others: int, broken: int, lost: int) -> str:
    total, rows, priced = figures["total"], figures["rows"], figures["priced"]
    out = [f"Spend {figures['day']} (UTC; local usage records of this clone, numbers only)", ""]
    if not rows:
        lacking = f"; {lost} record files could not be read" if lost else ""
        out.append(f"Total: unknown (no usage record of this clone{lacking})")
    else:
        head = ["session", "role", "brief", "model", "replies", *[k for k, _ in COST_KINDS]]
        head += ["total", "usd"]
        out.append("| " + " | ".join(head) + " |")
        out.append("|" + "---|" * len(head))
        for row in rows:
            cells = [shown(row[h]) for h in head[:-1]]
            cells.append(shown(row["usd"]) if priced else NONE)
            out.append("| " + " | ".join(cells) + " |")
        tokens = total["tokens"]
        parts = [f"replies {total['replies']}"]
        parts += [f"{k.replace('_', ' ')} {shown(tokens[k])}" for k, _ in COST_KINDS]
        parts.append(f"total {shown(total_of(tokens))}")
        line = "Total: " + ", ".join(parts)
        line += f", ~usd {shown(total['usd'])}" if priced else ""
        out += ["", line + (f" (at least: {lost} record files could not be read)" if lost else "")]
        if not priced:
            out.append(f"usd: not priced (setting: {PRICES_SETTING})")
        out.append(f"Top sessions: {ranked(rows, 'session')}")
        out.append(f"Top briefs: {ranked(rows, 'brief')}")
        out.append(share_line(tokens))
    skipped = f"Skipped: {others} replies of other folders, {broken} unreadable lines"
    out.append(f"{skipped}, {lost} unreadable files")
    return "\n".join(out) + "\n"


def saved_figures(figures: dict, lost: int) -> dict:
    def number(value: Any) -> Any:
        return float(shown(value)) if isinstance(value, Decimal) else value

    total = figures["total"]
    data_total = {"replies": total["replies"], **{k: total["tokens"].get(k) for k, _ in COST_KINDS}}
    data_total["total"] = total_of(total["tokens"])
    data_total["usd"] = number(total["usd"])
    rows = [{k: number(v) for k, v in row.items()} for row in figures["rows"]]
    return {"day": figures["day"], "total": data_total, "rows": rows, "unreadable_files": lost}


def cost_main(options: dict) -> int:
    root = repo_root()
    prices = cost_prices(root)
    last = options["day"] or datetime.now(UTC).date()
    days = [last - timedelta(days=n) for n in range(options["days"] - 1, -1, -1)]
    replies, others, broken, lost = read_replies(
        records_home(options["records"]), clone_folders(root), start_of(days[0])
    )
    texts = []
    for day in days:
        figures = day_figures(day, replies, prices)
        texts.append(render_day(figures, others, broken, lost))
        if options["save"]:
            target = root / COST_DIR / f"{figures['day']}.json"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(
                json.dumps(saved_figures(figures, lost), indent=2) + "\n", encoding="utf-8"
            )
            texts.append(f"saved {COST_DIR}/{figures['day']}.json\n")
    sys.stdout.write("\n".join(texts))
    return 0


# --- the sums of the `Report:` lines (brief #2020 answer 4, Q-2020-1 (a), ADR-0835) -----------

# The figure that ends a `Report:` first line: `<n>` alone, or `<n>` with its split by kind.
REPORT_FIGURE = re.compile(
    r"\bUsage: (\d+) tokens(?: \(input (\d+), cache write (\d+), cache read (\d+), "
    r"output (\d+)(?:, other (\d+))?\))?"
)
TYPED_NOT_SHOWN = re.compile(r"\bUsage: not shown(?! \()")  # usage.py always adds a class
SUM_KINDS = ("input", "cache_write", "cache_read", "output")
SUM_ROLES = "conductor, reviewer, steward: not read (their lines are not Report: lines)"


def report_lines(comments: Any, start: date | None) -> list[str]:
    """The first lines of the `Report:` comments, oldest first (of the week from `start`)."""
    found = first_lines(comments, "Report:") or []
    if start is not None:
        found = [
            c
            for c in found
            if (w := stamp(c.get("created_at")))
            and start_of(start) <= w
            and w < start_of(start + WEEK)
        ]
    return [str(c.get("body") or "").splitlines()[0] for c in found]


def report_figures(lines: list[str]) -> dict:
    """The reports, the reported figures and their sums; a kind is None (unknown) when one figure
    lacks the split, and `other` is counted in the total only."""
    out: dict[str, Any] = {"reports": len(lines), "reported": 0, "total": 0}
    out |= {kind: 0 for kind in SUM_KINDS}
    for line in lines:
        match = REPORT_FIGURE.search(line)
        if match is None:
            continue
        out["reported"] += 1
        out["total"] += int(match.group(1))
        for i, kind in enumerate(SUM_KINDS, start=2):
            have = out[kind]
            out[kind] = (
                None if match.group(i) is None or have is None else have + int(match.group(i))
            )
    return out


def sums_usd(figures: dict, row: dict | None) -> Decimal | None:
    """The money of reported figures at one `[cost.prices.<model>]` row; None when a figure lacks
    its split or the row lacks a price of a kind used, never 0 for a missing figure."""
    if row is None or any(figures[kind] is None for kind in SUM_KINDS):
        return None
    if figures["reported"] < figures["reports"] or figures.get("unread"):
        return None
    tokens = {kind: figures[kind] for kind in SUM_KINDS}
    return usd_of("row", tokens, {"row": row})


def coverage_line(src: Any, details: list[dict], start: date | None = None) -> str:
    """`usage reported: <k> of <n> reports` of the pull requests' `Report:` lines (answer 4), with
    `; typed <t>` the lines whose `Usage: not shown` has no class, which `usage.py` never prints
    (brief #2435 answer 3); with none the line is as before."""
    reports = reported = unread = typed = 0
    for detail in details:
        number = detail.get("number")
        comments = src.get(f"comments-{number}", f"repos/{{repo}}/issues/{number}/comments")
        if not isinstance(comments, list):
            unread += 1
            continue
        lines = report_lines(comments, start)
        figures = report_figures(lines)
        reports += figures["reports"]
        reported += figures["reported"]
        typed += sum(1 for line in lines if TYPED_NOT_SHOWN.search(line))
    lacking = f" ({unread} pull requests unread)" if unread else ""
    by_hand = f"; typed {typed}" if typed else ""
    return f"usage reported: {reported} of {reports} reports{by_hand}{lacking}"


def missing_of(figures: dict) -> str:
    """The not-reported count, and beside it the pull requests whose comments were unread (the
    fix list on 714b48e), so a sum is never printed as if complete."""
    unread = figures.get("unread", 0)
    lacking = f", {unread} pull requests unread" if unread else ""
    return f"{figures['reports'] - figures['reported']} not reported{lacking}"


def sum_total(figures: dict) -> str:
    return str(figures["total"]) if figures["reported"] else UNKNOWN


def report_sums(src: Any, root: Path, document: Any, start: date | None, model: str | None) -> str:
    """The text of `--report-sums`: per pull request, per brief and per role, tokens by kind and
    money where priced. It reads, writes and posts nothing else (Q-2020-1 (a))."""
    pulls = document.get("pull_requests") if isinstance(document, dict) else None
    if not isinstance(pulls, list):
        return "Report sums: unknown (the pull requests of the facts cannot be read)\n"
    prices = cost_prices(root)
    row = prices.get(model) if model else None
    priced = row is not None
    span = (
        "every Report: line"
        if start is None
        else f"week {start} to {start + WEEK - timedelta(days=1)}"
    )
    head = ["pull request", "brief", "reported", "not reported", *SUM_KINDS, "total", "usd"]
    out = [f"Report sums ({span}; the Report: lines of the facts' pull requests, numbers only)"]
    rows: list[list[str]] = []
    by_brief: dict[str, dict] = {}
    details: list[dict] = []
    total: dict = report_figures([])
    for record in pulls:
        number = record.get("number") if isinstance(record, dict) else None
        if not isinstance(number, int) or isinstance(number, bool):
            continue
        details.append({"number": number})
        brief = record.get("brief")
        name = f"#{brief}" if isinstance(brief, int) and not isinstance(brief, bool) else UNKNOWN
        comments = src.get(f"comments-{number}", f"repos/{{repo}}/issues/{number}/comments")
        if not isinstance(comments, list):
            rows.append([f"#{number}", name] + [UNKNOWN] * (len(head) - 2))
            for into in (by_brief.setdefault(name, report_figures([])), total):
                into["unread"] = into.get("unread", 0) + 1
            continue
        lines = report_lines(comments, start)
        if not lines:
            continue
        figures = report_figures(lines)
        usd = shown(sums_usd(figures, row)) if priced else NONE
        cells = [figures["reported"], figures["reports"] - figures["reported"]]
        cells += [shown(figures[k]) if figures["reported"] else UNKNOWN for k in SUM_KINDS]
        rows.append([f"#{number}", name, *map(str, cells), sum_total(figures), usd])
        for into in (by_brief.setdefault(name, report_figures([])), total):
            into["reports"] += figures["reports"]
            into["reported"] += figures["reported"]
            into["total"] += figures["total"]
            for kind in SUM_KINDS:
                have, add = into[kind], figures[kind]
                into[kind] = None if have is None or add is None else have + add
    out.append(coverage_line(src, details, start))
    out += ["", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    briefs = ", ".join(f"{b} {sum_total(f)} ({missing_of(f)})" for b, f in sorted(by_brief.items()))
    out += ["", f"By brief: {briefs or NONE}"]
    out.append(f"By role: builder {sum_total(total)} ({missing_of(total)}); {SUM_ROLES}")
    line = f"Total: reports {total['reports']}, reported {total['reported']}"
    line += f", total {sum_total(total)} ({missing_of(total)})"
    if priced:
        line += f", ~usd {shown(sums_usd(total, row))}"
    out.append(line)
    if priced:
        out.append("usd priced at [cost] prices for the named model")
    elif not prices:
        out.append(f"usd: not priced (setting: {PRICES_SETTING})")
    elif model:
        out.append(f"usd: not priced (setting: {PRICES_SETTING} has no row for the named model)")
    else:
        out.append("usd: not priced (option: --model)")
    return "\n".join(out) + "\n"


def sums_main(options: dict) -> int:
    try:
        document = json.loads(Path(options["sums"]).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise CheckError("the facts file is not readable JSON (path class: facts file)") from None
    src = ApiDir(Path(options["api"])) if options["api"] else Gh(options["repo"] or origin_repo())
    text = report_sums(src, repo_root(), document, options["after"], options["model"])
    sys.stdout.write(text)
    return 0


def parse_args(args: list[str]) -> dict | None:
    options: dict = {"today": None, "repo": None, "api": None, "issues": None, "mode": "body"}
    options |= {"usage": None, "before": None, "after": None, "sums": None, "model": None}
    options |= {"save": False, "to": None, "days": 7}
    options |= {"cost": False, "day": None, "records": None, "save_cost": False, "days_set": False}
    options |= {"signals": False, "saved": None, "reads": False, "draft": False}
    options["full"] = False
    i = 0
    while i < len(args):
        arg = args[i]
        if arg in ("--cost", "--save"):
            options["cost" if arg == "--cost" else "save_cost"] = True
            i += 1
            continue
        if arg == "--full":  # brief #2423: every column, whatever the body's length
            options["full"] = True
            i += 1
            continue
        if arg == "--reads":
            options["reads"] = True
            i += 1
            continue
        if arg in ("--day", "--records") and i + 1 < len(args):
            if arg == "--records":
                options["records"] = args[i + 1]
            elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args[i + 1]):
                return None
            else:
                try:
                    options["day"] = date.fromisoformat(args[i + 1])
                except ValueError:
                    return None
            i += 2
            continue
        if arg in ("--report-sums", "--model") and i + 1 < len(args):
            options["sums" if arg == "--report-sums" else "model"] = args[i + 1]
            i += 2
            continue
        if arg == "--save-checklist":
            options["save"] = True
            i += 1
            continue
        if arg in ("--signals", "--draft"):
            options[arg[2:]] = True
            i += 1
            continue
        if arg == "--saved" and i + 1 < len(args):
            options["saved"] = args[i + 1]
            i += 2
            continue
        if arg in ("--to", "--days") and i + 1 < len(args):
            if arg == "--to":
                options["to"] = args[i + 1]
            elif args[i + 1].isdigit() and int(args[i + 1]) >= 1:
                options["days"] = int(args[i + 1])
                options["days_set"] = True
            else:
                return None
            i += 2
            continue
        if arg in ("--usage-by-kind", "--before", "--after") and i + 1 < len(args):
            if arg != "--usage-by-kind" and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args[i + 1]):
                return None
            try:
                value = date.fromisoformat(args[i + 1]) if arg != "--usage-by-kind" else args[i + 1]
            except ValueError:
                return None
            options[arg[2:].split("-")[0]] = value
            i += 2
        elif arg in ("--today", "--repo", "--api-dir", "--issues") and i + 1 < len(args):
            value = args[i + 1]
            if arg == "--today":
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                    return None
                try:
                    options["today"] = date.fromisoformat(value)
                except ValueError:
                    return None
            else:
                options[{"--repo": "repo", "--api-dir": "api", "--issues": "issues"}[arg]] = value
            i += 2
        elif arg in ("--print-action", "--print-title", "--print-body") and not options.get(
            "mode_set"
        ):
            options["mode"] = arg[len("--print-") :]
            options["mode_set"] = True
            i += 1
        else:
            return None
    other = ("signals", "saved", "draft", "sums", "model", "usage", "cost", "save", "save_cost")
    if options["full"] and (options["mode"] != "body" or any(options[k] for k in other)):
        return None  # `--full` goes with the weekly body alone (brief #2423)
    if options["reads"] and not options["usage"]:  # `--reads` goes with `--usage-by-kind` alone
        return None
    if options["signals"] or options["saved"] or options["draft"]:
        return signals_options(options)
    if options["sums"] or options["model"]:
        return sums_options(options)
    if (options["before"] or options["after"]) and not options["usage"]:
        return None
    if options["usage"] and (options["issues"] or options["today"] or options.get("mode_set")):
        return None
    return cost_options(options)


def signals_options(options: dict) -> dict | None:
    """`--signals` goes with `--today`, `--days`, `--repo`, `--api-dir` and `--saved` alone."""
    other = options["usage"] or options["before"] or options["after"] or options["issues"]
    other = other or options.get("mode_set") or options["save"] or options["to"] or options["sums"]
    other = other or options["model"] or options["cost"] or options["day"] or options["records"]
    if not options["signals"] or other or options["save_cost"]:
        return None
    if options["draft"]:  # brief #2424: `--draft` goes with `--signals` alone
        draft_other = options["today"] or options["days_set"] or options["repo"]
        return None if draft_other or options["api"] or options["saved"] else options
    if not options["days_set"]:
        options["days"] = SIGNAL_DAYS
    return options


def draft_main(root: Path) -> int:
    """Brief #2424 answer 2: the missing rows as TOML to paste and finish; it writes nothing."""
    try:
        texts = signal_texts(root)
        if texts is None:
            print("signals: none declared (path class: config/)")
            return 0
        since, rows = signal_rows(*texts)
    except SignalRefused as exc:
        print(f"signals: refused (field: {exc})")
        return 1
    blocks = draft_blocks(root, since, rows)
    print("\n".join(blocks) if blocks else f"# signals: every decision since {since} has a row")
    return 0


def signals_main(options: dict) -> int:
    """Answer 3: the section alone, for the window of `--today`; it writes nothing."""
    root = repo_root()
    if options["draft"]:
        return draft_main(root)
    saved = None
    if options["saved"]:
        try:
            saved = json.loads(Path(options["saved"]).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise CheckError("the saved file is not readable JSON (option: --saved)") from None
        if not isinstance(saved, dict):
            raise CheckError("the saved file is not a JSON object (option: --saved)")
    src = ApiDir(Path(options["api"])) if options["api"] else Gh(options["repo"] or origin_repo())
    _, end = window(options["today"] or datetime.now(UTC).date())
    print("\n".join(signal_lines(root, src, end, options["days"], saved)))
    return 0


def sums_options(options: dict) -> dict | None:
    """`--report-sums` goes with `--after`, `--model`, `--repo` and `--api-dir` alone."""
    other = options["usage"] or options["before"] or options["issues"] or options["today"]
    other = other or options.get("mode_set") or options["save"] or options["to"]
    other = other or options["cost"] or options["day"] or options["records"]
    if not options["sums"] or other or options["save_cost"] or options["days_set"]:
        return None
    return options


def cost_options(options: dict) -> dict | None:
    """`--cost` goes with `--day`, `--days`, `--records` and `--save` alone, and they with it."""
    own = options["day"] or options["records"] or options["save_cost"]
    if not options["cost"]:
        return None if own else options
    other = options["usage"] or options["issues"] or options["today"] or options.get("mode_set")
    if other or options["save"] or options["to"] or options["repo"] or options["api"]:
        return None
    if not options["days_set"]:
        options["days"] = 1
    options["save"] = options.pop("save_cost")
    return options


def load_issues(path: str | None) -> list[dict]:
    if not path:
        return []
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise CheckError("--issues file is not readable JSON (path class: issues file)") from None
    if not isinstance(data, list):
        raise CheckError("--issues file is not a JSON list (path class: issues file)")
    return data


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    options = parse_args(list(sys.argv[1:] if argv is None else argv))
    if options is None:
        print(USAGE, file=sys.stderr)
        return 2
    if options["signals"]:
        return signals_main(options)
    if options["cost"]:
        return cost_main(options)
    if options["sums"]:
        return sums_main(options)
    if options["save"]:
        return save_main(options)
    if options["usage"]:
        return usage_main(options)
    today = options["today"] or datetime.now(UTC).date()
    start, _ = window(today)
    week = week_label(start)
    if options["mode"] == "title":
        print(f"agk metrics {week}")
        return 0
    issues = load_issues(options["issues"])
    if options["mode"] == "action":
        print(choose_action(issues, week))
        return 0
    root = repo_root()
    src = ApiDir(Path(options["api"])) if options["api"] else Gh(options["repo"] or origin_repo())
    person = solo_person(root)
    ctx = Context(
        src, root, test_dirs(root), verdict_authors(root), person, tuple(agent_apps(root))
    )
    body, incomplete = report(ctx, today, issues, full=options["full"])
    sys.stdout.write(body)
    # brief #2423 answer 4 and ADR-1010 decision 4: print the body, name the limit, exit 4;
    # `metrics.yml` still files that body when GitHub accepts it, then fails the job red (Q-2423-4)
    if len(body) > BODY_LIMIT:
        print(OVER_LIMIT, file=sys.stderr)
        return 4
    return 1 if incomplete else 0


if __name__ == "__main__":
    sys.exit(run(NAME, main))
