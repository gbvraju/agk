"""Tests of scripts/agk/cloud.py: the cloud loop planned and checked by one command (brief #2491,
ADR-1026; REQ-073).

`cloud.py plan` prints the cloud environments (four since brief #2521) and every AGK task bound
to its environment,
filled from the runtime templates; `cloud.py ids` resolves the task names to ids from a saved task
list; `cloud.py check` reads a saved task list and prints one line per finding. Saved files only:
invented ids, `example.com` and an invented repository; no network.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "agk" / "cloud.py"
REPO = "example-org/demo"
TODAY = "2030-03-20"

BASE_TOML = 'default_branch = "main"\nreview_mode = "solo"\n\n[flow]\nplan_issue = 7\n'


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "demo"
    root.mkdir()
    for args in (
        ("init", "-q", "-b", "main"),
        ("remote", "add", "origin", f"https://github.com/{REPO}.git"),
    ):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)  # nosec B603 B607 - fixed argument list, no shell
    (root / "agk.toml").write_text(BASE_TOML, encoding="utf-8")
    for rel in (
        *(f"kit/templates/runtime/{n}" for n in ("launcher.txt", "conductor.txt", "builder.txt")),
        ".github/workflows/governance.yml",
    ):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, root / rel)  # the installed layout reads the project's copy
    return root


def run(root: Path, *args: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k not in ("GITHUB_REPOSITORY", "AGK_AGENT")}
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(SCRIPT), *args, "--today", TODAY],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )


def settings(root: Path, text: str) -> None:
    (root / "agk.toml").write_text(text, encoding="utf-8")


def plan_json(root: Path) -> dict:
    proc = run(root, "plan", "--json")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return json.loads(proc.stdout)


def task(tid: str, name: str, text: str, **extra) -> dict:
    """One task as a runtime task list prints it (verify: the shape, Q-2491-1)."""
    item = {
        "id": tid,
        "name": name,
        "enabled": extra.pop("enabled", True),
        "cron_expression": extra.pop("cron", None),
        "updated_at": extra.pop("updated", "2030-03-19T10:00:00Z"),
        "job_config": {
            "ccr": {
                "environment_id": extra.pop("env", None),
                "events": [{"data": {"message": {"role": "user", "content": text}}}],
            }
        },
    }
    item.update(extra)
    return item


def env(eid: str, name: str, **variables: str) -> dict:
    return {"environment_id": eid, "name": name, "variables": variables}


def filled(root: Path, name: str) -> str:
    proc = run(root, "plan", "--task", name)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return proc.stdout


def saved(root: Path, tasks: list[dict], environments: list[dict] | None = None) -> Path:
    path = root.parent / "tasks.json"
    data: dict = {"data": tasks}
    if environments is not None:
        data["environments"] = environments
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


ENVS = [
    env("env_s", "AGK steward", AGK_AGENT="steward", AGK_PROJECT="/home/user/demo"),
    env("env_c", "AGK conductor", AGK_AGENT="conductor", AGK_PROJECT="/home/user/demo"),
    env("env_b", "AGK builder", AGK_AGENT="builder", AGK_PROJECT="/home/user/demo"),
    env("env_l", "AGK launcher", AGK_AGENT="launcher", AGK_PROJECT="/home/user/demo"),
]


def healthy(root: Path) -> list[dict]:
    """The five tasks as the plan fills them, with the launcher's ids filled from the list."""
    ids = {
        "AGK conductor": "trig_0c",
        "AGK builder strongest": "trig_0s",
        "AGK builder mid": "trig_0m",
    }
    first = [
        task(tid, name, filled(root, name), env="env_c" if "conductor" in name else "env_b")
        for name, tid in ids.items()
    ]
    listed = saved(root, first, ENVS)
    out = list(first)
    for minute, tid in (("11", "trig_0l1"), ("41", "trig_0l4")):
        name = f"AGK launcher :{minute}"
        proc = run(root, "plan", "--task", name, "--tasks", str(listed))
        assert proc.returncode == 0, proc.stdout + proc.stderr
        out.append(task(tid, name, proc.stdout, env="env_l", cron=f"{minute} * * * *"))
    return out


# --- answer 1: the plan ---------------------------------------------------------------------------


def test_req073_plan_four_environments(project):
    """REQ-073: answer 1, the environments with `AGK_AGENT=<role>` and `AGK_PROJECT`; brief #2521
    answer 3 (ADR-1029) adds the fourth, `AGK launcher`."""
    data = plan_json(project)
    names = [e["name"] for e in data["environments"]]
    assert names == ["AGK steward", "AGK conductor", "AGK builder", "AGK launcher"]
    roles = ("steward", "conductor", "builder", "launcher")
    for item, role in zip(data["environments"], roles, strict=True):
        assert item["variables"]["AGK_AGENT"] == role
        assert item["variables"]["AGK_PROJECT"].endswith("/demo")


def test_req073_plan_one_setup_script_pins_gitleaks_and_installs_the_tools(project):
    """REQ-073: answer 1 (Q-B38-1), one shared setup script: gitleaks at the governance workflow's
    pin and checksum, then `config/ci-tools.txt`; no task text downloads a tool (the builder's own
    `pip install` step stays: `builder.txt` is outside the brief's Touches, and the environment's
    script has already installed the pins)."""
    data = plan_json(project)
    workflow = (ROOT / ".github" / "workflows" / "governance.yml").read_text(encoding="utf-8")
    version = re.search(r"GITLEAKS_VERSION: (\S+)", workflow).group(1)
    checksum = re.search(r"GITLEAKS_SHA256: (\S+)", workflow).group(1)
    script = data["setup_script"]
    assert version in script and checksum in script and "sha256sum --check --strict" in script
    assert "pip install" in script and "config/ci-tools.txt" in script
    for item in data["tasks"]:
        body = item.get("text") or ""
        assert "curl " not in body and "gitleaks_" not in body, item["name"]


def project_folder(data: dict) -> str:
    """The one `AGK_PROJECT` of the plan's environments."""
    folders = {e["variables"]["AGK_PROJECT"] for e in data["environments"]}
    assert len(folders) == 1, folders
    return folders.pop()


def test_req073_plan_the_setup_script_makes_the_clone_first(project):
    """REQ-073: brief #2545 answers 2 and 8 (ADR-1035): the setup script makes the clone every
    environment's `AGK_PROJECT` names, before it needs a file of it, and skips one that exists."""
    data = plan_json(project)
    folder = project_folder(data)
    lines = data["setup_script"].splitlines()
    line = f"[ -d {folder}/.git ] || git clone -q https://github.com/{REPO} {folder}"
    assert lines.count(line) == 1
    at = lines.index(line)
    assert lines[1] == "set -euo pipefail" and at == 2
    assert all(at < i for i, x in enumerate(lines) if "gitleaks" in x or "pip install" in x)
    assert f"  {line}" in run(project, "plan").stdout.splitlines()


def test_req073_the_setup_scripts_clone_line_runs_once(project, tmp_path):
    """REQ-073: brief #2545 answer 6: run twice, the second run makes no clone and goes on."""
    data = plan_json(project)
    folder = project_folder(data)
    line = next(x for x in data["setup_script"].splitlines() if "git clone" in x)
    target, log, stub = tmp_path / "made", tmp_path / "log", tmp_path / "bin"
    stub.mkdir()
    (stub / "git").write_text(
        f'#!/bin/sh\necho "$@" >> {log}\nmkdir -p {target}/.git\n', encoding="utf-8"
    )
    (stub / "git").chmod(0o755)
    body = "set -euo pipefail\n" + line.replace(folder, str(target)) + "\necho after\n"
    for _ in range(2):
        out = subprocess.run(  # nosec B603 B607 - the plan's own line with a stub git
            ["bash", "-c", body],
            capture_output=True,
            text=True,
            env={"PATH": f"{stub}:/usr/bin:/bin"},
        )
        assert out.returncode == 0 and out.stdout == "after\n", out.stderr
    assert log.read_text(encoding="utf-8").count("clone -q") == 1


def refresh_line(folder: str, branch: str = "main") -> str:
    return (
        f"git -C {folder} fetch -q origin && git -C {folder} checkout -q --detach origin/{branch}"
    )


@pytest.mark.parametrize("branch", ["main", "trunk"])
@pytest.mark.parametrize("layout", ["installed", "plugin"])
def test_req073_the_setup_script_refreshes_the_clone(project, branch, layout):
    """REQ-073: brief #2552 answers 1, 4 and 7 (ADR-1039): right after the clone line, the refresh
    line names the same folder, `AGK_PROJECT`, and the project's default branch, in both layouts."""
    version = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))[
        "version"
    ]
    pin = f'plugin_version = "{version}"\n' if layout == "plugin" else ""
    settings(
        project,
        f'version = "{version}"\n'
        + BASE_TOML.replace('"main"', f'"{branch}"')
        + f'\n[kit]\nlayout = "{layout}"\n{pin}',
    )
    data = plan_json(project)
    folder = project_folder(data)
    lines = data["setup_script"].splitlines()
    at = next(i for i, x in enumerate(lines) if "git clone" in x)
    assert folder in lines[at]
    assert lines[at + 1] == refresh_line(folder, branch)


def git(where: Path, *args: str) -> str:
    identity = ("-c", "user.name=Example", "-c", "user.email=dev@example.com")
    return subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *identity, *args], cwd=where, check=True, capture_output=True, text=True
    ).stdout.strip()


def test_req073_the_setup_script_brings_an_old_clone_to_the_default_branch(project, tmp_path):
    """REQ-073: brief #2552 answers 1 and 6: the plan's own two lines, run with a local origin:
    the first session clones, a later one moves the clone to the new head, and a clone whose
    local change is in the way stops the setup."""
    data = plan_json(project)
    folder = project_folder(data)
    source, target = tmp_path / "origin", tmp_path / "made"
    source.mkdir()
    git(source, "init", "-q", "-b", "main")
    (source / "a.txt").write_text("one\n", encoding="utf-8")
    git(source, "add", "a.txt")
    git(source, "commit", "-q", "-m", "one")
    lines = data["setup_script"].splitlines()
    at = next(i for i, x in enumerate(lines) if "git clone" in x)
    body = "\n".join([lines[1], *lines[at : at + 2], "echo after"])
    body = body.replace(f"https://github.com/{REPO}", str(source)).replace(folder, str(target))

    def setup() -> subprocess.CompletedProcess:
        return subprocess.run(  # nosec B603 B607 - the plan's own lines with a local origin
            ["bash", "-c", body], cwd=tmp_path, capture_output=True, text=True
        )

    first = setup()
    assert first.returncode == 0 and first.stdout == "after\n", first.stderr
    assert git(target, "rev-parse", "HEAD") == git(source, "rev-parse", "HEAD")
    (source / "a.txt").write_text("two\n", encoding="utf-8")
    git(source, "commit", "-q", "-am", "two")
    second = setup()
    assert second.returncode == 0, second.stderr
    assert git(target, "rev-parse", "HEAD") == git(source, "rev-parse", "HEAD")
    (source / "a.txt").write_text("three\n", encoding="utf-8")
    git(source, "commit", "-q", "-am", "three")
    (target / "a.txt").write_text("local\n", encoding="utf-8")
    third = setup()
    assert third.returncode != 0 and "after" not in third.stdout
    assert (target / "a.txt").read_text(encoding="utf-8") == "local\n"


def test_req073_the_conductor_and_launcher_texts_run_the_projects_scripts(project):
    """REQ-073: brief #2545 answers 3 and 8: the filled texts define `<kit>` as the scripts of the
    folder `AGK_PROJECT` names (or the plugin's form); no placeholder of it is left."""
    data = plan_json(project)
    folder = project_folder(data)
    for row in data["tasks"]:
        if row["template"] not in ("conductor.txt", "launcher.txt"):
            continue
        assert f"KIT: `<kit>` is `{folder}/scripts/agk`, or " in row["text"], row["name"]
        assert "<AGK_PROJECT>" not in row["text"], row["name"]


def test_req073_plan_five_tasks_each_bound_to_its_environment(project):
    """REQ-073: answer 1, launcher twice, conductor, builder strongest and mid; the steward's own
    task and the owner's chat in `AGK steward`; each with its tier and the AGK plugin."""
    data = plan_json(project)
    rows = {t["name"]: t for t in data["tasks"]}
    assert list(rows) == [
        "AGK launcher :11",
        "AGK launcher :41",
        "AGK conductor",
        "AGK builder strongest",
        "AGK builder mid",
        "AGK steward",
    ]
    expect = {
        "AGK launcher :11": ("AGK launcher", "mid", "launcher.txt"),  # brief #2521 answer 3
        "AGK launcher :41": ("AGK launcher", "mid", "launcher.txt"),
        "AGK conductor": ("AGK conductor", "strongest", "conductor.txt"),
        "AGK builder strongest": ("AGK builder", "strongest", "builder.txt"),
        "AGK builder mid": ("AGK builder", "mid", "builder.txt"),
    }
    for name, (environment, tier, template) in expect.items():
        row = rows[name]
        assert (row["environment"], row["tier"], row["template"]) == (environment, tier, template)
        assert row["plugins"] == ["agk"]
        assert row["text"].startswith(f"Source: kit/templates/runtime/{template} on main ")
        assert f"filled for {REPO} on {TODAY}" in row["text"].splitlines()[0]
    assert rows["AGK steward"]["environment"] == "AGK steward"
    assert data["chat"] == "AGK steward"


def test_req073_plan_fills_repository_branch_and_plan_issue(project):
    """REQ-073: answer 5, the repository from origin, `default_branch` and `[flow] plan_issue`
    are filled into every text; no placeholder of those is left."""
    settings(project, BASE_TOML.replace('"main"', '"trunk"'))
    data = plan_json(project)
    for item in data["tasks"]:
        body = item.get("text")
        if body is None:
            continue
        for placeholder in ("<owner>/<repo>", "<default branch>", "<plan issue>", "<repo>"):
            assert placeholder not in body, (item["name"], placeholder)
        assert REPO in body
    conductor = next(t for t in data["tasks"] if t["name"] == "AGK conductor")["text"]
    assert "origin/trunk" in conductor and "#7" in conductor


def test_req073_plan_without_a_plan_issue_says_none(project):
    """REQ-073: answer 5, `plan_issue` unset: `plan issue: none`, asks on the pull request only."""
    settings(project, 'default_branch = "main"\nreview_mode = "solo"\n')
    proc = run(project, "plan")
    assert proc.returncode == 0, proc.stderr
    assert "plan issue: none" in proc.stdout
    conductor = filled(project, "AGK conductor")
    assert "<plan issue>" not in conductor and "the pull request only" in conductor


def test_req073_plan_refuses_local_mode_naming_execution(project):
    """REQ-073: answer 5 (Q-B38-3), `execution = "local"` refused, naming the setting."""
    settings(project, 'execution = "local"\n' + BASE_TOML)
    proc = run(project, "plan")
    assert proc.returncode == 1
    assert "(setting: execution)" in proc.stdout and "local" not in proc.stdout.split("(")[1]


def test_req073_plan_hosted_mode_prints_the_plan(project):
    """REQ-073: answer 5, `execution = "hosted"` prints the plan as above."""
    settings(project, 'execution = "hosted"\n' + BASE_TOML)
    proc = run(project, "plan")
    assert proc.returncode == 0 and "environment: AGK builder" in proc.stdout


def test_req073_plan_refuses_personal_mode_naming_the_forge(project):
    """REQ-073: answer 5, `[personal] forge = "files"`: no forge to run a loop on."""
    settings(project, BASE_TOML + '\n[personal]\nforge = "files"\n')
    proc = run(project, "plan")
    assert proc.returncode == 1 and "(setting: personal.forge)" in proc.stdout


@pytest.mark.parametrize("layout", ["plugin", "installed"])
def test_req073_plan_is_the_same_in_both_layouts(project, layout):
    """REQ-073: answer 5, `[kit] layout` plugin or installed: the same tasks, the plugin on."""
    version = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))[
        "version"
    ]
    pin = f'plugin_version = "{version}"\n' if layout == "plugin" else ""
    settings(
        project, f'version = "{version}"\n' + BASE_TOML + f'\n[kit]\nlayout = "{layout}"\n{pin}'
    )
    data = plan_json(project)
    assert data["kit"] == layout
    assert len([t for t in data["tasks"] if t.get("template")]) == 5
    assert all(t["plugins"] == ["agk"] for t in data["tasks"])


def test_req073_plan_solo_adds_no_task_and_team_names_the_approvers(project):
    """REQ-073: answer 5, solo adds no task; team names the reviewer accounts of the file."""
    solo = plan_json(project)
    reviewers = project / "config" / "reviewers.yaml"
    reviewers.parent.mkdir()
    reviewers.write_text(
        "version: 1\nverdict_authors: [example-reviewer]\nspec_approvers: [example-owner]\n",
        encoding="utf-8",
    )
    settings(project, BASE_TOML.replace('"solo"', '"team"'))
    team = plan_json(project)
    assert [t["name"] for t in team["tasks"]] == [t["name"] for t in solo["tasks"]]
    assert solo["approvers"] is None
    assert team["approvers"] == {
        "verdict_authors": ["example-reviewer"],
        "spec_approvers": ["example-owner"],
    }


def test_req073_plan_team_with_the_placeholder_is_refused(project):
    """REQ-073: answer 5, `@REPLACE-ME` left in the file: refused naming `config/reviewers.yaml`."""
    reviewers = project / "config" / "reviewers.yaml"
    reviewers.parent.mkdir()
    reviewers.write_text("version: 1\nverdict_authors: ['@REPLACE-ME']\n", encoding="utf-8")
    settings(project, BASE_TOML.replace('"solo"', '"team"'))
    proc = run(project, "plan")
    assert proc.returncode == 1 and "config/reviewers.yaml" in proc.stdout


def test_req073_plan_paused_prints_and_says_the_launcher_fires_nothing(project):
    """REQ-073: answer 5, `paused = true`: the plan and one line more."""
    settings(project, "paused = true\n" + BASE_TOML)
    proc = run(project, "plan")
    assert proc.returncode == 0
    assert "paused: the launcher fires nothing" in proc.stdout


def test_req073_plan_names_the_run_time_settings_in_one_line(project):
    """REQ-073: answer 5, `[autopilot]` and `[flow] max_builders` are the launcher's at run time."""
    proc = run(project, "plan")
    line = next(x for x in proc.stdout.splitlines() if x.startswith("at run time:"))
    assert "[autopilot]" in line and "[flow] max_builders" in line


def test_req073_the_launcher_text_names_tasks_by_name_and_ids_come_from_the_list(project):
    """REQ-073: answers 1 and 8, the launcher names the tasks it fires by name; `ids` and
    `plan --tasks` fill the ids from a saved list, never a literal id in the template."""
    template = (ROOT / "kit" / "templates" / "runtime" / "launcher.txt").read_text(encoding="utf-8")
    assert not re.search(r"\btrig_\w+", template)
    bare = filled(project, "AGK launcher :11")
    for name in ("AGK conductor", "AGK builder strongest", "AGK builder mid"):
        assert f'"{name}"' in bare, name
    assert not re.search(r"\btrig_\w+", bare)
    listed = saved(project, [task("trig_0c", "AGK conductor", f"for {REPO}", env="env_c")])
    ids = run(project, "ids", "--tasks", str(listed))
    assert ids.returncode == 0 and '"AGK conductor": trig_0c' in ids.stdout
    assert '"AGK builder mid": none' in ids.stdout
    full = run(project, "plan", "--task", "AGK launcher :11", "--tasks", str(listed)).stdout
    assert '"AGK conductor" (trig_0c)' in full


# --- answer 2: the check ------------------------------------------------------------------------


def test_req073_check_healthy_wiring_is_ok(project):
    """REQ-073: answer 2, the five tasks as planned, in their environments: `cloud: ok`, exit 0."""
    proc = run(project, "check", "--tasks", str(saved(project, healthy(project), ENVS)))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout.strip().splitlines()[-1] == "cloud: ok"


def test_req073_check_finds_a_missing_task_id(project):
    """REQ-073: answers 2 and 8, the 2026-12-11 case: a launcher names a deleted task's id."""
    tasks = [t for t in healthy(project) if t["name"] != "AGK conductor"]
    proc = run(project, "check", "--tasks", str(saved(project, tasks, ENVS)))
    assert proc.returncode == 1
    assert "missing: trig_0c named by AGK launcher :11" in proc.stdout


def test_req073_check_finds_a_disabled_task_id(project):
    """REQ-073: answer 2, a task id named by a text whose task is disabled."""
    tasks = healthy(project)
    next(t for t in tasks if t["name"] == "AGK builder mid")["enabled"] = False
    proc = run(project, "check", "--tasks", str(saved(project, tasks, ENVS)))
    assert proc.returncode == 1
    assert "disabled: trig_0m named by AGK launcher :41" in proc.stdout


def test_req073_check_finds_a_role_task_with_no_environment(project):
    """REQ-073: answer 2, a role task bound to no environment."""
    tasks = healthy(project)
    tasks[0]["job_config"]["ccr"]["environment_id"] = None
    proc = run(project, "check", "--tasks", str(saved(project, tasks, ENVS)))
    assert proc.returncode == 1 and "no environment: AGK conductor" in proc.stdout


def test_req073_check_finds_an_environment_without_agk_agent(project):
    """REQ-073: answer 2, an environment that sets no `AGK_AGENT`."""
    envs = [*ENVS[:2], env("env_b", "AGK builder", AGK_PROJECT="/home/user/demo")]
    proc = run(project, "check", "--tasks", str(saved(project, healthy(project), envs)))
    assert proc.returncode == 1
    assert "no role: AGK builder of AGK builder strongest sets no AGK_AGENT" in proc.stdout


def test_2521_check_names_a_launcher_left_in_the_conductor_environment(project):
    """REQ-073: brief #2521 answer 3 and edge case 1 (a launcher in another environment:
    `role:`)."""
    tasks = healthy(project)
    launcher = next(t for t in tasks if t["name"] == "AGK launcher :41")
    launcher["job_config"]["ccr"]["environment_id"] = "env_c"
    proc = run(project, "check", "--tasks", str(saved(project, tasks, ENVS)))
    assert proc.returncode == 1
    assert (
        "role: AGK launcher :41 is launcher; its environment's AGK_AGENT names another role"
        in proc.stdout
    )


def test_2521_plan_prints_the_launcher_environment(project):
    """REQ-073: brief #2521 answer 3 (`cloud.py plan` prints the fourth environment)."""
    proc = run(project, "plan")
    assert proc.returncode == 0
    assert "environment: AGK launcher: AGK_AGENT=launcher AGK_PROJECT=" in proc.stdout
    assert "task: AGK launcher :11: environment AGK launcher," in proc.stdout


def test_req073_check_finds_a_stale_text(project):
    """REQ-073: answers 2 and 7, a text filled from an older template: `stale`, with the line."""
    tasks = healthy(project)
    first = tasks[0]["job_config"]["ccr"]["events"][0]["data"]["message"]
    old = re.sub(r"\(template [0-9a-f]+\)", "(template 000000000000)", first["content"], count=1)
    first["content"] = old
    proc = run(project, "check", "--tasks", str(saved(project, tasks, ENVS)))
    assert proc.returncode == 1
    line = next(x for x in proc.stdout.splitlines() if x.startswith("stale: AGK conductor from "))
    assert 'cloud.py plan --task "AGK conductor"' in line


def test_req073_check_finds_an_old_disabled_agk_task(project):
    """REQ-073: answer 2, a disabled AGK task older than 14 days: offered, never deleted."""
    tasks = healthy(project)
    tasks.append(
        task(
            "trig_0o",
            "AGK builder slot 3",
            f"builder for {REPO}",
            enabled=False,
            updated="2030-01-02T00:00:00Z",
        )
    )
    tasks.append(
        task(
            "trig_0n",
            "AGK builder slot 4",
            f"builder for {REPO}",
            enabled=False,
            updated="2030-03-15T00:00:00Z",
        )
    )
    proc = run(project, "check", "--tasks", str(saved(project, tasks, ENVS)))
    assert proc.returncode == 1
    assert "old: AGK builder slot 3" in proc.stdout and "slot 4" not in proc.stdout
    assert "delete" in proc.stdout.split("old: AGK builder slot 3", 1)[1].splitlines()[0]


def test_req073_check_finds_two_enabled_tasks_of_one_role(project):
    """REQ-073: answer 7, two enabled tasks of the same role and environment: `duplicate`."""
    tasks = healthy(project)
    copy = json.loads(json.dumps(next(t for t in tasks if t["name"] == "AGK conductor")))
    copy.update(id="trig_0d", name="AGK conductor copy")
    tasks.append(copy)
    proc = run(project, "check", "--tasks", str(saved(project, tasks, ENVS)))
    assert proc.returncode == 1
    assert "duplicate: AGK conductor and AGK conductor copy" in proc.stdout


def test_req073_check_judges_only_this_repositorys_tasks(project):
    """REQ-073: answer 7, a task of another project, with a missing id, is not judged."""
    tasks = healthy(project)
    other = "Agent: builder\nYou are a builder for example-org/other. Fire trig_0gone."
    tasks.append(task("trig_0x", "Other builder", other, enabled=True))
    proc = run(project, "check", "--tasks", str(saved(project, tasks, ENVS)))
    assert proc.returncode == 0, proc.stdout
    assert "trig_0gone" not in proc.stdout


# --- brief #2552 answer 3 (ADR-1039): a pasted setup script or text that is behind ----------------


def with_script(script: str, only: str | None = None) -> list[dict]:
    """The four environments, SCRIPT as the pasted setup script (of ONLY, when named)."""
    return [{**e, "setup_script": script} if only in (None, e["name"]) else e for e in ENVS]


def test_req073_check_accepts_the_planned_setup_script(project):
    """REQ-073: brief #2552 answer 3, the plan's own script and texts: `cloud: ok`."""
    envs = with_script(plan_json(project)["setup_script"])
    proc = run(project, "check", "--tasks", str(saved(project, healthy(project), envs)))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout.strip() == "cloud: ok"


def test_req073_check_finds_a_setup_script_without_the_refresh_line(project):
    """REQ-073: brief #2552 answers 3 and 7, stale once per environment, never with a value."""
    script = plan_json(project)["setup_script"]
    old = "\n".join(x for x in script.splitlines() if " fetch " not in x)
    envs = with_script(old)
    proc = run(project, "check", "--tasks", str(saved(project, healthy(project), envs)))
    assert proc.returncode == 1
    found = [x for x in proc.stdout.splitlines() if x.startswith("stale: ")]
    names = ("AGK steward", "AGK conductor", "AGK builder", "AGK launcher")
    assert len(found) == len(names)
    for name in names:
        line = next(x for x in found if x.startswith(f"stale: setup script of {name} "))
        assert "cloud.py plan" in line and "/home/user" not in line


def test_req073_check_wants_the_refresh_of_the_projects_default_branch(project):
    """REQ-073: brief #2552 answers 3 and 4, a script that refreshes to another branch, and one
    whose line is commented out, are stale."""
    script = plan_json(project)["setup_script"]
    for bad in (script.replace("origin/main", "origin/old"), script.replace("git -C", "# git -C")):
        envs = with_script(bad, only="AGK conductor")
        proc = run(project, "check", "--tasks", str(saved(project, healthy(project), envs)))
        assert proc.returncode == 1
        assert "stale: setup script of AGK conductor " in proc.stdout


def test_req073_check_says_when_no_setup_script_was_saved(project):
    """REQ-073: brief #2552 answer 3, a list with no setup script is not called checked."""
    proc = run(project, "check", "--tasks", str(saved(project, healthy(project), ENVS)))
    assert proc.returncode == 0
    assert "setup script: not in the saved list for " in proc.stdout


def test_req073_check_judges_no_other_projects_setup_script(project):
    """REQ-073: brief #2552 answer 3, an environment of another project is not judged."""
    other = {
        **env("env_x", "Other", AGK_AGENT="builder", AGK_PROJECT="/home/user/other"),
        "setup_script": "#!/bin/bash\n",
    }
    envs = [*with_script(plan_json(project)["setup_script"]), other]
    proc = run(project, "check", "--tasks", str(saved(project, healthy(project), envs)))
    assert proc.returncode == 0, proc.stdout


@pytest.mark.parametrize("sealed", [True, False])
def test_req073_check_finds_a_text_with_a_clone_step(project, sealed):
    """REQ-073: brief #2552 answers 3 and 7, a pasted text that still makes a clone is stale, with
    the template's current seal or an older one."""
    tasks = healthy(project)
    item = next(t for t in tasks if t["name"] == "AGK conductor")
    message = item["job_config"]["ccr"]["events"][0]["data"]["message"]
    message["content"] += f"\nRun `git clone -q https://github.com/{REPO} /srv/second`.\n"
    if not sealed:
        message["content"] = re.sub(
            r"\(template [0-9a-f]+\)", "(template 000000000000)", message["content"], count=1
        )
    proc = run(project, "check", "--tasks", str(saved(project, tasks, ENVS)))
    assert proc.returncode == 1
    found = [x for x in proc.stdout.splitlines() if x.startswith("stale: AGK conductor ")]
    assert len(found) == 1 and "holds a clone step" in found[0]
    assert 'cloud.py plan --task "AGK conductor"' in found[0] and "/srv" not in proc.stdout


@pytest.mark.parametrize("content", ["not json", '{"something": 1}', "[1, 2]"])
def test_req073_check_an_unreadable_list_exits_2_naming_tasks(project, content):
    """REQ-073: answer 7, a list that cannot be read or is not the runtime's form: exit 2."""
    path = project.parent / "tasks.json"
    path.write_text(content, encoding="utf-8")
    proc = run(project, "check", "--tasks", str(path))
    assert proc.returncode == 2 and "(--tasks)" in proc.stdout


def test_req073_check_with_no_list_file_exits_2(project):
    proc = run(project, "check", "--tasks", str(project.parent / "absent.json"))
    assert proc.returncode == 2 and "(--tasks)" in proc.stdout


def test_req073_the_script_makes_no_network_call_and_changes_no_task():
    """REQ-073: the brief's plan line, saved files only; the script creates, fires and deletes
    no task and imports no network module."""
    source = SCRIPT.read_text(encoding="utf-8")
    for word in (
        "urllib",
        "http.client",
        "socket",
        "requests",
        'subprocess.run(["gh"',
        "RemoteTrigger",
    ):
        assert word not in source, word


def test_req073_the_guide_and_reference_name_the_command():
    """REQ-073: answer 4, the guide; the reference names the new installed script."""
    guide = (ROOT / "docs" / "guides" / "cloud.md").read_text(encoding="utf-8")
    for words in (
        "AGK steward",
        "AGK conductor",
        "AGK builder",
        "cloud.py plan",
        "cloud.py check",
        "--pr <n> --owner",
        'execution = "local"',
        "Q-B38-2",
    ):
        assert words in guide, words
    reference = (ROOT / "docs" / "guides" / "reference.md").read_text(encoding="utf-8")
    assert "python3 scripts/agk/cloud.py plan" in reference
    assert "python3 scripts/agk/cloud.py check --tasks FILE" in reference
    readme = (ROOT / "kit" / "templates" / "runtime" / "README.md").read_text(encoding="utf-8")
    assert "cloud.py plan" in readme and "cloud.py check" in readme


# --- the kit's own repository runs hosted and starts builders by name (brief #2508, ADR-1028) ----

OWN_TOML = ROOT / "agk.toml"


def own_settings() -> dict:
    import tomllib

    return tomllib.loads(OWN_TOML.read_text(encoding="utf-8"))


def test_req073_the_kits_own_settings_are_planned_by_the_cloud_loop(project):
    """REQ-073: brief #2508 answer 8, this repository's own `agk.toml` is not refused by
    `cloud.py plan`, and no builder waits on a slot task that the cloud loop never runs."""
    own = own_settings()
    flow = own.get("flow", {})
    settings(project, f'execution = "{own.get("execution", "hosted")}"\n' + BASE_TOML)
    proc = run(project, "plan")
    assert proc.returncode == 0 and "environment: AGK builder" in proc.stdout, (
        "brief #2508: the kit's own repository runs its loop in the cloud, so `cloud.py plan` "
        "must not refuse its agk.toml (setting: execution); " + proc.stdout
    )
    assert flow.get("builder_start", "start") != "assign", (
        "brief #2508: no `[flow] builder_slots` task runs in the cloud, so an `Assign:` line "
        "would hold its brief forever (setting: flow.builder_start)"
    )


def test_req073_the_kits_own_settings_pass_the_slot_schedule_check(tmp_path):
    """REQ-073: brief #2508 answer 7, the `slot-schedule` FAIL of `doctor.py` goes away."""
    sys.path.insert(0, str(ROOT / "scripts" / "agk"))
    import doctor

    flow = own_settings().get("flow", {})
    (tmp_path / "agk.toml").write_text(
        f'[flow]\nbuilder_start = "{flow.get("builder_start", "start")}"\nbuilder_slots = 2\n',
        encoding="utf-8",
    )

    class NoReads:
        repo = REPO

        def get(self, name: str, path: str, not_found=None):
            raise AssertionError(f"brief #2508: read {path} under builder_start start")

    assert doctor.slot_schedule_result(tmp_path, NoReads()).status == "ok"


@pytest.fixture
def plan_proj(repo, tmp_path):
    from test_session import REPO as PLAN_REPO
    from test_session import Stub

    repo.git("remote", "add", "origin", f"https://github.com/{PLAN_REPO}.git")
    repo.write("config/reviewers.yaml", "version: 1\nverdict_authors: [boss, second]\n")
    repo.write("config/protected-paths.txt", "config/\nscripts/agk/\n")
    return repo, Stub(tmp_path)


def test_req073_a_pending_assign_holds_no_brief_under_the_kits_own_builder_start(plan_proj):
    """REQ-073: brief #2508 answer 5, with this repository's `builder_start`, a pending
    `Assign:` line to a slot that no task runs still leaves its brief in the plan."""
    from test_session import ISSUES, comment, issue, listing
    from test_session_flow import brief
    from test_session_plan import data, free

    proj, stub = plan_proj
    start = own_settings().get("flow", {}).get("builder_start", "start")
    proj.write("agk.toml", f'[flow]\nbuilder_start = "{start}"\nbuilder_slots = 2\n')
    labels = [{"name": "agk-conductor"}]
    board = {"number": 61, "title": "assignments", "body": "", "labels": labels}
    listing(stub, [issue(7, brief("src/f7.py")), board])
    free(stub, 7)
    stub.serve(f"{ISSUES}/61/comments", [comment(11, "boss", "Assign: s2 #7")])
    found = data(proj, stub)
    assert [s["brief"] for s in found["start"]] == [7], (
        "brief #2508: a pending `Assign:` held the brief (setting: flow.builder_start)"
    )
