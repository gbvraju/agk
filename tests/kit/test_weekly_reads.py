"""Tests of the weekly reader's reserve and the class of a failed read (brief #2421, ADR-1009).

`metrics.Gh` stops reading before the hourly allowance falls to `RESERVE`, re-reads `rate_limit`
every `RESERVE_EVERY` calls, reads an unreadable `rate_limit` as unlimited, and classes both forms
of `gh`'s 403 rate-limit line `rate-limited` with the endpoint's kind. A `gh` stub; no network.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import metrics as metrics_mod
import pytest


class Proc:
    def __init__(self, code: int, out: str = "", err: str = "") -> None:
        self.returncode, self.stdout, self.stderr = code, out, err


def limit(left: int) -> Proc:
    return Proc(0, json.dumps({"resources": {"core": {"remaining": left}}}))


class Stub:
    """`gh api --method GET <endpoint>`: answers `rate_limit` from `lefts` (in turn) and every other
    endpoint with `answer`; records each endpoint called."""

    def __init__(self, lefts: list[Proc], answer: Proc | None = None) -> None:
        self.lefts, self.answer, self.calls = list(lefts), answer or Proc(0, "{}"), []

    def __call__(self, args, **_):
        endpoint = args[-1]
        self.calls.append(endpoint)
        if endpoint == "rate_limit":
            return self.lefts.pop(0) if len(self.lefts) > 1 else self.lefts[0]
        return self.answer


@pytest.fixture
def stub(monkeypatch):
    def make(lefts: list[Proc], answer: Proc | None = None) -> Stub:
        s = Stub(lefts, answer)
        monkeypatch.setattr(metrics_mod.subprocess, "run", s)
        return s

    return make


def reads(gh: metrics_mod.Gh, count: int) -> list:
    return [gh.get(f"pull-{n}", f"repos/{{repo}}/pulls/{n}") for n in range(count)]


def test_the_reserve_stops_reads_and_classes_them_reserved(stub):
    """REQ-012 AC1: brief #2421 answer 2 (at or below the reserve no call is made; `reserved`)."""
    s = stub([limit(metrics_mod.RESERVE + 3)])
    gh = metrics_mod.Gh("example/repo")
    got = reads(gh, 6)
    assert got[:3] == [{}, {}, {}] and got[3:] == [None, None, None]
    assert [c for c in s.calls if c != "rate_limit"] == [
        f"repos/example/repo/pulls/{n}" for n in range(3)
    ]
    assert gh.why("pull-4") == "reserved other"
    assert gh.calls == 3 and gh.reserved_at == 3


def test_rate_limit_is_read_again_every_fifty_calls(stub):
    """REQ-012 AC1: brief #2421 answer 2 (`rate_limit` before the first call, then every 50)."""
    s = stub([limit(5000), limit(5000), limit(metrics_mod.RESERVE)])
    gh = metrics_mod.Gh("example/repo")
    got = reads(gh, 2 * metrics_mod.RESERVE_EVERY + 5)
    assert metrics_mod.RESERVE_EVERY == 50
    positions = [i for i, c in enumerate(s.calls) if c == "rate_limit"]
    assert positions == [0, 51, 102]  # before call 1, after 50 and after 100
    assert got.count(None) == 5 and gh.calls == 100
    assert (
        gh.reads_line()
        == f"reads: 100 made; reserved after 100 (rate_limit remaining {metrics_mod.RESERVE})"
    )


def test_an_unreadable_rate_limit_is_unlimited(stub):
    """REQ-012 AC1: brief #2421 answer 2 (a refused `rate_limit` never stops the reader)."""
    stub([Proc(1, "", "gh: Forbidden (HTTP 403)")])
    gh = metrics_mod.Gh("example/repo")
    assert None not in reads(gh, 60)
    assert gh.reads_line() is None


@pytest.mark.parametrize(
    ("err", "endpoint", "expected"),
    [
        (
            "gh: API rate limit exceeded for installation (HTTP 403)",
            "repos/{repo}/actions/jobs/7/logs",
            "rate-limited log",
        ),
        (
            "HTTP 403: API rate limit exceeded for installation ID 1.",
            "repos/{repo}/actions/jobs/7/logs",
            "rate-limited log",
        ),
        ("HTTP 429: Too Many Requests", "repos/{repo}/actions/runs/9/jobs", "rate-limited jobs"),
        (
            "HTTP 403: API rate limit exceeded",
            "repos/{repo}/actions/runs?head_sha=ab",
            "rate-limited runs",
        ),
        (
            "HTTP 403: API rate limit exceeded",
            "repos/{repo}/issues/5/comments",
            "rate-limited comments",
        ),
        (
            "HTTP 403: API rate limit exceeded",
            "repos/{repo}/pulls/5/commits",
            "rate-limited commits",
        ),
        ("HTTP 404: Not Found", "repos/{repo}/pulls/5", "refused other"),
        ("error connecting to api.github.com", "repos/{repo}/pulls/5", "failed other"),
    ],
)
def test_both_403_forms_are_rate_limited_with_the_endpoint_kind(stub, err, endpoint, expected):
    """REQ-012 AC1: brief #2421 answer 3 (`HTTP <nnn>:` at a line's start, and `(HTTP <nnn>)`)."""
    stub([limit(5000)], Proc(1, "", err))
    gh = metrics_mod.Gh("example/repo")
    assert gh.get("x", endpoint) is None
    assert gh.why("x") == expected


def test_the_reads_line_shows_only_when_the_reserve_stopped(stub):
    """REQ-012 AC1: brief #2421 answer 4 (one line before the note, else the body as before)."""
    stub([limit(5000)])
    gh = metrics_mod.Gh("example/repo")
    reads(gh, 3)
    assert gh.reads_line() is None
    plain = metrics_mod.render("2026-W49", date(2026, 11, 30), date(2026, 12, 6), [], 0, [])
    assert (
        metrics_mod.render("2026-W49", date(2026, 11, 30), date(2026, 12, 6), [], 0, [], (), None)
        == plain
    )
    line = "reads: 9 made; reserved after 9 (rate_limit remaining 300)"
    body = metrics_mod.render(
        "2026-W49", date(2026, 11, 30), date(2026, 12, 6), [], 0, [], (), line
    )
    lines = body.splitlines()
    assert lines[lines.index(metrics_mod.NOTE) - 2] == line
    assert body.replace(line + "\n", "") == plain


def test_the_section_budget_reads_the_same_remaining_figure(stub):
    """REQ-012 AC1: brief #2421 answer 2 (`Metered` reads the same figure; no call counted)."""
    s = stub([limit(1234)])
    gh = metrics_mod.Gh("example/repo")
    assert metrics_mod.hourly_room(gh) == 1234
    assert gh.calls == 0 and s.calls == ["rate_limit"]


ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("name", ["metrics", "product-report"])
def test_both_weekly_workflows_share_one_group(name):
    """REQ-012 AC1: brief #2421 answers 1 and 8 (one group, never cancelled; the proposal of
    ADR-0505 while it waits to be applied, the workflow once it is)."""
    proposal = ROOT / ".agk" / "workflow-proposals" / f"{name}.yml"
    path = proposal if proposal.is_file() else ROOT / ".github" / "workflows" / f"{name}.yml"
    text = path.read_text(encoding="utf-8")
    block = "\nconcurrency:\n  group: agk-weekly-reads\n  cancel-in-progress: false\n"
    assert text.count(block) == 1, path
    assert text.index(block) < text.index("\njobs:\n")
