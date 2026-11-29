"""A pull request does not merge while its brief holds a correction it has not applied.

Brief #2173 (ADR-0899, SPEC-0059 rule 7, REQ-066): `merge_cleared.py` reads the comments of the
brief that the body's `Brief: #n` names and holds when a `Correction:` by a listed verdict author,
newer than the brief's first `Started:` or `taken:` comment, is not named in the body's
`Corrections applied:` line; an unreadable thread holds. `prepush.py --body` makes the same
comparison before ready, reading the sidecar's file in personal mode. The reads are a recorded world
of invented comments; no network.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "agk"))

import merge_cleared  # noqa: E402
import prepush  # noqa: E402

REPO = "example/agk"
AUTHORS = ["@maintainer-example"]


def said(cid: int, who: str, text: str) -> dict:
    return {"id": cid, "user": {"login": who}, "body": text}


# The shape of brief #2153's thread: the correction came three minutes after the build started.
THREAD = [
    said(101, "maintainer-example", "Correction: answer 2 also covers the pilot (before)"),
    said(200, "maintainer-example", "Started: cb9001 2026-11-29 05:57 UTC by the conductor"),
    said(210, "builder-example", "taken: cb9001 2026-11-29"),
    said(300, "maintainer-example", "Correction: #9000 answer 2 caps the runs per model"),
    said(310, "someone-example", "Correction: not a listed author"),
]
BRIEFS = {9000: THREAD}
BODY = "Brief: #9000\nFinishes: #9000\n"
HOLD = "brief correction 300 not applied (SPEC-0059 rule 7)"


@pytest.fixture
def reads(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    seen: list[str] = []

    def shared_get(endpoint: str) -> object:
        seen.append(endpoint)
        number = int(endpoint.split("/issues/")[1].split("/")[0])
        return BRIEFS.get(number)  # None: GitHub did not answer

    monkeypatch.setattr(merge_cleared, "shared_get", shared_get)
    monkeypatch.setattr(merge_cleared.time, "sleep", lambda _s: None)
    return seen


def held(body: str) -> str | None:
    return merge_cleared.brief_correction_unmet(REPO, {"number": 9001, "body": body}, AUTHORS)


def test_req066_an_unapplied_brief_correction_holds_the_merge(reads, monkeypatch):
    """REQ-066: brief #2173 answer 2: #2153's thread with #2154's body holds; red on main."""
    pull = {
        "number": 9001,
        "body": BODY,
        "changed_files": 0,
        "commits": 0,
        "head": {"sha": "a" * 40},
        "draft": False,
        "mergeable_state": "clean",
        "labels": [],
    }
    monkeypatch.setattr(merge_cleared, "unapproved", lambda *a, **k: False)
    monkeypatch.setattr(merge_cleared, "approved_still_draft", lambda *a, **k: False)
    monkeypatch.setattr(merge_cleared, "outside_author", lambda *a, **k: False)
    real = merge_cleared.read_pages
    monkeypatch.setattr(
        merge_cleared,
        "read_pages",
        lambda endpoint, *a, **k: real(endpoint, *a, **k) if "/issues/" in endpoint else [],
    )
    with pytest.raises(merge_cleared.Held) as err:
        merge_cleared.hold_list(REPO, 9001, pull, [], [], [], authors=AUTHORS)
    assert str(err.value) == HOLD
    with pytest.raises(merge_cleared.Held) as err:  # --owner lifts only owner-only holds
        merge_cleared.hold_list(REPO, 9001, pull, [], [], [], lift=True, authors=AUTHORS)
    assert str(err.value) == HOLD


def test_req066_naming_the_correction_clears_it(reads):
    """REQ-066: brief #2173 answer 1: the body names the id it applied."""
    assert held(BODY + "Corrections applied: 300\n") is None
    assert reads == [f"repos/{REPO}/issues/9000/comments?per_page=100&page=1"]


def test_req066_older_and_unlisted_corrections_do_not_hold(reads):
    """REQ-066: answer 2: 101 is older than `Started:`; 310 is not by a listed author."""
    assert held(BODY) == HOLD
    assert held(BODY + "Corrections applied: 300\n") is None


def test_req066_a_brief_with_no_start_counts_every_correction(reads):
    """REQ-066: answer 4: with no `Started:` or `taken:` every correction on it counts."""
    BRIEFS[9002] = [THREAD[0]]
    try:
        assert held("Brief: #9002\n") == "brief correction 101 not applied (SPEC-0059 rule 7)"
    finally:
        del BRIEFS[9002]


def test_req066_an_unreadable_thread_holds(reads):
    """REQ-066: answer 2: GitHub cannot answer, so the merge is held (fail closed)."""
    assert held("Brief: #4040\n") == "the brief's comments cannot be read (SPEC-0059 rule 7)"


def test_req066_a_body_without_a_brief_reads_nothing(reads):
    """REQ-066: a body with no `Brief: #n` line is unchanged."""
    assert held("Brief: none (spec)\n") is None
    assert reads == []


def test_req066_prepush_names_the_missing_correction_in_personal_mode(tmp_path, monkeypatch):
    """REQ-066: answer 3 and 4: in personal mode the sidecar's file is read, no GitHub call."""
    (tmp_path / "forge").mkdir()
    (tmp_path / "forge" / "comments-9000.json").write_text(json.dumps(THREAD), encoding="utf-8")
    monkeypatch.setattr(prepush, "personal_table", lambda _root: {"forge": "files"})
    monkeypatch.setattr(prepush, "verdict_authors", lambda _root: AUTHORS)
    monkeypatch.setattr(prepush, "github_comments", pytest.fail)
    assert prepush.brief_correction(tmp_path, BODY) == (
        "prepush: a brief correction 300 is not named in Corrections applied:"
    )
    assert prepush.brief_correction(tmp_path, BODY + "Corrections applied: 300\n") is None


def test_req066_prepush_reads_the_brief_thread_in_github_mode(tmp_path, monkeypatch):
    """REQ-066: answer 3: in GitHub and local mode the same thread is read with GETs."""
    monkeypatch.setattr(prepush, "personal_table", lambda _root: None)
    monkeypatch.setattr(prepush, "verdict_authors", lambda _root: AUTHORS)
    monkeypatch.setattr(prepush, "github_comments", lambda _root, n: BRIEFS.get(n))
    assert prepush.brief_correction(tmp_path, BODY) == (
        "prepush: a brief correction 300 is not named in Corrections applied:"
    )
    assert prepush.brief_correction(tmp_path, "Brief: #4040\n") == (
        "prepush: the brief's comments cannot be read (setting: Brief:)"
    )
