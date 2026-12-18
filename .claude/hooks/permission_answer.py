#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""PermissionRequest hook: an edit inside the session's worktree needs no prompt (brief #2551,
ADR-1037).

Claude Code runs it when a tool call would prompt, with JSON on stdin (`tool_name`, `tool_input`,
`cwd`). For `Edit`, `Write`, `MultiEdit` and `NotebookEdit` it prints the `allow` decision when the
file, links and `..` resolved, is inside the git top level of `cwd`. It prints nothing, so the
prompt stands (a session in print mode is then denied), for:

- every other tool, and a file outside the worktree or in its `.git`;
- a rule file (`RULE_FILES`): the settings files and this hook's own copy. A session never changes
  what it is allowed; `plugin_hooks.py` also refuses a job these files (path class `settings`);
- any file under `.claude/hooks/`: without the plugin a job runs the guard copies of its worktree,
  so an approved edit there would weaken its own guards;
- input it cannot read, a folder that is no git tree, and any error. It never allows on an error.

It reads no setting and no role: the worktree is the limit. The project's own copy runs with
`python3 -I`, so a module written beside it is never imported. Standard library; no network.
"""

from __future__ import annotations

import json
import os
import subprocess  # nosec B404 - one fixed argument list, no shell
import sys
from pathlib import Path

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
RULE_FILES = (
    (".claude", "settings.json"),
    (".claude", "settings.local.json"),
    (".claude", "hooks", "permission_answer.py"),
)
HOOKS_FOLDER = (".claude", "hooks")
GIT_SECONDS = 4
ALLOW = {
    "hookSpecificOutput": {
        "hookEventName": "PermissionRequest",
        "decision": {"behavior": "allow"},
    }
}


def edited(payload: object) -> tuple[Path, Path] | None:
    """(the file an edit tool names, the session's folder), or None for any other call;
    `ValueError` when an edit call names no file or folder that can be read."""
    if not isinstance(payload, dict):
        raise ValueError("input")
    tool = payload.get("tool_name")
    if not (isinstance(tool, str) and tool in EDIT_TOOLS):
        return None
    given = payload.get("tool_input")
    if not isinstance(given, dict):
        raise ValueError("tool_input")
    path, cwd = given.get("file_path") or given.get("notebook_path"), payload.get("cwd")
    for value in (path, cwd):
        if not (isinstance(value, str) and value) or "\0" in value:
            raise ValueError("path")
    return Path(cwd) / path, Path(cwd)


def forms(path: Path) -> list[tuple[str, ...]]:
    """The path's parts as written and with links resolved, in lower case (Windows and macOS read
    `.CLAUDE` as `.claude`)."""
    found = (os.path.normpath(path), os.path.realpath(path))
    return [tuple(part.casefold() for part in Path(form).parts) for form in found]


def rule_file(path: Path) -> bool:
    """True for a file that holds the session's own rules."""
    return any(parts[-len(name) :] == name for parts in forms(path) for name in RULE_FILES)


def hook_file(path: Path) -> bool:
    """True for `.claude/hooks` and everything below it."""
    return any(parts[i : i + 2] == HOOKS_FOLDER for parts in forms(path) for i in range(len(parts)))


def top_level(cwd: Path) -> Path | None:
    """The git top level of `cwd`, resolved, or None."""
    out = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "rev-parse", "--show-toplevel"],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=GIT_SECONDS,
    )
    top = out.stdout.strip()
    return Path(os.path.realpath(top)) if out.returncode == 0 and top else None


def decide(payload: object) -> dict | None:
    """The `allow` output for an edit inside the worktree, or None: the prompt stands."""
    found = edited(payload)
    if found is None or rule_file(found[0]) or hook_file(found[0]):
        return None
    top = top_level(found[1])
    path = Path(os.path.realpath(found[0]))
    if top is None or path == top or not path.is_relative_to(top):
        return None
    if any(part.casefold() == ".git" for part in path.relative_to(top).parts):
        return None  # a git hook or config runs outside every guard
    return ALLOW


def answer(raw: bytes) -> int:
    try:
        found = decide(json.loads(raw.decode("utf-8")))
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError):
        return 0  # never an allow on an error: the prompt stands
    if found:
        print(json.dumps(found))
    return 0


if __name__ == "__main__":
    sys.exit(answer(sys.stdin.buffer.read()))
