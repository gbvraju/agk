# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The visual review of a prototype version (SPEC-0037 rule 8, amendment 289; brief #2282).

Kit-only (never installed); `design.py review` uses it. A fresh read-only reviewer scores a
version's review screenshots against `kit/templates/design-review.md` (nine items, 0 to 2 each, of
18; brief #2296 answer 5 added the brand and tone, the guide's spacing and type, and one main action
per screen). The score is the version's README line `reviewed: <score>/18`, or `reviewed: not run`
as the writer leaves it; a line of 12 written before is read scaled to 18 (9 of 12 passes).
`next_step(root)` reads the lines of the versions written since the last signed-off one: a
review at or above `BAR`, or one that did not run, shows the person the latest version; one below
it asks for a new version, at most `MAX_ROUNDS`, after which the best is shown.
The review is advice: never a check failure and never a sign-off. Files only: no network, no model.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import design_prototype_check
import design_signoff
from common import CheckError

BAR = 13
TOP = 18
OLD_BAR, OLD_TOP = 9, 12  # a review line written before brief #2296
MAX_ROUNDS = 3
NOT_RUN = "not run"
LINE = re.compile(r"^reviewed: (?:(\d{1,2})/(12|18)|not run)$", re.M)
BAD_SCORE = "rule 8: --score is a whole number from 0 to 18, or not-run"
FROZEN = "rule 9: the version is signed off; its review line is not changed"
NO_VERSION = "rule 8: the version is not a prototype version folder"


def reviewed(folder: Path) -> int | str | None:
    """The score of FOLDER's `reviewed:` line, `not run`, or None when its README has none."""
    try:
        found = LINE.findall((folder / "README.md").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return None
    if not found:
        return None
    score, top = found[-1]
    if not score:
        return NOT_RUN
    return int(score) if top == str(TOP) else round(int(score) * TOP / OLD_TOP)


def set_review(root: Path, version: str, score: str) -> str:
    """Write VERSION's `reviewed:` line from SCORE (0 to 12 or `not-run`); return the line."""
    folder = root / design_prototype_check.PROTOTYPE / version
    readme = folder / "README.md"
    if not design_prototype_check.VERSION.match(version) or not readme.is_file():
        raise CheckError(NO_VERSION)
    if score == "not-run":
        line = f"reviewed: {NOT_RUN}"
    elif score.isdigit() and int(score) <= TOP:
        line = f"reviewed: {int(score)}/{TOP}"
    else:
        raise CheckError(BAD_SCORE)
    if design_signoff.signed_off(root, version):
        raise CheckError(FROZEN)
    text = readme.read_text(encoding="utf-8")
    text = LINE.sub(line, text) if LINE.search(text) else text.rstrip("\n") + f"\n\n{line}\n"
    readme.write_text(text, encoding="utf-8")
    return line


def next_step(root: Path) -> str:
    """What the steward does next with the latest version: revise it, or show the person."""
    found = design_prototype_check.versions(root)
    if not found:
        raise CheckError(NO_VERSION)
    rounds: list[tuple[str, int | str | None]] = []
    for version in found:
        if design_signoff.signed_off(root, version):
            rounds = []  # a sign-off ends the earlier rounds
        else:
            rounds.append((version, reviewed(root / design_prototype_check.PROTOTYPE / version)))
    if not rounds:
        return f"show {found[-1]}: signed off; a change is a new version"
    latest, score = rounds[-1]
    if score is None:
        return f"review {latest}: its README has no reviewed: line"
    if score == NOT_RUN:
        return f"show {latest}: the review did not run; say so to the person"
    if int(score) >= BAR:
        return f"show {latest}: reviewed {score}/{TOP}"
    scored = [(v, s) for v, s in rounds if isinstance(s, int)]
    if len(scored) < MAX_ROUNDS:
        return f"revise: write v{int(latest[1:]) + 1} from the findings (reviewed {score}/{TOP})"
    best, top = max(scored[-MAX_ROUNDS:], key=lambda item: item[1])
    return f"show {best}: the best of {MAX_ROUNDS} rounds, reviewed {top}/{TOP}, with its findings"
