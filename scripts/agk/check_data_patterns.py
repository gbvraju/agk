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
fails. Run alone it reads `DIR/config/data-patterns/` only and prints those lines as
`FAIL data-patterns:` or `ok data-patterns (<n> topics, <m> patterns)`. Standard library,
`common.py` and the data guard (`guard.py`) only; reads files only: no network, no model.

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


def label(layer: str, path: Path) -> str:
    """The path class a line names: the kit's or project's file, or the pack's folder."""
    return f"{FOLDER}/{path.name}" if layer in OWN_LAYERS else f"config/packs/{layer}"


def _dated(source: str) -> bool:
    found = SOURCE.match(source) or TITLED.match(source)
    try:
        return bool(found and datetime.date.fromisoformat(found.group(1)))
    except ValueError:
        return False


def _text_problem(key: str, value: object) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return f"a value has the wrong type (key: patterns.{key})"
    if key == "source":
        good, what = _dated(value), "a source has no access date or is out of form"
    else:
        good = bool(SLUG.match(value)) if key == "id" else "\n" not in value
        what = "a value is out of form"
    return None if good else f"{what} (key: patterns.{key})"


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


def findings(root: Path, files: list[tuple[str, Path]]) -> list[str]:
    """The problems of FILES in their order, each id once across them all. ROOT is unused: every
    path is given (kept for the form of the step's checks)."""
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
        what += [
            f"a line holds what the data guard flags {hit.kind} (key: line)"
            for hit in scan_text(text)
        ]
        out += [f"rule 3: {label(layer, path)}: {line}" for line in what]
    return list(dict.fromkeys(out))


def cmd_check(root: Path) -> int:
    files = [("agk-core", p) for p in sorted((root / FOLDER).glob("*.toml"))]
    found = findings(root, files)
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
