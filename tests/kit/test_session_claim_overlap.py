"""`claim` judges overlap as `next` and `plan` do, and the shared indexes are exempt (SPEC-0050).

Build (c) of SPEC-0050, brief #751; REQ-057 AC1 and AC2. Rules 2 to 4: `next`, `plan` and `claim`
call the one overlap judgement of `session_plan`, `claim` refuses an overlapping brief with the
same `skip` line and posts nothing, and `[flow] shared_indexes` (default the five indexes) never
makes an overlap. A `gh` stub serves saved JSON copies of the GitHub responses; no network."""

from __future__ import annotations

import pytest
from test_session import ISSUES, REPO, Stub, claim_posts, comment, issue, listing, posts, session
from test_session_flow import DAY, PULLS, brief, flow, pr
from test_session_next_plan import THREE
from test_session_plan import changed, data, free, plan

pytestmark = pytest.mark.usefixtures("clock")


FILE = "scripts/agk/example.py"
WAIT = f"skip #6: waits for #5 (both touch {FILE})"


@pytest.fixture
def stub(tmp_path):
    return Stub(tmp_path)


@pytest.fixture
def proj(repo, stub):
    repo.git("remote", "add", "origin", f"https://github.com/{REPO}.git")
    repo.write("config/reviewers.yaml", "version: 1\nverdict_authors: [boss, second]\n")
    return repo


def look(proj, stub):
    return session(proj, stub, "next", "--session", "s-me")


def claim(proj, stub, number: int = 6, build: str | None = None):
    extra = ("--build", build) if build else ()
    return session(proj, stub, "claim", "--session", "s-me", "--brief", str(number), *extra)


def taken_by_other(stub: Stub, number: int, build: str | None = None) -> None:
    part = f" build ({build})" if build else ""
    stub.serve(f"{ISSUES}/{number}/comments", [comment(1, "x", f"taken: s-other {DAY}{part}")])


def lines(out) -> list[str]:
    return out.stdout.splitlines()


# --- rules 2 and 4: one judgement, three commands (REQ-057 AC1) ----------------------------------


def test_next_plan_and_claim_give_the_same_skip_line_and_claim_posts_nothing(proj, stub):
    """REQ-057 AC1: two briefs that both name scripts/agk/example.py, the first taken, give the
    same `skip` line from `next`, `plan` and `claim`, and `claim` posts nothing."""
    listing(stub, [issue(5, brief(f"{FILE}, a/x.py")), issue(6, brief(f"{FILE}, b/y.py"))])
    stub.serve(PULLS, [])
    taken_by_other(stub, 5)
    free(stub, 6)
    shown = look(proj, stub)
    assert WAIT in lines(shown), shown.stdout + shown.stderr
    got = data(proj, stub)
    assert {"brief": 6, "waits_for": 5, "why": f"both touch {FILE}"} in got["waits"]
    assert f"#6 waits for #5 (both touch {FILE})." in lines(plan(proj, stub))
    out = claim(proj, stub)
    assert out.returncode == 1, out.stdout + out.stderr
    assert out.stdout.strip() == WAIT
    assert posts(stub) == []


def test_claim_refuses_a_brief_that_overlaps_an_open_pull_request_that_modifies_the_file(
    proj, stub
):
    """REQ-057 AC1: an open builder pull request that modifies the file refuses the claim."""
    listing(stub, [issue(6, brief(FILE))])
    stub.serve(PULLS, [pr(20, 1)])
    changed(stub, 20, ("modified", FILE))
    free(stub, 6)
    out = claim(proj, stub)
    assert out.returncode == 1
    assert out.stdout.strip() == f"skip #6: waits for pull request #20 (it changes {FILE})"
    assert posts(stub) == []
    assert out.stdout.strip() in lines(look(proj, stub))


def test_claim_is_not_refused_by_a_pull_request_that_only_adds_another_file(proj, stub):
    """REQ-057 AC1: a file a pull request only adds blocks only on its exact path."""
    listing(stub, [issue(6, brief("scripts/agk/"))])
    stub.serve(PULLS, [pr(20, 1)])
    changed(stub, 20, ("added", "scripts/agk/other.py"))
    free(stub, 6)
    out = claim(proj, stub)
    assert out.returncode == 0 and out.stdout.strip() == "claimed #6", out.stdout + out.stderr
    assert [p[1] for p in claim_posts(stub)] == [f"{ISSUES}/6/comments"]


def test_another_build_of_the_same_brief_is_not_a_rival(proj, stub):
    """REQ-057 AC1: an open pull request of build (a) that modifies the file, and a take of
    build (a) by another session, do not refuse a claim of build (b) of the same brief."""
    listing(stub, [issue(5, brief(FILE) + THREE)])
    stub.serve(PULLS, [{**pr(20, 5), "title": "feat: x (brief #5 build (a))"}])
    changed(stub, 20, ("modified", FILE))
    taken_by_other(stub, 5, "a")
    out = claim(proj, stub, 5, "b")
    assert out.returncode == 0, out.stdout + out.stderr
    assert out.stdout.strip() == "claimed #5 build (b)"
    assert len(claim_posts(stub)) == 1


def test_claim_still_takes_a_brief_that_overlaps_nothing(proj, stub):
    """REQ-057 AC7: with no running work the claim posts its one take, as today."""
    listing(stub, [issue(5, brief("a/x.py")), issue(6, brief(FILE))])
    stub.serve(PULLS, [])
    taken_by_other(stub, 5)
    free(stub, 6)
    out = claim(proj, stub)
    assert out.returncode == 0 and out.stdout.strip() == "claimed #6", out.stdout + out.stderr
    assert posts(stub)[0][2][1].startswith(f"body=taken: s-me {DAY}")


def test_claim_posts_nothing_when_the_open_briefs_cannot_be_read(proj, stub):
    """REQ-057 AC1: a read that fails never passes as no overlap."""
    stub.serve(ISSUES, "FAIL")
    stub.serve(PULLS, [])
    free(stub, 6)
    out = claim(proj, stub)
    assert out.returncode != 0 and posts(stub) == []


# --- rule 3: the shared indexes (REQ-057 AC2) ----------------------------------------------------

INDEXES = (
    "kit/manifest.json",
    "agk.toml",
    "config/rule-budget.txt",
    "docs/requirements.md",
    "docs/build-state.md",
)


@pytest.mark.parametrize("index", INDEXES)
def test_two_briefs_that_share_only_a_shared_index_both_start(proj, stub, index):
    """REQ-057 AC2: each default shared index never makes an overlap, in `plan`, `next` and
    `claim`."""
    listing(stub, [issue(5, brief(f"{index}, a/x.py")), issue(6, brief(f"{index}, b/y.py"))])
    stub.serve(PULLS, [])
    free(stub, 5, 6)
    got = data(proj, stub)
    assert [s["brief"] for s in got["start"]] == [5, 6] and got["waits"] == []
    taken_by_other(stub, 5)
    shown = look(proj, stub)
    assert "brief #6" in lines(shown), shown.stdout + shown.stderr
    out = claim(proj, stub)
    assert out.returncode == 0 and out.stdout.strip() == "claimed #6", out.stdout + out.stderr


def test_an_open_pull_request_that_changes_a_shared_index_does_not_refuse(proj, stub):
    """REQ-057 AC2: `docs/requirements.md` modified by an open pull request refuses nothing."""
    listing(stub, [issue(6, brief("docs/requirements.md, b/y.py"))])
    stub.serve(PULLS, [pr(20, 1)])
    changed(stub, 20, ("modified", "docs/requirements.md"), ("modified", "agk.toml"))
    free(stub, 6)
    out = claim(proj, stub)
    assert out.returncode == 0 and out.stdout.strip() == "claimed #6", out.stdout + out.stderr


def test_a_set_list_replaces_the_default(proj, stub):
    """REQ-057 AC2: with `shared_indexes` set, `agk.toml` overlaps again and the set path does
    not."""
    flow(proj, 'shared_indexes = ["docs/index.md"]')
    listing(
        stub,
        [
            issue(5, brief("agk.toml, docs/index.md")),
            issue(6, brief("agk.toml")),
            issue(7, brief("docs/index.md")),
        ],
    )
    stub.serve(PULLS, [])
    free(stub, 5, 6, 7)
    got = data(proj, stub)
    assert [s["brief"] for s in got["start"]] == [5, 7]
    assert got["waits"] == [{"brief": 6, "waits_for": 5, "why": "both touch agk.toml"}]
    taken_by_other(stub, 5)
    out = claim(proj, stub)
    assert out.returncode == 1
    assert out.stdout.strip() == "skip #6: waits for #5 (both touch agk.toml)"
    assert claim(proj, stub, 7).returncode == 0


def test_an_empty_list_exempts_no_index(proj, stub):
    """REQ-057 AC2: a set list replaces the default, so an empty one exempts nothing."""
    flow(proj, "shared_indexes = []\nreprove_paths = []")
    same = brief("docs/requirements.md")
    listing(stub, [issue(5, same), issue(6, same)])
    stub.serve(PULLS, [])
    free(stub, 5, 6)
    assert [w["brief"] for w in data(proj, stub)["waits"]] == [6]


@pytest.mark.parametrize(
    "value",
    [
        '"docs/zq-index.md"',
        '[""]',
        '["   "]',
        '["docs/zq-*.md"]',
        '["docs/zq-index?.md"]',
        '["docs/zq-dir/"]',
        "[7]",
        '["docs/zq-index.md", 7]',
    ],
)
def test_a_bad_value_is_refused_naming_the_setting_and_never_the_value(proj, stub, value):
    """REQ-057 AC2: a string, an empty entry, a wildcard path, a folder or a non-string is
    refused by `plan`, `next` and `claim`, naming `flow.shared_indexes` and not the value; `claim`
    posts nothing."""
    flow(proj, f"shared_indexes = {value}")
    listing(stub, [issue(6, brief(FILE))])
    stub.serve(PULLS, [])
    free(stub, 6)
    for out in (plan(proj, stub), look(proj, stub), claim(proj, stub)):
        text = out.stdout + out.stderr
        assert out.returncode != 0, text
        assert "setting: flow.shared_indexes" in text
        assert "zq-" not in text and "[7]" not in text
    assert posts(stub) == []


def test_the_default_list_is_the_five_indexes_of_rule_3():
    """REQ-057 AC7: a project that sets no key gets the default."""
    import session_plan

    assert tuple(session_plan.SHARED_INDEXES) == INDEXES


# --- a red branch's fix brief is claimed before the overlap (brief #1052) -----------------------

RED_TITLE = "The default branch is red"
RED_BODY = (
    'Sentence: "The default branch is red: the required checks of its head fail."\n'
    "Answers:\n1. Failing check: proof\n2. Head: " + "a" * 40 + "\n3. Run: https://x.test/runs/1\n"
    "Priority: 0\nAdvances: none\nTouches: **\nSize: S\n"
)
OVERLAP = f"waits for pull request #20 (it changes {FILE})"


def alarm(number: int = 9) -> dict:
    return {**issue(number, RED_BODY), "title": RED_TITLE, "user": {"login": "github-actions[bot]"}}


def red_fix_scene(stub: Stub, said_by: str = "boss", red: bool = True) -> None:
    """Alarm #9, fix brief #6 named on it by `fix brief filed: #6`, brief #7 of the same file and
    an open builder pull request #20 that changes it (the case of #1048 and #1045)."""
    stub.serve(PULLS, [pr(20, 1)])
    changed(stub, 20, ("modified", FILE))
    listing(stub, [*([alarm()] if red else []), issue(6, brief(FILE)), issue(7, brief(FILE))])
    stub.serve(f"{ISSUES}/9/comments", [comment(1, said_by, "fix brief filed: #6")])
    free(stub, 6, 7)


def test_1052_b_claim_takes_the_fix_brief_without_the_overlap(proj, stub):
    """REQ-039 REQ-041: brief #1052 answer 2, test (b)."""
    red_fix_scene(stub)
    out = claim(proj, stub)
    assert out.returncode == 0, out.stdout + out.stderr
    assert out.stdout.strip() == "claimed #6"
    assert [p[1] for p in claim_posts(stub)] == [f"{ISSUES}/6/comments"]
    assert posts(stub)[0][2][1].startswith(f"body=taken: s-me {DAY}")


def test_1052_c_another_brief_of_the_same_overlap_is_still_refused_while_red(proj, stub):
    """REQ-039 REQ-041: brief #1052 answer 3, test (c)."""
    red_fix_scene(stub)
    out = claim(proj, stub, 7)
    assert out.returncode == 1, out.stdout + out.stderr
    assert out.stdout.strip() == f"skip #7: {OVERLAP}"
    assert posts(stub) == []


def test_1052_d_an_unlisted_authors_line_makes_no_fix_brief_for_claim(proj, stub):
    """REQ-039 REQ-041: brief #1052 answer 1, test (d)."""
    red_fix_scene(stub, said_by="someone")
    out = claim(proj, stub)
    assert out.returncode == 1 and out.stdout.strip() == f"skip #6: {OVERLAP}"
    assert posts(stub) == []


def test_1052_e_with_the_branch_green_the_former_fix_brief_waits_for_the_overlap(proj, stub):
    """REQ-039 REQ-041: brief #1052 answer 3, test (e)."""
    red_fix_scene(stub, red=False)
    out = claim(proj, stub)
    assert out.returncode == 1 and out.stdout.strip() == f"skip #6: {OVERLAP}"
    assert posts(stub) == []


def test_1052_f_an_approvers_hold_still_stops_the_fix_brief(proj, stub):
    """REQ-039 REQ-041: brief #1052 answer 2, test (f)."""
    proj.write(
        "config/reviewers.yaml",
        "version: 1\nverdict_authors: [boss, second]\nspec_approvers: [owner-example]\n",
    )
    red_fix_scene(stub)
    stub.serve(f"{ISSUES}/6/comments", [comment(2, "owner-example", "Hold: #6 wait for a ruling")])
    out = claim(proj, stub)
    assert out.returncode == 1
    assert out.stdout.strip() == "skip #6: held by the owner: wait for a ruling"
    assert posts(stub) == []
    got = data(proj, stub)
    assert 6 not in [row["brief"] for row in got.get("start", []) + got.get("assign", [])]


# --- the red alarm itself is claimed as `next` takes it (brief #1368, found bug #1341) -----------


def alarm_scene(stub: Stub) -> None:
    """Alarm #9 (`Touches: **`) and an open builder pull request #20 that changes a file."""
    stub.serve(PULLS, [pr(20, 1)])
    changed(stub, 20, ("modified", FILE))
    listing(stub, [alarm()])
    free(stub, 9)


def test_1368_a_claim_takes_the_red_alarm_that_next_take_takes(proj, stub):
    """REQ-050: brief #1368 answer 1; `next --take` takes the alarm past the open pull request,
    and `claim` takes it the same way, with the one take posted."""
    alarm_scene(stub)
    taken = session(proj, stub, "next", "--session", "s-me", "--take")
    assert taken.returncode == 0, taken.stdout + taken.stderr
    assert [p[1] for p in claim_posts(stub)] == [f"{ISSUES}/9/comments"]
    (stub.dir / "calls.log").unlink()
    out = claim(proj, stub, 9)
    assert out.returncode == 0, out.stdout + out.stderr
    assert out.stdout.strip() == "claimed #9"
    assert [p[1] for p in claim_posts(stub)] == [f"{ISSUES}/9/comments"]
    assert posts(stub)[0][2][1].startswith(f"body=taken: s-me {DAY}")


def test_1368_a_taken_red_alarm_is_refused_with_the_line_of_next(proj, stub):
    """REQ-050: brief #1368 answer 1; a live take of another session refuses the claim of the
    alarm with `next`'s own `skip` line, and nothing is posted."""
    alarm_scene(stub)
    taken_by_other(stub, 9)
    shown = [x for x in lines(look(proj, stub)) if x.startswith("skip #9: ")]
    assert shown and shown[0].startswith("skip #9: taken by s-other"), shown
    out = claim(proj, stub, 9)
    assert out.returncode == 1, out.stdout + out.stderr
    assert out.stdout.strip() == shown[0]
    assert posts(stub) == []


def test_1368_a_stale_red_alarm_is_refused_with_the_line_of_next(proj, stub):
    """REQ-050: brief #1368 answer 1; a stale alarm is refused by `claim` as `next` refuses it."""
    alarm_scene(stub)
    listing(stub, [{**alarm(), "labels": [{"name": "agk-stale"}]}])
    shown = [x for x in lines(look(proj, stub)) if x.startswith("skip #9: ")]
    assert shown == ["skip #9: stale"], lines(look(proj, stub))
    out = claim(proj, stub, 9)
    assert out.returncode == 1 and out.stdout.strip() == "skip #9: stale"
    assert posts(stub) == []


# --- a taken brief keeps its whole `Touches:` while its pull request is open (brief #2238) -------

HELD = "kit/templates/runtime/builder.txt"
EARLY = "tests/kit/test_a.py"
HELD_WAIT = f"skip #6: waits for #5 (both touch {HELD})"


def opened_scene(stub: Stub, holder: dict | None = None) -> None:
    """Brief #5 taken by another session, its open pull request #20 shows only a test so far;
    brief #6 touches a file that #5 names but #20 does not change yet."""
    listing(stub, [issue(5, brief(f"{HELD}, {EARLY}")), issue(6, brief(f"{HELD}, b/y.py"))])
    stub.serve(PULLS, [holder or pr(20, 5)])
    changed(stub, 20, ("added", EARLY))
    taken_by_other(stub, 5)
    free(stub, 6)


def test_2238_claim_waits_for_a_taken_brief_whose_pull_request_shows_only_tests(proj, stub):
    """REQ-057: brief #2238 answer 7; the 29 Nov case (#2199 and #2200): the claim is refused
    with the brief's line, exit 1, and nothing posted."""
    opened_scene(stub)
    out = claim(proj, stub)
    assert out.returncode == 1, out.stdout + out.stderr
    assert out.stdout.strip() == HELD_WAIT
    assert posts(stub) == []


def test_2238_every_caller_holds_the_rival(proj, stub):
    """REQ-057: brief #2238 answer 6: `next --take`, `plan --json`, `claim` and the holder rows
    judge the same fixture alike; a caller that reads the files alone fails here by name."""
    opened_scene(stub)
    failed = []
    took = session(proj, stub, "next", "--session", "s-me", "--take")
    if HELD_WAIT not in lines(took) or posts(stub):
        failed.append("next --take")
    got = data(proj, stub)
    if [s["brief"] for s in got["start"]] != [] or got["waits"] != [
        {"brief": 6, "waits_for": 5, "why": f"both touch {HELD}"}
    ]:
        failed.append("plan --json")
    if [(h["pr"], h["briefs"]) for h in got["holders"]] != [(20, [6])]:
        failed.append("plan holders")
    out = claim(proj, stub)
    if out.returncode != 1 or posts(stub):
        failed.append("claim --brief")
    assert failed == [], failed


def test_2238_a_holder_that_depends_on_the_brief_still_lets_it_start(proj, stub):
    """REQ-057: brief #2238 answer 5: the `Depends-on:` that lifts a wait today (brief #1432)
    lifts it here: the holder's pull request depends on #6, so #6 starts ahead of it."""
    holder = pr(20, 5)
    opened_scene(stub, {**holder, "body": holder["body"] + "Depends-on: #6\n"})
    out = claim(proj, stub)
    assert out.returncode == 0 and out.stdout.splitlines()[-1] == "claimed #6", out.stdout
