"""Tests of .claude/agents/steward.md and its wiring (SPEC-0059 rules 2, 15 and 19; brief #1320,
ADR-0557; REQ-066 AC1).

The role runs on the strongest tier at high effort, names its guard, starts on demand and names no
watch, loop or lease command; it carries the stage-to-skill table; the kit installs its files; and
principle 7 and `CLAUDE.md item 1` carry the one class of rule 15. No network.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AGENT = ROOT / ".claude" / "agents" / "steward.md"
FILES = (".claude/agents/steward.md", ".claude/hooks/steward_guard.py", "scripts/agk/steward.py")
SKILLS = (
    "start",
    "vision",
    "scope-review",
    "design",
    "stack",
    "plan-intake",
    "scope-lock",
    "brief",
    "issue",
    "board",
    "launch",
    "review",
    "doctor",
    "upgrade",
    "accept",  # brief #2420 answer 4: the acceptance of a product
)


def front_matter(text: str) -> str:
    found = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert found, "the agent file has front matter"
    return found.group(1)


def test_req066_the_agent_file_names_its_tier_and_its_guard():
    """REQ-066 AC1: rule 2, `design` on the `strongest` tier at `high`; the guard is its hook."""
    text = AGENT.read_text(encoding="utf-8")
    head = front_matter(text)
    assert re.search(r"^name: steward$", head, re.M)
    assert "PreToolUse" in head and ".claude/hooks/steward_guard.py" in head
    assert "the `strongest` tier at `high` effort" in text
    assert "kind `design`" in text
    assert "claude --agent steward" in text and "(verify" in text


def test_req066_the_agent_runs_no_watch_loop_or_lease():
    """REQ-066 AC1: rule 2, on demand only; rule 18, no step sleeps, polls or renews a lease."""
    text = AGENT.read_text(encoding="utf-8")
    assert "ScheduleWakeup" not in front_matter(text)
    for command in ("session.py watch", "conductor.py watch", "lease renew", "sleep "):
        assert command not in text, command
    assert "never `/loop`" in text
    assert "steward.py start --session" in text and "steward.py end --session" in text


def test_req066_the_agent_names_each_stage_skill_of_the_table():
    """REQ-066 AC1: rule 19, each stage and step names its kit skill."""
    text = AGENT.read_text(encoding="utf-8")
    rows = re.findall(r"^\| [^|]+ \| (.+) \|$", text, re.M)
    named = set(re.findall(r"`([a-z-]+)`", " ".join(rows)))
    for skill in SKILLS:
        assert skill in named, skill
        assert (ROOT / "skills" / skill / "SKILL.md").is_file(), skill


def test_req066_the_kit_installs_the_steward_files():
    """REQ-066 AC1: rule 2, the manifest lists the agent, the guard and the memory script."""
    manifest = json.loads((ROOT / "kit" / "manifest.json").read_text(encoding="utf-8"))
    for rel in FILES:
        assert rel in manifest["verbatim"], rel
        assert (ROOT / rel).is_file(), rel


def test_req066_principle_7_and_claude_item_1_carry_the_steward_class():
    """REQ-066 AC1: rule 15, the one class is added; principles 1 and 2 keep their text."""
    principles = (ROOT / "constitution" / "principles.md").read_text(encoding="utf-8")
    seven = re.search(r"^7\. (.+)$", principles, re.M).group(1)
    assert "steward" in seven and "evidence" in seven and "(verify)" in seven
    assert "steward" not in re.search(r"^1\. (.+)$", principles, re.M).group(1)
    two = re.search(r"^2\. (.+)$", principles, re.M).group(1)  # brief #2269: its setup sentence
    assert "steward" not in two.split(" The second exception: ", 1)[0]
    core = (ROOT / "config" / "core-rules.md").read_text(encoding="utf-8")
    item = core.split("\n1. You implement;", 1)[1].split("\n\n", 1)[0]
    assert "steward" in item and "SPEC-0059 rule 3" in item and "the owner" in item


def test_req066_the_agent_refreshes_before_a_list_instead_of_reading_in_full():
    """REQ-066 AC1: brief #1702 answer 3, before a list or a summary the steward runs `refresh`
    and never reads the memory issue or the pull requests in full for it."""
    text = AGENT.read_text(encoding="utf-8")
    start = text.split("Start and end.", 1)[1].split("\n\n", 1)[0]
    assert "python3 scripts/agk/steward.py refresh --session <session>" in start
    assert "Before a list or a summary is posted" in start
    assert "never read the memory issue or the pull requests in full" in start


def test_req066_2613_the_memory_sentence_names_how_a_comment_id_is_cited():
    """REQ-066 AC1: brief #2613 answer 1, the Memory paragraph names `comment <id>`, the form the
    data guard passes, so a note citing its evidence is written once."""
    text = AGENT.read_text(encoding="utf-8")
    memory = text.split("\nMemory. ", 1)[1].split("\n\n", 1)[0]
    assert "with evidence (ids as `comment <id>`;" in memory


def test_req073_the_steward_checks_the_cloud_loop_and_changes_a_task_only_on_a_yes():
    """REQ-073: brief #2491 answer 3, the role file sends the cloud loop to its guide and changes
    a task only on the owner's yes in that chat, quoted, never from a scheduled run; the guide's
    steward section runs `cloud.py check` on the saved list, one plain line per finding with its
    fix, and reports a failed canary in a job the same way. The role file keeps its budget."""
    text = AGENT.read_text(encoding="utf-8")
    line = next(x for x in text.splitlines() if "agk-guard-canary" in x)
    for words in (
        "`docs/guides/cloud.md`",
        "only on the owner's quoted yes here",
        "never in a scheduled run",
    ):
        assert words in line, words
    guide = (ROOT / "docs" / "guides" / "cloud.md").read_text(encoding="utf-8")
    section = guide.split("## The steward", 1)[1].split("\n## ", 1)[0]
    for words in (
        "cloud.py check --tasks",
        "one plain line",
        "its fix",
        "agk-guard-canary",
        "never deleted",
        "the owner's yes in that chat",
        "never from a scheduled run",
    ):
        assert words in section, words


def test_req041_the_steward_names_a_dead_conductor_start_and_fires_nothing():
    """REQ-041: brief #2482 answer 3: on the `restart: due` line of a start that took no lease the
    steward names that start and its time to the owner, sends no `Tell:` and fires nothing;
    the guide gives the launcher the same printed rule (answer 4)."""
    text = " ".join(AGENT.read_text(encoding="utf-8").split())
    line = text.split("The conductor.", 1)[1].split("Asked in plain words", 1)[0]
    for words in (
        "On `lease --show`'s `restart: due (start` line",
        "name that start and its time",
        "no `Tell:`",
        "fire nothing",
    ):
        assert words in line, words
    guide = " ".join(
        (ROOT / "docs" / "guides" / "reference.md").read_text(encoding="utf-8").split()
    )
    for words in (
        "`restart: due`",
        "`restart: wait <m> min",
        "`restart: none (agk paused)`",
        "never on a time window of its own",
    ):
        assert words in guide, words


def conductor_paragraph() -> str:
    text = " ".join(AGENT.read_text(encoding="utf-8").split())
    return text.split("The conductor.", 1)[1].split("Asked in plain words", 1)[0]


def test_req041_with_no_live_start_the_steward_says_since_when_and_names_no_restarter():
    """REQ-041: brief #2607 answer 1: on `restart: due (no live start)` the steward says from the
    `last:` line since when nothing has run the conductor and names no restarter; answer 5: the
    paragraph names no scheduled task, so a launcher that is off is never named from memory."""
    line = conductor_paragraph()
    for words in (
        "`restart: due (no live start)`",
        "say since when from its `last:` line",
        "name no restarter",
        "no `Tell:`",
        "fire nothing",
    ):
        assert words in line, words
    assert "scheduled task" not in line and "launcher" not in line


def test_req041_the_conductor_paragraph_has_a_rule_for_every_restart_form():
    """REQ-041: brief #2607 answer 6: the class stays closed: every `restart:` form that
    `conductor.restart_line` can return, read from its source up to the first placeholder, is
    named in backticks in the steward's conductor paragraph, so a new form without a rule fails."""
    import ast

    source = (ROOT / "scripts" / "agk" / "conductor.py").read_text(encoding="utf-8")
    function = next(
        n for n in ast.walk(ast.parse(source))
        if isinstance(n, ast.FunctionDef) and n.name == "restart_line"
    )  # fmt: skip
    forms = set()
    for node in ast.walk(function):
        if isinstance(node, ast.Return) and node.value is not None:
            value = node.value
            first = value.values[0] if isinstance(value, ast.JoinedStr) else value
            if isinstance(first, ast.Constant) and str(first.value).startswith("restart: "):
                forms.add(str(first.value).rstrip(" ("))
    assert forms == {"restart: due (no live start)", "restart: wait", "restart: due"}, forms
    line = conductor_paragraph()
    for form in forms:
        assert f"`{form}" in line, form
    assert "`restart: wait`" in line


def test_req066_every_step_of_rule_19_resolves_to_its_skill_through_the_role_file():
    """REQ-066 AC1: brief #2482 fix list item 2: each step name of SPEC-0059 rule 19's table, a
    trailing note in brackets left out, resolves through `steward_evidence.skill_line` against the
    role file to the table's skill, so a shortened label fails here and not in a project."""
    import sys

    sys.path.insert(0, str(ROOT / "scripts" / "agk"))
    import steward_evidence

    spec = next((ROOT / "docs" / "specs").glob("0059-*.md")).read_text(encoding="utf-8")
    rule = spec.split("\n19. ", 1)[1].split("\n20. ", 1)[0]
    rows = re.findall(r"^\s*\| ([^|`][^|]*?) \| (`[^|]+?) \|$", rule, re.M)
    assert len(rows) >= 13, rows
    for step, skill in rows:
        step = re.sub(r" \([^)]*\)$", "", step)
        assert steward_evidence.skill_line(ROOT, step, {}) == f"skill: {skill}", step
