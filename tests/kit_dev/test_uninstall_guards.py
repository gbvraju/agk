"""Kit-only tests of what `uninstall.py` keeps working after the removal (brief #2039 answers 1
to 5, 9 and 11; ADR-0843; REQ-009): the make targets, the pytest settings, the lines that break, the
docs the code reads, the project's own test command and the kit's names left in its code.

The fixture kit of test_uninstall.py, with a released `Makefile` that loads `project.mk` and an
`agk.mk` that sets `PY`; invented data only, under the test's temporary folder; no network.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
import test_uninstall
import uninstall
from test_uninstall import AGK_TOML, init_target, make_kit, run

MAKEFILE = "PY ?= python3\n\ninclude agk.mk\n-include project.mk\n\ngovernance: agk-governance\n"
AGK_MK = "PY ?= python3\nRUFF ?= ruff\n\nagk-governance:\n\t$(PY) scripts/agk/check_x.py\n"
PROJECT_MK = "project-test:\n\t$(PY) -m pytest -q tests\n"


@pytest.fixture
def kit(tmp_path, monkeypatch) -> Path:
    """The fixture kit whose 2.0.0 row ships MAKEFILE and AGK_MK."""
    monkeypatch.setitem(test_uninstall.NEW, "Makefile", MAKEFILE)
    monkeypatch.setitem(test_uninstall.NEW, "agk.mk", AGK_MK)
    root = make_kit(tmp_path)
    monkeypatch.setattr(uninstall, "KIT_ROOT", root)
    return root


def lines_of(out: list[str], group: str) -> list[str]:
    return [ln for ln in out if ln.startswith(group + ":")]


def test_a_released_makefile_gives_way_to_one_that_loads_project_mk(tmp_path, kit, capsys):
    """REQ-009: answer 1 (the two-line Makefile; `make -n` finds the target; RUFF not carried)."""
    target = init_target(tmp_path, **{"project.mk": PROJECT_MK})
    code, out = run(capsys, target, "--write")
    assert code == 0, out
    assert "edit Makefile (keeps project.mk loadable: 1 settings carried: PY)" in out
    assert (target / "Makefile").read_text() == "PY ?= python3\ninclude project.mk\n"
    env = {k: v for k, v in os.environ.items() if k not in ("MAKEFLAGS", "MAKELEVEL", "MFLAGS")}
    made = subprocess.run(  # an outer make (CI runs the tests under one) prints nothing here
        ["make", "--no-print-directory", "-n", "project-test"],
        cwd=target,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert made.returncode == 0, made.stderr
    assert made.stdout.strip() == "python3 -m pytest -q tests"


def test_a_makefile_that_loads_project_mk_already_gets_no_carry(tmp_path, kit, capsys):
    """REQ-009: answer 9 (every name defined, project.mk loaded: only the kit's include goes)."""
    mine = "PY ?= python3\ninclude agk.mk\ninclude project.mk\n\nbuild:\n\tcc main.c\n"
    target = init_target(tmp_path, **{"Makefile": mine, "project.mk": PROJECT_MK})
    code, out = run(capsys, target, "--write")
    assert code == 0, out
    assert not any("keeps project.mk loadable" in ln for ln in out), out
    assert (target / "Makefile").read_text() == mine.replace("include agk.mk\n", "")


def test_a_project_mk_that_includes_agk_mk_loses_that_line(tmp_path, kit, capsys):
    """REQ-009: answer 9 (the line goes with the plan)."""
    target = init_target(tmp_path, **{"project.mk": "include agk.mk\n" + PROJECT_MK})
    code, out = run(capsys, target, "--write")
    assert code == 0, out
    assert (target / "project.mk").read_text() == PROJECT_MK
    assert (target / "Makefile").read_text() == "PY ?= python3\ninclude project.mk\n"


PYPROJECT = (
    '[project]\nname = "demo"\n\n[tool.pytest.ini_options]\n'
    'pythonpath = ["scripts/agk", "src"]\ntestpaths = ["tests"]\naddopts = "-q"\n'
)


def test_pythonpath_loses_the_removed_entries_and_the_rest_stays(tmp_path, kit, capsys):
    """REQ-009: answers 2 and 9 (a removed entry goes; an emptied key goes; nothing else)."""
    target = init_target(tmp_path, **{"pyproject.toml": PYPROJECT})
    code, out = run(capsys, target, "--write")
    assert code == 0, out
    assert any(ln.startswith("edit pyproject.toml (pytest settings") for ln in out), out
    assert (target / "pyproject.toml").read_text() == PYPROJECT.replace('"scripts/agk", ', "")
    alone = PYPROJECT.replace('"scripts/agk", "src"', '"scripts/agk"')
    target = init_target(tmp_path / "b", **{"pyproject.toml": alone})
    assert run(capsys, target, "--write")[0] == 0
    gone = alone.replace('pythonpath = ["scripts/agk"]\n', "")
    assert (target / "pyproject.toml").read_text() == gone


LINES = {
    ".github/workflows/route.yml": "on: push\njobs:\n  r:\n    steps:\n"
    "      - run: python3 scripts/agk/check_x.py\n",
    "scripts/run.sh": "# calls scripts/agk/check_y.py\npython3 scripts/agk/check_y.py --x\n",
    "src/use.py": "import check_x\n",
    "src/settings.py": "# the port was read from agk.toml\n",
}


def test_a_line_that_runs_a_removed_path_breaks_and_a_comment_is_a_note(tmp_path, kit, capsys):
    """REQ-009: answer 2 (`breaks:` before `notes:`; nothing of them is edited)."""
    target = init_target(tmp_path, **LINES)
    code, out = run(capsys, target, "--write")
    assert code == 0, out
    assert lines_of(out, "breaks") == [
        "breaks: 3 kept lines run or import a removed path; yours to fix",
        "breaks: .github/workflows/route.yml:5: - run: python3 scripts/agk/check_x.py",
        "breaks: scripts/run.sh:2: python3 scripts/agk/check_y.py --x",
        "breaks: src/use.py:1: import check_x",
    ]
    notes = out[out.index(lines_of(out, "notes")[0]) :]
    assert "scripts/run.sh:1: # calls scripts/agk/check_y.py" in notes
    assert "src/settings.py:1: # the port was read from agk.toml" in notes
    for rel, text in LINES.items():
        assert (target / rel).read_text() == text


DOCS = {
    "docs/design/mockups/a/index.html": "<p>a</p>\n",
    "tests/test_theme.py": 'THEME = "docs/design/theme.md"\nMOCKS = "docs/design/mockups/"\n',
    "docs/briefs/0001-mine.md": "see docs/specs/0001-mine.md\n",
}


def test_a_doc_the_code_reads_is_kept_and_an_unread_one_is_removed_by_hand(tmp_path, kit, capsys):
    """REQ-009: answers 3 and 9 (read by a kept file outside docs/: `keep:`; by a doc only: not)."""
    target = init_target(tmp_path, **DOCS)
    code, out = run(capsys, target, "--remove-docs")
    assert code == 0, out
    assert lines_of(out, "keep") == [
        "keep: docs/design/mockups/a/index.html (read by tests/test_theme.py:2)",
        "keep: docs/design/theme.md (read by tests/test_theme.py:1)",
    ]
    assert "remove by hand: docs/specs/0001-mine.md" in out
    assert "remove by hand: docs/design/theme.md" not in out


@pytest.mark.parametrize(
    ("extra", "files", "line"),
    [
        ('project_tests = "pytest -q tests"\n', {}, "check: run pytest -q tests"),
        ("", {"project.mk": PROJECT_MK}, "check: run make project-test"),
        ("", {}, "check: no project_tests configured"),
    ],
)
def test_the_projects_own_test_command_is_printed_and_never_run(
    tmp_path, kit, capsys, extra, files, line
):
    """REQ-009: answers 4 and 8 (`project_tests`, else the make target, else none; never run)."""
    toml = extra + AGK_TOML.format(mode="init", version="2.0.0")
    target = init_target(tmp_path, **{"agk.toml": toml, **files})
    code, out = run(capsys, target, "--write")
    assert code == 0, out
    checks = lines_of(out, "check")
    assert checks[0].startswith(line), checks
    windows = any("bash on Windows (Git Bash or WSL)" in ln for ln in checks)
    assert windows == ("make" in line)


BLOB = "dGVzdA-AGK_X9fZm9vYmFyYmF6cXV4cXV1eA_8Zk2abc"
CODE = {
    "src/app.py": 'PORT = os.environ["AGK_DEMO_PORT"]\nLABEL = "agk.session"\n'
    'BOX = "agk-headers-check"\nS = "__agk_permission_check__"\n'
    f'class FlagKind:\n    pass\nB = "{BLOB}"\nX = "MYAGK_X"\n# see agk.toml\n',
    "tests/test_env.py": 'E = [k for k in os.environ if not k.startswith("AGK_")]\n'
    'P = "AGK_DEMO_PORT"\n',
    "docs/notes.md": "AGK_DOC_ONLY\n",
}


def test_the_kits_names_in_kept_code_are_listed_with_a_suggestion(tmp_path, kit, capsys):
    """REQ-009: answers 5 and 9 (counts and files; no match in base64, a word, docs or a path)."""
    target = init_target(tmp_path, **CODE)
    code, out = run(capsys, target)
    assert code == 0, out
    assert lines_of(out, "names") == [
        "names: AGK_DEMO_PORT: 2 in src/app.py, tests/test_env.py -> DEMO_PORT",
        "names: __agk_permission_check__: 1 in src/app.py -> __permission_check__",
        "names: agk-headers-check: 1 in src/app.py -> app-headers-check",
        "names: agk.session: 1 in src/app.py -> app.session",
        "names: tests/test_env.py:1 filters the environment by the AGK_ prefix; a rename changes "
        "it too",
    ]
    for rel, text in CODE.items():
        assert (target / rel).read_text() == text


def test_every_printed_group_is_in_the_one_tuple_and_in_its_order(tmp_path, kit, capsys):
    """REQ-009: answer 11 (the class stays closed: a group added without its test fails)."""
    files = {**LINES, **DOCS, **CODE, "project.mk": PROJECT_MK}
    target = init_target(tmp_path, **files)
    code, out = run(capsys, target, "--remove-docs", "--handover")
    assert code == 0, out
    heads = [ln.split(":", 1)[0] for ln in out]
    seen = [g for g in dict.fromkeys(heads) if g in uninstall.GROUPS]
    assert seen == list(uninstall.GROUPS)
    firsts = [heads.index(g) for g in uninstall.GROUPS]
    lasts = [len(heads) - 1 - heads[::-1].index(g) for g in uninstall.GROUPS]
    assert all(lasts[i] < firsts[i + 1] for i in range(len(firsts) - 1)), out


def test_a_makefile_that_is_a_symlink_or_not_utf8_is_kept_as_main_keeps_it(tmp_path, kit, capsys):
    """REQ-009: fix list item 1 (no carry over a file kept for the person to decide)."""
    target = init_target(tmp_path, **{"project.mk": PROJECT_MK})
    (target / "Makefile").write_bytes(b"PY ?= python3\n# caf\xe9\n")
    test_uninstall.commit(target)
    code, out = run(capsys, target, "--write")
    assert code == 0, out
    assert (target / "Makefile").read_bytes() == b"PY ?= python3\n# caf\xe9\n"
    assert "Makefile" not in test_uninstall.paths_of(out, "edit")
    target = init_target(tmp_path / "b", **{"project.mk": PROJECT_MK, "mine.mk": "x:\n"})
    (target / "Makefile").unlink()
    (target / "Makefile").symlink_to("mine.mk")
    test_uninstall.commit(target)
    code, out = run(capsys, target, "--write")
    assert code == 0, out
    assert (target / "Makefile").is_symlink() and (target / "mine.mk").read_text() == "x:\n"


def test_a_symlinked_pyproject_is_left_as_it_is(tmp_path, kit, capsys):
    """REQ-009: fix list item 2 (no edit through or over a symlink)."""
    target = init_target(tmp_path, **{"conf/py.toml": PYPROJECT})
    (target / "pyproject.toml").symlink_to("conf/py.toml")
    test_uninstall.commit(target)
    code, out = run(capsys, target, "--write")
    assert code == 0, out
    assert (target / "pyproject.toml").is_symlink()
    assert (target / "conf/py.toml").read_text() == PYPROJECT
