"""Who chose to go on past the grill's budget (SPEC-0073 rules 6, 7 and 11; REQ-080; brief #2697,
ADR-1096).

`grill.py record --id checkpoint --choice go-on|stop --who WHO` appends one row to the answers
file's `checkpoints` list, and the `settled` line of `grill.py ready` ends with `; past budget: go
on (<who>)` or `; past budget: no recorded choice` once questions were asked past the depth's
budget. Fixtures in `tmp_path` only: invented data, no network, no model.
"""

from __future__ import annotations

import json
import re
import shlex
import sys
from pathlib import Path

import pytest
from test_grill import KIT_ROOT, SCRIPT, SOLO, TEAM, answers_file, grill, project, ready, run

SKILL = KIT_ROOT / "skills" / "grill" / "SKILL.md"
NO_CHOICE = "; past budget: no recorded choice"
GO_ON = "; past budget: go on (person)"


def asked_rows(count: int, start: int = 0, status: str = "stated") -> list[dict]:
    return [
        {"id": f"zz-{n}", "claim": "x" if status == "stated" else "", "status": status}
        for n in range(start, start + count)
    ]


def choose(root: Path, path: Path, choice: str, who: str = "person"):
    return grill(
        root,
        *("record", "--answers", str(path), "--id", "checkpoint", "--choice", choice, "--who", who),
    )


def add(path: Path, rows: list[dict]) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    data["grill"] = [*data.get("grill", []), *rows]
    path.write_text(json.dumps(data), encoding="utf-8")


def settled_line(root: Path, path: Path, depth: str = "standard") -> str:
    lines = ready(root, path, "--depth", depth).stdout.splitlines()
    assert len(lines) == 2, lines
    assert "past budget" not in lines[0]  # rule 7's readiness line keeps its form
    return lines[1]


@pytest.fixture
def root(tmp_path: Path) -> Path:
    return project(tmp_path, SOLO)


@pytest.mark.parametrize(("depth", "budget"), [("light", 5), ("standard", 12), ("deep", 20)])
def test_past_the_budget_the_line_says_who_chose_or_that_nobody_did(root, depth, budget):
    """REQ-080: brief #2697 answers 2 and 7 (13 of 12 with no choice, then with one)."""
    path = answers_file(root, {"answers": [], "grill": asked_rows(budget + 1)})
    assert settled_line(root, path, depth).endswith(NO_CHOICE)
    found = choose(root, path, "go-on")
    assert found.returncode == 0, found.stdout + found.stderr
    assert found.stdout == "recorded: checkpoint go-on\n"
    assert settled_line(root, path, depth).endswith(GO_ON)


def test_at_the_budget_the_line_is_unchanged(root):
    """REQ-080: brief #2697 answers 4 and 7 (12 of 12 prints neither, with a choice or none)."""
    path = answers_file(root, {"answers": [], "grill": asked_rows(12)})
    assert re.fullmatch(r"settled \d+/\d+", settled_line(root, path))
    assert choose(root, path, "go-on").returncode == 0
    assert re.fullmatch(r"settled \d+/\d+", settled_line(root, path))
    add(path, asked_rows(1, 12))
    assert settled_line(root, path).endswith(GO_ON)


def test_a_stop_keeps_the_open_points_without_a_missing_choice(root):
    """REQ-080: brief #2697 answers 3 and 4 (items kept open by a stop were never asked)."""
    path = answers_file(root, {"answers": [], "grill": asked_rows(12)})
    assert choose(root, path, "stop", "nobody present").returncode == 0
    add(path, asked_rows(3, 12, "open"))
    assert re.fullmatch(r"settled \d+/\d+", settled_line(root, path))


def test_a_question_asked_after_a_stop_has_no_recorded_choice(root):
    """REQ-080: brief #2697 answer 4 (a stop then more questions)."""
    path = answers_file(root, {"answers": [], "grill": asked_rows(12)})
    assert choose(root, path, "stop").returncode == 0
    add(path, asked_rows(1, 12))
    assert settled_line(root, path).endswith(NO_CHOICE)


def test_a_kept_open_item_answered_after_a_stop_has_no_recorded_choice(root):
    """REQ-080: brief #2697 answer 4 (the item the stop kept open is asked after all)."""
    path = answers_file(root, {"answers": [], "grill": asked_rows(12)})
    assert choose(root, path, "stop").returncode == 0
    add(path, asked_rows(1, 12, "open"))
    add(path, asked_rows(1, 12))
    assert settled_line(root, path).endswith(NO_CHOICE)


def test_a_late_stop_does_not_hide_questions_nobody_chose(root):
    """REQ-080: brief #2697 answer 2 (14 of 12 asked before the stop was recorded)."""
    path = answers_file(root, {"answers": [], "grill": asked_rows(14)})
    assert choose(root, path, "stop").returncode == 0
    assert settled_line(root, path).endswith(NO_CHOICE)


def test_the_last_checkpoint_row_wins(root):
    """REQ-080: brief #2697 answer 4 (two rows: the last wins, both are kept)."""
    path = answers_file(root, {"answers": [], "grill": asked_rows(12)})
    assert choose(root, path, "stop", "nobody present").returncode == 0
    assert choose(root, path, "go-on", "person").returncode == 0
    add(path, asked_rows(2, 12))
    assert settled_line(root, path).endswith(GO_ON)
    assert choose(root, path, "stop").returncode == 0
    assert settled_line(root, path).endswith(GO_ON)  # those two were asked under the go on
    add(path, asked_rows(1, 14))
    assert settled_line(root, path).endswith(NO_CHOICE)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert [r["choice"] for r in data["checkpoints"]] == ["stop", "go-on", "stop"]


def test_the_row_says_what_was_chosen_by_whom_when_and_after_how_many(root):
    """REQ-080: brief #2697 answer 1 (one row; `grill` and `answers` are left as they were)."""
    path = answers_file(root, {"answers": [], "grill": asked_rows(12)})
    before = json.loads(path.read_text(encoding="utf-8"))
    assert choose(root, path, "go-on", "the steward, standing in").returncode == 0
    data = json.loads(path.read_text(encoding="utf-8"))
    (row,) = data.pop("checkpoints")
    assert data == before
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", row.pop("at"))
    who = "the steward, standing in"
    assert row == {"id": "checkpoint", "choice": "go-on", "who": who, "asked": 12}


def test_a_team_s_reviewer_may_choose_too(tmp_path):
    """REQ-080: brief #2697 answer 6 (the choice is no plain yes to an answer: both modes)."""
    team = project(tmp_path, TEAM)
    path = answers_file(team, {"answers": [], "grill": asked_rows(13)})
    assert choose(team, path, "go-on").returncode == 0
    assert settled_line(team, path).endswith(GO_ON)


@pytest.mark.parametrize(
    ("who", "said"),
    [
        (" ", "(setting: --who)"),
        ("one\ntwo", "(setting: --who)"),
        ("nobody present", "(setting: --who)"),
        ("Nobody  Present", "(setting: --who)"),
        ("10.1.2.3", "the data guard finds"),
    ],
)
def test_a_go_on_names_who_chose_it(root, who, said):
    """REQ-080: brief #2697, the class (no record of a yes that nobody gave)."""
    path = answers_file(root)
    before = path.read_bytes()
    found = choose(root, path, "go-on", who)
    assert found.returncode == 1 and said in found.stdout, found.stdout + found.stderr
    assert "10.1.2.3" not in found.stdout + found.stderr
    assert path.read_bytes() == before


@pytest.mark.parametrize(
    "args",
    [
        ("--id", "checkpoint", "--choice", "maybe", "--who", "person"),
        ("--id", "checkpoint", "--choice", "go-on"),
        ("--id", "checkpoint", "--who", "person", "--open"),
        ("--id", "checkpoint", "--choice", "stop", "--who", "person", "--open"),
        ("--id", "checkpoint", "--choice", "stop", "--who", "person", "--replace"),
        ("--id", "checkpoint", "--choice", "stop", "--who", "person", "--source", "chat"),
        ("--id", "problem", "--choice", "go-on", "--who", "person"),
    ],
)
def test_a_choice_out_of_form_is_a_usage_error(root, args):
    """REQ-080: brief #2697 answer 1 (one form; exit 2 and nothing written)."""
    path = answers_file(root)
    before = path.read_bytes()
    found = grill(root, "record", "--answers", str(path), *args)
    assert found.returncode == 2 and path.read_bytes() == before


@pytest.mark.parametrize(
    "bad",
    [5, [5], [{"choice": "go-on", "who": "person"}], [{"choice": "zz", "who": "p", "asked": 1}]],
)
def test_a_broken_checkpoints_list_is_refused_never_read_as_no_choice(root, bad):
    """REQ-080: brief #1933 answer 9 (refused naming `--answers`, never a traceback)."""
    path = answers_file(root, {"answers": [], "grill": asked_rows(13), "checkpoints": bad})
    for found in (ready(root, path), choose(root, path, "go-on")):
        out = found.stdout + found.stderr
        assert found.returncode == 1 and "(setting: --answers)" in out, out
        assert "Traceback" not in out


def test_the_choice_leaves_the_questions_and_the_discovery_sections_as_they_were(root):
    """REQ-080: brief #2697 answers 4 and 6 (the row is no grill item, so no reader refuses it)."""
    sys.path.insert(0, str(SCRIPT.parent))
    import front_door

    rows = [{"id": "problem", "claim": "Bookings are lost.", "status": "stated"}]
    path = answers_file(root, {"answers": [], "grill": rows})

    def read() -> tuple:
        data = json.loads(path.read_text(encoding="utf-8"))
        printed = run(root, "--answers", str(path)).stdout
        return printed, front_door.grill_sections(path, data, root)

    before = read()
    assert choose(root, path, "go-on").returncode == 0
    assert read() == before


# --- brief #2697 answers 1, 3 and 8: the skill ---------------------------------------------------


def checkpoint_steps() -> list[str]:
    """The numbered steps of the grill skill that name the checkpoint, each with its commands."""
    text = SKILL.read_text(encoding="utf-8")
    steps = re.split(r"(?m)^(?=\d+\. )", text)[1:]
    return [s for s in steps if "checkpoint" in s.lower()]


def unrecorded(step: str) -> list[str]:
    """The quoted questions of STEP with no `record ... --choice` command before the next one."""
    parts = re.split(r'"([^"`]*\?)"', step)
    return [q for q, after in zip(parts[1::2], parts[2::2], strict=True) if "--choice" not in after]


def test_every_checkpoint_question_of_the_skill_has_a_record_form():
    """REQ-080: brief #2697 answer 8 (a new checkpoint question cannot go unrecorded)."""
    steps = checkpoint_steps()
    assert any(re.search(r'"[^"`]*\?"', s) for s in steps), "the skill asks no checkpoint question"
    assert [q for s in steps for q in unrecorded(s)] == []
    extra = steps[-1] + '\nAt the checkpoint also ask: "Shall we skip the rest?"\n'
    assert unrecorded(extra) == ["Shall we skip the rest?"]


def test_the_skill_s_record_forms_run_as_written(root):
    """REQ-080: brief #2697 answers 1, 3 and 8 (each choice, and the one with nobody present)."""
    forms = [
        ln
        for ln in SKILL.read_text(encoding="utf-8").splitlines()
        if ln.startswith("python3 ") and "--choice" in ln
    ]
    path = answers_file(root)
    for form in forms:
        args = shlex.split(form)[2:]
        values = {"ANSWERS": str(path), "WHO": "person"}
        found = grill(root, *[values.get(a, a) for a in args])
        assert found.returncode == 0, form + found.stdout + found.stderr
    rows = json.loads(path.read_text(encoding="utf-8"))["checkpoints"]
    assert [(r["choice"], r["who"]) for r in rows] == [
        ("go-on", "person"),
        ("stop", "person"),
        ("critical-only", "nobody present"),  # brief #2702, ADR-1098
        ("stop", "nobody present"),
    ]


def test_the_skill_says_when_nobody_is_present_and_records_before_asking_on():
    """REQ-080: brief #2697 answers 1 and 3."""
    text = " ".join(" ".join(checkpoint_steps()).split())
    assert "before the next question" in text
    assert "[flow] owner_wait_minutes" in text and "`--open`" in text
    assert "never choose go on for the person" in text
