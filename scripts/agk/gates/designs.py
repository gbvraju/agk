# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The `designs` step (SPEC-0073 rule 8; REQ-080; brief #2399, ADR-0990).

The newest stack record (`docs/adr/<n>-stack-options.md`, by number) of a project whose composed
`[architecture]` layers are more than one, or one other than `src`, holds a `## Designs compared`
section with one line per layer: `- <layer> layer: chosen: <design>; rejected: <design> (<why>)`,
or with `[quality] designs = 1` `- <layer> layer: chosen: <design>; one design (designs = 1)`. The
step fails: no section; a layer with no line; a bullet not in the form; with `designs = 2` a
`rejected:` empty or the same as `chosen:`; a line naming a layer the playbook does not have, or a
layer twice; and with the single default layer `src` (or none) a section that holds a line. An
indented line continues its bullet; CRLF reads as lines. A refused `[quality]` table fails with
`config.quality_settings`' refusal. Each failure names `SPEC-0073 rule 8`, the path class
`docs/adr/` and the key (`quality.designs` or `architecture.layers`), never a layer, design or file
(principle 8). Not run with no record (`no stack options yet`); an Accepted record is a note until
its next edit sets it back to Proposed (`Q-2399-2`, brief answers 2 and 7, as amendment 236 holds
`QUALITY_SECTIONS`), so a playbook layer added after acceptance never fails it at once. It applies
where a work type is declared or a stack record exists, so the kit's own output is unchanged.
`engines.py stack-check` calls `problems`. Files only: no network. Installed; it imports only
installed modules; the runner's interface of `scripts/agk/gates/` (`RULE`, `check`, `skipped`,
`applies`).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # isolated mode (-I) leaves it off

from playbook_format import declaration  # noqa: E402

import config  # noqa: E402
from gates import layers  # noqa: E402

CLASS = "docs/adr/"
RECORD = re.compile(r"^(\d{4})-stack-options\.md$")
HEADING = "## Designs compared"
DESIGNS = "(setting: quality.designs)"
LAYERS = "(setting: architecture.layers)"
RULE = f"SPEC-0073 rule 8: the stack record lacks a design comparison per layer {DESIGNS}"
NO_SECTION = f"SPEC-0073 rule 8: the stack record has no Designs compared section {DESIGNS}"
NO_LINE = f"SPEC-0073 rule 8: a layer has no line under Designs compared {LAYERS}"
FORM = f"SPEC-0073 rule 8: a Designs compared line is not in its form {DESIGNS}"
REJECTED = f"SPEC-0073 rule 8: a Designs compared line lacks a rejected design {DESIGNS}"
UNKNOWN = f"SPEC-0073 rule 8: a Designs compared line names no layer of the playbook {LAYERS}"
TWICE = f"SPEC-0073 rule 8: a layer has two lines under Designs compared {LAYERS}"
NOT_EMPTY = f"SPEC-0073 rule 8: one default layer needs an empty Designs compared {LAYERS}"
NO_RECORD = "no stack options yet"
HELD = f"an Accepted stack record is a note until its next edit {DESIGNS}"
LINE = re.compile(r"^- (?P<layer>\S.*?) layer: chosen: (?P<chosen>.*?); (?P<rest>.*)$")
ONE = "one design (designs = 1)"
WHY = re.compile(r"\s*\([^()]*\)\s*$")
ACCEPTED = re.compile(r"(?m)^- Status: Accepted\s*$")


def newest(root: Path) -> Path | None:
    """The stack record with the highest ADR number, or None."""
    found = sorted(
        (int(m.group(1)), p)
        for p in (root / "docs" / "adr").glob("*-stack-options.md")
        if (m := RECORD.match(p.name))
    )
    return found[-1][1] if found else None


def section(text: str) -> list[str] | None:
    """The bullets of `## Designs compared` (an indented line continues its bullet), or None
    with no such section."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if HEADING not in (ln.rstrip() for ln in lines):
        return None
    start = [ln.rstrip() for ln in lines].index(HEADING) + 1
    bullets: list[str] = []
    for raw in lines[start:]:
        if raw.startswith("## "):
            break
        if raw.startswith("- "):
            bullets.append(raw.strip())
        elif bullets and raw[:1].isspace() and raw.strip():
            bullets[-1] += " " + raw.strip()
    return bullets


def names(root: Path) -> list[str]:
    """The composed layers' names; none, or `src` alone, need no line."""
    found = [name for name, _ in layers.architecture(root)[0]]
    return [] if found in ([], ["src"]) else found


def applies(root: Path) -> bool:
    return declaration(Path(root))[0] is not None or newest(Path(root)) is not None


def skipped(root: Path) -> str | None:
    path = newest(Path(root))
    if path is None:
        return NO_RECORD
    text = path.read_text(encoding="utf-8", errors="replace")
    return HELD if ACCEPTED.search(text) else None  # a Proposed record is always checked


def same(chosen: str, rejected: str) -> bool:
    def bare(s: str) -> str:
        return " ".join(WHY.sub("", s).split()).casefold()

    return bare(chosen) == bare(rejected)


def line_problems(bullet: str, count: int) -> tuple[str | None, str | None]:
    """(the layer named, or None when out of form; the failure, or None)."""
    m = LINE.match(bullet)
    if m is None:
        return None, FORM
    layer, chosen, rest = m.group("layer"), m.group("chosen").strip(), m.group("rest").strip()
    if not chosen:
        return layer, FORM
    if rest == ONE:
        return layer, REJECTED if count >= 2 else None
    if not rest.startswith("rejected:"):
        return layer, FORM
    rejected = rest[len("rejected:") :].strip()
    if not WHY.sub("", rejected).strip() or same(chosen, rejected):
        return layer, REJECTED
    return layer, None


def refused(root: Path) -> str | None:
    """`config.quality_settings`' refusal (naming its key, never the value), or None."""
    try:
        config.quality_settings(Path(root))
    except config.QualitySettingError as refusal:
        return str(refusal)
    return None


def problems(root: Path) -> list[str]:
    """The failure lines of the newest record (empty with none); the runner's `check` and
    `engines.py stack-check` read the same."""
    root = Path(root)
    try:
        count = config.quality_settings(root)["designs"]
    except config.QualitySettingError as refused:
        return [str(refused)]
    path = newest(root)
    if path is None:
        return []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return [FORM]
    bullets, wanted = section(text), names(root)
    if not wanted:
        return [NOT_EMPTY] if bullets else []
    if bullets is None:
        return [NO_SECTION]
    out: list[str] = []
    seen: list[str] = []
    for bullet in bullets:
        layer, problem = line_problems(bullet, count)
        if problem:
            out.append(problem)
        if layer is None:
            continue
        if layer not in wanted:
            out.append(UNKNOWN)
        elif layer in seen:
            out.append(TWICE)
        seen.append(layer)
    out += [NO_LINE for name in wanted if name not in seen]
    return out


def check(root: Path, playbook: dict[str, Any]) -> list[tuple[str, str]]:
    """The runner's interface: (rule, path class) of each failure."""
    return [(p, CLASS) for p in problems(root)]
