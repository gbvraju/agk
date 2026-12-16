"""Tests of .github/workflows/drift-audit.yml shape (SPEC-0004 rules 2, 4, 13, 17, 21, 23, as
amendment 128 adds the scorecard of SPEC-0047: brief #2419, ADR-1002).

While a proposal of it waits at `.agk/workflow-proposals/drift-audit.yml` for the owner's
`/agk:workflow-apply` (ADR-0505), the tests read the proposal: the workflow as it will be
(brief #2450, amendment 324)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROPOSAL = ROOT / ".agk" / "workflow-proposals" / "drift-audit.yml"
WORKFLOW = PROPOSAL if PROPOSAL.is_file() else ROOT / ".github" / "workflows" / "drift-audit.yml"
# Rule 21 as amendment 324 changes it: the one step that reads rule 6's record comments.
RECORD_GET = re.compile(r'gh api --method GET "repos/\$REPO/issues/comments/\$id"')
# Rule 21 as amendment 128 changes it: the scorecard's own writes, on the repository's issues only.
SCORECARD_API = re.compile(r'gh api --method (?:POST|PATCH) "repos/\$GH_REPO/issues[^"]*"')
ALLOWED_GH = {"issue create", "issue edit", "issue list", "label create"}


def text() -> str:
    return WORKFLOW.read_text(encoding="utf-8")


def top_block(name: str) -> str:
    """The indented lines under a top-level key."""
    match = re.search(rf"^{name}:\s*\n((?:[ \t]+.*\n|\n)*)", text(), flags=re.M)
    assert match, name
    return match.group(1)


def test_ac1_triggers_are_only_schedule_and_workflow_dispatch():
    """REQ-011 AC1: rule 4 and 21."""
    keys = re.findall(r"^  ([a-z_]+):", top_block("on"), flags=re.M)
    assert sorted(keys) == ["schedule", "workflow_dispatch"]


def test_ac1_exactly_one_weekly_cron_saturday_0617_utc():
    """REQ-011 AC1: rule 4, 21 and Q-ON-18 (Saturday 06:17 UTC)."""
    crons = re.findall(r"^\s*-\s*cron:\s*[\"']([^\"']+)[\"']", text(), flags=re.M)
    assert crons == ["17 6 * * 6"]
    minute, hour, dom, month, dow = crons[0].split()
    assert dom == "*" and month == "*" and dow.isdigit() and minute not in ("0", "30")


def job_permissions(name: str) -> list[str]:
    match = re.search(
        rf"^  {name}:\s*\n(?:    .*\n)*?    permissions:\s*\n((?:      .*\n)+)", text(), flags=re.M
    )
    assert match, name
    return [ln.strip() for ln in match.group(1).splitlines() if ln.strip()]


def test_ac3_permissions_are_contents_read_and_each_job_gets_only_what_it_needs():
    """REQ-011 AC3: rules 2 and 21, as amendment 87 (ADR-0177, the verdict on c733d86) narrows
    them: contents read for the workflow; the report job, which runs the project's commands, only
    reads (and `actions: read` for the scorecard, amendment 128); the file job alone writes
    issues."""
    lines = [ln.strip() for ln in top_block("permissions").splitlines() if ln.strip()]
    assert lines == ["contents: read"]
    assert job_permissions("report") == ["contents: read", "issues: read", "actions: read"]
    assert job_permissions("file") == ["issues: write"]
    assert text().count("permissions:") == 3
    assert text().count("issues: write") == 1


def test_ac3_every_action_is_pinned_to_a_full_commit_sha():
    """REQ-011 AC3: rules 17 and 21."""
    uses = re.findall(r"^\s*-?\s*uses:\s*(.+)$", text(), flags=re.M)
    assert uses
    for line in uses:
        assert re.fullmatch(r"\S+@[0-9a-f]{40}\s+# v\d+(\.\d+){1,2}", line.strip()), line


def test_ac3_only_the_allowed_gh_verbs_are_used():
    """REQ-011 AC3: rule 21 (amendments 8 adds the read-only `issue list`; amendment 324 the GET
    of record comments, read apart here)."""
    body = SCORECARD_API.sub("", RECORD_GET.sub("", text()))
    verbs = set(
        re.findall(r"\bgh ((?:issue|label|pr|api|repo|run|workflow|release) [a-z-]+)", body)
    )
    assert verbs
    assert verbs <= ALLOWED_GH, verbs - ALLOWED_GH


def test_ac3_nothing_that_writes_elsewhere():
    """REQ-011 AC3: rules 2 and 21."""
    body = text()
    lines = [ln for ln in body.splitlines() if not ln.lstrip().startswith("#")]
    # amendment 324: the one GET allowed; amendment 128: the scorecard's issue writes
    run_lines = SCORECARD_API.sub("", RECORD_GET.sub("", "\n".join(lines)))
    for forbidden in (
        "git push",
        "gh pr",
        "gh issue close",
        "gh issue comment",
        "gh api",
        "--force",
    ):
        assert forbidden not in run_lines, forbidden
    assert "pull_request" not in run_lines and "\n  push:" not in body


def test_ac3_only_the_workflow_token_is_used():
    """REQ-011 AC3: rule 16 (no secret)."""
    assert set(re.findall(r"secrets\.\w+", text())) == {"secrets.GITHUB_TOKEN"}


def test_ac1_job_runs_on_the_default_branch_with_full_history():
    """REQ-011 AC1: rule 4."""
    from test_actions_gates import today

    body = text()
    # the condition after the `AGK_ACTIONS` gate (brief #2411, ADR-0994)
    assert today("drift-audit.yml", "report") == (
        "${{ github.ref_name == github.event.repository.default_branch }}"
    )
    assert re.search(r"fetch-depth:\s*0\b", body)


def test_ac1_workflow_asks_the_script_for_title_action_and_report():
    """REQ-011 AC2: rules 13-15. The decision stays in the tested script."""
    body = text()
    for flag in ("--open-issues", "--print-action", "--print-title"):
        assert flag in body, flag
    assert "scripts/agk/drift_audit.py" in body
    assert "agk-drift-audit" in body


def test_ac1_header_comment_documents_that_schedules_may_be_disabled():
    """REQ-011 AC1: rule 23."""
    head = []
    for line in text().splitlines():
        if not line.startswith("#"):
            break
        head.append(line.lower())
    comment = " ".join(head)
    assert "inactivity" in comment and "workflow_dispatch" in comment and "scheduled" in comment


def job_block(name: str) -> str:
    match = re.search(rf"^  {name}:\s*\n((?:    .*\n|\n)*)", text(), flags=re.M)
    assert match, name
    return match.group(1)


def test_the_report_runs_where_no_writing_token_is_reachable():
    """REQ-039: ADR-0177 (verdict on e67c989, item 2). The project's own commands run in the report
    job, whose checkout keeps no credentials and whose audit step has no GH_TOKEN. The one step
    with a token that runs a script is the scorecard's, before the audit (amendment 128)."""
    report = job_block("report")
    assert re.search(r"persist-credentials:\s*false\b", report)
    steps = re.split(r"\n      - ", report)
    (audit_step,) = [st for st in steps if "--previous" in st and "drift_audit.py" in st]
    assert "GH_TOKEN" not in audit_step and "secrets." not in audit_step
    for step in steps:
        if "GH_TOKEN" in step and step is not scorecard_step(steps):
            assert "drift_audit.py" not in step and "python" not in step


def test_the_issue_writes_run_in_a_job_that_runs_no_project_command():
    """REQ-039: ADR-0177. The file job checks nothing out and runs no script of the repository."""
    file_job = job_block("file")
    assert "needs: report" in file_job
    assert "actions/checkout" not in file_job and "python" not in file_job
    assert "gh issue edit" in file_job and "gh issue create" in file_job
    assert "gh issue edit" not in job_block("report") and "gh issue create" not in job_block(
        "report"
    )


def scorecard_step(steps: list[str]) -> str:
    (step,) = [st for st in steps if "scorecard.py plan" in st]
    return step


def test_the_scorecard_step_reads_before_any_project_command_and_never_blocks():
    """REQ-054 AC8: SPEC-0047 rule 6 and amendment 128 items 1 and 2 (answer 11): the step sits
    after the read of the open audit issues and before the audit, never fails the job, runs
    only `scorecard.py plan` and hands the plan on as a job output."""
    report = job_block("report")
    steps = re.split(r"\n      - ", report)
    names = [re.search(r"name: (.*)", st).group(1) if "name:" in st else "" for st in steps]
    step = scorecard_step(steps)
    at = steps.index(step)
    read_at = next(i for i, n in enumerate(names) if n.startswith("Read the open audit issues"))
    audit_at = next(i for i, n in enumerate(names) if n.startswith("Audit"))
    assert read_at < at < audit_at
    assert re.search(r"continue-on-error:\s*true\b", step)
    assert "GH_TOKEN" in step and "drift_audit.py" not in step
    assert re.findall(r"python3 (\S+)", step) == ["scripts/agk/scorecard.py"]
    assert '--out "$RUNNER_TEMP/plan.json"' in step
    assert re.search(r"^    outputs:\s*\n(?:      .*\n)*?      plan: ", report, flags=re.M)
    (audit,) = [st for st in steps if "--previous" in st and "drift_audit.py" in st]
    assert "scorecard.py splice" in audit and "--print-action" in audit


def test_the_scorecard_writes_are_issue_calls_of_the_file_job_only():
    """REQ-054 AC8: amendment 128 items 3 and 5: every `gh api` of the file job is on the
    repository's `issues` endpoints, the verbs are checked first, and the step never fails."""
    file_job = job_block("file")
    calls = re.findall(r"gh api [^\n]*", file_job)
    assert calls
    for call in calls:
        assert re.match(r'gh api --method (POST|PATCH) "repos/\$GH_REPO/issues', call), call
    assert "gh issue close" not in file_job and "gh issue comment" not in file_job
    assert "needs.report.outputs.plan" in file_job and "jq -c '.[]'" in file_job
    assert "gh label create agk-scorecard" in file_job
    assert "state_reason=completed" in file_job
    assert "gh api" not in job_block("report").replace(
        'gh api --method GET "repos/$REPO/issues/comments/$id"', ""
    )
