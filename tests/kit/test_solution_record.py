"""Tests of the solution record (SPEC-0072 rule 8 by amendment 304; REQ-079; brief #2366, ADR-0981).

Before the foundation brief, one record, `docs/solution.md`, maps the product's shape, its
capabilities, its domain and its stack, and each critical grill answer, to a shipped part or to a
sourced recommendation with options. `solution.py draft` writes it from the grill's answers and
`agk.toml`; `solution.py check` fails a missing record, a critical answer with no row, an unknown
part and a gap with no source or no options, naming the rule and the section, never a value. The
invented voice-notes product: a mobile app that records voice and summarises it, for field
service. Fixtures in `tmp_path` only: invented data, no network.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import check_playbooks
import pytest
import solution
import steward
import steward_owner
from test_steward_memory import GitHub

KIT_ROOT = Path(__file__).resolve().parents[2]
BASE_TOML = 'mode = "init"\nversion = "9.9.9"\ninstalled = "2020-01-02"\ndefault_branch = "main"\n'
VOICE_NOTES = (
    '[delivery]\nwork_type = "mobile"\nmodules = ["voice-agent", "ai-feature"]\n'
    '\n[domain]\npacks = ["field-service"]\n'
)
CRITICAL = ("problem", "ai-offline", "ai-data-leaves", "offline-work")
SOURCE = "https://example.com/speech-on-device (accessed 2026-12-08)"


def project(root: Path, toml: str = VOICE_NOTES, review: str = "team") -> Path:
    """A project with the shipped playbooks and domain packs, and the voice-notes grill."""
    root.mkdir(parents=True, exist_ok=True)
    for folder in ("config/playbooks", "config/domains"):
        shutil.copytree(KIT_ROOT / folder, root / folder)
    shutil.copy(KIT_ROOT / "config/playbook-roles.toml", root / "config/playbook-roles.toml")
    text = BASE_TOML + f'review_mode = "{review}"\n\n' + toml
    (root / "agk.toml").write_text(text, encoding="utf-8")
    rows = [{"id": i, "status": "stated", "claim": "invented answer"} for i in CRITICAL]
    rows.append({"id": "job", "status": "stated", "claim": "invented, not critical"})
    (root / "docs").mkdir(exist_ok=True)
    (root / "docs/grill.json").write_text(json.dumps({"grill": rows}), encoding="utf-8")
    return root


def foundation(root: Path) -> None:
    """A planned foundation brief file (SPEC-0072 rule 4)."""
    folder = root / "docs/plan/briefs/M1"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "B1.md").write_text("# B1 foundation\n\nKind: foundation\n", encoding="utf-8")


def drafted(root: Path, *gaps: str) -> str:
    code, lines = solution.draft(root, "docs/grill.json", list(gaps))
    assert code == 0, lines
    return (root / solution.RECORD).read_text(encoding="utf-8")


def rewrite(root: Path, old: str, new: str) -> None:
    path = root / solution.RECORD
    text = path.read_text(encoding="utf-8")
    assert old in text, text
    path.write_text(text.replace(old, new), encoding="utf-8")


def test_the_draft_names_shape_capabilities_domain_stack_and_needs(tmp_path):
    """Answers 1 and 8: the voice-notes grill end to end, every critical answer covered."""
    root = project(tmp_path)
    text = drafted(root)
    for section in solution.SECTIONS:
        assert f"## {section}" in text
    assert "- Work type: mobile" in text
    assert "- voice-agent" in text and "- ai-feature" in text
    assert "- field-service" in text
    assert "- not chosen yet" in text
    assert "- ai-offline: shipped ai-feature" in text
    assert "- offline-work: domain field-service" in text
    assert "- problem: shipped default" in text
    assert "- job:" not in text  # not critical: no row
    assert solution.findings(root) == []


def test_a_critical_answer_with_no_row_fails_naming_the_section(tmp_path):
    """Answer 3: the row is gone; the line names the rule and the section, never the id."""
    root = project(tmp_path)
    drafted(root)
    rewrite(root, "- ai-offline: shipped ai-feature\n", "")
    found = solution.findings(root)
    assert found == [
        "rule 8: docs/solution.md: 1 critical grill answers have no row (section: Needs)"
    ]
    assert "ai-offline" not in found[0]


@pytest.mark.parametrize("part", ["shipped not-a-playbook", "pack not-in-use", "domain payments"])
def test_a_part_not_shipped_installed_or_declared_fails(tmp_path, part):
    """Answer 3: `shipped` a playbook on disk, `pack` one of `[packs] use`, `domain` one of
    `[domain] packs`; `payments` ships but is not declared."""
    root = project(tmp_path)
    drafted(root)
    rewrite(root, "- ai-offline: shipped ai-feature", f"- ai-offline: {part}")
    found = solution.findings(root)
    assert found == [
        "rule 8: docs/solution.md: a part is not shipped, installed or declared (section: Needs)"
    ]
    assert part.split()[1] not in found[0]


def test_a_gap_needs_two_options_and_a_dated_source(tmp_path):
    """Answer 2: the drafted gap holds placeholders and fails; filled, it passes."""
    root = project(tmp_path)
    text = drafted(root, "ai-offline")
    assert "- ai-offline: gap" in text and "(verify)" in text
    assert solution.findings(root) == [
        "rule 8: docs/solution.md: a gap has fewer than two options (section: Needs)",
        "rule 8: docs/solution.md: a gap has no source line with an access date (section: Needs)",
    ]
    rewrite(
        root,
        f"Options: {solution.TODO}",
        "Options: A on-device speech model; B cloud speech service",
    )
    rewrite(root, f"Source: {solution.TODO}", f"Source: {SOURCE}")
    assert solution.findings(root) == []


def test_a_missing_record_fails_only_while_the_foundation_is_pending(tmp_path):
    """Answer 3: no work type, nothing; a work type alone, nothing; a planned foundation brief and
    no record fails; the foundation's architecture record ends the wait (Q-2366-1)."""
    plain = project(tmp_path / "a", toml="")
    foundation(plain)
    assert solution.findings(plain) == []
    root = project(tmp_path / "b")
    assert solution.findings(root) == []
    foundation(root)
    assert solution.findings(root) == [
        "rule 8: docs/solution.md: the solution record is missing (section: Shape)"
    ]
    (root / "docs/architecture.md").write_text("# Architecture\n", encoding="utf-8")
    assert solution.findings(root) == []


def test_a_grill_with_no_critical_answer_holds_shape_and_stack_and_passes(tmp_path):
    """Answer 7: the record holds shape and stack only."""
    root = project(tmp_path, toml='[delivery]\nwork_type = "mobile"\n')
    (root / "docs/grill.json").write_text(json.dumps({"grill": []}), encoding="utf-8")
    text = drafted(root)
    assert "- Work type: mobile" in text and "- not chosen yet" in text
    assert solution.findings(root) == []


def test_the_playbooks_step_runs_the_check(tmp_path):
    """Answer 3: `check_playbooks.findings` adds the record's lines beside the domain check."""
    root = project(tmp_path)
    foundation(root)
    assert solution.MISSING in check_playbooks.findings(root, domains=True)


def test_the_solo_screen_adds_two_plain_lines(tmp_path):
    """Answer 4: solo mode adds at most two lines of 100 characters or fewer."""
    root = project(tmp_path, review="solo")
    drafted(root, "ai-offline", "offline-work")
    plain = project(tmp_path / "plain", review="solo")
    code, lines = steward_owner.standard_screen(root, None)
    _, before = steward_owner.standard_screen(plain, None)
    assert code == 0
    added = [x for x in lines if x not in before]
    assert len(added) == 2, added
    assert all(len(x) <= 100 for x in added)
    assert added[0].startswith("Your product is a mobile")
    assert added[1] == "2 needs have no ready part; my recommendation is in the record."
    assert lines[-1] == steward_owner.YES_ASK


def test_the_team_screen_shows_the_record_sections(tmp_path):
    """Answer 4: team mode lists the record's sections before the one yes."""
    root = project(tmp_path)
    drafted(root)
    _, lines = steward_owner.standard_screen(root, None)
    assert "Solution shape: Work type: mobile" in lines
    assert "Solution need: ai-offline: shipped ai-feature" in lines
    assert lines[-1] == steward_owner.YES_ASK


def test_the_draft_refuses_to_overwrite_a_record(tmp_path):
    """Decision: the steward's filled gaps are never lost to a second draft without --replace."""
    root = project(tmp_path)
    drafted(root)
    code, lines = solution.draft(root, "docs/grill.json", [])
    assert code == 1 and lines == [solution.EXISTS]
    assert (
        solution.main(["draft", "--answers", "docs/grill.json", "--root", str(root), "--replace"])
        == 0
    )


def test_the_form_ships_with_every_section_and_placeholder():
    """Answer 6: `config/forms/solution.md` is the installed form the draft fills."""
    text = (KIT_ROOT / "config/forms/solution.md").read_text(encoding="utf-8")
    assert solution.FORM_REL == "config/forms/solution.md"
    for section in solution.SECTIONS:
        assert f"## {section}\n\n{{{section.lower()}}}" in text
    assert "Grill: {grill}" in text and "Critical: {critical}" in text


def test_the_check_needs_no_answers_file_in_the_checkout(tmp_path):
    """Fix list on 6f1dd09f item 1: the grill keeps its answers outside the repository, so the
    record carries its critical ids; a CI checkout without the file passes, and a row removed there
    still fails."""
    root = project(tmp_path / "p")
    outside = tmp_path / "grill-answers.json"
    shutil.move(root / "docs/grill.json", outside)
    code, lines = solution.draft(root, str(outside), [])
    assert code == 0, lines
    text = (root / solution.RECORD).read_text(encoding="utf-8")
    assert "Critical: problem, ai-offline, ai-data-leaves, offline-work" in text
    outside.unlink()  # the fresh checkout: no answers file anywhere
    assert solution.findings(root) == []
    rewrite(root, "- offline-work: domain field-service\n", "")
    assert solution.findings(root) == [
        "rule 8: docs/solution.md: 1 critical grill answers have no row (section: Needs)"
    ]


def test_a_grill_path_outside_the_project_is_never_read(tmp_path):
    """Fix list on 6f1dd09f item 1 (lens: security): an absolute `Grill:` path adds nothing."""
    root = project(tmp_path / "p")
    drafted(root)
    outside = tmp_path / "other.json"
    outside.write_text(json.dumps({"grill": [{"id": "who-hurts", "status": "stated"}]}))
    rewrite(root, "Grill: docs/grill.json", f"Grill: {outside}")
    assert solution.findings(root) == []


def test_the_critical_line_is_required_and_checked_against_the_playbook(tmp_path):
    """Fix list on 6f1dd09f item 1: the line is the record's own; an id that is not a critical
    grill item of the composed playbook fails, naming the section, never the id."""
    root = project(tmp_path)
    drafted(root)
    rewrite(root, "Critical: problem,", "Critical: not-an-item, problem,")
    found = solution.findings(root)
    assert solution.NOT_CRITICAL in found and not any("not-an-item" in x for x in found)
    rewrite(root, "Critical: not-an-item, problem,", "Critical: problem,")
    text = (root / solution.RECORD).read_text(encoding="utf-8")
    line = next(x for x in text.splitlines() if x.startswith("Critical: "))
    rewrite(root, line + "\n", "")
    assert solution.findings(root) == [solution.NO_CRITICAL]


def test_a_record_edited_after_the_yes_asks_the_yes_again(tmp_path):
    """Answer 7: the yes carries the record's digest; unchanged, it holds; edited, the screen asks
    again (`confirmed` is false) and the check still passes."""
    root = project(tmp_path / "p", review="solo")
    with (root / "agk.toml").open("a", encoding="utf-8") as fh:
        fh.write('\n[personal]\nlevel = "light"\nforge = "files"\n')
    drafted(root)
    words = tmp_path / "said.txt"
    words.write_text("Yes", encoding="utf-8")
    code, lines = steward_owner.confirm(root, words, "2026-12-08T10:00Z", None, GitHub())
    assert code == 0, lines
    bodies = [e["body"] for e in steward.personal_entries(root)]
    assert any(b.endswith(f"(solution {solution.digest(root)})") for b in bodies)
    assert steward_owner.confirmed(root)
    rewrite(
        root, "- ai-offline: shipped ai-feature", "- ai-offline: shipped ai-feature, shipped mobile"
    )
    assert solution.findings(root) == []
    assert not steward_owner.confirmed(root)
    rewrite(
        root, "- ai-offline: shipped ai-feature, shipped mobile", "- ai-offline: shipped ai-feature"
    )
    assert steward_owner.confirmed(root)  # the record the person said yes to


def stack_record(root: Path, number: str, status: str = "Accepted") -> None:
    """An invented stack record (`docs/adr/<n>-stack-options.md`)."""
    folder = root / "docs/adr"
    folder.mkdir(parents=True, exist_ok=True)
    text = f"# ADR-{number}: Stack options\n\n- Status: {status}\n- Date: 2026-12-08\n"
    (folder / f"{number}-stack-options.md").write_text(text, encoding="utf-8")


def refresh(root: Path) -> int:
    return solution.main(["refresh", "--root", str(root)])


def test_a_stack_line_behind_the_accepted_record_fails_until_the_refresh(tmp_path):
    """REQ-079: brief #2665 answers 1 and 5: the record drafted before the choice fails once a
    stack record is Accepted, naming the rule and the section, never the number; `refresh`
    rewrites `## Stack` alone."""
    root = project(tmp_path)
    before = drafted(root)
    stack_record(root, "0002")
    found = solution.findings(root)
    assert len(found) == 1, found
    assert found[0].startswith("rule 8: docs/solution.md: ") and "(section: Stack)" in found[0]
    assert "0002" not in found[0]
    assert found[0] in check_playbooks.findings(root, domains=True)
    assert refresh(root) == 0
    after = (root / solution.RECORD).read_text(encoding="utf-8")
    assert after == before.replace("- not chosen yet", "- ADR-0002")
    assert solution.findings(root) == []


def test_no_accepted_stack_record_leaves_not_chosen_yet_right(tmp_path):
    """REQ-079: brief #2665 answer 2: no stack record, or a Proposed one, passes and refreshes to
    the same bytes."""
    root = project(tmp_path)
    before = drafted(root)
    assert solution.findings(root) == []
    stack_record(root, "0002", "Proposed")
    assert solution.findings(root) == []
    assert refresh(root) == 0
    assert (root / solution.RECORD).read_text(encoding="utf-8") == before


def test_a_second_refresh_leaves_the_digest(tmp_path):
    """REQ-079: brief #2665 answer 2: a refresh that changes the record changes the digest the yes
    carries; one that changes nothing leaves it, and a hand-written note beside the right number."""
    root = project(tmp_path)
    drafted(root)
    drafted_digest = solution.digest(root)
    stack_record(root, "0002")
    assert refresh(root) == 0
    first = solution.digest(root)
    assert first != drafted_digest
    assert refresh(root) == 0
    assert solution.digest(root) == first
    rewrite(root, "- ADR-0002", "- ADR-0002: one web application")
    noted = solution.digest(root)
    assert solution.findings(root) == []
    assert refresh(root) == 0
    assert solution.digest(root) == noted


def test_the_newest_accepted_stack_record_is_the_one_named(tmp_path):
    """REQ-079: brief #2665 answer 2: of two Accepted records the highest number counts, in the
    draft, the check and the refresh; a superseded one never does."""
    root = project(tmp_path)
    stack_record(root, "0002")
    assert "- ADR-0002" in drafted(root)
    stack_record(root, "0007")
    stack_record(root, "0009", "Superseded by ADR-0010")
    assert solution.findings(root) == [solution.STALE_STACK]
    assert refresh(root) == 0
    text = (root / solution.RECORD).read_text(encoding="utf-8")
    assert "## Stack\n\n- ADR-0007\n\n## Needs" in text
    assert solution.findings(root) == []


def test_a_refresh_keeps_line_ends_and_writes_nothing_without_a_record(tmp_path, capsys):
    """REQ-079: brief #2665 answer 2: no record, nothing is written; a record with CRLF line ends
    keeps them; a record with no `## Stack` section is refused and left as it is."""
    root = project(tmp_path)
    stack_record(root, "0002")
    assert refresh(root) == 0
    assert not (root / solution.RECORD).exists()
    drafted(root)
    path = root / solution.RECORD
    crlf = path.read_bytes().replace(b"- ADR-0002", b"- not chosen yet").replace(b"\n", b"\r\n")
    path.write_bytes(crlf)
    assert refresh(root) == 0
    assert path.read_bytes() == crlf.replace(b"- not chosen yet", b"- ADR-0002")
    path.write_bytes(path.read_bytes().replace(b"## Stack\r\n", b""))
    left = path.read_bytes()
    capsys.readouterr()
    assert refresh(root) == 1
    assert "(section: Stack)" in capsys.readouterr().out
    assert path.read_bytes() == left


def test_the_stack_skill_refreshes_the_record_after_the_acceptance():
    """REQ-079: brief #2665 answer 1: the skill runs `refresh` after `stack-accept`, in the
    accepting change."""
    text = (KIT_ROOT / "skills/stack/SKILL.md").read_text(encoding="utf-8")
    assert 'solution.py" refresh' in text
    assert text.index("stack-accept --option") < text.index('solution.py" refresh')
