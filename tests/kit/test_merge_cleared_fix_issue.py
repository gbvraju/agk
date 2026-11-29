"""merge_cleared.py holds a pull request whose `Fixes-failure:` line names no open found-bug issue.

Brief #2162 answer 2 (ADR-0895, SPEC-0046 rule 7, REQ-053): before a merge the command reads the
issue a `Fixes-failure: #n` line names, with one GET; a pull request, an issue without the
`found-bug` label, a closed issue or one GitHub cannot answer holds the merge. The reads are a
recorded world of invented issues; no network.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "agk"))

import merge_cleared  # noqa: E402

REPO = "example/agk"
BUG = [{"name": "found-bug"}]
ISSUES = {
    2155: {"number": 2155, "state": "open", "labels": BUG},
    2157: {"number": 2157, "state": "open", "labels": [{"name": "agk-brief"}]},
    2159: {"number": 2159, "state": "open", "labels": BUG, "pull_request": {"url": "x"}},
    2156: {"number": 2156, "state": "closed", "labels": BUG},
    2123: {"number": 2123, "state": "open", "title": "The default branch is red"},
}
HOLD = "Fixes-failure names no open found-bug issue (rule 7)"


@pytest.fixture
def reads(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    seen: list[str] = []

    def shared_get(endpoint: str) -> object:
        seen.append(endpoint)
        return ISSUES.get(int(endpoint.rsplit("/", 1)[1]))  # None: GitHub did not answer

    monkeypatch.setattr(merge_cleared, "shared_get", shared_get)
    monkeypatch.setattr(merge_cleared.time, "sleep", lambda _s: None)
    return seen


def held(body: str) -> bool:
    return merge_cleared.fix_issue_unmet(REPO, {"number": 2160, "body": body})


def test_req053_a_body_without_a_fix_line_reads_nothing(reads):
    """REQ-053: brief #2162 answer 5: a body with no `Fixes-failure:` is unchanged."""
    assert held("Brief: #2157\nNo `Fixes-failure: #2157` line here.\n") is False
    assert reads == []


def test_req053_an_open_found_bug_issue_does_not_hold(reads):
    """REQ-053: brief #2162 answer 2: the issue is an open `found-bug` issue."""
    assert held("Brief: #2157\nFixes-failure: #2155\n") is False
    assert reads == [f"repos/{REPO}/issues/2155"]


@pytest.mark.parametrize("number", [2157, 2159, 2156])
def test_req053_a_brief_a_pull_request_or_a_closed_issue_holds(reads, number):
    """REQ-053: brief #2162 answers 2 and 5: no label, a pull request, closed by hand."""
    assert held(f"Brief: #2157\nFixes-failure: #{number}\n") is True


def test_req053_a_red_fix_naming_the_open_red_branch_issue_does_not_hold(reads):
    """REQ-053: fix list item 1 on #2165: #2125's lines name the open red-branch issue, which is
    its brief and its failure issue; the red-branch path of `red_fix` (brief #610) still merges."""
    assert held("Brief: #2123\nFinishes: #2123\nFixes-failure: #2123\n") is False
    ISSUES[2123]["state"] = "closed"
    try:
        assert held("Brief: #2123\nFixes-failure: #2123\n") is True
    finally:
        ISSUES[2123]["state"] = "open"


def test_req053_an_unreadable_issue_holds(reads):
    """REQ-053: brief #2162 answer 2: GitHub cannot answer, so the merge is held (fail closed)."""
    assert held("Fixes-failure: #4040\n") is True


def test_req053_the_hold_is_a_merge_hold_of_rule_5(reads, monkeypatch):
    """REQ-053: brief #2162 answer 2: `hold_list` raises the hold with its line."""
    pull = {
        "number": 2160,
        "body": "Brief: #2157\nFixes-failure: #2157\n",
        "changed_files": 0,
        "commits": 0,
        "head": {"sha": "a" * 40},
        "draft": False,
        "mergeable_state": "clean",
        "labels": [],
    }
    monkeypatch.setattr(merge_cleared, "read_pages", lambda *a, **k: [])
    monkeypatch.setattr(merge_cleared, "unapproved", lambda *a, **k: False)
    monkeypatch.setattr(merge_cleared, "approved_still_draft", lambda *a, **k: False)
    monkeypatch.setattr(merge_cleared, "outside_author", lambda *a, **k: False)
    with pytest.raises(merge_cleared.Held) as err:
        merge_cleared.hold_list(REPO, 2160, pull, [], [], [])
    assert str(err.value) == HOLD
