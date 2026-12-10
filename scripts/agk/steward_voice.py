# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The steward's voice: short, well-formatted pointers (brief #1382, ADR-0582; REQ-069 AC2).

Usage: python3 scripts/agk/steward_voice.py check FILE
       python3 scripts/agk/steward_voice.py choose FILE
       python3 scripts/agk/steward_voice.py form FILE
       python3 scripts/agk/steward_voice.py confirm FILE --answers FILE
       python3 scripts/agk/steward_voice.py shortened --rules N[,N]
       python3 scripts/agk/steward_voice.py explained FILE
       python3 scripts/agk/steward_voice.py playback FILE --reply TEXT
       python3 scripts/agk/steward_voice.py offtopic --product TEXT

`check` reads a reply the steward is about to give a person and prints one line per broken rule
of ADR-0582, naming the rule and never the text, exit 1, or `voice: ok`, exit 0: rule 1, the
first line is an ask or an answer, not a heading or a greeting only; rule 2, at most 5 bullets,
12 lines and 100 characters a line; rule 3, more than three choices only with a "more"; rule 4,
a decision names its recommendation; rule 5, a status is three lines (done, in progress, waiting
on you); rule 8, no kit term (the planted list of SPEC-0059 rule 5); rule 10 (ADR-0952), no raw
command output, log, record row or temp-folder path, a command only in a fenced block after its
one-line why. `choose` renders a decision
(JSON: decision, options of label with an optional score, group or ruled_out, recommend,
because, and an optional sharper `ask`) as rule 4's one shape with at most three choices: it
drops what the evidence rules out and says how many, groups kinds, keeps the best three by score
with "say more for N other options", or asks the one sharper question. `form` renders up to five
inputs as one short form with each default filled in, and `confirm` plays the answers back in at
most three lines. `shortened` records one `Shortened:` marker in the steward's memory, which the
daily list counts. Rule 8 also reads the planted kit terms of the guide's `Kit terms` list
(SPEC-0062 rule 5, brief #1598, ADR-0678): a term is said with its one sentence on first use, in
the sentence that first names it, and not again once the memory holds its `Term: kit:` entry,
which `explained` records once. `playback` lets a stage go on (exit 0) only when the play-back is
three sentences or fewer and the reply is a plain yes (SPEC-0062 rules 4 and 14), else says to play
back again (exit 1); `offtopic` prints rule 10's one line. `time_problem` (brief #2445) refuses a
text that names a time more than one minute later than the clock, naming `date -u`; the steward's
note writer and its guard call it. No network but the posts of
`shortened` and `explained`, no model.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from common import repo_root, utf8_output  # noqa: E402

ADR = "ADR-0582"
MAX_BULLETS, MAX_LINES, MAX_WIDTH, MAX_CHOICES, MAX_FIELDS = 5, 12, 100, 3, 5
SEP = " · "
LETTERS = "ABCDEFGH"
BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
GREETING = re.compile(
    r"^(?:hi|hello|hey|sure|okay|ok|great|thanks|thank you|great question|good question|"
    r"certainly|of course|absolutely|happy to help)\b[\s!.,]*$",
    re.IGNORECASE,
)
LETTERED = re.compile(r"^\s*(?:[-*•]\s+)?\(?([A-H])[).:]?\s+\S")
OPTIONS = re.compile(r"Options: (.*?)(?: · |$)", re.M)
RAW_ADR = "ADR-0952"  # brief #2297 answer 2: rule 10, no raw output in a reply
FENCE = re.compile(r"^\s*```")
RAW = re.compile(
    r"^\s*(?:\$|PS [A-Za-z]:\\[^>]*>|[\w.-]+@[\w.-]+:\S*[$#])\s"  # a shell prompt
    r"|make(?:\[\d+\])?: \*\*\*|^\s*(?:FAIL|FAILED|ERROR)\b|Traceback \(most recent call last\)"
    r"|^\s*[\[{]\s*\"|^\s*\|.*\|\s*$"  # a JSON or table row of a record file
    r"|%TEMP%|\\AppData\\Local\\Temp\\|(?:^|[\s(\"'])/tmp/|\bscratchpad\b"  # a temp-folder path
)
STATUS = ("Done:", "In progress:", "Waiting on you:")
GUIDE = Path(__file__).resolve().parents[2] / "docs" / "guides" / "steward-voice.md"
TERM_LINE = re.compile(r"^- ([a-zA-Z][\w ]*?): (\S.*\.)$")
SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
YES = re.compile(
    r"(?:yes|yes please|yes,? go ahead|approved|go ahead|go ahead with it|that'?s right|"
    r"that is right|correct)[.!]?",
    re.IGNORECASE,
)
SETTING = "setting: the kit terms of docs/guides/steward-voice.md, SPEC-0062 rule 5"
# Brief #2445 (Covered-by ADR-0908): a time the steward types is read against the clock. Each form
# is bounded by non-word characters, so a time in a URL or an id is not read; a date before it,
# `YYYY-MM-DD` and `T` or a space, makes it a dated time compared as written.
CLOCK_TIME = re.compile(
    r"(?<![\w:/.-])(?:(\d{4}-\d{2}-\d{2})[T ])?([01]\d|2[0-3]):([0-5]\d)(?::([0-5]\d))?"
    r"(?:(Z)|\s(UTC)|\s([A-Z]{2,5}))(?![\w:])"
)
NOT_LOCAL = ("Z", "UTC", "GMT")
COPIED = ("Owner said (", "Asked (", "> ", "Evidence record:")  # copied lines, not typed
PLANNED = re.compile(r"\b(?:due|until|from|ends|by)\b", re.IGNORECASE)
CLOCK_SKEW, NO_DATE_AHEAD = timedelta(minutes=1), timedelta(hours=6)
CLOCK_REFUSAL = (
    "refused: a time later than the clock (setting: date -u; read the clock before writing a time)"
)


def planted_terms(guide: Path = GUIDE) -> dict[str, str]:
    """The guide's `Kit terms` list: {term: its one-sentence explanation}."""
    try:
        text = guide.read_text(encoding="utf-8")
    except OSError:
        return {}
    part = (
        text.split("\n## Kit terms\n", 1)[-1].split("\n## ", 1)[0] if "## Kit terms" in text else ""
    )
    return {m[1].lower(): m[2] for line in part.splitlines() if (m := TERM_LINE.match(line))}


def known_terms(root: Path) -> set[str]:
    """The kit terms the memory records as explained (`Term: kit: <term>: ...`)."""
    import steward

    if steward.personal_table(root) is not None:
        comments = steward.personal_entries(root)
    else:
        comments = steward.load_cache(root).get("comments", [])
    found = (re.match(r"Term: kit: ([^:\n]+):", c.get("body", "").lstrip()) for c in comments)
    return {m[1].strip().lower() for m in found if m}


def term_pattern(term: str) -> re.Pattern:
    return re.compile(rf"\b{re.escape(term)}s?\b", re.IGNORECASE)


def first_sentence(text: str, term: str) -> str:
    return next((s for s in SENTENCE.split(text) if term_pattern(term).search(s)), "")


def said(text: str, explanation: str) -> bool:
    return explanation.rstrip(".").lower() in " ".join(text.split()).lower()


def explained_terms(text: str, terms: dict[str, str], known=frozenset()) -> list[str]:
    """The planted terms TEXT names for the first time with their one sentence."""
    return [
        t
        for t, e in terms.items()
        if t not in known and term_pattern(t).search(text) and said(first_sentence(text, t), e)
    ]


def term_problems(text: str, terms: dict[str, str], known) -> tuple[list[str], str]:
    """Rule 8 for the planted terms, and TEXT with them masked for the other kit-term forms."""
    out, masked = [], text
    for term in sorted(terms, key=len, reverse=True):
        if not term_pattern(term).search(masked):
            continue
        if term in known and said(text, terms[term]):
            out.append(f"voice: rule 8: a kit term explained twice ({SETTING})")
        elif term not in known and not said(first_sentence(text, term), terms[term]):
            out.append(
                f"voice: rule 8: a kit term without its one-sentence explanation ({SETTING})"
            )
        masked = term_pattern(term).sub("it", masked)
    return sorted(set(out)), masked


def is_yes(reply: str) -> bool:
    """SPEC-0062 rule 14: an explicit approval with no condition, change or question."""
    return bool(YES.fullmatch(reply.strip()))


def sentences(text: str) -> int:
    return len([s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()])


def kit_terms() -> re.Pattern:
    from steward_owner import KIT_TERMS

    return KIT_TERMS


def choices(text: str) -> int:
    """The lettered choices on screen: the longest run A, B, C... or the parts of `Options:`."""
    seen = {m[1] for line in text.splitlines() if (m := LETTERED.match(line))}
    run = 0
    while run < len(LETTERS) and LETTERS[run] in seen:
        run += 1
    parts = max((len(m.split(" / ")) for m in OPTIONS.findall(text)), default=0)
    return max(run, parts)


def outside_blocks(text: str) -> tuple[str, bool]:
    """Rule 10: the reply without each fenced block that the line just before it explains (a
    command the person runs, with its one-line why), and whether a block has no such line."""
    kept, inside, why, bare = [], False, False, False
    lines = text.splitlines()
    for at, line in enumerate(lines):
        if FENCE.match(line):
            if not inside:
                why = at > 0 and bool(lines[at - 1].strip()) and not FENCE.match(lines[at - 1])
                bare = bare or not why
            inside = not inside
            if why:
                continue
        if not (inside and why):
            kept.append(line)
    return "\n".join(kept), bare


def typed_lines(text: str) -> list[str]:
    """Brief #2445 answer 4: the lines the steward typed, without fenced blocks and copied lines."""
    out, inside = [], False
    for line in text.splitlines():
        if FENCE.match(line):
            inside = not inside
        elif not inside and not line.lstrip().startswith(COPIED):
            out.append(line)
    return out


def named_time(found: re.Match, now: datetime, offset: int) -> datetime | None:
    """The UTC moment one match names; None for a form not read (a local zone at `+00:00`)."""
    date, hour, minute, second, _, _, zone = found.groups()
    shift = timedelta(minutes=offset) if zone else timedelta(0)
    if zone and (zone in NOT_LOCAL or not offset):
        return None
    clock = timedelta(hours=int(hour), minutes=int(minute), seconds=int(second or 0))
    if date:
        try:
            day = datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=UTC)
        except ValueError:
            return None
        return day + clock - shift
    local = now + shift
    when = local.replace(hour=0, minute=0, second=0, microsecond=0) + clock - shift
    return when - timedelta(days=1) if when - now > NO_DATE_AHEAD else when


def time_problem(text: str, now: datetime, offset: int = 0) -> str | None:
    """Brief #2445 answer 1: the refusal when TEXT names a time more than one minute later than
    NOW, naming the setting and neither the time nor the text; else None. OFFSET is the owner's
    `[flow] owner_utc_offset` in minutes: a local form (`HH:MM IST`) is read only when it is not 0.
    A dated future time is allowed after `due`, `until`, `from`, `ends` or `by` on its line."""
    for line in typed_lines(text):
        for found in CLOCK_TIME.finditer(line):
            when = named_time(found, now, offset)
            if when is None or when - now <= CLOCK_SKEW:
                continue
            if found.group(1) and PLANNED.search(line[: found.start()]):
                continue
            return CLOCK_REFUSAL
    return None


def raw_problems(text: str) -> list[str]:
    """Rule 10 (ADR-0952): no command output, log, file-format text or temp-folder path."""
    outside, bare = outside_blocks(text)
    out = []
    if any(RAW.search(line) for line in outside.splitlines() if not FENCE.match(line)):
        out.append(f"voice: rule 10: raw output or a file's text; say it plainly ({RAW_ADR})")
    if bare:
        out.append(f"voice: rule 10: a command to run without its one-line why ({RAW_ADR})")
    return out


def problems(text: str, terms: dict[str, str] | None = None, known=frozenset()) -> list[str]:
    """Each broken rule of ADR-0582 and rule 10 of ADR-0952, naming the rule, never the text."""
    plain = outside_blocks(text)[0]
    planted, masked = term_problems(plain, planted_terms() if terms is None else terms, known)
    rows = [line for line in text.splitlines() if line.strip()]
    out = []
    first = rows[0].strip() if rows else ""
    if not first or first.startswith("#") or GREETING.match(first):
        out.append(f"voice: rule 1: the first line is not an ask or an answer ({ADR})")
    if sum(1 for line in rows if BULLET.match(line)) > MAX_BULLETS:
        out.append(f"voice: rule 2: more than {MAX_BULLETS} bullets ({ADR})")
    if len(rows) > MAX_LINES:
        out.append(f"voice: rule 2: more than {MAX_LINES} lines; link the rest ({ADR})")
    if any(len(line) > MAX_WIDTH for line in rows):
        out.append(f"voice: rule 2: a line over {MAX_WIDTH} characters ({ADR})")
    many = choices(text)
    if many > MAX_CHOICES and not re.search(r"\bmore\b", text, re.IGNORECASE):
        out.append(f"voice: rule 3: more than {MAX_CHOICES} choices without a more ({ADR})")
    decision = "Decision:" in text or many >= 2
    if decision and not re.search(r"\brecommend", text, re.IGNORECASE):
        out.append(f"voice: rule 4: a decision without a recommendation ({ADR})")
    if first.startswith(STATUS[0]) and (
        len(rows) != 3 or any(not r.startswith(s) for r, s in zip(rows, STATUS, strict=False))
    ):
        out.append(f"voice: rule 5: a status is three lines: {', '.join(STATUS)} ({ADR})")
    out += planted
    from steward_owner import offer_problems  # brief #2151 answer 3 (ADR-0890)

    out += [f"voice: {x}" for x in dict.fromkeys(offer_problems(text))]
    if not planted and kit_terms().search(masked):
        out.append("voice: rule 8: a kit term (setting: the plain-words list, SPEC-0062 rule 5)")
    return out + raw_problems(text)


def shape(parts: list[str]) -> str:
    """Rule 4's one shape: one line when it fits, else one line per part."""
    line = SEP.join(parts)
    return line if len(line) <= MAX_WIDTH else "\n".join(parts)


def reply_letters(n: int) -> str:
    names = list(LETTERS[:n])
    return names[0] if n == 1 else f"{', '.join(names[:-1])} or {names[-1]}"


def choose(data: dict) -> str:
    """A decision with at most three choices on screen, one recommended (rule 3)."""
    what, because = data["decision"], data.get("because", "")
    options = list(data.get("options", []))
    kept = [o for o in options if not o.get("ruled_out")]
    dropped = len(options) - len(kept)
    note = [f"Dropped {dropped} options the evidence rules out"] if dropped else []
    head = f"Decision: {what}"
    if len(kept) > MAX_CHOICES and all(o.get("group") for o in kept):
        groups: dict[str, int] = {}
        for o in kept:
            groups[o["group"]] = groups.get(o["group"], 0) + 1
        listed = ", ".join(f"{n} {g}" for g, n in groups.items())
        return shape(
            [
                head,
                listed,
                *note,
                f"I recommend {data['recommend']} because {because}",
                "Reply with which group to open",
            ]
        )
    if len(kept) > MAX_CHOICES and data.get("ask") and not any("score" in o for o in kept):
        ask = data["ask"]
        return shape(
            [
                head,
                f"{ask['question']} ({' / '.join(ask['choices'])})",
                *note,
                f"I recommend {ask['recommend']} because {ask['because']}",
                f"Reply {' or '.join(ask['choices'])}",
            ]
        )
    more = []
    if len(kept) > MAX_CHOICES:
        ranked = sorted(kept, key=lambda o: -float(o.get("score", 0)))
        shown = ranked[:MAX_CHOICES]
        if not any(o["label"] == data["recommend"] for o in shown):
            shown[-1] = next(o for o in kept if o["label"] == data["recommend"])
        more = [f"say more for {len(kept) - len(shown)} other options"]
        kept = shown
    letter = {o["label"]: LETTERS[n] for n, o in enumerate(kept)}
    listed = " / ".join(f"{letter[o['label']]} {o['label']}" for o in kept)
    pick = data["recommend"]
    return shape(
        [
            head,
            f"Options: {listed}",
            *note,
            f"I recommend {letter.get(pick, '')} {pick} because {because}".replace("  ", " "),
            *more,
            f"Reply {reply_letters(len(kept))}",
        ]
    )


def form(fields: list[dict]) -> str:
    """Rule 7: one short form of up to five inputs, each default filled in."""
    if not fields or len(fields) > MAX_FIELDS:
        raise ValueError(f"a form holds 1 to {MAX_FIELDS} inputs; ask in two forms ({ADR} rule 7)")
    rows = [f"{len(fields)} answers needed; reply yes to accept these, or change a line:"]
    for f in fields:
        extra = (
            f" (or {' / '.join(c for c in f['choices'] if c != f['default'])})"
            if f.get("choices")
            else ""
        )
        rows.append(f"- {f['name']}: {f['default']}{extra}")
    return "\n".join(rows)


def confirm(fields: list[dict], answers: dict) -> str:
    """Rule 7: the answers played back in at most three lines."""
    pairs = [f"{f['name']}: {answers.get(f['name'], f['default'])}" for f in fields]
    rows, line = [], "Noted:"
    for pair in pairs:
        piece = f"{line} {pair}" if line == "Noted:" else f"{line}{SEP}{pair}"
        if len(piece) > MAX_WIDTH and line != "Noted:":
            rows.append(line)
            line = pair
        else:
            line = piece
    rows.append(line)
    if len(rows) > 3:
        raise ValueError(f"the play-back is over three lines ({ADR} rule 7)")
    return "\n".join(rows)


def record_explained(text: str) -> int:
    """One `Term: kit:` entry for each planted term TEXT explains for the first time."""
    import steward

    root, terms = repo_root(), planted_terms()
    fresh = explained_terms(text, terms, known_terms(root))
    try:
        for term in fresh:
            code, lines = steward.record(
                root, "Term", f"kit: {term}: {terms[term]}", steward.gh_api
            )
            print("\n".join(lines))
            if code:
                return code
    except steward.Unreadable as exc:
        print(f"error: {exc} cannot be read", file=sys.stderr)
        return 4
    if not fresh:
        print("no new kit term")
    return 0


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    parser = argparse.ArgumentParser(prog="steward_voice.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "choose", "form"):
        sub.add_parser(name).add_argument("file", type=Path)
    con = sub.add_parser("confirm")
    con.add_argument("file", type=Path)
    con.add_argument("--answers", type=Path, required=True)
    sub.add_parser("shortened").add_argument("--rules", required=True)
    sub.add_parser("explained").add_argument("file", type=Path)
    play = sub.add_parser("playback")
    play.add_argument("file", type=Path)
    play.add_argument("--reply", required=True)
    sub.add_parser("offtopic").add_argument("--product", required=True)
    opts = parser.parse_args(argv)
    try:
        if opts.command == "offtopic":
            words = " ".join(opts.product.split()).rstrip("?.")
            print(f"I can only help with what you are building here; shall we go back to {words}?")
            return 0
        if opts.command == "playback":
            text = opts.file.read_text(encoding="utf-8")
            if not text.strip() or sentences(text) > 3:
                raise ValueError("a play-back is three sentences or fewer (SPEC-0062 rule 4)")
            if is_yes(opts.reply):
                print("go on: the person said yes")
                return 0
            print("play back again: not a plain yes; take the change and play it back")
            return 1
        if opts.command == "explained":
            return record_explained(opts.file.read_text(encoding="utf-8"))
        if opts.command == "shortened":
            import steward

            if not re.fullmatch(r"\d(?:\s*,\s*\d)*", opts.rules.strip()):
                raise ValueError("--rules takes rule numbers, as 2,3")
            rules = ", ".join(r.strip() for r in opts.rules.split(",") if r.strip())
            try:
                code, lines = steward.write(
                    repo_root(), f"Shortened: steward reply (voice rules {rules})", steward.gh_api
                )
            except steward.Unreadable as exc:
                print(f"error: {exc} cannot be read", file=sys.stderr)
                return 4
            print("\n".join(lines))
            return code
        text = opts.file.read_text(encoding="utf-8")
        if opts.command == "check":
            found = problems(text, known=known_terms(repo_root()))
            print("\n".join(found) if found else "voice: ok")
            return 1 if found else 0
        data = json.loads(text)
        if opts.command == "choose":
            print(choose(data))
        elif opts.command == "form":
            print(form(data))
        else:
            print(confirm(data, json.loads(opts.answers.read_text(encoding="utf-8"))))
    except (OSError, ValueError, KeyError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
