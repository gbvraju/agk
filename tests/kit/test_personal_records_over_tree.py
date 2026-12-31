"""Kit tests: the gates read the sidecar's records on one committed tree, and the eval names each
gate that failed or did not run (brief #2691, ADR-1093; SPEC-0072 rules 4 and 11, SPEC-0054 rule 4,
SPEC-0077 rule 9; REQ-079 AC1, REQ-048 AC5).

Personal mode keeps a product's records in the sidecar's `docs/`; `personal.lay_settings` lays the
paths of `personal.RECORDS` over the head tree beside the settings, each file only where the tree
has none, and `eval_run.gates_of` scores the tree the person's floor runs. Invented names under a
temporary root (example.com); no network.
"""

from __future__ import annotations

import ast
import importlib
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest
from test_architecture_record import ANSWER, SECTIONS, SLUG, TODAY
from test_gate_pins_versions import (
    DECLARED,
    STACK,
    commit,
    git,
    product,
    rows_of,
    sidecar,
    stack,
    tree_of,
)
from test_personal_gate import snapshot

KIT_ROOT = Path(__file__).resolve().parents[2]
AGK = KIT_ROOT / "scripts" / "agk"
sys.path.insert(0, str(AGK))

import eval_run  # noqa: E402
import personal  # noqa: E402
import run_gates  # noqa: E402
from common import CheckError  # noqa: E402

NO_STACK = "pins: no stack chosen"


@pytest.fixture(autouse=True)
def no_base(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("AGK_BASE", "GITHUB_BASE_REF", "CI"):
        monkeypatch.delenv(name, raising=False)


def put(root: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")


def with_records(tmp: Path, files: dict[str, str], **kwargs: str) -> Path:
    side = sidecar(tmp, **kwargs)
    put(side, files)
    commit(side, "records")
    return side


def pins_rows(rows: list) -> list:
    return [(ok, line) for ok, line in rows if line.split(":", 1)[0] == "pins"]


# --- answer 1: the records over the tree ---------------------------------------------------------


def test_req079_ac1_pins_reads_the_sidecars_stack_record_and_the_committed_lock(
    tmp_path: Path, monkeypatch
) -> None:
    """REQ-079 AC1, REQ-048 AC5: the floor's `pins` runs on the sidecar's record and `uv.lock`."""
    clone, head = product(tmp_path)
    side = with_records(tmp_path, {STACK: stack()})
    git(clone, "status", "--porcelain")  # the index is fresh before the snapshot
    before, rows = snapshot(clone), rows_of(monkeypatch)
    personal.gates_step(clone, side, head, head)
    assert pins_rows(rows) == [(True, "pins")], rows
    assert snapshot(clone) == before
    assert git(side, "status", "--porcelain") == ""


def test_req079_ac1_a_drift_from_the_sidecars_record_fails_the_floor(tmp_path: Path) -> None:
    """REQ-079 AC1: a lock at another version than the sidecar's record is a finding."""
    clone, head = product(tmp_path)
    side = with_records(tmp_path, {STACK: stack("1.2.4")})
    ok, line = personal.gates_step(clone, side, head, head)
    assert not ok and "pins: " in line, line
    assert "1.2.4" not in line and "examplelib" not in line


def test_req048_every_record_path_is_laid_over_the_tree(tmp_path: Path) -> None:
    """REQ-048 AC5: answer 1 (a file and a folder's file of each path), and no other path."""
    files = {
        rel if rel.endswith(".md") else f"{rel}/sub/sample.md": f"{rel}\n"
        for rel in personal.RECORDS
    }
    other = {"docs/briefs/0001-sample.md": "sample\n", "docs/specs/0001-sample.md": "sample\n"}
    clone, head = product(tmp_path)
    side = with_records(tmp_path, {**files, **other})
    tree = personal.gate_tree(clone, side, head, "sample")
    for rel in files:
        assert (tree / rel).read_bytes() == (side / rel).read_bytes(), rel
        assert rel in git(tree, "ls-files").splitlines()
    for rel in other:
        assert not (tree / rel).exists(), rel


def test_req048_the_trees_own_records_win(tmp_path: Path) -> None:
    """REQ-048 AC5: answers 1 and 4 (a record in both: the tree's is kept; another file of the
    same folder is still laid)."""
    clone, head = product(
        tmp_path, {STACK: "the product's own\n", "docs/parts.md": "the product's own\n"}
    )
    other = "docs/adr/0003-sample.md"
    side = with_records(
        tmp_path, {STACK: stack(), "docs/parts.md": "the sidecar's\n", other: "sample\n"}
    )
    tree = personal.gate_tree(clone, side, head, "sample")
    for rel in (STACK, "docs/parts.md"):
        assert (tree / rel).read_text(encoding="utf-8") == "the product's own\n"
    assert (tree / other).is_file()


def test_req048_an_adopted_tree_gets_no_record_of_the_sidecar(tmp_path: Path) -> None:
    """REQ-048 AC5: answer 1 (a tree with its own `agk.toml` keeps its own records)."""
    clone, head = product(tmp_path, {"agk.toml": 'default_branch = "main"\n'})
    side = with_records(tmp_path, {STACK: stack()})
    assert not (personal.gate_tree(clone, side, head, "sample") / "docs").exists()


def test_req048_a_sidecar_with_no_record_copies_nothing(tmp_path: Path) -> None:
    """REQ-048 AC5: answer 4 (a path the sidecar lacks is no folder in the tree)."""
    clone, head = product(tmp_path)
    side = sidecar(tmp_path)
    (side / "docs" / "requirements.md").unlink()
    tree = personal.gate_tree(clone, side, head, "sample")
    laid = [p for p in (tree / "docs").rglob("*") if p.is_file()]
    assert {p.relative_to(tree).parts[1] for p in laid} <= {"runs", "adr"}
    assert not (tree / "docs" / "domain").exists()


def test_req048_a_product_file_named_docs_is_refused_by_class(tmp_path: Path) -> None:
    """REQ-048 AC5: the records cannot be laid over the tree: one line, no traceback."""
    clone, head = product(tmp_path, {"docs": "a file\n"})
    side = with_records(tmp_path, {STACK: stack()})
    with pytest.raises(CheckError, match="path class: docs/"):
        personal.gates_step(clone, side, head, head)


@pytest.mark.parametrize("quoted", [True, False])
def test_req079_ac1_the_needs_answer_of_a_discovery_document_is_read(
    tmp_path: Path, monkeypatch, quoted: bool
) -> None:
    """REQ-079 AC1: `architecture-record` matches the `## Needs` numbers with an answer that only
    the sidecar's discovery document quotes; with no such answer it still fails."""
    body = "\n".join(f"## {name}\n\n{text}\n" for name, text in SECTIONS.items())
    files = {
        STACK: stack(),
        "docs/architecture.md": f"# Architecture\n\n{body}",
    }
    if quoted:
        files[f"docs/discovery/{SLUG}.md"] = (
            f"- scale: (given: in session {TODAY})\n<!-- agk:answer sha256={'0' * 64} -->\n"
            f"{ANSWER}\n<!-- agk:answer-end -->\n"
        )
    clone, head = product(tmp_path)
    side = with_records(tmp_path, files)
    rows = rows_of(monkeypatch)
    personal.gates_step(clone, side, head, head)
    found = [(ok, line) for ok, line in rows if line.startswith("architecture-record")]
    assert found, rows
    assert all(ok is quoted for ok, _ in found), found
    assert quoted or all("no quoted needs answer" in line for _, line in found)


# --- answers 2 and 3: the eval scores the same tree and names the gates --------------------------


def printed(rows: list) -> list[str]:
    words = {False: "FAIL gates: ", None: "not run "}
    return [f"{words[ok]}{line}" for ok, line in rows if ok is False or ok is None]


def test_req079_ac1_the_eval_scores_the_floors_gates_and_names_them(
    tmp_path: Path, monkeypatch
) -> None:
    """REQ-079 AC1: answers 2 and 3 (`gates_of` on the same pair as the floor)."""
    clone, head = product(tmp_path, {".env": "NAME=value\n"})  # one gate fails
    side = with_records(tmp_path, {STACK: stack()})
    rows = rows_of(monkeypatch)
    personal.gates_step(clone, side, head, head)
    floor = list(rows)
    rows.clear()
    found = eval_run.gates_of(clone, side)
    assert rows == floor
    assert pins_rows(floor) == [(True, "pins")]
    assert found["gates_rows"] == printed(floor)
    assert any(x.startswith("FAIL gates: ") for x in found["gates_rows"])
    assert any(x.startswith("not run ") for x in found["gates_rows"])
    assert len(found["gates_rows"]) == found["gates_failed"] + found["gates_not_run"]
    assert "NAME=value" not in json.dumps(found)


def test_req079_ac1_a_missing_record_is_named_not_only_counted(tmp_path: Path) -> None:
    """REQ-079 AC1: answer 3 (the reason stands beside the gate's name)."""
    clone, _ = product(tmp_path)
    assert f"not run {NO_STACK}" in eval_run.gates_of(clone, sidecar(tmp_path))["gates_rows"]


def test_req079_ac1_a_product_with_no_head_is_unknown(tmp_path: Path) -> None:
    """REQ-079 AC1: answer 2 (no head tree to score: never zeros)."""
    empty = tmp_path / "empty"
    empty.mkdir()
    git(empty, "init", "-q", "-b", "main")
    assert eval_run.gates_of(empty, sidecar(tmp_path)) == {"gates": "unknown"}


def test_req079_ac1_the_reviewer_reads_the_rows_and_the_run_record_holds_results(
    tmp_path: Path,
) -> None:
    """REQ-079 AC1: answer 3 (`objective.json` of the bundle carries the rows; the run's record,
    whose values are numbers and words, does not)."""
    clone, _ = product(tmp_path)
    side = sidecar(tmp_path, DECLARED)
    found = eval_run.objective(clone, side)
    folder = eval_run.bundle(tmp_path / "scratch", "booking-web", clone, side, found)
    shown = json.loads((folder / "objective.json").read_text(encoding="utf-8"))
    assert shown["gates_rows"] == found["gates_rows"] != []
    kept = eval_run.results_only(found)
    assert not {"gates_rows", "stand_in"} & set(kept)
    assert kept["gates_not_run"] == found["gates_not_run"]
    assert all(isinstance(v, (int, float, str)) for v in kept.values())


# --- answer 8: the class stays closed ------------------------------------------------------------

# A record path in a module the gates import that no gate of the runner reads, with the reason.
NOT_READ = {
    "docs/discovery": "only the front door and the inventory check read discovery documents",
}


def literals(path: Path) -> set[str]:
    """The string constants of a module that start with `docs/`, docstrings left out."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    nodes = (ast.Module, ast.FunctionDef, ast.ClassDef)
    docs = {
        id(n.body[0].value)
        for n in ast.walk(tree)
        if isinstance(n, nodes) and n.body and isinstance(n.body[0], ast.Expr)
    }
    return {
        n.value.lstrip("^")
        for n in ast.walk(tree)
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs
        if n.value.lstrip("^").startswith("docs/")
    }


def read_paths() -> dict[str, str]:
    """Every record path a gate names -> the module: its own literals, and the constants of each
    kit module it imports."""
    found: dict[str, str] = {}
    files = [AGK / "run_gates.py", *sorted((AGK / "gates").glob("*.py"))]
    for file in files:
        name = file.stem if file.parent == AGK else f"gates.{file.stem}"
        module = importlib.import_module("gates" if file.stem == "__init__" else name)
        found.update({text: file.name for text in literals(file)})
        for used in vars(module).values():
            place = getattr(used, "__file__", None) if isinstance(used, ModuleType) else None
            if place and Path(place).parent == AGK:
                found.update(
                    {
                        v: used.__name__
                        for v in vars(used).values()
                        if isinstance(v, str) and v.startswith("docs/")
                    }
                )
    return found


def under(path: str, folders) -> bool:
    return any(path.rstrip("/") == f or path.startswith(f"{f}/") for f in folders)


def test_req048_the_records_cover_every_path_a_gate_reads() -> None:
    """REQ-048 AC5: answer 8 (a gate that reads a new record adds its path to `RECORDS`)."""
    found = read_paths()
    assert {"docs/adr/", "docs/data-model.md", "docs/parts.md", "docs/domain"} <= set(found)
    left = {p: m for p, m in found.items() if not under(p, (*personal.RECORDS, *NOT_READ))}
    assert left == {}
    assert all(any(under(p, [rel]) for p in found) for rel in NOT_READ)  # no idle exception
    assert run_gates.REGISTRY == AGK / "gates"


def test_req048_a_records_place_is_the_trees_alone(tmp_path: Path) -> None:
    """REQ-048 AC5: the laid tree is under the sidecar's ignored cache, never the clone."""
    clone, head = product(tmp_path)
    side = with_records(tmp_path, {STACK: stack()})
    personal.gates_step(clone, side, head, head)
    assert (tree_of(side) / STACK).is_file()
    assert not (clone / STACK).exists()
