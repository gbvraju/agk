# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The `ai-feature` step of the `ai-record` gate (SPEC-0038 rules 1 and 10 as amendment 300
proposes, SPEC-0072 rule 3; brief #2359, ADR-0974; REQ-079).

Reads `docs/ai/features.md`, one `## <feature id>` section per gen AI feature, each line
`<Key>: <value>`. Every section needs `Placement` (`on-device`, `cloud` or `hybrid`), `Reason`,
`Model` (`<name> <exact version>`), `Prompt` (`<path> <exact version>` or `none`), `Evaluation set`
(a file in the project with a `version:` line), `Quality bar` (`<metric> >= <number>`), `Latency p95
ms`, one `Fallback: <case> -> <behaviour>` for each case of `CASES` (or `-> not applicable:
<reason>`) and `Leaves the device`; cloud and hybrid add `Cost per call usd`, on-device and hybrid
add `Model size MB` and `Peak memory MB`. A version is exact when it has at least two numeric parts
or is a date (`latest`, `*`, a range and a bare major are refused); a platform's built-in service
names its exact OS or service version the same way. A key twice in a section is two features in
one, refused. Not run while `docs/architecture.md` is absent (`no foundation yet`). `counts` gives
the failures per file for the adopt baseline (SPEC-0072 rule 7). The record is read from the tree
the gates run on: the product tree in GitHub and local modes, the sidecar's tree in personal mode.
A failure names the rule, the path class and the key, never a value (principle 8). Files only.

The step serves more than one gate (brief #2363, ADR-0978): `BY_GATE` asks the runner for the gate
id, and `GATES`, one table here and never per project, names the keys each gate reads in every
section. `ai-record`, and any id the table does not hold, reads the whole record. rag-app's
`quality-bars` also needs, across the record, a bar whose metric names `retrieval` and one that
names `answer`; voice-agent's `asr-tts-evaluation-set` needs its sets to hold a `speech-recognition`
and a `speech-output` item; multi-agent's `cost-latency-budgets` reads `Latency p95 ms` and `Cost per
call usd` as numbers in every section (brief #2383, ADR-0987). A record missing, empty or unread fails each gate the same way.
"""

from __future__ import annotations

import re
from pathlib import Path, PurePosixPath
from typing import Any

from gates import layers

RECORD = "docs/ai/features.md"
PLACEMENTS = ("on-device", "cloud", "hybrid")
CASES = ("offline", "model-unavailable", "low-memory", "timeout", "unsafe-output")
COMMON = ("Reason", "Model", "Prompt", "Evaluation set", "Quality bar", "Latency p95 ms")
CLOUD = ("Cost per call usd",)
DEVICE = ("Model size MB", "Peak memory MB")
LAST = ("Leaves the device",)
NEEDS = {
    "on-device": COMMON + DEVICE + LAST,
    "cloud": COMMON + CLOUD + LAST,
    "hybrid": COMMON + CLOUD + DEVICE + LAST,
}
NUMBERS = ("Latency p95 ms", *CLOUD, *DEVICE)
NUMBER_TEXT = re.compile(r"^\d+(?:\.\d+)?$")
EXACT = re.compile(r"^v?\d+(?:\.\d+)+(?:[-+][0-9A-Za-z][0-9A-Za-z.-]*)?$|^\d{4}-\d{2}-\d{2}$")
BAR = re.compile(r"^\S.*?\s*>=\s*(\S+)$")
SET_LINE = re.compile(r"^\s*version:\s*\S", re.MULTILINE)
LINE_FORM = re.compile(r"^(?:[-*]\s+)?([A-Z][A-Za-z0-9 ]*?):\s*(.*)$")
FALLBACK_FORM = re.compile(r"^(\S+)\s*->\s*(.*)$")
NOT_APPLICABLE = "not applicable:"

RULE = "SPEC-0038 rule 10: the AI feature record"
MISSING = "SPEC-0038 rule 10: the AI feature record is missing"
EMPTY = "SPEC-0038 rule 10: the AI feature record holds no feature section"
PLACEMENT = "SPEC-0038 rule 10: a feature's placement is not on-device, cloud or hybrid"
LINE = "SPEC-0038 rule 10: a feature section lacks a line its placement needs"
NUMBER = "SPEC-0038 rule 10: a value is not a number where a number is asked"
VERSION = "SPEC-0038 rule 10: a version is not exact"
SET_MISSING = "SPEC-0038 rule 10: the evaluation set file is missing"
SET_VERSION = "SPEC-0038 rule 10: the evaluation set has no version line"
FALLBACK = "SPEC-0038 rule 10: a fallback case is not listed with a behaviour"
TWICE = "SPEC-0038 rule 10: a section holds more than one feature"
GATE_LINE = "SPEC-0038 rule 10: a feature section lacks a line this gate reads"
BAR_FOR = "SPEC-0038 rule 10: no quality bar names this part"
SET_ITEMS = "SPEC-0038 rule 10: the evaluation set holds no item of this kind"

BY_GATE = True
WHOLE = "ai-record"
GATES = {
    "evaluation-set": ("Evaluation set",),
    "quality-bars": ("Quality bar",),
    "version-pinning": ("Model", "Prompt"),
    "latency-budget": ("Latency p95 ms",),
    "asr-tts-evaluation-set": ("Evaluation set",),
    "cost-latency-budgets": ("Latency p95 ms", "Cost per call usd"),  # brief #2383 (ADR-0987)
}
BARS_FOR = {"quality-bars": ("retrieval", "answer")}
ITEMS_FOR = {"asr-tts-evaluation-set": ("speech-recognition", "speech-output")}


def skipped(root: Path) -> str | None:
    return None if (Path(root) / layers.RECORD).is_file() else "no foundation yet"


def sections(text: str) -> list[list[tuple[str, str]]]:
    """The `(key, value)` lines of each `## ` section, in order; text before the first is out."""
    out: list[list[tuple[str, str]]] = []
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("## "):
            out.append([])
            continue
        found = LINE_FORM.match(line) if out else None
        if found:
            out[-1].append((found.group(1), found.group(2).strip()))
    return out


def exact(value: str) -> bool:
    """`<name> <version>` whose last word is an exact version."""
    words = value.split()
    return len(words) >= 2 and "latest" not in value.lower() and bool(EXACT.match(words[-1]))


def _inside(path: str) -> bool:
    pure = PurePosixPath(path)
    return bool(path) and "\\" not in path and not pure.is_absolute() and ".." not in pure.parts


def _value(root: Path, key: str, value: str) -> str | None:
    """The rule a present line fails, or None."""
    if not value:
        return LINE
    if key in NUMBERS:
        return None if NUMBER_TEXT.match(value) else NUMBER
    if key == "Quality bar":
        bar = BAR.match(value)
        return None if bar and NUMBER_TEXT.match(bar.group(1)) else NUMBER
    if key == "Model" or (key == "Prompt" and value.lower() != "none"):
        return None if exact(value) else VERSION
    if key == "Evaluation set":
        path = Path(root) / value
        if not _inside(value) or not path.is_file():
            return SET_MISSING
        try:
            return None if SET_LINE.search(path.read_text(encoding="utf-8")) else SET_VERSION
        except (OSError, UnicodeDecodeError):
            return SET_MISSING
    return None


def _fallbacks(values: list[str]) -> list[tuple[str, str]]:
    seen: dict[str, bool] = {}
    out = []
    for value in values:
        found = FALLBACK_FORM.match(value)
        if not found:
            continue
        case, then = found.group(1), found.group(2).strip()
        if case in seen:
            out.append((TWICE, f"Fallback {case}"))
        reason = then[len(NOT_APPLICABLE) :].strip() if then.startswith(NOT_APPLICABLE) else then
        seen[case] = bool(reason)
    out += [(FALLBACK, f"Fallback {case}") for case in CASES if not seen.get(case)]
    return out


def section_problems(root: Path, lines: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """(rule, key) for each failure of one section, in the order of its keys."""
    out: list[tuple[str, str]] = []
    keys = [k for k, _ in lines if k != "Fallback"]
    out += [(TWICE, k) for k in dict.fromkeys(k for k in keys if keys.count(k) > 1)]
    values = dict(lines)
    placement = values.get("Placement", "")
    if placement not in PLACEMENTS:
        out.append((PLACEMENT, "Placement"))
    for key in NEEDS.get(placement, COMMON + LAST):
        if key not in values:
            out.append((LINE, key))
            continue
        rule = _value(root, key, values[key])
        if rule:
            out.append((rule, key))
    return out + _fallbacks([v for k, v in lines if k == "Fallback"])


def gate_problems(root: Path, lines: list[tuple[str, str]], keys: tuple[str, ...]) -> list:
    """(rule, key) for each failure of one section on the keys one gate reads."""
    named = [k for k, _ in lines if k in keys]
    out = [(TWICE, k) for k in dict.fromkeys(k for k in named if named.count(k) > 1)]
    values = dict(lines)
    for key in keys:
        rule = _value(root, key, values[key]) if key in values else GATE_LINE
        if rule:
            out.append((rule, key))
    return out


def _set_text(root: Path, value: str) -> str:
    try:
        return (Path(root) / value).read_text(encoding="utf-8") if _inside(value) else ""
    except (OSError, UnicodeDecodeError):
        return ""


def covered(root: Path, found: list[list[tuple[str, str]]], gate: str) -> list[tuple[str, str]]:
    """(rule, key) for each part or item kind the whole record lacks for `gate`."""
    bars = " ".join(v for lines in found for k, v in lines if k == "Quality bar").lower()
    sets = " ".join(
        _set_text(root, v) for lines in found for k, v in lines if k == "Evaluation set"
    )
    out = [(BAR_FOR, f"Quality bar {p}") for p in BARS_FOR.get(gate, ()) if p not in bars]
    words = set(re.findall(r"[a-z-]+", sets.lower()))
    return out + [
        (SET_ITEMS, f"Evaluation set {i}") for i in ITEMS_FOR.get(gate, ()) if i not in words
    ]


def problems(root: Path, gate: str = WHOLE) -> list[tuple[str, str]]:
    """(rule, path class) of each failure of `gate`, the key named after the path class."""
    path = Path(root) / RECORD
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return [(MISSING, RECORD)]
    found = sections(text)
    if not found:
        return [(EMPTY, RECORD)]
    keys = GATES.get(gate)
    each = [
        section_problems(root, x) if keys is None else gate_problems(root, x, keys) for x in found
    ]
    each.append(covered(root, found, gate))
    out = [(r, f"{RECORD}; key: {k}") for rows in each for r, k in rows]
    return list(dict.fromkeys(out))


def counts(root: Path, playbook: dict[str, Any], gate: str = WHOLE) -> dict[str, int]:
    found = len(problems(root, gate))
    return {RECORD: found} if found else {}


def check(root: Path, playbook: dict[str, Any], gate: str = WHOLE) -> list[tuple[str, str]]:
    """The runner's interface: (rule, path class) of each failure, none when the step passes."""
    return problems(root, gate)
