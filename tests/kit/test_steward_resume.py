"""A restart keeps a first run's state: every start reads what is waiting (brief #2272).

REQ-073 AC7 and AC8 (SPEC-0065 rules 5, 7 and 13, SPEC-0066 rule 8, ADR-0938): `setup.py` keeps the
person's setup answers and the steps left `waiting` or `failed` in `<git dir>/agk/setup.json`, and a
recorded answer is never asked twice; `steward.py start` prints `day-zero:` and `setup: waiting`
lines before its other lines and holds the onboarding question back while either exists; an
unreadable record is named by its setting. The role file and the first-run guide post the approval
question before asking for a yes. A fake machine read, saved GitHub answers, a recorded `gh` double
and scratch git repositories; no network, no model; invented data of example.com only.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess  # nosec B404 - the tests' own scratch repository, fixed argument lists
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))
_spec = importlib.util.spec_from_file_location("agk_setup_resume", SCRIPTS / "setup.py")
setup = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(setup)
import day_zero  # noqa: E402
import steward  # noqa: E402
from test_steward_memory import NOW, GitHub  # noqa: E402

AGENT = ROOT / ".claude" / "agents" / "steward.md"
GUIDE = ROOT / "docs" / "guides" / "steward-first-run.md"
WHO = ("-c", "user.email=member-example-1@example.com", "-c", "user.name=member-example-1")
TOOLS = {"python": "3.12.1", "git": "2.43.0", "gh": "2.50.0", "claude": "2.1.0", "node": "20.11.0"}


def git(root: Path, *args: str) -> str:
    done = subprocess.run(  # nosec B603 B607 - fixed argument list, the scratch repository
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    """A solo project clone with no `origin` (the branch check passes) and its own Claude folder."""
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "home" / ".claude"))
    monkeypatch.setenv("AGK_STEWARD_CACHE", str(tmp_path / "cache.json"))
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    root = tmp_path / "example-bookings"
    root.mkdir()
    (root / "agk.toml").write_text('review_mode = "solo"\n', encoding="utf-8")
    (root / "Containerfile").write_text("FROM example\n", encoding="utf-8")
    git(root, "init", "-q", "-b", "main")
    git(root, *WHO, "add", ".")
    git(root, *WHO, "commit", "-q", "-m", "example")
    return root


def record_file(root: Path) -> Path:
    return Path(git(root, "rev-parse", "--absolute-git-dir")) / "agk" / "setup.json"


def save(root: Path, record: dict) -> None:
    path = record_file(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record), encoding="utf-8")


def keep(tmp_path: Path, root: Path) -> None:
    words = tmp_path / "answer.txt"
    words.write_text("People who book a table at a small restaurant.", encoding="utf-8")
    args = ["keep", "--yes", "--folder", str(root), "--answer-file", str(words), "--id", "users"]
    assert day_zero.main(args) == 0


def machine(**over) -> dict:
    found = {
        "os": "Linux", "os_version": "6.1", "wsl": "absent", "memory_total_gb": 16,
        "memory_available_gb": 12, "cores": 8, "disk_free_gb": 100, "admin": False,
        "tools": dict(TOOLS, podman=None, docker=None), "winget": "absent",
        "proxy": "none", "remote": "example-org/example-bookings",
    }  # fmt: skip
    return found | over


def run(root: Path, capsys, form: str, *extra: str, fake: dict | None = None) -> tuple[int, str]:
    m, g = root.parent / "machine.json", root.parent / "github.json"
    m.write_text(json.dumps(fake or machine()), encoding="utf-8")
    g.write_text(json.dumps({"lease": "free", "running": 0}), encoding="utf-8")
    code = setup.main([form, "--machine", str(m), "--github", str(g), "--root", str(root), *extra])
    return code, capsys.readouterr().out


def asked(root: Path, capsys) -> list[str]:
    code, out = run(root, capsys, "ask", "--json")
    assert code == 0
    return [q["id"] for q in json.loads(out)["questions"]]


def started(root: Path) -> list[str]:
    """A restart: a fresh memory double and no cache left by the run before."""
    (root.parent / "cache.json").unlink(missing_ok=True)
    code, lines = steward.start(root, "s1", GitHub(), NOW)
    assert code == 0, lines
    return lines


# --- answer 3: the setup record keeps the choices and the waiting steps ---


def test_plan_records_the_answers_and_a_recorded_engine_is_never_asked_again(project, capsys):
    """REQ-073 AC8: answer 3: `engine=podman` given once is kept; `ask` never asks it twice."""
    assert "engine" in asked(project, capsys)
    code, _ = run(project, capsys, "plan", "--answer", "engine=podman", "--answer", "team=solo")
    assert code == 0
    record = json.loads(record_file(project).read_text(encoding="utf-8"))
    assert record["answers"] == {"engine": "podman", "team": "solo"}
    assert "engine" not in asked(project, capsys)


def test_ask_reads_a_recorded_engine_written_by_an_earlier_run(project, capsys):
    """REQ-073 AC8: answer 3: the record alone is enough; nothing on the command line."""
    save(project, {"tasks": [], "settings": [], "answers": {"engine": "podman"}})
    assert "engine" not in asked(project, capsys)


def test_plan_records_the_waiting_steps_and_status_clears_one_done_by_hand(
    project, capsys, monkeypatch
):
    """REQ-073 AC8: answers 3 and 7: `waiting` steps are kept with their note; done by hand, the
    next `status` clears them."""
    run(project, capsys, "plan", fake=machine(tools=dict(TOOLS, gh=None, podman=None)))
    waiting = json.loads(record_file(project).read_text(encoding="utf-8"))["waiting"]
    assert {"gh", "engine"} <= {w["step"] for w in waiting}
    assert all(w["note"] for w in waiting)
    monkeypatch.setattr(setup, "run_cmd", lambda args, cwd: 0)
    run(project, capsys, "status", fake=machine(tools=dict(TOOLS, podman="4.9.3")))
    waiting = json.loads(record_file(project).read_text(encoding="utf-8"))["waiting"]
    assert not {"gh", "engine"} & {w["step"] for w in waiting}


def test_an_unreadable_record_is_never_overwritten_by_plan(project, capsys):
    """REQ-073 AC8: answer 6: the record `back` needs is left as it was."""
    record_file(project).parent.mkdir(parents=True)
    record_file(project).write_text("not json", encoding="utf-8")
    code, _ = run(project, capsys, "plan", "--answer", "engine=podman")
    assert code == 0
    assert record_file(project).read_text(encoding="utf-8") == "not json"


# --- answer 4: every start reads them first ---


def test_start_names_the_kept_answers_and_the_waiting_step_before_its_other_lines(
    tmp_path, project
):
    """REQ-073 AC7: answer 4: the first lines are the playback lines."""
    keep(tmp_path, project)
    save(project, {"tasks": [], "settings": [], "waiting": [{"step": "wsl", "note": "sign in"}]})
    lines = started(project)
    assert lines[0] == "day-zero: kept 1 answers (written: not yet)"
    assert lines[1].startswith("setup: waiting wsl")
    assert any(line.startswith("memory: ") for line in lines[2:])


def test_start_holds_the_onboarding_question_back_while_state_is_kept(tmp_path, project):
    """REQ-073 AC7: answer 4: no onboarding question until the playback is confirmed."""
    assert any(line.startswith("ask: ") for line in started(project))
    keep(tmp_path, project)
    lines = started(project)
    assert not any(line.startswith("ask: ") for line in lines)


def test_start_names_an_unreadable_record_by_its_setting(project):
    """REQ-073 AC8: answer 6: the refusal names `setup.json`, never a value; nothing asked."""
    record_file(project).parent.mkdir(parents=True)
    record_file(project).write_text("[1, 2]", encoding="utf-8")
    lines = started(project)
    assert lines[0] == "setup: record unreadable (setting: setup.json)"


def test_personal_mode_reads_the_same_records(tmp_path, project):
    """REQ-073 AC8: answer 6: personal mode prints the same lines; nothing is posted."""
    (project / "agk.toml").write_text('[personal]\nforge = "files"\n', encoding="utf-8")
    keep(tmp_path, project)
    gh = GitHub()
    code, lines = steward.start(project, "s1", gh, NOW)
    assert code == 0 and lines[0].startswith("day-zero: kept 1 answers")
    assert gh.calls == [] and not any(line.startswith("ask: ") for line in lines)


# --- answer 8: the class stays closed: a recorded first run stopped after each step ---


def test_a_restart_at_each_point_of_a_first_run_opens_with_the_playback(tmp_path, project, capsys):
    """REQ-073 AC7: answer 8: answers kept, change opened, WSL waiting, change merged."""
    keep(tmp_path, project)
    seen = [started(project)[0]]
    git(project, "switch", "-q", "-c", "agk/setup")
    assert day_zero.main(["write", "--root", str(project), "--folder", str(project)]) == 0
    git(project, *WHO, "add", ".")
    git(project, *WHO, "commit", "-q", "-m", "setup")
    git(project, "switch", "-q", "main")
    seen.append(started(project)[0])
    save(project, {"tasks": [], "settings": [], "waiting": [{"step": "wsl", "note": "sign in"}]})
    third = started(project)
    origin = tmp_path / "origin.git"
    git(tmp_path, "init", "-q", "--bare", str(origin))
    git(project, "remote", "add", "origin", str(origin))
    git(project, *WHO, "merge", "-q", "--ff-only", "agk/setup")
    git(project, "push", "-q", "origin", "main")
    git(project, "fetch", "-q", "origin")
    fourth = started(project)
    assert seen == [
        "day-zero: kept 1 answers (written: not yet)",
        "day-zero: kept 1 answers (written: agk/setup)",
    ]
    assert third[:2] == [seen[1], "setup: waiting wsl: sign in"]
    assert fourth[0] == "setup: waiting wsl: sign in", "merged: the kept answers are tidied away"
    assert not day_zero.kept_path(project).exists()
    for lines in (third, fourth):
        assert not any(line.startswith("ask: ") for line in lines)


# --- answer 5: the approval question comes first ---


def test_the_role_file_and_the_guide_post_the_ask_before_asking_for_a_yes():
    """REQ-073 AC8: answer 5: `ask --target` is posted first; a yes is never refused."""
    guide = " ".join(GUIDE.read_text(encoding="utf-8").split())
    assert "post `steward_owner.py ask --target` as soon as its checks are green" in guide
    assert "never ask for a yes that `approve` would refuse" in guide
    assert "`day-zero:" in guide and "`setup: waiting" in guide
    agent = " ".join(AGENT.read_text(encoding="utf-8").split())
    assert "`ask --target` first pins" in agent
    assert "`day-zero:`, `setup:`, `updated:`, `working copy:` or `branch:` line" in agent
    assert "kit faults, follow `docs/guides/steward-first-run" in agent  # brief #2297
