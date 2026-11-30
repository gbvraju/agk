"""A kit test's project takes its locks in its own folder (brief #2233, ADR-0921).

`Repo.run` in `tests/kit/conftest.py` gives the script it starts a temp folder of the test's own
(`TMPDIR`, `TEMP`, `TMP`) and drops `AGK_LOCK_TOKEN` and `AGK_LOCK_NAME`, so a `prepush.py` that a
test starts never waits for the `heavy` lock that the outer prepush holds while it runs the test
(found bug #2231). A test that sets one of these itself, with `monkeypatch.setenv` or as a keyword
of `run`, keeps its own value.

The guard runs every test file that starts `prepush.py` (found by name, as #2231's search did) with
a `heavy` lock held by a probe in the host's temp folder and a limit per file (two files at a time),
and fails naming any file that waits.
"""

from __future__ import annotations

import os
import re
import signal
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "agk"
ROOT = SCRIPTS.parents[1]
LIMIT = 60
AT_ONCE = 2
STARTS_PREPUSH = re.compile(r"[\"']prepush\.py[\"']")
LOCK_VARS = ("AGK_LOCK_TOKEN", "AGK_LOCK_NAME")


def prepush_files() -> list[Path]:
    found = []
    for folder in ("tests/kit", "tests/kit_dev"):
        for path in sorted((ROOT / folder).glob("test_*.py")):
            if path.name == Path(__file__).name:
                continue
            if STARTS_PREPUSH.search(path.read_text(encoding="utf-8")):
                found.append(path)
    return found


def host_env(repo) -> dict:
    """The host's values that the conftest captured at import."""
    return type(repo).env.__globals__["HOST_ENV"]  # its own module: two conftest files share a name


def test_req053_a_script_gets_a_temp_folder_of_the_tests_own(repo, tmp_path, monkeypatch):
    """REQ-053: brief #2233 answer 1 (the test's temp folder, no lock token or name)."""
    for name, value in (("AGK_LOCK_TOKEN", "0" * 32), ("AGK_LOCK_NAME", "heavy")):
        monkeypatch.setenv(name, value)  # as the outer prepush's lock.py gives them
        monkeypatch.setitem(host_env(repo), name, value)
    env = repo.env({})
    temp = Path(env["TMPDIR"])
    assert temp.is_dir()
    assert temp.resolve().is_relative_to(tmp_path.parent.resolve())
    assert not temp.resolve().is_relative_to(repo.root.resolve()), "outside the work tree"
    assert env["TEMP"] == env["TMP"] == env["TMPDIR"]
    assert not any(name in env for name in LOCK_VARS)


def test_req053_a_tests_own_value_is_kept(repo, tmp_path, monkeypatch):
    """REQ-053: brief #2233 answer 4 (a test that sets the folder or the lock keeps it)."""
    mine = tmp_path.parent / f"{tmp_path.name}-mine"
    monkeypatch.setenv("TMPDIR", str(mine))
    monkeypatch.setenv("AGK_LOCK_TOKEN", "1" * 32)
    env = repo.env({"AGK_LOCK_NAME": "heavy"})
    assert env["TMPDIR"] == str(mine)
    assert env["AGK_LOCK_TOKEN"] == "1" * 32
    assert env["AGK_LOCK_NAME"] == "heavy"


def hold_heavy(host_temp: Path, cwd: Path) -> subprocess.Popen:
    env = {k: v for k, v in os.environ.items() if k not in LOCK_VARS}
    env.update(TMPDIR=str(host_temp), TEMP=str(host_temp), TMP=str(host_temp))
    probe = subprocess.Popen(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(SCRIPTS / "lock.py"), "run", "--name", "heavy", "--session", "probe"]
        + ["--", sys.executable, "-c", "import time; time.sleep(3600)"],
        cwd=cwd,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    held = host_temp / "agk-lock-heavy" / "owner.json"
    deadline = time.monotonic() + 30
    while not held.exists() and time.monotonic() < deadline:
        time.sleep(0.1)
    if not held.exists():
        stop(probe)
        pytest.fail("the probe could not take the heavy lock")
    return probe


def stop(proc: subprocess.Popen) -> None:
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    proc.wait()


def start_file(path: Path, host_temp: Path) -> subprocess.Popen:
    env = {k: v for k, v in os.environ.items() if k not in LOCK_VARS}
    env.update(TMPDIR=str(host_temp), TEMP=str(host_temp), TMP=str(host_temp), AGK_KIT_TESTS="1")
    return subprocess.Popen(  # nosec B603 - fixed argument list, no shell
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "no:xdist"]
        + ["-c", str(ROOT / "tests/kit/pytest.ini"), str(path)],
        cwd=ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def waiting_files(files: list[Path], host_temp: Path) -> list[str]:
    """The files still running at the limit, each timed from its own start, two at a time."""
    queue, running, waiting = list(files), {}, []
    try:
        while queue or running:
            while queue and len(running) < AT_ONCE:
                path = queue.pop(0)
                running[path] = (start_file(path, host_temp), time.monotonic())
            for path, (proc, started) in list(running.items()):
                if proc.poll() is not None:
                    del running[path]
                elif time.monotonic() - started > LIMIT:
                    stop(proc)
                    del running[path]
                    waiting.append(path.relative_to(ROOT).as_posix())
            time.sleep(0.2)
    finally:
        for proc, _ in running.values():
            stop(proc)
    return sorted(waiting)


@pytest.mark.skipif(os.name == "nt", reason="the probe's process group is POSIX")
def test_req053_no_prepush_test_waits_on_the_hosts_heavy_lock(tmp_path):
    """REQ-053: brief #2233 answers 5 and 6 (each file under a held lock, within the limit)."""
    files = prepush_files()
    assert files, "no test file starts prepush.py"
    host_temp = tmp_path / "host-temp"
    host_temp.mkdir()
    probe = hold_heavy(host_temp, tmp_path)
    try:
        waiting = waiting_files(files, host_temp)
    finally:
        stop(probe)
    assert waiting == [], f"waits on the host's heavy lock (limit {LIMIT} s): {', '.join(waiting)}"
