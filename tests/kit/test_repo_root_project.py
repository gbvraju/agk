"""A kit script run from outside every repository finds its project through `AGK_PROJECT` (brief
#2545, ADR-1035; REQ-073).

A cloud session starts in a folder that is no repository and may not `cd` into its project, so
`common.repo_root()` falls back to the clone `AGK_PROJECT` names, and so do the two launcher steps
that read the working folder themselves (`doctor.py --paused`, `autopilot.py jobs`). Inside a
repository nothing changes: the variable is never read. Invented data only, repositories in
temporary folders, a `gh` that always fails and no network."""

from __future__ import annotations

import json
import os
import shutil
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
KIT = ROOT / "scripts" / "agk"
sys.path.insert(0, str(KIT))

import common  # noqa: E402

SETTING = "(setting: AGK_PROJECT)"
OUTSIDE = "not inside a git repository"


def git(cwd: Path, *args: str) -> None:
    who = ("-c", "user.name=example", "-c", "user.email=dev@example.com")
    subprocess.run(["git", *who, *args], cwd=cwd, check=True, capture_output=True)  # nosec B603 B607 - local git


def clone(folder: Path, toml: str = 'default_branch = "main"\n') -> Path:
    """An invented project: a repository with one commit that holds `agk.toml`."""
    folder.mkdir(parents=True)
    git(folder, "init", "-q", "-b", "main")
    git(folder, "remote", "add", "origin", "https://github.com/example-org/demo.git")
    (folder / "agk.toml").write_text(toml, encoding="utf-8")
    git(folder, "add", "agk.toml")
    git(folder, "commit", "-q", "-m", "example")
    git(folder, "update-ref", "refs/remotes/origin/main", "HEAD")
    return folder


@pytest.fixture
def outside(tmp_path: Path, monkeypatch) -> Path:
    """The session's folder: inside no repository, as a cloud session starts."""
    folder = tmp_path / "workspace"
    folder.mkdir()
    monkeypatch.chdir(folder)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.delenv("AGK_PROJECT", raising=False)
    return folder


def script(name: str, *args: str, cwd: Path, kit: Path = KIT, **env: str):
    """A kit script as the job runs it, by its full path, with a `gh` that always fails."""
    stub = cwd.parent / "bin"
    stub.mkdir(exist_ok=True)
    (stub / "gh").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    (stub / "gh").chmod(0o755)
    drop = ("AGK_PROJECT", "AGK_AGENT", "CLAUDE_PLUGIN_ROOT", "GITHUB_REPOSITORY")
    base = {k: v for k, v in os.environ.items() if k not in drop}
    base["PATH"] = f"{stub}{os.pathsep}{base['PATH']}"
    return subprocess.run(  # nosec B603 - the kit's own scripts, no shell
        [sys.executable, str(kit / name), *args],
        cwd=cwd,
        env={**base, **env},
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


# --- answer 1: the fallback root ------------------------------------------------------------------


def test_req073_outside_a_repository_the_root_is_the_clone_agk_project_names(
    tmp_path, outside, monkeypatch
):
    """REQ-073: answers 1 and 4: a git clone holding `agk.toml` is the fallback root."""
    project = clone(tmp_path / "demo")
    monkeypatch.setenv("AGK_PROJECT", str(project))
    assert common.repo_root() == project


@pytest.mark.parametrize("value", [None, ""])
def test_req073_unset_the_refusal_is_todays(outside, monkeypatch, value):
    """REQ-073: answer 1: `AGK_PROJECT` unset (or empty, as the hook reads it): today's error."""
    if value is not None:
        monkeypatch.setenv("AGK_PROJECT", value)
    with pytest.raises(common.CheckError) as err:
        common.repo_root()
    assert str(err.value) == OUTSIDE


@pytest.mark.parametrize("kind", ["missing", "no-git", "no-toml", "link", "relative"])
def test_req073_a_wrong_agk_project_is_refused_naming_the_setting(
    tmp_path, outside, monkeypatch, kind
):
    """REQ-073: answers 1 and 6: anything but a clone holding `agk.toml` is refused naming
    `AGK_PROJECT`, never its value."""
    target = tmp_path / "elsewhere-example"
    if kind == "no-git":
        target.mkdir()
        (target / "agk.toml").write_text("", encoding="utf-8")
    elif kind == "no-toml":
        clone(target)
        (target / "agk.toml").unlink()
    elif kind == "link":
        target.symlink_to(clone(tmp_path / "demo"), target_is_directory=True)
    elif kind == "relative":
        clone(target)
    value = f"../{target.name}" if kind == "relative" else str(target)
    monkeypatch.setenv("AGK_PROJECT", value)
    with pytest.raises(common.CheckError) as err:
        common.repo_root()
    assert SETTING in str(err.value) and target.name not in str(err.value)


@pytest.mark.parametrize("named", ["another", "wrong"])
def test_req073_inside_a_repository_the_working_folder_wins(tmp_path, monkeypatch, named):
    """REQ-073: answers 1 and 6: inside any repository `AGK_PROJECT` is never read, so a laptop is
    unchanged, whatever the variable holds."""
    here = clone(tmp_path / "here")
    (here / "sub").mkdir()
    other = clone(tmp_path / "other") if named == "another" else tmp_path / "nowhere"
    monkeypatch.setenv("AGK_PROJECT", str(other))
    for folder in (here, here / "sub"):
        monkeypatch.chdir(folder)
        assert common.repo_root().resolve() == here.resolve()
        assert common.work_root() == Path.cwd()


def test_req073_a_repository_git_cannot_read_never_falls_back(tmp_path, outside, monkeypatch):
    """REQ-073: answer 1: git also fails inside a repository it refuses to read (another owner, a
    broken `.git`); such a folder is still inside one, so the variable is not read."""
    broken = outside / "broken"
    (broken / ".git").mkdir(parents=True)
    monkeypatch.setenv("AGK_PROJECT", str(clone(tmp_path / "demo")))
    monkeypatch.chdir(broken)
    with pytest.raises(common.CheckError) as err:
        common.repo_root()
    assert str(err.value) == OUTSIDE


# --- answer 5: the jobs reach their passes --------------------------------------------------------


def test_req073_the_conductors_queue_gets_past_its_root(tmp_path, outside):
    """REQ-073: answers 1 and 5: `conductor.py lease --take` run by its full path from the
    session's folder no longer stops at the root; what is left to fail is the stubbed GitHub."""
    project = clone(tmp_path / "demo", 'default_branch = "main"\n\n[flow]\nplan_issue = 7\n')
    args = ("lease", "--take", "conductor-long")
    bare = script("conductor.py", *args, cwd=outside)
    assert bare.returncode == 1 and OUTSIDE in bare.stderr
    out = script("conductor.py", *args, cwd=outside, AGK_PROJECT=str(project))
    assert OUTSIDE not in out.stdout + out.stderr
    assert "GitHub" in out.stdout + out.stderr or "rule" in out.stdout + out.stderr


@pytest.mark.parametrize("paused", [True, False])
def test_req073_the_launchers_pause_check_reads_the_project(tmp_path, outside, paused):
    """REQ-073: answers 4 and 5: `doctor.py --paused --ref origin/main` from outside reads the
    project, so `paused = true` still stops the job."""
    line = "paused = true\n" if paused else ""
    project = clone(tmp_path / "demo", line + 'default_branch = "main"\n')
    args = ("--paused", "--ref", "origin/main")
    out = script("doctor.py", *args, cwd=outside, AGK_PROJECT=str(project))
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == ("agk paused" if paused else "agk not paused")


def test_req073_the_launchers_pass_reads_the_project(tmp_path, outside, monkeypatch):
    """REQ-073: answer 5: `autopilot.py jobs` takes the project as its root, and `--root` wins."""
    import autopilot

    project, other = clone(tmp_path / "demo"), clone(tmp_path / "other")
    seen: list[Path] = []
    monkeypatch.setattr(autopilot, "command", lambda root, args, now: seen.append(root) or 0)
    assert autopilot.main(["jobs"]) == 0  # unset: the working folder, as before
    monkeypatch.setenv("AGK_PROJECT", str(project))
    assert autopilot.main(["jobs"]) == 0
    assert autopilot.main(["jobs", "--root", str(other)]) == 0
    assert seen == [outside, project, other]


@pytest.mark.parametrize(
    ("name", "args"), [("doctor.py", ("--paused",)), ("autopilot.py", ("jobs",))]
)
def test_req073_the_launchers_steps_refuse_a_wrong_agk_project(tmp_path, outside, name, args):
    """REQ-073: answer 4: both name the setting in one line, never its value or a traceback."""
    wrong = tmp_path / "nowhere-example"
    out = script(name, *args, cwd=outside, AGK_PROJECT=str(wrong))
    said = out.stdout + out.stderr
    assert out.returncode != 0 and SETTING in said
    assert wrong.name not in said and "Traceback" not in said


# --- answer 4: the plugin layout ------------------------------------------------------------------


@pytest.mark.parametrize("running", ["0.9.1", "0.9.2"])
def test_req073_from_the_plugin_the_root_is_the_project_clone(tmp_path, outside, running):
    """REQ-073: answer 4: in a clean project the scripts run from the plugin's folder and the
    fallback root is the project; the plugin's pin (ADR-0613) is checked there too."""
    plugin = tmp_path / "plugin-example"
    skip = shutil.ignore_patterns("__pycache__")
    shutil.copytree(KIT, plugin / "scripts" / "agk", ignore=skip)
    (plugin / ".claude-plugin").mkdir()
    manifest = json.dumps({"name": "agk", "version": running})
    (plugin / ".claude-plugin" / "plugin.json").write_text(manifest, encoding="utf-8")
    pin = 'version = "0.9.1"\n\n[kit]\nlayout = "plugin"\nplugin_version = "0.9.1"\n'
    project = clone(tmp_path / "demo", pin)
    kit = plugin / "scripts" / "agk"
    (kit / "probe_example.py").write_text(
        "import common\nprint(common.repo_root())\n", encoding="utf-8"
    )
    out = script("probe_example.py", cwd=outside, kit=kit, AGK_PROJECT=str(project))
    if running == "0.9.1":
        assert out.returncode == 0, out.stderr
        assert out.stdout.strip() == str(project)
    else:
        assert out.returncode == 1 and "(setting: plugin_version)" in out.stderr
        assert out.stdout == ""


# --- answer 8: the class stays closed -------------------------------------------------------------


def test_req073_no_launcher_step_reads_the_working_folder_for_its_root(tmp_path, outside):
    """REQ-073: answer 8: each script the launcher text runs is tried from outside a repository;
    none may stop for want of a project, so a later step cannot bring the fault back."""
    import re

    project = clone(tmp_path / "demo", 'default_branch = "main"\n\n[flow]\nplan_issue = 7\n')
    text = (ROOT / "kit" / "templates" / "runtime" / "launcher.txt").read_text(encoding="utf-8")
    steps = {
        s.replace("<default branch>", "main")
        for s in re.findall(r"`python3 <kit>/([^`]+)`", text)
        if not s.startswith("cloud.py")  # the steward's and the owner's, never the launcher's
    }
    steps = {re.sub(r"--brief N$", "--brief 7", s) for s in steps}
    assert {s.split()[0] for s in steps} == {
        "autopilot.py",
        "conductor.py",
        "doctor.py",
        "session.py",
    }
    for step in sorted(steps):
        name, *args = step.split()
        out = script(name, *args, cwd=outside, AGK_PROJECT=str(project))
        said = out.stdout + out.stderr
        assert OUTSIDE not in said and "path class: git remote" not in said, (step, said)
        assert "usage:" not in said and "Traceback" not in said, (step, said)
