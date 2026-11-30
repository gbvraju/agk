"""One rule text stands in one file (brief #2254 answer 8, ADR-0931; REQ-037).

Every file of `[rules] files` (`rules.py instruction_files`) is read; a numbered rule whose text has
more than 12 words and stands word for word in a second file, outside the pointer form (`<n>. Merged
into <file> <n>.`), fails naming both places, so no later change copies a rule into a second role
file. Files only; no network.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "agk"))

import rules  # noqa: E402

LONGER_THAN = 12


def copies(root: Path) -> list[str]:
    """Each numbered rule text (more than 12 words) found in two files, naming both places."""
    seen: dict[str, str] = {}
    found: list[str] = []
    for rel in rules.instruction_files(root):
        path = root / rel
        if not path.is_file():
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        for at, number, size in rules.rule_rows("\n".join(lines)):
            if number is None or rules.POINTER.match(lines[at - 1]):
                continue
            block = " ".join(lines[at - 1 : at - 1 + size]).split()[1:]
            if len(block) <= LONGER_THAN:
                continue
            text = " ".join(block)
            place = f"{rel}:{at}"
            first = seen.setdefault(text, place)
            if first != place and first.split(":")[0] != rel:
                found.append(f"{place} copies {first}; keep it once and point at it")
    return found


def write(root: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")


RULE = "1. A reviewer reads the head, the diff and every rule of the spec, one by one, in order.\n"


def test_req037_no_rule_text_stands_in_two_instruction_files():
    """REQ-037: answer 8 (the kit's own instruction files carry each rule once)."""
    assert copies(ROOT) == []


def test_req037_a_copied_rule_fails_naming_both_places(tmp_path):
    """REQ-037: answer 8 (a copy in a second file names both files and lines)."""
    write(
        tmp_path,
        {
            ".claude/agents/one.md": "# One\n\n" + RULE,
            ".claude/agents/two.md": "# Two\n\n" + RULE,
        },
    )
    assert copies(tmp_path) == [
        ".claude/agents/two.md:3 copies .claude/agents/one.md:3; keep it once and point at it"
    ]


def test_req037_the_pointer_form_and_a_short_rule_are_not_copies(tmp_path):
    """REQ-037: answer 8 (a pointer keeps the number; 12 words or fewer are not compared)."""
    short = "2. Dates come from the clock of the machine, always.\n"
    write(
        tmp_path,
        {
            ".claude/agents/one.md": "# One\n\n" + RULE + short,
            ".claude/agents/two.md": "# Two\n\n1. Merged into .claude/agents/one.md 1.\n" + short,
        },
    )
    assert copies(tmp_path) == []


def test_req037_the_files_setting_chooses_what_is_compared(tmp_path):
    """REQ-037: answer 6 (`[rules] files` decides the files; one outside it is not read)."""
    write(
        tmp_path,
        {
            "agk.toml": '[rules]\nfiles = [".claude/agents/one.md"]\n',
            ".claude/agents/one.md": "# One\n\n" + RULE,
            ".claude/agents/two.md": "# Two\n\n" + RULE,
        },
    )
    assert copies(tmp_path) == []
