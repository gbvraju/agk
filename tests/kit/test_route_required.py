"""The router judges only the checks a project requires (brief 231; SPEC-0032 rules 2, 7; REQ-039).

`required_checks` in `agk.toml` (default `["proof", "governance"]`) names the checks whose latest
run decides `agk:ci-running`, `agk:ci-red` or green, for pull requests and the default branch. A
check that is not listed is ignored for the label; a listed check that has not reported keeps the
pull request running; a listed check that is red stays red. Saved responses; no network.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from test_route import REPO_INFO, ok, run_router
from test_route import Stub as RouteStub
from test_route import proj as route_proj  # noqa: F401  (the fixtures of test_route)
from test_route import stub as route_stub  # noqa: F401

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))

import common  # noqa: E402
import route  # noqa: E402
from test_route_latest import facts, run, status  # noqa: E402

REQUIRED = ["proof", "governance"]


def bad(name: str) -> dict:
    return run(name, 90, "failure")


@pytest.fixture
def stub(request) -> RouteStub:
    return request.getfixturevalue("route_stub")


@pytest.fixture
def proj(request):
    return request.getfixturevalue("route_proj")


def decide(checks, statuses=None, required=REQUIRED) -> str:
    return route.decide({**facts(checks, statuses), "required": required})


# --- the setting (rule 1) -----------------------------------------------------------------------


def test_the_default_is_proof_and_governance(tmp_path):
    assert common.required_checks(tmp_path) == ["proof", "governance"]


def test_the_setting_is_read_from_agk_toml(tmp_path):
    (tmp_path / "agk.toml").write_text('required_checks = ["proof", "build"]\n')
    assert common.required_checks(tmp_path) == ["proof", "build"]


@pytest.mark.parametrize(
    "value", ['"proof"', "[]", "[1]", '[""]', '["proof", ""]', '[["proof"]]', "true"]
)
def test_an_invalid_setting_is_refused_naming_the_setting(tmp_path, value):
    (tmp_path / "agk.toml").write_text(f"required_checks = {value}\n")
    with pytest.raises(common.CheckError) as err:
        common.required_checks(tmp_path)
    assert "required_checks" in str(err.value) and "agk.toml" in str(err.value)
    assert str(err.value).startswith("required_checks must be a list of check names")


# --- a pull request (rule 2) --------------------------------------------------------------------


def test_an_unlisted_failing_check_with_listed_green_checks_is_green():
    checks = [run("proof", 1), run("governance", 2), bad("preview-build")]
    assert decide(checks) == "agk:review"
    assert decide(checks, [status("deploy/preview", 3, "failure")]) == "agk:review"


def test_a_listed_failing_check_is_red_whatever_else_is_green():
    checks = [run("proof", 1), bad("governance"), run("preview-build", 3)]
    assert decide(checks) == "agk:ci-red"


def test_a_listed_check_that_has_not_reported_keeps_the_pull_request_running():
    assert decide([run("proof", 1)]) == "agk:ci-running"
    assert decide([run("preview-build", 3)]) == "agk:ci-running"
    assert decide([]) == "agk:ci-running"


def test_an_unlisted_running_check_does_not_hold_the_pull_request():
    checks = [run("proof", 1), run("governance", 2), run("preview-build", 3, None)]
    assert decide(checks) == "agk:review"


def test_a_listed_status_context_counts_and_an_unlisted_one_does_not():
    checks = [run("proof", 1), run("governance", 2)]
    assert decide(checks, [status("ci/legacy", 5, "pending")]) == "agk:review"
    assert decide(checks, [status("ci/legacy", 5, "pending")], ["proof", "ci/legacy"]) == (
        "agk:ci-running"
    )
    assert decide(checks, [status("ci/legacy", 5, "failure")], ["proof", "ci/legacy"]) == (
        "agk:ci-red"
    )


def test_a_project_can_list_one_more_check_and_it_then_counts():
    checks = [run("proof", 1), run("governance", 2), bad("preview-build")]
    assert decide(checks, required=[*REQUIRED, "preview-build"]) == "agk:ci-red"


def test_the_latest_run_of_a_listed_check_still_decides():
    checks = [run("proof", 1, "failure"), run("proof", 5), run("governance", 2)]
    assert decide(checks) == "agk:review"


def test_the_routers_own_job_is_never_judged_even_when_listed():
    checks = [run("proof", 1), run("governance", 2), run("agk-route", 3, "failure")]
    assert decide(checks, required=[*REQUIRED, "agk-route"]) == "agk:review"


# --- the default branch (rule 7) ----------------------------------------------------------------


def test_the_default_branch_ignores_an_unlisted_failing_check():
    checks = [run("proof", 1), run("governance", 2), bad("preview-build")]
    assert route.branch_state(checks, [], REQUIRED) == "green"
    assert route.branch_state([bad("proof"), run("governance", 2)], [], REQUIRED) == "red"
    assert route.branch_state([], [], REQUIRED) == "pending"
    assert route.branch_state(checks, [], [*REQUIRED, "preview-build"]) == "red"


def test_the_default_branch_waits_only_for_the_listed_checks_that_ran_there():
    """`proof` runs on pull requests only: its absence on main is not waited for."""
    red = [run("governance", 2, "failure")]
    assert route.branch_state(red, [], REQUIRED) == "red"
    assert route.branch_state([run("governance", 2)], [], REQUIRED) == "green"
    assert route.branch_state([], [], REQUIRED) == "pending"
    assert route.branch_state([bad("preview-build")], [], REQUIRED) == "pending"
    running = [run("governance", 2, None)]
    assert route.branch_state(running, [], REQUIRED) == "pending"
    assert route.branch_state([run("governance", 2), run("proof", 3, None)], [], REQUIRED) == (
        "pending"
    )


# --- a listed name covers its matrix runs (brief #2597, ADR-1056) -------------------------------

SUITE = [*REQUIRED, "kit-suite"]


def shards(*conclusions: str | None) -> list[dict]:
    return [run(f"kit-suite ({n})", 10 + n, c) for n, c in enumerate(conclusions, 1)]


def test_2597_a_failing_shard_of_a_listed_matrix_job_makes_the_default_branch_red():
    """REQ-071: brief #2597 answer 1: `kit-suite` listed judges `kit-suite (3)`."""
    checks = [run("governance", 2), *shards("success", "success", "failure", "success")]
    assert route.branch_state(checks, [], SUITE) == "red"
    name, _ = route.failing(checks, [], "acme/widgets", "abc", SUITE)
    assert name == "kit-suite (3)"


def test_2597_four_passing_shards_keep_the_default_branch_green():
    """REQ-071: brief #2597 answer 1: the shards alone are the listed name's report."""
    assert route.branch_state(shards("success", "success", "success", "success"), [], SUITE) == (
        "green"
    )
    running = shards("success", None, "success", "success")
    assert route.branch_state([run("governance", 2), *running], [], SUITE) == "pending"


def test_2597_a_name_that_only_begins_with_a_listed_name_is_ignored():
    """REQ-071: brief #2597 answer 2: `kit-suite-extra` and `kit-suite(1)` are other names."""
    checks = [run("governance", 2), bad("kit-suite-extra"), bad("kit-suite(1)"), bad("kit-suite ")]
    assert route.branch_state(checks, [], SUITE) == "green"
    assert route.failing(checks, [], "acme/widgets", "abc", SUITE)[0] == ""


def test_2597_a_pull_request_whose_listed_matrix_job_is_skipped_is_not_held_by_it():
    """REQ-071: brief #2597 answer 2: GitHub reports one `kit-suite` run, `skipped`, on a pull
    request (measured on pull request #2599's head): it counts as reported and is not red."""
    checks = [run("proof", 1), run("governance", 2), run("kit-suite", 3, "skipped")]
    assert decide(checks, required=SUITE) == "agk:review"
    assert decide([*checks, *shards("success", "failure")], required=SUITE) == "agk:ci-red"


def test_2597_a_listed_status_context_covers_its_matrix_contexts_too():
    """REQ-071: brief #2597 answer 2: a status context is matched the same way."""
    green = [run("governance", 2)]
    red = [status("ci/build (linux)", 7, "failure")]
    assert route.branch_state(green, red, [*REQUIRED, "ci/build"]) == "red"
    assert route.branch_state(green, red, REQUIRED) == "green"


def test_2597_a_project_without_the_job_is_unchanged():
    """REQ-071: brief #2597 answer 2: nothing listed, nothing new judged."""
    checks = [run("governance", 2), *shards("failure")]
    assert route.branch_state(checks, [], REQUIRED) == "green"


# Jobs of the governance workflow that run on a push to the default branch and may stay out of
# `required_checks`, each with its reason (brief #2597 answer 6). None today.
PUSH_EXEMPT: dict[str, str] = {}


def push_jobs(text: str) -> list[str]:
    """The jobs of a workflow TEXT whose job-level `if:` lets a push to the default branch run them
    (no `if:`, or one that names the `push` event or the default branch)."""
    jobs: dict[str, str] = {}
    name = None
    inside = False
    for line in text.splitlines():
        if line == "jobs:":
            inside = True
            continue
        if not inside:
            continue
        if line and not line.startswith(" "):
            break
        if line.startswith("  ") and not line.startswith("   ") and line.rstrip().endswith(":"):
            name = line.strip()[:-1]
            jobs[name] = ""
        elif name and line.startswith("    if:"):
            jobs[name] = line.split("if:", 1)[1]
    return [
        job for job, cond in jobs.items()
        if not cond or "'push'" in cond or "default_branch" in cond
    ]  # fmt: skip


@pytest.mark.xfail(
    strict=True, reason="Q-2597-1: agk.toml lists kit-suite once the merger's skipped read is ruled"
)
def test_2597_every_job_that_runs_on_a_push_to_the_default_branch_is_a_required_check():
    """REQ-071: brief #2597 answer 6: a job that can fail on main without raising the alarm."""
    root = Path(__file__).resolve().parents[2]
    text = (root / ".github" / "workflows" / "governance.yml").read_text(encoding="utf-8")
    jobs = push_jobs(text)
    assert "governance" in jobs and "kit-suite" in jobs
    required = set(common.required_checks(root))
    unjudged = sorted(j for j in jobs if j not in required and j not in PUSH_EXEMPT)
    assert unjudged == [], f"not in required_checks of agk.toml and not exempt: {unjudged}"


def test_2597_the_push_job_reader_sees_a_job_without_a_condition_and_skips_a_pull_request_one():
    """REQ-071: brief #2597 answer 6: the reader itself, on invented text."""
    text = (
        "on: [push]\njobs:\n  a:\n    runs-on: x\n  b:\n    if: github.event_name == 'push'\n"
        "  c:\n    if: github.event_name == 'pull_request'\n    runs-on: x\n"
    )
    assert push_jobs(text) == ["a", "b"]


def test_the_red_brief_names_a_listed_check_not_an_unlisted_one():
    checks = [bad("a-preview"), bad("proof")]
    name, _ = route.failing(checks, [], "acme/widgets", "abc", REQUIRED)
    assert name == "proof"


# --- the router end to end ----------------------------------------------------------------------


def test_the_router_labels_by_the_setting_of_the_project(proj, stub, tmp_path):
    (proj / "agk.toml").write_text('required_checks = ["proof"]\n')
    stub.pull(7, labels=["agk:ci-red"])
    stub.fixtures[f"repos/{route_repo()}/commits/{route_head()}/check-runs"] = {
        "total_count": 3,
        "check_runs": [ok("proof"), bad("governance"), bad("preview-build")],
    }
    event = {"pull_request": {"number": 7}, "repository": REPO_INFO}
    proc = run_router(proj, stub, tmp_path, "pull_request", event)
    assert proc.returncode == 0
    added = [w for w in stub.writes() if w[0] == "POST" and w[1].endswith("/issues/7/labels")]
    assert added and "agk:review" in " ".join(added[0][2])


def test_the_router_refuses_an_invalid_setting_and_writes_no_label(proj, stub, tmp_path):
    (proj / "agk.toml").write_text('required_checks = "proof"\n')
    stub.pull(7)
    event = {"pull_request": {"number": 7}, "repository": REPO_INFO}
    proc = run_router(proj, stub, tmp_path, "pull_request", event)
    assert proc.returncode == 1 and "required_checks" in proc.stdout
    assert "proof" not in proc.stdout.replace("required_checks", "")
    assert stub.writes() == []


def test_a_red_unlisted_check_on_the_default_branch_opens_no_brief(proj, stub, tmp_path):
    from test_route_red import branch, issue_writes, issues, push

    branch(stub, [ok("proof"), ok("governance"), bad("preview-build")])
    issues(stub)
    assert push(proj, stub, tmp_path).returncode == 0
    assert issue_writes(stub) == []
    branch(stub, [ok("proof"), bad("governance"), bad("preview-build")])
    push(proj, stub, tmp_path)
    (opened,) = issue_writes(stub)
    assert "governance" in " ".join(opened[2]) and "preview-build" not in " ".join(opened[2])


def test_main_with_governance_red_and_no_proof_run_opens_the_issue_and_green_closes_it(
    proj, stub, tmp_path
):
    from test_route_red import branch, issue_writes, issues, push, red_issue

    branch(stub, [bad("governance")])
    issues(stub)
    push(proj, stub, tmp_path)
    (opened,) = issue_writes(stub)
    assert opened[0] == "POST" and "governance" in " ".join(opened[2])
    branch(stub, [ok("governance")])
    issues(stub, red_issue(9))
    push(proj, stub, tmp_path)
    assert [w[2] for w in issue_writes(stub)[1:]] == [
        ["-f", "state=closed", "-f", "state_reason=completed"]
    ]


def test_main_with_no_listed_check_reported_opens_and_closes_nothing(proj, stub, tmp_path):
    from test_route_red import branch, issue_writes, issues, push, red_issue

    branch(stub, [bad("preview-build")])
    issues(stub, red_issue(9))
    push(proj, stub, tmp_path)
    assert issue_writes(stub) == []


def route_repo() -> str:
    from test_route import REPO

    return REPO


def route_head() -> str:
    from test_route import HEAD

    return HEAD
