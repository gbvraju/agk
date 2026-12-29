"""Tests of the data model's business view (SPEC-0075 rules 2, 5 and 12; REQ-082 AC2; brief #2677,
ADR-1086).

`kit/templates/data-model.md` holds rule 2's five sections and no other. `data_model_view.view`
reads each entity of `docs/domain/entities.md` with the class of its items in `docs/domain/data.md`:
a class that is missing or outside the five is `open`, never guessed; a record in ADR-0677's form
maps `none` to `public` and `contact` to `personal`, and keeps `sensitive` open. `draft --print`
prints the two sections and writes nothing. `plan_sources.py data-model` writes its source once.
Invented data only (example.com), in `tmp_path`; no network.
"""

from __future__ import annotations

import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = KIT_ROOT / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))

import check_plan  # noqa: E402
import data_model_view as dmv  # noqa: E402
import design_signoff  # noqa: E402

TEMPLATE = KIT_ROOT / "kit" / "templates" / "data-model.md"
SECTIONS = ["Business view", "Logical model", "Physical model", "Main queries", "Lifecycle"]
MODEL = "docs/data-model.md"
SOURCE = "docs/sources/data-model.md"
PLANTED = "Zzplanted"

ENTITIES = """# Entities

## Studio

A place that takes bookings at example.com.

## Booking

A time a person holds in a studio.

- relates to Studio: many to one, a studio takes bookings
"""
RULES = """# Rules: booking

- BR-1: a studio takes no two bookings at one time; source: interview, notes; owner: lead; confirmed
- BR-2: a studio has a name; source: interview, notes; owner: lead; confirmed
"""
DATA = "# Data\n\n- studio name: public\n- booking email: personal\n"
OLD_HEAD = (
    "# Data model\n\n## Entities\n\n"
    "| Entity | Keys | Personal data | Kept for | Who may see it |\n|---|---|---|---|---|\n"
)


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def project(root: Path, data: str = DATA, entities: str = ENTITIES) -> Path:
    write(root, "docs/domain/entities.md", entities)
    write(root, "docs/domain/rules-booking.md", RULES)
    write(root, "docs/domain/data.md", data)
    return root


def classes(root: Path) -> dict[str, str]:
    return {row.entity: row.data_class for row in dmv.view(root).rows}


def run(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(  # nosec B603 - fixed argument list
        [sys.executable, str(SCRIPTS / script), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def draft(root: Path) -> subprocess.CompletedProcess:
    return run("data_model_view.py", "--root", str(root), "draft", "--print")


def tree(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


# --- the template (rule 2) ------------------------------------------------------------------------


def test_ac2_the_template_holds_exactly_the_five_sections():
    """REQ-082 AC2: SPEC-0075 rule 2 (the record cannot drift back to one section)."""
    text = TEMPLATE.read_text(encoding="utf-8")
    assert re.findall(r"^## (.+)$", text, re.M) == SECTIONS


def test_ac2_the_template_shows_each_section_in_its_form():
    """REQ-082 AC2: SPEC-0075 rule 2 (the diagram, its rule, a store, the yes, the five classes)."""
    text = TEMPLATE.read_text(encoding="utf-8")
    body = {part.split("\n", 1)[0]: part for part in text.split("\n## ")[1:]}
    assert re.search(r"^Approved by the person:", body["Business view"], re.M)
    assert "docs/domain/entities.md" in body["Business view"]
    assert "docs/domain/data.md" in body["Business view"]
    diagram = re.search(r"```mermaid\nerDiagram\n(.*?)```", body["Logical model"], re.S)
    assert diagram is not None
    relations = [line for line in diagram[1].splitlines() if "--" in line]
    assert relations and all(re.search(r"BR-[1-9]\d*", line) for line in relations)
    assert re.search(r"^### \S", body["Physical model"], re.M)
    assert "example.com" in text
    assert "`contact`" not in text and "`sensitive`" not in text


# --- the business view (rules 2 and 12) -----------------------------------------------------------


def test_ac2_each_entity_has_one_row_with_the_class_of_its_items(tmp_path):
    """REQ-082 AC2: SPEC-0075 rules 2 and 12 (read from `docs/domain/`, never retyped)."""
    assert classes(project(tmp_path)) == {"Studio": "public", "Booking": "personal"}
    assert dmv.view(tmp_path).open == []


@pytest.mark.parametrize("line", ["- booking email", "- booking email:", "- booking email: secret"])
def test_ac2_an_item_with_no_class_of_the_five_is_open(tmp_path, line):
    """REQ-082 AC2: SPEC-0075 rule 12 (never guessed)."""
    root = project(tmp_path, f"# Data\n\n- studio name: public\n{line}\n")
    assert classes(root) == {"Studio": "public", "Booking": "open"}
    assert len(dmv.view(root).open) == 1


def test_ac2_an_entity_with_no_item_is_open(tmp_path):
    """REQ-082 AC2: SPEC-0075 rule 12 (no item is not the same as `public`)."""
    root = project(tmp_path, "# Data\n\n- studio name: public\n")
    assert classes(root)["Booking"] == "open"


def test_ac2_an_item_that_names_no_entity_is_an_open_point(tmp_path):
    """REQ-082 AC2: SPEC-0075 rule 2 (a classified item is never dropped in silence)."""
    root = project(tmp_path, DATA + "- voucher code: confidential\n")
    assert classes(root) == {"Studio": "public", "Booking": "personal"}
    assert [point for point in dmv.view(root).open if "voucher code" in point]


def test_ac2_the_longest_entity_name_takes_the_item(tmp_path):
    """REQ-082 AC2: SPEC-0075 rule 2 (`Booking Note` is not also `Booking`)."""
    entities = ENTITIES + "\n## Booking Note\n\nWhat staff write.\n"
    root = project(tmp_path, DATA + "- booking note text: health\n", entities)
    assert classes(root) == {"Studio": "public", "Booking": "personal", "Booking Note": "health"}


def test_ac2_no_domain_folder_or_no_entity_gives_no_view(tmp_path):
    """REQ-082 AC2: brief #2677 answer 6."""
    assert dmv.view(tmp_path) is None
    write(tmp_path, "docs/domain/entities.md", "# Entities\n")
    assert dmv.view(tmp_path) is None


# --- a record in ADR-0677's form (rule 12) --------------------------------------------------------


def test_ac2_the_three_old_classes_map_and_sensitive_stays_open(tmp_path):
    """REQ-082 AC2: SPEC-0075 rule 12 (`none`, `contact` and `sensitive` of ADR-0677)."""
    entities = ENTITIES + "\n## Visit\n\nOne visit.\n"
    root = project(tmp_path, "# Data\n", entities)
    write(
        root,
        MODEL,
        OLD_HEAD
        + "| Studio | `id` | none | while listed | everyone |\n"
        + "| Booking | `id` | `email`: contact | 12 months | staff |\n"
        + "| Visit | `id` | `note`: sensitive | 1 month | staff |\n",
    )
    before = tree(root)
    assert classes(root) == {"Studio": "public", "Booking": "personal", "Visit": "open"}
    assert [point for point in dmv.view(root).open if "sensitive" in point]
    assert tree(root) == before


def test_ac2_a_class_in_the_domain_model_settles_a_sensitive_field(tmp_path):
    """REQ-082 AC2: SPEC-0075 rule 12 (`docs/domain/data.md` is the one source): only an item that
    names the field settles it, not another item of the entity."""
    row = "| Booking | `id` | `health_note`: sensitive | 1 month | staff |\n"
    root = project(tmp_path, DATA + "- booking total: confidential\n")
    write(root, MODEL, OLD_HEAD + row)
    assert "open" in classes(root)["Booking"]
    write(root, "docs/domain/data.md", DATA + "- booking health note: health\n")
    assert classes(root)["Booking"] == "personal, health"


@pytest.mark.parametrize(
    "cell",
    [
        "health_note (sensitive)",
        "phone (contact)",
        "`health_note`: Sensitive",
        "health_note = sensitive; `email`: contact",
        "health_note (sensitive), `total`: none",
        "phone (contact), `total`: none",
        "phone - contact, `total`: none",
        "phone -contact, `total`: none",
        "phone- contact, `total`: none",
    ],
)
def test_ac2_an_old_class_the_reader_cannot_parse_is_open(tmp_path, cell):
    """REQ-082 AC2: SPEC-0075 rule 12 (another item's class never hides an old class)."""
    root = project(tmp_path)
    write(root, MODEL, OLD_HEAD + f"| Booking | `id` | {cell} | 1 month | staff |\n")
    assert classes(root)["Booking"].endswith("open")
    points = dmv.view(root).open
    assert len(points) == 1 and points[0].startswith("Booking: ") and "cannot be read" in points[0]


@pytest.mark.parametrize(
    "cell", ["`contact`: contact", "contact phone: contact", "`contact_name`: none", "personal"]
)
def test_ac2_a_field_named_like_an_old_class_is_still_read(tmp_path, cell):
    """REQ-082 AC2: SPEC-0075 rule 12 (a cell in form gives no open point)."""
    root = project(tmp_path)
    write(root, MODEL, OLD_HEAD + f"| Booking | `id` | {cell} | 1 month | staff |\n")
    assert "open" not in classes(root)["Booking"]
    assert dmv.view(root).open == []


def test_ac2_an_entity_the_domain_does_not_name_is_refused_by_its_row(tmp_path):
    """REQ-082 AC2: brief #2677 answer 6 (the row's number and no value)."""
    root = project(tmp_path)
    write(
        root,
        MODEL,
        OLD_HEAD
        + "| Booking | `id` | none | 1 month | staff |\n"
        + f"| {PLANTED} | `id` | none | 1 month | staff |\n",
    )
    proc = draft(root)
    assert proc.returncode == 1
    assert "row 2" in proc.stdout and "docs/domain/entities.md" in proc.stdout
    assert PLANTED not in proc.stdout + proc.stderr


# --- the steward's draft (rule 5) -----------------------------------------------------------------


def test_ac2_the_draft_prints_two_sections_and_writes_nothing(tmp_path):
    """REQ-082 AC2: SPEC-0075 rule 5 (the relation cites the rule that names both entities)."""
    root = project(tmp_path)
    before = tree(root)
    proc = draft(root)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert re.findall(r"^## (.+)$", proc.stdout, re.M) == SECTIONS[:2]
    assert '    Booking }o--|| Studio : "BR-1"' in proc.stdout
    assert "BR-2" not in proc.stdout
    assert "| Booking | open | personal | open | open |" in proc.stdout
    assert re.search(r"^Approved by the person:", proc.stdout, re.M)
    assert tree(root) == before


def test_ac2_a_relation_no_rule_names_is_open_and_drawn_once(tmp_path):
    """REQ-082 AC2: SPEC-0075 rule 2 (a citation is never invented)."""
    entities = ENTITIES.replace(
        "A place that takes bookings at example.com.\n",
        "A place.\n\n- relates to Booking: one to many, a studio takes bookings\n",
    )
    root = project(tmp_path, entities=entities)
    write(root, "docs/domain/rules-booking.md", "# Rules\n")
    out = draft(root).stdout
    assert len([line for line in out.splitlines() if "--" in line and "open" in line]) == 1


def test_ac2_the_draft_keeps_what_a_record_already_says(tmp_path):
    """REQ-082 AC2: brief #2677 answer 6 (an old record is read, never lost or rewritten)."""
    root = project(tmp_path)
    write(root, MODEL, OLD_HEAD + "| Booking | `id` | `email`: contact | 12 months | staff |\n")
    assert "| Booking | `id` | personal | 12 months | staff |" in draft(root).stdout


def test_ac2_no_domain_model_stops_the_draft(tmp_path):
    """REQ-082 AC2: brief #2677 answer 6 (nothing is asked)."""
    proc = draft(tmp_path)
    assert proc.returncode == 0 and proc.stdout.strip() == "data-model-view: no domain model yet"


@pytest.mark.parametrize(
    "section, drafted",
    [("none", False), ("", False), ("- main db: bookings", True), ("TODO(architect): x", True)],
)
def test_ac2_a_project_with_no_store_gets_no_draft(tmp_path, section, drafted):
    """REQ-082 AC2: brief #2677 answer 6 (a section not filled in yet is not `no store`)."""
    root = project(tmp_path)
    write(root, "docs/architecture.md", f"# Record\n\n## Data stores\n\n{section}\n\n## Needs\n")
    proc = draft(root)
    assert proc.returncode == 0
    assert ("## Business view" in proc.stdout) is drafted
    assert ("data-model-view: no data store" in proc.stdout) is not drafted


@pytest.mark.parametrize("args", [[], ["draft"], ["other"], ["draft", "--print", "x"]])
def test_ac2_a_malformed_command_exits_2(args):
    """REQ-082 AC2: brief #2677 answer 2 (`draft --print` is the one form)."""
    assert run("data_model_view.py", *args).returncode == 2


# --- the planning source (rule 5) -----------------------------------------------------------------


def approved(yes: str) -> str:
    return TEMPLATE.read_text(encoding="utf-8").replace(
        "Approved by the person: (date and the words of the yes)", f"Approved by the person: {yes}"
    )


def test_ac2_the_source_is_written_once_from_the_record(tmp_path):
    """REQ-082 AC2: SPEC-0075 rule 5 (`plan_sources.py data-model`, in `architecture`'s form)."""
    text = approved('2026-12-29, "yes"')
    write(tmp_path, MODEL, text)
    proc = run("plan_sources.py", "data-model", "--root", str(tmp_path))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    written = (tmp_path / SOURCE).read_text(encoding="utf-8")
    assert written.splitlines()[:3] == [
        "Source: data model",
        "Kind: other",
        f"Version: data-model {design_signoff.digest(tmp_path, [MODEL])}",
    ]
    assert written.endswith(text)
    assert check_plan.source_problems(tmp_path) == []
    again = run("plan_sources.py", "data-model", "--root", str(tmp_path))
    assert again.returncode == 1 and SOURCE in again.stdout
    assert (tmp_path / SOURCE).read_text(encoding="utf-8") == written


@pytest.mark.parametrize("yes", [None, "", "(date and the words of the yes)"])
def test_ac2_a_record_missing_or_without_the_yes_is_no_source(tmp_path, yes):
    """REQ-082 AC2: SPEC-0075 rule 5 (as `architecture` refuses a record not Accepted)."""
    if yes is not None:
        write(tmp_path, MODEL, approved(yes))
    proc = run("plan_sources.py", "data-model", "--root", str(tmp_path))
    assert proc.returncode == 1 and MODEL in proc.stdout and "SPEC-0075 rule 5" in proc.stdout
    assert not (tmp_path / SOURCE).exists()


# --- the skill (rule 5) ---------------------------------------------------------------------------


def test_ac2_the_stack_skill_names_the_draft_the_ask_and_the_source():
    """REQ-082 AC2: SPEC-0075 rule 5 (the step comes after the acceptance)."""
    text = (KIT_ROOT / "skills/stack/SKILL.md").read_text(encoding="utf-8")
    at = text.index('scripts/agk/data_model_view.py" draft --print')
    assert at > text.index("stack-accept --option")
    step = text[at : at + 2500]
    for part in ("steward_owner.py ask", "for how long", "who may see it", "`Decision:`"):
        assert part in step
    assert "plan_sources.py data-model" in text
