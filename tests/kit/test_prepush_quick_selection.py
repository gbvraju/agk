"""A quick prepush also runs the selection (brief #2200, ADR-0910, REQ-062).

With `[testing] quick_selection = "selected"`, `prepush.py --quick` runs, after the whole tests,
the regression files `impact` selects for the merge base to `HEAD` when the selection is not full,
one run named `selected` per `[proof]` area (`selected-<area>` when two areas hold them), and the
record's tests step carries `"quick_selection": true`, which `evidence.py check` replays. A full
selection runs no regression file here and prints one line naming `testing.local_full`.
`"whole"`, the default and the value when the key is absent, runs exactly the quick run of
brief #1971. Any other value is refused naming the setting, never the value. A selected run past
`proof_timeout` leaves the selection to CI, recorded as the whole tests only (brief #2379).

The fixture repositories are those of `test_prepush_regression.py`. Invented data only
(example.com); no network.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from test_prepush import path_with, scanner
from test_prepush_quick_whole import EVIDENCE, check, steps
from test_prepush_regression import MAP, RUN_LINE, held, prepush, ran, toml, wide_project

ROOT = Path(__file__).resolve().parents[2]
WHOLE = 'whole_tests = ["tests/test_a.py"]\n'
# pr_tests is "full" without the key, and two of the fixture's three test files reach the share
BASE = 'profile = "fast"\npr_tests = "selected"\nfull_when_share = 0.9\n'
SELECTED = 'quick_selection = "selected"\n'
LEFT = "tests: full selection left to CI (setting: testing.local_full)"
NOTE = "quick record: whole tests and the selection ran; proof's runs were not run"


@pytest.fixture
def outside(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("outside")


def quick_record(repo, outside: Path) -> tuple[Path, dict, Path]:
    record = outside / "record.json"
    scan = scanner(outside / "bin", 0)
    made = repo.run("prepush.py", "--quick", "--record", str(record), PATH=path_with(scan))
    assert made.returncode == 0, made.stdout + made.stderr
    return record, json.loads(record.read_text(encoding="utf-8")), scan


def step_of(data: dict) -> dict:
    return next(s for s in data["steps"] if s["name"] == "tests")


def test_selected_runs_the_whole_tests_then_the_selection_as_one_run_named_selected(
    repo, outside
):
    """REQ-062: brief #2200 answer 1 (after the whole tests, the selection, one run per area)."""
    wide_project(repo, toml(outside, testing=BASE + SELECTED + WHOLE + MAP))
    proc = prepush(repo, outside, "--quick")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert ran(outside) == ["kit tests/test_a.py", "kit tests/billing/test_pay.py"]
    assert [r[0] for r in RUN_LINE.findall(proc.stdout)] == ["whole", "selected"]
    assert "--quick: the whole tests and the selection" in proc.stdout
    assert "prepush: all steps passed" in proc.stdout


@pytest.mark.parametrize("key", ["", 'quick_selection = "whole"\n'], ids=["absent", "whole"])
def test_whole_or_absent_runs_todays_quick_set(repo, outside, key):
    """REQ-062: brief #2200 answer 5 (`"whole"`, the default: exactly today's `--quick`)."""
    wide_project(repo, toml(outside, testing=BASE + key + WHOLE + MAP))
    proc = prepush(repo, outside, "--quick")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert ran(outside) == ["kit tests/test_a.py"]
    assert [r[0] for r in RUN_LINE.findall(proc.stdout)] == ["whole"]
    assert "--quick: the whole tests only" in proc.stdout


@pytest.mark.parametrize(
    "testing",
    [
        'profile = "fast"\n',  # pr_tests is "full" without the key
        'profile = "thorough"\npr_tests = "selected"\nfull_when_share = 0.9\n',
        'profile = "fast"\npr_tests = "selected"\nfull_when_share = 0.5\n',
        BASE + 'always_full = ["src/billing/**"]\nlocal_full = "ci"\n',
        BASE + 'always_full = ["src/billing/**"]\nlocal_full = "local"\n',
    ],
    ids=["pr_tests", "thorough", "full_when_share", "local_full_ci", "local_full_local"],
)
def test_a_full_selection_runs_no_regression_file_and_says_so(repo, outside, testing):
    """REQ-062: brief #2200 answers 1 and 5 (full: left to CI, `--quick` never runs the suite)."""
    wide_project(repo, toml(outside, testing=testing + SELECTED + WHOLE + MAP))
    proc = prepush(repo, outside, "--quick")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert ran(outside) == ["kit tests/test_a.py"]
    assert [r[0] for r in RUN_LINE.findall(proc.stdout)] == ["whole"]
    assert LEFT in proc.stdout


@pytest.mark.parametrize("value", ['"all"', "1", '["selected"]', "true"])
def test_a_bad_quick_selection_is_refused_naming_the_setting(repo, outside, value):
    """REQ-062: brief #2200 answer 5 (refused before anything runs, never the value)."""
    testing = BASE + f"quick_selection = {value}\n" + WHOLE + MAP
    wide_project(repo, toml(outside, testing=testing))
    proc = prepush(repo, outside, "--quick")
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert steps(proc.stdout)["tests"] == "FAIL"
    assert (
        'quick_selection is "whole" or "selected" (setting: testing.quick_selection)'
        in proc.stdout
    )
    assert "quick_selection = " not in proc.stdout and '"all"' not in proc.stdout
    assert ran(outside) == []


def test_the_selection_runs_without_whole_tests(repo, outside):
    """REQ-062: brief #2200 answer 1 (no `whole_tests`: the selection alone runs)."""
    wide_project(repo, toml(outside, testing=BASE + SELECTED + MAP))
    proc = prepush(repo, outside, "--quick")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert ran(outside) == ["kit tests/billing/test_pay.py"]
    assert [r[0] for r in RUN_LINE.findall(proc.stdout)] == ["selected"]


def test_documentation_only_still_skips(repo, outside):
    """REQ-062: brief #2200 answer 6 (a documentation-only selection is `skipped`, as today)."""
    text = toml(outside, testing=BASE + SELECTED + WHOLE + MAP)
    wide_project(repo, text, {"docs/note.md": "# invented\n"})
    proc = prepush(repo, outside, "--quick")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert ran(outside) == []
    assert steps(proc.stdout)["tests"] == "skipped"


def test_a_selected_file_in_no_area_is_not_run_and_named(repo, outside):
    """REQ-062: brief #2200 answer 6 (in no `[proof]` area: named, as `quick_sets` does)."""
    text = toml(outside, dirs='["tests/other"]', testing=BASE + SELECTED + MAP)
    wide_project(repo, text)
    proc = prepush(repo, outside, "--quick")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert ran(outside) == []
    assert "tests: not run (in no [proof] area): tests/billing/test_pay.py" in proc.stdout
    assert "prepush: passed; not run: tests" in proc.stdout


TIMED_OUT = "tests: selection over proof_timeout left to CI (setting: proof_timeout)"
BAD_LIMIT = "proof_timeout must be a positive integer (setting: proof_timeout)"


def slow(files: str) -> str:
    """An area command that runs past a 2 s `proof_timeout` for the files matching FILES."""
    return f'case "{{files}}" in *{files}*) sleep 5;; esac; echo kit {{files}} >> LOG'


def test_a_selection_past_proof_timeout_is_left_to_ci(repo, outside):
    """REQ-062: brief #2379 answer 1 (a timed-out selection is left to CI, never recorded)."""
    text = "proof_timeout = 2\n" + toml(
        outside, area_cmd=slow("pay"), testing=BASE + SELECTED + WHOLE + MAP
    )
    wide_project(repo, text)
    record = outside / "record.json"
    proc = prepush(repo, outside, "--quick", "--record", str(record))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert TIMED_OUT in proc.stdout and "prepush: passed; not run: tests" in proc.stdout
    tests = step_of(json.loads(record.read_text(encoding="utf-8")))
    assert tests["outcome"] == "ok" and "quick_selection" not in tests
    assert [r["set"] for r in tests["runs"]] == ["whole"]


@pytest.mark.parametrize(
    ("limit", "line"),
    [("2", "the limit set by `proof_timeout`"), ("0", BAD_LIMIT), ('"2"', BAD_LIMIT)],
    ids=["whole_timeout", "zero", "text"],
)
def test_a_whole_test_past_proof_timeout_or_a_bad_limit_still_fails(repo, outside, limit, line):
    """REQ-062: brief #2379 answers 1 and 3 (a whole timeout fails; a bad value is refused)."""
    text = f"proof_timeout = {limit}\n" + toml(
        outside, area_cmd=slow("test_a"), testing=BASE + SELECTED + WHOLE + MAP
    )
    wide_project(repo, text)
    proc = prepush(repo, outside, "--quick")
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert line in proc.stdout and TIMED_OUT not in proc.stdout
    assert "kit tests/billing/test_pay.py" not in ran(outside)


def test_two_areas_one_timing_out_records_no_selected_run(repo, outside):
    """REQ-062: brief #2379 answer 5 (the passed area's run is dropped too)."""
    text = "proof_timeout = 2\n" + toml(outside, testing=BASE + SELECTED + WHOLE).replace(
        "[proof]\n", f"[proof]\nslow = {{ dirs = [\"tests/other\"], patterns = [\"test_*.py\"], "
        f"command = '{slow('other').replace('LOG', str(outside / 'ran.log'))}' }}\n"
    ) + 'map = [ { code = "src/billing/**", tests = ["tests/billing/**", "tests/other/**"] } ]\n'
    wide_project(repo, text, {"src/billing/pay.py": "change\n", "tests/other/test_x.py": "# x\n"})
    record, data, _ = quick_record(repo, outside)
    assert [r["set"] for r in step_of(data)["runs"]] == ["whole"]
    assert "kit tests/billing/test_pay.py" in ran(outside)


def test_a_timed_out_selection_merges_locally_only_on_green_checks(repo, outside):
    """REQ-062: brief #2379 answers 2 and 6 (`tests whole only`; held until checks are green)."""
    import merge_cleared

    text = "proof_timeout = 2\n" + toml(
        outside, area_cmd=slow("pay"), testing=BASE + SELECTED + WHOLE + MAP
    )
    wide_project(repo, text)
    record, _, scan = quick_record(repo, outside)
    proc = check(repo, outside, record, scan)
    line = next(x for x in proc.stdout.splitlines() if x.startswith("Evidence check: agrees"))
    assert ", tests whole only, " in line, proc.stdout
    sha = repo.git("rev-parse", "HEAD").strip()
    body = f"Verdict: cleared {sha}\n\nLocal evidence: {sha[:12]} {line}\n"
    verdict = {"id": 5, "created_at": "2026-12-09T10:00:00Z", "user": {"login": "c"}, "body": body}
    with pytest.raises(merge_cleared.Held, match="tests not run"):
        merge_cleared.local_evidence(verdict, [verdict], sha, [], ci_green=lambda: False)
    merge_cleared.local_evidence(verdict, [verdict], sha, [], ci_green=lambda: True)


def test_the_selection_runs_under_the_heavy_lock(repo, outside):
    """REQ-062: brief #2200 answers 1 and 6 (the one heavy-step lock)."""
    probe = f": {{files}}; test -d {held(outside)} && echo HELD >> LOG || echo FREE >> LOG"
    text = toml(outside, area_cmd=probe, testing=BASE + SELECTED + WHOLE + MAP)
    wide_project(repo, text)
    proc = prepush(repo, outside, "--quick")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert ran(outside) == ["HELD", "HELD"]


# Answer 7: #2189's change on an invented tree. A playbook file changes; a test that reads it
# (mapped to it, not a whole test) fails. The quick run of today passes; the selected one fails.
PLAYBOOK_MAP = 'map = [ { code = "src/billing/**", tests = ["tests/billing/**"] } ]\n'
RED = "echo kit {files} >> LOG; ! grep -l INVENTED_RED {files}"


@pytest.mark.parametrize(("key", "code"), [("", 0), (SELECTED, 1)], ids=["today", "selected"])
def test_the_class_of_2189_is_caught_by_the_selected_quick_run(repo, outside, key, code):
    """REQ-062: brief #2200 answer 7 (red on main: the quick run passes; selected: it fails)."""
    text = toml(outside, area_cmd=RED, testing=BASE + key + WHOLE + PLAYBOOK_MAP)
    wide_project(
        repo,
        text,
        {
            "src/billing/pay.py": "the playbook changed\n",
            "tests/billing/test_pay.py": "# reads the playbook: INVENTED_RED\n",
        },
    )
    proc = prepush(repo, outside, "--quick")
    assert proc.returncode == code, proc.stdout + proc.stderr
    if code:
        assert RUN_LINE.findall(proc.stdout)[-1][:2] == ("selected", "FAIL")
        assert "prepush: stopped at tests" in proc.stdout


def test_the_record_carries_the_selected_runs_and_the_check_replays_them(repo, outside):
    """REQ-062: brief #2200 answer 2 (marked, replayed, the note in place of `QUICK_NOTE`)."""
    wide_project(repo, toml(outside, testing=BASE + SELECTED + WHOLE + MAP))
    record, data, scan = quick_record(repo, outside)
    tests = step_of(data)
    assert tests["quick"] is True and tests["quick_selection"] is True
    assert [(r["set"], r["name"]) for r in tests["runs"]] == [
        ("whole", "whole"),
        ("selected", "selected"),
    ]
    proc = check(repo, outside, record, scan)
    assert EVIDENCE.search(proc.stdout).group(1) == "agrees", proc.stdout + proc.stderr
    assert "tests/selected/selected" in proc.stdout
    assert f"evidence: {NOTE}" in proc.stdout
    assert "the regression set were not run" not in proc.stdout


def test_a_changed_selected_run_differs(repo, outside):
    """REQ-062: brief #2200 answer 2 (a `selected` run that is not prepush's differs)."""
    wide_project(repo, toml(outside, testing=BASE + SELECTED + WHOLE + MAP))
    record, data, scan = quick_record(repo, outside)
    step_of(data)["runs"][1]["command"] = "echo invented"
    record.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    proc = check(repo, outside, record, scan)
    assert EVIDENCE.search(proc.stdout).group(1) == "differs", proc.stdout
    assert "not what prepush runs: tests/selected/selected (field: command)" in proc.stdout


def test_a_selected_run_without_the_mark_differs(repo, outside):
    """REQ-062: brief #2200 answer 2 (a `selected` run only in a record marked quick_selection)."""
    wide_project(repo, toml(outside, testing=BASE + SELECTED + WHOLE + MAP))
    record, data, scan = quick_record(repo, outside)
    del step_of(data)["quick_selection"]
    record.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    proc = check(repo, outside, record, scan)
    assert EVIDENCE.search(proc.stdout).group(1) == "differs", proc.stdout
    assert "not what prepush runs: tests/selected/selected (field: set)" in proc.stdout


def test_a_full_selection_record_reads_as_todays_quick_record(repo, outside):
    """REQ-062: brief #2200 answer 2 (no selection ran: no mark, `QUICK_NOTE` as today)."""
    wide_project(repo, toml(outside, testing='profile = "fast"\n' + SELECTED + WHOLE + MAP))
    record, data, scan = quick_record(repo, outside)
    assert "quick_selection" not in step_of(data)
    proc = check(repo, outside, record, scan)
    assert "the regression set were not run" in proc.stdout
    assert EVIDENCE.search(proc.stdout).group(1) == "agrees", proc.stdout


def test_the_key_joins_both_testing_key_lists():
    """REQ-062: brief #2200 answer 5 (`impact.KEYS` and `config.TABLE_KEYS` agree)."""
    import impact

    import config

    assert "quick_selection" in impact.KEYS
    assert "quick_selection" in config.TABLE_KEYS["testing"]


def test_the_builder_prompt_names_the_step_with_the_key():
    """REQ-062: brief #2200 answer 3 (the by-hand run only without the key; a full selection is
    CI's proof job)."""
    text = (ROOT / "kit/templates/runtime/builder.txt").read_text(encoding="utf-8")
    line = next(t for t in text.splitlines() if t.startswith("TESTS ON A SMALL MACHINE:"))
    assert '`[testing] quick_selection = "selected"`' in line
    sentence = re.search(r'quick_selection = "selected"`[^.]*\.', line).group(0)
    assert "full selection" in line and "CI's proof job" in line
    assert "test_plan.py" in line and "by hand" in sentence
