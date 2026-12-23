#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""Write hook: check a file the moment a session writes it (brief #2584, ADR-1052, REQ-007).

Registered on `PostToolUse` for `Edit|Write|MultiEdit|NotebookEdit`. It reads the written path from
the hook's input, `tool_input.file_path`, or `tool_input.notebook_path` for a notebook (verify: the
field names of the hook input), and runs the one-file mode (`--file PATH`) of each check in
`ONE_FILE`, with this Python, from the kit's own `scripts/agk/` beside this folder, in the checkout.
A finding goes back to the session as `hookSpecificOutput.additionalContext` with exit code 0
(verify: the PostToolUse feedback form), naming the check, the file and its path class, never a
value. The whole-tree checks stay at stop, prepush and CI, unchanged.

`[flow] write_check` is `"on"` (the default) or `"off"`; a refused value is named on standard error
and works as `"on"` (`config.write_check_mode`). A path outside the checkout, a deleted file, a
binary file, a file under the neutrality list's exempt prefix and the list itself are skipped with
no output. The hook never blocks a tool call (it always exits 0), runs each check under
`CHECK_TIMEOUT_SECONDS` so the two stay within the hook's 10 seconds, reads no network and keeps no
cache: two writes to one file run twice.

`WHOLE_TREE` names each check of `governance_map.ALWAYS` that reads more than one file, and why; a
kit test fails when a check of `ALWAYS` is in neither map, so a new per-file check gets its one-file
mode here (answer 6).
"""

from __future__ import annotations

import json
import os
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
SCRIPTS = KIT / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))

CHECK_TIMEOUT_SECONDS = 4

# The checks of `governance_map.ALWAYS` that read one file at a time, and their command.
ONE_FILE: dict[str, tuple[str, ...]] = {
    "neutrality": ("scripts/agk/check_neutrality.py", "--file"),
    "licence-notice": ("scripts/agk/check_licence_notice.py", "--file"),
}

# The rest of `ALWAYS`: each reads more than the file just written.
WHOLE_TREE: dict[str, str] = {
    "protected-changes": "reads the branch's diff and the pull request body",
    "build-state": "reads the branch's diff against its base",
    "pr-mode": "reads the pull request body and agk.toml",
    "final-clearance": "reads the verdicts and the commits of the pull request",
}

FILE_FIELDS = ("file_path", "notebook_path")


def written_path(payload: dict) -> str | None:
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return None
    for field in FILE_FIELDS:
        value = tool_input.get(field)
        if isinstance(value, str) and value:
            return value
    return None


def relative_in(root: Path, given: str) -> str | None:
    try:
        return (root / given).resolve().relative_to(root.resolve()).as_posix()
    except (OSError, ValueError):
        return None


def mode(root: Path) -> str:
    """`on` or `off`; anything wrong works as `on`, and a refusal is named on standard error."""
    try:
        import config

        return config.write_check_mode(root)
    except ImportError:
        return "on"
    except Exception as err:  # noqa: BLE001 - a broken config must never stop the hook
        print(f"write check: {err}; working as on", file=sys.stderr)
        return "on"


def skipped(root: Path, rel: str) -> bool:
    """True for a file the checks never read at a write: exempt, the list itself, or not text."""
    import check_neutrality

    if rel.startswith(check_neutrality.EXEMPT_PREFIX) or rel == check_neutrality.TOKENS:
        return True
    try:
        data = (root / rel).read_bytes()
        data.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return True
    return b"\0" in data


def path_class(root: Path, rel: str) -> str:
    try:
        import check_licence_notice

        return check_licence_notice.path_class(root, rel)
    except Exception:  # noqa: BLE001 - the class is a label; fall back to the top folder
        return rel.split("/", 1)[0] + "/" if "/" in rel else rel


def findings(root: Path, rel: str) -> list[str]:
    """One paragraph per red check: its name, the file, its path class and the check's lines."""
    found: list[str] = []
    for name, command in ONE_FILE.items():
        try:
            proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
                [sys.executable, str(KIT / command[0]), *command[1:], rel],
                cwd=root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=CHECK_TIMEOUT_SECONDS,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if proc.returncode != 1:
            continue
        lines = [ln for ln in proc.stdout.splitlines() if ln.startswith("FAIL ")]
        head = f"write check: `{name}` is red for {rel} (path class {path_class(root, rel)})"
        found.append("\n".join([head, *lines]))
    return found


def run(payload: dict) -> str | None:
    """The feedback for this write, or None."""
    given = written_path(payload)
    if given is None:
        return None
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd())
    rel = relative_in(root, given)
    if rel is None or not (root / rel).is_file() or skipped(root, rel):
        return None
    if mode(root) == "off":
        return None
    found = findings(root, rel)
    if not found:
        return None
    return "\n\n".join([*found, "Fix it now; the whole-tree checks run again at stop and push."])


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        text = run(payload) if isinstance(payload, dict) else None
    except Exception:  # noqa: BLE001 - the hook never blocks a tool call
        return 0
    if text:
        out = {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}
        print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
