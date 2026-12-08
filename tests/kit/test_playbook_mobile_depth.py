"""Tests of the mobile playbook at web-app depth (SPEC-0038 rule 10 by amendment 302, SPEC-0072
rules 2, 5 and 7, SPEC-0037 rule 3; REQ-079; brief #2361, ADR-0976).

The shipped mobile playbook composes five phases (`foundation`, `screens`, the lanes `ui` and
`services`, then `device`), four layers (`ui`, `features`, `data`, `platform`) with their allowed
directions, and a `[testing] map` whose codes are exactly the layer paths. A screen that asks a
phone permission carries `- Permission <name>: <purpose>` and a drawn `- State denied: yes`; the
inventory check and the `permission-states` gate fail a permission with no purpose, a screen with a
permission and no denied state, and a denied state read `n/a`, naming the rule and the screen,
never a value. A non-mobile project is not checked and a project that asks no permission passes.
Invented data only (a voice-notes app, `example.com`), in `tmp_path`; files only, no network.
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

import check_playbooks  # noqa: E402
import design_inventory as di  # noqa: E402
import run_gates  # noqa: E402

PLAYBOOKS = KIT_ROOT / "config" / "playbooks"
MOBILE = PLAYBOOKS / "mobile.toml"
INVENTORY = "docs/design/inventory.md"
LAYERS = ("ui", "features", "data", "platform")

REQUIREMENTS = """# Requirements

### REQ-101 — A speaker records a voice note

- Acceptance: AC1 a speaker records and keeps a note
- Status: planned
"""

STATES = """- State default: yes
- State empty: yes
- State loading: yes
- State error: yes
- State no-permission: n/a: every speaker may see their own notes
- State long-content: yes
- State success: yes
- State offline: yes"""


def inventory(extra: str) -> str:
    return f"""# Design inventory

## Requirements

### REQ-101 — A speaker records a voice note

- Specs: SPEC-0001
- Screens: record

## Screens

### record

- Flow: record a note
- Pattern: list with filter and sort
- Links to: none
{STATES}{extra}
"""


COMPLETE = "\n- Permission microphone: to record the note you speak\n- State denied: yes"


def project(
    root: Path, extra: str = COMPLETE, work_type: str = "mobile", mode: str = "init"
) -> Path:
    shutil.copytree(PLAYBOOKS, root / "config" / "playbooks")
    text = f'mode = "{mode}"\n\n[delivery]\nwork_type = "{work_type}"\n'
    (root / "agk.toml").write_text(text, encoding="utf-8")
    (root / "docs" / "design").mkdir(parents=True)
    (root / "docs" / "requirements.md").write_text(REQUIREMENTS, encoding="utf-8")
    (root / INVENTORY).write_text(inventory(extra), encoding="utf-8")
    return root


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("a check opened a network connection")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def data() -> dict:
    return tomllib.loads(MOBILE.read_text(encoding="utf-8"))


def test_the_playbook_passes_the_format_check() -> None:
    """REQ-079: brief #2361 answer 9 (`check_playbooks.py` passes the shipped file)."""
    assert check_playbooks.findings(KIT_ROOT, [MOBILE]) == []
    assert check_playbooks.main(["--root", str(KIT_ROOT)]) == 0


def test_five_phases_two_lanes_and_the_brief_order() -> None:
    """REQ-079: brief #2361 answer 1 (red on main: one phase `build`, no lane)."""
    playbook = data()
    phases = {p["name"]: (p["order"], p["after"]) for p in playbook["phases"]}
    assert phases == {
        "foundation": (1, []),
        "screens": (2, ["foundation"]),
        "ui": (3, ["screens"]),
        "services": (3, ["screens"]),
        "device": (4, ["ui", "services"]),
    }
    assert playbook["split"]["brief_order"] == ["foundation", "screens", "ui", "services", "device"]
    assert [(lane["name"], lane["kinds"]) for lane in playbook["lanes"]] == [
        ("ui", ["ui"]),
        ("services", ["services"]),
    ]


def test_four_layers_with_their_allowed_directions() -> None:
    """REQ-079: brief #2361 answer 2 (red on main: no `[architecture]`)."""
    arch = data()["architecture"]
    layers = {layer["name"]: layer["paths"] for layer in arch["layers"]}
    assert layers == {
        "ui": ["app/**", "src/ui/**"],
        "features": ["src/features/**"],
        "data": ["src/data/**"],
        "platform": ["src/platform/**"],
    }
    assert {(a["from"], a["to"]) for a in arch["allow"]} == {
        ("ui", "features"),
        ("features", "data"),
        ("features", "platform"),
        ("data", "platform"),
    }


def test_each_layer_path_is_one_map_code() -> None:
    """REQ-079: brief #2361 answer 2 (red on main: `map = []`)."""
    playbook = data()
    testing = playbook["testing"]
    assert testing["profile"] == "balanced"
    assert testing["always_full"] == ["src/platform/**"]
    codes = [entry["code"] for entry in testing["map"]]
    paths = [p for layer in playbook["architecture"]["layers"] for p in layer["paths"]]
    assert sorted(codes) == sorted(paths) and len(set(codes)) == len(codes)
    assert all(entry["tests"].startswith("tests/") for entry in testing["map"])


def test_the_permission_gate_is_a_check_with_its_step() -> None:
    """REQ-079: brief #2361 answer 3 (one new gate `permission-states`)."""
    gates = {g["id"]: g for g in data()["gates"]}
    gate = gates["permission-states"]
    assert gate["kind"] == "check" and gate["owner_only"] is False
    assert "permission" in gate["text"] and "denied" in gate["text"]
    assert run_gates.step_module(gate["step"]) is not None


def test_a_complete_permission_screen_passes(tmp_path: Path) -> None:
    """REQ-079: brief #2361 answers 3 and 8 (the voice-notes screen with its denied state)."""
    root = project(tmp_path)
    assert di.permission_problems(root) == []
    assert di.inventory_problems(root) == []


def test_a_microphone_screen_with_no_denied_state_fails(tmp_path: Path) -> None:
    """REQ-079: brief #2361 answer 3 and its Measured line (red on main: it passed)."""
    root = project(tmp_path, "\n- Permission microphone: to record the note you speak")
    assert di.permission_problems(root) == ["record: the state denied is missing"]
    found = di.inventory_problems(root)
    assert found == [f"rule 3: {INVENTORY}: record: the state denied is missing"]
    assert "microphone" not in "".join(found) and "record the note" not in "".join(found)


def test_a_permission_with_no_purpose_fails(tmp_path: Path) -> None:
    """REQ-079: brief #2361 answer 3 (a purpose in the person's words)."""
    root = project(tmp_path, "\n- Permission microphone: n/a: none\n- State denied: yes")
    assert di.permission_problems(root) == ["record: a permission has no purpose"]
    empty = project(tmp_path / "b", "\n- Permission camera:\n- State denied: yes")
    assert "record: a permission has no purpose" in di.permission_problems(empty)


def test_a_denied_state_read_na_is_refused(tmp_path: Path) -> None:
    """REQ-079: brief #2361 answer 7 (the person can always deny)."""
    extra = "\n- Permission location: to tag where a note was made\n- State denied: n/a: always on"
    root = project(tmp_path, extra)
    found = di.permission_problems(root)
    assert found == ["record: the state denied is not yes (setting: work_type)"]
    assert "always on" not in "".join(found)


def test_a_project_that_asks_no_permission_passes(tmp_path: Path) -> None:
    """REQ-079: brief #2361 answer 7."""
    root = project(tmp_path, "")
    assert di.permission_problems(root) == []
    assert di.inventory_problems(root) == []


def test_a_non_mobile_project_is_not_checked(tmp_path: Path) -> None:
    """REQ-079: brief #2361 answer 9."""
    root = project(tmp_path, "\n- Permission microphone: to record", work_type="web-app")
    assert di.inventory_problems(root) == []


def test_the_permission_gate_fails_never_naming_a_value(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """REQ-079: brief #2361 answers 3 and 8 (the gate runs on the invented inventory)."""
    root = project(tmp_path, "\n- Permission microphone: to record the note you speak")
    assert run_gates.main(["--root", str(root)]) == 1
    out = capsys.readouterr().out
    line = next(ln for ln in out.splitlines() if ln.startswith("FAIL gates: permission-states:"))
    assert "SPEC-0038 rule 10" in line and "(path class: docs/design/)" in line
    assert "record" not in out and "microphone" not in out
    assert "ok offline-states\n" in out


def test_the_permission_gate_passes_a_complete_screen(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """REQ-079: brief #2361 answer 8."""
    run_gates.main(["--root", str(project(tmp_path))])
    assert "ok permission-states\n" in capsys.readouterr().out


def test_an_adopted_project_holds_the_permission_on_its_baseline(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """REQ-079: brief #2361 answer 5 (`mode = "adopt"`: baseline, then ratchet)."""
    root = project(tmp_path, "\n- Permission microphone: to record", mode="adopt")
    assert di.inventory_problems(root) == []  # the gate's baseline holds it
    run_gates.main(["--root", str(root)])
    assert "ok permission-states (baseline)\n" in capsys.readouterr().out
    base = root / "config" / "agk-baseline" / "permission-states.txt"
    assert base.read_text(encoding="utf-8") == f"{INVENTORY} 1\n"
