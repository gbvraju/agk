# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The files that conflict most on a repository's session branches (brief #2637, ADR-1073).

Usage: python3 scripts/agk/conflict_files.py [--days N] [--prefix P]

Standard library and git only; it reads and writes nothing else. It replays every merge commit made
in the last N days (30 by default) that a session branch reaches (the local and `origin` branches
whose name starts with P, `claude/` by default) with `git merge-tree --write-tree` on the commit's
first two parents, and prints

    conflict_files: <m> merges in <N> days, <c> conflicted, <u> unknown
    <count> <path> unioned: yes|no shared index: yes|no

one line per conflicting file, most first, then by path. `unioned` is the file's `merge` attribute
as `git check-attr` reads it now (`union`); `shared index` is whether `[flow] shared_indexes`
(SPEC-0050 rule 3) lists it. A replay that fails is counted as unknown, with one line
`<u> unknown (the replay failed)`, never dropped. With no such merge it prints `no merges in N
days`. A project reads its own list here before it chooses a union line.

Exit: 0 printed, 1 refused (`[flow] shared_indexes` invalid, or git cannot list them), 2 usage.
"""

from __future__ import annotations

import subprocess  # nosec B404 - git only, fixed argument lists
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from common import CheckError, repo_root, run, utf8_output
from session_plan import shared_indexes

NAME = "conflict_files"
USAGE = "usage: conflict_files.py [--days N] [--prefix P]"
DAYS = 30
PREFIX = "claude/"


def git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8",
        errors="backslashreplace", check=False,  # `-z` names come as raw bytes
    )


def merges(root: Path, days: int, prefix: str) -> list[list[str]] | None:
    """[commit, first parent, second parent, ...] of each merge commit of the last DAYS days that a
    branch starting PREFIX reaches, or None when git cannot list them."""
    refs = git(
        root, "for-each-ref", "--format=%(refname)",
        f"refs/heads/{prefix}", f"refs/remotes/origin/{prefix}",
    )
    if refs.returncode != 0:
        return None
    names = [r for r in refs.stdout.split() if r]
    if not names:
        return []
    out = git(root, "rev-list", "--merges", "--parents", f"--since={days} days ago", *names)
    if out.returncode != 0:
        return None
    return [line.split() for line in out.stdout.splitlines() if len(line.split()) >= 3]


def replay(root: Path, first: str, second: str) -> list[str] | None:
    """The conflicting files of the merge of FIRST and SECOND ([] when clean), or None when the
    replay fails. `-z` keeps git from quoting a name."""
    out = git(
        root, "merge-tree", "--write-tree", "--name-only", "--no-messages", "-z", first, second
    )
    if out.returncode not in (0, 1) or not out.stdout:
        return None
    return [] if out.returncode == 0 else [p for p in out.stdout.split("\0")[1:] if p]


def unioned(root: Path, paths: list[str]) -> set[str]:
    """The PATHS whose `merge` attribute is `union`."""
    if not paths:
        return set()
    fields = git(root, "check-attr", "-z", "merge", "--", *paths).stdout.split("\0")
    pairs = zip(fields[::3], fields[2::3], strict=False)  # path, attribute, value, ..., empty
    return {path for path, value in pairs if value == "union"}


def render(
    days: int, total: int, conflicted: int, unknown: int, counts: Counter, union: set, shared: set
) -> str:
    lines = [f"{NAME}: {total} merges in {days} days, {conflicted} conflicted, {unknown} unknown"]
    for path, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        u = "yes" if path in union else "no"
        s = "yes" if path in shared else "no"
        lines.append(f"{n} {path} unioned: {u} shared index: {s}")
    if unknown:
        lines.append(f"{unknown} unknown (the replay failed)")
    return "\n".join(lines) + "\n"


def parse_args(args: list[str]) -> dict | None:
    options: dict = {"days": DAYS, "prefix": PREFIX}
    i = 0
    while i < len(args):
        arg = args[i]
        if arg not in ("--days", "--prefix") or i + 1 >= len(args):
            return None
        value = args[i + 1]
        if arg == "--days":
            if not value.isdigit() or int(value) < 1:
                return None
            options["days"] = int(value)
        elif value.strip():
            options["prefix"] = value
        else:
            return None
        i += 2
    return options


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    options = parse_args(list(sys.argv[1:] if argv is None else argv))
    if options is None:
        print(USAGE, file=sys.stderr)
        return 2
    root = repo_root()
    try:
        shared = set(shared_indexes(root))
    except CheckError as err:
        print(f"{NAME}: {err}", file=sys.stderr)
        return 1
    found = merges(root, options["days"], options["prefix"])
    if found is None:
        print(f"{NAME}: git cannot list the merges", file=sys.stderr)
        return 1
    if not found:
        print(f"no merges in {options['days']} days")
        return 0
    counts: Counter = Counter()
    unknown = conflicted = 0
    for row in found:
        files = replay(root, row[1], row[2])
        if files is None:
            unknown += 1
        elif files:
            conflicted += 1
            counts.update(set(files))
    union = unioned(root, sorted(counts))
    sys.stdout.write(
        render(options["days"], len(found), conflicted, unknown, counts, union, shared)
    )
    return 0


if __name__ == "__main__":
    sys.exit(run(NAME, main))
