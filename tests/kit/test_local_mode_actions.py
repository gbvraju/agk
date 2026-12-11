"""Brief #2412 (REQ-039 AC5, ADR-0653 decision 4, amendment 190 build (c)): one command,
`local_mode.py actions full|events|off [--write]`, prints and, run by a person, makes the call of
the repository variable AGK_ACTIONS and the enable or disable of each kit workflow for the value;
`enter` and `leave` keep the variable in step. Saved API answers (`--api-dir`), no network, no
`gh`, invented names only. REQ-039 AC5"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

import pytest

import config

REPO = "octo/project"
VAR = f"/repos/{REPO}/actions/variables"
KIT_ROOT = Path(__file__).resolve().parents[2]


def clean() -> str:
    """A clean-layout table pinned to the running kit's version, read when a test runs (a stripped
    copy that only collects has no agk.toml)."""
    version = tomllib.loads((KIT_ROOT / "agk.toml").read_text(encoding="utf-8"))["version"]
    return f'version = "{version}"\n[kit]\nlayout = "plugin"\nplugin_version = "{version}"\n'


LOCAL = 'default_branch = "main"\nrequired_checks = ["governance"]\nexecution = "local"\n'


def workflow(wid: int, name: str, state: str, updated: str = "2026-12-01T09:00:00Z") -> dict:
    return {
        "id": wid,
        "name": name.removesuffix(".yml"),
        "path": f".github/workflows/{name}",
        "state": state,
        "updated_at": updated,
    }


def kit(state: str = "active", missing: tuple[str, ...] = ()) -> list[dict]:
    """The nine kit workflows (ids 201 on) in STATE, without MISSING, and one of the project."""
    flows = [
        workflow(201 + i, name, state)
        for i, name in enumerate(config.KIT_WORKFLOWS)
        if name not in missing
    ]
    return [*flows, workflow(301, "project-build.yml", state)]


def wid(name: str) -> int:
    return 201 + config.KIT_WORKFLOWS.index(name)


def api(tmp_path: Path, flows: list[dict], variable: str | None = None, **extra) -> Path:
    folder = tmp_path / "api"
    folder.mkdir(exist_ok=True)
    data = {"workflows": {"total_count": len(flows), "workflows": flows}, **extra}
    if variable is not None:
        data["variable"] = {"name": "AGK_ACTIONS", "value": variable}
    for name, value in data.items():
        (folder / f"{name}.json").write_text(json.dumps(value), encoding="utf-8")
    return folder


def refuse(folder: Path, name: str, status: int = 403) -> None:
    (folder / f"{name}.json").unlink(missing_ok=True)
    (folder / f"{name}.status").write_text(f"{status}\n", encoding="utf-8")


def calls(folder: Path) -> list[str]:
    log = folder / "calls.log"
    return log.read_text(encoding="utf-8").splitlines() if log.is_file() else []


def switch(repo, folder: Path, *args: str, toml: str = LOCAL, worktree: str | None = None):
    """agk.toml TOML on origin/main (WORKTREE in the work tree when given); run as a person."""
    repo.commit({"agk.toml": toml}, "setting")
    repo.git("update-ref", "refs/remotes/origin/main", "HEAD")
    if worktree is not None:
        repo.write("agk.toml", worktree)
    return repo.run("local_mode.py", *args, "--repo", REPO, "--api-dir", str(folder), CLAUDECODE="")


def with_value(value: str, base: str = LOCAL) -> str:
    return f'{base}actions = "{value}"\n'


# --- answers 1 and 10: the kit's workflows ------------------------------------------------------


def test_the_switch_reads_the_kit_workflows_of_the_manifest_plus_the_tag_check():
    """REQ-039 AC5: brief #2412 answers 1 and 10 (one tuple, compared with kit/manifest.json)."""
    manifest = (KIT_ROOT / "kit" / "manifest.json").read_text(encoding="utf-8")
    installed = set(re.findall(r'"\.github/workflows/([^"/]+\.yml)"', manifest))
    assert set(config.KIT_WORKFLOWS) == installed | {"agk-tag.yml"}
    source = (KIT_ROOT / "scripts" / "agk" / "local_mode.py").read_text(encoding="utf-8")
    assert "KIT_WORKFLOWS" in source and "actions_kept" in source


# --- answers 2 and 3: each value's calls --------------------------------------------------------


def test_events_dry_run_prints_each_call_and_changes_nothing(repo, tmp_path):
    """REQ-039 AC5: brief #2412 answers 2 and 3 (events keeps the router and the merger)."""
    folder = api(tmp_path, kit())
    proc = switch(repo, folder, "actions", "events", toml=with_value("events"))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert calls(folder) == []
    out = proc.stdout
    for name in config.KIT_WORKFLOWS:
        if name in ("agk-route.yml", "merger.yml"):
            assert f"in step: {name}" in out, name
        else:
            assert f"workflows/{wid(name)}/disable" in out, name
    assert "project-build" not in out and "/301/" not in out
    assert (
        f"gh api --method POST repos/{REPO}/actions/variables -f name=AGK_ACTIONS -f value=events"
        in out
    )


def test_off_write_disables_every_kit_workflow_and_patches_the_variable(repo, tmp_path):
    """REQ-039 AC5: brief #2412 answers 2 and 3 (off: none enabled; PATCH when it exists)."""
    folder = api(tmp_path, kit(), variable="events")
    proc = switch(repo, folder, "actions", "off", "--write", toml=with_value("off"))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    log = calls(folder)
    assert sorted(c for c in log if c.startswith("PUT ")) == sorted(
        f"PUT /repos/{REPO}/actions/workflows/{wid(n)}/disable" for n in config.KIT_WORKFLOWS
    )
    assert f"PATCH {VAR}/AGK_ACTIONS value=off" in log
    assert not any("/301/" in c for c in log), log


def test_full_write_enables_every_kit_workflow_and_deletes_the_variable(repo, tmp_path):
    """REQ-039 AC5: brief #2412 answer 3 and Q-1555c-1 (full deletes the variable)."""
    folder = api(tmp_path, kit("disabled_manually"), variable="off")
    proc = switch(repo, folder, "actions", "full", "--write")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    log = calls(folder)
    assert len([c for c in log if c.endswith("/enable")]) == 9
    assert f"DELETE {VAR}/AGK_ACTIONS" in log
    assert not any("/301/" in c for c in log), log
    assert "push a new head" in proc.stdout


def test_values_already_in_step_make_no_call(repo, tmp_path):
    """REQ-039 AC5: brief #2412 answer 9 (the variable already at the value: in step)."""
    flows = [
        workflow(wid(n), n, "active" if n in config.EVENTS_WORKFLOWS else "disabled_manually")
        for n in config.KIT_WORKFLOWS
    ]
    folder = api(tmp_path, flows, variable="events")
    proc = switch(repo, folder, "actions", "events", "--write", toml=with_value("events"))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert calls(folder) == []
    assert "in step: variable AGK_ACTIONS" in proc.stdout


def test_full_with_the_variable_unset_is_in_step(repo, tmp_path):
    """REQ-039 AC5: Q-1555c-1 (unset reads full; a 404 is in step)."""
    folder = api(tmp_path, kit())
    proc = switch(repo, folder, "actions", "full", "--write")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert calls(folder) == []


def test_a_kit_workflow_not_installed_is_left_out(repo, tmp_path):
    """REQ-039 AC5: brief #2412 answers 2 and 9 (only those installed are listed)."""
    folder = api(tmp_path, kit(missing=("metrics.yml", "agk-tag.yml")))
    proc = switch(repo, folder, "actions", "off", toml=with_value("off"))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "metrics.yml" not in proc.stdout and "agk-tag.yml" not in proc.stdout


def test_clean_layout_off_without_kit_workflows_prints_only_the_variable(repo, tmp_path):
    """REQ-039 AC5: brief #2412 answer 7 (`[kit] layout = "plugin"`: off only)."""
    toml = with_value("off") + clean()
    folder = api(tmp_path, [workflow(301, "project-build.yml", "active")])
    proc = switch(repo, folder, "actions", "off", toml=toml)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "/actions/workflows/" not in proc.stdout
    assert "actions/variables" in proc.stdout


# --- answer 4: the refusals, by name and never a value ------------------------------------------


def refused(proc, *names: str) -> None:
    assert proc.returncode == 1, proc.stdout + proc.stderr
    text = proc.stdout + proc.stderr
    for name in names:
        assert name in text, text
    assert "full" not in text.lower().replace("fully", "")


def test_write_inside_an_agent_session_is_refused(repo, tmp_path):
    """REQ-039 AC5: brief #2412 answer 4 (session rule 30)."""
    folder = api(tmp_path, kit())
    repo.commit({"agk.toml": with_value("off")}, "setting")
    repo.git("update-ref", "refs/remotes/origin/main", "HEAD")
    proc = repo.run(
        "local_mode.py",
        "actions",
        "off",
        "--write",
        "--repo",
        REPO,
        "--api-dir",
        str(folder),
        CLAUDECODE="1",
    )
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "CLAUDECODE" in proc.stdout + proc.stderr
    assert calls(folder) == []


def test_write_of_a_value_the_default_branch_does_not_hold_is_refused(repo, tmp_path):
    """REQ-039 AC5: brief #2412 answer 4 (the pull request first, then the switch)."""
    folder = api(tmp_path, kit())
    proc = switch(
        repo,
        folder,
        "actions",
        "off",
        "--write",
        toml=with_value("events"),
        worktree=with_value("off"),
    )
    refused(proc, "pull request", "setting: actions")
    assert calls(folder) == []


def test_the_dry_run_of_a_differing_value_says_write_is_refused(repo, tmp_path):
    """REQ-039 AC5: brief #2412 answer 4 (the dry run prints; it names the order)."""
    folder = api(tmp_path, kit())
    proc = switch(repo, folder, "actions", "off", toml=with_value("events"))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "setting: actions" in proc.stdout
    assert calls(folder) == []


def test_a_hosted_project_takes_full_only(repo, tmp_path):
    """REQ-039 AC5: brief #2412 answer 7 (execution hosted: actions full only)."""
    folder = api(tmp_path, kit())
    proc = switch(repo, folder, "actions", "events", toml='default_branch = "main"\n')
    refused(proc, "setting: actions", "execution")
    assert calls(folder) == []


def test_a_clean_layout_with_events_is_refused(repo, tmp_path):
    """REQ-039 AC5: brief #2412 answer 7 (clean layout: off only)."""
    folder = api(tmp_path, kit())
    proc = switch(repo, folder, "actions", "events", toml=LOCAL + clean())
    refused(proc, "setting: actions", "layout")


def test_personal_mode_is_refused_and_nothing_is_read(repo, tmp_path):
    """REQ-039 AC5: brief #2412 answer 7 (`forge = "files"`: refused by name, nothing read)."""
    folder = api(tmp_path, kit())
    refuse(folder, "workflows", 500)
    proc = switch(repo, folder, "actions", "off", toml=LOCAL + '[personal]\nforge = "files"\n')
    refused(proc, "forge")


@pytest.mark.parametrize(
    "args", [["actions"], ["actions", "on"], ["actions", "off", "--since", "2026-12-01"]]
)
def test_a_value_outside_the_three_is_usage(repo, tmp_path, args):
    """REQ-039 AC5: brief #2412 answer 4 (usage, exit 2)."""
    repo.write("agk.toml", LOCAL)
    proc = repo.run("local_mode.py", *args)
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "actions full|events|off" in proc.stderr


def test_a_refused_call_is_reported_and_the_rest_are_made(repo, tmp_path):
    """REQ-039 AC5: brief #2412 answer 9 (an organisation's policy: refused, the rest, exit 3)."""
    folder = api(tmp_path, kit(), variable="events")
    refuse(folder, "patch-variable")
    refuse(folder, f"put-{wid('proof.yml')}-disable")
    proc = switch(repo, folder, "actions", "off", "--write", toml=with_value("off"))
    assert proc.returncode == 3, proc.stdout + proc.stderr
    assert len([c for c in calls(folder) if c.startswith("PUT ")]) == 9
    assert "refused variable AGK_ACTIONS: HTTP 403" in proc.stdout
    assert f"gh api --method PATCH repos/{REPO}/actions/variables/AGK_ACTIONS" in proc.stdout
    assert "refused proof.yml" in proc.stdout


def test_an_unreadable_variable_is_unknown_and_exits_4(repo, tmp_path):
    """REQ-039 AC5: a read that does not answer is unknown, never a guess."""
    folder = api(tmp_path, kit())
    refuse(folder, "variable", 500)
    proc = switch(repo, folder, "actions", "off", "--write", toml=with_value("off"))
    assert proc.returncode == 4, proc.stdout + proc.stderr
    assert "variable AGK_ACTIONS: unknown" in proc.stdout
    assert not any("variables" in c for c in calls(folder))


# --- answer 5: enter and leave keep the variable in step ----------------------------------------


def test_enter_also_sets_the_variable_to_off(repo, tmp_path):
    """REQ-039 AC5: brief #2412 answer 5 (enter: today's block scope and the variable)."""
    folder = api(tmp_path, kit(), variable="events", issues=[])
    proc = switch(repo, folder, "enter", "--write", toml='default_branch = "main"\n')
    assert proc.returncode == 0, proc.stdout + proc.stderr
    log = calls(folder)
    assert len([c for c in log if c.endswith("/disable")]) == 10  # the project's too
    assert f"PATCH {VAR}/AGK_ACTIONS value=off" in log


def test_enter_dry_run_prints_the_variable_call(repo, tmp_path):
    """REQ-039 AC5: brief #2412 answer 5."""
    folder = api(tmp_path, kit(), issues=[])
    proc = switch(repo, folder, "enter", toml='default_branch = "main"\n')
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "-f name=AGK_ACTIONS -f value=off" in proc.stdout
    assert calls(folder) == []


LEAVE = {
    "issues": [
        {"number": 9, "title": "Local mode since 2026-11-30", "created_at": "2026-11-30T08:00:00Z"}
    ],
    "pulls": [],
    "commit": {"sha": "c" * 40},
    "check-runs": {"total_count": 0, "check_runs": []},
}


def test_leave_keeps_only_the_kit_workflows_the_value_keeps_and_restores_the_variable(
    repo, tmp_path
):
    """REQ-039 AC5: brief #2412 answer 5 (leave under events)."""
    folder = api(tmp_path, kit("disabled_manually"), variable="off", **LEAVE)
    proc = switch(repo, folder, "leave", "--write", toml=with_value("events"))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    enabled = {c for c in calls(folder) if c.endswith("/enable")}
    assert enabled == {
        f"PUT /repos/{REPO}/actions/workflows/{n}/enable"
        for n in (wid("agk-route.yml"), wid("merger.yml"), 301)
    }
    assert f"PATCH {VAR}/AGK_ACTIONS value=events" in calls(folder)
    assert "left as is: governance.yml" in proc.stdout


def test_leave_without_the_key_enables_every_one_and_deletes_the_variable(repo, tmp_path):
    """REQ-039 AC5: brief #2412 answer 5 (`full` when absent)."""
    folder = api(tmp_path, kit("disabled_manually"), variable="off", **LEAVE)
    proc = switch(
        repo,
        folder,
        "leave",
        "--write",
        toml='default_branch = "main"\nrequired_checks = ["governance"]\n',
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert len([c for c in calls(folder) if c.endswith("/enable")]) == 10
    assert f"DELETE {VAR}/AGK_ACTIONS" in calls(folder)


# --- answer 6: the guide ------------------------------------------------------------------------


def test_the_guide_names_the_setting_the_order_and_the_tag_check():
    """REQ-039 AC5: brief #2412 answer 6."""
    text = (KIT_ROOT / "docs" / "guides" / "local-mode.md").read_text(encoding="utf-8")
    assert "gh workflow disable agk-tag.yml" in text
    assert "gh workflow enable agk-tag.yml" in text
    assert "## Which kit jobs run: the `actions` setting" in text
    section = text.split("## Which kit jobs run: the `actions` setting", 1)[1].split("\n## ", 1)[0]
    for word in (
        "full",
        "events",
        "off",
        "local_mode.py actions",
        "--write",
        "pull request",
        "organisation variable",
    ):
        assert word in section, word
