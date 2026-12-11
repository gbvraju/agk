"""Brief #2414 (REQ-039 AC1, ADR-0653 decision 6, amendment 190 build (e), ADR-0995): setup and
upgrade propose the `actions` default for a person to confirm and print the switch, never run it.

`full` for a public repository, `events` for a private one and `off` for a clean-layout project;
setup reads the visibility with one GET (a saved answer here), proposes none when it cannot be
read, nothing in CI mode or personal mode, prints `local_mode.py actions <value>` and its `--write`
form, and `setup.py back` reverses it; `upgrade.py` stays offline and prints one line; doctor's
`actions-setting` adds the proposal from the repository read it already makes; the clean move
writes `actions = "off"` as a top-level line before the first table. A scratch git repository, saved
GitHub answers, no network, no model; invented names of example.com only. REQ-039 AC1
"""

from __future__ import annotations

import importlib.util
import json
import subprocess  # nosec B404 - the tests' own scratch repository, fixed argument lists
import sys
import tomllib
from pathlib import Path

import doctor
import upgrade
from test_upgrade_clean_repo import kit, sample  # noqa: F401 - the stub plugin and its sample

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))
_spec = importlib.util.spec_from_file_location("agk_setup_actions", SCRIPTS / "setup.py")
setup = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(setup)

WHO = ("-c", "user.email=member-example-1@example.com", "-c", "user.name=member-example-1")
TOOLS = {"python": "3.12.1", "git": "2.43.0", "gh": "2.50.0", "claude": "2.1.0", "node": "20.11.0"}
LOCAL = ("--answer", "where=local", "--answer", "team=solo", "--answer", "autopilot=assist")
CLEAN = 'execution = "local"\n[kit]\nlayout = "plugin"\n'
SWITCH = "local_mode.py actions"  # `scripts/agk/` installed, the plugin's folder when clean


def git(root: Path, *args: str) -> str:
    done = subprocess.run(  # nosec B603 B607 - fixed argument list, the scratch repository
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


def project(tmp_path: Path, toml: str = "") -> Path:
    """A scratch clone whose `origin` is a bare repository beside it: no network."""
    root = tmp_path / "project"
    (root / "docs" / "adr").mkdir(parents=True)
    (root / "agk.toml").write_text(toml, encoding="utf-8")
    (root / "docs" / "adr" / "0001-example.md").write_text("# ADR-0001\n", encoding="utf-8")
    git(root, "init", "-q", "-b", "main")
    git(root, *WHO, "add", ".")
    git(root, *WHO, "commit", "-q", "-m", "example")
    origin = tmp_path / "origin.git"
    git(tmp_path, "init", "-q", "--bare", str(origin))
    git(root, "remote", "add", "origin", str(origin))
    git(root, "push", "-q", "origin", "main")
    git(root, "fetch", "-q", "origin")
    return root


def machine() -> dict:
    return {
        "os": "Linux", "os_version": "6.1", "wsl": "absent", "memory_total_gb": 16,
        "memory_available_gb": 12, "cores": 8, "disk_free_gb": 100, "admin": False,
        "tools": dict(TOOLS, podman="4.9.3", docker=None), "winget": "absent",
        "proxy": "none", "remote": "example-org/example-project",
    }  # fmt: skip


def run(root: Path, capsys, form: str, private=None, extra=()) -> tuple[int, str]:
    """Setup with a saved machine read and saved GitHub answers; PRIVATE is the saved repository
    read's `private` field (None: the read gave no answer)."""
    m, g = root.parent / "machine.json", root.parent / "github.json"
    m.write_text(json.dumps(machine()), encoding="utf-8")
    saved = {"lease": "free", "running": 0} | ({} if private is None else {"private": private})
    g.write_text(json.dumps(saved), encoding="utf-8")
    code = setup.main([form, "--machine", str(m), "--github", str(g), "--root", str(root), *extra])
    return code, capsys.readouterr().out


def settings(root: Path, capsys, private=None, answers=LOCAL) -> tuple[int, str, dict]:
    code, out = run(root, capsys, "settings", private, ["--yes", "--date", "2026-12-11", *answers])
    return code, out, tomllib.loads((root / "agk.toml").read_text(encoding="utf-8"))


# --- answers 1 and 2: setup proposes by visibility and layout, and prints the switch ----------


def test_a_private_local_project_is_offered_events_and_shown_the_switch(tmp_path, capsys):
    """REQ-039 AC1: brief #2414 answers 1 and 2 (private: events; the switch printed, not run)."""
    code, out, config = settings(project(tmp_path), capsys, private=True)
    assert code == 0, out
    assert config["actions"] == "events" and config["execution"] == "local"
    assert f"{SWITCH} events\n" in out + "\n" and f"{SWITCH} events --write" in out
    adr = next((tmp_path / "project" / "docs" / "adr").glob("0002-*.md")).read_text("utf-8")
    assert 'actions = "events"' in adr  # in the one settings change, with its ADR


def test_a_public_local_project_is_offered_full(tmp_path, capsys):
    """REQ-039 AC1: brief #2414 answer 1 (public: full)."""
    code, out, config = settings(project(tmp_path), capsys, private=False)
    assert code == 0 and config["actions"] == "full" and f"{SWITCH} full" in out


def test_a_clean_layout_project_is_offered_off_whatever_its_visibility(tmp_path, capsys):
    """REQ-039 AC1: brief #2414 answers 1 and 7 (`[kit] layout = "plugin"`: off; no read)."""
    code, out, config = settings(project(tmp_path, CLEAN), capsys, private=None)
    assert code == 0, out
    assert config["actions"] == "off" and f"{SWITCH} off" in out
    text = (tmp_path / "project" / "agk.toml").read_text(encoding="utf-8")
    assert text.index('actions = "off"') < text.index("[kit]")  # a top-level key


def test_an_unreadable_visibility_proposes_none_and_says_why_in_one_line(tmp_path, capsys):
    """REQ-039 AC1: brief #2414 answer 1 (no answer to the read: none proposed, one line)."""
    code, out, config = settings(project(tmp_path), capsys, private=None)
    assert code == 0 and "actions" not in config and config["execution"] == "local"
    said = [line for line in out.splitlines() if "visibility could not" in line]
    assert len(said) == 1 and "actions" in said[0] and SWITCH not in out


def test_ci_mode_and_personal_mode_propose_nothing(tmp_path, capsys):
    """REQ-039 AC1: brief #2414 answers 7 and 8 (hosted: none; personal: none)."""
    hosted = ("--answer", "where=hosted")
    code, out, config = settings(project(tmp_path / "a"), capsys, True, hosted)
    assert code == 0 and "actions" not in config and SWITCH not in out
    assert "visibility" not in out
    code, out, config = settings(
        project(tmp_path / "b"), capsys, True, ("--answer", "where=personal")
    )
    assert code == 0 and "actions" not in config and SWITCH not in out


def test_a_set_value_is_never_proposed_again_and_its_switch_is_printed(tmp_path, capsys):
    """REQ-039 AC1: brief #2414 answer 7 (set: never re-proposed; the switch printed)."""
    root = project(tmp_path, 'execution = "local"\nactions = "full"\n')
    code, out, config = settings(root, capsys, private=True)
    assert code == 0 and config["actions"] == "full"
    assert f"{SWITCH} full" in out and 'actions = "events"' not in out


def test_the_plan_names_the_proposal_and_the_switch_in_its_last_line(tmp_path, capsys):
    """REQ-039 AC1: brief #2414 answers 1 and 2 (the plan's developer line; still one line)."""
    code, out = run(project(tmp_path), capsys, "plan", True, LOCAL)
    plan = out.split("\n\n")[0].splitlines()
    assert code == 0 and plan[0] == "Plan:" and len(plan) - 1 <= 9
    assert 'actions = "events"' in plan[-1] and f"{SWITCH} events" in plan[-1]
    assert not any("actions" in line for line in plan[:-1])


def test_the_visibility_is_one_get_of_the_repository(monkeypatch):
    """REQ-039 AC1: brief #2414 answer 1 (`gh_get("repos/<owner>/<repo>")`, its `private`)."""
    calls: list[list[str]] = []

    def capture(args, cwd=None):
        calls.append(list(args))
        return (
            json.dumps({"private": True})
            if args[-1] == "repos/example-org/example-project"
            else None
        )

    monkeypatch.setattr(setup, "capture", capture)
    assert setup.repository_private({}, "example-org/example-project") is True
    assert calls == [["gh", "api", "-X", "GET", "repos/example-org/example-project"]]
    assert setup.repository_private({}, "example-org/other-example") is None
    assert setup.repository_private({}, None) is None and len(calls) == 2
    assert setup.repository_private({"private": False}, "example-org/example-project") is False
    assert len(calls) == 2  # a saved answer is never read again


def test_the_switch_names_scripts_agk_installed_else_the_plugins_folder(tmp_path):
    """REQ-039 AC1: brief #2414 answer 2 (a clean-layout project keeps no kit script)."""
    (tmp_path / "agk.toml").write_text('execution = "local"\n', encoding="utf-8")
    assert setup.switch_command(tmp_path) == "python3 scripts/agk/local_mode.py actions"
    (tmp_path / "agk.toml").write_text(CLEAN, encoding="utf-8")
    found = setup.switch_command(tmp_path)
    assert found.endswith('/scripts/agk"/local_mode.py actions')
    assert not found.startswith("python3 scripts/")


# --- answer 3: undo -------------------------------------------------------------------------


def test_back_reverses_actions_and_prints_the_switch_to_full(tmp_path, capsys, monkeypatch):
    """REQ-039 AC1: brief #2414 answer 3 (back removes the key and prints `actions full`)."""
    root = project(tmp_path)
    code, out, _ = settings(root, capsys, private=True)
    assert code == 0, out
    branch = git(root, "branch", "--show-current")
    git(root, *WHO, "add", "-A")
    git(root, *WHO, "commit", "-q", "-m", "the settings")
    git(root, "checkout", "-q", "main")
    git(root, *WHO, "merge", "-q", "--ff-only", branch)
    git(root, "push", "-q", "origin", "main")
    git(root, "fetch", "-q", "origin")
    monkeypatch.setattr(setup, "run_cmd", lambda args, cwd: 1)
    code = setup.main(["back", "--yes", "--root", str(root), "--date", "2026-12-12"])
    out = capsys.readouterr().out
    assert code == 0, out
    config = tomllib.loads((root / "agk.toml").read_text(encoding="utf-8"))
    assert "actions" not in config and f"{SWITCH} full" in out


# --- answers 4 and 6: upgrade stays offline; the clean move writes off ------------------------


def test_upgrade_prints_one_offline_line_when_actions_is_unset(tmp_path, kit, capsys):  # noqa: F811
    """REQ-039 AC1: brief #2414 answer 4 and Q-1555e-1 (no read; one line naming doctor)."""
    root = sample(tmp_path)
    assert upgrade.main([str(root), "--dry-run"]) == 0
    said = [line for line in capsys.readouterr().out.splitlines() if "actions" in line]
    assert said == [
        "actions is unset (every kit job runs); `python3 scripts/agk/doctor.py` shows this "
        "repository's proposal"
    ]
    assert git(root, "status", "--porcelain") == ""  # writes nothing for it


def test_upgrade_prints_the_switch_when_actions_is_set(tmp_path, kit, capsys):  # noqa: F811
    """REQ-039 AC1: brief #2414 answer 4 (set: the switch line, on a dry run and a write)."""
    toml = 'mode = "init"\nversion = "2.0.0"\nexecution = "local"\nactions = "events"\n'
    root = sample(tmp_path, toml)
    for args in (["--dry-run"], []):
        assert upgrade.main([str(root), *args]) == 0
        out = capsys.readouterr().out
        assert "the switch: `python3 " in out and f"{SWITCH} events`" in out
        assert "actions is unset" not in out


def test_upgrade_in_ci_mode_says_nothing_of_actions(tmp_path, kit, capsys):  # noqa: F811
    """REQ-039 AC1: brief #2414 answer 7 (hosted: nothing proposed)."""
    root = sample(tmp_path, 'mode = "init"\nversion = "2.0.0"\nexecution = "hosted"\n')
    assert upgrade.main([str(root), "--dry-run"]) == 0
    assert "actions" not in capsys.readouterr().out


def test_the_clean_move_writes_off_as_a_top_level_line_before_the_first_table(
    tmp_path,
    kit,  # noqa: F811
    capsys,
):
    """REQ-039 AC1: brief #2414 answers 6 and 9 (`actions = "off"` before `[flow]`, an `events`
    line replaced, named in the report; `[kit]` stays last)."""
    toml = 'mode = "init"\nversion = "2.0.0"\nexecution = "local"\nactions = "events"\n'
    root = sample(tmp_path, toml + "[flow]\nmax_builders = 2\n")
    code = upgrade.main([str(root), "--clean-repo", "--rehearsal", "--write"])
    out = capsys.readouterr().out
    assert code == 0, out
    text = (root / "agk.toml").read_text(encoding="utf-8")
    data = tomllib.loads(text)
    assert data["actions"] == "off" and data["flow"] == {"max_builders": 2}
    assert text.count("actions = ") == 1 and text.index('actions = "off"') < text.index("[flow]")
    assert list(data)[-1] == "kit"
    report = next(line for line in out.splitlines() if line.startswith("edit agk.toml"))
    assert "actions" in report


# --- answer 5: doctor's proposal -------------------------------------------------------------


def doctor_row(tmp_path: Path, text: str, private=None, variable=None) -> doctor.Result:
    root = tmp_path / "root"
    root.mkdir(parents=True, exist_ok=True)
    text += '[autopilot]\nmode = "assist"\n'
    (root / "agk.toml").write_text(text, encoding="utf-8")
    api = tmp_path / "api"
    api.mkdir(parents=True, exist_ok=True)
    repo = {"default_branch": "main"} | ({} if private is None else {"private": private})
    unset = {"message": "Not Found", "status": "404"}
    for name, value in {"repo": repo, "variable-agk-actions": variable or unset}.items():
        (api / f"{name}.json").write_text(json.dumps(value), encoding="utf-8")
    reads = doctor.Reads("example-owner/example-repo", api)
    reads.get("repo", "", raw=True)  # the repository read the doctor already makes
    return doctor.actions_setting_result(root, reads, tomllib.loads(text))


def test_doctor_adds_the_proposal_by_the_same_rule(tmp_path):
    """REQ-039 AC1: brief #2414 answer 5 (private events, public full, clean off; nothing
    switches when the visibility changes)."""
    for name, text, private, value in (
        ("a", 'execution = "local"\n', True, "events"),
        ("b", 'execution = "local"\n', False, "full"),
        ("c", CLEAN, True, "off"),
    ):
        res = doctor_row(tmp_path / name, text, private)
        assert res.status == "ok", res.message
        assert f'proposal: actions = "{value}"' in res.message
        assert "nothing switches" in res.message


def test_doctor_proposes_nothing_when_set_hosted_or_unreadable(tmp_path):
    """REQ-039 AC1: brief #2414 answers 5 and 7."""
    set_ = doctor_row(tmp_path / "a", 'execution = "local"\nactions = "full"\n', True,
                      {"name": "AGK_ACTIONS", "value": "full"})  # fmt: skip
    assert "proposal" not in set_.message
    hosted = doctor_row(tmp_path / "b", 'execution = "hosted"\n', True)
    assert "proposal" not in hosted.message
    unread = doctor_row(tmp_path / "c", 'execution = "local"\n', None)
    assert "proposal" not in unread.message and "visibility" in unread.message


# --- the skills and the class --------------------------------------------------------------


def test_the_skills_show_the_proposal_and_the_switch():
    """REQ-039 AC1: brief #2414 answers 2, 4 and 10 (upgrade shows doctor's actions-setting line
    after its gate; setup names the printed switch)."""
    up = (ROOT / "skills" / "upgrade" / "SKILL.md").read_text(encoding="utf-8")
    gate = up.index('kit_root.py" governance')
    assert "doctor.py" in up[gate:] and "actions-setting" in up[gate:]
    set_up = (ROOT / "skills" / "setup" / "SKILL.md").read_text(encoding="utf-8")
    assert "local_mode.py actions" in set_up and "never run" in set_up


def test_actions_is_a_project_setting_beside_execution():
    """REQ-039 AC1: brief #2414 answer 10 (the class stays closed: `--part project` keeps it)."""
    assert (None, "actions") in setup.PROJECT_KEYS and (None, "execution") in setup.PROJECT_KEYS
