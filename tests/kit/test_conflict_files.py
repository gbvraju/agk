"""Tests of the conflict list of a repository's session branches (brief #2637, ADR-1073; REQ-057).

`conflict_files.py --days N` replays every merge commit of the session branches (`claude/` by
default) with `git merge-tree` on its two parents and prints each conflicting file with its count,
most first, saying whether it is unioned (`git check-attr merge`) and whether it is a shared index
(`[flow] shared_indexes`). Fixture repositories only (the `repo` fixture); invented data, no
network.
"""

from __future__ import annotations

import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT / "scripts" / "agk"))

import conflict_files  # noqa: E402

LIST = "rows.txt"
BASE = "# the rows\nrow zero\n"


def merged(repo, branch: str, other: str) -> None:
    """A merge commit on BRANCH of OTHER whose tree is BRANCH's own, as a person's resolution leaves
    it; the replay reads only the two parents."""
    tree = repo.git("rev-parse", f"{branch}^{{tree}}").strip()
    first = repo.git("rev-parse", branch).strip()
    second = repo.git("rev-parse", other).strip()
    sha = repo.git("commit-tree", tree, "-p", first, "-p", second, "-m", "merge").strip()
    repo.git("update-ref", f"refs/heads/{branch}", sha)


def two_appends(repo, attributes: str | None = None) -> None:
    """Two session branches that each append one row at the end of one list, the second merging
    the first: one replay, one conflict in that list unless it is unioned."""
    files = {LIST: BASE, "other.txt": "x\n"}
    if attributes is not None:
        files[".gitattributes"] = attributes
    repo.commit(files, "base")
    repo.branch("claude/brief-1")
    repo.commit({LIST: BASE + "row one\n"}, "one")
    repo.git("checkout", "-q", "main")
    repo.branch("claude/brief-2")
    repo.commit({LIST: BASE + "row two\n"}, "two")
    merged(repo, "claude/brief-2", "claude/brief-1")
    repo.git("checkout", "-q", "main")


def test_two_appends_show_the_list_once(repo) -> None:
    """REQ-057: two appended rows in one list that is not unioned show that file once, count 1."""
    two_appends(repo)
    proc = repo.run("conflict_files.py", "--days", "30")
    assert proc.returncode == 0, proc.stderr
    lines = proc.stdout.splitlines()
    assert lines[0] == "conflict_files: 1 merges in 30 days, 1 conflicted, 0 unknown"
    assert lines[1:] == [f"1 {LIST} unioned: no shared index: no"]


def test_a_union_line_clears_the_list(repo) -> None:
    """REQ-057: with a union line for the list, the same replay shows no conflicting file."""
    two_appends(repo, f"{LIST} merge=union\n")
    proc = repo.run("conflict_files.py", "--days", "30")
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.splitlines() == [
        "conflict_files: 1 merges in 30 days, 0 conflicted, 0 unknown"
    ]


def test_a_shared_index_is_named(repo) -> None:
    """REQ-057: a conflicting file that `[flow] shared_indexes` lists says so."""
    two_appends(repo)
    repo.commit({"agk.toml": f'[flow]\nshared_indexes = ["{LIST}"]\n'}, "settings")
    proc = repo.run("conflict_files.py", "--days", "30")
    assert proc.returncode == 0, proc.stderr
    assert f"1 {LIST} unioned: no shared index: yes" in proc.stdout.splitlines()


def test_most_conflicting_first(repo) -> None:
    """REQ-057: files are listed by count, most first, then by path."""
    repo.commit({LIST: BASE, "b.txt": "b\n", "a.txt": "a\n"}, "base")
    for n, names in ((1, (LIST, "a.txt", "b.txt")), (2, (LIST, "b.txt")), (3, (LIST,))):
        repo.git("checkout", "-q", "main")
        repo.branch(f"claude/brief-{n}x")
        repo.commit({name: f"left {n}\n" for name in names}, "left")
        repo.git("checkout", "-q", "main")
        repo.branch(f"claude/brief-{n}")
        repo.commit({name: f"right {n}\n" for name in names}, "right")
        merged(repo, f"claude/brief-{n}", f"claude/brief-{n}x")
    repo.git("checkout", "-q", "main")
    proc = repo.run("conflict_files.py", "--days", "30")
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.splitlines() == [
        "conflict_files: 3 merges in 30 days, 3 conflicted, 0 unknown",
        f"3 {LIST} unioned: no shared index: no",
        "2 b.txt unioned: no shared index: no",
        "1 a.txt unioned: no shared index: no",
    ]


def test_no_session_branch(repo) -> None:
    """REQ-057: with no merge on a session branch it prints `no merges in N days`."""
    repo.commit({LIST: BASE}, "base")
    proc = repo.run("conflict_files.py", "--days", "7")
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == "no merges in 7 days\n"


def test_a_failed_replay_is_unknown(repo, monkeypatch, capsys) -> None:
    """REQ-057: a replay that fails is counted as `unknown`, never dropped."""
    two_appends(repo)
    monkeypatch.chdir(repo.root)
    monkeypatch.setattr(conflict_files, "replay", lambda root, first, second: None)
    assert conflict_files.main(["--days", "30"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "conflict_files: 1 merges in 30 days, 0 conflicted, 1 unknown",
        "1 unknown (the replay failed)",
    ]


def test_usage_is_refused(repo) -> None:
    """REQ-057: a bad option or a day count that is not a positive whole number is refused."""
    repo.commit({LIST: BASE}, "base")
    for args in (["--days"], ["--days", "0"], ["--days", "x"], ["--other"]):
        proc = repo.run("conflict_files.py", *args)
        assert proc.returncode == 2, args
        assert proc.stderr.startswith("usage: conflict_files.py"), args
