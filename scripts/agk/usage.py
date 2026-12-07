# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""Print the token figure of the running session, split by kind, or why there is none.

SPEC-0045 rule 8 (brief #798 build (a)), as ADR-0835 (brief #2020) changes it. It reads the running
session's own transcript file, found by the runtime's session id variable under the runtime's home
folder (verify: `CLAUDE_CODE_SESSION_ID` and `<CLAUDE_CONFIG_DIR or
~/.claude>/projects/*/<id>.jsonl` are read from this cloud runtime, not from its documentation,
Q-798-5), or each file a `--transcript FILE` names, and with `--helpers` each one's own sub-agent
transcripts beside it, `<folder>/<id>/subagents/*.jsonl` (measured in this runtime, Q-CM-1). A
sub-agent sees its parent's session id (measured), so a session passes `--helpers` only when it is
the top-level session; without it no sibling's tokens enter its line. It sums, over the entries
with a distinct message id across all of them, the four token counts of each entry's usage record
(input, cache creation input, cache read input and output) and any other whole `*_tokens` count
whose key names no cache (so a flattened cache-creation count is never counted twice), named
`other`. Of an entry it reads only its message id, its timestamp and those counts, and prints
no text of the transcript. Its one line is `Usage: <n> tokens (input <a>, cache write <b>, cache
read <c>, output <d>[, other <e>])`, `<n>` the sum, or `Usage: not shown (<class>)`, the class one
of `no-session-id`, `no-transcript`, `unreadable` or `no-usage-record`, never a path, an id, 0 or an
estimate. `--since <UTC time>` (`YYYY-MM-DDTHH:MM:SSZ`) keeps only the messages first written at or
after that time (Q-798-7). Read-only: it writes no file, posts nothing and makes no network call.
`--reads` (brief #2326 build (a), ADR-0962) prints instead one line, `Reads: <n> large of <m>;
carried <t> tokens (<p>% of usage)`: `<m>` the file reads of the same span (a `Read` call, or a
Bash or PowerShell command that prints a file whole: `cat`, `type`, `Get-Content`, `gc`, `head` or
`tail` with no count, no pipe and no redirect), `<n>` those with no `offset` and no `limit` whose
result is over `LARGE_LINES` lines, `<t>` each large read's result tokens (characters / 4) times
the assistant turns after it in its own transcript (a helper's reads in the helper's file), `<p>`
`<t>` over the cache reads of the same span; or `Reads: not shown (<class>)` as above, never 0.
Of a tool call it reads only its name, its id, its `offset`, `limit` and `command` inputs and the
size of its result, and prints no text of either.
Usage: python3 scripts/agk/usage.py [--transcript FILE ...] [--since TIME] [--helpers] [--reads]
"""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from common import utf8_output

USAGE = (
    "usage: usage.py [--transcript FILE ...] [--since YYYY-MM-DDTHH:MM:SSZ] [--helpers] [--reads]"
)
NOT_SHOWN = "Usage: not shown"
READS_NOT_SHOWN = "Reads: not shown"
LARGE_LINES = 350  # a fixed measure, so figures from every project compare (brief #2326 answer 6)
PRINTERS = {"cat", "type", "get-content", "gc", "head", "tail"}
# the options that print part of a file, each only for its own printers (fix list on #2341)
PART_OPTIONS = {
    "head": re.compile(r"-\d+|-[nc]\S*|--(?:lines|bytes)\S*"),
    "tail": re.compile(r"-\d+|-[nc]\S*|--(?:lines|bytes)\S*"),
    "get-content": re.compile(r"-(?:totalcount|head|tail|first|last)\b\S*", re.I),
    "gc": re.compile(r"-(?:totalcount|head|tail|first|last)\b\S*", re.I),
}
NAMES = ("input", "cache write", "cache read", "output")
COUNTS = (
    "input_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
    "output_tokens",
)
SESSION_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}")
SINCE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")


def stamp(value: object) -> datetime | None:
    """An entry's timestamp as a UTC time, or None when it cannot be read."""
    if not isinstance(value, str):
        return None
    try:
        when = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return when.astimezone(UTC) if when.tzinfo else None


def session_transcript(env: dict) -> tuple[Path | None, str]:
    """The running session's own transcript, by the runtime's variables (verify, Q-798-5), or the
    class of `not shown` when there is none."""
    session = env.get("CLAUDE_CODE_SESSION_ID", "")
    if not SESSION_ID.fullmatch(session):
        return None, "no-session-id"
    home = Path(env["CLAUDE_CONFIG_DIR"]) if env.get("CLAUDE_CONFIG_DIR") else None
    if home is None:
        if not env.get("HOME"):
            return None, "no-transcript"
        home = Path(env["HOME"]) / ".claude"
    try:
        found = sorted((home / "projects").glob(f"*/{session}.jsonl"))
    except OSError:
        return None, "unreadable"
    return (found[0], "") if found else (None, "no-transcript")


def with_helpers(path: Path) -> list[Path]:
    """The file and its sub-agents' transcripts, `<folder>/<stem>/subagents/*.jsonl` (Q-CM-1)."""
    try:
        return [path, *sorted((path.parent / path.stem / "subagents").glob("*.jsonl"))]
    except OSError:
        return [path]


def record_of(line: str) -> tuple[str, datetime | None, list[int]] | None:
    """(message id, timestamp, [input, cache write, cache read, output, other]) of one line; None
    without a usage record."""
    try:
        entry = json.loads(line)
    except ValueError:
        return None
    message = entry.get("message") if isinstance(entry, dict) else None
    used = message.get("usage") if isinstance(message, dict) else None
    mid = message.get("id") if isinstance(message, dict) else None
    if not isinstance(used, dict) or not isinstance(mid, str) or not mid:
        return None
    counts = [used.get(k, 0) for k in COUNTS]
    if not all(type(c) is int and c >= 0 for c in counts) or not any(k in used for k in COUNTS):
        return None
    other = sum(
        v
        for k, v in used.items()
        if k not in COUNTS
        and isinstance(k, str)
        and k.endswith("_tokens")
        and "cache" not in k
        and type(v) is int
        and v >= 0
    )
    return mid, stamp(entry.get("timestamp")), [*counts, other]


def figures(paths: list[Path], since: datetime | None) -> tuple[list[int] | None, str]:
    """The five sums over distinct message ids across the files, each counted at its first entry,
    or None and the class of `not shown`."""
    seen: set[str] = set()
    sums: list[int] | None = None
    for path in paths:
        if not path.exists():
            return None, "no-transcript"
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None, "unreadable"
        for line in text.splitlines():
            record = record_of(line)
            if record is None or record[0] in seen:
                continue
            mid, when, counts = record
            seen.add(mid)
            if since is not None and (when is None or when < since):
                continue
            sums = [a + b for a, b in zip(sums or [0] * 5, counts, strict=True)]
    return (sums, "") if sums is not None else (None, "no-usage-record")


def line_of(sums: list[int] | None, reason: str) -> str:
    """The one printed line of ADR-0835."""
    if sums is None:
        return f"{NOT_SHOWN} ({reason})"
    kinds = [f"{name} {n}" for name, n in zip(NAMES, sums, strict=False)]
    kinds += [f"other {sums[4]}"] if sums[4] else []
    return f"Usage: {sum(sums)} tokens ({', '.join(kinds)})"


def total(path: Path, since: datetime | None) -> int | None:
    """The sum of one file; None for no figure."""
    sums, _ = figures([path], since)
    return None if sums is None else sum(sums)


def whole_print(command: object) -> bool:
    """A command that prints a file whole: a printer with a file and no count, with no pipe, no
    redirect and no here-document anywhere in the command (brief #2326 answer 1)."""
    if not isinstance(command, str) or any(c in command for c in "|<>`"):
        return False
    for part in re.split(r"&&|\|\||;|\n", command):
        words = part.split()
        printer = words[0].lower() if words else ""
        if len(words) >= 2 and printer in PRINTERS:
            counted = PART_OPTIONS.get(printer)
            if counted is None or not any(counted.fullmatch(w) for w in words[1:]):
                return True
    return False


def is_file_read(name: object, args: object) -> tuple[bool, bool]:
    """(a file read, a whole one) of one tool call."""
    args = args if isinstance(args, dict) else {}
    if name == "Read":
        return True, "offset" not in args and "limit" not in args
    if name in ("Bash", "PowerShell") and whole_print(args.get("command")):
        return True, True
    return False, False


def result_text(content: object) -> str | None:
    """The text of a tool result; None for one with no text (an image)."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        blocks = [b for b in content if isinstance(b, dict) and b.get("type") == "text"]
        texts: list[str] = [b["text"] for b in blocks if isinstance(b.get("text"), str)]
        return "\n".join(texts) if texts else None
    return None


def blocks_of(line: str) -> tuple[dict, list] | None:
    try:
        entry = json.loads(line)
    except ValueError:
        return None
    message = entry.get("message") if isinstance(entry, dict) else None
    if not isinstance(message, dict):
        return None
    content = message.get("content")
    return entry, [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []


def file_reads(text: str, since: datetime | None) -> tuple[int, int, int]:
    """(file reads, large ones, carried tokens) of one transcript: each large read's tokens times
    the distinct assistant turns after its result in this file."""
    calls: dict[str, bool] = {}
    turns: set[str] = set()
    held: list[tuple[int, int]] = []  # (tokens, turns seen at its result)
    total = large = 0
    for line in text.splitlines():
        found = blocks_of(line)
        if found is None:
            continue
        entry, blocks = found
        when = stamp(entry.get("timestamp"))
        if since is not None and (when is None or when < since):
            continue
        message = entry["message"]
        if message.get("role") == "assistant" or entry.get("type") == "assistant":
            if isinstance(message.get("id"), str) and message["id"]:
                turns.add(message["id"])
        for block in blocks:
            if block.get("type") == "tool_use" and isinstance(block.get("id"), str):
                read, whole = is_file_read(block.get("name"), block.get("input"))
                if read:
                    calls[block["id"]] = whole
            elif block.get("type") == "tool_result" and block.get("tool_use_id") in calls:
                whole = calls.pop(block["tool_use_id"])
                body = result_text(block.get("content"))
                if body is None:
                    continue
                total += 1
                if whole and len(body.splitlines()) > LARGE_LINES:
                    large += 1
                    held.append((len(body) // 4, len(turns)))
    carried = sum(tokens * (len(turns) - seen) for tokens, seen in held)
    return total, large, carried


def reads_line(files: list[Path], since: datetime | None) -> str:
    """The `Reads:` line of brief #2326 answer 1 over the files, each its own span."""
    sums, reason = figures(files, since)
    if sums is None:
        return f"{READS_NOT_SHOWN} ({reason})"
    total = large = carried = 0
    for path in files:
        try:
            got = file_reads(path.read_text(encoding="utf-8"), since)
        except (OSError, UnicodeDecodeError):
            return f"{READS_NOT_SHOWN} (unreadable)"
        total, large, carried = total + got[0], large + got[1], carried + got[2]
    if not sums[2]:
        share = "no cache reads"
    else:
        tenths = (carried * 1000 + sums[2] // 2) // sums[2]
        share = f"{tenths // 10}.{tenths % 10}% of usage"
    return f"Reads: {large} large of {total}; carried {carried} tokens ({share})"


def parse(argv: list[str]) -> dict | None:
    options: dict = {"transcript": [], "since": None, "helpers": False, "reads": False}
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in ("--helpers", "--reads"):
            options[arg[2:]] = True
            i += 1
            continue
        if arg not in ("--transcript", "--since") or i + 1 >= len(argv):
            return None
        value = argv[i + 1]
        if arg == "--since":
            if not SINCE.fullmatch(value) or stamp(value) is None:
                return None
            options["since"] = stamp(value)
        else:
            options["transcript"].append(Path(value))
        i += 2
    return options


def session_line(
    env: dict,
    transcripts: list[Path],
    since: datetime | None,
    helpers: bool = False,
    reads: bool = False,
) -> str:
    """The line for the named files, else for the running session's own; with `helpers`, each
    file's own sub-agents too. A sub-agent sees its parent's session id (measured, ADR-0835), so
    the sub-agent files are read only when the top-level session asks, never by default."""
    if not transcripts:
        path, reason = session_transcript(env)
        if path is None:
            return f"{READS_NOT_SHOWN} ({reason})" if reads else line_of(None, reason)
        transcripts = [path]
    files = [p for t in transcripts for p in (with_helpers(t) if helpers else [t])]
    return reads_line(files, since) if reads else line_of(*figures(files, since))


def tokens_figure(env: dict) -> str:
    """The running session's figure, with its own sub-agents, as a steward's `Ended:` note carries
    it (brief #2020 answer 5): `<n> (input <a>, ...)` or `not shown (<class>)`."""
    line = session_line(env, [], None, helpers=True)
    return line.removeprefix("Usage: ").replace(" tokens", "", 1)


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    options = parse(list(sys.argv[1:] if argv is None else argv))
    if options is None:
        print(f"{USAGE}\n(refused: an option of usage.py is missing or malformed)")
        return 2
    print(
        session_line(
            dict(os.environ),
            options["transcript"],
            options["since"],
            options["helpers"],
            options["reads"],
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
