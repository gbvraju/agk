"""Every job of every kit workflow reads `AGK_ACTIONS` in its `if:` (brief #2411, ADR-0994).

ADR-0653 decision 8, amendment 190 build (b): `off` starts no kit job; `events` starts only the
router's and the merger's comment jobs; unset, `full` or any other value runs every job as before.
Each job's `if:` is `${{ <gate> && (<the condition it had>) }}`, or `${{ <gate> }}` for a job that
had none. While a proposal waits at `.agk/workflow-proposals/<name>.yml` for the owner's
`/agk:workflow-apply` (ADR-0505), a workflow is read from the proposal (Q-1555b-2), else from
`.github/workflows/`. The gate is evaluated on saved event payloads (a test reading, not GitHub).
No network.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"
PROPOSALS = ROOT / ".agk" / "workflow-proposals"

OFF = "vars.AGK_ACTIONS != 'off'"
EVENTS = "vars.AGK_ACTIONS != 'events'"
COMMENT_ONLY = "(vars.AGK_ACTIONS != 'events' || github.event_name == 'issue_comment')"
# The two jobs a comment may still start under `events` (answer 2).
COMMENT_JOBS = {("agk-route.yml", "agk-route"), ("merger.yml", "merger")}
# The kit's workflows and their jobs as the brief traced them on main 3f7f4f79, and the dependency
# scan that main 307f281 added (brief #2434; gated here by answer 8, the class stays closed).
KIT_JOBS = {
    "agk-brief.yml": ["agk-brief"],
    "agk-route.yml": ["agk-route"],
    "agk-tag.yml": ["agk-tag"],
    "dependency-scan.yml": ["dependency-scan"],
    "drift-audit.yml": ["report", "file"],
    "governance.yml": ["governance", "kit-suite"],  # the kit's shards (brief #2437, ADR-1015)
    "merger.yml": ["merger", "sweep-gate", "sweep"],
    "metrics.yml": ["metrics"],
    "product-report.yml": ["product-report"],
    "proof.yml": ["proof"],
}
# Another case (`Off`) is left out: GitHub compares strings ignoring case (verify, Q-2411-2), which
# this evaluator does not model.
VALUES = (None, "full", "events", "off", "typo")


def workflow_text(name: str) -> str:
    """The workflow as it will be: the proposal when one waits, else the installed file."""
    proposal = PROPOSALS / name
    return (proposal if proposal.is_file() else WORKFLOWS / name).read_text(encoding="utf-8")


def gate_of(name: str, job: str) -> str:
    return f"{OFF} && " + (COMMENT_ONLY if (name, job) in COMMENT_JOBS else EVENTS)


def jobs(text: str) -> dict[str, str | None]:
    """Each job id and its job-level `if:` (None when it has none)."""
    body = text.split("\njobs:\n", 1)[1]
    parts = re.split(r"(?m)^  ([a-z][\w-]*):\n", body)
    found: dict[str, str | None] = {}
    for i in range(1, len(parts), 2):
        cond = re.search(r"(?m)^    if: (.+)$", parts[i + 1])
        found[parts[i]] = cond.group(1) if cond else None
    return found


def split_gate(name: str, job: str, condition: str) -> str | None:
    """The condition the job had before the gate (None when it had none); fails the test when
    the `if:` is not the gate followed by that condition."""
    gate = gate_of(name, job)
    if condition == f"${{{{ {gate} }}}}":
        return None
    head, tail = f"${{{{ {gate} && (", ") }}"
    assert condition.startswith(head) and condition.endswith(tail), (name, job, condition)
    return condition[len(head) : -len(tail)]


def today(name: str, job: str) -> str | None:
    """The `if:` a job had before the gate, as `${{ ... }}`; for the tests that read it."""
    condition = jobs(workflow_text(name))[job]
    if condition is None:
        return None
    if "AGK_ACTIONS" not in condition:
        return condition
    inner = split_gate(name, job, condition)
    return None if inner is None else f"${{{{ {inner} }}}}"


def gate_holds(name: str, job: str, github: dict, value: str | None) -> bool:
    """The gate of the job as its file writes it, on one event, for one value of the variable."""
    from test_ci_saving import holds

    variables = {} if value is None else {"AGK_ACTIONS": value}
    condition = jobs(workflow_text(name))[job] or ""
    inner = split_gate(name, job, condition)  # the file's own gate, with today's condition true
    gate = condition if inner is None else condition.replace(f"&& ({inner}) }}}}", "&& (true) }}")
    return holds(gate, github, variables)


def event(name: str) -> dict:
    """A saved payload of event NAME on the default branch (or a ready pull request)."""
    repository = {"default_branch": "main"}
    payloads = {
        "issue_comment": {
            "action": "created",
            "comment": {"body": "Verdict: cleared abc1234"},
            "issue": {"number": 7, "pull_request": {"url": "x"}},
        },
        "pull_request": {"action": "synchronize", "pull_request": {"number": 7, "draft": False}},
        "push": {},
        "schedule": {},
        "workflow_dispatch": {"inputs": {"pr": ""}},
        "workflow_run": {"workflow_run": {"name": "governance", "conclusion": "success"}},
        "merge_group": {},
        "status": {"context": "agk/verdict", "state": "success"},
        "issues": {"action": "labeled", "issue": {"labels": [{"name": "agk-brief"}]}},
    }
    ref = "7/merge" if name == "pull_request" else "main"
    return {
        "event_name": name,
        "ref_name": ref,
        "event": {**payloads[name], "repository": repository},
    }


EVENTS_ALL = (
    "issue_comment",
    "pull_request",
    "push",
    "schedule",
    "workflow_dispatch",
    "workflow_run",
    "merge_group",
    "status",
    "issues",
)


def test_2411_the_kit_has_the_nine_workflows_and_their_jobs():
    """REQ-039 AC1: brief #2411 evidence (the nine workflows the brief traced and the
    dependency scan main added since, the jobs the gate covers)."""
    names = {p.name for p in WORKFLOWS.glob("*.yml")} | {p.name for p in PROPOSALS.glob("*.yml")}
    assert names == set(KIT_JOBS)
    for name, ids in KIT_JOBS.items():
        assert list(jobs(workflow_text(name))) == ids, name


def test_2411_every_job_of_every_workflow_carries_its_gate_first():
    """REQ-039 AC1: brief #2411 answers 1, 2 and 8 (the class stays closed: a job added later
    without the gate fails here)."""
    names = {p.name for p in WORKFLOWS.glob("*.yml")} | {p.name for p in PROPOSALS.glob("*.yml")}
    for name in sorted(names):
        for job, condition in jobs(workflow_text(name)).items():
            assert condition is not None, (name, job)
            inner = split_gate(name, job, condition)
            assert inner is None or "AGK_ACTIONS" not in inner, (name, job)


def test_2411_a_proposal_keeps_every_other_line_and_the_old_condition_word_for_word():
    """REQ-039 AC1: brief #2411 answer 2 (today's conditions stay word for word) and answer 4
    (each proposal is the whole file); a head without proposals has nothing to compare."""
    for proposal in sorted(PROPOSALS.glob("*.yml")):
        installed = (WORKFLOWS / proposal.name).read_text(encoding="utf-8")
        if "AGK_ACTIONS" in installed:
            continue  # applied already: the other tests read it
        new, old = proposal.read_text(encoding="utf-8"), installed
        old_jobs, new_jobs = jobs(old), jobs(new)
        assert list(old_jobs) == list(new_jobs), proposal.name
        for job, condition in new_jobs.items():
            inner = split_gate(proposal.name, job, condition or "")
            was = old_jobs[job]
            assert (inner is None and was is None) or was == f"${{{{ {inner} }}}}", job
        drop = re.compile(r"(?m)^    if: .*\n")
        assert drop.sub("", new) == drop.sub("", old), proposal.name


@pytest.mark.parametrize("value", VALUES)
@pytest.mark.parametrize("kind", EVENTS_ALL)
def test_2411_each_value_starts_the_jobs_of_its_table(value, kind):
    """REQ-039 AC1: brief #2411 answers 1, 2 and 5 (`off` none; `events` only the comment jobs on
    a comment; unset, `full` and any other value, a typo or another case, every job)."""
    github = event(kind)
    for name, ids in KIT_JOBS.items():
        for job in ids:
            if value == "off":
                want = False
            elif value == "events":
                want = (name, job) in COMMENT_JOBS and kind == "issue_comment"
            else:
                want = True
            assert gate_holds(name, job, github, value) is want, (name, job, kind, value)


@pytest.mark.parametrize("value", VALUES)
def test_2411_a_verdict_comment_starts_the_router_and_the_merger_unless_off(value):
    """REQ-039 AC1: brief #2411 answer 2 (the whole `if:`, today's condition included, on a
    comment that names a merge line)."""
    from test_ci_saving import holds

    variables = {} if value is None else {"AGK_ACTIONS": value}
    for name, job in sorted(COMMENT_JOBS):
        condition = jobs(workflow_text(name))[job]
        assert holds(condition, event("issue_comment"), variables) is (value != "off"), (
            name,
            value,
        )


@pytest.mark.parametrize("kind", ["push", "pull_request", "workflow_run", "schedule"])
def test_2411_under_events_no_other_event_starts_the_router_or_the_merger(kind):
    """REQ-039 AC1: brief #2411 answers 2 and 7 (a push, a pull request, a finished run and a
    schedule start neither under `events`; they do under `full` where today's condition holds)."""
    from test_ci_saving import holds

    github = event(kind)
    for name, job in sorted(COMMENT_JOBS):
        condition = jobs(workflow_text(name))[job]
        assert not holds(condition, github, {"AGK_ACTIONS": "events"}), (name, kind)
        assert holds(condition, github, {"AGK_ACTIONS": "full"}) == holds(condition, github), name


def test_2411_the_needing_jobs_are_gated_themselves():
    """REQ-039 AC1: brief #2411 answer 7 (`sweep` and the drift audit's `file` carry the gate as
    well as their `needs:`)."""
    for name, job, needs in (
        ("merger.yml", "sweep", "sweep-gate"),
        ("drift-audit.yml", "file", "report"),
    ):
        text = workflow_text(name)
        block = text.split(f"\n  {job}:\n", 1)[1]
        assert block.startswith(f"    needs: {needs}\n"), (name, job)
        assert jobs(text)[job].startswith(f"${{{{ {OFF} && {EVENTS}")


def test_2411_the_merger_variable_stays_independent():
    """REQ-039 AC1: brief #2411 answer 3 (ADR-0653 decision 7: `AGK_MERGER = off` still keeps the
    merger's comment job off under every value)."""
    from test_ci_saving import holds

    condition = jobs(workflow_text("merger.yml"))["merger"]
    for value in VALUES:
        variables = {"AGK_MERGER": "off"} | ({} if value is None else {"AGK_ACTIONS": value})
        assert not holds(condition, event("issue_comment"), variables), value
