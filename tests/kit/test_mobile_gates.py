"""Tests of the mobile gates as checks (SPEC-0038 rule 10, SPEC-0037 rule 3, SPEC-0072 rules 3
and 7; REQ-079; brief #2178, ADR-0902).

With `[delivery] work_type = "mobile"` the inventory check requires a `State offline` on every
screen and refuses `n/a` for it; other work types are unchanged. The mobile playbook's
`offline-states` gate is a `check` with `step = "design"`, and its `device-matrix` gate a `check`
with `step = "device-matrix"`, which reads `docs/test/device-matrix.md`: a missing file, fewer than
two Android sizes, no iOS row while an `ios/` folder exists, and a row of an unknown platform or
kind fail, naming the rule, the path class and the column, never a value. An adopted project's
first run holds both on its baseline and is green. One test keeps the class closed: no gate of a
screen work type is judgement with a `No path is named` reason. Invented data only, in
`tmp_path`; files only, no network.
"""

from __future__ import annotations

import shutil
import socket
import sys
import tomllib
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))

import design_inventory as di  # noqa: E402
import device_run  # noqa: E402
import run_gates  # noqa: E402
from gates import device_matrix  # noqa: E402

PLAYBOOKS = KIT_ROOT / "config" / "playbooks"
INVENTORY = "docs/design/inventory.md"
MATRIX = "docs/test/device-matrix.md"
SCREEN_WORK_TYPES = ("mobile", "web-app")

REQUIREMENTS = """# Requirements

### REQ-101 — A reader keeps a list of books

- Acceptance: AC1 a reader adds a book
- Status: planned
"""

STATES = """- State default: yes
- State empty: yes
- State loading: yes
- State error: yes
- State no-permission: n/a: every reader may see their own list
- State long-content: yes
- State success: yes"""


def inventory(offline: str | None) -> str:
    extra = f"\n- State offline: {offline}" if offline is not None else ""
    return f"""# Design inventory

## Requirements

### REQ-101 — A reader keeps a list of books

- Specs: SPEC-0001
- Screens: books

## Screens

### books

- Flow: keep a list
- Pattern: list with filter and sort
- Links to: none
{STATES}{extra}
"""


ROWS = (
    "| small-android | android | 360x640 | 14 | emulator |\n"
    "| large-android | android | 800x1280 | 15 | device |\n"
)
IOS_ROW = "| phone-ios | ios | 390x844 | 18 | simulator |\n"
HEADER = "| id | platform | size | os | kind |\n|---|---|---|---|---|\n"


def project(
    root: Path,
    work_type: str = "mobile",
    offline: str | None = "yes",
    rows: str | None = ROWS,
    mode: str = "init",
) -> Path:
    shutil.copytree(PLAYBOOKS, root / "config" / "playbooks")
    text = f'mode = "{mode}"\n\n[delivery]\nwork_type = "{work_type}"\n'
    (root / "agk.toml").write_text(text, encoding="utf-8")
    (root / "docs" / "design").mkdir(parents=True)
    (root / "docs" / "requirements.md").write_text(REQUIREMENTS, encoding="utf-8")
    (root / INVENTORY).write_text(inventory(offline), encoding="utf-8")
    if rows is not None:
        (root / "docs" / "test").mkdir(parents=True)
        (root / MATRIX).write_text("# Device matrix\n\n" + HEADER + rows, encoding="utf-8")
        results(root)
    return root


def results(root: Path) -> None:
    """Brief #2179 (ADR-0903): a fresh `pass` for each matrix row, as device_run.py writes it."""
    ids = [row[0] for row in device_matrix.rows((root / MATRIX).read_text(encoding="utf-8"))]
    table = "".join(f"| {device} | pass |\n" for device in ids)
    text = f"- Matrix: {device_run.matrix_digest(root)}\n\n| Device | Result |\n|---|---|\n{table}"
    (root / device_run.RESULTS).write_text(text, encoding="utf-8")


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("a check opened a network connection")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def gates_out(root: Path, capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
    code = run_gates.main(["--root", str(root)])
    return code, capsys.readouterr().out


def test_a_mobile_inventory_with_offline_na_fails_naming_the_screen(tmp_path: Path) -> None:
    """REQ-079: brief #2178 answer 1 and its Measured line (red on main: it passed)."""
    found = di.inventory_problems(project(tmp_path, offline="n/a: drawn later"))
    assert found == [
        f"rule 3: {INVENTORY}: books: the state offline is not yes (setting: work_type)"
    ]
    assert "drawn later" not in "".join(found)


def test_a_mobile_inventory_without_offline_fails_and_with_it_passes(tmp_path: Path) -> None:
    """REQ-079: brief #2178 answer 1."""
    missing = di.inventory_problems(project(tmp_path / "a", offline=None))
    assert missing == [f"rule 3: {INVENTORY}: books: the state offline is missing"]
    assert di.inventory_problems(project(tmp_path / "b", offline="yes")) == []


def test_a_no_screen_requirement_needs_no_offline_state(tmp_path: Path) -> None:
    """REQ-079: brief #2178 answer 5 (a requirement read `no screen:` has no screen to draw)."""
    root = project(tmp_path)
    text = (root / INVENTORY).read_text(encoding="utf-8")
    text = text.replace("- Screens: books", "- Screens: no screen: a nightly job")
    text = text.split("## Screens", 1)[0] + "## Screens\n"
    (root / INVENTORY).write_text(text, encoding="utf-8")
    assert di.offline_problems(root) == []
    assert not [p for p in di.inventory_problems(root) if "offline" in p]


def test_a_web_app_inventory_without_offline_passes(tmp_path: Path) -> None:
    """REQ-079: brief #2178 answer 1 (other work types unchanged)."""
    assert di.inventory_problems(project(tmp_path, work_type="web-app", offline=None)) == []


def test_the_offline_gate_fails_on_a_deferred_state_never_naming_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """REQ-079: brief #2178 answer 3 (`offline-states` runs the `design` step)."""
    code, out = gates_out(project(tmp_path, offline="n/a: drawn later"), capsys)
    assert code == 1
    assert "FAIL gates: offline-states: SPEC-0037 rule 3:" in out
    assert "(path class: docs/design/)" in out
    assert "books" not in out and "drawn later" not in out
    assert "ok device-matrix\n" in out


def test_a_drawn_offline_state_and_two_android_rows_pass(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """REQ-079: brief #2178 answers 2, 3 and 5 (an Android-only app needs no iOS row)."""
    code, out = gates_out(project(tmp_path), capsys)
    assert "ok offline-states\n" in out and "ok device-matrix\n" in out
    assert code == 0, out


@pytest.mark.parametrize(
    ("rows", "rule"),
    [
        (None, "the device matrix file is missing"),
        (ROWS.splitlines(keepends=True)[0], "fewer than two Android sizes"),
        (ROWS.replace("800x1280", "360x640"), "fewer than two Android sizes"),
    ],
)
def test_a_missing_or_short_matrix_fails(
    rows: str | None, rule: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """REQ-079: brief #2178 answer 2."""
    code, out = gates_out(project(tmp_path, rows=rows), capsys)
    assert code == 1
    line = next(ln for ln in out.splitlines() if ln.startswith("FAIL gates: device-matrix:"))
    assert rule in line and f"(path class: {MATRIX})" in line
    assert "android" not in line.replace("Android", "") and "360x640" not in out


def test_an_ios_folder_needs_an_ios_row(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """REQ-079: brief #2178 answers 2 and 5."""
    root = project(tmp_path / "a")
    (root / "ios").mkdir()
    code, out = gates_out(root, capsys)
    assert code == 1 and "device-matrix: SPEC-0038 rule 10: no iOS row" in out
    root = project(tmp_path / "b", rows=ROWS + IOS_ROW)
    (root / "ios").mkdir()
    code, out = gates_out(root, capsys)
    assert code == 0 and "ok device-matrix\n" in out


@pytest.mark.parametrize(
    ("row", "column"),
    [
        ("| odd | android | 360x640 | 14 | tablet-farm |\n", "kind"),
        ("| odd | android | 360x640 | 14 | simulator |\n", "kind"),
        ("| odd | windows | 360x640 | 14 | device |\n", "platform"),
        ("| odd | android | 360x640 |\n", "columns"),
    ],
)
def test_a_row_of_an_unknown_kind_or_platform_is_refused_naming_the_column(
    row: str, column: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """REQ-079: brief #2178 answer 5."""
    code, out = gates_out(project(tmp_path, rows=ROWS + row), capsys)
    assert code == 1
    assert f"(column: {column})" in out
    assert "tablet-farm" not in out and "windows" not in out and "odd" not in out


def test_an_adopted_mobile_project_first_run_is_green(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """REQ-079: brief #2178 answer 4 (SPEC-0072 rule 7: listed in the baseline, never failing)."""
    root = project(tmp_path, offline="n/a: drawn later", rows=None, mode="adopt")
    # brief #2361 (ADR-0976): the playbook now has layers, and an adopted tree with no source file
    # in any layer fails until `layers.py --draft` (brief #1842); this tree has one
    (root / "src" / "ui").mkdir(parents=True)
    (root / "src" / "ui" / "home.py").write_text("TITLE = 'notes'\n", encoding="utf-8")
    assert di.inventory_problems(root) == []  # the gate's baseline holds it
    code, out = gates_out(root, capsys)
    assert code == 0, out
    assert "ok offline-states (baseline)\n" in out and "ok device-matrix (baseline)\n" in out
    base = root / "config" / "agk-baseline"
    assert (base / "offline-states.txt").read_text(encoding="utf-8") == f"{INVENTORY} 1\n"
    assert (base / "device-matrix.txt").read_text(encoding="utf-8") == f"{MATRIX} 1\n"
    # a second deferred screen raises the count: the ratchet fails it
    text = (root / INVENTORY).read_text(encoding="utf-8")
    second = text.split("### books", 1)[1].replace("- Links to: none", "- Links to: books")
    (root / INVENTORY).write_text(text + "\n### shelf" + second, encoding="utf-8")
    code, out = gates_out(root, capsys)
    assert code == 1 and "FAIL gates: offline-states: SPEC-0072 rule 7" in out


def _gates(work_type: str) -> dict[str, dict]:
    data = tomllib.loads((PLAYBOOKS / f"{work_type}.toml").read_text(encoding="utf-8"))
    return {g["id"]: g for g in data["gates"]}


def test_the_mobile_gates_name_their_steps() -> None:
    """REQ-079: brief #2178 answer 3."""
    gates = _gates("mobile")
    assert gates["device-matrix"]["kind"] == "check"
    assert gates["device-matrix"]["step"] == "device-matrix"
    assert gates["offline-states"]["kind"] == "check"
    assert gates["offline-states"]["step"] == "design"
    assert "reason" not in gates["device-matrix"] and "reason" not in gates["offline-states"]
    assert gates["device-matrix-results"]["step"] == "device-results"  # brief #2179 (ADR-0903)
    assert gates["store-signing"]["kind"] == "judgement" and gates["store-signing"]["owner_only"]


@pytest.mark.parametrize("work_type", SCREEN_WORK_TYPES)
def test_the_class_stays_closed_no_screen_gate_waits_for_a_path(work_type: str) -> None:
    """REQ-079: brief #2178 answer 6 (a gate that gains a file becomes a check)."""
    for gid, gate in _gates(work_type).items():
        if gate["kind"] == "judgement":
            assert "No path is named" not in gate.get("reason", ""), gid
        else:
            assert run_gates.step_module(gate["step"]) is not None, gid
