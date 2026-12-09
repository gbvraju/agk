# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The `agent-contracts` step of the multi-agent `role-handoff-contracts` gate (SPEC-0038 rule 10,
SPEC-0072 rules 2, 3 and 7; brief #2383, ADR-0987; REQ-079).

A role contract is one JSON file per role under `contracts/agents/roles/`: an object with a `name`,
an object `inputSchema` and an object `outputSchema`. A handoff contract is one JSON file per
handoff under `contracts/agents/handoffs/`: an object with `from` and `to`, each the `name` of a
role file, and an object `payloadSchema` (Q-pf-d-2). The step fails a role folder with no file; two
or more role files and no handoff file; a file that does not parse as a JSON object (every file
under a folder is read, never skipped); a file lacking a key; a handoff whose `from` or `to` names
no role; a second role file with a `name` already seen; and a file no `[testing] map` entry of
`agk.toml` covers by its `code` with a non-empty `tests`. A single role needs no handoff, a handoff
back to the same role is allowed, and a role named by no handoff passes (Q-pf-d-3: reach is read in
the trace-based evaluation). Not run while the architecture record `docs/architecture.md` is absent
(`no foundation yet`). `counts` gives the failures per file (a folder failing as a whole counts on
the folder) for the adopt baseline (SPEC-0072 rule 7). A malformed `[testing]` setting is refused
naming it (`impact.testing_table`). Each failure names the rule, the path class and the key, never a
role or file (principle 8). Files only: no network.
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

ROLES = "contracts/agents/roles/"
HANDOFFS = "contracts/agents/handoffs/"
ROLE_KEYS = ("inputSchema", "outputSchema")
HANDOFF_KEYS = ("payloadSchema",)

NO_ROLE = "SPEC-0038 rule 10: the role contract folder holds no role file"
NO_HANDOFF = "SPEC-0038 rule 10: two or more roles and no handoff file"
UNPARSED = "SPEC-0038 rule 10: a contract file is not a JSON object"
KEYS = "SPEC-0038 rule 10: a contract file lacks a key"
UNKNOWN = "SPEC-0038 rule 10: a handoff names no role file"
DUPLICATE = "SPEC-0038 rule 10: two role files give one role name"
UNMAPPED = "SPEC-0038 rule 10: the testing map names no test for a contract file"


def skipped(root: Path) -> str | None:
    return None if (Path(root) / layers.RECORD).is_file() else "no foundation yet"


def files(root: Path, folder: str) -> list[str]:
    """Every file under `folder`, relative to the root, forward slash, hidden ones left out."""
    base = Path(root) / folder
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


def _lacks(body: dict[str, Any], texts: tuple[str, ...], objects: tuple[str, ...]) -> list[str]:
    return [k for k in texts if not _text(body.get(k))] + [
        k for k in objects if not isinstance(body.get(k), dict)
    ]


def problems(root: Path) -> list[tuple[str, str, str]]:
    """(file, or the folder when it fails as a whole; rule; path class and key) of each failure."""
    table = testing_table(root)  # refuses a malformed `[testing]` setting, naming it
    globs = [e["code"] for e in (table or {}).get("map", []) if e.get("tests")]
    roles, handoffs = files(root, ROLES), files(root, HANDOFFS)
    if not roles:
        return [(ROLES, NO_ROLE, ROLES)]
    out: list[tuple[str, str, str]] = []
    if len(roles) > 1 and not handoffs:
        out.append((HANDOFFS, NO_HANDOFF, HANDOFFS))
    names: set[str] = set()
    for rel in roles:
        body = _load(Path(root) / rel)
        if body is None:
            out.append((rel, UNPARSED, ROLES))
        else:
            lacking = _lacks(body, ("name",), ROLE_KEYS)
            if lacking:
                out.append((rel, KEYS, f"{ROLES}; key: {lacking[0]}"))
            if _text(body.get("name")):
                if body["name"] in names:
                    out.append((rel, DUPLICATE, f"{ROLES}; key: name"))
                names.add(body["name"])
    for rel in handoffs:
        body = _load(Path(root) / rel)
        if body is None:
            out.append((rel, UNPARSED, HANDOFFS))
            continue
        lacking = _lacks(body, ("from", "to"), HANDOFF_KEYS)
        if lacking:
            out.append((rel, KEYS, f"{HANDOFFS}; key: {lacking[0]}"))
        for key in ("from", "to"):
            if _text(body.get(key)) and body[key] not in names:
                out.append((rel, UNKNOWN, f"{HANDOFFS}; key: {key}"))
    for rel in roles + handoffs:
        if not any(matches(rel, g) for g in globs):
            folder = ROLES if rel.startswith(ROLES) else HANDOFFS
            out.append((rel, UNMAPPED, f"{folder}; key: testing.map"))
    return out


def counts(root: Path, playbook: dict[str, Any]) -> dict[str, int]:
    return dict(Counter(where for where, _, _ in problems(root)))


def check(root: Path, playbook: dict[str, Any]) -> list[tuple[str, str]]:
    """The runner's interface: (rule, path class) of each failure, one line each, none on a pass."""
    return list(dict.fromkeys((rule, cls) for _, rule, cls in problems(root)))
