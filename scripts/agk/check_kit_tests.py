# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""Fail when an installed check has no test in the kit repository.

Every `scripts/agk/check_*.py` in the verbatim set of `kit/manifest.json` needs at least one test
file in the folder the manifest names as `kit_tests` that imports it or runs it (names its file in
a string). The tests are not installed in projects (lean install): they run in the kit's own CI. A
mention in a docstring or a comment does not count. A repository without `kit/manifest.json` (an
installed one) has nothing to check.

Brief #483 (ADR-0276): a test never pins its own ADR's status. When a base ref resolves, every
`test_*.py` file that the pull request adds or changes is read beside every ADR under `docs/adr/`
that it adds. A test file fails when it names an added ADR outside a docstring (`ADR-NNNN`,
`adr/NNNN` or the ADR's file name in a string) and holds an assertion, or a comparison outside
one, with a status string (`Status: Proposed`, or `Proposed` alone) and no string naming
`Accepted`: the status-only `Final:` commit makes that ADR Accepted, and the test would then turn
the default branch red. ADRs already on the base and test files the pull request does not touch
are not read; without a base outside CI the rule is skipped.

Brief #773 (ADR-0359, SPEC-0055 rule 6): with a `[testing]` table and a base, a file the pull
request adds under `config/`, `kit/`, `skills/` or `.claude/` must be covered by a map entry or
named, as a whole path, by a test file; the folder counts for the selection only.

Brief #878 (ADR-0393, SPEC-0055 rule 6 as amendment 153 proposes): an `always_full` entry that is
not test infrastructure needs an adjacent `# full: <reason>` comment
(`impact.always_full_problems`).

Brief #1798 (ADR-0650, amendment 186 build (m)): the kit repository itself (`kit/agk-kit.mk`, the
file governance reads to tell the kit from a project) sets a non-empty `[testing] whole_tests`; an
absent key or table fails naming the setting, and an empty or malformed list is refused by
`impact.testing_table` naming it. A project sets its own list or none.

Brief #1878 (ADR-0777): the rules of the kit's own testing map that a quick record could miss live
here, so they run wherever governance runs, `prepush.py --quick` included, and only in the kit
(`kit/agk-kit.mk`) with a `[testing]` table. `runner_problems`: every `test_*.py` of the manifest's
`kit_tests` folder and its `_dev` sibling that runs the gate runner (an import line, or the
runner's file name in a string outside a docstring) is in the `scripts/agk/gates/*.py` entry,
and no file it names is gone; with a base and `agk.toml` unchanged only the change's own test
files are read. `stale_problems`: each test glob of every entry matches a test file. A later rule
over the kit's map is added here, with a fixture case in the `kit_tests` folder, and not only
as a `_dev` test.
"""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import impact as selection
from common import (
    CheckError,
    base_arg,
    changed_files,
    load_config,
    merge_base,
    repo_root,
    resolve_base,
    run,
    utf8_output,
)

NAME = "kit-tests"
MANIFEST = "kit/manifest.json"
CHECK_PATH = re.compile(r"scripts/agk/(check_[^/]+)\.py")
TESTS_KEY = "kit_tests"
ADR_FILE = re.compile(r"docs/adr/((\d{4})-[a-z0-9][a-z0-9-]*)\.md")
TEST_FILE = re.compile(r"(?:.*/)?test_[^/]*\.py")
PROPOSED = re.compile(r"Status:\s*Proposed\b")
BARE_PROPOSED = re.compile(r"\s*Proposed\s*")
ACCEPTED = re.compile(r"\bAccepted\b")
MAP_ROOTS = ("config/", "kit/", "skills/", ".claude/")
KIT_MAKE = "kit/agk-kit.mk"  # only the kit repository has it (governance's `Project tests` step)
NO_WHOLE = "the kit sets no whole tests (setting: testing.whole_tests)"
GATES = "scripts/agk/gates/*.py"  # brief #1878: the entry that names every runner test
RUNNER_IMPORT = re.compile(r"^\s*(import|from)\s+run_gates\b", re.MULTILINE)
RUNNER_FILE = "run_gates.py"
MISSING = (
    "{n} test files of {folder}/ that run the gate runner are missing from testing.map "
    "(setting: testing.map)"
)
GONE = "testing.map names a test file that does not exist for the gate steps (setting: testing.map)"
UNREADABLE = "a test file of {folder}/ cannot be read (path class: {folder}/)"
STALE = "{n} testing.map test names match no test file (setting: testing.map)"
GROWS = (
    "a new map entry or test goes into a file of testing.map_dir, not agk.toml "
    "(setting: testing.map_dir)"
)
CONFIG = "agk.toml"


def references(source: str, stem: str) -> bool:
    """True when the module imports `stem` or has a string naming `stem.py` outside a comparison.

    A docstring, a comment and a string inside a comparison (`name in ("check_x.py", ...)`, an
    exclusion list) do not count: they talk about the check, they do not run it.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return False
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                docstrings.add(first.value)

    def in_comparison(node: ast.AST) -> bool:
        while node in parents:
            node = parents[node]
            if isinstance(node, ast.Compare):
                return True
        return False

    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any(a.name.split(".")[-1] == stem for a in node.names):
            return True
        if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[-1] == stem:
            return True
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and node not in docstrings
            and f"{stem}.py" in node.value
            and not in_comparison(node)
        ):
            return True
    return False


def _docstrings(tree: ast.AST) -> set[ast.AST]:
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                found.add(first.value)
    return found


def _strings(node: ast.AST, skip: set[ast.AST] = frozenset()) -> list[str]:
    return [
        n.value
        for n in ast.walk(node)
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and n not in skip
    ]


def pinned_adrs(source: str, adrs: dict[str, str]) -> list[str]:
    """The numbers of the ADRs in `adrs` (number -> file stem) that this test pins to Proposed.

    The test names the ADR in a string that is not a docstring, and one of its assertions, or a
    comparison outside an assertion, holds a status string (`Status: Proposed`, or `Proposed`
    alone; a title such as "Proposed spec amendments" is not a status) and none naming Accepted.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    strings = _strings(tree, _docstrings(tree))
    named = [
        number
        for number, stem in sorted(adrs.items())
        if any(f"ADR-{number}" in t or f"adr/{number}" in t or stem in t for t in strings)
    ]
    if not named:
        return []
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    units: list[ast.AST] = [n for n in ast.walk(tree) if isinstance(n, ast.Assert)]
    for node in ast.walk(tree):
        if not isinstance(node, ast.Compare):
            continue
        top, up = node, node
        while up in parents and not isinstance(up, ast.stmt):
            up = parents[up]
            if isinstance(up, ast.expr):
                top = up
        if not isinstance(up, ast.Assert):
            units.append(top)
    for unit in units:
        texts = _strings(unit)
        pinned = any(PROPOSED.search(t) or BARE_PROPOSED.fullmatch(t) for t in texts)
        if pinned and not any(ACCEPTED.search(t) for t in texts):
            return named
    return []


def own_adr_problems(root: Path, argv: list[str] | None) -> list[str]:
    """Brief #483: test files changed here that pin an ADR added here to Proposed."""
    base = resolve_base(root, base_arg(argv))
    if base is None:
        print(f"{NAME}: no base ref available outside CI; own-ADR status rule skipped")
        return []
    changed = changed_files(root, merge_base(root, base))
    adrs = {
        m.group(2): m.group(1)
        for path, status in changed.items()
        if status == "A" and (m := ADR_FILE.fullmatch(path))
    }
    if not adrs:
        return []
    problems = []
    for path, status in sorted(changed.items()):
        if status not in ("A", "M") or not TEST_FILE.fullmatch(path):
            continue
        try:
            source = (root / path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for number in pinned_adrs(source, adrs):
            problems.append(
                f"{path} pins ADR-{number}, which this pull request adds, to Proposed; "
                "a test never pins its own ADR's status (accept Proposed or Accepted)"
            )
    return problems


def map_problems(root: Path, argv: list[str] | None) -> list[str]:
    """Brief #773 answer 3: files added under MAP_ROOTS that no entry covers and no test names."""
    table = selection.testing_table(root)
    base = resolve_base(root, base_arg(argv)) if table is not None else None
    if table is None or base is None:
        return []
    added = [
        path
        for path, status in sorted(changed_files(root, merge_base(root, base)).items())
        if status == "A"
        and path.startswith(MAP_ROOTS)
        and not any(selection.matches(path, e["code"]) for e in table["map"])
    ]
    if not added:
        return []
    cfg = load_config(root)
    dirs, patterns = list(cfg["test_dirs"]), list(cfg["test_patterns"])
    tests = [
        p for p in selection.head_files(root, "HEAD") if selection.is_test_file(p, dirs, patterns)
    ]
    index = selection.name_index(root, "HEAD", tests)
    return [
        f"{path} is added, no [testing] map entry covers it and no test names it "
        "(SPEC-0055 rule 6, setting: testing.map)"
        for path in added
        if path not in index
    ]


def whole_problems(root: Path) -> list[str]:
    """Brief #1798 answer 2: the kit's own `whole_tests` is set and not empty. The retired
    `every_script_tests`, an empty list too, is refused by `impact.testing_table` naming the
    setting, in the kit as in a project (brief #1814)."""
    if not (root / KIT_MAKE).is_file():
        return []
    table = selection.testing_table(root)  # an empty or bad list is refused naming the setting
    return [] if table and table.get(selection.WHOLE_KEY) else [NO_WHOLE]


def runs_runner(text: str) -> bool:
    """True when the file imports the gate runner or names its file in a non-docstring string.

    Raises SyntaxError for a file that does not parse."""
    if RUNNER_IMPORT.search(text):
        return True
    tree = ast.parse(text)
    skip = _docstrings(tree)
    return any(RUNNER_FILE in t for t in _strings(tree, skip))


def folders_of(kit_tests: str) -> tuple[str, str]:
    """The `kit_tests` folder of the manifest and its `_dev` sibling (the kit's own tests)."""
    return (kit_tests, f"{kit_tests}_dev")


def runner_problems(
    root: Path, entries: list[dict], folders: tuple[str, ...], only: set[str] | None = None
) -> list[str]:
    """Brief #1878 answer 2 (the rule of brief #1750, ADR-0731): the runner tests of each folder
    that the gates' entry does not name, and a named file that is gone. `only` limits the files
    read to those paths (a change's own test files); None reads every one."""
    named = {t for e in entries if e["code"] == GATES for t in e["tests"]}
    out = []
    for folder in folders:
        found, unreadable = set(), False
        for path in sorted((root / folder).glob("test_*.py")):
            rel = path.relative_to(root).as_posix()
            if only is not None and rel not in only:
                continue
            try:
                if runs_runner(path.read_text(encoding="utf-8")):
                    found.add(rel)
            except (OSError, UnicodeDecodeError, SyntaxError, ValueError):
                unreadable = True
        if found - named:
            out.append(MISSING.format(n=len(found - named), folder=folder))
        if unreadable:
            out.append(UNREADABLE.format(folder=folder))
    if any(not (root / t).is_file() for t in named):
        out.append(GONE)
    return out


def stale_problems(root: Path, entries: list[dict], folders: tuple[str, ...]) -> list[str]:
    """Brief #1878 answer 3: each test glob of the map matches a test file of `folders`."""
    tests = [
        p.relative_to(root).as_posix()
        for folder in folders
        for p in (root / folder).glob("test_*.py")
    ]
    globs = {g for e in entries for g in e["tests"]}
    stale = [g for g in globs if not any(selection.matches(t, g) for t in tests)]
    return [STALE.format(n=len(stale))] if stale else []


def kit_map_problems(root: Path, argv: list[str] | None, kit_tests: str) -> list[str]:
    """Brief #1878 answers 2 to 4: the two rules, in the kit with a `[testing]` table only."""
    if not (root / KIT_MAKE).is_file():
        return []
    table = selection.testing_table(root)
    if table is None:
        return []
    base = resolve_base(root, base_arg(argv))
    only, grows = None, []
    if base is not None:
        start = merge_base(root, base)
        changed = changed_files(root, start)
        folder = table.get("map_dir")
        if CONFIG not in changed and not any(selection.in_map_dir(p, folder) for p in changed):
            only = {p for p, status in changed.items() if status in ("A", "M")}
        grows = growth_problems(root, start) if folder else []
    folders = folders_of(kit_tests)
    entries = table["map"]
    found = runner_problems(root, entries, folders, only) + stale_problems(root, entries, folders)
    return found + grows


def growth_problems(root: Path, start: str) -> list[str]:
    """Brief #2452 answer 4: with `[testing] map_dir` set, a (code, test) pair of the inline
    `[[testing.map]]` that the base's inline map lacks fails; a removal or a move passes, and an
    end that does not parse is not compared."""
    found = selection._blobs(root, start, [CONFIG])
    old = selection._map_split(found[0][1] if found else None)
    try:
        new = selection._map_split((root / CONFIG).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return []
    if old is None or new is None:
        return []
    return [GROWS] if new[1] - old[1] else []


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    root = repo_root()
    path = root / MANIFEST
    if not path.is_file():
        print(f"ok {NAME} (no {MANIFEST} here; nothing to check)")
        return 0
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        verbatim, folder = data["verbatim"], data[TESTS_KEY]
        if not isinstance(verbatim, list) or not all(isinstance(p, str) for p in verbatim):
            raise ValueError
        if not isinstance(folder, str) or not folder:
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise CheckError(
            f"{MANIFEST} cannot be read or has no verbatim list or no {TESTS_KEY} folder"
        ) from exc
    checks = sorted((p, m.group(1)) for p in verbatim if (m := CHECK_PATH.fullmatch(p)))
    tests = sorted(p.relative_to(root).as_posix() for p in (root / folder).glob("test_*.py"))
    sources = {}
    for rel in tests:
        try:
            sources[rel] = (root / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
    problems = []
    for check, stem in checks:
        if not any(references(text, stem) for text in sources.values()):
            problems.append(
                f"{check} has no test file in the {TESTS_KEY} folder that imports or runs it"
            )
    problems += own_adr_problems(root, argv)
    problems += map_problems(root, argv)
    problems += selection.always_full_problems(root)
    problems += whole_problems(root)
    problems += kit_map_problems(root, argv, folder)
    for problem in problems:
        print(f"FAIL {NAME}: {problem}")
    if not problems:
        print(f"ok {NAME} ({len(checks)} checks, {len(tests)} test files)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(run(NAME, main))
