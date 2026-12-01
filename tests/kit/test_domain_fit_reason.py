"""Kit tests: each stack option gives its domain fit in words (brief #2264, ADR-0934).

REQ-081: the `Domain fit:` line after each option carries ` because <reason>`, with or without a
domain pack. `stack-write` leaves the slot after every option; `stack-check` warns on a Proposed
record's bare `meets` or missing line (without packs), holds an Accepted record, refuses
`cannot meet:` without packs and a reason outside 20 to 300 characters. Invented trees under a
temporary root (example.com); local git only, no network.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from test_stack_choice import (  # noqa: E402 - the shared builders of the stack tests
    KIT_ROOT,
    OPTION_A,
    OPTION_B,
    PACK,
    PACKS,
    STACK,
    engines,
    project,
    record,
    start,
)

REASON = "keeps each order for five years in one database at example.com"
NEEDS = "a class of 30 people, one writer and a waiting list fit one small server"
RULE = "SPEC-0074 rule 8"


def fit(body: str) -> str:
    return f"     Domain fit: {body}\n"


def check(tmp: Path, options: str, packs: bool = True, status: str = "Proposed"):
    root = project(tmp, None, PACKS if packs else "")
    if packs:
        (root / "config" / "domains").mkdir()
        (root / "config" / "domains" / "zz-shop.toml").write_text(PACK, encoding="utf-8")
    chosen = "none yet" if status == "Proposed" else "Option B — kept on the person's yes."
    (root / STACK).write_text(record(options, status, chosen), encoding="utf-8")
    proc = engines(root, "stack-check")
    lines = proc.stdout.splitlines()
    fails = [ln for ln in lines if ln.startswith("FAIL")]
    warns = [ln for ln in lines if ln.startswith("warn engines:")]
    return proc.returncode, fails, warns


# --- with packs -----------------------------------------------------------------------------------


def test_req_081_with_packs_meets_because_passes_without_a_warning(tmp_path):
    options = OPTION_A + fit(f"meets because {REASON}")
    options += OPTION_B + fit(f"cannot meet: zz-shop.orders-kept because {NEEDS}")
    assert check(tmp_path, options) == (0, [], [])


def test_req_081_with_packs_a_bare_meets_on_proposed_warns_and_passes(tmp_path):
    options = OPTION_A + fit("meets") + OPTION_B + fit(f"meets because {REASON}")
    rc, fails, warns = check(tmp_path, options)
    assert (rc, fails) == (0, [])
    assert warns == [f"warn engines: {RULE}: option A gives no reason"]


def test_req_081_with_packs_an_unknown_id_before_because_fails_as_today(tmp_path):
    options = OPTION_A + fit(f"meets because {REASON}")
    options += OPTION_B + fit(f"cannot meet: zz-shop.nothing-here because {NEEDS}")
    rc, fails, _ = check(tmp_path, options)
    assert rc == 1
    unknown = "names an unknown domain constraint (id: zz-shop.nothing-here)"
    assert fails == [f"FAIL engines: {RULE}: option B {unknown}"]


def test_req_081_with_packs_an_accepted_bare_meets_is_held(tmp_path):
    options = OPTION_A + fit("meets") + OPTION_B + fit("meets")
    assert check(tmp_path, options, status="Accepted") == (0, [], [])


# --- without packs --------------------------------------------------------------------------------


def test_req_081_without_packs_stack_write_leaves_the_slot_after_every_option(tmp_path):
    root = project(tmp_path, None, "")
    start(root)
    proc = engines(root, "stack-write", "--ref", "main", "--date", "2026-12-01")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    (path,) = (root / "docs" / "adr").glob("*-stack-options.md")
    lines = path.read_text(encoding="utf-8").splitlines()
    slots = [i for i, ln in enumerate(lines) if ln == "     Domain fit: TODO(architect)"]
    options = [i for i, ln in enumerate(lines) if ln.lstrip().startswith("- Option ")]
    assert slots and [i - 1 for i in slots] == options


def test_req_081_without_packs_meets_because_passes(tmp_path):
    options = OPTION_A + fit(f"meets because {NEEDS}") + OPTION_B + fit(f"meets because {NEEDS}")
    assert check(tmp_path, options, packs=False) == (0, [], [])


def test_req_081_without_packs_a_missing_line_on_proposed_warns_and_passes(tmp_path):
    options = OPTION_A + fit(f"meets because {NEEDS}") + OPTION_B
    rc, fails, warns = check(tmp_path, options, packs=False)
    assert (rc, fails) == (0, [])
    assert warns == [f"warn engines: {RULE}: option B has no Domain fit line"]


def test_req_081_without_packs_an_accepted_record_is_held(tmp_path):
    assert check(tmp_path, OPTION_A + OPTION_B, packs=False, status="Accepted") == (0, [], [])


def test_req_081_without_packs_cannot_meet_fails_naming_the_rule(tmp_path):
    options = OPTION_A + fit(f"meets because {NEEDS}")
    options += OPTION_B + fit(f"cannot meet: zz-shop.orders-kept because {NEEDS}")
    rc, fails, _ = check(tmp_path, options, packs=False)
    assert rc == 1
    assert fails == [
        f"FAIL engines: {RULE}: option B names a constraint with no domain pack set"
        " (setting: domain.packs)"
    ]


# --- the reason's length, with or without packs ---------------------------------------------------


@pytest.mark.parametrize("packs", [True, False])
@pytest.mark.parametrize("reason", ["too short", "x" * 301])
def test_req_081_a_reason_under_20_or_over_300_characters_fails(tmp_path, packs, reason):
    options = OPTION_A + fit(f"meets because {reason}") + OPTION_B + fit(f"meets because {NEEDS}")
    rc, fails, _ = check(tmp_path, options, packs=packs)
    assert rc == 1
    assert fails == [f"FAIL engines: {RULE}: option A gives a reason outside 20 to 300 characters"]


def test_req_081_the_split_takes_the_first_because_after_the_ids(tmp_path):
    reason = "orders because of the law are kept elsewhere at example.com"
    options = OPTION_A + fit(f"meets because {REASON}")
    options += OPTION_B + fit(f"cannot meet: zz-shop.orders-kept because {reason}")
    assert check(tmp_path, options) == (0, [], [])


# --- the skill and the one form -------------------------------------------------------------------


def test_req_081_the_skill_names_the_reasoned_form_for_every_project():
    text = (KIT_ROOT / "skills" / "stack" / "SKILL.md").read_text(encoding="utf-8")
    flat = re.sub(r"\n\s*", " ", text)  # joins wrapped lines, keeps inline spaces
    assert "`  Domain fit: meets because <reason>`" in flat
    assert "`  Domain fit: cannot meet: <pack>.<constraint>, ... because <reason>`" in flat
    assert "With or without `[domain] packs`" in flat
    assert "`  Domain fit: meets` or" not in flat
