"""The cloud launcher's own guard and the cloud update by `git -C` (brief #2521, ADR-1029; REQ-073).

`AGK_AGENT=launcher` is a role of its own: the plugin's hook runs `conductor_guard.py --launcher`,
which allows exactly the launcher's steps, each alone, and refuses every other command, write and
edit naming the setting `AGK_AGENT` (answer 1). A cloud job updates its clone with `git -C <folder>`
forms, never with a `cd` the cloud shell does not keep (answer 2). Invented data only (example
repository `o/r`); no network: every clone is a folder with a written git config."""

from __future__ import annotations

import json
import os
import shutil
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / ".claude" / "hooks" / "conductor_guard.py"
SETTING = "(setting: AGK_AGENT)"
CONDUCTOR_MARK = "conductor guard rule 6"
SCRIPTS = ("doctor.py", "session.py", "autopilot.py", "conductor.py")
TIME = "2026-01-02T03:04:05Z"
STARTED = f"Started: cb7r {TIME} by the launcher (handover)"


def run_hook(payload: dict, project: Path, *args: str) -> subprocess.CompletedProcess:
    env = {"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": str(project), "HOME": str(project)}
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(HOOK), *args],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
    )


def denial(proc: subprocess.CompletedProcess) -> str | None:
    assert proc.returncode == 0, proc.stderr
    if not proc.stdout.strip():
        return None
    out = json.loads(proc.stdout)["hookSpecificOutput"]
    assert out["permissionDecision"] == "deny"
    return out["permissionDecisionReason"]


def bash(command: str, cwd: Path) -> dict:
    return {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)}


def with_scripts(folder: Path) -> None:
    (folder / "scripts" / "agk").mkdir(parents=True, exist_ok=True)
    for name in SCRIPTS:
        (folder / "scripts" / "agk" / name).write_text("# invented\n", encoding="utf-8")


def a_clone(folder: Path, url: str, extra: str = "") -> Path:
    """A folder with an origin remote of its own and the four launcher scripts (no network)."""
    (folder / ".git" / "hooks").mkdir(parents=True)
    (folder / ".git" / "hooks" / "post-checkout.sample").write_text("#!/bin/sh\n", encoding="utf-8")
    (folder / ".git" / "config").write_text(
        f'[remote "origin"]\n\turl = {url}\n{extra}', encoding="utf-8"
    )
    with_scripts(folder)
    return folder


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    root.mkdir()
    (root / ".git").mkdir()
    (root / ".git" / "config").write_text(
        '[remote "origin"]\n\turl = https://github.com/o/r.git\n', encoding="utf-8"
    )
    with_scripts(root)
    return root


@pytest.fixture
def fresh(tmp_path: Path) -> Path:
    """A shallow-clone-like checkout of this repository outside the project."""
    return a_clone(tmp_path / "jobs" / "r", "https://github.com/o/r")


def launcher_ok(project: Path, command: str, cwd: Path | None = None) -> bool:
    return denial(run_hook(bash(command, cwd or project), project, "--launcher")) is None


def launcher_forms(project: Path, fresh: Path) -> list[str]:
    kit = f"{fresh}/scripts/agk"
    return [
        f"git clone -q --depth 50 https://github.com/o/r {fresh.parent}/new",
        f"git -C {fresh} fetch -q origin",
        f"git -C {fresh} checkout -q --detach origin/main",
        f"python3 {kit}/doctor.py --paused --ref origin/main",
        f"python3 {kit}/session.py plan",
        f"python3 {kit}/autopilot.py jobs --claim",
        f"python3 {kit}/session.py kind --brief 7",
        f"python3 {kit}/conductor.py sweep",
        f"gh api --method POST repos/o/r/issues/7/comments -f 'body={STARTED}'",
        "date -u",  # the <UTC time> of steps 3 to 6 (principle 10)
        "date -u +%Y-%m-%dT%H:%M:%SZ",
    ]


def test_answer1_each_launcher_step_is_allowed_alone(project, fresh):
    """REQ-073: brief #2521 answer 1 (the launcher's own steps, each a command of its own)."""
    for command in launcher_forms(project, fresh):
        assert launcher_ok(project, command), command


def test_answer1_the_projects_own_scripts_are_allowed_too(project):
    """REQ-073: brief #2521 answer 1 (`<kit>` is `scripts/agk` of the project as well)."""
    assert launcher_ok(project, "python3 scripts/agk/session.py plan")
    assert launcher_ok(project, "python3 scripts/agk/session.py kind --brief 12")


def test_answer1_the_started_line_of_the_silent_net_is_allowed(project):
    """REQ-073: brief #2521 answer 1 (step 6 posts `(handover)` or `(silent)`)."""
    body = f"Started: cb12br {TIME} by the launcher (silent)"
    post = f"gh api --method POST repos/o/r/issues/12/comments -f 'body={body}'"
    assert launcher_ok(project, post)


@pytest.mark.parametrize(
    "command",
    [
        "git push origin HEAD:main",
        "git fetch -q origin",  # the bare forms are the laptop's, not the launcher's
        "git checkout -q --detach origin/main",
        "cd {fresh}",
        "git -C {fresh} pull -q",
        "git -C {fresh} fetch -q origin main",
        "git -C {fresh} checkout -q --detach origin/other",
        "git -C {project} checkout -q --detach origin/main",
        "git -C {project} fetch -q origin",
        "python3 {kit}/doctor.py --paused --ref origin/other",
        "python3 {kit}/doctor.py --paused",
        "python3 {kit}/session.py plan --json",
        "python3 {kit}/session.py claim --session x --brief 7",
        "python3 {kit}/session.py kind --brief x",
        "python3 {kit}/autopilot.py jobs",
        "python3 {kit}/conductor.py sweep --all",
        "python3 {kit}/conductor.py watch",
        "python3 {kit}/other.py plan",  # a script not on the list
        "python {kit}/session.py plan",
        "python3 {kit}/session.py plan && echo x",
        "gh api --method POST repos/o/r/issues/7/comments -f 'body=Verdict: cleared'",
        "gh api --method POST repos/o/r/issues/7/comments -f 'body=Started: cb7 now'",
        "gh api --method POST repos/o/other/issues/7/comments -f 'body=" + STARTED + "'",
        "gh api --method PATCH repos/o/r/issues/7 -f state=closed",
        "gh api repos/o/r/pulls/7",
        "date",
        "date -s 2026-01-01",
        "ls",
    ],
)
def test_answer1_every_other_command_is_refused_naming_the_setting(project, fresh, command):
    """REQ-073: brief #2521 answer 1 (exactly the launcher's list; the refusal names
    `AGK_AGENT`)."""
    line = command.format(fresh=fresh, project=project, kit=f"{fresh}/scripts/agk")
    found = denial(run_hook(bash(line, project), project, "--launcher"))
    assert found is not None and SETTING in found, line


def test_answer1_a_script_of_a_foreign_clone_is_refused(project, tmp_path):
    """REQ-073: brief #2521 answers 1 and 2 (a clone of another repository runs nothing)."""
    other = a_clone(tmp_path / "other" / "r", "https://github.com/o/other")
    for command in (
        f"python3 {other}/scripts/agk/session.py plan",
        f"git -C {other} fetch -q origin",
        f"git -C {other} checkout -q --detach origin/main",
    ):
        assert not launcher_ok(project, command), command


def test_answer1_a_linked_script_in_the_clone_is_refused(project, fresh, tmp_path):
    """REQ-073: brief #2521 answer 1 (the clone's own regular file, never a link)."""
    target = fresh / "scripts" / "agk" / "session.py"
    target.unlink()
    elsewhere = tmp_path / "elsewhere.py"
    elsewhere.write_text("# invented\n", encoding="utf-8")
    os.symlink(elsewhere, target)
    assert not launcher_ok(project, f"python3 {fresh}/scripts/agk/session.py plan")


@pytest.mark.parametrize("tool", ["Write", "Edit", "MultiEdit", "NotebookEdit", "PowerShell"])
def test_answer1_writes_edits_and_powershell_are_refused(project, tmp_path, tool):
    """REQ-073: brief #2521 answer 1 (no write anywhere, a scratch folder included)."""
    payload = {
        "tool_name": tool,
        "tool_input": {"file_path": str(Path(tempfile_dir()) / "agk-conductor-x" / "a.md")},
        "cwd": str(project),
    }
    found = denial(run_hook(payload, project, "--launcher"))
    assert found is not None and SETTING in found


def tempfile_dir() -> str:
    import tempfile  # noqa: PLC0415 - the system temp folder the scratch rule names

    return tempfile.gettempdir()


def test_answer1_the_launcher_steps_stay_refused_for_the_conductor(project, fresh):
    """REQ-073: brief #2521 answer 1 (the supervisor's claims are not the conductor's)."""
    kit = f"{fresh}/scripts/agk"
    for command in (
        f"python3 {kit}/doctor.py --paused --ref origin/main",
        f"python3 {kit}/autopilot.py jobs --claim",
        "python3 scripts/agk/autopilot.py jobs --claim",
        "python3 scripts/agk/session.py kind --brief 7",
    ):
        found = denial(run_hook(bash(command, project), project))
        assert found is not None and CONDUCTOR_MARK in found, command


def test_answer2_the_conductor_updates_its_clone_with_git_c(project, fresh):
    """REQ-073: brief #2521 answer 2 (the `git -C` forms for the conductor too; the bare forms stay
    for a laptop)."""
    for command, cwd in (
        (f"git -C {fresh} fetch -q origin", project),
        (f"git -C {fresh} checkout -q --detach origin/main", project),
        ("git fetch -q origin", project),
        ("git checkout -q --detach origin/main", fresh),
        (f"cd {fresh}", project),
    ):
        assert denial(run_hook(bash(command, cwd), project)) is None, command


def test_answer2_the_checkout_follows_the_default_branch(project, fresh):
    """REQ-073: brief #2521 answer 2 (`origin/<default branch>`, the project's `default_branch`)."""
    (project / "agk.toml").write_text('default_branch = "trunk"\n', encoding="utf-8")
    assert launcher_ok(project, f"git -C {fresh} checkout -q --detach origin/trunk")
    assert not launcher_ok(project, f"git -C {fresh} checkout -q --detach origin/main")
    kit = f"{fresh}/scripts/agk"
    assert launcher_ok(project, f"python3 {kit}/doctor.py --paused --ref origin/trunk")


@pytest.mark.parametrize(
    "extra",
    ["[core]\n\thooksPath = /x\n", '[filter "x"]\n\tsmudge = x\n'],
)
def test_edge_a_clone_that_runs_code_of_its_own_is_refused(project, tmp_path, extra):
    """REQ-073: brief #2521 edge case 2 (`runs_no_code`, as today, for `git -C` and its scripts)."""
    hooked = a_clone(tmp_path / "hooked" / "r", "https://github.com/o/r", extra)
    for command in (
        f"git -C {hooked} fetch -q origin",
        f"git -C {hooked} checkout -q --detach origin/main",
        f"python3 {hooked}/scripts/agk/session.py plan",
    ):
        assert not launcher_ok(project, command), command
        assert denial(run_hook(bash(command, project), project)) is not None, command


def test_edge_a_non_sample_hook_refuses_the_git_c_checkout(project, fresh):
    """REQ-073: brief #2521 edge case 2 (a hook that would run on the checkout)."""
    (fresh / ".git" / "hooks" / "post-checkout").write_text("#!/bin/sh\n", encoding="utf-8")
    assert not launcher_ok(project, f"git -C {fresh} checkout -q --detach origin/main")


def test_an_unknown_argument_fails_closed(project):
    """REQ-073: brief #2521 answer 1 (only `--launcher` and `--shadow` are modes)."""
    found = denial(run_hook(bash("git fetch origin", project), project, "--other"))
    assert found is not None


# --- the plugin's hook: the role and the canary (answers 1 and 3) -------------------------------


@pytest.fixture(scope="module")
def plugin(tmp_path_factory) -> Path:
    stub = tmp_path_factory.mktemp("plugin")
    for part in (".claude-plugin", ".claude/hooks", ".claude/agents", "scripts/agk"):
        shutil.copytree(ROOT / part, stub / part, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(ROOT / ".claude" / "settings.json", stub / ".claude" / "settings.json")
    return stub


def plugin_pre(plugin: Path, root: Path, command: str, role: str) -> str | None:
    base = {
        k: v
        for k, v in os.environ.items()
        if k not in ("CLAUDE_CODE_REMOTE", "AGK_AGENT", "AGK_PROJECT")
    }
    env = {**base, "CLAUDE_PROJECT_DIR": str(root), "HOME": str(root), "AGK_AGENT": role}
    payload = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "tool_input": {"command": command},
        "cwd": str(root),
    }
    proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(plugin / ".claude" / "hooks" / "plugin_hooks.py"), "pre"],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
        cwd=root,
    )
    return denial(proc)


def clean_project(base: Path) -> Path:
    root = base / "clean"
    root.mkdir()
    (root / "agk.toml").write_text('[kit]\nlayout = "plugin"\n', encoding="utf-8")
    (root / ".git").mkdir()
    (root / ".git" / "config").write_text(
        '[remote "origin"]\n\turl = https://github.com/o/r.git\n', encoding="utf-8"
    )
    return root


def test_answer1_launcher_is_a_role_whose_canary_names_it(tmp_path, plugin):
    """REQ-073: brief #2521 answers 1 and 3 (the launcher's canary expects `guard active:
    launcher`)."""
    root = clean_project(tmp_path)
    assert plugin_pre(plugin, root, "agk-guard-canary", "launcher") == (
        f"guard active: launcher, project {root}"
    )


def test_answer1_the_plugin_runs_the_launcher_guard(tmp_path, plugin):
    """REQ-073: brief #2521 answer 1 (a launcher command allowed under `launcher`, refused under
    `conductor`; any other command refused under `launcher`, naming the setting)."""
    root = clean_project(tmp_path)
    fresh = a_clone(tmp_path / "jobs" / "r", "https://github.com/o/r")
    claim = f"git -C {fresh} checkout -q --detach origin/main"
    assert plugin_pre(plugin, root, claim, "launcher") is None
    assert plugin_pre(plugin, root, claim, "conductor") is None  # answer 2: both cloud roles
    jobs = "python3 scripts/agk/autopilot.py jobs --claim"
    (root / "scripts" / "agk").mkdir(parents=True)
    (root / "scripts" / "agk" / "autopilot.py").write_text("# invented\n", encoding="utf-8")
    assert plugin_pre(plugin, root, jobs, "launcher") is None
    found = plugin_pre(plugin, root, jobs, "conductor")
    assert found is not None and CONDUCTOR_MARK in found
    found = plugin_pre(plugin, root, "git push origin HEAD:main", "launcher")
    assert found is not None
