"""With nobody present the grill goes on for the open critical items only (SPEC-0073 rules 6 and 7;
REQ-080; brief #2702, ADR-1098).

`grill.py record --id checkpoint --choice critical-only --who "nobody present"` is accepted, a go on
by nobody present is still refused, and the skill has no way through the checkpoint with nobody
present that leaves a critical item open by design. Fixtures in `tmp_path` only: invented data, no
network, no model.
"""

from __future__ import annotations

import json
import re
import shlex
import shutil
import sys
from pathlib import Path

import pytest
from test_grill import KIT_ROOT, SCRIPT, SOLO, answers_file, grill, project, ready, record, words
from test_grill_checkpoint_choice import (
    GO_ON,
    NO_CHOICE,
    SKILL,
    add,
    asked_rows,
    choose,
    settled_line,
)

sys.path.insert(0, str(SCRIPT.parent))

import playbook_format  # noqa: E402

NOBODY = "nobody present"
CRITICAL_ONLY = "; past budget: critical items only (nobody present)"
DOMAINS = sorted(p.stem for p in (KIT_ROOT / "config" / "domains").glob("*.toml"))


@pytest.fixture
def root(tmp_path: Path) -> Path:
    return project(tmp_path, SOLO)


def assume(root: Path, path: Path, item: str, *more: str) -> None:
    claim = words(root, "An invented assumption")
    args = ("--assumption", claim, "--test", "Ask five invented users", *more)
    found = record(root, path, item, *args)
    assert found.returncode == 0, found.stdout + found.stderr


# --- answers 1, 3 and 4: the choice and the settled line ------------------------------------------


def test_nobody_present_may_choose_the_critical_items_only(root):
    """REQ-080: brief #2702 answers 1, 3 and 7 (accepted, and the settled line names it)."""
    path = answers_file(root, {"answers": [], "grill": asked_rows(12)})
    found = choose(root, path, "critical-only", NOBODY)
    assert found.returncode == 0, found.stdout + found.stderr
    assert found.stdout == "recorded: checkpoint critical-only\n"
    assume(root, path, "success")
    assert settled_line(root, path).endswith(CRITICAL_ONLY)


def test_a_go_on_by_nobody_present_is_still_refused(root):
    """REQ-080: brief #2702 answers 1 and 7 (no record of a yes that nobody gave)."""
    path = answers_file(root)
    before = path.read_bytes()
    found = choose(root, path, "go-on", NOBODY)
    assert found.returncode == 1 and "(setting: --who)" in found.stdout
    assert "critical items only" in found.stdout  # the refusal names the way that is open
    assert path.read_bytes() == before


def test_at_the_budget_the_line_is_unchanged(root):
    """REQ-080: brief #2702 answer 3 (the phrase comes past the budget only)."""
    path = answers_file(root, {"answers": [], "grill": asked_rows(12)})
    assert choose(root, path, "critical-only", NOBODY).returncode == 0
    assert re.fullmatch(r"settled \d+/\d+", settled_line(root, path))


def test_the_items_left_open_call_for_no_other_choice(root):
    """REQ-080: brief #2702 answers 2 and 4 (non-critical ones, and a critical one with no test)."""
    path = answers_file(root, {"answers": [], "grill": asked_rows(12)})
    assert choose(root, path, "critical-only", NOBODY).returncode == 0
    for item in ("success", "guardrails", "stop"):
        assert record(root, path, item, "--open").returncode == 0
    assert settled_line(root, path).endswith(CRITICAL_ONLY)
    assert ready(root, path).returncode == 1  # the critical one is open, and the line says so


@pytest.mark.parametrize("opened_first", [False, True])
def test_a_non_critical_item_answered_under_it_has_no_recorded_choice(root, opened_first):
    """REQ-080: brief #2702 answer 1 (the choice covers the critical items and nothing else)."""
    path = answers_file(root, {"answers": [], "grill": asked_rows(12)})
    assert choose(root, path, "critical-only", NOBODY).returncode == 0
    if opened_first:
        assert record(root, path, "guardrails", "--open").returncode == 0
    assume(root, path, "guardrails", *(["--replace"] if opened_first else []))
    assert settled_line(root, path).endswith(NO_CHOICE)


def test_it_does_not_cover_what_was_asked_before_it_with_no_choice(root):
    """REQ-080: brief #2702 answer 1 (14 of 12 asked, then the choice for the critical ones)."""
    path = answers_file(root, {"answers": [], "grill": asked_rows(14)})
    assert choose(root, path, "critical-only", NOBODY).returncode == 0
    assert settled_line(root, path).endswith(NO_CHOICE)


def test_a_person_s_go_on_before_it_still_covers_its_own_questions(root):
    """REQ-080: brief #2702 answer 4 (the person went on, then left)."""
    path = answers_file(root, {"answers": [], "grill": asked_rows(12)})
    assert choose(root, path, "go-on").returncode == 0
    add(path, asked_rows(2, 12))
    assert choose(root, path, "critical-only", NOBODY).returncode == 0
    assume(root, path, "success")
    assert settled_line(root, path).endswith(CRITICAL_ONLY)


def test_a_person_who_answers_later_has_the_last_row(root):
    """REQ-080: brief #2702 answer 4 (a new row, the last one wins, both are kept)."""
    path = answers_file(root, {"answers": [], "grill": asked_rows(12)})
    assert choose(root, path, "critical-only", NOBODY).returncode == 0
    assume(root, path, "success")
    assert choose(root, path, "stop").returncode == 0
    assert settled_line(root, path).endswith(CRITICAL_ONLY)  # asked under it, before the stop
    assert choose(root, path, "go-on").returncode == 0
    add(path, asked_rows(1, 12))
    assert settled_line(root, path).endswith(GO_ON)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert [r["choice"] for r in data["checkpoints"]] == ["critical-only", "stop", "go-on"]


# --- answers 2 and 8: the skill -------------------------------------------------------------------

FORM = re.compile(r'(?m)^python3 .*--choice (\S+) --who "nobody present"$')
OLD = """6. At the checkpoint, when no person can answer, the grill stops: record this.

```
python3 "x/grill.py" record --answers ANSWERS --id checkpoint --choice stop --who "nobody present"
```
"""


def ways(text: str) -> list[tuple[str, str]]:
    """Each choice TEXT records for nobody present, with the prose since the command before it."""
    found = []
    for match in FORM.finditer(text):
        prose = text[: match.start()].rsplit("```", 1)[0].rsplit("```", 1)[-1]
        found.append((match[1], " ".join(prose.split())))
    return found


def leaves_critical_open(text: str) -> list[str]:
    """The ways of TEXT that end the grill while a critical item may still be open."""
    return [
        choice
        for choice, prose in ways(text)
        if choice != "critical-only" and "no critical item open" not in prose.lower()
    ]


def test_no_way_of_the_skill_with_nobody_present_leaves_a_critical_item_open():
    """REQ-080: brief #2702 answer 8 (the class), with the text of before as the control."""
    text = SKILL.read_text(encoding="utf-8")
    assert [choice for choice, _ in ways(text)] == ["critical-only", "stop"]
    assert leaves_critical_open(text) == []
    assert leaves_critical_open(OLD) == ["stop"]


def test_the_skill_settles_a_critical_item_as_a_tested_assumption_never_as_stated():
    """REQ-080: brief #2702 answers 2 and 4."""
    text = " ".join(SKILL.read_text(encoding="utf-8").split())
    part = text.split('--choice critical-only --who "nobody present"', 1)[1].split("```", 2)[1]
    assert "`--assumption`" in part and "its test" in part and "never `--stated`" in part
    assert "fact" in part  # a fact prints no recommendation: the skill says what to assume
    assert "`--open`" in part and "`D-<n>`" in part


def skill_form(flag: str) -> list[str]:
    """The arguments of the skill's first `record` command that holds FLAG, as written."""
    lines = SKILL.read_text(encoding="utf-8").splitlines()
    return shlex.split(next(x for x in lines if x.startswith("python3 ") and flag in x))[2:]


@pytest.mark.parametrize("depth", ["light", "standard", "deep"])
@pytest.mark.parametrize("domain", [None, *DOMAINS])
def test_the_skill_s_own_commands_reach_every_critical_item(tmp_path, domain, depth):
    """REQ-080: brief #2702 answer 8 (`critical <t>/<t>` for each shipped domain and depth)."""
    table = f'[domain]\npacks = ["{domain}"]\n' if domain else ""
    root = project(tmp_path, SOLO + table)
    shutil.copytree(KIT_ROOT / "config" / "domains", root / "config" / "domains")
    path = answers_file(root, {"answers": [], "grill": asked_rows(20)})
    put = {"ANSWERS": str(path), "FILE": words(root, "An invented assumption"), "TEXT": "A trial"}
    args = [put.get(a, a) for a in skill_form("critical-only")]
    assert grill(root, *args).returncode == 0
    printed = grill(root, "questions", "--answers", str(path), "--depth", depth).stdout
    critical = re.findall(r"(?m)^(\S+) \(critical\) ", printed)
    assert "success" in critical
    for item in critical:
        args = [{**put, "ID": item}.get(a, a) for a in skill_form("--assumption")]
        found = grill(root, *args)
        assert found.returncode == 0, found.stdout + found.stderr
    found = ready(root, path, "--depth", depth)
    total = len(critical)
    assert found.returncode == 0, found.stdout + found.stderr
    assert found.stdout.startswith(f"critical {total}/{total}; risk accepted: none;")


def test_every_shipped_work_type_s_critical_items_are_asked_at_every_depth():
    """REQ-080: brief #2702 answer 8 (an item the depth never prints could not be settled)."""
    found = {}
    for path in sorted((KIT_ROOT / playbook_format.FOLDER).glob("*.toml")):
        for item, _, depth, critical in playbook_format.grill_items(path):
            if critical and depth != playbook_format.GRILL_DEPTHS[0]:
                found[f"{path.stem}: {item}"] = depth
    assert found == {}
