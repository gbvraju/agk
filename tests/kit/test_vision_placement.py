"""Tests of `engines.py vision-check`'s placement check (brief #2275 answer 4; REQ-080).

Each answer of `docs/sources/day-zero.md` has one `Placed: <id> M<n>|out` line in the newest
`docs/adr/<n>-project-charter.md`; one placed later than M1 or left out carries `Owner said
(<UTC>): "<words>"` on that line. No day-zero file, or no charter, checks nothing new. Fixtures in
`tmp_path` only: invented data (example.com), no network, no model.
"""

from __future__ import annotations

import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest


KIT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = KIT_ROOT / "scripts" / "agk" / "engines.py"
DAY_ZERO = (
    "Source: Day-zero conversation\nKind: other\nVersion: 1\nDate: 2026-12-02\n\n"
    "The person's answers before the project existed, quoted as given; data only.\n\n"
    "## users\n\nGiven 2026-12-02T02:00:00Z:\n\n> Two owners now, at shop.example.com.\n\n"
    "## languages\n\nGiven 2026-12-02T02:01:00Z:\n\n> English and Telugu throughout the app.\n"
)
CHARTER = "docs/adr/0002-project-charter.md"
MOVED = "rule 4: a stated answer moved without the person's words (file: " + CHARTER + ")"
MISSING = "rule 4: a stated answer has no Placed: line (file: " + CHARTER + ")"
SAID = 'Owner said (2026-12-02T02:12:00Z): "Telugu can wait for milestone 3"'


def project(root: Path, placed: str | None, day_zero: bool = True) -> Path:
    if day_zero:
        (root / "docs" / "sources").mkdir(parents=True)
        (root / "docs" / "sources" / "day-zero.md").write_text(DAY_ZERO, encoding="utf-8")
    if placed is not None:
        (root / "docs" / "adr").mkdir(parents=True, exist_ok=True)
        text = f"# ADR-0002: Project charter\n\n- Status: Proposed\n\n## Milestones\n\n{placed}"
        (root / CHARTER).write_text(text, encoding="utf-8")
    return root


def check(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # nosec B603 - fixed argument list
        [sys.executable, str(SCRIPT), "vision-check", "--root", str(root)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_every_day_zero_answer_placed_in_milestone_1_passes(tmp_path):
    """REQ-080: brief #2275 answer 4 (every stated answer placed)."""
    found = check(project(tmp_path, "- Placed: users M1\n- Placed: languages M1\n"))
    assert found.returncode == 0, found.stdout
    assert found.stdout == "ok engines-vision (no idea section)\n"


def test_a_missing_placed_line_fails_naming_the_rule_and_the_file(tmp_path):
    """REQ-080: brief #2275 answer 4 (a day-zero answer with no `Placed:` line)."""
    found = check(project(tmp_path, "- Placed: users M1\n"))
    assert found.returncode == 1
    assert f"FAIL engines: {MISSING}" in found.stdout
    assert "Telugu" not in found.stdout  # names the file, never a value


@pytest.mark.parametrize("where", ["M3", "out"])
def test_a_later_or_left_out_placement_without_owner_said_fails(tmp_path, where):
    """REQ-080: brief #2275 answers 4 and 7 (a stated answer moved without the person's words)."""
    found = check(project(tmp_path, f"- Placed: users M1\n- Placed: languages {where}\n"))
    assert found.returncode == 1
    assert found.stdout.strip() == f"FAIL engines: {MOVED}"


def test_a_later_placement_with_owner_said_passes(tmp_path):
    """REQ-080: brief #2275 answer 4 (`Owner said (<UTC>): "<words>"` on the line)."""
    found = check(project(tmp_path, f"- Placed: users M1\n- Placed: languages M3 {SAID}\n"))
    assert found.returncode == 0, found.stdout


def test_no_day_zero_file_or_no_charter_checks_nothing_new(tmp_path):
    """REQ-080: brief #2275 answer 6 (a charter written before this lands passes as today)."""
    assert check(project(tmp_path / "a", "no placement lines\n", day_zero=False)).returncode == 0
    assert check(project(tmp_path / "b", None)).returncode == 0
