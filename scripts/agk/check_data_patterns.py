# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The data pattern catalogue check (SPEC-0075 rule 3; REQ-082 AC1; brief #2667, ADR-1083).
Installed: `kit/manifest.json` lists it in `verbatim`.

A topic is `config/data-patterns/<topic>.toml` (`format = 1`, `topic`, the file's name, and one
`[[patterns]]` per pattern with `id`, `text`, `when`, `trade_offs`, `engines` (names of rule 4's
six profiles) and `source`: a public page as `<URL> (accessed YYYY-MM-DD)`, or a book or standard
by its title and number with the same date, never its text). `findings(root, files)` takes the
`(layer, path)` files in their reading order from its caller (`check_playbooks.findings`, through
`packs.files`) and gives one line per problem, `rule 3: <path class>: <what> (key: <key>)`, never a
value; an id is used once across every layer (`Q-DA-1`), and a line that `guard.scan_text` flags
fails. Run alone it reads that folder and `config/data-engines/` of DIR only, printing the lines as
`FAIL data-patterns:` or `ok data-patterns (<n> topics, <m> patterns)`. Standard library,
`common.py` and the data guard (`guard.py`) only; reads files only: no network, no model.

The engine profiles and the engine table (SPEC-0075 rule 4; brief #2673, ADR-1085): with the folder
`config/data-engines` given, `findings` also checks each `<family>.toml` (`format = 1`, `family`,
the file's name, and the row lists of `PROFILE`, each row with `id`, `text` and a dated `source`)
and `engines.toml` (one `[[engine]]` per engine with `name`, used once in any case, and `family`,
one of `ENGINES`), each problem `rule 4: <path class>: <what> (key: <key>)`.

    python3 scripts/agk/check_data_patterns.py [--root DIR]

Exit 0 ok, 1 a problem, 2 usage.
"""

from __future__ import annotations

import datetime
import re
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from common import repo_root, run, utf8_output
from guard import scan_text

NAME = "data-patterns"
FOLDER = "config/data-patterns"
OWN_LAYERS = ("agk-core", "project")  # `packs.CORE` and `packs.PROJECT`; any other is a pack id
ENGINES = ("relational", "document", "key-value", "on-device", "vector", "contract")  # rule 4
SLUG = re.compile(r"^[a-z][a-z0-9-]*$")
SOURCE = re.compile(r"^https?://\S+ \(accessed (\d{4}-\d{2}-\d{2})\)$")  # playbook_format's
TITLED = re.compile(r"^(?!https?:)[^()\n]*\d[^()\n]* \(accessed (\d{4}-\d{2}-\d{2})\)$")
TEXTS = ("id", "text", "when", "trade_offs", "source")
KEYS = (*TEXTS, "engines")
PACK_KEYS = ("basis",)  # a pack's entry may carry it (SPEC-0077 rule 3)
ENGINE_FOLDER = "config/data-engines"
ENGINE_TABLE = "engines.toml"  # every other file of the folder is a profile
# Rule 4: a profile's row lists, each with the keys its rows hold beside `id`, `text` and `source`.
PROFILE: dict[str, tuple[str, ...]] = {
    "physical": (),
    "types": (),
    "constraints": ("held",),
    "migrations": ("statement",),
}
HELD = ("store", "test")  # enforced by the store, or by a named test instead
WRONG_TYPE = "a value has the wrong type"


def label(layer: str, path: Path) -> str:
    """The path class a line names: the kit's or project's file, or the pack's folder."""
    return f"{FOLDER}/{path.name}" if layer in OWN_LAYERS else f"config/packs/{layer}"


def _dated(source: str) -> bool:
    found = SOURCE.match(source) or TITLED.match(source)
    try:
        return bool(found and datetime.date.fromisoformat(found.group(1)))
    except ValueError:
        return False


def _text_problem(key: str, value: object, table: str = "patterns") -> str | None:
    if not isinstance(value, str) or not value.strip():
        return f"{WRONG_TYPE} (key: {table}.{key})"
    if key == "source":
        good, what = _dated(value), "a source has no access date or is out of form"
    else:
        good = bool(SLUG.match(value)) if key == "id" else "\n" not in value
        what = "a value is out of form"
    return None if good else f"{what} (key: {table}.{key})"


def pattern_problems(row: dict, extra: tuple[str, ...]) -> list[str]:
    """One `[[patterns]]` row's keys, types and form."""
    what = [f"a key is missing (key: patterns.{k})" for k in KEYS if k not in row]
    unknown = sorted(set(row) - {*KEYS, *extra})
    what += [f"a key is unknown (key: patterns.{k})" for k in unknown]
    what += [line for k in TEXTS if k in row and (line := _text_problem(k, row[k]))]
    engines = row.get("engines", list(ENGINES))
    if not isinstance(engines, list) or not engines or not all(isinstance(e, str) for e in engines):
        what.append("a value has the wrong type (key: patterns.engines)")
    elif not set(engines) <= set(ENGINES):
        what.append("an engine names no profile (key: patterns.engines)")
    return what


def _head(data: dict, stem: str) -> list[str]:
    """The top-level keys: `format = 1`, `topic` (the file's name) and `patterns` only."""
    known = ("format", "topic", "patterns")
    what = [f"a key is missing (key: {k})" for k in known if k not in data]
    what += [f"a key is unknown (key: {k})" for k in sorted(set(data) - set(known))]
    if "format" in data and (type(data["format"]) is not int or data["format"] != 1):
        what.append("format is not 1 (key: format)")
    if not isinstance(data.get("topic", stem), str):
        what.append("a value has the wrong type (key: topic)")
    elif data.get("topic", stem) != stem:
        what.append("the topic is not the file's name (key: topic)")
    return what


def _rows(data: dict) -> list[dict] | None:
    rows = data.get("patterns", [])
    good = isinstance(rows, list) and all(isinstance(r, dict) for r in rows)
    return rows if good else None


def engine_key(name: str) -> str:
    """An engine's name as it is compared: in any case, its words one space apart."""
    return " ".join(name.split()).casefold()


def _keys(row: dict, known: tuple[str, ...], table: str = "") -> list[str]:
    """The missing and the unknown keys of one file, or of one row of TABLE."""
    at = f"{table}." if table else ""
    what = [f"a key is missing (key: {at}{k})" for k in known if k not in row]
    return what + [f"a key is unknown (key: {at}{k})" for k in sorted(set(row) - set(known))]


def _family_problem(value: object, key: str) -> str | None:
    if not isinstance(value, str):
        return f"{WRONG_TYPE} (key: {key})"
    return None if value in ENGINES else f"a family is unknown (key: {key})"


def _table_rows(data: dict, key: str) -> list[dict] | None:
    """The rows of one list of tables; None when it is no list, is empty or holds another type."""
    rows = data[key]
    good = isinstance(rows, list) and rows and all(isinstance(r, dict) for r in rows)
    return rows if good else None


def _twice(rows: list[dict], key: str) -> bool:
    names = [engine_key(row[key]) for row in rows if isinstance(row.get(key), str)]
    return len(names) != len(set(names))


def _profile_rows(rows: list[dict], table: str) -> list[str]:
    texts = ("id", "text", *PROFILE[table], "source")
    what = []
    for row in rows:
        what += _keys(row, texts, table)
        found = {k: _text_problem(k, row[k], table) for k in texts if k in row}
        if "held" in found and not found["held"] and row["held"] not in HELD:
            found["held"] = f"a value is out of form (key: {table}.held)"
        what += [line for line in found.values() if line]
    if _twice(rows, "id"):
        what.append(f"an id is used twice (key: {table}.id)")
    return what


def profile_problems(data: dict, stem: str) -> list[str]:
    """Rule 4: one engine profile's keys, types and form."""
    what = _keys(data, ("format", "family", *PROFILE))
    if "format" in data and (type(data["format"]) is not int or data["format"] != 1):
        what.append("format is not 1 (key: format)")
    if "family" in data:
        if problem := _family_problem(data["family"], "family"):
            what.append(problem)
        elif data["family"] != stem:
            what.append("the family is not the file's name (key: family)")
    for table in (t for t in PROFILE if t in data):
        rows = _table_rows(data, table)
        what += [f"{WRONG_TYPE} (key: {table})"] if rows is None else _profile_rows(rows, table)
    return what


def table_problems(data: dict) -> list[str]:
    """Rule 4: the closed engine table's keys, types and form."""
    what = _keys(data, ("engine",))
    if "engine" not in data:
        return what
    rows = _table_rows(data, "engine")
    if rows is None:
        return [*what, f"{WRONG_TYPE} (key: engine)"]
    for row in rows:
        what += _keys(row, ("name", "family"), "engine")
        if "name" in row and (problem := _text_problem("name", row["name"], "engine")):
            what.append(problem)
        if "family" in row and (problem := _family_problem(row["family"], "engine.family")):
            what.append(problem)
    if _twice(rows, "name"):
        what.append("an engine name is used twice (key: engine.name)")
    return what


def _flagged(text: str) -> list[str]:
    return [
        f"a line holds what the data guard flags {hit.kind} (key: line)" for hit in scan_text(text)
    ]


def engine_findings(folder: Path) -> list[str]:
    """Rule 4: the problems of each file of the engine FOLDER; a missing folder has none."""
    out: list[str] = []
    for path in sorted(folder.glob("*.toml")):
        try:
            text = path.read_text(encoding="utf-8")
            data = tomllib.loads(text)
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
            out.append(f"rule 4: {ENGINE_FOLDER}/{path.name}: the file is not TOML (key: file)")
            continue
        is_table = path.name == ENGINE_TABLE
        what = table_problems(data) if is_table else profile_problems(data, path.stem)
        out += [f"rule 4: {ENGINE_FOLDER}/{path.name}: {line}" for line in what + _flagged(text)]
    return out


def findings(root: Path, files: list[tuple[str, Path]], engines: Path | None = None) -> list[str]:
    """The problems of FILES in their order, each id once across them all, then those of the
    ENGINES folder when it is given. ROOT is unused: every path is given (kept for the form of the
    step's checks)."""
    del root
    out: list[str] = []
    ids: set[str] = set()
    for layer, path in files:
        try:
            text = path.read_text(encoding="utf-8")
            data = tomllib.loads(text)
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
            out.append(f"rule 3: {label(layer, path)}: the file is not TOML (key: file)")
            continue
        what = _head(data, path.stem)
        rows = _rows(data)
        if rows is None:
            what.append("a value has the wrong type (key: patterns)")
        for row in rows or []:
            what += pattern_problems(row, () if layer in OWN_LAYERS else PACK_KEYS)
            if isinstance(row.get("id"), str):
                if row["id"] in ids:
                    what.append("a pattern id is used twice (key: patterns.id)")
                ids.add(row["id"])
        what += _flagged(text)
        out += [f"rule 3: {label(layer, path)}: {line}" for line in what]
    out += engine_findings(engines) if engines is not None else []
    return list(dict.fromkeys(out))


def cmd_check(root: Path) -> int:
    files = [("agk-core", p) for p in sorted((root / FOLDER).glob("*.toml"))]
    found = findings(root, files, root / ENGINE_FOLDER)
    for line in found:
        print(f"FAIL {NAME}: {line}")
    if found:
        return 1
    count = sum(len(tomllib.loads(p.read_text(encoding="utf-8"))["patterns"]) for _, p in files)
    print(f"ok {NAME} ({len(files)} topics, {count} patterns)")
    return 0


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = list(sys.argv[1:] if argv is None else argv)
    root = Path(args[1]) if args[:1] == ["--root"] and len(args) == 2 else None
    if root is None and args:
        print("usage: check_data_patterns.py [--root DIR]", file=sys.stderr)
        return 2
    return run(NAME, lambda: cmd_check(root or repo_root()))


if __name__ == "__main__":
    sys.exit(main())
