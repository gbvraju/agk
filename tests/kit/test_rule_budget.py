"""The rule budget (brief #647 answer 1, ADR-0310; REQ-037 AC1).

`config/rule-budget.txt` records, for each instruction file an agent reads, its word count and
its count of numbered or bulleted rule lines. A file whose count rises above its line fails ("a
rule was added"), a line above its file fails ("lower the baseline"), and a listed file that is
gone or an agent file that is not listed fails. `rules.py budget` prints the counts. No network.
"""

from __future__ import annotations

import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "agk" / "rules.py"

CORE = (
    "CLAUDE.md",
    "constitution/principles.md",
    "config/core-rules.md",
    "config/session-rules.md",
    "config/review-checklist.md",
)
AGENT = "---\nname: x\nhooks:\n  - matcher: y\n---\n\nRead first.\n\n1. One rule.\n- A bullet.\n"


def layout(tmp_path: Path, agent: str = AGENT) -> Path:
    for rel in CORE:
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# T\n\n1. Do one thing.\n2. Do another.\n", encoding="utf-8")
    agents = tmp_path / ".claude" / "agents"
    agents.mkdir(parents=True, exist_ok=True)
    (agents / "a.md").write_text(agent, encoding="utf-8")
    return tmp_path


def baseline(root: Path) -> None:
    from rules import budget_lines

    (root / "config" / "rule-budget.txt").write_text(
        "# words and rule lines\n" + "".join(f"{ln}\n" for ln in budget_lines(root)),
        encoding="utf-8",
    )


def test_req037_counts_words_and_rule_lines_outside_front_matter_and_fences():
    """REQ-037 AC1: a rule line is numbered or bulleted; front matter and fences hold none."""
    from rules import counts

    text = (
        "---\nhooks:\n  - matcher: x\n---\n\n1. One.\n   - Two.\n* Three\n```\n- no\n```\nplain\n"
    )
    words, rules = counts(text)
    assert words == len(text.split())
    assert rules == 3


def test_req037_the_files_are_the_core_files_every_agent_file_and_the_checklist(tmp_path):
    """REQ-037 AC1: the list that `launch.py prompts` and SPEC-0045 rule 7 name, and the agents."""
    from rules import instruction_files

    root = layout(tmp_path)
    (root / ".claude" / "agents" / "b.md").write_text("x\n", encoding="utf-8")
    assert instruction_files(root) == [
        *CORE[:4],
        ".claude/agents/a.md",
        ".claude/agents/b.md",
        CORE[4],
    ]


def test_req037_a_matching_baseline_passes(tmp_path):
    """REQ-037 AC1"""
    from rules import budget_problems

    root = layout(tmp_path)
    baseline(root)
    assert budget_problems(root) == []


def test_req037_a_rule_added_fails_naming_the_way_out(tmp_path):
    """REQ-037 AC1: a count above its baseline line fails, naming retire-or-check."""
    from rules import budget_problems

    root = layout(tmp_path)
    baseline(root)
    with (root / "config" / "session-rules.md").open("a", encoding="utf-8") as f:
        f.write("3. A new rule.\n")
    problems = budget_problems(root)
    assert problems and all(p.startswith("config/session-rules.md: ") for p in problems)
    assert (
        "a rule was added: retire one, or make it a check, in the same pull request" in problems[0]
    )


def test_req037_words_added_fail_too(tmp_path):
    """REQ-037 AC1: the word count is a budget as well."""
    from rules import budget_problems

    root = layout(tmp_path)
    baseline(root)
    with (root / "CLAUDE.md").open("a", encoding="utf-8") as f:
        f.write("More words here.\n")
    problems = budget_problems(root)
    assert len(problems) == 1 and problems[0].startswith("CLAUDE.md: ")
    assert "words" in problems[0]


def test_req037_a_baseline_above_its_file_fails_lower_the_baseline(tmp_path):
    """REQ-037 AC1: a cut file lowers its baseline in the same pull request."""
    from rules import budget_problems

    root = layout(tmp_path)
    baseline(root)
    (root / ".claude" / "agents" / "a.md").write_text(
        "---\nname: x\n---\n\nRead.\n", encoding="utf-8"
    )
    problems = budget_problems(root)
    assert problems and all("lower the baseline" in p for p in problems)
    assert all(p.startswith(".claude/agents/a.md: ") for p in problems)


def test_req037_an_unlisted_agent_file_and_a_gone_file_fail(tmp_path):
    """REQ-037 AC1: a new agent file cannot escape the budget, and a stale line is removed."""
    from rules import budget_problems

    root = layout(tmp_path)
    baseline(root)
    (root / ".claude" / "agents" / "new.md").write_text("1. x\n", encoding="utf-8")
    (root / "config" / "review-checklist.md").unlink()
    problems = budget_problems(root)
    assert any(
        p.startswith(".claude/agents/new.md: ") and "not in the baseline" in p for p in problems
    )
    assert any(
        p.startswith("config/review-checklist.md: ") and "remove its line" in p for p in problems
    )


def test_req037_a_missing_or_malformed_baseline_fails_naming_the_file(tmp_path):
    """REQ-037 AC1: no baseline is a failure, never a pass."""
    from rules import budget_problems

    root = layout(tmp_path)
    assert budget_problems(root) == ["config/rule-budget.txt: cannot be read"]
    (root / "config" / "rule-budget.txt").write_text("CLAUDE.md many 2\n", encoding="utf-8")
    assert any("config/rule-budget.txt: line 1" in p for p in budget_problems(root))


def test_req037_this_repository_meets_its_budget():
    """REQ-037 AC1: the committed baseline equals the files on this head."""
    from rules import budget_problems

    assert budget_problems(ROOT) == []


def budget_call(root: Path, *args: str) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(SCRIPT), "budget", "--root", str(root), *args]
    return subprocess.run(cmd, capture_output=True, text=True, check=False)  # nosec B603 - fixed argument list, no shell


def test_req037_budget_command_prints_counts_and_checks(tmp_path):
    """REQ-037 AC1: `budget` prints `<path> <words> <rules>`; `--check` exits 1 on a problem."""
    root = layout(tmp_path)
    shown = budget_call(root)
    assert shown.returncode == 0
    assert shown.stdout.splitlines()[0] == "CLAUDE.md 9 2"
    checked = budget_call(root, "--check")
    assert checked.returncode == 1 and "config/rule-budget.txt: cannot be read" in checked.stdout
    baseline(root)
    checked = budget_call(root, "--check")
    assert checked.returncode == 0 and checked.stdout.strip() == "ok rule-budget"


# --- the ceiling and one page per role (brief #2099, ADR-0874) --------------------------------

# The totals of `rules.py budget` on the head that last changed them: (words, rule lines). Each cut
# lowers it in the same pull request; raising it is a tests/kit/ change with an ADR (principle 11).
CEILING = (14878, 194)  # brief #2433 (ADR-0344): session rules 1 and conductor 3 words fewer
# The roles already on one page (ADR-0874 decision 4, Q-S5-3); each cut adds its role.
ONE_PAGE = ("builder", "drift-auditor", "personal-reviewer", "reader", "reviewer")
PAGE_WORDS = 600


def test_req037_totals_over_the_ceiling_fail_and_under_it_ask_to_lower_it(tmp_path):
    """REQ-037: the budget only goes down (ADR-0874); a cut lowers the ceiling with it."""
    from rules import budget_totals, ceiling_problems

    root = layout(tmp_path)
    words, rules = budget_totals(root)
    assert (words, rules) == (9 * 5 + len(AGENT.split()), 2 * 5 + 2)
    assert ceiling_problems(root, (words, rules)) == []
    over = ceiling_problems(root, (words - 1, rules - 1))
    assert len(over) == 2 and all("the budget only goes down (ADR-0874)" in p for p in over)
    under = ceiling_problems(root, (words + 1, rules))
    assert under == [
        f"rule budget: {words} words, ceiling {words + 1}; "
        "lower the ceiling in the same pull request"
    ]


def test_req037_this_repository_is_at_its_ceiling():
    """REQ-037: the totals on this head equal CEILING."""
    from rules import ceiling_problems

    assert ceiling_problems(ROOT, CEILING) == []


def test_req037_a_one_page_role_over_600_words_fails(tmp_path):
    """REQ-037: a role on one page stays at most 600 words, as `rules.py budget` counts them."""
    from rules import page_problems

    root = layout(tmp_path)
    agents = root / ".claude" / "agents"
    (agents / "short.md").write_text("word " * 600, encoding="utf-8")
    (agents / "long.md").write_text("word " * 601, encoding="utf-8")
    assert page_problems(root, ("short",), PAGE_WORDS) == []
    assert page_problems(root, ("short", "long"), PAGE_WORDS) == [
        ".claude/agents/long.md: 601 words, one page is at most 600 (ADR-0874)"
    ]
    assert page_problems(root, ("gone",), PAGE_WORDS) == [
        ".claude/agents/gone.md: the file is gone; remove the role from ONE_PAGE"
    ]


def test_req037_the_one_page_roles_of_this_repository_fit():
    """REQ-037: builder, drift-auditor, personal-reviewer and reviewer are on one page."""
    from rules import page_problems

    assert page_problems(ROOT, ONE_PAGE, PAGE_WORDS) == []


def test_req080_ac6_the_review_checklist_keeps_its_words_and_rules():
    """REQ-080 AC6 (brief #2397 answer 5): item 3's rewording raises neither count."""
    from rules import counts

    text = (ROOT / "config" / "review-checklist.md").read_text(encoding="utf-8")
    budget = (ROOT / "config" / "rule-budget.txt").read_text(encoding="utf-8")
    line = next(ln for ln in budget.splitlines() if ln.startswith("config/review-checklist.md "))
    assert line.split()[1:] == ["306", "12"]
    assert counts(text) == (306, 12)
    assert "Mocked internals?" in text


def test_req066_the_steward_holds_the_brief_rule_within_its_budget():
    """REQ-066 (brief #2402 answer 6): the filing line names tracing the code for every setting's
    impact and the check that holds it, and the steward file keeps its words and rules."""
    from rules import counts

    text = (ROOT / ".claude" / "agents" / "steward.md").read_text(encoding="utf-8")
    budget = (ROOT / "config" / "rule-budget.txt").read_text(encoding="utf-8")
    line = next(ln for ln in budget.splitlines() if ln.startswith(".claude/agents/steward.md "))
    assert line.split()[1:] == ["1080", "0"]  # brief #2607 (Q-2607-1 A): 13 words moved from conductor.md
    assert counts(text) <= (1080, 0)
    filing = next(x for x in text.splitlines() if "Before filing" in x)
    assert "trace the code for every setting's impact (`check_brief.py`)" in filing
    assert "| acceptance of a product | `accept` |" in text.splitlines()  # brief #2420 answer 4


def test_req054_ac8_the_conductor_reads_scorecard_issues_within_its_budget():
    """REQ-054 AC8 (brief #2419 answer 6, `Q-S0047-8`): an open `agk-scorecard` issue is read
    like a `found-bug` one, and the conductor file keeps its words and rules."""
    from rules import counts

    text = (ROOT / ".claude" / "agents" / "conductor.md").read_text(encoding="utf-8")
    budget = (ROOT / "config" / "rule-budget.txt").read_text(encoding="utf-8")
    line = next(ln for ln in budget.splitlines() if ln.startswith(".claude/agents/conductor.md "))
    assert line.split()[1:] == ["4591", "37"]  # brief #2607 (Q-2607-1 A): 13 words moved to steward.md
    assert counts(text) <= (4591, 37)
    read = next(x for x in text.splitlines() if "`agk-scorecard`" in x)
    assert "`found-bug`" in read and "`Scorecard: #<n>`" in read
    # REQ-058 AC4 (brief #2430 answer 3): the acceptance rule stands beside it, within the budget.
    assert "Acceptance (SPEC-0051 rule 8):" in read
