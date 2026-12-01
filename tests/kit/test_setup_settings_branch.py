"""`setup.py settings --yes` writes the person's choices into the install branch when the default
branch has no `agk.toml` yet, so setup sends ONE pull request (brief #2269 answer 1, ADR-0937;
REQ-072).

Scratch origins and clones in `tmp_path`, invented names (example.com); no network, no `gh`.
"""

from __future__ import annotations

import importlib.util
import subprocess  # nosec B404 - the tests' own scratch repositories, fixed argument lists
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))
import merge_cleared  # noqa: E402
import wsl  # noqa: E402

_spec = importlib.util.spec_from_file_location("agk_setup_2269", SCRIPTS / "setup.py")
setup = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(setup)

WHO = ("-c", "user.email=member-example-1@example.com", "-c", "user.name=member-example-1")
TODAY = "2026-12-01"
TOML = 'review_mode = "solo"\n'
CHOICE = [("steward", "approvals", "chat")]


def git(root: Path, *args: str) -> str:
    done = subprocess.run(  # nosec B603 B607 - fixed argument list, the scratch repository
        ["git", "-C", str(root), *WHO, *args], capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


def clone_of(tmp_path: Path, main_toml: bool = False) -> Path:
    origin, root = tmp_path / "origin.git", tmp_path / "demo"
    bare = ["git", "init", "-q", "--bare", "-b", "main", str(origin)]
    subprocess.run(bare, check=True)  # nosec B603 - fixed argument list, the scratch origin
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "remote", "add", "origin", str(origin))
    (root / "README.md").write_text("# demo\n", encoding="utf-8")
    if main_toml:
        (root / "agk.toml").write_text(TOML, encoding="utf-8")
        (root / "docs" / "adr").mkdir(parents=True)
        (root / "docs" / "adr" / "0001-adopt-agk.md").write_text("# ADR-0001\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "Start")
    git(root, "push", "-q", "origin", "main")
    git(root, "fetch", "-q", "origin")
    return root


def installed(root: Path) -> None:
    """What `/agk:init` leaves on the install branch: `agk.toml` and the kit's files, all new."""
    git(root, "checkout", "-q", "-b", merge_cleared.SETUP_BRANCH)
    (root / "agk.toml").write_text(TOML, encoding="utf-8")
    (root / "docs" / "adr").mkdir(parents=True)
    (root / "docs" / "adr" / "0001-adopt-agk.md").write_text("# ADR-0001\n", encoding="utf-8")


def test_req072_settings_go_into_the_install_branch_when_main_has_no_agk_toml(tmp_path):
    """REQ-072: answer 1: one pull request: the choices and their ADR beside the install."""
    root = clone_of(tmp_path)
    installed(root)
    lines = setup.write_settings(root, lambda base: CHOICE, TODAY)
    assert git(root, "branch", "--show-current") == merge_cleared.SETUP_BRANCH
    data = tomllib.loads((root / "agk.toml").read_text(encoding="utf-8"))
    assert data["steward"]["approvals"] == "chat" and data["review_mode"] == "solo"
    assert (root / "docs" / "adr" / "0002-the-project-settings-chosen-in-setup.md").is_file()
    added = [line for line in lines if "git add " in line]
    assert len(added) == 1 and " -A " not in added[0], lines
    for name in ("agk.toml", "docs/adr/0001-adopt-agk.md",
                 "docs/adr/0002-the-project-settings-chosen-in-setup.md"):  # fmt: skip
        assert f" {name} " in added[0], added
    assert any("Set up AGK: the workforce and your choices" in line for line in lines), lines


def test_req072_an_unrelated_untracked_file_is_not_staged(tmp_path):
    """REQ-072: the fix list of a90220ad item 3: the install's `git add` names the install's own
    files, never `-A`: a local `.env` or notes beside them stay out of the pushed commit."""
    root = clone_of(tmp_path)
    installed(root)
    (root / ".env").write_text("EXAMPLE=1\n", encoding="utf-8")
    (root / "notes.txt").write_text("mine\n", encoding="utf-8")
    lines = setup.write_settings(root, lambda base: CHOICE, TODAY)
    added = next(line for line in lines if "git add " in line)
    assert ".env" not in added and "notes.txt" not in added and " -A " not in added, added
    assert " agk.toml " in added, added


def test_req072_settings_read_the_install_branchs_own_agk_toml(tmp_path):
    """REQ-072: answer 1: FIND is given the install's `agk.toml`, so only missing settings go in."""
    root = clone_of(tmp_path)
    installed(root)
    seen: list[dict] = []
    setup.write_settings(root, lambda base: seen.append(base) or CHOICE, TODAY)
    assert seen == [{"review_mode": "solo"}]


def test_req072_an_install_branch_with_other_changes_is_refused(tmp_path):
    """REQ-072: answer 1: a changed tracked file is not the install alone."""
    root = clone_of(tmp_path)
    installed(root)
    (root / "README.md").write_text("# changed\n", encoding="utf-8")
    with pytest.raises(wsl.Refusal, match=r"path class: the working tree"):
        setup.write_settings(root, lambda base: CHOICE, TODAY)


def test_req072_another_branch_without_agk_toml_on_main_is_refused_as_today(tmp_path):
    """REQ-072: answer 1: only the install branch takes the settings before the install merged."""
    root = clone_of(tmp_path)
    (root / "agk.toml").write_text(TOML, encoding="utf-8")
    with pytest.raises(wsl.Refusal, match=r"cannot be read \(path class: agk.toml\)"):
        setup.write_settings(root, lambda base: CHOICE, TODAY)


def test_req072_with_agk_toml_on_main_settings_work_as_today(tmp_path):
    """REQ-072: answer 1: the default branch holds `agk.toml`: a new settings branch from it."""
    root = clone_of(tmp_path, main_toml=True)
    lines = setup.write_settings(root, lambda base: CHOICE, TODAY)
    assert git(root, "branch", "--show-current") == f"{setup.BRANCH}-{TODAY}"
    assert not any("Set up AGK" in line for line in lines), lines
