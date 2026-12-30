# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The `data-model` step (SPEC-0075 rules 7, 10 and 11; REQ-082 AC3; brief #2681, ADR-1088).

Run by `run_gates.py` where a work type is declared. It reads `docs/data-model.md` and finds:
- form: a missing section of the five, no fenced Mermaid `erDiagram`, a store of `## Data stores` of
  `docs/architecture.md` without its one `### <store>` subsection, and a subsection without a part
  its engine profile's `physical` rows name (`PARTS`);
- coverage: an entity of `docs/domain/entities.md` the diagram does not draw; a `BR-<n>` whose text
  names an entity (`Q-DMG-1`: as the business view joins items) that no constraint cites and no
  test file holds; a data item with no class, or whose class has no line in `## Lifecycle`; an
  index that cites no main query and no quality scenario; a main query that nothing serves;
- the yes: the `Approved by the person:` line is missing, holds no digest, or its digest is not the
  one of `## Business view` now (the SHA-256 of the section without that line).

Each finding is one of `LINES`, the rule and the path class, never an entity, a field or a value.
`[data] model = "required"` fails them; `optional` (the default, and a pilot's reading) prints them
as warnings; `off` is not run. Not run either: no record yet, no store named yet, and `not
applicable: no data store` where the section says `none`. A store whose engine has no profile has
its form not run, never guessed. A record in ADR-0677's one-table form warns once per missing
section. Files only: no network, no model, nothing written.

    python3 scripts/agk/gates/data_model.py --digest [--root DIR]

Prints `digest: <sha256>` of `## Business view`, for the `Approved by the person:` line. Exit 0 ok,
1 with no such section, 2 usage.
"""

from __future__ import annotations

import hashlib
import re
import sys
import tomllib
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # isolated mode (-I) leaves it off

import data_engines  # noqa: E402
import data_model_view as view  # noqa: E402
import domain_model  # noqa: E402
import front_door  # noqa: E402
import kit_root  # noqa: E402
import playbook_format  # noqa: E402
from check_data_patterns import engine_key  # noqa: E402
from common import CheckError, utf8_output  # noqa: E402
from plan_sources import NO_YES, YES  # noqa: E402

import config  # noqa: E402
from gates import contract_tests, pins  # noqa: E402

RULE = "SPEC-0075 rule 7"
NOTED = "setting: data.model"
RECORD = view.RECORD
DOMAIN = f"{domain_model.FOLDER}/"
SECTIONS = ("Business view", "Logical model", "Physical model", "Main queries", "Lifecycle")
OLD_FORM = view.VIEWS[1]  # ADR-0677's one section
OFF = f"off ({NOTED})"
NO_RECORD = "no data model"
NO_STORE = f"not applicable: {view.NO_STORE}"
UNNAMED = "no data store is named yet"
USAGE = "usage: python3 scripts/agk/gates/data_model.py --digest [--root DIR]"

# Every line the step can print: (what, path class). A new finding is a new row, so no line can
# carry a text of the project (brief #2681 answer 11).
LINES: dict[str, tuple[str, str]] = {
    **{name: (f"the data model has no ## {name} section", RECORD) for name in SECTIONS},
    "unread": ("the data model cannot be read", RECORD),
    "diagram": ("the logical model has no fenced Mermaid erDiagram", RECORD),
    "store": ("a store of ## Data stores does not have its one physical subsection", RECORD),
    "tables": ("a store's physical subsection has no table of its columns", RECORD),
    "keys": ("a table of the physical model has no primary key", RECORD),
    "fields": ("a column of the physical model lacks its type, null or default", RECORD),
    "constraints": ("a constraint cites no business rule and not engineering", RECORD),
    "delete": ("a foreign key does not state its delete rule", RECORD),
    "indexes": ("a store's physical subsection has no index table", RECORD),
    "no-entity": ("the domain model names no entity", DOMAIN),
    "entity": ("an entity of the domain model is not in the logical model", RECORD),
    "rule": ("no constraint and no test names a business rule on a stored entity", RECORD),
    "class": ("a data item has no class of the five", DOMAIN),
    "lifecycle": ("a data class has no protection and retention in ## Lifecycle", RECORD),
    "index": ("an index cites no main query and no quality scenario", RECORD),
    "queries": ("the data model names no main query", RECORD),
    "served": ("a main query does not name what serves it", RECORD),
    "no-yes": ("the person's yes is missing", RECORD),
    "no-digest": (
        "the person's yes is not pinned to ## Business view, see gates/data_model.py --digest",
        RECORD,
    ),
    "void": ("the person's yes is void, ## Business view changed after it", RECORD),
    "no-engine": ("the physical form of a store is not run: engine not known yet", RECORD),
    "no-profile": ("the physical form of a store is not run: no engine profile", RECORD),
    "no-reader": ("a part of an engine profile is not run: no reader for it", RECORD),
}

FIELDS = ("Table", "Column", "Type", "Null", "Default", "Constraint")
INDEX = ("Index", "Columns", "Serves")
QUERY = ("Query", "Served by")
SEPARATOR = re.compile(r":?-+:?")
DIAGRAM = re.compile(r"^```mermaid[ \t]*\n(.*?)^```", re.M | re.S)
NAMED = r'("[^"]+"|[^\s"\[{:]+)(?:\[[^\]]*\])?'
RELATION = re.compile(rf"^{NAMED}\s+[|}}][|o](?:--|\.\.)[|o][|{{]\s+{NAMED}\s*(?::.*)?$")
DRAWN = re.compile(rf"^{NAMED}\s*(\{{.*)?$")
BR = re.compile(r"(?<![A-Za-z0-9])BR-[1-9]\d*(?!\d)")
ENGINEERING = re.compile(r"(?<!\w)engineering(?!\w)", re.I)
LABELLED = re.compile(r"^\s*- ([^:]+):\s*(\S.*)$")
STORE = re.compile(r"^- ([^:]+)")
DIGEST = re.compile(r"(?<![0-9A-Za-z])[0-9a-f]{64}(?![0-9A-Za-z])")
PINNED = re.compile(r"\(?\s*(?:digest:?)?\s*[0-9a-f]{64}\s*\)?")
Row = dict[str, str]


def applies(root: Path) -> bool:
    return pins.applies(root)


def setting(root: Path) -> str:
    """`[data] model`; a pilot reads `required` as `optional` (rule 11, `Q-S0075-9`). A refused
    table raises `CheckError`."""
    found = str(config.data_settings(Path(root))["model"])
    pilot = playbook_format.declaration(Path(root))[0] == "pilot"
    return "optional" if pilot and found == "required" else found


def refusal(exc: CheckError) -> tuple[str, str]:
    """A refused `[data]` table as (what, the setting), the runner's form."""
    what, _, where = str(exc).rpartition(" (")
    return what, where.rstrip(")")


def sections(root: Path, rel: str) -> dict[str, list[str]] | None:
    """The `## ` sections of REL, or None when it is missing or cannot be read."""
    path = Path(root) / rel
    text = domain_model.read(path) if path.is_file() else None
    return None if text is None else dict(front_door.sections_of(text.splitlines()))


def plain(cell: str) -> str:
    return cell.strip().strip("`*").strip()


def stores(root: Path) -> dict[str, str] | None:
    """Each store of `## Data stores` with its line; {} while none is named yet, None when the
    section says `none` (an empty section does not say it)."""
    body = (sections(root, view.ARCHITECTURE) or {}).get("Data stores", [])
    if any(ln.strip() for ln in body) and view.has_no_store(Path(root)):
        return None
    lines = [ln.strip() for ln in body if not view.STORELESS.match(ln.strip())]
    return {plain(m[1]): ln for ln in lines if (m := STORE.match(ln))}


def subsections(lines: list[str]) -> list[tuple[str, list[str]]]:
    """(name, lines) of each `### ` subsection."""
    out: list[tuple[str, list[str]]] = []
    for ln in lines:
        if ln.startswith("### "):
            out.append((plain(ln[4:]), []))
        elif out:
            out[-1][1].append(ln)
    return out


def modelled(root: Path) -> bool:
    """Rule 16: every named store has a subsection under `## Physical model`."""
    held = subsections((sections(root, RECORD) or {}).get("Physical model", []))
    names = {name.casefold() for name, _ in held}
    return all(store.casefold() in names for store in stores(root) or {})


def tables(lines: list[str], columns: tuple[str, ...]) -> list[list[Row]]:
    """The rows of each table of LINES whose head holds COLUMNS; a short row reads as empty."""
    groups: list[list[list[str]]] = [[]]
    for ln in lines:
        if ln.lstrip().startswith("|"):
            groups[-1].append([plain(cell) for cell in view._cells(ln)])
        elif groups[-1]:
            groups.append([])
    out = []
    for head, *body in (group for group in groups if group):
        if set(columns) <= set(head):
            body = [r for r in body if not all(SEPARATOR.fullmatch(c) for c in r)]
            out.append([dict(zip(head, r + [""] * len(head), strict=False)) for r in body])
    return out


def rows(lines: list[str], columns: tuple[str, ...]) -> list[Row]:
    return [row for table in tables(lines, columns) for row in table]


def unsaid(cell: str) -> bool:
    return cell.casefold() in ("", "-", "none", view.OPEN) or cell.startswith("TODO")


# --- the form -------------------------------------------------------------------------------------


def family(root: Path, line: str, alone: bool) -> str:
    """The engine family of one store. `data_engines.family` reads the stack's first engine, so
    with several stores a store has a family only when its own line names an engine of the stack."""
    if alone:
        return data_engines.family(root)
    known = data_engines.table(root)
    parts = pins.chosen_parts(pins.records(root) or []) or []
    engines = {engine_key(name) for name, _, _ in parts} & set(known)
    text = engine_key(line)
    found = {known[e] for e in engines if re.search(rf"(?<!\w){re.escape(e)}(?!\w)", text)}
    return found.pop() if len(found) == 1 else data_engines.UNKNOWN


def profile_parts(root: Path, name: str) -> list[str] | None:
    """The ids of the profile's `physical` rows, or None with no profile that can be read."""
    try:
        path = kit_root.kit_file(root, f"config/data-engines/{name}.toml")
        found = tomllib.loads(path.read_text(encoding="utf-8")).get("physical", [])
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    return [str(row.get("id")) for row in found if isinstance(row, dict)]


def _tables(lines: list[str]) -> list[str]:
    found = rows(lines, FIELDS)
    return [] if found and all(r["Table"] and r["Column"] for r in found) else ["tables"]


def _keys(lines: list[str]) -> list[str]:
    found = rows(lines, FIELDS)
    keyed = {r["Table"] for r in found if "primary key" in r["Constraint"].casefold()}
    return ["keys"] if {r["Table"] for r in found} - keyed else []


def _fields(lines: list[str]) -> list[str]:
    found = rows(lines, FIELDS)
    return [] if all(r["Type"] and r["Null"] and r["Default"] for r in found) else ["fields"]


def _constraints(lines: list[str]) -> list[str]:
    out = []
    for row in rows(lines, FIELDS):
        if row["Constraint"].casefold() == "none":
            continue
        for one in row["Constraint"].split(";"):
            if not BR.search(one) and not ENGINEERING.search(one):
                out.append("constraints")
            if "foreign key" in one.casefold() and "delete" not in one.casefold():
                out.append("delete")
    return out


def _indexes(lines: list[str]) -> list[str]:
    return [] if tables(lines, INDEX) else ["indexes"]


# a profile's `physical` row -> its reader; a row with none here is a note, never `ok`
PARTS = {
    "tables": _tables,
    "keys": _keys,
    "fields": _fields,
    "constraints": _constraints,
    "indexes": _indexes,
}


def physical(root: Path, lines: list[str]) -> tuple[list[str], list[str]]:
    """(findings, notes) of the physical model's form, each store by its own engine profile."""
    named = stores(root) or {}
    held = subsections(lines)
    found: list[str] = []
    notes: list[str] = []
    for store, line in named.items():
        mine = [body for name, body in held if name.casefold() == store.casefold()]
        if len(mine) != 1:
            found.append("store")
            continue
        engine = family(root, line, len(named) == 1)
        if engine in (data_engines.UNKNOWN, data_engines.NONE):
            notes.append("no-engine")
            continue
        parts = profile_parts(root, engine)
        if parts is None:
            notes.append("no-profile")
            continue
        for part in parts:
            if part in PARTS:
                found += PARTS[part](mine[0])
            else:
                notes.append("no-reader")
    return found, notes


# --- the coverage ---------------------------------------------------------------------------------


def drawn(lines: list[str]) -> set[str] | None:
    """The entities the `erDiagram` draws, as compared; None with no such diagram."""
    for block in DIAGRAM.findall("\n".join(lines) + "\n"):
        body = [ln.strip() for ln in block.splitlines()]
        body = [ln for ln in body if ln and not ln.startswith("%%")]
        if body[:1] != ["erDiagram"]:
            continue
        out: set[str] = set()
        inside = False  # the attributes of an entity, `<name> { ... }`
        for ln in body[1:]:
            if inside:
                inside = not ln.endswith("}")
            elif found := RELATION.match(ln):
                out |= {found[1].strip('"').casefold(), found[2].strip('"').casefold()}
            elif found := DRAWN.match(ln):
                out.add(found[1].strip('"').casefold())
                inside = bool(found[2]) and not ln.endswith("}")
        return out
    return None


def scenarios(root: Path) -> set[str]:
    """What cites a quality scenario: its attribute, or its domain constraint."""
    body = (sections(root, view.ARCHITECTURE) or {}).get("Quality scenarios", [])
    found = [m for ln in body if (m := front_door.SCENARIO.match(ln))]
    return {name for m in found for name in (m[1], m[5]) if name}


def names_one(text: str, names: set[str]) -> bool:
    return any(re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", text, re.I) for n in names)


def entities(root: Path) -> list[str]:
    """The stored entities: each one of the domain model, since the record models them all."""
    return view._entities(view._domain(Path(root), domain_model.ENTITIES))[0]


def names_entity(root: Path, text: str) -> bool:
    """Whether TEXT names a stored entity (`Q-DMG-1`)."""
    names = entities(root)
    return bool(names and view._named(text, names))


def coverage(root: Path, body: dict[str, list[str]]) -> list[str]:
    out = []
    names = entities(root)
    if not names:
        out.append("no-entity")
    in_model = drawn(body["Logical model"])
    if in_model is None:
        out.append("diagram")
    elif any(name.replace('"', "'").casefold() not in in_model for name in names):
        out.append("entity")
    constraints = "\n".join(r["Constraint"] for r in rows(body["Physical model"], FIELDS))
    asked = {r.id for r in domain_model.rules(root) if names_entity(root, r.text)}
    left = asked - set(BR.findall(constraints))
    if left and left - set(BR.findall(contract_tests.test_text(root))):
        out.append("rule")
    kinds = {kind for _, kind in view._items(view._domain(root, domain_model.DATA))}
    if view.OPEN in kinds:
        out.append("class")
    said = [m for ln in body["Lifecycle"] if (m := LABELLED.match(ln)) and not unsaid(m[2])]
    if any(not any(names_one(m[1], {kind}) for m in said) for kind in kinds - {view.OPEN}):
        out.append("lifecycle")
    queries = rows(body["Main queries"], QUERY)
    if not any(q["Query"] for q in queries):
        out.append("queries")
    if any(unsaid(q["Served by"]) for q in queries):
        out.append("served")
    cited = {q["Query"] for q in queries if q["Query"]} | scenarios(root)
    if any(not names_one(r["Serves"], cited) for r in rows(body["Physical model"], INDEX)):
        out.append("index")
    return out


# --- the person's yes -----------------------------------------------------------------------------


def business_digest(lines: list[str]) -> str:
    """The SHA-256 (lower-case hex, `design_signoff.digest`'s hash) of `## Business view` without
    its `Approved by the person:` line, its line ends and the blank lines around it."""
    text = "\n".join(ln.rstrip() for ln in lines if not ln.startswith(YES)).strip()
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def the_yes(lines: list[str]) -> list[str]:
    said = [ln.removeprefix(YES).strip() for ln in lines if ln.startswith(YES)]
    words = PINNED.sub("", said[-1]).strip() if said else ""
    if words in NO_YES or not re.search(r"\w", words):
        return ["no-yes"]
    pinned = DIGEST.findall(said[-1])
    if not pinned:
        return ["no-digest"]
    return [] if pinned == [business_digest(lines)] else ["void"]


# --- the runner's interface -----------------------------------------------------------------------


def evaluate(root: Path) -> tuple[list[str], list[str]]:
    """(findings, notes), each a key of `LINES`, once."""
    root = Path(root)
    body = sections(root, RECORD)
    if body is None:
        return ["unread"], []
    missing = [name for name in SECTIONS if name not in body]
    if missing:  # brief #2681 answer 7: the missing headings only
        old = len(missing) == len(SECTIONS) and OLD_FORM in body
        return ([], missing) if old else (missing, [])
    found, notes = physical(root, body["Physical model"])
    found += coverage(root, body) + the_yes(body["Business view"])
    return list(dict.fromkeys(found)), list(dict.fromkeys(notes))


def skipped(root: Path) -> str | None:
    """Why the step is not run; None (it runs) also when the `[data]` table is refused."""
    try:
        if setting(root) == "off":
            return OFF
    except CheckError:
        return None
    named = stores(root)
    if named is None:
        return NO_STORE
    if not (Path(root) / RECORD).is_file():
        return NO_RECORD
    return None if named else UNNAMED


def line(key: str) -> tuple[str, str]:
    what, cls = LINES[key]
    return f"{RULE}: {what}", cls


def check(root: Path, playbook: dict[str, Any]) -> list[tuple[str, str]]:
    """The findings under `required`; a refused `[data]` table is one, naming its setting."""
    try:
        required = setting(root) == "required"
    except CheckError as exc:
        what, where = refusal(exc)
        return [(f"SPEC-0075 rule 10: {what}", where)]
    return [line(key) for key in evaluate(root)[0]] if required else []


def notes(root: Path, playbook: dict[str, Any]) -> list[str]:
    """What is not run, and under `optional` the findings too, each as a warning."""
    try:
        required = setting(root) == "required"
    except CheckError:
        return []
    found, noted = evaluate(root)
    keys = noted if required else found + noted
    return [f"{what} (path class: {cls})" for what, cls in map(line, keys)]


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] != ["--digest"] or args[1:2] not in ([], ["--root"]) or len(args) not in (1, 3):
        print(USAGE, file=sys.stderr)
        return 2
    body = sections(Path(args[2]) if len(args) == 3 else Path("."), RECORD) or {}
    if SECTIONS[0] not in body:
        what, cls = line(SECTIONS[0])
        print(f"refused: {what} (path class: {cls})")
        return 1
    print(f"digest: {business_digest(body[SECTIONS[0]])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
