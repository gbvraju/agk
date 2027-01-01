"""Tests of the discovery record's `- Problem statement:` line (SPEC-0048 rule 5, amendment 332;
REQ-080; brief #2703, ADR-1099).

The header quotes the person's opening words, often an idea. Once the grill settles its `problem`
item, `front_door.py discovery-write` names that problem under the quoted words, pointing at its
`A-<n>` line, and `check-discovery` fails a line that points elsewhere or says something else.
Fixtures in `tmp_path` only: invented data (`example.com`), no network, no model.
"""

from __future__ import annotations

import hashlib
import re
import tomllib
from pathlib import Path

import pytest
from test_front_door_entry import KIT_ROOT, WORDS, answers, issue, run
from test_front_door_quality import DEFAULT, RISKS, document, project

CLAIM = 'Shops lose "paid" orders at checkout.'
SUCCESS = {"id": "success", "claim": "Ten lost orders a month by June.", "status": "stated"}
ASSUMED = {"id": "problem", "claim": CLAIM, "status": "assumption", "test": "Ask five shops."}
STATED = {"id": "problem", "claim": CLAIM, "status": "stated"}
NAME = "- Problem statement:"
END = "<!-- agk:problem-end -->"
RUBRIC = KIT_ROOT / "evals" / "rubric.toml"


def line_of(doc: Path) -> str:
    """The one Problem statement line, which follows the quoted words at once."""
    lines = doc.read_text(encoding="utf-8").split("\n")
    assert sum(ln.startswith(NAME) for ln in lines) == 1
    line = lines[lines.index(END) + 1]
    assert line.startswith(NAME)
    return line


def check(root: Path) -> str:
    """What `check-discovery` prints when it fails; empty when it passes."""
    proc = run(root, "check-discovery")
    assert proc.returncode in (0, 1), proc.stderr
    return proc.stdout if proc.returncode else ""


# --- answers 1 and 4: the line ---------------------------------------------------------------------


@pytest.mark.parametrize("row", [ASSUMED, STATED], ids=["assumption", "stated"])
def test_req080_a_settled_problem_is_named_under_the_quoted_words(tmp_path, row):
    """REQ-080 AC4: answer 1, the claim as given and the number of its own `A-<n>` line."""
    doc = document(tmp_path, [SUCCESS, row])
    text = doc.read_text(encoding="utf-8")
    number = re.search(r"^- A-(\d+): problem: ", text, re.M).group(1)
    assert line_of(doc) == f'{NAME} "{CLAIM}" (A-{number})'
    assert check(tmp_path) == ""


def test_req080_the_last_answer_to_the_problem_item_is_the_one_named(tmp_path):
    """REQ-080 AC4: answer 1, a problem reworded in the grill, its white space on one line."""
    later = {**STATED, "claim": "Shops lose\n  orders."}
    doc = document(tmp_path, [ASSUMED, later])
    assert line_of(doc) == f'{NAME} "Shops lose orders." (A-1)'
    assert check(tmp_path) == ""


def test_req080_the_quoted_words_and_their_digest_stay_as_they_were(tmp_path):
    """REQ-080 AC4: answer 4."""
    text = document(tmp_path, [STATED]).read_text(encoding="utf-8")
    digest = hashlib.sha256(WORDS.encode("utf-8")).hexdigest()
    assert f"<!-- agk:problem sha256={digest} -->\n{WORDS}\n{END}\n{NAME}" in text


# --- answer 3: no line -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "rows",
    [
        [SUCCESS],
        [STATED, {"id": "problem", "claim": CLAIM, "status": "open"}],
        [{"id": "problem", "risk": "Risk accepted: problem (2027-01-01T10:00:00Z)"}],
    ],
    ids=["not-asked", "open", "risk-accepted-only"],
)
def test_req080_a_problem_that_is_not_settled_writes_no_line(tmp_path, rows):
    """REQ-080 AC4: answer 3, the problem item absent, open or only risk-accepted."""
    assert NAME not in document(tmp_path, rows).read_text(encoding="utf-8")
    assert check(tmp_path) == ""


def test_req080_no_grill_writes_no_line(tmp_path):
    """REQ-080 AC4: answer 3."""
    source = issue(tmp_path, f"Problem: {WORDS}")
    args = ["--issue", str(source), "--answers", str(answers(tmp_path))]
    assert run(tmp_path, "discovery-write", *args).returncode == 0
    (doc,) = (tmp_path / "docs" / "discovery").glob("*.md")
    assert NAME not in doc.read_text(encoding="utf-8")
    assert check(tmp_path) == ""


# --- answer 2: the check -----------------------------------------------------------------------------


def test_req080_a_record_written_before_the_line_passes(tmp_path):
    """REQ-080 AC4: answer 4, a settled problem with no line is no finding."""
    doc = document(tmp_path, [STATED])
    text = doc.read_text(encoding="utf-8")
    doc.write_text(text.replace(line_of(doc) + "\n", ""), encoding="utf-8")
    assert check(tmp_path) == ""


GOOD = f'{NAME} "{CLAIM}" (A-1)'


def test_req080_the_number_is_read_from_the_problem_items_own_line(tmp_path):
    """REQ-080 AC4: answer 2, a record whose problem item is not its first assumption."""
    doc = document(tmp_path, [STATED, SUCCESS])
    text = doc.read_text(encoding="utf-8")
    problem, success = f'problem: "{CLAIM}"', f'success: "{SUCCESS["claim"]}"'
    assert f"- A-1: {problem} (stated)\n- A-2: {success} (stated)" in text
    text = text.replace(f"- A-1: {problem}", f"- A-1: {success}", 1)
    text = text.replace(f"- A-2: {success}", f"- A-2: {problem}", 1)
    doc.write_text(text, encoding="utf-8")
    assert f"`{NAME}`" in check(tmp_path)
    doc.write_text(text.replace(GOOD, GOOD.replace("A-1", "A-2")), encoding="utf-8")
    assert check(tmp_path) == ""


@pytest.mark.parametrize(
    "line",
    [
        f'{NAME} "Another problem." (A-1)',
        f'{NAME} "{CLAIM}" (A-9)',
        f'{NAME} "{SUCCESS["claim"]}" (A-2)',
        f"{NAME} {CLAIM}",
        f"{GOOD}\n{GOOD}",
    ],
    ids=["claim", "number", "other-item", "form", "twice"],
)
def test_req080_a_line_that_is_not_the_problem_items_fails(tmp_path, line):
    """REQ-080 AC4: answer 2; the finding names the rule and the line, never the words."""
    doc = document(tmp_path, [SUCCESS, STATED])
    assert line_of(doc) == GOOD
    doc.write_text(doc.read_text(encoding="utf-8").replace(GOOD, line), encoding="utf-8")
    told = check(tmp_path)
    assert "rule 5" in told and f"`{NAME}`" in told
    assert CLAIM not in told and "Another problem" not in told


def test_req080_a_line_for_a_problem_reopened_by_hand_fails(tmp_path):
    """REQ-080 AC4: answers 2 and 3, an open problem is not a settled one."""
    doc = document(tmp_path, [STATED])
    text = doc.read_text(encoding="utf-8")
    doc.write_text(text.replace(f'"{CLAIM}" (stated)', f'"{CLAIM}" (open)'), encoding="utf-8")
    assert f"`{NAME}`" in check(tmp_path)


def test_req080_a_line_with_no_assumptions_behind_it_fails(tmp_path):
    """REQ-080 AC4: answer 2, a record with the line and none of the grill's sections."""
    doc = document(tmp_path, [STATED])
    text = doc.read_text(encoding="utf-8")
    doc.write_text(text[: text.index("## Assumptions")], encoding="utf-8")
    assert f"`{NAME}`" in check(tmp_path)


def test_req080_the_same_words_quoted_from_the_person_are_data(tmp_path):
    """REQ-080 AC4: answer 2, a look-alike line in the idea or in an answer is never read."""
    fake = f'{NAME} "Not the grill\'s." (A-9)'
    given = {"id": "users", "answer": fake, "where": "in session 2027-01-01"}
    file = answers(tmp_path, extra={"answers": [given], "grill": [STATED], "risks": RISKS})
    source = issue(project(tmp_path), f"Problem: {WORDS}\n{fake}")
    args = ["--issue", str(source), "--answers", str(file)]
    assert run(tmp_path, "discovery-write", *args).returncode == 0
    (doc,) = (tmp_path / "docs" / "discovery").glob("*.md")
    assert doc.read_text(encoding="utf-8").count(fake) == 2
    assert check(tmp_path) == ""


# --- answer 8: the class stays closed ----------------------------------------------------------------

# The rubric's word for each record field, and the critical grill item that settles it.
FIELDS = {
    "problem": "problem",
    "success number": "success",
    "users": "who-hurts",
    "non-goals": "non-goals",
}
# Where a reader of the record finds each item outside `## Assumptions`.
PLACES = {"problem": NAME, "success": "- success: ", "who-hurts": "- users: "}
# Q-2703-1: today `non-goals` has a line in `## Assumptions` alone. It is named here so that no
# other item can join it unseen; the entry goes when the record gains its line.
ASSUMPTIONS_ONLY = {"non-goals"}


def fields(criterion: str) -> list[str]:
    """The fields a criterion says the discovery record states; one of another form fails."""
    found = re.fullmatch(r"The discovery record states (.+)\.", criterion)
    assert found, criterion
    return [f.removeprefix("the ") for f in re.split(r", | and ", found.group(1))]


def test_req080_every_critical_item_the_rubric_names_has_its_place_in_the_record(tmp_path):
    """REQ-080 AC4: answer 8."""
    rubric = tomllib.loads(RUBRIC.read_text(encoding="utf-8"))
    texts = [c["text"] for layer in rubric["layer"] for c in layer["criteria"]]
    named = [f for t in texts if "discovery record" in t.lower() for f in fields(t)]
    assert named
    assert [f for f in named if f not in FIELDS] == [], "a new field: give it its item and place"
    items = tomllib.loads(DEFAULT.read_text(encoding="utf-8"))["discovery"]
    critical = {i["id"] for i in items if i.get("critical")} | {"success"}
    asked = {FIELDS[f] for f in named} & critical
    assert "problem" in asked

    rows = [{"id": i, "claim": f"Claim of {i}.", "status": "stated"} for i in sorted(critical)]
    text = document(tmp_path, rows).read_text(encoding="utf-8")
    outside = text[: text.index("## Assumptions")].split("\n")
    left = {i for i in asked if not any(ln.startswith(PLACES.get(i, "\0")) for ln in outside)}
    assert left == ASSUMPTIONS_ONLY


def test_req080_a_criterion_of_another_form_fails():
    """REQ-080 AC4: answer 8, the check itself."""
    assert fields("The discovery record states the exit plan.") == ["exit plan"]
    with pytest.raises(AssertionError):
        fields("A discovery record lists the exit plan.")
