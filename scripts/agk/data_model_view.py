# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The business view of the data model (SPEC-0075 rules 2, 5 and 12; REQ-082 AC2; brief #2677,
ADR-1086). Installed: `kit/manifest.json` lists it in `verbatim`.

`view(root)` gives one row per entity of `docs/domain/entities.md` with the classes of the items of
`docs/domain/data.md` that name it, both read through `domain_model`, and the open points. A class
that is missing or outside the five is `open`, never guessed. A `docs/data-model.md` is read too:
its keys, retention and readers are kept, and a class of ADR-0677's three maps by rule 12 (`none`
to `public`, `contact` to `personal`; `sensitive` stays open until `data.md` classes an item that
names its field). A `contact` or `sensitive` outside the `<field>: <class>` form is `open` too. A
row that names no entity of the domain model is refused by its number.

    python3 scripts/agk/data_model_view.py [--root DIR] draft --print

Prints `## Business view` and `## Logical model` for the steward, then the open points. A relation
cites each `BR-<n>` whose text names both its entities, or `open`. With no domain model it prints
`no domain model yet`, and with no store in the architecture record `no data store`. It writes
nothing. Files only: no network, no model. Exit 0 ok, 1 refused, 2 usage.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import domain_model
from common import CheckError, repo_root, run, utf8_output

NAME = "data-model-view"
RECORD = "docs/data-model.md"
ARCHITECTURE = "docs/architecture.md"
OPEN = "open"
NO_MODEL = "no domain model yet"
NO_STORE = "no data store"
COLUMNS = ("Entity", "Keys", "Personal data", "Kept for", "Who may see it")
VIEWS = ("Business view", "Entities")  # rule 2's section, and ADR-0677's before it
OLD_CLASSES = {"none": "public", "contact": "personal", "sensitive": OPEN}  # rule 12
OLD_FIELDS = re.compile(r"([^;:]*):\s*`?(none|contact|sensitive)`?(?!\w)")
OLD_WORD = re.compile(r"(?<!\w)(?:contact|sensitive)(?!\w)", re.I)
# `contact` may be in a field's name; a hyphen beside a space separates, so it is in no name
FIELD_NAME = re.compile(r"(?!.*(?<!\w)sensitive(?!\w))\w+(?:(?: +|-)\w+)*", re.I)
STORELESS = re.compile(r"^(?:- )?none(?!\s+yet)\b", re.I)
PLAIN = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")
LEFT = {"one": "||", "many": "}o"}
RIGHT = {"one": "||", "many": "o{"}
USAGE = "usage: data_model_view.py [--root DIR] draft --print"


@dataclass
class Row:
    entity: str
    classes: list[str] = field(default_factory=list)
    keys: str = OPEN
    kept: str = OPEN
    seen_by: str = OPEN

    @property
    def data_class(self) -> str:
        """The row's classes, each once, `open` last; `open` alone with none."""
        known = [c for c in dict.fromkeys(self.classes) if c != OPEN]
        return ", ".join(known + [OPEN] * (OPEN in self.classes or not known))


@dataclass
class View:
    rows: list[Row]
    relations: list[tuple[str, str, str, str]]  # entity, one|many, entity, one|many
    open: list[str]


def _domain(root: Path, name: str) -> str:
    return domain_model.read(domain_model.folder(root) / name) or ""


def _named(text: str, entities: list[str]) -> set[str]:
    """The entities TEXT names as whole words, in any case, singular or plural; where one name
    holds another, the longer one only."""
    known = {name.casefold(): name for name in entities}
    words = "|".join(re.escape(name) for name in sorted(known, key=len, reverse=True))
    found = re.finditer(rf"(?<!\w)({words})(?:s|es)?(?!\w)", text.casefold())
    return {known[m[1]] for m in found}


def _entities(text: str) -> tuple[list[str], list[tuple[str, str, str, str]], list[str]]:
    """The entities, their relations (one written from both sides counts once) and open points."""
    names = list(dict.fromkeys(ln[3:].strip() for ln in text.splitlines() if ln.startswith("## ")))
    relations: list[tuple[str, str, str, str]] = []
    unpaired: list[tuple[str, str, str, str]] = []
    points: list[str] = []
    current = ""
    for line in text.splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
        elif current and (found := domain_model.RELATION.match(line.rstrip())):
            other, cards = found[1].strip(), domain_model.CARDINALITY.match(found[2])
            if other not in names or cards is None:
                points.append(f"{current}: a relation is not in form")
                continue
            one = (current, cards[1], other, cards[2])
            back = one[2:] + one[:2]
            if current != other and back in unpaired:
                unpaired.remove(back)
            else:
                unpaired.append(one)
                relations.append(one)
    return names, relations, points


def _items(text: str) -> list[tuple[str, str]]:
    """Each data item with its class, or `open` for a class missing or outside the five."""
    out = []
    for line in text.splitlines():
        if line.startswith("- "):
            found = domain_model.data_items(line)
            item, kind = found[0] if found else (line[2:].strip().rstrip(":"), "")
            out.append((item, kind if kind in domain_model.CLASSES else OPEN))
    return out


def _cells(line: str) -> list[str]:
    cells = re.split(r"(?<!\\)\|", line.strip().removeprefix("|"))
    cells = cells if cells[-1].strip() else cells[:-1]
    return [cell.strip().replace("\\|", "|") for cell in cells]


def record_rows(text: str) -> list[dict[str, str]]:
    """The rows of the record's entity table, in either form, each by its column's name."""
    import front_door  # here: a project with no record yet needs no front door module

    for title, lines in front_door.sections_of(text.splitlines()):
        table = [_cells(ln) for ln in lines if ln.lstrip().startswith("|")]
        if title in VIEWS and table and table[0][0] == COLUMNS[0]:
            rows = [r for r in table[1:] if not all(re.fullmatch(r":?-+:?", c) for c in r)]
            return [dict(zip(table[0], row, strict=False)) for row in rows]
    return []


def _old_classes(cell: str) -> list[tuple[list[str], str]]:
    """(field names, old class) of each class of ADR-0677 in CELL; a bare class has no field."""
    if (bare := cell.strip("` ").casefold()) in OLD_CLASSES:
        return [([], bare)]
    out = []
    for names, old in OLD_FIELDS.findall(cell):
        fields = [n.strip("` ").replace("_", " ").casefold() for n in names.split(",")]
        out.append(([f for f in fields if f], old))
    return out


def _unread(cell: str) -> bool:
    """True when CELL names `contact` or `sensitive` outside the `<field>: <class>` form."""
    if cell.strip("` ").casefold() in OLD_CLASSES:
        return False
    names = [n.strip("` ") for found in OLD_FIELDS.findall(cell) for n in found[0].split(",")]
    if any(OLD_WORD.search(n) and not FIELD_NAME.fullmatch(n) for n in names):
        return True
    return bool(OLD_WORD.search(OLD_FIELDS.sub("", cell)))


def _holds(items: list[str], name: str) -> bool:
    return any(re.search(rf"(?<!\w){re.escape(name)}(?!\w)", item) for item in items)


def _merge_record(root: Path, rows: dict[str, Row], items: dict[str, list[str]]) -> list[str]:
    """Read an existing record into ROWS and give its open points; the file is never changed."""
    path = root / RECORD
    if not path.is_file():
        return []
    text = domain_model.read(path)
    if text is None:
        raise CheckError(f"rule 2: the record cannot be read (path class: {RECORD})")
    points = []
    for number, cells in enumerate(record_rows(text), 1):
        row = rows.get(cells.get("Entity", "").strip("`"))
        if row is None:
            raise CheckError(
                f"rule 2: {RECORD} row {number} names no entity of "
                f"{domain_model.FOLDER}/{domain_model.ENTITIES}"
            )
        row.keys = cells.get("Keys") or OPEN
        row.kept = cells.get("Kept for") or OPEN
        row.seen_by = cells.get("Who may see it") or OPEN
        held = items[row.entity]
        cell = cells.get("Personal data", "")
        if _unread(cell):  # no item settles a field this reader cannot name
            row.classes.append(OPEN)
            points.append(f"{row.entity}: an old class cannot be read; write `<field>: <class>`")
        for fields, old in _old_classes(cell):
            settled = all(_holds(held, f) for f in fields) if fields else old == "none" and held
            if settled:  # `docs/domain/data.md` is the one source (rule 12)
                continue
            row.classes.append(OLD_CLASSES[old])
            if OLD_CLASSES[old] == OPEN:
                what = f"{row.entity}, {', '.join(fields) or 'a field'}"
                points.append(f"{what}: `sensitive` is health, payment or confidential?")
    return points


def view(root: Path) -> View | None:
    """Rule 2's business view, or None with no entity in `docs/domain/`."""
    root = Path(root)
    names, relations, points = _entities(_domain(root, domain_model.ENTITIES))
    if not names:
        return None
    rows = {name: Row(name) for name in names}
    items: dict[str, list[str]] = {name: [] for name in names}
    for item, kind in _items(_domain(root, domain_model.DATA)):
        owners = _named(item, names)
        if not owners:
            points.append(f"{item}: the data item names no entity")
        elif kind == OPEN:
            points.append(f"{item}: the data item has no class of the five")
        for name in owners:
            rows[name].classes.append(kind)
            items[name].append(item.replace("_", " ").casefold())
    points += _merge_record(root, rows, items)
    points += [f"{r.entity}: no data item names it" for r in rows.values() if not r.classes]
    return View(list(rows.values()), relations, points)


def has_no_store(root: Path) -> bool:
    """True when the architecture record's `## Data stores` is empty or says `none`; a record or a
    section not written yet says nothing about stores."""
    import front_door

    text = domain_model.read(root / ARCHITECTURE) if (root / ARCHITECTURE).is_file() else None
    body = dict(front_door.sections_of((text or "").splitlines())).get("Data stores")
    return body is not None and all(STORELESS.match(ln.strip()) for ln in body if ln.strip())


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def _drawn(entity: str) -> str:
    return entity if PLAIN.match(entity) else '"' + entity.replace('"', "'") + '"'


def draft_text(root: Path, found: View) -> str:
    """The two sections the steward drafts (rule 5); a citation is found by text, never invented."""
    names = [row.entity for row in found.rows]
    cited = [(rule.id, _named(rule.text, names)) for rule in domain_model.rules(root)]
    out = ["## Business view", "", f"| {' | '.join(COLUMNS)} |", "|---" * len(COLUMNS) + "|"]
    for row in found.rows:
        cells = (row.entity, row.keys, row.data_class, row.kept, row.seen_by)
        out.append(f"| {' | '.join(_cell(cell) for cell in cells)} |")
    out += ["", "Approved by the person:", "", "## Logical model", "", "```mermaid", "erDiagram"]
    drawn = {name for a, _, b, _ in found.relations for name in (a, b)}
    out += [f"    {_drawn(name)}" for name in names if name not in drawn]
    for a, many_a, b, many_b in found.relations:
        rules = [rid for rid, both in cited if a != b and {a, b} <= both]
        line = f"{_drawn(a)} {LEFT[many_a]}--{RIGHT[many_b]} {_drawn(b)}"
        out.append(f'    {line} : "{", ".join(rules) or OPEN}"')
    out.append("```")
    if found.open:
        out += ["", "Open points (for the steward, not part of the record):", ""]
        out += [f"- {point}" for point in found.open]
    return "\n".join(out)


def cmd_draft(root: Path) -> int:
    found = view(root)
    if found is None:
        print(f"{NAME}: {NO_MODEL}")
    elif has_no_store(root):
        print(f"{NAME}: {NO_STORE}")
    else:
        print(draft_text(root, found))
    return 0


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = list(sys.argv[1:] if argv is None else argv)
    root = None
    if args[:1] == ["--root"] and len(args) > 1:
        root, args = Path(args[1]), args[2:]
    if args != ["draft", "--print"]:
        print(USAGE, file=sys.stderr)
        return 2
    return run(NAME, lambda: cmd_draft(root or repo_root()))


if __name__ == "__main__":
    sys.exit(main())
