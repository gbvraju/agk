"""A builder that hands over blocked with no pull request holds no `Touches:` overlap (brief #2337).

REQ-057; ADR-0968, amendment 298 (SPEC-0034 rule 3). A brief whose only live take is followed, on
the brief, by its account's `Report: none handing over: blocked: <what>` and by no newer take still
holds its brief but not its `Touches:`: a brief that shares a file with it is claimed at once, and
`next` and `plan` start it. A restart of the same session posts a new take through the overlap gate
and is no rival of its own blocked take. Every other shape holds as today. Invented data; a `gh`
stub serves saved JSON copies of the GitHub responses; no network."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from test_session import ISSUES, REPO, Stub, claim_posts, comment, iso, listing, posts, session
from test_session_flow import DAY, PULLS, brief, pr
from test_session_plan import data, free

pytestmark = pytest.mark.usefixtures("clock")

FILE = "docs/adr/0001-example.md"
SHA = "a" * 40
WAIT = f"skip #6: waits for #5 (both touch {FILE})"
BLOCKED = "Report: none handing over: blocked: the record for example.com is not on main"
OTHER, OURS = "aaaaaaaaaaaa", "bbbbbbbbbbbb"


@pytest.fixture
def stub(tmp_path):
    return Stub(tmp_path)


@pytest.fixture
def proj(repo, stub):
    repo.git("remote", "add", "origin", f"https://github.com/{REPO}.git")
    repo.write("config/reviewers.yaml", "version: 1\nverdict_authors: [boss, second]\n")
    listing(stub, [issue(5, f"{FILE}, a/x.py"), issue(6, f"{FILE}, b/y.py")])
    stub.serve(PULLS, [])
    return repo


def issue(number: int, touches: str) -> dict:
    return {"number": number, "title": f"t{number}", "body": brief(touches)}


def ago(minutes: int) -> str:
    return iso(timedelta(minutes=-minutes))


def take(cid: int, login: str, name: str, minutes: int, mark: str = "") -> dict:
    run = f" run {mark}" if mark else ""
    return comment(cid, login, f"taken: {name} {DAY}{run}", ago(minutes))


def report(cid: int, login: str, minutes: int, text: str = BLOCKED) -> dict:
    return comment(cid, login, f"{text}\n\nWho: example builder", ago(minutes))


def on(stub: Stub, number: int, *comments: dict) -> None:
    stub.serve(f"{ISSUES}/{number}/comments", list(comments))


def claim(proj, stub, number: int = 6, name: str = "s-me"):
    return session(proj, stub, "claim", "--session", name, "--brief", str(number))


def look(proj, stub, name: str = "s-me"):
    return session(proj, stub, "next", "--session", name)


def keep(proj, mark: str, number: int = 5) -> None:
    path = Path(proj.root) / ".git" / "agk" / f"run-{number}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(mark + "\n", encoding="utf-8")


# --- answers 1 and 2: a blocked take holds no overlap, but holds its brief ------------------------


def test_a_brief_waiting_on_a_blocked_take_is_claimed_at_once(proj, stub):
    """REQ-057: the #2319 and #2327 shape: brief 5 taken by s-other, who handed over blocked with
    no pull request; brief 6 shares a file and is claimed, shown by `next` and started by `plan`."""
    on(stub, 5, take(1, "x", "s-other", 20), report(2, "x", 19))
    free(stub, 6)
    shown = look(proj, stub)
    assert WAIT not in shown.stdout and "brief #6" in shown.stdout, shown.stdout + shown.stderr
    assert "skip #5: taken by s-other" in shown.stdout
    got = data(proj, stub)
    assert 6 in [s["brief"] for s in got["start"]] and got["waits"] == [], got
    out = claim(proj, stub)
    assert out.returncode == 0 and out.stdout.strip() == "claimed #6", out.stdout + out.stderr
    assert [p[1] for p in claim_posts(stub)] == [f"{ISSUES}/6/comments"]


def test_the_blocked_brief_stays_taken_for_another_session(proj, stub):
    """REQ-057 answer 2 (Q-2337-3): the blocked brief is not offered, and another session's claim
    of it prints `taken by <holder>` and posts nothing: the blocked take keeps the brief."""
    on(stub, 5, take(1, "x", "s-other", 20), report(2, "x", 19))
    free(stub, 6)
    shown = look(proj, stub)
    assert "skip #5: taken by s-other" in shown.stdout
    out = claim(proj, stub, 5)
    assert out.returncode == 1, out.stdout + out.stderr
    assert out.stdout.strip() == "skip #5: taken by s-other"
    assert posts(stub) == []


# --- answer 3: the restart re-judges ------------------------------------------------------------


def test_the_restarted_session_retakes_through_the_gate(proj, stub):
    """REQ-057 answer 3: the same session name, restarted from another run inside `[flow]
    silent_minutes`, posts a new take with `retakes`: its blocked take is no rival in `twice`."""
    keep(proj, OURS)
    on(stub, 5, take(1, "me", "s-me", 5, OTHER), report(2, "me", 4))
    free(stub, 6)
    out = claim(proj, stub, 5)
    assert out.returncode == 0 and out.stdout.strip() == "claimed #5", out.stdout + out.stderr
    bodies = [p[2][-1] for p in claim_posts(stub)]
    assert len(bodies) == 1 and bodies[0].startswith(f"body=taken: s-me {DAY}"), bodies
    assert " retakes" in bodies[0]


def test_the_restart_is_refused_while_the_brief_it_waits_on_is_taken(proj, stub):
    """REQ-057 answer 3: the new take is judged afresh, so a live take of the overlapping brief 6
    refuses the restart of brief 5, posting nothing."""
    on(stub, 5, take(1, "me", "s-me", 20), report(2, "me", 19))
    on(stub, 6, take(3, "x", "s-other", 10))
    out = claim(proj, stub, 5)
    assert out.returncode == 1, out.stdout + out.stderr
    assert out.stdout.strip() == f"skip #5: waits for #6 (both touch {FILE})"
    assert posts(stub) == []


# --- answers 4 and 7: every other shape holds as today ------------------------------------------

HOLDS = {
    "six hours": [
        take(1, "x", "s-other", 20),
        report(2, "x", 19, "Report: none handing over: six hours"),
    ],
    "done": [take(1, "x", "s-other", 20), report(2, "x", 19, "Report: none handing over: done")],
    "to a session": [
        take(1, "x", "s-other", 20),
        report(2, "x", 19, "Report: none handing over: to s-third"),
    ],
    "a Report on a head": [
        take(1, "x", "s-other", 20),
        report(2, "x", 19, f"Report: {SHA[:12]} handing over: blocked: example"),
    ],
    "an older Report": [report(1, "x", 30), take(2, "x", "s-other", 20)],
    "another account": [take(1, "x", "s-other", 20), report(2, "y", 19)],
    "two live takes": [
        take(1, "x", "s-other", 20),
        take(2, "y", "s-third", 19),
        report(3, "x", 18),
    ],
    "a take after a released one": [
        take(1, "x", "s-other", 30),
        report(2, "x", 29),
        take(3, "x", "s-other", 20),
    ],
}


@pytest.mark.parametrize("shape", sorted(HOLDS))
def test_other_shapes_hold_the_overlap_as_today(proj, stub, shape):
    """REQ-057 answers 4 and 7: other reasons, a head, an older Report, another account and two
    live takes all keep the overlap; the claim of brief 6 waits and posts nothing."""
    on(stub, 5, *HOLDS[shape])
    free(stub, 6)
    out = claim(proj, stub)
    assert out.returncode == 1 and out.stdout.strip() == WAIT, out.stdout + out.stderr
    assert posts(stub) == []


def test_an_open_pull_request_still_holds_whatever_its_report_says(proj, stub):
    """REQ-057 answer 4: an open pull request of brief 5 keeps its brief's `Touches:` (brief
    #2238), even after a blocked Report."""
    stub.serve(PULLS, [pr(20, 5)])
    stub.serve(f"repos/{REPO}/pulls/20/files", [{"filename": "a/x.py", "status": "modified"}])
    on(stub, 5, take(1, "x", "s-other", 20), report(2, "x", 19))
    free(stub, 6)
    out = claim(proj, stub)
    assert out.returncode == 1 and out.stdout.strip() == WAIT, out.stdout + out.stderr
    assert posts(stub) == []


def test_unit_reading_of_a_blocked_take():
    """REQ-057 answer 1: the reading itself, on comments alone."""
    import session

    stopped = [take(1, "x", "s-other", 20), report(2, "x", 19)]
    live = session.live_takes(stopped, 5, [], 4)
    assert session.blocked_take(stopped, live)
    retaken = [*stopped, take(3, "x", "s-other", 1)]
    assert not session.blocked_take(retaken, session.live_takes(retaken, 5, [], 4))
    assert set(session.stopped_takes(retaken)) == {1}
