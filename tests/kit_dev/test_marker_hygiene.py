"""Kit-only test: the kit's tests carry no stray marker and no untagged file (brief #2441).

The weekly drift audit reports two classes of the kit's own tests that nothing failed on: D7, a
`REQ-nnn ACn` marker whose requirement has no such criterion, and D8, a test file that names no
requirement at all. This test fails the kit's own run on either, naming the file (and the line
of a marker), never a value beyond the path, so neither returns to the weekly issue. A test that
must hold a fixture marker builds its id at run time (`f"{REQ}101 AC1"`). Kit-only: never
installed; a project's D8 stays a weekly finding (Q-B31a-1). Files only; no network, no model.
"""

from __future__ import annotations

import sys

from conftest import KIT_ROOT

sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))
import common  # noqa: E402

# A fixture marker is built from parts, so this file holds no marker but its own.
REQ = "REQ-"


def stray(root) -> list[str]:
    """`file:line` of each `REQ-nnn ACn` marker of ROOT's tests that names no criterion."""
    text = (root / common.REQUIREMENTS).read_text(encoding="utf-8")
    reqs = common.parse_requirements(text)
    found = common.stray_markers(reqs, common.ac_markers_for(root))
    return [f"{m['file']}:{m['line']}" for m in found]


def requirements(*criteria: str) -> str:
    """A requirements file of one requirement, number 001, with CRITERIA."""
    acceptance = "; ".join(f"{ac} holds" for ac in criteria)
    head = f"# Requirements\n\n### {REQ}001 — One\n\n"
    return f"{head}- Acceptance: {acceptance}\n- Status: planned\n"


def test_the_guard_finds_a_stray_marker_and_an_untagged_file(tmp_path):
    """REQ-011 AC1 (brief #2441): the two scans the guard runs see a fixture's faults."""
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "requirements.md").write_text(requirements("AC1"), encoding="utf-8")
    (tmp_path / "tests").mkdir()
    first = f'def test_a():\n    """{REQ}001 AC1: kept."""\n\n\n'
    tagged = f'{first}def test_b():\n    """{REQ}001 AC7"""\n'
    (tmp_path / "tests" / "test_tagged.py").write_text(tagged, encoding="utf-8")
    (tmp_path / "tests" / "test_bare.py").write_text("def test_c():\n    pass\n", encoding="utf-8")
    assert stray(tmp_path) == ["tests/test_tagged.py:6"]
    assert common.untagged_test_files(tmp_path) == ["tests/test_bare.py"]


def test_no_test_of_the_kit_carries_a_stray_marker():
    """REQ-011 AC1 (brief #2441): drift D7's stray markers of the kit are none."""
    found = stray(KIT_ROOT)
    assert not found, "markers that name no criterion of docs/requirements.md: " + ", ".join(found)


def test_every_test_file_of_the_kit_names_a_requirement():
    """REQ-011 AC1 (brief #2441): drift D8's untagged test files of the kit are none."""
    found = common.untagged_test_files(KIT_ROOT)
    assert not found, "test files with no requirement marker: " + ", ".join(found)
