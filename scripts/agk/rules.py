# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The rule budget, the rules agents drop, and the cut of the rule set (brief 647, ADR-0310,
ADR-0404). Installed in projects.

    python3 rules.py budget [--root DIR] [--check]
    python3 rules.py dropped --since YYYY-MM-DD [--root DIR] [--repo OWNER/REPO] [--api-dir DIR]
    python3 rules.py consolidate --plan [--root DIR] [--since DATE] [--repo O/R] [--api-dir DIR]
    python3 rules.py consolidate --apply --hash HASH [--root DIR]
    python3 rules.py size --pr N [--root DIR] [--repo OWNER/REPO] [--api-dir DIR]
    python3 rules.py imports <script> [--root DIR]

The instruction files are `[rules] files` in `agk.toml` (paths or globs, in order); without it, the
four core files, every file under `.claude/agents/` and `config/review-checklist.md`.

`budget` prints `<path> <words> <rule lines>` for each instruction file. A rule line is a
numbered or bulleted line outside the front matter and fenced code. With `--check` it compares the
counts with `config/rule-budget.txt` and exits 1 on any difference, naming the file. `size_ruling`
states the owner's standing size ruling (ADR-0583 ruling 1); `budget_ruling` accepts a file's rise
only as a move, neither total rising, since ruling 2 ended (ADR-0874). `ceiling_problems` and
`page_problems` hold the totals and the one-page roles that the kit's budget test names. The file's
reserved rows (ADR-1065) are `ceiling`, `low` (the lowest totals), one `raised` per raise above it
with its ADR, and `grounded`; `budget` ends with `ground: due (...)` while a raise stands or the
last grounding is over 30 days old (`ground_line`), in a tree that has the file.
`size --pr N` (GET only) prints the one size line of ruling 1 from `size_count` (changed lines, the
records a brief requires left out, ADR-0749) and `size_guide`, and `records: <n> lines not counted`.
`imports <script>` (a file read only, ADR-0824) reads every import of one `scripts/agk/` file and
prints `Imports: <script> within the standing ruling (ADR-0824)` (exit 0) or one `outside` line
per module (exit 1): within is the standard library less `NETWORK` and `kit_imports` of the
script's folder (`KIT_IMPORTS` and each `check_*.py` whose module-level walk stays offline).

`dropped` reads, with `gh api` GET only or from recorded responses (`--api-dir`: `pulls.json` and
`comments-<n>.json`), the open and merged pull requests updated since DATE, and counts the numbered
items of the `Verdict: fix list` comments by a listed verdict author posted since DATE: one line
per rule tag, newest first, then the items with no tag as references only (never comment text).
An unreadable pull request list is `unknown` (exit 1); a bad call exits 2.

`consolidate --plan` changes no file. It prints one row per rule line,
`<file>:<line> <n> <verdict> [<check>] <count>` (`<n>` is `-` for a bullet; the count is `-`
without `--since`), then `before:`, `after:` and `plan: <hash>`. A verdict other than `keep` comes
only from `config/rule-plan.txt` (`<file> <n> retire <check>` or `<file> <n> guide`); a retire
names a check that exists. `consolidate --apply --hash HASH` writes that plan into the working tree
(a pointer line keeps each number, the how-to goes to the guide, a retired rule gets a catch-log
line, the plan's applied lines are cleared and the budget baseline is rewritten), refuses a changed
plan or a dirty tree, and never commits.
"""

from __future__ import annotations

import ast
import dataclasses
import hashlib
import json
import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from datetime import UTC, date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from check_licence_notice import without_header
from common import (
    CheckError,
    accepted_by_final,
    agent_apps,
    config_source,
    fix_items,
    item_tag,
    repo_root,
    utf8_output,
)
from metrics import ApiDir, Gh, author_of, origin_repo
from reviewers import confirmed_comments, solo_person, verdict_authors

CORE = (
    "CLAUDE.md",
    "constitution/principles.md",
    "config/core-rules.md",
    "config/session-rules.md",
)
CHECKLIST = "config/review-checklist.md"
AGENTS = ".claude/agents"
BASELINE = "config/rule-budget.txt"
RULE_LINE = re.compile(r"\s*(?:\d+\.|[-*+])\s+\S")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
ADDED_RULE = "a rule was added: retire one, or make it a check, in the same pull request"
ADDED_WORDS = (
    "words were added: cut words, or move the how-to into a guide, in the same pull request"
)
LOWER = "lower the baseline to the file in the same pull request"
PLAN = "config/rule-plan.txt"
GUIDE = "docs/guides/session-how-to.md"
CATCH_LOG = "docs/runs/rules-retired.md"
FILES_SETTING = "[rules] files"
NUMBERED = re.compile(r"(\s*)(\d+)\.\s+(.*)")
POINTER = re.compile(r"\s*\d+\.\s+(?:Merged into|Moved to|Retired:)")
USAGE = (
    "usage: rules.py budget [--root DIR] [--check] | "
    "rules.py dropped --since YYYY-MM-DD [--root DIR] [--repo OWNER/REPO] [--api-dir DIR] | "
    "rules.py consolidate --plan [--root DIR] [--since YYYY-MM-DD] [--repo O/R] [--api-dir DIR] | "
    "rules.py consolidate --apply --hash HASH [--root DIR] | "
    "rules.py size --pr N [--root DIR] [--repo OWNER/REPO] [--api-dir DIR] | "
    "rules.py imports <script> [--root DIR]"
)


# --- budget (brief 647 answer 1) --------------------------------------------------------------


def counts(text: str) -> tuple[int, int]:
    """(words of the whole file, rule lines outside the front matter and fenced code). The owner
    and licence header is not counted (ADR-0596)."""
    text = without_header(text)
    lines = text.splitlines()
    start = 0
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
        start = end + 1 if end is not None else 0
    rules, fenced = 0, False
    for line in lines[start:]:
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced and RULE_LINE.match(line):
            rules += 1
    return len(text.split()), rules


DEFAULT_FILES = (*CORE, f"{AGENTS}/*.md", CHECKLIST)


def instruction_files(root: Path) -> list[str]:
    """The files an agent reads: `[rules] files` of agk.toml (paths or globs, in order), else
    the four core files, the agent files and the review checklist; refusals name the setting."""
    try:
        table = config_source(root).get("rules", {})
    except (OSError, UnicodeDecodeError, ValueError):
        raise CheckError(f"agk.toml cannot be read (setting: {FILES_SETTING})") from None
    entries = table.get("files", DEFAULT_FILES) if isinstance(table, dict) else None
    if not isinstance(entries, (list, tuple)) or not all(
        isinstance(e, str) and e.strip() for e in entries
    ):
        raise CheckError(f"{FILES_SETTING} must be a list of paths or globs")
    out: list[str] = []
    for entry in entries:
        if any(ch in entry for ch in "*?["):
            found = sorted(p.relative_to(root).as_posix() for p in root.glob(entry) if p.is_file())
        else:
            found = [entry]
        out.extend(rel for rel in found if rel not in out)
    return out


def budget_lines(root: Path) -> list[str]:
    out = []
    for rel in instruction_files(root):
        path = root / rel
        if path.is_file():
            words, rules = counts(path.read_text(encoding="utf-8"))
            out.append(f"{rel} {words} {rules}")
    return out


# The reserved rows of `config/rule-budget.txt` (brief #2614, ADR-1065): each first word's form.
RESERVED = {
    "ceiling": (re.compile(r"(\d+) (\d+)"), "<words> <rule lines>"),
    "low": (re.compile(r"(\d+) (\d+)"), "<words> <rule lines>"),
    "raised": (re.compile(r"(\d+) (\d+) ADR-(\d{4})"), "<words> <rule lines> ADR-<nnnn>"),
    "grounded": (re.compile(r"(\d{4}-\d{2}-\d{2}) #\d+"), "<YYYY-MM-DD> #<brief>"),
}


@dataclasses.dataclass
class Ledger:
    """The reserved rows: the totals' ceiling, their low mark, each raise as (words, rule lines,
    ADR number, line number), oldest first, and the date of the last grounding."""

    ceiling: tuple[int, int] | None = None
    low: tuple[int, int] | None = None
    raised: list[tuple[int, int, str, int]] = dataclasses.field(default_factory=list)
    grounded: date | None = None

    def owed(self) -> tuple[int, int]:
        """(words, rule lines) that the raises spent and no later cut has paid back."""
        return sum(r[0] for r in self.raised), sum(r[1] for r in self.raised)


def reserve(ledger: Ledger, parts: list[str], number: int) -> str | None:
    """Put the reserved row PARTS of line NUMBER in LEDGER, or return its problem."""
    word = parts[0]
    form, shown = RESERVED[word]
    malformed = f"{BASELINE}: line {number} is not '{word} {shown}'"
    match = form.fullmatch(" ".join(parts[1:]))
    if match is None:
        return malformed
    if word == "raised":
        words, rules = int(match[1]), int(match[2])
        if not words and not rules:
            return malformed  # a raise paid back is removed, never kept as nothing
        ledger.raised.append((words, rules, match[3], number))
        return None
    if getattr(ledger, word) is not None:
        return f"{BASELINE}: line {number}: a second row (setting: {word})"
    if word == "grounded":
        try:
            ledger.grounded = date.fromisoformat(match[1])
        except ValueError:
            return malformed
    else:
        setattr(ledger, word, (int(match[1]), int(match[2])))
    return None


def read_budget(root: Path) -> tuple[dict[str, tuple[int, int]], Ledger, list[str]]:
    """The file rows, the reserved rows and the problems of `config/rule-budget.txt`."""
    found: dict[str, tuple[int, int]] = {}
    ledger = Ledger()
    try:
        text = (root / BASELINE).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return found, ledger, [f"{BASELINE}: cannot be read"]
    problems = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split()
        if parts[0] in RESERVED:
            if problem := reserve(ledger, parts, number):
                problems.append(problem)
            continue
        if len(parts) != 3 or not parts[1].isdigit() or not parts[2].isdigit():
            problems.append(f"{BASELINE}: line {number} is not '<path> <words> <rule lines>'")
            continue
        found[parts[0]] = (int(parts[1]), int(parts[2]))
    return found, ledger, problems


def read_baseline(root: Path) -> tuple[dict[str, tuple[int, int]], list[str]]:
    """The file rows alone; a malformed reserved row is still a problem."""
    found, _, problems = read_budget(root)
    return found, problems


def budget_problems(root: Path) -> list[str]:
    """Each difference between the files and `config/rule-budget.txt`, naming the file."""
    baseline, problems = read_baseline(root)
    if problems:
        return problems
    for rel in instruction_files(root):
        path = root / rel
        if not path.is_file():
            if rel in baseline:
                problems.append(f"{rel}: the file is gone; remove its line from {BASELINE}")
            continue
        if rel not in baseline:
            problems.append(f"{rel}: not in the baseline; add its line to {BASELINE}")
            continue
        words, rules = counts(path.read_text(encoding="utf-8"))
        max_words, max_rules = baseline.pop(rel)
        if rules > max_rules:
            problems.append(f"{rel}: {rules} rule lines, baseline {max_rules}; {ADDED_RULE}")
        elif rules < max_rules:
            problems.append(f"{rel}: {rules} rule lines, baseline {max_rules}; {LOWER}")
        if words > max_words:
            problems.append(f"{rel}: {words} words, baseline {max_words}; {ADDED_WORDS}")
        elif words < max_words:
            problems.append(f"{rel}: {words} words, baseline {max_words}; {LOWER}")
    for rel in sorted(set(baseline) - set(instruction_files(root))):
        problems.append(f"{rel}: not an instruction file; remove its line from {BASELINE}")
    return problems


# The owner's one standing ruling, size (brief #1385); ruling 2 ended (ADR-0874).
STANDING = "ADR-0583"


def size_ruling(changed: int, guide: int | None, findings: int) -> str | None:
    """Ruling 1: at most three times the size guide (300 without one) and no finding is accepted;
    None means the owner is asked as before."""
    guide = guide or 300
    if findings or changed > 3 * guide:
        return None
    return f"Size: {changed} of {guide}, accepted by standing ruling ({STANDING})"


# The records a brief requires, left out of the size count (brief #1788, ADR-0749).
RECORDS = re.compile(
    r"tests/.+|docs/adr/[^/]+\.md|docs/runs/proposed-spec-amendments-[^/]+\.md|changelog\.d/.+"
)
SIZE_GUIDE = re.compile(r"\babout (\d+) changed lines\b")
FILES_LIMIT = 3000  # GitHub lists at most this many files of a pull request
NOT_FINDING = re.compile(
    r"\bmerge (?:of )?(?:origin/)?main\b|\bre-?prove\b|\bevidence record\b", re.I
)
SIZE_ASK = "refused: the size is accepted by the standing ruling (ADR-0583); post no owner question"


def size_count(files: list) -> tuple[int, int]:
    """(counted, records): the changed lines of each file; a file with no line counts 0."""
    counted = records = 0
    for f in files:
        n = int(f.get("additions") or 0) + int(f.get("deletions") or 0)
        if RECORDS.fullmatch(str(f.get("filename") or "")):
            records += n
        else:
            counted += n
    return counted, records


def size_guide(brief_body: str | None) -> int | None:
    """The `about <n> changed lines` of the brief's `Plan:` line, else None (the ruling's 300)."""
    for line in (brief_body or "").splitlines():
        if line.startswith("Plan:"):
            found = SIZE_GUIDE.search(line)
            return int(found.group(1)) if found else None
    return None


def size_findings(verdict: str | None) -> int:
    """The verdict's numbered items that ask for more than a merge of main, a re-prove or an
    evidence record (Q-F4-1); a rejected verdict is one finding."""
    text = (verdict or "").strip()
    if text.startswith("Verdict: rejected"):
        return 1
    return sum(
        1
        for item in fix_items(text)
        if item_tag(item) != "config/session-rules.md 30" and not NOT_FINDING.search(item)
    )


def ruling_in_force(root: Path, adr: str, today: date | None = None) -> bool:
    """Brief #2096 answer 4 (ADR-0871): a standing ruling ADR is in force when its file is
    Accepted or a Final record accepts it, no Accepted ADR withdraws or supersedes it, and its
    `- Ends:` date, if any, is not past TODAY (UTC today by default)."""
    from check_adrs import records  # noqa: PLC0415 - read only when a ruling is asked

    day = (today or datetime.now(UTC).date()).isoformat()
    number = adr.removeprefix("ADR-")
    recs = records(root)
    own = next((r for r in recs if r["number"] == number), None)
    if own is None:
        return False
    recorded = own["status"] == "Proposed" and number in accepted_by_final(root, "HEAD")
    if own["status"] != "Accepted" and not recorded:
        return False
    if any(r["status"] == "Accepted" and number in r["supersedes"] for r in recs):
        return False
    return not (own["ends"] and own["ends"] < day)


def size_withdrawn(root: Path, today: date | None = None) -> bool:
    """Whether ADR-0583 is withdrawn: `ruling_in_force` reads it as not in force. As before brief
    #2096, a tree with no file of it is withdrawn only when an Accepted ADR withdraws it."""
    if not any((root / "docs" / "adr").glob("0583-*.md")):
        from check_adrs import records  # noqa: PLC0415

        number = STANDING.removeprefix("ADR-")
        return any(r["status"] == "Accepted" and number in r["supersedes"] for r in records(root))
    return not ruling_in_force(root, STANDING, today)


def size_line(pull: dict, files: list | None, brief: str | None, verdict: str | None, root: Path):
    """(line, counted or None, accepted): the one size line of pull request PULL."""
    guide = size_guide(brief) or 300
    if (
        files is None
        or len(files) >= FILES_LIMIT
        or len(files) < int(pull.get("changed_files") or 0)
    ):
        return f"Size: unknown of {guide} ({FILES_LIMIT} files or more): ask the owner", None, False
    counted = size_count(files)[0]
    if size_withdrawn(root):
        ask = ": ask the owner" if counted > guide else ""
        return f"Size: {counted} of {guide}, no standing ruling{ask}", counted, False
    line = size_ruling(counted, guide, size_findings(verdict))
    if line:
        return line, counted, True
    return (
        f"Size: {counted} of {guide}, over the standing ruling ({STANDING}): ask the owner",
        counted,
        False,
    )


DIET = "ADR-0874"  # ruling 2 of ADR-0583 ends; the budget only goes down (brief #2099)
RAISED = "(setting: raised)"
GROUND_DAYS = 30  # the "monthly" of skills/ground/SKILL.md, never a setting (ADR-1065)


def budget_ruling(
    rel: str,
    old: int,
    new: int,
    old_rules: int,
    new_rules: int,
    before: tuple[int, int],
    after: tuple[int, int],
) -> str | None:
    """A file's line that rises needs no ruling only as a move: neither total of the rule budget
    (words, rule lines), BEFORE and AFTER the pull request, rises. None means the owner is asked
    (ADR-0583 decision 3); ruling 2 ended (ADR-0874)."""
    rose = new > old or new_rules > old_rules
    if not rose or after[0] > before[0] or after[1] > before[1]:
        return None
    return f"Rule budget: {rel} {old} to {new} words, moved ({DIET})"


def budget_totals(root: Path) -> tuple[int, int]:
    """(words, rule lines) of every instruction file, as `rules.py budget` prints them."""
    words = rules = 0
    for line in budget_lines(root):
        _, w, r = line.rsplit(" ", 2)
        words, rules = words + int(w), rules + int(r)
    return words, rules


def ceiling_problems(root: Path) -> list[str]:
    """Each total over the `ceiling` row (the budget only goes down) or under it (lower it),
    ADR-0874; and each word or rule line above the `low` row that no `raised` row names with an
    ADR that exists, a `low` row above the totals, a `raised` row a cut paid back (ADR-1065)."""
    _, ledger, problems = read_budget(root)
    if problems:
        return problems
    if ledger.ceiling is None or ledger.low is None:
        rows = (("ceiling", ledger.ceiling), ("low", ledger.low))
        return [f"{BASELINE}: no row (setting: {word})" for word, row in rows if row is None]
    for _, _, adr, line in ledger.raised:
        if not any((root / "docs" / "adr").glob(f"{adr}-*.md")):
            problems.append(f"{BASELINE}: line {line}: the ADR is not in docs/adr/ {RAISED}")
    for name, value, cap, low, owed in zip(
        ("words", "rule lines"),
        budget_totals(root),
        ledger.ceiling,
        ledger.low,
        ledger.owed(),
        strict=True,
    ):
        if value < low:
            problems.append(
                f"rule budget: {value} {name}, low mark {low}; "
                "lower the low mark in the same pull request (setting: low)"
            )
        elif cap - low > owed:
            problems.append(
                f"rule budget: {name}: a raise above the low mark names its ADR {RAISED}"
            )
        elif cap - low < owed:
            problems.append(
                f"rule budget: {name}: a cut lowers or removes the newest raised row first {RAISED}"
            )
        if value > cap:
            problems.append(
                f"rule budget: {value} {name}, ceiling {cap}; the budget only goes down ({DIET})"
            )
        elif value < cap:
            problems.append(
                f"rule budget: {value} {name}, ceiling {cap}; "
                "lower the ceiling in the same pull request"
            )
    return problems


def ground_line(root: Path, today: date) -> str | None:
    """The line that says `/agk:ground` is due: a `raised` row stands, or the `grounded` row is
    absent, later than TODAY or over GROUND_DAYS old. None when it is not due, and in a tree with
    no budget file (every project: the file is kit-only)."""
    if not (root / BASELINE).is_file():
        return None
    _, ledger, _ = read_budget(root)
    last = ledger.grounded
    if not ledger.raised and last and 0 <= (today - last).days <= GROUND_DAYS:
        return None
    words, rules = ledger.owed()
    more = f", {rules} rule lines" if rules else ""
    return f"ground: due ({words} words{more} raised; grounded {last or 'never'})"


def page_problems(root: Path, roles: tuple[str, ...], limit: int) -> list[str]:
    """Each role of ROLES whose `.claude/agents/<role>.md` is over LIMIT words (ADR-0874)."""
    problems = []
    for role in roles:
        rel = f"{AGENTS}/{role}.md"
        path = root / rel
        if not path.is_file():
            problems.append(f"{rel}: the file is gone; remove the role from ONE_PAGE")
            continue
        words = counts(path.read_text(encoding="utf-8"))[0]
        if words > limit:
            problems.append(f"{rel}: {words} words, one page is at most {limit} ({DIET})")
    return problems


# --- the standing import ruling (brief #1972, ADR-0824) -----------------------------------------

IMPORTS_ADR = "ADR-0824"
KIT_IMPORTS = ("common", "guard", "config", "playbook_format", "kit_root", "tree_walk")
NETWORK = frozenset(
    ("urllib", "http", "socket", "ssl", "ftplib", "smtplib", "poplib", "imaplib", "nntplib")
    + ("xmlrpc", "webbrowser")
)
IMPORTS_PHRASE = re.compile(  # either word order, any case
    r"standard library and `?common\.py`? only|only (?:the )?standard library and `?common\.py`?",
    re.I,
)
IMPORTS_WARNING = (
    f'{IMPORTS_ADR}: "standard library and common.py only" is read as the kit\'s offline set; '
    "name in Questions any other kit module the build needs"
)
DYNAMIC = ("import_module", "__import__")
# The owner's rulings for one script and one module outside the set (ADR-0824 decision 2), each
# recorded by an ADR: `grill.py` may import `check_domains` (the owner on #1992, ADR-0806).
GRANTED: dict[str, frozenset[str]] = {"grill": frozenset({"check_domains"})}


def _imported(tree: ast.Module, every: bool) -> set[str]:
    """The top-level names TREE imports: at module level (outside functions), or EVERY level; a
    relative import is its dotted text and a dynamic import is `importlib.import_module`."""
    found: set[str] = set()
    nodes = ast.walk(tree) if every else _module_level(tree.body)
    for node in nodes:
        if isinstance(node, ast.Import):
            found |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            found.add(
                ("." * node.level) + (node.module or "")
                if node.level
                else str(node.module).split(".")[0]
            )
        elif every and isinstance(node, ast.Call):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
            if name in DYNAMIC:
                found.add("importlib.import_module" if name == "import_module" else name)
    return found - {"__future__"}


def _module_level(body: list):
    """The statements of BODY and of its blocks, leaving out function bodies."""
    for node in body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        yield node
        for field in ("body", "orelse", "finalbody", "handlers"):
            inner = getattr(node, field, None)
            if isinstance(inner, list):
                yield from _module_level(inner)


def _parsed(path: Path) -> ast.Module | None:
    try:
        return ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        return None


def kit_modules(folder: Path) -> set[str]:
    """The kit's own module names in FOLDER: its `.py` files and its packages."""
    return {p.stem for p in folder.glob("*.py")} | {
        p.parent.name for p in folder.glob("*/__init__.py")
    }


def kit_imports(folder: Path) -> frozenset[str]:
    """The offline set of FOLDER (a file read only): each `KIT_IMPORTS` module and `check_*.py`
    whose module-level imports reach only the standard library less `NETWORK` and other members.
    A file that does not parse, or a module FOLDER does not hold, is not a member; a cycle is
    walked once (the largest set that holds)."""
    kit = kit_modules(folder)
    walks = {}
    for name in sorted({*KIT_IMPORTS, *(p.stem for p in folder.glob("check_*.py"))} & kit):
        tree = _parsed(folder / f"{name}.py")
        if tree is not None:
            walks[name] = _imported(tree, every=False)
    members = set(walks)
    while True:
        out = {m for m in members if any(not _allowed(n, members) for n in walks[m])}
        if not out:
            return frozenset(members)
        members -= out


def _allowed(name: str, members: set[str]) -> bool:
    return name in members or (name in sys.stdlib_module_names and name not in NETWORK)


def imports_withdrawn(root: Path, today: date | None = None) -> bool:
    """Whether ADR-0824 holds no ruling: `ruling_in_force` reads it as not in force (brief #2096:
    a Final record keeps it in force, an `Ends:` date past ends it)."""
    return not ruling_in_force(root, IMPORTS_ADR, today)


def imports(root: Path, script: str) -> int:
    """`rules.py imports <script>`: every import of one `scripts/agk/` file against the ruling."""
    path = Path(script) if Path(script).is_absolute() else root / script
    path = path.resolve()
    folders = {(root / "scripts" / "agk").resolve(), Path(__file__).resolve().parent}
    refusal = None
    if not any(f in path.parents for f in folders):
        refusal = "the script is outside scripts/agk/"
    elif path.parent not in folders:
        refusal = "the script is in a package under scripts/agk/, not a script of it"
    elif path.suffix != ".py":
        refusal = "the script is not a .py file of scripts/agk/"
    elif not path.is_file():
        refusal = "no such script in scripts/agk/"
    if refusal:
        print(f"Imports: refused: {refusal}")
        return 2
    tree = _parsed(path)
    if tree is None:
        print("Imports: refused: a file of scripts/agk/ does not parse")
        return 2
    shown, used = f"scripts/agk/{path.name}", _imported(tree, every=True)
    if imports_withdrawn(root):
        if used - {"common"} <= (set(sys.stdlib_module_names) - NETWORK):
            print(f"Imports: {shown} within the standard library and common.py")
            return 0
        print(f"Imports: {shown}, no standing ruling: ask the owner")
        return 1
    members = set(kit_imports(path.parent) - {path.stem})
    granted = GRANTED.get(path.stem, frozenset())
    outside = sorted(n for n in used if not _allowed(n, members) and n not in granted)
    for name in outside:
        print(
            f"Imports: {shown} imports {name} outside the standing ruling "
            f"({IMPORTS_ADR}): ask the owner"
        )
    if not outside:
        print(f"Imports: {shown} within the standing ruling ({IMPORTS_ADR})")
    return 1 if outside else 0


def size(root: Path, number: int, repo: str | None, api: str | None) -> int:
    """`rules.py size --pr N` (GET only): the size line and the records not counted."""
    if isinstance(config_source(root).get("personal"), dict):
        print("not run: personal mode")
        return 0
    src = ApiDir(Path(api)) if api else Gh(repo or origin_repo())
    pull = src.get(f"pull-{number}", f"repos/{{repo}}/pulls/{number}")
    notes = src.get(f"comments-{number}", f"repos/{{repo}}/issues/{number}/comments")
    if not isinstance(pull, dict) or not isinstance(notes, list):
        print(f"size: unknown (pull request #{number} cannot be read)")
        return 1
    files = src.get(f"files-{number}", f"repos/{{repo}}/pulls/{number}/files")
    found = re.search(r"(?m)^Brief: #(\d+)", str(pull.get("body") or ""))
    brief = (
        src.get(f"brief-{found.group(1)}", f"repos/{{repo}}/issues/{found.group(1)}")
        if found
        else None
    )
    authors = {a.lstrip("@").lower() for a in verdict_authors(root) or []}
    said = [
        str(c.get("body") or "")
        for c in notes
        if author_of(c) in authors and str(c.get("body") or "").startswith("Verdict:")
    ]
    line, _, _ = size_line(
        pull,
        files if isinstance(files, list) else None,
        str((brief or {}).get("body") or "") if isinstance(brief, dict) else None,
        said[-1] if said else None,
        root,
    )
    print(line)
    if isinstance(files, list):
        print(f"records: {size_count(files)[1]} lines not counted")
    return 0


def budget(root: Path, check: bool) -> int:
    if not check:
        for line in budget_lines(root):
            print(line)
        if due := ground_line(root, datetime.now(UTC).date()):
            print(due)
        return 0
    problems = budget_problems(root)
    for problem in problems:
        print(problem)
    if problems:
        return 1
    print("ok rule-budget")
    return 0


# --- dropped (brief 647 answer 2) -------------------------------------------------------------


def tag_counts(root: Path, since: str, repo: str | None, api: str | None) -> dict | None:
    """The fix-list items by a listed verdict author since DATE, by tag; None when the pull
    requests cannot be read (unknown, never 0)."""
    src = ApiDir(Path(api)) if api else Gh(repo or origin_repo())
    pulls = src.get(
        "pulls",
        "repos/{repo}/pulls?state=all&sort=updated&direction=desc",
        lambda chunk: bool(chunk) and str(chunk[-1].get("updated_at") or "")[:10] < since,
    )
    if not isinstance(pulls, list):
        return None
    authors = {a.lstrip("@").lower() for a in verdict_authors(root) or []}
    tags: dict[str, list[str]] = {}
    untagged: list[str] = []
    unread: list[int] = []
    verdicts, prs = 0, set()
    for pull in pulls:
        number = pull.get("number")
        if not isinstance(number, int) or str(pull.get("updated_at") or "")[:10] < since:
            continue
        if pull.get("state") != "open" and not pull.get("merged_at"):
            continue
        notes = src.get(f"comments-{number}", f"repos/{{repo}}/issues/{number}/comments")
        if not isinstance(notes, list):
            unread.append(number)
            continue
        notes = confirmed_comments(notes, agent_apps(root), solo_person(root))
        for note in notes:
            at = str(note.get("created_at") or "")
            if author_of(note) not in authors or at[:10] < since:
                continue
            items = fix_items(str(note.get("body") or ""))
            if not items:
                continue
            verdicts += 1
            prs.add(number)
            for n, item in enumerate(items, 1):
                tag = item_tag(item)
                if tag is None:
                    untagged.append(f"untagged #{number} comment {note.get('id')} item {n}")
                else:
                    tags.setdefault(tag, []).append(at)
    return {"tags": tags, "untagged": untagged, "unread": unread, "verdicts": verdicts, "prs": prs}


def dropped(root: Path, since: str, repo: str | None, api: str | None) -> int:
    found = tag_counts(root, since, repo, api)
    if found is None:
        print("dropped: unknown (the pull requests cannot be read)")
        return 1
    tags, untagged = found["tags"], found["untagged"]
    total = sum(len(v) for v in tags.values()) + len(untagged)
    print(
        f"dropped since {since}: {total} fix-list items in {found['verdicts']} verdicts "
        f"on {len(found['prs'])} pull requests"
    )
    # newest first; on the same time the larger count first
    for tag, ats in sorted(tags.items(), key=lambda kv: (max(kv[1]), len(kv[1])), reverse=True):
        print(f"{len(ats)} {tag} (newest {max(ats)[:10]})")
    print(f"untagged: {len(untagged)}")
    for line in untagged:
        print(line)
    for number in found["unread"]:
        print(f"unread: #{number}")
    return 0


# --- consolidate (brief 647 build (b), ADR-0404) -----------------------------------------------


def rule_rows(text: str) -> list[tuple[int, str | None, int]]:
    """(1-based line, number or None for a bullet, lines in the block) of each rule line; a
    block is the line and the indented lines right after it that are not rule lines."""
    lines = text.splitlines()
    start = 0
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
        start = end + 1 if end is not None else 0
    rows: list[tuple[int, str | None, int]] = []
    fenced = False
    for i in range(start, len(lines)):
        line = lines[i]
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if fenced or not RULE_LINE.match(line):
            continue
        size = 1
        while (
            i + size < len(lines)
            and lines[i + size][:1].isspace()
            and lines[i + size].strip()
            and not RULE_LINE.match(lines[i + size])
            and not lines[i + size].lstrip().startswith("```")
        ):
            size += 1
        number = NUMBERED.match(line)
        rows.append((i + 1, number.group(2) if number else None, size))
    return rows


def read_plan(root: Path, files: list[str]) -> tuple[dict[tuple[str, str], tuple], list[str]]:
    """The verdicts of `config/rule-plan.txt` by (file, number), and the problems, each naming
    the plan file. A missing plan file is an empty plan."""
    path = root / PLAN
    if not path.is_file():
        return {}, []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {}, [f"{PLAN}: cannot be read"]
    plan: dict[tuple[str, str], tuple] = {}
    problems = []
    for at, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = line.split()
        where = f"{PLAN}: line {at}"
        if len(parts) == 4 and parts[2] == "retire":
            if not (root / parts[3]).is_file():
                problems.append(f"{where}: the check {parts[3]} is not found")
                continue
            entry: tuple = ("retire", parts[3])
        elif len(parts) == 3 and parts[2] == "guide":
            entry = ("guide",)
        else:
            problems.append(f"{where} is not '<file> <n> retire <check>' or '<file> <n> guide'")
            continue
        if parts[0] not in files or not (root / parts[0]).is_file():
            problems.append(f"{where}: {parts[0]} is not an instruction file")
            continue
        numbers = [n for _, n, _ in rule_rows((root / parts[0]).read_text(encoding="utf-8"))]
        if numbers.count(parts[1]) != 1:
            problems.append(f"{where}: {parts[0]} has no one numbered rule {parts[1]}")
            continue
        if (parts[0], parts[1]) in plan:
            problems.append(f"{where}: {parts[0]} {parts[1]} is planned twice")
            continue
        plan[(parts[0], parts[1])] = entry
    return plan, problems


def build_plan(root: Path) -> tuple[list[dict], dict[str, str], dict[str, str], list[str]]:
    """The rows, the texts before, the texts after and the problems."""
    files = [rel for rel in instruction_files(root) if (root / rel).is_file()]
    plan, problems = read_plan(root, files)
    rows: list[dict] = []
    before: dict[str, str] = {}
    after: dict[str, str] = {}
    guide: list[str] = []
    log: list[str] = []
    today = datetime.now(UTC).date().isoformat()
    for rel in files:
        text = (root / rel).read_text(encoding="utf-8")
        before[rel] = text
        lines = text.splitlines()
        changed = False
        for at, number, size in reversed(rule_rows(text)):
            entry = plan.get((rel, number)) if number else None
            verdict = entry or ("keep",)
            rows.append(
                {
                    "file": rel,
                    "line": at,
                    "n": number or "-",
                    "verdict": list(verdict),
                    "text": "\n".join(lines[at - 1 : at - 1 + size]),
                }
            )
            if entry is None:
                continue
            match = NUMBERED.match(lines[at - 1])
            if match is None:  # a planned rule is a numbered one (read_plan)
                continue
            indent, body = match.group(1), [match.group(3)]
            body += [x.strip() for x in lines[at : at - 1 + size]]
            if entry[0] == "retire":
                pointer = f"Retired: enforced by `{entry[1]}` (rules.py consolidate)."
                log.append(f"- {today} {rel} {number}: retired, enforced by `{entry[1]}`")
            else:
                pointer = f"Moved to `{GUIDE}` (rules.py consolidate)."
                guide.append(f"## {rel} rule {number}\n\n{' '.join(body)}\n")
            lines[at - 1 : at - 1 + size] = [f"{indent}{number}. {pointer}"]
            changed = True
        if changed:
            after[rel] = "\n".join(lines) + ("\n" if text.endswith("\n") else "")
    rows.sort(key=lambda r: (files.index(r["file"]), r["line"]))
    if guide:
        old = read_or(root / GUIDE, GUIDE_HEAD)
        after[GUIDE] = old + "".join(f"\n{g}" for g in reversed(guide))
    if log:
        after[CATCH_LOG] = read_or(root / CATCH_LOG, LOG_HEAD) + "".join(
            f"{x}\n" for x in reversed(log)
        )
    if plan:
        after[PLAN] = "".join(
            f"{x}\n"
            for x in (root / PLAN).read_text(encoding="utf-8").splitlines()
            if not x.strip() or x.lstrip().startswith("#")
        )
    baseline = budget_after(root, files, {**before, **after})
    if baseline is not None:
        after[BASELINE] = baseline
    return rows, before, after, problems


GUIDE_HEAD = (
    "# Session how-to\n\nThe how-to that `rules.py consolidate` moved out of the rule files. Each "
    "section names the file and the rule number it came from; the rule file keeps the number with "
    "a pointer here.\n"
)
LOG_HEAD = (
    "# Rules retired\n\nOne line per rule that `rules.py consolidate` retired, naming the check "
    "that enforces it. The rule file keeps the number with a pointer.\n\n"
)


def read_or(path: Path, default: str) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else default


def budget_after(root: Path, files: list[str], texts: dict[str, str]) -> str | None:
    """`config/rule-budget.txt` with each line rewritten to the counts of the texts; None when
    there is no baseline or nothing changes."""
    path = root / BASELINE
    if not path.is_file():
        return None
    old = path.read_text(encoding="utf-8")
    out = []
    for line in old.splitlines():
        parts = line.split()
        if line.strip() and not line.startswith("#") and len(parts) == 3 and parts[0] in texts:
            words, rules = counts(texts[parts[0]])
            line = f"{parts[0]} {words} {rules}"
        out.append(line)
    new = "\n".join(out) + ("\n" if old.endswith("\n") else "")
    return None if new == old else new


def plan_hash(rows: list[dict], after: dict[str, str]) -> str:
    """The rows and the texts the apply would write, ignoring the catch-log date."""
    data = {
        "rows": rows,
        "after": {k: v for k, v in after.items() if k != CATCH_LOG},
        "log": [x.split(" ", 2)[2] for x in after.get(CATCH_LOG, "").splitlines() if x[:2] == "- "],
    }
    blob = json.dumps(data, sort_keys=True).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:12]


def totals(texts: dict[str, str], files: list[str]) -> tuple[int, int]:
    words = rules = 0
    for rel in files:
        w, r = counts(texts[rel])
        words, rules = words + w, rules + r
    return words, rules


def in_force(texts: dict[str, str], files: list[str]) -> int:
    count = 0
    for rel in files:
        lines = texts[rel].splitlines()
        count += sum(1 for at, _, _ in rule_rows(texts[rel]) if not POINTER.match(lines[at - 1]))
    return count


def consolidate_plan(root: Path, since: str | None, repo: str | None, api: str | None) -> int:
    rows, before, after, problems = build_plan(root)
    for problem in problems:
        print(f"consolidate: {problem}")
    if problems:
        return 1
    found = tag_counts(root, since, repo, api) if since else None
    if since and found is None:
        print("consolidate: counts unknown (the pull requests cannot be read)")
    for row in rows:
        if found is None:
            count = "-"
        else:
            count = str(len(found["tags"].get(f"{row['file']} {row['n']}", [])))
        print(f"{row['file']}:{row['line']} {row['n']} {' '.join(row['verdict'])} {count}")
    files = list(before)
    new = {**before, **{k: v for k, v in after.items() if k in before}}
    w0, r0 = totals(before, files)
    w1, r1 = totals(new, files)
    print(f"before: {w0} words, {r0} rule lines, {in_force(before, files)} in force")
    print(f"after: {w1} words, {r1} rule lines, {in_force(new, files)} in force")
    print(f"plan: {plan_hash(rows, after)}")
    return 0


def dirty(root: Path) -> str | None:
    """None for a clean git work tree, else the refusal."""
    try:
        proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
            ["git", "status", "--porcelain"],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
    except OSError:
        return "git cannot be run"
    if proc.returncode != 0:
        return "the root is not a git work tree"
    if proc.stdout.strip():
        return "the working tree is dirty; commit or stash first"
    return None


def consolidate_apply(root: Path, wanted: str) -> int:
    rows, _before, after, problems = build_plan(root)
    for problem in problems:
        print(f"consolidate: {problem}")
    if problems:
        return 1
    refusal = dirty(root)
    if refusal is None and plan_hash(rows, after) != wanted:
        refusal = "the plan has changed since --plan; run --plan again and pass its hash"
    if refusal is not None:
        print(f"consolidate: refused: {refusal}")
        return 1
    for rel, text in sorted(after.items()):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print(f"wrote {rel}")
    print("consolidate: applied; nothing is committed")
    return 0


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = sys.argv[1:] if argv is None else argv
    if not args or args[0] not in ("budget", "dropped", "consolidate", "size", "imports"):
        print(USAGE)
        return 2
    command, rest = args[0], args[1:]
    if command == "imports":
        return imports_main(rest)
    flags = {
        "budget": {"--check"},
        "dropped": set(),
        "consolidate": {"--plan", "--apply"},
        "size": set(),
    }[command]
    valued = {"--root"} | {
        "budget": set(),
        "dropped": {"--since", "--repo", "--api-dir"},
        "consolidate": {"--since", "--repo", "--api-dir", "--hash"},
        "size": {"--pr", "--repo", "--api-dir"},
    }[command]
    opts: dict[str, str] = {}
    i = 0
    while i < len(rest):
        if rest[i] in flags:
            opts[rest[i]] = ""
            i += 1
        elif rest[i] in valued and i + 1 < len(rest):
            opts[rest[i]] = rest[i + 1]
            i += 2
        else:
            print(USAGE)
            return 2
    root = Path(opts["--root"]).resolve() if "--root" in opts else repo_root()
    try:
        if command == "budget":
            return budget(root, "--check" in opts)
        if command == "consolidate":
            return consolidate(root, opts)
        if command == "size":
            if not opts.get("--pr", "").isdigit():
                print(USAGE)
                return 2
            return size(root, int(opts["--pr"]), opts.get("--repo"), opts.get("--api-dir"))
        if not DATE.fullmatch(opts.get("--since", "")):
            print(USAGE)
            return 2
        return dropped(root, opts["--since"], opts.get("--repo"), opts.get("--api-dir"))
    except CheckError as exc:
        print(f"{command}: {exc}")
        return 1


def imports_main(rest: list[str]) -> int:
    """`imports <script> [--root DIR]`: one script, at most one `--root`."""
    root, scripts = None, []
    i = 0
    while i < len(rest):
        if rest[i] == "--root" and i + 1 < len(rest) and root is None:
            root, i = Path(rest[i + 1]).resolve(), i + 2
        elif rest[i].startswith("--"):
            print(USAGE)
            return 2
        else:
            scripts.append(rest[i])
            i += 1
    if len(scripts) != 1:
        print(USAGE)
        return 2
    return imports(root or repo_root(), scripts[0])


def consolidate(root: Path, opts: dict[str, str]) -> int:
    plan, apply = "--plan" in opts, "--apply" in opts
    since = opts.get("--since")
    if plan == apply or (since is not None and not DATE.fullmatch(since)):
        print(USAGE)
        return 2
    if plan:
        if "--hash" in opts:
            print(USAGE)
            return 2
        return consolidate_plan(root, since, opts.get("--repo"), opts.get("--api-dir"))
    if not opts.get("--hash") or {"--since", "--repo", "--api-dir"} & set(opts):
        print(USAGE)
        return 2
    return consolidate_apply(root, opts["--hash"])


if __name__ == "__main__":
    sys.exit(main())
