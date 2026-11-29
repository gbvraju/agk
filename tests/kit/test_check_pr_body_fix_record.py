"""Tests of the fix record lines of scripts/agk/check_pr_body.py (SPEC-0046 rule 7, build (c))."""

from __future__ import annotations

import json

import pytest

BASE = (
    "Advances: REQ-053\n\nBuild-state row: 2026-11-06 | fix record | REQ-053\n"
    "Summary: A change that a person can read.\n"
)
RECORD = {
    "Symptom:": "the report step fails with a missing column on a clean checkout",
    "Cause:": "the reader assumed a header row that the example.com fixture does not have",
    "Reproduce:": "python3 -m pytest -q tests/test_report.py::test_columns",
    "Fixed-by:": "read the header only when the first row names one",
}
LABELS = tuple(RECORD)
CARD = "4111111111111111"  # the Visa test number the card networks publish (Luhn-valid)


def body(record: dict[str, list[str]] | None = None, fixes: tuple[str, ...] = ("#41",)) -> str:
    """BASE with the `Fixes-failure:` lines and each record line as given (a list per label)."""
    lines = [f"Fixes-failure: {f}" for f in fixes]
    rec = {k: [v] for k, v in RECORD.items()} if record is None else record
    for label, values in rec.items():
        lines += [f"{label} {v}".rstrip() for v in values]
    return BASE + "\n".join(lines) + "\n"


def with_line(label: str, values: list[str]) -> dict[str, list[str]]:
    rec = {k: [v] for k, v in RECORD.items()}
    if values:
        rec[label] = values
    else:
        del rec[label]
    return rec


def test_ac4_a_body_without_fixes_failure_is_checked_as_today(repo):
    """REQ-053 AC4: rule 7 (no `Fixes-failure:` line, record-like lines are not checked)."""
    assert repo.run("check_pr_body.py", "-", stdin=BASE).returncode == 0
    stray = BASE + "Cause: \nSymptom: " + "x" * 400 + "\n"
    assert repo.run("check_pr_body.py", "-", stdin=stray).returncode == 0


def test_ac4_a_full_fix_record_passes(repo):
    """REQ-053 AC4: rule 7 (one `Fixes-failure:` line and the four record lines)."""
    proc = repo.run("check_pr_body.py", "-", stdin=body())
    assert proc.returncode == 0, proc.stdout
    edge = with_line("Cause:", ["c" * 300])
    assert repo.run("check_pr_body.py", "-", stdin=body(edge)).returncode == 0


@pytest.mark.parametrize("label", LABELS)
@pytest.mark.parametrize(
    "case, values, value",
    [
        ("missing", [], None),
        ("repeated", ["first plain text", "second plain text"], "second plain text"),
        ("empty", [""], None),
        ("too long", ["z" * 301], "z" * 301),
        ("finding", [f"seen with card {CARD} in the log"], CARD),
    ],
)
def test_ac4_each_bad_record_line_fails_naming_the_line_not_the_value(
    repo, label, case, values, value
):
    """REQ-053 AC4: rule 7 (missing, repeated, empty, over 300 characters, a guard finding)."""
    proc = repo.run("check_pr_body.py", "-", stdin=body(with_line(label, values)))
    assert proc.returncode == 1, proc.stdout
    fails = [x for x in proc.stdout.splitlines() if x.startswith("FAIL")]
    assert len(fails) == 1, proc.stdout
    assert "SPEC-0046 rule 7" in fails[0] and f"'{label}'" in fails[0]
    assert case in fails[0]
    if value is not None:
        assert value not in proc.stdout


@pytest.mark.parametrize("fixes", [("41",), ("#41", "#42"), ("",), ("#41 and more",)])
def test_ac4_the_fixes_failure_line_names_one_issue_number(repo, fixes):
    """REQ-053 AC4: rule 7 (`Fixes-failure: #<issue>`, once; the issue's kind is not checked)."""
    proc = repo.run("check_pr_body.py", "-", stdin=body(fixes=fixes))
    assert proc.returncode == 1, proc.stdout
    assert "SPEC-0046 rule 7" in proc.stdout and "'Fixes-failure:'" in proc.stdout
    assert "and more" not in proc.stdout


def test_ac4_a_finding_in_the_fixes_failure_body_is_not_echoed(repo):
    """REQ-053 AC4: rule 7 (a refusal names the line, never a word of the body)."""
    rec = with_line("Symptom:", [f"card {CARD}"])
    rec["Cause:"] = []
    proc = repo.run("check_pr_body.py", "-", stdin=body(rec))
    assert proc.returncode == 1
    assert CARD not in proc.stdout and "'Symptom:'" in proc.stdout and "'Cause:'" in proc.stdout


# --- brief #2128 (ADR-0880): the fix record names its root cause and fix type -------------------

CAUSE = (
    "Fix type: root\n"
    "Root cause: reader-assumes-header: the reader took a header row as given; before: none: "
    "grep header; removed by: the reader asks for the header row\n"
)


def flow_day(repo, day: str) -> None:
    repo.write("agk.toml", f'[flow]\nbrief_study_fails_from = "{day}"\n')


def test_req053_a_fix_record_without_root_cause_warns_before_the_day(repo):
    """REQ-053: brief #2128 answers 1 and 4: no `[flow]` day, or a later one, warns only."""
    for day in (None, "2999-01-01"):
        if day:
            flow_day(repo, day)
        proc = repo.run("check_pr_body.py", "-", stdin=body())
        assert proc.returncode == 0, proc.stdout
        assert "WARN pr-body: SPEC-0046 rule 7:" in proc.stdout
        assert "(setting: Fix type:)" in proc.stdout and "(setting: Root cause:)" in proc.stdout


def test_req053_a_fix_record_without_root_cause_fails_from_the_day(repo):
    """REQ-053: brief #2128 answers 1 and 4: from `[flow] brief_study_fails_from` it fails."""
    flow_day(repo, "2000-01-01")
    proc = repo.run("check_pr_body.py", "-", stdin=body())
    assert proc.returncode == 1
    assert "FAIL pr-body: SPEC-0046 rule 7: 0 Fix type: lines" in proc.stdout
    assert "(setting: Root cause:)" in proc.stdout


def test_req053_a_fix_record_with_its_root_cause_passes_without_a_warning(repo):
    """REQ-053: brief #2128 answer 1: one `Fix type:` and one `Root cause:` of ADR-0870's form."""
    flow_day(repo, "2000-01-01")
    proc = repo.run("check_pr_body.py", "-", stdin=body() + CAUSE)
    assert proc.returncode == 0, proc.stdout
    assert "WARN" not in proc.stdout


def test_req053_a_malformed_root_cause_names_the_line_never_its_value(repo):
    """REQ-053: brief #2128 answer 1: a cause key outside its form fails, naming the line."""
    flow_day(repo, "2000-01-01")
    bad = CAUSE.replace("reader-assumes-header", "Reader_Assumes").replace("root\n", "rooted\n")
    proc = repo.run("check_pr_body.py", "-", stdin=body() + bad)
    assert proc.returncode == 1
    assert "(setting: Root cause:)" in proc.stdout and "(setting: Fix type:)" in proc.stdout
    assert "Reader_Assumes" not in proc.stdout and "rooted" not in proc.stdout


def test_req053_a_body_without_fixes_failure_asks_no_root_cause(repo):
    """REQ-053: brief #2128 answer 5: only a fix record is asked the lines."""
    flow_day(repo, "2000-01-01")
    proc = repo.run("check_pr_body.py", "-", stdin=BASE)
    assert proc.returncode == 0 and "Root cause" not in proc.stdout


# --- brief #2162 (ADR-0895): the fix line names the failure issue, never the brief --------------

BRIEF_RULE = (
    "rule 7: Fixes-failure names the brief; name the failure issue (setting: Fixes-failure:)"
)
RED = {
    "number": 2123,
    "title": "The default branch is red",
    "user": {"login": "github-actions[bot]"},
    "labels": [{"name": "agk-brief"}],
}
PLAIN = {"number": 2157, "title": "A fix of a red check", "labels": [{"name": "agk-brief"}]}


def saved(repo, *issues: dict) -> str:
    """A saved copy of the open briefs, as the workflow writes it for `--issues`."""
    repo.write("briefs.json", json.dumps(list(issues)))
    return "briefs.json"


def lines_of_fix(number: int) -> str:
    """The `Brief:`, `Finishes:` and `Fixes-failure:` lines of #2159 (2157) or #2125 (2123)."""
    return f"Brief: #{number}\nFinishes: #{number}\n" + body(fixes=(f"#{number}",)) + CAUSE


@pytest.mark.parametrize("finishes", [True, False])
def test_req053_a_fix_line_naming_its_brief_fails(repo, finishes):
    """REQ-053: brief #2162 answer 1: #2159's lines, `Fixes-failure:` equal to `Brief:` (and
    `Finishes:`), with the saved copy CI passes, where #2157 is a brief but no red issue."""
    text = lines_of_fix(2157) if finishes else lines_of_fix(2157).replace("Finishes: #2157\n", "")
    proc = repo.run("check_pr_body.py", "--issues", saved(repo, PLAIN), "-", stdin=text)
    assert proc.returncode == 1, proc.stdout
    fails = [x for x in proc.stdout.splitlines() if x.startswith("FAIL")]
    assert len(fails) == 1 and BRIEF_RULE in fails[0], proc.stdout
    assert "2157" not in proc.stdout


def test_req053_without_a_saved_copy_a_fix_line_naming_its_brief_warns(repo):
    """REQ-053: brief #2162 answer 1 and fix list item 1 (Q-2162-2): with no saved issue copy
    (prepush) the red-branch issue cannot be told from a brief, so the line warns; CI fails it."""
    proc = repo.run("check_pr_body.py", "-", stdin=lines_of_fix(2157))
    assert proc.returncode == 0, proc.stdout
    assert f"WARN pr-body: SPEC-0046 {BRIEF_RULE}" in proc.stdout


def test_req053_a_red_fix_naming_the_red_branch_issue_passes(repo):
    """REQ-053: fix list item 1 on #2165: #2125's lines name the router's red-branch issue, which
    is both its brief and its failure issue (merge_cleared.red_fix, brief #610)."""
    proc = repo.run("check_pr_body.py", "--issues", saved(repo, RED), "-", stdin=lines_of_fix(2123))
    assert proc.returncode == 0, proc.stdout
    assert "Fixes-failure names the brief" not in proc.stdout


def test_req053_a_fix_line_naming_a_failure_issue_passes(repo):
    """REQ-053: brief #2162 answer 1: a number other than the brief's is not refused here."""
    text = "Brief: #2157\nFinishes: #2157\n" + body(fixes=("#2155",)) + CAUSE
    proc = repo.run("check_pr_body.py", "--issues", saved(repo, PLAIN), "-", stdin=text)
    assert proc.returncode == 0, proc.stdout
