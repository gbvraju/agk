"""The kit's full suite in shards, its slow files and its own budget (brief #2437, ADR-1015).

`project_tests.shard_files` splits the test files into shards by size, the same on every machine;
`kit/agk-kit.mk` runs one shard under `AGK_SHARD=<i>/<n>`, one pytest call per folder; the weekly
`full suite:` line names the slowest files and the workers from the job log and reads the longest
`kit-suite` shard of a push run. Invented trees and saved logs only; no network, no `gh`.

Brief #2600 (ADR-1057): a test helper that starts an inner `agk-test` drops the caller's
`AGK_SHARD`, so an inner run is never a shard of the outer job, and every workflow job that runs
the kit's tests checks out the full history.
"""

from __future__ import annotations

import ast
import json
import os
import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest
from common import CheckError
from impact import DEFAULT_BUDGET, config_source
from project_tests import SHARD_REFUSAL, shard_command, shard_files, shard_setting
from test_metrics_pr_tests import log, ran_job, report
from test_metrics_testing import Api, line, run

ROOT = Path(__file__).resolve().parents[2]
MERGE = "d" * 40
COMMAND = (
    "AGK_KIT_TESTS=1 /usr/bin/python3 -m pytest -c tests/kit/pytest.ini tests/kit tests/kit_dev"
    " -q --durations=0 --durations-min=0.5 -n 4"
)
TIMED = log(
    "tests: mode full (event push)",
    COMMAND,
    "bringing up nodes...",
    "=== slowest durations ===",
    "30.00s call     tests/kit/test_slow.py::test_a",
    "10.00s setup    tests/kit/test_slow.py::test_a",
    "20.00s call     tests/kit/test_mid.py::test_b",
    "(512 durations < 0.5s hidden.  Use -vv to show these durations.)",
    "=== short test summary info ===",
)


def names(count: int) -> dict[str, int]:
    """Invented test files and their sizes in bytes."""
    return {f"tests/kit/test_{i:02d}.py": 100 + (i * 37) % 900 for i in range(count)}


@pytest.mark.parametrize("count", range(1, 17))
def test_the_shards_hold_every_file_once_and_balance_by_size(count):
    """REQ-051: brief #2437 answers 3 and 9 (a union of every file, none twice, by size)."""
    sizes = names(53)
    shards = [shard_files(list(sizes), i, count, sizes.__getitem__) for i in range(1, count + 1)]
    flat = [f for s in shards for f in s]
    assert sorted(flat) == sorted(sizes) and len(flat) == len(set(flat))
    totals = [sum(sizes[f] for f in s) for s in shards]
    assert max(totals) - min(totals) <= max(sizes.values())
    assert all(s == sorted(s) for s in shards)


def test_the_shards_are_the_same_in_any_order():
    """REQ-051: brief #2437 answer 3 (the same files and count give the same shards)."""
    sizes = names(40)
    files = list(sizes)
    again = list(reversed(files))
    for i in range(1, 5):
        assert shard_files(files, i, 4, sizes.__getitem__) == shard_files(
            again, i, 4, sizes.__getitem__
        )


def test_the_longest_file_goes_first_and_ties_go_by_index():
    """REQ-051: brief #2437 answer 3 (longest first, to the shard with the least, ties by index)."""
    sizes = {"tests/kit/test_a.py": 5, "tests/kit/test_b.py": 9, "tests/kit/test_c.py": 5}
    got = [shard_files(list(sizes), i, 2, sizes.__getitem__) for i in (1, 2)]
    assert got == [["tests/kit/test_b.py"], ["tests/kit/test_a.py", "tests/kit/test_c.py"]]


def test_an_unset_shard_is_the_run_of_today():
    """REQ-051: brief #2437 answer 3 (without AGK_SHARD: today)."""
    assert shard_setting(None) is None and shard_setting("") is None
    assert shard_setting("1/4") == (1, 4) and shard_setting("16/16") == (16, 16)


@pytest.mark.parametrize("value", ["0/4", "5/4", "1/17", "a/b", "1/4/2", "-1/4", "1-4", "01/4"])
def test_a_malformed_shard_is_refused_naming_the_setting(value):
    """REQ-051: brief #2437 answer 3 (the refusal names the setting, never the value)."""
    with pytest.raises(CheckError) as caught:
        shard_setting(value)
    assert str(caught.value) == SHARD_REFUSAL
    assert SHARD_REFUSAL == "AGK_SHARD is <i>/<n> with 1 <= i <= n <= 16 (setting: AGK_SHARD)"


def tree(tmp_path: Path, kit: int, dev: int) -> Path:
    for folder, count in (("tests/kit", kit), ("tests/kit_dev", dev)):
        (tmp_path / folder / "fixtures").mkdir(parents=True)
        (tmp_path / folder / "conftest.py").write_text("", encoding="utf-8")
        (tmp_path / folder / "fixtures" / "helper.py").write_text("", encoding="utf-8")
        for i in range(count):
            (tmp_path / folder / f"test_{i}.py").write_text("x" * (10 + i), encoding="utf-8")
    return tmp_path


def test_a_shard_calls_pytest_once_per_folder(tmp_path):
    """REQ-051: brief #2437 answer 3 (two conftests: one pytest call per folder)."""
    root = tree(tmp_path, 6, 4)
    folders = "tests/kit tests/kit_dev"
    command, count = shard_command(root, COMMAND, folders, 1, 2)
    calls = re.findall(r"-m pytest", command)
    assert len(calls) == 2, command
    kit_call, dev_call = command.split(" || s=1; ")[:2]
    assert "tests/kit_dev/" not in kit_call and "tests/kit/test_" in kit_call
    assert "tests/kit/test_" not in dev_call and "tests/kit_dev/test_" in dev_call
    assert " tests/kit tests/kit_dev " not in command and command.count(" -n 4") == 2
    assert "helper.py" not in command and "conftest.py" not in command
    other, rest = shard_command(root, COMMAND, folders, 2, 2)
    assert count + rest == 10


def test_a_shard_with_one_folder_calls_pytest_once(tmp_path):
    """REQ-051: brief #2437 answer 9 (a shard with no file of tests/kit_dev: one call)."""
    root = tree(tmp_path, 4, 0)
    command, count = shard_command(root, COMMAND, "tests/kit tests/kit_dev", 1, 4)
    assert command.count("-m pytest") == 1 and count == 1


def test_a_failure_in_the_first_folder_still_runs_the_second(tmp_path):
    """REQ-051: brief #2437 answer 9 (every failure is named: the second call still runs)."""
    root = tree(tmp_path, 1, 1)
    folders = "tests/kit tests/kit_dev"
    command, _ = shard_command(root, f"false {folders} -q", folders, 1, 1)
    command = command.replace("false tests/kit_dev", "echo second tests/kit_dev")
    proc = subprocess.run(  # nosec B603 B607 - fixed argument list
        ["sh", "-c", command], capture_output=True, text=True, timeout=60
    )
    assert proc.returncode == 1 and "second" in proc.stdout


def kit_tree(tmp_path: Path) -> Path:
    root = tmp_path / "kit"
    (root / "kit").mkdir(parents=True)
    (root / "scripts").mkdir()
    (root / "scripts" / "agk").symlink_to(ROOT / "scripts" / "agk", target_is_directory=True)
    for name in ("agk.mk", "kit/agk-kit.mk"):
        (root / name).write_text((ROOT / name).read_text(encoding="utf-8"), encoding="utf-8")
    suite = root / "tests" / "kit"
    suite.mkdir(parents=True)
    (suite / "pytest.ini").write_text("[pytest]\naddopts = -p no:cacheprovider\n", "utf-8")
    for name, body in (("test_one.py", "pass"), ("test_two.py", "pass  # a longer file")):
        (suite / name).write_text(f"def test_it():\n    {body}\n", encoding="utf-8")
    (root / "agk.toml").write_text(
        'default_branch = "main"\nlint_paths = ["scripts/agk"]\n[testing]\nworkers = 1\n',
        encoding="utf-8",
    )
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root, check=True)  # nosec B603 B607 - fixed list
    return root


def make_test(root: Path, shard: str | None) -> subprocess.CompletedProcess:
    drop = ("EVENT", "AGK_BASE", "CI", "AGK_TEST_WORKERS", "AGK_SHARD")
    env = {k: v for k, v in os.environ.items() if k not in drop}
    env.update({"EVENT": "push", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"})
    if shard is not None:
        env["AGK_SHARD"] = shard
    return subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["make", "-s", "-f", "agk.mk", "agk-test", f"PY={sys.executable}"],
        cwd=root,
        capture_output=True,
        text=True,
        env=env,
        timeout=300,
    )


def test_the_target_runs_only_its_shard(tmp_path):
    """REQ-051: brief #2437 answer 3 (`AGK_SHARD=<i>/<n>`: only shard i's files, one line)."""
    root = kit_tree(tmp_path)
    got = [make_test(root, f"{i}/2") for i in (1, 2)]
    for proc in got:
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert "1 passed" in proc.stdout, proc.stdout
    assert "tests: shard 1 of 2, 1 test file" in got[0].stdout.splitlines()
    assert "tests/kit/test_two.py" in got[0].stdout and "test_one.py" not in got[0].stdout
    assert "tests/kit/test_one.py" in got[1].stdout


def test_the_target_refuses_a_malformed_shard(tmp_path):
    """REQ-051: brief #2437 answer 3 (a malformed value fails the target, naming the setting)."""
    proc = make_test(kit_tree(tmp_path), "9/4")
    assert proc.returncode != 0 and "passed" not in proc.stdout
    assert f"tests: {SHARD_REFUSAL}" in (proc.stdout + proc.stderr).splitlines()


def test_the_kit_suite_prints_its_slow_tests():
    """REQ-051: brief #2437 answer 1 (`--durations=0 --durations-min=0.5` in the kit's command)."""
    text = (ROOT / "kit" / "agk-kit.mk").read_text(encoding="utf-8")
    suite = next(x for x in text.splitlines() if x.startswith("AGK_KIT_SUITE = "))
    assert "--durations=0 --durations-min=0.5" in suite


def test_the_kit_sets_its_own_budget_and_projects_keep_theirs():
    """REQ-051: brief #2437 answer 6 (the kit's 600 s; the projects' default of 300 unchanged)."""
    assert config_source(ROOT)["testing"]["budget_seconds"] == 600
    assert DEFAULT_BUDGET == 300
    template = (ROOT / "kit" / "templates" / "agk.toml").read_text(encoding="utf-8")
    assert "budget_seconds = 600" not in template


def pushed(api: Api, jobs: list[dict], text: str = TIMED) -> None:
    api.edit(121, merge_commit_sha=MERGE)
    api.runs(MERGE, [run(7, "governance full", event="push")])
    api.jobs(7, jobs)
    for job in jobs:
        (api.path / f"job-log-{job['id']}.json").write_text(json.dumps(text))


def shard(jid: int, seconds: int, conclusion: str = "success") -> dict:
    job = ran_job(jid, seconds, name="Kit suite shard", conclusion=conclusion)
    job["name"] = f"kit-suite ({jid % 10})"
    return job


def skipped_governance() -> dict:
    return ran_job(70, 1, conclusion="skipped")


def test_the_weekly_line_names_the_slowest_files_and_the_workers(repo, tmp_path):
    """REQ-051: brief #2437 answers 1 and 2 (the durations table and `-n 4` of the command)."""
    api = Api(tmp_path)
    pushed(api, [ran_job(70, 30)])
    got = line(report(repo, api), "full suite:")
    assert (
        "slowest: tests/kit/test_slow.py 40s, tests/kit/test_mid.py 20s "
        "(tests of 0.5 s or more);" in got
    ), got
    assert "workers: 4, balance 50%;" in got


def test_the_longest_shard_is_the_run(repo, tmp_path):
    """REQ-051: brief #2437 answer 5 (the longest `kit-suite` shard is the run's seconds)."""
    api = Api(tmp_path)
    shards = [shard(71, 200), shard(72, 480), shard(73, 300), shard(74, 250)]
    pushed(api, [skipped_governance(), *shards])
    got = line(report(repo, api), "full suite:")
    assert got.startswith("full suite: median 480s; budget_seconds 300; 1 runs;"), got
    assert "unknown: 0" in got


def test_a_shard_unread_makes_the_run_unknown(repo, tmp_path):
    """REQ-051: brief #2437 answer 5 (a run with a shard unread is `unknown`, never a guess)."""
    api = Api(tmp_path)
    shards = [shard(71, 200), shard(72, 480), shard(73, 300, conclusion=None), shard(74, 250)]
    pushed(api, [skipped_governance(), *shards])
    got = line(report(repo, api), "full suite:")
    assert got.startswith("full suite: median unknown;") and "; 0 runs;" in got, got
    assert got.endswith("unknown: 1"), got


def proposal() -> str:
    """The proposed workflow; once the owner applies it, the workflow itself (ADR-0505)."""
    proposed = ROOT / ".agk" / "workflow-proposals" / "governance.yml"
    path = proposed if proposed.exists() else ROOT / ".github" / "workflows" / "governance.yml"
    return path.read_text(encoding="utf-8")


def test_the_proposal_shards_the_push_run_only():
    """REQ-051: brief #2437 answer 4 (a `kit-suite` matrix of four on a push only)."""
    text = proposal()
    assert re.search(r"(?m)^on:\n(?:  .*\n)*  push:", text)
    job = text.split("\n  kit-suite:\n", 1)[1]
    assert re.search(r"(?m)^      fail-fast: false$", job)
    assert re.search(r"(?m)^        shard: \[1, 2, 3, 4\]$", job)
    assert "github.event_name == 'push'" in job.split("\n    steps:", 1)[0]
    step = job.split("      - name: Kit suite shard\n", 1)[1]
    assert "SHARD: ${{ matrix.shard }}" in step and "EVENT: ${{ github.event_name }}" in step
    assert 'run: AGK_SHARD="$SHARD/4" make -f agk.mk agk-test' in step
    assert "python -m pip install -r config/ci-tools.txt" in job
    own = text.split("\n  kit-suite:\n", 1)[0].split("      - name: Tests of the checks\n", 1)[1]
    condition = own.split("\n", 1)[0]
    assert "(github.event_name != 'push' || hashFiles('kit/agk-kit.mk') == '')" in condition


# --- the job `kit-suite`'s own pause and set-up steps (Q-2437-5, ADR-1015 decision 7) -------------

RUN = "${{ steps.kit.outputs.run == 'true' }}"


def kit_suite_steps() -> list[tuple[str, str]]:
    """(name or `uses` action, block) of each step of the job `kit-suite`, in order."""
    job = proposal().split("\n  kit-suite:\n", 1)[1].split("\n    steps:\n", 1)[1]
    job = re.split(r"\n  (?=\S)", job, maxsplit=1)[0]
    out = []
    for block in re.split(r"(?m)^      - ", job)[1:]:
        named = re.match(r"name: (.+)", block)
        uses = re.match(r"uses: (\S+)", block)
        out.append((named.group(1).strip() if named else uses.group(1).split("@")[0], block))
    return out


def condition_of(block: str) -> str:
    found = re.search(r"(?m)^        if: (.+)$", block)
    return found.group(1) if found else ""


def test_every_kit_suite_step_after_its_pause_step_runs_only_while_not_paused():
    """REQ-009, REQ-051: the pause rule (ADR-0196) covers the job `kit-suite`: before `Kit suite
    paused` only the checkout and Python; every later step runs only on its `run == 'true'`."""
    steps = kit_suite_steps()
    labels = [label for label, _ in steps]
    at = labels.index("Kit suite paused")
    assert labels[:at] == ["actions/checkout", "actions/setup-python"]
    assert labels[at + 1 :] == ["Kit suite tooling", "Kit suite shard"]
    assert "\n        id: kit\n" in steps[at][1]
    assert condition_of(steps[at][1]) == "${{ hashFiles('kit/agk-kit.mk') != '' }}"
    for label, block in steps[at + 1 :]:
        assert condition_of(block) == RUN, label


def test_the_kit_suite_tooling_installs_the_pin_file_and_nothing_else():
    """REQ-051 (brief #698, ADR-0328): the job's one `pip install` is the pin file, and the step
    fails by name when pytest or pytest-xdist is missing."""
    steps = dict(kit_suite_steps())
    whole = "".join(steps.values())
    installs = re.findall(r"pip install ([^\n|]+)", whole)
    assert [i.strip() for i in installs] == ["-r config/ci-tools.txt"]
    tooling = steps["Kit suite tooling"]
    assert "pytest could not be installed\"; exit 1;" in tooling
    assert "pytest-xdist could not be installed\"; exit 1;" in tooling
    assert 'python -c "import xdist"' in tooling


def kit_paused_script() -> str:
    block = dict(kit_suite_steps())["Kit suite paused"]
    script = block.split("run: |\n", 1)[1]
    text = "\n".join(line[10:] for line in script.splitlines())
    doctor = ROOT / "scripts" / "agk" / "doctor.py"
    return text.replace("python3 scripts/agk/doctor.py", f'"{sys.executable}" "{doctor}"')


def run_kit_paused(root: Path, toml: str, tmp_path: Path):
    (root / "agk.toml").write_text(toml, encoding="utf-8")
    for args in (["add", "-A"], ["commit", "-q", "--allow-empty", "-m", "state"]):
        subprocess.run(["git", *args], cwd=root, check=True)  # nosec B603 B607 - fixed list
    out = tmp_path / "out"
    out.write_text("", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k not in ("GITHUB_BASE_REF", "AGK_BASE", "CI")}
    env["GITHUB_OUTPUT"] = str(out)
    proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["bash", "-e", "-c", kit_paused_script()],
        cwd=root,
        capture_output=True,
        text=True,
        env=env,
    )
    return proc, out.read_text(encoding="utf-8")


def test_the_kit_suite_pause_step_reads_the_pushed_commit(tmp_path):
    """REQ-009 (ADR-0196): unpaused it writes `run=true`; paused it prints the one line and writes
    `run=false`; a value that is not a boolean fails the job and never skips the shard."""
    root = tmp_path / "proj"
    root.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root, check=True)  # nosec B603 B607 - fixed list
    config = {"user.email": "t@example.invalid", "user.name": "t", "commit.gpgsign": "false"}
    for key, value in config.items():
        subprocess.run(["git", "config", key, value], cwd=root, check=True)  # nosec B603 B607 - fixed
    base = 'version = "0.59.0"\ndefault_branch = "main"\n'
    proc, out = run_kit_paused(root, base, tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "run=true" in out and "agk paused" not in proc.stdout
    proc, out = run_kit_paused(root, base + "paused = true\n", tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == "agk paused\n" and "run=false" in out
    proc, out = run_kit_paused(root, base + 'paused = "yes"\n', tmp_path)
    assert proc.returncode != 0 and "run=" not in out
    assert "setting: paused in agk.toml" in proc.stdout and "yes" not in proc.stdout


# --- an inner run is never a shard, and the shards have the history (brief #2600, ADR-1057) ---------


def test_the_selection_helpers_inner_run_is_whole_under_a_caller_shard(tmp_path, monkeypatch):
    """REQ-051: brief #2600 answers 1 and 5 (the helper drops the caller's `AGK_SHARD`)."""
    import test_kit_suite_selection as selection

    outside = tmp_path / "outside"
    outside.mkdir()
    root = selection.kit_tree(tmp_path, selection.toml(outside), change={"src/core.py": "x\n"})
    monkeypatch.setenv("AGK_SHARD", "1/4")
    proc = selection.run(root, outside, "pull_request")
    out = proc.stdout + proc.stderr
    assert proc.returncode == 0, out
    assert "tests: shard" not in out, out
    assert selection.is_full(selection.ran(outside)), out


def test_the_worker_helpers_inner_run_is_whole_under_a_caller_shard(tmp_path, monkeypatch):
    """REQ-051: brief #2600 answers 1 and 5 (the helper drops the caller's `AGK_SHARD`)."""
    import test_kit_suite_workers as workers

    monkeypatch.setenv("AGK_SHARD", "1/4")
    proc = workers.run_suite(tmp_path, "workers = 1\n", xdist=True)
    out = proc.stdout + proc.stderr
    assert "tests: shard" not in out, out
    assert workers.counts(proc.stdout) == {"failed": 1, "passed": 2, "skipped": 1}, out


def checkout_of(job: str) -> str:
    """The `actions/checkout` step of one job, up to the next step."""
    block = job.split("uses: actions/checkout@", 1)[1]
    return re.split(r"(?m)^      - ", block, maxsplit=1)[0]


def test_the_kit_suite_checkout_has_the_full_history():
    """REQ-051: brief #2600 answers 1 and 5 (`fetch-depth: 0`, as the job `governance` has)."""
    job = proposal().split("\n  kit-suite:\n", 1)[1]
    job = re.split(r"\n  (?=\S)", job, maxsplit=1)[0]
    assert re.search(r"(?m)^          fetch-depth: 0$", checkout_of(job)), checkout_of(job)


# The class stays closed (brief #2600 answer 6). A run of `agk-test` that is a project's, with no
# `kit/agk-kit.mk` in its tree, reads no `AGK_SHARD` (agk.mk includes the kit's file only when it is
# there); each such run is named here with its reason.
NO_KIT_MAKEFILE = {
    "tests/kit/test_agk_mk.py::test_ac1_agk_test_without_the_kit_tests_says_so_and_succeeds": (
        "a project tree (with_tests=False): no kit/agk-kit.mk, so no shard is read"
    ),
    "tests/kit/test_agk_mk.py::"
    "test_ac1_agk_test_with_only_a_kept_leftover_of_the_kit_tests_is_still_a_notice": (
        "a project tree (with_tests=False): no kit/agk-kit.mk, so no shard is read"
    ),
    "tests/kit_dev/conftest.py::kit_suite": (
        "a copy of the shared lean install: no kit/agk-kit.mk, so no shard is read"
    ),
    "tests/kit_dev/test_end_to_end.py::"
    "test_ac1_the_lean_install_has_no_kit_tests_and_marks_the_scripts": (
        "the lean install: no kit/agk-kit.mk, so no shard is read"
    ),
}


def words(items: list[ast.expr]) -> list[str]:
    return [e.value for e in items if isinstance(e, ast.Constant) and isinstance(e.value, str)]


def runs_agk_test(function: ast.AST) -> bool:
    """A subprocess argument list (or call) that runs `agk.mk`'s `agk-test`, not as a dry run."""
    for node in ast.walk(function):
        items = node.elts if isinstance(node, (ast.List, ast.Tuple)) else None
        items = node.args if isinstance(node, ast.Call) else items
        got = words(items or [])
        if "agk.mk" in got and "agk-test" in got and "-n" not in got:
            return True
    return False


def drops_shard(function: ast.AST) -> bool:
    """`AGK_SHARD` in a list of names (the drop list) of the function itself."""
    for node in ast.walk(function):
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)) and "AGK_SHARD" in words(node.elts):
            return True
    return False


def kit_test_runs() -> dict[str, bool]:
    """`<file>::<function>` of every kit test function that runs `agk-test`, and its drop."""
    found = {}
    for folder in ("tests/kit", "tests/kit_dev"):
        for path in sorted((ROOT / folder).rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            if "agk-test" not in text:
                continue
            rel = path.relative_to(ROOT).as_posix()
            for node in ast.walk(ast.parse(text)):
                if isinstance(node, ast.FunctionDef) and runs_agk_test(node):
                    found[f"{rel}::{node.name}"] = drops_shard(node)
    return found


def test_every_kit_test_run_of_agk_test_drops_the_callers_shard():
    """REQ-051: brief #2600 answer 6 (every helper that starts `agk-test` drops `AGK_SHARD`)."""
    found = kit_test_runs()
    for known in (
        "tests/kit/test_kit_suite_selection.py::run",
        "tests/kit/test_kit_suite_workers.py::run_suite",
        "tests/kit/test_kit_suite_shards.py::make_test",
    ):
        assert known in found, sorted(found)  # the reader still sees the helpers it guards
    assert set(NO_KIT_MAKEFILE) <= set(found), sorted(set(NO_KIT_MAKEFILE) - set(found))
    missing = [name for name, drops in found.items() if not drops and name not in NO_KIT_MAKEFILE]
    assert missing == [], f"keeps the caller's AGK_SHARD (brief #2600): {missing}"


def workflow_texts() -> dict[str, str]:
    """Each workflow by file name; a proposal on the branch stands for its workflow (ADR-0505)."""
    workflows = ROOT / ".github" / "workflows"
    texts = {p.name: p.read_text(encoding="utf-8") for p in workflows.glob("*.yml")}
    proposals = ROOT / ".agk" / "workflow-proposals"
    if proposals.is_dir():
        texts.update({p.name: p.read_text(encoding="utf-8") for p in proposals.glob("*.yml")})
    return texts


def jobs_of(text: str) -> dict[str, str]:
    body = text.split("\njobs:\n", 1)[1]
    parts = re.split(r"(?m)^  (?=[A-Za-z0-9_-]+:\s*$)", body)
    return {p.split(":", 1)[0]: p for p in parts[1:]}


def test_every_workflow_job_that_runs_the_kit_tests_has_the_full_history():
    """REQ-051: brief #2600 answer 6 (a job running `agk-test` checks out with `fetch-depth: 0`)."""
    seen, shallow = [], []
    for name, text in sorted(workflow_texts().items()):
        for job, block in jobs_of(text).items() if "\njobs:\n" in text else []:
            if not re.search(r"make -f agk\.mk agk-test\b", block):
                continue
            seen.append(f"{name}:{job}")
            if not re.search(r"(?m)^          fetch-depth: 0$", checkout_of(block)):
                shallow.append(f"{name}:{job}")
    assert {"governance.yml:governance", "governance.yml:kit-suite"} <= set(seen), seen
    assert shallow == [], f"a shallow checkout runs the kit's tests (brief #2600): {shallow}"
