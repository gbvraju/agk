"""A first run needs no typed command (brief #2274, ADR-0940; SPEC-0059 rule 11 by amendment 277;
SPEC-0066 rules 4, 8 and 10; REQ-073).

Day zero commits with the account's noreply address, built from `gh api user` after the sign-in
(a stub `gh`, invented names, example.com); `--keep-email` leaves the person's own. `steward.py
first-run` prints the guide's text for its step, so nothing outside the opened folder is read before
the first answer. The plugin's install text and the help name the start line. No printed instruction
of day zero or the first-run text tells the person to type a slash or git command. No network.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "agk"))
import day_zero  # noqa: E402
import steward  # noqa: E402

NAME = "example-bookings"
NOREPLY = "1234567+member-example-1@users.noreply.github.com"
START = "claude --agent agk:steward"
GUIDE_PATH = ROOT / "docs" / "guides" / "steward-first-run.md"  # read in the tests (an installed
ROLE_PATH = ROOT / ".claude" / "agents" / "steward.md"  # project's copy may not carry the guide)
# Answer 8: a line that tells the person to type a slash command or a git command.
TYPED = re.compile(r"(?:\btype\b|\brun\b|next:)\s+`?/agk:|`!\s*git\b|\btype\s+`?git\b", re.I)


def stub_gh(tmp_path: Path, monkeypatch, code: int = 0) -> None:
    """A `gh` on PATH that answers `gh api user` with invented values (or fails)."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    user = json.dumps({"id": 1234567, "login": "member-example-1", "email": None})
    script = bin_dir / "gh"
    script.write_text(
        f"#!/bin/sh\nif [ \"$1 $2\" = 'api user' ]; then echo '{user}'; exit {code}; fi\nexit 9\n",
        encoding="utf-8",
    )
    script.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}:/usr/bin:/bin")


def printed(capsys, *args: str) -> tuple[int, list[str], str]:
    code = day_zero.main(["commands", "--name", NAME, "--shell", "posix", *args])
    out = capsys.readouterr()
    return code, out.out.splitlines(), out.err


def test_req073_day_zero_sets_the_noreply_email_before_the_first_commit(
    tmp_path, monkeypatch, capsys
):
    """Answer 3: eight steps; step 4 sets the noreply address, step 5 is the first commit."""
    stub_gh(tmp_path, monkeypatch)
    code, lines, _ = printed(capsys, "--step", "4")
    assert code == 0 and lines[0] == f"step 4/8: git config user.email {NOREPLY}"
    code, lines, _ = printed(capsys, "--step", "5")
    assert code == 0 and lines[0].startswith("step 5/8: git add README.md && git commit")
    code, lines, _ = printed(capsys, "--step", "6")
    assert (
        lines[0] == f"step 6/8: gh repo create {NAME} --private --source . --remote origin --push"
    )


def test_req073_keep_email_drops_the_step(tmp_path, monkeypatch, capsys):
    """Answers 3 and 6: `--keep-email` leaves the person's configured email; seven steps."""
    stub_gh(tmp_path, monkeypatch, code=1)  # never called
    for step in range(1, 8):
        code, lines, _ = printed(capsys, "--keep-email", "--step", str(step))
        assert code == 0 and lines[0].startswith(f"step {step}/7: ")
        assert "user.email" not in lines[0]


def test_req073_a_failing_gh_api_user_stops_in_one_plain_sentence(tmp_path, monkeypatch, capsys):
    """Answer 6: the step stops, nothing committed: exit 1, one line, no value named."""
    stub_gh(tmp_path, monkeypatch, code=1)
    code, lines, err = printed(capsys, "--step", "4")
    assert code == 1 and not lines
    assert len(err.strip().splitlines()) == 1 and "gh api user" in err and "1234567" not in err


@pytest.mark.parametrize("step", ["greet", "greeted"])
def test_req073_first_run_prints_the_guide_text_for_its_step(tmp_path, monkeypatch, capsys, step):
    """Answer 2: the step word, then the guide's part for it and Day zero; no file to read."""
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    folder = tmp_path / "empty"
    folder.mkdir()
    if step == "greeted":
        steward.first_run(folder, "2026-12-02")
    assert steward.main(["first-run", "--folder", str(folder)]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0] == f"first-run: {step}"
    assert "What would you like to create?" in out and "## Day zero" in out
    assert "## Planning changes" not in out  # only this step's part


def test_req073_the_adopt_step_prints_only_its_part(tmp_path, capsys):
    folder = tmp_path / "existing"
    (folder / ".git").mkdir(parents=True)
    assert steward.main(["first-run", "--folder", str(folder)]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0] == "first-run: adopt"
    assert "bring the AI workforce" in out and "## Day zero" not in out


def test_req073_the_start_line_is_named_where_plain_claude_does_not_open_the_steward():
    """Answer 1: the plugin's install text, the guide's opening and the role file (no `help`
    skill exists yet; Decisions taken)."""
    plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert START in plugin["description"] and "then type hi" in plugin["description"]
    assert START in GUIDE_PATH.read_text(encoding="utf-8").split("## ", 1)[0]
    assert START in ROLE_PATH.read_text(encoding="utf-8")


def test_req073_the_steward_runs_a_setup_skills_commands_on_the_one_yes():
    """Answer 5 (Q-2274-1): the steward follows the skill's own file; it never asks for a slash
    command; the setup skills keep `disable-model-invocation`."""
    flat = " ".join(ROLE_PATH.read_text(encoding="utf-8").split())
    assert "never ask the person to type a slash command" in flat
    assert "never ask the person to type a slash command" in " ".join(
        GUIDE_PATH.read_text(encoding="utf-8").split()
    )
    for skill in ("init", "wsl", "vision"):
        text = (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
        assert "disable-model-invocation: true" in text


def test_req073_no_printed_first_run_line_asks_for_a_typed_command(tmp_path, monkeypatch, capsys):
    """Answer 8: day zero's every printed line and the first-run text name no slash or git command
    for the person to type (a sign-in or a `sudo` line aside)."""
    stub_gh(tmp_path, monkeypatch)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    lines: list[str] = []
    for step in range(1, 10):
        lines += printed(capsys, "--step", str(step))[1]
    folder = tmp_path / "empty"
    folder.mkdir()
    assert steward.main(["first-run", "--folder", str(folder)]) == 0
    lines += capsys.readouterr().out.splitlines()
    found = [ln for ln in lines if TYPED.search(ln) and "auth login" not in ln and "sudo" not in ln]
    assert not found, found
