# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The `shallow_files` reader of the scorecard (SPEC-0047 rule 1 by amendment 239, SPEC-0073
rule 9, brief #2401, ADR-0992).

    python3 scripts/agk/shallow.py [--today YYYY-MM-DD]

The files changed on the default branch in the last `[quality] survey_days` days that fail the
deletion test: a source file, not a test, inside `project_lint_paths` or else the composed
playbook's layers, whose public names are each used once, by its one
importer. Python is read by name (AST), JS and TS by their `export` lines, Go by file only
(`Q-H5-2`). It reads only `git` and the files, prints and writes nothing else, and posts nothing
(SPEC-0047 rule 2). `survey_days = 0` reads `not run: off`; a refused setting, a shallow clone or
a default branch this checkout lacks reads `unknown`, never 0. A path that a `Decision:` memory
entry names after `shallow rejected:` is never offered again. `survey.py` (personal mode's
inventory, ADR-0386) is a separate reader and is not used here.
"""

from __future__ import annotations

import ast
import fnmatch
import posixpath
import re
import sys
import warnings
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import playbook_format
import test_map
from common import CheckError, git, load_config, personal_table, repo_root, utc_day, utf8_output
from gates import layers
from impact import is_test_file

import config

UNKNOWN = "unknown"
OFF = "not run: off"
SHOWN = 5
REEXPORTS = {"__init__.py", *(f"index{s}" for s in test_map.JS_SOURCES)}
SOURCES = (".py", ".go", *test_map.JS_SOURCES)
EXPORT = re.compile(
    r"^\s*export\s+(?:declare\s+)?(?:async\s+)?(?:function\*?|class|const|let|var|"
    r"interface|type|enum)\s+([A-Za-z_$][\w$]*)",
    re.MULTILINE,
)
IMPORT_LINE = re.compile(r"^\s*(?:import|export)\b[^;\n]*(?:from\s*)?['\"][^'\"\n]+['\"];?\s*$")
REJECTED = re.compile(r"shallow rejected:\s*(.+)")
PATHLIKE = re.compile(r"[\w./-]+\.\w+")
TRIAGE = "python3 scripts/agk/steward_evidence.py triage --finding <finding file>"


def _git(root: Path, *args: str) -> str | None:
    try:
        return git(root, *args)
    except CheckError:
        return None


def _ref(root: Path, branch: str) -> str | None:
    for ref in (f"origin/{branch}", branch):
        if _git(root, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}"):
            return ref
    return None


def public_names(path: str, text: str) -> set[str] | None:
    """The module-level names not starting `_` (Python by AST, JS and TS by `export`); None for
    Go (file only) or a file that does not parse."""
    if path.endswith(".py"):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                tree = ast.parse(text)
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            return None
        names: set[str] = set()
        for node in tree.body:
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                names.add(node.name)
            elif isinstance(node, ast.Assign):
                names |= {t.id for t in node.targets if isinstance(t, ast.Name)}
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                names.add(node.target.id)
        return {n for n in names if not n.startswith("_")}
    if path.endswith(test_map.JS_SOURCES):
        return set(EXPORT.findall(text))
    return None


def uses(path: str, text: str, names: set[str]) -> dict[str, int]:
    """How often the importer PATH uses each of NAMES, its import lines left out."""
    counts = dict.fromkeys(names, 0)
    if path.endswith(".py"):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                tree = ast.parse(text)
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            return {n: 2 for n in names}  # unreadable: never called shallow
        for node in ast.walk(tree):
            name = node.id if isinstance(node, ast.Name) else getattr(node, "attr", None)
            if isinstance(node, ast.Name | ast.Attribute) and name in counts:
                counts[name] += 1
        return counts
    body = "\n".join(x for x in text.splitlines() if not IMPORT_LINE.match(x))
    for n in names:
        counts[n] = len(re.findall(rf"(?<![\w$]){re.escape(n)}(?![\w$])", body))
    return counts


def rejected(entries: list[dict]) -> set[str]:
    """The paths a `Decision:` entry names after `shallow rejected:` (SPEC-0073 rule 9)."""
    found: set[str] = set()
    for entry in entries:
        body = str(entry.get("body") or "").lstrip()
        if not body.startswith("Decision:"):
            continue
        for match in REJECTED.finditer(body):
            found |= set(PATHLIKE.findall(match[1].replace("`", " ")))
    return found


def memory(root: Path) -> list[dict]:
    try:
        import steward  # noqa: PLC0415 - read only when no entries are given

        return steward.memory_entries(root)
    except (CheckError, ImportError, OSError, ValueError):
        return []


def covered(path: str, globs: list[str] | None, layered: list) -> bool:
    """Brief #2401 answers 1 and 6: `project_lint_paths` when set, else the composed playbook's
    layer globs (`layers.layer_of`); every source file only for a project with neither."""
    if globs is not None:
        return any(fnmatch.fnmatchcase(path, g) for g in globs)
    return not layered or layers.layer_of(path, layered) is not None


def changed(root: Path, ref: str, today: date, days: int) -> list[str] | None:
    since = today - timedelta(days=days)
    out = _git(
        root, "log", ref, f"--since={since}T00:00:00Z", f"--until={today}T00:00:00Z",
        "--name-only", "--format=",
    )  # fmt: skip
    return None if out is None else sorted({p for p in out.splitlines() if p.strip()})


def survey(root: Path, today: date, entries: list[dict] | None = None) -> tuple[str, list[str]]:
    """(the row's value, the candidate paths), the value `unknown` or `not run: off` when the
    survey cannot or does not run."""
    try:
        days = config.quality_settings(root)["survey_days"]
        settings = load_config(root)
        globs = config.project_lint_paths(root)
        layered = [] if globs is not None else layers.architecture(root)[0]
    except (CheckError, OSError, ValueError, playbook_format.Refused):
        return UNKNOWN, []
    if days == 0:
        return OFF, []
    ref = _ref(root, settings["default_branch"])
    if ref is None or (_git(root, "rev-parse", "--is-shallow-repository") or "").strip() != "false":
        return UNKNOWN, []
    paths = changed(root, ref, today, days)
    if paths is None:
        return UNKNOWN, []
    try:
        tree = test_map.listing(root, ref)
    except CheckError:
        return UNKNOWN, []
    dirs, patterns = list(settings["test_dirs"]), list(settings["test_patterns"])
    tests = lambda p: is_test_file(p, dirs, patterns)  # noqa: E731
    wanted = [
        p
        for p in paths
        if p in tree
        and p.endswith(SOURCES)
        and posixpath.basename(p) not in REEXPORTS
        and not tests(p)
        and covered(p, globs, layered)
    ]
    if not wanted:
        return "0", []
    texts = test_map.source_texts(root, tree)
    importers = test_map.importers_of(root, ref, wanted)
    skip = rejected(memory(root) if entries is None else entries)
    found = []
    for path in wanted:
        callers = sorted(c for c in importers.get(path, set()) if not tests(c))
        if len(callers) != 1 or path in skip or path not in texts:
            continue
        names = public_names(path, texts[path])
        if names is None and path.endswith(".go"):
            found.append(path)  # Go: file level only (`Q-H5-2`)
            continue
        if not names or callers[0] not in texts:
            continue
        counts = uses(callers[0], texts[callers[0]], names)
        if all(counts[n] == 1 for n in names):
            found.append(path)
    return str(len(found)), found


def note(found: list[str], personal: bool) -> str | None:
    """The `Shallow candidates:` note under the table: up to five paths, each with the steward's
    triage line, or `review by hand` in personal mode, where no steward runs."""
    if not found:
        return None
    lines = [f"Shallow candidates: {len(found)} (first {min(len(found), SHOWN)}; Go by file only)"]
    tail = "review by hand" if personal else TRIAGE
    return "\n".join([*lines, *(f"- {p}: {tail}" for p in found[:SHOWN])])


def is_personal(root: Path) -> bool:
    try:
        return personal_table(root) is not None
    except (CheckError, OSError, ValueError):
        return False


def main(argv: list[str]) -> int:
    utf8_output()
    today = date.fromisoformat(utc_day())  # the scorecard's clock (core rule 6)
    if argv[:1] == ["--today"] and len(argv) == 2:
        today = date.fromisoformat(argv[1])
    elif argv:
        print("usage: shallow.py [--today YYYY-MM-DD]", file=sys.stderr)
        return 2
    root = repo_root()
    value, found = survey(root, today)
    print(f"shallow_files: {value}")
    text = note(found, is_personal(root))
    if text:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
