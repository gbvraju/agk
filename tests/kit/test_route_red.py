"""The red default branch: one priority-0 brief, opened, updated and closed (SPEC-0032 rule 7).

When the required checks of the default branch's head fail, `route.py` opens one issue `The
default branch is red`, labelled `agk-brief`, in the shape of a brief with `Priority: 0` and
`Advances: none`, naming the failing check, the sha and the run and no cause; it updates the open
one and closes it when the default branch is green. `session.py next` hands out only that brief
while it is open. A `gh` stub on `PATH`, saved responses, no network. REQ-039 AC5.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from test_route import (
    REPO,
    REPO_INFO,
    ok,
    run_router,
)
from test_route import (
    Stub as RouteStub,
)
from test_route import (
    proj as route_proj,  # noqa: F401  (the fixtures of test_route)
)
from test_route import (
    stub as route_stub,  # noqa: F401
)

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "agk"))

TIP = "9f8e7d6c5b4a39281706f5e4d3c2b1a098765432"
OTHER = "1111111111111111111111111111111111111111"
URL = "https://github.com/acme/widgets/actions/runs/42"
TITLE = "The default branch is red"
PUSH = {"ref": "refs/heads/main", "repository": REPO_INFO}


@pytest.fixture
def stub(request) -> RouteStub:
    return request.getfixturevalue("route_stub")


@pytest.fixture
def proj(request):
    return request.getfixturevalue("route_proj")


def bad(name: str = "proof", url: str = URL) -> dict:
    return {"name": name, "status": "completed", "conclusion": "failure", "html_url": url}


def branch(stub: RouteStub, checks: list[dict], statuses=(), sha: str = TIP) -> None:
    stub.fixtures[f"repos/{REPO}/branches/main"] = {"commit": {"sha": sha}}
    stub.fixtures[f"repos/{REPO}/commits/{sha}/check-runs"] = {
        "total_count": len(checks),
        "check_runs": checks,
    }
    stub.fixtures[f"repos/{REPO}/commits/{sha}/status"] = {"statuses": list(statuses)}


def red_issue(number: int = 9, sha: str = OTHER, name: str = "proof", **extra) -> dict:
    import route

    return {
        "number": number,
        "title": TITLE,
        "body": route.red_body(name, sha, URL),
        "html_url": f"https://github.com/{REPO}/issues/{number}",
        "user": {"login": "github-actions[bot]"},
        **extra,
    }


def issues(stub: RouteStub, *items: dict) -> None:
    stub.fixtures[f"repos/{REPO}/issues"] = list(items)


def issue_writes(stub: RouteStub) -> list[list]:
    return [w for w in stub.writes() if "/labels" not in w[1]]


def push(proj, stub, tmp_path, *args: str):
    return run_router(proj, stub, tmp_path, "push", PUSH, *args)


# --- opening (AC5) ----------------------------------------------------------------------------


def test_ac5_a_red_default_branch_opens_one_brief_that_names_the_check_the_sha_and_the_run(
    proj, stub, tmp_path
):
    """REQ-039 AC5"""
    import session

    branch(stub, [ok("governance"), bad("proof")])
    proc = push(proj, stub, tmp_path)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    writes = issue_writes(stub)
    assert [(w[0], w[1]) for w in writes] == [("POST", f"repos/{REPO}/issues")]
    args = writes[0][2]
    assert f"title={TITLE}" in args and "labels[]=agk-brief" in args
    body = next(a for a in args if a.startswith("body="))[len("body=") :]
    assert session.brief_problems(body) == []
    for line in ("Priority: 0", "Advances: none", "Touches: **", "Size: S"):
        assert line in body.splitlines(), line
    assert "1. Failing check: proof" in body and f"2. Head: {TIP}" in body
    assert f"3. Run: {URL}" in body


def test_ac5_the_brief_names_no_cause(proj, stub, tmp_path):
    """REQ-039 AC5: rule 7 (the router measures nothing, so it says nothing of a cause)."""
    branch(stub, [bad("proof")])
    push(proj, stub, tmp_path)
    body = next(a for a in issue_writes(stub)[0][2] if a.startswith("body="))
    lowered = body.lower()
    for word in ("because", "cause", "due to", "regression", "broke", "faulty"):
        assert word not in lowered, word
    assert "Measured:" not in body


def test_ac5_a_failing_commit_status_counts_and_the_routers_own_check_does_not(
    proj, stub, tmp_path
):
    """REQ-039 AC5"""
    own = {"name": "agk-route", "status": "completed", "conclusion": "failure"}
    branch(stub, [ok("governance"), own])
    push(proj, stub, tmp_path)
    assert issue_writes(stub) == []
    (proj / "agk.toml").write_text('required_checks = ["governance", "ci/other"]\n')
    branch(stub, [ok("governance")], statuses=[{"context": "ci/other", "state": "failure"}])
    push(proj, stub, tmp_path)
    body = next(a for a in issue_writes(stub)[0][2] if a.startswith("body="))
    assert "Failing check: ci/other" in body


def test_ac5_the_label_agk_brief_is_created_when_the_repository_lacks_it(proj, stub, tmp_path):
    """REQ-039 AC5"""
    branch(stub, [bad()])
    push(proj, stub, tmp_path)
    created = [w for w in stub.writes() if w[1] == f"repos/{REPO}/labels"]
    assert any("name=agk-brief" in w[2] for w in created)


# --- updating, closing, waiting (AC5) --------------------------------------------------------


def test_ac5_an_open_red_brief_is_updated_for_a_new_head_and_not_opened_twice(proj, stub, tmp_path):
    """REQ-039 AC5"""
    branch(stub, [bad("governance")])
    issues(stub, red_issue(9, sha=OTHER, name="proof"))
    push(proj, stub, tmp_path)
    writes = issue_writes(stub)
    assert [(w[0], w[1]) for w in writes] == [("PATCH", f"repos/{REPO}/issues/9")]
    body = next(a for a in writes[0][2] if a.startswith("body="))
    assert f"2. Head: {TIP}" in body and "Failing check: governance" in body


def test_ac5_the_same_facts_write_nothing(proj, stub, tmp_path):
    """REQ-039 AC5"""
    branch(stub, [bad("proof")])
    issues(stub, red_issue(9, sha=TIP, name="proof"))
    push(proj, stub, tmp_path)
    assert issue_writes(stub) == []


def test_ac5_a_green_default_branch_closes_the_open_red_brief_without_a_comment(
    proj, stub, tmp_path
):
    """REQ-039 AC5"""
    branch(stub, [ok("governance"), ok("proof")])
    issues(stub, red_issue(9))
    push(proj, stub, tmp_path)
    writes = issue_writes(stub)
    assert [(w[0], w[1]) for w in writes] == [("PATCH", f"repos/{REPO}/issues/9")]
    assert "state=closed" in writes[0][2] and "state_reason=completed" in writes[0][2]
    assert not any("comments" in w[1] for w in stub.writes())


def test_ac5_a_green_default_branch_with_no_red_brief_writes_nothing(proj, stub, tmp_path):
    """REQ-039 AC5"""
    branch(stub, [ok("governance"), ok("proof")])
    push(proj, stub, tmp_path)
    assert issue_writes(stub) == []


def test_ac5_checks_still_running_neither_open_nor_close(proj, stub, tmp_path):
    """REQ-039 AC5: the verdict waits for the checks to finish."""
    running = {"name": "proof", "status": "in_progress", "conclusion": None}
    branch(stub, [bad("governance"), running])
    push(proj, stub, tmp_path)
    assert issue_writes(stub) == []
    branch(stub, [running])
    issues(stub, red_issue(9))
    push(proj, stub, tmp_path)
    assert issue_writes(stub) == []
    branch(stub, [])
    push(proj, stub, tmp_path)
    assert issue_writes(stub) == []


def test_ac5_only_the_red_brief_is_touched_other_issues_and_briefs_are_left_alone(
    proj, stub, tmp_path
):
    """REQ-039 AC5"""
    branch(stub, [ok("governance"), ok("proof")])
    other = {"number": 4, "title": "Brief: something", "body": "Priority: 0\n"}
    pull = {"number": 5, "title": TITLE, "body": "", "pull_request": {}}
    renamed = {**red_issue(6), "title": "The default branch is not red"}
    issues(stub, other, pull, renamed)
    push(proj, stub, tmp_path)
    assert issue_writes(stub) == []


def test_ac5_the_events_that_check_the_default_branch(proj, stub, tmp_path):
    """REQ-039 AC5: a push to it and a finished workflow on it; nothing else."""
    branch(stub, [bad()])
    on_branch = {"workflow_run": {"head_branch": "main", "head_sha": TIP}, "repository": REPO_INFO}
    run_router(proj, stub, tmp_path, "workflow_run", on_branch)
    assert len(issue_writes(stub)) == 1
    stub.fixtures.pop(f"repos/{REPO}/branches/main")
    off = {"workflow_run": {"head_branch": "feature", "head_sha": OTHER}, "repository": REPO_INFO}
    run_router(proj, stub, tmp_path, "workflow_run", off)
    run_router(proj, stub, tmp_path, "push", {"ref": "refs/heads/feature", **PUSH})
    run_router(proj, stub, tmp_path, "issue_comment", {"issue": {"number": 7}})
    assert len(issue_writes(stub)) == 1  # no new write, and no read of the branch needed


def test_ac5_the_branch_alone_can_be_routed_from_the_command_line_and_dry_run_writes_nothing(
    proj, stub, tmp_path
):
    """REQ-039 AC5"""
    branch(stub, [bad()])
    proc = run_router(proj, stub, tmp_path, "workflow_dispatch", {}, "--branch", "--dry-run")
    assert proc.returncode == 0 and "default branch red" in proc.stdout
    assert stub.writes() == []


def test_ac5_unreadable_checks_fail_naming_the_rule_and_write_nothing(proj, stub, tmp_path):
    """REQ-039 AC5"""
    branch(stub, [bad()])
    stub.fixtures[f"repos/{REPO}/commits/{TIP}/check-runs"] = "FAIL"
    proc = push(proj, stub, tmp_path)
    assert proc.returncode == 1 and "rule 7" in proc.stdout
    assert issue_writes(stub) == []


def test_ac5_a_read_only_token_skips_the_issue_write_and_exits_zero(proj, stub, tmp_path):
    """REQ-039 AC5"""
    branch(stub, [bad()])
    proc = run_router(proj, stub, tmp_path, "push", PUSH, GH_STUB_FORBID="1")
    assert proc.returncode == 0 and "skipped" in proc.stdout


def test_ac5_the_router_still_writes_no_comment_review_or_merge(proj, stub, tmp_path):
    """REQ-039 AC5: rule 8 (the issue of rule 7 is the only issue it opens or closes)."""
    branch(stub, [bad()])
    issues(stub, red_issue(9, sha=OTHER))
    push(proj, stub, tmp_path)
    for _, endpoint, _ in stub.writes():
        assert not endpoint.endswith("/comments") and "merge" not in endpoint, endpoint
        assert "/reviews" not in endpoint, endpoint


def test_ac5_a_hand_written_red_brief_is_never_updated_and_closed_only_when_green(
    proj, stub, tmp_path
):
    """REQ-039 AC5: while red the router updates only an issue its own token opened; a green
    branch closes every copy of the same shape, whoever wrote it (brief #916 answer 3)."""
    by_hand = red_issue(9, sha=OTHER, user={"login": "someone"})
    branch(stub, [ok("governance"), ok("proof")])
    issues(stub, by_hand)
    push(proj, stub, tmp_path)
    assert [(w[0], w[1]) for w in issue_writes(stub)] == [("PATCH", f"repos/{REPO}/issues/9")]
    (stub.dir / "calls.log").unlink()
    branch(stub, [bad("proof")])
    push(proj, stub, tmp_path)
    assert [(w[0], w[1]) for w in issue_writes(stub)] == [("POST", f"repos/{REPO}/issues")]


# --- the merger starts when the default branch turns green (brief #1143, ADR-0485) -----------

ON = 'default_branch = "main"\n\n[flow]\nauto_merge = true\nauto_merge_method = "squash"\n'
DISPATCH = f"repos/{REPO}/actions/workflows/merger.yml/dispatches"
SUITE = 4242


def ready_pulls(stub: RouteStub, *numbers: int, others: tuple[int, ...] = ()) -> None:
    """Open pull requests: NUMBERS labelled `agk:merge-ready` with a cleared verdict on the head,
    OTHERS labelled `agk:review`."""
    from test_route import HEAD, said

    for n in numbers:
        stub.pull(n, labels=["agk:merge-ready"])
        stub.serve(f"issues/{n}/comments", [said(1, "boss", f"Verdict: cleared {HEAD[:7]}")])
    for n in others:
        stub.pull(n, labels=["agk:review"])
    listed = [(n, "agk:merge-ready") for n in numbers] + [(n, "agk:review") for n in others]
    stub.serve(
        "pulls",
        [
            {"number": n, "head": {"sha": HEAD}, "state": "open", "labels": [{"name": label}]}
            for n, label in listed
        ],
    )


def in_suite(check: dict, suite: int = SUITE) -> dict:
    return {**check, "check_suite": {"id": suite}}


def finished_on_main(suite: int = SUITE) -> dict:
    run = {"head_branch": "main", "head_sha": TIP, "check_suite_id": suite}
    return {"workflow_run": run, "repository": REPO_INFO}


def started(stub: RouteStub) -> list[str]:
    return sorted(
        next(a for a in w[2] if a.startswith("inputs[pr]="))
        for w in stub.writes()
        if w[1] == DISPATCH
    )


def test_1143_a_red_branch_turning_green_starts_the_merger_once_per_merge_ready_pull(
    proj, stub, tmp_path
):
    """REQ-039: brief #1143 answer 3a (red then green, two `agk:merge-ready` pull requests)."""
    (proj / "agk.toml").write_text(ON, encoding="utf-8")
    ready_pulls(stub, 7, 8, others=(9,))
    branch(stub, [ok("governance"), ok("proof")])
    issues(stub, red_issue(11))
    proc = push(proj, stub, tmp_path)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert started(stub) == ["inputs[pr]=7", "inputs[pr]=8"]
    sent = [w for w in stub.writes() if w[1] == DISPATCH]
    assert all(w[0] == "POST" and "ref=main" in w[2] for w in sent)
    assert "#7 merger started" in proc.stdout and "#8 merger started" in proc.stdout


def test_1143_the_last_required_check_finishing_green_starts_the_merger(proj, stub, tmp_path):
    """REQ-039: brief #1143 answer 1 (pending for the head until this run's own checks)."""
    (proj / "agk.toml").write_text(ON, encoding="utf-8")
    ready_pulls(stub, 7)
    branch(stub, [ok("governance"), in_suite(ok("proof"))])
    proc = run_router(proj, stub, tmp_path, "workflow_run", finished_on_main())
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert started(stub) == ["inputs[pr]=7"]


def test_1143_green_then_green_starts_nothing(proj, stub, tmp_path):
    """REQ-039: brief #1143 answer 3b (no red issue to close, and this run changed no state)."""
    (proj / "agk.toml").write_text(ON, encoding="utf-8")
    ready_pulls(stub, 7, 8)
    branch(stub, [ok("governance"), ok("proof")])
    proc = push(proj, stub, tmp_path)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert started(stub) == []
    other = [ok("governance"), ok("proof"), in_suite(ok("docs-preview"))]  # not required
    (proj / "agk.toml").write_text(
        'default_branch = "main"\nrequired_checks = ["governance", "proof"]\n\n'
        '[flow]\nauto_merge = true\nauto_merge_method = "squash"\n',
        encoding="utf-8",
    )
    branch(stub, other)
    run_router(proj, stub, tmp_path, "workflow_run", finished_on_main())
    branch(stub, [ok("governance"), ok("proof")])  # a run on the tip with no check of its own
    run_router(proj, stub, tmp_path, "workflow_run", finished_on_main())
    assert started(stub) == []


def test_1143_red_then_red_and_still_running_start_nothing(proj, stub, tmp_path):
    """REQ-039: brief #1143 answer 3c (a branch that stays red, or has not finished)."""
    (proj / "agk.toml").write_text(ON, encoding="utf-8")
    ready_pulls(stub, 7, 8)
    branch(stub, [ok("governance"), in_suite(bad("proof"))])
    issues(stub, red_issue(11, sha=TIP))
    run_router(proj, stub, tmp_path, "workflow_run", finished_on_main())
    push(proj, stub, tmp_path)
    running = {"name": "proof", "status": "in_progress", "conclusion": None}
    branch(stub, [in_suite(ok("governance")), running])
    run_router(proj, stub, tmp_path, "workflow_run", finished_on_main())
    assert started(stub) == []


def test_1143_without_auto_merge_or_in_local_mode_nothing_starts(proj, stub, tmp_path):
    """REQ-039: brief #1143 answer 3d (`merger_on`: `[flow] auto_merge = true` in GitHub mode)."""
    ready_pulls(stub, 7, 8)
    branch(stub, [ok("governance"), ok("proof")])
    issues(stub, red_issue(11))
    push(proj, stub, tmp_path)
    assert started(stub) == []
    local = ON.replace('"main"\n', '"main"\nexecution = "local"\n', 1)
    (proj / "agk.toml").write_text(local, encoding="utf-8")
    push(proj, stub, tmp_path)
    assert started(stub) == []
    closes = [w for w in issue_writes(stub) if w[1] == f"repos/{REPO}/issues/11"]
    assert len(closes) == 2  # the red issue is still closed each time: only the start is off


def test_1143_routing_the_branch_by_hand_or_dry_starts_nothing(proj, stub, tmp_path):
    """REQ-039: brief #1143 answer 1 (only the router's event job starts the merger, as #1116)."""
    (proj / "agk.toml").write_text(ON, encoding="utf-8")
    ready_pulls(stub, 7)
    branch(stub, [ok("governance"), ok("proof")])
    issues(stub, red_issue(11))
    run_router(proj, stub, tmp_path, "workflow_dispatch", {}, "--branch")
    push(proj, stub, tmp_path, "--dry-run")
    assert started(stub) == []


def test_1143_a_pull_request_started_on_entering_is_not_started_twice(proj, stub, tmp_path):
    """REQ-039: brief #1143 answer 1 (once per pull request in one run)."""
    from test_route import HEAD, said

    (proj / "agk.toml").write_text(ON, encoding="utf-8")
    ready_pulls(stub, 8)
    stub.pull(7, labels=["agk:ci-running"])
    stub.serve("issues/7/comments", [said(1, "boss", f"Verdict: cleared {HEAD[:7]}")])
    both = [{"number": n, "head": {"sha": HEAD}, "state": "open"} for n in (7, 8)]
    both[0]["labels"] = [{"name": "agk:merge-ready"}]  # the listing after this run's own label
    both[1]["labels"] = [{"name": "agk:merge-ready"}]
    stub.serve("pulls", both)
    branch(stub, [ok("governance"), ok("proof")])
    issues(stub, red_issue(11))
    proc = push(proj, stub, tmp_path)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert started(stub) == ["inputs[pr]=7", "inputs[pr]=8"]


def test_1143_an_unreadable_list_of_pull_requests_fails_naming_the_rule(proj, stub, tmp_path):
    """REQ-039: brief #1143 answer 1 (the red issue is still closed; the run says what failed)."""
    (proj / "agk.toml").write_text(ON, encoding="utf-8")
    branch(stub, [ok("governance"), ok("proof")])
    issues(stub, red_issue(11))
    stub.serve("pulls", "FAIL")
    proc = push(proj, stub, tmp_path)
    assert proc.returncode == 1 and "rule 7" in proc.stdout
    assert started(stub) == []


def test_ac5_the_red_brief_carries_class_and_prior_and_passes_the_study_day(tmp_path):
    """REQ-039 AC5: brief #1815 answer 5 (held to Class and Prior; naming no ADR or spec id)."""
    import brief_study
    import route

    body = route.red_body("proof", TIP, URL)
    lines = body.splitlines()
    prior = [x for x in lines if x.startswith("Prior: ")]
    klass = [x for x in lines if x.startswith("Class: ")]
    assert prior == [
        "Prior: none: the router writes this brief from the failing check; the fix's own brief"
        " searches the record"
    ]
    assert klass == [
        "Class: a red default branch; seen 0 (counted by the fix's own brief, not by the router)"
    ]
    assert "ADR-" not in body and "SPEC-" not in body
    root = tmp_path / "project"  # a project whose docs/ holds none of the kit's records
    root.mkdir()
    (root / "agk.toml").write_text('[flow]\nbrief_study_fails_from = "2000-01-01"\n', "utf-8")
    assert brief_study.study_result(body, root, today="2000-01-02") == ([], [])
    for key in ("Prior:", "Class:"):
        cut = "".join(x + "\n" for x in lines if not x.startswith(key))
        failed, _ = brief_study.study_result(cut, root, today="2000-01-02")
        assert any(key in f for f in failed), failed


# --- brief #2128 (ADR-0880): the router's red brief passes rule 4 --------------------------------


def test_req053_the_routers_red_body_passes_rule_4_with_a_plan_issue(tmp_path):
    """REQ-053: brief #2128 answer 2: the router's pair asks no `Wave:` line; another brief does."""
    import check_brief
    import route

    root = tmp_path / "root"
    (root / "docs").mkdir(parents=True)
    (root / "agk.toml").write_text("[flow]\nplan_issue = 661\n", "utf-8")
    (root / "docs" / "requirements.md").write_text("# Requirements\n", "utf-8")
    red = route.red_body("governance", "abc1234", "https://example.com/run/1")
    assert check_brief.body_problems(red, root, None) == []
    assert check_brief.wave_problems(red, None)  # the exemption, not the body, lets it pass
    assert not check_brief.router_pair(red.replace("Advances: none\n", "Advances: new\n"))
