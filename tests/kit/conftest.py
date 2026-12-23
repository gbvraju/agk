"""Fixtures: tiny git repositories built in tmp_path, and a runner for the check scripts."""

from __future__ import annotations

import os
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))

# Kit tests are collected only when run through agk.mk (agk-test sets AGK_KIT_TESTS=1), so a
# project's own `pytest .` never collects them.
if os.environ.get("AGK_KIT_TESTS") != "1":
    collect_ignore_glob = ["*"]
else:
    # A commit starts git's automatic maintenance, in the background on the runner's git, and
    # it writes under .git while a test lists the tree (brief #914). Off for every git here.
    _GIT_COUNT = int(os.environ.get("GIT_CONFIG_COUNT", "0"))
    for _n, (_key, _value) in enumerate((("maintenance.auto", "false"), ("gc.auto", "0"))):
        os.environ[f"GIT_CONFIG_KEY_{_GIT_COUNT + _n}"] = _key
        os.environ[f"GIT_CONFIG_VALUE_{_GIT_COUNT + _n}"] = _value
    os.environ["GIT_CONFIG_COUNT"] = str(_GIT_COUNT + 2)
    # The runner's GITHUB_ACTIONS turns on each script's exit record of its GitHub calls (brief
    # #1877, ADR-0776), which would ask `rate_limit` of a test's `gh` double and add a line to its
    # output. A test of the record, or of the merge queue, sets it itself.
    os.environ.pop("GITHUB_ACTIONS", None)
    # The runner's base and make variables (brief #2197, ADR-0912): a test that reads the runner's
    # base ref or jobserver flags passes on the builder's machine and fails only in CI. A test of a
    # CI reading sets the variable itself with monkeypatch.setenv. The kit-suite job's AGK_SHARD too
    # (brief #2605, ADR-1057): a test's own `make agk-test` would run one shard of its fixture.
    for _name in (
        "AGK_BASE",
        "GITHUB_BASE_REF",
        "CI",
        "MAKEFLAGS",
        "MAKELEVEL",
        "MFLAGS",
        "AGK_SHARD",
    ):
        os.environ.pop(_name, None)
    # The machine's WSL side, process table and git line ends (brief #2554, ADR-1040), here and in
    # every Python child; a test that needs one sets it itself.
    sys.path.append(str(Path(__file__).resolve().parent))
    import machine_pin

    machine_pin.pin_process()

    @pytest.fixture(autouse=True)
    def pinned_machine() -> None:  # a test file's fixture of this name would replace it
        machine_pin.fresh()


# The host's temp folder and lock variables, read before any test runs (brief #2233, ADR-0921). A
# script that `Repo.run` starts takes its locks in a temp folder of the test's own, so a prepush
# inside a test never waits for the heavy lock that the outer prepush holds (found bug #2231). A
# test that sets one of these itself (monkeypatch.setenv or a keyword of `run`) keeps its value.
TEMP_VARS = ("TMPDIR", "TEMP", "TMP")
LOCK_VARS = ("AGK_LOCK_TOKEN", "AGK_LOCK_NAME")
HOST_ENV = {name: os.environ.get(name) for name in TEMP_VARS + LOCK_VARS}


PROTECTED = "constitution/\nconfig/\n.claude/\n.github/\ndocs/requirements.md\n"


class Repo:
    def __init__(self, root: Path) -> None:
        self.root = root

    def git(self, *args: str) -> str:
        proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
            ["git", *args], cwd=self.root, capture_output=True, text=True, check=True
        )
        return proc.stdout

    def write(self, rel: str, text: str) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit(self, files: dict[str, str | None], msg: str = "change") -> None:
        for rel, text in files.items():
            if text is None:
                (self.root / rel).unlink()
            else:
                self.write(rel, text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", msg)

    def branch(self, name: str = "feature") -> None:
        self.git("checkout", "-q", "-b", name)

    def env(self, env: dict[str, str]) -> dict[str, str]:
        full_env = {
            k: v for k, v in os.environ.items() if k not in ("GITHUB_BASE_REF", "AGK_BASE", "CI")
        }
        for name in LOCK_VARS:
            if full_env.get(name) == HOST_ENV[name]:
                full_env.pop(name, None)
        if all(full_env.get(name) == HOST_ENV[name] for name in TEMP_VARS):
            # Beside the work tree, not in it, so the tree stays clean.
            temp = self.root.parent / f"{self.root.name}.locks"
            temp.mkdir(parents=True, exist_ok=True)
            full_env.update(dict.fromkeys(TEMP_VARS, str(temp)))
        full_env.update(env)
        return full_env

    def run(self, script: str, *args: str, stdin: str | None = None, **env: str):
        full_env = self.env(env)
        return subprocess.run(  # nosec B603 - fixed argument list, no shell
            [sys.executable, str(SCRIPTS / script), *args],
            cwd=self.root,
            input=stdin,
            capture_output=True,
            text=True,
            env=full_env,
        )


@pytest.fixture
def repo(tmp_path: Path) -> Repo:
    r = Repo(tmp_path)
    r.git("init", "-q", "-b", "main")
    r.git("config", "user.email", "t@example.invalid")
    r.git("config", "user.name", "t")
    r.git("config", "commit.gpgsign", "false")
    return r


# The clock a test sees (brief #1680), opt-in: a module asks for it with
# `pytestmark = pytest.mark.usefixtures("clock")`. The session tests run session.py as a child
# process, so the clock is pinned through the sitecustomize of `machine_pin.py` (brief #2554),
# which reads AGK_TEST_NOW; the script itself is unchanged.


class Clock:
    def set(self, instant: datetime) -> None:
        os.environ["AGK_TEST_NOW"] = instant.astimezone(UTC).isoformat()


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    monkeypatch.setenv("AGK_TEST_NOW", "")
    pinned = Clock()
    pinned.set(datetime.now(UTC))
    return pinned
