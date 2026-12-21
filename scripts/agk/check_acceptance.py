# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The acceptance record and its check (SPEC-0051 rules 2 to 5 and 7; REQ-058). Installed: a
verbatim entry of `kit/manifest.json`; a step of `agk-governance` after `check_runbooks.py`.

    python3 scripts/agk/check_acceptance.py [--comments FILE | --queue] [--root DIR]
    python3 scripts/agk/check_acceptance.py status [--root DIR]
    python3 scripts/agk/check_acceptance.py draft <slug> [--root DIR]
    python3 scripts/agk/check_acceptance.py goals|due [--issues FILE] [--root DIR]

The check reads every `docs/acceptance/<slug>.md` and prints `ok acceptance (<n> records)`, or one
`FAIL acceptance: rule <n>: <file>: <problem>` line per problem and exits 1, naming the rule of
SPEC-0051 and the file and never a quote, a value or an answer. `status` prints one line per record,
`<slug> accepted`, `<slug> accepted with <n> not met`, `<slug> proposed` or `<slug> stale`, and
writes nothing; a record the check refuses for anything but its status is never shown as accepted.
`draft` prints, writing nothing, the record rule 3 asks for a discovery document: one goal `G-1`
quoting the whole `success` answer (one per line of a longer answer), `not met`, status
`proposed`; the `accept` skill saves it and splits it (brief #2420, ADR-1005).
`goals` prints one line `Goal: <slug> G-<n>` per `not met` goal of each accepted record and `due`
one line `Accept: <slug>` per discovery document that has goals and no record, for the conductor to
file one brief each (rule 8, brief #2430). With `--issues FILE` (the saved open issues) a line that
an open issue's body carries on a line of its own is left out; a list that cannot be read is
refused, never taken as empty. Both write nothing and print no quote.

Files and git only: no network, and no piece of evidence is ever run or opened beyond parsing a
named test file. The discovery document is read through `front_door.py`. An `accepted` status
passes only with `--comments FILE` (saved pull request comments), when a yes read by
`reviewers.acceptance_heads` names a head of this tree's history where the record equals its text
apart from the status line, there `proposed` (rule 6); without the option it fails. The yes is
needed only for an `accepted` record that is new or changed against the merge base with the default
branch (`common.resolve_base`, amendment 312): one whose text there is the same passes, its yes read
when it was accepted; with no base outside CI the yes is still needed (brief #2426, ADR-1004).
Without `--comments`, a non-empty `AGK_PR_COMMENTS` names the file (`prepush.py --pr-comments` sets
it), a regular file and not a link. `--queue` (the merge queue's run) checks every rule but the yes,
which the pull request's own run read. Exit 0 ok, 1 refused, 2 usage.
"""

from __future__ import annotations

import ast
import os
import re
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from check_final_clearance import comments_of
from check_specs import in_history
from common import (
    CheckError,
    agent_apps,
    config_source,
    merge_base,
    option_pairs,
    repo_root,
    resolve_base,
    review_mode,
    run,
    show,
    utf8_output,
)
from front_door import (
    ANSWER_END,
    ANSWER_START,
    DIR,
    END,
    RUN_RECORD,
    SLUG,
    START,
    document_problems,
    guard_problems,
    sections_of,
)
from impact import matches
from reviewers import acceptance_heads, solo_person, spec_approvers

NAME = "acceptance"
FOLDER = "docs/acceptance"
USAGE = (
    "usage: check_acceptance.py [--comments FILE | --queue] [--root DIR] | status [--root DIR]"
    " | draft <slug> [--root DIR] | goals|due [--issues FILE] [--root DIR]"
)
NO_GOALS = "not known yet"
NOT_MET = "not met"
DIGEST = re.compile(r"- Success digest: ([0-9a-f]{64})")
STATUS = re.compile(r"- Status: (proposed|accepted)")
GOAL = re.compile(r'- G-([1-9]\d*): "(.+)" -> (.+)')
PATH = r"[A-Za-z0-9_-][A-Za-z0-9._-]*(?:/[A-Za-z0-9_-][A-Za-z0-9._-]*)*"
TEST = re.compile(rf"test ({PATH})::(test\w*)")
WORD = re.compile(r"\w+")

Goal = tuple[int, str, str]
QUEUE = "queue"  # `--queue`: every rule but the yes (brief #2426 answer 3)
VARIABLE = "AGK_PR_COMMENTS"  # the comments file when `--comments` is not given (answer 2)
UNREAD = f"the comments file cannot be read (setting: {VARIABLE})"


def inside(root: Path, rel: str) -> Path | None:
    """The regular file at `rel` when it is one and does not lead out of the tree, else None."""
    full = root / rel
    try:
        fits = full.resolve().is_relative_to(root.resolve())
    except (OSError, RuntimeError):
        return None
    return full if fits and full.is_file() else None


def read(path: Path | None) -> str | None:
    try:
        return path.read_text(encoding="utf-8") if path is not None else None
    except (OSError, UnicodeDecodeError):
        return None


def success_of(text: str) -> tuple[str | None, str]:
    """The digest and words of the `success` answer of a document `document_problems` passed."""
    lines = text.split("\n")
    if lines.count(END) == 1:
        first = next(i for i, ln in enumerate(lines) if START.match(ln))
        lines = lines[:first] + lines[lines.index(END) + 1 :]
    rows = [ln for name, body in sections_of(lines) if name == "Answers" for ln in body]
    i = 0
    while i < len(rows):
        quote = ANSWER_START.match(rows[i])
        if quote:
            end = rows.index(ANSWER_END, i + 1)
            if rows[i - 1].startswith("- success:"):
                return quote.group(1), "\n".join(rows[i + 1 : end])
            i = end
        i += 1
    return None, ""


def one_line(rule: int, rel: str, what: str) -> str:
    return f"rule {rule}: {rel}: {what}"


def form_of(rel: str, stem: str, lines: list[str]) -> tuple[list[str], list[Goal]]:
    """Rule 3: the lines and the section; the goals as written."""
    out = []
    if not SLUG.fullmatch(stem):
        out.append(one_line(3, rel, "the file name is not a slug"))
    if not re.match(r"# Acceptance: \S", lines[0]):
        out.append(one_line(3, rel, "the first line is not `# Acceptance: <title>`"))
    goals_at = lines.index("## Goals") if "## Goals" in lines else None
    head = lines if goals_at is None else lines[:goals_at]
    for label, shape in (
        ("Discovery", re.compile(rf"- Discovery: {re.escape(DIR)}/{re.escape(stem)}\.md")),
        ("Success digest", DIGEST),
        ("Status", STATUS),
    ):
        named = [ln for ln in head if ln.startswith(f"- {label}:")]
        if len(named) != 1 or not shape.fullmatch(named[0]):
            out.append(one_line(3, rel, f"the `- {label}:` line is missing, wrong or repeated"))
    if goals_at is None:
        return [*out, one_line(3, rel, "the `## Goals` section is missing")], []
    if lines.count("## Goals") > 1:
        out.append(one_line(3, rel, "the `## Goals` section is repeated"))
    goals: list[Goal] = []
    for ln in dict(sections_of(lines)).get("Goals", []):
        found = GOAL.fullmatch(ln)
        if found:
            goals.append((int(found[1]), found[2], found[3]))
        elif ln.strip():
            out.append(one_line(3, rel, "a line of `## Goals` is not a goal of the form"))
    if not goals and not out:
        out.append(one_line(3, rel, "`## Goals` holds no goal"))
    return out, goals


def goal_problems(rel: str, answer: str, goals: list[Goal]) -> list[str]:
    """Rule 2: numbered once from G-1, and the quotes, once each and in order, make the answer."""
    numbers = [n for n, _, _ in goals]
    quotes = [q for _, q, _ in goals]
    out = []
    if len(set(numbers)) != len(numbers):
        out.append(one_line(2, rel, "a goal is repeated"))
    elif numbers != list(range(1, len(numbers) + 1)):
        out.append(one_line(2, rel, "the goals are not numbered G-1 to G-<n> in order"))
    if len(set(quotes)) != len(quotes):
        out.append(one_line(2, rel, "a quote is repeated"))
    if any(q not in answer for q in quotes):
        out.append(one_line(2, rel, "a quote is not in the `success` answer"))
    if any(not WORD.search(q) for q in quotes):
        out.append(one_line(2, rel, "a quote holds no word"))
    if out:
        return out
    spans = []
    at = 0
    for quote in quotes:
        start = answer.find(quote, at)
        if start < 0:
            return [one_line(2, rel, "the quotes are not in the order of the answer")]
        spans.append((start, start + len(quote)))
        at = start + len(quote)
    for word in WORD.finditer(answer):
        held = any(s <= word.start() and word.end() <= e for s, e in spans)
        if not held and word[0] != "and":
            return [one_line(2, rel, "the quotes do not together make the answer")]
    return []


def test_globs(root: Path) -> list[str]:
    """The test globs of the project's `[testing]` map; none when the settings cannot be read."""
    try:
        table = config_source(root).get("testing")
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return []
    entries = table.get("map") if isinstance(table, dict) else None
    globs: list[str] = []
    for entry in entries if isinstance(entries, list) else []:
        tests = entry.get("tests") if isinstance(entry, dict) else None
        globs += [g for g in tests if isinstance(g, str)] if isinstance(tests, list) else []
    return globs


def defines_test(path: Path, name: str) -> bool:
    """Whether the Python file defines `name` in its module or a class; the file is never run."""
    try:
        body = ast.parse(path.read_text(encoding="utf-8")).body
    except (OSError, UnicodeDecodeError, SyntaxError, ValueError):
        return False
    while body:
        node = body.pop()
        if isinstance(node, ast.ClassDef):
            body += node.body
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name == name:
            return True
    return False


def item_problem(root: Path, globs: list[str], item: str) -> tuple[int, str] | None:
    """Rule 4: one evidence item of the three kinds, naming a file that exists on the tree."""
    kind, _, where = item.partition(" ")
    if kind in ("run", "demo"):
        if not RUN_RECORD.fullmatch(where):
            return 4, f"a `{kind}` item does not name a file directly under docs/runs/"
        return None if inside(root, where) else (4, f"the file of a `{kind}` item does not exist")
    if kind != "test":
        return 4, "an evidence item is of no known kind"
    found = TEST.fullmatch(item)
    if not found:
        return 4, "a `test` item is not `test <path>::<name>`"
    rel, name = found[1], found[2]
    if not rel.startswith("tests/") and not any(matches(rel, g) for g in globs):
        return 4, "the file of a `test` item is not under tests/ or in the `[testing]` map"
    path = inside(root, rel)
    if path is None:
        return 4, "the file of a `test` item does not exist"
    if path.suffix != ".py" or not defines_test(path, name):
        return 4, "the file of a `test` item defines no such Python test function"
    return None


def evidence_problems(root: Path, rel: str, goals: list[Goal]) -> list[str]:
    globs = test_globs(root)
    out: list[str] = []
    for _, _, evidence in goals:
        items = evidence.split(", ")
        if NOT_MET in items and len(items) > 1:
            out.append(one_line(3, rel, "a goal is both `not met` and has evidence"))
            continue
        for item in items:
            problem = None if item == NOT_MET else item_problem(root, globs, item)
            if problem and one_line(problem[0], rel, problem[1]) not in out:
                out.append(one_line(problem[0], rel, problem[1]))
    return out


def has_yes(root: Path, rel: str, lines: list[str], heads: set[str]) -> bool:
    """Rule 6: a head in this tree's history where the record is this text, status `proposed`."""
    at = next(i for i, ln in enumerate(lines) if STATUS.fullmatch(ln))
    asked = [*lines[:at], "- Status: proposed", *lines[at + 1 :]]
    for head in sorted(heads):
        old = show(root, head, rel) if in_history(root, head) else None
        if old is not None and old.split("\n") == asked:
            return True
    return False


def at_base(root: Path, rel: str, text: str) -> bool:
    """Amendment 312: the record is this text at the merge base with the default branch (answer 1);
    False when no base resolves outside CI (fail closed). A missing merge base is refused."""
    base = resolve_base(root)
    return base is not None and show(root, merge_base(root, base), rel) == text


def inspect(root: Path, path: Path, heads: set[str] | str | None = None) -> tuple[list[str], str]:
    """The problems of one record and its state of rule 7; HEADS `queue` skips the yes."""
    rel = f"{FOLDER}/{path.name}"
    text = read(inside(root, rel))
    if text is None:
        return [one_line(3, rel, "not readable")], "stale"
    found = guard_problems(5, rel, text)
    lines = text.split("\n")
    stem = path.stem
    form, goals = form_of(rel, stem, lines)
    if form:
        return found + form, "proposed"
    doc_rel = f"{DIR}/{stem}.md"
    doc = read(inside(root, doc_rel))
    if doc is None:
        return [*found, one_line(3, rel, "the discovery document does not exist")], "stale"
    if document_problems(doc_rel, doc):
        return [*found, one_line(2, rel, "the discovery document fails its own check")], "stale"
    if lines[0].removeprefix("# Acceptance: ") != doc.split("\n")[0].removeprefix("# Discovery: "):
        return [*found, one_line(3, rel, "the title is not the discovery document's")], "proposed"
    digest, answer = success_of(doc)
    if digest is None or answer.strip().rstrip(".").casefold() == NO_GOALS:
        return [*found, one_line(2, rel, "the `success` answer is open: no goals")], "stale"
    named = next(m for ln in lines if (m := DIGEST.fullmatch(ln)))
    if named[1] != digest:
        return [*found, one_line(2, rel, "stale: the digest is not the answer's")], "stale"
    out = found + goal_problems(rel, answer, goals) + evidence_problems(root, rel, goals)
    accepted = next(m for ln in lines if (m := STATUS.fullmatch(ln)))[1] == "accepted"
    if out or not accepted:
        state = "proposed"
    else:
        unmet = sum(1 for _, _, evidence in goals if evidence == NOT_MET)
        state = f"accepted with {unmet} not met" if unmet else "accepted"
    said = isinstance(heads, set) and has_yes(root, rel, lines, heads)
    if not accepted or heads == QUEUE or said or at_base(root, rel, text):
        return out, state
    if heads is None:
        out.append(one_line(6, rel, "`accepted` needs the owner's yes, not readable yet"))
    else:
        out.append(one_line(6, rel, "no yes names a head where the record is this text"))
    return out, state


def draft(root: Path, slug: str) -> tuple[str, bool]:
    """Brief #2420 answer 2: the record rule 3 asks for, or the one refusal of rules 2 and 3."""
    if not SLUG.fullmatch(slug):
        return one_line(3, FOLDER, "the name is not a slug"), False
    rel, doc_rel = f"{FOLDER}/{slug}.md", f"{DIR}/{slug}.md"
    doc = read(inside(root, doc_rel))
    if doc is None:
        return one_line(3, rel, "the discovery document does not exist"), False
    if document_problems(doc_rel, doc):
        return one_line(2, rel, "the discovery document fails its own check"), False
    digest, answer = success_of(doc)
    if digest is None or answer.strip().rstrip(".").casefold() == NO_GOALS:
        return one_line(2, rel, "the `success` answer is open: no goals"), False
    parts = [ln.strip() for ln in answer.split("\n") if WORD.search(ln)]
    title = doc.split("\n")[0].removeprefix("# Discovery: ")
    lines = [f"# Acceptance: {title}", "", f"- Discovery: {doc_rel}"]
    lines += [f"- Success digest: {digest}", "- Status: proposed", "", "## Goals", ""]
    lines += [f'- G-{n}: "{part}" -> {NOT_MET}' for n, part in enumerate(parts, 1)]
    return "\n".join(lines) + "\n", True


def cmd_draft(root: Path, slug: str) -> int:
    text, ok = draft(root, slug)
    if not ok:
        print(f"FAIL {NAME}: {text}")
        return 1
    print(text, end="")
    return 0


def records(root: Path) -> list[Path]:
    return sorted((root / FOLDER).glob("*.md"))


def yes_heads(root: Path, items: list[dict], slug: str) -> set[str]:
    """The heads the saved comments ITEMS say yes to for one record (rule 6)."""
    solo = review_mode(root) == "solo"
    return acceptance_heads(
        items, spec_approvers(root), slug, agent_apps(root), solo_person(root), solo
    )


def variable_file() -> Path | None:
    """Answer 2: the file a non-empty AGK_PR_COMMENTS names, a regular file and not a link."""
    value = os.environ.get(VARIABLE, "")
    if not value:
        return None
    path = Path(value)
    if path.is_symlink() or not path.is_file():
        raise CheckError(UNREAD)
    return path


def cmd_check(root: Path, comments: Path | None = None, queue: bool = False) -> int:
    paths = records(root)
    items: list[dict] | None = None
    if not queue:
        given = comments if comments is not None else variable_file()
        try:
            items = comments_of(given) if given is not None else None
        except CheckError:
            if comments is not None:
                raise
            raise CheckError(UNREAD) from None
    problems: list[str] = []
    for path in paths:
        heads: set[str] | str | None = QUEUE if queue else None
        if items is not None:
            heads = yes_heads(root, items, path.stem)
        problems += inspect(root, path, heads)[0]
    if problems:
        for problem in problems:
            print(f"FAIL {NAME}: {problem}")
        return 1
    print(f"ok {NAME} ({len(paths)} records)")
    return 0


def cmd_status(root: Path) -> int:
    for path in records(root):
        print(f"{path.stem} {inspect(root, path, QUEUE)[1]}")  # the state reads no yes
    return 0


def carried_lines(path: Path | None) -> set[str]:
    """The lines of the saved open issues' bodies. A failed read is refused, never read as `no
    issue`: the conductor would file every brief a second time."""
    if path is None:
        return set()
    unread = CheckError("the issue list cannot be read (option: --issues)")
    text = read(path)
    try:
        items = comments_of(path)
    except CheckError:
        raise unread from None
    empty_list = bool(text) and not text.strip("[], \r\n") and "[" in text
    if any("body" not in item for item in items) or not (items or empty_list):
        raise unread
    bodies = [item["body"] for item in items if item.get("state") != "closed"]
    return {ln.rstrip() for body in bodies if isinstance(body, str) for ln in body.splitlines()}


def unmet_goals(root: Path) -> list[str]:
    """Rule 8: the `Goal:` line of each `not met` goal of the accepted records."""
    out = []
    for path in records(root):
        if inspect(root, path, QUEUE)[1].startswith("accepted"):  # the state reads no yes
            lines = (read(path) or "").split("\n")
            goals = form_of(path.name, path.stem, lines)[1]
            out += [f"Goal: {path.stem} G-{n}" for n, _, evidence in goals if evidence == NOT_MET]
    return out


def due_records(root: Path) -> list[str]:
    """The `Accept:` line of each discovery document with goals (`draft` takes it) and no record."""
    slugs = [path.stem for path in sorted((root / DIR).glob("*.md"))]
    missing = [slug for slug in slugs if not (root / FOLDER / f"{slug}.md").exists()]
    return [f"Accept: {slug}" for slug in missing if draft(root, slug)[1]]


def cmd_unfiled(root: Path, command: str, issues: Path | None) -> int:
    """`goals` and `due`: their lines that no open issue carries (brief #2430)."""
    carried = carried_lines(issues)
    for line in unmet_goals(root) if command == "goals" else due_records(root):
        if line not in carried:
            print(line)
    return 0


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = list(sys.argv[1:] if argv is None else argv)
    status = args[:1] == ["status"]
    unfiled = args[0] if args[:1] in (["goals"], ["due"]) else None
    slug = args[1] if args[:1] == ["draft"] and len(args) > 1 else None
    args = args[1:] if status or unfiled else args[2:] if slug is not None else args
    queue = not status and unfiled is None and slug is None and "--queue" in args
    args = [a for a in args if a != "--queue"] if queue else args
    opts = dict(option_pairs(args, strict=False))
    known = {"--root"} if status or slug is not None else {"--root", "--comments"}
    known = {"--root", "--issues"} if unfiled else known
    root = Path(opts["--root"]) if "--root" in opts else None
    bad_root = root is not None and not root.is_dir()
    both = queue and "--comments" in opts
    if len(args) % 2 or len(opts) * 2 != len(args) or set(opts) - known or bad_root or both:
        print(USAGE, file=sys.stderr)
        return 2
    comments = Path(opts["--comments"]) if "--comments" in opts else None
    base = root or repo_root()
    if slug is not None:
        return run(NAME, lambda: cmd_draft(base, slug))
    if unfiled is not None:
        issues = Path(opts["--issues"]) if "--issues" in opts else None
        return run(NAME, lambda: cmd_unfiled(base, unfiled, issues))
    return run(NAME, lambda: cmd_status(base) if status else cmd_check(base, comments, queue))


if __name__ == "__main__":
    sys.exit(main())
