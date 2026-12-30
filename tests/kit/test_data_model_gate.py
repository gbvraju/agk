"""Tests of the `data-model` step and the plan's hold (SPEC-0075 rules 7, 10, 11 and 16; REQ-082
AC3; brief #2681, ADR-1088).

`gates/data_model.py` checks `docs/data-model.md` against its five sections, `docs/domain/` and the
person's yes, which carries the digest of `## Business view`; `check_plan.data_model_problems` holds
a stored-data brief until the physical model exists. Each failure is one of the module's closed
lines, `<rule>: ... (path class: ...)`, never an entity, a field or a value. Fixtures in `tmp_path`
only: invented data (`example.com`), no network, no model.
"""

from __future__ import annotations

import re
import subprocess  # nosec B404 - the digest command runs alone, a fixed argument list
import sys
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))

import check_plan  # noqa: E402
import run_gates  # noqa: E402
from gates import data_model  # noqa: E402

MODEL = "docs/data-model.md"
RECORD = "docs/architecture.md"
SCRIPT = KIT_ROOT / "scripts" / "agk" / "gates" / "data_model.py"
HEADINGS = ["Business view", "Logical model", "Physical model", "Main queries", "Lifecycle"]
YES = "Approved by the person:"
CLASSES = r"(docs/data-model\.md|docs/domain/)"
FAILURE = re.compile(rf"^SPEC-0075 rule 7: [^()]+ \(path class: {CLASSES}\)$")

ENTITIES = """# Entities

## Zzstudio

A place that takes bookings at example.com.

## Zzbooking

A time a person holds.

- relates to Zzstudio: many to one, a place takes bookings
"""
RULES = """# Rules

- BR-1: a zzstudio takes no two zzbookings at once; source: interview, notes; owner: lead; confirmed
- BR-2: a zzbooking is paid within a day; source: interview, notes; owner: lead; confirmed
- BR-3: the staff speak plainly; source: interview, notes; owner: lead; confirmed
"""
DATA = "# Data\n\n- zzstudio name: public\n- zzbooking email: personal\n"
ARCHITECTURE = """# Architecture

## Data stores

- zz-main: the zzbookings, for 12 months

## Quality scenarios

- reliability: a zzstore stops -> it is back (within 60 minutes)
"""
STORE = """### zz-main

| Table | Column | Type | Null | Default | Constraint |
|---|---|---|---|---|---|
| zzstudio | `id` | `uuid` | no | generated | primary key (engineering) |
| zzbooking | `id` | `uuid` | no | generated | primary key (engineering) |
| zzbooking | `studio_id` | `uuid` | no | none | foreign key to zzstudio, delete refused (BR-1) |
| zzbooking | `email` | `text` | no | none | none |

| Index | Columns | Serves |
|---|---|---|
| `zzbooking_start` | `studio_id` | Q-1 |
| `zzbooking_restore` | `id` | reliability |
"""
BODY = f"""# Data model

## Business view

| Entity | Keys | Personal data | Kept for | Who may see it |
|---|---|---|---|---|
| Zzstudio | `id` | public | while listed | everyone |
| Zzbooking | `id` | personal | 12 months | staff |

{YES} @YES@

## Logical model

```mermaid
erDiagram
    Zzbooking }}o--|| Zzstudio : "BR-1"
```

## Physical model

{STORE}
## Main queries

| Query | What it does | Expected volume | Served by |
|---|---|---|---|
| Q-1 | the zzbookings of one day | 200 in the busiest hour | `zzbooking_start` |

## Lifecycle

- Deletion and retention, `personal`: anonymised after 12 months.
- Deletion and retention, `public`: deleted when no longer listed.
"""


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def settings(root: Path, model: str | None = "required", work_type: str | None = "web-app") -> None:
    """A clean-layout project whose plugin is the kit itself."""
    text = 'mode = "init"\n\n[kit]\nlayout = "plugin"\n'
    text += f'\n[delivery]\nwork_type = "{work_type}"\n' if work_type else ""
    text += f'\n[data]\nmodel = "{model}"\n' if model else ""
    write(root, "agk.toml", text)


def stack(root: Path, parts: str = "Python 3.12.7 PSF-2.0, PostgreSQL 17.2 PostgreSQL") -> None:
    write(
        root,
        "docs/adr/0003-stack-options.md",
        "# ADR-0003: Stack options\n\n- Status: Accepted\n\n1. **Options**:\n"
        f"   - Option A — web. Parts: {parts}. Why: invented.\n3. **Chosen**: Option A\n",
    )


def signed(root: Path, body: str = BODY) -> None:
    """The record with the person's yes pinned to its business view, as the steward writes it."""
    write(root, MODEL, body)
    write(root, MODEL, body.replace("@YES@", f'2026-12-29, "yes" (digest: {digest(root)})'))


def digest(root: Path) -> str:
    proc = subprocess.run(  # nosec B603 - fixed argument list
        [sys.executable, str(SCRIPT), "--digest", "--root", str(root)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return proc.stdout.strip().removeprefix("digest: ")


def project(root: Path, body: str = BODY, model: str | None = "required") -> Path:
    settings(root, model)
    stack(root)
    write(root, "docs/domain/entities.md", ENTITIES)
    write(root, "docs/domain/rules-zz.md", RULES)
    write(root, "docs/domain/data.md", DATA)
    write(root, RECORD, ARCHITECTURE)
    write(root, "tests/test_zz.py", "# BR-2: the payment\n")
    signed(root, body)
    return root


def rows(root: Path) -> list[tuple]:
    """The runner's own rows of the step."""
    return [row for row in run_gates.results(root) if "data-model" in row[1]]


def failures(root: Path) -> list[str]:
    """Each failure line, held to the closed form (brief #2681 answers 5 and 11)."""
    lines = [line.removeprefix("data-model: ") for passed, line in rows(root) if passed is False]
    for line in lines:
        assert FAILURE.match(line), line
        assert "zz" not in line.casefold() and "BR-" not in line and "Q-1" not in line, line
    return lines


def without(heading: str) -> str:
    return re.sub(rf"^## {heading}\n.*?(?=^## |\Z)", "", BODY, flags=re.M | re.S)


# --- a complete record ----------------------------------------------------------------------------


def test_ac3_a_complete_record_passes(tmp_path):
    """REQ-082 AC3: SPEC-0075 rule 7, through the runner."""
    assert rows(project(tmp_path)) == [(True, "data-model")]


def test_ac3_the_shipped_template_is_in_the_steps_form(tmp_path):
    """REQ-082 AC3: what the kit ships as the form passes the check of the form."""
    root = project(tmp_path)
    write(root, "docs/domain/entities.md", "# Entities\n\n## Studio\n\n## Booking\n")
    write(root, "docs/domain/data.md", DATA.replace("zz", ""))
    write(root, "docs/domain/rules-zz.md", RULES.replace("zz", ""))
    write(root, RECORD, ARCHITECTURE.replace("zz-main", "bookings-db"))
    text = (KIT_ROOT / "kit" / "templates" / "data-model.md").read_text(encoding="utf-8")
    signed(root, text.replace("(date and the words of the yes)", "@YES@"))
    assert data_model.check(root, {}) == []


def test_ac3_line_ends_do_not_void_the_yes(tmp_path):
    """REQ-082 AC3: a Windows checkout reads as the committed text."""
    root = project(tmp_path)
    text = (root / MODEL).read_text(encoding="utf-8")
    (root / MODEL).write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
    assert rows(root) == [(True, "data-model")]


# --- the form -------------------------------------------------------------------------------------


@pytest.mark.parametrize("heading", HEADINGS)
def test_ac3_a_missing_heading_fails_naming_that_heading_only(tmp_path, heading):
    """REQ-082 AC3: brief #2681 answers 2 and 7."""
    root = project(tmp_path)
    write(root, MODEL, without(heading))
    assert failures(root) == [
        f"SPEC-0075 rule 7: the data model has no ## {heading} section (path class: {MODEL})"
    ]


SECOND = ARCHITECTURE.replace("12 months\n", "12 months\n- zz-other: the zzreports\n")
CASES = {
    "no diagram": (MODEL, ("erDiagram", "flowchart"), "erDiagram"),
    "a diagram out of its fence": (MODEL, ("```mermaid", "```"), "erDiagram"),
    "a store with no subsection": (RECORD, (ARCHITECTURE, SECOND), "one physical subsection"),
    "a subsection of another store": (MODEL, ("### zz-main", "### zz-old"), "one physical"),
    "no table of columns": (MODEL, ("| Table | Column |", "| Table | Name |"), "columns"),
    "a table with no primary key": (MODEL, ("generated | primary key", "none | unique"), "key"),
    "a column with no type": (MODEL, ("`email` | `text`", "`email` | "), "type"),
    "a constraint that cites nothing": (MODEL, ("refused (BR-1)", "refused"), "constraint cites"),
    "a foreign key with no delete rule": (MODEL, (", delete refused", ""), "delete rule"),
    "no index table": (MODEL, ("| Index | Columns |", "| Name | Columns |"), "index table"),
    "an uncovered entity": (
        "docs/domain/entities.md",
        ("# Entities\n", "# Entities\n\n## Zzvoucher\n\nA gift.\n"),
        "entity of the domain model",
    ),
    "an uncited rule": ("tests/test_zz.py", ("BR-2", "BR-20"), "business rule"),
    "an item with no lifecycle line": (
        "docs/domain/data.md",
        ("public\n", "public\n- zzbooking card: payment\n"),
        "protection and retention",
    ),
    "a lifecycle line that says nothing": (
        MODEL,
        ("anonymised after 12 months.", ""),
        "protection and retention",
    ),
    "an item with no class": ("docs/domain/data.md", (": personal", ": zzsecret"), "class of the"),
    "an index with no query": (MODEL, ("`studio_id` | Q-1", "`studio_id` | Q-10"), "index cites"),
    "a query nothing serves": (MODEL, ("hour | `zzbooking_start`", "hour | none"), "serves it"),
    "no main query": (MODEL, ("| Q-1 | the zzbookings", "Q-1, the zzbookings"), "no main query"),
    "a changed business view": (MODEL, ("| 12 months |", "| 24 months |"), "yes is void"),
}


@pytest.mark.parametrize("name", sorted(CASES))
def test_ac3_each_gap_fails_naming_the_rule_and_the_path_class(tmp_path, name):
    """REQ-082 AC3: brief #2681 answers 2 to 5 and 11, one gap at a time."""
    rel, (old, new), words = CASES[name]
    root = project(tmp_path)
    text = (root / rel).read_text(encoding="utf-8")
    assert old in text
    write(root, rel, text.replace(old, new))
    found = failures(root)
    assert any(words in line for line in found), found


def test_ac3_every_line_the_step_can_print_is_closed():
    """REQ-082 AC3: brief #2681 answer 11: a later line joins the table, and so this form."""
    assert len(data_model.LINES) >= 20
    for what, cls in data_model.LINES.values():
        assert FAILURE.match(f"{data_model.RULE}: {what} (path class: {cls})"), what


def test_ac3_a_domain_model_with_no_entity_is_never_ok(tmp_path):
    """REQ-082 AC3: coverage of nothing is not coverage."""
    root = project(tmp_path)
    write(root, "docs/domain/entities.md", "# Entities\n")
    assert failures(root) == [
        "SPEC-0075 rule 7: the domain model names no entity (path class: docs/domain/)"
    ]


def test_ac3_a_rule_that_names_no_entity_is_not_asked_for(tmp_path):
    """REQ-082 AC3: Q-DMG-1; BR-3 is cited nowhere, and naming an entity makes it count."""
    root = project(tmp_path)
    write(root, "docs/domain/rules-zz.md", RULES.replace("the staff", "the ZZSTUDIO staff"))
    assert len(failures(root)) == 1


# --- the yes --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "yes, words",
    [
        ("", "yes is missing"),
        ("(date and the words of the yes)", "yes is missing"),
        (f"(digest: {'0' * 64})", "yes is missing"),
        ('2026-12-29, "yes"', "yes is not pinned"),
        (f'2026-12-29, "yes" (digest: {"0" * 64})', "yes is void"),
    ],
)
def test_ac3_a_yes_that_is_missing_unpinned_or_void_fails(tmp_path, yes, words):
    """REQ-082 AC3: brief #2681 answer 4."""
    root = project(tmp_path)
    write(root, MODEL, BODY.replace("@YES@", yes))
    found = failures(root)
    assert len(found) == 1 and words in found[0]


def test_ac3_a_change_outside_the_business_view_keeps_the_yes(tmp_path):
    """REQ-082 AC3: the yes covers the business choices, not the engineering sections."""
    root = project(tmp_path)
    text = (root / MODEL).read_text(encoding="utf-8")
    write(root, MODEL, text.replace("200 in the busiest hour", "300 in the busiest hour"))
    assert rows(root) == [(True, "data-model")]


# --- not run, the settings and the edge cases -----------------------------------------------------


@pytest.mark.parametrize("model", ["required", "optional", None])
def test_ac3_no_record_is_not_run(tmp_path, model):
    """REQ-082 AC3: brief #2681 answer 5 (ADR-0677 decision 3), under every setting."""
    root = project(tmp_path, model=model)
    (root / MODEL).unlink()
    assert rows(root) == [(None, "data-model: no data model")]


@pytest.mark.parametrize("record", [True, False])
def test_ac3_no_store_is_not_applicable(tmp_path, record):
    """REQ-082 AC3: `## Data stores` says `none`."""
    root = project(tmp_path)
    write(root, RECORD, "# Architecture\n\n## Data stores\n\nnone\n")
    if not record:
        (root / MODEL).unlink()
    assert rows(root) == [(None, "data-model: not applicable: no data store")]


@pytest.mark.parametrize("section", ["", "TODO(architect): each store."])
def test_ac3_a_store_not_named_yet_is_not_run(tmp_path, section):
    """REQ-082 AC3: SPEC-0075 rule 10 (`once a store is named`); an empty section is not `none`."""
    root = project(tmp_path)
    write(root, RECORD, f"# Architecture\n\n## Data stores\n\n{section}\n")
    assert rows(root) == [(None, "data-model: no data store is named yet")]


@pytest.mark.parametrize("model", ["optional", None])
def test_ac3_optional_warns_the_same_lines(tmp_path, model):
    """REQ-082 AC3: SPEC-0075 rule 10; the default changes no result."""
    root = project(tmp_path, without("Lifecycle"), model)
    found = rows(root)
    assert [passed for passed, _ in found] == [run_gates.NOTE, run_gates.HELD]
    assert found[0][1] == (
        f"warn data-model: SPEC-0075 rule 7: the data model has no ## Lifecycle section "
        f"(path class: {MODEL})"
    )


def test_ac3_a_pilot_reads_required_as_optional(tmp_path):
    """REQ-082 AC3: SPEC-0075 rule 11 and Q-S0075-9."""
    root = project(tmp_path, without("Lifecycle"))
    settings(root, "required", "pilot")
    assert data_model.check(root, {}) == [] and len(data_model.notes(root, {})) == 1


def test_ac3_off_and_a_refused_setting(tmp_path):
    """REQ-082 AC3: SPEC-0075 rule 10."""
    root = project(tmp_path, without("Lifecycle"), "off")
    assert rows(root) == [(None, "data-model: off (setting: data.model)")]
    settings(root, "zzplanted")
    (row,) = rows(root)
    assert row[0] is False and row[1].endswith("(setting: data.model)")
    assert "zzplanted" not in row[1]


def test_ac3_no_work_type_does_not_apply():
    """REQ-082 AC3: the kit's own repository keeps no product data (SPEC-0075 rule 11)."""
    assert not data_model.applies(KIT_ROOT)


def test_ac3_an_engine_with_no_row_is_not_run_and_never_guessed(tmp_path):
    """REQ-082 AC3: brief #2681 answer 7; the other checks still run."""
    root = project(tmp_path)
    stack(root, "Python 3.12.7 PSF-2.0, ZzBase 1.0 MIT")
    write(root, MODEL, (root / MODEL).read_text(encoding="utf-8").replace("`text`", ""))
    assert data_model.check(root, {}) == []
    (note,) = data_model.notes(root, {})
    assert "not run: engine not known yet" in note and "zz" not in note.casefold()
    assert (True, "data-model") not in rows(root)


def test_ac3_two_stores_have_one_subsection_each_in_their_own_form(tmp_path):
    """REQ-082 AC3: a store that names no engine of the stack is not read by another's profile."""
    root = project(tmp_path, BODY.replace("## Main", "### zz-search\n\nOne line.\n\n## Main"))
    two = "- zz-main: the zzbookings, in PostgreSQL\n- zz-search: a copy for search\n"
    write(root, RECORD, re.sub(r"- zz-main.*\n", two, ARCHITECTURE))
    assert data_model.check(root, {}) == []
    assert len(data_model.notes(root, {})) == 1


def test_ac3_a_record_in_the_older_form_warns_once_per_missing_section(tmp_path):
    """REQ-082 AC3: SPEC-0075 rule 11, held until its next edit."""
    root = project(tmp_path)
    write(root, MODEL, "# Data model\n\n## Entities\n\n| Entity | Keys |\n|---|---|\n| X | x |\n")
    assert data_model.check(root, {}) == []
    assert [re.search(r"## ([\w ]+) section", n)[1] for n in data_model.notes(root, {})] == HEADINGS


def test_ac3_a_malformed_command_exits_2_and_no_section_exits_1(tmp_path, capsys):
    """REQ-082 AC3: `--digest` is the one command of the step."""
    assert data_model.main(["--other"]) == 2
    write(tmp_path, MODEL, "# Data model\n")
    assert data_model.main(["--digest", "--root", str(tmp_path)]) == 1


# --- the hold in the plan (rule 16) ---------------------------------------------------------------


def planned(root: Path, model: str | None = "required", **briefs: str) -> Path:
    """A plan before the physical model: the store is named, the record holds its first sections."""
    project(root, BODY.replace(STORE, ""), model)
    write(root, "docs/plan/milestones.md", "# Milestones\n\n### M1 Foundation\n\n### M2 Zz\n")
    for key, lines in briefs.items():
        write(root, f"docs/plan/briefs/M2/{key}.md", f"# {key}\n\nMilestone: M2\n{lines}\n")
    return root


def held(key: str) -> str:
    return (
        f"SPEC-0075 rule 16: {key}: a stored-data brief before the physical model exists "
        f"(path class: {MODEL}; setting: data.model)"
    )


BRIEFS = {
    "B1": "Kind: back-end\nDepends-on: B4",  # held all the same: the brief says `fails` (Q-2681-1)
    "B2": "Kind: front-end\nShow each Zzbooking of the day.",
    "B3": "Kind: front-end\nShow the help page.",
    "B4": "Kind: contract\nDesign the zzbooking store.",
    "B5": "Kind: data-model\nDesign the zzbooking store.",
}


def test_ac3_required_holds_a_back_end_and_a_stored_data_brief(tmp_path):
    """REQ-082 AC3: SPEC-0075 rule 16; the briefs that write the model are not held by it."""
    root = planned(tmp_path, **BRIEFS)
    assert check_plan.data_model_problems(root) == ([held("B1"), held("B2")], [])


@pytest.mark.parametrize("model", ["optional", None])
def test_ac3_optional_warns_the_same_hold(tmp_path, model):
    """REQ-082 AC3: brief #2681 answer 6."""
    root = planned(tmp_path, model, **BRIEFS)
    assert check_plan.data_model_problems(root) == ([], [held("B1"), held("B2")])


def test_ac3_off_reads_nothing(tmp_path, monkeypatch):
    """REQ-082 AC3: brief #2681 answer 6: not the briefs, not the record."""
    root = planned(tmp_path, "off", **BRIEFS)

    def refuse(*_args):
        raise AssertionError("read under off")

    monkeypatch.setattr(check_plan, "_read", refuse)
    monkeypatch.setattr(data_model, "stores", refuse)
    assert check_plan.data_model_problems(root) == ([], [])


def test_ac3_the_hold_ends_when_every_store_has_its_subsection(tmp_path):
    """REQ-082 AC3: SPEC-0075 rule 16; with no store named nothing is held."""
    root = planned(tmp_path, **BRIEFS)
    write(root, MODEL, BODY)
    assert check_plan.data_model_problems(root) == ([], [])
    write(root, RECORD, SECOND)
    assert check_plan.data_model_problems(root)[0] == [held("B1"), held("B2")]
    write(root, RECORD, "# Architecture\n\n## Data stores\n\nnone\n")
    assert check_plan.data_model_problems(root) == ([], [])


def test_ac3_no_record_at_all_is_held_and_no_work_type_is_not(tmp_path):
    """REQ-082 AC3: brief #2681 answers 6 and 7."""
    root = planned(tmp_path, **BRIEFS)
    (root / MODEL).unlink()
    assert check_plan.data_model_problems(root)[0] == [held("B1"), held("B2")]
    settings(root, "required", None)
    assert check_plan.data_model_problems(root) == ([], [])


def test_ac3_the_plan_check_prints_the_hold(tmp_path, capsys):
    """REQ-082 AC3: a FAIL line under `required`, the same line as a warning under `optional`."""
    root = planned(tmp_path, **BRIEFS)
    assert check_plan.main(["--root", str(root)]) == 1
    assert f"FAIL plan: {held('B1')}" in capsys.readouterr().out
    settings(root, "optional")
    check_plan.main(["--root", str(root)])
    out = capsys.readouterr().out
    assert f"warn plan: {held('B1')}" in out and f"FAIL plan: {held('B1')}" not in out
    settings(root, "zzplanted")
    assert check_plan.main(["--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert "(setting: data.model)" in out and "zzplanted" not in out
