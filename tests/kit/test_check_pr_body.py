"""Tests of scripts/agk/check_pr_body.py."""

from __future__ import annotations

import pytest

GOOD = (
    "Advances: REQ-001, REQ-002\n\nBuild-state row: 2026-10-14 | skeleton | REQ-001\n"
    "Summary: A change that a person can read.\n"
)


def test_ac2_good_body_from_stdin_passes(repo):
    """REQ-008 AC2"""
    assert repo.run("check_pr_body.py", "-", stdin=GOOD).returncode == 0


def test_ac2_good_body_from_file_passes(repo):
    """REQ-008 AC2"""
    repo.write("body.md", GOOD)
    assert repo.run("check_pr_body.py", "body.md").returncode == 0


def test_missing_advances_fails(repo):
    """REQ-008 AC2"""
    proc = repo.run("check_pr_body.py", "-", stdin="Build-state row: a | b | REQ-001\n")
    assert proc.returncode == 1
    assert "Advances:" in proc.stdout


def test_advances_without_req_id_fails(repo):
    """REQ-008 AC2"""
    body = "Advances: stuff\nBuild-state row: a | b | REQ-001\n"
    assert repo.run("check_pr_body.py", "-", stdin=body).returncode == 1


def test_missing_or_empty_build_state_row_fails(repo):
    """REQ-006 AC2"""
    assert repo.run("check_pr_body.py", "-", stdin="Advances: REQ-001\n").returncode == 1
    body = "Advances: REQ-001\nBuild-state row:   \n"
    assert repo.run("check_pr_body.py", "-", stdin=body).returncode == 1


def test_template_placeholders_are_rejected(repo):
    """REQ-008 AC2"""
    body = "Advances: REQ-nnn\nBuild-state row: YYYY-MM-DD | change | REQ-nnn\n"
    assert repo.run("check_pr_body.py", "-", stdin=body).returncode == 1


def test_unreadable_file_fails(repo):
    """REQ-008 AC2"""
    assert repo.run("check_pr_body.py", "nope.md").returncode == 1


# --- the tracing of SPEC-0034 rule 9 (REQ-041 AC3) ---------------------------------------------

BRIEF_ISSUES = '[{"number": 12, "labels": [{"name": "agk-brief"}], "title": "t"}]'
OTHER_ISSUES = (
    '[{"number": 3, "labels": [{"name": "bug"}]},'
    ' {"number": 4, "labels": [{"name": "agk-brief"}], "pull_request": {}}]'
)
DONE = "Advances: REQ-041\nBuild-state row: 2026-10-25 REQ-041 done\nSummary: A change.\n"


def traced(repo, body: str, issues: str | None = BRIEF_ISSUES):
    args = ["-"]
    if issues is not None:
        repo.write("issues.json", issues)
        args = ["--issues", "issues.json", "-"]
    return repo.run("check_pr_body.py", *args, stdin=body)


def test_rule9_a_body_without_brief_fails_when_the_repository_has_a_brief(repo):
    """REQ-041 AC3"""
    proc = traced(repo, GOOD)
    assert proc.returncode == 1 and "rule 9" in proc.stdout and "Brief:" in proc.stdout
    assert "#12" not in proc.stdout


def test_rule9_a_body_with_brief_passes(repo):
    """REQ-041 AC3"""
    assert traced(repo, GOOD + "Brief: #12\n").returncode == 0


@pytest.mark.parametrize("line", ["Brief: 12", "Brief: #x", "Brief: #12 and #13", "Brief:"])
def test_rule9_a_brief_line_that_is_not_brief_n_fails(repo, line):
    """REQ-041 AC3"""
    assert traced(repo, GOOD + line + "\n").returncode == 1


@pytest.mark.parametrize("issues", [None, "[]", OTHER_ISSUES, "not json"])
def test_rule9_brief_is_not_required_without_an_agk_brief_issue_in_the_copy(repo, issues):
    """REQ-041 AC3: no copy, an empty copy, other labels, a pull request and a bad copy."""
    assert traced(repo, GOOD, issues).returncode == 0


def test_rule9_setting_done_needs_closes_whatever_the_copy(repo):
    """REQ-041 AC3"""
    for issues in (None, BRIEF_ISSUES):
        proc = traced(repo, DONE + "Brief: #12\n", issues)
        assert proc.returncode == 1 and "rule 9" in proc.stdout and "Closes" in proc.stdout
        assert "REQ-041 done" not in proc.stdout
    assert traced(repo, DONE + "Brief: #12\nCloses #12\n").returncode == 0
    assert traced(repo, DONE.replace("done", "planned"), None).returncode == 0


def test_rule9_a_closes_line_that_is_not_closes_n_fails(repo):
    """REQ-041 AC3"""
    assert traced(repo, DONE + "Brief: #12\nCloses 12\n").returncode == 1


@pytest.mark.parametrize(
    "row",
    [
        "2026-10-25 I did not edit `docs/build-state.md` and mark nothing done",
        "2026-10-25 REQ-041 planned, nothing is done yet",
        "2026-10-25 REQ-041 in progress; REQ-040 is not done",
    ],
)
def test_rule9_the_word_done_without_a_requirement_set_to_it_passes(repo, row):
    """REQ-041 AC3: the row is read for a requirement id followed by `done`."""
    assert (
        traced(
            repo, f"Advances: REQ-041\nBuild-state row: {row}\nSummary: A change.\n", None
        ).returncode
        == 0
    )


def test_rule9_a_requirement_followed_by_done_needs_closes_wherever_it_stands(repo):
    """REQ-041 AC3"""
    row = "2026-10-25 REQ-040 planned; REQ-041 done"
    assert traced(repo, f"Advances: REQ-041\nBuild-state row: {row}\n", None).returncode == 1


# --- the line that finishes a brief (brief #302 answer 2; ADR-0178) ----------------------------


def test_finishes_naming_the_brief_of_the_body_passes(repo):
    """REQ-039: brief #302 answer 2, with or without the saved copy of the issues."""
    for issues in (None, BRIEF_ISSUES):
        assert traced(repo, GOOD + "Brief: #12\nFinishes: #12\n", issues).returncode == 0


@pytest.mark.parametrize(
    "lines",
    [
        "Brief: #13\nFinishes: #12\n",
        "Finishes: #12\n",
        "Brief: none (design)\nFinishes: #12\n",
        "Brief: #12\nFinishes: 12\n",
        "Brief: #12\nFinishes: #12 and #13\n",
        "Brief: #12\nFinishes:\n",
        "Brief: #12\nFinishes: #12\nFinishes: #12\n",
    ],
)
def test_finishes_is_refused_unless_brief_names_the_same_number(repo, lines):
    """REQ-039: brief #302 answer 2 (the message names the rule and the line, never a number)."""
    proc = traced(repo, GOOD + lines, None)
    assert proc.returncode == 1, proc.stdout
    assert "Finishes:" in proc.stdout and "brief #302" in proc.stdout
    assert "#12" not in proc.stdout and "#13" not in proc.stdout


def test_finishes_is_skipped_on_a_draft(repo):
    """REQ-039: brief #302 answer 2 (a draft is not checked, as before)."""
    proc = repo.run("check_pr_body.py", "--draft", "true", "-", stdin="Finishes: #12\n")
    assert proc.returncode == 0


# --- the line that names the brief corrections a pull request applied (brief #2173) --------------


def test_req066_a_corrections_applied_line_of_comment_ids_passes(repo):
    """REQ-066: brief #2173 answer 1: ids as digits, comma separated, each once."""
    body = GOOD + "Brief: #12\nCorrections applied: 7251589835, 7251589900\n"
    assert repo.run("check_pr_body.py", "-", stdin=body).returncode == 0


@pytest.mark.parametrize(
    "line",
    [
        "Corrections applied: 7251589835, 7251589835\n",
        "Corrections applied: #7251589835\n",
        "Corrections applied:\n",
        "Corrections applied: 1\nCorrections applied: 2\n",
    ],
)
def test_req066_a_bad_corrections_applied_line_fails_naming_the_line(repo, line):
    """REQ-066: brief #2173 answer 1 (the message names the line, never an id)."""
    proc = repo.run("check_pr_body.py", "-", stdin=GOOD + line)
    assert proc.returncode == 1, proc.stdout
    assert "Corrections applied:" in proc.stdout and "SPEC-0059 rule 7" in proc.stdout
    assert "7251589835" not in proc.stdout


# --- an unread copy of the briefs (brief #2436, ADR-1011) -----------------------------------------


@pytest.mark.parametrize(
    ("record", "cause"),
    [
        ('{"unread": "rate-limited", "resets": "20:59 UTC"}', "rate-limited, resets 20:59 UTC"),
        ('{"unread": "failed"}', "failed"),
    ],
)
def test_rule9_an_unread_copy_fails_naming_the_cause(repo, record, cause):
    """REQ-041 AC1: brief #2436 answer 3 (never read as a copy that lists none)."""
    proc = traced(repo, GOOD + "Brief: #12\n", record)
    assert proc.returncode == 1
    assert (
        f"FAIL pr-body: rule 9: the open briefs could not be read ({cause}); re-run governance"
        in proc.stdout
    ), proc.stdout
