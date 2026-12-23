# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""No token of config/neutrality.txt appears in tracked files outside docs/adr/.

    python3 scripts/agk/check_neutrality.py [--file PATH]

`--file PATH` (brief #2584, ADR-1052) reads that one file by the same rules, tracked or not, for the
write hook (`.claude/hooks/write_check.py`): a path outside the checkout, a missing or binary file,
a file under `docs/adr/` and the list itself pass with no output.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from common import CheckError, git, read_list, repo_root, run, utf8_output

NAME = "neutrality"
USAGE = "usage: check_neutrality.py [--file PATH]"
TOKENS = "config/neutrality.txt"
EXEMPT_PREFIX = "docs/adr/"


def relative_in(root: Path, given: str) -> str | None:
    """GIVEN (absolute, or relative to the working folder) as a path relative to ROOT, in `/` form;
    None when it lies outside ROOT."""
    try:
        return (Path.cwd() / given).resolve().relative_to(root.resolve()).as_posix()
    except (OSError, ValueError):
        return None


def file_hits(root: Path, rel: str, tokens: list[str]) -> list[str]:
    """The findings of one file: none for an exempt, missing or binary file."""
    if rel.startswith(EXEMPT_PREFIX) or rel == TOKENS:
        return []
    try:
        text = (root / rel).read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return []
    hits: list[str] = []
    for n, line in enumerate(text.splitlines(), 1):
        low = line.lower()
        for idx, token in enumerate(tokens, 1):
            if token in low:
                hits.append(f"{rel}:{n} (token #{idx} of {TOKENS})")
    return hits


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = list(sys.argv[1:] if argv is None else argv)
    if not (args == [] or (len(args) == 2 and args[0] == "--file")):
        print(USAGE, file=sys.stderr)
        return 2
    root = repo_root()
    one = None
    if args:
        one = relative_in(root, args[1])
        if one is None or not (root / one).is_file():
            return 0
    path = root / TOKENS
    if not path.is_file():
        raise CheckError(f"{TOKENS} is missing")
    tokens = [t.lower() for t in read_list(path.read_text(encoding="utf-8"))]
    hits: list[str] = []
    if tokens:
        files = [one] if one is not None else git(root, "ls-files", "-z").split("\0")
        for rel in filter(None, files):
            hits.extend(file_hits(root, rel, tokens))
    if one is not None and not hits:
        return 0
    for hit in hits:
        print(f"FAIL {NAME}: {hit}")
    if not hits:
        print(f"ok {NAME} ({len(tokens)} tokens)")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(run(NAME, main))
