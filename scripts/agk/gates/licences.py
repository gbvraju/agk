# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The `licences` step (brief #1596, ADR-0676; SPEC-0054 rule 4 as amendment 206 proposes;
REQ-061, REQ-079).

    python3 scripts/agk/gates/licences.py [--root DIR] [--names]

Each package of the chosen stack's committed lock (`pins.py` finds the stack, the lock and its
reader) has a licence: the lock's own where it states one (`package-lock.json`'s `license`), else
the Accepted stack record's `Parts:` entry of that name, else none. The step fails on a licence
outside the project's allowed list, `allowed` of `config/licences.toml` (absent: `DEFAULT`, the list
of `kit/templates/licences.toml`), and on a package with no licence it can read, as `unknown`, never
clean. An SPDX expression passes when one `OR` side has every `AND` id on the list, ids compared
case-folded; `expression` and `ids` are the kit's one reader of a licence (brief #1785, ADR-0748),
which `engines.py` uses for the stack record. Each line names the rule and the component class
(`python`, `node`), never a name, a version or an id (principle 8); a list of another form is
refused naming the setting. With no stack chosen or no lock it prints `not run: no lock`. With
two runtimes (brief #1932, ADR-0800) each runtime's lock in its own folder (`pins.runtimes`) is
read with its own reader and class against the one list; a runtime with no lock is skipped. `counts`
gives the findings per file (the lock's failing packages, the setting's form), so the runner's
baseline holds an adopted project's existing ones, counted on every run (brief #1777, ADR-0743).
Offline, files only; widening the list is a project ADR (principle 11). The runner calls it, as
`layers`, where it `applies` (brief #1586's interface). `--names` is for the person on their
machine (brief #1838, ADR-0768): it prints each failing package with its class and licence id, and
what the baseline holds; it writes nothing, and no workflow, gate run or prepush step calls it.
"""

from __future__ import annotations

import json
import re
import sys
import tomllib
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # isolated mode (-I) leaves it off

from common import utf8_output  # noqa: E402

from gates import pins  # noqa: E402

RULE = "SPEC-0054 rule 4 (amendment 206): a dependency's licence is not on the allowed list"
UNKNOWN = "SPEC-0054 rule 4 (amendment 206): a dependency's licence is unknown"
FORM = "SPEC-0054 rule 4 (amendment 206): the allowed list is not of its form"
SETTING = "config/licences.toml"
# Q-1596-1's six and, by brief #1811 (ADR-0754), five permissive ids; `CC0-1.0` is off (Q-1811-1).
# `PostgreSQL` by brief #2311 (ADR-0956).
DEFAULT = frozenset(
    ("MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "PSF-2.0")
    + ("blessing", "0BSD", "Unlicense", "Zlib", "BSL-1.0", "PostgreSQL")
)
NOT_RUN = "not run: no lock"
USAGE = "usage: python3 scripts/agk/gates/licences.py [--root DIR] [--names]"
CLASSES = {"requirements": "python", "npm": "node", "uv": "python", "pnpm": "node"}  # brief #2075


def components(reader: str, text: str, parts: list[tuple[str, str, str]]) -> list[tuple[str, ...]]:
    """(class, name, version, licence or '') of each package of the lock, sorted."""
    have = pins.locked(reader, text)
    stated: dict[str, str] = {}
    if reader == "npm":
        for key, value in (json.loads(text).get("packages") or {}).items():
            licence = value.get("license") if isinstance(value, dict) else None
            if key.startswith("node_modules/") and isinstance(licence, str):
                stated[pins.norm(key.rsplit("node_modules/", 1)[1])] = licence.strip()
    named = {pins.norm(name): licence for name, _, licence in parts}
    cls = CLASSES[reader]
    return sorted((cls, n, v, stated.get(n) or named.get(n, "")) for n, v in have.items())


def locks_of(root: Path) -> list[tuple[str, str, list[tuple[str, str, str]], str]] | None:
    """(reader, lock text, record parts, lock path) of each chosen runtime's readable lock (brief
    #1932 answer 4), None with no stack or no lock; a runtime in two folders is not read."""
    found = pins.runtimes_of(Path(root))
    out = []
    for one in found or []:
        lock_file = one.at(one.row[2])
        try:
            text = (Path(root) / lock_file).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if not one.split:
            out.append((one.row[3], text, one.option, lock_file))
    return out or None


def allowed_from(text: str) -> frozenset[str] | None:
    """The `allowed` list of the setting's text, None when it is not of its form."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return None
    items = data.get("allowed")
    if set(data) != {"allowed"} or not isinstance(items, list):
        return None
    if not all(isinstance(i, str) and i.strip() for i in items):
        return None
    return frozenset(i.strip() for i in items)


# Brief #1785 (ADR-0748): the one reader of a licence, SPDX 2.3 Annex D's form (verify: against
# the SPDX 2.3 text). An id is an `idstring` of any case with an optional `+`, or a `LicenseRef-`.
LICENCE_ID = re.compile(
    r"(?:DocumentRef-[0-9A-Za-z.-]+:)?LicenseRef-[0-9A-Za-z.-]+|[0-9A-Za-z.-]+\+?"
)
OPERATORS = ("AND", "OR", "WITH")


def parse(text: str) -> Any:
    """The expression as a tree: ('OR'|'AND', [terms]) or an id ('MIT', 'GPL-2.0 WITH x');
    None when it is no expression (an empty text, two ids side by side, unbalanced brackets)."""
    tokens = text.replace("(", " ( ").replace(")", " ) ").split()
    at = 0

    def term() -> Any:
        nonlocal at
        if at < len(tokens) and tokens[at] == "(":
            at += 1
            inner = joined("OR")
            if inner is None or at >= len(tokens) or tokens[at] != ")":
                return None
            at += 1
            return inner
        if at >= len(tokens) or tokens[at] in OPERATORS or not LICENCE_ID.fullmatch(tokens[at]):
            return None
        name, at = tokens[at], at + 1
        if at < len(tokens) and tokens[at] == "WITH":
            if at + 1 >= len(tokens) or not re.fullmatch(r"[0-9A-Za-z.-]+", tokens[at + 1]):
                return None
            name, at = f"{name} WITH {tokens[at + 1]}", at + 2
        return name

    def joined(op: str) -> Any:
        nonlocal at
        lower = (lambda: joined("AND")) if op == "OR" else term
        items = [lower()]
        while items[-1] is not None and at < len(tokens) and tokens[at] == op:
            at += 1
            items.append(lower())
        if any(i is None for i in items):
            return None
        return items[0] if len(items) == 1 else (op, items)

    tree = joined("OR") if tokens else None
    return tree if at == len(tokens) else None


def expression(text: str) -> bool:
    """Brief #1785 answer 1: the text is one SPDX licence expression."""
    return parse(text) is not None


def ids(text: str) -> list[str]:
    """The ids of an expression, case-folded, in order (an exception stays with its id)."""

    def walk(node: Any) -> list[str]:
        return [node.casefold()] if isinstance(node, str) else [i for n in node[1] for i in walk(n)]

    tree = parse(text)
    return [] if tree is None else walk(tree)


def passes(expression: str, allowed: frozenset[str]) -> bool:
    """`OR` needs one side, `AND` every side; ids are compared case-folded (brief #1785)."""
    folded = {" ".join(a.split()).casefold() for a in allowed}

    def ok(node: Any) -> bool:
        if isinstance(node, str):
            return node.casefold() in folded
        return (any if node[0] == "OR" else all)(ok(n) for n in node[1])

    tree = parse(expression)
    return tree is not None and ok(tree)


def allowed_list(root: Path) -> frozenset[str] | None:
    """The project's list: `config/licences.toml`, else `DEFAULT`; None when not of its form."""
    path = Path(root) / SETTING
    try:
        return allowed_from(path.read_text(encoding="utf-8")) if path.is_file() else DEFAULT
    except (OSError, UnicodeDecodeError):
        return None


def problems(root: Path) -> list[tuple[str, str]] | None:
    """(rule, class or setting) of each failure, sorted; None when no lock is read."""
    found = tally(root)
    return None if found is None else sorted({(r, w) for r, w, _ in found})


def tally(root: Path) -> list[tuple[str, str, str]] | None:
    """(rule, class or setting, file) of each failing package or setting; None with no lock."""
    found = failing(root)
    return None if found is None else [(r, w, rel) for r, w, rel, _, _ in found]


def failing(root: Path) -> list[tuple[str, str, str, str, str]] | None:
    """`tally` with each failing package's name and licence ('' for the setting or an unreadable
    lock); None with no lock. The names reach only `--names` (brief #1838 answer 3)."""
    found = locks_of(root)
    if found is None:
        return None
    allowed = allowed_list(root)
    if allowed is None:
        return [(FORM, f"setting: {SETTING}", SETTING, "", "")]
    out = []
    for reader, text, parts, lock in found:
        try:
            items = components(reader, text, parts)
        except (AttributeError, ValueError):
            out.append((UNKNOWN, f"component class: {CLASSES[reader]}", lock, "", ""))
            continue
        for cls, name, _, licence in items:
            if not licence:
                out.append((UNKNOWN, f"component class: {cls}", lock, name, "unknown"))
            elif not passes(licence, allowed):
                out.append((RULE, f"component class: {cls}", lock, name, licence))
    return out


def names(root: Path) -> int:
    """Brief #1838 answer 3: each failing package for the person, then what the baseline holds."""
    from gates import baseline  # noqa: PLC0415 - only the person's listing reads the baseline

    found = failing(root)
    if found is None:
        print(f"licences: {NOT_RUN}")
        return 0
    rows = sorted(
        f"licence off the list: {w.removeprefix('component class: ')} {n} {lic} (path class: {f})"
        for _, w, f, n, lic in found
        if n
    )
    if not rows:
        for rule, where, _, _, _ in found:
            print(f"FAIL licences: {rule} ({where})")
        if found:
            return 1
        print("ok licences (none to name)")
        return 0
    held = sum((baseline.read(Path(root), "licences") or {}).values())
    for row in rows:
        print(row)
    print(
        f"licences: {len(rows)} to name; the baseline holds {held} (path class: {baseline.CLASS})"
    )
    return 1


def applies(root: Path) -> bool:
    """The runner runs the step only where a stack is chosen and its lock is read."""
    return locks_of(root) is not None


HELD = True  # brief #1777: a pass on a baseline that holds findings prints `held`, never `ok`


def check(root: Path, playbook: dict[str, Any]) -> list[tuple[str, str]]:
    """The runner's interface: (rule, path class) of each failure."""
    found = tally(root) or []
    return sorted({(f"{r} ({w})", rel) for r, w, rel in found})


def counts(root: Path, playbook: dict[str, Any]) -> dict[str, int]:
    """The runner's baseline interface (SPEC-0072 rule 7): the findings per file."""
    out: dict[str, int] = {}
    for _, _, rel in tally(root) or []:
        out[rel] = out.get(rel, 0) + 1
    return out


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = list(sys.argv[1:] if argv is None else argv)
    listing = args.count("--names") == 1
    if listing:
        args.remove("--names")
    if args and not (len(args) == 2 and args[0] == "--root" and args[1]) or "--names" in args:
        print(USAGE, file=sys.stderr)
        return 2
    root = Path(args[1]) if args else Path.cwd()
    if listing:
        return names(root)
    if problems(root) is None:
        print(f"licences: {NOT_RUN}")
        return 0
    found = problems(root) or []
    for rule, where in found:
        print(f"FAIL licences: {rule} ({where})")
    if found:
        return 1
    print("ok licences")
    return 0


if __name__ == "__main__":
    sys.exit(main())
