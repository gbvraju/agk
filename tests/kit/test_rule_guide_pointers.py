"""REQ-037: brief #2318 (ADR-0957), grounding batch 1.

Session rules 10, 18 and 32 and the conductor's no-edit line keep every must and send their
command forms and lists to one installed guide, `docs/guides/session-forms.md`. Each shortened
rule ends with a pointer that names the guide and a section, the section exists, the guide is
installed with the kit (verbatim and snapshot), the conductor's command list is in the guide word
for word and each command on it is one the conductor guard names, and the rules held word for
word stay unchanged.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GUIDE = "docs/guides/session-forms.md"
POINTER = re.compile(r"`docs/guides/session-forms\.md`, ([A-Z][a-z]+(?: [a-z]+)*)")

# Rule 33 (a safety rule) and two sentences of rule 18 (ADR-0243's merged text, REQ-050) stay
# as they are.
RULE_33_START = (
    "33. A session runs `git fetch origin <default branch>` and then `python3 "
    "scripts/agk/doctor.py --paused --ref origin/<default branch>` before anything "
    "else, and again on every wake,"
)
RULE_18_FIRST = (
    "18. A session finds its next item with `python3 scripts/agk/session.py next "
    "--session ID`, which only shows the brief it would take, posts nothing and prints "
    "the command that takes it; a builder takes a brief only with `python3 "
    "scripts/agk/session.py claim --session ID --brief N`, which posts one comment and "
    "adds the label `agk:taken`, and nothing else, or with `next --session ID --take`, "
    "which chooses and takes in one step."
)
RULE_18_BUILD = (
    "When its pull request merges, a builder whose brief still has a build left, with "
    "that build's `Depends-on` merged, runs `python3 scripts/agk/session.py claim "
    "--session ID --brief N --build X`, which posts `taken: <id> <date> build (<x>)` "
    "and adds the label `agk:taken`, and refuses a build that a live take holds, and "
    "starts it from a fresh default branch with `Brief: #n` in the new body."
)

# The conductor's command list as the no-edit line carried it before brief #2318, word for word.
CONDUCTOR_COMMANDS = (
    "a read",
    "the two queue commands",
    "`session.py plan --json`",
    "`session.py plan --what-if`",
    "the re-plan's `launch.py prompts`",
    "`session.py tell`",
    "`session.py tidy --apply`",
    "`route.py --all` in local mode",
    "`evidence.py check`",
    "`conductor.py reprove`",
    "the one comment POST",
    "brief creation",
    "the bounded run",
)


def session_rules() -> str:
    return (ROOT / "config" / "session-rules.md").read_text(encoding="utf-8")


def rule(number: int) -> str:
    return next(line for line in session_rules().splitlines() if line.startswith(f"{number}. "))


def no_edit_line() -> str:
    agent = (ROOT / ".claude" / "agents" / "conductor.md").read_text(encoding="utf-8")
    return next(line for line in agent.splitlines() if line.startswith("- Edit a file"))


def guide_sections() -> dict[str, str]:
    """The `## ` sections of the guide, name to text."""
    sections: dict[str, str] = {}
    name = None
    for line in (ROOT / GUIDE).read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            name = line[3:].strip()
            sections[name] = ""
        elif name is not None:
            sections[name] += line + "\n"
    return sections


def pointers(text: str) -> list[str]:
    return POINTER.findall(text)


def test_each_shortened_rule_points_at_a_section_of_the_guide():
    sections = guide_sections()
    for name, text, section in (
        ("rule 10", rule(10), "Watch"),
        ("rule 18", rule(18), "Taking work"),
        ("rule 32", rule(32), "Messages"),
        ("conductor no-edit", no_edit_line(), "Conductor commands"),
    ):
        found = pointers(text)
        assert found == [section], (name, found)
        assert section in sections and sections[section].strip(), (name, section)


def test_every_pointer_in_the_rules_names_a_section_that_exists():
    sections = guide_sections()
    for text in (session_rules(), no_edit_line()):
        for section in pointers(text):
            assert section in sections, section


def test_the_guide_is_installed_with_the_kit():
    manifest = json.loads((ROOT / "kit" / "manifest.json").read_text(encoding="utf-8"))
    assert GUIDE in manifest["verbatim"]
    assert GUIDE in manifest["snapshot"]
    gitattributes = (ROOT / "kit" / "templates" / "gitattributes").read_text(encoding="utf-8")
    assert f"{GUIDE} text eol=lf" in gitattributes.splitlines()


def test_the_conductor_commands_section_holds_the_list_and_the_guard_admits_each():
    section = " ".join(guide_sections()["Conductor commands"].split())
    guard = (ROOT / ".claude" / "hooks" / "conductor_guard.py").read_text(encoding="utf-8")
    for phrase in CONDUCTOR_COMMANDS:
        assert phrase in section, phrase
    for command in re.findall(r"`([a-z_]+\.py [a-z-]+(?: --[a-z-]+)?)", section):
        script, rest = command.split(" ", 1)
        assert script in guard and rest in guard, command
    assert "`evidence.py check`" not in no_edit_line()


def test_the_moved_forms_are_in_the_guide_and_not_in_the_rules():
    sections = guide_sections()
    taking = " ".join(sections["Taking work"].split())
    messages = " ".join(sections["Messages"].split())
    watch = " ".join(sections["Watch"].split())
    assert "`Request: <id> finished #<brief>` or `Request: <id> new`" in taking
    assert "session.py watch --assign ID --until-event" in taking
    assert "oldest first, or `no message`" in messages
    assert "`session.py summary` refuses a summary missing a fixed section" in watch
    assert "an `agk:` label change" in watch
    assert "session.py watch --assign ID --until-event" not in rule(18)
    assert "oldest first" not in rule(32)
    assert "an `agk:` label change" not in rule(10)


def test_the_rules_held_word_for_word_are_unchanged():
    assert rule(33).startswith(RULE_33_START)
    assert pointers(rule(33)) == []
    assert rule(18).startswith(RULE_18_FIRST)
    assert RULE_18_BUILD in rule(18)
