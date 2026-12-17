"""The weekly wiring of the scorecard (SPEC-0047 rules 5 to 7, build (e), brief #2419, ADR-1002,
amendment 128 to SPEC-0004).

REQ-054 AC8. `scorecard.py plan` reads as `issues` does, writes no issue and writes the list of
writes `issues` would make to `--out`, for the drift audit's file job; `scorecard.py splice` puts
the section into the audit report right before the note of SPEC-0004 rule 23 and gives the
audit action, which keeps the weeks in the open audit issue on a clean week (amendment 128 item
4). Fixtures in `tmp_path`, invented data, no network. The tests were written first (answer 12).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import scorecard
from test_scorecard import TODAY, previous_body, writer

NOTICE = scorecard.NOTICE  # the note of SPEC-0004 rule 23, from drift_audit.py
MARKER = "<!-- agk-drift-audit -->"

OPEN_ONE = [{"number": 41, "title": "scorecard: rule_words", "labels": [{"name": "agk-scorecard"}]}]
REPORT = (
    f"# agk drift audit {TODAY}\n\n- D3 docs/specs/0001-a.md | SPEC-0004 rule 8 | stale\n\n"
    f"{NOTICE}\n{MARKER}\n"
)
SECTION = "<!-- scorecard weeks -->\n| metric | line | 2026-11-07 |\n<!-- /scorecard weeks -->\n"


def plan_of(repo, tmp_path_factory, *, toml: str = "", issues=(), previous=None):
    out = tmp_path_factory.mktemp("plan") / "plan.json"
    proc, calls = writer(
        repo,
        tmp_path_factory,
        "plan",
        "--out",
        str(out),
        toml=toml,
        issues=issues,
        previous=previous,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return proc, calls, json.loads(out.read_text(encoding="utf-8"))


def test_plan_lists_a_create_and_writes_no_issue(repo, tmp_path_factory):
    """REQ-054 AC8: answer 2, a level finding gives one `create` item and no `gh` write."""
    proc, calls, plan = plan_of(repo, tmp_path_factory, toml="[scorecard]\nrule_words = 2\n")
    assert [c for c in calls if "GET" not in c] == []
    assert len(plan) == 1, plan
    item = plan[0]
    assert set(item) == {"verb", "number", "metric", "body"}
    assert item["verb"] == "create" and item["number"] is None and item["metric"] == "rule_words"
    assert "kind: level" in item["body"] and "value: 3" in item["body"]
    assert "<!-- scorecard weeks -->" in proc.stdout  # the section is what it prints


def test_plan_lists_a_comment_on_the_open_issue(repo, tmp_path_factory):
    """REQ-054 AC8: answer 2 and rule 5, an open issue of the metric gets a `comment` item."""
    _, _, plan = plan_of(
        repo, tmp_path_factory, toml="[scorecard]\nrule_words = 2\n", issues=OPEN_ONE
    )
    assert [(i["verb"], i["number"], i["metric"]) for i in plan] == [("comment", 41, "rule_words")]


def test_plan_lists_a_close_after_two_quiet_weeks(repo, tmp_path_factory):
    """REQ-054 AC8: answer 2 and rule 5, two quiet weeks give a `close` item with no body."""
    previous = previous_body(["2026-10-31"], {"rule_words": ["3"]})
    _, _, plan = plan_of(repo, tmp_path_factory, issues=OPEN_ONE, previous=previous)
    assert plan == [{"verb": "close", "number": 41, "metric": "rule_words", "body": None}]


def test_plan_of_a_clean_week_is_empty(repo, tmp_path_factory):
    """REQ-054 AC8: answer 10, nothing past a line and no open issue: an empty list."""
    _, calls, plan = plan_of(repo, tmp_path_factory)
    assert plan == [] and [c for c in calls if "GET" not in c] == []


def test_a_withheld_body_is_left_out_and_counted(monkeypatch):
    """REQ-054 AC8: answer 10, a body the guard withholds is no item, and the count is noted."""
    monkeypatch.setattr(scorecard, "guarded", lambda text: (None, "withheld: EMAIL 1"))
    found = [("rule_words", "level", ["3"], "2")]
    items, notes = scorecard.plan_issues({"rule_words": []}, scorecard.date(2026, 11, 7), found, {})
    assert items == [] and notes == ["withheld: EMAIL 1"]


def test_out_inside_the_repository_is_refused_naming_the_path_class(repo, tmp_path_factory):
    """REQ-054 AC8: answer 2, `--out` in the working tree and not ignored is refused."""
    inside = repo.root / "plan.json"
    proc, _ = writer(repo, tmp_path_factory, "plan", "--out", str(inside))
    assert proc.returncode != 0
    text = proc.stdout + proc.stderr
    assert "path class" in text and str(repo.root) not in text
    assert not inside.exists()


class Done:
    def __init__(self, returncode: int, stdout: str) -> None:
        self.returncode, self.stdout = returncode, stdout


@pytest.fixture
def splice(tmp_path: Path, capsys):
    """Run `scorecard.py splice` over a saved report and section."""

    def call(*args: str, section: str = SECTION) -> Done:
        report, part = tmp_path / "report.md", tmp_path / "section.md"
        report.write_text(REPORT, encoding="utf-8")
        part.write_text(section, encoding="utf-8")
        code = scorecard.main(["splice", "--report", str(report), "--section", str(part), *args])
        return Done(code, capsys.readouterr().out)

    return call


def test_splice_puts_the_section_right_before_the_notice(splice):
    """REQ-054 AC8: amendment 128 item 3, the section stands last before the note of rule 23."""
    proc = splice()
    assert proc.returncode == 0, proc.stdout + proc.stderr
    lines = proc.stdout.splitlines()
    assert lines[-2:] == [NOTICE, MARKER]
    assert proc.stdout.index(SECTION.strip()) < proc.stdout.index(NOTICE)
    assert proc.stdout.startswith(f"# agk drift audit {TODAY}")


def test_splice_of_an_empty_section_leaves_the_report(splice):
    """REQ-054 AC8: answer 10, a failed scorecard step leaves the audit report as it was."""
    proc = splice(section="")
    assert proc.returncode == 0 and proc.stdout == REPORT


def test_a_clean_audit_with_an_open_issue_updates_the_lowest(splice):
    """REQ-054 AC8: amendment 128 item 4, the weeks are kept in the open audit issue."""
    proc = splice("--audit-action", "none", "--open-issues", "152 150", "--print-action")
    assert proc.returncode == 0 and proc.stdout.strip() == "update 150"


def test_a_clean_audit_with_no_open_issue_creates_nothing(splice):
    """REQ-054 AC8: amendment 128 item 4, no audit issue is created for the section."""
    proc = splice("--audit-action", "none", "--open-issues", "", "--print-action")
    assert proc.returncode == 0 and proc.stdout.strip() == "none"
    empty = splice("--audit-action", "none", "--open-issues", "150", "--print-action", section="")
    assert empty.stdout.strip() == "none"


def test_an_audit_with_findings_keeps_its_own_action(splice):
    """REQ-054 AC8: the audit's own `create` or `update N` is never changed."""
    for action in ("create", "update 152"):
        proc = splice("--audit-action", action, "--open-issues", "150", "--print-action")
        assert proc.stdout.strip() == action
