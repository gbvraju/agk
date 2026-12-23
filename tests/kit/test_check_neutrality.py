"""Tests of scripts/agk/check_neutrality.py."""

from __future__ import annotations


def test_ac3_empty_list_passes(repo):
    """REQ-007 AC3"""
    repo.commit({"config/neutrality.txt": "# comment only\n", "a.md": "anything goes\n"})
    assert repo.run("check_neutrality.py").returncode == 0


def test_ac2_token_in_tracked_file_fails_without_echoing_token(repo):
    """REQ-007 AC2"""
    repo.commit({"config/neutrality.txt": "# t\nAcmeCorp\n", "src/a.md": "we love acmecorp\n"})
    proc = repo.run("check_neutrality.py")
    assert proc.returncode == 1
    assert "src/a.md:1" in proc.stdout
    assert "acmecorp" not in proc.stdout.lower()


def test_ac2_adr_directory_is_exempt(repo):
    """REQ-007 AC2"""
    repo.commit({"config/neutrality.txt": "AcmeCorp\n", "docs/adr/0001-x.md": "AcmeCorp\n"})
    assert repo.run("check_neutrality.py").returncode == 0


def test_token_list_file_itself_is_exempt(repo):
    """REQ-007 AC1"""
    repo.commit({"config/neutrality.txt": "AcmeCorp\n"})
    assert repo.run("check_neutrality.py").returncode == 0


def test_untracked_files_are_ignored_and_binary_skipped(repo):
    """REQ-007 AC2"""
    repo.commit({"config/neutrality.txt": "AcmeCorp\n"})
    (repo.root / "bin.dat").write_bytes(b"\xff\xfeAcmeCorp")
    repo.git("add", "bin.dat")
    (repo.root / "untracked.md").write_text("AcmeCorp\n")
    assert repo.run("check_neutrality.py").returncode == 0


def test_missing_token_file_fails(repo):
    """REQ-007 AC1"""
    repo.commit({"a.md": "x\n"})
    assert repo.run("check_neutrality.py").returncode == 1


# --- the one-file mode (brief #2584, ADR-1052) -------------------------------------------------


def test_one_file_mode_names_a_token_in_that_file_without_echoing_it(repo):
    """REQ-007 AC2: `--file PATH` reads that file only, untracked or not."""
    repo.commit({"config/neutrality.txt": "AcmeCorp\n", "clean.md": "x\n"})
    repo.write("src/a.md", "line one\nwe love acmecorp\n")
    proc = repo.run("check_neutrality.py", "--file", "src/a.md")
    assert proc.returncode == 1
    assert "src/a.md:2 (token #1 of config/neutrality.txt)" in proc.stdout
    assert "acmecorp" not in proc.stdout.lower()


def test_one_file_mode_passes_a_clean_file_while_another_file_is_dirty(repo):
    """REQ-007 AC2: only the named file is read."""
    repo.commit({"config/neutrality.txt": "AcmeCorp\n", "dirty.md": "AcmeCorp\n"})
    repo.write("clean.md", "nothing here\n")
    assert repo.run("check_neutrality.py", "--file", "clean.md").returncode == 0


def test_one_file_mode_takes_an_absolute_path(repo):
    """REQ-007 AC2: an absolute path inside the checkout is read as its relative one."""
    repo.commit({"config/neutrality.txt": "AcmeCorp\n"})
    repo.write("a.md", "AcmeCorp\n")
    proc = repo.run("check_neutrality.py", "--file", str(repo.root / "a.md"))
    assert proc.returncode == 1
    assert "a.md:1" in proc.stdout


def test_one_file_mode_skips_what_the_tree_run_skips(repo, tmp_path):
    """REQ-007 AC2: the exempt folder, the list itself, a binary, a missing file and a path
    outside the checkout pass with no output."""
    repo.commit({"config/neutrality.txt": "AcmeCorp\n", "docs/adr/0001-x.md": "AcmeCorp\n"})
    (repo.root / "bin.dat").write_bytes(b"\xff\xfeAcmeCorp")
    outside = repo.root.parent / "outside.md"
    outside.write_text("AcmeCorp\n")
    for rel in ("docs/adr/0001-x.md", "config/neutrality.txt", "bin.dat", "gone.md", str(outside)):
        proc = repo.run("check_neutrality.py", "--file", rel)
        assert (proc.returncode, proc.stdout) == (0, ""), rel


def test_one_file_mode_needs_a_path(repo):
    """REQ-007: `--file` alone, or another argument, is a usage error."""
    repo.commit({"config/neutrality.txt": "AcmeCorp\n"})
    assert repo.run("check_neutrality.py", "--file").returncode == 2
    assert repo.run("check_neutrality.py", "--other").returncode == 2
