"""Tests of the guard ladder, `lessons.py ladder` (brief #645, ADR-0309; REQ-037).

Every lesson carries a guard level on one ladder (lesson, rule, test, check, workflow); the
promotion rules are decided from the catch logs alone, and the read-only pass names every row due
to climb. The logs are written in tmp_path with invented rows only: no pilot or customer data.
"""

from __future__ import annotations

import json
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from datetime import UTC, datetime
from pathlib import Path

import lessons
import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = KIT_ROOT / "scripts" / "agk" / "lessons.py"
TODAY = "2026-11-06"

HEADER = (
    "# Conductor catches 1 (invented rows)\n\n"
    "Kinds (fixed list): `watch`, `kit-gap`.\n\n"
    "## The catches\n\n"
    "| # | Date | Kind | What happened | Cost | Cause | Guard |\n"
    "| --- | --- | --- | --- | --- | --- | --- |\n"
)
ROLE = "# Role\n\n## Operating lessons\n\n- Start the watch again on every wake (row 1).\n"


def row(n, date, kind, cost, cause, guard, what="a wait ended early"):
    return f"| {n} | {date} | {kind} | {what} | {cost} | {cause} | {guard} |\n"


def project(tmp_path: Path, rows: list[str], role: str = ROLE, name="x-catches-1.md") -> Path:
    runs = tmp_path / "docs" / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    (runs / name).write_text(HEADER + "".join(rows), encoding="utf-8")
    (tmp_path / "role.md").write_text(role, encoding="utf-8")
    (tmp_path / "check_x.py").write_text("# invented check\n", encoding="utf-8")
    return tmp_path


def ladder(root: Path, capsys, today=TODAY) -> tuple[int, str]:
    code = lessons.main(["ladder", "--root", str(root), "--today", today])
    return code, capsys.readouterr().out


RULE = "rule `role.md`"
CHECK = "check `check_x.py`"


def test_each_row_prints_its_strongest_level(tmp_path, capsys):
    """REQ-037: a row's guard is the strongest level it holds; `pending` is the lesson level."""
    root = project(
        tmp_path,
        [
            row(
                1,
                "2026-11-05",
                "watch",
                "(unknown)",
                "no wake while idle",
                f"{RULE}; {CHECK} (in force)",
            ),
            row(2, "2026-11-05", "kit-gap", "(unknown)", "a line matched exactly", "pending #12"),
            row(
                3, "2026-11-05", "kit-gap", "(unknown)", "a sha read only", "pending (to be filed)"
            ),
            row(4, "2026-11-05", "kit-gap", "(unknown)", "a map built early", "lesson"),
            row(5, "2026-11-05", "watch", "(unknown)", "a name match", "workflow `check_x.py`"),
            row(6, "2026-11-05", "watch", "(unknown)", "a stale body", "test `check_x.py`"),
        ],
    )
    code, out = ladder(root, capsys)
    assert code == 0, out
    lines = out.splitlines()
    assert "row x-catches-1#1 check" in lines
    assert "row x-catches-1#2 lesson" in lines
    assert "row x-catches-1#3 lesson" in lines
    assert "row x-catches-1#4 lesson" in lines
    assert "row x-catches-1#5 workflow" in lines
    assert "row x-catches-1#6 test" in lines
    assert lines[-1] == (
        "lessons ladder: 6 rows (lesson 3, rule 0, test 1, check 1, workflow 1);"
        " due 0; missing 0; malformed 0"
    )


def test_a_lesson_is_due_to_become_a_rule_when_a_second_row_has_the_same_kind_and_cause(
    tmp_path, capsys
):
    """REQ-037: answer 2, the first lesson rule (a repeat of kind and cause)."""
    root = project(
        tmp_path,
        [
            row(1, "2026-11-01", "kit-gap", "(unknown)", "A line matched exactly.", "pending #12"),
            row(2, "2026-11-03", "kit-gap", "(unknown)", "a line  matched exactly", "lesson"),
            row(3, "2026-11-03", "watch", "(unknown)", "a line matched exactly", "lesson"),
        ],
    )
    code, out = ladder(root, capsys)
    assert code == 0
    due = [ln for ln in out.splitlines() if ln.startswith("due ")]
    assert due == [
        "due x-catches-1#1 lesson -> rule: x-catches-1#2 has the same kind and cause",
        "due x-catches-1#2 lesson -> rule: x-catches-1#1 has the same kind and cause",
    ]
    assert "due 2;" in out.splitlines()[-1]


@pytest.mark.parametrize(
    ("cost", "due"),
    [
        ("1 h", True),
        ("60 min", True),
        ("1.5 h", True),
        ("59 min", False),
        ("(unknown): overnight", False),
        ("2 merges", False),
    ],
)
def test_a_lesson_is_due_to_become_a_rule_when_its_cost_is_one_hour_or_more(
    tmp_path, capsys, cost, due
):
    """REQ-037: answer 2, a cost of one hour or more; an unknown cost is never one."""
    root = project(tmp_path, [row(1, "2026-11-05", "watch", cost, "no wake while idle", "lesson")])
    code, out = ladder(root, capsys)
    assert code == 0
    expected = "due x-catches-1#1 lesson -> rule: its cost is one hour or more"
    assert (expected in out.splitlines()) is due


def test_a_rule_is_due_to_climb_when_a_later_row_repeats_its_kind_and_cause(tmp_path, capsys):
    """REQ-037: answer 2, a later row of the same kind and cause; a same-day row is not later."""
    role = ROLE + "- Read the whole result (row 2).\n- Read it again (row 3).\n"
    root = project(
        tmp_path,
        [
            row(1, "2026-11-01", "watch", "(unknown)", "no wake while idle", RULE),
            row(2, "2026-11-01", "watch", "(unknown)", "no wake while idle", RULE),
            row(3, "2026-11-04", "watch", "(unknown)", "No wake while idle", RULE),
        ],
        role=role,
    )
    code, out = ladder(root, capsys)
    assert code == 0, out
    due = [ln for ln in out.splitlines() if ln.startswith("due ")]
    assert due == [
        "due x-catches-1#1 rule -> test or check: x-catches-1#3 repeats it after the rule",
        "due x-catches-1#2 rule -> test or check: x-catches-1#3 repeats it after the rule",
    ]


@pytest.mark.parametrize(
    ("today", "due"), [("2026-11-30", False), ("2026-12-01", True), ("2027-01-15", True)]
)
def test_a_rule_is_due_to_climb_when_it_has_stood_30_days(tmp_path, capsys, today, due):
    """REQ-037: answer 2, a rule that has stood 30 days from the date of its row."""
    root = project(
        tmp_path,
        [row(1, "2026-11-01 (unverified)", "watch", "(unknown)", "no wake while idle", RULE)],
    )
    code, out = ladder(root, capsys, today=today)
    assert code == 0
    expected = "due x-catches-1#1 rule -> test or check: it has stood 30 days since 2026-11-01"
    assert (expected in out.splitlines()) is due


def test_a_test_or_a_check_is_never_due_and_a_check_climbs_only_with_the_owners_yes(
    tmp_path, capsys
):
    """REQ-037: answer 2, a check climbs only with the owner's yes; the pass never names it."""
    root = project(
        tmp_path,
        [
            row(1, "2026-01-01", "watch", "5 h", "no wake while idle", CHECK),
            row(2, "2026-01-02", "watch", "5 h", "no wake while idle", "test `check_x.py`"),
            row(3, "2026-01-03", "watch", "5 h", "no wake while idle", CHECK),
        ],
    )
    code, out = ladder(root, capsys)
    assert code == 0
    assert not [ln for ln in out.splitlines() if ln.startswith("due ")]


def test_a_row_without_a_date_is_not_decided_by_the_date_rules(tmp_path, capsys):
    """REQ-037: a rule that has no date is listed as undecided, never as due or as fine."""
    root = project(
        tmp_path, [row(1, "(unknown)", "watch", "(unknown)", "no wake while idle", RULE)]
    )
    code, out = ladder(root, capsys)
    assert code == 0
    assert "undecided x-catches-1#1: the date is not YYYY-MM-DD" in out.splitlines()
    assert not [ln for ln in out.splitlines() if ln.startswith("due ")]


def test_a_rule_row_whose_cited_line_is_missing_fails(tmp_path, capsys):
    """REQ-037: answer 3, a `rule` guard needs a line of its file that cites the row."""
    root = project(
        tmp_path,
        [
            row(1, "2026-11-05", "watch", "(unknown)", "no wake while idle", RULE),
            row(2, "2026-11-05", "watch", "(unknown)", "a name match", f"{CHECK}; {RULE}"),
        ],
    )
    code, out = ladder(root, capsys)
    assert code == 1
    assert "missing x-catches-1#2: no line of role.md cites (row 2)" in out.splitlines()
    assert not any("#1:" in ln for ln in out.splitlines() if ln.startswith("missing "))
    assert out.splitlines()[-1].endswith("missing 1; malformed 0")


def test_a_guard_whose_file_is_missing_fails(tmp_path, capsys):
    root = project(
        tmp_path, [row(1, "2026-11-05", "watch", "(unknown)", "a name match", "check `gone.py`")]
    )
    code, out = ladder(root, capsys)
    assert code == 1
    assert "missing x-catches-1#1: gone.py does not exist" in out.splitlines()


@pytest.mark.parametrize(
    "guard",
    [
        "pending 601",
        "pending (later)",
        "guess `x`",
        "rule role.md",
        "rule `../role.md`",
        "",
        "check `/etc/x`",
    ],
)
def test_a_malformed_guard_fails_and_names_the_row_not_the_cell(tmp_path, capsys, guard):
    """REQ-037: answer 3, a malformed guard fails so that the record stays checkable."""
    root = project(
        tmp_path, [row(1, "2026-11-05", "watch", "(unknown)", "no wake while idle", guard)]
    )
    code, out = ladder(root, capsys)
    assert code == 1
    assert "malformed x-catches-1#1: the guard is not one of the ladder's forms" in out.splitlines()
    assert out.splitlines()[-1].endswith("malformed 1")


def test_a_log_without_a_guard_column_is_named_and_not_on_the_ladder(tmp_path, capsys):
    root = project(
        tmp_path, [row(1, "2026-11-05", "watch", "(unknown)", "no wake while idle", CHECK)]
    )
    other = (
        "# Architect catches 1\n\n## The catches\n\n"
        "| # | Date | Kind | What |\n| --- | --- | --- | --- |\n| 1 | x | y | z |\n"
    )
    (root / "docs" / "runs" / "architect-catches-1.md").write_text(other, encoding="utf-8")
    code, out = ladder(root, capsys)
    assert code == 0
    assert "not on the ladder: architect-catches-1 (no Guard column)" in out.splitlines()
    assert out.splitlines()[-1].startswith("lessons ladder: 1 rows")


def test_a_project_without_catch_logs_has_nothing_to_list(tmp_path, capsys):
    code, out = ladder(tmp_path, capsys)
    assert code == 0
    assert out.splitlines() == ["lessons ladder: no catch logs under docs/runs"]


def test_usage_errors_exit_2_and_name_the_option(tmp_path, capsys):
    assert lessons.main([]) == 2
    assert lessons.main(["climb"]) == 2
    assert lessons.main(["ladder", "--today", "06-11-2026"]) == 2
    out = capsys.readouterr().out
    assert "(option: --today)" in out
    assert "06-11-2026" not in out


def test_the_pass_is_read_only_and_opens_no_socket(tmp_path):
    """REQ-037: answer 3, read-only: no file is written, no network module is imported."""
    root = project(tmp_path, [row(1, "2026-11-05", "watch", "2 h", "no wake while idle", "lesson")])
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, "-I", str(SCRIPT), "ladder", "--root", str(root), "--today", TODAY],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "due x-catches-1#1 lesson -> rule: its cost is one hour or more" in proc.stdout
    assert {p: p.read_bytes() for p in root.rglob("*") if p.is_file()} == before
    source = SCRIPT.read_text(encoding="utf-8")
    for module in ("socket", "urllib", "http", "subprocess", "requests"):
        assert f"import {module}" not in source


def test_this_repositorys_own_catch_logs_are_on_the_ladder_and_checkable():
    """REQ-037: answer 3, this repository's record has no malformed guard and no missing line."""
    proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, "-I", str(SCRIPT), "ladder", "--root", str(KIT_ROOT)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout
    assert "malformed 0" in proc.stdout.splitlines()[-1]
    assert "missing 0" in proc.stdout.splitlines()[-1]


def test_a_row_whose_cells_do_not_match_the_header_fails(tmp_path, capsys):
    root = project(tmp_path, ["| 1 | 2026-11-05 | watch | lesson |\n"])
    code, out = ladder(root, capsys)
    assert code == 1
    assert "malformed x-catches-1#1: its cells do not match the header" in out.splitlines()


# --- brief #2585 (ADR-1053): the steward log, repeated findings and the filing step ---------------

STEWARD_HEADER = (
    "# Steward catches 1 (invented rows)\n\n"
    "Kinds (fixed list): `answer-wrong`, `list-wrong`, `missed-question`, `review-repeat`.\n\n"
    "## The catches\n\n"
    "| # | Date | Kind | What happened | Cost | Cause | Guard |\n"
    "| --- | --- | --- | --- | --- | --- | --- |\n"
)
SHA = "a" * 40
OTHER = "b" * 40


def steward_log(root: Path, rows: list[str]) -> Path:
    runs = root / "docs" / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    (runs / "steward-catches-1.md").write_text(STEWARD_HEADER + "".join(rows), encoding="utf-8")
    return root


def settings(root: Path, text: str) -> None:
    (root / "agk.toml").write_text(text, encoding="utf-8")


def run(root: Path, capsys, *args: str) -> tuple[int, list[str]]:
    code = lessons.main([*args, "--root", str(root)])
    return code, capsys.readouterr().out.splitlines()


def verdict(pr: int, names: list[str], sha: str = SHA, when="2026-12-20T10:00:00Z", who="boss"):
    """An invented `Verdict: fix list` whose checklist answers NAMES as findings (`Fix item 1.`)
    and answers every other question without one."""
    answers = [f"- {n}: found again. Fix item 1." for n in names]
    answers += ["- cost: none.", "- security: none found."]
    body = "\n".join(
        [f"Verdict: fix list {sha}", "Read: 3 files", "Checklist:", *answers, "",
         "1. Fix the thing (rule: config/session-rules.md 7)", "", "Who: AGK conductor"]
    )  # fmt: skip
    url = f"https://api.github.com/repos/acme/widgets/issues/{pr}"
    return {"issue_url": url, "body": body, "created_at": when, "author": who}


def saved(root: Path, comments: list[dict]) -> Path:
    path = root / "saved.json"
    document = {"saved_at": "2026-12-22T10:00:00Z", "days": 14, "comments": comments,
                "verdict_authors": ["boss"]}  # fmt: skip
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def test_the_steward_log_is_on_the_ladder_with_its_rows(tmp_path, capsys):
    """REQ-037: answer 1, `steward-catches-1` is read by the ladder in the same shape."""
    root = steward_log(
        tmp_path,
        [
            row(1, "2026-12-01", "list-wrong", "(unknown)", "a time from a guess", "lesson"),
            row(2, "2026-12-02", "answer-wrong", "24 h", "policy read for evidence", "pending #9"),
        ],
    )
    code, out = ladder(root, capsys, today="2026-12-22")
    assert code == 0, out
    assert "row steward-catches-1#1 lesson" in out.splitlines()
    assert "row steward-catches-1#2 lesson" in out.splitlines()
    assert "not on the ladder: steward-catches-1" not in out


def test_a_personal_sidecars_steward_log_is_read_from_its_steward_folder(tmp_path, capsys):
    """REQ-037: answer 6, in personal mode the log is the sidecar's `docs/runs/steward/`."""
    folder = tmp_path / "docs" / "runs" / "steward"
    folder.mkdir(parents=True)
    text = STEWARD_HEADER + row(1, "2026-12-01", "list-wrong", "2 h", "a guess", "lesson")
    (folder / "steward-catches-1.md").write_text(text, encoding="utf-8")
    code, out = ladder(tmp_path, capsys, today="2026-12-22")
    assert code == 0, out
    assert "due steward-catches-1#1 lesson -> rule: its cost is one hour or more" in out


def test_this_repositorys_steward_log_is_on_the_ladder_and_checkable():
    """REQ-037: answer 1, the seeded log exists, has a Guard column and reads with no fault."""
    assert (KIT_ROOT / "docs" / "runs" / "steward-catches-1.md").is_file()
    proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, "-I", str(SCRIPT), "ladder", "--root", str(KIT_ROOT)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout
    assert any(ln.startswith("row steward-catches-1#") for ln in proc.stdout.splitlines())
    assert "not on the ladder: steward-catches-1" not in proc.stdout


def test_repeats_counts_a_name_once_per_pull_request_and_prints_a_ready_row(tmp_path, capsys):
    """REQ-037: answer 2, `process-order` found on three pull requests (twice on one) is one
    ready row at the default `repeat_after` of 3; a name answered without a fix item counts not."""
    root = steward_log(tmp_path, [])
    comments = [
        verdict(11, ["process-order"]),
        verdict(11, ["process-order"], sha=OTHER, when="2026-12-21T10:00:00Z"),
        verdict(12, ["process-order", "stale-claim"]),
        verdict(13, ["process-order"]),
    ]
    code, out = run(root, capsys, "repeats", "--saved", str(saved(root, comments)))
    assert code == 0, out
    rows = [ln for ln in out if "review-repeat" in ln]
    assert len(rows) == 1, out
    assert "| review-repeat | process-order on 3 pull requests (#11, #12, #13) |" in rows[0]
    assert rows[0].rstrip().endswith("| lesson |")
    assert not any("stale-claim on" in ln or "cost on" in ln for ln in out)


def test_repeats_reads_only_fix_lists_by_a_listed_author(tmp_path, capsys):
    """REQ-037: answer 2, a cleared verdict, an unlisted author or a plain comment counts not."""
    root = steward_log(tmp_path, [])
    cleared = verdict(14, ["process-order"])
    cleared["body"] = cleared["body"].replace("Verdict: fix list", "Verdict: cleared")
    comments = [
        verdict(11, ["process-order"]),
        verdict(12, ["process-order"]),
        verdict(13, ["process-order"], who="stranger"),
        cleared,
    ]
    code, out = run(root, capsys, "repeats", "--saved", str(saved(root, comments)))
    assert code == 0
    assert not [ln for ln in out if "review-repeat" in ln]


def test_a_withdrawn_or_superseded_verdict_counts_nothing(tmp_path, capsys):
    """REQ-037: answer 5, a `Correction:` naming the verdict's head withdraws it; a newer verdict
    on the same head supersedes it, so only the newer one's findings count."""
    root = steward_log(tmp_path, [])
    url = "https://api.github.com/repos/acme/widgets/issues/12"
    correction = {"issue_url": url, "body": f"Correction: the fix list on {SHA[:7]} is withdrawn",
                  "created_at": "2026-12-20T11:00:00Z", "author": "boss"}  # fmt: skip
    newer = verdict(13, ["stale-claim"], when="2026-12-21T09:00:00Z")
    comments = [
        verdict(11, ["process-order"]),
        verdict(12, ["process-order"]),
        correction,
        verdict(13, ["process-order"]),
        newer,
    ]
    code, out = run(root, capsys, "repeats", "--saved", str(saved(root, comments)))
    assert code == 0
    assert not [ln for ln in out if "review-repeat" in ln], out


def test_a_repeat_already_in_the_steward_log_is_not_printed_again(tmp_path, capsys):
    """REQ-037: answer 3, only a new repeat row is ready; a logged one is named as known."""
    cause = "the review finds process-order again"
    root = steward_log(
        tmp_path, [row(1, "2026-12-10", "review-repeat", "(unknown)", cause, "pending #40")]
    )
    comments = [verdict(n, ["process-order"]) for n in (11, 12, 13)]
    code, out = run(root, capsys, "repeats", "--saved", str(saved(root, comments)))
    assert code == 0
    assert "known process-order: steward-catches-1#1" in out
    assert not [ln for ln in out if "| review-repeat |" in ln]


@pytest.mark.parametrize(
    ("value", "rows"),
    [("2", 2), ("3", 1), ("10", 0), ("false", 0)],
)
def test_each_repeat_after_value_sets_the_threshold(tmp_path, capsys, value, rows):
    """REQ-037: answer 4, `repeat_after` from 2 to 10, or `false` for none listed."""
    root = steward_log(tmp_path, [])
    settings(root, f"[steward]\nrepeat_after = {value}\n")
    comments = [verdict(n, ["process-order"]) for n in (11, 12, 13)]
    comments += [verdict(n, ["stale-claim"], sha=OTHER) for n in (11, 12)]
    code, out = run(root, capsys, "repeats", "--saved", str(saved(root, comments)))
    assert code == 0, out
    assert len([ln for ln in out if "| review-repeat |" in ln]) == rows


@pytest.mark.parametrize("value", ["1", "11", "true", '"3"', "2.5"])
def test_a_refused_repeat_after_names_the_setting_and_works_as_false(tmp_path, capsys, value):
    """REQ-037: answer 4, any other value is refused by name, never by value, and lists none."""
    root = steward_log(tmp_path, [])
    settings(root, f"[steward]\nrepeat_after = {value}\n")
    comments = [verdict(n, ["process-order"]) for n in (11, 12, 13, 14)]
    code, out = run(root, capsys, "repeats", "--saved", str(saved(root, comments)))
    assert code == 0
    assert "refused: (setting: steward.repeat_after)" in out
    assert not [ln for ln in out if "| review-repeat |" in ln]
    assert not any(value in ln for ln in out if ln.startswith("refused"))


def test_repeats_without_a_readable_saved_file_is_a_usage_error(tmp_path, capsys):
    code, out = run(tmp_path, capsys, "repeats", "--saved", str(tmp_path / "none.json"))
    assert code == 2
    assert out == ["lessons: the saved comments cannot be read (option: --saved)"]


DUE_RULE = row(1, "2026-11-01", "watch", "(unknown)", "no wake while idle", RULE)
DUE_COSTLY = row(2, "2026-11-01", "watch", "2 h", "a name match", "lesson")


@pytest.mark.parametrize(
    ("text", "filed"),
    [("[steward]\nladder_auto_file = true\nauto_file = 2\n", True),
     ("[steward]\nladder_auto_file = false\nauto_file = 2\n", False), ("", False)],
)  # fmt: skip
def test_plan_files_each_due_row_only_with_ladder_auto_file(tmp_path, capsys, text, filed):
    """REQ-037: answers 3 and 4, `true` files each due row (priority 1 when its cost is one hour
    or more, else 2) at or below `auto_file`; `false`, the default, lists it for the owner with
    the guard recommended."""
    root = project(tmp_path, [DUE_RULE, DUE_COSTLY])
    settings(root, text)
    code, out = run(root, capsys, "plan", "--today", "2026-12-22")
    assert code == 0, out
    if filed:
        assert "file x-catches-1#1 priority 2 guard test or check" in out
        assert "file x-catches-1#2 priority 1 guard rule" in out
        assert not [ln for ln in out if ln.startswith("owner list:")]
    else:
        assert "owner list: x-catches-1#1 recommend test or check" in out
        assert "owner list: x-catches-1#2 recommend rule" in out
        assert not [ln for ln in out if ln.startswith("file ")]


@pytest.mark.parametrize("value", ["1", '"true"', '"yes"'])
def test_a_refused_ladder_auto_file_names_the_setting_and_works_as_false(tmp_path, capsys, value):
    """REQ-037: answer 4, a refused value is named by its setting, never its value, and files
    nothing."""
    root = project(tmp_path, [DUE_RULE])
    settings(root, f"[steward]\nladder_auto_file = {value}\n")
    code, out = run(root, capsys, "plan", "--today", "2026-12-22")
    assert code == 0
    assert "refused: (setting: steward.ladder_auto_file)" in out
    assert "owner list: x-catches-1#1 recommend test or check" in out
    assert not [ln for ln in out if ln.startswith("file ")]


def test_plan_never_files_a_row_with_an_open_guard_brief_twice(tmp_path, capsys):
    """REQ-037: answer 3, a due row whose guard cell holds `pending #<n>` is named, not filed."""
    pending = row(1, "2026-11-01", "watch", "2 h", "a name match", "lesson; pending #40")
    root = project(tmp_path, [pending])
    settings(root, "[steward]\nladder_auto_file = true\n")
    code, out = run(root, capsys, "plan", "--today", "2026-12-22")
    assert code == 0
    assert "pending x-catches-1#1 #40" in out
    assert not [ln for ln in out if ln.startswith("file ")]


def test_plan_files_at_most_three_guard_briefs_a_day(tmp_path, capsys):
    """REQ-037: answer 3, the daily cap of 3; the rest wait for the next day."""
    rows = [row(n, "2026-11-01", "watch", "2 h", f"cause {n}", "lesson") for n in range(1, 6)]
    root = project(tmp_path, rows)
    settings(root, "[steward]\nladder_auto_file = true\nauto_file = 2\n")
    code, out = run(root, capsys, "plan", "--today", "2026-12-22")
    assert code == 0
    assert len([ln for ln in out if ln.startswith("file ")]) == 3
    assert len([ln for ln in out if ln.startswith("later ")]) == 2


def test_plan_says_a_guard_brief_above_auto_file_waits_for_the_owners_word(tmp_path, capsys):
    """REQ-037: answer 3 with SPEC-0059 rules 6 and 12 (fix list of 88ecce84), with `auto_file`
    at 0 a priority-1 row is not printed as `file`: it waits for the owner's word, counted apart."""
    root = project(tmp_path, [DUE_COSTLY])
    settings(root, "[steward]\nladder_auto_file = true\nauto_file = 0\n")
    code, out = run(root, capsys, "plan", "--today", "2026-12-22")
    assert code == 0, out
    assert "owner's word: x-catches-1#2 priority 1 guard rule" in out
    assert not [ln for ln in out if ln.startswith("file ")]
    assert out[-1] == "lessons plan: file 0; owner's word 1; later 0; owner 0; pending 0"


def test_plan_files_a_priority_one_row_with_auto_file_at_two(tmp_path, capsys):
    """REQ-037: answer 3 with SPEC-0059 rule 12, at or below `auto_file` the row still prints
    `file`, and nothing waits for the owner's word."""
    root = project(tmp_path, [DUE_COSTLY])
    settings(root, "[steward]\nladder_auto_file = true\nauto_file = 2\n")
    code, out = run(root, capsys, "plan", "--today", "2026-12-22")
    assert code == 0, out
    assert "file x-catches-1#2 priority 1 guard rule" in out
    assert not [ln for ln in out if ln.startswith("owner's word:")]
    assert out[-1] == "lessons plan: file 1; owner's word 0; later 0; owner 0; pending 0"


def test_plan_files_nothing_in_a_paused_project(tmp_path, capsys):
    """REQ-037: answer 5, a paused project (session rule 33) files nothing."""
    root = project(tmp_path, [DUE_RULE])
    settings(root, "paused = true\n[steward]\nladder_auto_file = true\n")
    code, out = run(root, capsys, "plan", "--today", "2026-12-22")
    assert code == 0
    assert out == ["paused: nothing is filed (setting: paused)"]


def test_plan_never_files_a_test_check_or_workflow_row(tmp_path, capsys):
    """REQ-037: answer 5, a `test` or `check` row is never due, and a workflow stays the owner's."""
    rows = [
        row(1, "2026-01-01", "watch", "5 h", "no wake", CHECK),
        row(2, "2026-01-01", "watch", "5 h", "no wake", "test `check_x.py`"),
        row(3, "2026-01-01", "watch", "5 h", "no wake", "workflow `check_x.py`"),
    ]
    root = project(tmp_path, rows)
    settings(root, "[steward]\nladder_auto_file = true\n")
    code, out = run(root, capsys, "plan", "--today", "2026-12-22")
    assert code == 0
    assert not [ln for ln in out if ln.startswith(("file ", "owner list:"))]


@pytest.mark.parametrize(("today", "quiet"), [("2026-12-29", False), ("2026-12-30", True)])
def test_quiet_fails_a_row_due_for_more_than_7_days_without_a_pending_guard(
    tmp_path, capsys, today, quiet
):
    """REQ-037: answer 8, with `ladder_auto_file` on, a row due more than 7 days (counted from the
    first day the filing step exists, 2026-12-22) with no `pending #<n>` guard fails the pass."""
    root = project(tmp_path, [DUE_RULE])
    settings(root, "[steward]\nladder_auto_file = true\n")
    code, out = run(root, capsys, "quiet", "--today", today)
    assert code == (1 if quiet else 0), out
    line = "quiet x-catches-1#1: due since 2026-12-22, no pending guard"
    assert (line in out) is quiet


def test_quiet_passes_a_pending_row_and_a_ladder_without_auto_filing(tmp_path, capsys):
    """REQ-037: answer 8, a pending guard holds the row; with the setting off nothing is quiet."""
    pending = row(1, "2026-11-01", "watch", "(unknown)", "no wake", f"{RULE}; pending #4")
    root = project(tmp_path, [pending])
    settings(root, "[steward]\nladder_auto_file = true\n")
    assert run(root, capsys, "quiet", "--today", "2027-02-01")[0] == 0
    root = project(tmp_path, [DUE_RULE])
    settings(root, "")
    assert run(root, capsys, "quiet", "--today", "2027-02-01")[0] == 0


def test_every_log_with_rows_on_the_ladder_has_a_guard_column():
    """REQ-037: answer 8, every catch log the ladder takes rows from has its Guard column, and
    this repository's agk.toml turns the filing step on (the owner's yes in brief #2585)."""
    import tomllib

    for path in sorted((KIT_ROOT / "docs" / "runs").glob(lessons.LOG_GLOB)):
        rows, on = lessons.read_log(path)
        assert not rows or on, path.name
    table = tomllib.loads((KIT_ROOT / "agk.toml").read_text(encoding="utf-8"))["steward"]
    assert table["ladder_auto_file"] is True


# --- answer 3: the filing step of `steward_owner.py file-brief --guard` ------------------------

GUARD_BODY = (
    'Sentence: "A wait never ends early."\n'
    "Evidence: traced on main at abc1234.\n"
    "Existing: none: `grep -rn wake scripts/` gives 0 matches\n"
    "Advances: REQ-037\n"
    "Priority: 2\n"
    "Guard-row: x-catches-1#1\n"
    "Touches: role.md\n"
    "\nWho: AGK steward\n"
)


class Forge:
    """`session.gh` and `session.pages` recorded: the open briefs, the closed ones and the POST."""

    def __init__(self, open_briefs: list[dict] | None = None) -> None:
        self.open = open_briefs or []
        self.closed: list[dict] = []
        self.created: list[dict] = []
        self.asked: list[str] = []

    def pages(self, endpoint: str):
        self.asked.append(endpoint)
        return list(self.open) + (list(self.closed) if "state=all" in endpoint else [])

    def __call__(self, endpoint: str, *extra: str, method: str = "GET"):
        if method == "POST" and endpoint == "repos/acme/widgets/issues":
            fields = dict(x.partition("=")[::2] for x in extra[1::2])
            if fields.get("body", "").startswith("@"):
                fields["body"] = Path(fields["body"][1:]).read_text(encoding="utf-8")
            self.created.append(fields)
            return {"number": 50}
        raise AssertionError((method, endpoint))


@pytest.fixture
def filing(tmp_path, monkeypatch):
    import check_brief
    import steward_owner

    root = project(tmp_path, [DUE_RULE, DUE_COSTLY])
    settings(root, 'review_mode = "solo"\n[steward]\nladder_auto_file = true\nauto_file = 2\n')
    (root / "config").mkdir()
    (root / "config" / "neutrality.txt").write_text("zebracorp\n", encoding="utf-8")
    (root / "config" / "reviewers.yaml").write_text(
        "version: 1\nverdict_authors: [boss]\nspec_approvers: [boss]\n", encoding="utf-8"
    )
    monkeypatch.delenv("AGK_STEWARD_START", raising=False)
    monkeypatch.setenv("AGK_STEWARD_CACHE", str(tmp_path / "state" / "memory.json"))
    monkeypatch.setattr(steward_owner.session, "repo_name", lambda root: "acme/widgets")
    records: list = []
    monkeypatch.setattr(
        steward_owner.steward, "record",
        lambda r, kind, text, gh: records.append((kind, text)) or (0, ["recorded"]),
    )  # fmt: skip
    monkeypatch.setattr(check_brief, "body_problems", lambda body, root, waves, opened=None: [])
    forge = Forge()
    monkeypatch.setattr(steward_owner.session, "gh", forge)
    monkeypatch.setattr(steward_owner.session, "pages", forge.pages)
    return root, forge, records, steward_owner


def guard_file(filing, body: str = GUARD_BODY, guard: str = "x-catches-1#1", said: str = ""):
    root, _, _, steward_owner = filing
    draft = root / "draft.md"
    draft.write_text(body, encoding="utf-8")
    now = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)
    words = None
    if said:
        words = root / "said.txt"
        words.write_text(said, encoding="utf-8")
    return steward_owner.file_brief(
        root, draft, "A wait never ends early", words, "2026-12-22T11:50Z" if said else None,
        None, now, guard=guard,
    )  # fmt: skip


def test_a_due_row_at_or_below_auto_file_is_filed_as_one_guard_brief(filing):
    """REQ-037: answer 3, with `ladder_auto_file` on, a due row's guard brief at or below
    `auto_file` is filed with the label `agk-brief`, and the filing is recorded."""
    _, forge, records, _ = filing
    code, lines = guard_file(filing)
    assert code == 0, lines
    assert [c.get("labels[]") for c in forge.created] == ["agk-brief"]
    assert lines[0] == "brief filed: #50 (agk-brief)"
    assert records[0][0] == "Decision" and "x-catches-1#1" in records[0][1]


def test_a_guard_brief_above_auto_file_waits_for_the_owners_word(filing):
    """REQ-037: answer 3, fix list 7971617710 item 1, way (a): SPEC-0059 rules 6 and 12 hold on
    the `--guard` path; above `auto_file` a guard brief is not filed without the owner's word."""
    root, forge, _, _ = filing
    settings(root, 'review_mode = "solo"\n[steward]\nladder_auto_file = true\n')
    code, lines = guard_file(filing)
    assert code == 1 and forge.created == []
    assert lines[-1] == ("not filed: above what the steward files without the person's yes"
                         " (setting: steward.auto_file)")  # fmt: skip


def test_the_owners_yes_files_a_guard_brief_above_auto_file_with_its_line(filing):
    """REQ-037: fix list 7971617710 item 1, way (a): the owner's word files it, and the brief
    carries the `Owner said` line SPEC-0059 rule 6 asks for."""
    root, forge, records, _ = filing
    settings(root, 'review_mode = "solo"\n[steward]\nladder_auto_file = true\n')
    code, lines = guard_file(filing, said="Yes, go ahead.")
    assert code == 0, lines
    body = forge.created[0]["body"].rstrip().splitlines()
    assert body[-2:] == ['Owner said (2026-12-22T11:50Z): "Yes, go ahead."', "Who: AGK steward"]
    assert "x-catches-1#1" in records[0][1] and "the person's yes" in records[0][1]


def test_a_row_with_an_open_guard_brief_is_never_filed_twice(filing):
    """REQ-037: answer 3, an open brief with the same `Guard-row:` line holds the row."""
    root, forge, _, _ = filing
    forge.open = [{"number": 40, "title": "Another title", "body": "Guard-row: x-catches-1#1\n",
                   "created_at": "2026-12-20T10:00:00Z"}]  # fmt: skip
    code, lines = guard_file(filing)
    assert code == 1 and forge.created == []
    assert lines[-1] == "not filed: x-catches-1#1 is pending #40"


def test_the_fourth_guard_brief_of_a_day_is_not_filed(filing):
    """REQ-037: answer 3, at most 3 guard briefs a day (the open guard briefs made today)."""
    _, forge, _, _ = filing
    forge.open = [{"number": 40 + n, "title": f"t{n}", "body": f"Guard-row: y-catches-1#{n}\n",
                   "created_at": "2026-12-22T0{n}:00:00Z"} for n in range(1, 4)]  # fmt: skip
    code, lines = guard_file(filing)
    assert code == 1 and forge.created == []
    assert lines[-1] == (
        "not filed: 3 guard briefs today, the daily cap (setting: steward.ladder_auto_file)"
    )


def test_a_closed_guard_brief_made_today_counts_toward_the_daily_cap(filing):
    """REQ-037: fix list 7971617710 item 2, the guard briefs made that UTC day count whatever
    their state, read since the day's start; a closed one holds no row."""
    _, forge, _, _ = filing
    forge.open = [{"number": 41, "title": "t1", "body": "Guard-row: y-catches-1#1\n",
                   "created_at": "2026-12-22T01:00:00Z"}]  # fmt: skip
    forge.closed = [{"number": 40 + n, "title": f"t{n}", "body": f"Guard-row: y-catches-1#{n}\n",
                     "state": "closed", "created_at": f"2026-12-22T0{n}:00:00Z"}
                    for n in (2, 3)]  # fmt: skip
    code, lines = guard_file(filing)
    assert code == 1 and forge.created == []
    assert lines[-1] == (
        "not filed: 3 guard briefs today, the daily cap (setting: steward.ladder_auto_file)"
    )
    assert "repos/acme/widgets/issues?labels=agk-brief&state=all&since=2026-12-22T00:00:00Z" in (
        forge.asked
    )


def test_a_closed_guard_brief_of_the_same_row_does_not_hold_it(filing):
    """REQ-037: fix list 7971617710 item 2, only an open brief holds its row (`pending`)."""
    _, forge, _, _ = filing
    forge.closed = [{"number": 40, "title": "t", "body": "Guard-row: x-catches-1#1\n",
                     "state": "closed", "created_at": "2026-12-20T10:00:00Z"}]  # fmt: skip
    code, lines = guard_file(filing)
    assert code == 0, lines


@pytest.mark.parametrize(
    ("body", "guard", "why"),
    [
        (GUARD_BODY, "x-catches-1#9", "x-catches-1#9 is not due"),
        (GUARD_BODY.replace("Priority: 2", "Priority: 1"), "x-catches-1#1", "its priority is 2"),
        (GUARD_BODY.replace("Guard-row: x-catches-1#1\n", ""), "x-catches-1#1",
         "the body has no Guard-row: x-catches-1#1 line"),
    ],
)  # fmt: skip
def test_a_guard_brief_that_does_not_match_its_due_row_is_not_filed(filing, body, guard, why):
    """REQ-037: answer 3, the row must be due, its priority as the row's cost gives, its line in
    the body."""
    _, forge, _, _ = filing
    code, lines = guard_file(filing, body, guard)
    assert code == 1 and forge.created == []
    assert lines[-1] == f"not filed: {why}"


def test_the_costly_row_is_filed_at_priority_1(filing):
    body = GUARD_BODY.replace("Priority: 2", "Priority: 1").replace("#1\n", "#2\n")
    code, lines = guard_file(filing, body, "x-catches-1#2")
    assert code == 0, lines


def test_with_ladder_auto_file_off_a_guard_brief_waits_for_the_owner(filing):
    """REQ-037: answer 4, `false` files nothing; the row is listed for the owner."""
    root, forge, _, _ = filing
    settings(root, 'review_mode = "solo"\n[steward]\nladder_auto_file = false\n')
    code, lines = guard_file(filing)
    assert code == 1 and forge.created == []
    assert lines[-1] == (
        "not filed: a guard brief waits for the owner (setting: steward.ladder_auto_file)"
    )


def test_a_guard_brief_that_fails_the_brief_check_is_not_filed_and_is_listed(filing, monkeypatch):
    """REQ-037: answer 5, a failing draft is not filed, and its row goes on the owner's list."""
    import check_brief

    _, forge, _, _ = filing
    monkeypatch.setattr(check_brief, "body_problems", lambda *a, **k: ["rule 2: no Sentence"])
    code, lines = guard_file(filing)
    assert code == 2 and forge.created == []
    assert lines[-1] == "owner list: x-catches-1#1 guard brief fails the brief check"


def test_a_paused_project_files_no_guard_brief(filing):
    """REQ-037: answer 5, session rule 33: paused, nothing is filed."""
    root, forge, _, _ = filing
    settings(root, 'paused = true\nreview_mode = "solo"\n[steward]\nladder_auto_file = true\n')
    code, lines = guard_file(filing)
    assert code == 1 and forge.created == []
    assert lines[-1] == "not filed: the project is paused (setting: paused)"


def test_personal_mode_prints_the_guard_brief_and_files_nothing(filing, monkeypatch):
    """REQ-037: answer 6, personal mode prints the brief for the developer."""
    root, forge, _, steward_owner = filing
    monkeypatch.setattr(steward_owner, "personal_table", lambda root: {"forge": "files"})
    code, lines = guard_file(filing)
    assert code == 0 and forge.created == []
    assert lines[0].startswith("personal mode: nothing is posted")


def test_a_review_repeat_row_is_filed_from_the_saved_comments(filing):
    """REQ-037: answers 2 and 3, a new repeat row (`review-repeat:<name>`) files at priority 2."""
    root, forge, _, steward_owner = filing
    comments = [verdict(n, ["process-order"]) for n in (11, 12, 13)]
    path = saved(root, comments)
    body = GUARD_BODY.replace("x-catches-1#1", "review-repeat:process-order")
    draft = root / "draft.md"
    draft.write_text(body, encoding="utf-8")
    now = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)
    code, lines = steward_owner.file_brief(
        root, draft, "Process order", None, None, None, now,
        guard="review-repeat:process-order", saved=path,
    )  # fmt: skip
    assert code == 0, lines
    assert len(forge.created) == 1
