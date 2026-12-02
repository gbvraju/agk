"""A brief a merged pull request finished holds no other brief (brief #2309; REQ-041, ADR-0955).

GitHub's open-issue listing can lag a close by many minutes. A brief whose number is the
`route.closing_brief` of a merged pull request in the survey's own pull-request read is finished:
its take is not live, it is in neither `held` nor `opened`, it is not running in the free slots
and it is not offered. A merged `Brief: #n` without `Finishes:` keeps the `claim_hours` window.
The router's `finish_brief` removes `agk:taken` from the brief it closes. Invented data, functions
stubbed in process, no network.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "agk"))

import route  # noqa: E402
import session  # noqa: E402

REPO = "acme/widgets"
DONE, NEXT, OTHER = 2274, 2298, 2400


def iso(minutes: float) -> str:
    return (datetime.now(UTC) + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")


def brief(number: int, touches: str, taken: bool = False) -> dict:
    labels = [{"name": "agk-brief"}] + ([{"name": session.TAKEN_LABEL}] if taken else [])
    body = f"Sentence: an example.\nTouches: {touches}\nPriority: 1\n"
    return {"number": number, "title": f"Brief {number}", "body": body, "labels": labels}


def take(session_id: str, minutes: float, cid: int = 1) -> dict:
    day = iso(minutes)[:10]
    return {
        "id": cid,
        "user": {"login": "builder"},
        "created_at": iso(minutes),
        "body": f"taken: {session_id} {day}",
    }


def merged(number: int, lines: str, minutes: float) -> dict:
    return {"number": number, "state": "closed", "merged_at": iso(minutes), "body": lines}


FINISHING = f"Brief: #{DONE}\nFinishes: #{DONE}\nCloses #{DONE}\n"
BUILD_ONLY = f"Brief: #{DONE}\n"


@pytest.fixture
def world(monkeypatch):
    comments: dict[int, list] = {}

    def pages(endpoint: str):
        for number, said in comments.items():
            if endpoint == f"repos/{REPO}/issues/{number}/comments":
                return said
        return []

    monkeypatch.setattr(session, "pages", pages)
    monkeypatch.setattr(session, "brief_shape", lambda *a, **k: lambda *b, **c: [])
    return comments


def survey(prs: list, issues: list, walk=None, monkeypatch=None) -> session.Survey:
    if walk is not None:
        monkeypatch.setattr(session, "recent_pulls", lambda repo, hours: prs)
        return session.survey(ROOT, REPO, "me", issues=issues, walk=walk)
    return session.survey(ROOT, REPO, "me", issues=issues, prs_read=prs)


def two_briefs(world, prs: list) -> session.Survey:
    world[DONE] = [take("cb2274", -150)]
    world[NEXT] = []
    issues = [brief(DONE, "scripts/agk/steward.py", taken=True), brief(NEXT, "scripts/agk/steward.py")]
    return survey(prs, issues)


# --- answer 1: a finished brief holds nothing ----------------------------------------------------


def test_a_brief_finished_by_a_merged_pull_request_frees_its_overlapping_brief(world):
    """REQ-041"""
    found = two_briefs(world, [merged(2306, FINISHING, -30)])
    assert found.held == [] and found.opened == []
    nxt = next(b for b in found.free if b["number"] == NEXT)
    assert session.overlap(ROOT, found, nxt) is None
    assert DONE not in [b["number"] for b in found.free]  # closed already: never offered
    assert (DONE, "finished by #2306") in found.skipped


def test_a_merged_build_without_finishes_still_holds_for_claim_hours(world):
    """REQ-041"""
    found = two_briefs(world, [merged(2306, BUILD_ONLY, -30)])
    assert [n for n, _ in found.held] == [DONE]
    nxt = next(b for b in found.free if b["number"] == NEXT)
    assert session.overlap(ROOT, found, nxt) == f"overlaps the taken brief #{DONE}"


def test_the_take_of_a_finished_brief_is_not_live_but_a_newer_take_is():
    """REQ-041"""
    prs = [merged(2306, FINISHING, -30)]
    assert session.live_takes([take("cb2274", -150)], DONE, prs, 5) == []
    newer = session.live_takes([take("cb9", -10, cid=2)], DONE, prs, 5)
    assert [t[2] for t in newer] == ["cb9"]  # answer 5: a new take after a reopen holds again


def test_only_the_merge_with_finishes_ends_the_hold(world):
    """REQ-041"""
    prs = [merged(2300, BUILD_ONLY, -120), merged(2306, FINISHING, -30)]
    assert session.live_takes([take("cb2274", -150)], DONE, prs, 5) == []
    assert session.live_takes([take("cb2274", -150)], DONE, prs[:1], 5) != []


def test_an_open_pull_request_holds_a_reopened_brief_again(world):
    """REQ-041"""
    open_pr = {"number": 2310, "state": "open", "body": f"Brief: #{DONE}\n"}
    found = two_briefs(world, [merged(2306, FINISHING, -300), open_pr])
    assert [n for n, _ in found.opened] == [DONE]


# --- answer 6: every reader of a brief's hold ------------------------------------------------------


def test_every_reader_of_the_hold_frees_a_finished_still_listed_brief(world, monkeypatch):
    """REQ-041"""
    prs = [merged(2306, FINISHING, -30)]
    world[DONE] = [take("cb2274", -150)]
    world[NEXT] = []
    world[OTHER] = []
    issues = [
        brief(DONE, "scripts/agk/steward.py", taken=True),
        brief(NEXT, "scripts/agk/steward.py"),
        brief(OTHER, "docs/example.md"),
    ]
    holding = []
    plain = survey(prs, issues)  # session.py next, claim and ids
    if plain.held or plain.opened:
        holding.append("survey (next, claim, ids)")
    walk = session.Walk(key=lambda i: i["number"], want=2, hours=5)
    planned = survey(prs, issues, walk, monkeypatch)  # session.py plan and the conductor
    if planned.held or planned.opened:
        holding.append("survey with a walk (plan)")
    if planned.unread:  # one slot counted as running would leave a free brief unread
        holding.append("the free-slot count")
    if session.live_takes(world[DONE], DONE, prs, 5):
        holding.append("live_takes")
    assert holding == [], f"still held by: {holding}"


# --- answer 3: the settings keep their readers' refusals --------------------------------------------


@pytest.mark.parametrize("key", ["claim_hours", "max_builders"])
def test_a_bad_setting_is_refused_naming_the_setting_never_the_value(tmp_path, key):
    """REQ-041"""
    (tmp_path / "agk.toml").write_text(f"[flow]\n{key} = -7\n", encoding="utf-8")
    with pytest.raises(session.CheckError) as err:
        session.flow_int(tmp_path, key, 4, 5)
    assert key in str(err.value) and "-7" not in str(err.value)


# --- answer 2: the merge removes the mark ------------------------------------------------------------


@pytest.fixture
def router(monkeypatch):
    done: list[tuple] = []
    issue = {"number": DONE, "state": "open", "labels": [{"name": "agk-brief"}]}
    pr = {"number": 2306, "merged": True, "body": FINISHING, "merge_commit_sha": "f" * 40}

    def gh(endpoint: str):
        return pr if endpoint.endswith("/pulls/2306") else issue

    def write(endpoint: str, *extra: str, method: str, what: str = "") -> None:
        done.append((method, endpoint))
        if method == "DELETE" and issue.get("fail"):
            raise route.CheckError("rule 8: the label cannot be written")

    monkeypatch.setattr(route, "gh", gh)
    monkeypatch.setattr(route, "listing", lambda endpoint: [])
    monkeypatch.setattr(route, "write", write)
    return issue, done


TAKEN_PATH = f"repos/{REPO}/issues/{DONE}/labels/agk%3Ataken"


def test_the_close_removes_the_taken_label_after_the_close(router):
    """REQ-041"""
    issue, done = router
    issue["labels"].append({"name": "agk:taken"})
    assert route.finish_brief(REPO, 2306, dry=False) == DONE
    assert [m for m, _ in done] == ["POST", "PATCH", "DELETE"] and done[-1][1] == TAKEN_PATH


def test_a_dry_run_names_the_removal_and_writes_nothing(router, capsys):
    """REQ-041"""
    issue, done = router
    issue["labels"].append({"name": "agk:taken"})
    route.finish_brief(REPO, 2306, dry=True)
    assert done == [] and "agk:taken" in capsys.readouterr().out


def test_a_failed_removal_prints_one_note_and_the_close_stands(router, capsys):
    """REQ-041"""
    issue, done = router
    issue["labels"].append({"name": "agk:taken"})
    issue["fail"] = True
    assert route.finish_brief(REPO, 2306, dry=False) == DONE
    notes = [x for x in capsys.readouterr().out.splitlines() if x.startswith("note:")]
    assert len(notes) == 1 and "agk:taken" in notes[0]
    assert ("PATCH", f"repos/{REPO}/issues/{DONE}") in done


def test_a_brief_without_the_label_gets_no_delete(router):
    """REQ-041"""
    _, done = router
    route.finish_brief(REPO, 2306, dry=False)
    assert "DELETE" not in [m for m, _ in done]
