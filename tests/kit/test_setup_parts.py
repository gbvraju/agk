"""Setup in two parts: the project at the vision yes, the machine once the plan is approved
(brief #2277, ADR-0943, amendment 285 to SPEC-0065 rules 2 and 8; REQ-073).

`setup.py plan --part project` shows only the repository, the kit and the project settings;
`--part machine` only the tools, WSL, the engine, the sizing and the roles; no `--part` shows both.
`[steward] setup_first` is a switch; `steward.py start` says the machine waits for the approved
plan until `docs/plan/baseline.json` exists. A fake machine read; no network, no install; invented
names of example.com only.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))
_spec = importlib.util.spec_from_file_location("agk_setup_parts", SCRIPTS / "setup.py")
setup = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(setup)

import steward  # noqa: E402

from config import StewardSettingError, steward_settings  # noqa: E402

TOOLS = {"python": "3.12.1", "git": "2.43.0", "gh": "2.50.0", "claude": "2.1.0", "node": "20.11.0",
         "gitleaks": "8.30.1", "podman": "4.9.3", "docker": None}  # fmt: skip
MACHINE = {
    "os": "Linux", "os_version": "6.1", "wsl": "absent", "memory_total_gb": 16,
    "memory_available_gb": 12, "cores": 8, "disk_free_gb": 100, "admin": False, "tools": TOOLS,
    "winget": "absent", "proxy": "none", "remote": "example-org/example-project",
}  # fmt: skip


def plan(tmp_path, capsys, monkeypatch, *extra) -> tuple[int, str]:
    monkeypatch.setattr(setup, "run_cmd", lambda args, cwd: 0)
    root = tmp_path / "project"
    root.mkdir(exist_ok=True)
    (root / "agk.toml").write_text('review_mode = "solo"\n', encoding="utf-8")
    m, g = tmp_path / "machine.json", tmp_path / "github.json"
    m.write_text(json.dumps(MACHINE), encoding="utf-8")
    g.write_text(json.dumps({"lease": "free", "running": 0}), encoding="utf-8")
    code = setup.main(["plan", "--machine", str(m), "--github", str(g), "--root", str(root),
                       *extra])  # fmt: skip
    return code, capsys.readouterr().out


def steps(out: str) -> set[str]:
    return {r["step"] for r in json.loads(out)["steps"]}


def test_part_project_lists_no_machine_row(tmp_path, capsys, monkeypatch):
    """REQ-073: answer 3: the project part names the repository and the kit only."""
    code, out = plan(tmp_path, capsys, monkeypatch, "--part", "project", "--json")
    assert code == 0 and steps(out) == set(setup.PROJECT_STEPS)
    code, out = plan(tmp_path, capsys, monkeypatch, "--part", "project")
    assert "Project:" in out and "This machine:" not in out and "Tools " not in out
    assert "Builders:" not in out


def test_part_machine_lists_no_project_row(tmp_path, capsys, monkeypatch):
    """REQ-073: answer 3: the machine part names the tools, the engine, sizing and roles only."""
    code, out = plan(tmp_path, capsys, monkeypatch, "--part", "machine", "--json")
    assert code == 0 and not steps(out) & set(setup.PROJECT_STEPS)
    assert {"git", "gh", "doctor"} <= steps(out)
    code, out = plan(tmp_path, capsys, monkeypatch, "--part", "machine")
    assert "This machine:" in out and "Roles here:" in out and "Project:" not in out


def test_no_part_lists_both_as_today(tmp_path, capsys, monkeypatch):
    """REQ-073: answer 3: with no `--part`, `plan` shows both parts."""
    code, out = plan(tmp_path, capsys, monkeypatch, "--json")
    assert code == 0 and set(setup.PROJECT_STEPS) | {"git", "doctor"} <= steps(out)
    code, out = plan(tmp_path, capsys, monkeypatch)
    assert "Project:" in out and "This machine:" in out


def test_an_unknown_part_is_a_usage_error(tmp_path, capsys, monkeypatch):
    """REQ-073: answer 3: only `project` or `machine`."""
    code, _ = plan(tmp_path, capsys, monkeypatch, "--part", "everything")
    assert code == 2


def test_ask_part_project_asks_only_the_project_questions(tmp_path, capsys, monkeypatch):
    """REQ-073: answer 3: where the work runs, solo or team and autopilot are asked at (c)."""
    monkeypatch.setattr(setup, "run_cmd", lambda args, cwd: 0)
    root = tmp_path / "project"
    root.mkdir()
    m, g = tmp_path / "machine.json", tmp_path / "github.json"
    m.write_text(json.dumps(MACHINE | {"os": "Windows", "admin": True}), encoding="utf-8")
    g.write_text(json.dumps({"lease": "free", "running": 0}), encoding="utf-8")
    base = ["ask", "--machine", str(m), "--github", str(g), "--root", str(root), "--json"]
    assert setup.main([*base, "--part", "project"]) == 0
    asked = {q["id"] for q in json.loads(capsys.readouterr().out)["questions"]}
    assert asked and asked <= set(setup.PROJECT_QUESTIONS)
    assert setup.main([*base, "--part", "machine"]) == 0
    asked = {q["id"] for q in json.loads(capsys.readouterr().out)["questions"]}
    assert asked and not asked & set(setup.PROJECT_QUESTIONS)


@pytest.mark.parametrize(("text", "want"), [("", False), ("setup_first = true\n", True),
                                             ("setup_first = false\n", False)])  # fmt: skip
def test_setup_first_is_a_switch_off_by_default(tmp_path, text, want):
    """REQ-073: answer 4: `setup_first` is `false` unless set; `true` keeps today's order."""
    (tmp_path / "agk.toml").write_text(f"[steward]\n{text}", encoding="utf-8")
    assert steward_settings(tmp_path)["setup_first"] is want


def test_setup_first_that_is_not_a_switch_is_refused_naming_it(tmp_path):
    """REQ-073: answer 4: another value is refused naming the setting, never the value."""
    (tmp_path / "agk.toml").write_text('[steward]\nsetup_first = "yes"\n', encoding="utf-8")
    with pytest.raises(StewardSettingError) as caught:
        steward_settings(tmp_path)
    assert "setting: steward.setup_first" in str(caught.value) and "yes" not in str(caught.value)


def test_start_says_the_machine_waits_until_the_plan_is_approved(tmp_path, monkeypatch):
    """REQ-073: answer 3: on a first run `start` prints the waiting line until the plan's
    baseline exists; a project with no setup record on this machine gets no line."""
    monkeypatch.setattr(steward, "started", lambda *a: (0, ["memory: #1"]))
    monkeypatch.setattr(steward, "resume_lines", lambda root: [])
    monkeypatch.setattr(steward, "landed", lambda root: ([], None))
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    (tmp_path / "agk.toml").write_text('review_mode = "solo"\n', encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)  # nosec B603 B607 - fixed argument list, no shell
    assert steward.MACHINE_WAITS not in steward.start(tmp_path, "s-example-1", None, None)[1]
    (tmp_path / ".git" / "agk").mkdir()  # a first run: setup kept its record on this machine
    (tmp_path / ".git" / "agk" / "setup.json").write_text('{"waiting": []}\n', encoding="utf-8")
    code, lines = steward.start(tmp_path, "s-example-1", None, None)
    assert code == 0 and steward.MACHINE_WAITS in lines
    (tmp_path / "agk.toml").write_text("[steward]\nsetup_first = true\n", encoding="utf-8")
    assert steward.MACHINE_WAITS not in steward.start(tmp_path, "s-example-1", None, None)[1]
    (tmp_path / "agk.toml").write_text('review_mode = "solo"\n', encoding="utf-8")
    (tmp_path / "docs" / "plan").mkdir(parents=True)
    (tmp_path / "docs" / "plan" / "baseline.json").write_text("{}\n", encoding="utf-8")
    assert steward.MACHINE_WAITS not in steward.start(tmp_path, "s-example-1", None, None)[1]
