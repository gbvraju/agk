"""Kit tests: a part's `(verify)` mark gives way to the locked version (brief #2692, ADR-1094;
SPEC-0072 rules 4 and 11; REQ-079 AC1, REQ-076).

Once a lock pins a chosen part, `pins.notes` warns on a mark left in the Accepted stack record or
in `docs/parts.md`, naming the path class and never a value; `pins.py locked` prints the locked
versions; the foundation brief says to clear the marks; `check_adrs.py` lets an Accepted stack
record lose a mark and nothing else, and such an edit covers no protected change. Invented names
under a temporary root (example.com); no network.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest
from test_foundation_kind import foundation_plan
from test_parts_step import HEAD, row, write_record
from test_pins import (
    KIT_ROOT,
    NODE_PARTS,
    PINS,
    PY_PARTS,
    STACK,
    node_project,
    project,
    python_project,
    record,
    run,
)

sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))

import check_adrs  # noqa: E402
import personal  # noqa: E402
import plan_intake  # noqa: E402
import run_gates  # noqa: E402
from gates import pins  # noqa: E402

MARK = "(verify)"
SAID = "a part is still marked (verify) after the lock pins it"
IN_STACK = f"{SAID} (path class: docs/adr/)"
IN_PARTS = f"{SAID} (path class: docs/parts.md)"
FASTAPI = "Parts: python 3.12.7 PSF-2.0 (verify), FastAPI 0.170.8 MIT (verify)."
SKILL = KIT_ROOT / "skills" / "stack" / "SKILL.md"


@pytest.fixture(autouse=True)
def no_base(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("AGK_BASE", "GITHUB_BASE_REF", "CI"):
        monkeypatch.delenv(name, raising=False)


def uv_project(tmp: Path, parts: str = FASTAPI, lock: bool = True) -> Path:
    root = project(tmp, record(a_parts=parts, status="Accepted", chosen="Option A"))
    (root / "pyproject.toml").write_text(
        '[project]\nname = "sample"\nversion = "0.0.0"\ndependencies = ["fastapi==0.170.8"]\n',
        encoding="utf-8",
    )
    if lock:
        (root / "uv.lock").write_text(
            'version = 1\n\n[[package]]\nname = "fastapi"\nversion = "0.170.8"\n'
            'source = { registry = "https://example.com/simple" }\n',
            encoding="utf-8",
        )
    return root


def rows_of(root: Path) -> list[tuple[object, str]]:
    names = ("pins", "warn pins")
    return [row for row in run_gates.results(root) if row[1].startswith(names)]


# --- answer 2: the warning ----------------------------------------------------------------------


def test_req079_ac1_a_mark_left_after_the_lock_warns_and_holds_nothing(tmp_path, capsys) -> None:
    """REQ-079 AC1: answers 2 and 7."""
    root = uv_project(tmp_path)
    assert pins.notes(root, {}) == [IN_STACK]
    assert pins.check(root, {}) == []
    assert rows_of(root) == [
        (run_gates.NOTE, f"warn pins: {IN_STACK}"),
        (run_gates.HELD, "pins: 1 warning (path class: docs/)"),
    ]
    run_gates.cmd_check(root)
    out = capsys.readouterr().out
    assert f"warn pins: {IN_STACK}\n" in out and "FAIL gates: pins" not in out
    assert "0.170.8" not in out and "fastapi" not in out.casefold()


def test_req079_ac1_a_replaced_mark_prints_no_warning(tmp_path) -> None:
    """REQ-079 AC1: answers 4 and 7 (a runtime's own mark stays and is no finding)."""
    root = uv_project(tmp_path, FASTAPI.replace(f"MIT {MARK}", "MIT"))
    assert MARK in (root / STACK).read_text(encoding="utf-8")
    assert pins.notes(root, {}) == []
    assert rows_of(root) == [(True, "pins")]


def test_req079_ac1_a_marked_runtime_never_warns_even_when_a_package_has_its_name(tmp_path) -> None:
    """REQ-079 AC1: answer 4 (`node` is also a package name; the runtime is not that package)."""
    parts = f"Parts: node 22.11.0 MIT {MARK}, example-web 4.21.1 MIT."
    root = node_project(tmp_path)
    (root / STACK).write_text(
        record(a_parts=parts, status="Accepted", chosen="Option A"), encoding="utf-8"
    )
    lock = root / "package-lock.json"
    text = lock.read_text(encoding="utf-8")
    entry = '"node_modules/node": {"version": "22.11.0"}, "node_modules/example-web"'
    lock.write_text(text.replace('"node_modules/example-web"', entry), encoding="utf-8")
    assert "node" in pins.locked("npm", lock.read_text(encoding="utf-8"))
    assert pins.notes(root, {}) == []


def test_req079_ac1_no_lock_or_an_unreadable_one_prints_no_warning(tmp_path) -> None:
    """REQ-079 AC1: answer 4 (the step's own failure speaks for the lock)."""
    root = uv_project(tmp_path, lock=False)
    assert pins.notes(root, {}) == []
    (root / "uv.lock").write_text("not a lock [", encoding="utf-8")
    assert pins.notes(root, {}) == []
    assert pins.check(root, {})


def test_req079_ac1_the_option_not_chosen_and_an_unknown_part_keep_their_marks(tmp_path) -> None:
    """REQ-079 AC1: answer 4 (Option B's marks, and a database engine no lock pins)."""
    parts = f"Parts: python 3.12.7 PSF-2.0, FastAPI 0.170.8 MIT, PostgreSQL 18.1 {MARK}."
    root = uv_project(tmp_path, parts)
    assert NODE_PARTS in (root / STACK).read_text(encoding="utf-8")
    assert pins.notes(root, {}) == []


@pytest.mark.parametrize(
    ("line", "warns"),
    [
        (row("fastapi", f"0.170.8 {MARK}"), True),
        (row(f"fastapi {MARK}", "0.170.8"), True),
        (row("fastapi", "0.170.8").replace("| MIT |", f"| MIT {MARK} |"), True),
        (row("fastapi", "0.170.8"), False),
        (row("example-other", f"1.0.0 {MARK}"), False),
        (row("fastapi", "0.170.8", health=f"maintained {MARK}"), False),
    ],
    ids=["version", "part", "licence", "no mark", "not locked", "health"],
)
def test_req076_a_mark_left_in_the_parts_record_warns(tmp_path, line: str, warns: bool) -> None:
    """REQ-076: answer 2 (a lock settles the part, version and licence; never a health fact)."""
    root = uv_project(tmp_path, FASTAPI.replace(MARK, ""))
    write_record(root, {"python": line})
    assert HEAD in (root / "docs" / "parts.md").read_text(encoding="utf-8")
    assert pins.notes(root, {}) == ([IN_PARTS] if warns else [])


def test_req076_both_records_warn_once_each_and_an_unreadable_one_never_raises(tmp_path) -> None:
    """REQ-076: answer 2 (one line per path class, however many marks)."""
    root = uv_project(tmp_path)
    write_record(root, {"python": row("fastapi", f"0.170.8 {MARK}") * 2})
    assert pins.notes(root, {}) == [IN_STACK, IN_PARTS]
    (root / "docs" / "parts.md").write_bytes(b"\xff\xfe\x00")
    assert pins.notes(root, {}) == [IN_STACK]


def test_req079_ac1_the_personal_floor_prints_the_warning(tmp_path, monkeypatch) -> None:
    """REQ-079: answer 6 (the floor's one line names each warning and still passes)."""
    rows = [(run_gates.NOTE, f"warn pins: {IN_STACK}"), (run_gates.NOTE, "baseline x: lower")]
    rows += [(run_gates.HELD, "pins: 1 warning (path class: docs/)"), (True, "secrets")]
    monkeypatch.setattr(personal, "gate_tree", lambda *_a, **_k: tmp_path)
    monkeypatch.setattr(personal.run_gates, "results", lambda _root: rows)
    ok, line = personal.gates_step(tmp_path, tmp_path, "0" * 40)
    assert ok and line == f"floor: gates ok (2 check gates); warn pins: {IN_STACK}"
    rows.append((False, "secrets: x"))
    ok, line = personal.gates_step(tmp_path, tmp_path, "0" * 40)
    assert not ok and line == f"floor: gates FAIL: secrets: x; warn pins: {IN_STACK}"


# --- answer 3: the command ----------------------------------------------------------------------


def test_req079_ac1_the_command_prints_the_locked_versions(tmp_path) -> None:
    """REQ-079 AC1: answer 3 (the stack record's parts, then the parts record's, each once)."""
    root = uv_project(tmp_path)
    rows = row("fastapi", "0.1") + row("example-other", "1.0.0") + row("examplelib", f"9 {MARK}")
    write_record(root, {"python": rows})
    with (root / "uv.lock").open("a", encoding="utf-8") as lock:
        lock.write('\n[[package]]\nname = "examplelib"\nversion = "1.2.3"\n')
    done = run(PINS, "locked", "--root", str(root))
    assert (done.returncode, done.stdout) == (0, "FastAPI 0.170.8\nexamplelib 1.2.3\n"), done.stderr


def test_req079_ac1_the_command_says_why_it_prints_no_version(tmp_path) -> None:
    """REQ-079 AC1: answers 3 and 4 (no stack, no foundation, no lock)."""
    none = project(tmp_path / "a", record())
    done = run(PINS, "locked", "--root", str(none))
    assert (done.returncode, done.stdout) == (0, "pins: not run: no stack chosen\n")
    bare = project(tmp_path / "b", record(status="Accepted", chosen="Option A"))
    done = run(PINS, "locked", "--root", str(bare))
    assert (done.returncode, done.stdout) == (0, "pins: not run: no foundation yet\n")
    done = run(PINS, "locked", "--root", str(uv_project(tmp_path / "c", lock=False)))
    assert (done.returncode, done.stdout) == (0, "pins: not run: no lock pins a chosen part\n")


@pytest.mark.parametrize("args", [["locked", "--root"], ["locked", "x"], ["--root", ".", "locked"]])
def test_req079_ac1_a_malformed_command_prints_usage(args: list[str]) -> None:
    """REQ-079 AC1: answer 3."""
    done = run(PINS, *args)
    assert done.returncode == 2 and "locked" in done.stderr and "Traceback" not in done.stderr


# --- answer 1: the foundation is told -----------------------------------------------------------


def test_req079_ac3_the_foundation_brief_names_the_replacement() -> None:
    """REQ-079 AC3: answers 1 and 7 (one more numbered item, in the foundation brief alone)."""
    data = foundation_plan()
    text = plan_intake.brief_text(data, data["briefs"][0])
    count = len(data["briefs"][0]["advances"])
    items = re.findall(r"^(\d+)\. (.*)$", text, re.M)
    assert [int(n) for n, _ in items] == list(range(1, count + 2))
    said = items[-1][1]
    for words in (MARK, "docs/adr/", "docs/parts.md", "pins.py locked", "same pull request"):
        assert words in said, words
    assert text.index(said) < text.index("\nAdvances: ")
    for other in data["briefs"][1:]:
        assert "pins.py locked" not in plan_intake.brief_text(data, other)


# --- answer 8: every mark the skill tells a session to write names what clears it ---------------


def test_req079_every_mark_of_the_stack_skill_names_the_step_that_clears_it() -> None:
    """REQ-079: answer 8, the class stays closed."""
    text = " ".join(SKILL.read_text(encoding="utf-8").split())
    marks = [m.end() for m in re.finditer(r"\(verify\)`?", text)]
    assert marks
    for at in marks:
        assert re.match(r" until [^.;]*\bpull request\b", text[at:]), text[at - 80 : at + 80]


# --- the owner's answer to Q-2692-1: an Accepted stack record may lose a mark ---------------------


@pytest.mark.parametrize(
    ("old", "new", "only"),
    [
        ("a 1.0 MIT (verify), b", "a 1.0 MIT, b", True),
        ("a (verify), b (verify).", "a, b (verify).", True),
        ("a (verify), b (verify).", "a (verify), b.", True),
        ("a (verify), b (verify).", "a, b.", True),
        ("a(verify)", "a", True),
        ("a 1.0", "a 1.0", False),
        ("a 1.0", "a 1.0 (verify)", False),
        ("a 1.0 (verify)", "a 1.1", False),
        ("a 1.0 (verify)", "a 1.0 ", False),
        ("a (verify), b", "a, b (verify)", False),
        ("a (verify), b (verify), c", "a, b, c (verify)", False),
        ("a 1.0 (verify)", "", False),
    ],
)
def test_req079_only_a_removed_mark_is_a_mark_edit(old: str, new: str, only: bool) -> None:
    """REQ-079: the answer to Q-2692-1 (names, versions and licences stay locked)."""
    assert check_adrs.mark_removed(old, new) is only


OTHER = "docs/adr/0003-other-record.md"


def accepted(repo, path: str = STACK) -> str:
    text = record(a_parts=PY_PARTS, status="Accepted", chosen="Option A")
    text = text.replace("ADR-0002", f"ADR-{path[9:13]}").replace("Related: ADR-0001", "Related: x")
    repo.commit({path: text, "docs/requirements.md": "# Requirements\n"}, "base")
    repo.branch()
    return text


def adrs(repo):
    return repo.run("check_adrs.py", "--base", "main")


def test_req079_an_accepted_stack_record_may_lose_its_mark(repo) -> None:
    """REQ-079: the answer to Q-2692-1."""
    text = accepted(repo)
    repo.commit({STACK: text.replace(f" {MARK}", "")})
    done = adrs(repo)
    assert done.returncode == 0, done.stdout


@pytest.mark.parametrize(
    "edit",
    [
        lambda t: t.replace("1.2.3 MIT (verify)", "1.2.4 MIT"),
        lambda t: t.replace("1.2.3 MIT (verify)", "1.2.3 BSD-3-Clause"),
        lambda t: t.replace(f" {MARK}", "") + "One more line.\n",
        lambda t: t.replace(f" {MARK}", "").replace("Option A\n", "Option B\n"),
        lambda t: t.replace("None.\n", f"None. {MARK}\n"),
    ],
    ids=["version", "licence", "a line added", "another line", "a mark added"],
)
def test_req079_nothing_else_of_an_accepted_stack_record_may_change(repo, edit) -> None:
    """REQ-079: the answer to Q-2692-1 (principle 11: the check keeps every other refusal)."""
    text = accepted(repo)
    assert edit(text) != text
    repo.commit({STACK: edit(text)})
    done = adrs(repo)
    assert done.returncode == 1 and "an Accepted ADR may change only its Status line" in done.stdout


def test_req079_another_accepted_adr_keeps_its_mark(repo) -> None:
    """REQ-079: the answer to Q-2692-1 (the stack record alone)."""
    text = accepted(repo, OTHER)
    repo.commit({OTHER: text.replace(f" {MARK}", "")})
    done = adrs(repo)
    assert done.returncode == 1 and "may change only its Status line" in done.stdout


def test_req079_a_record_that_only_lost_a_mark_covers_no_protected_change(repo) -> None:
    """REQ-079: principle 1 (a mark edit decides nothing, so it is no ADR for `agk.toml`)."""
    sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))
    import check_protected_changes  # noqa: PLC0415

    text = accepted(repo)
    assert "example.com" in text
    repo.commit({STACK: text.replace(f" {MARK}", "")})
    base = repo.git("rev-parse", "main").strip()
    changed = {STACK: "M"}
    assert check_protected_changes.covering_adrs(repo.root, base, changed, ["example.com"]) == []
    repo.commit({STACK: text.replace("A reading list", "A longer reading list")})
    found = check_protected_changes.covering_adrs(repo.root, base, changed, ["example.com"])
    assert found == [STACK]


@pytest.mark.parametrize(
    ("sample", "parts"), [(python_project, PY_PARTS), (node_project, NODE_PARTS)]
)
def test_req079_ac1_every_stack_with_a_lock_warns(tmp_path, sample, parts: str) -> None:
    """REQ-079 AC1: answer 6 (a `requirements.lock` and a `package-lock.json` too)."""
    root = sample(tmp_path)
    assert pins.notes(root, {}) == []
    marked = record(a_parts=parts, status="Accepted", chosen="Option A")
    (root / STACK).write_text(marked, encoding="utf-8")
    assert pins.notes(root, {}) == [IN_STACK]
