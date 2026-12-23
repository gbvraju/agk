"""CI runs only where it can change a result (brief #216): the texts of the three workflows.

proof no longer runs on `edited`; governance runs on `edited` only the steps that read the pull
request body; both cancel a superseded run; proof reports success for a status-only final commit
without running the suite; the router starts a job only for a comment that can change a state.
Workflow files checked as text, saved event payloads for the router. The required check names
`proof` and `governance` are unchanged. No network.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"


def workflow(name: str) -> str:
    """Read when a test runs: a copy of the kit tests in a project has no `.github/workflows`."""
    return (WORKFLOWS / name).read_text(encoding="utf-8")


def steps(text: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for block in re.split(r"(?m)^      - ", text)[1:]:
        name = re.search(r"(?m)^(?:name: )?(.+)$", block.split("\n", 1)[0] + "\n")
        title = re.search(r"(?m)^\s*name: (.+)$", block) if not block.startswith("name:") else None
        label = (
            block.split("\n", 1)[0].removeprefix("name: ")
            if block.startswith("name:")
            else (title.group(1) if title else (name.group(1) if name else ""))
        )
        found[label.strip().strip('"')] = block
    return found


def types_of(text: str) -> set[str]:
    match = re.search(r"pull_request:\s*\n\s*types:\s*\[([^\]]*)\]", text)
    assert match
    return {t.strip() for t in match.group(1).split(",")}


# --- proof (answers 1, 3 and 4) -----------------------------------------------------------------


def test_proof_no_longer_runs_when_the_description_is_edited():
    """Brief #216 answer 1: a body cannot change a test (brief #283: a draft made ready runs)."""
    types = {"opened", "synchronize", "reopened", "ready_for_review"}
    assert types_of(workflow("proof.yml")) == types


def test_proof_and_governance_keep_their_job_names():
    """Brief #216 principle: the required check names stay."""
    assert re.search(r"^name: proof$", workflow("proof.yml"), flags=re.M)
    assert re.search(r"^jobs:\n  proof:\n", workflow("proof.yml"), flags=re.M)
    assert re.search(r"^name: governance$", workflow("governance.yml"), flags=re.M)
    assert re.search(r"^jobs:\n  governance:\n", workflow("governance.yml"), flags=re.M)


def test_proof_cancels_the_run_on_a_superseded_commit():
    """Brief #216 answer 3: one group per pull request, the older run cancelled; brief #972: a
    merge queue commit has its own group and is never cancelled; brief #1809 answer 1 (ADR-0753):
    a draft payload has a group of its own, `proof-<n>-draft`."""
    group, cancel = concurrency(workflow("proof.yml"))
    assert group == (
        "${{ github.event.pull_request.draft && "
        "format('proof-{0}-draft', github.event.pull_request.number) || "
        "format('proof-{0}', github.event.pull_request.number || github.sha) }}"
    )
    assert cancel == "${{ github.event_name == 'pull_request' }}"


def test_governance_cancels_a_superseded_run_of_a_pull_request_and_never_a_push():
    """Brief #216 answer 3: a push to the default branch is never cancelled; every pull request
    run cancels a superseded run of its own group (brief #1371, ADR-0576)."""
    block = (
        workflow("governance.yml")
        .split("\nconcurrency:\n", 1)[1]
        .split("\n\n", 1)[0]
        .split("\njobs:", 1)[0]
    )
    assert "cancel-in-progress: ${{ github.event_name == 'pull_request' }}" in block
    assert "github.event.pull_request.number || github.sha" in block


def test_a_description_edit_cannot_cancel_the_full_governance_run():
    """Brief #216 answer 3, as brief #1371 answer 1 changed it (ADR-0576): an `edited` run has a
    group of its own, `governance-<n>-edited`, so a body edit during a full run neither cancels it
    nor replaces a pending full run, and the partial run reports the check after it."""
    block = workflow("governance.yml").split("\nconcurrency:\n", 1)[1].split("\njobs:", 1)[0]
    group = re.search(r"(?m)^  group: (.+)$", block)
    assert group and "format('governance-{0}-edited', github.event.pull_request.number)" in (
        group.group(1)
    )


def test_proof_decides_the_status_only_commit_with_one_get_and_the_script():
    """Brief #216 answer 4: the GET is in the workflow, the decision in the script."""
    assert "scripts/agk/status_only.py" in workflow("proof.yml")
    assert re.search(
        r"^permissions:\n  contents: read\n  checks: read\n", workflow("proof.yml"), flags=re.M
    )
    assert workflow("proof.yml").count("gh api --method GET") == 1
    assert "secrets." not in workflow("proof.yml") and "pull_request_target" not in workflow(
        "proof.yml"
    ).replace("never pull_request_target", "")


def test_the_suite_step_is_skipped_for_a_status_only_commit_and_still_reports_one_outcome():
    """Brief #216 answer 4: exactly one `outcome:` step succeeds, `skipped`, for a skipped run."""
    blocks = steps(workflow("proof.yml"))
    run = blocks["Red-then-green"]
    assert "steps.status.outputs.skip != 'true'" in run
    skipped = next(b for n, b in blocks.items() if n == "outcome: skipped")
    assert "steps.status.outputs.skip == 'true'" in skipped
    assert "steps.proof.outputs.outcome == 'skipped'" in skipped
    for outcome in ("proven", "not-proven", "unknown"):
        block = next(b for n, b in blocks.items() if n.startswith(f"outcome: {outcome}"))
        assert "steps.status.outputs.skip" not in block


def test_proof_with_an_unreadable_parent_check_runs_in_full():
    """Brief #216 answer 4: a failed GET leaves the conclusion empty, and an empty one runs."""
    block = steps(workflow("proof.yml"))["Status-only final commit"]
    assert "|| true" in block or "|| echo" in block


# --- governance on an edited description (answer 2) ----------------------------------------------

BODY_STEPS = {
    "Latest full run",
    "Base of the merge ref",
    "PR body file",
    "PR comments",
    "PR states and open pull requests",
    "check_protected_changes",  # reads `Covered-by:` (brief #545, ADR-0271)
    "Record comments",  # the Final comments check_protected_changes reads (brief #557, ADR-0277)
    "check_specs",
    "check_pr_mode",
    "Open briefs",
    "PR body shape",
    "PR draft state",  # the draft state the body check reads, at run time (brief #1174, ADR-0499)
}


def governance_job(text: str) -> str:
    """The job `governance` alone, up to the next job: the job `kit-suite` runs on a push only and
    has its own tests (brief #2437 Q-2437-5, ADR-1015 decision 7)."""
    return re.split(r"\n  (?=\S)", text.split("\njobs:\n  governance:\n", 1)[1], maxsplit=1)[0]


def test_governance_runs_only_the_steps_that_read_the_body_when_the_description_is_edited():
    """Brief #216 answer 2: the others carry `github.event.action != 'edited'`."""
    found = steps(governance_job(workflow("governance.yml")))
    for name, block in found.items():
        head = block.split("\n        run:", 1)[0].split("\n        uses:", 1)[0]
        skipped = "github.event.action != 'edited'" in head
        if name in BODY_STEPS or name.startswith("uses: actions/") or name == "Paused":
            assert not skipped, name
        elif name not in ("Secret scan",):
            assert skipped, name
    assert "github.event.action != 'edited'" in found["Secret scan"]


def governance_or_proposal() -> str:
    """The proposed governance workflow while a pull request carries one (ADR-0505), else the
    workflow itself (brief #2427, ADR-0997)."""
    proposal = ROOT / ".agk" / "workflow-proposals" / "governance.yml"
    if proposal.is_file():
        return proposal.read_text(encoding="utf-8")
    return workflow("governance.yml")


def test_governance_still_runs_every_step_on_a_commit():
    """Brief #216 principle: no check that runs today is lost on a commit that can change it."""
    prefixes = ("check_", "reviewers", "front_door_")
    full = [n for n in steps(governance_or_proposal()) if n.startswith(prefixes)]
    # check_licence_notice: brief #1419, ADR-0596; the three front-door steps: brief #2427
    assert len(full) == 21
    assert types_of(governance_or_proposal()) >= {"opened", "synchronize", "reopened", "edited"}


def test_2427_the_front_door_steps_follow_acceptance_and_skip_an_edited_description():
    """REQ-055 AC3 (brief #2427 answer 4): three steps after check_acceptance, each skipped on an
    edited description, the dated two passing the run's `date -u`."""
    found = steps(governance_or_proposal())
    names = list(found)
    at = names.index("check_acceptance")
    expected = ["front_door_discovery", "front_door_research", "front_door_design"]
    assert names[at + 1 : at + 4] == expected
    subs = ("check-discovery", "check-research", "check-design")
    for name, sub in zip(expected, subs, strict=True):
        block = found[name]
        assert "github.event.action != 'edited'" in block, name
        assert f"python scripts/agk/front_door.py {sub}" in block, name
        assert ('--date "$(date -u +%F)"' in block) == (sub != "check-discovery"), name


def test_the_checks_that_take_the_body_are_in_the_kept_set():
    """Brief #216 answer 2: every step with `--body` runs on an edited description."""
    for name, block in steps(workflow("governance.yml")).items():
        if "--body" in block or "PR_BODY" in block:
            assert name in BODY_STEPS, name


# --- the router on comments (answer 5) -----------------------------------------------------------

# brief #836 answer 1 (ADR-0383): `Final:` starts it only when edited
PREFIXES = (
    "Verdict:",
    "Approve:",
    "Final:",
    "Approval:",
    "Correction:",
    "Assign:",
    "Request:",
    # brief #1101 answer 2 (ADR-0471): asks, answers and hand-overs
    "Owner needed:",
    "Question:",
    "Maintainer answer:",
    "Report:",
    # brief #1554 answer 3 (ADR-0654): the steward's evidence answer
    "Answer:",
)


def router_condition() -> str:
    return workflow("agk-route.yml").split("    if: ", 1)[1].split("\n", 1)[0]


def runs_for(event: str, body: str | None = None) -> bool:
    """The job-level `if` evaluated by hand on a saved event: the first line starts a prefix."""
    cond = router_condition()
    prefixes = re.findall(r"startsWith\(github\.event\.comment\.body, '([^']+)'\)", cond)
    assert tuple(prefixes) == PREFIXES
    prefixes.remove("Final:")  # a new comment; the edited one is in test_merger_edited_verdict.py
    return event != "issue_comment" or any((body or "").startswith(p) for p in prefixes)


@pytest.mark.parametrize(
    "body",
    [
        "Verdict: cleared abc1234",
        "Approve: abc1234 SPEC-0001",
        "Approval: SPEC-0001 docs/specs/x.md Draft -> Approved",
        "Correction: a; b",
        # brief #1101 answer 2 (ADR-0471): an ask, an answer and a hand-over now change a state
        "Report: abc1234 handing over: six hours",
        "Question: Q-1 for the maintainers: why",
        "Owner needed: a ruling",
        "Maintainer answer: yes",
    ],
)
def test_the_router_runs_for_a_comment_that_can_change_a_state(body):
    """Brief #216 answer 5."""
    assert runs_for("issue_comment", body)


@pytest.mark.parametrize(
    "body",
    [
        "Progress: abc1234 done 1/6",
        "taken: builder-c 2026-10-25",
        "a note",
        " Verdict: x",
        "verdict: cleared x",
        "",
    ],
)
def test_the_router_starts_no_job_for_a_comment_that_changes_no_state(body):
    """Brief #216 answer 5: progress lines, takes and notes (reports and questions route since
    brief #1101, ADR-0471)."""
    assert not runs_for("issue_comment", body)


def test_the_router_still_runs_for_the_other_events():
    """Brief #216 answer 5: pull request, workflow run and push are not comments."""
    for event in ("pull_request", "workflow_run", "push"):
        assert runs_for(event)
    assert (
        "github.event_name != 'push' || github.ref_name == github.event.repository.default_branch"
        in router_condition()
    )


def test_the_router_keeps_its_triggers_and_permissions():
    """Brief #216: only the job's `if` changes."""
    assert re.search(r"issue_comment:\n    types: \[created, edited\]", workflow("agk-route.yml"))
    assert "permissions:\n  contents: read\n  pull-requests: write" in workflow("agk-route.yml")


# --- a draft's push starts two jobs, not five (brief #369, ADR-0207) -----------------------------
#
# GitHub bills every job as at least one whole minute. The jobs an event starts are read from the
# workflow files: the `on:` triggers, each job's `if:` (evaluated by hand on a saved event), and the
# router's `workflow_run` wake for each finished governance or proof run (a run whose every job was
# skipped concludes `skipped`).

KIT = ("governance.yml", "proof.yml", "agk-route.yml")


class Ctx:
    """A payload read by attribute, as a GitHub expression reads it; a missing key is empty."""

    def __init__(self, data):
        self.data = data

    def __getattr__(self, key: str):
        value = self.data.get(key) if isinstance(self.data, dict) else None
        return Ctx(value) if isinstance(value, dict) or value is None else value

    def __bool__(self) -> bool:
        return bool(self.data)

    def __eq__(self, other) -> bool:
        return isinstance(other, Ctx) and self.data == other.data

    def __ne__(self, other) -> bool:
        return not self == other

    def __hash__(self) -> int:
        return 0


def starts_with(text, prefix) -> bool:
    return isinstance(text, str) and text.startswith(prefix)


def holds(condition: str, github: dict, variables: dict | None = None) -> bool:
    """A job-level `if:` of these workflows, evaluated on one event (a test reading, not GitHub);
    VARIABLES are the repository variables `vars.<NAME>` reads (brief #1554), none by default, and
    `cancelled()` is false (the run was not cancelled)."""
    expression = condition.strip().removeprefix("${{").removesuffix("}}")
    return bool(evaluate(expression, github, variables))


def evaluate(expression: str, github: dict, variables: dict | None = None):
    """One GitHub expression (the text inside `${{ }}`) evaluated on one event, as `holds` reads it;
    `format()` fills `{0}`, `{1}` as GitHub does (brief #1809)."""
    expr = expression.strip()
    expr = expr.replace("||", " or ").replace("&&", " and ")
    expr = re.sub(r"!(?!=)", " not ", expr)
    expr = re.sub(r"\btrue\b", "True", re.sub(r"\bfalse\b", "False", expr))
    expr = expr.replace("startsWith(", "starts_with(")
    names = {
        "github": Ctx(github),
        "vars": Ctx(variables or {}),
        "starts_with": starts_with,
        "cancelled": lambda: False,
        "format": lambda text, *args: text.format(*args),
    }
    return eval(expr, {"__builtins__": {}}, names)  # nosec B307 - the kit's own workflow text


def concurrency(text: str) -> tuple[str, str]:
    """The `group:` and `cancel-in-progress:` values of a workflow's top-level `concurrency:`."""
    block = text.split("\nconcurrency:\n", 1)[1].split("\njobs:", 1)[0]
    group = re.search(r"(?m)^  group: (.+)$", block)
    cancel = re.search(r"(?m)^  cancel-in-progress: (.+)$", block)
    assert group and cancel
    return group.group(1).strip(), cancel.group(1).strip()


def resolved(value: str, github: dict):
    """A `group:` or `cancel-in-progress:` value on one event: each `${{ }}` evaluated, the text
    around it kept; a value that is one expression keeps its type."""
    whole = re.fullmatch(r"\$\{\{(.+)\}\}", value)
    if whole:
        return evaluate(whole.group(1), github)
    if "${{" not in value:
        return {"true": True, "false": False}.get(value, value)
    return re.sub(r"\$\{\{(.+?)\}\}", lambda m: str(evaluate(m.group(1), github)), value)


def triggers(text: str) -> dict[str, dict[str, list[str]]]:
    """`on:` of a workflow: each event and its `types:` and `workflows:` lists."""
    block = text.split("\non:\n", 1)[1].split("\n\n", 1)[0]
    found: dict[str, dict[str, list[str]]] = {}
    event = ""
    for line in block.splitlines():
        top = re.match(r"^  ([a-z_]+):\s*$", line)
        if top:
            event = top.group(1)
            found[event] = {}
            continue
        key = re.match(r"^    (types|workflows): \[([^\]]*)\]", line)
        if key and event:
            found[event][key.group(1)] = [x.strip() for x in key.group(2).split(",")]
    return found


def job_conditions(text: str) -> list[str]:
    """The job-level `if:` of each job (always true when a job has none)."""
    jobs = text.split("\njobs:\n", 1)[1]
    out = []
    for block in re.split(r"(?m)^  (?=[a-z][\w-]*:\n)", jobs)[1:]:
        cond = re.search(r"(?m)^    if: (.+)$", block)
        out.append(cond.group(1) if cond else "true")
    return out


def started(text: str, github: dict) -> int:
    on = triggers(text).get(github["event_name"])
    if on is None:
        return 0
    action = github["event"].get("action")
    if "types" in on and action not in on["types"]:
        return 0
    if github["event_name"] == "workflow_run":
        if github["event"]["workflow_run"]["name"] not in on.get("workflows", []):
            return 0
    return sum(holds(c, github) for c in job_conditions(text))


def name_of(text: str) -> str:
    found = re.search(r"(?m)^name: (.+)$", text)
    assert found
    return found.group(1).strip()


def pr_event(action: str, draft: bool) -> dict:
    pull = {"number": 7, "draft": draft, "merged": False}
    return {
        "event_name": "pull_request",
        "ref_name": "7/merge",
        "event": {"action": action, "pull_request": pull, "repository": {"default_branch": "main"}},
    }


def comment_event(body: str) -> dict:
    issue = {"number": 7, "pull_request": {"url": "x"}}
    event = {"action": "created", "comment": {"body": body}, "issue": issue}
    event["repository"] = {"default_branch": "main"}
    return {"event_name": "issue_comment", "ref_name": "main", "event": event}


def jobs_started(github: dict) -> dict[str, int]:
    """The jobs one event starts, by workflow, the router's wakes counted under `agk-route wake`."""
    texts = {n: workflow(n) for n in KIT}
    count = {n: started(texts[n], github) for n in KIT}
    count["agk-route wake"] = 0
    for name in ("governance.yml", "proof.yml"):
        if triggers(texts[name]).get(github["event_name"]) is None:
            continue
        on = triggers(texts[name])[github["event_name"]]
        if "types" in on and github["event"].get("action") not in on["types"]:
            continue
        run = {"name": name_of(texts[name]), "conclusion": "success" if count[name] else "skipped"}
        wake = {
            "event_name": "workflow_run",
            "ref_name": "main",
            "event": {
                "action": "completed",
                "workflow_run": {**run, "pull_requests": [{"number": 7}]},
                "repository": {"default_branch": "main"},
            },
        }
        count["agk-route wake"] += started(texts["agk-route.yml"], wake)
    return count


@pytest.mark.parametrize(
    ("label", "github", "total"),
    [
        ("draft push", pr_event("synchronize", True), 2),
        ("draft edit", pr_event("edited", True), 2),
        ("ready push", pr_event("synchronize", False), 5),
        ("ready edit", pr_event("edited", False), 2),
        ("ready_for_review", pr_event("ready_for_review", False), 4),
        ("verdict comment", comment_event("Verdict: cleared abc1234"), 1),
    ],
)
def test_the_jobs_each_event_starts(label, github, total):
    """REQ-039: brief #369 answer 5 (2, 2, unchanged, 2, unchanged, unchanged)."""
    assert sum(jobs_started(github).values()) == total, (label, jobs_started(github))


def test_a_draft_push_starts_governance_and_its_one_router_wake():
    """REQ-039: brief #369 answers 1 and 2 (proof and the router's own run do not start)."""
    count = jobs_started(pr_event("synchronize", True))
    assert count == {"governance.yml": 1, "proof.yml": 0, "agk-route.yml": 0, "agk-route wake": 1}
    for action in ("opened", "reopened"):
        assert jobs_started(pr_event(action, True))["proof.yml"] == 0, action
        assert jobs_started(pr_event(action, True))["agk-route.yml"] == 0, action


def test_a_ready_pull_request_keeps_every_job():
    """REQ-039: brief #369 answer 3 (a ready push: governance, proof, the router and two wakes)."""
    count = jobs_started(pr_event("synchronize", False))
    assert count == {"governance.yml": 1, "proof.yml": 1, "agk-route.yml": 1, "agk-route wake": 2}
    ready = jobs_started(pr_event("ready_for_review", False))
    assert ready == {"governance.yml": 1, "proof.yml": 1, "agk-route.yml": 0, "agk-route wake": 2}


def test_proof_skips_a_draft_at_job_level():
    """REQ-039: brief #369 answer 1 (`if:` on the job, so no runner starts for a draft)."""
    (condition,) = job_conditions(workflow("proof.yml"))
    assert "github.event.pull_request.draft" in condition
    assert not holds(condition, pr_event("synchronize", True))
    assert holds(condition, pr_event("synchronize", False))
    assert holds(condition, pr_event("ready_for_review", False))


def test_the_router_starts_no_job_for_a_skipped_run_or_a_draft_event():
    """REQ-039: brief #369 answer 2."""
    condition = router_condition()
    assert "github.event.workflow_run.conclusion != 'skipped'" in condition
    assert "github.event.pull_request.draft" in condition
    assert "edited" not in triggers(workflow("agk-route.yml"))["pull_request"]["types"]
    for conclusion, runs in (("skipped", False), ("success", True), ("failure", True)):
        wake = {
            "event_name": "workflow_run",
            "ref_name": "main",
            "event": {
                "workflow_run": {"name": "proof", "conclusion": conclusion},
                "repository": {"default_branch": "main"},
            },
        }
        assert holds(condition, wake) is runs, conclusion


def test_a_merge_and_a_push_to_the_default_branch_still_start_the_router():
    """REQ-039: brief #369 answer 3 (merges and default-branch pushes keep their job)."""
    merged = pr_event("closed", False)
    merged["event"]["pull_request"]["merged"] = True
    assert jobs_started(merged)["agk-route.yml"] == 1
    push = {
        "event_name": "push",
        "ref_name": "main",
        "event": {"repository": {"default_branch": "main"}},
    }
    assert jobs_started(push)["agk-route.yml"] == 1
    for prefix in PREFIXES:
        want = 0 if prefix == "Final:" else 1  # a new `Final:` comment; brief #836 answer 1
        assert jobs_started(comment_event(f"{prefix} x"))["agk-route.yml"] == want, prefix


def test_a_skipped_proof_run_never_reports_green_over_a_failed_run_of_the_same_head():
    """REQ-039: brief #369 answer 5 (route.py ignores a skipped run while the name has another)."""
    import sys

    sys.path.insert(0, str(ROOT / "scripts" / "agk"))
    import route

    failed = {"id": 1, "name": "proof", "status": "completed", "conclusion": "failure"}
    skipped = {"id": 2, "name": "proof", "status": "completed", "conclusion": "skipped"}
    green = {"id": 3, "name": "governance", "status": "completed", "conclusion": "success"}
    assert {r["id"] for r in route.latest_runs([failed, skipped, green])} == {1, 3}
    facts = {
        "head": "a" * 40,
        "mergeable_state": "clean",
        "checks": [green, skipped, failed],
        "statuses": [],
        "comments": [],
        "reviews": [],
        "authors": ["boss"],
        "approvers": ["maintainer"],
        "author": "builder",
        "files": [],
        "commit": {},
    }
    assert route.decide(facts) == "agk:ci-red"


def test_the_workflows_say_why():
    """REQ-039: brief #369 answer 4 (the comments name the brief and the billed minute)."""
    for name in ("proof.yml", "agk-route.yml"):
        head = workflow(name).split("\njobs:\n", 1)[0]
        assert "brief #369" in head, name
        assert "minute" in head, name


# --- a draft's skipped run never cancels the ready run (brief #1809, ADR-0753) -------------------
#
# GitHub admits a run to its concurrency group, and cancels the older run there, before it reads the
# job's `if:`. A draft payload whose job only skips must therefore never share a cancelling group
# with a ready payload of the same pull request (#1808's head: `ready_for_review` and a draft
# `synchronize` within milliseconds, proof `skipped, cancelled`).

RACE = (pr_event("ready_for_review", False), pr_event("synchronize", True))


def draft_race(text: str) -> bool:
    """True when a workflow skips a draft at job level and a draft run can cancel a ready run of the
    same pull request: both events in one group, with `cancel-in-progress` true."""
    if "\nconcurrency:\n" not in text:
        return False
    if not any("github.event.pull_request.draft" in c for c in job_conditions(text)):
        return False
    group, cancel = concurrency(text)
    ready, draft = RACE
    if not resolved(cancel, draft):
        return False
    return resolved(group, ready) == resolved(group, draft)


def test_a_draft_run_and_a_ready_run_of_one_pull_request_fall_in_two_groups():
    """REQ-039: brief #1809 answers 1 and 6 (the fixture of two events, same number)."""
    group, cancel = concurrency(workflow("proof.yml"))
    ready, draft = RACE
    assert resolved(group, ready) == "proof-7"
    assert resolved(group, draft) == "proof-7-draft"
    assert resolved(cancel, ready) is True and resolved(cancel, draft) is True
    # a ready run still cancels an older ready run, a draft run an older draft run
    assert resolved(group, pr_event("synchronize", False)) == "proof-7"
    assert resolved(group, pr_event("reopened", False)) == "proof-7"
    assert resolved(group, pr_event("opened", True)) == "proof-7-draft"


def test_a_merge_queue_run_keeps_its_own_group_and_is_never_cancelled():
    """REQ-039: brief #1809 answer 1 (`merge_group` keeps its sha group, brief #972)."""
    group, cancel = concurrency(workflow("proof.yml"))
    queue = {
        "event_name": "merge_group",
        "sha": "b" * 40,
        "ref_name": "gh-readonly-queue/main/pr-7-x",
        "event": {"action": "checks_requested", "repository": {"default_branch": "main"}},
    }
    assert resolved(group, queue) == "proof-" + "b" * 40
    assert resolved(cancel, queue) is False


def test_the_draft_skip_of_proof_is_unchanged():
    """REQ-039: brief #1809 answer 2 (a draft still starts no proof job, brief #369)."""
    from test_actions_gates import today

    # the condition after the `AGK_ACTIONS` gate (brief #2411, ADR-0994)
    assert today("proof.yml", "proof") == (
        "${{ github.event_name != 'pull_request' || !github.event.pull_request.draft }}"
    )


INVENTED = """name: example
on:
  pull_request:
    types: [opened, synchronize, ready_for_review]

concurrency:
  group: example-${{ github.event.pull_request.number }}
  cancel-in-progress: true

jobs:
  example:
    if: ${{ !github.event.pull_request.draft }}
    runs-on: ubuntu-latest
    steps:
      - run: echo example.com
"""


def test_the_guard_finds_a_draft_skip_that_shares_one_cancelling_group():
    """REQ-039: brief #1809 answer 3 (an invented workflow with a draft skip and one group)."""
    assert draft_race(INVENTED)
    assert not draft_race(INVENTED.replace("cancel-in-progress: true", "cancel-in-progress: false"))
    separated = INVENTED.replace(
        "example-${{ github.event.pull_request.number }}",
        "example-${{ github.event.pull_request.number }}-${{ github.event.pull_request.draft }}",
    )
    assert not draft_race(separated)
    assert not draft_race(INVENTED.replace("!github.event.pull_request.draft", "true"))


def test_no_workflow_lets_a_skipped_draft_run_cancel_a_ready_run():
    """REQ-039: brief #1809 answer 3 (every workflow with a job-level draft skip, by file)."""
    raced = [p.name for p in sorted(WORKFLOWS.glob("*.yml")) if draft_race(p.read_text("utf-8"))]
    assert raced == [], f"a draft run can cancel a ready run (ADR-0753): {raced}"
