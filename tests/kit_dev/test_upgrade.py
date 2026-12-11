"""Kit-only tests of scripts/agk/upgrade.py (SPEC-0008 rules 4-17, 18-21)."""

from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tomllib
from pathlib import Path

import pytest
from conftest import KIT_ROOT, clean_env, make_repo, snapshot

sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))
import common  # noqa: E402
import kit_hashes  # noqa: E402
import upgrade  # noqa: E402

OLD = {
    "a.txt": "a\n",
    "b.txt": "b old\n",
    "c.txt": "c old\n",
    ".claude/e.txt": "e old\n",
    "scripts/agk/reviewers.py": "rev old\n",
    "skipme.txt": "skip old\n",
    "Makefile": "mk old\n",
    ".gitignore": "*.pyc\n",
    "CLAUDE.md": "# rules old\n",
}
NEW = {
    "a.txt": "a\n",
    "b.txt": "b new\n",
    "d.txt": "d new\n",
    ".claude/e.txt": "e new\n",
    "scripts/agk/reviewers.py": "rev new\n",
    "skipme.txt": "skip new\n",
    "Makefile": "mk new\n",
    ".gitignore": "*.pyc\n__pycache__/\n",
    "CLAUDE.md": "# rules new\n",
}
TEMPLATES_OLD = {
    "kit/templates/agk.toml": (
        'mode = "init"\nversion = "{{kit_version}}"\ninstalled = "{{date}}"\n'
        'default_branch = "{{default_branch}}"\n'
    ),
    "kit/templates/agk.adopt.toml": 'mode = "adopt"\nversion = "{{kit_version}}"\n',
    "kit/templates/protected-paths.txt": "config/\n.claude/\n",
    "kit/templates/reviewers.yaml": "teams: old\n",
    "kit/templates/adr.md": "adr old\n",
}
TEMPLATES_NEW = {
    **TEMPLATES_OLD,
    "kit/templates/agk.toml": TEMPLATES_OLD["kit/templates/agk.toml"] + "review_diff_cap = 4000\n",
    "kit/templates/protected-paths.txt": "config/\n.claude/\ndocs/requirements.md\n",
}
MARK_OPEN, MARK_CLOSE = "# >>> agk\n", "# <<< agk\n"
HTML_OPEN, HTML_CLOSE = "<!-- >>> agk -->\n", "<!-- <<< agk -->\n"
PROTECTED = "config/\n.claude/\nagk.toml\nb.txt\n"
# The kit's changelog: one release with no opt-in marker, so a run lists nothing extra (brief #320).
KIT_CHANGELOG = "# Changelog\n\n## Unreleased\n\n## 2.0.0 (2026-10-30)\n\n- #2 the new kit\n"
AGK_TOML = '# my notes\nmode = "{mode}"\nversion = "1.0.0"\ninstalled = "2020-01-02"\nmine = 1\n'


def manifest_of(version: str, files: dict, templates: dict) -> dict:
    return {
        "kit_version": version,
        "verbatim": sorted(files),
        "templates": {
            "agk.toml": "kit/templates/agk.toml",
            "config/protected-paths.txt": "kit/templates/protected-paths.txt",
            "config/reviewers.yaml": "kit/templates/reviewers.yaml",
            "docs/adr/0001.md": "kit/templates/adr.md",
        },
        "rendered": [".github/CODEOWNERS"],
        "adopt": {
            "skip": ["Makefile", "skipme.txt"],
            "blocks": {".gitignore": "hash", "CLAUDE.md": "html", ".github/CODEOWNERS": "hash"},
            "templates": {
                "agk.toml": "kit/templates/agk.adopt.toml",
                "config/protected-paths.txt": "kit/templates/protected-paths.txt",
                "config/reviewers.yaml": "kit/templates/reviewers.yaml",
                "docs/adr/0001.md": "kit/templates/adr.md",
            },
        },
    }


def make_kit(tmp_path: Path) -> Path:
    """A kit at 2.0.0 whose table also knows 1.0.0 (an older kit, smaller than the real one)."""
    root = tmp_path / "kit_root"
    table = {"table": 1, "releases": {}}
    for version, files, templates in (("1.0.0", OLD, TEMPLATES_OLD), ("2.0.0", NEW, TEMPLATES_NEW)):
        manifest = manifest_of(version, files, templates)
        store = {**{k: v.encode() for k, v in files.items()}}
        store.update({k: v.encode() for k, v in templates.items()})
        snap = kit_hashes.snapshot_of(manifest, store.get)
        table["releases"][version] = {
            "commits": [],
            **{name: {p: [d] for p, d in snap[name].items()} for name in snap},
        }
        if version == "2.0.0":
            for rel, data in store.items():
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                (root / rel).write_bytes(data)
            (root / "kit").mkdir(exist_ok=True)
            (root / "kit" / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (root / "kit" / "hashes.json").write_text(kit_hashes.dump(table), encoding="utf-8")
    (root / "CHANGELOG.md").write_text(KIT_CHANGELOG, encoding="utf-8")
    return root


def put(root: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def init_target(tmp_path: Path, **over: str) -> Path:
    target = tmp_path / "target"
    target.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(target)], check=True)
    put(target, {k: v for k, v in OLD.items()})
    put(
        target,
        {
            "agk.toml": AGK_TOML.format(mode="init"),
            "config/protected-paths.txt": PROTECTED,
            "config/reviewers.yaml": "teams: mine\n",
            "docs/adr/0001.md": "my adr\n",
            "src/app.py": "print(1)\n",
        },
    )
    put(target, over)
    return target


def adopt_target(tmp_path: Path, **over: str) -> Path:
    target = tmp_path / "target"
    target.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(target)], check=True)
    whole = ("a.txt", "b.txt", "c.txt", ".claude/e.txt", "scripts/agk/reviewers.py")
    put(target, {k: OLD[k] for k in whole})
    put(
        target,
        {
            ".gitignore": f"build/\n{MARK_OPEN}{OLD['.gitignore']}{MARK_CLOSE}tail\n",
            "CLAUDE.md": f"# mine\n{HTML_OPEN}{OLD['CLAUDE.md']}{HTML_CLOSE}more\n",
            "Makefile": "the project's own\n",
            "skipme.txt": "the project's own\n",
            "agk.toml": AGK_TOML.format(mode="adopt"),
            "config/protected-paths.txt": PROTECTED,
            "config/reviewers.yaml": "teams: mine\n",
            "docs/adr/0001.md": "my adr\n",
        },
    )
    put(target, over)
    return target


@pytest.fixture
def kit(tmp_path, monkeypatch) -> Path:
    root = make_kit(tmp_path)
    monkeypatch.setattr(upgrade, "KIT_ROOT", root)
    return root


def run(capsys, target: Path, *args: str) -> tuple[int, list[str]]:
    code = upgrade.main([str(target), *args])
    return code, capsys.readouterr().out.splitlines()


def lines_of(out: list[str], action: str) -> list[str]:
    return [ln.split(" ", 1)[1].split(" (")[0] for ln in out if ln.startswith(action + " ")]


# --- the rows of rule 7 ---


def test_ac1_each_row_of_rule_7_for_an_init_target(tmp_path, kit, capsys):
    """REQ-014 AC5: rules 6, 7, 10, 11, 14."""
    target = init_target(tmp_path)
    (target / "a.txt").write_text("a\n")
    code, out = run(capsys, target)
    assert code == 0, out
    assert lines_of(out, "unchanged") == ["a.txt"]
    assert lines_of(out, "create") == ["d.txt"]
    assert lines_of(out, "replace") == [
        ".claude/e.txt",
        ".gitignore",
        "CLAUDE.md",
        "Makefile",
        "b.txt",
        "scripts/agk/reviewers.py",
        "skipme.txt",
    ]
    assert lines_of(out, "removed-in-kit") == ["c.txt"]
    assert "removed-in-kit c.txt (unmodified, deleted)" in out
    assert not (target / "c.txt").exists()  # an unmodified kit file the new kit no longer ships
    for rel, text in NEW.items():
        assert (target / rel).read_text() == text, rel
    assert "upgraded 8 files and deleted 1; the version line of agk.toml is set to 2.0.0" in out


def test_ac1_a_file_deleted_locally_is_reported_and_not_recreated(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 7."""
    target = init_target(tmp_path)
    (target / ".claude" / "e.txt").unlink()
    code, out = run(capsys, target)
    assert code == 0
    assert lines_of(out, "deleted-locally") == [".claude/e.txt"]
    assert not (target / ".claude" / "e.txt").exists()


def test_ac1_a_new_file_in_the_kit_is_created_and_an_edited_one_stops_the_run(
    tmp_path, kit, capsys
):
    """REQ-014 AC5: rules 7 and 8 (every edited path is listed; nothing is written)."""
    target = init_target(tmp_path)
    put(target, {"b.txt": "my edit\n", "scripts/agk/reviewers.py": "my edit\n"})
    before = snapshot(target)
    code, out = run(capsys, target)
    assert code == 1
    assert lines_of(out, "conflict") == ["b.txt", "scripts/agk/reviewers.py"]
    assert any(ln.startswith("refused:") for ln in out) and any(ln.startswith("fix:") for ln in out)
    assert snapshot(target) == before, "a conflict writes nothing, not even the version line"
    assert not (target / "d.txt").exists()


def test_ac1_a_conflict_in_a_dry_run_has_the_same_exit_code(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 14."""
    target = init_target(tmp_path)
    put(target, {"b.txt": "my edit\n"})
    real = run(capsys, target)
    dry = run(capsys, target, "--dry-run")
    assert real == dry and real[0] == 1


# --- user-owned files and the version line ---


def test_ac1_user_owned_files_are_never_rewritten(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 9 (bytes and modification times)."""
    target = init_target(tmp_path)
    owned = [
        "config/protected-paths.txt",
        "config/reviewers.yaml",
        "docs/adr/0001.md",
        "src/app.py",
    ]
    for rel in owned:
        os.utime(target / rel, ns=(1_000_000_000, 1_000_000_000))
    before = snapshot(target)
    assert run(capsys, target)[0] == 0
    after = snapshot(target)
    for rel in owned:
        assert after[rel] == before[rel], rel


def test_ac1_only_the_version_line_of_agk_toml_changes(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 11."""
    target = init_target(tmp_path)
    before = (target / "agk.toml").read_text()
    assert run(capsys, target)[0] == 0
    after = (target / "agk.toml").read_text()
    assert after == before.replace('version = "1.0.0"', 'version = "2.0.0"')
    assert after != before


def test_ac1_template_changes_and_new_keys_are_printed_not_merged(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 10."""
    target = init_target(tmp_path)
    _, out = run(capsys, target)
    assert "template-changed agk.toml (kit/templates/agk.toml)" in out
    assert "template-changed config/protected-paths.txt (kit/templates/protected-paths.txt)" in out
    assert "template-key agk.toml review_diff_cap = 4000" in out
    assert "template-line config/protected-paths.txt docs/requirements.md" in out
    assert not any("reviewers.yaml" in ln or "adr.md" in ln for ln in out if "template" in ln)
    assert "review_diff_cap" not in (target / "agk.toml").read_text()
    assert "template-" not in "\n".join(run(capsys, target)[1])  # the second run: unchanged


def test_ac1_an_error_on_a_write_stops_the_run_and_leaves_the_version(
    tmp_path, kit, capsys, monkeypatch
):
    """REQ-014 AC5: rules 11 and 15 (exit 3; the version line is not written)."""
    target = init_target(tmp_path)
    real = upgrade.write_atomic

    def failing(path: Path, data: bytes) -> None:
        if path.name == "d.txt":
            raise OSError("disk")
        real(path, data)

    monkeypatch.setattr(upgrade, "write_atomic", failing)
    code, out = run(capsys, target)
    assert code == 3
    assert any(ln.startswith("error: cannot write d.txt") for ln in out)
    assert any(ln.startswith("already written: .claude/e.txt") for ln in out)
    assert 'version = "1.0.0"' in (target / "agk.toml").read_text()


def test_ac1_writes_are_in_sorted_order_and_the_version_line_is_last(tmp_path, kit, monkeypatch):
    """REQ-014 AC5: rule 15."""
    target = init_target(tmp_path)
    seen: list[str] = []
    real = upgrade.write_atomic

    def spy(path: Path, data: bytes) -> None:
        seen.append(path.relative_to(target).as_posix())
        real(path, data)

    monkeypatch.setattr(upgrade, "write_atomic", spy)
    assert upgrade.main([str(target)]) == 0
    assert seen[-1] == "agk.toml" and seen[:-1] == sorted(seen[:-1]) and len(seen) == 9


def test_ac1_the_same_version_with_current_files_is_nothing_to_do(tmp_path, kit, capsys):
    """REQ-014 AC5: rules 5, 14, 21 (no file is touched)."""
    target = init_target(tmp_path)
    put(target, {k: v for k, v in NEW.items()})
    put(target, {"agk.toml": AGK_TOML.format(mode="init").replace("1.0.0", "2.0.0")})
    before = snapshot(target)
    code, out = run(capsys, target)
    assert code == 0 and out[-1] == "nothing to do"
    assert snapshot(target) == before


def test_ac1_an_upgraded_target_is_upgraded_again_with_nothing_to_do(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 21."""
    target = init_target(tmp_path)
    assert run(capsys, target)[0] == 0
    before = snapshot(target)
    code, out = run(capsys, target)
    assert code == 0 and out[-1] == "nothing to do"
    assert snapshot(target) == before


def test_ac1_dry_run_prints_what_the_real_run_prints_and_writes_nothing(tmp_path, kit, capsys):
    """REQ-014 AC5: rules 14 and 20."""
    one = init_target(tmp_path / "one")
    two = init_target(tmp_path / "two")
    before = snapshot(one)
    dry_code, dry = run(capsys, one, "--dry-run")
    assert snapshot(one) == before and dry_code == 0
    code, real = run(capsys, two)
    assert code == 0

    def body(out: list[str]) -> list[str]:
        return [ln for ln in out if not ln.startswith(("dry run:", "upgraded "))]

    assert body(dry) == body(real)
    assert any(ln.startswith("dry run: 8 files would change") for ln in dry)
    assert run(capsys, one, "--dry-run")[1] == dry  # deterministic


def test_ac1_the_protected_classes_line_and_adr_skeleton_are_printed(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 16 (from the target's own list, only for the paths it would write)."""
    _, out = run(capsys, init_target(tmp_path))
    line = next(ln for ln in out if ln.startswith("Protected classes: "))
    assert set(re.findall(r"`([^`]+)`", line)) == {".claude/", "b.txt", "agk.toml"}
    assert "# ADR-NNNN: Upgrade agk from 1.0.0 to 2.0.0" in out and "- Status: Proposed" in out
    assert not list((tmp_path / "target" / "docs" / "adr").glob("*upgrade*"))  # it writes no ADR


def test_ac1_codeowners_command_is_printed_when_the_generator_is_written(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 12."""
    _, out = run(capsys, init_target(tmp_path))
    assert "run: python3 scripts/agk/reviewers.py --codeowners --write" in out


# --- adopt targets: whole files, skips and marked blocks ---


def test_ac1_adopt_replaces_inside_the_markers_only(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 13."""
    target = adopt_target(tmp_path)
    code, out = run(capsys, target)
    assert code == 0, out
    assert (
        target / ".gitignore"
    ).read_text() == f"build/\n{MARK_OPEN}{NEW['.gitignore']}{MARK_CLOSE}tail\n"
    assert (
        target / "CLAUDE.md"
    ).read_text() == f"# mine\n{HTML_OPEN}{NEW['CLAUDE.md']}{HTML_CLOSE}more\n"
    assert lines_of(out, "replace") == [
        ".claude/e.txt",
        ".gitignore",
        "CLAUDE.md",
        "b.txt",
        "scripts/agk/reviewers.py",
    ]
    assert lines_of(out, "create") == ["d.txt"]


def test_ac1_adopt_never_touches_skipped_files(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 6 (`Makefile` and `skipme.txt` are `adopt.skip`)."""
    target = adopt_target(tmp_path)
    _, out = run(capsys, target)
    assert (target / "Makefile").read_text() == "the project's own\n"
    assert (target / "skipme.txt").read_text() == "the project's own\n"
    assert not any(
        "Makefile" in ln or "skipme" in ln
        for ln in out
        if ln.split(" ")[0] in {"replace", "conflict", "create", "unchanged"}
    )


def test_ac1_adopt_edited_block_missing_markers_and_broken_markers_conflict(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 13."""
    for i, over in enumerate(
        [
            {".gitignore": f"{MARK_OPEN}*.pyc\nmine\n{MARK_CLOSE}"},
            {".gitignore": "*.pyc\n"},
            {".gitignore": f"{MARK_OPEN}*.pyc\n"},
            {"CLAUDE.md": f"{HTML_OPEN}{HTML_OPEN}{OLD['CLAUDE.md']}{HTML_CLOSE}"},
            {"CLAUDE.md": "# my own rules\n"},
        ]
    ):
        target = adopt_target(tmp_path / str(i), **over)
        before = snapshot(target)
        code, out = run(capsys, target)
        assert code == 1, over
        assert next(iter(over)) in " ".join(lines_of(out, "conflict")), over
        assert snapshot(target) == before


def test_ac1_adopt_created_whole_file_is_replaced_whole(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 13 (adopt writes CLAUDE.md without markers when the file did not exist)."""
    target = adopt_target(tmp_path, **{"CLAUDE.md": OLD["CLAUDE.md"]})
    code, out = run(capsys, target)
    assert code == 0, out
    assert (target / "CLAUDE.md").read_text() == NEW["CLAUDE.md"]


def test_ac1_adopt_creates_an_absent_block_file_with_markers(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 13 (a new block file in the kit; `.gitignore` is created as a block)."""
    target = adopt_target(tmp_path)
    (target / ".gitignore").unlink()
    manifest = json.loads((kit / "kit" / "manifest.json").read_text())
    table = json.loads((kit / "kit" / "hashes.json").read_text())
    table["releases"]["1.0.0"]["blocks"].pop(".gitignore")
    table["releases"]["1.0.0"]["verbatim"].pop(".gitignore")
    (kit / "kit" / "hashes.json").write_text(kit_hashes.dump(table))
    assert manifest["kit_version"] == "2.0.0"
    code, out = run(capsys, target)
    assert code == 0 and ".gitignore" in lines_of(out, "create")
    assert (target / ".gitignore").read_text() == f"{MARK_OPEN}{NEW['.gitignore']}{MARK_CLOSE}"


def test_ac1_adopt_second_run_changes_nothing(tmp_path, kit, capsys):
    """REQ-014 AC5: rules 13 and 21."""
    target = adopt_target(tmp_path)
    assert run(capsys, target)[0] == 0
    before = snapshot(target)
    code, out = run(capsys, target)
    assert code == 0 and out[-1] == "nothing to do" and snapshot(target) == before


# --- refusals ---


@pytest.mark.parametrize(
    ("over", "needle"),
    [
        ({"agk.toml": 'mode = "init"\nversion = "1.5.0"\n'}, "kit/hashes.json"),
        ({"agk.toml": 'mode = "init"\nversion = "3.0.0"\n'}, "newer than this kit"),
        ({"agk.toml": 'mode = "init"\n'}, "no version"),
        ({"agk.toml": 'mode = "other"\nversion = "1.0.0"\n'}, "not init or adopt"),
        ({"agk.toml": "mode = \n"}, "not readable TOML"),
    ],
)
def test_ac1_refusals_of_rule_5_write_nothing(tmp_path, kit, capsys, over, needle):
    """REQ-014 AC5: rule 5."""
    target = init_target(tmp_path, **over)
    before = snapshot(target)
    code, out = run(capsys, target)
    assert code == 1 and out[0].startswith("refused: ") and needle in out[0]
    assert snapshot(target) == before


def test_ac1_a_target_without_agk_toml_and_without_a_legacy_stamp_is_refused(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 5 and ruling Q-K3-71 (any other target without agk.toml is refused)."""
    for i, pyproject in enumerate(
        [None, "[project]\nname = 'x'\n", "[tool.agk]\ninstalled = '2020-01-02'\n"]
    ):
        target = init_target(tmp_path / str(i))
        (target / "agk.toml").unlink()
        if pyproject:
            (target / "pyproject.toml").write_text(pyproject)
        before = snapshot(target)
        code, out = run(capsys, target)
        assert (
            code == 1
            and "agk.toml is missing and pyproject.toml has no [tool.agk] version" in out[0]
        )
        assert snapshot(target) == before


def test_ac1_a_symlinked_path_to_write_is_refused(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 5."""
    target = init_target(tmp_path)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "e.txt").write_text(OLD[".claude/e.txt"])
    for child in (target / ".claude").iterdir():
        child.unlink()
    (target / ".claude").rmdir()
    (target / ".claude").symlink_to(elsewhere)
    code, out = run(capsys, target)
    assert (
        code == 1
        and "symlink" in out[0]
        and (elsewhere / "e.txt").read_text() == OLD[".claude/e.txt"]
    )


def test_ac1_target_must_be_a_git_work_tree_a_directory_and_not_the_kit(tmp_path, kit, capsys):
    """REQ-014 AC5: rules 4 and 5."""
    target = init_target(tmp_path)
    subprocess.run(["rm", "-rf", str(target / ".git")], check=True)
    assert run(capsys, target)[0] == 1
    assert run(capsys, tmp_path / "missing")[0] == 1
    assert run(capsys, kit)[0] == 1
    assert run(capsys, kit / "kit")[0] == 1


@pytest.mark.parametrize("args", [[], ["a", "b"], ["--bogus"], ["--dry-run"]])
def test_ac1_usage_errors_exit_2(kit, args):
    """REQ-014 AC5: rule 4."""
    assert upgrade.main(args) == 2


# --- an install stamped only in pyproject.toml (kits 0.1.0 and 0.2.0; ruling Q-K3-71) ---

STAMP = '[tool.agk]\nversion = "1.0.0"\ninstalled = "2019-05-06"\ndefault_branch = "trunk"\n'


def legacy_target(tmp_path: Path, stamp: str = STAMP) -> Path:
    target = init_target(tmp_path)
    (target / "agk.toml").unlink()
    (target / "pyproject.toml").write_text('[project]\nname = "mine"\n\n' + stamp)
    return target


def test_ac1_a_legacy_install_gets_agk_toml_from_the_template_as_the_last_write(
    tmp_path, kit, capsys, monkeypatch
):
    """REQ-014 AC5: ruling Q-K3-71 (mode init; installed and default_branch from the stamp)."""
    target = legacy_target(tmp_path)
    pyproject = (target / "pyproject.toml").read_bytes()
    seen: list[str] = []
    real = upgrade.write_atomic

    def spy(path: Path, data: bytes) -> None:
        seen.append(path.relative_to(target).as_posix())
        real(path, data)

    monkeypatch.setattr(upgrade, "write_atomic", spy)
    code, out = run(capsys, target)
    assert code == 0, out
    assert seen[-1] == "agk.toml" and seen[:-1] == sorted(seen[:-1]) and len(seen) == 9
    assert (target / "agk.toml").read_text() == (
        'mode = "init"\nversion = "2.0.0"\ninstalled = "2019-05-06"\ndefault_branch = "trunk"\n'
        "review_diff_cap = 4000\n"
    )
    assert (target / "pyproject.toml").read_bytes() == pyproject  # never written
    assert (
        "legacy-stamp pyproject.toml [tool.agk]: obsolete after this upgrade; "
        "remove it in your own change"
    ) in out
    assert "create agk.toml" in out
    assert "upgraded 9 files and deleted 1; agk.toml is created with version 2.0.0" in out
    assert not any(ln.startswith("template-changed agk.toml") for ln in out)


def test_ac1_a_legacy_install_uses_the_template_default_branch_without_a_stamp_value(
    tmp_path, kit, capsys
):
    """REQ-014 AC5: ruling Q-K3-71."""
    target = legacy_target(tmp_path, '[tool.agk]\nversion = "1.0.0"\ninstalled = "2019-05-06"\n')
    assert run(capsys, target)[0] == 0
    assert 'default_branch = "main"' in (target / "agk.toml").read_text()


def test_ac1_a_legacy_second_run_is_nothing_to_do(tmp_path, kit, capsys):
    """REQ-014 AC5: ruling Q-K3-71 (agk.toml now exists, so the stamp is not read again)."""
    target = legacy_target(tmp_path)
    assert run(capsys, target)[0] == 0
    before = snapshot(target)
    code, out = run(capsys, target)
    assert code == 0 and out[-1] == "nothing to do" and snapshot(target) == before


def test_ac1_a_legacy_conflict_creates_no_agk_toml(tmp_path, kit, capsys):
    """REQ-014 AC5: ruling Q-K3-71 (a re-run starts from the stamp again)."""
    target = legacy_target(tmp_path)
    put(target, {"b.txt": "my edit\n"})
    before = snapshot(target)
    code, out = run(capsys, target)
    assert code == 1 and snapshot(target) == before and not (target / "agk.toml").exists()


def test_ac1_a_legacy_write_error_creates_no_agk_toml(tmp_path, kit, capsys, monkeypatch):
    """REQ-014 AC5: ruling Q-K3-71 (exit 3; the next run starts from the stamp and completes)."""
    target = legacy_target(tmp_path)
    real = upgrade.write_atomic

    def failing(path: Path, data: bytes) -> None:
        if path.name == "d.txt":
            raise OSError("disk")
        real(path, data)

    monkeypatch.setattr(upgrade, "write_atomic", failing)
    code, _ = run(capsys, target)
    assert code == 3 and not (target / "agk.toml").exists()
    monkeypatch.setattr(upgrade, "write_atomic", real)
    code, out = run(capsys, target)
    assert code == 0 and (target / "agk.toml").is_file()


def test_ac1_a_legacy_dry_run_writes_nothing_and_says_what_it_would_do(tmp_path, kit, capsys):
    """REQ-014 AC5: ruling Q-K3-71 and rule 14."""
    target = legacy_target(tmp_path)
    before = snapshot(target)
    code, out = run(capsys, target, "--dry-run")
    assert code == 0 and snapshot(target) == before
    assert "create agk.toml" in out
    assert any(
        ln.startswith(
            "dry run: 9 files would change, 1 would be deleted; agk.toml would be created"
        )
        for ln in out
    )


# --- the real history: every kit version that wrote agk.toml upgrades to this kit ---


def real_versions() -> list[str]:
    rows = json.loads((KIT_ROOT / "kit" / "hashes.json").read_text(encoding="utf-8"))["releases"]
    return [
        v
        for v in rows
        if v != json.loads((KIT_ROOT / "kit" / "manifest.json").read_text())["kit_version"]
    ]


def checkout(commit: str, dest: Path) -> Path:
    data = subprocess.run(
        ["git", "archive", "--format=tar", commit], cwd=KIT_ROOT, capture_output=True, check=True
    ).stdout
    dest.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        tar.extractall(dest, filter="data")
    return dest


def old_install(tmp_path: Path, version: str, mode: str, index: int = 0) -> Path | None:
    rows = json.loads((KIT_ROOT / "kit" / "hashes.json").read_text(encoding="utf-8"))["releases"]
    old = checkout(rows[version]["commits"][index], tmp_path / "old_kit")
    script = old / "scripts" / "agk" / f"{mode}.py"
    if not script.is_file():
        return None
    target = make_repo(tmp_path / "target")
    proc = subprocess.run(
        [sys.executable, str(script), str(target)], capture_output=True, text=True, env=clean_env()
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return target


def upgrade_cli(target: Path, *args: str):
    return subprocess.run(
        [sys.executable, str(KIT_ROOT / "scripts" / "agk" / "upgrade.py"), str(target), *args],
        capture_output=True,
        text=True,
        env=clean_env(),
    )


# Released tags known to refuse their own install from a stale file table
# (issues #1256 and #1424, ADR-0539, ADR-0599).
KNOWN_BROKEN_TAGS = ("0.64.3", "0.64.6")


@pytest.mark.parametrize("mode", ["init", "adopt"])
@pytest.mark.parametrize("version", [v for v in real_versions() if v not in ("0.1.0", "0.2.0")])
def test_ac1_a_real_old_install_upgrades_with_no_conflict(tmp_path, version, mode):
    """REQ-014 AC5: rules 7, 13 and 21 against the real kit and the real table."""
    if version in KNOWN_BROKEN_TAGS:
        pytest.skip(f"kit {version} is a known-broken tag (issues #1256, #1424)")
    target = old_install(tmp_path, version, mode)
    if target is None:
        pytest.skip(f"kit {version} has no {mode}")
    proc = upgrade_cli(target)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert not [ln for ln in proc.stdout.splitlines() if ln.startswith("conflict ")]
    manifest = json.loads((KIT_ROOT / "kit" / "manifest.json").read_text(encoding="utf-8"))
    whole, blocks = upgrade.installed_set(manifest, mode)
    for rel in whole:
        data = common.without_agent(rel, (target / rel).read_bytes())  # ADR-0663
        assert data == (KIT_ROOT / rel).read_bytes(), rel
    # SPEC-0066 rules 2 and 11 (ADR-0663): the steward, unless a kept adapter lacks --agent
    agent = common.project_agent((target / ".claude/settings.json").read_bytes())
    kept = [target / rel for rel in upgrade.ADAPTERS if (target / rel).is_file()]
    if any(common.starts_unnamed(p.read_text(encoding="utf-8")) for p in kept):
        assert agent is None and upgrade.AGENT_REFUSED in proc.stdout
    else:
        assert agent == "steward"
    for rel, style in blocks.items():
        _, begin, end, lines = upgrade.locate((target / rel).read_text(encoding="utf-8"), style)
        source = common.block_source(manifest, rel)
        body = (KIT_ROOT / source).read_text(encoding="utf-8").rstrip("\n") + "\n"
        text = (target / rel).read_text(encoding="utf-8")
        assert "".join(lines[begin + 1 : end]) == body or text == body, rel
    assert f'version = "{manifest["kit_version"]}"' in (target / "agk.toml").read_text()
    again = upgrade_cli(target)
    assert again.returncode == 0 and again.stdout.splitlines()[-1] == "nothing to do"


@pytest.mark.parametrize(("version", "index"), [("0.1.0", 0), ("0.1.0", 1), ("0.2.0", 0)])
def test_ac1_a_real_legacy_install_upgrades_and_pyproject_stays_the_same(tmp_path, version, index):
    """REQ-014 AC5: ruling Q-K3-71 (kits 0.1.0, both commits, and 0.2.0, with their own init.py)."""
    target = old_install(tmp_path, version, "init", index)
    assert target is not None and not (target / "agk.toml").exists()
    pyproject = (target / "pyproject.toml").read_bytes()
    stamp = tomllib.loads(pyproject.decode())["tool"]["agk"]
    proc = upgrade_cli(target)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    out = proc.stdout.splitlines()
    assert not [ln for ln in out if ln.startswith("conflict ")]
    note = "legacy-stamp pyproject.toml [tool.agk]: obsolete after this upgrade; "
    assert note + "remove it in your own change" in out
    manifest = json.loads((KIT_ROOT / "kit" / "manifest.json").read_text(encoding="utf-8"))
    whole, _ = upgrade.installed_set(manifest, "init")
    for rel in whole:
        data = common.without_agent(rel, (target / rel).read_bytes())  # ADR-0663
        assert data == (KIT_ROOT / rel).read_bytes(), rel
    assert (target / "pyproject.toml").read_bytes() == pyproject
    config = tomllib.loads((target / "agk.toml").read_text(encoding="utf-8"))
    assert config["mode"] == "init" and config["version"] == manifest["kit_version"]
    assert config["installed"] == stamp["installed"]
    again = upgrade_cli(target)
    assert again.returncode == 0 and again.stdout.splitlines()[-1] == "nothing to do"


# --- removed-in-kit: an unmodified kit file is deleted, anything else is kept (ADR-0031) ---


def know(root: Path, version: str, files: dict[str, str], new_row: bool = False) -> None:
    """Make the table list `files` in the row of `version` (a new row when asked)."""
    path = root / "kit" / "hashes.json"
    table = json.loads(path.read_text(encoding="utf-8"))
    row = table["releases"].setdefault(
        version, {"commits": [], "verbatim": {}, "blocks": {}, "templates": {}}
    )
    for rel, text in files.items():
        row["verbatim"].setdefault(rel, []).append(upgrade.digest(text.encode()))
    path.write_text(kit_hashes.dump(table), encoding="utf-8")


def test_ac1_a_modified_removed_file_is_kept_and_reported(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 7 (removed-in-kit, modified: kept)."""
    target = init_target(tmp_path, **{"c.txt": "c edited by me\n"})
    code, out = run(capsys, target)
    assert code == 0
    assert "removed-in-kit c.txt (modified, kept)" in out
    assert (target / "c.txt").read_text() == "c edited by me\n"
    summary = next(ln for ln in out if ln.startswith("upgraded"))
    assert summary.startswith("upgraded 8 files;") and "deleted" not in summary


def test_ac1_a_dry_run_shows_both_and_deletes_nothing(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 14 (the dry run names what would be deleted and what is kept)."""
    know(kit, "1.0.0", {"x/old.txt": "old kit file\n"})
    target = init_target(tmp_path, **{"x/old.txt": "old kit file\n", "c.txt": "mine\n"})
    before = snapshot(target)
    code, out = run(capsys, target, "--dry-run")
    assert code == 0
    assert "removed-in-kit x/old.txt (unmodified, deleted)" in out
    assert "removed-in-kit c.txt (modified, kept)" in out
    assert any(ln.startswith("dry run: 8 files would change, 1 would be deleted;") for ln in out)
    assert snapshot(target) == before


def test_ac1_a_copy_from_any_release_of_the_path_counts_as_unmodified(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 7 (the history of the path in kit/hashes.json, not one release)."""
    know(kit, "0.9.0", {"c.txt": "c ancient\n"}, new_row=True)
    target = init_target(tmp_path, **{"c.txt": "c ancient\n"})
    code, out = run(capsys, target)
    assert code == 0 and "removed-in-kit c.txt (unmodified, deleted)" in out
    assert not (target / "c.txt").exists()


def test_ac1_nothing_outside_the_kit_paths_is_ever_deleted(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 7 (a path the table does not list is not a kit path, whatever it holds)."""
    target = init_target(
        tmp_path,
        **{
            "src/copy.txt": OLD["c.txt"],  # the bytes of a removed kit file, at a path of its own
            "docs/notes.md": "mine\n",
        },
    )
    before = snapshot(target)
    code, _ = run(capsys, target)
    assert code == 0
    after = snapshot(target)
    for rel in ("src/copy.txt", "docs/notes.md", "src/app.py", "docs/adr/0001.md"):
        assert after[rel] == before[rel], rel
    assert not (target / "c.txt").exists()


def test_ac1_a_removed_path_that_is_not_a_regular_file_is_kept(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 7 (a symlink at the path is not deleted)."""
    target = init_target(tmp_path)
    (target / "c.txt").unlink()
    (target / "elsewhere.txt").write_text(OLD["c.txt"], encoding="utf-8")
    (target / "c.txt").symlink_to("elsewhere.txt")
    code, out = run(capsys, target)
    assert code == 0 and "removed-in-kit c.txt (not a regular file, kept)" in out
    assert (target / "c.txt").is_symlink() and (target / "elsewhere.txt").exists()


def test_ac1_emptied_directories_go_with_the_file_and_others_stay(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 7 (only the directories the deletion emptied)."""
    know(kit, "1.0.0", {"old/deep/gone.txt": "g\n", "old/keep/gone2.txt": "g2\n"})
    target = init_target(
        tmp_path,
        **{"old/deep/gone.txt": "g\n", "old/keep/gone2.txt": "g2\n", "old/keep/mine.txt": "m\n"},
    )
    code, _ = run(capsys, target)
    assert code == 0
    assert not (target / "old" / "deep").exists()
    assert (target / "old" / "keep" / "mine.txt").exists()
    assert not (target / "old" / "keep" / "gone2.txt").exists()


def test_ac1_a_run_that_only_deletes_is_not_nothing_to_do_and_the_next_is(tmp_path, kit, capsys):
    """REQ-014 AC5: rules 5 and 21 (the same version, one removed file left behind)."""
    target = init_target(tmp_path)
    put(target, {k: v for k, v in NEW.items()})
    put(target, {"agk.toml": AGK_TOML.format(mode="init").replace("1.0.0", "2.0.0")})
    know(kit, "2.0.0", {"c.txt": OLD["c.txt"]})
    put(target, {"c.txt": OLD["c.txt"]})
    code, out = run(capsys, target)
    assert code == 0 and out[-1] == "upgraded 0 files and deleted 1; the version line is unchanged"
    assert not (target / "c.txt").exists()
    assert run(capsys, target)[1][-1] == "nothing to do"


def test_ac1_an_adopt_target_gets_the_same_rule(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 7 (in the target's mode, installed in X's mode or not)."""
    target = adopt_target(tmp_path)
    code, out = run(capsys, target)
    assert code == 0 and "removed-in-kit c.txt (unmodified, deleted)" in out
    assert not (target / "c.txt").exists()
    assert (target / "Makefile").read_text() == "the project's own\n"


def test_ac1_a_path_the_adopt_install_leaves_to_the_project_is_never_deleted(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 7 (the adopt skip list and the marked blocks belong to the project)."""
    know(kit, "1.0.0", {"Makefile": "the project's own\n"})
    path = kit / "kit" / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["verbatim"] = [p for p in manifest["verbatim"] if p != "Makefile"]
    manifest["adopt"]["skip"] = [*manifest["adopt"]["skip"], "Makefile"]
    path.write_text(json.dumps(manifest), encoding="utf-8")
    target = adopt_target(tmp_path)
    code, out = run(capsys, target)
    assert code == 0 and "removed-in-kit Makefile (kept: left to the project in adopt mode)" in out
    assert (target / "Makefile").read_text() == "the project's own\n"


def test_ac1_the_deleted_paths_name_their_protected_classes(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 12 (a deletion in a protected class needs the same ADR as a write)."""
    know(kit, "1.0.0", {".claude/old.txt": "o\n"})
    target = init_target(tmp_path, **{".claude/old.txt": "o\n"})
    code, out = run(capsys, target)
    assert code == 0
    line = next(ln for ln in out if ln.startswith("Protected classes:"))
    assert "`.claude/`" in line


# --- create-only templates: an absent register is created, an existing one is never touched ---

REGISTER = "docs/runs/residuals.md"
REGISTER_TEXT = "# Residuals register\n\n## Open\n"


def with_register(root: Path) -> None:
    """Add the create-only template to the fake kit at 2.0.0 (both modes), and to its table row."""
    src = "kit/templates/residuals.md"
    (root / src).parent.mkdir(parents=True, exist_ok=True)
    (root / src).write_text(REGISTER_TEXT, encoding="utf-8")
    path = root / "kit" / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["templates"][REGISTER] = src
    manifest["adopt"]["templates"][REGISTER] = src
    path.write_text(json.dumps(manifest), encoding="utf-8")
    table_path = root / "kit" / "hashes.json"
    table = json.loads(table_path.read_text(encoding="utf-8"))
    table["releases"]["2.0.0"]["templates"][src] = [upgrade.digest(REGISTER_TEXT.encode())]
    table_path.write_text(kit_hashes.dump(table), encoding="utf-8")


def test_ac1_an_absent_create_only_template_is_created_and_the_next_run_is_nothing(
    tmp_path, kit, capsys
):
    """REQ-014 AC5: rule 7 (created only when absent, as init and adopt do)."""
    with_register(kit)
    target = init_target(tmp_path)
    code, out = run(capsys, target)
    assert code == 0
    assert f"create {REGISTER} (absent)" in out
    assert (target / REGISTER).read_text(encoding="utf-8") == REGISTER_TEXT
    assert not any(ln.startswith("template-changed docs/runs/residuals.md") for ln in out)
    summary = next(ln for ln in out if ln.startswith("upgraded"))
    assert summary.startswith("upgraded 9 files")
    again = run(capsys, target)
    assert again[0] == 0 and again[1][-1] == "nothing to do"
    assert (target / REGISTER).read_text(encoding="utf-8") == REGISTER_TEXT


def test_ac1_an_existing_create_only_template_is_untouched_whatever_it_holds(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 9 (never compared, never rewritten, not listed)."""
    with_register(kit)
    own = "# our register\n\n## Open\n\n- a | b | (due 2026-12-01) | open\n"
    target = init_target(tmp_path, **{REGISTER: own})
    os.utime(target / REGISTER, ns=(1_000_000_000, 1_000_000_000))
    before = snapshot(target)[REGISTER]
    code, out = run(capsys, target)
    assert code == 0
    assert not any(REGISTER in ln for ln in out if not ln.startswith("template"))
    assert snapshot(target)[REGISTER] == before and (target / REGISTER).read_text() == own


def test_ac1_a_dry_run_lists_the_absent_template_and_writes_nothing(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 14 (`create (absent)` in the dry run, as in the real run)."""
    with_register(kit)
    target = init_target(tmp_path)
    before = snapshot(target)
    code, dry = run(capsys, target, "--dry-run")
    assert code == 0 and f"create {REGISTER} (absent)" in dry
    assert snapshot(target) == before and not (target / REGISTER).exists()
    assert any(ln.startswith("dry run: 9 files would change") for ln in dry)


def test_ac1_a_symlink_at_the_path_stops_the_run(tmp_path, kit, capsys):
    """REQ-014 AC5: rule 8 (a symlink is refused, as init and adopt refuse it)."""
    with_register(kit)
    target = init_target(tmp_path)
    (tmp_path / "elsewhere.md").write_text("x\n", encoding="utf-8")
    (target / "docs" / "runs").mkdir(parents=True, exist_ok=True)
    (target / REGISTER).symlink_to(tmp_path / "elsewhere.md")
    before = snapshot(target)
    code, out = run(capsys, target)
    assert code == 1 and f"conflict {REGISTER}" in " ".join(out)
    assert snapshot(target) == before and (tmp_path / "elsewhere.md").read_text() == "x\n"


def test_ac1_an_adopt_target_gets_the_absent_register_too(tmp_path, kit, capsys):
    """REQ-014 AC5: the same rule in adopt mode."""
    with_register(kit)
    target = adopt_target(tmp_path)
    code, out = run(capsys, target)
    assert code == 0 and f"create {REGISTER} (absent)" in out
    assert (target / REGISTER).read_text(encoding="utf-8") == REGISTER_TEXT


def test_ac3_read_stamp_takes_the_version_from_the_shared_reader(tmp_path, monkeypatch):
    """REQ-021 AC3: SPEC-0014 rule 2 (one reader of the installed version)."""
    (tmp_path / "agk.toml").write_text('mode = "init"\nversion = "0.0.1"\n', encoding="utf-8")
    assert upgrade.read_stamp(tmp_path) == ("0.0.1", "init", None)
    monkeypatch.setattr(upgrade, "installed_version", lambda root: "7.7.7")
    assert upgrade.read_stamp(tmp_path) == ("7.7.7", "init", None)


@pytest.mark.parametrize(
    "files",
    [
        {"agk.toml": 'mode = "adopt"\nversion = "0.9.0"\n'},
        {"pyproject.toml": '[tool.agk]\nversion = "0.2.0"\n'},
    ],
)
def test_ac3_the_stamp_and_the_facts_version_are_the_same_value(tmp_path, files):
    """REQ-021 AC3: SPEC-0014 rule 2 (`upgrade.py` and the facts read one version)."""
    for rel, text in files.items():
        (tmp_path / rel).write_text(text, encoding="utf-8")
    assert upgrade.read_stamp(tmp_path)[0] == common.installed_version(tmp_path)


def kit_test_files(target: Path) -> list[str]:
    root = target / "tests" / "kit"
    return sorted(p.relative_to(target).as_posix() for p in root.rglob("*") if p.is_file())


def test_ac1_upgrade_from_0_27_0_removes_the_unmodified_kit_tests_and_keeps_a_modified_one(
    tmp_path,
):
    """REQ-009 AC2: lean install (ADR-0052): the kit tests are no longer installed (E1)."""
    target = old_install(tmp_path, "0.27.0", "init")
    assert len(kit_test_files(target)) > 500
    kept = target / "tests" / "kit" / "test_facts.py"
    kept.write_text(kept.read_text(encoding="utf-8") + "# edited here\n", encoding="utf-8")
    product = target / "README.md"
    before = product.read_bytes()
    proc = upgrade_cli(target)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    lines = proc.stdout.splitlines()
    assert "removed-in-kit tests/kit/test_facts.py (modified, kept)" in lines
    deleted = [ln for ln in lines if ln.endswith("(unmodified, deleted)")]
    assert len(deleted) > 500 and all(ln.startswith("removed-in-kit tests/kit/") for ln in deleted)
    assert kit_test_files(target) == ["tests/kit/test_facts.py"]
    assert product.read_bytes() == before
    assert (target / ".gitattributes").read_text(encoding="utf-8").splitlines()[-1] == (
        "scripts/agk/** linguist-generated=true"
    )


def test_ac1_upgrade_adds_the_gitattributes_block_to_an_adopted_file_it_has_never_marked(tmp_path):
    """REQ-010 AC1: lean install: a project's own .gitattributes gains one marked block."""
    target = old_install(tmp_path, "0.27.0", "adopt")
    own = "*.png binary\n"
    (target / ".gitattributes").write_text(own, encoding="utf-8")
    proc = upgrade_cli(target)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert not [ln for ln in proc.stdout.splitlines() if ln.startswith("conflict ")]
    text = (target / ".gitattributes").read_text(encoding="utf-8")
    assert text.startswith(own) and "# >>> agk" in text and "# <<< agk" in text
    assert "scripts/agk/** linguist-generated=true" in text
    assert upgrade_cli(target).stdout.splitlines()[-1] == "nothing to do"


# --- the clean-layout move of an untouched install (brief #1684, SPEC-0071 rule 8, REQ-078) -----


def released(tmp_path: Path, mode: str, before: dict[str, str] | None = None):
    """(plugin, target): this kit's release from its tag with this tree's scripts laid over it, as
    the next release ships them, and a repository its own `init.py` or `adopt.py` installed, in
    local mode and committed. Skipped where the tag is not fetched (a release pull request)."""
    version = json.loads((KIT_ROOT / "kit" / "manifest.json").read_text())["kit_version"]
    tag = subprocess.run(
        ["git", "rev-parse", "-q", "--verify", f"refs/tags/v{version}^{{commit}}"],
        cwd=KIT_ROOT,
        capture_output=True,
        text=True,
    )
    if tag.returncode != 0:
        pytest.skip(f"the release tag of kit {version} is not fetched here")
    plugin = checkout(tag.stdout.strip(), tmp_path / "plugin-example")
    target = make_repo(tmp_path / "product-example")
    put(target, before or {})
    proc = subprocess.run(
        [sys.executable, str(plugin / "scripts" / "agk" / f"{mode}.py"), str(target)],
        capture_output=True,
        text=True,
        env=clean_env(),
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    for src in (KIT_ROOT / "scripts" / "agk").glob("*.py"):
        (plugin / "scripts" / "agk" / src.name).write_bytes(src.read_bytes())
    clean = KIT_ROOT / upgrade.CLEAN_TEMPLATE
    (plugin / upgrade.CLEAN_TEMPLATE).write_bytes(clean.read_bytes())
    toml = target / "agk.toml"
    text = toml.read_text(encoding="utf-8")
    text, count = re.subn(r'(?m)^#? ?execution = "hosted"$', 'execution = "local"', text, count=1)
    toml.write_text(text if count else 'execution = "local"\n' + text, encoding="utf-8")
    commit(target, "install")
    return plugin, target


def commit(target: Path, message: str) -> None:
    subprocess.run(["git", "add", "-A"], cwd=target, check=True)
    subprocess.run(["git", "commit", "-q", "-m", message], cwd=target, check=True)


def clean_cli(plugin: Path, target: Path, *args: str):
    script = plugin / "scripts" / "agk" / "upgrade.py"
    return subprocess.run(
        [sys.executable, str(script), str(target), "--clean-repo", "--rehearsal", *args],
        capture_output=True,
        text=True,
        env=clean_env(),
    )


@pytest.mark.parametrize("mode", ["init", "adopt"])
def test_req078_an_untouched_install_moves_to_the_clean_layout(tmp_path, mode):
    """REQ-078: brief #1684 answers 1, 2, 4 and 6 (the proof passes; the records keep their bytes;
    every setting but the kit-path keys is kept, and `lint_paths` names no removed path; the report
    and the branch carry one plan)."""
    plugin, target = released(tmp_path, mode)
    records = ("docs/adr/0001-adopt-agk.md", "LICENSE-AGK", "config/protected-paths.txt")
    kept = {rel: (target / rel).read_bytes() for rel in records}
    settings = tomllib.loads((target / "agk.toml").read_text(encoding="utf-8"))
    dry = clean_cli(plugin, target)
    assert dry.returncode == 0, dry.stdout + dry.stderr
    assert "proof: no tracked file names a removed kit path" in dry.stdout.splitlines()
    proc = clean_cli(plugin, target, "--write")
    assert proc.returncode == 0, proc.stdout + proc.stderr

    def plan(out: str) -> list[str]:
        return [ln for ln in out.splitlines() if ln.startswith(("edit ", "delete ", "changed "))]

    assert plan(proc.stdout) == plan(dry.stdout)
    assert "edit .github/CODEOWNERS (the clean layout's form)" in plan(proc.stdout)
    assert {rel: (target / rel).read_bytes() for rel in records} == kept
    after = tomllib.loads((target / "agk.toml").read_text(encoding="utf-8"))
    assert after.pop("kit") == {"layout": "plugin", "plugin_version": settings["version"]}
    assert after.pop("actions") == "off"  # brief #2414 answer 6 (ADR-0995): written by the move
    assert {k: v for k, v in after.items() if k != "lint_paths"} == {
        k: v for k, v in settings.items() if k != "lint_paths"
    }
    assert all((target / path).exists() for path in after.get("lint_paths", []))


def test_req078_a_projects_own_gitattributes_lines_are_kept_in_adopt_mode(tmp_path):
    """REQ-078: brief #1684 answer 4 (outside adopt's block the lines are the project's, kept; the
    kit's lines inside it are rewritten)."""
    plugin, target = released(tmp_path, "adopt", {".gitattributes": "*.png binary\n"})
    proc = clean_cli(plugin, target, "--write")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    lines = (target / ".gitattributes").read_text(encoding="utf-8").splitlines()
    assert lines[0] == "*.png binary" and "# >>> agk" in lines
    assert "scripts/agk/** text eol=lf" not in lines


def test_req078_init_mode_rewrites_only_the_kit_lines_of_gitattributes(tmp_path):
    """REQ-078: brief #1684 answer 4 and Q-1684-4 (an init install writes `.gitattributes` whole:
    the template's lines are rewritten, the person's kept, one naming a removed path refuses)."""
    plugin, target = released(tmp_path, "init")
    attributes = target / ".gitattributes"
    attributes.write_text(attributes.read_text(encoding="utf-8") + "*.png binary\n", "utf-8")
    commit(target, "mine")
    proc = clean_cli(plugin, target, "--write")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    lines = attributes.read_text(encoding="utf-8").splitlines()
    assert lines[-1] == "*.png binary" and "scripts/agk/** text eol=lf" not in lines
    other, target = released(tmp_path / "other", "init")
    attributes = target / ".gitattributes"
    attributes.write_text(attributes.read_text(encoding="utf-8") + "agk.mk -diff\n", "utf-8")
    commit(target, "mine")
    proc = clean_cli(other, target)
    assert proc.returncode == 1, proc.stdout + proc.stderr
    named = [ln for ln in proc.stdout.splitlines() if "names a" in ln]
    assert len(named) == 1 and named[0].startswith("names a removed kit path: .gitattributes:")


def test_req078_a_changed_kit_file_naming_a_removed_path_still_refuses(tmp_path):
    """REQ-078: brief #1684 answers 3 and Q-1684-1 (a changed file and a key the person set are
    listed and refused; nothing is written)."""
    plugin, target = released(tmp_path, "init")
    flakes = target / "docs" / "runs" / "flakes.md"
    flakes.write_text(flakes.read_text(encoding="utf-8") + "See agk.mk too.\n", encoding="utf-8")
    toml = target / "agk.toml"
    mine = '\n[[testing.map]]\ncode = ["scripts/agk/"]\ntests = ["tests/test_x.py"]\n'
    toml.write_text(toml.read_text(encoding="utf-8") + mine, encoding="utf-8")
    commit(target, "mine")
    proc = clean_cli(plugin, target)
    assert proc.returncode == 1, proc.stdout + proc.stderr
    named = {
        ln.split(": ", 1)[1].split(":")[0] for ln in proc.stdout.splitlines() if "names a" in ln
    }
    assert named == {"docs/runs/flakes.md", "agk.toml"}
    assert proc.stdout.splitlines()[-1].endswith("nothing was written")


def test_req078_a_crlf_copy_is_rewritten_and_a_deleted_one_is_not_recreated(tmp_path):
    """REQ-078: brief #1684 answer 5 (line ends aside; a file the person deleted stays deleted)."""
    plugin, target = released(tmp_path, "init")
    flakes = target / "docs" / "runs" / "flakes.md"
    flakes.write_bytes(flakes.read_bytes().replace(b"\n", b"\r\n"))
    (target / "pyproject.toml").unlink()
    commit(target, "mine")
    proc = clean_cli(plugin, target, "--write")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "edit docs/runs/flakes.md (the clean layout's form)" in proc.stdout.splitlines()
    assert b"${CLAUDE_PLUGIN_ROOT}/scripts/agk/flakes.py" in flakes.read_bytes()
    assert not (target / "pyproject.toml").exists()


def this_tree(tmp_path: Path, mode: str):
    """(plugin, target): this tree's tracked files as the next release ships them, the table row
    of its version taken from those files (no release tag needed), and a repository its own
    `init.py` or `adopt.py` installed, in local mode and committed (brief #2242 answer 7)."""
    import kit_hashes  # noqa: PLC0415 - the table row of this tree

    plugin = tmp_path / "plugin-example"
    listed = subprocess.run(
        ["git", "ls-files", "-z"], cwd=KIT_ROOT, capture_output=True, check=True
    ).stdout.decode("utf-8")
    for rel in filter(None, listed.split("\0")):
        src = KIT_ROOT / rel
        if src.is_file() and not src.is_symlink():
            (plugin / rel).parent.mkdir(parents=True, exist_ok=True)
            (plugin / rel).write_bytes(src.read_bytes())
    manifest = json.loads((plugin / "kit" / "manifest.json").read_text(encoding="utf-8"))

    def read(rel: str) -> bytes | None:
        return (plugin / rel).read_bytes() if (plugin / rel).is_file() else None

    snap = kit_hashes.snapshot_of(manifest, read)
    table_path = plugin / "kit" / "hashes.json"
    table = json.loads(table_path.read_text(encoding="utf-8"))
    row = table["releases"].setdefault(str(manifest["kit_version"]), {"commits": []})
    for name, digests in snap.items():
        merged = row.setdefault(name, {})
        for rel, digest in digests.items():
            if digest not in merged.setdefault(rel, []):
                merged[rel].append(digest)
    table_path.write_text(json.dumps(table), encoding="utf-8")
    target = make_repo(tmp_path / "product-example")
    proc = subprocess.run(
        [sys.executable, str(plugin / "scripts" / "agk" / f"{mode}.py"), str(target)],
        capture_output=True,
        text=True,
        env=clean_env(),
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    toml = target / "agk.toml"
    text = toml.read_text(encoding="utf-8")
    text, count = re.subn(r'(?m)^#? ?execution = "hosted"$', 'execution = "local"', text, count=1)
    toml.write_text(text if count else 'execution = "local"\n' + text, encoding="utf-8")
    commit(target, "install")
    return plugin, target


@pytest.mark.parametrize("mode", ["init", "adopt"])
def test_req078_this_trees_own_install_passes_the_clean_moves_proof(tmp_path, mode):
    """REQ-078: brief #2242 answer 7 (the class stays closed: a line of an installed start script
    or template that the clean move would refuse fails here, on its own pull request, not after
    the next release tag)."""
    plugin, target = this_tree(tmp_path, mode)
    dry = clean_cli(plugin, target)
    assert dry.returncode == 0, dry.stdout + dry.stderr
    assert "proof: no tracked file names a removed kit path" in dry.stdout.splitlines()
    assert "delete .claude/settings.json (unchanged kit file)" in dry.stdout.splitlines()


class _Plan:
    def __init__(self, gone: list[str]) -> None:
        self.gone = gone

    def of(self, action: str) -> list:
        return [type("Item", (), {"rel": rel})() for rel in self.gone] if action == "delete" else []


def test_req078_the_machines_claude_folder_is_never_a_removed_path(tmp_path):
    """REQ-078: brief #2242 answer 5 (the move writes the machine's uncommitted
    `.claude/settings.local.json` into `.claude/`, so the folder stays though every kit file in it
    goes; its kit files and a kit folder it empties are still removed paths)."""
    target = tmp_path / "product-example"
    for rel in (".claude/settings.json", ".claude/hooks/data_guard.py", "scripts/agk/x.py"):
        (target / rel).parent.mkdir(parents=True, exist_ok=True)
        (target / rel).write_text("x\n", encoding="utf-8")
    gone = [".claude/settings.json", ".claude/hooks/data_guard.py", "scripts/agk/x.py"]
    names = upgrade.removed_names(target, _Plan(gone))
    assert ".claude" not in names
    assert {".claude/settings.json", ".claude/hooks", "scripts/agk"} <= names
    assert not upgrade.names_removed("New-Item -Path (Join-Path $worktree '.claude')", names)
    assert upgrade.names_removed("Copy-Item '.claude/hooks/data_guard.py'", names)
