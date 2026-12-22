"""No kit test reads the clock at import (brief #2577 answer 6, ADR-1048; REQ-071).

A value read from the clock when a test file is collected is the day of the collection, not of the
run: a run that crosses midnight UTC then compares two days (main 843483c3, 2026-12-22). This check
lists every read of `datetime.now`, `datetime.utcnow`, `datetime.today`, `date.today` or `time.time`
that runs at import in `tests/kit` and `tests/kit_dev`, and fails on any. A read inside a function
body runs when the test runs and is allowed. Invented sources for the tests of the check; no network.
"""

from __future__ import annotations

import ast
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parents[2]
FOLDERS = ("tests/kit", "tests/kit_dev")
CLOCKS = ("datetime.now", "datetime.utcnow", "datetime.today", "date.today", "time.time")


def dotted(node: ast.AST) -> str:
    """`a.b.c` for a name or an attribute chain, else an empty string."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        head = dotted(node.value)
        return f"{head}.{node.attr}" if head else ""
    return ""


def import_time(node: ast.AST):
    """The nodes that run when the module is imported: function and lambda bodies are left out;
    their decorators and default values run at import and are kept."""
    yield node
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        args = node.args
        for child in (*node.decorator_list, *args.defaults, *args.kw_defaults):
            if child is not None:
                yield from import_time(child)
        return
    if isinstance(node, ast.Lambda):
        for child in (*node.args.defaults, *node.args.kw_defaults):
            if child is not None:
                yield from import_time(child)
        return
    for child in ast.iter_child_nodes(node):
        yield from import_time(child)


def clock_reads(source: str) -> list[tuple[int, str]]:
    """(line, call) for each read of the clock that runs at import of SOURCE."""
    found = []
    for node in import_time(ast.parse(source)):
        if isinstance(node, ast.Call):
            name = dotted(node.func)
            if any(name == c or name.endswith("." + c) for c in CLOCKS):
                found.append((node.lineno, name))
    return sorted(found)


def kit_test_reads(root: Path = KIT_ROOT) -> list[str]:
    """`path:line call` for every import-time clock read in the kit's test folders."""
    lines = []
    for folder in FOLDERS:
        for path in sorted((root / folder).rglob("*.py")):
            rel = path.relative_to(root).as_posix()
            text = path.read_text(encoding="utf-8")
            lines += [f"{rel}:{n} {call}" for n, call in clock_reads(text)]
    return lines


def test_req071_a_module_level_read_of_each_clock_is_found():
    """REQ-071: brief #2577 answer 6, each named clock read at module level is listed."""
    source = (
        "import time\nfrom datetime import UTC, date, datetime\n"
        "A = datetime.now(UTC)\nB = date.today()\nC = time.time()\n"
        "D = datetime.utcnow()\nE = datetime.today()\n"
    )
    assert clock_reads(source) == [
        (3, "datetime.now"),
        (4, "date.today"),
        (5, "time.time"),
        (6, "datetime.utcnow"),
        (7, "datetime.today"),
    ]


def test_req071_a_qualified_read_is_found():
    """REQ-071: brief #2577 answer 6, `datetime.datetime.now` is a clock read too."""
    assert clock_reads("import datetime\nDAY = datetime.datetime.now().date()\n") == [
        (2, "datetime.datetime.now")
    ]


def test_req071_a_read_inside_a_test_runs_at_run_time_and_is_allowed():
    """REQ-071: brief #2577 answer 2, a test that wants the real clock reads it inside the test."""
    source = (
        "from datetime import UTC, datetime\n"
        "def test_x():\n    day = datetime.now(UTC)\n"
        "async def test_y():\n    return datetime.now(UTC)\n"
        "LATER = lambda: datetime.now(UTC)\n"
        "class T:\n    def test_z(self):\n        return datetime.now(UTC)\n"
    )
    assert clock_reads(source) == []


def test_req071_reads_in_a_class_body_a_default_or_a_decorator_run_at_import():
    """REQ-071: brief #2577 answer 6, a class body, a default value and a decorator run at import."""
    source = (
        "import time\nfrom datetime import date\n"
        "class T:\n    DAY = date.today()\n"
        "def f(at=time.time()):\n    return at\n"
        "@mark(date.today())\ndef test_g():\n    pass\n"
    )
    assert clock_reads(source) == [(4, "date.today"), (5, "time.time"), (7, "date.today")]


def test_req071_the_kit_reads_every_test_folder(tmp_path):
    """REQ-071: brief #2577 answer 6, both folders are read and each read is named by path and line."""
    for folder in FOLDERS:
        (tmp_path / folder / "deep").mkdir(parents=True)
        (tmp_path / folder / "deep" / "test_a.py").write_text(
            "import time\nNOW = time.time()\n", encoding="utf-8"
        )
    assert kit_test_reads(tmp_path) == [
        "tests/kit/deep/test_a.py:2 time.time",
        "tests/kit_dev/deep/test_a.py:2 time.time",
    ]


def known(reads: list[str]) -> list[str]:
    """`path call` of each read, its line left out so that an edit above it moves nothing."""
    return sorted(f"{r.split(':')[0]} {r.split()[-1]}" for r in reads)


def test_req071_a_read_is_known_by_its_path_and_call_not_its_line():
    """REQ-071: brief #2577 answer 6, the known list names a read without its line."""
    assert known(["tests/kit/b.py:9 time.time", "tests/kit/a.py:3 date.today"]) == [
        "tests/kit/a.py date.today",
        "tests/kit/b.py time.time",
    ]


def test_req071_no_new_kit_test_reads_the_clock_at_import():
    """REQ-071: brief #2577 answer 6, the class stays closed: a new import-time read fails.

    KNOWN lists the reads found when the check was added (outside brief #2577's files); it only
    shrinks: a read fixed in its file is taken off, and an entry that is no longer found fails too."""
    reads = kit_test_reads()
    new = [r for r in reads if known([r])[0] not in KNOWN]
    assert new == [], "a test reads the clock at import (read it inside the test): " + "; ".join(new)
    gone = sorted(set(KNOWN) - set(known(reads)))
    assert gone == [], "take these off KNOWN in tests/kit/test_clock_reads.py: " + "; ".join(gone)


KNOWN = [
    "tests/kit/test_github_read_budget.py datetime.now",
    "tests/kit/test_lock_queue_runner.py datetime.now",
    "tests/kit/test_memory_writes.py datetime.now",
    "tests/kit/test_parts_step.py datetime.datetime.now",
    "tests/kit/test_session_tidy.py time.time",
]
