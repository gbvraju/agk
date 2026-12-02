"""An owner ask keeps open only the Q ids it asks, never one it cites (brief #2303, ADR-0954; REQ-039).

`session.open_owner_items` reads an `Owner needed:` ask's open ids from its first line, its
`Maintainer answer: Q-<id>` closing lines and its body lines that begin with a Q id (the listed
questions of ADR-0815); a Q id inside a sentence is a citation and opens nothing, so the owner's
answer to the ask's own ids unparks it. The replay follows #2289 with invented logins and ids;
no network.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "agk"))

import route  # noqa: E402
import session  # noqa: E402
import steward_owner  # noqa: E402

NOW = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)
CONDUCTOR = "conductor-example"
OWNER = "owner-example"
LISTED = {CONDUCTOR}
ANSWERERS = {CONDUCTOR, OWNER}
PLAIN = {"minutes": 30, "rest": None, "offset": 0}
HEAD = "e" * 40


def at(cid: int, login: str, body: str, minutes: float) -> dict:
    when = (NOW - timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"id": cid, "user": {"login": login}, "body": body, "created_at": when}


def pull(labels: tuple = ()) -> dict:
    return {
        "number": 7,
        "user": {"login": "builder-example"},
        "created_at": "2026-12-02T01:00:00Z",
        "head": {"sha": HEAD},
        "labels": [{"name": n} for n in labels],
        "draft": False,
    }


def items(comments: list, left: dict | None = None) -> dict:
    return session.open_owner_items(pull(), comments, LISTED, ANSWERERS, left=left)


QUESTION = at(1, "builder-example", "Question: Q-7-4 for the maintainers: which budget?", 400)
CITING_ASK = at(
    2,
    CONDUCTOR,
    "Owner needed: Q-7-4, the word budget\nA (recommended): raise the limit\n"
    "Maintainer answer: Q-7-4 <your answer>\n\n"
    "The builder's reading is A, as with your answer on Q-5-3.\n",
    330,
)
PARKED_BY = at(3, CONDUCTOR, "Parked-by: wait Q-7-4", 270)
ANSWER = at(4, OWNER, "Maintainer answer: Q-7-4 B, cut the line", 220)


# --- answer 1 and 6: the replay of #2289 ---------------------------------------------------------


def test_2303_replay_2289_the_owner_answer_closes_an_ask_that_cites_an_earlier_id():
    """REQ-039: the cited Q-5-3 (answered elsewhere) no longer keeps the ask open."""
    left: dict = {}
    assert set(items([QUESTION, CITING_ASK], left)) == {"Q-7-4"}
    assert left == {"Q-7-4": (["Q-7-4"], [])}
    assert items([QUESTION, CITING_ASK, ANSWER]) == {}
    said = [QUESTION, CITING_ASK, PARKED_BY, ANSWER]
    parked = pull(labels=("agk:parked",))
    assert session.owner_step(parked, said, PLAIN, NOW, LISTED, ANSWERERS) == ("unpark", "Q-7-4")


def test_2303_a_closing_line_in_backticks_or_a_listed_question_opens_its_id():
    """REQ-039: answer 1: closing lines and ADR-0815's listed questions still open ids."""
    ask = at(2, CONDUCTOR, "Owner needed: one ruling\n\n`Maintainer answer: Q-7-6 <x>`\n", 300)
    left: dict = {}
    assert set(items([ask], left)) == {"owner-needed"} and left["owner-needed"][0] == ["Q-7-6"]
    listed = at(2, CONDUCTOR, "Owner needed: two\n\nQ-7-7: the home?\n- Q-7-8: the prefix?\n", 300)
    left = {}
    items([listed], left)
    assert left["owner-needed"][0] == ["Q-7-7", "Q-7-8"]


# --- answer 4: edge cases ------------------------------------------------------------------------


def test_2303_an_ask_with_two_closing_lines_stays_open_after_one_answer():
    """REQ-039: both ids stay open until each is answered; a cited id adds nothing."""
    ask = at(
        2,
        CONDUCTOR,
        "Owner needed: two rulings\nMaintainer answer: Q-7-1 <x>\nMaintainer answer: Q-7-2 <y>\n\n"
        "As on Q-5-3.\n",
        300,
    )
    one = at(3, OWNER, "Maintainer answer: Q-7-1 yes", 100)
    left: dict = {}
    assert set(items([ask, one], left)) == {"owner-needed"}
    assert left == {"owner-needed": (["Q-7-2"], [])}
    assert items([ask, one, at(4, OWNER, "Maintainer answer: Q-7-2 no", 50)]) == {}


def test_2303_a_cited_id_still_open_stays_open_through_its_own_question():
    """REQ-039: the ask closes on its own id; the cited open question keeps its own item."""
    said = [
        at(1, "builder-example", "Question: Q-7-9 for the maintainers: which name?", 400),
        at(2, CONDUCTOR, "Owner needed: one ruling\nMaintainer answer: Q-7-1 <x>\n\nSee Q-7-9.", 300),
        at(3, OWNER, "Maintainer answer: Q-7-1 yes", 100),
    ]
    assert set(items(said)) == {"Q-7-9"}


def test_2303_an_answer_to_a_cited_id_still_closes_an_ask_that_asks_no_id():
    """REQ-039: brief #1616 edge 5 (ADR-0685) holds: a citation closes, it never keeps open."""
    ask = at(2, CONDUCTOR, "Owner needed: one ruling\n\nSee Q-7-3 above.", 300)
    assert set(items([ask])) == {"owner-needed"}
    assert items([ask, at(3, OWNER, "Answer: Q-7-3 yes", 100)]) == {}
    ask = at(2, CONDUCTOR, "Owner needed: one ruling\nMaintainer answer: Q-7-1 <x>\n\nSee Q-7-3.", 300)
    assert set(items([ask, at(3, OWNER, "Answer: Q-7-3 yes", 100)])) == {"owner-needed"}


def test_2303_the_withdrawal_path_is_unchanged():
    """REQ-039: answer 6: brief #2137's withdrawal still closes a citing ask."""
    ask = at(2, CONDUCTOR, "Owner needed: one ruling\nMaintainer answer: Q-7-1 <x>\n\nAs Q-5-3.", 300)
    gone = at(3, CONDUCTOR, "Owner ask withdrawn: 2: the builder settled it", 100)
    withdrawn: dict = {}
    assert session.open_owner_items(pull(), [ask, gone], LISTED, ANSWERERS, withdrawn=withdrawn) == {}
    assert withdrawn == {"owner-needed": "3"}


# --- answer 5: the router and the steward read the same ids --------------------------------------


@pytest.mark.parametrize("caller", ["router", "steward"])
def test_2303_the_router_and_the_steward_unpark_a_citing_ask_on_the_answer(
    monkeypatch, tmp_path, caller
):
    """REQ-039: answer 5: `route.owner_unpark` and `steward_owner.park` over the #2289 replay."""
    parked = pull(labels=("agk:parked",))
    said = [QUESTION, CITING_ASK, PARKED_BY, ANSWER]
    writes: list = []
    monkeypatch.setattr(session, "owner_read", lambda repo, n: (parked, list(said)))
    monkeypatch.setattr(session, "owner_own", lambda *a, **k: False)
    monkeypatch.setattr(session, "owner_people", lambda root, pr: (LISTED, ANSWERERS))
    monkeypatch.setattr(session, "carried_check", lambda root: None)
    monkeypatch.setattr(session, "unpark_pull", lambda *a, **k: writes.append(a) or True)
    if caller == "router":
        said_line = route.owner_unpark("example/agk", 7, tmp_path)
    else:
        monkeypatch.setattr(steward_owner, "personal_table", lambda root: None)
        monkeypatch.setattr(steward_owner, "tell", lambda *a: [])
        monkeypatch.setattr(session, "repo_name", lambda root: "example/agk")
        monkeypatch.setattr(session, "gh", lambda path, *a, **k: parked)
        monkeypatch.setattr(session, "owner_wait_settings", lambda root: PLAIN)
        said_line = steward_owner.park(tmp_path, 7, None, NOW)[1][0]
    assert "unparked" in str(said_line), f"{caller} keeps #7 parked after the answer"
    assert writes and writes[0][:3] == ("example/agk", 7, "Q-7-4")
