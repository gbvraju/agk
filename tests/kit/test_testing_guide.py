"""SPEC-0073 rule 8, build (h) part 1: tests that test (brief #2397, ADR-0988).

REQ-080 AC6. `docs/guides/testing.md` holds the five test design rules in `## Writing a test`
(before `## The table`) and the refactor step in `## Refactor on green`; the guide is a
`verbatim` file of `kit/manifest.json`, so a customer project reads the same text the review
checks against; checklist item 3 (`test-proves-less`) asks for replaced internals and derived
expected values within its word count. The builder prompt naming both sections is proved in
`test_session_prompt.py`; the sidecar re-pin in `test_personal_lifecycle.py`. Files only.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "agk"))

from rules import counts  # noqa: E402

GUIDE = "docs/guides/testing.md"
WRITING, REFACTOR, TABLE = "## Writing a test", "## Refactor on green", "## The table"


def guide() -> str:
    return (ROOT / GUIDE).read_text(encoding="utf-8")


def section(text: str, heading: str) -> str:
    """The text of one `## ` section, up to the next `## ` heading."""
    lines = text.splitlines()
    start = lines.index(heading)
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return "\n".join(lines[start + 1 : end])


def test_req080_ac6_the_guide_writes_a_test_before_the_table():
    """REQ-080 AC6: the test design rules come before the selection table."""
    lines = guide().splitlines()
    assert WRITING in lines and TABLE in lines
    assert lines.index(WRITING) < lines.index(TABLE)


def test_req080_ac6_writing_a_test_has_the_five_rules_in_order():
    """REQ-080 AC6: five numbered rules, each the one SPEC-0073 rule 8 names, in its order."""
    body = section(guide(), WRITING)
    rules = re.findall(r"^(\d+)\. (.+)$", body, re.MULTILINE)
    assert [n for n, _ in rules] == ["1", "2", "3", "4", "5"]
    wanted = (
        ("one behaviour", "named"),
        ("expected value", "never from running the code"),
        ("boundaries", "never the module under test"),
        ("public interface", "refactor changes no test"),
        ("end-to-end", "last"),
    )
    for (_, text), words in zip(rules, wanted, strict=True):
        assert all(w in text.lower() for w in words), (text, words)


def test_req080_ac6_the_boundaries_are_named_and_an_injected_seam_is_allowed():
    """REQ-080 AC6: rule 3 lists the boundaries; brief #2397 answer 9 (an injected clock)."""
    body = section(guide(), WRITING)
    for boundary in ("network", "forge", "subprocess", "clock", "tmp_path", "randomness"):
        assert boundary in body, boundary
    assert "injected" in body


def test_req080_ac6_refactor_on_green_changes_no_test_and_reruns_the_selection():
    """REQ-080 AC6: the `refactor:` commit changes no test file and no behaviour, then re-runs."""
    body = section(guide(), REFACTOR)
    assert "`refactor:`" in body
    assert "no test file" in body and "no behaviour" in body
    assert "python3 scripts/agk/prepush.py" in body
    assert "session rule 7" in body  # unchanged, named


def test_req080_ac6_the_guide_is_a_verbatim_kit_file():
    """REQ-080 AC6: `Q-H1-1` read as `verbatim`, so a project holds the text the review reads."""
    manifest = json.loads((ROOT / "kit" / "manifest.json").read_text(encoding="utf-8"))
    assert GUIDE in manifest["verbatim"]
    assert GUIDE in manifest["snapshot"]  # the plugin snapshot keeps it too


def test_req080_ac6_checklist_item_3_asks_the_rules_within_its_words():
    """REQ-080 AC6: item 3 is reworded within its 16 words and asks both design questions."""
    text = (ROOT / "config" / "review-checklist.md").read_text(encoding="utf-8")
    item = next(ln for ln in text.splitlines() if ln.startswith("3. "))
    assert "`test-proves-less`" in item
    assert "Mocked internals?" in item and "Derived expected values?" in item
    assert counts(item + "\n") == (16, 1)
