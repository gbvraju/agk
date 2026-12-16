"""Tests of .github/workflows/drift-audit.yml shape (SPEC-0004 rules 2, 4, 13, 17, 21, 23).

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
    reads; the file job alone writes issues."""
    lines = [ln.strip() for ln in top_block("permissions").splitlines() if ln.strip()]
    assert lines == ["contents: read"]
    assert job_permissions("report") == ["contents: read", "issues: read"]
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
    body = RECORD_GET.sub("", text())
    verbs = set(
        re.findall(r"\bgh ((?:issue|label|pr|api|repo|run|workflow|release) [a-z-]+)", body)
    )
    assert verbs
    assert verbs <= ALLOWED_GH, verbs - ALLOWED_GH


def test_ac3_nothing_that_writes_elsewhere():
    """REQ-011 AC3: rules 2 and 21."""
    body = text()
    lines = [ln for ln in body.splitlines() if not ln.lstrip().startswith("#")]
    run_lines = RECORD_GET.sub("", "\n".join(lines))  # amendment 324: the one GET allowed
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
    job, whose checkout keeps no credentials and whose audit step has no GH_TOKEN."""
    report = job_block("report")
    assert re.search(r"persist-credentials:\s*false\b", report)
    steps = re.split(r"\n      - ", report)
    (audit_step,) = [st for st in steps if "--previous" in st]
    assert "GH_TOKEN" not in audit_step and "secrets." not in audit_step
    for step in steps:
        if "GH_TOKEN" in step:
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
