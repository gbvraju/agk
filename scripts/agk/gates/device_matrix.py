# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The `device-matrix` step (mobile; SPEC-0038 rule 10, SPEC-0072 rule 3; brief #2178, ADR-0902).

Reads `docs/test/device-matrix.md`, a Markdown table whose first row is its header, one row per
device: `| <id> | android or ios | <size or model> | <OS version> | emulator or simulator or
device |` (an Android row is an emulator or a device, an iOS row a simulator or a device). Fails a
missing file, a row without five columns, an unknown platform or kind (naming the column), fewer
than `ANDROID_SIZES` Android rows of different sizes, and, when the project has an `ios/` folder,
no iOS row (`Q-2178-1`: the minimum is this module's, since the playbook format holds no number).
`counts` gives the failures per file, so an adopted project's first run holds them on its
baseline (SPEC-0072 rule 7). The file is read from the tree the gates run on: the product tree in
GitHub and local modes, the sidecar's tree in personal mode. A failure names the rule, the path
class and the column, never a value (principle 8). Files only: no network.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

MATRIX = "docs/test/device-matrix.md"
IOS_FOLDER = "ios"
KINDS = {"android": ("emulator", "device"), "ios": ("simulator", "device")}
ANDROID_SIZES = 2  # a small and a large screen (Q-2178-1)
COLUMNS = 5
RULE = "SPEC-0038 rule 10: the device matrix lists fewer than the playbook's minimum"
MISSING = "SPEC-0038 rule 10: the device matrix file is missing"
SHORT = "SPEC-0038 rule 10: the device matrix lists fewer than two Android sizes"
NO_IOS = "SPEC-0038 rule 10: no iOS row while an ios/ folder exists"
COLUMN = "SPEC-0038 rule 10: a matrix row is refused (column: {})"


def rows(text: str) -> list[list[str]]:
    """The cells of each table row after the header, the separator row skipped."""
    table = [ln.strip() for ln in text.splitlines() if ln.strip().startswith("|")]
    cells = [[c.strip() for c in ln.strip("|").split("|")] for ln in table[1:]]
    return [row for row in cells if not all(set(c) <= set("-: ") for c in row)]


def problems(root: Path) -> list[str]:
    path = Path(root) / MATRIX
    if not path.is_file():
        return [MISSING]
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return [MISSING]
    out: list[str] = []
    sizes: set[str] = set()
    ios = 0
    for row in rows(text):
        if len(row) != COLUMNS:
            out.append(COLUMN.format("columns"))
            continue
        platform, size, kind = row[1].lower(), row[2], row[4].lower()
        if platform not in KINDS:
            out.append(COLUMN.format("platform"))
        elif kind not in KINDS[platform]:
            out.append(COLUMN.format("kind"))
        elif platform == "android":
            sizes.add(size.lower())
        else:
            ios += 1
    if len(sizes) < ANDROID_SIZES:
        out.append(SHORT)
    if (Path(root) / IOS_FOLDER).is_dir() and not ios:
        out.append(NO_IOS)
    return out


def counts(root: Path, playbook: dict[str, Any]) -> dict[str, int]:
    found = len(problems(root))
    return {MATRIX: found} if found else {}


def check(root: Path, playbook: dict[str, Any]) -> list[tuple[str, str]]:
    return [(rule, MATRIX) for rule in dict.fromkeys(problems(root))]
