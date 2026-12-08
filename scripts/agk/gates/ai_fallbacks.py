# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The `ai-fallbacks` step of the `fallbacks-tested` gate (SPEC-0038 rule 10 as amendment 300
proposes; brief #2359, ADR-0974; REQ-079).

The fallback tests are the files under `<first test_dirs entry>/ai/` (`tests/ai/` by default),
other than a README. Offline, the step fails when there is none, or when no `[testing] map` entry
of `agk.toml` has a `tests` glob that matches one. It is the second half of the `ai-feature` step:
a separate step so that the runner prints each failure once, under its own gate. Not run while
`docs/architecture.md` is absent (`no foundation yet`). A `test_dirs` value that is not a list of
folders is refused naming `test_dirs`. `counts` holds a failure on an adopted tree's baseline
(SPEC-0072 rule 7). A failure names the rule and the path class, never a file. Files only.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # isolated mode (-I) leaves it off

from impact import matches, testing_table  # noqa: E402

from gates import ai_feature, injection_set  # noqa: E402

FOLDER = "ai"
RULE = "SPEC-0038 rule 10: the fallback tests"
NO_TESTS = "SPEC-0038 rule 10: the fallback tests are missing"
UNMAPPED = "SPEC-0038 rule 10: the testing map names no fallback test"

skipped = ai_feature.skipped


def problems(root: Path) -> list[tuple[str, str]]:
    root = Path(root)
    first = injection_set.folders(root)[0]  # refuses a bad `test_dirs`, naming it
    table = testing_table(root)  # refuses a malformed `[testing]` setting, naming it
    where = f"{first}/{FOLDER}/"
    base = root / first / FOLDER
    files = [
        p.relative_to(root).as_posix()
        for p in sorted(base.rglob("*") if base.is_dir() else [])
        if p.is_file()
        and not p.name.lower().startswith("readme")
        and not any(x.startswith(".") or x == "__pycache__" for x in p.relative_to(base).parts)
    ]
    if not files:
        return [(NO_TESTS, f"{where}; setting: test_dirs")]
    globs = [g for entry in (table or {}).get("map", []) for g in entry["tests"]]
    if not any(matches(rel, g) for rel in files for g in globs):
        return [(UNMAPPED, f"{where}; setting: testing.map")]
    return []


def counts(root: Path, playbook: dict[str, Any]) -> dict[str, int]:
    found = problems(root)
    return {found[0][1].split(";")[0]: 1} if found else {}


def check(root: Path, playbook: dict[str, Any]) -> list[tuple[str, str]]:
    """The runner's interface: (rule, path class) of each failure, none when the step passes."""
    return problems(root)
