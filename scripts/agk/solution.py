# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The solution record (SPEC-0072 rule 8 by amendment 304; REQ-079; brief #2366, ADR-0981).
Installed: `kit/manifest.json` lists it and its form in `verbatim`.

Usage: python3 scripts/agk/solution.py draft --answers FILE [--gap ID ...] [--replace] [--root DIR]
       python3 scripts/agk/solution.py check [--root DIR]
       python3 scripts/agk/solution.py refresh [--root DIR]

`draft` writes `docs/solution.md` from `config/forms/solution.md`, the grill's answers file and
`agk.toml`: `Grill:` the answers file, `## Shape` (`[delivery] work_type` and the first answer of
its own grill items), `## Capabilities` (each of `[delivery] modules` and its answered items),
`## Domain` (each of `[domain] packs`), `## Stack` (the Accepted stack record's ADR, else `not
chosen yet`) and `## Needs`: one row `- <id>: <part>, ...` per answered critical grill item, each
part whose grill holds the id in composition order (`shipped <playbook>`, `domain <slug>`; `pack
<id>` of `[packs] use` by hand), or `gap` for a `--gap` id or one no part holds, with `Options:`,
`Trade-offs:`, `Source:` and `Recommendation: ... (verify)` lines for the steward to fill from
`steward_owner.py research` on the person's permission, never from memory (SPEC-0077 rule 7). It
refuses to overwrite a record without `--replace` and refuses a project with no work type.

`refresh` (brief #2665, ADR-1082), run once the stack record is Accepted, rewrites only a stale
`## Stack` to that record's ADR, the newest by number, and keeps every other byte; with no record,
no Accepted stack record or a section already right it writes nothing.

`check` (and `findings`, which `check_playbooks.findings` adds beside the domain check) fails, each
line `rule 8: docs/solution.md: <what> (section: <section>)`, never a value: a missing record while
the foundation is pending (a declared work type, a planned `Kind: foundation` brief file and no
`docs/architecture.md` yet); a missing section; a `## Stack` that does not name the Accepted stack
record while there is one;
a missing `Critical:` line or an id on it that is not a critical grill item; a critical answer with
no row (the ids of `Critical:`, which `draft` writes, and of a committed `Grill:` file inside the
project; a file outside the checkout is never read); a part that is not shipped,
installed or declared; a gap with fewer than two options or no `<URL> (accessed YYYY-MM-DD)`
source. `digest` and `seal` give the record's digest, which `steward_owner.confirm` writes into the
standard's yes; `steward_owner.confirmed` asks the yes again after the record is edited (answer 7),
and the check still passes. `screen` gives the standard screen's lines (SPEC-0072 rule 8): two
plain lines in solo mode, the record's rows in team mode. Reads files only: no network, no model.
Exit 0 ok, 1 a problem or a refusal, 2 usage.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import grill  # noqa: E402
import playbook_format  # noqa: E402
from common import CheckError, repo_root, run, utf8_output  # noqa: E402

NAME = "solution"
RECORD = "docs/solution.md"
FORM_REL = "config/forms/solution.md"
FORM = Path(__file__).resolve().parents[2] / FORM_REL  # beside this script: the fallback
ARCHITECTURE = "docs/architecture.md"  # the foundation's record (front_door.RECORD)
SECTIONS = ("Shape", "Capabilities", "Domain", "Stack", "Needs")
SINGULAR = {"Shape": "shape", "Capabilities": "capability", "Domain": "domain"}
SINGULAR |= {"Stack": "stack", "Needs": "need"}
TODO = "TODO(steward)"
GAP = "gap"
GAP_KEYS = ("Options", "Trade-offs", "Source", "Recommendation")
ROW = re.compile(r"^- ([a-z0-9][a-z0-9-]*): (.+)$")
SUB = re.compile(r"^\s+- ([A-Za-z-]+): (.*)$")
PART = re.compile(r"^(shipped|pack|domain) ([a-z0-9][a-z0-9-]*)$")
SOURCE = re.compile(r"https?://\S+ \(accessed \d{4}-\d{2}-\d{2}\)")
STACK_ADR = re.compile(r"^(\d{4})-stack-options\.md$")
ADR_ID = re.compile(r"\bADR-\d{4}\b")
NOT_CHOSEN = "not chosen yet"


def _line(what: str, section: str) -> str:
    return f"rule 8: {RECORD}: {what} (section: {section})"


MISSING = _line("the solution record is missing", "Shape")
NO_CRITICAL = _line("the line of critical answers is missing", "Critical")
NOT_CRITICAL = _line("an id is not a critical grill item of the composed playbook", "Critical")
UNKNOWN_PART = _line("a part is not shipped, installed or declared", "Needs")
FEW_OPTIONS = _line("a gap has fewer than two options", "Needs")
NO_SOURCE = _line("a gap has no source line with an access date", "Needs")
STALE_STACK = _line("the accepted stack is not the one named; run solution.py refresh", "Stack")
EXISTS = f"refused: {RECORD} exists; nothing is written (setting: --replace)"
NO_WORK_TYPE = "refused: no work type is declared; nothing is written (setting: delivery.work_type)"


def _domains(root: Path) -> list[str]:
    import check_domains  # here: a project without packs reads no pack

    try:
        return check_domains.order(root, check_domains._listed(root))
    except Exception:  # a refused table is the domain check's own line
        return []


def _pack_ids(root: Path) -> list[str]:
    import config

    try:
        return [e["id"] for e in config.packs_settings(root)["use"]]
    except Exception:  # a refused `[packs]` table is the pack check's own line
        return []


def holders(root: Path) -> list[tuple[str, set[str]]]:
    """Each part and the grill ids it holds, in composition order: the default playbook (with
    `success`), the work type, the declared modules, then the domain packs."""
    import check_domains

    out = []
    base = playbook_format.default_playbook(root)
    if base is not None:
        out.append(
            ("shipped default", {i[0] for i in playbook_format.grill_items(base)} | {"success"})
        )
    work_type = playbook_format.declaration(root)[0]
    for name in [work_type, *playbook_format.declared_modules(root)] if work_type else []:
        path = playbook_format.path(root, name)
        if path.is_file():
            out.append((f"shipped {name}", {i[0] for i in playbook_format.grill_items(path)}))
    for name in _domains(root):
        pack = check_domains.pack_path(root, name)
        rows = (check_domains.load(pack) or {}).get("discovery", []) if pack else []
        ids = {str(r["id"]) for r in rows if isinstance(r, dict) and isinstance(r.get("id"), str)}
        out.append((f"domain {name}", ids))
    return out


def critical_answers(root: Path, answers: Path) -> list[str]:
    """The critical grill ids of the composed playbook that the answers file holds, in order;
    raises `CheckError` naming `--answers` when the file cannot be read."""
    held = grill.answered(str(answers))
    try:
        items = grill.composed(root, None)
    except CheckError:
        return []
    return [i[0] for i in items if i[3] and i[0] in held]


def _answers_path(root: Path, given: str) -> Path:
    path = Path(given)
    return path if path.is_absolute() else Path(root) / path


def _stack(root: Path) -> str:
    """The `## Stack` line: the newest Accepted stack record by number (brief #2665 answer 2)."""
    folder = Path(root) / "docs" / "adr"
    names = folder.glob("*-stack-options.md") if folder.is_dir() else []
    for path in sorted(names, reverse=True):
        found = STACK_ADR.match(path.name)
        text = path.read_text(encoding="utf-8", errors="replace")
        if found and re.search(r"^- Status: Accepted\b", text, re.M):
            return f"- ADR-{found.group(1)}"
    return f"- {NOT_CHOSEN}"


def _stack_stale(root: Path, lines: list[str]) -> bool:
    """Brief #2665 answer 1: a stack record is Accepted and the section says `not chosen yet` or
    names any ADR but that one (or none); a note beside the right number is kept."""
    line, text = _stack(root), "\n".join(lines)
    if line == f"- {NOT_CHOSEN}":
        return False
    return NOT_CHOSEN in text or set(ADR_ID.findall(text)) != {line[2:]}


def refresh(root: Path) -> tuple[int, list[str]]:
    """Brief #2665 answer 1: rewrite only a stale `## Stack` section, every other byte kept."""
    path = Path(root) / RECORD
    if not path.is_file():
        return 0, [f"unchanged: no {RECORD}"]
    try:
        lines = path.read_bytes().decode("utf-8").splitlines(keepends=True)
    except UnicodeDecodeError:
        return 1, [f"refused: {RECORD} cannot be read as text; nothing is written"]
    heads = [i for i, line in enumerate(lines) if line.startswith("## ")]
    start = next((i for i in reversed(heads) if lines[i][3:].strip() == "Stack"), None)
    if start is None:
        return 1, [f"refused: {_line('the section is missing', 'Stack')}; nothing is written"]
    end = next((i for i in heads if i > start), len(lines))
    if not _stack_stale(root, lines[start + 1 : end]):
        return 0, [f"unchanged: {RECORD}"]
    eol = "\r\n" if lines[start].endswith("\r\n") else "\n"
    body = [lines[start].rstrip("\r\n") + eol, eol, _stack(root) + eol]
    lines[start:end] = [*body, eol] if end < len(lines) else body
    path.write_bytes("".join(lines).encode("utf-8"))
    return 0, [f"wrote {RECORD} (section: Stack)"]


def _gap(item: str) -> list[str]:
    tail = {"Recommendation": f"{TODO} (verify)"}
    return [f"- {item}: {GAP}", *(f"  - {k}: {tail.get(k, TODO)}" for k in GAP_KEYS)]


def form_path(root: Path) -> Path:
    """The form for `root`: the project's shipped copy or the plugin's, else the one beside this
    script (the same file in a real install)."""
    import kit_root

    try:
        found = kit_root.kit_file(Path(root), FORM_REL)
    except kit_root.Refused as exc:
        raise CheckError(f"refused: SPEC-0072 rule 8: {exc}; nothing is written") from None
    return found if found.is_file() else FORM


def draft(
    root: Path, answers: str, gaps: list[str], replace: bool = False
) -> tuple[int, list[str]]:
    """Answer 1: write the record; nothing is written on a refusal."""
    from check_licence_notice import without_header

    root = Path(root)
    if (root / RECORD).exists() and not replace:
        return 1, [EXISTS]
    work_type = playbook_format.declaration(root)[0]
    if work_type is None:
        return 1, [NO_WORK_TYPE]
    path = _answers_path(root, answers)
    try:
        critical, held = critical_answers(root, path), grill.answered(str(path))
    except CheckError as exc:
        return 1, [f"refused: {exc}"]
    parts = holders(root)
    own = [i[0] for i in playbook_format.grill_items(playbook_format.path(root, work_type))]
    chosen = next((i for i in own if i in held), None) or "the [delivery] work_type setting"
    by_part = dict(parts)
    capabilities = []
    for m in playbook_format.declared_modules(root):
        ids = sorted(by_part.get(f"shipped {m}", set()) & held)
        capabilities.append(f"- {m}: {', '.join(ids) or 'no answer yet'}")
    needs: list[str] = []
    for item in critical:
        names = [label for label, ids in parts if item in ids]
        needs += _gap(item) if item in gaps or not names else [f"- {item}: {', '.join(names)}"]
    fill = {
        "grill": path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path),
        "shape": f"- Work type: {work_type}\n- Chosen by: {chosen}",
        "capabilities": "\n".join(capabilities) or "- none",
        "domain": "\n".join(f"- {d}" for d in _domains(root)) or "- none",
        "critical": ", ".join(critical) or "none",
        "stack": _stack(root),
        "needs": "\n".join(needs) or "- none",
    }
    text = without_header(form_path(root).read_text(encoding="utf-8"))
    for key, value in fill.items():
        text = text.replace("{" + key + "}", value)
    (root / RECORD).parent.mkdir(parents=True, exist_ok=True)
    (root / RECORD).write_text(text, encoding="utf-8")
    return 0, [f"wrote {RECORD}"]


def sections(text: str) -> dict[str, list[str]]:
    """The record's `## ` sections and lines; `Grill` and `Critical` hold their lines' value."""
    out: dict[str, list[str]] = {}
    current = None
    for line in text.splitlines():
        head = next((k for k in ("Grill", "Critical") if line.startswith(f"{k}: ")), None)
        if head and current is None:
            out[head] = [line[len(head) + 2 :].strip()]
        elif line.startswith("## "):
            current = line[3:].strip()
            out[current] = []
        elif current is not None and line.strip():
            out[current].append(line)
    return out


def needs(lines: list[str]) -> dict[str, tuple[list[str], dict[str, str]]]:
    """The `## Needs` rows: id -> (parts, the gap's lines by key)."""
    out: dict[str, tuple[list[str], dict[str, str]]] = {}
    last = None
    for line in lines:
        row, sub = ROW.match(line), SUB.match(line)
        if row:
            last = row.group(1)
            out[last] = ([p.strip() for p in row.group(2).split(",")], {})
        elif sub and last is not None:
            out[last][1][sub.group(1)] = sub.group(2).strip()
    return out


def _part_known(root: Path, part: str) -> bool:
    found = PART.match(part)
    if not found:
        return False
    kind, name = found.groups()
    if kind == "shipped":
        return playbook_format.path(root, name).is_file()
    return name in (_pack_ids(root) if kind == "pack" else _domains(root))


def read(root: Path) -> dict[str, list[str]] | None:
    path = Path(root) / RECORD
    if not path.is_file():
        return None
    return sections(path.read_text(encoding="utf-8", errors="replace"))


def foundation_pending(root: Path) -> bool:
    """Answer 3's "once a work type is set and before the foundation brief merges", from files: a
    declared work type, a planned brief file `Kind: foundation` (`docs/plan/briefs/`, SPEC-0072
    rule 4) and no foundation record (`docs/architecture.md`) yet."""
    import check_plan  # here: only a project with a declaration reads its plan

    if playbook_format.declaration(root)[0] is None or (root / ARCHITECTURE).is_file():
        return False
    return any(
        playbook_format.FOUNDATION in kinds for _, _, kinds, _ in check_plan._brief_kinds(root)
    )


def _in_tree(root: Path, given: str) -> Path | None:
    """The `Grill:` file when it is a relative path inside the project and present, else None: a
    path outside the checkout is never read (fix list on 6f1dd09f item 1)."""
    if not given or Path(given).is_absolute():
        return None
    path = (Path(root) / given).resolve()
    inside = path.is_relative_to(Path(root).resolve())
    return path if inside and path.is_file() else None


def carried(root: Path, found: dict[str, list[str]], out: list[str]) -> list[str]:
    """The critical answers the record must cover: its own `Critical:` line, checked against the
    composed playbook's critical items, and those of a committed `Grill:` file inside the project;
    the grill writes its answers file outside the repository, so it is never required."""
    if "Critical" not in found:
        out.append(NO_CRITICAL)
        return []
    value = found["Critical"][0]
    ids = [] if value == "none" else [i.strip() for i in value.split(",") if i.strip()]
    try:
        items = grill.composed(root, None)
    except CheckError:
        items = []
    if items and any(i not in {x[0] for x in items if x[3]} for i in ids):
        out.append(NOT_CRITICAL)
    path = _in_tree(root, found.get("Grill", [""])[0])
    try:
        more = critical_answers(root, path) if path else []
    except CheckError:
        more = []  # an unreadable committed file adds nothing; the record's own line holds
    return list(dict.fromkeys([*ids, *more]))


def findings(root: Path) -> list[str]:
    """Answer 3: the record's problems, each naming the rule and the section, never a value."""
    root = Path(root)
    found = read(root)
    if found is None:
        return [MISSING] if foundation_pending(root) else []
    out = [_line("the section is missing", s) for s in SECTIONS if s not in found]
    if "Stack" in found and _stack_stale(root, found["Stack"]):
        out.append(STALE_STACK)
    rows = needs(found.get("Needs", []))
    critical = carried(root, found, out)
    left = [i for i in critical if i not in rows]
    if left:
        out.append(_line(f"{len(left)} critical grill answers have no row", "Needs"))
    for parts, lines in rows.values():
        if parts == [GAP]:
            options = [
                o for o in lines.get("Options", "").split(";") if o.strip() and TODO not in o
            ]
            if len(options) < 2:
                out.append(FEW_OPTIONS)
            if not SOURCE.search(lines.get("Source", "")):
                out.append(NO_SOURCE)
        elif not all(_part_known(root, p) for p in parts):
            out.append(UNKNOWN_PART)
    return list(dict.fromkeys(out))


def digest(root: Path) -> str | None:
    """Answer 7: the first 16 hex digits of the record's SHA-256, line endings as LF; None
    without a record. The standard's yes carries it, so an edit after the yes asks the yes again."""
    path = Path(root) / RECORD
    if not path.is_file():
        return None
    data = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()[:16]


def seal(root: Path) -> str:
    """The words the standard's `Setup` entry ends with: ` (solution <digest>)`, or none."""
    found = digest(root)
    return f" (solution {found})" if found else ""


def sealed(root: Path, bodies: list[str]) -> bool:
    """Answer 7: a yes counts for the record as it is now: with no record, any yes; with one, a
    yes that carries its current digest (as the inventory sign-off names its head)."""
    mark = seal(root)
    return any(mark in b for b in bodies) if mark else bool(bodies)


def _words(slug: str) -> str:
    return slug.replace("-", " ")


def screen(root: Path, team: bool) -> list[str]:
    """Answer 4: the standard screen's lines for the record; none without one."""
    found = read(root)
    if found is None:
        return []
    if team:
        return [
            f"Solution {SINGULAR[s]}: {line[2:]}"
            for s in SECTIONS
            for line in found.get(s, [])
            if line.startswith("- ")
        ]
    shape = next((x for x in found.get("Shape", []) if x.startswith("- Work type: ")), "")
    kind = _words(shape[len("- Work type: ") :]) or "new"
    names = [_words(x[2:].split(":")[0]) for x in found.get("Capabilities", [])]
    names = [n for n in names if n != "none"]
    domains = [_words(x[2:]) for x in found.get("Domain", []) if x[2:] != "none"]
    line = f"Your product is a {kind} product"
    line += f" with {' and '.join(names)}" if names else ""
    line += f", for {' and '.join(domains)}" if domains else ""
    if len(line) > 98:  # the steward's voice: 100 characters a line
        line = f"Your product is a {kind} product with {len(names)} capabilities"
    out = [line + "."]
    gaps = sum(1 for parts, _ in needs(found.get("Needs", [])).values() if parts == [GAP])
    if gaps:
        has = "need has" if gaps == 1 else "needs have"
        out.append(f"{gaps} {has} no ready part; my recommendation is in the record.")
    return out


def cmd_check(root: Path) -> int:
    found = findings(root)
    for line in found:
        print(f"FAIL {NAME}: {line}")
    if found:
        return 1
    print(f"ok {NAME}" if (Path(root) / RECORD).is_file() else f"ok {NAME} (no record)")
    return 0


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    parser = argparse.ArgumentParser(prog="solution.py", add_help=True)
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("draft")
    one.add_argument("--answers", required=True)
    one.add_argument("--gap", action="append", default=[])
    one.add_argument("--replace", action="store_true")
    one.add_argument("--root")
    two = sub.add_parser("check")
    two.add_argument("--root")
    three = sub.add_parser("refresh")
    three.add_argument("--root")
    try:
        opts = parser.parse_args(sys.argv[1:] if argv is None else argv)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    root = Path(opts.root) if opts.root else repo_root()
    if opts.command == "check":
        return run(NAME, lambda: cmd_check(root))
    if opts.command == "refresh":
        code, lines = refresh(root)
    else:
        code, lines = draft(root, opts.answers, opts.gap, opts.replace)
    for line in lines:
        print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
