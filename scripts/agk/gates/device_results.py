# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The `device-results` step (mobile; SPEC-0072 rule 3; REQ-062; brief #2179, ADR-0903).

The `device-matrix-results` gate reads `docs/test/device-results.md`, which `device_run.py` writes.
With a device matrix (`docs/test/device-matrix.md`; a missing one is the `device-matrix` step's to
name), it fails a missing results file or a matrix row with no result, a results file whose
`Matrix:` digest is not the matrix's (the results are older than the matrix), and a `fail` row. A
`not run` row is a note (`warn device-matrix-results: ...`), and fails only on a release run: the
`version` of `agk.toml` differs from the base's (as `project_tests.py` reads a release). `counts`
gives the failures per file, so an adopted project's first run holds them on its baseline
(SPEC-0072 rule 7). A failure names the rule and the path class, never a device or a value
(principle 8). Files and the local git only: no network.
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

from common import CheckError, git, resolve_base
from device_run import RESULTS, matrix_digest, read_results

from gates.device_matrix import COLUMNS, MATRIX, rows

RULE = "SPEC-0072 rule 3: the device matrix results are missing or failing"
NO_RESULT = "SPEC-0072 rule 3: a matrix row has no result; run device_run.py"
STALE = "SPEC-0072 rule 3: the device results are older than the matrix; run device_run.py"
FAILED = "SPEC-0072 rule 3: a device of the matrix failed its flows"
NOT_RUN_RELEASE = "SPEC-0072 rule 3: a matrix row is not run on a release run"
NOTED = "matrix rows not run"


def version(text: str | None) -> str | None:
    try:
        value = tomllib.loads(text or "").get("version")
    except tomllib.TOMLDecodeError:
        return None
    return value if isinstance(value, str) else None


def release_run(root: Path) -> bool:
    """True when `version` in `agk.toml` differs from the base's; False when no base resolves."""
    try:
        base = resolve_base(root, None)
    except CheckError:
        return False
    if base is None:
        return False
    try:
        now = (Path(root) / "agk.toml").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    return version(git(root, "show", f"{base}:agk.toml", check=False) or None) != version(now)


def state(root: Path) -> tuple[list[str], int]:
    """(the failures, the count of rows not run) of ROOT's results; nothing without a matrix."""
    root = Path(root)
    try:
        text = (root / MATRIX).read_text(encoding="utf-8")
        digest = matrix_digest(root)
    except (OSError, UnicodeDecodeError):
        return [], 0
    matrix = [r[0] for r in rows(text) if len(r) == COLUMNS and r[0]]
    try:
        head, found = read_results((root / RESULTS).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return ([NO_RESULT] if matrix else []), 0
    out: list[str] = []
    if head.get("Matrix") != digest:
        out.append(STALE)
    if any(device not in found for device in matrix):
        out.append(NO_RESULT)
    if any(found.get(device) == "fail" for device in matrix):
        out.append(FAILED)
    not_run = sum(1 for d in matrix if found.get(d, "").startswith("not run"))
    return out, not_run


def problems(root: Path) -> list[str]:
    out, not_run = state(root)
    if not_run and release_run(root):
        out.append(NOT_RUN_RELEASE)
    return out


def counts(root: Path, playbook: dict[str, Any]) -> dict[str, int]:
    found = len(problems(root))
    return {RESULTS: found} if found else {}


def check(root: Path, playbook: dict[str, Any]) -> list[tuple[str, str]]:
    return [(rule, RESULTS) for rule in dict.fromkeys(problems(root))]


def notes(root: Path, playbook: dict[str, Any]) -> list[str]:
    """One line naming how many matrix rows are not run, when the run is not a release run."""
    _, not_run = state(root)
    if not not_run or release_run(root):
        return []
    rows_word = "row" if not_run == 1 else "rows"
    return [f"{not_run} matrix {rows_word} not run (path class: docs/test/)"]
