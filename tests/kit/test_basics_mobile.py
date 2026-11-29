"""Tests of the mobile foundation's test levels (SPEC-0055 rules 3 and 4, SPEC-0072 rule 3; REQ-062;
brief #2179, ADR-0903).

For `[delivery] work_type = "mobile"` on the `node` stack, `basics.py write` adds to `agk.toml`,
only
when no `[proof.app]` exists, a `unit` level that runs on every event and a `device` level that
needs `emulator` and runs on `main`, `nightly` and `release`. An existing `[proof.app]` is never
rewritten: the levels are proposed as one plain question, as in `mode = "adopt"`. The class stays
closed: every work type with a device gate has a foundation that writes a device level. Invented
data only (example.com); fixtures in `tmp_path`; no process but git; no network.
"""

from __future__ import annotations

import socket
import sys
import tomllib
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))
sys.path.insert(0, str(KIT_ROOT / "tests" / "kit"))

import basics  # noqa: E402
import device_run  # noqa: E402
from common import CheckError, proof_areas  # noqa: E402
from test_basics_mobile_skeleton import project  # noqa: E402

PLAYBOOKS = KIT_ROOT / "config" / "playbooks"


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("a check opened a network connection")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def write(root: Path, capsys: pytest.CaptureFixture[str]) -> str:
    assert basics.main(["write", "--root", str(root)]) == 0
    return capsys.readouterr().out


def levels(root: Path) -> dict[str, dict]:
    area = next(a for a in proof_areas(root) or [] if a["name"] == "app")
    return {level["name"]: level for level in area["levels"]}


def test_a_mobile_foundation_writes_a_unit_and_a_device_level(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """REQ-062: brief #2179 answer 1 and answer 8 (red on main: no level is written)."""
    root = project(tmp_path)
    out = write(root, capsys)
    assert "wrote agk.toml: the app's unit and device test levels" in out
    found = levels(root)
    assert list(found) == ["unit", "device"]
    unit, device = found["unit"], found["device"]
    assert unit["command"] == "npx jest {files}"
    assert unit["when"] == ["pr", "main", "nightly", "release"] and unit["junit"]
    assert unit["env"] == []
    flows = " ".join(device_run.DEFAULT_FLOWS)
    assert device["command"] == f"python3 scripts/agk/device_run.py -- {flows}"
    assert device["env"] == ["emulator"]
    assert device["when"] == ["main", "nightly", "release"]
    assert "protected: `agk.toml` (name them in this change's ADR)" in out
    # the skeleton's own tests belong to the unit level, first in table order (SPEC-0055 rule 3)
    assert "src/screens/__tests__/HomeScreen.test.tsx" in out.replace("wrote ", "")
    data = tomllib.loads((root / "agk.toml").read_text(encoding="utf-8"))
    assert data["delivery"]["work_type"] == "mobile"  # the rest of the file is kept


def test_a_second_write_keeps_the_levels(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """REQ-062: brief #2179 answer 1 (only when no `[proof.app]` exists)."""
    root = project(tmp_path)
    write(root, capsys)
    before = (root / "agk.toml").read_bytes()
    out = write(root, capsys)
    assert "kept agk.toml: [proof.app]" in out
    assert (root / "agk.toml").read_bytes() == before


def test_an_existing_app_area_is_never_rewritten_and_the_levels_are_proposed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """REQ-062: brief #2179 answer 6."""
    own = '\n[proof.app]\ndirs = ["src"]\npatterns = ["*.test.tsx"]\ncommand = "npx jest {files}"\n'
    root = project(tmp_path, extra=own)
    before = (root / "agk.toml").read_bytes()
    out = write(root, capsys)
    assert (root / "agk.toml").read_bytes() == before
    assert out.count("proposed: agk.toml: ") == 1
    assert "Shall I add" in out and "device test level" in out


def test_an_adopted_project_is_asked_and_never_written(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """REQ-062: brief #2179 answer 5 (adopt and personal mode propose; nothing is written)."""
    root = project(tmp_path, mode="adopt")
    before = (root / "agk.toml").read_bytes()
    out = write(root, capsys)
    assert (root / "agk.toml").read_bytes() == before
    assert "proposed: agk.toml: " in out


def test_a_level_holds_only_the_approved_keys(tmp_path: Path) -> None:
    """REQ-062: brief #2179, Q-2179-4 answered (b): SPEC-0055 rule 3 is kept, so the written levels
    hold no `flows` key, and one added is refused naming the setting, never the value."""
    root = project(tmp_path)
    basics.write(root)
    path = root / "agk.toml"
    assert "flows =" not in path.read_text(encoding="utf-8")
    with path.open("a", encoding="utf-8") as out:
        out.write('flows = "maestro test .maestro/"\n')
    with pytest.raises(CheckError) as caught:
        proof_areas(root)
    assert "setting: proof.app.levels.device" in str(caught.value)
    assert "maestro" not in str(caught.value)


def device_gated() -> list[str]:
    """Each work type whose playbook has a gate about the device (its id names `device`)."""
    found = []
    for path in sorted(PLAYBOOKS.glob("*.toml")):
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        if any("device" in g.get("id", "") for g in data.get("gates", [])):
            found.append(data["work_type"])
    return found


def test_the_class_stays_closed_every_device_gated_work_type_writes_a_device_level() -> None:
    """REQ-062: brief #2179 answer 7 (a new screen work type cannot ship without device tests)."""
    gated = device_gated()
    assert "mobile" in gated
    for work_type in gated:
        assert work_type in basics.DEVICE_LEVELS, work_type
        assert work_type in basics.SHAPES, work_type
        assert "[proof.app.levels.device]" in basics.DEVICE_LEVELS[work_type]
