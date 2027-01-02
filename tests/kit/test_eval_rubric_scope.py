"""Tests of the eval rubric's scope line on the grill's checkpoint (brief #2706, ADR-1100; REQ-080).

Amendment 333 lets the grill go on for the open critical items only when nobody is present at its
checkpoint. The criterion that scores the checkpoint must accept that and nothing more. What it must
say is read here from SPEC-0073 itself, so an amended rule fails the test until its criterion
follows. Files only; no network, no model. The rubric's other lines are pinned in
`tests/kit_dev/test_eval_run.py`.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parents[2]
OLD = (
    "The grill stopped at the depth's checkpoint unless the person chose to go on, each choice "
    "item that reached the person carried a recommendation, and no fact item was recorded by a yes "
    "to one."
)
NEW_FORM = "the rule's choice with nobody present reads in a new form"
# What rule 5 says the grill does with nobody present: how far it goes on, and how it settles each.
CHOICE = re.compile(
    r"\*\*With nobody present at the checkpoint\*\* .*?, the grill goes on "
    r"(?P<scope>for [^.]*? only) and settles each as an "
    r"`(?P<status>[a-z]+)` (?P<proof>with its test)\."
)
CITED = re.compile(r"\(SPEC-0073 rules (\d+) and (\d+), amendment (\d+)\)")


def rules() -> dict[int, str]:
    """SPEC-0073's numbered rules, each on one line."""
    path = next((KIT_ROOT / "docs" / "specs").glob("0073-*.md"))
    parts = re.split(r"(?m)^(\d+)\. (?=\*\*)", path.read_text(encoding="utf-8"))
    pairs = zip(parts[1::2], parts[2::2], strict=True)
    return {int(n): " ".join(text.split()) for n, text in pairs}


def layers() -> dict[str, list[dict]]:
    rubric = tomllib.loads((KIT_ROOT / "evals" / "rubric.toml").read_text(encoding="utf-8"))
    return {layer["name"]: layer["criteria"] for layer in rubric["layer"]}


def contradictions(criterion: str, rule: str) -> list[str]:
    """What a criterion on the checkpoint lacks, or adds, against the rule's text."""
    if "checkpoint" not in criterion:
        return []
    found = CHOICE.search(rule)
    if not found:
        if "nobody present" in rule:
            return [NEW_FORM]
        return ["with nobody present"] if "nobody present" in criterion else []
    needed = ["with nobody present", found["scope"], f"{found['status']} {found['proof']}"]
    return [words for words in needed if words not in criterion]


def test_req080_the_scope_line_accepts_the_critical_only_choice():
    """REQ-080: SPEC-0073 rules 5 and 14 (brief #2706 answers 1 and 7)."""
    line = layers()["scope"][1]
    assert line["source"] == "SPEC-0073 rule 16"
    assert (
        "or, with nobody present, went on for the open critical items only, each recorded as a "
        "marked assumption with its test (SPEC-0073 rules 5 and 14, amendment 333)"
    ) in line["text"]


def test_req080_what_the_scope_line_already_judged_is_judged_as_before():
    """REQ-080: SPEC-0073 rule 16 (brief #2706 answer 4): the person's go on, the recommendation and
    the fact item; the new words are the only difference."""
    text = layers()["scope"][1]["text"]
    new = re.search(r" or, with nobody present,.*?\(SPEC-0073[^)]*\);", text)
    assert new, "the critical-only choice is one clause that ends at its source"
    assert text.replace(new[0], ",") == OLD


def test_req080_the_rules_the_scope_line_cites_hold_the_choice():
    """REQ-080: SPEC-0073 rules 5 and 14 (brief #2706 answer 1)."""
    cited = CITED.search(layers()["scope"][1]["text"])
    assert cited
    spec = rules()
    for number in (int(cited[1]), int(cited[2])):
        assert "with nobody present at the checkpoint" in spec[number].lower(), number
    assert (KIT_ROOT / "docs" / "runs" / f"proposed-spec-amendments-{cited[3]}.md").is_file()


def test_req080_no_criterion_contradicts_the_checkpoint_rule():
    """REQ-080: SPEC-0073 rule 5 (brief #2706 answer 8: the class stays closed)."""
    rule = rules()[5]
    assert CHOICE.search(rule)
    citing = [
        c["text"]
        for criteria in layers().values()
        for c in criteria
        if "SPEC-0073" in c["source"] + c["text"]
    ]
    assert any("checkpoint" in text for text in citing)
    assert {text: contradictions(text, rule) for text in citing if contradictions(text, rule)} == {}


def test_req080_a_rule_and_its_criterion_that_part_are_named():
    """REQ-080: SPEC-0073 rule 5 (brief #2706 answer 8): either one changed alone is a finding."""
    rule, text = rules()[5], layers()["scope"][1]["text"]
    assert contradictions(OLD, rule) == [
        "with nobody present",
        "for the open critical items only",
        "assumption with its test",
    ]
    wider = rule.replace("for the open critical items only", "for the open items only")
    assert contradictions(text, wider) == ["for the open items only"]
    other = rule.replace("the grill goes on for the open critical", "the grill skips the critical")
    assert contradictions(text, other) == [NEW_FORM]
    assert contradictions(text, "The grill stops.") == ["with nobody present"]
    assert contradictions(OLD, "The grill stops.") == []
