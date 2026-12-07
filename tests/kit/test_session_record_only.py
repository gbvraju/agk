"""A record-only take of one head (brief #2330, ADR-0964, amendment 297; REQ-041).

A pull request pushed by hand onto a finished brief (#2327's shape) gets a builder at once:
`claim --record-only --pr P` posts one `taken: <id> <day> record-only #P at <sha12>` on the brief,
skips the overlap judgement and the reservation, and `mine --pr P` accepts it for that head only.
A `gh` stub serves saved responses; git's https transport is off, so no test uses a network.
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime, timedelta

import pytest
from test_session import ISSUES, REPO, SHA, Stub, comment, iso, posts, session

pytestmark = pytest.mark.usefixtures("clock")

PULLS = f"repos/{REPO}/pulls"
SHORT = SHA[:12]
MOVED = "f" * 40
REFUSED = (
    "skip #5: record-only needs an open pull request of this brief with no record"
    " (option: --record-only)\n"
)


class Day:
    """The day of the pinned clock, read when formatted."""

    def __format__(self, spec: str) -> str:
        pinned = os.environ.get("AGK_TEST_NOW")
        return (datetime.fromisoformat(pinned) if pinned else datetime.now(UTC)).strftime(
            "%Y-%m-%d"
        )


DAY = Day()


@pytest.fixture
def stub(tmp_path):
    return Stub(tmp_path)


@pytest.fixture
def proj(repo, stub, monkeypatch):
    # No network: git refuses https, so the fetch of the notes ref fails at once.
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "protocol.https.allow")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "never")
    repo.git("remote", "add", "origin", f"https://github.com/{REPO}.git")
    repo.write("config/reviewers.yaml", "version: 1\nverdict_authors: [boss, second]\n")
    repo.write("agk.toml", 'execution = "local"\n')
    repo.commit({"a.txt": "1\n"})
    return repo


def pr(number: int = 20, brief_no: int | None = 5, state: str = "open", head: str = SHA) -> dict:
    body = "Advances: REQ-001\n" + (f"Brief: #{brief_no}\n" if brief_no else "")
    return {
        "number": number, "state": state, "body": body, "title": "t", "labels": [],
        "user": {"login": "owner"}, "created_at": iso(), "head": {"sha": head},
    }  # fmt: skip


def hand_pushed(stub: Stub, pull: dict | None = None, before: list | None = None) -> None:
    """#2327's shape: brief #5 finished long ago, pull request #20 pushed by hand onto it, and
    another brief's live take that overlaps it; the brief's comments before and after the take."""
    pull = pull or pr()
    stub.serve(f"{PULLS}/{pull['number']}", pull)
    done = {**pr(19), "state": "closed", "merged_at": iso(-timedelta(days=8))}
    done["body"] += "Finishes: #5\n"
    stub.serve(PULLS, [pull, done])
    old = comment(1, "b", f"taken: s-old {DAY}", iso(-timedelta(days=9)))
    before = [old] if before is None else before
    stub.serve(f"{ISSUES}/5/comments", before, nth=1)
    mine = comment(90, "me", f"taken: s-me {DAY} record-only #20 at {SHORT}")
    stub.serve(f"{ISSUES}/5/comments", [*before, mine], nth=2)
    stub.serve(f"{ISSUES}/7/comments", [comment(3, "c", f"taken: s-other {DAY}")])


def record_only(proj, stub, who: str = "s-me", *extra: str):
    return session(proj, stub, "claim", "--session", who, "--brief", "5", "--record-only",
                   "--pr", "20", *extra)  # fmt: skip


def mine(proj, stub, who: str, *target: str):
    return session(proj, stub, "mine", "--session", who, *target)


def test_req041_the_2327_shape_takes_record_only_and_mine_accepts_that_head(proj, stub):
    """REQ-041: answers 1, 2 and 8: one take comment, no label, no overlap read, no reservation."""
    hand_pushed(stub)
    out = record_only(proj, stub)
    assert (out.returncode, out.stdout) == (0, f"claimed #5 record-only #20 at {SHORT}\n")
    line = f"taken: s-me {DAY} record-only #20 at {SHORT}"
    sent = posts(stub)
    assert [(m, e) for m, e, _ in sent] == [("POST", f"{ISSUES}/5/comments")]
    assert sent[0][2][1].startswith(f"body={line}\n")  # the take, then the `Who:` line
    assert not [c for c in stub.calls() if c[1].startswith(ISSUES + "?")]  # no overlap survey
    stub.serve(f"{ISSUES}/5/comments", [comment(90, "me", sent[0][2][1][5:])])
    out = mine(proj, stub, "s-me", "--pr", "20")
    assert (out.returncode, out.stdout) == (0, f"mine (record only at {SHORT})\n")


@pytest.mark.parametrize(
    "pull",
    [pr(brief_no=6), pr(brief_no=None), pr(state="closed")],
    ids=["another-brief", "no-brief-line", "closed"],
)
def test_req041_a_pull_request_not_open_on_this_brief_is_refused(proj, stub, pull):
    """REQ-041: answer 1: the refusal names the option and posts nothing."""
    hand_pushed(stub, pull)
    out = record_only(proj, stub)
    assert (out.returncode, out.stdout) == (1, REFUSED) and posts(stub) == []


def test_req041_a_head_with_a_record_is_refused(proj, stub):
    """REQ-041: answer 1: the conductor's check can already read the head's record."""
    hand_pushed(stub)
    folder = proj.root / ".git" / "agk-evidence"
    folder.mkdir(parents=True)
    record = {"schema": 1, "head": SHA, "base": SHA, "tree_clean": True, "steps": [],
              "result": "passed"}  # fmt: skip
    (folder / f"{SHA}.json").write_text(json.dumps(record), encoding="utf-8")
    out = record_only(proj, stub)
    assert (out.returncode, out.stdout) == (1, REFUSED) and posts(stub) == []


@pytest.mark.parametrize("text", ["", 'execution = "hosted"\n', 'execution = "pool"\n'])
def test_req041_ci_execution_is_refused_naming_the_setting(proj, stub, text):
    """REQ-041: answer 5: CI is the evidence."""
    proj.write("agk.toml", text)
    hand_pushed(stub)
    out = record_only(proj, stub)
    assert (out.returncode, out.stdout) == (1, "skip #5: CI is the evidence (setting: execution)\n")
    assert posts(stub) == [] and stub.calls() == []


def test_req041_a_live_full_take_of_the_brief_is_refused(proj, stub):
    """REQ-041: answer 7: that builder records its own head."""
    hand_pushed(stub, before=[comment(2, "b", f"taken: s-other {DAY}")])
    out = record_only(proj, stub)
    assert (out.returncode, out.stdout) == (1, "skip #5: belongs to s-other\n")
    assert posts(stub) == []


def test_req041_an_older_record_only_take_of_the_head_wins(proj, stub):
    """REQ-041: answer 7: two sessions on one head, the oldest live take wins."""
    first = comment(
        2, "b", f"taken: s-other {DAY} record-only #20 at {SHORT}", iso(-timedelta(minutes=5))
    )
    hand_pushed(stub, before=[first])
    out = record_only(proj, stub)
    assert (out.returncode, out.stdout) == (1, "skip #5: belongs to s-other\n")
    assert posts(stub) == []


def test_req041_mine_stops_when_the_head_moves_and_for_the_brief_itself(proj, stub):
    """REQ-041: answer 2: only that head, only through the pull request."""
    take = comment(90, "me", f"taken: s-me {DAY} record-only #20 at {SHORT}")
    stub.serve(f"{PULLS}/20", pr(head=MOVED))
    stub.serve(PULLS, [pr(head=MOVED)])
    stub.serve(f"{ISSUES}/5/comments", [take])
    out = mine(proj, stub, "s-me", "--pr", "20")
    assert (out.returncode, out.stdout) == (1, "not mine: #5 has no live take\n")
    out = mine(proj, stub, "s-me", "--brief", "5")
    assert (out.returncode, out.stdout) == (1, "not mine: #5 has no live take\n")


def test_req041_a_lapsed_or_released_record_only_take_is_not_mine(proj, stub):
    """REQ-041: answer 3: it lapses as any take (`[flow] claim_hours`)."""
    stub.serve(f"{PULLS}/20", pr())
    stub.serve(PULLS, [pr()])
    old = comment(
        90, "me", f"taken: s-me {DAY} record-only #20 at {SHORT}", iso(-timedelta(hours=5))
    )
    stub.serve(f"{ISSUES}/5/comments", [old])
    assert mine(proj, stub, "s-me", "--pr", "20").stdout == "not mine: #5 has no live take\n"
    take = comment(91, "me", f"taken: s-me {DAY} record-only #20 at {SHORT}")
    stub.serve(f"{ISSUES}/5/comments", [take, comment(92, "me", "released: s-me")])
    assert mine(proj, stub, "s-me", "--pr", "20").stdout == "not mine: #5 has no live take\n"


def test_req041_push_check_refuses_a_new_commit_under_a_record_only_take(proj, stub):
    """REQ-041: answer 2: the take records its head and changes no file."""
    hand_pushed(stub)
    assert record_only(proj, stub).returncode == 0
    out = session(proj, stub, "push-check")
    assert out.returncode == 1
    assert (
        out.stdout == "refused: a record-only take pushes no new commit (option: --record-only)\n"
    )


@pytest.mark.parametrize(
    "args",
    [
        ["--record-only"],
        ["--pr", "20"],
        ["--record-only", "--pr", "20", "--build", "a"],
        ["--record-only", "--record-only", "--pr", "20"],
    ],
)
def test_req041_the_option_comes_with_one_pull_request_and_no_build(proj, stub, args):
    """REQ-041: answer 1: `--record-only` and `--pr` go together, never with `--build`."""
    out = session(proj, stub, "claim", "--session", "s-me", "--brief", "5", *args)
    assert out.returncode == 2 and stub.calls() == []
