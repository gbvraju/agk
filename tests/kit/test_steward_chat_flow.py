"""In a project the steward keeps a business user's chat plain and steady (brief #2297, ADR-0952).

REQ-073: a recorded solo run drives a start behind `origin`, three answers, a WSL state, two
merged helper worktrees and a kit fault, and fails on any stop for a yes on a clean fast-forward,
any end before the person stops, any helper worktree left, any reply that `steward_voice.py check`
refuses, or a report written outside the chat. The role file and the voice guide hold answers 2,
3, 5 and 6; `start` prints the working-copy line from a WSL state (answer 4); the tidy of the
helper folders removes only a merged, clean one (answer 5). Invented data only (example.com); a
local git fixture as `origin`; recorded GitHub responses; no network, no model.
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
import session as session_module  # noqa: E402
import steward  # noqa: E402
import steward_voice as voice  # noqa: E402
from test_session_tidy import branches, pull, reader, started, worktree  # noqa: E402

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
    assert "one plain sentence of what it does and why" in FLAT
    assert "never paste command output" in FLAT and "rule 9" in VOICE
    assert "one plain sentence of what it does and why" in " ".join(VOICE.split())


def test_req073_the_role_file_stays_open_while_the_person_is_there():
    assert "never end after each answer" in FLAT
    assert "only when the person says they are done" in FLAT
    assert "`AGK_STEWARD_START=conductor`" in FLAT and "end when your queue is empty" in FLAT


def test_req073_the_role_file_shows_a_kit_fault_in_the_chat_and_posts_on_a_yes():
    assert "steward_owner.py defect" in FLAT and "--post" in FLAT
    assert "never write the report to a temporary folder" in FLAT


def test_req073_the_role_file_tidies_its_helper_folders_and_names_the_working_copy():
    assert "session.py tidy --apply --helpers" in FLAT
    assert "--wsl-state" in FLAT and "working copy:" in FLAT
    assert "updated:" in FIRST_RUN and "on its own" in FIRST_RUN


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


# --- answer 5: helper folders are tidied ----------------------------------------------------------

HELPERS = ("agk-setup-settings", "agk-vision", "agk-design", "agk-proto")


def helpers_plan(repo, table) -> dict[str, session_module.TidyItem]:
    items = session_module.tidy_items(repo.root, reader(table), [], repo.root, helpers=HELPERS)
    return {i.branch: i for i in items}


def test_req073_the_tidy_removes_only_a_merged_clean_helper_worktree(repo):
    started(repo)
    vision, v_tip = worktree(repo, "agk-vision", branch="setup-vision")
    design, d_tip = worktree(repo, "agk-design", branch="setup-design", files={"x.md": "draft\n"})
    proto, p_tip = worktree(repo, "agk-proto", branch="setup-proto")
    other, o_tip = worktree(repo, "agk-cb-example", branch="feature/x")
    locked, l_tip = worktree(repo, "agk-setup-settings", branch="setup-settings")
    repo.git("worktree", "lock", str(locked))
    table = {
        "setup-vision": [pull(1, "setup-vision", v_tip)],
        "setup-design": [pull(2, "setup-design", d_tip)],
        "setup-proto": [pull(3, "setup-proto", p_tip, merged=False)],
        "feature/x": [pull(4, "feature/x", o_tip)],
        "setup-settings": [pull(5, "setup-settings", l_tip)],
    }
    items = helpers_plan(repo, table)
    assert items["setup-vision"].kept is None
    assert items["setup-design"].kept == "uncommitted files"
    assert items["setup-proto"].kept == "closed without merging"
    assert items["feature/x"].kept == "not a helper folder"
    assert items["setup-settings"].kept == "locked"
    done = session_module.tidy_apply(repo.root, list(items.values()))
    assert done == [f"removed {vision} setup-vision #1 merged"]
    assert not vision.exists() and design.exists() and proto.exists() and other.exists()
    assert "setup-vision" not in branches(repo) and "setup-design" in branches(repo)


def test_req073_the_tidy_cli_takes_helpers_and_refuses_an_unknown_flag(capsys):
    assert session_module.main(["tidy", "--helpers", "--force"]) == 2
    assert "--helpers" in capsys.readouterr().out


# --- answer 9: the recorded solo run --------------------------------------------------------------

REPLIES = (  # what the steward said in the recorded run, after this brief
    "Your folder had one new change from GitHub; I brought it up to date.",
    "I will check the shop's settings now; this reads the project's settings file.",
    "Done: the sign-up page is ready for your review at https://example.com/shop.",
    "The work happens in your Linux folder; this Windows folder follows it.",
    "I removed two finished helper folders; nothing of yours was touched.",
    "I found a fault in the kit itself. Here is the short report:\n"
    "- What happened: the setup check stopped on a missing reviewer.\n"
    "- What should happen: setup names the reviewer to add.\n"
    "Shall I send it to the kit's makers? I recommend yes.",
)


def test_req073_a_recorded_solo_run_stays_plain_steady_and_tidy(clone, repo, monkeypatch):
    commit(clone.parent / "up", "b.txt")  # the person's own merge on GitHub
    monkeypatch.setattr(steward, "started", lambda *a: (0, ["memory: #1"]))
    monkeypatch.setattr(steward, "resume_lines", lambda root: [])
    code, lines = steward.start(clone, "s-example-1", None, None)
    assert code == 0 and not any(x.startswith("branch:") for x in lines)  # no stop for a yes
    assert lines[0] == "updated: 1 commit from GitHub (your latest merge)"
    for reply in REPLIES:  # three answers and more, one session: no end in between
        assert voice.problems(reply) == [], reply
    started(repo)
    vision, v_tip = worktree(repo, "agk-vision", branch="setup-vision")
    design, d_tip = worktree(repo, "agk-design", branch="setup-design")
    table = {b: [pull(n, b, t)] for n, (b, t) in enumerate(
        (("setup-vision", v_tip), ("setup-design", d_tip)), 1)}  # fmt: skip
    session_module.tidy_apply(repo.root, list(helpers_plan(repo, table).values()))
    assert not vision.exists() and not design.exists()  # no helper folder left
    assert common.branch_check(clone) is None
    raw = "I wrote the report to /tmp/claude-0/scratchpad/kit-fault-report.md for you."
    assert any(p.startswith("voice: rule 9:") for p in voice.problems(raw))
