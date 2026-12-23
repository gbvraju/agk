# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The guard ladder of the catch logs, `lessons.py ladder` (brief #645, ADR-0309).

Usage: python3 scripts/agk/lessons.py ladder [--root DIR] [--today YYYY-MM-DD]

Every lesson a catch log records (`docs/runs/<name>-catches-<n>.md`, a table under `## The catches`
with the columns `#`, `Date`, `Kind`, `Cause` and `Guard`, and optionally `Cost`) carries a guard
level on one ladder, weakest first:

- `lesson`: no guard yet; it may be followed or not. Written `lesson`, `pending #<n>` (a brief that
  builds the guard) or `pending (to be filed)`.
- `rule`: a line of an agent or guide file that cites the row as `(row <n>)`.
- `test`: a test that fails the case.
- `check`: a governance check or a command that refuses the case.
- `workflow`: CI or a scheduled job enforces it (on the owner's hold list).

A guard after `lesson` is written `` <level> `<path>` `` with an optional note in parentheses;
several guards are separated by `; `. A row's level is the strongest it holds.

Promotion rules, decided from the logs alone (a due row is listed, never promoted):

- A `lesson` row is due to become a `rule` when another row has the same kind and cause (compared
  without case, spacing or a final period), or when its cost is one hour or more (`N h`, `N min`).
- A `rule` row is due to become a `test` or a `check` when a row of the same kind and cause is dated
  after it (its date stands for the day its rule line was added), or when it has stood 30 days.
- A `test` or `check` row is never due: a check becomes a workflow only with the owner's yes.

It prints every row with its level, the rows due to climb and why, every guard whose file is
missing or has no line citing the row, every malformed guard, every row the date rules cannot
decide, every log without a Guard column, and one count line. It reads files only: no network, no
program, no write. Exit 1 on a malformed guard or a missing line or file; the due list never
blocks. A usage error exits 2 naming the option, never a value.

Brief #2585 (ADR-1053): the steward keeps its own log, `docs/runs/steward-catches-1.md`, in the
same shape, so the ladder reads it with the others. Three more commands, files only as above:

- `repeats --saved FILE`: the comments `metrics.py --save-checklist` saved. For each pull request
  it reads the `Verdict: fix list` comments by a listed verdict author (`verdict_authors` of the
  file), a newer verdict on the same head replacing an older one and a `Correction:` naming the
  head withdrawing it. In each one's `Checklist:` section (from that line to the first blank line,
  as `common.fix_items` reads it) a line `<n>. <name>: ...` or `- <name>: ...` whose answer names a
  `fix item` is a finding of that name of `config/review-checklist.md`; a name counts once per
  pull request. Each name found on `[steward] repeat_after` pull requests or more prints one ready
  row of the steward log, or `known <name>: <row>` when the log already holds it.
- `plan [--saved FILE]`: the guard briefs to file today. With `[steward] ladder_auto_file = true`
  each row due to climb, and each new repeat row, prints `file <row> priority <p> guard <level>`
  (priority 1 when its cost is one hour or more, else 2) when `p` is at or below `[steward]
  auto_file`, else `owner's word: <row> priority <p> guard <level>`, as `file-brief --guard`
  files it (SPEC-0059 rules 6 and 12); the two together at most 3 (`later` for the rest), each
  counted apart in the count line; with `false` it prints `owner list: <row> recommend <level>`.
  A row whose guard cell holds `pending #<n>` prints `pending`; a paused project prints one line
  and nothing else.
- `quiet`: with `ladder_auto_file = true`, each row due for more than 7 days (counted from
  `QUIET_FROM` at the earliest, the first day of the filing step) whose guard cell holds no
  `pending #<n>` prints `quiet <row>: ...` and the pass exits 1.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from common import FIX_LIST, CheckError, paused, utf8_output

LEVELS = ["lesson", "rule", "test", "check", "workflow"]
RULE_DAYS = 30
LOG_GLOB = "*-catches-*.md"
STEWARD_LOG = "steward-catches-1"
DAILY_CAP = 3
QUIET_DAYS = 7
QUIET_FROM = date(2026, 12, 22)  # brief #2585: the first day a due row can be filed by the steward
REPEAT = "review-repeat"
USAGE = (
    "usage: lessons.py ladder|plan|quiet [--root DIR] [--today YYYY-MM-DD] [--saved FILE];"
    " lessons.py repeats --saved FILE [--root DIR]"
)
COMMANDS = ("ladder", "repeats", "plan", "quiet")
PENDING = re.compile(r"pending #([1-9]\d*)")
VERDICT_HEAD = re.compile(r"Verdict: [a-z ]+? ([0-9a-f]{7,40})\b")
CHECKLIST_LINE = re.compile(r"\s*(?:\d+\.|-)\s+`?([a-z][a-z-]*)`?:\s*(.*)")
CHECKLIST_NAME = re.compile(r"^\d+\. `([a-z][a-z-]*)`:", re.M)
FIX_ITEM_NAMED = re.compile(r"\bfix item\b", re.I)
NOTE = r"(?: \([^()]*(?:\([^()]*\)[^()]*)*\))?"
LESSON = r"(lesson)|pending #[1-9]\d*|pending \(to be filed\)"
GUARD = re.compile(rf"^(?:(rule|test|check|workflow) `([^`]+)`|{LESSON}){NOTE}$")
COST = re.compile(r"^(\d+(?:\.\d+)?) (h|min)\b")
DATE = re.compile(r"^(\d{4}-\d{2}-\d{2})\b")
REQUIRED = ("#", "Date", "Kind", "Cause", "Guard")


class Usage(Exception):
    """A usage error (exit 2)."""


@dataclass
class Row:
    log: str
    number: str
    date: date | None
    kind: str
    cause: str
    cost: str
    guards: list[tuple[str, str]] = field(default_factory=list)  # (level, path or "")
    malformed: bool = False
    cells: bool = True
    pending: str = ""  # the brief number of a `pending #<n>` guard (brief #2585)

    @property
    def ident(self) -> str:
        return f"{self.log}#{self.number}"

    @property
    def level(self) -> str:
        return max((g[0] for g in self.guards), key=LEVELS.index, default="lesson")

    @property
    def key(self) -> tuple[str, str]:
        cause = " ".join(self.cause.lower().split()).rstrip(".")
        return self.kind.strip().lower(), cause


def parse_args(args: list[str]) -> tuple[str, Path, date, Path | None]:
    if not args or args[0] not in COMMANDS:
        raise Usage(USAGE)
    command, root, today, saved = args[0], Path.cwd(), datetime.now(UTC).date(), None
    rest = args[1:]
    while rest:
        option = rest.pop(0)
        if option not in ("--root", "--today", "--saved"):
            raise Usage(USAGE)
        if not rest:
            raise Usage(f"{USAGE} (option: {option})")
        value = rest.pop(0)
        if option == "--root":
            root = Path(value)
        elif option == "--saved":
            saved = Path(value)
        else:
            refused = Usage("the date must be YYYY-MM-DD (option: --today)")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                raise refused
            try:
                today = date.fromisoformat(value)
            except ValueError:
                raise refused from None
    if command == "repeats" and saved is None:
        raise Usage(f"{USAGE} (option: --saved)")
    return command, root, today, saved


def parse_guard(cell: str) -> tuple[list[tuple[str, str]], bool]:
    guards = []
    for part in cell.split("; "):
        found = GUARD.match(part.strip())
        if not found:
            return [], True
        level = found.group(1) or "lesson"
        path = found.group(2) or ""
        if path and (path.startswith("/") or ".." in Path(path).parts):
            return [], True
        guards.append((level, path))
    return guards, False


def read_log(path: Path) -> tuple[list[Row], bool]:
    """Rows of one log, and False when it has no Guard column (not on the ladder)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    if "## The catches" not in text:
        return [], False
    lines = [ln for ln in text.split("## The catches", 1)[1].splitlines() if ln.startswith("|")]
    cells = [[c.strip() for c in ln.strip().strip("|").split(" | ")] for ln in lines]
    if not cells or not all(name in cells[0] for name in REQUIRED):
        return [], False
    header, rows = cells[0], []
    for body in cells[2:]:
        values = dict(zip(header, body, strict=False))
        found = DATE.match(values.get("Date", ""))
        try:
            when = date.fromisoformat(found.group(1)) if found else None
        except ValueError:
            when = None
        guards, malformed = parse_guard(values.get("Guard", ""))
        held = PENDING.search(values.get("Guard", ""))
        rows.append(
            Row(
                log=path.stem,
                number=values.get("#", ""),
                date=when,
                kind=values.get("Kind", ""),
                cause=values.get("Cause", ""),
                cost=values.get("Cost", ""),
                guards=guards,
                malformed=malformed or len(body) != len(header),
                cells=len(body) == len(header),
                pending=held.group(1) if held else "",
            )
        )
    return rows, True


def costs_an_hour(cost: str) -> bool:
    found = COST.match(cost)
    if not found:
        return False
    amount = float(found.group(1))
    return amount >= 1 if found.group(2) == "h" else amount >= 60


def due(row: Row, rows: list[Row], today: date) -> list[str]:
    """The reasons a well-formed row is due to climb, in a fixed order."""
    same = [r for r in rows if r is not row and not r.malformed and r.key == row.key]
    reasons = []
    if row.level == "lesson":
        reasons += [f"lesson -> rule: {r.ident} has the same kind and cause" for r in same]
        if costs_an_hour(row.cost):
            reasons.append("lesson -> rule: its cost is one hour or more")
    elif row.level == "rule" and row.date is not None:
        later = [r for r in same if r.date is not None and r.date > row.date]
        reasons += [f"rule -> test or check: {r.ident} repeats it after the rule" for r in later]
        if today - row.date >= timedelta(days=RULE_DAYS):
            reasons.append(f"rule -> test or check: it has stood {RULE_DAYS} days since {row.date}")
    return reasons


def missing(row: Row, root: Path) -> list[str]:
    found = []
    for level, path in row.guards:
        if not path:
            continue
        target = root / path
        if not target.is_file():
            found.append(f"{path} does not exist")
        elif level == "rule":
            text = target.read_text(encoding="utf-8", errors="replace")
            if f"(row {row.number})" not in text:
                found.append(f"no line of {path} cites (row {row.number})")
    return found


def log_paths(root: Path) -> list[Path]:
    """The catch logs: `docs/runs/`, and a personal sidecar's `docs/runs/steward/` (brief #2585
    answer 6), which stays out of the product."""
    runs = root / "docs" / "runs"
    return sorted(runs.glob(LOG_GLOB)) + sorted((runs / "steward").glob(LOG_GLOB))


def ladder(root: Path, today: date) -> tuple[list[str], int]:
    logs = log_paths(root)
    if not logs:
        return ["lessons ladder: no catch logs under docs/runs"], 0
    rows: list[Row] = []
    off = []
    for path in logs:
        found, on = read_log(path)
        rows += found
        if not on:
            off.append(f"not on the ladder: {path.stem} (no Guard column)")
    out, dues, gaps, bad = [], [], [], []
    for row in rows:
        if row.malformed:
            out.append(f"row {row.ident} malformed")
            what = (
                "the guard is not one of the ladder's forms"
                if row.cells
                else "its cells do not match the header"
            )
            bad.append(f"malformed {row.ident}: {what}")
            continue
        out.append(f"row {row.ident} {row.level}")
        if row.level == "rule" and row.date is None:
            dues.append(f"undecided {row.ident}: the date is not YYYY-MM-DD")
        dues += [f"due {row.ident} {reason}" for reason in due(row, rows, today)]
        gaps += [f"missing {row.ident}: {what}" for what in missing(row, root)]
    good = [r for r in rows if not r.malformed]
    counts = ", ".join(f"{level} {sum(r.level == level for r in good)}" for level in LEVELS)
    n_due = sum(line.startswith("due ") for line in dues)
    out += dues + gaps + bad + off
    tally = f"due {n_due}; missing {len(gaps)}; malformed {len(bad)}"
    out.append(f"lessons ladder: {len(rows)} rows ({counts}); {tally}")
    return out, 1 if gaps or bad else 0


def all_rows(root: Path) -> list[Row]:
    """The well-formed rows of every log on the ladder."""
    rows: list[Row] = []
    for path in log_paths(root):
        rows += read_log(path)[0]
    return [r for r in rows if not r.malformed]


def due_since(row: Row, rows: list[Row]) -> date | None:
    """The first day ROW was due to climb, by the rule that made it due, or None."""
    same = [r for r in rows if r is not row and r.key == row.key and r.date is not None]
    found: list[date] = []
    if row.date is None:
        return None
    if row.level == "lesson":
        found += [max(row.date, r.date) for r in same if r.date is not None]
        if costs_an_hour(row.cost):
            found.append(row.date)
    elif row.level == "rule":
        found += [r.date for r in same if r.date is not None and r.date > row.date]
        found.append(row.date + timedelta(days=RULE_DAYS))
    return min(found, default=None)


def recommend(reasons: list[str]) -> str:
    return "rule" if reasons[0].startswith("lesson -> rule") else "test or check"


def priority(row: Row) -> int:
    """Answer 3: priority 1 when the row's cost is one hour or more, else 2."""
    return 1 if costs_an_hour(row.cost) else 2


def ladder_switches(root: Path) -> tuple[dict, list[str]]:
    from config import ladder_settings

    return ladder_settings(root)


# --- `repeats`: the review's repeated findings (brief #2585 answer 2) --------------------------


def checklist_names(root: Path) -> list[str]:
    """The names of `config/review-checklist.md`, where the layout puts the kit's file
    (`kit_root.kit_file`, ADR-0759), else the copy beside this script."""
    import kit_root

    try:
        found = [kit_root.kit_file(root, "config/review-checklist.md")]
    except (CheckError, kit_root.Refused):
        found = []
    for path in [*found, Path(__file__).resolve().parents[2] / "config" / "review-checklist.md"]:
        if path.is_file():
            return CHECKLIST_NAME.findall(path.read_text(encoding="utf-8", errors="replace"))
    return []


def load_saved(path: Path) -> dict:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Usage("the saved comments cannot be read (option: --saved)") from None
    if not isinstance(document, dict) or not isinstance(document.get("comments"), list):
        raise Usage("the saved comments cannot be read (option: --saved)")
    return document


def checklist_findings(body: str, names: list[str]) -> set[str]:
    """The names whose `Checklist:` answer names a fix item, read from that line to the first
    blank line (the section of `common.fix_items`, brief #2580)."""
    found: set[str] = set()
    inside = False
    for line in body.splitlines()[1:]:
        if line.startswith("Checklist:"):
            inside = True
            continue
        if inside and not line.strip():
            break
        if inside and (hit := CHECKLIST_LINE.fullmatch(line)):
            if hit.group(1) in names and FIX_ITEM_NAMED.search(hit.group(2)):
                found.add(hit.group(1))
    return found


def repeated(document: dict, names: list[str]) -> dict[str, list[int]]:
    """{name: the pull requests whose kept fix list finds it}, a pull request once per name."""
    authors = document.get("verdict_authors")
    listed = {str(a).lower() for a in authors} if isinstance(authors, list) else set()
    kept: dict[tuple[int, str], tuple[str, str]] = {}  # (pr, head): (created_at, body)
    corrections: list[tuple[int, str, str]] = []
    comments = [c for c in document["comments"] if isinstance(c, dict)]
    for comment in sorted(comments, key=lambda c: str(c.get("created_at") or "")):
        if str(comment.get("author") or "").lower() not in listed:
            continue
        tail = str(comment.get("issue_url") or "").rsplit("/", 1)[-1]
        if not tail.isdigit():
            continue
        body = str(comment.get("body") or "")
        first = body.splitlines()[0].strip() if body.strip() else ""
        when = str(comment.get("created_at") or "")
        if first.startswith("Correction:"):
            corrections.append((int(tail), when, body))
        elif reviewed := VERDICT_HEAD.match(first):
            kept[(int(tail), reviewed.group(1)[:7])] = (when, body)  # a newer verdict replaces
    found: dict[str, set[int]] = {}
    for (number, head), (when, body) in kept.items():
        if FIX_LIST.fullmatch(body.splitlines()[0].strip()) is None:
            continue
        if any(n == number and w > when and head in text for n, w, text in corrections):
            continue  # withdrawn
        for name in checklist_findings(body, names):
            found.setdefault(name, set()).add(number)
    return {name: sorted(prs) for name, prs in found.items()}


def repeat_cause(name: str) -> str:
    return f"the review finds {name} again"


def new_repeats(root: Path, document: dict, threshold: int) -> tuple[list, list[str]]:
    """([(name, prs)] not yet in a log, [`known` lines]) at THRESHOLD pull requests or more."""
    rows = all_rows(root)
    fresh, known = [], []
    for name, prs in sorted(repeated(document, checklist_names(root)).items()):
        if len(prs) < threshold:
            continue
        key = (REPEAT, repeat_cause(name))
        held = [r for r in rows if r.key == key]
        if held:
            known.append(f"known {name}: {held[0].ident}")
        else:
            fresh.append((name, prs))
    return fresh, known


def repeats(root: Path, saved: Path) -> tuple[list[str], int]:
    document = load_saved(saved)
    values, refused = ladder_switches(root)
    threshold = values["repeat_after"]
    if threshold is False:
        return [*refused, "lessons repeats: none listed (setting: steward.repeat_after)"], 0
    fresh, known = new_repeats(root, document, threshold)
    numbers = [int(r.number) for r in all_rows(root) if r.log == STEWARD_LOG and r.number.isdigit()]
    day = str(document.get("saved_at") or "")[:10]
    out, n = [*refused], max(numbers, default=0)
    for name, prs in fresh:
        n += 1
        where = ", ".join(f"#{p}" for p in prs)
        out.append(
            f"ready {STEWARD_LOG}: | {n} | {day} | {REPEAT} | {name} on {len(prs)} pull requests"
            f" ({where}) | (unknown) | {repeat_cause(name)} | lesson |"
        )
    out += known
    out.append(f"lessons repeats: ready {len(fresh)}; known {len(known)}; at {threshold}")
    return out, 0


# --- `plan` and `quiet`: the filing step (brief #2585 answers 3 and 8) -------------------------


def guard_entries(root: Path, today: date, saved: Path | None) -> list[tuple[str, int, str, str]]:
    """Each row due to climb as (ident, priority, recommended level, pending number), and with
    SAVED each new repeat row as `review-repeat:<name>` at priority 2."""
    rows = all_rows(root)
    found = []
    for row in rows:
        if reasons := due(row, rows, today):
            found.append((row.ident, priority(row), recommend(reasons), row.pending))
    if saved is not None:
        values, _ = ladder_switches(root)
        if values["repeat_after"] is not False:
            fresh, _ = new_repeats(root, load_saved(saved), values["repeat_after"])
            found += [(f"{REPEAT}:{name}", 2, "rule", "") for name, _ in fresh]
    return found


def plan(root: Path, today: date, saved: Path | None) -> tuple[list[str], int]:
    try:
        if paused(root):
            return ["paused: nothing is filed (setting: paused)"], 0
    except CheckError as exc:
        return [f"refused: {exc}"], 2
    values, out = ladder_switches(root)
    auto = values["ladder_auto_file"] is True
    limit = auto_file_limit(root, out) if auto else False
    filed = word = later = owner = held = 0
    for ident, level, guard, pending in guard_entries(root, today, saved):
        if pending:
            out.append(f"pending {ident} #{pending}")
            held += 1
        elif not auto:
            out.append(f"owner list: {ident} recommend {guard}")
            owner += 1
        elif filed + word >= DAILY_CAP:
            out.append(f"later {ident}: the daily cap of {DAILY_CAP}")
            later += 1
        elif limit is not False and level <= limit:
            out.append(f"file {ident} priority {level} guard {guard}")
            filed += 1
        else:
            out.append(f"owner's word: {ident} priority {level} guard {guard}")
            word += 1
    out.append(
        f"lessons plan: file {filed}; owner's word {word}; later {later}; owner {owner};"
        f" pending {held}"
    )
    return out, 0


def auto_file_limit(root: Path, out: list[str]) -> int | bool:
    """`[steward] auto_file` as `file-brief` reads it (SPEC-0059 rule 12); a refused table is
    named in OUT and files nothing without the owner's word."""
    from config import steward_settings

    try:
        return steward_settings(root)["auto_file"]
    except CheckError as exc:
        out.append(f"refused: {exc}")
        return False


def quiet(root: Path, today: date) -> tuple[list[str], int]:
    values, out = ladder_switches(root)
    if values["ladder_auto_file"] is not True:
        return [*out, "lessons quiet: ladder_auto_file is off; nothing is checked"], 0
    rows, gaps = all_rows(root), []
    for row in rows:
        if row.pending or not due(row, rows, today):
            continue
        since = max(due_since(row, rows) or QUIET_FROM, QUIET_FROM)
        if (today - since).days > QUIET_DAYS:
            gaps.append(f"quiet {row.ident}: due since {since}, no pending guard")
    out += gaps
    out.append(f"lessons quiet: {len(gaps)} rows due over {QUIET_DAYS} days with no guard brief")
    return out, 1 if gaps else 0


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        command, root, today, saved = parse_args(args)
        if command == "repeats" and saved is not None:
            lines, code = repeats(root, saved)
        elif command == "plan":
            lines, code = plan(root, today, saved)
        elif command == "quiet":
            lines, code = quiet(root, today)
        else:
            lines, code = ladder(root, today)
    except Usage as exc:
        print(f"lessons: {exc}")
        return 2
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
