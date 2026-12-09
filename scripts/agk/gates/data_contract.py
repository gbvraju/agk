# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The `data-contract` step of the data-pipeline `data-contract` and `reconciliation-declared`
gates (SPEC-0038 rule 10, SPEC-0072 rules 2, 3 and 7; brief #2381, ADR-0985; REQ-079).

A data contract is one JSON Schema file (`*.json`, ADR-0677) per table or stream: sources under
`contracts/data/source/`, targets under `contracts/data/target/`. For `data-contract` (and any id
the step is not told of) the step fails a side with no file, a file that does not parse or is not an
object with a non-empty `properties`, a property with no `type`, and a file no `[testing] map` entry
of `agk.toml` covers by its `code`. For `reconciliation-declared` it fails a side with no file and a
file whose top-level `x-reconciliation` list does not hold both `row-count` and `checksum`. A `$ref`
is never resolved; a YAML file, or a file outside both sides, is not read. Not run while the
architecture record `docs/architecture.md` is absent (`no foundation yet`, as `injection-set`).
`counts` gives the failures per file (a missing side counts on its folder) for the adopt baseline
(SPEC-0072 rule 7). A malformed `[testing]` setting is refused naming it (`impact.testing_table`).
Each failure names the rule, the path class and the key, never a field, table or file (principle
8). Files only: no network.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # isolated mode (-I) leaves it off

from common import CheckError  # noqa: E402,F401  (re-exported: the refusal of `testing`)
from impact import matches, testing_table  # noqa: E402

from gates import layers  # noqa: E402

SIDES = ("contracts/data/source/", "contracts/data/target/")
RECONCILE_GATE = "reconciliation-declared"
NEEDED = ("row-count", "checksum")
KEY = "x-reconciliation"

RULE = "SPEC-0038 rule 10: the data contract"
MISSING = "SPEC-0038 rule 10: a side of the data contract holds no contract file"
PROPERTIES = "SPEC-0038 rule 10: a contract file is not a JSON object with fields"
TYPE = "SPEC-0038 rule 10: a field of a contract file has no type"
UNMAPPED = "SPEC-0038 rule 10: the testing map names no test for a contract file"
RECONCILE = "SPEC-0038 rule 10: a contract file does not declare row-count and checksum"

BY_GATE = True  # brief #2363 (ADR-0978): one step for both gates


def skipped(root: Path) -> str | None:
    return None if (Path(root) / layers.RECORD).is_file() else "no foundation yet"


def files(root: Path, side: str) -> list[str]:
    """The contract files of a side, relative to the root, forward slash, hidden ones left out."""
    base = Path(root) / side
    if not base.is_dir():
        return []
    out = []
    for path in sorted(base.rglob("*.json")):
        rel = path.relative_to(root).as_posix()
        hidden = any(p.startswith(".") or p == "__pycache__" for p in rel.split("/"))
        if path.is_file() and not hidden:
            out.append(rel)
    return out


def _load(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return None


def _typed(field: object) -> bool:
    kind = field.get("type") if isinstance(field, dict) else None
    if isinstance(kind, str):
        return bool(kind.strip())
    return isinstance(kind, list) and bool(kind) and all(isinstance(k, str) and k for k in kind)


def _contract(root: Path, rel: str, side: str, globs: list[str]) -> list[tuple[str, str]]:
    found = []
    body = _load(Path(root) / rel)
    fields = body.get("properties") if isinstance(body, dict) else None
    if not isinstance(fields, dict) or not fields:
        found.append((PROPERTIES, f"{side}; key: properties"))
    elif not all(_typed(f) for f in fields.values()):
        found.append((TYPE, f"{side}; key: type"))
    if not any(matches(rel, g) for g in globs):
        found.append((UNMAPPED, f"{side}; key: testing.map"))
    return found


def _reconciled(root: Path, rel: str, side: str) -> list[tuple[str, str]]:
    body = _load(Path(root) / rel)
    held = body.get(KEY) if isinstance(body, dict) else None
    if isinstance(held, list) and all(n in held for n in NEEDED):
        return []
    return [(RECONCILE, f"{side}; key: {KEY}")]


def problems(root: Path, gate: str) -> list[tuple[str, str, str]]:
    """(file, or the side when it holds none; rule; path class and key) of each failure."""
    table = testing_table(root)  # refuses a malformed `[testing]` setting, naming it
    globs = [e["code"] for e in (table or {}).get("map", []) if e.get("tests")]
    out = []
    for side in SIDES:
        found = files(root, side)
        if not found:
            out.append((side, MISSING, side))
        for rel in found:
            each = (
                _reconciled(root, rel, side)
                if gate == RECONCILE_GATE
                else (_contract(root, rel, side, globs))
            )
            out += [(rel, rule, cls) for rule, cls in each]
    return out


def counts(root: Path, playbook: dict[str, Any], gate: str = "data-contract") -> dict[str, int]:
    return dict(Counter(where for where, _, _ in problems(root, gate)))


def check(
    root: Path, playbook: dict[str, Any], gate: str = "data-contract"
) -> list[tuple[str, str]]:
    """The runner's interface: (rule, path class) of each failure, one line each, none on a pass."""
    return list(dict.fromkeys((rule, cls) for _, rule, cls in problems(root, gate)))
