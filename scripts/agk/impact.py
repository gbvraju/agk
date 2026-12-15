# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The regression selection of a change: which tests guard the changed code (brief #373, ADR-0220).

Standard library only. Read-only: it reads git and files, runs nothing and calls no network. The
optional `[testing]` table of `agk.toml` says, by rule, which tests guard which code:

- `profile`: `fast`, `balanced` (the default) or `thorough`;
- `always_full`: path globs; a changed file that matches one makes the selection full;
- `map`: a list of `{ code = "<glob>", tests = ["<glob>", ...] }`;
- `budget_seconds`: the target time of the full project suite (300 by default), read later by the
  metrics;
- `excluded`: a list of `"<tag>: <reason>"` texts, the tests that the project's own command leaves
  out (brief #425, ADR-0230). Nothing here interprets them; proof lists them in its manifest;
- `proof_regression`: a boolean, false by default; with true and a `[proof]` table, proof also runs
  the selection on the head (brief #442, ADR-0238, off until a person approves the spec change);
- `pr_tests`: `full` (the default) or `selected`; with `selected`, a pull request's CI step
  `Project tests` runs only the selection, while a push and a release run the full suite
  (`project_tests.py`, brief #453, ADR-0242);
- `junit`: the path or glob of the JUnit XML reports that the project's own test command writes,
  relative to the run's folder (SPEC-0044 rule 2, brief #560); a level's own `junit` comes first
  (SPEC-0055 rule 8). `run_timing` reads it, or else the durations
  table that pytest prints when the project's command passes `--durations=0`, for the per-file
  timing of a run; the kit adds no flag to the command, and with neither the timing is `unknown`;
- `workers`: `1` (the default), `"auto"` (the CPU count, at least 1) or a positive whole number,
  the parallel workers of the full run (SPEC-0044 rule 4, brief #583; `prepush.full_command`);
  `"auto"` takes no more workers than the free memory holds at `worker_memory_mb` each, and the
  environment variable `AGK_TEST_WORKERS` overrides the number for one machine (brief #1032,
  ADR-0441; `workers_setting`);
- `worker_memory_mb`: a whole number of at least 100 (500), the free memory in MB that `"auto"`
  counts for each worker (brief #1032);
- `parallel_command`: the full command of a non-pytest runner with more than one worker, `{workers}`
  filled with the number (rule 5);
- `tools_file`: unset by default; a pinned requirements file inside the repository that prepush
  installs once with the run's interpreter when `workers` is above 1 and xdist is not importable
  (brief #1021, ADR-0436; `prepush.xdist_ready`);
- `full_when_share`: a number above 0 and at most 1 (0.5): a pull request whose selected test files
  are at least that share of the `[proof]` areas' test files runs the full suite in workers instead
  (brief #980, ADR-0422; `project_tests.plan`);
- `local_full`: `"local"` (the default) or `"ci"`; with `"ci"`, a local `prepush.py` whose selection
  is full only because a changed file matches `always_full` runs the mapped test files and leaves
  the full suite to CI's proof job, which runs it anyway; CI's runs are unchanged (brief #1031,
  ADR-0440; `local_full`, `prepush.left_to_ci`);
- `quick_selection`: `"whole"` (the default) or `"selected"`; with `"selected"`,
  `prepush.py --quick` runs, after the whole tests, the selection when it is not full, and
  leaves a full one to CI (brief #2200, ADR-0910; `quick_selection`, `prepush.quick_selected_sets`);
- `slow_suite_seconds`: above it a single-process full run gets doctor's line (rule 7; 600);
- `smoke`: a list of `{ kind = "frontend" | "contract", code = [<glob>, ...], command = "..." }`,
  one entry per kind, from which `smoke.py` chooses the after-merge smoke run (rule 8, brief #923);
  it changes no selection here;
- `results_dir`, `keep_passed`, `keep_runs`: the retired run folders of ADR-0299 (SPEC-0046 rule
  11, build (f)): still accepted with their checks, they do nothing, and `run_folder_deprecation`
  gives the one line `prepush.py` and `doctor.py` print when one is set; build (g) removes them;
- `pre_merge_tests`: the test files (paths, no globs) that `merge_cleared.py` runs on the would-be
  merge after governance passes (brief #667, ADR-0320, amendment 132 of SPEC-0039 rule 6), each a
  file; without the key, none;
- `links`: a list of `{ code = ["<glob>", ...], run = ["<area>:<level>", ...] }` (SPEC-0055 rule 7,
  brief #828): a changed file that matches a `code` glob selects each named level on a pull request,
  even one whose `when` has no `pr`. A link only adds tests. The links of a `.agk-test-map.toml`
  built from the head's tree are added to them; one of another tree adds none and says so. A linked
  level whose environment is absent fails the test step in CI (`CI` set, as `common.resolve_base`
  reads it) and is `not run` on a developer's machine.

For the change base..head `impact` gives the existing test files of the head (`test_dirs`,
`test_patterns`) that a `tests` glob matches, in an entry whose `code` glob matches a changed file,
each with that file and the entry; `full`, with its reason, when a changed file matches
`always_full` or the profile is `thorough`; and `unmapped`, the changed files outside the test
folders that no entry covers. Under `balanced` a file that no entry covers selects the test files
of the head that name its path or its folder, and the selection is full only when no test names
it (SPEC-0055 rule 6, brief #773, ADR-0359; `unmapped: <path> -> <k> tests that name it`); a
covered file whose entries select no existing test stays full. Under `fast` an unmapped file is
only listed. A change of only documentation selects nothing under every profile, and such a file
is never unmapped: a file under `docs/`, or a `*.md` file that no map entry covers and no class of
`config/protected-paths.txt` holds (brief #1792; a shipped skill or agent file is code). A test
names a file also by a join of quoted literals, `ROOT / "a" / "b.md"`, or a `Path`,
`PurePosixPath`, `PurePath` or `os.path.join` call of literals; a `*`, `?` or `{` part ends the
path at its folder. Without the table
the selection is full ("no [testing] table"), which is what governance runs today. `test_plan.py`
shows the selection; `prepush.py` runs the selected regression tests (brief #417), and `proof.py`
runs them on the head only with `proof_regression = true` (brief #442, off by default).

A changed code file also selects the tests of every file that imports it, one level, read with
`test_map.importers_of`: an importer's map entries, or the importer itself when it is a test file
(brief #878, ADR-0393, amendment 153 of SPEC-0055 rule 6). Each file prints `selected: <file> -> <k>
tests (<j> by importers)`. It only adds tests, under every profile; a full selection reads no
imports. With `hub_importers` (optional, a whole number of at least 1; brief #2055, ADR-0853) a
file with more direct importers that are not test files is a hub: its importer scripts' map tests
are not added, the test files that import it still are, and it prints `selected: <file> -> <k>
tests (hub: <n> importers, importers not expanded; setting: testing.hub_importers)`; any other
value is refused naming the setting. Under `balanced` a covered file adds only the tests that name
its exact path (`covered_naming`), never its folder words (ADR-0853, narrowing ADR-0692).
Under every profile but `thorough`, a changed `.py` file in a folder of `SWEEP_FOLDERS` also selects
each test that sweeps that folder: a `*.py` glob call and the folder named as a path (`sweeps`,
brief #2127, ADR-0879), printed `file: <test> (sweeps the folder of <file>)`; a sweep of a folder
no change touches is not selected.
`always_full` names test infrastructure only (`is_test_infrastructure`, by stack): any other
entry needs an adjacent `# full: <reason>` comment, on its line or the line above, and
`always_full_problems` lists the entries without one by their place, never their value, for
`check_kit_tests.py` and `doctor.py`.

A changed test file in the kit's own test folder (added, edited, renamed or deleted) also selects
that folder's `test_agk_mk.py` when the head has it, which collects the folder in a copy holding
only the kit's scripts and that folder, so a kit test that reads a file at import is caught before
merge (brief #1648). A project without that test selects nothing by this rule.

The retired `every_script_tests` (brief #1651, ADR-0698; retired by ADR-0755) is refused naming
the setting, any value, before anything runs (brief #1814): its files go in `whole_tests`.

`whole_tests` (brief #1796, ADR-0650, amendment 186 rule 6a) is an optional, non-empty list of test
files, each a file of the tree (relative, forward slashes, no glob character); a bad one is refused
naming `setting: testing.whole_tests`. Under every profile, a change that is not documentation only
adds the listed files of the head after every other step, each printed `whole: <file>` last; a file
already selected keeps its reason and runs once. The list never covers a changed file, so the
unmapped fallback and `always_full` read the selection as before. A `*.md` file outside `docs/` is
code when a map entry covers it, a protected-path class holds it or it is an installed file (a
path of the install lists of `kit/manifest.json` at the head).

`install_helpers` (brief #2161, ADR-0894) is an optional, non-empty list of names; any other value
is refused naming `setting: testing.install_helpers`. With it, a changed file of the installed set
(`verbatim`, a `templates` value or `snapshot` of `kit/manifest.json` at the head, or at the base
for a deleted file, or a file under `kit/templates/` or `config/forms/`) selects, under every
profile, each test file of the head that imports one of the names or takes one as a function
argument (`helper_readers`, read by `ast`), printed `installed: <file> -> <k> readers`; such a
change is never documentation only. Without the key the selection is as before.

A glob is a path glob: `*` and `?` stay in one folder, `**` crosses folders, and `dir/` is
`dir/**`. A bad setting is refused (CheckError), naming the setting.
"""

from __future__ import annotations

import ast
import fnmatch
import json
import math
import os
import re
import subprocess  # nosec B404 - fixed argument list only, no shell
import sys
import tomllib
import xml.parsers.expat
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from common import (
    MAP_DIR,
    CheckError,
    MapDirError,
    area_levels,
    available_memory,
    config_source,
    git,
    load_config,
    map_dir_of,
    map_file_entries,
    proof_areas,
    read_list,
    settings_file,
    show,
)

PROFILES = ("fast", "balanced", "thorough")
KEYS = {
    "profile",
    "always_full",
    "map",
    "budget_seconds",
    "excluded",
    "proof_regression",
    "pr_tests",
    "junit",
    "workers",
    "worker_memory_mb",
    "parallel_command",
    "tools_file",
    "slow_suite_seconds",
    "full_when_share",
    "local_full",
    "results_dir",
    "keep_passed",
    "keep_runs",
    "every_script_tests",  # retired: refused first by name (brief #1814); agrees with TABLE_KEYS
    "whole_tests",
    "hub_importers",
    "install_helpers",
    "pre_merge_tests",
    "rerun_alone",
    "map_source",
    "links",
    "smoke",
    "quick_selection",  # brief #2200 (ADR-0910); agrees with TABLE_KEYS
    "map_dir",  # brief #2452 (ADR-1012); agrees with TABLE_KEYS
}
MAP_SOURCES = ("curated", "generated")  # SPEC-0055 rule 1: data, never a code path
TEST_ENV = "AGK_TEST_ENV"  # what a machine has (SPEC-0055 rule 4)
WORKERS_ENV = "AGK_TEST_WORKERS"  # one machine's number of test workers (brief #1032)
DEFAULT_WORKER_MB, MIN_WORKER_MB = 500, 100  # `[testing] worker_memory_mb` (brief #1032)
MIB = 1024 * 1024
MEMORY: dict[str, int | None] = {}  # one reading of the free memory per process
DEFAULT_SLOW = 600
DEFAULT_SHARE = 0.5  # brief #980
DEFAULT_KEEP_RUNS = 20
RUN_FOLDER_KEYS = ("results_dir", "keep_passed", "keep_runs")  # retired (SPEC-0046 rule 11)
RUN_FOLDER_DEPRECATED = "deprecated: testing.results_dir (ADR-0303)"
PR_TESTS = ("full", "selected")
LOCAL_FULL = ("local", "ci")  # `[testing] local_full` (brief #1031, ADR-0440)
QUICK_SELECTIONS = ("whole", "selected")  # `[testing] quick_selection` (brief #2200, ADR-0910)
QUICK_SELECTION_REFUSED = (
    'quick_selection is "whole" or "selected" (setting: testing.quick_selection)'
)
SMOKE_KINDS = ("frontend", "contract")  # SPEC-0044 rule 8
SMOKE_KEYS = {"kind", "code", "command"}
SMOKE_BAD = (
    'smoke must be a list of { kind = "frontend" | "contract", code = [<glob>, ...], '
    'command = "<command>" }, one entry per kind (setting: testing.smoke)'
)
EXCLUDED = re.compile(r"[^\s:]+: \S[^\n]*")
ENTRY_KEYS = {"code", "tests"}
LINK_KEYS = {"code", "run"}
MAP_FILE = ".agk-test-map.toml"  # written by test_map.py, git-ignored (SPEC-0055 rule 5)
MAP_STALE = (
    "tests: the generated map is of another tree or unreadable, so its links are not read "
    "(setting: testing.links)"
)
MAP_UNREAD = (
    "tests: the generated map cannot be built or read, so it adds no entries "
    "(setting: testing.map_source)"
)
LINK_REASON = "link: "  # how a run that a link added says why it runs
LINK_ABSENT = f"{LINK_REASON}a linked level's environment is absent (setting: testing.links)"
DEFAULT_BUDGET = 300
NO_TABLE = "no [testing] table"
# Per-file timing (SPEC-0044 rules 2 and 3).
DURATIONS_HEAD = re.compile(r"^=+ slowest (?:\d+ )?durations =+$")
DURATION_LINE = re.compile(r"^\s*(\d+(?:\.\d+)?)s\s+(?:call|setup|teardown)\s+(\S+?)::")
MTIME_SLACK = 2  # seconds: a file system that keeps coarse modification times
TIMING_FILES = 50  # the record keeps the slowest 50 files
JUNIT_LIMIT = 32 * 1024 * 1024  # a larger report is not read
JUNIT_UNREADABLE = (
    "tests: the JUnit report cannot be read; per-file timing unknown (setting: testing.junit)"
)
JUNIT_MISSING = (
    "tests: no JUnit report was written by this run; per-file timing unknown "
    "(setting: testing.junit)"
)
PRE_MERGE = "pre_merge_tests"
PRE_MERGE_BAD = (
    "pre_merge_tests must be a non-empty list of test file paths inside the repository "
    "(setting: testing.pre_merge_tests)"
)
PRE_MERGE_MISSING = "a pre-merge test is not a file (setting: testing.pre_merge_tests)"
UNKNOWN_TIMING = {"source": "unknown", "total_seconds": None, "files": []}
NAME_WORD = re.compile(r"[\w./-]+")  # a path-like word of a test file (SPEC-0055 rule 6)
# Brief #1792: a path built in parts names a file too, as a join of quoted literals or a call of
# `Path`, `PurePosixPath`, `PurePath` or `os.path.join` whose arguments are all quoted literals.
_LITERAL = r"""[rRbBuUfF]{0,2}(?:"[^"\\\n]*"|'[^'\\\n]*')"""
LITERAL = re.compile(r"""[rRbBuUfF]{0,2}(?:"([^"\\\n]*)"|'([^'\\\n]*)')""")
JOIN = re.compile(rf"{_LITERAL}(?:\s*/\s*{_LITERAL})+")
CALL = re.compile(
    rf"\b(?:os\.path\.join|PurePosixPath|PurePath|Path)\(\s*({_LITERAL}(?:\s*,\s*{_LITERAL})*)\s*,?\s*\)"
)
PROTECTED = "config/protected-paths.txt"  # its classes hold no documentation (brief #1792)
NAMED = "(names it)"  # the `code` of a test selected because it names the changed file
# Brief #2127, ADR-0879: a test that globs `*.py` in one of these folders and names the folder
# sweeps every script there, so a change of any of them selects it (exact paths stay ADR-0853's).
SWEEP_FOLDERS = ("scripts/agk", "scripts/agk/gates")
SWEEP_CALL = re.compile(r"""\.r?glob\(\s*[rR]?["'][^"'\n]*\*[^"'\n]*\.py["']""")
SWEEP = "(sweeps its folder)"  # the `code` of a test selected as a sweep of the changed file
IMPORTER = "(imports it)"  # the `code` of a test selected through a file that imports the change
CONFIG = "agk.toml"
MAP_ONLY = "agk.toml (testing map only)"  # the `code` of a test that a map-only change names
MAP_FILE_ONLY = "testing.map_dir (testing map only)"  # the same for a map file (brief #2452)
# Brief #1648: a kit test file read at import breaks the collection of the kit's test folder in a
# copy that holds only the kit's scripts and that folder; the test that collects there runs on any
# such change. A lean install names no kit test path, so the folder is joined here, not written.
KIT_TESTS = "/".join(("tests", "kit", ""))
STRIPPED_TEST = KIT_TESTS + "test_agk_mk.py"
STRIPPED = "a kit test file changed (collection in a stripped copy)"
# Brief #1814, ADR-0755: the retired key is refused by name, any value (`check_kit_tests.py` reads
# the name too).
EVERY_SCRIPT = "every_script_tests"
EVERY_SCRIPT_RETIRED = (
    "every_script_tests is retired: list its files in testing.whole_tests "
    "(setting: testing.every_script_tests)"
)
# The base name of the test that checks the map entries, in whichever test folder (brief #1198); a
# lean install names no kit test path, so its folder is not written here.
WHOLE_KEY = "whole_tests"  # amendment 186 rule 6a (brief #1796)
HUB_SETTING = "hub_importers"  # brief #2055 answer 2, ADR-0853
HUB_REFUSED = "hub_importers must be a whole number of at least 1 (setting: testing.hub_importers)"
WHOLE = "(whole test)"  # the `code` of a test that `whole_tests` added
# Brief #2161, ADR-0894: a change of an installed file selects every test file that imports one of
# these helpers or takes one as a fixture (a static read), since such a test never names the path.
HELPERS_KEY = "install_helpers"
HELPER_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
HELPERS_BAD = (
    "testing.install_helpers must be a non-empty list of names (setting: testing.install_helpers)"
)
INSTALLED = "(reads the installed set)"  # the `code` of a test that `install_helpers` selected
INSTALLED_FOLDERS = ("kit/templates/", "config/forms/")
WHOLE_BAD = (
    "whole_tests must be a non-empty list of test files inside the repository, with forward "
    "slashes and no glob character (setting: testing.whole_tests)"
)
MANIFEST = "kit/manifest.json"  # its install lists hold no documentation (brief #1796 answer 3)
MAP_INFRA = "test_always_full_infra.py"
FULL_REASON = re.compile(r"#\s*full:\s*\S")  # what an always_full entry that is not infra needs
FULL_KEY = re.compile(r"\s*always_full\s*=")
TESTING_HEADS = ("[testing]", "[tool.agk.testing]")
FULL_RULE = "SPEC-0055 rule 6"
# What `always_full` may name without a reason (brief #878 answer 1, ADR-0393): the test system of
# each stack, by file name, and the runner's own code and the CI files, by path.
INFRA_NAMES = (
    "conftest.py",
    "pytest.ini",
    "pyproject.toml",
    "setup.cfg",
    "tox.ini",
    "noxfile.py",
    "jest.config.*",
    "vitest.config.*",
    "package.json",
    "build.gradle",
    "build.gradle.kts",
    "settings.gradle",
    "settings.gradle.kts",
    "gradle.properties",
    "project.pbxproj",
    "*.xctestplan",
    "go.mod",
    "go.sum",
    "Makefile",
    "*.mk",
)
INFRA_PATHS = (
    ".github/workflows/**",
    ".github/workflows/*",
    "scripts/agk/common.py",
    "scripts/agk/impact.py",
)


@dataclass
class Selected:
    test: str  # the selected test file
    changed: str  # the changed file whose entry selected it (the first, in path order)
    code: str  # the entry's code glob
    tests: list[str]  # the entry's tests globs


@dataclass
class Linked:
    run: str  # the level, `<area>:<level>`
    changed: str  # the changed file that its link matched (the first, in path order)
    code: str  # the link's code glob


@dataclass
class Impact:
    table: bool  # a [testing] table is set
    profile: str | None  # None without the table
    full: bool
    reason: str | None  # why the selection is full; None when it is not
    selected: list[Selected] = field(default_factory=list)  # in test-file order
    unmapped: list[str] = field(default_factory=list)
    docs_only: bool = False  # the change is only documentation, so nothing is selected
    named: dict[str, int] = field(default_factory=dict)  # uncovered path -> tests that name it
    map_source: str | None = None  # the `[testing] map_source`, None where it is not set
    linked: list[Linked] = field(default_factory=list)  # the levels links select (SPEC-0055 rule 7)
    link_notes: list[str] = field(default_factory=list)
    map_notes: list[str] = field(default_factory=list)  # the generated map could not be used
    tracked: list[str] = field(default_factory=list)  # the head's files, read only for a link
    counts: dict[str, tuple[int, int]] = field(default_factory=dict)  # file -> tests, by importers
    hubs: dict[str, int] = field(default_factory=dict)  # hub file -> its importers (ADR-0853)
    whole: list[str] = field(default_factory=list)  # the `whole_tests` files added (brief #1796)
    installed: dict[str, int] = field(default_factory=dict)  # installed file -> its readers

    def data(self) -> dict:
        source = {} if self.map_source is None else {"map_source": self.map_source}
        links = [{"run": k.run, "changed": k.changed, "code": k.code} for k in self.linked]
        return {
            **source,
            **({"links": links} if links else {}),
            **({"map_notes": list(self.map_notes)} if self.map_notes else {}),
            "table": self.table,
            "profile": self.profile,
            "full": self.full,
            "reason": self.reason,
            "selected": [
                {"file": s.test, "changed": s.changed, "code": s.code, "tests": list(s.tests)}
                for s in self.selected
            ],
            "unmapped": list(self.unmapped),
            **({"whole": list(self.whole)} if self.whole else {}),
            **({"installed": dict(self.installed)} if self.installed else {}),
        }


@cache  # a generated map has an entry per file, each matched per changed file
def glob_regex(glob: str) -> re.Pattern:
    """A path glob: `*` and `?` stay in one folder, `**` crosses folders, `dir/` is `dir/**`."""
    glob = glob + "**" if glob.endswith("/") else glob
    out, i = "", 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif glob.startswith("**", i):
            out, i = out + ".*", i + 2
        else:
            out += {"*": "[^/]*", "?": "[^/]"}.get(glob[i]) or re.escape(glob[i])
            i += 1
    return re.compile(out)


def matches(path: str, glob: str) -> bool:
    return glob_regex(glob).fullmatch(path) is not None


def _glob_ok(value: object) -> bool:
    """A non-empty path glob inside the repository: `/` as the separator (no `\\`, which git's
    paths never hold), not absolute, no drive, no `..` part."""
    if not isinstance(value, str) or not value.strip() or "\\" in value:
        return False
    return not value.startswith("/") and ":" not in value and ".." not in value.split("/")


def _folder_ok(value: object) -> bool:
    """A folder inside the repository and below its root: a path as `_glob_ok` takes it, with no
    empty, `.` or wildcard part (`.` would make the repository's root the results root)."""
    if not isinstance(value, str) or not _glob_ok(value) or any(c in value for c in "*?["):
        return False
    return all(part not in ("", ".") for part in value.rstrip("/").split("/"))


def _globs(value: object, empty_ok: bool) -> bool:
    return isinstance(value, list) and (empty_ok or bool(value)) and all(_glob_ok(v) for v in value)


def testing_table(root: Path) -> dict | None:
    """The `[testing]` settings with their defaults, or None without the table; a bad one is
    refused (CheckError) naming the setting."""
    try:
        written = settings_file(root)
        table = written.get("testing")
        files = map_file_entries(root, written)  # brief #2452: checked by their own setting
    except MapDirError as exc:
        raise CheckError(str(exc)) from None
    except (OSError, UnicodeDecodeError, ValueError):
        raise CheckError("agk.toml cannot be read (setting: testing)") from None
    if table is None:
        return None
    if isinstance(table, dict) and EVERY_SCRIPT in table:
        raise CheckError(EVERY_SCRIPT_RETIRED)
    if not isinstance(table, dict) or set(table) - KEYS:
        raise CheckError(
            "[testing] is a table of profile, always_full, map, budget_seconds, excluded, "
            "proof_regression, pr_tests, junit, workers, worker_memory_mb, parallel_command, "
            "tools_file, slow_suite_seconds, full_when_share, local_full, results_dir, keep_passed,"
            " keep_runs, rerun_alone, map_source, whole_tests, install_helpers and smoke"
            " (setting: testing)"
        )
    links = check_links(table.get("links", []), root)
    check_smoke(table.get("smoke", []))
    profile = table.get("profile", "balanced")
    if profile not in PROFILES:
        raise CheckError("the profile is fast, balanced or thorough (setting: testing.profile)")
    always_full = table.get("always_full", [])
    if not _globs(always_full, empty_ok=True):
        raise CheckError(
            "always_full must be a list of path globs inside the repository "
            "(setting: testing.always_full)"
        )
    mapped = check_map(table.get("map", [])) + check_map(files, MAP_DIR)
    budget = table.get("budget_seconds", DEFAULT_BUDGET)
    if isinstance(budget, bool) or not isinstance(budget, int) or budget <= 0:
        raise CheckError(
            "budget_seconds must be a whole number of seconds above 0 "
            "(setting: testing.budget_seconds)"
        )
    check_excluded(table.get("excluded", []))
    if not isinstance(table.get("proof_regression", False), bool):
        raise CheckError(
            "proof_regression must be true or false (setting: testing.proof_regression)"
        )
    if table.get("pr_tests", "full") not in PR_TESTS:
        raise CheckError("pr_tests is full or selected (setting: pr_tests)")
    if "junit" in table and not _glob_ok(table["junit"]):
        raise CheckError(
            "junit must be a file path relative to the run's folder (setting: testing.junit)"
        )
    workers = table.get("workers", 1)
    if workers != "auto" and (
        isinstance(workers, bool) or not isinstance(workers, int) or workers < 1
    ):
        raise CheckError('workers is "auto" or a whole number above 0 (setting: testing.workers)')
    share_mb = table.get("worker_memory_mb", DEFAULT_WORKER_MB)
    if isinstance(share_mb, bool) or not isinstance(share_mb, int) or share_mb < MIN_WORKER_MB:
        raise CheckError(
            "worker_memory_mb must be a whole number of megabytes, at least one hundred "
            "(setting: testing.worker_memory_mb)"
        )
    command = table.get("parallel_command", "x")
    if not isinstance(command, str) or not command.strip():
        raise CheckError("parallel_command must be a command (setting: testing.parallel_command)")
    if "tools_file" in table and not _folder_ok(table["tools_file"]):
        raise CheckError(
            "tools_file must be a file path inside the repository (setting: testing.tools_file)"
        )
    slow = table.get("slow_suite_seconds", DEFAULT_SLOW)
    if isinstance(slow, bool) or not isinstance(slow, int) or slow <= 0:
        raise CheckError(
            "slow_suite_seconds must be a whole number of seconds above 0 "
            "(setting: testing.slow_suite_seconds)"
        )
    share = table.get("full_when_share", DEFAULT_SHARE)
    if isinstance(share, bool) or not isinstance(share, int | float) or not 0 < share <= 1:
        raise CheckError(
            "full_when_share must be a number above 0 and at most 1 "
            "(setting: testing.full_when_share)"
        )
    local_full = table.get("local_full", LOCAL_FULL[0])
    if not isinstance(local_full, str) or local_full not in LOCAL_FULL:
        raise CheckError('local_full is "local" or "ci" (setting: testing.local_full)')
    quick = table.get("quick_selection", QUICK_SELECTIONS[0])
    if not isinstance(quick, str) or quick not in QUICK_SELECTIONS:
        raise CheckError(QUICK_SELECTION_REFUSED)
    if "results_dir" in table and not _folder_ok(table["results_dir"]):
        raise CheckError(
            "results_dir must be a folder path inside the repository (setting: testing.results_dir)"
        )
    if not isinstance(table.get("keep_passed", False), bool):
        raise CheckError("keep_passed must be true or false (setting: testing.keep_passed)")
    keep = table.get("keep_runs", DEFAULT_KEEP_RUNS)
    if isinstance(keep, bool) or not isinstance(keep, int) or keep < 1:
        raise CheckError("keep_runs must be a whole number above 0 (setting: testing.keep_runs)")
    if not isinstance(table.get("rerun_alone", False), bool):
        raise CheckError("rerun_alone must be true or false (setting: testing.rerun_alone)")
    hubs = table.get(HUB_SETTING, 1)
    if isinstance(hubs, bool) or not isinstance(hubs, int) or hubs < 1:
        raise CheckError(HUB_REFUSED)
    if PRE_MERGE in table:
        pre_merge_names(table, root)
    source = table.get("map_source", MAP_SOURCES[0])
    if not isinstance(source, str) or source not in MAP_SOURCES:
        raise CheckError("map_source is curated or generated (setting: testing.map_source)")
    whole = check_whole_tests(table[WHOLE_KEY], root) if WHOLE_KEY in table else []
    helpers = table.get(HELPERS_KEY, ["x"])
    if not isinstance(helpers, list) or not helpers:
        raise CheckError(HELPERS_BAD)
    if not all(isinstance(h, str) and HELPER_NAME.fullmatch(h) for h in helpers):
        raise CheckError(HELPERS_BAD)
    return {
        "profile": profile,
        "always_full": list(always_full),
        "map": mapped,
        "budget_seconds": budget,
        **({"map_dir": map_dir_of(written)} if "map_dir" in table else {}),
        **({"map_source": source} if "map_source" in table else {}),
        **({WHOLE_KEY: whole} if whole else {}),
        **({"links": links} if links else {}),
        **({HUB_SETTING: hubs} if HUB_SETTING in table else {}),
        **({HELPERS_KEY: list(helpers)} if HELPERS_KEY in table else {}),
    }


def check_map(entries: object, name: str = "testing.map") -> list[dict]:
    """`[testing] map`, or the same shape in the generated file or the `map_dir` files (NAME);
    a bad one is refused."""
    if not isinstance(entries, list):
        raise CheckError(
            f"map must be a list of {{ code = <glob>, tests = [<glob>, ...] }} (setting: {name})"
        )
    mapped = []
    for n, entry in enumerate(entries, 1):
        setting = f"{name}[{n}]"
        if not isinstance(entry, dict) or set(entry) - ENTRY_KEYS:
            raise CheckError(f"a map entry is a table of code and tests (setting: {setting})")
        if not _glob_ok(entry.get("code")):
            raise CheckError(
                f"the code of a map entry must be a path glob inside the repository "
                f"(setting: {setting}.code)"
            )
        if not _globs(entry.get("tests"), empty_ok=False):
            raise CheckError(
                f"the tests of a map entry must be a list of path globs inside the repository "
                f"(setting: {setting}.tests)"
            )
        mapped.append({"code": entry["code"], "tests": list(entry["tests"])})
    return mapped


def check_smoke(value: object) -> list[dict]:
    """`[testing] smoke` (SPEC-0044 rule 8): each entry a known kind, a non-empty list of path
    globs and a command, one entry per kind; a bad one is refused naming the setting, never its
    value."""
    if not isinstance(value, list):
        raise CheckError(SMOKE_BAD)
    kinds: list[str] = []
    for entry in value:
        if (
            not isinstance(entry, dict)
            or set(entry) != SMOKE_KEYS
            or entry["kind"] not in SMOKE_KINDS
            or entry["kind"] in kinds
            or not _globs(entry["code"], empty_ok=False)
            or not isinstance(entry["command"], str)
            or not entry["command"].strip()
        ):
            raise CheckError(SMOKE_BAD)
        kinds.append(entry["kind"])
    return [{"kind": e["kind"], "code": list(e["code"]), "command": e["command"]} for e in value]


def smoke_entries(root: Path) -> list[dict] | None:
    """`[testing] smoke`, None without the table or the key. The whole table is checked first, so
    a bad setting is refused (CheckError) as everywhere else."""
    if testing_table(root) is None or "smoke" not in config_source(root)["testing"]:
        return None
    return check_smoke(config_source(root)["testing"]["smoke"])


def check_links(value: object, root: Path) -> list[dict]:
    """The `links` entries; a malformed one, or one naming a level that does not exist, is refused
    naming the setting, never its value (SPEC-0055 rule 7)."""
    if not isinstance(value, list):
        raise CheckError(
            "links must be a list of { code = [<glob>, ...], run = [<area>:<level>, ...] } "
            "(setting: testing.links)"
        )
    known: set[str] = set()
    if value:
        for area in proof_areas(root) or []:
            known |= {f"{area['name']}:{level['name']}" for level in area_levels(area)}
    checked = []
    for n, entry in enumerate(value, 1):
        setting = f"testing.links[{n}]"
        if not isinstance(entry, dict) or set(entry) - LINK_KEYS:
            raise CheckError(f"a link is a table of code and run (setting: {setting})")
        if not _globs(entry.get("code"), empty_ok=False):
            raise CheckError(
                f"the code of a link must be a list of path globs inside the repository "
                f"(setting: {setting}.code)"
            )
        run = entry.get("run")
        if (
            not isinstance(run, list)
            or not run
            or not all(isinstance(r, str) and r in known for r in run)
        ):
            raise CheckError(
                f"the run of a link must name levels as <area>:<level> (setting: {setting}.run)"
            )
        checked.append({"code": list(entry["code"]), "run": list(run)})
    return checked


def check_whole_tests(value: object, root: Path) -> list[str]:
    """`[testing] whole_tests` (brief #1796 answer 1): a non-empty list of relative test file paths
    with `/`, no glob character, each a file of ROOT; else refused naming the setting, never a
    value."""
    names = whole_test_names(value)
    if not all((root / name).is_file() for name in names):
        raise CheckError(WHOLE_BAD)
    return names


def whole_test_names(value: object) -> list[str]:
    """The shape half of `check_whole_tests`, each name once: what the merge check refuses before
    its worktree exists (brief #1797 answer 1)."""
    if not isinstance(value, list) or not value:
        raise CheckError(WHOLE_BAD)
    for name in value:
        if not isinstance(name, str) or not _glob_ok(name) or any(c in name for c in "*?[]"):
            raise CheckError(WHOLE_BAD)
    return list(dict.fromkeys(value))


def check_pre_merge_tests(value: object) -> list[str]:
    """The `pre_merge_tests` names: a non-empty list of relative file paths inside the repository,
    no globs; a bad one is refused (CheckError) naming the setting, never its value."""
    if not isinstance(value, list) or not value:
        raise CheckError(PRE_MERGE_BAD)
    for name in value:
        if not isinstance(name, str) or not _glob_ok(name) or any(c in name for c in "*?[]"):
            raise CheckError(PRE_MERGE_BAD)
    return list(value)


def pre_merge_names(table: dict | None, tree: Path) -> list[str]:
    """The pre-merge test files of TABLE (a `[testing]` table, None without one) for the tree
    TREE: the key's names, each a file of TREE, else refused naming the setting; without the
    key, none (brief #667)."""
    if table is not None and PRE_MERGE in table:
        names = check_pre_merge_tests(table[PRE_MERGE])
        if not all((tree / name).is_file() for name in names):
            raise CheckError(PRE_MERGE_MISSING)
        return names
    return []


def pre_merge_tests(root: Path) -> list[str]:
    """`[testing] pre_merge_tests` of ROOT (the whole table checked first, a bad setting refused),
    or the default of `pre_merge_names`."""
    found = testing_table(root)
    return pre_merge_names(None if found is None else config_source(root)["testing"], root)


def check_excluded(value: object) -> list[str]:
    """The `excluded` entries, each `"<tag>: <reason>"` (a tag with no space or colon, then one
    line of reason); a malformed one is refused naming the setting, never its value."""
    if not isinstance(value, list):
        raise CheckError(
            'excluded must be a list of "<tag>: <reason>" texts (setting: testing.excluded)'
        )
    for n, entry in enumerate(value, 1):
        if not isinstance(entry, str) or EXCLUDED.fullmatch(entry.strip()) is None:
            raise CheckError(
                f'an excluded entry is one "<tag>: <reason>" text (setting: testing.excluded[{n}])'
            )
    return [entry.strip() for entry in value]


def excluded_entries(root: Path) -> list[str]:
    """The `[testing] excluded` entries in their order, [] without the table or the key. The whole
    table is checked first, so a bad setting is refused (CheckError) as everywhere else."""
    if testing_table(root) is None:
        return []
    return check_excluded(config_source(root)["testing"].get("excluded", []))


def proof_regression(root: Path) -> bool:
    """`[testing] proof_regression`, false without the table or the key. The whole table is
    checked first, so a bad setting is refused (CheckError) as everywhere else."""
    if testing_table(root) is None:
        return False
    return config_source(root)["testing"].get("proof_regression", False)


def pr_tests(root: Path) -> str:
    """`[testing] pr_tests`, `full` without the table or the key (brief #453, ADR-0242). The whole
    table is checked first, so a bad setting is refused (CheckError) as everywhere else."""
    if testing_table(root) is None:
        return "full"
    return config_source(root)["testing"].get("pr_tests", "full")


def junit_setting(root: Path) -> str | None:
    """`[testing] junit`, None without the table or the key. The whole table is checked first,
    so a bad setting is refused (CheckError) as everywhere else."""
    if testing_table(root) is None:
        return None
    return config_source(root)["testing"].get("junit")


def free_memory_mb() -> int | None:
    """The free memory in MB, read once per process (`MEMORY`), so that the `-n` of every run and
    prepush's line give one number; None when `available_memory()` cannot read it."""
    if "free" not in MEMORY:
        free = available_memory()
        MEMORY["free"] = None if free is None else free // MIB
    return MEMORY["free"]


def env_workers() -> int | None:
    """`AGK_TEST_WORKERS`, a whole number of at least 1, or None when it is not set; any other
    value is refused naming the variable, never the value (brief #1032 answer 3)."""
    value = os.environ.get(WORKERS_ENV)
    if value is None:
        return None
    if not re.fullmatch(r"[0-9]+", value) or int(value) < 1:
        raise CheckError(
            f"{WORKERS_ENV} must be a whole number of at least one (setting: {WORKERS_ENV})"
        )
    return int(value)


def workers_choice(root: Path) -> tuple[int, str]:
    """The workers of the run and why, as `workers_line` prints it (brief #1032, ADR-0441): 1
    without the table; `AGK_TEST_WORKERS` when it is set; a number of `workers` as written;
    `"auto"` the smaller of the CPU count and the free memory over `worker_memory_mb`, at least 1,
    and the CPU count when the memory cannot be read. The whole table is checked first, so a bad
    setting is refused (CheckError)."""
    if testing_table(root) is None:
        return 1, ""
    table = config_source(root)["testing"]
    forced = env_workers()
    if forced is not None:
        return forced, WORKERS_ENV
    workers = table.get("workers", 1)
    if workers != "auto":
        return workers, "setting: testing.workers"
    cpus = max(1, os.cpu_count() or 1)
    free = free_memory_mb()
    if free is None:
        return cpus, f"cpu {cpus}, free memory unknown"
    share = table.get("worker_memory_mb", DEFAULT_WORKER_MB)
    return (
        max(1, min(cpus, free // share)),
        f"cpu {cpus}, free memory {free} MB at {share} MB each",
    )


def workers_setting(root: Path) -> int:
    """`[testing] workers` as a number, 1 without the table or the key (`workers_choice`)."""
    return workers_choice(root)[0]


def workers_line(root: Path) -> str:
    """The one line prepush prints when it starts a parallel run (brief #1032 answer 4)."""
    workers, why = workers_choice(root)
    return f"tests: {workers} workers ({why})"


def parallel_command(root: Path) -> str | None:
    """`[testing] parallel_command`, None without the table or the key (checked first)."""
    if testing_table(root) is None:
        return None
    return config_source(root)["testing"].get("parallel_command")


def tools_file(root: Path) -> str | None:
    """`[testing] tools_file`, None without the table or the key (checked first, brief #1021)."""
    if testing_table(root) is None:
        return None
    return config_source(root)["testing"].get("tools_file")


def slow_suite_seconds(root: Path) -> int:
    """`[testing] slow_suite_seconds`, 600 without the table or the key (checked first)."""
    if testing_table(root) is None:
        return DEFAULT_SLOW
    return config_source(root)["testing"].get("slow_suite_seconds", DEFAULT_SLOW)


def local_full(root: Path) -> str:
    """`[testing] local_full`, `local` without the table or the key (checked first, brief #1031)."""
    if testing_table(root) is None:
        return LOCAL_FULL[0]
    return config_source(root)["testing"].get("local_full", LOCAL_FULL[0])


def quick_selection(root: Path) -> str:
    """`[testing] quick_selection`, `whole` without the table or the key (brief #2200, ADR-0910):
    `selected` makes `prepush.py --quick` also run a selection that is not full. The whole table is
    checked first, so a bad value is refused naming the setting."""
    if testing_table(root) is None:
        return QUICK_SELECTIONS[0]
    return config_source(root)["testing"].get("quick_selection", QUICK_SELECTIONS[0])


def full_when_share(root: Path) -> float:
    """`[testing] full_when_share`, 0.5 without the key; 1 without the table, where no selection
    runs (checked first, brief #980)."""
    if testing_table(root) is None:
        return 1.0
    return config_source(root)["testing"].get("full_when_share", DEFAULT_SHARE)


def rerun_alone(root: Path) -> bool:
    """`[testing] rerun_alone`, false without the table or the key (brief #670, ADR-0323). The
    whole table is checked first, so a malformed key is refused naming the setting."""
    if testing_table(root) is None:
        return False
    return config_source(root)["testing"].get("rerun_alone", False)


def run_folder_deprecation(root: Path) -> str | None:
    """SPEC-0046 rule 11: the deprecation line when `[testing]` sets one of the retired run-folder
    keys; None otherwise. The whole table is checked first, so a malformed key, or the retired
    `every_script_tests` (brief #1814), is still refused (CheckError) naming the setting."""
    if testing_table(root) is None:
        return None
    table = config_source(root)["testing"]
    return RUN_FOLDER_DEPRECATED if any(k in table for k in RUN_FOLDER_KEYS) else None


def durations_sums(output: str) -> dict[str, float] | None:
    """The seconds of each test file from pytest's durations table (`call`, `setup` and
    `teardown` lines summed by the file of the test id), or None when the output has no table."""
    sums: dict[str, float] | None = None
    for line in output.splitlines():
        if sums is None:
            if DURATIONS_HEAD.match(line.strip()):
                sums = {}
            continue
        if line.startswith("="):
            break
        found = DURATION_LINE.match(line)
        if found:
            sums[found.group(2)] = sums.get(found.group(2), 0.0) + float(found.group(1))
    return sums


class Unreadable(Exception):
    """A JUnit report that cannot be parsed, or that declares a document type."""


def junit_sums(data: bytes) -> dict[str, float]:
    """The seconds of each `testcase` of a JUnit report, by its `file` attribute or else its
    `classname`. A document type or entity declaration is refused, never expanded."""
    sums: dict[str, float] = {}

    def refuse(*_args) -> None:
        raise Unreadable

    def start(name: str, attrs: dict[str, str]) -> None:
        if name != "testcase":
            return
        try:
            seconds = float(attrs.get("time") or 0)
        except ValueError:
            raise Unreadable from None
        if not math.isfinite(seconds) or seconds < 0:
            raise Unreadable
        key = attrs.get("file") or attrs.get("classname") or "(no file)"
        sums[key] = sums.get(key, 0.0) + seconds

    parser = xml.parsers.expat.ParserCreate()
    parser.SetParamEntityParsing(xml.parsers.expat.XML_PARAM_ENTITY_PARSING_NEVER)
    parser.StartDoctypeDeclHandler = refuse
    parser.EntityDeclHandler = refuse
    parser.StartElementHandler = start
    try:
        parser.Parse(data, True)
    except xml.parsers.expat.ExpatError:
        raise Unreadable from None
    return sums


def report_files(folder: Path, junit: str, since: float | None = None) -> list[Path]:
    """The reports at `junit` in `folder`, sorted: one path, or every file a glob matches (Gradle
    writes a folder of them, SPEC-0055 rule 8). With `since`, only those written at or after it (a
    file older than the run is not this run's report)."""
    try:
        found = sorted(folder.glob(junit)) if any(c in junit for c in "*?[") else [folder / junit]
    except (OSError, ValueError):
        return []
    kept = []
    for report in found:
        try:
            if report.is_file() and (
                since is None or report.stat().st_mtime >= since - MTIME_SLACK
            ):
                kept.append(report)
        except OSError:
            continue
    return kept


def report_of(areas: list[dict] | None, run: str, default: str | None) -> str | None:
    """The report of the run named `<area>:<level>`: the level's `junit`, else DEFAULT, the
    `[testing] junit` (SPEC-0055 rule 8). A run with any other name has DEFAULT."""
    level = level_of(areas, run)
    return (level or {}).get("junit") or default


def level_of(areas: list[dict] | None, run: str) -> dict | None:
    """The level of the run named `<area>:<level>`, None for a run with any other name."""
    area_name, _, level_name = run.partition(":")
    for area in areas or []:
        if area["name"] == area_name:
            return next((x for x in area.get("levels", []) if x["name"] == level_name), None)
    return None


def measure(
    output: str, folder: Path, junit: str | None, since: float
) -> tuple[str, dict[str, float] | None, str | None]:
    """(source, seconds by file or None, the one line to print or None) of one test run: the
    JUnit reports at `junit` in `folder` written at or after `since`, else the durations table of
    `output`, else `unknown`."""
    if junit is not None:
        reports = report_files(folder, junit, since)
        if reports:
            seconds_of: dict[str, float] = {}
            try:
                if sum(r.stat().st_size for r in reports) > JUNIT_LIMIT:
                    raise Unreadable
                for report in reports:
                    for key, seconds in junit_sums(report.read_bytes()).items():
                        seconds_of[key] = seconds_of.get(key, 0.0) + seconds
            except (OSError, Unreadable):
                return "unknown", None, JUNIT_UNREADABLE
            return "junit", seconds_of, None
    sums = durations_sums(output)
    if sums is not None:
        return "durations", sums, None
    return "unknown", None, JUNIT_MISSING if junit is not None else None


def run_timing(
    output: str, folder: Path, junit: str | None, since: float
) -> tuple[dict, str | None]:
    """The `timing` object of a run in the prepush record (SPEC-0044 rule 3): `files` (path and
    seconds, slowest first, at most 50), `total_seconds` over every file and `source`; and the
    one line to print, or None."""
    source, sums, note = measure(output, folder, junit, since)
    if sums is None:
        return dict(UNKNOWN_TIMING, files=[]), note
    ranked = sorted(sums.items(), key=lambda kv: (-kv[1], kv[0]))[:TIMING_FILES]
    files = [{"path": p, "seconds": round(s, 3)} for p, s in ranked]
    return {"source": source, "total_seconds": round(sum(sums.values()), 3), "files": files}, note


def is_doc(path: str) -> bool:
    return path.endswith(".md") or path.startswith("docs/")


def doc_reader(root: Path, head: str):
    """Brief #1792 answer 2: a `*.md` file outside `docs/` is documentation only when no map entry
    covers it and no class of the protected-path list at HEAD holds it."""
    table = testing_table(root)
    globs = [e["code"] for e in map_entries(root, head, table)[0]] if table else []
    classes = read_list(show(root, head, PROTECTED) or "")
    installed = installed_paths(show(root, head, MANIFEST))

    def doc(path: str) -> bool:
        held = path in installed or any(
            path.startswith(c) if c.endswith("/") else path == c for c in classes
        )
        code = held or any(matches(path, g) for g in globs)
        return path.startswith("docs/") or (path.endswith(".md") and not code)

    return doc


def installed_paths(text: str | None) -> set[str]:
    """The paths of the install lists of a `kit/manifest.json` TEXT (as `parity.installed_paths`
    reads them), none when it is absent or does not parse (brief #1796 answer 3)."""
    try:
        data = json.loads(text) if text else {}
    except ValueError:
        return set()
    if not isinstance(data, dict):
        return set()
    paths: set[str] = set()
    for key in ("verbatim", "experimental", "rendered"):
        found = data.get(key) or []
        paths |= {p for p in found if isinstance(p, str)} if isinstance(found, list) else set()
    for found in (data.get("templates"), (data.get("adopt") or {}).get("templates")):
        paths |= {p for p in found if isinstance(p, str)} if isinstance(found, dict) else set()
    return paths


def _joined(parts: list[str]) -> str | None:
    """The path of a join's parts; a part with `*`, `?` or `{` ends it at the folder before it."""
    kept: list[str] = []
    for part in parts:
        if any(c in part for c in "*?{"):
            return "/".join(kept) + "/" if kept else None
        kept += [x for x in part.split("/") if x not in ("", ".")]
    return "/".join(kept) or None


def joined_paths(source: str) -> set[str]:
    """The paths a source names in parts (brief #1792 answer 1): a run of two or more quoted
    literals joined by `/`, and a path call whose arguments are all quoted literals."""
    runs = [m.group(0) for m in JOIN.finditer(source)] + [m.group(1) for m in CALL.finditer(source)]
    found = (_joined([a or b for a, b in LITERAL.findall(run)]) for run in runs)
    return {p for p in found if p}


def in_test_dirs(path: str, dirs: list[str]) -> bool:
    return any(d.strip("/") in ("", ".") or path.startswith(d.strip("/") + "/") for d in dirs)


def changed_files(root: Path, base: str, head: str) -> list[str]:
    """The paths changed between base and head, deletions included; a rename is both paths."""
    out = git(root, "diff", "-z", "--name-only", "--no-renames", base, head)
    return sorted(p for p in out.split("\0") if p)


def head_files(root: Path, head: str) -> list[str]:
    out = git(root, "ls-tree", "-r", "-z", "--name-only", head)
    return sorted(p for p in out.split("\0") if p)


def is_test_file(path: str, dirs: list[str], patterns: list[str]) -> bool:
    name = path.rsplit("/", 1)[-1]
    return in_test_dirs(path, dirs) and any(fnmatch.fnmatchcase(name, p) for p in patterns)


def _blobs(root: Path, head: str, paths: list[str]) -> list[tuple[str, str]]:
    """(path, text) of each of PATHS at HEAD, by one `git cat-file --batch`."""
    asked = [p for p in paths if "\n" not in p]
    proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "cat-file", "--batch"],
        cwd=root,
        input="".join(f"{head}:{p}\n" for p in asked).encode("utf-8"),
        capture_output=True,
    )
    if proc.returncode != 0:
        raise CheckError("git cat-file failed")
    out, at, found = proc.stdout, 0, []
    for path in asked:
        end = out.index(b"\n", at)
        fields = out[at:end].split(b" ")
        at = end + 1
        if len(fields) == 3 and fields[1] == b"blob":
            size = int(fields[2])
            found.append((path, out[at : at + size].decode("utf-8", "replace")))
            at += size + 1
    return found


def name_index(root: Path, head: str, tests: list[str]) -> dict[str, set[str]]:
    """Each path-like word of the test files at HEAD, and each folder it holds as `<folder>/`,
    with the test files that hold it."""
    index: dict[str, set[str]] = {}
    for test, source in _blobs(root, head, tests):
        for word in set(NAME_WORD.findall(source)) | joined_paths(source):
            word = word.removeprefix("./").rstrip(".")
            index.setdefault(word, set()).add(test)
            parts = word.split("/")
            for n in range(1, len(parts)):
                index.setdefault("/".join(parts[:n]) + "/", set()).add(test)
    return index


def tests_naming(path: str, index: dict[str, set[str]]) -> list[str]:
    """The test files that name PATH or its folder. A folder of one part is named only with its
    slash, because the bare word (`kit`, `config`) is ordinary prose."""
    folder = path.rpartition("/")[0]
    hits = set(index.get(path, ()))
    if folder:
        hits |= index.get(folder + "/", set())
        if "/" in folder:
            hits |= index.get(folder, set())
    return sorted(hits)


def covered_naming(path: str, index: dict[str, set[str]]) -> list[str]:
    """The test files that name PATH exactly, its joined-literal forms included: what a covered
    file adds (brief #2055 answer 1, ADR-0853); its folder words are not read."""
    return sorted(index.get(path, ()))


def sweeps(root: Path, head: str, tests: list[str], folders: set[str]) -> dict[str, list[str]]:
    """Of FOLDERS (each one of `SWEEP_FOLDERS`), the test files at HEAD that sweep it: a `*.py`
    glob call and the folder named as a path word (brief #2127 answer 1)."""
    found: dict[str, list[str]] = {f: [] for f in folders}
    for test, source in _blobs(root, head, tests):
        if not SWEEP_CALL.search(source):
            continue
        words = {w.removeprefix("./").rstrip("./") for w in NAME_WORD.findall(source)}
        words |= {w.rstrip("/") for w in joined_paths(source)}
        for folder in folders & words:
            found[folder].append(test)
    return found


def uncovered(root: Path, head: str = "HEAD") -> list[str]:
    """The tracked files that would make a `balanced` selection full: no entry covers them, no
    test names them and they are neither documentation, a test file nor `always_full`."""
    table = testing_table(root)
    if table is None:
        return []
    cfg = load_config(root)
    dirs, patterns = list(cfg["test_dirs"]), list(cfg["test_patterns"])
    files = head_files(root, head)
    index = name_index(root, head, [p for p in files if is_test_file(p, dirs, patterns)])
    globs = [e["code"] for e in map_entries(root, head, table)[0]] + table["always_full"]
    is_doc = doc_reader(root, head)
    return [
        p
        for p in files
        if not is_doc(p)
        and not is_test_file(p, dirs, patterns)
        and not any(matches(p, g) for g in globs)
        and not tests_naming(p, index)
    ]


def impact(root: Path, base: str, head: str) -> Impact:
    """The regression selection of base..head, with the map's source where it is set."""
    found = select(root, base, head)
    table = testing_table(root) or {}
    found.map_source = table.get("map_source")
    links = list(table.get("links", []))
    derived, found.link_notes = derived_links(root, head)
    links += derived
    if links:
        found.linked = linked_levels(links, changed_files(root, base, head))
        found.tracked = head_files(root, head) if found.linked else []
    return found


def current_map(root: Path, head: str) -> dict | None:
    """`.agk-test-map.toml` as data when its first line names HEAD's tree, else None."""
    try:
        text = (root / MAP_FILE).read_text(encoding="utf-8")
        table = tomllib.loads(text)
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    tree = git(root, "rev-parse", head + "^{tree}").strip()
    return table if text.split("\n", 1)[0] == f"# tree {tree}" else None


def generated_entries(root: Path, head: str) -> list[dict] | None:
    """The `[[testing.map]]` entries of HEAD's map file, None when it has no usable file."""
    table = current_map(root, head)
    section = None if table is None else table.get("testing", {})
    try:
        return check_map(section.get("map", []) if isinstance(section, dict) else None)
    except CheckError:
        return None


def map_entries(root: Path, head: str, table: dict) -> tuple[list[dict], list[str]]:
    """The entries a selection reads (SPEC-0055 rule 5, a union), and what it could not use."""
    if table.get("map_source") != "generated":
        return table["map"], []
    generated = generated_entries(root, head)
    if generated is None:
        return table["map"], [MAP_UNREAD]
    return [*table["map"], *generated], []


def derived_links(root: Path, head: str) -> tuple[list[dict], list[str]]:
    """The links of the `.agk-test-map.toml` of HEAD's tree, or the line that says it is not."""
    if not (root / MAP_FILE).is_file():
        return [], []  # nobody built one: nothing to read, whichever the map's source
    table = current_map(root, head)
    if table is None:
        return [], [MAP_STALE]
    return check_links(table.get("testing", {}).get("links", []), root), []


def linked_levels(links: list[dict], changed: list[str]) -> list[Linked]:
    """Each level a changed file's link names, once, in name order."""
    found: dict[str, Linked] = {}
    for link in links:
        for path in changed:
            glob = next((g for g in link["code"] if matches(path, g)), None)
            if glob is not None:
                for name in link["run"]:
                    found.setdefault(name, Linked(name, path, glob))
    return [found[name] for name in sorted(found)]


def select(root: Path, base: str, head: str) -> Impact:
    """The regression selection of base..head (git and files only, nothing run)."""
    table = testing_table(root)
    if table is None:
        return Impact(False, None, True, NO_TABLE)
    profile = table["profile"]
    changed = changed_files(root, base, head)
    hit = next(((g, p) for p in changed for g in table["always_full"] if matches(p, g)), None)
    is_doc = doc_reader(root, head)
    held = installed_changes(root, base, head, changed) if HELPERS_KEY in table else []
    if changed and not hit and not held and all(is_doc(p) for p in changed):
        return Impact(True, profile, False, None, docs_only=True)
    cfg = load_config(root)
    dirs, patterns = list(cfg["test_dirs"]), list(cfg["test_patterns"])
    tests = [p for p in head_files(root, head) if is_test_file(p, dirs, patterns)]
    entries, map_notes = map_entries(root, head, table)
    chosen: dict[str, Selected] = {}
    unmapped: list[str] = []
    named: dict[str, int] = {}
    index: dict[str, set[str]] | None = None
    for path in changed:
        guarded = False
        covering = [e for e in entries if matches(path, e["code"])]
        for entry in covering:
            for test in tests:
                if any(matches(test, g) for g in entry["tests"]):
                    guarded = True
                    if test not in chosen:
                        chosen[test] = Selected(test, path, entry["code"], list(entry["tests"]))
        # A file that no entry covers, or whose entries select no existing test file, is
        # unmapped; only a real test file (the change's own test) and documentation are not.
        if path == CONFIG and not guarded and not covering:
            only = map_only_tests(root, base, head, tests)
            if only is not None:  # brief #1198: not unmapped, only the tests the map changed
                for test in only:
                    chosen.setdefault(test, Selected(test, path, MAP_ONLY, []))
                continue
        if not guarded and not covering and in_map_dir(path, table.get("map_dir")):
            only = map_file_tests(root, (base, head), path, tests)
            if only is not None:  # brief #2452 answer 5: as brief #1198 for agk.toml
                for test in only:
                    chosen.setdefault(test, Selected(test, path, MAP_FILE_ONLY, []))
                continue
        if not guarded and not is_doc(path) and not is_test_file(path, dirs, patterns):
            unmapped.append(path)
            if profile == "balanced" and not hit and not covering:  # SPEC-0055 rule 6
                index = name_index(root, head, tests) if index is None else index
                naming = tests_naming(path, index)
                named[path] = len(naming)
                for test in naming:
                    chosen.setdefault(test, Selected(test, path, NAMED, []))
        elif guarded and profile == "balanced" and not hit and not is_doc(path):
            # Brief #1649, ADR-0692: a covered file also selects the tests that name it, so a
            # test its entry forgot still runs; a test already chosen keeps its reason, and the
            # change's own test files are not added (they run as the pull request's own tests).
            # Brief #2055, ADR-0853: its exact path only, never its folder words.
            index = name_index(root, head, tests) if index is None else index
            for test in covered_naming(path, index):
                if test not in changed:
                    chosen.setdefault(test, Selected(test, path, NAMED, []))
    if not hit and profile != "thorough":
        swept = {p: p.rpartition("/")[0] for p in changed if p.endswith(".py")}
        folders = {f for f in swept.values() if f in SWEEP_FOLDERS}
        found_sweeps = sweeps(root, head, tests, folders) if folders else {}
        for path, folder in swept.items():
            for test in found_sweeps.get(folder, []):
                chosen.setdefault(test, Selected(test, path, SWEEP, []))
    stripped_copy(changed, tests, (dirs, patterns), chosen)
    counts: dict[str, tuple[int, int]] = {}
    hubs: dict[str, int] = {}
    if not hit and profile != "thorough":
        counts = add_importers(
            root,
            head,
            changed,
            entries,
            tests,
            chosen,
            (dirs, patterns),
            (table.get(HUB_SETTING), hubs),
        )
    whole = [t for t in table.get(WHOLE_KEY, []) if t in tests] if changed else []
    for test in whole:  # brief #1796 answer 2: after every other step; only adds
        chosen.setdefault(test, Selected(test, changed[0], WHOLE, []))
    readers = helper_readers(root, head, tests, table[HELPERS_KEY]) if held else []
    for test in readers:  # brief #2161 answer 3: under every profile; only adds
        chosen.setdefault(test, Selected(test, held[0], INSTALLED, []))
    selected = [chosen[t] for t in sorted(chosen)]
    reason = None
    if hit:
        reason = f"always_full {hit[0]} matches {hit[1]}"
    elif profile == "thorough":
        reason = "profile thorough"
    elif profile == "balanced" and any(not named.get(p) for p in unmapped):
        count = sum(1 for p in unmapped if not named.get(p))
        reason = f"profile balanced: {count} unmapped {'file' if count == 1 else 'files'}"
    found = Impact(True, profile, reason is not None, reason, selected, unmapped, named=named)
    found.whole = sorted(whole)
    found.map_notes = map_notes
    found.counts = counts
    found.hubs = hubs
    found.installed = {p: len(readers) for p in held}
    return found


def installed_changes(root: Path, base: str, head: str, changed: list[str]) -> list[str]:
    """The CHANGED files of the installed set (brief #2161 answer 1): listed by `kit/manifest.json`
    (`verbatim`, a `templates` value, `snapshot`, a `/` entry a folder) at HEAD or, for a file the
    change deleted, at BASE, or under `kit/templates/` or `config/forms/`."""
    files: set[str] = set()
    folders = list(INSTALLED_FOLDERS)
    for rev in (base, head):
        try:
            data = json.loads(show(root, rev, MANIFEST) or "{}")
        except ValueError:
            data = {}
        data = data if isinstance(data, dict) else {}
        templates = data.get("templates")
        listed = [
            *(templates.values() if isinstance(templates, dict) else []),
            *(
                e
                for k in ("verbatim", "snapshot")
                if isinstance(data.get(k), list)
                for e in data[k]
            ),
        ]
        for entry in listed:
            if isinstance(entry, str):
                (folders.append if entry.endswith("/") else files.add)(entry)
    return [p for p in changed if p in files or p.startswith(tuple(folders))]


def helper_readers(root: Path, head: str, tests: list[str], helpers: list[str]) -> list[str]:
    """The TESTS at HEAD that import one of HELPERS or take one as a fixture argument, read by
    `ast` (no import, no run), so a name in a string or a comment is not a use (brief #2161).
    One read per commit, test list and helper list in a process (a caller may select often)."""
    sha = git(root, "rev-parse", head + "^{commit}").strip()
    return list(_readers(root, sha, tuple(tests), tuple(helpers)))


@cache
def _readers(root: Path, sha: str, tests: tuple[str, ...], helpers: tuple[str, ...]) -> tuple:
    wanted = set(helpers)
    found = []
    for test, source in _blobs(root, sha, list(tests)):
        try:
            tree = ast.parse(source)
        except (SyntaxError, ValueError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                used = {a.name for a in node.names}
            elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                args = node.args
                used = {a.arg for a in [*args.posonlyargs, *args.args, *args.kwonlyargs]}
            else:
                continue
            if used & wanted:
                found.append(test)
                break
    return tuple(sorted(found))


def stripped_copy(
    changed: list[str], tests: list[str], where: tuple[list[str], list[str]], chosen: dict
) -> None:
    """Add `STRIPPED_TEST` to CHOSEN when the head has it and a changed path (added, edited,
    renamed or deleted) is a test file under `KIT_TESTS` (brief #1648). Only adds."""
    if STRIPPED_TEST not in tests:
        return
    hit = next((p for p in changed if p.startswith(KIT_TESTS) and is_test_file(p, *where)), None)
    if hit is not None:
        chosen.setdefault(STRIPPED_TEST, Selected(STRIPPED_TEST, hit, STRIPPED, []))


def _map_split(text: str | None) -> tuple[dict, set[tuple[str, str]]] | None:
    """`agk.toml` without its `[[testing.map]]` entries, and their (code, test) pairs; None when
    it does not parse or its map is not a list of tables."""
    if text is None:
        return None
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return None
    testing = data.get("testing")
    if not isinstance(testing, dict):
        return None
    entries = testing.get("map", [])
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        return None
    rest = {**data, "testing": {k: v for k, v in testing.items() if k != "map"}}
    pairs = {
        (repr(e.get("code")), t)
        for e in entries
        for t in e.get("tests") or []
        if isinstance(t, str)
    }
    return rest, pairs


def map_only_tests(root: Path, base: str, head: str, tests: list[str]) -> list[str] | None:
    """When every difference of `agk.toml` between BASE and HEAD lies inside `[[testing.map]]`
    entries, the head's test files whose names were added, removed or moved there, and each one
    named `MAP_INFRA` (brief #1198, ADR-0509); None otherwise, and today's rule holds."""
    ends = []
    for rev in (base, head):
        found = _blobs(root, rev, [CONFIG])
        ends.append(_map_split(found[0][1] if found else None))
    if ends[0] is None or ends[1] is None or ends[0][0] != ends[1][0]:
        return None
    return _named_tests({t for _code, t in ends[0][1] ^ ends[1][1]}, tests)


def _named_tests(names: set[str], tests: list[str]) -> list[str]:
    """The TESTS that a changed map name matches, and each one named `MAP_INFRA`."""
    return [
        t for t in tests if t.rsplit("/", 1)[-1] == MAP_INFRA or any(matches(t, g) for g in names)
    ]


def in_map_dir(path: str, folder: str | None) -> bool:
    """PATH is a `*.toml` file directly in the `[testing] map_dir` FOLDER (brief #2452)."""
    rest = path.removeprefix(f"{folder}/") if folder else path
    return rest != path and "/" not in rest and rest.endswith(".toml")


def _map_file_pairs(text: str | None) -> set[tuple[str, str]] | None:
    """The (code, test) pairs of a map file's text, none for an absent file; None when it does
    not parse or is not a list of `[[map]]` tables."""
    if text is None:
        return set()
    try:
        data = tomllib.loads(text.removeprefix("\ufeff"))
    except tomllib.TOMLDecodeError:
        return None
    entries = data.get("map", [])
    if set(data) - {"map"} or not isinstance(entries, list):
        return None
    if not all(isinstance(e, dict) for e in entries):
        return None
    return {
        (repr(e.get("code")), t)
        for e in entries
        for t in e.get("tests") or []
        if isinstance(t, str)
    }


def map_file_tests(
    root: Path, ends: tuple[str, str], path: str, tests: list[str]
) -> list[str] | None:
    """Brief #2452 answer 5: the head's test files whose names a map file PATH added, removed or
    moved between the two ENDS, and each one named `MAP_INFRA`; None when either end does not
    parse, and today's rule holds."""
    pairs = []
    for rev in ends:
        found = _blobs(root, rev, [path])
        pairs.append(_map_file_pairs(found[0][1] if found else None))
    if pairs[0] is None or pairs[1] is None:
        return None
    return _named_tests({t for _code, t in pairs[0] ^ pairs[1]}, tests)


def add_importers(
    root: Path,
    head: str,
    changed: list[str],
    entries: list[dict],
    tests: list[str],
    chosen: dict[str, Selected],
    where: tuple[list[str], list[str]],
    hub: tuple[int | None, dict[str, int]] = (None, {}),
) -> dict[str, tuple[int, int]]:
    """Add to CHOSEN the tests of each file that imports a changed code file, one level (brief #878
    answer 2), and give each such file's (tests, tests by importers). Only adds. With a limit in
    HUB, a file with more importers that are not test files is a hub: only the test files that
    import it are added, and it is recorded in HUB's dict with that count (ADR-0853)."""
    from test_map import importers_of  # test_map imports this module at its top

    dirs, patterns = where
    code = [p for p in changed if not is_doc(p) and not is_test_file(p, dirs, patterns)]
    if not code:
        return {}
    found = importers_of(root, head, code)
    counts: dict[str, tuple[int, int]] = {}
    limit, hubs = hub
    for path in code:
        own = {t for e in entries if matches(path, e["code"]) for t in entry_tests(e, tests)}
        by_importers: set[str] = set()
        scripts = [i for i in found.get(path, ()) if not is_test_file(i, dirs, patterns)]
        if limit is not None and len(scripts) > limit:
            hubs[path] = len(scripts)
        for importer in sorted(found.get(path, ())):
            if path in hubs and importer in scripts:
                continue  # a hub: its importer scripts' map tests are not added
            if is_test_file(importer, dirs, patterns):
                brought = {importer}
                why = IMPORTER
            else:
                brought = {
                    t
                    for e in entries
                    if matches(importer, e["code"])
                    for t in entry_tests(e, tests)
                }
                why = importer
            for test in sorted(brought):
                by_importers.add(test)
                chosen.setdefault(test, Selected(test, path, IMPORTER, [why]))
        counts[path] = (len(own | by_importers), len(by_importers - own))
    return counts


def entry_tests(entry: dict, tests: list[str]) -> list[str]:
    return [t for t in tests if any(matches(t, g) for g in entry["tests"])]


def is_test_infrastructure(entry: str) -> bool:
    """Whether an `always_full` glob names the test system: by its path, or by its file name, which
    must be a name of the list and not a wider wildcard (brief #878 answer 1)."""
    if entry in INFRA_PATHS:
        return True
    name = entry.rstrip("/").rsplit("/", 1)[-1]
    if name in ("", "*", "**") or entry.endswith("/"):
        return False
    return any(name == p or fnmatch.fnmatchcase(name, p) for p in INFRA_NAMES)


def code_and_comment(line: str) -> tuple[str, str]:
    """A TOML line split at the `#` that starts its comment, one inside a string being text."""
    quote = ""
    for at, char in enumerate(line):
        if quote:
            quote = "" if char == quote else quote
        elif char in "\"'":
            quote = char
        elif char == "#":
            return line[:at], line[at:]
    return line, ""


def full_reasons(text: str) -> list[bool]:
    """For each entry of the `always_full` list of a config TEXT, in order, whether an adjacent
    `# full: <reason>` comment stands on its line or on the comment line just above it."""
    in_table, in_list, depth, carried, reasons = False, False, 0, False, []
    for raw in text.splitlines():
        code, comment = code_and_comment(raw)
        head = code.strip()
        if not in_list:
            if head.startswith("["):
                in_table = head in TESTING_HEADS
                continue
            if not in_table or FULL_KEY.match(code) is None:
                continue
            in_list, code = True, code.split("=", 1)[1]
        named = re.findall(r"\"(?:[^\"\\]|\\.)*\"|'[^']*'", code)
        has_reason = FULL_REASON.search(comment) is not None
        if not named and not code.strip("[], \t") and comment:
            carried = has_reason  # a comment line: it speaks for the next entry only
        else:
            reasons += [has_reason or carried] * len(named)
            carried = False
        without_strings = re.sub(r"\"(?:[^\"\\]|\\.)*\"|'[^']*'", "", code)
        depth += without_strings.count("[") - without_strings.count("]")
        if depth <= 0:
            break
    return reasons


def always_full_problems(root: Path) -> list[str]:
    """The `always_full` entries that are not test infrastructure and have no adjacent reason, each
    by its place (brief #878 answer 3); none without the table. A bad table is refused."""
    table = testing_table(root)
    if table is None or not table["always_full"]:
        return []
    source = next((f for f in (root / "agk.toml", root / "pyproject.toml") if f.is_file()), None)
    text = source.read_text(encoding="utf-8") if source is not None else ""
    reasons = full_reasons(text)
    return [
        f"testing.always_full[{n}] is not test infrastructure and has no adjacent "
        f'"# full: <reason>" comment ({FULL_RULE}, setting: testing.always_full)'
        for n, entry in enumerate(table["always_full"], 1)
        if not is_test_infrastructure(entry) and not (n <= len(reasons) and reasons[n - 1])
    ]


def text(found: Impact) -> list[str]:
    """The `regression` section of the test plan."""
    if found.full:
        lines = [f"regression: full ({found.reason})"]
    elif found.docs_only:
        lines = ["regression: nothing selected (only documentation changed)"]
    elif not found.selected:
        lines = ["regression: nothing selected"]
    else:
        count = len(found.selected)
        noun = "test file" if count == 1 else "test files"
        lines = [f"regression: {count} {noun} selected"]
        lines.extend(file_line(s) for s in found.selected if s.code != WHOLE)
        lines.extend(
            f"selected: {path} -> {k} tests "
            + (
                f"(hub: {found.hubs[path]} importers, importers not expanded; "
                f"setting: testing.{HUB_SETTING})"
                if path in found.hubs
                else f"({j} by importers)"
            )
            for path, (k, j) in sorted(found.counts.items())
            if k
        )
    links = [f"link: {k.run} ({k.changed} matches code {k.code})" for k in found.linked]
    whole = [] if found.full else [f"whole: {t}" for t in found.whole]
    held = [f"installed: {p} -> {k} readers" for p, k in found.installed.items()]
    held = [] if found.full else held
    return map_lines(found) + lines + links + unmapped_lines(found) + whole + held


def file_line(s: Selected) -> str:
    """Why a test file of the selection runs."""
    if s.code == NAMED:
        return f"  file: {s.test} (names {s.changed})"
    if s.code == SWEEP:
        return f"  file: {s.test} (sweeps the folder of {s.changed})"
    if s.code == INSTALLED:
        return f"  file: {s.test} (reads the installed set: {s.changed})"
    if s.code in (MAP_ONLY, MAP_FILE_ONLY):
        return f"  file: {s.test} ({s.code})"
    if s.code == STRIPPED:
        return f"  file: {s.test} ({STRIPPED}: {s.changed})"
    if s.code == IMPORTER:
        through = s.tests[0]
        return (
            f"  file: {s.test} (imports {s.changed})"
            if through == IMPORTER
            else f"  file: {s.test} ({through} imports {s.changed})"
        )
    return f"  file: {s.test} ({s.changed} matches code {s.code}, tests {', '.join(s.tests)})"


def map_lines(found: Impact) -> list[str]:
    """The line that leads a selection in a repository that sets `map_source` (SPEC-0055 rule 1)."""
    source = [] if found.map_source is None else [f"tests: map {found.map_source}"]
    return source + found.map_notes


def machine_env() -> str:
    """The environments this machine has: the text of `AGK_TEST_ENV` (SPEC-0055 rule 4)."""
    return os.environ.get(TEST_ENV, "")


def level_groups(
    area: dict, paths: list[str], event: str, env: str
) -> tuple[list[dict], list[str]]:
    """PATHS of AREA by level for EVENT: the groups to run (`label`, `level`, `files`) and the lines
    of what does not run. A file belongs to the first level that matches it (SPEC-0055 rule 3); one
    in no level is refused naming the setting; ENV is the comma-separated `AGK_TEST_ENV`."""
    have = {name.strip() for name in env.split(",") if name.strip()}
    levels = area_levels(area)
    placed: dict[str, list[str]] = {}
    for path in paths:
        level = next((x for x in levels if is_test_file(path, x["dirs"], x["patterns"])), None)
        if level is None:
            raise CheckError(
                f"a test file of an area is in no level (setting: proof.{area['name']}.levels)"
            )
        placed.setdefault(level["name"], []).append(path)
    groups: list[dict] = []
    notes: list[str] = []
    for level in levels:
        if level["name"] not in placed:
            continue
        label = f"{area['name']}:{level['name']}"
        absent = next((name for name in level["env"] if name not in have), None)
        if event not in level["when"]:
            notes.append(f"tests: {label} runs on {', '.join(level['when'])}")
        elif absent is not None:
            notes.append(f"not run: {label} (env {absent})")
        else:
            groups.append({"label": label, "level": level, "files": placed[level["name"]]})
    return groups, notes


def in_level(path: str, levels: list[dict], level: dict) -> bool:
    """Whether LEVEL is the first of LEVELS to hold test file PATH (SPEC-0055 rule 3)."""
    first = next((x for x in levels if is_test_file(path, x["dirs"], x["patterns"])), None)
    return first is level


def link_groups(
    found: Impact, areas: list[dict] | None, ran: set[str], env: str
) -> tuple[list[dict], list[str]]:
    """The levels FOUND's links add to the runs named RAN (SPEC-0055 rule 7), each with `label`,
    `level`, `files`, `reason` and `failed`, and the lines of what does not run. A `{files}` level
    takes the selected tests of that level, else all of it; with an environment absent the level is
    `not run`, and in CI (`CI` set) a group that must fail the step (Q-S0055-8)."""
    have = {name.strip() for name in env.split(",") if name.strip()}
    groups: list[dict] = []
    notes = list(found.link_notes)
    for link in found.linked:
        area_name, _, level_name = link.run.partition(":")
        area = next(a for a in areas or [] if a["name"] == area_name)
        if link.run in ran or (not area.get("levels") and area_name in ran):
            continue  # the selection already runs this level
        levels = area_levels(area)
        level = next(x for x in levels if x["name"] == level_name)
        reason = f"{LINK_REASON}{link.changed} matches code {link.code}"
        absent = next((name for name in level["env"] if name not in have), None)
        if absent is not None:
            notes.append(f"not run: {link.run} (env {absent})")
            if os.environ.get("CI"):
                groups.append(
                    {
                        "label": link.run,
                        "level": level,
                        "files": [],
                        "reason": LINK_ABSENT,
                        "failed": True,
                    }
                )
            continue

        selected = [] if found.full else [s.test for s in found.selected]
        files = [p for p in selected if in_level(p, levels, level)]
        files = files or [p for p in found.tracked if in_level(p, levels, level)]
        if files or "{files}" not in level["command"]:
            groups.append(
                {
                    "label": link.run,
                    "level": level,
                    "files": files,
                    "reason": reason,
                    "failed": False,
                }
            )
        else:
            notes.append(f"not run: {link.run} (no test file)")
    return groups, notes


def unmapped_lines(found: Impact) -> list[str]:
    """One line per unmapped file: with the count of the tests that name it where that was
    looked up (SPEC-0055 rule 6), else the line of a file that is only listed."""
    return [
        f"unmapped: {p} -> {found.named[p]} tests that name it"
        if p in found.named
        else f"unmapped (no [testing] map entry covers it): {p}"
        for p in found.unmapped
    ]
