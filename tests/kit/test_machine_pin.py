"""Every kit test runs on a pinned machine (brief #2554, ADR-1040, found-bug #2553).

REQ-062. No WSL side, an empty process table and no line-end conversion, in the test process and in
every Python child it starts, unless the test sets them itself. Invented data only, no network. The
last tests keep the class closed: a new reader of the machine in `scripts/agk/`, or a test that
drops the child pin, is named here.
"""

from __future__ import annotations

import ast
import json
import os
import re
import stat
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import machine_pin
import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts" / "agk"
READ = (
    "import json, sys\n"
    "from pathlib import Path\n"
    "sys.path.insert(0, sys.argv[1])\n"
    "import autopilot, doctor, launch\n"
    "print(json.dumps([launch.supervisor_side(), autopilot.inside_wsl(), doctor.inside_wsl(),\n"
    "    launch.live_conductors(Path(sys.argv[2])), launch.command_lines(),\n"
    "    launch.process_table()]))\n"
)
PINNED = [None, False, False, [], [], {}]


def child(code: str, *args: str, **env: str) -> str:
    done = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, "-c", code, *args],
        capture_output=True, text=True, encoding="utf-8", env={**os.environ, **env},
    )  # fmt: skip
    assert done.returncode == 0, done.stderr
    return done.stdout


def git(root: Path, *args: str, **env: str) -> str:
    return subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *args], cwd=root, capture_output=True, text=True, env={**os.environ, **env}
    ).stdout.strip()


@pytest.fixture
def live_conductor(tmp_path, monkeypatch):
    """A machine whose `ps` lists a live `claude --agent conductor`. A double of `ps`, not a real
    process of that name: the owner's own supervisor would see one and start nothing meanwhile."""
    if sys.platform == "win32":
        pytest.skip("the double is a shell script")
    double = tmp_path / "bin" / "ps"
    double.parent.mkdir()
    double.write_text("#!/bin/sh\necho '4242 1 claude --agent conductor'\n", encoding="utf-8")
    double.chmod(double.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", os.pathsep.join([str(double.parent), os.environ["PATH"]]))
    listed = subprocess.run(["ps", "-A"], capture_output=True, text=True)  # nosec B603 B607 - fixed
    assert "--agent conductor" in listed.stdout


# --- the side, the process table ---------------------------------------------------------------


def test_the_machine_has_no_side_and_no_process_in_process(tmp_path, live_conductor):
    """REQ-062: answer 1 (a, b): the readers of the test process answer the pinned machine."""
    import autopilot
    import doctor
    import launch

    assert "WSL_DISTRO_NAME" not in os.environ and "WSL_INTEROP" not in os.environ
    assert launch.supervisor_side() is None
    assert not autopilot.inside_wsl() and not doctor.inside_wsl()
    assert launch.live_conductors(tmp_path) == []
    assert launch.command_lines() == [] and launch.process_table() == {}


def test_a_python_child_reads_the_same_machine(tmp_path, live_conductor):
    """REQ-062: answer 1 (a child that imports the readers, as `conductor.py sweep` does)."""
    assert json.loads(child(READ, str(SCRIPTS), str(tmp_path))) == PINNED


def test_the_pin_clears_a_side_the_machine_gives(tmp_path):
    """REQ-062: answer 1 (a): a machine with `WSL_DISTRO_NAME`, pinned afresh, and its child."""
    code = (
        "import os, subprocess, sys\n"
        "sys.path.insert(0, sys.argv[3])\n"
        "import machine_pin\n"
        "machine_pin.pin_process()\n"
        "assert 'WSL_DISTRO_NAME' not in os.environ and 'WSL_INTEROP' not in os.environ\n"
        "assert 'AGK_LEASE_SESSION' not in os.environ\n"
        "for one in (exec, lambda code: subprocess.run([sys.executable, '-c', code,\n"
        "        *sys.argv[1:]], check=True)):\n"
        f"    one({READ!r}); sys.stdout.flush()\n"
    )
    machine = {
        "WSL_DISTRO_NAME": "Ubuntu-example",
        "WSL_INTEROP": "/run/example",
        "AGK_LEASE_SESSION": "ab" * 8,
        "PYTHONPATH": "",
    }
    out = child(code, str(SCRIPTS), str(tmp_path), str(ROOT / "tests" / "kit"), **machine)
    assert [json.loads(line) for line in out.splitlines()] == [PINNED, PINNED]


def test_the_pin_clears_the_role_of_the_job_that_runs_the_tests():
    """REQ-062: brief #2563, answers 1 and 5: a builder job's role, pinned afresh, and its child."""
    read = "import os; print([n for n in ('AGK_AGENT', 'AGK_ROLE') if n in os.environ])"
    code = (
        "import subprocess, sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "import machine_pin\n"
        "machine_pin.pin_process()\n"
        f"exec({read!r}); sys.stdout.flush()\n"
        f"subprocess.run([sys.executable, '-c', {read!r}], check=True)\n"
    )
    job = {"AGK_AGENT": "builder", "AGK_ROLE": "builder", "PYTHONPATH": ""}
    out = child(code, str(ROOT / "tests" / "kit"), **job)
    assert out.splitlines() == ["[]", "[]"]


def test_a_test_sets_its_own_side_and_processes(tmp_path, monkeypatch):
    """REQ-062: answer 1: a value the test sets wins, and its own `run` reaches the real reader."""
    import doctor
    import launch

    def run(words, **_):
        text = "7 1 claude --agent conductor\n" if "args" in words[-1] else "7 1 00:00:03\n"
        return subprocess.CompletedProcess(words, 0, text, "")

    assert launch.command_lines(run=run, platform="linux") == [(7, 1, "claude --agent conductor")]
    assert launch.command_lines(run, "linux") == [(7, 1, "claude --agent conductor")]
    assert launch.process_table(run=run, platform="linux") == {7: (1, 3)}
    kernel = tmp_path / "version"
    kernel.write_text("Linux version 6.6.0-microsoft-standard-WSL2\n", encoding="utf-8")
    monkeypatch.setattr(doctor, "PROC_VERSION", kernel)
    assert doctor.inside_wsl()
    monkeypatch.setenv("WSL_DISTRO_NAME", "Ubuntu-example")
    assert launch.supervisor_side(platform="linux") == "wsl"
    assert launch.supervisor_side(platform="win32") == "windows"


def test_a_windows_host_has_no_side_unless_the_test_names_one():
    """REQ-062: answer 7 (Windows): only a call that names no platform is answered as Linux."""
    asked = []

    def real(env=None, platform=None, version=None):
        asked.append(platform)

    here = sys.platform
    pinned = machine_pin.without_host_side(real, here)
    pinned()
    pinned({}, "win32")
    pinned(platform="darwin")
    assert asked == ["linux", "win32", "darwin"]


def test_the_shared_folder_is_read_afresh_in_each_test():
    """REQ-062: answer 1 (a): `launch.SHARED` is emptied before a test."""
    import launch

    launch.SHARED["wsl"] = Path("/example")
    machine_pin.fresh()
    assert launch.SHARED == {}


# --- line ends ---------------------------------------------------------------------------------


def test_git_converts_no_line_end_unless_the_repository_says_so(tmp_path):
    """REQ-062: answer 3: `false` in a new repository; a repository or `-c` value still wins."""
    git(tmp_path, "init", "-q")
    assert git(tmp_path, "config", "core.autocrlf") == "false"
    assert git(tmp_path, "-c", "core.autocrlf=input", "config", "core.autocrlf") == "input"
    git(tmp_path, "config", "core.autocrlf", "true")
    assert git(tmp_path, "config", "core.autocrlf") == "true"


@pytest.mark.parametrize("named", [True, False])
def test_the_owners_global_git_file_is_still_read(tmp_path, named):
    """REQ-062: answer 3: the file git would have read is included, then line ends are pinned; a
    missing one is ignored."""
    home = tmp_path / "ho me"
    (home / ".config" / "git").mkdir(parents=True)
    text = "[core]\n\tautocrlf = true\n[example]\n\tname = {}\n"
    (home / ".gitconfig").write_text(text.format("home"), encoding="utf-8")
    own = tmp_path / "own file"
    own.write_text(text.format("own"), encoding="utf-8")
    env = {"HOME": str(home)} | ({"GIT_CONFIG_GLOBAL": str(own)} if named else {})
    file = tmp_path / "pinned"
    file.write_text(machine_pin.global_git(env), encoding="utf-8")
    read = {"HOME": str(home), "GIT_CONFIG_GLOBAL": str(file)}
    assert git(tmp_path, "config", "core.autocrlf", **read) == "false"
    assert git(tmp_path, "config", "example.name", **read) == ("own" if named else "home")
    for gone in (own, home / ".gitconfig"):
        gone.unlink()
    assert git(tmp_path, "config", "core.autocrlf", **read) == "false"


# --- the clock shares the one sitecustomize ----------------------------------------------------


def test_the_clock_still_pins_a_child_beside_the_machine(tmp_path, clock):
    """REQ-062: answer 2: one sitecustomize holds both pins."""
    at = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
    clock.set(at)
    code = "from datetime import UTC, datetime; print(datetime.now(UTC).isoformat())"
    assert child(code).strip() == at.isoformat()
    assert json.loads(child(READ, str(SCRIPTS), str(tmp_path))) == PINNED


def test_the_clock_is_inert_until_a_test_asks():
    """REQ-062: answer 2."""
    assert "AGK_TEST_NOW" not in os.environ
    assert abs(float(child("import datetime as d; print(d.datetime.now().timestamp())"))
               - time.time()) < 60  # fmt: skip


# --- no call with nothing to read (answer 5) ---------------------------------------------------


@pytest.mark.parametrize("side", ["wsl", "windows"])
def test_a_side_without_a_primary_makes_no_git_or_windows_call(tmp_path, monkeypatch, side):
    """REQ-062: answer 5: `primary` is read before the remote and the shared folder."""
    import launch

    def never(*_args, **_kw):
        raise AssertionError("a call with nothing to read")

    (tmp_path / "agk.toml").write_text("[autopilot]\nadapter_wsl = 'example'\n", encoding="utf-8")
    monkeypatch.setattr(launch, "supervisor_side", lambda *a, **k: side)
    monkeypatch.setattr(launch, "origin_repo", never)
    monkeypatch.setattr(launch, "shared_folder", never)
    assert launch.other_side_jobs(tmp_path) == []
    assert launch.other_side_spend(tmp_path, datetime.now(UTC).date()) is None


# --- the class stays closed (answer 10) --------------------------------------------------------

MACHINE = re.compile(r"/proc/version|WSL_DISTRO_NAME|WSL_INTEROP|Win32_Process|\bps +-")
# `<script>:<top-level name>`: each reader of the machine, and why a kit test never reads the host.
PINNED_READERS = {
    "launch.py:PROC_VERSION",  # pointed at a plain kernel text
    "autopilot.py:PROC_VERSION",
    "doctor.py:PROC_VERSION",
    "launch.py:command_lines",  # an empty table
    "launch.py:process_table",
    "launch.py:WINDOWS_TABLE",  # the words process_table runs
    "launch.py:WINDOWS_LINES",  # the words command_lines runs
    "launch.py:stop_tree",  # runs only after a pinned read finds a conductor
    "launch.py:supervisor_side",  # the variable is removed
    "autopilot.py:set_wsl_task",
    "setup.py:read_machine",
    "wsl.py:here_side",
}


def readers(path: Path) -> set[str]:
    """The top-level names of one script that name the machine in code (docstrings left out)."""
    found = set()
    for top in ast.parse(path.read_text(encoding="utf-8")).body:
        docs = {
            id(node.value)
            for node in ast.walk(top)
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
        }
        for node in ast.walk(top):
            text = isinstance(node, ast.Constant) and isinstance(node.value, str)
            if text and id(node) not in docs and MACHINE.search(node.value):
                break
            first = node.elts[0] if isinstance(node, ast.List | ast.Tuple) and node.elts else None
            if isinstance(first, ast.Constant) and first.value == "ps":
                break
        else:
            continue
        target = top.targets[0] if isinstance(top, ast.Assign) else top
        name = getattr(target, "name", None) or getattr(target, "id", None) or f"line {top.lineno}"
        found.add(f"{path.name}:{name}")
    return found


def test_every_reader_of_the_machine_is_pinned():
    """REQ-062: answer 10: a new read of the side or the process table needs its pin here."""
    found = set().union(*(readers(p) for p in sorted(SCRIPTS.rglob("*.py"))))
    assert found == PINNED_READERS, (
        "pin a new reader in tests/kit/machine_pin.py, then list it here"
    )


def test_the_reader_scan_sees_each_form(tmp_path):
    """REQ-062: answer 10: the scan of the test above finds a reader in each form."""
    script = tmp_path / "example.py"
    script.write_text(
        '"""/proc/version in a docstring."""\n'
        "A = '/proc/version'\n"
        "def b():\n    '''WSL_INTEROP'''\n    return 1\n"
        "def c(run):\n    return run(['ps', '-A'])\n"
        "class D:\n    def e(self, env):\n        return env['WSL_INTEROP']\n"
        "def f(run):\n    return run('ps -ef')\n",
        encoding="utf-8",
    )
    assert readers(script) == {"example.py:A", "example.py:c", "example.py:D", "example.py:f"}


# The scripts that set a job's variables (brief #2563, answer 6), and each variable the pin leaves
# in place, with its reason. None today: a test that needs one sets it itself.
LAUNCHERS = ("scripts/agk/launch.py", "scripts/agk/conductor.py", "scripts/start-session-local.sh")
KEPT_JOB_VARIABLES: dict[str, str] = {}


def job_variables(path: Path) -> set[str]:
    """The `AGK_` variables one launcher names in code: in Python a whole string or a keyword of a
    call, in a shell script any word outside a comment line."""
    text = path.read_text(encoding="utf-8")
    if path.suffix != ".py":
        code = "\n".join(x for x in text.splitlines() if not x.lstrip().startswith("#"))
        return set(re.findall(r"\bAGK_[A-Z_]+", code))
    names = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.keyword):
            name = node.arg
        else:
            name = node.value if isinstance(node, ast.Constant) else None
        if isinstance(name, str) and re.fullmatch(r"AGK_[A-Z_]+", name):
            names.add(name)
    return names


def test_every_variable_a_launcher_sets_on_a_job_is_cleared_or_kept():
    """REQ-062: brief #2563, answer 6: a new job variable needs its pin, or its reason, here."""
    import launch

    found = set(launch.QUIET).union(*(job_variables(ROOT / name) for name in LAUNCHERS))
    left = found - set(machine_pin.VARIABLES) - set(KEPT_JOB_VARIABLES)
    assert not left, (
        f"{sorted(left)}: clear it in tests/kit/machine_pin.py VARIABLES, or name it as kept here"
    )


def test_the_job_variable_scan_sees_each_form(tmp_path):
    """REQ-062: brief #2563, answer 6: the scan of the test above finds a name in each form."""
    script = tmp_path / "example.py"
    script.write_text(
        '"""AGK_DOC in a docstring."""\n'
        "NAME = 'AGK_A'\n"
        "env = {'AGK_B': '1'}\n"
        "env['AGK_C'] = '1'\n"
        "env.update(AGK_D='1')\n"
        "print('set AGK_TEXT first')\n",
        encoding="utf-8",
    )
    shell = tmp_path / "example.sh"
    shell.write_text('# AGK_NOTE\nexport AGK_E=1\necho "${AGK_F:-}"\n', encoding="utf-8")
    assert job_variables(script) == {"AGK_A", "AGK_B", "AGK_C", "AGK_D"}
    assert job_variables(shell) == {"AGK_E", "AGK_F"}


# What loses or goes round the pin in a test file: the pattern, the files reviewed, and the way out.
WAYS_ROUND = [
    (
        r"[\"']PYTHONPATH[\"']\s*:(?![^}]*environ\.get\(\s*[\"']PYTHONPATH)",
        {"tests/kit/test_kit_suite_workers.py", "tests/kit_dev/test_eval_run.py"},
        "keep the inherited PYTHONPATH after your own folder: it carries the child pin",
    ),
    (
        r"live_conductors\((?:ROOT|KIT_ROOT|KIT)\b",
        set(),
        "read a temp folder: the kit checkout has real job records beside it",
    ),
    (
        r"run /agk:wsl again; it installs",
        {"tests/kit/test_wsl_gitleaks.py"},
        "assert the words every machine shares: a script run by its name is not pinned",
    ),
    (
        r"\bpinned_machine\b",
        {"tests/kit/conftest.py", "tests/kit_dev/conftest.py"},
        "choose another name: a fixture of this name replaces the autouse pin for its whole file",
    ),
]


@pytest.mark.parametrize(("pattern", "reviewed", "fix"), WAYS_ROUND)
def test_no_test_goes_round_the_pin(pattern, reviewed, fix):
    """REQ-062: answers 8 and 10: the edge cases the pin cannot reach are named when one is new."""
    found = {
        path.relative_to(ROOT).as_posix()
        for folder in ("tests/kit", "tests/kit_dev")
        for path in (ROOT / folder).glob("*.py")
        if path != Path(__file__).resolve() and re.search(pattern, path.read_text("utf-8"))
    }
    assert found <= reviewed, f"{sorted(found - reviewed)}: {fix}"
