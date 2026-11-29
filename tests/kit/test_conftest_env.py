"""REQ-062: the kit test process forgets the runner's base and make variables (brief #2197, ADR-0912).

`tests/kit/conftest.py` pops them at collection, so a test never reads the runner's base ref or
jobserver flags. Each harness runs in a child python with the variables set before the conftest is
imported; no network, invented data only.
"""

from __future__ import annotations

import json
import os
import subprocess  # nosec B404 - fixed argument lists, no shell
import sys
from pathlib import Path

import pytest

import common

CONFTEST = Path(__file__).resolve().parent / "conftest.py"
SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "agk"
RUNNER = {
    "AGK_BASE": "0" * 40,
    "GITHUB_BASE_REF": "main",
    "CI": "true",
    "MAKEFLAGS": "w",
    "MAKELEVEL": "1",
    "MFLAGS": "-w",
    "GITHUB_ACTIONS": "true",
}
HARNESS = """
import importlib.util, json, os, subprocess, sys
sys.path.insert(0, {scripts!r})
spec = importlib.util.spec_from_file_location("kit_conftest", {conftest!r})
spec.loader.exec_module(importlib.util.module_from_spec(spec))
import common
left = sorted(k for k in {names!r} if k in os.environ)
try:
    base = common.resolve_base(__import__("pathlib").Path({root!r}))
except common.CheckError as exc:
    base = "error: " + str(exc)
make = subprocess.run(["make", "-n"], cwd={root!r}, capture_output=True, text=True)
print(json.dumps({{"left": left, "base": base, "make": make.stdout}}))
"""


def _run_with_runner_env(root: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if k not in RUNNER}
    env.update(RUNNER)
    env["AGK_KIT_TESTS"] = "1"
    code = HARNESS.format(
        scripts=str(SCRIPTS), conftest=str(CONFTEST), names=list(RUNNER), root=str(root)
    )
    proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, "-c", code], capture_output=True, text=True, env=env
    )
    assert proc.returncode == 0, proc.stderr[-600:]
    return json.loads(proc.stdout)


@pytest.fixture
def tmp_repo(repo):
    repo.commit({"Makefile": "all:\n\t@echo built\n"}, "start")
    return repo


def test_the_runner_variables_are_gone_after_collection(tmp_repo):
    assert _run_with_runner_env(tmp_repo.root)["left"] == []


def test_resolve_base_gives_the_default_branch_with_the_runner_variables_set(tmp_repo):
    head = tmp_repo.git("rev-parse", "main").strip()
    assert _run_with_runner_env(tmp_repo.root)["base"] == head


def test_make_n_prints_no_directory_lines_with_the_runner_variables_set(tmp_repo):
    out = _run_with_runner_env(tmp_repo.root)["make"]
    assert "Entering directory" not in out and "echo built" in out


def test_a_test_of_the_ci_reading_sets_the_variable_itself(tmp_repo, monkeypatch):
    head = tmp_repo.git("rev-parse", "main").strip()
    assert "AGK_BASE" not in os.environ
    monkeypatch.setenv("AGK_BASE", head)
    assert common.resolve_base(tmp_repo.root) == head
    monkeypatch.setenv("AGK_BASE", "0" * 40)
    with pytest.raises(common.CheckError):
        common.resolve_base(tmp_repo.root)


def test_github_actions_is_still_popped():
    assert "GITHUB_ACTIONS" not in os.environ
