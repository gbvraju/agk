"""`session.py next` and `plan` with promoted found-bug issues (brief #2245 answer 4, ADR-0927;
REQ-053).

A promoted issue (`found-bug` and `agk-brief`) is offered like any brief; one the issue workflow
labelled `agk-brief-invalid` after an edit is skipped; and the router's red-branch alarm whose
comments hold `Fix: #<N>` by a listed author, naming an open brief, is skipped so a builder takes
only the promoted issue. A `gh` stub on `PATH`, saved responses, no network.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from test_next_red import red
from test_session import FREE, ISSUES, comment, issue, listing, posts, session
from test_session import proj as session_proj  # noqa: F401  (the fixtures of test_session)
from test_session import stub as session_stub  # noqa: F401


@pytest.fixture
def stub(request):
    return request.getfixturevalue("session_stub")


@pytest.fixture
def proj(request):
    return request.getfixturevalue("session_proj")


def labelled(number: int, *names: str, body: str = FREE) -> dict:
    return {**issue(number, body), "labels": [{"name": n} for n in names]}


def promoted(number: int) -> dict:
    body = "Test: tests/test_login.py::test_sign_in\n" + FREE.replace(
        "Size: M", "Size: M\nPriority: 1"
    )
    return labelled(number, "found-bug", "agk-brief", body=body)


def test_req053_next_offers_a_promoted_found_bug_issue(proj, stub):
    """REQ-053: answer 4, a promoted issue is offered like any brief."""
    listing(stub, [promoted(5)])
    stub.serve(f"{ISSUES}/5/comments", [])
    out = session(proj, stub, "next", "--session", "s-me")
    assert out.returncode == 0, out.stdout + out.stderr
    assert "brief #5" in out.stdout.splitlines()
    assert posts(stub) == []


@pytest.mark.parametrize("take", [False, True])
def test_req053_next_skips_a_brief_labelled_invalid(proj, stub, take):
    """REQ-053: answer 4, with and without `--take`: an `agk-brief-invalid` brief is skipped."""
    bad = labelled(4, "found-bug", "agk-brief", "agk-brief-invalid")
    listing(stub, [bad, issue(6, FREE)])
    for n in (4, 6):
        stub.serve(f"{ISSUES}/{n}/comments", [])
    out = session(proj, stub, "next", "--session", "s-me", *(["--take"] if take else []))
    assert out.returncode == 0, out.stdout + out.stderr
    lines = out.stdout.splitlines()
    assert "brief #6" in lines and "brief #4" not in lines
    assert "skip #4: agk-brief-invalid" in lines


def alarm_scene(proj, stub, said_by: str = "boss") -> None:
    proj.write("config/reviewers.yaml", "version: 1\nverdict_authors: [boss]\n")
    listing(stub, [red(9), promoted(10)])
    stub.serve(f"{ISSUES}/9/comments", [comment(1, said_by, "Fix: #10")])
    stub.serve(f"{ISSUES}/10/comments", [])


def test_req053_next_skips_an_alarm_whose_fix_line_names_the_promoted_issue(proj, stub):
    """REQ-053: answer 4, `Fix: #10` on the alarm by a listed author: `next` offers #10 only."""
    alarm_scene(proj, stub)
    out = session(proj, stub, "next", "--session", "s-me")
    assert out.returncode == 0, out.stdout + out.stderr
    lines = out.stdout.splitlines()
    assert "brief #10" in lines and "brief #9" not in lines
    assert "skip #9: is fixed by #10" in lines


def test_req053_a_fix_line_by_an_unlisted_author_names_no_fix(proj, stub):
    alarm_scene(proj, stub, said_by="someone")
    out = session(proj, stub, "next", "--session", "s-me")
    assert "brief #9" in out.stdout.splitlines()


def test_req053_plan_leaves_out_a_brief_labelled_invalid(proj, stub):
    """REQ-053: answer 4, `plan` assigns no `agk-brief-invalid` brief."""
    from test_session_plan import data

    proj.write("agk.toml", '[flow]\nbuilder_start = "assign"\n')
    bad = labelled(4, "found-bug", "agk-brief", "agk-brief-invalid")
    listing(stub, [bad, issue(6, FREE)])
    for n in (4, 6):
        stub.serve(f"{ISSUES}/{n}/comments", [])
    found = data(proj, stub)
    assert [row["brief"] for row in found.get("assign", [])] == [6], found


# --- answer 7 (fix list on a964b8e item 1): a promoted body re-checked at claim in local mode ---


def claim_scene(proj, stub, body: str, names=("found-bug", "agk-brief")) -> None:
    from test_session_plan import free

    listing(stub, [labelled(6, *names, body=body)])
    stub.serve(f"{ISSUES}/6", labelled(6, *names, body=body))
    free(stub, 6)


def own_tree(proj, tmp_path_factory) -> SimpleNamespace:
    """The test project committed and checked out in its own linked worktree, so that with
    `execution = "local"` the claim runs outside the shared main folder wherever the suite runs
    (a cloud session or not, `common.clone_shared_by`)."""
    proj.git("add", "-A")
    proj.git("commit", "-q", "-m", "scene")
    path = tmp_path_factory.mktemp("own") / "tree"
    proj.git("worktree", "add", "-q", "--detach", str(path), "HEAD")
    return SimpleNamespace(root=path)


def local_claim(proj, stub, tmp_path_factory, body: str, names=("found-bug", "agk-brief")):
    proj.write("agk.toml", 'execution = "local"\n')
    claim_scene(proj, stub, body, names)
    return session(
        own_tree(proj, tmp_path_factory), stub, "claim", "--session", "s-me", "--brief", "6"
    )


def issue_reads(stub) -> list:
    return [c for c in stub.calls() if c[0] == "GET" and c[1].rstrip("/").endswith("issues/6")]


@pytest.mark.parametrize("names", [("found-bug", "agk-brief"), ("agk-brief",)])
def test_req053_a_hosted_claim_reads_no_issue_body(proj, stub, names):
    """REQ-053: answer 7, outside local mode `claim` keeps its reads: no issue GET."""
    claim_scene(proj, stub, "Test: tests/test_login.py::test_sign_in\n", names)
    out = session(proj, stub, "claim", "--session", "s-me", "--brief", "6")
    assert "the brief check" not in out.stdout, out.stdout + out.stderr
    assert issue_reads(stub) == []


def test_req053_a_local_claim_of_an_edited_promoted_body_is_refused_naming_the_check(
    proj, stub, tmp_path_factory
):
    """REQ-053: answer 7, `execution = "local"`: the body fails the brief check; nothing posted."""
    out = local_claim(proj, stub, tmp_path_factory, "Test: tests/test_login.py::test_sign_in\n")
    assert out.returncode == 1, out.stdout + out.stderr
    line = out.stdout.strip().splitlines()[0]
    assert line.startswith("skip #6: the brief check refuses its body: ")
    assert line.endswith("(setting: check_brief.py)")
    assert posts(stub) == [] and len(issue_reads(stub)) == 1


def test_req053_a_local_claim_of_a_brief_not_found_bug_is_not_rechecked(
    proj, stub, tmp_path_factory
):
    body = "Test: tests/test_login.py::test_sign_in\n"
    out = local_claim(proj, stub, tmp_path_factory, body, ("agk-brief",))
    assert out.returncode == 0 and out.stdout.strip() == "claimed #6", out.stdout + out.stderr
    assert len(issue_reads(stub)) == 1


def test_req053_a_local_claim_of_a_promoted_body_that_passes_is_claimed(
    proj, stub, tmp_path_factory
):
    from test_conductor_guard_issue import BRIEF, REQUIREMENTS

    proj.write("docs/requirements.md", REQUIREMENTS)
    out = local_claim(proj, stub, tmp_path_factory, BRIEF)
    assert out.returncode == 0 and out.stdout.strip() == "claimed #6", out.stdout + out.stderr
    assert len(issue_reads(stub)) == 1
