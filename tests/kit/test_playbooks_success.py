"""Tests that success is asked as a business result with a number (SPEC-0073 rules 3 and 16;
REQ-080 AC1; brief #2685, ADR-1091).

Every shipped playbook's `success` question asks first for a business result with a number and a
date, then for the product result that shows it on the way, and the vision skill recommends a
business result when the person gives no number. The playbooks are found by a glob, so a new one
cannot ask for a technical result alone. Files of the kit only: no network.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
PLAYBOOKS = sorted((KIT_ROOT / "config" / "playbooks").glob("*.toml"))
QUESTION = re.compile(
    r"Which business result shows [^,?]+, with a number and a date "
    r"\(for example people served, money taken or time saved\), and which [^,?]+ on the way\?"
)


def success_texts(path: Path) -> list[str]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return [row["text"] for row in data.get("discovery", []) if row["id"] == "success"]


def measure_step() -> str:
    """Step 2 of the vision skill, the draft of the vision's sections, on one line."""
    text = (KIT_ROOT / "skills" / "vision" / "SKILL.md").read_text(encoding="utf-8")
    step = text.split("\n2. ", 1)[1].split("\n3. ", 1)[0]
    return " ".join(step.split())


def test_ac1_the_shipped_playbooks_are_found():
    """REQ-080 AC1: brief #2685 answer 8 (the glob below never passes on an empty list)."""
    assert {"default", "api-service", "web-app", "mobile"} <= {p.stem for p in PLAYBOOKS}
    assert any(success_texts(p) for p in PLAYBOOKS)


@pytest.mark.parametrize("path", PLAYBOOKS, ids=lambda p: p.stem)
def test_ac1_every_success_question_asks_for_a_business_result_with_a_number(path):
    """REQ-080 AC1: brief #2685 answers 1 and 8 (a playbook with no `success` item is unchanged)."""
    for text in success_texts(path):
        assert QUESTION.fullmatch(text), f"{path.name}: success asks for no business result"


def test_ac1_each_work_type_keeps_its_own_words_for_the_product_result():
    """REQ-080 AC1: brief #2685 answer 1 (calls, pages and the device stay in their questions)."""
    for name, words in (("api-service", "calls"), ("web-app", "pages"), ("mobile", "device")):
        (text,) = success_texts(KIT_ROOT / "config" / "playbooks" / f"{name}.toml")
        assert words in text.split("and which ", 1)[1]


def test_ac1_the_vision_step_recommends_a_business_result_when_no_number_is_given():
    """REQ-080 AC1: brief #2685 answer 2 (one result, its number, its source, its measure)."""
    step = measure_step()
    assert "the person gives no success number, recommend one business result with a number" in step
    assert "its source (the idea, the product file or a pack) and how it is measured" in step


def test_ac1_the_vision_step_never_takes_passing_tests_as_the_success_number():
    """REQ-080 AC1: brief #2685 answers 2 and 4 (a test count is the product result, asked once)."""
    step = measure_step()
    assert "Tests passing is a product result, never the success number" in step
    assert "ask once for the business result, within the grill's budget" in step


def test_ac1_a_recommended_number_is_never_written_as_the_persons_answer():
    """REQ-080 AC1: ADR-0941 decision 2 (success is a fact: the person's own words, never a yes)."""
    step = measure_step()
    assert "as the grill's one follow-up. It is never recorded as their answer" in step
    assert "only a number in the person's own words goes in the vision" in step
