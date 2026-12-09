# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The `tool-contracts` step of the mcp-server `tool-schema-contract-tests` and `permission-scopes`
gates (SPEC-0038 rule 10, SPEC-0072 rules 2, 3 and 7; brief #2382, ADR-0986; REQ-079).

A tool contract is one JSON file per tool under `contracts/tools/`: an object with a `name`, a
`description` and an object `inputSchema`, the shape of a tool's definition in the protocol
(verify, Q-pf-c-1), `outputSchema` optional, and a top-level `x-scopes` list. For
`tool-schema-contract-tests` (and any id the step is not told of) the step fails a folder with no
file; a file that does not parse as a JSON object (every file under the folder is read, never
skipped); a file lacking one of the three keys; a second file with a `name` already seen; and a file
no `[testing] map` entry of `agk.toml` covers by its `code` with a non-empty `tests`. For
`permission-scopes` it fails a folder with no file; a file whose `x-scopes` is not a non-empty list
of non-empty strings, or holds `none` beside another scope (Q-pf-c-2); and a file with a wildcard
(`*` anywhere in an entry). Not run while the architecture record `docs/architecture.md` is absent
(`no foundation yet`, as `injection-set`). `counts` gives the failures per file (a folder with no
file counts on the folder) for the adopt baseline (SPEC-0072 rule 7). A malformed `[testing]`
setting is refused naming it (`impact.testing_table`). Each failure names the rule, the path class
and the key, never a tool, scope or file (principle 8). Files only: no network.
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

FOLDER = "contracts/tools/"
SCOPES_GATE = "permission-scopes"
KEY = "x-scopes"
NO_SCOPE = "none"

MISSING = "SPEC-0038 rule 10: the tool contract folder holds no tool file"
UNPARSED = "SPEC-0038 rule 10: a tool file is not a JSON object"
KEYS = "SPEC-0038 rule 10: a tool file lacks a key of the tool definition"
DUPLICATE = "SPEC-0038 rule 10: two tool files give one tool name"
UNMAPPED = "SPEC-0038 rule 10: the testing map names no test for a tool file"
SCOPES = "SPEC-0038 rule 10: a tool file does not declare its scopes"
WILDCARD = "SPEC-0038 rule 10: a tool file declares a wildcard scope"

BY_GATE = True  # brief #2363 (ADR-0978): one step for both gates


def skipped(root: Path) -> str | None:
    return None if (Path(root) / layers.RECORD).is_file() else "no foundation yet"


def files(root: Path) -> list[str]:
    """Every file under the folder, relative to the root, forward slash, hidden ones left out."""
    base = Path(root) / FOLDER
    if not base.is_dir():
        return []
    out = []
    for path in sorted(base.rglob("*")):
        rel = path.relative_to(root).as_posix()
        hidden = any(p.startswith(".") or p == "__pycache__" for p in rel.split("/"))
        if path.is_file() and not hidden:
            out.append(rel)
    return out


def _load(path: Path) -> dict[str, Any] | None:
    try:
        body = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return None
    return body if isinstance(body, dict) else None


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _contract(body: dict[str, Any] | None, rel: str, seen: set[str], globs: list[str]) -> list:
    found = []
    if body is None:
        found.append((UNPARSED, FOLDER))
    else:
        missing = [k for k in ("name", "description") if not _text(body.get(k))]
        if not isinstance(body.get("inputSchema"), dict):
            missing.append("inputSchema")
        if missing:
            found.append((KEYS, f"{FOLDER}; key: {missing[0]}"))
        name = body.get("name")
        if isinstance(name, str) and _text(name):
            if name in seen:
                found.append((DUPLICATE, f"{FOLDER}; key: name"))
            seen.add(name)
    if not any(matches(rel, g) for g in globs):
        found.append((UNMAPPED, f"{FOLDER}; key: testing.map"))
    return found


def _scopes(body: dict[str, Any] | None) -> list[tuple[str, str]]:
    held = body.get(KEY) if body is not None else None
    where = f"{FOLDER}; key: {KEY}"
    if not isinstance(held, list) or not held or not all(_text(s) for s in held):
        return [(SCOPES, where)]
    if NO_SCOPE in held and len(held) > 1:
        return [(SCOPES, where)]
    if any("*" in s for s in held):
        return [(WILDCARD, where)]
    return []


def problems(root: Path, gate: str) -> list[tuple[str, str, str]]:
    """(file, or the folder when it holds none; rule; path class and key) of each failure."""
    table = testing_table(root)  # refuses a malformed `[testing]` setting, naming it
    globs = [e["code"] for e in (table or {}).get("map", []) if e.get("tests")]
    found = files(root)
    if not found:
        return [(FOLDER, MISSING, FOLDER)]
    out: list[tuple[str, str, str]] = []
    seen: set[str] = set()
    for rel in found:
        body = _load(Path(root) / rel)
        each = _scopes(body) if gate == SCOPES_GATE else _contract(body, rel, seen, globs)
        out += [(rel, rule, cls) for rule, cls in each]
    return out


def counts(
    root: Path, playbook: dict[str, Any], gate: str = "tool-schema-contract-tests"
) -> dict[str, int]:
    return dict(Counter(where for where, _, _ in problems(root, gate)))


def check(
    root: Path, playbook: dict[str, Any], gate: str = "tool-schema-contract-tests"
) -> list[tuple[str, str]]:
    """The runner's interface: (rule, path class) of each failure, one line each, none on a pass."""
    return list(dict.fromkeys((rule, cls) for _, rule, cls in problems(root, gate)))
