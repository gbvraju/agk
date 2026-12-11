"""Tests of brief #2451 (ADR-1021, amendment 325): a research record may cite the project's own
requirement files as an option's source.

REQ-055 AC1 (SPEC-0048 rule 6 as amended): beside `- Source: <URL> (accessed YYYY-MM-DD)` an option
counts as sourced with `- Source: <path> (read YYYY-MM-DD)` naming `docs/requirements.md` or a
`docs/discovery/<slug>.md` that exists; any other path, a missing file, a parent step, a Windows
separator or no date fails naming the rule and the record, never a value. A record whose sources
are all file sources holds `- Search: declined`; a mixed record needs no such line. A file source
is judged fresh by its read date, 180 days, when a design cites the record. REQ-079 (SPEC-0072
rule 8): the steward's no-search draft writes the playbook and lists the file sources in its
Proposed ADR. Fixtures in `tmp_path` only: invented data (`example.com`), no network.
"""

from __future__ import annotations

import datetime
import re
import shutil
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import tomllib
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = KIT_ROOT / "scripts" / "agk"
SCRIPT = SCRIPTS / "front_door.py"
sys.path.insert(0, str(SCRIPTS))

import front_door  # noqa: E402
import steward_owner  # noqa: E402

TODAY = "2026-11-08"
SLUG = "clinic-booking"
REL = f"docs/research/{SLUG}.md"
REQS = "docs/requirements.md"
DISC = f"docs/discovery/{SLUG}.md"
URL = "https://alpha.example.com/docs"
CRITERIA = (
    "capability fit",
    "cost",
    "licence",
    "data handling and residency",
    "maturity",
    "integration effort",
    "lock-in",
)
OUTSIDE = "is a file source outside the project's requirement files"
NO_SEARCH = "every source is a file source and the line `- Search: declined` is missing"
# The status `steward_owner.draft` writes on the project's own drafted ADR (never ADR-1021).
DRAFTED = "- Status: Proposed"


def days_before(days: int) -> str:
    return (datetime.date.fromisoformat(TODAY) - datetime.timedelta(days=days)).isoformat()


def record_text(
    sources: tuple[str, str] = (
        f"- Source: {REQS} (read 2026-10-01)",
        f"- Source: {DISC} (read 2026-10-01)",
    ),
    search: bool = True,
) -> str:
    lines = ["# Research: A booking web app for small clinics", ""]
    if search:
        lines += ["- Search: declined", ""]
    for name, source in zip(("Alpha", "Beta"), sources, strict=True):
        lines += [f"## Option: {name}", "", source, ""]
    lines += ["## Criteria", "", "| Criterion | Alpha | Beta |", "| --- | --- | --- |"]
    lines += [f"| {c} | invented | invented |" for c in CRITERIA]
    lines += ["", "## Recommendation", "", "Alpha, for its fit (proposal).", ""]
    return "\n".join(lines)


def write(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def project(tmp_path: Path) -> Path:
    """A personal-mode project with no work type and the kit's playbooks, as the draft needs."""
    root = tmp_path / "product"
    shutil.copytree(KIT_ROOT / "config" / "playbooks", root / "config" / "playbooks")
    shutil.copy(KIT_ROOT / "config" / "standards.toml", root / "config")
    toml = 'review_mode = "solo"\n\n[personal]\nlevel = "light"\nforge = "files"\n'
    write(root, "agk.toml", toml)
    write(root, "config/reviewers.yaml", "spec_approvers: [approver-example-1]\n")
    return root


def requirements(root: Path) -> None:
    write(root, REQS, "# Requirements\n\nREQ-001: invented clinics book a visit online.\n")
    write(root, DISC, "# Discovery: invented\n")


def run(root: Path, *args: str):
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(SCRIPT), *args, "--date", TODAY, "--root", str(root)],
        capture_output=True,
        text=True,
        cwd=root,
        check=False,
    )


def test_req055_ac1_a_record_of_file_sources_with_the_declined_search_passes(tmp_path):
    """REQ-055 AC1: both requirement files are accepted as an option's source (answer 1, 3)."""
    requirements(tmp_path)
    write(tmp_path, REL, record_text())
    proc = run(tmp_path, "check-research")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "ok front-door: check-research (1 records)" in proc.stdout


def test_req055_ac1_only_file_sources_without_the_declined_search_fail(tmp_path):
    """REQ-055 AC1: a search the person allowed is never skipped silently (answer 3)."""
    requirements(tmp_path)
    write(tmp_path, REL, record_text(search=False))
    proc = run(tmp_path, "check-research")
    assert proc.returncode == 1
    assert f"rule 6: {REL}: {NO_SEARCH}" in proc.stdout


def test_req055_ac1_a_record_mixing_both_forms_needs_no_search_line(tmp_path):
    """REQ-055 AC1: either form sources an option; a mixed record is allowed (answer 9)."""
    requirements(tmp_path)
    mixed = (f"- Source: {URL} (accessed 2026-10-01)", f"- Source: {REQS} (read 2026-10-01)")
    write(tmp_path, REL, record_text(sources=mixed, search=False))
    proc = run(tmp_path, "check-research")
    assert proc.returncode == 0, proc.stdout + proc.stderr


@pytest.mark.parametrize(
    "line",
    [
        "- Source: README.md (read 2026-10-01)",
        "- Source: docs/discovery/../../secrets.md (read 2026-10-01)",
        "- Source: docs\\requirements.md (read 2026-10-01)",
        f"- Source: {REQS}",
        f"- Source: {REQS} (read 2026-02-30)",
        f"- Source: {REQS} (accessed 2026-10-01)",
        "- Source: docs/discovery/no-such-slug.md (read 2026-10-01)",
        "- Source: /etc/requirements.md (read 2026-10-01)",
    ],
    ids=[
        "another-path",
        "parent-step",
        "windows-separator",
        "no-date",
        "impossible-date",
        "web-wording",
        "missing-file",
        "absolute",
    ],
)
def test_req055_ac1_each_bad_file_source_fails_naming_the_rule_and_the_record(tmp_path, line):
    """REQ-055 AC1: the refusal names the rule, the record and the line, never a value."""
    requirements(tmp_path)
    write(tmp_path, REL, record_text(sources=(f"- Source: {REQS} (read 2026-10-01)", line)))
    proc = run(tmp_path, "check-research")
    assert proc.returncode == 1, proc.stdout
    assert re.search(rf"rule 6: {re.escape(REL)}: line \d+ {re.escape(OUTSIDE)}", proc.stdout)
    assert "README" not in proc.stdout and "secrets" not in proc.stdout
    assert "no-such-slug" not in proc.stdout and "/etc" not in proc.stdout


def test_req055_ac1_a_renamed_requirements_file_fails_the_source(tmp_path):
    """REQ-055 AC1: the file must exist in the checkout (answer 9: read again after a rename)."""
    requirements(tmp_path)
    write(tmp_path, REL, record_text())
    (tmp_path / REQS).rename(tmp_path / "docs" / "requirements-old.md")
    proc = run(tmp_path, "check-research")
    assert proc.returncode == 1 and OUTSIDE in proc.stdout


@pytest.mark.parametrize("days,ok", [(180, True), (181, False)])
def test_req055_ac1_a_file_source_is_fresh_by_its_read_date_when_cited(tmp_path, days, ok):
    """REQ-055 AC1: the same 180-day rule from the read date when a design cites it (answer 2)."""
    requirements(tmp_path)
    old = f"- Source: {REQS} (read {days_before(days)})"
    write(tmp_path, REL, record_text(sources=(old, f"- Source: {DISC} (read 2026-10-01)")))
    proc = run(tmp_path, "check-research")
    assert proc.returncode == 0, proc.stdout  # no design cites it yet
    (tmp_path / "docs" / "design" / "prototype" / "v1").mkdir(parents=True)
    design = [f"# Architecture: x\n\nResearch: {REL}\n\n```text\nweb -> store\n```\n"]
    write(tmp_path, f"docs/design/architecture/{SLUG}.md", design[0])
    proc = run(tmp_path, "check-research")
    assert (proc.returncode == 0) is ok, proc.stdout
    if not ok:
        assert "180 days" in proc.stdout


def test_req055_ac1_the_spec_and_the_code_name_both_forms():
    """REQ-055 AC1: SPEC-0048 rule 6 names both forms; the two patterns read them (answer 10)."""
    spec = next((KIT_ROOT / "docs" / "specs").glob("0048-*.md")).read_text(encoding="utf-8")
    rule = next(ln for ln in spec.splitlines() if ln.startswith("6. **The research record"))
    assert "`- Source: <URL> (accessed YYYY-MM-DD)`" in rule
    assert "`- Source: <path> (read YYYY-MM-DD)`" in rule and "`- Search: declined`" in rule
    assert "amendment 325" in rule
    assert front_door.SOURCE.match(f"- Source: {URL} (accessed 2026-10-01)")
    assert front_door.FILE_SOURCE.match(f"- Source: {REQS} (read 2026-10-01)")
    assert front_door.FILE_SOURCE.match(f"- Source: {DISC} (read 2026-10-01)")
    assert not front_door.FILE_SOURCE.match(f"- Source: {URL} (read 2026-10-01)")


def test_req079_the_no_search_draft_writes_the_playbook_and_lists_the_file_sources(tmp_path):
    """REQ-079: SPEC-0072 rule 8, the draft from the requirements alone (answer 4)."""
    root = project(tmp_path)
    requirements(root)
    write(root, REL, record_text())
    write(root, "docs/adr/0001-adopt-agk.md", "# ADR-0001: Adopt\n")
    code, lines = steward_owner.draft(root, SLUG)
    assert code == 0, lines
    assert (root / "config" / "playbooks" / f"{SLUG}.toml").is_file()
    adr = (root / "docs" / "adr" / f"0002-the-project-s-work-type-{SLUG}.md").read_text("utf-8")
    assert DRAFTED in adr
    assert f"- Source: {REQS} (read 2026-10-01)" in adr and f"- Source: {DISC}" in adr
    assert "the project's requirements only (the person declined a web search)" in adr


def test_req079_a_draft_from_file_sources_without_the_declined_search_is_refused(tmp_path):
    """REQ-079: the draft reads the same rule 6 form, so no ADR is left behind (answer 3)."""
    root = project(tmp_path)
    requirements(root)
    write(root, REL, record_text(search=False))
    write(root, "docs/adr/0001-adopt-agk.md", "# ADR-0001: Adopt\n")
    code, lines = steward_owner.draft(root, SLUG)
    assert code == 2 and any(NO_SEARCH in ln for ln in lines)
    assert not (root / "config" / "playbooks" / f"{SLUG}.toml").exists()


def test_req055_adr_1021_records_the_answer_and_names_its_classes():
    """REQ-055: ADR-1021 is Proposed or Accepted and names the classes it changes (answer 6)."""
    adr = next((KIT_ROOT / "docs" / "adr").glob("1021-*.md")).read_text(encoding="utf-8")
    assert re.search(r"^- Status: (Proposed|Accepted)$", adr, re.MULTILINE)
    assert "Q-1601-2" in adr and "- Requirements: REQ-055, REQ-079" in adr
    for cls in ("`scripts/agk/`", "`tests/kit/`", "`agk.toml`"):
        assert cls in adr
    closed = (KIT_ROOT / "docs" / "runs" / "residuals.md").read_text(encoding="utf-8")
    assert any(ln.startswith("| docs/adr/0681-") and "ADR-1021" in ln for ln in closed.splitlines())


def test_req055_the_test_map_runs_this_test_for_both_scripts():
    """REQ-055: `agk.toml` maps this test to `front_door.py` and `steward_owner.py` (answer 11)."""
    data = tomllib.loads((KIT_ROOT / "agk.toml").read_text(encoding="utf-8"))
    mine = "tests/kit/test_research_file_source.py"
    for code in ("scripts/agk/front_door.py", "scripts/agk/steward_owner.py"):
        entries = [e for e in data["testing"]["map"] if e["code"] == code]
        assert any(mine in e["tests"] for e in entries), code
