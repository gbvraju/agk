# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The rehearsal record of SPEC-0071 rule 11 and its check (brief #1459, ADR-0617). Kit-only.

    python3 rehearsal.py check [--root KIT_ROOT]

Reads the `### Rehearsal record` table of SPEC-0071's proof in KIT_ROOT (default: the plugin this
script runs from): one `installed` and one `clean` row, each with its run dates, the same five
briefs and the four figures of rule 11 (lead time per brief in hours, tokens per merged pull request
from `metrics.py --cost`, first-review pass rate in percent and failed checks), then one
`Accepted: <YYYY-MM-DD> by the maintainers` line. The check fails when a figure or the dates are
missing, the briefs are not the same five, or a clean figure is worse than the installed one by more
than 10% (higher is worse but for the pass rate, and 10% of the installed figure is the bound). Each
line names the figure, never a value. The proof is held, and `upgrade.py --clean-repo` stops
refusing without `--rehearsal`, only when the check passes and the acceptance line is dated. It
reads one file, writes nothing, uses no network and no model; exit 0 held, 1 not held, 2 a bad call.

    python3 rehearsal.py record --installed FILE --clean FILE [--root KIT_ROOT]

Brief #2268 (ADR-0936): `record` writes the table from two run summaries (JSON: `dates`, `briefs`
and the four figures by name) into the spec's Proof section, refusing a missing figure or other
briefs and never writing `Accepted:`; `rehearsal_accept.py` writes the acceptance on the person's
yes (kept apart so this file, which `init.py` imports, stays on the standard library). Runbook:
docs/runs/clean-rehearsal.md.
"""

from __future__ import annotations

import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

SPEC = (
    "docs/specs/"
    "0071-the-kit-runs-from-the-plugin-and-a-product-repository-keeps-only-its-project.md"
)
HEADING = "### Rehearsal record"
RUNS = ("installed", "clean")
# (name, higher is worse): the four figures of rule 11, in the table's column order.
FIGURES = (
    ("lead time per brief", True),
    ("tokens per merged pull request", True),
    ("first-review pass rate", False),
    ("failed checks", True),
)
BOUND = Decimal("0.10")
DATES = re.compile(r"^\d{4}-\d{2}-\d{2}(\.\.\d{4}-\d{2}-\d{2})?$")
ACCEPTED = re.compile(r"^Accepted: \d{4}-\d{2}-\d{2} by the maintainers\s*$", re.M)
USAGE = (
    "usage: rehearsal.py check [--root KIT_ROOT]"
    " | record --installed FILE --clean FILE [--root KIT_ROOT]"
)
NO_RECORD = "the rehearsal record of SPEC-0071 rule 11 is missing (path class docs/specs/)"


def number(cell: str) -> Decimal | None:
    try:
        value = Decimal(cell.replace(",", "").strip())
    except InvalidOperation:
        return None
    return value if value.is_finite() and value >= 0 else None


def rows(text: str) -> dict[str, list[str]] | None:
    """The record's rows by run, or None when the record's heading is not in the text."""
    if HEADING not in text:
        return None
    found: dict[str, list[str]] = {}
    for line in text.split(HEADING, 1)[1].splitlines():
        if line.startswith("#"):
            break
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.lstrip().startswith("|") and cells[0] in RUNS:
            found.setdefault(cells[0], (cells + [""] * 7)[1:7])
    return found


def read(text: str) -> tuple[list[str], bool]:
    """(problems, accepted): each problem names a figure or a run, never a value."""
    found = rows(text)
    if found is None:
        return [NO_RECORD], False
    problems: list[str] = []
    values: dict[str, list[Decimal | None]] = {}
    briefs: dict[str, frozenset[str]] = {}
    for run in RUNS:
        cells = found.get(run)
        if cells is None:
            problems.append(f"missing: the {run} run")
            continue
        if not DATES.match(cells[0]):
            problems.append(f"missing: the run dates ({run})")
        found_briefs = frozenset(re.findall(r"#\d+", cells[1]))
        if found_briefs:
            briefs[run] = found_briefs
        else:
            problems.append(f"missing: the briefs ({run})")
        values[run] = [number(c) for c in cells[2:6]]
        for (name, _), value in zip(FIGURES, values[run], strict=True):
            if value is None:
                problems.append(f"missing: {name} ({run})")
    same = len(briefs) == 2 and briefs["installed"] == briefs["clean"]
    if len(briefs) == 2 and (len(briefs["installed"]) != 5 or not same):
        problems.append("not the same five briefs in both runs")
    if len(values) == 2:
        for i, (name, higher_worse) in enumerate(FIGURES):
            base, clean = values["installed"][i], values["clean"][i]
            if base is None or clean is None:
                continue
            worse = clean > base * (1 + BOUND) if higher_worse else clean < base * (1 - BOUND)
            if worse:
                problems.append(f"worse by more than 10%: {name}")
    return problems, bool(ACCEPTED.search(text.split(HEADING, 1)[1]))


def proof_held(root: Path) -> bool:
    """True only when the record passes the check and the maintainers' acceptance is dated."""
    try:
        text = (root / SPEC).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    problems, accepted = read(text)
    return not problems and accepted


# Brief #2268 (ADR-0936): the record is written from two run summaries, never typed, and accepted
# only on the person's plain yes.
KEYS = ("dates", "briefs", *(name for name, _ in FIGURES))
TABLE_HEAD = (
    "| Run | Dates | Briefs | Lead time per brief (hours) | Tokens per merged pull request "
    "| First-review pass rate (%) | Failed checks |\n|---|---|---|---|---|---|---|\n"
)
NO_PROOF = "the spec has no Proof section (path class docs/specs/)"
ALREADY = "refused: the rehearsal record is accepted already (path class docs/specs/)"


def summary_cells(path: Path, run: str) -> tuple[list[str], list[str]]:
    """(cells, problems) of one run summary: a JSON object of `dates`, `briefs` and the figures."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return [], [f"the {run} summary is not readable JSON (option: --{run})"]
    if not isinstance(data, dict):
        return [], [f"the {run} summary is not readable JSON (option: --{run})"]
    briefs = data.get("briefs")
    briefs = briefs if isinstance(briefs, list) else []
    cells = [
        str(data.get("dates") or ""),
        ", ".join(f"#{str(b).lstrip('#')}" for b in briefs),
        *(str(data.get(name, "")) for name, _ in FIGURES),
    ]
    return cells, []


def record(root: Path, installed: Path, clean: Path) -> tuple[int, list[str]]:
    """Answer 1: write the `### Rehearsal record` table into SPEC-0071's Proof section."""
    path = Path(root) / SPEC
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return 1, [f"refused: {NO_RECORD}"]
    cells: dict[str, list[str]] = {}
    for run, file in (("installed", installed), ("clean", clean)):
        cells[run], problems = summary_cells(file, run)
        if problems:
            return 2, problems
    table = f"{HEADING}\n\n{TABLE_HEAD}" + "".join(
        f"| {run} | {' | '.join(cells[run])} |\n" for run in RUNS
    )
    found, _ = read(table)
    problems = [p for p in found if not p.startswith("worse by more than 10%")]
    if problems:
        return 1, [f"refused: {p}" for p in problems]
    if HEADING in text:
        before, after = text.split(HEADING, 1)
        if ACCEPTED.search(after):
            return 1, [ALREADY]
        rest = re.search(r"^#", after, re.M)
        text = f"{before}{table}\n{after[rest.start() :] if rest else ''}"
    else:
        proof = re.search(r"^## Proof\s*$", text, re.M)
        if proof is None:
            return 1, [f"refused: {NO_PROOF}"]
        nxt = re.search(r"^## ", text[proof.end() :], re.M)
        at = proof.end() + nxt.start() if nxt else len(text)
        text = f"{text[:at].rstrip()}\n\n{table}\n{text[at:]}"
    path.write_text(text, encoding="utf-8")
    return 0, [f"recorded: {SPEC} {HEADING[4:].lower()}; rehearsal_accept.py follows the yes"]


def options(args: list[str], allowed: tuple[str, ...]) -> dict[str, str] | None:
    """`--name value` pairs, each name of ALLOWED at most once, or None for a bad call."""
    pairs: dict[str, str] = {}
    words = iter(args)
    for name in words:
        value = next(words, None)
        if name not in allowed or name in pairs or value is None:
            return None
        pairs[name] = value
    return pairs


def main(argv: list[str]) -> int:
    root = Path(__file__).resolve().parents[2]
    form = argv[:1]
    if form == ["record"]:
        opts = options(argv[1:], ("--installed", "--clean", "--root"))
        if opts is None or not {"--installed", "--clean"} <= set(opts):
            print(USAGE, file=sys.stderr)
            return 2
        code, lines = record(
            Path(opts.get("--root", root)), Path(opts["--installed"]), Path(opts["--clean"])
        )
        print("\n".join(lines), file=sys.stderr if code else sys.stdout)
        return code
    if form != ["check"] or len(argv) not in (1, 3) or (len(argv) == 3 and argv[1] != "--root"):
        print(USAGE)
        return 2
    if len(argv) == 3:
        root = Path(argv[2])
    try:
        text = (root / SPEC).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        print(f"not held: {NO_RECORD}")
        return 1
    problems, accepted = read(text)
    if not problems and not accepted:
        problems = ["not accepted: the record has no dated acceptance line of the maintainers"]
    for problem in problems:
        print(f"not held: {problem}")
    if problems:
        return 1
    print("proof held: both runs' four figures are within 10% and accepted (SPEC-0071 rule 11)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
