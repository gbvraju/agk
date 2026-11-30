"""One builder name starts once: a second run of the same name stops at its claim (brief #2239).

REQ-057; ADR-0922. Each take names its run with a mark kept under the clone's git folder; a live
take of the same session and build whose mark differs, younger than `[flow] silent_minutes`,
refuses the claim with `skip #<N>: started twice: ...` and posts nothing. A `gh` stub serves saved
JSON copies of the GitHub responses; no network."""

from __future__ import annotations

import re
from datetime import timedelta
from pathlib import Path

import pytest
from test_session import ISSUES, REPO, Stub, comment, iso, listing, session
from test_session_flow import DAY, PULLS, brief
from test_session_plan import free

pytestmark = pytest.mark.usefixtures("clock")

ROOT = Path(__file__).resolve().parents[2]
OTHER = "aaaaaaaaaaaa"  # the mark of another run of the same name
OURS = "bbbbbbbbbbbb"
TWICE = (
    "skip #6: started twice: s-me already holds this brief from another run "
    "(setting: [flow] silent_minutes)"
)
MARKED = re.compile(r"body=taken: s-me \d{4}-\d{2}-\d{2}(?: build \(\w+\))? run ([0-9a-f]{12})")


@pytest.fixture
def stub(tmp_path):
    return Stub(tmp_path)


@pytest.fixture
def proj(repo, stub):
    repo.git("remote", "add", "origin", f"https://github.com/{REPO}.git")
    repo.write("config/reviewers.yaml", "version: 1\nverdict_authors: [boss, second]\n")
    listing(stub, [{"number": 6, "title": "t6", "body": brief("a/x.py")}])
    stub.serve(PULLS, [])
    return repo


def posts(stub) -> list[list]:
    """Every post with its run mark (the shared `posts` leaves the random mark out)."""
    return [call for call in stub.calls() if call[0] == "POST"]


def claim_posts(stub) -> list[list]:
    return [c for c in posts(stub) if "labels[]=agk:taken" not in c[2]]


def claim(proj, stub, build: str | None = None):
    extra = ("--build", build) if build else ()
    return session(proj, stub, "claim", "--session", "s-me", "--brief", "6", *extra)


def mark_file(proj, build: str | None = None) -> Path:
    return proj.root / ".git" / "agk" / ("run-6" + (f"-{build}" if build else ""))


def keep(proj, mark: str, build: str | None = None) -> None:
    path = mark_file(proj, build)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(mark + "\n", encoding="utf-8")


def held(stub, mark: str | None, minutes: int = 5, build: str | None = None) -> None:
    part = f" build ({build})" if build else ""
    run = f" run {mark}" if mark else ""
    when = iso(timedelta(minutes=-minutes))
    stub.serve(f"{ISSUES}/6/comments", [comment(1, "me", f"taken: s-me {DAY}{part}{run}", when)])


def test_a_second_run_of_one_name_within_the_window_stops_at_its_claim(proj, stub):
    """REQ-057: the first run's take is marked; a second clone with its own mark is refused."""
    keep(proj, OURS)
    held(stub, OTHER)
    out = claim(proj, stub)
    assert out.returncode == 1, out.stdout + out.stderr
    assert out.stdout.strip() == TWICE
    assert posts(stub) == []


def test_the_first_claim_posts_a_take_that_names_its_run(proj, stub):
    """REQ-057 answer 1: a take names the run, and the mark is kept for the next claim."""
    free(stub, 6)
    out = claim(proj, stub)
    assert out.returncode == 0 and out.stdout.strip() == "claimed #6", out.stdout + out.stderr
    [post] = claim_posts(stub)
    found = MARKED.match(post[2][1])
    assert found, post
    assert mark_file(proj).read_text(encoding="utf-8").strip() == found.group(1)


def test_the_same_clone_claims_again_and_passes_without_a_post(proj, stub):
    """REQ-057 answer 2: the same mark is this run's own take, as today."""
    keep(proj, OURS)
    held(stub, OURS)
    out = claim(proj, stub)
    assert out.returncode == 0 and out.stdout.strip() == "claimed #6", out.stdout + out.stderr
    assert claim_posts(stub) == []


def test_after_the_window_the_claim_passes_and_retakes_with_its_own_mark(proj, stub):
    """REQ-057 answer 2: older than silent_minutes (30), the restart posts a new marked take."""
    keep(proj, OURS)
    held(stub, OTHER, minutes=45)
    out = claim(proj, stub)
    assert out.returncode == 0, out.stdout + out.stderr
    [post] = claim_posts(stub)
    assert post[2][1].startswith(f"body=taken: s-me {DAY} run {OURS} retakes"), post


def test_a_set_window_is_read(proj, stub):
    """REQ-057 answer 4: `[flow] silent_minutes = 60` keeps a 45-minute-old take in the window."""
    proj.write("agk.toml", "[flow]\nsilent_minutes = 60\n")
    keep(proj, OURS)
    held(stub, OTHER, minutes=45)
    out = claim(proj, stub)
    assert out.returncode == 1 and out.stdout.strip() == TWICE, out.stdout + out.stderr


def test_an_unmarked_take_never_refuses(proj, stub):
    """REQ-057 answer 5, Q-1: a take posted before this build is read as today."""
    keep(proj, OURS)
    held(stub, None)
    out = claim(proj, stub)
    assert out.returncode == 0 and out.stdout.strip() == "claimed #6", out.stdout + out.stderr
    assert claim_posts(stub) == []


def test_another_build_does_not_refuse(proj, stub):
    """REQ-057 answer 5: a run of build (c) does not stop a claim of build (b)."""
    keep(proj, OURS, "b")
    held(stub, OTHER, build="c")
    out = claim(proj, stub, "b")
    assert out.returncode == 0, out.stdout + out.stderr
    assert out.stdout.strip() == "claimed #6 build (b)"
    [post] = claim_posts(stub)
    assert post[2][1].startswith(f"body=taken: s-me {DAY} build (b) run {OURS}"), post


def test_the_same_build_from_another_run_refuses(proj, stub):
    """REQ-057 answer 5: a second run of build (b) stops."""
    keep(proj, OURS, "b")
    held(stub, OTHER, build="b")
    out = claim(proj, stub, "b")
    assert out.returncode == 1
    assert out.stdout.strip() == TWICE
    assert posts(stub) == []


def race(stub) -> None:
    """Two runs of s-me post in the same second: OTHER's take (id 1) is older than OURS (id 2).
    The first read shows no take; the read after the post shows both."""
    when = iso(timedelta(seconds=-1))
    both = [
        comment(1, "me", f"taken: s-me {DAY} run {OTHER}", when),
        comment(2, "me", f"taken: s-me {DAY} run {OURS}", when),
    ]
    stub.serve(f"{ISSUES}/6/comments", [], nth=1)
    stub.serve(f"{ISSUES}/6/comments", both)


def test_the_newer_run_of_a_same_second_race_loses_the_take(proj, stub):
    """REQ-057 answer 5: the run whose take is newer stops with `lost the take to <session>`."""
    keep(proj, OURS)
    race(stub)
    out = claim(proj, stub)
    assert out.returncode == 1, out.stdout + out.stderr
    assert out.stdout.strip() == "skip #6: lost the take to s-me"
    [post] = claim_posts(stub)
    assert post[2][1].startswith(f"body=taken: s-me {DAY} run {OURS}"), post


def test_the_winner_of_the_race_claims_again_and_passes(proj, stub):
    """REQ-057 answer 5 (fix list item 1): the loser's newer take never refuses the holder, the
    run of the oldest marked take within the window; it claims again without a post."""
    keep(proj, OTHER)
    when = iso(timedelta(seconds=-1))
    both = [
        comment(1, "me", f"taken: s-me {DAY} run {OTHER}", when),
        comment(2, "me", f"taken: s-me {DAY} run {OURS}", when),
    ]
    stub.serve(f"{ISSUES}/6/comments", both)  # the race is over: both takes are posted
    out = claim(proj, stub)
    assert out.returncode == 0 and out.stdout.strip() == "claimed #6", out.stdout + out.stderr
    assert claim_posts(stub) == []


@pytest.mark.parametrize("value", ["0", '"thirty"'])
def test_a_bad_window_is_refused_naming_the_setting_never_the_value(proj, stub, value):
    """REQ-057 answer 4: silent_minutes must be a whole number, 1 or more."""
    proj.write("agk.toml", f"[flow]\nsilent_minutes = {value}\n")
    free(stub, 6)
    out = claim(proj, stub)
    assert out.returncode != 0
    said = out.stdout + out.stderr
    assert "silent_minutes" in said and "thirty" not in said
    assert posts(stub) == []


def test_next_take_posts_a_marked_take(proj, stub):
    """REQ-057 answer 6: `next --take` runs the same `take`, so its take names the run too."""
    stub.serve(f"{ISSUES}/6/comments", {"id": 1}, method="POST")
    free(stub, 6)
    out = session(proj, stub, "next", "--session", "s-me", "--take")
    assert out.returncode == 0, out.stdout + out.stderr
    [post] = claim_posts(stub)
    assert MARKED.match(post[2][1]), post


@pytest.mark.parametrize(
    ("tail", "build", "code"),
    [
        (f" build (b) run {OURS} retakes reserves ADR-0001", "b", 0),
        (f" build (b) run {OTHER} retakes reserves ADR-0001", "b", 1),
        (" build (b) retakes reserves ADR-0001", "b", 0),
    ],
)
def test_take_parses_a_take_with_and_without_its_run(proj, stub, tail, build, code):
    """REQ-057 answer 1: the mark is optional beside `retakes` and `reserves`, so older takes
    still parse; a take read as live and this run's own claims without a post."""
    keep(proj, OURS, build)
    when = iso(timedelta(minutes=-5))
    stub.serve(f"{ISSUES}/6/comments", [comment(1, "me", f"taken: s-me {DAY}{tail}", when)])
    out = claim(proj, stub, build)
    assert out.returncode == code, out.stdout + out.stderr
    assert posts(stub) == [] if code else claim_posts(stub) == []


def test_the_builder_prompt_names_the_started_twice_handover():
    """REQ-057 answer 3: the builder hands over on `started twice` and never ends silently."""
    text = (ROOT / "kit/templates/runtime/builder.txt").read_text(encoding="utf-8")
    assert "skip #<N>: started twice" in text
    assert "Report: none handing over: to <session>" in text
