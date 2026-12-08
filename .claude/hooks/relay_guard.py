#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The shared relay guard (SPEC-0059 rule 11, amendment 299; brief #2354, ADR-0972).

A PreToolUse hook that `.claude/settings.json` runs for `Bash` and `PowerShell` in every session
(and `plugin_hooks.py` for a clean project). Every session posts with the same login, so the
readers of the relayed owner form (`reviewers.chat_yes`, `merge_cleared.py`'s `Owner lift:`,
`check_amendments.py`, `steward_daily.py`) cannot tell the steward's post from another session's.
This hook keeps the form to the steward's own scripts, which build the body inside the script:

(a) in every session, a comment post whose body is the relayed form (`reviewers.relayed_form`:
    the last line `Who: ProductOwner`, or a first line opening `Owner lift:`) is refused: a
    `gh api` call on an issue comment, pull request comment or review endpoint (`-f`/`-F` body,
    `-F body=@<file>`, `--input <file>`), `gh issue comment`, `gh pr comment`, `gh pr review`,
    and a `curl` with data to such an endpoint, also inside `bash -c`, `sh -c` or `eval`;
(b) when the hook input's `agent_type` names `builder`, `conductor`, `shadow`, `architect`,
    `architect-review` or `reviewer` in any spelling (`agk:conductor`), a run of
    `steward_owner.py relay` or `approve` is refused. A main session (no `agent_type`, as the
    scheduled steward runs) and `steward` pass (Q-1208a-1).

The denial names the rule and the class `relayed owner form`, never the body. It fails closed: a
body on stdin, built by the shell, or in a file it cannot read, a command it cannot take apart, or
hook input it cannot read, denies (`cannot-judge`). Standard library and `reviewers.py`; no network.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import sys
from pathlib import Path

RULE = "SPEC-0059 rule 11 (amendment 299)"
REFUSED = (
    f"relay guard: refused (relayed owner form): {RULE} lets only the steward's own scripts post "
    "a comment that closes `Who: ProductOwner` or opens `Owner lift:` (path class .claude/)"
)
CANNOT = (
    "relay guard: cannot-judge (relayed owner form): a comment body on stdin, built by the shell "
    "or in a file that cannot be read; write it to a file and post it with -F body=@<file>"
)
ROLE_REFUSED = (
    f"relay guard: refused (relayed owner form): {RULE} runs the steward's relay and approve only "
    "in the steward's session or a main session (setting: agent_type)"
)
ROLES = {"builder", "conductor", "shadow", "architect", "architect-review", "reviewer"}
TOOLS = {"bash", "powershell"}
OPERATORS = {";", "&", "&&", "|", "||", "(", ")", "<", ">", "<<", ">>", ">&", "<&", ";;"}
SHELLS = {"bash", "sh", "zsh", "dash", "pwsh", "powershell"}
ENDPOINT = re.compile(r"repos/[^/\s]+/[^/\s]+/(?:issues|pulls)/\S*(?:comments|reviews)")
RELAY_RUN = re.compile(r"steward_owner\.py['\"]?\s+['\"]?(?:relay|approve)\b")
EXPANDED = re.compile(r"\$(?:[({A-Za-z_]|$)|`")
MENTIONS = re.compile(r"\b(?:gh|curl)\b")
GH_FIELDS = {"-f": False, "--raw-field": False, "-F": True, "--field": True}
GH_BODY = {"-b": False, "--body": False, "-F": True, "--body-file": True}
CURL_DATA = {"-d", "--data", "--data-ascii", "--data-binary", "--data-raw", "--json"}
LIMIT = 1 << 20


class Unreadable(ValueError):
    """A body or command the hook cannot read: it denies (`cannot-judge`)."""


def words_of(command: str) -> list[str]:
    """COMMAND split as the shell splits it, operators as their own words; `Unreadable` else."""
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    try:
        return list(lexer)
    except ValueError:
        raise Unreadable("command") from None


def name(word: str) -> str:
    return word.replace("\\", "/").rsplit("/", 1)[-1].casefold().removesuffix(".exe")


def segments(words: list[str]) -> list[list[str]]:
    found, part = [], []
    for word in words:
        if word in OPERATORS:
            found.append(part)
            part = []
        else:
            part.append(word)
    return [*found, part]


def literal(value: str) -> str:
    if EXPANDED.search(value):
        raise Unreadable("expansion")
    return value


def from_file(path: str, cwd: Path) -> str:
    if path in ("", "-") or EXPANDED.search(path):
        raise Unreadable("stdin")
    target = Path(path).expanduser()
    target = target if target.is_absolute() else cwd / target
    try:
        if target.stat().st_size > LIMIT:
            raise Unreadable("size")
        return target.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        raise Unreadable("file") from None


def json_body(text: str) -> str:
    try:
        data = json.loads(text)
    except ValueError:
        raise Unreadable("json") from None
    return str(data.get("body") or "") if isinstance(data, dict) else ""


def options(args: list[str], wanted) -> list[tuple[str, str]]:
    """(flag, value) of each WANTED option, `--flag=value` and `-fvalue` taken apart; any other
    word is skipped alone, so a flag without a value (`--comment`) never takes the next one."""
    found, i = [], 0
    while i < len(args):
        word = args[i]
        flag, sep, value = word.partition("=") if word.startswith("--") else (word, "", "")
        if sep and flag in wanted:
            found.append((flag, value))
        elif word in wanted and i + 1 < len(args):
            found.append((word, args[i + 1]))
            i += 1
        elif len(word) > 2 and not word.startswith("--") and word[:2] in wanted:
            found.append((word[:2], word[2:]))
        i += 1
    return found


def gh_api_bodies(args: list[str], cwd: Path) -> list[str]:
    endpoint = [a for a in args if ENDPOINT.search(a)]
    graphql = "graphql" in args
    if not endpoint and not graphql:
        return []
    bodies = []
    for flag, value in options(args, {*GH_FIELDS, "--input"}):
        if flag in GH_FIELDS:
            key, _, text = value.partition("=")
            if key != "body" and not graphql:
                continue
            reads = GH_FIELDS[flag] and text.startswith("@")
            bodies.append(from_file(text[1:], cwd) if reads else literal(text))
        elif flag == "--input":
            bodies.append(json_body(from_file(value, cwd)))
    if graphql:  # a mutation's strings escape their newlines: any marker in it is the form
        text = "\n".join(bodies)
        markers = "Who: ProductOwner" in text or "Owner lift:" in text
        return ["Owner lift:"] if "mutation" in text and markers else []
    return bodies


def gh_porcelain_bodies(args: list[str], cwd: Path) -> list[str]:
    bodies = []
    for flag, value in options(args, GH_BODY):
        if flag in GH_BODY:
            bodies.append(from_file(value, cwd) if GH_BODY[flag] else literal(value))
    return bodies


def curl_bodies(args: list[str], cwd: Path) -> list[str]:
    if not any(ENDPOINT.search(a) for a in args):
        return []
    bodies = []
    for flag, value in options(args, CURL_DATA):
        if flag in CURL_DATA:
            reads = flag != "--data-raw" and value.startswith("@")
            bodies.append(json_body(from_file(value[1:], cwd) if reads else literal(value)))
    return bodies


def bodies_of(command: str, cwd: Path, depth: int = 0) -> list[str]:
    """The comment bodies COMMAND posts; `Unreadable` when one cannot be read."""
    try:
        words = words_of(command)
    except Unreadable:
        if MENTIONS.search(command):
            raise
        return []
    found = []
    for part in segments(words):
        for i, word in enumerate(part):
            rest, tool = part[i + 1 :], name(word)
            if tool == "gh" and rest[:1] == ["api"]:
                found += gh_api_bodies(rest[1:], cwd)
            elif tool == "gh" and rest[:2] in (
                ["issue", "comment"],
                ["pr", "comment"],
                ["pr", "review"],
            ):
                found += gh_porcelain_bodies(rest[2:], cwd)
            elif tool == "curl":
                found += curl_bodies(rest, cwd)
            elif depth < 3 and tool in SHELLS and len(rest) > 1 and re.fullmatch(r"-\w*c", rest[0]):
                found += bodies_of(rest[1], cwd, depth + 1)
            elif depth < 3 and tool == "eval" and rest:
                found += bodies_of(" ".join(rest), cwd, depth + 1)
    return found


def relayed(text: str) -> bool:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "agk"))
    from reviewers import relayed_form  # read only for a comment post: it imports the kit

    return relayed_form(text)


def decide(payload: dict) -> str | None:
    """The denial, or None to allow."""
    if str(payload.get("tool_name") or "").casefold() not in TOOLS:
        return None
    data = payload.get("tool_input")
    command = data.get("command") if isinstance(data, dict) else None
    if not isinstance(command, str):
        return None
    agent = str(payload.get("agent_type") or "").rsplit(":", 1)[-1].casefold()
    if agent in ROLES and RELAY_RUN.search(command):
        return ROLE_REFUSED
    cwd = Path(str(payload.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or "."))
    try:
        bodies = bodies_of(command, cwd)
        return REFUSED if any(relayed(text) for text in bodies) else None
    except Unreadable:
        return CANNOT
    except Exception:  # noqa: BLE001 - a body the shared reader cannot judge fails closed
        return CANNOT


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        reason = decide(payload) if isinstance(payload, dict) else CANNOT
    except (ValueError, UnicodeDecodeError):
        reason = CANNOT
    if reason:
        out = {"hookEventName": "PreToolUse", "permissionDecision": "deny"}
        print(json.dumps({"hookSpecificOutput": {**out, "permissionDecisionReason": reason}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
