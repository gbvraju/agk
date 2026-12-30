"""Kit tests: the gates read a project's versions, lock and settings as its tools do (brief #2686,
ADR-1092; SPEC-0072 rules 4 and 11, SPEC-0054 rule 4; REQ-079 AC1, REQ-048).

`pins.same_version` compares release numbers (`0.170` is `0.170.0`); `pins.locked` leaves out the
project's own entry of the lock, so `licences` and the bill never count it; the personal gate lays
the sidecar's `agk.toml` and `config/` over the head tree, a repository of its own, so the
project's steps run on it. Invented names under a temporary root (example.com); no network.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest
from test_personal_gate import commit, git, snapshot
from test_pins import KIT_ROOT, STACK, project, record

sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))

import personal  # noqa: E402
import personal_state as ps  # noqa: E402
from common import CheckError  # noqa: E402
from gates import licences, pins  # noqa: E402

DECLARED = '\n[delivery]\nwork_type = "web-app"\n'
VERSIONED = 'version = "0.1.0"\n'
PLUGIN = '\n[kit]\nlayout = "plugin"\n'
OWN = {
    "virtual": 'source = { virtual = "." }',
    "editable": 'source = { editable = "." }',
}


@pytest.fixture(autouse=True)
def no_base(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("AGK_BASE", "GITHUB_BASE_REF", "CI"):
        monkeypatch.delenv(name, raising=False)


def uv_lock(version: str = "1.2.3", own: str = OWN["virtual"]) -> str:
    entry = f'[[package]]\nname = "sample"\nversion = "0.0.0"\n{own}\n' if own else ""
    return (
        f'version = 1\n\n[[package]]\nname = "examplelib"\nversion = "{version}"\n'
        f'source = {{ registry = "https://example.com/simple" }}\n\n{entry}'
    )


def uv_files(root: Path, pin: str = "1.2.3", locked: str = "1.2.3") -> None:
    (root / "pyproject.toml").write_text(
        f'[project]\nname = "sample"\nversion = "0.0.0"\ndependencies = ["examplelib=={pin}"]\n',
        encoding="utf-8",
    )
    (root / "uv.lock").write_text(uv_lock(locked), encoding="utf-8")


def stack(part: str = "1.2.3") -> str:
    text = record(status="Accepted", chosen="Option A")
    assert "examplelib 1.2.3" in text
    return text.replace("examplelib 1.2.3", f"examplelib {part}")


# --- answer 1: versions by number ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("a", "b", "same"),
    [
        ("0.170", "0.170.0", True),
        ("1", "1.0.0", True),
        ("1.2.3", "1.2.3", True),
        ("1.02", "1.2", True),
        ("0.17", "0.170", False),
        ("1.2.0rc1", "1.2.0", False),
        ("1.2.0rc1", "1.2.0rc1", True),
        ("1.0.post1", "1.0", False),
        ("1.0.post1", "1.0.0.post1", False),  # letters: compared as written (answer 4)
        ("", "0", False),
    ],
)
def test_req079_ac1_versions_compare_by_number(a: str, b: str, same: bool) -> None:
    """REQ-079 AC1: answers 1 and 4."""
    assert pins.same_version(a, b) is same
    assert pins.same_version(b, a) is same


@pytest.mark.parametrize(
    ("pin", "locked", "part", "fails"),
    [
        ("0.170", "0.170.0", "0.170", 0),
        ("0.170.0", "0.170", "0.170.0", 0),
        ("1.2.0", "1.2.0rc1", "1.2.0rc1", 1),
        ("1.2.0", "1.2.0", "1.2.0rc1", 1),
    ],
)
def test_req079_ac1_both_compares_of_the_step_read_numbers(
    tmp_path: Path, pin: str, locked: str, part: str, fails: int
) -> None:
    """REQ-079 AC1: answer 1 (the build file and the stack record against the lock)."""
    root = project(tmp_path, stack(part))
    uv_files(root, pin, locked)
    assert len(pins.findings(root) or []) == fails


# --- answers 2 and 8: the project's own entry of its lock ----------------------------------------


@pytest.mark.parametrize("own", OWN.values(), ids=OWN)
def test_req079_ac1_the_uv_root_is_no_component(own: str) -> None:
    """REQ-079 AC1: answer 2 (`pins`, `licences` and the bill read `locked`)."""
    parts = [("examplelib", "1.2.3", "MIT")]
    assert pins.locked("uv", uv_lock(own=own)) == {"examplelib": "1.2.3"}
    assert licences.components("uv", uv_lock(own=own), parts) == [
        ("python", "examplelib", "1.2.3", "MIT")
    ]


def test_req079_ac1_a_lock_with_no_root_and_a_local_package_are_unchanged() -> None:
    """REQ-079 AC1: answer 4 (only the source at `.` is the project)."""
    assert pins.locked("uv", uv_lock(own="")) == {"examplelib": "1.2.3"}
    other = uv_lock(own='source = { editable = "libs/sample" }')
    assert pins.locked("uv", other) == {"examplelib": "1.2.3", "sample": "0.0.0"}


NPM = {
    "packages": {
        "": {"name": "sample", "version": "0.0.0"},
        "node_modules/examplelib": {"version": "1.2.3"},
    }
}
PNPM = (
    "lockfileVersion: '9.0'\n\nimporters:\n\n  .:\n    dependencies:\n      examplelib:\n"
    "        specifier: 1.2.3\n        version: 1.2.3\n\npackages:\n\n  examplelib@1.2.3:\n"
    "    resolution: {integrity: sha512-AAAA}\n"
)
# Every reader -> a lock of its format written for the project `sample`. A new reader adds its row,
# so it says how its format names the project itself.
ROOTED = {
    "requirements": "-e .\nexamplelib==1.2.3\n",
    "uv": uv_lock(),
    "npm": json.dumps(NPM),
    "pnpm": PNPM,
}


def test_req079_ac1_every_lock_reader_leaves_out_the_project() -> None:
    """REQ-079 AC1: answer 8, the class stays closed."""
    readers = {row[3] for row in pins.STACKS.values()}
    readers |= {reader for rows in pins.LOCKS.values() for _, reader in rows}
    assert set(ROOTED) == readers
    for reader, text in ROOTED.items():
        assert pins.locked(reader, text) == {"examplelib": "1.2.3"}, reader


# --- answers 3 and 4: the sidecar's settings over the head tree -----------------------------------


def product(tmp: Path, files: dict[str, str] | None = None) -> tuple[Path, str]:
    clone = tmp / "clone"
    clone.mkdir()
    git(clone, "init", "-q", "-b", "main")
    uv_files(clone)
    for rel, text in (files or {}).items():
        (clone / rel).parent.mkdir(parents=True, exist_ok=True)
        (clone / rel).write_text(text, encoding="utf-8")
    return clone, commit(clone, "base")


def sidecar(tmp: Path, tables: str = DECLARED, top: str = "") -> Path:
    side = tmp / "side"
    ps.make_sidecar(side, "member-example-1")
    toml = side / "agk.toml"
    toml.write_text(top + toml.read_text(encoding="utf-8") + tables, encoding="utf-8")
    commit(side, "settings")
    return side


def tree_of(side: Path) -> Path:
    return side / personal.TREES / "floor-gates"


def rows_of(monkeypatch: pytest.MonkeyPatch) -> list:
    """The rows of the gate run `gates_step` makes."""
    seen: list = []
    real = personal.run_gates.results
    monkeypatch.setattr(
        personal.run_gates, "results", lambda root: seen.extend(real(root)) or list(seen)
    )
    return seen


def test_req_048_a_bare_head_tree_runs_the_projects_steps(tmp_path: Path, monkeypatch) -> None:
    """REQ-048 AC5: answer 3 (more than 0 check gates; neither the clone nor the sidecar's own
    files are written)."""
    clone, head = product(tmp_path)
    side = sidecar(tmp_path)
    git(clone, "status", "--porcelain")  # the index is fresh before the snapshot
    before, rows = snapshot(clone), rows_of(monkeypatch)
    ok, line = personal.gates_step(clone, side, head, head)
    assert ok, line
    assert line.startswith("floor: gates ok (") and "(0 check gates)" not in line
    assert (None, "pins: no stack chosen") in rows
    assert (tree_of(side) / "config" / "reviewers.yaml").is_file()
    assert snapshot(clone) == before
    assert git(side, "status", "--porcelain") == ""


def test_req_048_the_steps_read_the_head_tree_and_not_the_sidecars_repository(
    tmp_path: Path, monkeypatch
) -> None:
    """REQ-048 AC5: answer 3 (`pins` finds the uv lock, `licences` counts no root and `bom` reads
    the kit version, all from the tree)."""
    clone, head = product(tmp_path, {STACK: stack()})
    side = sidecar(tmp_path, DECLARED + PLUGIN, VERSIONED)
    monkeypatch.setenv("CLAUDE_PLUGIN_ROOT", str(KIT_ROOT))
    rows = rows_of(monkeypatch)
    personal.gates_step(clone, side, head, head)
    got = {line for ok, line in rows if ok is True}
    assert {"pins", "bom", "licences"} <= got, rows


def test_req_048_a_secret_in_the_head_tree_fails_the_floor(tmp_path: Path, monkeypatch) -> None:
    """REQ-048 AC5: answer 3 (the `secrets` step reads the tree's files, not an empty list)."""
    clone, head = product(tmp_path, {".env": "NAME=value\n"})
    ok, line = personal.gates_step(clone, sidecar(tmp_path), head, head)
    assert not ok and "secret files (tracked)" in line, line


def test_req_048_an_adopted_trees_own_settings_win(tmp_path: Path) -> None:
    """REQ-048 AC5: answer 4 (the tree's `agk.toml` is kept, nothing of the sidecar is laid)."""
    own = 'default_branch = "main"\n'
    clone, head = product(tmp_path, {"agk.toml": own})
    side = sidecar(tmp_path)
    personal.gates_step(clone, side, head, head)
    assert (tree_of(side) / "agk.toml").read_text(encoding="utf-8") == own
    assert not (tree_of(side) / "config").exists()


def test_req_048_a_sidecar_with_no_settings_leaves_the_tree(tmp_path: Path) -> None:
    """REQ-048 AC5: answer 3's edge (no `agk.toml` to lay over: today's run)."""
    clone, head = product(tmp_path)
    side = tmp_path / "side"
    side.mkdir()
    assert personal.gates_step(clone, side, head, head)[0]
    assert not (tree_of(side) / "agk.toml").exists()


def test_req_048_a_product_file_named_config_is_refused_by_class(tmp_path: Path) -> None:
    """REQ-048 AC5: the settings cannot be laid over the tree: one line, no traceback."""
    clone, head = product(tmp_path, {"config": "a file\n"})
    with pytest.raises(CheckError, match="path class: config/"):
        personal.gates_step(clone, sidecar(tmp_path), head, head)


def test_req_048_a_hooks_git_environment_never_reaches_the_clone(
    tmp_path: Path, monkeypatch
) -> None:
    """REQ-048 AC5: rule 4 (git sets `GIT_DIR` for a hook; the tree's repository ignores it)."""
    clone, head = product(tmp_path)
    side = sidecar(tmp_path)
    before = snapshot(clone / ".git")
    monkeypatch.setenv("GIT_DIR", str(clone / ".git"))
    monkeypatch.setenv("GIT_INDEX_FILE", str(clone / ".git" / "index"))
    personal.gates_step(clone, side, head, head)
    assert snapshot(clone / ".git") == before
    assert (tree_of(side) / ".git").is_dir()


def adopted(tmp: Path, first: dict[str, str], second: dict[str, str]) -> tuple[Path, Path, str]:
    """A clone whose base holds FIRST and whose head adds SECOND, and a `mode = "adopt"` sidecar."""
    clone, _ = product(tmp, {"backend/shop.py": "TOTAL = 2\n", **first})
    git(clone, "update-ref", "refs/remotes/origin/main", "HEAD")
    for rel, text in second.items():
        (clone / rel).write_text(text, encoding="utf-8")
    head = commit(clone, "change")
    side = sidecar(tmp, top='mode = "adopt"\n')
    assert personal.run_gates.baseline.adopted(side)
    return clone, side, head


@pytest.mark.parametrize("first", [{}, {".env": "NAME=value\n"}], ids=["clean", "held"])
def test_req_048_an_adopt_mode_sidecar_fails_on_a_new_finding(tmp_path: Path, first) -> None:
    """REQ-048 AC5: SPEC-0072 rule 7 (a finding the change adds is never held as the first run's,
    on this run or the next; the base's own finding stays held beside it)."""
    clone, side, head = adopted(tmp_path, first, {".env.production": "NAME=value\n"})
    base = personal.merge_base(clone, "refs/remotes/origin/main")
    for _ in range(2):
        ok, line = personal.gates_step(clone, side, head, base)
        assert not ok and "SPEC-0072 rule 7: a finding is new" in line, line
        assert ".env" not in line


def test_req_048_an_adopt_mode_sidecar_without_a_base_is_refused(tmp_path: Path) -> None:
    """REQ-048 AC5: SPEC-0072 rule 7 (a run with no base would hold a new finding as a first run's,
    so it is refused, naming the setting)."""
    clone, side, head = adopted(tmp_path, {}, {".env.production": "NAME=value\n"})
    with pytest.raises(CheckError, match="setting: mode"):
        personal.gates_step(clone, side, head)


def test_req_048_an_adopt_mode_sidecar_holds_what_the_base_has(tmp_path: Path) -> None:
    """REQ-048 AC5: SPEC-0072 rule 7 (nothing existing fails; the sidecar and clone unwritten)."""
    clone, side, head = adopted(tmp_path, {".env": "NAME=value\n"}, {"notes.md": "example.com\n"})
    before = snapshot(clone / ".git")
    ok, line = personal.gates_step(
        clone, side, head, personal.merge_base(clone, "refs/remotes/origin/main")
    )
    assert ok, line
    assert snapshot(clone / ".git") == before
    assert git(side, "status", "--porcelain") == ""


def test_req_048_an_adopt_mode_sidecars_own_baseline_wins(tmp_path: Path) -> None:
    """REQ-048 AC5: SPEC-0072 rule 7 (a baseline file of the sidecar is kept, never replaced by
    the base tree's counts)."""
    clone, side, head = adopted(tmp_path, {".env": "NAME=value\n"}, {"notes.md": "example.com\n"})
    held = side / "config" / "agk-baseline" / "committed-secrets.txt"
    held.parent.mkdir(parents=True)
    held.write_text("", encoding="utf-8")
    base = personal.merge_base(clone, "refs/remotes/origin/main")
    ok, line = personal.gates_step(clone, side, head, base)
    assert not ok and "SPEC-0072 rule 7: a finding is new" in line, line


def test_req_048_a_second_run_starts_from_a_new_tree(tmp_path: Path) -> None:
    """REQ-048 AC5: the tree of the last run, its repository too, is removed first."""
    clone, head = product(tmp_path)
    side = sidecar(tmp_path)
    first = personal.gates_step(clone, side, head, head)
    assert personal.gates_step(clone, side, head, head) == first
    shutil.rmtree(tree_of(side))
