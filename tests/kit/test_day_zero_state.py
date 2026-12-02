"""A first run's day-zero answers stay kept until the change that holds them merges (brief #2272).

REQ-073 AC7 and AC8 (SPEC-0066 rule 8, ADR-0938): `day_zero.py write` puts the answers into the
setup change's branch and no longer deletes the kept file; it marks it `written` with the branch.
`day_zero.py tidy` deletes the kept file only once `docs/sources/day-zero.md` is on the fetched
default branch; a change closed without merging leaves it. Invented data only (`example-bookings`);
a local git fixture whose `origin` is a bare repository beside it; no network, no model.
"""

from __future__ import annotations

import json
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "agk"))

import day_zero  # noqa: E402

WHO = ("-c", "user.email=member-example-1@example.com", "-c", "user.name=member-example-1")


def git(cwd: Path, *args: str) -> str:
    done = subprocess.run(  # nosec B603 B607 - fixed argument list, the scratch repository
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


@pytest.fixture
def home(tmp_path, monkeypatch) -> Path:
    claude = tmp_path / "home" / ".claude"
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(claude))
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    return claude


@pytest.fixture
def clone(tmp_path) -> Path:
    """The project after day zero's seven commands: one commit on `main`, pushed to `origin`."""
    root = tmp_path / "example-bookings"
    root.mkdir()
    (root / "README.md").write_text("# example-bookings\n", encoding="utf-8")
    git(root, "init", "-q", "-b", "main")
    git(root, *WHO, "add", ".")
    git(root, *WHO, "commit", "-q", "-m", "Start example-bookings")
    origin = tmp_path / "origin.git"
    git(tmp_path, "init", "-q", "--bare", str(origin))
    git(root, "remote", "add", "origin", str(origin))
    git(root, "push", "-q", "origin", "main")
    git(root, "fetch", "-q", "origin")
    return root


def kept(tmp_path: Path, root: Path) -> Path:
    words = tmp_path / "answer.txt"
    words.write_text("People who book a table at a small restaurant.", encoding="utf-8")
    args = ["keep", "--yes", "--folder", str(root), "--answer-file", str(words), "--id", "users"]
    assert day_zero.main(args) == 0
    return day_zero.kept_path(root)


def setup_change(root: Path) -> None:
    """The setup change on its own branch, holding the answers (answer 1)."""
    git(root, "switch", "-q", "-c", "agk/setup")
    assert day_zero.main(["write", "--root", str(root), "--folder", str(root)]) == 0
    git(root, *WHO, "add", ".")
    git(root, *WHO, "commit", "-q", "-m", "setup")


def merge(root: Path) -> None:
    git(root, "switch", "-q", "main")
    git(root, *WHO, "merge", "-q", "--ff-only", "agk/setup")
    git(root, "push", "-q", "origin", "main")
    git(root, "fetch", "-q", "origin")


def test_write_keeps_the_file_marked_written_with_the_branch(tmp_path, home, clone):
    """REQ-073 AC7: answer 2: the kept answers stay after `write`, marked with the branch."""
    path = kept(tmp_path, clone)
    setup_change(clone)
    assert (clone / day_zero.SOURCE).is_file()
    assert path.is_file(), "write deleted the kept answers before their change merged"
    state = json.loads(path.read_text(encoding="utf-8"))
    assert state["written"] == "agk/setup"
    assert [r["id"] for r in state["answers"]] == ["users"]


def test_tidy_keeps_the_file_while_the_change_is_not_merged(tmp_path, home, clone, capsys):
    """REQ-073 AC7: answer 2: before the merge, `tidy` deletes nothing."""
    path = kept(tmp_path, clone)
    setup_change(clone)
    git(clone, "switch", "-q", "main")
    assert day_zero.main(["tidy", "--root", str(clone), "--folder", str(clone)]) == 0
    assert "kept" in capsys.readouterr().out
    assert path.is_file()


def test_tidy_deletes_the_file_once_the_page_is_on_the_default_branch(
    tmp_path, home, clone, capsys
):
    """REQ-073 AC7: answer 2 and Q-2272-1: on the fetched default branch the page is the record."""
    path = kept(tmp_path, clone)
    setup_change(clone)
    merge(clone)
    assert day_zero.main(["tidy", "--root", str(clone), "--folder", str(clone)]) == 0
    assert "removed" in capsys.readouterr().out
    assert not path.exists()


def test_a_closed_unmerged_change_leaves_the_kept_file(tmp_path, home, clone):
    """REQ-073 AC7: answer 7: the change closed without merging; nothing is lost."""
    path = kept(tmp_path, clone)
    setup_change(clone)
    git(clone, "switch", "-q", "main")
    git(clone, "branch", "-q", "-D", "agk/setup")
    assert day_zero.main(["tidy", "--root", str(clone), "--folder", str(clone)]) == 0
    assert path.is_file()
    assert day_zero.main(["write", "--root", str(clone), "--folder", str(clone)]) == 0
    assert (clone / day_zero.SOURCE).is_file(), "the answers can be written again"


def test_tidy_never_deletes_answers_not_yet_written(tmp_path, home, clone):
    """REQ-073 AC7: a page on the default branch that `write` did not make for these answers."""
    path = kept(tmp_path, clone)
    (clone / day_zero.SOURCE).parent.mkdir(parents=True)
    (clone / day_zero.SOURCE).write_text("the person's own page\n", encoding="utf-8")
    git(clone, *WHO, "add", ".")
    git(clone, *WHO, "commit", "-q", "-m", "own page")
    git(clone, "push", "-q", "origin", "main")
    git(clone, "fetch", "-q", "origin")
    assert day_zero.main(["tidy", "--root", str(clone), "--folder", str(clone)]) == 0
    assert path.is_file()


def test_a_later_keep_after_write_clears_the_written_mark(tmp_path, home, clone):
    """REQ-073 AC7: an answer kept after `write` is not in the change, so the mark goes."""
    path = kept(tmp_path, clone)
    setup_change(clone)
    kept(tmp_path, clone)
    assert "written" not in json.loads(path.read_text(encoding="utf-8"))
