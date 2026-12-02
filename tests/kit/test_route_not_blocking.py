"""A not-blocking question no longer labels its cleared pull request as an owner ask (brief #2286).

ADR-0948, REQ-039. A `Question: Q-... for the maintainers (not blocking): ...` that the newest
trusted verdict on the head calls `does not block` on its `Answers:` line (`session.
agreed_not_blocking`, brief #1784) gives no `agk:question`; the owner wait still lists it as
`nb:<Q-id>`. The measured case is #2284 of 2026-12-02: cleared at 4f160dcb with `Answers: Q-2280-3
does not block`, labelled `agk:question` from 03:47Z until the owner answered at 04:29Z.
Saved facts and a fake `gh` only; invented data, no network.
"""

from __future__ import annotations

import sys
from pathlib import Path

from test_route import HEAD, OLD, facts

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))

import route  # noqa: E402
import session  # noqa: E402

PUSHED = {"commit": {"committer": {"date": "2026-12-02T00:31:00Z"}}}
NB = "Question: Q-1-3 for the maintainers (not blocking): should a later build copy the icons?"
PLAIN = "Question: Q-1-3 for the maintainers: should a later build copy the icons?"


def at(cid: int, login: str, body: str, minute: int) -> dict:
    return {"id": cid, "user": {"login": login}, "body": body,
            "created_at": f"2026-12-02T03:{minute:02d}:00Z"}  # fmt: skip


def verdict(sha: str = HEAD, answers: str = "Answers: Q-1-3 does not block: a later build") -> dict:
    return at(9, "boss", f"Verdict: cleared {sha}\n\nReviewed.\n\n{answers}\n", 4)


def cleared_nb(**extra) -> dict:
    """The fixture of answer 6: a cleared head and one agreed not-blocking question."""
    comments = [at(8, "builder", NB, 2), verdict(), *extra.pop("more", [])]
    return facts(comments=comments, commit=PUSHED, **extra)


def test_2286_7a_an_agreed_not_blocking_question_gives_no_question_label():
    """REQ-039: brief #2286 answers 1 and 7: the cleared head merges, no `agk:question`."""
    assert route.owner_ask(cleared_nb(), cleared_nb()["comments"], ["boss"]) is None
    assert route.decide(cleared_nb()) == "agk:merge-ready"


def test_2286_7b_without_the_answers_agreement_it_stays_a_question():
    """REQ-039: brief #2286 answers 2 and 7: no agreement, or an unreadable verdict, fails closed."""
    for answers in ("Answers: none", "Notes: Q-1-3 does not block"):
        f = facts(comments=[at(8, "builder", NB, 2), verdict(answers=answers)], commit=PUSHED)
        assert route.decide(f) == "agk:question", answers
    unreadable = at(9, "boss", "Verdict: cleared\nAnswers: Q-1-3 does not block", 4)
    f = facts(comments=[at(8, "builder", NB, 2), unreadable], commit=PUSHED)
    assert route.decide(f) == "agk:question"


def test_2286_7c_a_plain_question_beside_it_keeps_the_label():
    """REQ-039: brief #2286 answer 5: one plain question beside a not-blocking one."""
    plain = at(10, "builder", "Question: Q-1-4 for the maintainers: may I edit it?", 5)
    assert route.decide(cleared_nb(more=[plain])) == "agk:question"


def test_2286_7c_a_later_plain_repost_wins():
    """REQ-039: brief #2286 answer 5: the newest first line of the id decides the form."""
    again = at(10, "builder", PLAIN, 5)
    assert route.decide(cleared_nb(more=[again])) == "agk:question"
    back = at(11, "builder", NB, 6)
    assert route.decide(cleared_nb(more=[again, back])) == "agk:merge-ready"


def test_2286_7d_a_verdict_on_an_older_head_does_not_agree():
    """REQ-039: brief #2286 answer 5: a push after the verdict lapses the agreement."""
    f = facts(comments=[at(8, "builder", NB, 2), verdict(sha=OLD)], commit=PUSHED)
    assert route.owner_ask(f, f["comments"], ["boss"]) == "agk:question"
    carried = {"carried": lambda old, head: old == OLD and head == HEAD}
    f = facts(comments=[at(8, "builder", NB, 2), verdict(sha=OLD)], commit=PUSHED, **carried)
    assert route.owner_ask(f, f["comments"], ["boss"]) is None


def test_2286_answer_5_an_open_owner_needed_keeps_the_label():
    """REQ-039: brief #2286 answer 5: an open `Owner needed:` whatever the questions say."""
    asked = at(7, "boss", "Owner needed: a size ruling on this pull request", 1)
    f = facts(comments=[asked, at(8, "builder", NB, 2), verdict()], commit=PUSHED)
    assert route.decide(f) == "agk:question"


def test_2286_6_every_reader_of_the_owner_state_agrees(tmp_path, monkeypatch, capsys):
    """REQ-039: brief #2286 answers 6 and 7: the router's label, merge_cleared's holds and
    `session.py ask-lines` over one fixture; a reader that treats it as an owner ask fails here."""
    from test_merge_cleared_owner_ask import bare, merge_cleared_run, pull, toml
    from test_merge_cleared_verdict import ON

    label = route.decide(cleared_nb())
    assert label != "agk:question", "route.py: the label still reads it as an owner ask"
    proc, _ = merge_cleared_run(tmp_path, toml(ON), [bare()], pull=pull(labels=[{"name": label}]))
    assert "owner ask (rule 5)" not in proc.stdout, "merge_cleared.py still holds on it"
    pr = {"number": 7, "head": {"sha": HEAD}, "user": {"login": "builder"}, "labels": []}
    monkeypatch.setattr(session, "personal_table", lambda root: None)
    monkeypatch.setattr(session, "repo_name", lambda root: "example/repo")
    monkeypatch.setattr(session, "owner_read", lambda repo, n: (pr, cleared_nb()["comments"]))
    monkeypatch.setattr(session, "owner_people", lambda root, p: ({"boss"}, {"boss", "maintainer"}))
    assert session.ask_lines(tmp_path, 7) == 0
    assert capsys.readouterr().out.startswith("nb:Q-1-3: "), "ask-lines no longer lists it"
