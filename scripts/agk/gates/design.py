# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The `design` step (mobile gate `offline-states`; SPEC-0037 rule 3, SPEC-0072 rule 3; brief #2178,
ADR-0902).

Fails while a screen of `docs/design/inventory.md` has no drawn offline state (`- State offline:
yes`), read by `design_inventory.offline_problems`, the inventory check's own reader. Not run
while there is no inventory. `counts` gives the screens per file, so an adopted project's first
run holds them on its baseline (SPEC-0072 rule 7). A failure names the rule and the path class,
never a screen or a value (principle 8). Files only: no network.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import design_inventory

RULE = "SPEC-0037 rule 3: a screen of the inventory has no drawn offline state"
CLASS = "docs/design/"


def skipped(root: Path) -> str | None:
    if not (Path(root) / design_inventory.INVENTORY).is_file():
        return f"no screen inventory (path class: {CLASS})"
    return None


def counts(root: Path, playbook: dict[str, Any]) -> dict[str, int]:
    found = len(design_inventory.offline_problems(Path(root)))
    return {design_inventory.INVENTORY: found} if found else {}


def check(root: Path, playbook: dict[str, Any]) -> list[tuple[str, str]]:
    return [(RULE, CLASS)] if counts(root, playbook) else []
