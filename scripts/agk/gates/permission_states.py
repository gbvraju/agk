# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The `permission-states` step (mobile gate `permission-states`; SPEC-0038 rule 10 by amendment
302, SPEC-0072 rule 3; brief #2361, ADR-0976).

Fails while a screen of `docs/design/inventory.md` asks a phone permission (`- Permission <name>:
<purpose>`) with no purpose, or has no drawn denied state (`- State denied: yes`), read by
`design_inventory.permission_problems`, the inventory check's own reader. Its own step, beside the
`design` step's offline check, so each failure is named under one gate. Not run while there is no
inventory; a screen that asks no permission passes. `counts` gives the problems per file, so an
adopted project's first run holds them on its baseline (SPEC-0072 rule 7). A failure names the rule
and the path class, never a screen, a permission or a value (principle 8). Files only: no network.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import design_inventory

RULE = "SPEC-0038 rule 10: a phone permission of a screen has no purpose or no drawn denied state"
CLASS = "docs/design/"


def skipped(root: Path) -> str | None:
    if not (Path(root) / design_inventory.INVENTORY).is_file():
        return f"no screen inventory (path class: {CLASS})"
    return None


def counts(root: Path, playbook: dict[str, Any]) -> dict[str, int]:
    found = len(design_inventory.permission_problems(Path(root)))
    return {design_inventory.INVENTORY: found} if found else {}


def check(root: Path, playbook: dict[str, Any]) -> list[tuple[str, str]]:
    return [(RULE, CLASS)] if counts(root, playbook) else []
