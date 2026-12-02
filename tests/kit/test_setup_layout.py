"""The steward names the layout (brief #2268 answers 3 to 6, ADR-0936; SPEC-0071 rules 5, 8, 11,
SPEC-0065 rules 5 and 8; REQ-078).

`setup.py plan` prints one `Layout:` line: clean for a new local project once the rehearsal's proof
is held (or a project already clean), installed with the reason otherwise; the init skill passes
`--layout plugin` exactly when that line says clean; the steward's guide asks before an installed
fallback and offers the move to an installed project. Saved machine and GitHub reads, no network.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))
_spec = importlib.util.spec_from_file_location("agk_setup_layout", SCRIPTS / "setup.py")
setup = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(setup)

MACHINE = {
    "os": "Linux", "os_version": "6.1", "wsl": "absent", "memory_total_gb": 16,
    "memory_available_gb": 12, "cores": 8, "disk_free_gb": 100, "admin": False,
    "tools": {"python": "3.12.1", "git": "2.43.0", "gh": "2.50.0", "claude": "2.1.0",
              "node": "20.11.0", "gitleaks": "8.30.1", "podman": "4.9.3"},
    "winget": "absent", "proxy": "none", "remote": "example-org/example-project",
}  # fmt: skip
CLEAN = "  Layout: clean (the AI team's files stay out of your product)"
WAITS = "  Layout: installed (the clean layout waits for its trial)"
CI = "  Layout: installed (CI mode keeps the kit in the repository)"
MOVE = "  Layout: installed (moving the AI team's files out is offered)"


def plan(tmp_path, monkeypatch, capsys, toml=None, held=True, extra=()) -> list[str]:
    root = tmp_path / "project"
    root.mkdir(parents=True)
    if toml is not None:
        (root / "agk.toml").write_text(toml, "utf-8")
    monkeypatch.setattr(setup, "run_cmd", lambda args, cwd: 0)
    monkeypatch.setattr(setup, "proof_held", lambda plugin: held)
    m, g = tmp_path / "machine.json", tmp_path / "github.json"
    m.write_text(json.dumps(MACHINE), "utf-8")
    g.write_text(json.dumps({"lease": "free", "running": 0}), "utf-8")
    args = ["plan", "--machine", str(m), "--github", str(g), "--root", str(root), *extra]
    assert setup.main(args) == 0
    return capsys.readouterr().out.split("\n\n")[0].splitlines()


@pytest.mark.parametrize("team", ["solo", "team"])
@pytest.mark.parametrize(("held", "line"), [(True, CLEAN), (False, WAITS)])
def test_a_new_local_project_is_clean_only_when_the_proof_is_held(
    tmp_path, monkeypatch, capsys, team, held, line
):
    """REQ-078 AC1: answer 3: new, local, solo or team: clean once held, else it waits."""
    extra = ["--answer", "where=local", "--answer", f"team={team}"]
    lines = plan(tmp_path, monkeypatch, capsys, held=held, extra=extra)
    assert [x for x in lines if x.startswith("  Layout:")] == [line]
    assert lines[0] == "Plan:" and len(lines) - 1 <= 8  # SPEC-0065 rule 5 still holds


@pytest.mark.parametrize("execution", ["hosted", "hybrid", "pool"])
def test_ci_mode_keeps_the_installed_layout_and_says_why(tmp_path, monkeypatch, capsys, execution):
    """REQ-078 AC7: answer 6: SPEC-0071 rule 5: CI mode keeps the kit and the line says so."""
    lines = plan(tmp_path, monkeypatch, capsys, toml=f'execution = "{execution}"\n')
    assert CI in lines


@pytest.mark.parametrize(("held", "line"), [(True, MOVE), (False, WAITS)])
def test_an_installed_local_project_is_offered_the_move_once_held(
    tmp_path, monkeypatch, capsys, held, line
):
    """REQ-078 AC3: answer 5: an installed local project hears of the move only once held."""
    toml = 'execution = "local"\nreview_mode = "solo"\n'
    assert line in plan(tmp_path, monkeypatch, capsys, toml=toml, held=held)


def test_a_clean_project_and_personal_mode_are_offered_nothing(tmp_path, monkeypatch, capsys):
    """REQ-078 AC1: answer 6: `[kit] layout = "plugin"` is clean; personal mode keeps out."""
    toml = 'execution = "local"\n[kit]\nlayout = "plugin"\nplugin_version = "0.67.0"\n'
    assert CLEAN in plan(tmp_path, monkeypatch, capsys, toml=toml, held=False)
    lines = plan(tmp_path / "p", monkeypatch, capsys, extra=["--answer", "where=personal"])
    assert [x for x in lines if x.startswith("  Layout:")] == [
        "  Layout: personal (the AI team's files stay out of your product already)"
    ]


def test_the_json_names_the_layout(tmp_path, monkeypatch, capsys):
    """REQ-078 AC1: answer 3: the steward reads the same choice from `--json`."""
    root = tmp_path / "project"
    root.mkdir()
    monkeypatch.setattr(setup, "proof_held", lambda plugin: True)
    m, g = tmp_path / "machine.json", tmp_path / "github.json"
    m.write_text(json.dumps(MACHINE), "utf-8")
    g.write_text(json.dumps({"lease": "free", "running": 0}), "utf-8")
    args = ["plan", "--json", "--machine", str(m), "--github", str(g), "--root", str(root),
            "--answer", "where=local"]  # fmt: skip
    assert setup.main(args) == 0
    assert json.loads(capsys.readouterr().out)["layout"] == {
        "kind": "clean",
        "why": "the AI team's files stay out of your product",
    }


def test_the_init_skill_passes_the_clean_layout_exactly_when_the_line_says_clean():
    """REQ-078 AC1: answer 3: the init skill follows the `Layout:` line, never a silent default."""
    text = (ROOT / "skills" / "init" / "SKILL.md").read_text("utf-8")
    assert "`Layout: clean" in text and "--layout plugin" in text
    assert "exactly when" in text and "never fall back" in text


def test_the_steward_guide_asks_before_a_fallback_and_offers_the_move():
    """REQ-078 AC3: answers 4 and 5: the fallback question and the weekly move offer, verbatim."""
    text = " ".join((ROOT / "docs" / "guides" / "steward-first-run.md").read_text("utf-8").split())
    for words in (
        "Your product can't keep the AI team's files out yet. Shall I add them to your product "
        "now and move them out later, or wait? Wait (recommended) · add now",
        "Shall I move the AI team's files out of your product? It is one change you can undo. "
        "Yes (recommended) · not now",
        "upgrade.py --clean-repo --write",
        "seven days",
        "rehearsal.py accept",
    ):
        assert words in text, words
    skill = (ROOT / "skills" / "setup" / "SKILL.md").read_text("utf-8")
    assert "Layout:" in skill
