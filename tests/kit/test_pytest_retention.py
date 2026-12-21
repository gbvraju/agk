"""A run of the kit's tests leaves no temporary folder behind for a test that passed (brief #2568, ADR-1045).

REQ-062. The kit's pytest settings keep only the newest run's folders, and only those of failed tests, so one
run cannot fill a small temporary folder for the next. The last test keeps the class closed: every command of
`agk.toml` that runs the kit's tests reads those settings. Invented data only, no network.
"""

from __future__ import annotations

import configparser
import os
import re
import subprocess  # nosec B404 - fixed argument list only, no shell
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INI = ROOT / "tests" / "kit" / "pytest.ini"
SETTINGS = "-c tests/kit/pytest.ini"
RUN = re.compile(r"-m\s+pytest\b(?!\s+--version)")
SCRATCH = (
    "def test_passes(tmp_path):\n"
    "    (tmp_path / 'note.txt').write_text('example.com', encoding='utf-8')\n"
    "\n"
    "\n"
    "def test_fails(tmp_path):\n"
    "    (tmp_path / 'note.txt').write_text('example.com', encoding='utf-8')\n"
    "    assert False\n"
)


def test_the_settings_keep_only_failed_folders_of_one_run():
    """REQ-062: brief #2568, answers 1 and 5: both retention options, read from the kit's pytest settings."""
    parser = configparser.ConfigParser()
    parser.read(INI, encoding="utf-8")
    assert parser.get("pytest", "tmp_path_retention_policy", fallback=None) == "failed"
    assert parser.get("pytest", "tmp_path_retention_count", fallback=None) == "1"


def test_a_run_removes_a_passing_folder_and_keeps_a_failing_one(tmp_path):
    """REQ-062: brief #2568, answers 1, 2 and 5: a two-test run under the kit's settings."""
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    (scratch / "test_scratch.py").write_text(SCRATCH, encoding="utf-8")
    base = tmp_path / "base"
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
    done = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, "-m", "pytest", "-c", str(INI), "-q", "-p", "no:cacheprovider", "-p", "no:xdist",
         f"--basetemp={base}", str(scratch / "test_scratch.py")],
        cwd=scratch, env=env, capture_output=True, text=True, timeout=120, check=False,
    )
    assert done.returncode == 1, done.stdout + done.stderr
    assert "1 failed, 1 passed" in done.stdout, done.stdout
    assert not (base / "test_passes0").exists()
    assert (base / "test_fails0" / "note.txt").is_file()


def commands(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from commands(item)
    elif isinstance(value, list):
        for item in value:
            yield from commands(item)


def test_every_kit_test_command_reads_the_kit_settings():
    """REQ-062: brief #2568, answer 6: no command of agk.toml runs the kit's tests without its settings."""
    with (ROOT / "agk.toml").open("rb") as handle:
        config = tomllib.load(handle)
    runs = []
    for text in commands(config):
        for part in re.split(r";|&&|\|\|", text):
            if RUN.search(part):
                runs.append(part.strip())
    assert len(runs) >= 4, runs
    missing = [part for part in runs if SETTINGS not in part]
    assert not missing, f"runs the kit's tests without `{SETTINGS}`: {missing}"
