"""Local mode restarts the conductor unattended (brief #1237, ADR-0525).

REQ-039. `python3 scripts/agk/conductor.py watchdog` is one pass, never a loop: it starts the
conductor through `[flow] launch_adapter` when the lease on the plan issue is free or expired,
starts none while a live conductor holds it, and starts none when the machine's free memory is
below one builder (`builder_memory_gb`). `--install` prints the one scheduler line for the
platform and runs nothing. The adapter is a test double that records its call; the `gh` stub
serves saved copies of the GitHub responses: no terminal, no scheduler, no network.
`doctor.py` names a missing adapter, and the kit ships the two adapters as templates.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import time
from datetime import timedelta
from pathlib import Path

import pytest
from test_session import REPO, SCRIPTS, Stub, comment, iso

ROOT = SCRIPTS.parents[1]
GIB = 1024**3
PLAN = f"repos/{REPO}/issues/61/comments"
ADAPTER = """import json, os, sys
with open(sys.argv[1], "a", encoding="utf-8") as log:
    env = {k: os.environ.get(k) for k in ("AGK_SESSION", "AGK_ROLE", "AGK_BRIEF", "AGK_TIER")}
    log.write(json.dumps({**env, "prompt": sys.stdin.read()}) + "\\n")
sys.exit(int(os.environ.get("ADAPTER_EXIT", "0")))
"""


@pytest.fixture
def stub(tmp_path):
    return Stub(tmp_path)


@pytest.fixture
def world(repo, stub, tmp_path, monkeypatch):
    """A project in local mode: `auto_start` on, an adapter double, a plan issue for the lease,
    the same settings on `origin/main`; `gh` is the stub and the memory is plenty."""
    import common

    double = tmp_path / "adapter.py"
    double.write_text(ADAPTER, encoding="utf-8")
    log = tmp_path / "adapter.log"
    adapter = f"{sys.executable} {double} {log}"
    repo.git("remote", "add", "origin", f"https://github.com/{REPO}.git")
    toml = (
        'default_branch = "main"\n[flow]\nplan_issue = 61\nauto_start = true\n'
        f"launch_adapter = {json.dumps(adapter)}\nbuilder_memory_gb = 4\n"
    )
    repo.commit(
        {
            "config/reviewers.yaml": "version: 1\nverdict_authors: [boss]\nspec_approvers: [o]\n",
            "agk.toml": toml,
        }
    )
    repo.git("update-ref", "refs/remotes/origin/main", "HEAD")
    monkeypatch.setenv("PATH", f"{stub.bin}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("GH_STUB_DIR", str(stub.dir))
    monkeypatch.delenv("ADAPTER_EXIT", raising=False)
    stub.serve("user", {"login": "boss"})  # a verdict author's machine (brief #1449)
    monkeypatch.setattr(common, "available_memory", lambda: 16 * GIB)
    return {"repo": repo, "stub": stub, "log": log, "toml": toml}


def watchdog(world, capsys, *args: str) -> tuple[int, str, str]:
    import conductor

    code = conductor.main(["watchdog", *args], root=world["repo"].root)
    out = capsys.readouterr()
    return code, out.out, out.err


def starts(world) -> list[dict]:
    log = world["log"]
    if not log.exists():
        return []
    return [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()]


def marker(minutes: int, who: str = "c1", kind: str = "active") -> dict:
    stamp = iso(timedelta(minutes=-minutes))
    return comment(5, "boss", f"Conductor: {kind} {stamp} {who}", stamp)


def writes(stub) -> list[list]:
    return [c for c in stub.calls() if c[0] != "GET"]


# --- answer 2: one pass, a free lease starts one conductor, a held lease none ----------------


def test_a_free_lease_starts_one_conductor_through_the_adapter(world, capsys):
    """REQ-039: brief #1237 answer 2 (no marker: the lease is free)."""
    world["stub"].serve(PLAN, [comment(1, "builder", "Request: b1 new", iso())])
    code, out, err = watchdog(world, capsys)
    assert code == 0, err
    got = starts(world)
    assert len(got) == 1
    assert got[0]["AGK_SESSION"] == "conductor-local" and got[0]["AGK_ROLE"] == "conductor"
    assert got[0]["AGK_BRIEF"] is None
    assert "conductor.py lease --take conductor-local" in got[0]["prompt"]
    assert ".claude/agents/conductor.md" in got[0]["prompt"]
    assert "watchdog: lease free" in out and "started conductor-local" in out
    assert writes(world["stub"]) == []  # the conductor takes its own lease; the pass posts nothing


@pytest.mark.parametrize("found", [marker(11), marker(3, kind="released")])
def test_an_expired_or_released_lease_starts_one_conductor(world, capsys, found):
    """REQ-039: brief #1237 answer 2 (free or expired)."""
    world["stub"].serve(PLAN, [found])
    code, _, err = watchdog(world, capsys)
    assert code == 0, err
    assert len(starts(world)) == 1


def test_a_held_lease_starts_none(world, capsys):
    """REQ-039: brief #1237 answer 2 (a live conductor holds the lease: nothing to do)."""
    world["stub"].serve(PLAN, [marker(4, who="c1")])
    code, out, _ = watchdog(world, capsys)
    assert code == 0
    assert starts(world) == []
    assert "watchdog: lease held by c1 until " in out and "nothing started" in out


def test_the_session_option_names_the_conductor(world, capsys):
    """REQ-039: brief #1237 answer 2 (`--session NAME`, the name the lease is taken under)."""
    world["stub"].serve(PLAN, [])
    code, _, err = watchdog(world, capsys, "--session", "night-1")
    assert code == 0, err
    got = starts(world)
    assert got[0]["AGK_SESSION"] == "night-1"
    assert "lease --take night-1" in got[0]["prompt"]


@pytest.mark.parametrize("args", [["--session"], ["--session", "-x"], ["--loop"], ["--x", "y"]])
def test_another_form_is_refused_with_the_usage(world, capsys, args):
    """REQ-039: brief #1237 answer 2 (one pass, no loop)."""
    code, _, err = watchdog(world, capsys, *args)
    assert code == 2 and "watchdog" in err
    assert starts(world) == [] and world["stub"].calls() == []


def test_a_failing_adapter_is_reported_and_its_output_never_echoed(world, capsys, monkeypatch):
    """REQ-039: brief #1237 answer 2 (as `launch.py`: a failing adapter is reported once)."""
    world["stub"].serve(PLAN, [])
    monkeypatch.setenv("ADAPTER_EXIT", "3")
    code, out, err = watchdog(world, capsys)
    assert code == 1
    assert "the adapter failed for conductor-local" in err and "started" not in out


# --- answer 3: memory against builder_memory_gb ---------------------------------------------


def test_low_memory_starts_none_and_says_so(world, capsys, monkeypatch):
    """REQ-039: brief #1237 answer 3 (free memory below one builder: a restart waits)."""
    import common

    monkeypatch.setattr(common, "available_memory", lambda: 3 * GIB)
    world["stub"].serve(PLAN, [])
    code, out, _ = watchdog(world, capsys)
    assert code == 1
    assert starts(world) == []
    assert "watchdog: memory 3 GB available, builder_memory_gb 4" in out
    assert "nothing started: free memory is below one builder (setting: builder_memory_gb)" in out


def test_enough_memory_is_printed_before_the_start(world, capsys):
    """REQ-039: brief #1237 answer 3 (the figure is printed against the setting)."""
    world["stub"].serve(PLAN, [])
    _, out, _ = watchdog(world, capsys)
    assert "watchdog: memory 16 GB available, builder_memory_gb 4" in out
    assert out.index("watchdog: memory") < out.index("started conductor-local")


def test_memory_that_cannot_be_read_is_said_and_the_start_goes_ahead(world, capsys, monkeypatch):
    """REQ-039: brief #1237 answer 3 (as `launch.py`'s floor: unread memory is a note)."""
    import common

    monkeypatch.setattr(common, "available_memory", lambda: None)
    world["stub"].serve(PLAN, [])
    code, out, _ = watchdog(world, capsys)
    assert code == 0 and "watchdog: memory unknown, builder_memory_gb 4" in out
    assert len(starts(world)) == 1


def test_without_builder_memory_gb_the_memory_is_printed_and_does_not_gate(
    world, capsys, monkeypatch
):
    """REQ-039: brief #1237 answer 3 (no setting, no gate)."""
    import common

    repo = world["repo"]
    repo.commit({"agk.toml": world["toml"].replace("builder_memory_gb = 4\n", "")})
    repo.git("update-ref", "refs/remotes/origin/main", "HEAD")
    monkeypatch.setattr(common, "available_memory", lambda: 1 * GIB)
    world["stub"].serve(PLAN, [])
    code, out, _ = watchdog(world, capsys)
    assert code == 0 and "watchdog: memory 1 GB available, builder_memory_gb unset" in out
    assert len(starts(world)) == 1


def test_the_capacity_table_lowers_builder_memory_gb_as_the_plan_reads_it(
    world, capsys, monkeypatch
):
    """REQ-039: brief #1237 answer 3 (`[capacity] builder_memory_gb`, the smaller of the two)."""
    import common

    repo = world["repo"]
    repo.commit({"agk.toml": world["toml"] + "[capacity]\nbuilder_memory_gb = 2\n"})
    repo.git("update-ref", "refs/remotes/origin/main", "HEAD")
    monkeypatch.setattr(common, "available_memory", lambda: 3 * GIB)
    world["stub"].serve(PLAN, [])
    code, out, _ = watchdog(world, capsys)
    assert code == 0 and "builder_memory_gb 2" in out
    assert len(starts(world)) == 1


# --- what stops a pass before the lease is read ---------------------------------------------


@pytest.mark.parametrize(
    "old, new",
    [
        ("auto_start = true", "auto_start = false"),
        ("launch_adapter", "#launch_adapter"),
    ],
)
def test_without_auto_start_and_an_adapter_nothing_starts(world, capsys, old, new):
    """REQ-039: brief #1237 answers 2 and 4 (the adapter and `auto_start`, as the review pass)."""
    world["repo"].commit({"agk.toml": world["toml"].replace(old, new)})
    world["stub"].serve(PLAN, [])
    code, out, _ = watchdog(world, capsys)
    assert code == 1 and starts(world) == []
    assert "(settings: auto_start and launch_adapter in the flow table of agk.toml)" in out


def test_auto_start_off_on_the_default_branch_stops_the_start(world, capsys):
    """REQ-039: brief #1237 answer 2 (the default branch says the same, as for the review pass)."""
    repo = world["repo"]
    repo.commit({"agk.toml": world["toml"].replace("auto_start = true", "auto_start = false")})
    repo.git("update-ref", "refs/remotes/origin/main", "HEAD")
    repo.commit({"agk.toml": world["toml"]})
    world["stub"].serve(PLAN, [])
    code, _, _ = watchdog(world, capsys)
    assert code == 1 and starts(world) == []


def test_with_the_lease_off_nothing_starts(world, capsys):
    """REQ-039: brief #1237 answer 2 (no lease, no way to tell a live conductor)."""
    toml = world["toml"].replace("plan_issue = 61\n", "")
    world["repo"].commit({"agk.toml": toml})
    world["repo"].git("update-ref", "refs/remotes/origin/main", "HEAD")
    code, out, _ = watchdog(world, capsys)
    assert code == 1 and starts(world) == []
    assert "lease: off (setting: plan_issue in the flow table of agk.toml)" in out


def test_a_paused_project_starts_nothing(world, capsys):
    """REQ-039: brief #1237 answer 2 and session rule 33 (paused on the default branch)."""
    repo = world["repo"]
    repo.commit({"agk.toml": "paused = true\n" + world["toml"]})
    repo.git("update-ref", "refs/remotes/origin/main", "HEAD")
    world["stub"].serve(PLAN, [])
    code, out, _ = watchdog(world, capsys)
    assert code == 0 and starts(world) == []
    assert "watchdog: agk paused; nothing started" in out


# --- answer 2: --install prints the scheduler line and runs nothing --------------------------


@pytest.mark.parametrize(
    "platform, shape",
    [
        ("win32", r'^schtasks /Create /SC MINUTE /MO 30 /TN "AGK conductor watchdog" /TR '),
        ("linux", r"^\*/30 \* \* \* \* cd "),
        ("darwin", r"^\*/30 \* \* \* \* cd "),
    ],
)
def test_install_prints_the_one_line_for_the_platform_and_runs_nothing(
    world, capsys, monkeypatch, platform, shape
):
    """REQ-039: brief #1237 answer 2 (`--install` prints, never runs)."""
    import conductor

    monkeypatch.setattr(conductor.sys, "platform", platform)
    world["stub"].serve(PLAN, [])
    code, out, _ = watchdog(world, capsys, "--install")
    assert code == 0
    lines = out.splitlines()
    assert len(lines) == 1 and re.search(shape, lines[0])
    assert "conductor.py watchdog" in lines[0] and "git fetch -q origin" in lines[0]
    assert str(world["repo"].root) in lines[0]
    assert starts(world) == [] and world["stub"].calls() == []


def test_install_with_a_session_keeps_it_in_the_line(world, capsys, monkeypatch):
    """REQ-039: brief #1237 answer 2 (the scheduled pass starts the same name)."""
    import conductor

    monkeypatch.setattr(conductor.sys, "platform", "linux")
    code, out, _ = watchdog(world, capsys, "--install", "--session", "night-1")
    assert code == 0 and "conductor.py watchdog --session night-1" in out


def test_the_installed_commands_list_names_the_watchdog():
    """REQ-039: brief #1237 answer 2 (the usage names the new form)."""
    import conductor

    assert "conductor.py watchdog [--session NAME] [--install]" in conductor.USAGE


# --- answer 1: the adapters ship, and doctor names a missing one -----------------------------


def manifest() -> dict:
    return json.loads((ROOT / "kit" / "manifest.json").read_text(encoding="utf-8"))


def guide_block(start: str) -> str:
    """The code block of docs/guides/getting-started.md that starts with the comment START."""
    text = (ROOT / "docs" / "guides" / "getting-started.md").read_text(encoding="utf-8")
    lines = text.splitlines()
    first = next(i for i, line in enumerate(lines) if line.strip() == start)
    end = next(i for i in range(first, len(lines)) if lines[i].strip() == "```")
    return "\n".join(line[3:] if line.startswith("   ") else line for line in lines[first:end])


def test_the_kit_installs_both_adapters_as_templates():
    """REQ-039: brief #1237 answer 1 (installed files, the project's own once written)."""
    templates = manifest()["templates"]
    adopt = manifest()["adopt"]["templates"]
    for dest, src in (
        ("scripts/start-session-windows.ps1", "kit/templates/start-session-windows.ps1"),
        ("scripts/start-session-local.sh", "kit/templates/start-session-local.sh"),
    ):
        assert templates[dest] == src and adopt[dest] == src
        assert (ROOT / src).is_file()


def test_the_windows_adapter_is_the_guides_example_unchanged():
    """REQ-039: brief #1237 answer 1 (the guide's example, unchanged in behaviour)."""
    template = (ROOT / "kit" / "templates" / "start-session-windows.ps1").read_text(
        encoding="utf-8"
    )
    rendered = template.rstrip("\n")
    shown = guide_block(rendered.splitlines()[0])
    assert rendered.splitlines() == shown.splitlines()


def git_in(where: Path, *args: str) -> str:
    done = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *args], cwd=where, check=True, capture_output=True, text=True
    )
    return done.stdout


@pytest.fixture
def posix(tmp_path):
    """A clone with an origin, the POSIX adapter in it, and a `claude` double on PATH."""
    if shutil.which("bash") is None:
        pytest.skip("needs bash")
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
    template = (ROOT / "kit" / "templates" / "start-session-local.sh").read_text(encoding="utf-8")
    (work / "start-session-local.sh").write_text(template, encoding="utf-8")
    fake = tmp_path / "bin"
    fake.mkdir()
    claude = fake / "claude"
    claude.write_text(
        '#!/usr/bin/env bash\nprintf "%s\\n" "$PWD" "$@" >> "$CLAUDE_SEEN"\nexit 0\n',
        encoding="utf-8",
    )
    claude.chmod(claude.stat().st_mode | stat.S_IXUSR)
    env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
    env.update(
        PATH=f"{fake}{os.pathsep}{env['PATH']}",
        AGK_SESSION="builder-x",
        AGK_AGENT="builder",  # SPEC-0066 rule 5 (ADR-0662)
        CLAUDE_SEEN=str(tmp_path / "seen.txt"),
        CLAUDE_CODE_CHILD_SESSION="1",
    )
    return {"work": work, "env": env, "worktree": tmp_path / "agk-builder-x", "tmp": tmp_path}


def start_posix(posix, prompt: str = "hello there"):
    return subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["bash", str(posix["work"] / "start-session-local.sh")], cwd=posix["work"], input=prompt,
        text=True, env=posix["env"], capture_output=True, timeout=60,
    )  # fmt: skip


def ended(posix) -> list[str]:
    exit_file = posix["worktree"] / ".agk-session-exit"
    for _ in range(300):
        if exit_file.exists() and "ended_utc=" in exit_file.read_text(encoding="utf-8"):
            break
        time.sleep(0.1)
    return exit_file.read_text(encoding="utf-8").splitlines()


def seen(posix) -> list[str]:
    path = posix["tmp"] / "seen.txt"
    return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


def test_the_posix_adapter_starts_claude_in_a_worktree_and_writes_the_exit_file(posix):
    """REQ-039: brief #1237 answer 1 (the POSIX twin; `claude` is a test double, no terminal)."""
    done = start_posix(posix)
    assert done.returncode == 0, done.stderr
    lines = ended(posix)
    assert lines[0] == "exit_code=0" and re.fullmatch(
        r"ended_utc=\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", lines[1]
    )
    got = seen(posix)
    assert Path(got[0]).resolve() == posix["worktree"].resolve() and "hello there" in got[1:]
    status = git_in(posix["worktree"], "status", "--porcelain", "--untracked-files=all")
    assert status == ""  # the exit file and the log stay out of git


def test_the_posix_adapter_reuses_a_clean_worktree_left_by_an_earlier_start(posix):
    """REQ-039: brief #1237 answer 2 and the fix list on 9c496b9 (Q-1237-1): a restart after a
    crash finds the old folder; a clean worktree of the repository is reused on the default
    branch's newest commit."""
    assert start_posix(posix, "first").returncode == 0
    ended(posix)
    (posix["worktree"] / ".agk-session-exit").unlink()
    git_in(posix["work"], "commit", "-q", "--allow-empty", "-m", "second")
    git_in(posix["work"], "push", "-q", "origin", "HEAD:main")
    done = start_posix(posix, "again")
    assert done.returncode == 0, done.stderr
    assert ended(posix)[0] == "exit_code=0"
    assert "again" in seen(posix)
    head = git_in(posix["worktree"], "rev-parse", "HEAD").strip()
    assert head == git_in(posix["work"], "rev-parse", "HEAD").strip()


def test_the_posix_adapter_refuses_a_left_worktree_with_changes(posix):
    """REQ-039: the fix list on 9c496b9 (a worktree that holds changes is never reused)."""
    assert start_posix(posix, "first").returncode == 0
    ended(posix)
    before = seen(posix)
    (posix["worktree"] / "notes.txt").write_text("work in progress\n", encoding="utf-8")
    done = start_posix(posix, "again")
    assert done.returncode == 2
    assert f"{posix['worktree']} is not clean; nothing started" in done.stderr
    time.sleep(0.5)
    assert seen(posix) == before  # claude was not started again


def test_the_posix_adapter_refuses_a_folder_that_is_not_a_worktree(posix):
    """REQ-039: the fix list on 9c496b9 (a folder of another kind is left alone)."""
    posix["worktree"].mkdir()
    (posix["worktree"] / "keep.txt").write_text("x\n", encoding="utf-8")
    done = start_posix(posix)
    assert done.returncode == 2 and "is not a worktree of this repository" in done.stderr
    assert seen(posix) == []


def test_the_windows_adapter_is_this_repositorys_adapter_with_its_reuse():
    """REQ-039: the fix list on 9c496b9 (the template reuses a clean worktree as this
    repository's own script does, ADR-0439; a first start is `git worktree add` as before).
    The two differ only in comment lines; no PowerShell runs here."""

    def code(text: str) -> list[str]:
        return [line for line in text.splitlines() if not line.strip().startswith("#")]

    template = (ROOT / "kit" / "templates" / "start-session-windows.ps1").read_text(
        encoding="utf-8"
    )
    own = (ROOT / "scripts" / "start-session-windows.ps1").read_text(encoding="utf-8")
    assert code(template) == code(own)
    assert "Test-Path -LiteralPath $worktree" in template
    assert "is not clean; nothing started" in template
    assert "worktree add --detach $worktree origin/main" in template


def write_toml(root: Path, text: str) -> None:
    (root / "agk.toml").write_text(text, encoding="utf-8")


@pytest.mark.parametrize(
    "platform, file, line",
    [
        (
            "win32",
            "scripts/start-session-windows.ps1",
            'launch_adapter = "pwsh -NoProfile -File scripts/start-session-windows.ps1"',
        ),
        (
            "linux",
            "scripts/start-session-local.sh",
            'launch_adapter = "bash scripts/start-session-local.sh"',
        ),
    ],
)
def test_doctor_names_a_missing_adapter_and_the_line_to_set(tmp_path, platform, file, line):
    """REQ-039: brief #1237 answer 1 (auto_start on, no adapter file: doctor names both)."""
    import doctor

    write_toml(tmp_path, "[flow]\nauto_start = true\n")
    res = doctor.launch_adapter_result(tmp_path, platform, cloud=False)
    assert res.status == "fail" and file in res.message and line in res.message
    write_toml(tmp_path, f"[flow]\nauto_start = true\n{line}\n")
    res = doctor.launch_adapter_result(tmp_path, platform, cloud=False)
    assert res.status == "fail" and file in res.message
    (tmp_path / file).parent.mkdir(parents=True)
    (tmp_path / file).write_text("x\n", encoding="utf-8")
    assert doctor.launch_adapter_result(tmp_path, platform, cloud=False).status == "ok"
    assert doctor.CHECKS["launch-adapter"][0] == "warn"


def test_doctor_never_prints_the_projects_own_adapter(tmp_path):
    """REQ-039: brief #1237 answer 1 and principle 8 (the setting is named, never its value)."""
    import doctor

    write_toml(tmp_path, '[flow]\nauto_start = true\nlaunch_adapter = "sh tools/secret-name.sh"\n')
    res = doctor.launch_adapter_result(tmp_path, "linux", cloud=False)
    assert res.status == "fail" and "secret-name" not in res.message


@pytest.mark.parametrize(
    "text", ["", "[flow]\nauto_start = false\n", '[flow]\nlaunch_adapter = "x.sh"\n']
)
def test_doctor_is_quiet_while_auto_start_is_off(tmp_path, text):
    """REQ-039: brief #1237 answer 1 (only `auto_start` on asks for an adapter)."""
    import doctor

    write_toml(tmp_path, text)
    assert doctor.launch_adapter_result(tmp_path, "linux", cloud=False).status == "ok"


def test_doctor_reads_an_adapter_on_path_as_there(tmp_path):
    """REQ-039: brief #1237 answer 1 (a command with no file of the project is not missing)."""
    import doctor

    write_toml(tmp_path, '[flow]\nauto_start = true\nlaunch_adapter = "my-launcher --cloud"\n')
    assert doctor.launch_adapter_result(tmp_path, "linux", cloud=False).status == "ok"


# --- brief #1554 answer 1 (ADR-0654): a fresh lease is not written again --------------------------


def test_1554_a_watchdog_take_of_its_own_fresh_lease_writes_nothing(world):
    """REQ-039: brief #1554 answer 1 (the watchdog's take goes through the same path)."""
    import conductor

    stamp = iso(timedelta(seconds=-20))
    token = "ab" * 8  # brief #2439: this checkout's session token, invented
    text = f"Conductor: active {stamp} conductor-local since {stamp} token {token}"
    world["stub"].serve(PLAN, [comment(5, "boss", text, stamp)])
    mark = conductor.lease_mark(world["repo"].root)
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.write_text(f"conductor-local {token}\n", encoding="utf-8")
    code, said = conductor.session.quietly(
        conductor.lease, world["repo"].root, "--take", "conductor-local", False
    )
    assert code == 0 and said.startswith("lease: taken by conductor-local until ")
    assert writes(world["stub"]) == []


def test_1554_ten_watch_starts_within_240_seconds_write_the_lease_once(world, monkeypatch):
    """REQ-039: brief #1554 answer 1 (each `watch` start renews; only a stale lease is written:
    exactly one PATCH for the first start and none for the nine after it)."""
    from datetime import UTC, datetime

    import conductor

    start = datetime.now(UTC).replace(microsecond=0)
    clock = {"now": start}

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return clock["now"]

    old = (start - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
    store = [comment(5, "boss", f"Conductor: active {old} c1 since {old}", old)]
    edits = []

    def write_marker(repo, issue, found, text):
        edits.append(text)
        store[0] = {**store[0], "body": text.removeprefix("body=")}

    monkeypatch.setattr(conductor, "datetime", Clock)
    monkeypatch.setattr(conductor, "plan_comments", lambda repo, issue: list(store))
    monkeypatch.setattr(conductor, "write_marker", write_marker)
    root = world["repo"].root
    mark = conductor.lease_mark(root)  # brief #2439: the old marker is this checkout's
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.write_text("c1\n", encoding="utf-8")
    for step in range(10):
        clock["now"] = start + timedelta(seconds=24 * step)  # 0 s to 216 s
        assert conductor.lease(root, "--take", "c1", takeover=False) == 0
    assert len(edits) == 1
    clock["now"] = start + timedelta(seconds=conductor.RENEW_EVERY)
    assert conductor.lease(root, "--take", "c1", takeover=False) == 0
    assert len(edits) == 2


# --- brief #2526 (ADR-1031): the pass starts a waiting review and keeps no idle lease ----------

DAY = "2026-12-15T"


def said(n: int, body: str, at: str) -> dict:
    return {"id": n, "user": {"login": "cb"}, "body": body, "created_at": f"{DAY}{at}Z"}


def due_records() -> tuple[list, dict]:
    """Saved records of 2026-12-15 (invented): two pull requests wait for a verdict, one is
    cleared, one is a draft."""
    pulls = [{"number": n, "draft": n == 2522, "state": "open"} for n in (2507, 2512, 2518, 2522)]
    comments = {
        2507: [said(1, "Verdict: fix list abc", "08:00:00"), said(2, "Report: def ok", "10:00:00")],
        2512: [said(3, "Report: aaa ready", "09:00:00")],
        2518: [said(4, "Report: bbb ok", "09:30:00"), said(5, "Verdict: cleared bbb", "09:40:00")],
        2522: [said(6, "Report: ccc ready", "09:00:00")],
    }
    return pulls, comments


@pytest.fixture
def pass_world(tmp_path, monkeypatch):
    """`watchdog_pass` with every read and start a double: nothing else changed since the last
    job, so only the review rule can give a reason; the lease take and release are recorded."""
    from datetime import UTC, datetime

    import conductor
    import session

    seen: dict = {"lease": [], "jobs": [], "records": due_records(), "take": (0, "lease: taken")}
    (tmp_path / "agk.toml").write_text("", encoding="utf-8")

    def quietly(act, *args):
        if act is conductor.lease:
            seen["lease"].append(args[1])
            return seen["take"] if args[1] == "--take" else (0, "lease: released by c1")
        return 0, ""

    def job(root, name, repo, adapter, facts):
        seen["jobs"].append(list(facts[2]))
        return seen.get("job_code", 0)

    now = conductor.stamp_of(datetime.now(UTC))
    state = {"fingerprint": "fp", "sweep": "sw", "job_at": now}
    doubles = {
        "job_running": lambda *a: False,
        "change_reads": lambda *a: (False, "d"),
        "refused_here": lambda root: False,
        "plan_issue": lambda root: 61,
        "plan_comments": lambda repo, issue: [],
        "verdict_authors": lambda root: ["boss"],
        "lease_holder": lambda *a: ("c1", datetime.now(UTC) + timedelta(minutes=9)),
        "plan_pass": lambda *a: seen["lease"].append("plan_pass"),
        "after_merge_pass": lambda *a: seen["lease"].append("after_merge_pass"),
        "pass_scan": lambda *a, **k: None,
        "pass_state": lambda root: dict(state),
        "keep_state": lambda root, s: None,
        "pass_facts": lambda root: ("fp", False, "sw", ""),
        "pass_status": lambda *a: None,
        "logged_escalations": lambda *a: [],
        "steward_due": lambda *a: None,
        "light_numbers": lambda text: False,
        "cleared_due": lambda *a: None,
        "stop_reason": lambda *a: (None, []),
        "memory_line": lambda root: ("watchdog: memory plenty", True),
        "conductor_gate": lambda root, now=None: True,
        "conductor_job": job,
        "record_health": lambda *a: None,
        "review_records": lambda root, repo=None: seen["records"],
    }
    for attr, value in doubles.items():
        monkeypatch.setattr(conductor, attr, value)
    monkeypatch.setattr(session, "quietly", quietly)
    monkeypatch.setattr(conductor.launch, "live_conductors", lambda root: [])
    seen["root"] = tmp_path
    return seen


def run_pass(pass_world, capsys) -> tuple[int, str]:
    import conductor

    code = conductor.watchdog_pass(pass_world["root"], "c1", REPO, "adapter")
    return code, capsys.readouterr().out


def test_2526_review_due_lists_the_waiting_pull_requests_oldest_report_first():
    """REQ-071: brief #2526 answer 1 and edge 7 (a draft and a cleared head are not due)."""
    import conductor

    pulls, comments = due_records()
    assert conductor.review_due(pulls, comments) == [2512, 2507]
    same = {2512: [said(1, "Report: a", "09:00:00"), said(2, "Verdict: cleared a", "09:00:00")]}
    assert conductor.review_due(pulls, same) == []  # the same second: not due
    closed = [{"number": 2512, "draft": False, "state": "closed"}]
    assert conductor.review_due(closed, comments) == []  # closed between reads: skipped


def test_2526_a_pass_with_a_due_review_starts_the_conductor_job_and_keeps_the_lease(
    pass_world, capsys
):
    """REQ-071: brief #2526 answers 2, 3 and 8 (the class guard: a due review, no other change)."""
    code, out = run_pass(pass_world, capsys)
    assert code == 0
    assert pass_world["jobs"] == [["a pull request waits for a verdict (#2512, 2 waiting)"]]
    assert pass_world["lease"] == ["--take", "plan_pass", "after_merge_pass"]  # kept for the job
    assert "lease released" not in out


def test_2526_an_idle_pass_releases_the_lease_after_the_plan_steps(pass_world, capsys):
    """REQ-071: brief #2526 answers 3 and 8: nothing due, no job, the lease released."""
    pulls, _ = due_records()
    pass_world["records"] = (pulls, {})
    code, out = run_pass(pass_world, capsys)
    assert code == 0 and pass_world["jobs"] == []
    assert pass_world["lease"] == ["--take", "plan_pass", "after_merge_pass", "--release"]
    assert "watchdog: nothing changed; no job started" in out
    assert out.rstrip().endswith("watchdog: lease released (no job started)")


def test_2526_a_failed_job_start_releases_the_lease(pass_world, capsys):
    """REQ-071: brief #2526 edge 7: the take, a job start that fails, the release."""
    pass_world["job_code"] = 1
    code, _ = run_pass(pass_world, capsys)
    assert code == 1 and pass_world["lease"][-1] == "--release"


def test_2526_a_refused_release_is_printed_and_the_exit_unchanged(pass_world, capsys, monkeypatch):
    """REQ-071: brief #2526 edge 7: another holder took the lease meanwhile."""
    import conductor
    import session

    pass_world["records"] = ([], {})

    def quietly(act, *args):
        if act is conductor.lease and args[1] == "--release":
            return 3, "lease: held by c2 until 2026-12-15T10:10:00Z"
        return 0, ""

    monkeypatch.setattr(session, "quietly", quietly)
    code, out = run_pass(pass_world, capsys)
    assert code == 0
    assert "watchdog: lease not released: lease: held by c2 until 2026-12-15T10:10:00Z" in out


def test_2526_a_release_whose_read_fails_is_printed_and_the_exit_unchanged(
    pass_world, capsys, monkeypatch
):
    """REQ-071: fix list comment 7930424753 item 1: `lease` raises `CheckError` when the plan
    issue's comments cannot be read; the release prints it and the pass's own exit stands."""
    import conductor
    import session

    pass_world["records"] = ([], {})

    def quietly(act, *args):
        if act is conductor.lease and args[1] == "--release":
            raise conductor.CheckError("the comments of #61 cannot be read")
        return 0, ""

    monkeypatch.setattr(session, "quietly", quietly)
    code, out = run_pass(pass_world, capsys)
    assert code == 0
    assert "watchdog: lease not released: the comments of #61 cannot be read" in out


def test_2526_no_release_while_a_conductor_of_this_name_runs(pass_world, capsys, monkeypatch):
    """REQ-071: fix list comment 7930424753 item 2: a job of the pass that outlived its lease
    window shares the pass's token; while it runs on this machine the lease is kept for it."""
    import launch

    pass_world["records"] = ([], {})
    alive = [("c1", 4242, pass_world["root"], {"session": "c1"})]
    monkeypatch.setattr(launch, "live_conductors", lambda root: alive)
    code, out = run_pass(pass_world, capsys)
    assert code == 0 and pass_world["lease"][-1] != "--release"
    assert "watchdog: lease kept: conductor c1 still runs on this machine" in out
    alive[:] = [("c2", 4343, None, None)]  # another conductor's run never keeps it
    run_pass(pass_world, capsys)
    assert pass_world["lease"][-1] == "--release"


def test_2526_a_failed_comments_read_gives_no_review_reason_and_says_so(
    pass_world, capsys, monkeypatch
):
    """REQ-071: brief #2526 edge 7: the read failing, the pass's other reasons stand."""
    import conductor

    def broken(root, repo=None):
        raise conductor.CheckError("the comments of #2507 cannot be read")

    monkeypatch.setattr(conductor, "review_records", broken)
    code, out = run_pass(pass_world, capsys)
    assert code == 0 and pass_world["jobs"] == []
    assert "watchdog: no review reason: the comments of #2507 cannot be read" in out


@pytest.mark.parametrize(
    "toml, starts",
    [
        ("", True),
        ('[autopilot]\nmode = "on"\n', True),
        ('[autopilot]\nmode = "assist"\n', True),
        ('[autopilot]\nmode = "assist"\ndaily_budget = 1\n', True),
        ('[autopilot]\nmode = "off"\n', False),
    ],
)
def test_2526_the_review_job_by_autopilot_mode_and_budget(pass_world, capsys, toml, starts):
    """REQ-071: brief #2526 answer 5: `off` starts nothing and still releases the lease; `assist`,
    `on`, no table and a reached budget start the review job (an owner job)."""
    (pass_world["root"] / "agk.toml").write_text(toml, encoding="utf-8")
    code, out = run_pass(pass_world, capsys)
    assert code == 0
    assert bool(pass_world["jobs"]) is starts
    assert (pass_world["lease"][-1] == "--release") is not starts
    if not starts:
        assert "watchdog: review not started: mode off (setting: autopilot.mode)" in out


def test_2526_without_a_plan_issue_no_lease_is_released(pass_world, capsys):
    """REQ-071: brief #2526 answer 5 (`[flow] plan_issue` unset): the take fails, none released."""
    pass_world["take"] = (1, "lease: off (setting: flow.plan_issue)")
    run_pass(pass_world, capsys)
    assert pass_world["lease"] == ["--take"]


@pytest.mark.parametrize("mode", ["solo", "team"])
def test_2526_the_rule_reads_the_same_in_solo_and_team(tmp_path, mode):
    """REQ-071: brief #2526 answer 5 (`review_mode`): the rule reads no setting."""
    import conductor

    (tmp_path / "agk.toml").write_text(f'review_mode = "{mode}"\n', encoding="utf-8")
    assert conductor.review_due(*due_records()) == [2512, 2507]


def test_2526_personal_mode_reads_the_files_forge(tmp_path, monkeypatch):
    """REQ-071: brief #2526 answer 5 (`[personal] forge = "files"`): no `gh`, the forge's."""
    import autopilot
    import conductor

    (tmp_path / "agk.toml").write_text('[personal]\nforge = "files"\n', encoding="utf-8")
    pulls, comments = due_records()
    monkeypatch.setattr(autopilot, "forge_records", lambda root: (pulls, [], comments, None))
    monkeypatch.setattr(conductor.session, "pages", lambda endpoint: pytest.fail(endpoint))
    assert conductor.review_due(*conductor.review_records(tmp_path)) == [2512, 2507]


# --- brief #2628 (ADR-1070): a builder's own leftovers never hold its restart -----------------

REFUSING = """import json, os, subprocess, sys
from pathlib import Path
name = os.environ["AGK_SESSION"]
tree = Path.cwd().parent / f"agk-{name}"
done = subprocess.run(["git", "-C", str(tree), "status", "--porcelain", "--untracked-files=all"],
                      capture_output=True, text=True)
with open(sys.argv[1], "a", encoding="utf-8") as log:
    log.write(json.dumps({"AGK_SESSION": name, "prompt": sys.stdin.read(),
                          "clean": done.returncode == 0 and done.stdout == ""}) + "\\n")
sys.exit(0 if done.returncode == 0 and done.stdout == "" else 2)
"""  # the POSIX adapter's clean-folder check (start-session-local.sh), unchanged: exit 2


@pytest.fixture
def leftovers(world, tmp_path, monkeypatch):
    """One ended builder `name` whose worktree beside the checkout is a git folder, a live take of
    brief #7 and its open pull request #70 labelled `agk:conflict`; the adapter refuses a folder
    with any change, as the POSIX adapter does."""
    import conductor
    import launch

    name = "b-" + conductor.hashlib.sha256(str(tmp_path).encode()).hexdigest()[:8]
    worktree = world["repo"].root.parent / f"agk-{name}"
    worktree.mkdir()
    git_in(worktree, "init", "-q")
    (worktree / ".git" / "info").mkdir(parents=True, exist_ok=True)
    (worktree / ".git" / "info" / "exclude").write_text(
        ".agk-session-pid\n.agk-session-exit\n.agk-session.log\n", encoding="utf-8"
    )
    started = iso(timedelta(hours=-3))
    (worktree / ".agk-session-pid").write_text(
        f"session={name}\npid=4242\nstarted_utc={started}\nbrief=7\n", encoding="utf-8"
    )
    monkeypatch.setattr(launch, "process_alive", lambda pid: False)  # the job ended
    monkeypatch.setattr(launch, "process_table", lambda **_: {})
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "runtime"))
    monkeypatch.setattr(conductor, "lock_base", lambda root: tmp_path / "locks")
    refusing = tmp_path / "refusing.py"
    refusing.write_text(REFUSING, encoding="utf-8")
    toml = world["toml"].replace(
        json.dumps(f"{sys.executable} {tmp_path / 'adapter.py'} {world['log']}"),
        json.dumps(f"{sys.executable} {refusing} {world['log']}"),
    )
    world["repo"].commit({"agk.toml": toml})
    world["repo"].git("update-ref", "refs/remotes/origin/main", "HEAD")
    double = world["stub"]
    double.serve(PLAN, [marker(3)])  # a live conductor holds the lease: only the builders run
    double.serve(
        f"repos/{REPO}/issues/7/comments",
        [comment(1, "builder", f"taken: {name} 2026-11-15", started)],
    )
    head = {"sha": "a" * 40, "ref": "claude/brief-7"}
    double.serve(
        f"repos/{REPO}/pulls",
        [{"number": 70, "state": "open", "body": "Brief: #7", "head": head,
          "labels": [{"name": "agk:conflict"}], "user": {"login": "builder"},
          "created_at": iso(timedelta(hours=-2))}],
    )  # fmt: skip
    double.serve(
        f"repos/{REPO}/commits/{'a' * 40}",
        {"commit": {"committer": {"date": iso(timedelta(hours=-2))}}},
    )
    double.serve(
        f"repos/{REPO}/issues/70/comments",
        [comment(2, "builder", "Report: aaaaaaa ready for review", iso(timedelta(hours=-2)))],
    )
    yield {**world, "name": name, "worktree": worktree}
    shutil.rmtree(worktree, ignore_errors=True)


def builder_pass(leftovers, capsys) -> list[str]:
    import conductor

    conductor.main(["watchdog"], root=leftovers["repo"].root)
    return [x for x in capsys.readouterr().out.splitlines() if x.startswith("watchdog: ")]


def kept_files(leftovers) -> dict[str, str]:
    """Every file below the kept folder of the session, by its name, with its text."""
    import conductor

    base = conductor.leftover_folder(leftovers["repo"].root, leftovers["name"])
    if base is None or not base.is_dir():
        return {}
    return {p.name: p.read_text(encoding="utf-8") for p in base.rglob("*") if p.is_file()}


def test_2628_a_folder_with_only_its_own_leftovers_is_restarted_and_they_are_kept(
    leftovers, capsys
):
    """REQ-057: brief #2628 answers 1 and 5 (the draft body and a report move to a kept folder
    outside the worktree, then the unchanged clean-folder check passes and the job starts)."""
    tree, name = leftovers["worktree"], leftovers["name"]
    (tree / ".pr-body-live.md").write_text("Brief: #7\n", encoding="utf-8")
    (tree / ".report-2620.md").write_text("Report: aaaaaaa ready\n", encoding="utf-8")
    lines = builder_pass(leftovers, capsys)
    assert f"watchdog: builder {name} #7 ended -> restarted" in lines
    got = starts(leftovers)
    assert len(got) == 1 and got[0]["clean"] is True and "resume --pr 70" in got[0]["prompt"]
    assert not (tree / ".pr-body-live.md").exists() and not (tree / ".report-2620.md").exists()
    assert kept_files(leftovers) == {
        ".pr-body-live.md": "Brief: #7\n",
        ".report-2620.md": "Report: aaaaaaa ready\n",
    }
    import conductor

    kept = conductor.leftover_folder(leftovers["repo"].root, name)
    assert str(tree.resolve()) not in str(kept.resolve())  # outside the worktree
    assert str(kept) in got[0]["prompt"]  # answer 2: the next job can read its kept draft
    assert not any(str(kept) in x for x in lines)  # the pass names no path


def test_2628_a_folder_holding_another_untracked_file_is_held_as_today(leftovers, capsys):
    """REQ-057: brief #2628 answer 2 (any other change still refuses and holds; nothing moves)."""
    tree, name = leftovers["worktree"], leftovers["name"]
    (tree / ".pr-body-live.md").write_text("Brief: #7\n", encoding="utf-8")
    (tree / "notes.txt").write_text("a person's work\n", encoding="utf-8")
    lines = builder_pass(leftovers, capsys)
    assert f"watchdog: builder {name} #7 ended -> held (the adapter failed)" in lines
    assert (tree / ".pr-body-live.md").exists() and (tree / "notes.txt").exists()
    assert kept_files(leftovers) == {}
    import conductor

    assert conductor.held_builder_lines(leftovers["repo"].root) == [
        f"NEEDS-YOU: builder {name} #7 held (the adapter failed)"
    ]


def test_2628_a_held_restart_is_retried_once_the_folder_is_clean_and_a_hold_that_stays_is_told_once(
    leftovers, capsys
):
    """REQ-057: brief #2628 answers 1 and 5 (no adapter call while the folder stays dirty; one
    plain owner line for a hold that stays, never twice; the next pass after the clean-up starts
    the job)."""
    tree, name = leftovers["worktree"], leftovers["name"]
    (tree / ".report-70.md").write_text("Report: x\n", encoding="utf-8")
    (tree / "notes.txt").write_text("a person's work\n", encoding="utf-8")
    first = builder_pass(leftovers, capsys)
    assert f"watchdog: builder {name} #7 ended -> held (the adapter failed)" in first
    assert len(starts(leftovers)) == 1  # the adapter was asked once and refused
    assert not any(x.startswith("watchdog: owner: ") for x in first)
    second = builder_pass(leftovers, capsys)
    assert f"watchdog: builder {name} #7 ended -> held (the adapter failed)" in second
    assert len(starts(leftovers)) == 1  # not asked again while the folder is dirty
    told = [x for x in second if x.startswith("watchdog: owner: ")]
    assert told == [
        f"watchdog: owner: builder {name} could not restart for pull request #70 because its "
        "folder holds changes the kit did not make; once that folder is clean the next pass "
        "restarts it."
    ]
    third = builder_pass(leftovers, capsys)
    assert not any(x.startswith("watchdog: owner: ") for x in third)  # told once
    (tree / "notes.txt").unlink()  # the person cleans the folder
    fourth = builder_pass(leftovers, capsys)
    assert f"watchdog: builder {name} #7 ended -> restarted" in fourth
    assert [x["clean"] for x in starts(leftovers)] == [False, True]
    assert kept_files(leftovers) == {".report-70.md": "Report: x\n"}
    import conductor

    assert conductor.held_builder_lines(leftovers["repo"].root) == []


def test_2628_a_running_builder_is_never_touched(leftovers, capsys, monkeypatch):
    """REQ-057: brief #2628 answer 2 (a live builder keeps its files where they are)."""
    import launch

    monkeypatch.setattr(launch, "process_alive", lambda pid: True)
    tree, name = leftovers["worktree"], leftovers["name"]
    (tree / ".pr-body-live.md").write_text("Brief: #7\n", encoding="utf-8")
    lines = builder_pass(leftovers, capsys)
    assert f"watchdog: builder {name} #7 live -> left" in lines
    assert (tree / ".pr-body-live.md").exists() and kept_files(leftovers) == {}
    assert starts(leftovers) == []


def test_2628_two_restarts_in_the_same_minute_keep_both_copies(tmp_path, repo):
    """REQ-057: brief #2628 answer 2 (each move gets its own kept folder; none overwritten)."""
    import conductor

    tree = tmp_path / "agk-b1"
    tree.mkdir()
    git_in(tree, "init", "-q")
    now = conductor.datetime(2026, 12, 25, 9, 30, 15, tzinfo=conductor.UTC)
    (tree / ".pr-body-live.md").write_text("one\n", encoding="utf-8")
    first = conductor.keep_leftovers(repo.root, tree, "b1", now)
    (tree / ".pr-body-live.md").write_text("two\n", encoding="utf-8")
    second = conductor.keep_leftovers(repo.root, tree, "b1", now + timedelta(seconds=20))
    assert first is not None and second is not None and first != second
    assert (first / ".pr-body-live.md").read_text(encoding="utf-8") == "one\n"
    assert (second / ".pr-body-live.md").read_text(encoding="utf-8") == "two\n"
    (tree / ".summary-7.md").write_text("three\n", encoding="utf-8")
    third = conductor.keep_leftovers(repo.root, tree, "b1", now + timedelta(seconds=20))
    assert third not in (first, second)  # the same second still keeps its own copy
    assert conductor.keep_leftovers(repo.root, tree, "b1", now) is None  # nothing left to move


@pytest.mark.parametrize(
    "before, due",
    [
        ({}, True),  # no hold: the start goes ahead as before
        ({"reason": "no room: max_builders or builder_memory_gb"}, True),
        ({"reason": "the adapter failed", "at": 30, "dirty": True}, True),  # cleaned since
        ({"reason": "the adapter failed", "at": 30, "dirty": False}, False),  # within the hour
        ({"reason": "the adapter failed", "at": 61, "dirty": False}, True),
    ],
)
def test_2628_a_failed_start_with_a_clean_folder_is_retried_once_an_hour(tmp_path, before, due):
    """REQ-057: brief #2628 answer 1 (at most once per hour as today, unless the folder was
    cleaned since the failure; a dirty folder is never retried)."""
    import conductor

    tree = tmp_path / "agk-b1"
    tree.mkdir()
    git_in(tree, "init", "-q")
    now = conductor.datetime(2026, 12, 25, 9, 30, tzinfo=conductor.UTC)
    given = dict(before)
    if "at" in given:
        given["at"] = conductor.stamp_of(now - timedelta(minutes=given["at"]))
    assert conductor.retry_due(given, tree, now) is due
    (tree / "notes.txt").write_text("x\n", encoding="utf-8")
    dirty = conductor.retry_due(given, tree, now)
    assert dirty is (given.get("reason") != "the adapter failed")


@pytest.mark.parametrize(
    "name, leftover",
    [
        (".pr-body-live.md", True),
        (".pr-body-2628.md", True),
        (".report-2620.md", True),
        (".question-Q-2628-1.md", True),
        (".summary-70.md", True),
        (".pr-title-2615.txt", True),
        (".pr-report-2620.md", True),
        (".pr-summary-2620.md", True),
        ("notes.txt", False),
        (".agk-session-pid", False),
        ("docs/.report-1.md", False),  # only the folder's own top level
        (".report-1.txt", False),
    ],
)
def test_2628_the_leftover_names(name, leftover):
    """REQ-057: brief #2628 answer 1 (the names the kit's builder writes, and nothing else)."""
    import conductor

    assert conductor.is_leftover(name) is leftover


DRAFT_NAME = re.compile(
    r"(?<![\w./-])\.[a-z][a-z0-9]*(?:-(?:[A-Za-z0-9*]+|<[^<>\s]+>))*\.(?:md|txt)"
)


def builder_texts() -> dict[str, str]:
    """The builder's agent, its runtime prompt, the start texts `launch.py` writes and the
    builder command forms: every text that tells a builder which file to write in its folder."""
    forms = (ROOT / "docs" / "guides" / "session-forms.md").read_text(encoding="utf-8")
    start = forms.index("## Builder command forms")
    end = forms.find("\n## ", start + 1)
    return {
        ".claude/agents/builder.md": (ROOT / ".claude" / "agents" / "builder.md").read_text(
            encoding="utf-8"
        ),
        "kit/templates/runtime/builder.txt": (
            ROOT / "kit" / "templates" / "runtime" / "builder.txt"
        ).read_text(encoding="utf-8"),
        "scripts/agk/launch.py": (SCRIPTS / "launch.py").read_text(encoding="utf-8"),
        "docs/guides/session-forms.md": forms[start : end if end > 0 else None],
    }


def test_2628_every_file_the_builder_is_told_to_write_is_a_leftover():
    """REQ-057: brief #2628 answer 6 (the class stays closed: a draft name that a builder's agent
    or prompt names and the restart's list does not would bring the hold back)."""
    import conductor

    missing = []
    for where, text in builder_texts().items():
        for found in DRAFT_NAME.findall(text):
            name = re.sub(r"<[^<>]+>", "1", found).replace("*", "1")
            if not conductor.is_leftover(name):
                missing.append(f"{where}: {found}")
    assert missing == []
    assert DRAFT_NAME.findall("write `.pr-body-<brief>.md` and .report-<n>.md") == [
        ".pr-body-<brief>.md",
        ".report-<n>.md",
    ]  # the reader finds a name the way a prompt writes it


# --- brief #2634 (ADR-1072): a closed brief is never restarted, a dead take is released ----------

BRIEF = f"repos/{REPO}/issues/7"
OTHER = f"repos/{REPO}/issues/9/comments"


def closed_brief(leftovers, reason: str = "completed") -> None:
    """Brief #7 is closed and its pull request #70 is merged, so no open one is listed."""
    leftovers["stub"].serve(f"repos/{REPO}/pulls", [])
    leftovers["stub"].serve(BRIEF, {"number": 7, "state": "closed", "state_reason": reason})


def other_take(leftovers, *more: dict, minutes: int = 90, login: str = "boss", build="") -> list:
    """The open brief #9 shows `agk:taken` and a take of the same builder name, MINUTES old."""
    said = f"taken: {leftovers['name']} 2026-12-25{build} reserves ADR-1068"
    found = [comment(11, login, said, iso(timedelta(minutes=-minutes))), *more]
    leftovers["stub"].serve(
        f"repos/{REPO}/issues", [{"number": 9, "state": "open", "labels": [{"name": "agk:taken"}]}]
    )
    leftovers["stub"].serve(OTHER, found)
    return found


def posted(leftovers) -> list[str]:
    """The body of each comment the pass posted on brief #9."""
    posts = [c for c in leftovers["stub"].calls() if c[0] == "POST" and c[1] == OTHER]
    return [x.removeprefix("body=") for c in posts for x in c[2] if x.startswith("body=")]


def released(leftovers) -> list[str]:
    return [body.splitlines()[0] for body in posted(leftovers)]


@pytest.mark.parametrize("reason", ["completed", "not_planned"])
def test_2634_a_builder_of_a_closed_brief_is_left_and_its_record_dropped(leftovers, capsys, reason):
    """REQ-057: brief #2634 answers 1, 2 and 5 (merged or not planned: no start, folder free)."""
    closed_brief(leftovers, reason)
    leftovers["stub"].serve(f"repos/{REPO}/issues", [])
    lines = builder_pass(leftovers, capsys)
    assert f"watchdog: builder {leftovers['name']} #7 ended -> left (brief closed)" in lines
    assert starts(leftovers) == []
    assert not (leftovers["worktree"] / ".agk-session-pid").exists()
    assert writes(leftovers["stub"]) == []
    assert not any(x.startswith("watchdog: builder ") for x in builder_pass(leftovers, capsys))


def test_2634_a_dead_take_on_another_brief_is_released_and_that_brief_is_free(leftovers, capsys):
    """REQ-057: brief #2634 answers 1 and 5 (the same pass; `session.live_takes`, which the queue
    reads, then finds no take)."""
    import session

    closed_brief(leftovers)
    taken = other_take(leftovers)
    name = leftovers["name"]
    lines = builder_pass(leftovers, capsys)
    assert f"watchdog: take of #9 by {name} released: no builder works on it" in lines
    assert released(leftovers) == [f"released: {name}"]
    unlabelled = ["DELETE", f"repos/{REPO}/issues/9/labels/agk%3Ataken"]
    assert unlabelled in [c[:2] for c in writes(leftovers["stub"])]
    assert session.live_takes(taken, 9, [], 24) != []
    after = [*taken, comment(12, "boss", posted(leftovers)[0])]
    assert session.live_takes(after, 9, [], 24) == []


def test_2634_a_take_of_one_build_is_released_by_its_build(leftovers, capsys):
    """REQ-057: brief #2634 answer 1 (another build of the brief is not freed with it)."""
    closed_brief(leftovers)
    other_take(leftovers, build=" build (b)")
    builder_pass(leftovers, capsys)
    assert released(leftovers) == [f"released: {leftovers['name']} build (b)"]


def test_2634_a_young_take_is_kept_and_released_by_a_later_pass(leftovers, capsys):
    """REQ-057: brief #2634 answer 2 (a start in progress is not undone; the record stays until
    then, or no later pass would know the name)."""
    closed_brief(leftovers)
    other_take(leftovers, minutes=1)
    builder_pass(leftovers, capsys)
    assert released(leftovers) == [] and starts(leftovers) == []
    assert (leftovers["worktree"] / ".agk-session-pid").exists()
    other_take(leftovers)
    builder_pass(leftovers, capsys)
    assert released(leftovers) == [f"released: {leftovers['name']}"]
    assert not (leftovers["worktree"] / ".agk-session-pid").exists()


def test_2634_a_failed_brief_read_changes_nothing(leftovers, capsys):
    """REQ-057: brief #2634 answers 2 and 5 (the restart goes ahead as before)."""
    leftovers["stub"].serve(f"repos/{REPO}/pulls", [])
    leftovers["stub"].serve(BRIEF, "FAIL")
    lines = builder_pass(leftovers, capsys)
    assert f"watchdog: builder {leftovers['name']} #7 ended -> restarted" in lines
    assert len(starts(leftovers)) == 1 and writes(leftovers["stub"]) == []
    assert (leftovers["worktree"] / ".agk-session-pid").exists()


@pytest.mark.parametrize("unread", [f"repos/{REPO}/issues", OTHER, "user"])
def test_2634_no_take_is_released_on_a_failed_read(leftovers, capsys, unread):
    """REQ-057: brief #2634 answer 2 (and the record stays, so the next pass tries again)."""
    import common

    common.SIGNED_IN.clear()
    closed_brief(leftovers)
    other_take(leftovers)
    leftovers["stub"].serve(unread, "FAIL")
    builder_pass(leftovers, capsys)
    assert writes(leftovers["stub"]) == [] and starts(leftovers) == []
    assert (leftovers["worktree"] / ".agk-session-pid").exists()


def test_2634_a_live_builder_is_never_touched(leftovers, capsys, monkeypatch):
    """REQ-057: brief #2634 answer 2 (closed brief or not: no read of it, no release, no drop)."""
    import launch

    monkeypatch.setattr(launch, "process_alive", lambda pid: True)
    closed_brief(leftovers)
    other_take(leftovers)
    (leftovers["worktree"] / "work.py").write_text("x = 1\n", encoding="utf-8")  # a sign of work
    lines = builder_pass(leftovers, capsys)
    assert f"watchdog: builder {leftovers['name']} #7 live -> left" in lines
    assert writes(leftovers["stub"]) == [] and starts(leftovers) == []
    assert (leftovers["worktree"] / ".agk-session-pid").exists()
    assert BRIEF not in [c[1] for c in leftovers["stub"].calls()]


def test_2634_a_session_at_work_in_the_folder_keeps_its_take(leftovers, capsys):
    """REQ-057: brief #2634 answer 2 (a session a person started by hand writes no record: a
    fresh file in the folder is its sign of work)."""
    closed_brief(leftovers)
    other_take(leftovers)
    (leftovers["worktree"] / "work.py").write_text("x = 1\n", encoding="utf-8")
    builder_pass(leftovers, capsys)
    assert released(leftovers) == [] and starts(leftovers) == []


def test_2634_the_record_of_a_start_made_during_the_pass_is_kept(leftovers, capsys, monkeypatch):
    """REQ-057: brief #2634 answer 2 (the folder's new session is live: its record stays)."""
    import conductor
    import launch

    closed_brief(leftovers)

    def started_meanwhile(*_):
        monkeypatch.setattr(launch, "process_alive", lambda pid: True)
        return [], set()

    monkeypatch.setattr(conductor, "release_dead_takes", started_meanwhile)
    lines = builder_pass(leftovers, capsys)
    assert f"watchdog: builder {leftovers['name']} #7 ended -> left (brief closed)" in lines
    assert (leftovers["worktree"] / ".agk-session-pid").exists()


def test_2634_a_builder_on_the_other_side_of_the_laptop_keeps_its_take(
    leftovers, capsys, monkeypatch
):
    """REQ-057: brief #2634 answers 2 and 4 (WSL 2 and Windows: a job of that name runs there)."""
    import launch

    job = {"session": leftovers["name"], "kind": "build"}
    monkeypatch.setattr(launch, "other_side_jobs", lambda *a, **_: [("windows", job)])
    closed_brief(leftovers)
    other_take(leftovers)
    builder_pass(leftovers, capsys)
    assert released(leftovers) == [] and starts(leftovers) == []


@pytest.mark.parametrize(
    "case", ["another account","another name", "a question", "blocked", "an open pull request"]
)
def test_2634_a_take_that_is_not_dead_is_kept(leftovers, capsys, case):
    """REQ-057: brief #2634 answers 1 and 2 (a release counts only from the take's own account; a
    builder that waits for an answer and one whose pull request is open keep their brief)."""
    closed_brief(leftovers)
    said = {
        "a question": "Question: Q-9-1 which one?",
        "blocked": "Report: none handing over: blocked: the ruling",
    }
    more = [comment(12, "boss", said[case], iso(timedelta(minutes=-60)))] if case in said else []
    other_take(leftovers, *more, login="someone" if case == "another account" else "boss")
    if case == "another name":
        stamp = iso(timedelta(minutes=-90))
        leftovers["stub"].serve(OTHER, [comment(11, "boss", "taken: zz 2026-12-25", stamp)])
    if case == "an open pull request":
        head = {"sha": "b" * 40, "ref": "claude/brief-9"}
        leftovers["stub"].serve(
            f"repos/{REPO}/pulls",
            [{"number": 90, "state": "open", "body": "Brief: #9", "head": head, "labels": [],
              "user": {"login": "boss"}, "created_at": iso(timedelta(hours=-2))}],
        )  # fmt: skip
    builder_pass(leftovers, capsys)
    assert released(leftovers) == [] and starts(leftovers) == []


@pytest.mark.parametrize("alive", [False, True])
@pytest.mark.parametrize("pull_open", [False, True])
@pytest.mark.parametrize("fails", [None, 0, 1, 2])
def test_2634_no_restart_path_starts_a_session_on_a_closed_brief(
    leftovers, capsys, monkeypatch, alive, pull_open, fails
):
    """REQ-057: brief #2634 answer 6 (the class stays closed: ended or idle, with or without an
    open pull request, the first job, the next one, one that failed and one that failed twice)."""
    import conductor
    import launch

    monkeypatch.setattr(launch, "process_alive", lambda pid: alive)
    monkeypatch.setattr(launch, "process_table", lambda **_: {4242: (1, 10)})
    monkeypatch.setattr(launch, "stop_tree", lambda pid, **_: pytest.fail("stopped"))
    monkeypatch.setattr(conductor, "worktree_safe", lambda path: True)
    monkeypatch.setattr(conductor, "two_reads", lambda *a: True)
    double = leftovers["stub"]
    double.serve(f"repos/{REPO}/issues", [])
    double.serve(BRIEF, {"number": 7, "state": "closed", "state_reason": "completed"})
    if pull_open:  # the fixture's #70, with a fix list the builder owes an answer to
        double.serve(
            f"repos/{REPO}/issues/70/comments",
            [comment(2, "builder", "Report: aaaaaaa ready for review", iso(timedelta(hours=-2))),
             comment(3, "boss", "Verdict: fix list aaaaaaa", iso(timedelta(minutes=-90)))],
        )  # fmt: skip
    else:
        double.serve(f"repos/{REPO}/pulls", [])
    if fails is not None:
        job = {"open": False, "head": "0" * 40, "mark": "x", "owed": None, "fails": fails}
        conductor.keep_builder_memo(leftovers["repo"].root, {"jobs": {leftovers["name"]: job}})
    lines = builder_pass(leftovers, capsys)
    state = "idle" if alive else "ended"
    assert f"watchdog: builder {leftovers['name']} #7 {state} -> left (brief closed)" in lines
    assert starts(leftovers) == []
    assert (leftovers["worktree"] / ".agk-session-pid").exists() is alive
