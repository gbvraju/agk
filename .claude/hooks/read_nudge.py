#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The large-read nudge (brief #2326 build (b), ADR-0962, amendment 296; REQ-052).

A PreToolUse hook, registered after `data_guard.py` in `.claude/settings.json` and run by
`plugin_hooks.py` in a clean project. Only with `[models] reader = { nudge = true }` in
`agk.toml`, only in a `build`, `small` or `mechanical` session (`AGK_KIND`), and only for a `Read`
with no `offset` and no `limit`, or a Bash or PowerShell command that prints a file whole (the
forms `usage.py --reads` counts), of a file of more than `reader.lines` lines (default 350), it
adds one line of context:

    large read (<n> lines): ask the reader agent, or read only the lines you will change

It never denies and never allows past a prompt, so no check, read or review is removed
(SPEC-0045 rule 1); the data guard judges every read first. It fails open: input, a setting or a
file it cannot read adds nothing. Standard library; no network.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tomllib
from pathlib import Path

KINDS = {"build", "small", "mechanical"}
LINES = 350  # the default mark, the measure of `usage.py --reads`
LINES_RANGE = range(100, 20001)
LINE = "large read ({n} lines): ask the reader agent, or read only the lines you will change"
PRINTERS = {"cat", "type", "get-content", "gc", "head", "tail"}  # usage.PRINTERS
COUNTED = {  # usage.PART_OPTIONS: a count makes the print partial
    "head": re.compile(r"-\d+|-[nc]\S*|--(?:lines|bytes)\S*"),
    "tail": re.compile(r"-\d+|-[nc]\S*|--(?:lines|bytes)\S*"),
    "get-content": re.compile(r"-(?:totalcount|head|tail|first|last)\b\S*", re.I),
    "gc": re.compile(r"-(?:totalcount|head|tail|first|last)\b\S*", re.I),
}


def setting(root: Path) -> int | None:
    """The mark in lines when the nudge is on, else None (off, absent or not readable)."""
    try:
        models = tomllib.loads((root / "agk.toml").read_text(encoding="utf-8")).get("models", {})
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    reader = models.get("reader") if isinstance(models, dict) else None
    if not isinstance(reader, dict) or set(reader) - {"nudge", "lines"}:
        return None
    lines = reader.get("lines", LINES)
    if reader.get("nudge") is not True or type(lines) is not int or lines not in LINES_RANGE:
        return None
    return lines


def printed_files(command: object) -> list[str]:
    """The files a command prints whole: a printer with no count, and no pipe, redirect or
    here-document anywhere in the command (`usage.whole_print`)."""
    if not isinstance(command, str) or any(c in command for c in "|<>`"):
        return []
    found = []
    for part in re.split(r"&&|\|\||;|\n", command):
        words = part.split()
        printer = words[0].lower() if words else ""
        if len(words) < 2 or printer not in PRINTERS:
            continue
        counted = COUNTED.get(printer)
        if counted is not None and any(counted.fullmatch(w) for w in words[1:]):
            continue
        found += [w.strip("'\"") for w in words[1:] if not w.startswith("-")]
    return found


def targets(payload: dict) -> list[str]:
    tool, args = payload.get("tool_name"), payload.get("tool_input")
    if not isinstance(args, dict):
        return []
    if tool == "Read":
        path = args.get("file_path")
        whole = "offset" not in args and "limit" not in args
        return [path] if whole and isinstance(path, str) else []
    if tool in ("Bash", "PowerShell"):
        return printed_files(args.get("command"))
    return []


def line_count(path: Path) -> int:
    with path.open("rb") as handle:
        return sum(1 for _ in handle)


def nudge(payload: object, root: Path, kind: str | None) -> str | None:
    """The one line of context for this call, or None."""
    if kind not in KINDS or not isinstance(payload, dict):
        return None
    mark = setting(root)
    if mark is None:
        return None
    base = Path(str(payload.get("cwd") or root))
    for name in targets(payload):
        path = Path(name) if Path(name).is_absolute() else base / name
        try:
            n = line_count(path) if path.is_file() else 0
        except OSError:
            continue
        if n > mark:
            return LINE.format(n=n)
    return None


def output(line: str) -> str:
    out = {"hookEventName": "PreToolUse", "additionalContext": line}
    return json.dumps({"hookSpecificOutput": out})


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or ".")
        line = nudge(payload, root, os.environ.get("AGK_KIND"))
    except Exception:  # noqa: BLE001 - fails open: anything it cannot read adds nothing
        return 0
    if line:
        print(output(line))
    return 0


if __name__ == "__main__":
    sys.exit(main())
