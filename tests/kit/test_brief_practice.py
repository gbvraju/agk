"""A kit brief carries an Evidence line on a main sha, Settings, Edge cases and Tests first, and a
root fix after two or more earlier fixes is a redesign or says why not (brief #2402, ADR-0993,
amendment 305; REQ-066).

Saved bodies in `tmp_path` stand in for GitHub; no network, no model, invented data only.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parents[1] / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))

import brief_study  # noqa: E402

import config  # noqa: E402

EVIDENCE = (
    "Evidence (traced on main 1a2b3c4d, read 2026-12-01):\n"
    "- `scripts/agk/example.py` (`thing`, line 10) reads nothing.\n"
)
ANSWERS = (
    "Answers:\n"
    "1. **The change.** It does one thing.\n"
    "2. **Settings.** `[flow] example` unset: as today.\n"
    "3. **Edge cases.** An empty file: refused.\n"
    "4. **Tests first.** `tests/kit/test_example.py` fails on main first.\n"
)
HEAD = 'Sentence: "The example does one thing."\nAdvances: REQ-066\n'
COMPLETE = HEAD + EVIDENCE + "\n" + ANSWERS
CAUSE = "Root cause: example-cause: a guess; before: {}; removed by: a check\n"
ROOT_FIX = COMPLETE + "Fix type: root\n" + CAUSE.format("#11, ADR-0007")
WHY = "Not a redesign: the two earlier fixes touched other files than this one\n"
NO_EVIDENCE = "study: no Evidence line traced on a main sha (setting: Evidence:)"
BEFORE = date(2026, 12, 10)
AFTER = date(2026, 12, 20)


def tree(tmp_path: Path, fails_from: str | None = None) -> Path:
    flow = f"[flow]\nbrief_practice_fails_from = {fails_from}\n" if fails_from else ""
    (tmp_path / "agk.toml").write_text(flow, "utf-8")
    return tmp_path


def problems(body: str) -> list[str]:
    return brief_study.practice_problems(body)


def test_req066_a_complete_brief_passes():
    assert problems(COMPLETE) == []
    assert problems(ROOT_FIX.replace("#11, ADR-0007", "#11")) == []


@pytest.mark.parametrize(
    "body",
    [
        COMPLETE.replace(EVIDENCE, ""),
        COMPLETE.replace("1a2b3c4d", "main"),
        COMPLETE.replace("1a2b3c4d", "1a2b3c"),
        COMPLETE.replace("traced on main 1a2b3c4d", "traced on main at 1a2b3c4d"),
        COMPLETE.replace(EVIDENCE, EVIDENCE + EVIDENCE),
    ],
)
def test_req066_no_evidence_line_on_a_main_sha_fails_naming_the_setting(body):
    found = problems(body)
    assert len(found) == 1
    assert found[0].endswith("(setting: Evidence:)")
    assert "1a2b3c" not in found[0]


def test_req066_an_evidence_line_with_no_bullet_naming_a_path_fails():
    body = COMPLETE.replace("`scripts/agk/example.py`", "the example")
    assert problems(body) == [
        "study: the Evidence line has no - bullet naming a path (setting: Evidence:)"
    ]


@pytest.mark.parametrize("title", ["Settings", "Edge cases", "Tests first"])
def test_req066_each_missing_answer_fails_naming_its_title(title):
    body = COMPLETE.replace(f"**{title}.**", "**Other.**")
    assert problems(body) == [f"study: the Answers need one item titled {title} (setting: {title})"]
    twice = COMPLETE.replace("1. **The change.**", f"1. **{title.upper()}.**")
    assert problems(twice) == [
        f"study: the Answers need one item titled {title} (setting: {title})"
    ]


def test_req066_the_titles_are_read_in_the_answers_only_and_in_any_case():
    lower = COMPLETE.replace("**Edge cases.**", "**edge CASES.**")
    assert problems(lower) == []
    outside = COMPLETE.replace("3. **Edge cases.** An empty file: refused.\n", "")
    assert problems(outside + "Note:\n3. **Edge cases.** none\n")


def test_req066_a_root_fix_after_two_earlier_fixes_is_a_redesign_or_says_why():
    redesign = "study: a root fix after two or more earlier fixes is a redesign or says why not"
    assert problems(ROOT_FIX) == [f"{redesign} (setting: Fix type:)"]
    assert problems(ROOT_FIX.replace("Fix type: root", "Fix type: redesign")) == []
    assert problems(ROOT_FIX + WHY) == []
    short = "Not a redesign: other files\n"
    assert problems(ROOT_FIX + short) == [
        "study: the Not a redesign: line gives fewer than eight words (setting: Not a redesign:)"
    ]


@pytest.mark.parametrize(
    "body",
    [
        'Sentence: "Red main."\nAdvances: none\nPriority: 0\nAnswers:\n1. **Fix.** it\n',
        'Sentence: "An intake."\nAdvances: new\nAnswers:\n1. **Intake.** it\n',
        'Sentence: "Release 9.9.0."\nAdvances: REQ-038\nTouches: CHANGELOG.md, changelog.d/*\n',
    ],
)
def test_req066_router_reds_intakes_and_releases_keep_todays_form(body):
    assert problems(body) == []


def test_req066_before_the_day_it_warns_and_from_it_it_fails(tmp_path):
    root = tree(tmp_path, '"2026-12-15"')
    body = COMPLETE.replace(EVIDENCE, "")
    fails, warns = brief_study.practice_result(body, root, BEFORE.isoformat())
    assert fails == [] and len(warns) == 1
    fails, warns = brief_study.practice_result(body, root, AFTER.isoformat())
    assert len(fails) == 1 and warns == []
    filed = brief_study.practice_result(body, root, AFTER.isoformat(), "2026-12-01T09:00:00Z")
    assert filed == ([], fails)  # an open brief filed before the day: warned, never failed


def test_req066_unset_it_only_warns_and_a_day_is_read(tmp_path):
    body = COMPLETE.replace(EVIDENCE, "")
    assert config.brief_practice_fails_from(tree(tmp_path)) is None
    assert brief_study.practice_result(body, tree(tmp_path), "2999-01-01") == ([], [NO_EVIDENCE])
    assert config.brief_practice_fails_from(tree(tmp_path, "2026-12-15")) == date(2026, 12, 15)


@pytest.mark.parametrize("value", ['"15 December"', '"2026-13-01"', "7", "true"])
def test_req066_a_bad_day_is_refused_naming_the_setting_never_the_value(tmp_path, value):
    with pytest.raises(config.BriefPracticeDaySettingError) as caught:
        config.brief_practice_fails_from(tree(tmp_path, value))
    assert "flow.brief_practice_fails_from" in str(caught.value)
    assert value.strip('"') not in str(caught.value)


def test_req066_the_plan_shape_fails_the_practice_from_the_day(tmp_path):
    root = tree(tmp_path, '"2026-12-15"')
    body = COMPLETE.replace(EVIDENCE, "")
    assert brief_study.study_failures(body, root, None, BEFORE.isoformat()) == []
    assert brief_study.study_failures(body, root, None, AFTER.isoformat()) == [
        "study: no Evidence line traced on a main sha (setting: Evidence:)"
    ]
