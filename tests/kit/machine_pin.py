"""The machine every kit test runs on (brief #2554, ADR-1040): no WSL side, an empty process table
and no line-end conversion, in the test process and in every Python child it starts.

Both conftests call `pin_process()` at collection and `fresh()` before each test. Children get the
same pins through the one `sitecustomize` of a temp folder on PYTHONPATH (Python imports only the
first one, so the clock of brief #1680 lives in it too). A test that needs a side, a process or a
line-end value sets it itself. Standard library only, and light: each child imports this file.
"""

from __future__ import annotations

import os
import sys

# What a launcher sets on a job it starts (brief #2563, ADR-1043): a test run inside a builder or
# reviewer job would inherit its role, session and tier. test_machine_pin.py reads the launchers and
# fails on a name that is missing here.
JOB_VARIABLES = (
    "AGK_AGENT",
    "AGK_ROLE",
    "AGK_SESSION",
    "AGK_BRIEF",
    "AGK_BUILD",
    "AGK_PR",
    "AGK_SHA",
    "AGK_KIND",
    "AGK_JOB_KIND",
    "AGK_ITEM",
    "AGK_HEAD",
    "AGK_TIER",
    "AGK_EFFORT",
    "AGK_MODEL",
    "AGK_MODEL_FAST",
    "AGK_FALLBACK",
    "AGK_SHOW_JOBS",
    "AGK_STEWARD_START",
    "CLAUDE_CODE_ENABLE_AWAY_SUMMARY",
)
# The machine's own variables, then the job's. AGK_LEASE_SESSION is the lease token the supervisor
# gives a job it starts: it outranks the mark a lease test writes.
VARIABLES = ("WSL_DISTRO_NAME", "WSL_INTEROP", "AGK_LEASE_SESSION", *JOB_VARIABLES)
MODULES = ("launch", "autopilot", "doctor")
KERNEL = "Linux version 6.6.0-generic (example)\n"
MARK = "_agk_machine_pin"
CHILD = "agk_machine_pin"  # this file's name in the children's folder

# The clock a test sees (brief #1680): inert until the `clock` fixture sets AGK_TEST_NOW.
SITECUSTOMIZE = f"""\
import os
_t = os.environ.get('AGK_TEST_NOW')
if _t:
    import datetime as _d
    _at = _d.datetime.fromisoformat(_t)
    class _Pinned(_d.datetime):
        @classmethod
        def now(cls, tz=None):
            return _at.astimezone(tz) if tz else _at.replace(tzinfo=None)
    _d.datetime = _Pinned
import {CHILD}
{CHILD}.install(os.path.dirname(os.path.abspath(__file__)))
"""


def without_processes(real, empty):
    """REAL, a reader with a `run` parameter, answering EMPTY when it would run the real `ps`; a
    test's own `run` double reaches REAL unchanged."""
    machine = real.__defaults__[0]  # `subprocess.run` as the script bound it

    def read(run=machine, platform=None):
        return empty() if run is machine else real(run=run, platform=platform)

    return read


def without_host_side(real, host):
    """`launch.supervisor_side` on a Windows HOST, which has a side whatever the environment says:
    a call that names no platform is answered as Linux, any other is unchanged."""

    def side(env=None, platform=None, version=None):
        if platform is None and sys.platform == host:
            platform = "linux"
        return real(env, platform, version)

    return side


def pin(module, folder: str) -> None:
    """Point one loaded kit script at the pinned machine (an older release may lack a reader)."""
    from pathlib import Path

    if hasattr(module, "PROC_VERSION"):
        module.PROC_VERSION = Path(folder) / "version"
    for name, empty in (("command_lines", list), ("process_table", dict)):
        if hasattr(module, name):
            setattr(module, name, without_processes(getattr(module, name), empty))
    if sys.platform == "win32" and hasattr(module, "supervisor_side"):
        module.supervisor_side = without_host_side(module.supervisor_side, "win32")
    setattr(module, MARK, True)


class Finder:
    """An import hook: the real finders find the script, and it is pinned once it has run."""

    def __init__(self, folder: str) -> None:
        self.folder = folder
        setattr(self, MARK, True)

    def find_spec(self, name, path=None, target=None):
        if name not in MODULES:
            return None
        for finder in sys.meta_path:
            if hasattr(finder, MARK) or not hasattr(finder, "find_spec"):
                continue
            spec = finder.find_spec(name, path, target)
            if spec is not None:
                if hasattr(spec.loader, "exec_module"):
                    self.wrap(spec.loader)
                return spec
        return None

    def wrap(self, loader) -> None:
        run = loader.exec_module

        def exec_module(module):
            run(module)
            pin(module, self.folder)

        loader.exec_module = exec_module


def install(folder: str) -> None:
    """Pin the kit scripts this process imports from now on, once."""
    if not any(hasattr(finder, MARK) for finder in sys.meta_path):
        sys.meta_path.insert(0, Finder(folder))


def global_git(env) -> str:
    """A global git file: what git would have read under ENV (a missing file is ignored by git),
    then no line-end conversion. A repository's own value or a `-c` still wins."""
    if "GIT_CONFIG_GLOBAL" in env:
        named = env["GIT_CONFIG_GLOBAL"]
        files = [os.path.abspath(named)] if named and named != os.devnull else []
    else:
        home = env.get("HOME") or os.path.expanduser("~")
        xdg = env.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
        files = [os.path.join(xdg, "git", "config"), os.path.join(home, ".gitconfig")]
    lines = []
    for file in files:
        path = file.replace(os.sep, "/").replace("\\", "\\\\").replace('"', '\\"')
        lines.append(f'[include]\n\tpath = "{path}"\n')
    return "".join(lines) + "[core]\n\tautocrlf = false\n"


_FOLDER: list[str] = []  # this process's folder, made once however many conftests ask


def pin_process() -> None:
    """Pin this process and the environment its children inherit (at collection, once)."""
    import atexit
    import shutil
    import tempfile
    from pathlib import Path

    if _FOLDER:
        return
    for name in VARIABLES:
        os.environ.pop(name, None)
    folder = Path(tempfile.mkdtemp(prefix="agk-machine-pin-"))
    _FOLDER.append(str(folder))
    atexit.register(shutil.rmtree, folder, ignore_errors=True)
    (folder / "version").write_text(KERNEL, encoding="utf-8")
    (folder / "gitconfig").write_text(global_git(os.environ), encoding="utf-8")
    (folder / "sitecustomize.py").write_text(SITECUSTOMIZE, encoding="utf-8")
    shutil.copyfile(__file__, folder / f"{CHILD}.py")
    os.environ["GIT_CONFIG_GLOBAL"] = str(folder / "gitconfig")
    inherited = os.environ.get("PYTHONPATH")
    os.environ["PYTHONPATH"] = os.pathsep.join(filter(None, [str(folder), inherited]))
    install(str(folder))


def fresh() -> None:
    """Before a test: a script loaded before the hook is pinned, and no shared folder is kept."""
    for name in MODULES:
        module = sys.modules.get(name)
        if module is not None and not hasattr(module, MARK):
            pin(module, _FOLDER[0])
    shared = getattr(sys.modules.get("launch"), "SHARED", None)
    if shared:
        shared.clear()
