"""In a project the steward keeps a business user's chat plain and steady (brief #2297, ADR-0952).

REQ-073: a recorded solo run drives a start behind `origin`, the replies of one session and a
kit fault, and fails on any stop for a yes on a clean fast-forward, any reply that
`steward_voice.py check` refuses, or a report written outside the chat. The role file and the
guides hold answers 2, 3 and 6; `start` prints the working-copy line from a WSL state (answer 4).
The tidy of the helper folders (answer 5) is tested in `test_session_tidy.py`, beside the tidy it
limits. Invented data only (example.com); a local git fixture as `origin`; no network, no model.
"""

from __future__ import annotations

import json
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "agk"))

import common  # noqa: E402
import pytest  # noqa: E402
import steward  # noqa: E402
import steward_voice as voice  # noqa: E402

if not (ROOT / "kit" / "manifest.json").is_file():  # an install, or a copy of the kit's tests
    pytest.skip("reads the kit's own files (kit/ is kit-only)", allow_module_level=True)
ROLE = (ROOT / ".claude" / "agents" / "steward.md").read_text(encoding="utf-8")
VOICE = (ROOT / "docs" / "guides" / "steward-voice.md").read_text(encoding="utf-8")
FIRST_RUN = (ROOT / "docs" / "guides" / "steward-first-run.md").read_text(encoding="utf-8")
FLAT = " ".join(ROLE.split())


def git(*args: str, cwd: Path) -> None:
    subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *args], cwd=cwd, check=True, capture_output=True
    )


def commit(cwd: Path, name: str) -> None:
    (cwd / name).write_text("example\n", encoding="utf-8")
    git("add", name, cwd=cwd)
    git("-c", "user.name=member-example-1", "-c", "user.email=m1@example.com",
        "commit", "-q", "-m", name, cwd=cwd)  # fmt: skip


@pytest.fixture
def clone(tmp_path, monkeypatch) -> Path:
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.delenv("AGK_AGENT", raising=False)
    up = tmp_path / "up"
    up.mkdir()
    git("init", "-q", "-b", "main", cwd=up)
    commit(up, "a.txt")
    git("clone", "-q", str(up), str(tmp_path / "p"), cwd=tmp_path)
    return tmp_path / "p"


# --- answers 2, 3, 5 and 6: the role file and the guides --------------------------------------


def test_req073_the_role_file_says_one_plain_line_before_each_step_and_no_raw_output():
    assert "before a command, say what it does and why" in FLAT
    assert "no raw output" in FLAT and "10. **No raw output.**" in VOICE
    assert "one plain sentence of what it does and why" in " ".join(VOICE.split())


def test_req073_the_role_file_stays_open_while_the_person_is_there():
    assert "never after each answer" in FLAT and "`end` only when they are done" in FLAT
    assert "`AGK_STEWARD_START=conductor`" in FLAT and "end when your queue is empty" in FLAT


def test_req073_a_kit_fault_is_shown_in_the_chat_and_posted_on_a_yes():
    assert "helper folders and kit faults, follow `docs/guides/steward-first-run.md`" in FLAT
    guide = " ".join(FIRST_RUN.split())
    assert "steward_owner.py defect" in guide and "with `--post`" in guide
    assert "Never write the report to a temporary folder" in guide


def test_req073_the_guide_names_the_working_copy_and_updates():
    guide = " ".join(FIRST_RUN.split())
    assert "--wsl-state" in guide and "`working copy:" in FLAT and "working copy:" in guide
    assert "`updated:" in FLAT and "is updated on its own" in guide


# --- answer 4: one working copy -----------------------------------------------------------------


def test_req073_the_wsl_state_names_the_working_copy(tmp_path):
    state = tmp_path / "wsl-state.json"
    state.write_text(json.dumps({"project_dir": "/home/member/shop-example"}), encoding="utf-8")
    folder = tmp_path / "shop"
    assert steward.working_copy(folder, state) == [
        f"working copy: /home/member/shop-example; this folder {folder} follows it"
    ]
    assert steward.working_copy(folder, None) == []  # no WSL: one copy, no line


@pytest.mark.parametrize("text", ["not json", "[]", '{"project_dir": ""}', None])
def test_req073_a_wsl_state_that_cannot_be_read_says_not_read(tmp_path, text):
    state = tmp_path / "wsl-state.json"
    if text is not None:
        state.write_text(text, encoding="utf-8")
    assert steward.working_copy(tmp_path, state) == ["working copy: not read"]


def test_req073_start_prints_the_working_copy_line_first(clone, monkeypatch, tmp_path):
    state = tmp_path / "wsl-state.json"
    state.write_text(json.dumps({"project_dir": "/home/member/shop-example"}), encoding="utf-8")
    monkeypatch.setattr(steward, "started", lambda *a: (0, ["memory: #1"]))
    monkeypatch.setattr(steward, "resume_lines", lambda root: [])
    code, lines = steward.start(clone, "s-example-1", None, None, state)
    assert code == 0 and lines[0].startswith("working copy: /home/member/shop-example;")
    (clone / "a.txt").write_text("changed\n", encoding="utf-8")  # uncommitted work: said, kept
    commit(clone.parent / "up", "b.txt")
    code, lines = steward.start(clone, "s-example-1", None, None, state)
    assert code == 1 and lines[1].startswith("branch: main is 1 commit behind origin, with 1")
    assert (clone / "a.txt").read_text(encoding="utf-8") == "changed\n"


# --- answer 9: the recorded solo run --------------------------------------------------------------

REPLIES = (  # what the steward said in the recorded run, after this brief
    "Your folder had one new change from GitHub; I brought it up to date.",
    "I will check the shop's settings now; this reads the project's settings file.",
    "The sign-up page is ready for your review at https://example.com/shop.",
    "The work happens in your Linux folder; this Windows folder follows it.",
    "I removed two finished helper folders; nothing of yours was touched.",
    "I found a fault in the kit itself. Here is the short report:\n"
    "- What happened: the setup check stopped on a missing reviewer.\n"
    "- What should happen: setup names the reviewer to add.\n"
    "Shall I send it to the kit's makers? I recommend yes.",
)


def test_req073_a_recorded_solo_run_stays_plain_and_steady(clone, monkeypatch):
    commit(clone.parent / "up", "b.txt")  # the person's own merge on GitHub
    monkeypatch.setattr(steward, "started", lambda *a: (0, ["memory: #1"]))
    monkeypatch.setattr(steward, "resume_lines", lambda root: [])
    code, lines = steward.start(clone, "s-example-1", None, None)
    assert code == 0 and not any(x.startswith("branch:") for x in lines)  # no stop for a yes
    assert lines[0] == "updated: 1 commit from GitHub (your latest merge)"
    for reply in REPLIES:  # three answers and more, one session: no end in between
        assert voice.problems(reply) == [], reply
    assert common.branch_check(clone) is None
    raw = "I wrote the report to /tmp/claude-0/scratchpad/kit-fault-report.md for you."
    assert any(p.startswith("voice: rule 10:") for p in voice.problems(raw))
