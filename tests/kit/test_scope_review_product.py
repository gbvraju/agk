"""Tests of the product review step of `/agk:scope-review` (brief #2698, ADR-1097; REQ-080).

SPEC-0073 rule 16 names five items an independent product review finds, and the evaluation rubric
scores some of them. The five are read here from the spec and the rubric, never retyped, so a new
item cannot rest on a review that never looks. Files only; no network, no model. The skill's other
steps are tested in `tests/kit_dev/test_scope_review_skill.py`.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
SKILL = KIT_ROOT / "skills" / "scope-review" / "SKILL.md"
RUBRIC = KIT_ROOT / "evals" / "rubric.toml"
SPLIT = re.compile(r", | and | or ")


def flat(text: str) -> str:
    return " ".join(text.split())


def part(start: str, end: str) -> str:
    """The skill's text from the one `start` to the first `end` after it, on one line."""
    text = SKILL.read_text(encoding="utf-8")
    assert text.count(start) == 1, start
    return flat(text.split(start, 1)[1].split(end, 1)[0])


def review() -> str:
    return part("\n5a. **The product review.**", "\n6. **")


def report() -> str:
    return part("\n6. **The report.**", "\n## Step 2")


def spec_items() -> list[str]:
    spec = next((KIT_ROOT / "docs" / "specs").glob("0073-*.md")).read_text(encoding="utf-8")
    found = re.findall(r"independent product review finds no missing ([^;]+);", spec)
    assert len(found) == 1
    return SPLIT.split(found[0])


def rubric_items(text: str) -> list[str]:
    """The items a criterion says the independent review finds; one of another form fails."""
    found = re.fullmatch(r"The independent review finds (.+) present\.", text)
    assert found, text
    return [item.removeprefix("the ") for item in SPLIT.split(found.group(1))]


def missing(items: list[str], text: str) -> list[str]:
    return [item for item in items if f"**{item}" not in text]


def test_req080_the_step_names_the_five_items_of_rule_16():
    """REQ-080 AC5: answer 1."""
    items = spec_items()
    assert len(items) == 5
    assert missing(items, review()) == []


@pytest.mark.parametrize(
    "source", ["`docs/discovery/*.md`", "`docs/architecture.md`", "Accepted stack record"]
)
def test_req080_the_step_reads_the_three_records(source):
    """REQ-080 AC5: answer 1."""
    assert source in review()


def test_req080_each_item_is_present_with_its_location_or_missing_and_no_value_is_copied():
    """REQ-080 AC5: answer 1."""
    step = review()
    assert "`present (<location>)`" in step and "`missing`" in step
    assert "Never copy a value" in step


def test_req080_before_the_design_two_items_read_not_yet():
    """REQ-080 AC5: answer 3, never counted as missing."""
    assert "`not yet: no design`" in review()
    assert "`not yet: no design` is not counted" in report()


def test_req080_a_recommended_number_and_two_records_are_told():
    """REQ-080 AC5: answer 4."""
    step = review()
    assert "`present (recommendation) (<location>)`" in step
    assert "more than one discovery record" in step


def test_req080_the_report_has_its_section_before_the_conflicts_and_its_count():
    """REQ-080 AC5: answer 2."""
    step = report()
    assert step.index("`## Product review`") < step.index("`## Conflicts`")
    assert "<s> sources read, <m> of 5 missing`" in step


def test_req080_every_item_the_rubric_gives_the_independent_review_is_in_the_step():
    """REQ-080 AC5: answer 8, the class stays closed."""
    rubric = tomllib.loads(RUBRIC.read_text(encoding="utf-8"))
    texts = [c["text"] for layer in rubric["layer"] for c in layer["criteria"]]
    named = [t for t in texts if "independent" in t.lower() and "review" in t.lower()]
    assert named
    for text in named:
        assert missing(rubric_items(text), review()) == [], text


def test_req080_a_new_item_or_form_in_the_rubric_fails():
    """REQ-080 AC5: answer 8, the check itself."""
    new = rubric_items("The independent review finds the threat list and the exit plan present.")
    assert missing(new, "**threat list**") == ["exit plan"]
    with pytest.raises(AssertionError):
        rubric_items("An independent review confirms the exit plan.")
