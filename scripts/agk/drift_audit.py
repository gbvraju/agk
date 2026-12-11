# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""Weekly drift audit of the default branch (SPEC-0004).

Standard library only; no network, no `gh`, no model, no writes. It reads git history and repository
files and prints one report on stdout. `--print-action` and `--print-title` give the issue
action and title from the same inputs, so the decision stays in this tested script.

The one process it starts beyond `git`: when a project sets `unused_code`, `coverage` or
`mutation` in `agk.toml`, the report run runs that command of the project's own, through
`proof.execute`, and adds one finding D9 for it (SPEC-0004 rule 25, brief 244 build b; `mutation`,
brief 449, ADR-0240). The mutation command reads `AGK_CHANGED_FILES`, a file outside the checkout
listing the code files changed on the default branch in the window, removed after the run.
`--previous FILE` is the body of the open audit issue, from which the coverage and mutation changes
are computed.

D1 exempts the release files of a valid release commit, as the per-pull-request check exempts a
valid release pull request (SPEC-0004 rule 6 as amended by amendment 121, brief 594, ADR-0291): the
kit-only `check_release.valid_release` judges the commit's release part at its parent, in a
temporary shared clone outside the checkout that is removed after the run, with the Final comments
of `--comments FILE` (without them while the parent holds a record, no exemption).
`--print-record-ids` prints, one a line, the ids of those Final comments for the release commits of
the window, so that the workflow can read each with one GET and pass them (amendment 324, brief
#2450, ADR-1017); git and files only, and nothing in an installed copy, which has no release check.
"""

from __future__ import annotations

import fnmatch
import os
import re
import shlex
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import ModuleType

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import proof
import reviewers
from check_protected_changes import (
    RULE_ACCEPTED,
    RULE_CLASS,
    RULE_DELETED,
    RULE_FILE,
    RULE_FORM,
    RULE_OWN,
    RULE_REQUIREMENT,
    covered_by_rule,
)
from common import (
    CHECKOUT,
    CheckError,
    ac_coverage_mode,
    ac_markers_for,
    ac_shortfalls,
    accepted_by_final,
    final_records,
    git,
    load_config,
    markers_for,
    matches,
    parse_requirements,
    proof_timeout,
    read_list,
    repo_root,
    run,
    show,
    stray_markers,
    untagged_test_files,
    utf8_output,
)

NAME = "drift-audit"
USAGE = (
    "usage: drift_audit.py [--today YYYY-MM-DD] [--branch NAME] [--open-issues 'N N'] "
    "[--previous FILE] [--comments FILE] [--print-action | --print-title | --print-record-ids]"
)
WINDOW_DAYS = 7
STALE_DAYS = 14
MARKER = "<!-- agk-drift-audit -->"
NOTICE = (
    "Scheduled runs can stop after a period of repository inactivity; "
    "run the audit by hand with workflow_dispatch."
)
PROTECTED_LIST = "config/protected-paths.txt"
REQUIREMENTS = "docs/requirements.md"
REGISTER = "docs/runs/residuals.md"
PLACEHOLDER = "@REPLACE-ME"
CODES = ("D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8")
# D9 comes only from the project's own commands, which only the report run starts: the facts, which
# count CODES from `audit`, never run them, so D9 is a code of the report alone.
COMMAND_CODES = ("D9",)
RULES = {
    "D1": "principle 1",
    "D2": "principle 10",
    "D3": "SPEC-0004 rule 8",
    "D4": "SPEC-0004 rule 9",
    "D5": "SPEC-0004 rule 10",
    "D6": "SPEC-0004 rule 15",
    "D7": "SPEC-0010 rule 4",
    "D8": "SPEC-0004 rule 24",
    "D9": "SPEC-0004 rule 25",
}
UNTAGGED_LIMIT = 20
UNUSED_LIMIT = 20
COMMAND_SETTINGS = ("coverage", "mutation", "unused_code")  # the subjects of D9, in report order
CHANGED_LIMIT = 20
CHANGED_ENV = "AGK_CHANGED_FILES"
NOT_RUN = f"not run: no code file changed on the default branch in the last {WINDOW_DAYS} days"
PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*%?")
PREVIOUS_COVERAGE = re.compile(r"^- D9 coverage \| [^|]+ \| covered (\d+(?:\.\d+)?)%", re.M)
PREVIOUS_MUTATION = re.compile(r"^- D9 mutation \| [^|]+ \| killed (\d+(?:\.\d+)?)%", re.M)
UNREADABLE = "unknown: the command failed or printed nothing readable"
DATE_TEXT = re.compile(r"\d{4}-\d{2}-\d{2}")
DUE = re.compile(r"\(due (\d{4}-\d{2}-\d{2})\)")


@dataclass(frozen=True, order=True)
class Finding:
    code: str
    subject: str
    sentence: str

    def line(self) -> str:
        return f"- {self.code} {self.subject} | {RULES[self.code]} | {self.sentence}"


def parse_date(text: str) -> date | None:
    if not DATE_TEXT.fullmatch(text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def choose_action(open_issues: Sequence[int], has_findings: bool) -> str:
    """`create`, `update N` (the lowest-numbered open issue) or `none` (always when clean)."""
    if not has_findings:
        return "none"
    if not open_issues:
        return "create"
    return f"update {min(open_issues)}"


# --- the default branch -----------------------------------------------------------------------


def resolve_ref(root: Path, branch: str) -> str:
    for candidate in (f"refs/heads/{branch}", f"refs/remotes/origin/{branch}"):
        if git(root, "rev-parse", "--verify", "-q", f"{candidate}^{{commit}}", check=False).strip():
            return candidate
    raise CheckError("the default branch does not resolve")


def read(root: Path, rel: str) -> str | None:
    path = root / rel
    try:
        return path.read_text(encoding="utf-8") if path.is_file() else None
    except (OSError, UnicodeDecodeError):
        return None


def docs(root: Path, folder: str) -> list[str]:
    base = root / "docs" / folder
    return sorted(p.relative_to(root).as_posix() for p in base.glob("[0-9][0-9][0-9][0-9]-*.md"))


# --- D1 ---------------------------------------------------------------------------------------


def commit_changes(root: Path, sha: str, parent: str | None) -> dict[str, str]:
    base = ["diff-tree", "--no-commit-id", "--no-renames", "-r", "-z", "--name-status"]
    out = git(root, *base, *(["--root", sha] if parent is None else [parent, sha]))
    tokens = out.split("\0")
    return {tokens[i + 1]: tokens[i][:1] for i in range(0, len(tokens) - 1, 2)}


def commit_lines(root: Path, sha: str, parent: str | None, path: str) -> list[str]:
    if parent is None:
        return []
    out = git(root, "diff", "-U0", "--no-renames", parent, sha, "--", path)
    lines, in_hunk = [], False
    for line in out.splitlines():
        if line.startswith("@@"):
            in_hunk = True
        elif in_hunk and line[:1] in "+-":
            lines.append(line)
    return lines


def status_only(lines: list[str]) -> bool:
    return all(line[1:].startswith("- Status:") for line in lines)


def touched_classes(root: Path, sha: str, parent: str | None, changes: dict[str, str]) -> list[str]:
    listing = show(root, parent or sha, PROTECTED_LIST) or show(root, sha, PROTECTED_LIST)
    if listing is None:
        return []
    entries = read_list(listing)
    classes: list[str] = []
    for path, status in sorted(changes.items()):
        for entry in entries:
            if not matches(path, entry):
                continue
            if path == REQUIREMENTS and status == "M":
                lines = commit_lines(root, sha, parent, path)
                if lines and status_only(lines):
                    break
            if entry not in classes:
                classes.append(entry)
            break
    return classes


def covered(
    root: Path, sha: str, parent: str | None, changes: dict[str, str], classes: list[str]
) -> bool:
    for path, status in sorted(changes.items()):
        is_adr = (
            path.startswith("docs/adr/") and path.endswith(".md") and path != "docs/adr/TEMPLATE.md"
        )
        if not is_adr or status not in ("A", "M"):
            continue
        if status == "M" and status_only(commit_lines(root, sha, parent, path)):
            continue
        text = show(root, sha, path) or ""
        if all(entry in text for entry in classes):
            return True
    return False


# The rule each failed re-check of a commit's `Covered-by:` line names in its D1 sentence
# (brief #2336 answer 5): the rule, never the ADR or a requirement.
LINE_RULES = {
    RULE_FORM: "the line is not one line of the form Covered-by: ADR-nnnn",
    RULE_OWN: "a path class a Covered-by: line never covers",
    RULE_FILE: "the ADR is not one file of docs/adr/ on the parent",
    RULE_DELETED: "the ADR is deleted or renamed in the commit",
    RULE_ACCEPTED: "the ADR is not Accepted on the parent",
    RULE_CLASS: "the ADR does not name the class",
    RULE_REQUIREMENT: "no requirement of the ADR is in the commit's Advances: line",
}
EVERY_CLASS = "the ADR does not name every changed class"
NO_ADR = "protected class `{}` changed without an ADR that names it"
NOT_COVERED = "protected class `{}` changed; its Covered-by: line does not cover it ({})"


def line_findings(
    root: Path, sha: str, parent: str, changes: dict[str, str], classes: list[str]
) -> list[str] | None:
    """The D1 sentence of each class when the commit message holds a `Covered-by:` line that
    fails principle 1 at PARENT; [] when it covers; None when the message holds no such line.
    The rule is `check_protected_changes.covered_by_rule`, shared with the per-pull-request check
    (brief #2336, ADR-0967); the requirement tie is checked only when the message holds an
    `Advances:` line (Q-1205a-1)."""
    message = git(root, "log", "-1", "--format=%B", sha)
    accepted = accepted_by_final(root, parent)
    problems = covered_by_rule(
        root,
        parent,
        message,
        changes,
        classes,
        lambda number: [] if number in accepted else ["not accepted"],
        tie_required=False,
    )
    if problems is None:
        return None
    if not problems:
        return []
    general = [rule for rule, _, entry in problems if entry is None]
    unnamed = {entry for rule, _, entry in problems if entry is not None}
    sentences = []
    for entry in classes:
        if general:
            rule = LINE_RULES[general[0]]
        else:
            rule = LINE_RULES[RULE_CLASS] if entry in unnamed else EVERY_CLASS
        sentences.append(NOT_COVERED.format(entry, rule))
    return sentences


class Releases:
    """Judges the release part of a commit at its parent with the kit-only release check
    (amendment 121). The part is the commit's changes to the release files of SPEC-0028 rule 4:
    the five files, the deleted fragments and the edits of `docs/adr/` (Status flips). It is laid
    on the parent in one temporary shared clone outside the checkout, removed by `close`."""

    def __init__(self, root: Path, comments: list[dict] | None) -> None:
        self.root, self.comments = root, comments
        self.work: tempfile.TemporaryDirectory | None = None
        self.check: ModuleType | None = None
        try:
            import check_release  # noqa: PLC0415 - kit-only, absent from an installed copy

            self.check = check_release
        except ImportError:
            pass

    def part(self, sha: str, parent: str, changes: dict[str, str]) -> list[str]:
        """The release paths of the commit, or [] when it raises no `version` in agk.toml."""
        if self.check is None or "agk.toml" not in changes:
            return []
        old = self.check.toml_version(show(self.root, parent, "agk.toml"))
        new = self.check.toml_version(show(self.root, sha, "agk.toml"))
        if old is None or new is None or old == new:
            return []
        frags = self.check.FRAG_DIR
        return sorted(
            path
            for path, status in changes.items()
            if path in self.check.ALLOWED
            or (path.startswith(frags) and status == "D")
            or (path.startswith("docs/adr/") and status == "M")
        )

    def clone(self) -> Path:
        if self.work is None:
            self.work = tempfile.TemporaryDirectory(prefix="agk-drift-release-")
            target = Path(self.work.name) / "repo"
            git(self.root, "clone", "-q", "--shared", "--no-checkout", str(self.root), str(target))
        return Path(self.work.name) / "repo"

    def exempt(self, sha: str, parent: str, changes: dict[str, str]) -> set[str]:
        """The release paths of a valid release commit, else the empty set."""
        paths = self.part(sha, parent, changes)
        if not paths or self.check is None:
            return set()
        copy = self.clone()
        quiet = ("-c", "advice.detachedHead=false")
        git(copy, *CHECKOUT, *quiet, "checkout", "-q", "-f", "--detach", parent)
        git(copy, *CHECKOUT, "reset", "-q", "--hard")
        git(copy, "clean", "-q", "-f", "-d", "-x")
        kept = [p for p in paths if changes[p] != "D"]
        gone = [p for p in paths if changes[p] == "D"]
        if kept:
            git(copy, *CHECKOUT, "checkout", "-q", sha, "--", *kept)
        if gone:
            git(copy, "rm", "-q", "--", *gone)
        saved = os.environ.get("AGK_BASE")
        os.environ["AGK_BASE"] = parent  # the release check reads its base from the environment
        try:
            valid = self.check.valid_release(copy, parent, self.comments)
        finally:
            if saved is None:
                os.environ.pop("AGK_BASE", None)
            else:
                os.environ["AGK_BASE"] = saved
        return set(paths) if valid else set()

    def close(self) -> None:
        if self.work is not None:
            self.work.cleanup()
            self.work = None


def read_comments(path: str | None) -> list[dict] | None:
    """The Final comments of FILE for the release check, or None (no file, an unreadable one,
    or an installed copy without the reader: then no release is exempt while a record exists)."""
    if path is None:
        return None
    try:
        import check_adrs  # noqa: PLC0415 - the reader of the release check's comments

        return check_adrs.read_comments(path)
    except (ImportError, CheckError, OSError, ValueError):
        return None


def d1(root: Path, ref: str, today: date, comments: list[dict] | None = None) -> list[Finding]:
    since = today - timedelta(days=WINDOW_DAYS)
    found = []
    releases = Releases(root, comments)
    try:
        found = d1_commits(root, ref, since, today, releases)
    finally:
        releases.close()
    return found


def window_commits(root: Path, ref: str, since: date, today: date) -> list[tuple[str, str | None]]:
    """(commit, first parent or None) of each first-parent commit of REF dated in the window."""
    found = []
    log = git(root, "log", "--first-parent", "--format=%H%x1f%P%x1f%cI", ref)
    for line in log.splitlines():
        sha, parents, stamp = line.split("\x1f")
        when = datetime.fromisoformat(stamp).astimezone(UTC).date()
        if since <= when <= today:
            found.append((sha, parents.split()[0] if parents.strip() else None))
    return found


def record_ids(root: Path, ref: str, today: date) -> list[int]:
    """The Final comment ids of the records at the parent of each release commit of the window:
    the comments `Releases.exempt` hands `check_release.valid_release` (amendment 324). None in an
    installed copy, which exempts nothing (amendment 121)."""
    releases = Releases(root, None)
    if releases.check is None:
        return []
    ids: set[int] = set()
    for sha, parent in window_commits(root, ref, today - timedelta(days=WINDOW_DAYS), today):
        if parent is not None and releases.part(sha, parent, commit_changes(root, sha, parent)):
            ids |= {record[1] for record in final_records(root, parent).values()}
    return sorted(ids)


def d1_commits(root: Path, ref: str, since: date, today: date, releases: Releases) -> list[Finding]:
    found = []
    for sha, parent in window_commits(root, ref, since, today):
        changes = commit_changes(root, sha, parent)
        classes = touched_classes(root, sha, parent, changes)
        if classes and parent is not None:
            exempt = releases.exempt(sha, parent, changes)
            if exempt:
                rest = {p: s for p, s in changes.items() if p not in exempt}
                classes = touched_classes(root, sha, parent, rest)
        if not classes or covered(root, sha, parent, changes, classes):
            continue
        failed = None if parent is None else line_findings(root, sha, parent, changes, classes)
        sentences = [NO_ADR.format(c) for c in classes] if failed is None else failed
        found += [Finding("D1", sha[:12], sentence) for sentence in sentences]
    return found


# --- D2, D3 -----------------------------------------------------------------------------------


def d2(root: Path) -> list[Finding]:
    text = read(root, REQUIREMENTS)
    if text is None:
        return []
    markers = markers_for(root)
    return [
        Finding("D2", req["id"], "done requirement has no test marker")
        for req in parse_requirements(text)
        if req["status"] == "done" and req["id"] not in markers
    ]


def added_on(root: Path, ref: str, rel: str) -> date | None:
    stamps = [
        s
        for s in git(root, "log", ref, "--diff-filter=A", "--format=%cI", "--", rel).splitlines()
        if s
    ]
    return datetime.fromisoformat(stamps[-1]).astimezone(UTC).date() if stamps else None


def d3(root: Path, ref: str, today: date) -> list[Finding]:
    found = []
    for rel in docs(root, "specs"):
        text = read(root, rel) or ""
        if re.search(r"^- Status:\s*Draft\s*$", text, flags=re.M):
            added = added_on(root, ref, rel)
            if added and (today - added).days > STALE_DAYS:
                age = (today - added).days
                found.append(
                    Finding("D3", rel, f"Draft spec is {age} days old (limit {STALE_DAYS})")
                )
    recorded = accepted_by_final(root, ref)  # SPEC-0021 rule 3a: accepted by a Final
    for rel in docs(root, "adr"):
        if Path(rel).name[:4] in recorded:
            continue
        text = read(root, rel) or ""
        stamp = re.search(r"^- Date:\s*(\d{4}-\d{2}-\d{2})\s*$", text, flags=re.M)
        if re.search(r"^- Status:\s*Proposed\s*$", text, flags=re.M) and stamp:
            written = parse_date(stamp.group(1))
            if written and (today - written).days > STALE_DAYS:
                age = (today - written).days
                found.append(
                    Finding("D3", rel, f"Proposed ADR is {age} days old (limit {STALE_DAYS})")
                )
    return found


# --- D4 ---------------------------------------------------------------------------------------


def residual_bullets(text: str) -> list[str]:
    bullets: list[str] = []
    in_section = False
    for line in text.splitlines():
        if line.startswith("## "):
            in_section = line.strip() == "## Residual"
        elif in_section and line.startswith("- "):
            bullets.append(line)
        elif in_section and bullets and line.startswith(" ") and line.strip():
            bullets[-1] += " " + line.strip()
    return bullets


BULLET_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}:\s*")
BULLET_DUE = re.compile(r"\s*\(due \d{4}-\d{2}-\d{2}\)\.?\s*$")


def bullet_names(bullet: str) -> set[str]:
    """How the register's Closed table may name a residual bullet of an ADR or a spec.

    Its text without the leading `YYYY-MM-DD: ` and the trailing `(due YYYY-MM-DD)`, or the whole
    bullet text; whitespace collapsed, otherwise exact.
    """
    body = " ".join((bullet[2:] if bullet.startswith("- ") else bullet).split())
    return {BULLET_DUE.sub("", BULLET_DATE.sub("", body)).strip(), body}


def closed_rows(text: str) -> list[tuple[int, str, str]]:
    """(line number, source, text) of each row of the register's `## Closed` table."""
    rows, inside = [], False
    for number, line in enumerate(text.splitlines(), 1):
        if line.startswith("## "):
            inside = line.strip().startswith("## Closed")
        elif inside and line.startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 3 and cells[0] not in ("Source", "") and not set(cells[0]) <= {"-"}:
                rows.append((number, cells[0], cells[1]))
    return rows


def closed_pairs(register: str | None) -> set[tuple[str, str]]:
    """The (source, text) pairs the register's Closed table names, whitespace collapsed."""
    return {(s, " ".join(t.split())) for _, s, t in closed_rows(register or "")}


def is_closed(closed: set[tuple[str, str]], source: str, bullet: str) -> bool:
    return any((source, name) in closed for name in bullet_names(bullet))


def d4_documents(root: Path, today: date) -> tuple[list[Finding], int]:
    found, undated = [], 0
    closed = closed_pairs(read(root, REGISTER))
    for rel in docs(root, "specs") + docs(root, "adr"):
        for number, bullet in enumerate(residual_bullets(read(root, rel) or ""), 1):
            due = DUE.search(bullet)
            if is_closed(closed, rel, bullet):
                continue  # named by a row of the register's Closed table: delivered, not a finding
            if not due:
                undated += 1
            elif (when := parse_date(due.group(1))) is None:
                found.append(
                    Finding("D4", rel, f"residual bullet {number} has a malformed due date")
                )
            elif when < today:
                found.append(
                    Finding("D4", rel, f"residual bullet {number} is overdue since {when}")
                )
    return found, undated


def register_lines(text: str) -> list[dict]:
    """The lines of `## Open` of the register as {number, source, text, due, owner, well_formed}.

    A line with a missing or invalid due date, or an empty field, has `well_formed` False.
    """
    lines, in_open = [], False
    for number, line in enumerate(text.splitlines(), 1):
        if line.startswith("## "):
            in_open = line.strip() == "## Open"
        elif in_open and line.startswith("- "):
            parts = line[2:].split(" | ")
            due = DUE.fullmatch(parts[-2]) if len(parts) >= 4 else None
            when = parse_date(due.group(1)) if due else None
            fields = [parts[0], " | ".join(parts[1:-2]), parts[-1]] if len(parts) >= 4 else []
            lines.append(
                {
                    "number": number,
                    "source": parts[0],
                    "text": fields[1] if fields else line[2:],
                    "due": when,
                    "owner": fields[2] if fields else "",
                    "well_formed": when is not None and all(f.strip() for f in fields),
                }
            )
    return lines


def d4_register(root: Path, today: date) -> list[Finding]:
    text = read(root, REGISTER)
    if text is None:
        return []
    found = []
    for item in register_lines(text):
        if not item["well_formed"]:
            found.append(Finding("D4", f"{REGISTER}:{item['number']}", "malformed register line"))
        elif item["due"] < today:
            found.append(
                Finding("D4", item["source"], f"register line is overdue since {item['due']}")
            )
    return found


# --- D5 ---------------------------------------------------------------------------------------


def d5(root: Path) -> list[Finding]:
    config_text = read(root, reviewers.CONFIG)
    protected = read(root, PROTECTED_LIST)
    if config_text is None or protected is None:
        return [
            Finding(
                "D5", reviewers.CONFIG, "the reviewers configuration or protected list is missing"
            )
        ]
    try:
        data = reviewers.parse(config_text)
    except CheckError:
        return [Finding("D5", reviewers.CONFIG, "the reviewers configuration cannot be parsed")]
    found: list[Finding] = []
    problems = reviewers.validate(data, protected)
    differs = f"differs from {reviewers.PROTECTED_LIST}"
    if any(p.endswith(differs) for p in problems):
        found.append(
            Finding(
                "D5", reviewers.CONFIG, f"class protected differs from {reviewers.PROTECTED_LIST}"
            )
        )
    if any(not p.endswith(differs) for p in problems):
        found.append(Finding("D5", reviewers.CONFIG, "the reviewers configuration is invalid"))
    if PLACEHOLDER in config_text:
        found.append(Finding("D5", reviewers.CONFIG, "a team maps to the placeholder handle"))
    if problems:
        return found
    committed = read(root, reviewers.CODEOWNERS)
    if committed is None:
        return found + [Finding("D5", reviewers.CODEOWNERS, "the file is missing")]
    try:
        if reviewers.BLOCK_BEGIN in committed or reviewers.BLOCK_END in committed:
            committed = reviewers.extract_block(committed)
    except CheckError:
        return found + [
            Finding("D5", reviewers.CODEOWNERS, "the agk block is broken or duplicated")
        ]
    if committed != reviewers.render_codeowners(data):
        found.append(
            Finding("D5", reviewers.CODEOWNERS, f"differs from the rendering of {reviewers.CONFIG}")
        )
    return found


# --- D7 ---------------------------------------------------------------------------------------


def d7(root: Path) -> list[Finding]:
    """Stray markers always; in `warn` mode also each criterion shortfall (in `block` it fails)."""
    text = read(root, REQUIREMENTS)
    if text is None:
        return []
    reqs = parse_requirements(text)
    markers = ac_markers_for(root)
    found = [
        Finding(
            "D7",
            f"{m['file']}:{m['line']}",
            f"marker names {m['req']} {m['ac']}, which the requirement does not have",
        )
        for m in stray_markers(reqs, markers)
    ]
    if ac_coverage_mode(root) == "warn":
        found += [Finding("D7", rid, message) for rid, message in ac_shortfalls(reqs, markers)]
    return found


def d8(root: Path) -> list[Finding]:
    """One finding that lists the test files with no `REQ-nnn` marker and counts them (brief 244).

    It names paths only, caps the list and never blocks: a test of no requirement is a question for
    a cleanup pull request, not a failure."""
    files = untagged_test_files(root)
    if not files:
        return []
    shown = ", ".join(files[:UNTAGGED_LIMIT])
    more = f" and {len(files) - UNTAGGED_LIMIT} more" if len(files) > UNTAGGED_LIMIT else ""
    noun = "test file carries" if len(files) == 1 else "test files carry"
    return [Finding("D8", "tests", f"{len(files)} {noun} no requirement marker: {shown}{more}")]


# --- D9: the project's own unused-code, coverage and mutation commands -------------------------


def command_settings(root: Path) -> dict[str, str]:
    """The set commands among `unused_code`, `coverage` and `mutation`, by setting; empty or
    absent is unset."""
    cfg = load_config(root)
    found = {}
    for key in COMMAND_SETTINGS:
        value = cfg.get(key)
        command = value.strip() if isinstance(value, str) else ""
        if command:
            found[key] = command
    return found


def number(value: float) -> str:
    return f"{round(value, 2):g}"


def unused_sentence(status: int | None, out: str, limit: int) -> str:
    """The tool's lines, capped, with their count; any exit status, since the usual tools exit
    non-zero when they find something. No line after exit 0 is zero findings (Q-U244-1); no line
    after any other exit, or a timeout, reads `unknown`, never zero."""
    if status is None:
        return f"unknown: the command did not finish within proof_timeout ({limit} s)"
    lines = [line.strip() for line in out.splitlines() if line.strip()]
    if not lines:
        return "0 unused-code findings (the command exited 0)" if status == 0 else UNREADABLE
    shown = "; ".join(lines[:UNUSED_LIMIT])
    more = f" and {len(lines) - UNUSED_LIMIT} more" if len(lines) > UNUSED_LIMIT else ""
    noun = "unused-code finding" if len(lines) == 1 else "unused-code findings"
    return f"{len(lines)} {noun}: {shown}{more}"


def coverage_value(status: int | None, out: str) -> float | None:
    """The percentage on the last line (0 to 100, `%` allowed) of a command that exited 0."""
    if status != 0:
        return None
    lines = [line.strip() for line in out.splitlines() if line.strip()]
    match = PERCENT.fullmatch(lines[-1]) if lines else None
    value = float(match.group(1)) if match else None
    return value if value is not None and value <= 100 else None


def previous_value(pattern: re.Pattern, previous: str | None) -> float | None:
    match = pattern.search(previous or "")
    return float(match.group(1)) if match else None


def change_text(value: float, before: float | None) -> str:
    return "unknown" if before is None else f"{round(value - before, 2):+g}"


def coverage_sentence(status: int | None, out: str, previous: str | None, limit: int) -> str:
    if status is None:
        return f"unknown: the command did not finish within proof_timeout ({limit} s)"
    value = coverage_value(status, out)
    if value is None:
        return UNREADABLE
    change = change_text(value, previous_value(PREVIOUS_COVERAGE, previous))
    return f"covered {number(value)}%, change since the previous audit: {change}"


def is_code(path: str, dirs: list[str], patterns: list[str]) -> bool:
    """Not documentation and not a test file: the reading of impact.py (Q-449-1)."""
    if path.endswith(".md") or path.startswith("docs/"):
        return False
    in_dirs = any(d.strip("/") in ("", ".") or path.startswith(d.strip("/") + "/") for d in dirs)
    name = path.rsplit("/", 1)[-1]
    return not (in_dirs and any(fnmatch.fnmatchcase(name, p) for p in patterns))


def changed_code(root: Path, ref: str, today: date) -> list[str]:
    """The code files added or modified by the window's first-parent commits that still exist on
    the default branch, by name, at most CHANGED_LIMIT (the first), so a run can be repeated."""
    since = today - timedelta(days=WINDOW_DAYS)
    paths: set[str] = set()
    log = git(root, "log", "--first-parent", "--format=%H%x1f%P%x1f%cI", ref)
    for line in log.splitlines():
        sha, parents, stamp = line.split("\x1f")
        when = datetime.fromisoformat(stamp).astimezone(UTC).date()
        if since <= when <= today:
            parent = parents.split()[0] if parents.strip() else None
            paths |= {p for p, kind in commit_changes(root, sha, parent).items() if kind in "AM"}
    present = set(git(root, "ls-tree", "-r", "-z", "--name-only", ref).split("\0"))
    cfg = load_config(root)
    dirs, patterns = list(cfg["test_dirs"]), list(cfg["test_patterns"])
    code = sorted(p for p in paths & present if p and is_code(p, dirs, patterns))
    return code[:CHANGED_LIMIT]


def mutation_sentence(
    status: int | None, out: str, previous: str | None, limit: int, files: int
) -> str:
    if status is None:
        return f"unknown: the command did not finish within proof_timeout ({limit} s)"
    value = coverage_value(status, out)
    if value is None:
        return UNREADABLE
    change = change_text(value, previous_value(PREVIOUS_MUTATION, previous))
    noun = "file" if files == 1 else "files"
    return (
        f"killed {number(value)}% of injected faults in {files} {noun}, "
        f"change since the previous audit: {change}"
    )


def run_mutation(
    root: Path, command: str, files: list[str], previous: str | None, limit: int, execute
) -> str:
    """The command with AGK_CHANGED_FILES naming the list, in a directory outside the checkout
    that is removed after the run; no changed code file means it is not run (answer 3)."""
    if not files:
        return NOT_RUN
    with tempfile.TemporaryDirectory(prefix="agk-mutation-") as work:
        listing = Path(work) / "changed-files.txt"
        listing.write_text("".join(f"{p}\n" for p in files), encoding="utf-8")
        line = f"{CHANGED_ENV}={shlex.quote(str(listing))}; export {CHANGED_ENV}\n"
        status, out, _ = execute(line + command, root, limit, merge_stderr=False)
    return mutation_sentence(status, out, previous, limit, len(files))


def d9(
    root: Path,
    previous: str | None,
    ref: str | None = None,
    today: date | None = None,
    execute=proof.execute,
) -> list[Finding]:
    """One finding per set command. They never block; the command itself is never shown.

    With no command set it reads no other setting, so a project that has not opted in is never
    failed by one (`proof_timeout`, say)."""
    commands = command_settings(root)
    if not commands:
        return []
    limit = proof_timeout(root)
    found = []
    for key, command in commands.items():
        if key == "mutation":
            where = ref or resolve_ref(root, load_config(root)["default_branch"])
            files = changed_code(root, where, today or datetime.now(UTC).date())
            sentence = run_mutation(root, command, files, previous, limit, execute)
            found.append(Finding("D9", key, sentence))
            continue
        status, out, _ = execute(command, root, limit, merge_stderr=False)
        if key == "coverage":
            sentence = coverage_sentence(status, out, previous, limit)
        else:
            sentence = unused_sentence(status, out, limit)
        found.append(Finding("D9", key, sentence))
    return found


# --- the report -------------------------------------------------------------------------------


def audit(
    root: Path,
    today: date,
    branch: str | None,
    open_issues: Sequence[int],
    comments: list[dict] | None = None,
) -> tuple[list[Finding], int]:
    ref = resolve_ref(root, branch or load_config(root)["default_branch"])
    found = d1(root, ref, today, comments) + d2(root) + d3(root, ref, today)
    documents, undated = d4_documents(root, today)
    found += documents + d4_register(root, today) + d5(root) + d7(root) + d8(root)
    if len(open_issues) > 1:
        ordered = sorted(open_issues)
        subject = ",".join(f"#{n}" for n in ordered)
        found.append(
            Finding("D6", subject, f"duplicate audit issues; #{ordered[0]} is the one updated")
        )
    return sorted(found), undated


def render(today: date, found: list[Finding], undated: int) -> str:
    since = today - timedelta(days=WINDOW_DAYS)
    counts = " ".join(f"{c}={sum(1 for f in found if f.code == c)}" for c in CODES + COMMAND_CODES)
    lines = [
        f"agk drift audit {today} (window {since} to {today}): findings={len(found)} {counts}",
        "",
        f"Residual bullets without a due date: {undated} (not findings).",
        "",
    ]
    lines += [f.line() for f in found] or ["No findings."]
    return "\n".join([*lines, "", NOTICE, MARKER]) + "\n"


def read_previous(path: str | None) -> str | None:
    """The previous report, or None when there is none to read (the change then reads unknown)."""
    if not path:
        return None
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


VALUE_OPTIONS = ("--today", "--branch", "--open-issues", "--previous", "--comments")
MODES = ("--print-action", "--print-title", "--print-record-ids")


def parse_args(args: list[str]) -> dict | None:
    options: dict = {
        "today": None,
        "branch": None,
        "open": [],
        "mode": "report",
        "previous": None,
        "comments": None,
    }
    i = 0
    while i < len(args):
        arg = args[i]
        if arg in VALUE_OPTIONS and i + 1 < len(args):
            value = args[i + 1]
            if arg == "--today":
                if parse_date(value) is None:
                    return None
                options["today"] = date.fromisoformat(value)
            elif arg == "--branch":
                options["branch"] = value
            elif arg == "--previous":
                options["previous"] = value
            elif arg == "--comments":
                options["comments"] = value
            else:
                tokens = value.replace(",", " ").split()
                if not all(t.isdigit() for t in tokens):
                    return None
                options["open"] = [int(t) for t in tokens]
            i += 2
        elif arg in MODES and options["mode"] == "report":
            options["mode"] = arg[len("--print-") :]
            i += 1
        else:
            return None
    return options


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    options = parse_args(list(sys.argv[1:] if argv is None else argv))
    if options is None:
        print(USAGE, file=sys.stderr)
        return 2
    today = options["today"] or datetime.now(UTC).date()
    if options["mode"] == "title":
        print(f"agk drift audit {today}")
        return 0
    root = repo_root()
    if options["mode"] == "record-ids":
        ref = resolve_ref(root, options["branch"] or load_config(root)["default_branch"])
        for cid in record_ids(root, ref, today):
            print(cid)
        return 0
    comments = read_comments(options["comments"])
    found, undated = audit(root, today, options["branch"], options["open"], comments)
    if options["mode"] == "action":
        # a set command always gives the report one D9 finding, so the action needs no run of it
        print(choose_action(options["open"], bool(found) or bool(command_settings(root))))
    else:
        ref = resolve_ref(root, options["branch"] or load_config(root)["default_branch"])
        found += d9(root, read_previous(options["previous"]), ref, today)
        sys.stdout.write(render(today, found, undated))
    return 0


if __name__ == "__main__":
    sys.exit(run(NAME, main))
