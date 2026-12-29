# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The store family of a project (SPEC-0075 rule 4; REQ-082 AC1; brief #2673, ADR-1085).
Installed: `kit/manifest.json` lists it in `verbatim`.

`family(root)` reads the chosen option's `Parts:` of the one Accepted stack record (`gates/pins.py`)
and gives the family of the first part whose name has a row in the closed table
`config/data-engines/engines.toml`, compared in any case; `not known yet` when no part has one, and
`none` with no work type or no Accepted record. An engine is never guessed and no setting names it.
`check_data_patterns.py` checks the table, so a row out of form is skipped here, never a family.
Reads files only: no network, no model.

    python3 scripts/agk/data_engines.py [--root DIR]

Prints `data-engines: <family>`, `data-engines: not known yet` or `data-engines: none`.
Exit 0 ok, 1 a refused `[kit]` setting, 2 usage.
"""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import kit_root
from check_data_patterns import ENGINES, engine_key
from common import CheckError, repo_root, run, utf8_output
from gates import pins

NAME = "data-engines"
TABLE = "config/data-engines/engines.toml"
UNKNOWN = "not known yet"
NONE = "none"


def table(root: Path) -> dict[str, str]:
    """engine name (`engine_key`) -> family of each row in form of the kit's own table."""
    try:
        data = tomllib.loads(kit_root.kit_file(root, TABLE).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return {}
    rows = data.get("engine")
    return {
        engine_key(row["name"]): row["family"]
        for row in (rows if isinstance(rows, list) else [])
        if isinstance(row, dict)
        and isinstance(row.get("name"), str)
        and row.get("family") in ENGINES
    }


def family(root: Path) -> str:
    """The family of the first part with a row, `UNKNOWN` with none, `NONE` with no chosen stack.
    It reads `pins.chosen_parts`, not `pins.chosen`, which gives nothing for an option with two
    runtimes or with one the pins step does not read."""
    root = Path(root)
    parts = pins.chosen_parts(pins.records(root) or [])
    if parts is None:
        return NONE
    known = table(root)
    names = (engine_key(name) for name, _, _ in parts)
    return next((known[name] for name in names if name in known), UNKNOWN)


def cmd_show(root: Path) -> int:
    try:
        found = family(root)
    except kit_root.Refused as exc:
        raise CheckError(str(exc)) from None
    print(f"{NAME}: {found}")
    return 0


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = list(sys.argv[1:] if argv is None else argv)
    root = Path(args[1]) if args[:1] == ["--root"] and len(args) == 2 else None
    if root is None and args:
        print("usage: data_engines.py [--root DIR]", file=sys.stderr)
        return 2
    return run(NAME, lambda: cmd_show(root or repo_root()))


if __name__ == "__main__":
    sys.exit(main())
