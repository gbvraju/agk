# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The front door's entry, discovery, research, design and phase (SPEC-0048 builds (b), (d)-(f)).

Standard library only, no network: every input is a saved file, but for `detect`, which reads a
repository's head commit by `git`.

    front_door.py check-issue --issue FILE
        a saved problem issue (the JSON of one GET): the `agk-problem` label, a first line
        `Problem: <words>` of 1 to 1,500 characters up to the first blank line, and no finding of
        `guard.scan_text` in it (rule 3)
    front_door.py discovery-write (--issue FILE | --vision FILE) --answers FILE [--root DIR]
        writes `docs/discovery/<slug>.md` from the problem and a JSON file of the person's answers,
        never over an existing one, and refuses a write in which the guard finds anything (rules 5
        and 14); with a non-empty `grill` list it appends `## Assumptions`, `## Risks` (from the
        `risks` list) and `## Readiness` (the line `grill.py ready` prints), and each open critical
        grill item is a `D-<n>` point (SPEC-0073 rule 7, brief #1938); a settled `problem` item is
        also named under the quoted words, `- Problem statement: "<claim>" (A-<n>)` (brief #2703)
    front_door.py check-discovery [FILE ...] [--root DIR]
        checks each discovery document (by default every `docs/discovery/*.md`) (rules 5 and 14),
        the `- Problem statement:` line where there is one (`statement_problems`), and the three
        grill sections only when one is present (`quality_problems`, SPEC-0073 rule 7)
    front_door.py check-research --date YYYY-MM-DD [FILE ...] [--root DIR]
        checks each research record (by default every `docs/research/*.md`): at least two
        `## Option: <name>` sections each with a `- Source: <URL> (accessed YYYY-MM-DD)` line, a
        `## Criteria` table with a row for each of the seven criteria, and a `## Recommendation`
        marked `(proposal)`; a record a design cites is stale when any source was accessed more
        than 180 days before `--date` (rules 6 and 14)
    front_door.py check-design --date YYYY-MM-DD [FILE ...] [--root DIR]
        checks each architecture file (by default every `docs/design/architecture/*.md`): a
        fenced text or Mermaid diagram, no image, and exactly one line
        `Research: docs/research/<its slug>.md` naming a record that passes rule 6 and is fresh
        (rule 7), and its review artifact, chosen by the `- Screens:` line of
        `docs/discovery/<its slug>.md` (`open`, or no such line or document, is read as `yes`):
        with `no`, exactly one line `Demo: docs/runs/<file>` naming a file that exists, which is
        never opened or run; with `yes`, a prototype version folder `docs/design/prototype/v<n>/`
        (checked by `check_design.py`). A `Walkthrough: <where it is kept>` line is judgement: it
        is noted, never opened, never printed and never the artifact (rule 8)
    front_door.py status --date YYYY-MM-DD [SLUG ...] [--root DIR]
        prints one line per problem (by default each `docs/discovery/*.md`), the phase of rule 1
        it is in and what it waits for, from the files only, and writes nothing; past the design
        it prints `waits for the go`, which only `--issue` reads (rule 9); under a document with
        `## Readiness`, `  readiness: <line>` and, while `[quality] grill_hold` is true and a
        critical item is open, `  held at the design: <ids>` (SPEC-0073 rule 6)
    front_door.py status --date YYYY-MM-DD --issue N --api-dir DIR [--pr K] [--root DIR]
        one line for one problem issue, from the saved GETs `issue-<N>.json` and
        `issue-<N>-comments.json` and the files: the phase and what it waits for, the auto-pilot
        state (rule 13: `[flow] assign = "conductor"` and the first line `Auto-pilot: on` by a
        listed approver) and its `Discovery: round <n>` rounds, and, with `--pr K`, the go of rule
        9 from `pr-<K>-comments.json` when `pr-<K>-files.json` shows K carries the artifact
    front_door.py round --date YYYY-MM-DD --issue N --api-dir DIR [--root DIR]
        with auto-pilot on and a round due, prints the draft of the next `Discovery: round <n>`:
        at most three `- <id>: <question>` bullets, each with its hint line, the ids in order the
        grill's items, the ten common topics, then the declared playbook's `[[discovery]]`
        (undeclared: the five fixed ids), never one an earlier round named; otherwise one line
        `no round: <why>`. Writes and posts nothing (brief #2425)
    front_door.py check-round --date YYYY-MM-DD --issue N --api-dir DIR --file FILE [--root DIR]
        refuses a round not fit to post: the first line not the next round, no bullet or more
        than three, an id that is no question or was named before, a `<... fills>` placeholder,
        a question with no `Recommended:` or `Ask open:` line, a data guard finding (rules 13, 14)
    front_door.py check-signals
        checks the form of the signal table `config/stack-signals.toml` against `config/playbooks/`,
        both read from this script's own root and never from a repository (SPEC-0057 rule 5)
    front_door.py derive-write --slug SLUG [--modules NAME,NAME] [--layers FILE] [--root DIR]
        writes one engagement's skeleton `config/playbooks/<slug>.toml` from `default`, the named
        shipped modules and the slug of `docs/research/<slug>.md`, which must pass rule 6; never
        over a file, never in the kit, and only that file: no `agk.toml`, nothing under `kit/`
        (rule 22). `--layers FILE`, a saved `layers.py --draft`, writes its `[architecture]` and
        `[testing] map` in place of `map = []` (brief #1842, ADR-0767)
    front_door.py check-playbook --date YYYY-MM-DD [FILE ...] [--root DIR]
        the check of `check_playbooks.py` on each playbook (by default every one), then freshness
        from its gate sources and its `reviewed` date: more than 180 days before `--date` is a
        `flag` line and exit 0, and a failure when a design under `docs/design/architecture/` names
        the playbook's path; no `reviewed` date is a `flag` line and never a failure (rule 25)
    front_door.py detect [--root DIR] [--json]
        prints a proposed work type and stack for the repository at DIR, from the files of its head
        commit that the signal table names, read as text; runs nothing it reads and writes nothing,
        and a person confirms the proposal in discovery (SPEC-0057 rules 2 to 4, 6 to 8, 10, 11)

The answers file: `{"screens": "yes|no|open", "work_type": "<work type>", "answers": [{"id":
"<id>", "answer": "<words>", "where": "<comment link>|in session YYYY-MM-DD"} or {"id": "<id>",
"open": true}], "points": [{"text": "<words>", "where": "..."}], "grill": [<rows of `grill.py
record`>], "risks": [{"id": "<id>", "risk": "...", "sign": "...", "owner": "..."}]}`; `screens`
defaults to `open`
and `work_type` to the issue's `Kind:` line, else `pilot`. Each answer is written as given, line
endings made `\n`, between `<!-- agk:answer sha256=… -->` and `<!-- agk:answer-end -->` under its
bullet `- <id>: (given: <where>)`, as the problem is under its digest. Every refusal names the rule
and the file or the setting, never a value, a problem's words or an answer (rule 15). Exit 0 ok,
1 refused, 2 usage.
"""

from __future__ import annotations

import datetime
import fnmatch
import hashlib
import importlib
import json
import os
import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import tomllib
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import playbook_format
from guard import scan_text
from playbook_format import WORK_TYPES

NAME = "front-door"
USAGE = (
    "usage: front_door.py check-issue --issue FILE | discovery-write (--issue FILE | --vision FILE)"
    " --answers FILE [--root DIR] | check-discovery [FILE ...] [--root DIR]"
    " | (check-research | check-design) --date YYYY-MM-DD [FILE ...] [--root DIR]"
    " | status --date YYYY-MM-DD [SLUG ...] [--root DIR]"
    " | status --date YYYY-MM-DD --issue N --api-dir DIR [--pr K] [--root DIR] | check-signals"
    " | derive-write --slug SLUG [--modules NAME,NAME] [--layers FILE] [--root DIR]"
    " | check-playbook --date YYYY-MM-DD [FILE ...] [--root DIR]"
    " | detect [--root DIR] [--json]"
    " | round --date YYYY-MM-DD --issue N --api-dir DIR [--root DIR]"
    " | check-round --date YYYY-MM-DD --issue N --api-dir DIR --file FILE [--root DIR]"
)
LABEL = "agk-problem"
PREFIX = "Problem: "
KIND = "Kind: "
DIR = "docs/discovery"
# front_door.py is installed and `engines.py` and `playbook.py` are not, so the ten common topic ids
# of `engines.py questions` and `/agk:vision`'s limit are mirrored here, never their questions;
# a kit test pins both equal to their source.
# `playbook_format.TOPIC_IDS` is the same tuple (brief #1933); a test pins all three equal.
TOPICS = (
    "users",
    "existing",
    "runs",
    "data",
    "scale",
    "compliance",
    "devices",
    "accessibility",
    "languages",
    "brand",
)
MAX_STATEMENT = 1500
# The five fixed kit questions of rule 4 until amendment 130 adds `[[discovery]]` (build (c)).
FIXED = ("constraints", "success", "data-rules", "environments", "non-functional")
ORDER = (*TOPICS, *FIXED)
SCREENS = ("yes", "no", "open")
START = re.compile(r"^<!-- agk:problem sha256=([0-9a-f]{64}) -->$")
END = "<!-- agk:problem-end -->"
WHERE = re.compile(r"^(?:https://\S+|in session \d{4}-\d{2}-\d{2})$")
ANSWER = re.compile(r"^- ([a-z0-9-]+): (?:(open)|\(given: (.+)\))$")
ANSWER_START = re.compile(r"^<!-- agk:answer sha256=([0-9a-f]{64}) -->$")
ANSWER_END = "<!-- agk:answer-end -->"
MARK = "<!-- agk:"
ANSWER_ID = re.compile(r"^- ([a-z0-9-]+):")
OPEN_POINT = re.compile(r"^- D-\d+: `([a-z0-9-]+)` is open$")
# SPEC-0073 rule 7 (brief #1938, ADR-0803): the three grill sections after `## Open points`.
GRILL_SECTIONS = ("Assumptions", "Risks", "Readiness")
A_LINE = re.compile(r'^- A-(\d+): ([a-z0-9-]+): (?:"(.*)" )?\((stated|assumption|open)\)$')
A_MORE = re.compile(
    r"^  (?:(?:Test|Source): \S.*|accepted recommendation \(.+\)"
    r"|Risk accepted: ([a-z0-9-]+) \(.+\))$"
)
# SPEC-0048 rule 5 (amendment 332, ADR-1099): the settled problem, under the quoted words.
STATEMENT = "- Problem statement:"
STATEMENT_LINE = re.compile(rf'^{STATEMENT} "(.+)" \(A-(\d+)\)$')
R_LINE = re.compile(r"^- R-(\d+): \S.*; first sign: \S.*; owner: \S.*$")
READY = re.compile(
    r"^critical (\d+)/(\d+); risk accepted: (none|[a-z0-9-]+(?:, [a-z0-9-]+)*);"
    r" questions \d+/\d+; accepted recommendations \d+$"
)


class Refusal(Exception):
    """Exit 1: nothing is written."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


def slug(text: str) -> str:
    """The slug rule of SPEC-0012 rule 2: lower case, hyphens, at most 60 characters."""
    out = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return out[:60].strip("-")


def problem_of(body: str) -> str | None:
    """The words after `Problem: ` on the first line, up to the first blank line or `Kind:` line."""
    lines = body.replace("\r\n", "\n").split("\n")
    if not lines[0].startswith(PREFIX.rstrip()):
        return None
    words = [lines[0][len(PREFIX) :] if lines[0].startswith(PREFIX) else ""]
    for line in lines[1:]:
        if not line.strip() or line.startswith(KIND):
            break
        words.append(line)
    return "\n".join(words).strip()


def kind_of(body: str) -> str | None:
    """The person's guess on a `Kind:` line of the problem's paragraph, a proposal only."""
    for line in body.replace("\r\n", "\n").split("\n")[1:]:
        if not line.strip():
            return None
        if line.startswith(KIND):
            return line[len(KIND) :].strip()
    return None


def guard_problems(rule: int, rel: str, text: str) -> list[str]:
    return [
        f"rule {rule}: {rel}: the data guard finds {f.kind} at line {f.line} column {f.column}"
        for f in scan_text(text)
    ]


def check_problem(rel: str, words: str | None) -> list[str]:
    if words is None:
        return [f"rule 3: {rel}: the body's first line is not `{PREFIX.strip()} <words>`"]
    if not words:
        return [f"rule 3: {rel}: the problem is empty"]
    if len(words) > MAX_STATEMENT:
        return [f"rule 3: {rel}: the problem is over {MAX_STATEMENT} characters"]
    return guard_problems(3, rel, words)


def read_issue(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise Refusal(
            [f"rule 3: {path.name}: not a readable saved issue (the JSON of one GET)"]
        ) from None
    if not isinstance(data, dict):
        raise Refusal([f"rule 3: {path.name}: not a readable saved issue (the JSON of one GET)"])
    return data


def issue_problems(path: Path, data: dict) -> list[str]:
    rel = path.name
    problems = []
    labels = [x.get("name") if isinstance(x, dict) else x for x in data.get("labels") or []]
    if LABEL not in labels:
        problems.append(f"rule 3: {rel}: the issue is not labelled `{LABEL}`")
    body = data.get("body")
    return problems + check_problem(rel, problem_of(body if isinstance(body, str) else ""))


def check_issue(path: Path) -> int:
    problems = issue_problems(path, read_issue(path))
    if problems:
        raise Refusal(problems)
    print(f"ok {NAME}: check-issue {path.name}")
    return 0


# --- the discovery document (rule 5) -------------------------------------------------------------


def digest(words: str) -> str:
    return hashlib.sha256(words.encode("utf-8")).hexdigest()


def one_line(text: str) -> str:
    return " ".join(str(text).split())


def load_answers(path: Path) -> dict:
    rel = path.name
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise Refusal([f"rule 5: {rel}: the answers file is not readable JSON"]) from None
    if not isinstance(data, dict) or not isinstance(data.get("answers", []), list):
        raise Refusal([f"rule 5: {rel}: the answers file is not an object with `answers`"])
    return data


def answer_lines(rel: str, rows: list) -> tuple[list[str], list[str], list[str]]:
    """The `## Answers` bullets in rule 4's order, the ids left open, and the problems."""
    by_id: dict[str, dict] = {}
    problems = []
    for row in rows:
        qid = row.get("id") if isinstance(row, dict) else None
        if qid not in ORDER:
            problems.append(f"rule 5: {rel}: an answer names no question of rule 4")
        elif qid in by_id:
            problems.append(f"rule 5: {rel}: `{qid}` is answered twice")
        else:
            by_id[qid] = row
    lines, open_ids = [], []
    for qid in ORDER:
        row = by_id.get(qid, {"open": True})
        if row.get("open") is True or "answer" not in row:
            lines.append(f"- {qid}: open")
            open_ids.append(qid)
            continue
        where = row.get("where")
        if not isinstance(where, str) or not WHERE.fullmatch(where):
            problems.append(f"rule 5: {rel}: `{qid}` is not marked with where it was given")
            where = ""
        words = row["answer"]
        if not isinstance(words, str):
            problems.append(f"rule 5: {rel}: `{qid}` is not text")
            continue
        words = words.replace("\r\n", "\n").replace("\r", "\n")
        if MARK in words:
            problems.append(f"rule 5: {rel}: `{qid}` holds a marker of the document")
            continue
        # The answer as given, between two markers with its digest, as the problem is (rule 5).
        start = f"<!-- agk:answer sha256={digest(words)} -->"
        lines += [f"- {qid}: (given: {where})", start, words, ANSWER_END]
    return lines, open_ids, problems


def discovery_write(args: dict[str, str], root: Path) -> int:
    answers_path = Path(args["--answers"])
    data = load_answers(answers_path)
    if "--issue" in args:
        path = Path(args["--issue"])
        issue = read_issue(path)
        problems = issue_problems(path, issue)
        if problems:
            raise Refusal(problems)
        body = issue["body"]
        words, kind = problem_of(body) or "", kind_of(body)
        title = one_line(issue.get("title") or "")
        link = str(issue.get("html_url") or "")
        if not title or not link.startswith("https://"):
            raise Refusal([f"rule 5: {path.name}: the saved issue has no title or no link"])
        name = slug(title)
    else:
        path = Path(args["--vision"])
        try:
            words = path.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeDecodeError):
            raise Refusal([f"rule 3: {path.name}: the idea file is not readable"]) from None
        problems = check_problem(path.name, words)
        if problems:
            raise Refusal(problems)
        kind, link, name = None, "vision", slug(words)
        title = words[:60].rsplit(" ", 1)[0] if len(words) > 60 else words
        title = one_line(title)
    rel = f"{DIR}/{name}.md"
    if not name:
        raise Refusal([f"rule 5: {path.name}: the problem gives an empty slug"])
    if END in words or START.match(words.split("\n")[0]):
        raise Refusal([f"rule 5: {path.name}: the problem holds a marker of the document"])
    work_type = data.get("work_type", kind if kind in WORK_TYPES else "pilot")
    screens = data.get("screens", "open")
    problems = []
    if work_type not in WORK_TYPES:
        problems.append(f"rule 5: {answers_path.name}: `work_type` is not one of the work types")
    if screens not in SCREENS:
        problems.append(f"rule 5: {answers_path.name}: `Screens` is not yes, no or open")
    lines, open_ids, more = answer_lines(answers_path.name, data.get("answers", []))
    problems += more
    points = [f"- D-{n}: `{qid}` is open" for n, qid in enumerate(open_ids, 1)]
    for row in data.get("points") or []:
        where = one_line(row.get("where", "")) if isinstance(row, dict) else ""
        if not WHERE.match(where) or not one_line(row.get("text", "")):
            problems.append(f"rule 5: {answers_path.name}: a point is not marked with where given")
            continue
        points.append(f'- D-{len(points) + 1}: "{one_line(row["text"])}" (given: {where})')
    grilled, held = grill_sections(answers_path, data, root)
    if held:  # rule 6: an open critical item is a D-<n> point, after the open answers' points
        mine = [f"- D-{n}: `{qid}` is open" for n, qid in enumerate(held, len(open_ids) + 1)]
        theirs = [
            f"- D-{n}:{ln.split(':', 1)[1]}"
            for n, ln in enumerate(points[len(open_ids) :], len(open_ids) + len(held) + 1)
        ]
        points = points[: len(open_ids)] + mine + theirs
    if problems:
        raise Refusal(problems)
    text = "\n".join(
        [
            f"# Discovery: {title}",
            "",
            f"- Problem: {link}",
            f"<!-- agk:problem sha256={digest(words)} -->",
            words,
            END,
            *(f'{STATEMENT} "{claim}" (A-{n})' for n, claim in settled_problem(grilled)[:1]),
            f"- Work type: {work_type} (proposed)",
            f"- Screens: {screens}",
            "",
            "## Answers",
            "",
            *lines,
            "",
            "## Open points",
            "",
            *(points or ["- none"]),
            "",
            *grilled,
        ]
    )
    found = guard_problems(14, rel, text)
    if found:
        raise Refusal(found)
    target = root / rel
    if target.exists():
        raise Refusal([f"rule 5: {rel} already exists; one discovery document per problem"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    print(f"wrote {rel} ({len(open_ids)} open of {len(ORDER)})")
    return 0


def document_problems(rel: str, text: str) -> list[str]:
    lines = text.split("\n")
    out = guard_problems(14, rel, text)
    if not re.match(r"^# Discovery: \S", lines[0]):
        out.append(f"rule 5: {rel}: the first line is not `# Discovery: <title>`")
    starts = [i for i, ln in enumerate(lines) if START.match(ln)]
    ends = [i for i, ln in enumerate(lines) if ln == END]
    body = lines
    if len(starts) != 1 or len(ends) != 1 or ends[0] <= starts[0]:
        out.append(f"rule 5: {rel}: the problem is not quoted between the two markers")
    else:
        s, e = starts[0], ends[0]
        marker = START.match(lines[s])
        if marker and digest("\n".join(lines[s + 1 : e])) != marker.group(1):
            out.append(f"rule 5: {rel}: the problem differs from its digest")
        body = lines[:s] + lines[e + 1 :]
    if not any(re.match(r"^- Problem: (?:https://\S+|vision)$", ln) for ln in body):
        out.append(f"rule 5: {rel}: the `- Problem:` line is missing")
    types = "|".join(re.escape(t) for t in WORK_TYPES)
    if not any(re.match(rf"^- Work type: (?:{types}) \(proposed\)$", ln) for ln in body):
        out.append(f"rule 5: {rel}: the `- Work type: <type> (proposed)` line is missing")
    if not any(re.match(r"^- Screens: (?:yes|no|open)$", ln) for ln in body):
        out.append(f"rule 5: {rel}: the `- Screens:` line is missing")
    sections: dict[str, list[str]] = {}
    current = None
    for ln in body:
        if ln.startswith("## "):
            current = ln[3:].strip()
            sections.setdefault(current, [])
        elif current is not None:
            sections[current].append(ln)
    for need in ("Answers", "Open points"):
        if need not in sections:
            out.append(f"rule 5: {rel}: the `## {need}` section is missing")
    seen: list[str] = []
    open_ids = []
    rows = sections.get("Answers", [])
    i = 0
    while i < len(rows):
        ln = rows[i]
        i += 1
        m = ANSWER_ID.match(ln)
        if not m:
            continue
        qid = m.group(1)
        quote = ANSWER_START.match(rows[i]) if i < len(rows) else None
        if quote:
            end = rows.index(ANSWER_END, i + 1) if ANSWER_END in rows[i + 1 :] else -1
            if end < 0:
                out.append(f"rule 5: {rel}: `{qid}` is not quoted between the two markers")
                break
            if digest("\n".join(rows[i + 1 : end])) != quote.group(1):
                out.append(f"rule 5: {rel}: `{qid}` differs from its digest")
            i = end + 1
        if qid in seen:
            out.append(f"rule 5: {rel}: `{qid}` is repeated")
            continue
        seen.append(qid)
        full = ANSWER.match(ln)
        if full and full.group(2) and not quote:
            open_ids.append(qid)
        elif not full or full.group(2) or not WHERE.match(full.group(3)):
            out.append(f"rule 5: {rel}: `{qid}` is not marked with where it was given")
        elif not quote:
            out.append(f"rule 5: {rel}: `{qid}` is not quoted between the two markers")
    for qid in ORDER:
        if qid not in seen:
            out.append(f"rule 5: {rel}: `{qid}` is left out")
    for qid in seen:
        if qid not in ORDER:
            out.append(f"rule 5: {rel}: an answer names no question of rule 4")
    known = [q for q in seen if q in ORDER]
    if known != [q for q in ORDER if q in known]:
        out.append(f"rule 5: {rel}: the answers are not in rule 4's order")
    pointed = {m.group(1) for ln in sections.get("Open points", []) if (m := OPEN_POINT.match(ln))}
    for qid in open_ids:
        if qid not in pointed:
            out.append(f"rule 5: {rel}: `{qid}` is open with no D-<n> point")
    return out


def check_discovery(files: list[str], root: Path) -> int:
    paths = [Path(f) for f in files] or sorted((root / DIR).glob("*.md"))
    if not paths:
        print(f"ok {NAME}: no discovery document")
        return 0
    problems = []
    for path in paths:
        full = path if path.is_absolute() else root / path
        try:
            rel = full.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            rel = path.name
        try:
            text = full.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            problems.append(f"rule 5: {rel}: not readable")
            continue
        problems += document_problems(rel, text)
        problems += statement_problems(rel, text)
        problems += quality_problems(rel, text, root)
    if problems:
        raise Refusal(problems)
    print(f"ok {NAME}: check-discovery ({len(paths)} documents)")
    return 0


# --- the grill's three sections, readiness and the hold (SPEC-0073 rules 6 and 7, ADR-0803) -------


def composed_items(root: Path) -> list[tuple[str, str, str, bool]]:
    """The project's grill items, as `grill.py ready` reads them by default: the declared work
    type's playbook, else `default.toml` alone (`Q-73C-3`). Imported here, so the script runs
    copied without `grill.py` until a grill section is read."""
    from common import CheckError
    from grill import composed

    try:
        return composed(root, None)
    except CheckError as err:
        raise Refusal([f"rule 7: the grill items cannot be composed: {err}"]) from None


def _risk_ok(row: object) -> bool:
    return isinstance(row, dict) and all(
        isinstance(row.get(k), str) and row[k].strip() and "\n" not in row[k] and "\r" not in row[k]
        for k in ("risk", "sign", "owner")
    )


def grill_sections(path: Path, data: dict, root: Path) -> tuple[list[str], list[str]]:
    """Rule 7's three sections from the answers file's `grill` and `risks` lists, and the critical
    ids left open with no accepted risk (each a `D-<n>`); nothing without a `grill` list."""
    rows = data.get("grill")
    if not rows:
        return [], []
    rel = path.name
    risks = data.get("risks", [])
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise Refusal([f"rule 7: {rel}: `grill` is not a list of rows"])
    if not isinstance(risks, list) or not all(_risk_ok(r) for r in risks):
        raise Refusal([f"rule 7: {rel}: a risk is not one line each of risk, first sign and owner"])
    items = composed_items(root)
    order = [i[0] for i in items]
    last: dict[str, dict] = {}
    accepted: dict[str, str] = {}
    problems = []
    for row in rows:
        item = row.get("id")
        if item not in order:
            problems.append(f"rule 7: {rel}: a grill row names no grill item of the playbook")
        elif "risk" in row:
            text = one_line(row["risk"])
            if not text.startswith(f"Risk accepted: {item} (") or not text.endswith(")"):
                problems.append(f"rule 7: {rel}: an accepted risk is not of rule 6's form")
            accepted.setdefault(item, text)
        elif row.get("status") in ("stated", "assumption", "open"):
            last[item] = row
        else:
            problems.append(f"rule 7: {rel}: a grill row is not stated, assumption or open")
    lines = ["## Assumptions", ""]
    for item in [i for i in order if i in last or i in accepted]:
        row = last.get(item, {"status": "open"})
        claim, status = one_line(row.get("claim", "")), row["status"]
        number = (len([ln for ln in lines if A_LINE.match(ln)])) + 1
        lines.append(
            f'- A-{number}: {item}: "{claim}" ({status})'
            if claim
            else f"- A-{number}: {item}: ({status})"
        )
        test = one_line(row.get("test", ""))
        if status == "assumption" and not test:
            problems.append(f"rule 7: {rel}: an assumption carries no test")
        lines += [f"  Test: {test}"] if status == "assumption" and test else []
        lines += [f"  Source: {one_line(row['source'])}"] if one_line(row.get("source", "")) else []
        if row.get("accepted"):
            yes = one_line(row["accepted"])
            if not yes.startswith("accepted recommendation (") or not yes.endswith(")"):
                problems.append(f"rule 7: {rel}: a recorded yes is not of rule 7's form")
            lines.append(f"  {yes}")
        lines += [f"  {accepted[item]}"] if item in accepted else []
    if problems:
        raise Refusal(problems)
    from common import CheckError
    from grill import readiness

    try:
        line, _ = readiness(root, str(path), None, None)
    except CheckError as err:
        raise Refusal([f"rule 7: {rel}: {err}"]) from None
    told = [
        f"- R-{n}: {one_line(r['risk'])}; first sign: {one_line(r['sign'])};"
        f" owner: {one_line(r['owner'])}"
        for n, r in enumerate(risks, 1)
    ]
    lines += ["", "## Risks", "", *(told or ["- none"]), "", "## Readiness", "", line, ""]

    def settled(item: str) -> bool:
        row = last.get(item, {})
        return (
            item in accepted
            or row.get("status") == "stated"
            or (row.get("status") == "assumption" and bool(one_line(row.get("test", ""))))
        )

    # `success` with no grill row is read from `## Answers`, where an open one is already a point.
    held = [
        i[0] for i in items if i[3] and not settled(i[0]) and (i[0] in last or i[0] != "success")
    ]
    return lines, held


def settled_problem(rows: list[str]) -> list[tuple[str, str]]:
    """The number and claim of the `problem` item's `A-<n>` line, when `stated` or `assumption`."""
    found = [m for ln in rows if (m := A_LINE.match(ln))]
    return [(m[1], m[3]) for m in found if m[2] == "problem" and m[3] and m[4] != "open"]


def statement_problems(rel: str, text: str) -> list[str]:
    """SPEC-0048 rule 5's `- Problem statement:` line (amendment 332), checked where the header has
    one; a record without it is no finding, and a look-alike in quoted words is never read."""
    lines = unquoted_lines(text)
    header = lines[: next((i for i, ln in enumerate(lines) if ln.startswith("## ")), len(lines))]
    told = [ln for ln in header if ln.startswith(STATEMENT)]
    if not told:
        return []
    line = f"rule 5: {rel}: the `{STATEMENT}` line"
    if len(told) > 1:
        return [f"{line} is repeated"]
    m = STATEMENT_LINE.match(told[0])
    if not m:
        return [f'{line} is not `"<claim>" (A-<n>)`']
    if (m[2], m[1]) not in settled_problem(body_sections(text).get("Assumptions", [])):
        return [f"{line} differs from the settled `problem` item's A-<n> line"]
    return []


def unquoted_lines(text: str) -> list[str]:
    """The lines of a discovery document, the quoted problem left out."""
    lines = text.split("\n")
    starts = [i for i, ln in enumerate(lines) if START.match(ln)]
    ends = [i for i, ln in enumerate(lines) if ln == END]
    if len(starts) == 1 and len(ends) == 1 and ends[0] > starts[0]:
        lines = lines[: starts[0]] + lines[ends[0] + 1 :]
    return lines


def body_sections(text: str) -> dict[str, list[str]]:
    """The `## ` sections of a discovery document, the quoted problem left out."""
    sections: dict[str, list[str]] = {}
    current = None
    for ln in unquoted_lines(text):
        if ln.startswith("## "):
            current = ln[3:].strip()
            sections.setdefault(current, [])
        elif current is not None:
            sections[current].append(ln)
    return sections


def assumption_rows(rows: list[str]) -> tuple[list[tuple[int, str, str, list[str]]], bool]:
    """The `A-<n>` bullets with their indented lines, and whether a line is out of form."""
    found: list[tuple[int, str, str, list[str]]] = []
    bad = False
    for ln in rows:
        m = A_LINE.match(ln)
        if m:
            found.append((int(m.group(1)), m.group(2), m.group(4), []))
        elif found and A_MORE.match(ln):
            found[-1][3].append(ln)
        elif ln.strip():
            bad = True
    return found, bad


def readiness_of(sections: dict[str, list[str]]) -> re.Match | None:
    lines = [ln for ln in sections.get("Readiness", []) if ln.strip()]
    return READY.match(lines[0]) if len(lines) == 1 else None


def accepted_ids(rows: list[tuple[int, str, str, list[str]]]) -> set[str]:
    return {m.group(1) for row in rows for ln in row[3] if (m := A_MORE.match(ln)) and m.group(1)}


def quality_problems(rel: str, text: str, root: Path) -> list[str]:
    """Rule 7's three sections, read only when one is present; never by `document_problems`."""
    sections = body_sections(text)
    if not any(s in sections for s in GRILL_SECTIONS):
        return []
    out = [
        f"rule 7: {rel}: the `## {s}` section is missing"
        for s in GRILL_SECTIONS
        if s not in sections
    ]
    try:
        items = composed_items(root)
    except Refusal as refusal:
        return out + [f"rule 7: {rel}: {p.split(': ', 1)[1]}" for p in refusal.problems]
    critical = [i[0] for i in items if i[3]]
    rows, bad = assumption_rows(sections.get("Assumptions", []))
    section = f"rule 7: {rel}: the `## Assumptions` section"
    if bad:
        out.append(f"{section} has a line not of rule 7's form")
    if [r[0] for r in rows] != list(range(1, len(rows) + 1)):
        out.append(f"{section}'s numbers are not 1, 2, 3 ... in order")
    if any(r[1] not in {i[0] for i in items} for r in rows):
        out.append(f"{section} names an id that is not a grill item")
    if any(r[2] == "assumption" and not any(m.startswith("  Test: ") for m in r[3]) for r in rows):
        out.append(f"{section} has an assumption with no `Test:`")
    risked = accepted_ids(rows)
    pointed = {m.group(1) for ln in sections.get("Open points", []) if (m := OPEN_POINT.match(ln))}
    if any(r[2] == "open" and r[1] in critical and r[1] not in risked | pointed for r in rows):
        out.append(f"{section} has an open critical item with no D-<n> point")
    told = [ln for ln in sections.get("Risks", []) if ln.strip()]
    if "Risks" in sections and told != ["- none"]:
        numbers = [int(m.group(1)) for ln in told if (m := R_LINE.match(ln))]
        if not told or len(numbers) != len(told):
            out.append(f"rule 7: {rel}: the `## Risks` section has a line not of rule 7's form")
        elif numbers != list(range(1, len(numbers) + 1)):
            out.append(
                f"rule 7: {rel}: the `## Risks` section's numbers are not 1, 2, 3 ... in order"
            )
    ready = readiness_of(sections)
    if "Readiness" in sections and ready is None:
        out.append(f"rule 7: {rel}: the `## Readiness` section is not one line of rule 7's form")
    elif ready is not None:
        if int(ready.group(2)) != len(critical) or int(ready.group(1)) > int(ready.group(2)):
            out.append(
                f"rule 7: {rel}: the `## Readiness` critical total is not the composed playbook's"
            )
        open_ids = held_ids(root, sections)
        if int(ready.group(1)) != len(critical) - len(open_ids):
            out.append(
                f"rule 7: {rel}: the `## Readiness` settled count is not that of `## Assumptions`"
            )
        named = {r[1] for r in rows}
        if ready.group(3) != "none" and any(i not in named for i in ready.group(3).split(", ")):
            out.append(
                f"rule 7: {rel}: the `## Readiness` section names an accepted risk with no A-<n>"
                " or R-<n> behind it"
            )
    return out


def held_ids(root: Path, sections: dict[str, list[str]]) -> list[str]:
    """The critical ids neither settled nor risk-accepted in a document's `## Assumptions`."""
    rows, _ = assumption_rows(sections.get("Assumptions", []))
    risked = accepted_ids(rows)
    status = {r[1]: (r[2], any(m.startswith("  Test: ") for m in r[3])) for r in rows}
    answers = {
        m.group(1): m.group(2) for ln in sections.get("Answers", []) if (m := ANSWER.match(ln))
    }
    out = []
    for item, _text, _depth, critical in composed_items(root):
        if not critical or item in risked:
            continue
        found, tested = status.get(item, (None, False))
        if found is None and item == "success" and "success" in answers:
            found = "open" if answers["success"] else "stated"
        if found != "stated" and not (found == "assumption" and tested):
            out.append(item)
    return out


def grill_hold(root: Path) -> bool:
    """`[quality] grill_hold`; a refused table fails naming the setting, never read as clear."""
    from config import quality_settings

    return quality_settings(root)["grill_hold"] is True


def readiness_lines(root: Path, name: str) -> list[str]:
    """Rule 6's status lines for one problem: its readiness and, held, the open critical ids."""
    try:
        text = (root / DIR / f"{name}.md").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    sections = body_sections(text)
    ready = readiness_of(sections)
    if ready is None:
        return []
    lines = [f"  readiness: {ready.group(0)}"]
    if held_why(root, sections) is not None:
        from common import CheckError

        try:
            hold = grill_hold(root)
        except CheckError as err:
            raise Refusal([f"rule 6: {err}"]) from None
        ids = held_ids(root, sections) if hold else []
        lines += [f"  held at the design: {', '.join(ids or ['a critical item'])}"] if hold else []
    return lines


def design_holds(root: Path) -> list[str]:
    """SPEC-0073 rule 6, for `check_design.py`: each design whose discovery document of its slug
    has a `## Readiness` section with a critical item open and no accepted risk, while
    `[quality] grill_hold` is true; the setting is read only when such a design exists. The open
    items are read from `## Assumptions` (`held_ids`) as well as from the readiness numbers, so a
    hand-edited count clears nothing, and a readiness line out of form or grill items that cannot
    be composed hold the design too (fail closed)."""
    out = []
    hold = None
    for path in sorted((root / DESIGN).glob("*.md")):
        try:
            text = (root / DIR / f"{path.stem}.md").read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        sections = body_sections(text)
        if "Readiness" not in sections:
            continue
        why = held_why(root, sections)
        if why is None:
            continue
        hold = grill_hold(root) if hold is None else hold
        if hold:
            out.append(
                f"SPEC-0073 rule 6: {DESIGN}/{path.name} is held: {why}"
                " (setting: quality.grill_hold)"
            )
    return out


def held_why(root: Path, sections: dict[str, list[str]]) -> str | None:
    """Why a document with `## Readiness` holds its design; None when nothing critical is open."""
    ready = readiness_of(sections)
    if ready is None:
        return "its discovery's `## Readiness` is not of rule 7's form"
    try:
        open_ids = held_ids(root, sections)
    except Refusal:
        return "its discovery's grill items cannot be composed"
    if open_ids or int(ready.group(1)) < int(ready.group(2)):
        return "its discovery has an open critical item"
    return None


# --- the research record (rule 6) and the design (rule 7) ----------------------------------------

RESEARCH = "docs/research"
DESIGN = "docs/design/architecture"
FRESH_DAYS = playbook_format.FRESH_DAYS  # one limit for rules 6 and 25
# The seven criteria of SPEC-0038 rule 10, as SPEC-0048 rule 6 names them.
CRITERIA = (
    "capability fit",
    "cost",
    "licence",
    "data handling and residency",
    "maturity",
    "integration effort",
    "lock-in",
)
SOURCE = re.compile(r"^- Source: https?://\S+ \(accessed (\d{4}-\d{2}-\d{2})\)$")
# Brief #2451 (amendment 325, ADR-1021): the second form, one of the project's requirement files.
FILE_SOURCE = re.compile(
    r"^- Source: (docs/requirements\.md|docs/discovery/[a-z0-9]+(?:-[a-z0-9]+)*\.md)"
    r" \(read (\d{4}-\d{2}-\d{2})\)$"
)
WEB = re.compile(r"^- Source: https?://")
DECLINED = "- Search: declined"
ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CITES = re.compile(r"^Research:(.*)$")
FENCE = re.compile(r"^```\s*(mermaid|text|txt|plain)?\s*$")
IMAGE = re.compile(r"!\[[^\]]*\]\(|<img\b", re.IGNORECASE)


def iso_date(text: str) -> datetime.date | None:
    if not ISO.match(text):
        return None
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        return None


def sections_of(lines: list[str]) -> list[tuple[str, list[str]]]:
    out: list[tuple[str, list[str]]] = []
    for ln in lines:
        if ln.startswith("## "):
            out.append((ln[3:].strip(), []))
        elif out:
            out[-1][1].append(ln)
    return out


def file_source(ln: str, root: Path | None) -> datetime.date | None:
    """The read date of a file source naming a requirement file that exists; else None."""
    m = FILE_SOURCE.match(ln)
    if m is None or root is None or not (root / m.group(1)).is_file():
        return None
    return iso_date(m.group(2))


def source_date(ln: str, root: Path | None) -> datetime.date | None:
    """The date of either source form (amendment 325), or None when the line has no valid one."""
    if WEB.match(ln):
        m = SOURCE.match(ln)
        return iso_date(m.group(1)) if m else None
    return file_source(ln, root)


def research_problems(
    rel: str, text: str, root: Path | None = None
) -> tuple[list[str], list[datetime.date]]:
    """Rule 6's form of one record, and the dates of its source lines (either form). A file source
    is checked against ROOT; with no root it never counts (amendment 325)."""
    lines = text.split("\n")
    out = guard_problems(14, rel, text)
    if not re.match(r"^# Research: \S", lines[0]):
        out.append(f"rule 6: {rel}: the first line is not `# Research: <title>`")
    dates = []
    web = files = 0
    for n, ln in enumerate(lines, 1):
        if not ln.startswith("- Source:"):
            continue
        when = source_date(ln, root)
        if when is not None:
            dates.append(when)
            web, files = (web + 1, files) if WEB.match(ln) else (web, files + 1)
        elif WEB.match(ln):
            out.append(
                f"rule 6: {rel}: line {n} is a source line without an access date"
                " (`- Source: <URL> (accessed YYYY-MM-DD)`)"
            )
        else:
            out.append(
                f"rule 6: {rel}: line {n} is a file source outside the project's requirement"
                " files (`- Source: <path> (read YYYY-MM-DD)`)"
            )
    if files and not web and DECLINED not in lines:
        out.append(
            f"rule 6: {rel}: every source is a file source and the line `{DECLINED}` is missing"
        )
    sections = sections_of(lines)
    options = [body for head, body in sections if re.match(r"^Option: \S", head)]
    if len(options) < 2:
        out.append(f"rule 6: {rel}: the record has fewer than at least two options (`## Option:`)")
    for n, body in enumerate(options, 1):
        if not any(ln.startswith("- Source:") and source_date(ln, root) for ln in body):
            out.append(f"rule 6: {rel}: option {n} has no source line with an access date")
    named = dict(sections)
    if "Criteria" not in named:
        out.append(f"rule 6: {rel}: the `## Criteria` section is missing")
    else:
        rows = {
            ln.strip().strip("|").split("|")[0].strip().lower()
            for ln in named["Criteria"]
            if ln.strip().startswith("|")
        }
        for need in CRITERIA:
            if need not in rows:
                out.append(f"rule 6: {rel}: the criteria table has no `{need}` row")
    if "Recommendation" not in named:
        out.append(f"rule 6: {rel}: the `## Recommendation` section is missing")
    elif not any("(proposal)" in ln for ln in named["Recommendation"]):
        out.append(f"rule 6: {rel}: the recommendation is not marked `(proposal)`")
    return out, dates


def stale(dates: list[datetime.date], today: datetime.date) -> bool:
    return any((today - when).days > FRESH_DAYS for when in dates)


def rel_of(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.name


def read_files(files: list[str], root: Path, folder: str, rule: int, problems: list[str]):
    """(rel, text) of each named file, or of every `<folder>/*.md` when none is named."""
    paths = [Path(f) for f in files] or sorted((root / folder).glob("*.md"))
    out = []
    for path in paths:
        full = path if path.is_absolute() else root / path
        rel = rel_of(full, root)
        try:
            out.append((rel, full.read_text(encoding="utf-8")))
        except (OSError, UnicodeDecodeError):
            problems.append(f"rule {rule}: {rel}: not readable")
    return paths, out


def cited_records(root: Path) -> set[str]:
    """The records every design under `docs/design/architecture/` names on a `Research:` line."""
    cited = set()
    for path in sorted((root / DESIGN).glob("*.md")):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        cited |= {m.group(1).strip() for ln in text.split("\n") if (m := CITES.match(ln))}
    return cited


def check_research(files: list[str], root: Path, today: datetime.date) -> int:
    problems: list[str] = []
    paths, records = read_files(files, root, RESEARCH, 6, problems)
    if not paths:
        print(f"ok {NAME}: no research record")
        return 0
    cited = cited_records(root)
    for rel, text in records:
        found, dates = research_problems(rel, text, root)
        problems += found
        if not stale(dates, today):
            continue
        if rel in cited:
            problems.append(
                f"rule 6: {rel}: a source was accessed more than {FRESH_DAYS} days before the date"
                " given and a design cites the record; read its sources again and change their"
                " access dates"
            )
        else:
            print(
                f"note {NAME}: rule 6: {rel}: a source was accessed more than {FRESH_DAYS} days"
                " before the date given; no design cites it, so it is not stale yet"
            )
    if problems:
        raise Refusal(problems)
    print(f"ok {NAME}: check-research ({len(paths)} records)")
    return 0


def diagram_of(lines: list[str]) -> bool:
    """True when a fenced plain-text or Mermaid block holds at least one non-blank line."""
    i = 0
    while i < len(lines):
        if FENCE.match(lines[i].strip()):
            end = next((j for j in range(i + 1, len(lines)) if lines[j].strip() == "```"), None)
            if end is None:
                return False
            if any(ln.strip() for ln in lines[i + 1 : end]):
                return True
            i = end
        i += 1
    return False


def design_problems(rel: str, text: str, root: Path, today: datetime.date) -> list[str]:
    lines = text.split("\n")
    out = []
    if not diagram_of(lines):
        out.append(
            f"rule 7: {rel}: the design has no text diagram (a fenced Mermaid or plain-text block)"
        )
    if any(IMAGE.search(ln) for ln in lines):
        out.append(f"rule 7: {rel}: the design holds an image; the diagram is text only")
    cites = [m.group(1).strip() for ln in lines if (m := CITES.match(ln))]
    if len(cites) != 1:
        return out + [f"rule 7: {rel}: the design needs exactly one `Research:` line"]
    want = f"{RESEARCH}/{Path(rel).stem}.md"
    if cites[0] != want:
        why = "the `Research:` line does not name the record of its own slug"
        return out + [f"rule 7: {rel}: {why}"]
    target = root / want
    try:
        record = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        why = "the research record it names does not exist or is unreadable"
        return out + [f"rule 7: {rel}: {why}"]
    found, dates = research_problems(want, record, root)
    if found:
        out.append(f"rule 7: {rel}: its research record fails rule 6")
        out += found
    elif stale(dates, today):
        out.append(
            f"rule 7: {rel}: its research record is stale (rule 6: a source accessed more than"
            f" {FRESH_DAYS} days before the date given)"
        )
    return out


# --- the one architecture record (amendments 204 and 205; brief #1595, ADR-0675) ----------------

RECORD = "docs/architecture.md"
SLICE_LINE = f"Architecture: {RECORD}"
SLICE = re.compile(r"^Architecture:(.*)$")
NEW_SECTIONS = ("Context", "Parts", "Data stores", "Outside services", "Needs", "Diagram")
RECORD_SECTIONS = (*NEW_SECTIONS, "Layers")
NEEDS_LINES = ("Busiest hour", "Downtime", "Cost", "Recovery time", "Logged")
NUMBERED = NEEDS_LINES[:3]  # the three numbers of the needs question (amendment 203)
NEEDS_TOPICS = ("scale", "needs")  # the topic keeps its id `scale`; `needs` is read the same
AMOUNT = re.compile(r"\d+(?:[.,]\d+)?")
STACK_RECORD = re.compile(r"^docs/adr/\d{4}-stack-options\.md$")
CHARTER = re.compile(r"^docs/adr/\d{4}-project-charter\.md$")
RULE_5 = "SPEC-0072 rule 5"
MARKER = "TODO(architect)"  # brief #1842 answer 4: the template's own word, in these sections
# SPEC-0073 rule 8, amendment 236 (brief #1952, ADR-0808): held apart from the sections above; a
# record with none of them is a note until its next edit, one with any of them is checked whole.
QUALITY_SECTIONS = ("Quality scenarios", "Threats", "Operations")
# The eight quality characteristics of ISO/IEC 25010, by name only (Q-73G-4).
QUALITY_ATTRIBUTES = (
    "functional suitability",
    "performance efficiency",
    "compatibility",
    "usability",
    "reliability",
    "security",
    "maintainability",
    "portability",
)
# brief #1955 (ADR-0811): an optional tail ` [<citation>]` of a domain constraint (SPEC-0074 rule 8)
SCENARIO = re.compile(r"^- ([a-z ]+): (\S.*?) -> (\S.*?) \(([^()]*\d[^()]*)\)(?: \[([^\[\]]+)\])?$")
THREAT = re.compile(r"^- ([^:]*\S):\s+([A-Z](?:[,\s]*[A-Z])*):\s+(\S.*)$")
STRIDE = frozenset("STRIDE")
OPERATION = re.compile(r"^- (?:traced|alerted): \S")
QUALITY_HELD = "the record predates its quality sections; held until its next edit"
RULE_8 = "SPEC-0074 rule 8"
CLASS_MARK = re.compile(r"\(class: ([a-z]+(?:, [a-z]+)*)\)")
UNCITED = "not of the form <pack>.<constraint>"


def slice_problems(rel: str, text: str, strict: bool) -> tuple[list[str], list[str]]:
    """Amendment 205: a design is a slice of the one record and names it on one line. Without the
    line it is refused when named (edited), else a warning until its next edit (Q-1595-2)."""
    found = [m.group(1).strip() for ln in text.split("\n") if (m := SLICE.match(ln))]
    if not found:
        why = f"the design has no `{SLICE_LINE}` line (amendment 205: a slice of the one record)"
        if strict:
            return [f"rule 7: {rel}: {why}"], []
        return [], [f"rule 7: {rel}: {why}; held as a warning until its next edit"]
    if len(found) > 1 or found[0] != RECORD:
        return [f"rule 7: {rel}: the design needs exactly one `{SLICE_LINE}` line"], []
    return [], []


def numbers(text: str) -> set[str]:
    return {n.replace(",", ".") for n in AMOUNT.findall(text)}


def needs_answers(root: Path) -> list[str]:
    """The quoted needs answers: the charter's `- scale:` (or `- needs:`) bullet and the answer
    block under that bullet in each discovery document."""
    out = []
    bullet = re.compile(rf"^\s*[-*]\s+(?:{'|'.join(NEEDS_TOPICS)}):\s*(.*)$", re.IGNORECASE)
    for path in sorted((root / "docs" / "adr").glob("*.md")):
        if CHARTER.match(rel_of(path, root)):
            lines = path.read_text(encoding="utf-8").split("\n")
            out += [m.group(1) for ln in lines if (m := bullet.match(ln))]
    for path in sorted((root / DIR).glob("*.md")):
        lines = path.read_text(encoding="utf-8").split("\n")
        for i, ln in enumerate(lines):
            if ANSWER.match(ln) and ln[2:].split(":", 1)[0] in NEEDS_TOPICS:
                block = []
                for nxt in lines[i + 1 :]:
                    if nxt == ANSWER_END or nxt.startswith("- "):
                        break
                    if not ANSWER_START.match(nxt):
                        block.append(nxt)
                out.append("\n".join(block))
    return [a for a in out if a.strip().lower() not in ("", "open", "not known yet")]


def chosen_services(root: Path) -> list[str]:
    """The `External services:` of the chosen option of the one Accepted stack record."""
    from gates import pins  # noqa: PLC0415 - only the record check needs it

    files = [p for p in (root / "docs" / "adr").glob("*.md") if STACK_RECORD.match(rel_of(p, root))]
    if len(files) != 1:
        return []
    text = files[0].read_text(encoding="utf-8")
    letter = pins.CHOSEN.search(text)
    if not pins.ACCEPTED.search(text) or not letter:
        return []
    options = [m for ln in text.splitlines() if (m := pins.OPTION.match(ln))]
    body = next((m.group(2) for m in options if m.group(1) == letter.group(1)), "")
    _, key, tail = body.partition("External services:")
    words = tail.split("Practices:", 1)[0].strip().rstrip(".") if key else ""
    names = [w.strip() for w in re.split(r"[,;]", words) if w.strip()]
    return [n for n in names if n.lower() not in ("none", "todo(architect)")]


def record_held(text: str) -> bool:
    """A record written before this change carries none of the new sections (principle 11)."""
    heads = {name for name, _ in sections_of(text.split("\n"))}
    return not heads & set(NEW_SECTIONS)


def quality_held(text: str) -> bool:
    """Amendment 236: a record with none of the quality sections is a note (Q-73G-2)."""
    heads = {name for name, _ in sections_of(text.split("\n"))}
    return not heads & set(QUALITY_SECTIONS)


def quality_line_ok(section: str, line: str) -> bool:
    """The form of one `- ` line of a quality section (brief #1952 answer 2); form only."""
    if section == "Quality scenarios":
        m = SCENARIO.match(line)
        if m is not None and m.group(
            5
        ):  # brief #1955: a cited row names its constraint's attribute
            import check_domains  # here: a record without packs needs no domain module

            return m.group(1) in (*QUALITY_ATTRIBUTES, *check_domains.ATTRIBUTES)
        return m is not None and m.group(1) in QUALITY_ATTRIBUTES
    if section == "Threats":
        m = THREAT.match(line)
        if not m:
            return False
        letters = re.findall(r"[A-Z]", m.group(2))
        rest = m.group(3)
        accepted = rest.startswith("accepted:")
        return (
            set(letters) <= STRIDE
            and len(set(letters)) == len(letters)
            and (not accepted or bool(rest[len("accepted:") :].strip()))
        )
    return bool(OPERATION.match(line))


def record_quality_problems(body: dict[str, list[str]]) -> list[tuple[str, str]]:
    """(what, section) of each failure of the quality sections; nothing when none is present."""
    if not set(body) & set(QUALITY_SECTIONS):
        return []
    out = []
    for name in QUALITY_SECTIONS:
        if name not in body:
            out.append(("the record lacks a required section", name))
            continue
        if any(MARKER in ln for ln in body[name]):
            out.append((f"the record holds a {MARKER} marker", name))
            continue
        lines = [ln.rstrip() for ln in body[name] if ln.startswith("- ")]
        if not lines:
            out.append(("the section holds none of its lines", name))
        elif not all(quality_line_ok(name, ln) for ln in lines):
            out.append(("a line of the section is not of its form", name))
        elif name == "Quality scenarios":
            needs = body.get("Needs", [])
            numbered = [ln for ln in needs if ln.startswith("- ") and AMOUNT.search(ln)]
            if len(lines) < len(numbered):
                out.append(("the section has fewer scenarios than numbered needs", name))
    return out


def quality_record_problems(body: dict[str, list[str]]) -> list[tuple[str, str]]:
    """(rule, path class) of each failure of the quality sections alone, read whether or not the
    record is held (fix list on a9780186 item 1: a held record with a quality section)."""
    return [
        (f"{RULE_5}: {what}", f"{RECORD}; section: {section}")
        for what, section in record_quality_problems(body)
    ]


def domain_scenario_problems(
    body: dict[str, list[str]], cited: dict[str, dict]
) -> list[tuple[str, str]]:
    """SPEC-0074 rule 8 (brief #1955): one `## Quality scenarios` row per composed constraint, its
    tail ` [<pack>.<constraint>]` (`check_domains.CITATION`) and its attribute the constraint's own;
    a missing row, a row citing no composed constraint or naming another attribute fails naming the
    id, and a citation out of its form is never echoed."""
    import check_domains  # here: a record without packs needs no domain module

    where = f"{RECORD}; section: Quality scenarios"
    out, rows = [], set()
    for line in body.get("Quality scenarios", []):
        m = SCENARIO.match(line.rstrip())
        if m and m.group(5):
            rows.add(m.group(5))
            if m.group(5) not in cited:
                shown = m.group(5) if check_domains.CITATION.match(m.group(5)) else UNCITED
                out.append(
                    (
                        f"{RULE_8}: a quality scenario cites no composed domain constraint",
                        f"{where}; id: {shown}",
                    )
                )
            elif m.group(1) != cited[m.group(5)].get("attribute"):
                out.append(
                    (
                        f"{RULE_8}: a quality scenario names another attribute than its constraint",
                        f"{where}; id: {m.group(5)}",
                    )
                )
    missing = [c for c in cited if c not in rows]
    return out + [
        (f"{RULE_8}: a domain constraint has no quality scenario", f"{where}; id: {c}")
        for c in missing
    ]


def threat_class_problems(
    body: dict[str, list[str]], items: list[tuple[str, str]]
) -> list[tuple[str, str]]:
    """SPEC-0074 rule 8 (brief #1955): each `## Threats` flow names, in `(class: <c>)`, the class
    of each data item of `docs/domain/data.md` it names; a missing class, or one outside the five,
    fails naming the flow's number and the item, never the flow's text."""
    import domain_model  # here: a record without a data classification needs no domain module

    where = f"{RECORD}; section: Threats"
    out = []
    flows = [ln.rstrip() for ln in body.get("Threats", []) if ln.startswith("- ")]
    for number, line in enumerate(flows, 1):
        marked = {c for m in CLASS_MARK.finditer(line) for c in m.group(1).split(", ")}
        if marked - set(domain_model.CLASSES):
            out.append(
                (
                    f"{RULE_8}: a threat flow names a class outside the five",
                    f"{where}; flow: {number}",
                )
            )
        text = CLASS_MARK.sub("", line).casefold()
        for item, kind in items:
            named = re.search(rf"(?<!\w){re.escape(item.casefold())}(?!\w)", text)
            if named and kind in domain_model.CLASSES and kind not in marked:
                out.append(
                    (
                        f"{RULE_8}: a threat flow does not carry the class of its data item",
                        f"{where}; flow: {number}; item: {item}",
                    )
                )
    return out


def record_problems(root: Path) -> list[tuple[str, str]]:
    """Amendment 204: (rule, path class) of each failure of the record; never a value."""
    text = (root / RECORD).read_text(encoding="utf-8")
    body = dict(sections_of(text.split("\n")))
    out = []

    def fail(what: str, section: str, line: str = "") -> None:
        cls = f"{RECORD}; section: {section}" + (f"; line: {line}" if line else "")
        out.append((f"{RULE_5}: {what}", cls))

    for name in RECORD_SECTIONS:
        if name not in body:
            fail("the record lacks a required section", name)
        elif name in NEW_SECTIONS and any(MARKER in ln for ln in body[name]):
            fail(f"the record holds a {MARKER} marker", name)
    diagram = body.get("Diagram")
    if diagram is not None and not diagram_of(diagram):
        fail("the diagram is not a fenced Mermaid or text block", "Diagram")
    drawn = "\n".join(diagram or []).lower()
    listed = "\n".join(body.get("Outside services", [])).lower()
    for service in chosen_services(root):
        if "Outside services" in body and service.lower() not in listed:
            fail("a service of the chosen option is not in the record", "Outside services")
    for ln in body.get("Outside services", []):
        m = re.match(r"^\s*[-*]\s+([^:]+?)\s*(?::.*)?$", ln)
        if m and diagram is not None and m.group(1).lower() not in drawn:
            fail("an outside service is missing from the diagram", "Diagram")
    out += quality_record_problems(body)
    needs = body.get("Needs")
    if needs is None:
        return sorted(set(out))
    given: set[str] = set()
    for answer in needs_answers(root):
        given |= numbers(answer)
    for key in NEEDS_LINES:
        lines = [ln for ln in needs if ln.strip().startswith(f"- {key}:")]
        if len(lines) != 1:
            fail("the Needs section lacks one of its lines", "Needs", key)
            continue
        got = numbers(lines[0].split(":", 1)[1])
        if key in NUMBERED and got and not given:
            fail("a Needs number has no quoted needs answer to match", "Needs", key)
        elif key in NUMBERED and got - given:
            fail("a Needs number does not match the quoted needs answer", "Needs", key)
    return sorted(set(out))


# --- the review artifact (rule 8) and the phase (rules 1 and 9) ----------------------------------

RUNS = "docs/runs"
PROTOTYPE = "docs/design/prototype"
DEMO = re.compile(r"^Demo:(.*)$")
WALKTHROUGH = re.compile(r"^Walkthrough:(.*)$")
RUN_RECORD = re.compile(rf"^{RUNS}/[A-Za-z0-9_-][A-Za-z0-9._-]*$")
VERSION = re.compile(r"^v[1-9]\d*$")
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def screens_of(root: Path, name: str) -> str:
    """The `- Screens:` line of the problem's discovery document; `open` when there is none.

    Read by `design_inventory.screens_line`, the one reader of the line (brief #1889, ADR-0783).
    """
    import design_inventory  # the installed reader; imported here, when it is needed

    try:
        lines = (root / DIR / f"{name}.md").read_text(encoding="utf-8").split("\n")
    except (OSError, UnicodeDecodeError):
        return "open"
    return design_inventory.screens_line(lines) or "open"


def artifact_problems(rel: str, text: str, root: Path) -> tuple[list[str], list[str]]:
    """Rule 8's problems and notes for one design; nothing named is opened or run."""
    lines = text.split("\n")
    out, notes = [], []
    demos = [m.group(1).strip() for ln in lines if (m := DEMO.match(ln))]
    walks = [m.group(1).strip() for ln in lines if (m := WALKTHROUGH.match(ln))]
    for where in walks:
        if where:
            notes.append(
                f"rule 8: {rel}: a `Walkthrough:` line is judgement, read by the conductor and"
                " the owner; no check opens it and it is never committed"
            )
        else:
            out.append(f"rule 8: {rel}: a `Walkthrough:` line names no place")
    if len(demos) > 1:
        out.append(f"rule 8: {rel}: the design names more than one `Demo:` line")
    for demo in demos[:1]:
        if not RUN_RECORD.match(demo) or ".." in demo:
            out.append(f"rule 8: {rel}: the `Demo:` line is not a run record under `{RUNS}/`")
        elif not (root / demo).is_file():
            out.append(f"rule 8: {rel}: the run record its `Demo:` line names does not exist")
    if screens_of(root, Path(rel).stem) == "no":
        if not demos:
            out.append(
                f"rule 8: {rel}: work without screens has no `Demo:` line naming its run record"
            )
        return out, notes
    folder = root / PROTOTYPE
    entries = list(folder.iterdir()) if folder.is_dir() else []
    if not any(p.is_dir() and VERSION.match(p.name) for p in entries):
        out.append(
            f"rule 8: {rel}: work with screens (or `Screens: open`) has no prototype version"
            f" under `{PROTOTYPE}/`"
        )
    return out, notes


def check_design(files: list[str], root: Path, today: datetime.date) -> int:
    problems: list[str] = []
    paths, designs = read_files(files, root, DESIGN, 7, problems)
    if (root / RECORD).is_file():
        whole = (root / RECORD).read_text(encoding="utf-8")
        if record_held(whole):
            print(f"note {NAME}: {RULE_5}: {RECORD}: held until its next edit (no new section)")
            held = quality_record_problems(dict(sections_of(whole.split("\n"))))
            problems += [f"{rule} (path class: {cls})" for rule, cls in held]
        else:
            problems += [f"{rule} (path class: {cls})" for rule, cls in record_problems(root)]
            if quality_held(whole):
                print(f"note {NAME}: {RULE_5}: {RECORD}: {QUALITY_HELD}")
    if not paths:
        if problems:
            raise Refusal(problems)
        print(f"ok {NAME}: no design")
        return 0
    for rel, text in designs:
        problems += design_problems(rel, text, root, today)
        found, notes = slice_problems(rel, text, strict=bool(files))
        problems += found
        for note in notes:
            print(f"note {NAME}: {note}")
        found, notes = artifact_problems(rel, text, root)
        problems += found
        for note in notes:
            print(f"note {NAME}: {note}")
    if problems:
        raise Refusal(problems)
    print(f"ok {NAME}: check-design ({len(paths)} designs)")
    return 0


def phase_of(root: Path, name: str, today: datetime.date) -> str:
    """Rule 1's phase from the records on disk: each starts when the one before has its record."""
    paths = {k: f"{folder}/{name}.md" for k, folder in (("d", DIR), ("r", RESEARCH), ("a", DESIGN))}
    texts: dict[str, str | None] = {}
    for key, rel in paths.items():
        try:
            texts[key] = (root / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            texts[key] = None
    if texts["d"] is None:
        return f"phase 2 discovery; waits for {paths['d']}"
    if document_problems(paths["d"], texts["d"]):
        return "phase 2 discovery; waits for the discovery document to pass check-discovery"
    if texts["r"] is None:
        return f"phase 3 research; waits for {paths['r']}"
    found, dates = research_problems(paths["r"], texts["r"], root)
    if found or stale(dates, today):
        return "phase 3 research; waits for the research record to pass check-research, fresh"
    if texts["a"] is None:
        return f"phase 4 design; waits for {paths['a']}"
    if design_problems(paths["a"], texts["a"], root, today):
        return "phase 4 design; waits for the design to pass check-design (rule 7)"
    if artifact_problems(paths["a"], texts["a"], root)[0]:
        return "phase 4 design; waits for its review artifact (rule 8)"
    return "phase 5 the go; waits for the go"


def status(names: list[str], root: Path, today: datetime.date) -> int:
    names = names or sorted(p.stem for p in (root / DIR).glob("*.md"))
    if not names:
        print(f"ok {NAME}: no discovery document")
    for name in names:
        print(f"{name}: {phase_of(root, name, today)}")
        for line in readiness_lines(root, name):
            print(line)
    return 0


# --- the auto-pilot drive and the go, from saved responses (rules 1, 9 and 13) --------------------

AUTO_PILOT = "Auto-pilot: on"
ROUND = re.compile(r"^Discovery: round ([1-9]\d*)$")
QUESTION = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\S")
MAX_ROUND = 3
NAMED = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+([a-z0-9][a-z0-9-]*):")  # a round's `- <id>:` question
NOT_ANSWERS = ("Auto-pilot:", "Discovery:", "Approve:", "Confirmed:", "Verdict:")
DESIGN_GO = re.compile(r"^Approve: design v[1-9]\d* [0-9a-f]{40}$")
NUMBER = re.compile(r"^[1-9][0-9]*$")


def saved(api: Path, name: str, kind: type, rule: int):
    """One saved GET of `--api-dir`; a missing or misshapen one is refused, never read as empty."""
    try:
        data = json.loads((api / f"{name}.json").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        data = None
    if not isinstance(data, kind):
        raise Refusal([f"rule {rule}: {name}.json: not a readable saved response"])
    return data


def saved_comments(api: Path, name: str, rule: int) -> list[dict]:
    return [c for c in saved(api, name, list, rule) if isinstance(c, dict)]


def refuse_issue_door(root: Path) -> None:
    """Rule 13: a sidecar has no issue entry; the vision door stays open."""
    from common import (
        CheckError,
        personal_table,
    )  # here, so a load failure leaves every other command as it is

    try:
        personal = personal_table(root)
    except CheckError as err:
        raise Refusal([f"rule 13: {err}"]) from None
    if personal is not None:
        raise Refusal(["rule 13: personal mode enters by `/agk:vision` only (setting: forge)"])


class People:
    """Who counts on one problem: the listed approvers, the conductor and the agent apps."""

    def __init__(self, root: Path) -> None:
        from common import agent_apps
        from reviewers import spec_approvers, verdict_authors

        self.approvers = {a.lstrip("@").lower() for a in spec_approvers(root)}
        self.conductors = {a.lstrip("@").lower() for a in verdict_authors(root)}
        self.apps = agent_apps(root)

    def person(self, item: dict) -> bool:
        from reviewers import login_of, via_agent

        return login_of(item) in self.approvers and not via_agent(item, self.apps)


def round_state(comments: list[dict], root: Path, people: People) -> dict | None:
    """The rounds of auto-pilot's discovery (rule 13): None when auto-pilot is off; else the rounds
    in form, whether a later one is out of form, the ids they named as `- <id>:` and whether a
    listed person answered after the last one."""
    from common import config_source
    from reviewers import first_line, login_of

    flow = config_source(root).get("flow")
    if not isinstance(flow, dict) or flow.get("assign") != "conductor":
        return None
    start = next(
        (n for n, c in enumerate(comments) if first_line(c) == AUTO_PILOT and people.person(c)),
        None,
    )
    if start is None:
        return None
    rounds, last, out_of_form = 0, start, False
    for n, item in enumerate(comments):
        match = ROUND.match(first_line(item)) if n > start else None
        if not match or login_of(item) not in people.conductors:
            continue
        asked = sum(1 for ln in str(item.get("body")).splitlines()[1:] if QUESTION.match(ln))
        if int(match.group(1)) == rounds + 1 and 1 <= asked <= MAX_ROUND:
            rounds, last, out_of_form = rounds + 1, n, False
        else:
            out_of_form = True
    named = {
        m.group(1)
        for c in comments[start + 1 : last + 1]
        if ROUND.match(first_line(c)) and login_of(c) in people.conductors
        for m in map(NAMED.match, str(c.get("body")).splitlines()[1:])
        if m
    }
    answered = any(
        people.person(c) and first_line(c) and not first_line(c).startswith(NOT_ANSWERS)
        for c in comments[last + 1 :]
    )
    return {"rounds": rounds, "out_of_form": out_of_form, "named": named, "answered": answered}


def auto_pilot_wait(comments: list[dict], root: Path, people: People, doc: str) -> str | None:
    """What auto-pilot's discovery waits for; None when auto-pilot is off (rules 3 and 13). After
    an answer: the next round while an id is left, else the brief (brief #2425 answer 3)."""
    state = round_state(comments, root, people)
    if state is None:
        return None
    rounds, named = state["rounds"], state["named"]
    if state["out_of_form"]:
        return f"the conductor to post round {rounds + 1} with one to three questions"
    if not rounds:
        return "the conductor's `Discovery: round 1`" + grill_next(root, named)
    if state["answered"]:
        if not round_items(root, named):
            return f"the brief of {doc}"
        return f"the conductor's round {rounds + 1}" + grill_next(root, named)
    return f"the person's answer to round {rounds}"


GRILL_LINE = re.compile(r"^([a-z0-9][a-z0-9-]*) (?:\(critical\)|-) (.+)$")
FILLS = "<conductor fills>"  # brief #2425 answer 1: the conductor writes it before check-round
PLACEHOLDER_FILLS = re.compile(r"<[^<>\n]*\bfills>")
HINTS = ("Recommended:", "Ask open:")


def grill_left(root: Path, named: set[str]) -> tuple[list[tuple[str, str, str]], str]:
    """SPEC-0073 rule 2: the next grill items `(id, question, hint)` within the budget, never one a
    round named as `- <id>:`, and the `CHECKPOINT:` line when the budget is spent (amendment 278);
    none without a default playbook, so a project without one reads as before."""
    from common import CheckError
    from grill import grill_ids, questions

    if playbook_format.default_playbook(root) is None:
        return [], ""
    try:
        lines = questions(root, None, None, None)
    except CheckError as err:
        raise Refusal([f"rule 13: {err}"]) from None
    items, note = [], ""
    for n, line in enumerate(lines[:-1]):
        match = GRILL_LINE.match(line)
        if line.startswith("CHECKPOINT:"):
            note = line
        elif match and n + 1 < len(lines) - 1 and lines[n + 1].startswith(HINTS):
            items.append((match.group(1), match.group(2), lines[n + 1]))
    budget = int(lines[-1].rsplit(" ", 1)[1])
    room = min(MAX_ROUND, budget - len(named & grill_ids(root)))
    return [i for i in items if i[0] not in named][: max(0, room)], note


def grill_next(root: Path, named: set[str]) -> str:
    """The wait line's `; grill items: <ids>` for the next round (SPEC-0073 rule 2)."""
    left = [item[0] for item in grill_left(root, named)[0]]
    return f"; grill items: {', '.join(left)}" if left else ""


def discovery_questions(root: Path) -> list[tuple[str, str]]:
    """SPEC-0048 rule 4 in its order after the grill: the ten common topics, then the declared work
    type's `[[discovery]]` (undeclared: the five fixed ids of the default playbook). The questions'
    words come from `engines.py` and the playbooks; where an installed copy has neither, the
    conductor writes the question (`FILLS`). A refused work type names `work-type`."""
    from grill import _work_type

    try:
        import engines  # kit-only: guarded; an installed project has no engines.py

        words = {topic: text for topic, text in engines.QUESTIONS}
        words["scale"] = engines.needs_question(playbook_format.declaration(root)[0])
    except ImportError:
        words = {}
    pairs = [(topic, words.get(topic) or FILLS) for topic in TOPICS]
    own = _work_type(root, None)
    base = own or playbook_format.default_playbook(root)
    found = dict(playbook_format.discovery(base)) if base is not None else {}
    ids = [qid for qid in found if qid not in TOPICS] if own else list(FIXED)
    return pairs + [(qid, found.get(qid) or FILLS) for qid in ids]


def round_items(root: Path, named: set[str]) -> list[tuple[str, str, str]]:
    """Every id a round may still ask, in order (Q-B3-2): the grill's within its budget, then the
    common topics, then the playbook's; each once, never one a round named."""
    from common import CheckError

    grill, _ = grill_left(root, named)
    try:
        rest = discovery_questions(root)
    except CheckError as err:
        raise Refusal([f"rule 13: {err}"]) from None
    seen = {item[0] for item in grill} | named
    items = list(grill)
    for qid, text in rest:
        if qid not in seen:
            items.append((qid, text, f"Recommended: {FILLS}"))
            seen.add(qid)
    return items


def known_ids(root: Path) -> set[str]:
    """Every id a round may name: a grill item, a common topic or a playbook id."""
    from common import CheckError
    from grill import grill_ids

    try:
        return grill_ids(root) | {qid for qid, _ in discovery_questions(root)}
    except CheckError as err:
        raise Refusal([f"rule 13: {err}"]) from None


def go_lines(comments: list[dict], root: Path, people: People) -> list[str]:
    """The lines rule 9 reads: a listed person's first lines, or in solo mode only the lines inside
    a whole `Confirmed:` comment of the one person."""
    from common import review_mode
    from reviewers import confirmed_comments, first_line, solo_person

    if review_mode(root) != "solo":
        return [first_line(c) for c in comments if people.person(c)]
    person = solo_person(root)
    if not person:
        return []
    own = {id(c) for c in comments}
    added = [c for c in confirmed_comments(comments, people.apps, person) if id(c) not in own]
    return [
        ln.strip()
        for c in added
        if first_line(c).startswith("Verdict:")
        for ln in str(c.get("body")).splitlines()
    ]


def go_given(api: Path, pr: str, name: str, root: Path, people: People) -> bool:
    """Rule 9: the owner's line, on the pull request whose saved files carry the artifact."""
    from reviewers import APPROVE, APPROVE_SHORT

    with_screens = screens_of(root, name) != "no"
    paths = [
        f.get("filename") for f in saved(api, f"pr-{pr}-files", list, 9) if isinstance(f, dict)
    ]
    if with_screens:
        carries = any(isinstance(p, str) and p.startswith(f"{PROTOTYPE}/") for p in paths)
    else:
        carries = f"{DESIGN}/{name}.md" in paths
    lines = go_lines(saved_comments(api, f"pr-{pr}-comments", 9), root, people)
    if not carries or not any(APPROVE.fullmatch(x) or APPROVE_SHORT.fullmatch(x) for x in lines):
        return False
    return not with_screens or any(DESIGN_GO.match(x) for x in lines)


def entry_name(number: str, issue: dict) -> str | None:
    """The problem's slug when the saved issue passes check-issue (rule 3), else None."""
    title = one_line(str(issue.get("title") or ""))
    name = slug(title)
    if (
        not name
        or issue_problems(Path(f"issue-{number}.json"), issue)
        or guard_problems(3, f"issue-{number}.json", title)
    ):
        return None
    return name


# brief #2425 answer 4: a round due names the command that drafts it
ROUND_RUN = (
    "; run: python3 scripts/agk/front_door.py round --date <today> --issue {number} --api-dir <dir>"
)


def issue_line(
    number: str,
    issue: dict,
    comments: list[dict],
    root: Path,
    today: datetime.date,
    pr: str | None = None,
    api: Path | None = None,
) -> str:
    """The one line of one problem issue from its issue and comment objects (brief #2418 answer
    1): `status --issue` prints it from saved files, the conductor's sweep from its reads. The go
    of rule 9 is read only with a saved pull request (`pr` and `api`); writes nothing."""
    from common import CheckError

    name = entry_name(number, issue)
    if name is None:
        return f"#{number}: phase 1 the entry; waits for a problem issue that passes check-issue"
    try:
        people = People(root)
        line = phase_of(root, name, today)
        doc = f"{DIR}/{name}.md"
        wait = auto_pilot_wait(comments, root, people, doc)
        if line.endswith("waits for the go") and pr is not None and api is not None:
            if go_given(api, pr, name, root, people):
                line = (
                    "phase 6 milestones and the stack; waits for the plan (rule 10),"
                    " then the existing path (rule 11)"
                )
    except CheckError as err:
        raise Refusal([f"rule 13: {err}"]) from None
    if wait is not None:
        if not (root / doc).is_file():
            run = ROUND_RUN.format(number=number) if wait.startswith("the conductor") else ""
            line = f"phase 2 discovery; waits for {wait}{run}"
        line = line.replace("; waits for", "; auto-pilot on; waits for", 1)
    return f"#{number} {name}: {line}"


def status_issue(opts: dict[str, str], root: Path, today: datetime.date) -> int:
    """One line for one problem issue, from saved responses and the files; writes nothing."""
    refuse_issue_door(root)
    number, api = opts["--issue"], Path(opts["--api-dir"])
    issue = saved(api, f"issue-{number}", dict, 1)
    comments = saved_comments(api, f"issue-{number}-comments", 1)
    print(issue_line(number, issue, comments, root, today, opts.get("--pr"), api))
    return 0


def saved_issue(opts: dict[str, str]) -> tuple[str, dict, list[dict]]:
    number, api = opts["--issue"], Path(opts["--api-dir"])
    return (
        number,
        saved(api, f"issue-{number}", dict, 1),
        saved_comments(api, f"issue-{number}-comments", 1),
    )


def draft_round(opts: dict[str, str], root: Path) -> int:
    """Brief #2425 answer 1: the next `Discovery: round <n>` with at most three `- <id>:` questions,
    each with its hint line, or one `no round:` line; from saved GETs, writes and posts nothing."""
    from common import CheckError

    refuse_issue_door(root)
    number, issue, comments = saved_issue(opts)
    name = entry_name(number, issue)
    if name is None:
        print("no round: the entry fails check-issue")
        return 0
    try:
        state = round_state(comments, root, People(root))
    except CheckError as err:
        raise Refusal([f"rule 13: {err}"]) from None
    if state is None:
        print("no round: auto-pilot off")
        return 0
    if state["rounds"] and not state["out_of_form"] and not state["answered"]:
        print(f"no round: waits for the person's answer to round {state['rounds']}")
        return 0
    items = round_items(root, state["named"])[:MAX_ROUND]
    if not items:
        print(f"no round: every question asked; next: the brief of {DIR}/{name}.md")
        return 0
    lines = [f"Discovery: round {state['rounds'] + 1}"]
    note = grill_left(root, state["named"])[1]
    for qid, text, hint in items:
        lines += [f"- {qid}: {text}", f"  {hint}"]
        if note:  # amendment 278: a checkpoint is the first question's note, never an end
            lines, note = [*lines, f"  {note}"], ""
    print("\n".join(lines))
    return 0


def check_round(opts: dict[str, str], root: Path) -> int:
    """Brief #2425 answer 2: refuses a round not fit to post, naming the rule and the file, never
    a value (rules 13 and 14)."""
    from common import CheckError

    refuse_issue_door(root)
    path = Path(opts["--file"])
    try:
        text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    except (OSError, UnicodeDecodeError):
        raise Refusal([f"rule 13: {path.name}: cannot be read"]) from None
    where = f"rule 13: {path.name}:"
    _, _, comments = saved_issue(opts)
    try:
        state = round_state(comments, root, People(root))
    except CheckError as err:
        raise Refusal([f"rule 13: {err}"]) from None
    if state is None:
        raise Refusal([f"{where} auto-pilot is off (setting: assign)"])
    lines = text.splitlines()
    found = []
    if not lines or lines[0] != f"Discovery: round {state['rounds'] + 1}":
        found.append(f"{where} the first line is not `Discovery: round <n>` with the next n")
    starts = [n for n, ln in enumerate(lines) if n and QUESTION.match(ln)]
    if not 1 <= len(starts) <= MAX_ROUND:
        found.append(f"{where} a round holds one to three bulleted questions")
    known, seen = known_ids(root), set(state["named"])
    for k, start in enumerate(starts, 1):
        match = NAMED.match(lines[start])
        if not match or match.group(1) not in known:
            found.append(f"{where} question {k} names no grill item, common topic or playbook id")
        elif match.group(1) in seen:
            found.append(f"{where} question {k} names an id a round already named")
        if match:
            seen.add(match.group(1))
        end = next((n for n in starts if n > start), len(lines))
        if not any(ln.strip().startswith(HINTS) for ln in lines[start + 1 : end]):
            found.append(f"{where} question {k} has no `Recommended:` or `Ask open:` line under it")
    if PLACEHOLDER_FILLS.search(text):
        found.append(f"{where} a `<... fills>` placeholder is left in")
    found += [
        f"rule 14: {path.name}: the data guard finds {f.kind} at line {f.line}, column {f.column}"
        for f in scan_text(text)
    ]
    if found:
        raise Refusal(found)
    print(f"ok {NAME}: check-round")
    return 0


SIGNALS = "config/stack-signals.toml"
PLAYBOOKS = "config/playbooks"
SIGNAL_SLUG = re.compile(r"^[a-z0-9-]+$")
SIGNAL_ROWS = {
    "stack": ("name", "manifests", "locks"),
    "work_type": ("name", "signal", "file", "contains"),
}


def is_word(value: object) -> bool:
    return isinstance(value, str) and bool(value) and not re.search(r"\s", value)


def is_words(value: object) -> bool:
    return isinstance(value, list) and all(is_word(item) for item in value)


SIGNAL_FORM = {
    "name": is_word,
    "manifests": lambda v: is_words(v) and bool(v),
    "locks": is_words,
    "signal": lambda v: isinstance(v, str) and bool(SIGNAL_SLUG.match(v)),
    "file": is_word,
    "contains": is_word,
}


def signal_row_problems(kind: str, rows: object) -> list[str]:
    """The form of each `[[stack]]` or `[[work_type]]` row, and what no row may be named."""
    if not isinstance(rows, list) or not rows:
        return [f"rule 5: {SIGNALS}: [[{kind}]] has no row"]
    found: list[str] = []
    for number, row in enumerate(rows, 1):
        where = f"rule 5: {SIGNALS}: [[{kind}]] row {number}"
        if not isinstance(row, dict):
            found.append(f"{where} is not a table")
            continue
        if set(row) - set(SIGNAL_ROWS[kind]):
            found.append(f"{where} has an unknown key")
        for key in SIGNAL_ROWS[kind]:
            if not SIGNAL_FORM[key](row.get(key)):
                found.append(f"{where} `{key}` is missing or malformed")
        if row.get("name") == "default":
            found.append(f"{where} `name` holds the base playbook")
        if row.get("name") == "pilot":
            found.append(f"{where} `name` holds the kind never proposed")
    return found


DOMAIN_SIGNALS = "config/domain-signals.toml"
DOMAIN_ROW = ("name", "words", "files", "dependencies")


def domain_signal_problems(path: Path) -> list[str]:
    """SPEC-0074 rule 5 (brief #1936, ADR-0805): the form of the domain signal table at `path`,
    beside the stack table: `[[domain]]` rows of the `name` of a shipped pack
    (`check_domains.SHIPPED`, never a project's own) and lists of single words, each line naming
    the row and the key, never a value. A kit copy without the table has nothing to check."""
    if not path.is_file():
        return []
    import check_domains  # here: a kit copy without the table needs no domain module

    head = f"rule 5: {DOMAIN_SIGNALS}:"
    try:
        table = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return [f"{head} cannot be read"]
    found = [] if set(table) <= {"domain"} else [f"{head} an unknown top-level key"]
    rows = table.get("domain")
    if not isinstance(rows, list) or not rows:
        return found + [f"{head} [[domain]] has no row"]
    names = set(check_domains.SHIPPED)
    for number, row in enumerate(rows, 1):
        where = f"{head} [[domain]] row {number}"
        if not isinstance(row, dict):
            found.append(f"{where} is not a table")
            continue
        found += [
            f"{where} has an unknown key (key: {k})" for k in sorted(set(row) - {*DOMAIN_ROW})
        ]
        for key in DOMAIN_ROW:
            if key not in row:
                found.append(f"{where} is missing a key (key: {key})")
            elif key == "name" and (not isinstance(row[key], str) or row[key] not in names):
                found.append(f"{where} `name` is no shipped pack (key: name)")
            elif key != "name" and not is_words(row[key]):
                found.append(f"{where} is not a list of single words (key: {key})")
    return found


def signal_problems(root: Path) -> list[str]:
    """Rule 5's form check of the table, naming the setting and never a value; then the domain
    signal table's (SPEC-0074 rule 5), read from the same root."""
    domains = domain_signal_problems(root / DOMAIN_SIGNALS)
    try:
        table = tomllib.loads((root / SIGNALS).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return [f"rule 5: {SIGNALS} cannot be read", *domains]
    head = f"rule 5: {SIGNALS}:"
    found = (
        []
        if set(table) <= {*SIGNAL_ROWS, "no_signal", "ignore"}
        else [f"{head} an unknown top-level key"]
    )
    for kind in SIGNAL_ROWS:
        found += signal_row_problems(kind, table.get(kind))
    for key in ("no_signal", "ignore"):
        if not is_words(table.get(key)):
            found.append(f"{head} `{key}` is not a list of names")
    if found:
        return found + domains
    held = set(table["no_signal"])
    named = {row["name"] for row in table["work_type"]}
    files = {path.stem for path in (root / PLAYBOOKS).glob("*.toml")}
    for number, row in enumerate(table["work_type"], 1):
        if row["name"] not in files:
            found.append(f"{head} [[work_type]] row {number} `name` has no file in {PLAYBOOKS}/")
    if "default" in held:
        found.append(f"{head} `no_signal` holds the base playbook")
    if "pilot" not in held:
        found.append(f"{head} `no_signal` lacks the kind never proposed")
    if held - files - {"pilot"}:
        found.append(f"{head} `no_signal` holds a name with no file in {PLAYBOOKS}/")
    if files - named - held - {"default"}:
        found.append(f"{head} a playbook has no row and is not in `no_signal`")
    if named & held:
        found.append(f"{head} `no_signal` holds a name that has rows")
    return found + domains


def check_signals(root: Path) -> int:
    found = signal_problems(root)
    if found:
        raise Refusal(found)
    print(f"ok {NAME}: {SIGNALS}")
    return 0


def _toml(value: object) -> str:
    """A string or a list of strings as TOML: JSON's escapes are TOML's."""
    return json.dumps(value, ensure_ascii=False)


def skeleton(name: str, modules: list[str], base: dict, layers: list[str] | None = None) -> str:
    """The derived playbook's text: `default`'s discovery, testing profile and milestones, and
    the modules; its gates and evidence come by composition, so they have one home (rule 23)."""
    lines = [
        "# The derived playbook of one engagement. The architect fills its phases, lanes, evidence",
        "# and gates in the design's pull request. Replace `gates = []` with [[gates]] tables,",
        '# each with `source = "<URL> (accessed YYYY-MM-DD)"` or `basis = "expected"`.',
        "format = 1",
        f"work_type = {_toml(name)}",
        'title = "A derived playbook, written for one engagement"',
        "heavy_steps = []",
        "evidence = []",
        "phases = []",
        "lanes = []",
        "claims = []",
        "gates = []",
    ]
    if modules:
        lines.append(f"modules = {_toml(modules)}")
    lines += ["", "[split]", 'brief_order = ["foundation"]', "depends_on = []", "", "[testing]"]
    lines += [f"profile = {_toml(base['testing']['profile'])}", "always_full = []"]
    cut = layers.index("[testing]") if layers else 0
    lines += layers[cut + 1 :] if layers else ["map = []"]  # brief #1842: the drafted map
    milestones = base["milestones"]
    lines += ["", "[milestones]", f"shape = {_toml(milestones['shape'])}"]
    lines.append(f"batch_by = {_toml(milestones['batch_by'])}")
    if layers:
        lines += ["", *[ln for ln in layers[:cut] if ln]]
    for row in (r for r in base["discovery"] if "depth" not in r):  # brief #1933: no grill item
        lines += ["", "[[discovery]]", f"id = {_toml(row['id'])}", f"text = {_toml(row['text'])}"]
    return "\n".join(lines) + "\n"


def drafted_layers(path: str, adr: str | None) -> list[str]:
    """Brief #1842: a saved `layers.py --draft` as the two tables' lines, each `allow` entry
    naming ADR when given; refused naming the key when it is not a draft of two or more layers."""
    from gates import layers  # noqa: PLC0415 - only `--layers` needs it

    bad = Refusal(["rule 22: `--layers` is not a layers draft (key: architecture.layers)"])
    try:
        text = Path(path).read_text(encoding="utf-8")
        data = tomllib.loads(
            "\n".join(ln for ln in text.splitlines() if not ln.startswith("draft "))
        )
        arch, mapped = data["architecture"], data["testing"]["map"]
        found = [(x["name"], list(x["paths"])) for x in arch["layers"]]
        allow = [(e["from"], e["to"], e.get("adr")) for e in arch.get("allow", [])]
        tests = {e["tests"] for e in mapped}
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError, KeyError, TypeError) as exc:
        raise bad from exc
    if len(found) < 2 or len(tests) != 1:
        raise bad
    return layers.toml_text(found, [(a, b, adr or e) for a, b, e in allow], tests.pop())


def _undo(target: Path, made: list[Path]) -> None:
    """Removes the derived file and the folders `derive_write` made for it, innermost first."""
    target.unlink(missing_ok=True)
    for folder in made:
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()


def derive_write(opts: dict[str, str], root: Path) -> int:
    """Rule 22: writes the skeleton, or refuses and leaves nothing behind."""
    name = opts["--slug"]
    if not SLUG.match(name):
        raise Refusal(["rule 22: `--slug` is not a slug of rule 5"])
    drafted = drafted_layers(opts["--layers"], opts.get("--adr")) if "--layers" in opts else None
    if name in WORK_TYPES or name == playbook_format.BASE:
        raise Refusal(["rule 22: `--slug` names a shipped playbook"])
    if (root / "kit" / "manifest.json").is_file():
        raise Refusal(["rule 22: a derived playbook is the project's, never the kit's (kit/)"])
    rel = f"{playbook_format.FOLDER}/{name}.toml"
    target = root / rel
    if target.exists():
        raise Refusal([f"rule 22: {rel}: the file exists and is never overwritten"])
    refused = playbook_format.layout_problem(root)
    if refused is not None:
        raise Refusal([refused])
    # brief #1887 answer 2: the project's own `default.toml`, else the plugin's (ADR-0697)
    base_path = playbook_format.default_playbook(root)
    if base_path is None or playbook_format.problems(base_path, root):
        raise Refusal([f"rule 22: {playbook_format.FOLDER}/default.toml: missing or not sound"])
    record = root / RESEARCH / f"{name}.md"
    record_rel = f"{RESEARCH}/{name}.md"
    if not record.is_file():
        raise Refusal([f"rule 22: {record_rel}: the research record is missing"])
    try:
        text = record.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise Refusal([f"rule 6: {record_rel}: not readable"]) from None
    found, _ = research_problems(record_rel, text, root)
    if found:
        raise Refusal(found)
    modules = [m for m in opts.get("--modules", "").split(",") if m]
    base = tomllib.loads(base_path.read_text(encoding="utf-8"))
    import check_playbooks  # here, so a load failure leaves every other command as it is

    text = skeleton(name, modules, base, drafted)
    # a clean project holds no `config/playbooks/` yet: the folders made here go with a refusal or
    # any failure after them, so nothing is left behind (brief #1887 answer 5, Q-1887-3)
    made = [f for f in (target.parent, target.parent.parent) if not f.is_dir()]
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        target.write_text(text, encoding="utf-8")
        found = check_playbooks.findings(root, [target])
    except BaseException:
        _undo(target, made)
        raise
    if found:
        _undo(target, made)
        raise Refusal(found)
    print(f"ok {NAME}: wrote {rel}")
    import check_protected_changes  # brief #1829 answer 4: the classes the playbook meets

    print(check_protected_changes.protected_line(root, [rel]))
    return 0


def design_text(root: Path) -> str:
    """Every design's text, to find which playbooks a design names (rule 25)."""
    texts = []
    for path in sorted((root / DESIGN).glob("*.md")):
        try:
            texts.append(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            continue
    return "\n".join(texts)


def check_playbook(files: list[str], root: Path, today: datetime.date) -> int:
    """Rule 25: the check of `check_playbooks.py`, then `playbook_format.freshness`. A stale date
    fails when a design names the playbook; a missing review date never does (amendment 129)."""
    named = [Path(f) if Path(f).is_absolute() else root / f for f in files]
    missing = [rel_of(path, root) for path in named if not path.is_file()]
    if missing:
        raise Refusal([f"rule 25: {rel}: not readable" for rel in missing])
    import check_playbooks  # here, so a load failure leaves every other command as it is

    paths = named or playbook_format.playbooks(root)
    found = check_playbooks.findings(root, paths)
    designs = design_text(root)
    for path in paths:
        reason = playbook_format.freshness(path, today)
        if reason is None:
            continue
        rel = rel_of(path, root)
        line = f"rule 25: {rel}: {reason}"
        if rel in designs and reason != playbook_format.NO_REVIEW:
            found.append(f"{line} and a design names the playbook")
        else:
            print(f"flag {NAME}: {line}")
    if found:
        raise Refusal(found)
    print(f"ok {NAME}: {len(paths)} playbooks")
    return 0


COMMANDS = (
    "check-issue",
    "discovery-write",
    "check-discovery",
    "check-research",
    "check-design",
    "status",
    "check-signals",
    "derive-write",
    "check-playbook",
    "detect",
    "round",
    "check-round",
)
MAX_READ = 1024 * 1024  # rule 7: a larger file gets a note and is not read
MAX_FILES = 200  # rule 7: at most this many files are read, in path order
NOT_FILES = {"120000": "symlink", "160000": "submodule"}
WORD = r"(?<![A-Za-z0-9_.@/-]){}(?![A-Za-z0-9_-])"  # rule 6: `vue` is not in `vue-router`


def git_read(root: Path, *args: str, given: bytes | None = None) -> bytes | None:
    """One read of the repository: stdout, or None when git refused. No `GIT_*` of the caller
    applies, and a missing object of a partial clone is never fetched (rule 7)."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env["GIT_NO_LAZY_FETCH"] = "1"
    try:
        proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
            ["git", "--no-optional-locks", *args],
            cwd=root,
            env=env,
            input=given,
            capture_output=True,
            check=False,
        )
    except OSError:
        return None
    return proc.stdout if proc.returncode == 0 else None


def head_tree(root: Path) -> list[tuple[str, str, str]] | None:
    """(path, mode, object) of each entry at HEAD in path order; None for a head with no commit."""
    head = git_read(root, "cat-file", "--batch-check", given=b"HEAD\n")
    if head is None:
        raise Refusal(["detect: --root is not a git repository"])
    if head.split()[-1:] == [b"missing"]:
        return None
    listed = git_read(root, "ls-tree", "-r", "-z", "HEAD")
    if listed is None:
        raise Refusal(["detect: --root is not a git repository"])
    rows = []
    for record in filter(None, listed.split(b"\0")):
        meta, _, raw = record.partition(b"\t")
        mode, _kind, sha = meta.decode("ascii").split()
        rows.append((os.fsdecode(raw), mode, sha))
    return sorted(rows)


def named_texts(
    root: Path, tree: list[tuple[str, str, str]], names: set[str], ignore: list[str]
) -> tuple[dict[str, str], list[str]]:
    """The text of each file the table names, and a note for each listed and not read (rule 7)."""
    named = [
        row
        for row in tree
        if any(fnmatch.fnmatchcase(base_of(row[0]), name) for name in names)
        and not set(row[0].split("/")[:-1]) & set(ignore)
    ]
    blobs = [row[2] for row in named if row[1] not in NOT_FILES]
    checked = git_read(root, "cat-file", "--batch-check", given="\n".join([*blobs, ""]).encode())
    sizes = {}
    for line in (checked or b"").decode("ascii", "replace").splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[2].isdigit():
            sizes[parts[0]] = int(parts[2])
    texts: dict[str, str] = {}
    notes: list[str] = []
    read = 0
    for path, mode, sha in named:
        reason = NOT_FILES.get(mode)
        if reason is None and sha not in sizes:
            reason = "no object"
        if reason is None and sizes[sha] > MAX_READ:
            reason = "over 1 MB"
        if reason is None and read == MAX_FILES:
            notes.append(f"{MAX_FILES} files read, the proposal is partial")
            break
        data = b""
        if reason is None:
            read += 1
            blob = git_read(root, "cat-file", "blob", sha)
            if blob is None or b"\0" in blob:
                reason = "binary"
            else:
                data = blob
        if reason:
            notes.append(f"file {quoted(path)} not read ({reason})")
        else:
            texts[path] = data.decode("utf-8", "replace")
    return texts, notes


def base_of(path: str) -> str:
    return path.rsplit("/", 1)[-1]


def folder_of(path: str) -> str:
    return path.rsplit("/", 1)[0] if "/" in path else "."


def quoted(path: str) -> str:
    """A path is the repository's data: one line, in double quotes (rule 11)."""
    plain = (
        c if c.isprintable() and c not in '"\\' else c.encode("unicode_escape").decode()
        for c in path
    )
    return '"' + "".join('\\"' if c == '"' else c for c in plain) + '"'


def _knowledge(core: Path, root: Path | None, kind: str) -> tuple[Any, list[tuple[str, Path]]]:
    """SPEC-0077 rule 5 (brief #2032): `packs` and the kit's file, then each pack's in use by
    `packs.files`; the repository's own copy is never read (`Q-S0057-2`, `Q-2032-4`). In a partial
    copy of the scripts with no resolver: None and the kit's file alone. Raises `packs.Refused`."""
    packs = playbook_format.resolver()
    if packs is None:
        return None, [(KIT_LAYER, core)] if core.is_file() else []
    found = packs.files(core.parents[1] if root is None else root, kind, core=core)
    return packs, [(layer, path) for layer, path in found if layer != packs.PROJECT]


KIT_LAYER = "agk-core"  # `packs.CORE`, named here only for a partial copy with no `packs.py`


def _signal_layer(packs: Any, layer: str, path: Path) -> dict:
    """One layer's table: the kit's whole, as before; a pack's with the kinds it holds, its rows
    without their provenance keys (`packs.plain`)."""
    name = SIGNALS if layer == KIT_LAYER else f"config/packs/{layer}"
    try:
        table = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        raise Refusal([f"detect: {name} cannot be read"]) from None
    whole = layer == KIT_LAYER
    for kind in SIGNAL_ROWS if whole else [k for k in SIGNAL_ROWS if k in table]:
        rows = table.get(kind)
        if packs is not None and isinstance(rows, list):
            table[kind] = [packs.plain(r, layer) if isinstance(r, dict) else r for r in rows]
        if signal_row_problems(kind, table.get(kind)):
            raise Refusal([f"detect: {name} cannot be read"])
    words = [k for k in ("no_signal", "ignore") if whole or k in table]
    if not all(is_words(table.get(k)) for k in words):
        raise Refusal([f"detect: {name} cannot be read"])
    return table


def signal_table(kit: Path, root: Path | None = None) -> dict:
    """The table of the kit's own root, then of each pack in use by `packs.files` (SPEC-0077
    rule 5, brief #2032): a later layer's rows of a `name` replace the earlier ones as proposals
    (`packs.rows`, `Q-PB-1`), its words are added; `signal_row_problems` also refuses a `pilot`
    row."""
    packs, found = _knowledge(kit / SIGNALS, root, "stack-signals")
    if not found or found[0][0] != KIT_LAYER:
        raise Refusal([f"detect: {SIGNALS} cannot be read"])
    layers = [(layer, _signal_layer(packs, layer, path)) for layer, path in found]
    table = dict(layers[0][1])
    if packs is None:
        return table
    for kind in SIGNAL_ROWS:
        table[kind] = packs.rows([(n, t.get(kind, [])) for n, t in layers], "name")
    for key in ("no_signal", "ignore"):
        table[key] = list(dict.fromkeys(w for _, t in layers for w in t.get(key, [])))
    return table


def work_type_hits(table: dict, texts: dict[str, str]) -> list[dict[str, str]]:
    """Each file, row by row; a lockfile never suggests a work type (rule 6)."""
    locks = {lock for row in table["stack"] for lock in row["locks"]}
    hits = set()
    for path, text in texts.items():
        base = base_of(path)
        if any(fnmatch.fnmatchcase(base, lock) for lock in locks):
            continue
        for row in table["work_type"]:
            word = WORD.format(re.escape(row["contains"]))
            if fnmatch.fnmatchcase(base, row["file"]) and re.search(word, text):
                hits.add((path, row["name"], row["signal"]))
    return [{"file": p, "name": n, "signal": s} for p, n, s in sorted(hits)]


def stack_rows(table: dict, texts: dict[str, str]) -> list[dict[str, str | None]]:
    """One row per stack and folder: its first manifest and first lockfile, in path order."""
    found: dict[tuple[str, str], dict[str, str | None]] = {}
    for row in table["stack"]:
        for path in sorted(texts):
            if any(fnmatch.fnmatchcase(base_of(path), name) for name in row["manifests"]):
                key = (row["name"], folder_of(path))
                found.setdefault(
                    key, {"file": path, "folder": key[1], "lock": None, "name": key[0]}
                )
        for path in sorted(texts):
            at = found.get((row["name"], folder_of(path)))
            is_lock = any(fnmatch.fnmatchcase(base_of(path), name) for name in row["locks"])
            if at and is_lock and at["lock"] is None:
                at["lock"] = path
    return [found[key] for key in sorted(found)]


def tests_fact(tree: list[tuple[str, str, str]], ignore: list[str]) -> dict:
    """Rule 8: the survey's detector over the head tree, loaded only here."""
    source = "survey.detect_test_files"
    sys.dont_write_bytecode = True  # rule 7: this read leaves no file, in the kit's tree either
    paths = [
        path
        for path, mode, _ in tree
        if mode not in NOT_FILES and not set(path.split("/")[:-1]) & set(ignore)
    ]
    try:
        import survey

        found = survey.detect_test_files(paths)
    except Exception:  # any failure to load is "not read", never "no signal"
        return {"folders": [], "source": source, "state": "not read"}
    counts = Counter((folder_of(row["path"]), row["language"]) for row in found)
    rows = [{"files": n, "folder": f, "language": lang} for (f, lang), n in sorted(counts.items())]
    state = "found" if rows else "no signal"
    return {"folders": rows, "source": f"{source}, head tree", "state": state}


def detect_facts(root: Path, kit: Path) -> dict:
    table = signal_table(kit, root)
    if not root.is_dir():
        raise Refusal(["detect: --root is not a git repository"])
    head = head_tree(root)
    tree = head or []
    names = {row["file"] for row in table["work_type"]}
    for row in table["stack"]:
        names |= {*row["manifests"], *row["locks"]}
    texts, notes = named_texts(root, tree, names, table["ignore"])
    if head is None:
        notes.append("no commit at head")
    hits = work_type_hits(table, texts)
    kinds = {hit["name"] for hit in hits}
    stacks = stack_rows(table, texts)
    stack_names = {row["name"] for row in stacks}
    globs = [glob for row in table["stack"] for glob in row["manifests"]]
    named = {
        p: t for p, t in texts.items() if any(fnmatch.fnmatchcase(base_of(p), g) for g in globs)
    }
    domain = domain_fact(kit, tree, named, table["ignore"], root)  # brief #1937 (ADR-0806)
    return {
        "parts": parts_fact(root, stacks),
        **({"domain": domain} if domain is not None else {}),
        "not_detectable": sorted(table["no_signal"]),
        "notes": sorted(notes),
        "stack": {
            "rows": stacks,
            "state": "mixed" if len(stack_names) > 1 else "proposed" if stacks else "no signal",
        },
        "tests": tests_fact(tree, table["ignore"]),
        "work_type": {
            "candidates": hits,
            "state": "mixed" if len(kinds) > 1 else "proposed" if kinds else "default",
        },
    }


# brief #2074 (ADR-0864): the detected stacks whose build files `pins.STACKS` reads
PARTS_STACKS = {"node": "node", "python-pyproject": "python", "python-pip": "python"}


def parts_runtimes(rows: list[dict], pins: Any) -> tuple[list[tuple[str, str, str]], int]:
    """(stack key, folder, build file from the root) per detected runtime and folder that `pins`
    reads, `pins.PLACES`' first name first; and the number of detected stacks with no reader."""
    found: dict[tuple[str, str], str] = {}
    other = 0
    for row in rows:
        key, name = PARTS_STACKS.get(str(row["name"])), base_of(str(row["file"]))
        if key is None or name not in pins.PLACES[key]:
            other += 1
            continue
        folder = "" if row["folder"] == "." else str(row["folder"])
        had = found.get((key, folder))
        if had is None or pins.PLACES[key].index(name) < pins.PLACES[key].index(base_of(had)):
            found[(key, folder)] = str(row["file"])
    return [(k, f, p) for (k, f), p in found.items()], other


def parts_fact(root: Path, stacks: list[dict]) -> list[dict] | None:
    """Brief #2074 answer 4: per runtime `pins` reads, its build file, its direct dependencies
    (None when unreadable) and whether `docs/parts.md` exists; None with no kit copy of `pins`."""
    try:
        pins = importlib.import_module("gates.pins")
        record = importlib.import_module("parts_record").RECORD
    except ImportError:
        return None
    out = []
    for key, folder, build in parts_runtimes(stacks, pins)[0]:
        try:
            n = len(pins.declared(root / folder, pins.STACKS[key][3], base_of(build)))
        except (pins.Unreadable, OSError, UnicodeDecodeError, ValueError, AttributeError):
            n = None
        out.append({"build": build, "count": n, "record": (root / record).is_file()})
    return out


def parts_lines(facts: list[dict] | None) -> list[str]:
    if facts is None:
        return ["parts: not read (no kit copy)"]
    out = []
    for one in facts:
        if one["record"]:
            out.append("parts: record present")
        elif one["count"] is None:
            out.append(f"parts: not read ({quoted(one['build'])} cannot be read)")
        else:
            found = f"{one['count']} direct dependencies in {quoted(one['build'])}"
            out.append(f"parts: {found}, no parts record (proposed: parts.py --harvest)")
    return list(dict.fromkeys(out))


def domain_rows(kit: Path, root: Path | None = None) -> list[dict] | None:
    """SPEC-0074 rule 5 (brief #1937, ADR-0806): the rows of the kit's domain signal table, then
    of each pack in use by `packs.files` (SPEC-0077 rule 5, brief #2032), a later row of a `name`
    replacing the earlier one (`packs.rows`, `Q-PB-1`); None for a kit copy without it or with a
    row of another form in any layer (nothing is proposed then). The repository's own copy is never
    read."""
    packs, found = _knowledge(kit / DOMAIN_SIGNALS, root, "domain-signals")
    layers = []
    for layer, path in found:
        try:
            rows = tomllib.loads(path.read_text(encoding="utf-8")).get("domain")
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
            return None
        if packs is not None and isinstance(rows, list):
            rows = [packs.plain(r, layer) if isinstance(r, dict) else r for r in rows]
        good = isinstance(rows, list) and all(
            isinstance(r, dict) and isinstance(r.get("name"), str)
            and all(is_words(r.get(k)) for k in DOMAIN_ROW[1:])
            for r in rows
        )  # fmt: skip
        if not good or not isinstance(rows, list):
            return None
        layers.append((layer, rows))
    if not layers or layers[0][0] != KIT_LAYER:
        return None
    return layers[0][1] if packs is None else packs.rows(layers, "name")


def domain_fact(
    kit: Path,
    tree: list[tuple[str, str, str]],
    manifests: dict[str, str],
    ignore: list[str],
    root: Path | None = None,
) -> dict | None:
    """Rule 5: each pack a head-tree file (by base name) or a stack manifest's dependency (a
    word) suggests, in path order; None without the table. The repository only (Q-D74C-2)."""
    rows = domain_rows(kit, root)
    if rows is None:
        return None
    hits = set()
    paths = [
        path
        for path, mode, _ in tree
        if mode not in NOT_FILES and not set(path.split("/")[:-1]) & set(ignore)
    ]
    for row in rows:
        hits |= {(p, row["name"], "file") for p in paths if base_of(p) in row["files"]}
        for path, text in manifests.items():
            found = [d for d in row["dependencies"] if re.search(WORD.format(re.escape(d)), text)]
            hits |= {(path, row["name"], f"dependency {d}") for d in found}
    out = [{"file": p, "name": n, "signal": s} for p, n, s in sorted(hits)]
    names = {hit["name"] for hit in out}
    state = "mixed" if len(names) > 1 else "proposed" if names else "none"
    return {"candidates": out, "state": state}


def domain_line(hit: dict) -> str:
    where = f"file {quoted(hit['file'])}" if hit["signal"] == "file" else hit["signal"]
    return f"{hit['name']} (proposed) {where}"


def detect_lines(facts: dict) -> list[str]:
    """Rules 3 and 4, in the order of rule 3."""
    out = ["detect: proposal only; a person confirms it in discovery"]
    work, stack, tests = facts["work_type"], facts["stack"], facts["tests"]
    hits = work["candidates"]
    if work["state"] == "default":
        out.append("work type: default (proposed; no signal of a work type)")
    elif work["state"] == "mixed":
        out.append(f"work type: mixed ({len(hits)} candidates)")
        out += [
            f"candidate: {h['name']} file {quoted(h['file'])} signal {h['signal']}" for h in hits
        ]
    else:
        out += [
            f"work type: {h['name']} (proposed) file {quoted(h['file'])} signal {h['signal']}"
            for h in hits
        ]
    if stack["state"] == "no signal":
        out.append("stack: no signal")
    if stack["state"] == "mixed":
        out.append(f"stack: mixed ({len({row['name'] for row in stack['rows']})} stacks)")
    for row in stack["rows"]:
        lock = "none" if row["lock"] is None else quoted(row["lock"])
        out.append(
            f"stack: {row['name']} (proposed) folder {quoted(row['folder'])}"
            f" file {quoted(row['file'])} lock {lock}"
        )
    if tests["state"] == "not read":
        out.append(f"tests: not read ({tests['source']} cannot be loaded)")
    elif tests["state"] == "no signal":
        out.append("tests: no signal")
    out += [
        f"tests: {quoted(row['folder'])} language {row['language']} files {row['files']}"
        f" (from {tests['source']})"
        for row in tests["folders"]
    ]
    domain = facts.get("domain") or {"state": None, "candidates": []}
    if domain["state"] == "none":
        out.append("domain: none (proposed; no signal of a domain)")
    elif domain["state"] == "mixed":
        names = {hit["name"] for hit in domain["candidates"]}
        out.append(f"domain: mixed ({len(names)} candidates)")
        out += [f"domain candidate: {domain_line(hit)}" for hit in domain["candidates"]]
    else:
        out += [f"domain: {domain_line(hit)}" for hit in domain["candidates"]]
    out += parts_lines(facts.get("parts", []))
    out += [f"not detectable from files: {name}" for name in facts["not_detectable"]]
    return out + [f"note: {note}" for note in facts["notes"]]


def detect(root: Path, kit: Path, as_json: bool) -> int:
    facts = detect_facts(root, kit)
    print(
        json.dumps(facts, sort_keys=True, indent=1) if as_json else "\n".join(detect_lines(facts))
    )
    return 0


def parse(argv: list[str]) -> tuple[str, dict[str, str], list[str]] | None:
    if not argv or argv[0] not in COMMANDS:
        return None
    opts: dict[str, str] = {}
    rest: list[str] = []
    i = 1
    while i < len(argv):
        if argv[i] in (
            "--issue",
            "--vision",
            "--answers",
            "--root",
            "--date",
            "--slug",
            "--modules",
            "--layers",
            "--api-dir",
            "--pr",
            "--file",
        ):
            if i + 1 >= len(argv) or argv[i] in opts:
                return None
            opts[argv[i]] = argv[i + 1]
            i += 2
        elif argv[0] == "detect" and argv[i] == "--json" and "--json" not in opts:
            opts["--json"] = ""
            i += 1
        elif argv[i].startswith("-"):
            return None
        else:
            rest.append(argv[i])
            i += 1
    return argv[0], opts, rest


def utf8_output() -> None:
    """`common.utf8_output` (brief #1233, ADR-0524), kept here: the script imports `common` only
    inside the functions that need it, so it runs copied without it. Reconfigures stdout and
    stderr to UTF-8 when they are text streams in another encoding."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        encoding = str(getattr(stream, "encoding", "") or "").lower().replace("_", "-")
        if reconfigure is None or encoding in ("utf-8", "utf8"):
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            continue


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    parsed = parse(list(sys.argv[1:] if argv is None else argv))
    if parsed is None:
        print(USAGE, file=sys.stderr)
        return 2
    cmd, opts, rest = parsed
    root = Path(opts.get("--root", "."))
    if cmd == "check-issue":
        ok = set(opts) <= {"--issue", "--root"} and "--issue" in opts and not rest
    elif cmd == "discovery-write":
        doors = ("--issue" in opts) + ("--vision" in opts)
        ok = (
            "--answers" in opts and doors == 1 and not rest and not {"--date", "--file"} & set(opts)
        )
    elif cmd in ("round", "check-round"):
        need = {"--date", "--issue", "--api-dir"} | ({"--file"} if cmd == "check-round" else set())
        ok = need <= set(opts) <= need | {"--root"} and not rest
        ok = ok and iso_date(opts["--date"]) is not None and bool(NUMBER.match(opts["--issue"]))
    elif cmd == "check-discovery":
        ok = set(opts) <= {"--root"}
    elif cmd == "check-signals":
        ok = not opts and not rest
    elif cmd == "detect":
        ok = set(opts) <= {"--root", "--json"} and not rest
    elif cmd == "derive-write":
        ok = "--slug" in opts and set(opts) <= {"--slug", "--modules", "--layers", "--root"}
        ok = ok and not rest
    else:
        by_issue = cmd == "status" and "--issue" in opts
        known = {"--root", "--date"} | ({"--issue", "--api-dir", "--pr"} if by_issue else set())
        ok = set(opts) <= known and iso_date(opts.get("--date", "")) is not None
        if cmd == "status":
            ok = ok and all(SLUG.match(name) for name in rest)
        if by_issue:
            numbers = [opts["--issue"], *([opts["--pr"]] if "--pr" in opts else [])]
            ok = ok and "--api-dir" in opts and not rest and all(NUMBER.match(n) for n in numbers)
    today = iso_date(opts.get("--date", "")) or datetime.date.min
    if not ok:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        if cmd == "check-signals":
            return check_signals(Path(__file__).resolve().parents[2])
        if cmd == "detect":
            return detect(root, Path(__file__).resolve().parents[2], "--json" in opts)
        if cmd == "check-issue":
            refuse_issue_door(root)
            return check_issue(Path(opts["--issue"]))
        if cmd == "discovery-write":
            if "--issue" in opts:
                refuse_issue_door(root)
            return discovery_write(opts, root)
        if cmd == "check-discovery":
            return check_discovery(rest, root)
        if cmd == "check-research":
            return check_research(rest, root, today)
        if cmd == "status":
            return (
                status_issue(opts, root, today) if "--issue" in opts else status(rest, root, today)
            )
        if cmd == "derive-write":
            return derive_write(opts, root)
        if cmd == "round":
            return draft_round(opts, root)
        if cmd == "check-round":
            return check_round(opts, root)
        if cmd == "check-playbook":
            return check_playbook(rest, root, today)
        return check_design(rest, root, today)
    except Refusal as refusal:
        for problem in refusal.problems:
            print(f"FAIL {NAME}: {problem}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
