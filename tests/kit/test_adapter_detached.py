"""A session the POSIX adapter starts outlives the pass that started it (brief #2557).

REQ-071. A scheduled pass starts a job as its last step and ends; WSL then hangs up the processes
of that pass's session. So the adapter's background start runs the job in a session of its own
(`setsid`). Both copies of the adapter are run with a `claude` test double on PATH that writes its
own session and parent process ids. Without `setsid` (macOS) the job still starts, as before. No
desktop, no network.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
NAME = "start-session-local.sh"
COPIES = [ROOT / "scripts" / NAME, ROOT / "kit" / "templates" / NAME]
# Every program the adapter and its wrapper call, so a PATH of links can leave `setsid` out.
TOOLS = ("bash", "cat", "cp", "date", "dirname", "git", "grep", "mkdir", "mktemp", "nohup", "rm",
         "sed", "tr")  # fmt: skip

pytestmark = pytest.mark.skipif(
    os.name == "nt" or shutil.which("bash") is None, reason="needs a POSIX system with bash"
)


def git_in(where: Path, *args: str) -> None:
    subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *args], cwd=where, check=True, capture_output=True, text=True
    )


def project(tmp_path: Path, adapter: Path) -> Path:
    """A clone with an origin, and ADAPTER beside it."""
    origin, work = tmp_path / "origin.git", tmp_path / "proj"
    git_in(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    git_in(tmp_path, "clone", "-q", str(origin), str(work))
    for args in (
        ["config", "user.email", "t@example.invalid"],
        ["config", "user.name", "t"],
        ["config", "commit.gpgsign", "false"],
        ["commit", "-q", "--allow-empty", "-m", "first"],
        ["push", "-q", "origin", "HEAD:main"],
    ):
        git_in(work, *args)
    shutil.copy(adapter, tmp_path / "start.sh")
    return work


def tools(tmp_path: Path, setsid: bool) -> Path:
    """A folder for PATH: links to TOOLS, the `claude` double, and `setsid` only when asked."""
    folder = tmp_path / "bin"
    folder.mkdir()
    for name in (*TOOLS, "setsid") if setsid else TOOLS:
        found = shutil.which(name)
        assert found, f"{name} is not on this machine"
        (folder / name).symlink_to(found)
    claude = folder / "claude"
    claude.write_text(
        f"#!{sys.executable}\n"
        "import os\n"
        "with open(os.environ['CLAUDE_SEEN'], 'w', encoding='utf-8') as out:\n"
        "    out.write(f'{os.getsid(0)} {os.getppid()}')\n",
        encoding="utf-8",
    )
    claude.chmod(claude.stat().st_mode | stat.S_IXUSR)
    return folder


def run(tmp_path: Path, adapter: Path, setsid: bool) -> dict[str, int]:
    """Start one job; the session and parent ids of `claude`, and the wrapper's recorded pid."""
    work = project(tmp_path, adapter)
    seen, tree = tmp_path / "seen.txt", tmp_path / "agk-builder-d"
    drop = ("DISPLAY", "WAYLAND_DISPLAY", "AGK_SHOW_JOBS", "AGK_JOB_KIND", "AGK_MODEL")
    env = {k: v for k, v in os.environ.items() if k not in drop}
    env.update(PATH=str(tools(tmp_path, setsid)), CLAUDE_SEEN=str(seen), TMPDIR=str(tmp_path))
    env.update(AGK_SESSION="builder-d", AGK_AGENT="builder")
    done = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["bash", str(tmp_path / "start.sh")], cwd=work, input="go", text=True, env=env,
        capture_output=True, timeout=60,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr
    ended = tree / ".agk-session-exit"
    for _ in range(300):
        if ended.exists() and "ended_utc=" in ended.read_text(encoding="utf-8"):
            break
        time.sleep(0.1)
    assert ended.read_text(encoding="utf-8").splitlines()[0] == "exit_code=0"
    session, parent = map(int, seen.read_text(encoding="utf-8").split())
    record = (tree / ".agk-session-pid").read_text(encoding="utf-8").splitlines()
    wrapper = int(next(x for x in record if x.startswith("pid=")).removeprefix("pid="))
    return {"session": session, "parent": parent, "wrapper": wrapper}


@pytest.mark.parametrize("adapter", COPIES, ids=["installed", "template"])
def test_req071_a_job_runs_in_a_session_of_its_own(tmp_path, adapter):
    """REQ-071: the job leaves its starter's session, and the record still names its wrapper."""
    if shutil.which("setsid") is None:
        pytest.skip("needs setsid")
    got = run(tmp_path, adapter, setsid=True)
    assert got["session"] != os.getsid(0)
    assert got["session"] == got["wrapper"] == got["parent"]


@pytest.mark.parametrize("adapter", COPIES, ids=["installed", "template"])
def test_req071_without_setsid_the_job_still_starts(tmp_path, adapter):
    """REQ-071: macOS has no `setsid`; the job starts with `nohup`, as before."""
    got = run(tmp_path, adapter, setsid=False)
    assert got["wrapper"] == got["parent"]
