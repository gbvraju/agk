"""Tests of the engine profiles and the engine table (SPEC-0075 rule 4; REQ-082 AC1; brief #2673,
ADR-1085).

`data_engines.family(root)` reads the store family from the accepted stack option's `Parts:` line
through the closed table `config/data-engines/engines.toml`; `check_data_patterns.findings` checks
the form of the table and of each profile, `config/data-engines/<family>.toml`, one line per
problem, `rule 4: <path class>: <what> (key: <key>)`, never a value, inside the `playbooks` step.
Fixtures in `tmp_path` only: invented data (`example.com`), no network, no model.
"""

from __future__ import annotations

import shutil
import subprocess  # nosec B404 - the reader and the step run alone, fixed argument lists
import sys
import tomllib
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))

import check_data_patterns as cdp  # noqa: E402
import check_playbooks  # noqa: E402
import data_engines  # noqa: E402

FOLDER = KIT_ROOT / "config" / "data-engines"
TABLE = "rule 4: config/data-engines/engines.toml"
PROFILE = "rule 4: config/data-engines/relational.toml"
RELATIONAL = {"PostgreSQL", "MySQL", "MariaDB", "SQLite", "SQL Server", "Oracle Database"}
LATER = {"document", "key-value", "on-device", "vector", "contract"}  # rule 14 build (h)
SOURCE = 'source = "https://example.com/zz (accessed 2026-11-20)"\n'


def rows(table: str, extra: str = "") -> str:
    return f'\n[[{table}]]\nid = "zz-one"\ntext = "One plain rule"\n{extra}{SOURCE}'


HEAD = 'format = 1\nfamily = "relational"\n'
PHYSICAL = rows("physical")
TYPES = rows("types")
CONSTRAINTS = rows("constraints", 'held = "store"\n')
MIGRATIONS = rows("migrations", 'statement = "CREATE TABLE"\n')
GOOD = HEAD + PHYSICAL + TYPES + CONSTRAINTS + MIGRATIONS
ENGINE = '\n[[engine]]\nname = "ZzBase"\nfamily = "relational"\n'


def check(root: Path, text: str = GOOD, table: str = ENGINE, name: str = "relational") -> list[str]:
    folder = root / "config" / "data-engines"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.toml").write_text(text, encoding="utf-8")
    (folder / "engines.toml").write_text(table, encoding="utf-8")
    return cdp.findings(root, [], folder)


# --- the reader ----------------------------------------------------------------------------------


def project(root: Path, parts: str, status: str = "Accepted", work_type: bool = True) -> Path:
    """A clean-layout project, its plugin the kit itself, with one stack record."""
    declared = '\n[delivery]\nwork_type = "web-app"\n' if work_type else ""
    (root / "agk.toml").write_text('[kit]\nlayout = "plugin"\n' + declared, encoding="utf-8")
    record = root / "docs" / "adr" / "0003-stack-options.md"
    record.parent.mkdir(parents=True)
    record.write_text(
        f"# ADR-0003: Stack options\n\n- Status: {status}\n\n1. **Options**:\n"
        f"   - Option A — web. Parts: {parts}. Why: invented.\n"
        "   - Option B — other. Parts: Python 3.12.7 PSF-2.0, ZzStore 1.0 MIT. Why: invented.\n"
        "3. **Chosen**: Option A\n",
        encoding="utf-8",
    )
    return root


@pytest.mark.parametrize("name", sorted(RELATIONAL) + ["postgresql", "SQL SERVER"])
def test_ac1_an_engine_with_a_row_gives_its_family(tmp_path, name):
    """REQ-082 AC1: SPEC-0075 rule 4 (read from the accepted option's `Parts:`, any case)."""
    root = project(tmp_path, f"Python 3.12.7 PSF-2.0, {name} 18.1 PostgreSQL (verify)")
    assert data_engines.family(root) == "relational"


@pytest.mark.parametrize(
    "parts",
    ["Python 3.12.7 PSF-2.0, ZzStore 1.0 MIT", "Python 3.12.7 PSF-2.0", "ZzPostgreSQL 18.1 MIT"],
)
def test_ac1_an_engine_with_no_row_is_not_known_yet(tmp_path, parts):
    """REQ-082 AC1: SPEC-0075 rule 4 (never guessed, not from a part of a name either)."""
    assert data_engines.family(project(tmp_path, parts)) == "not known yet"


def test_ac1_the_first_part_with_a_row_wins(tmp_path):
    """REQ-082 AC1: brief #2673 answers 2 and 4."""
    root = project(tmp_path, "Python 3.12.7 PSF-2.0, ZzStore 1.0 MIT, SQLite 3.50.1 blessing")
    assert data_engines.family(root) == "relational"


def test_ac1_two_runtimes_or_none_the_kit_knows_still_give_the_family(tmp_path):
    """REQ-082 AC1: SPEC-0075 rule 4 (`pins.chosen` reads one runtime only; the store's engine does
    not depend on it)."""
    (tmp_path / "two").mkdir()
    (tmp_path / "other").mkdir()
    two = "Node.js 22.11.0 MIT, Python 3.12.7 PSF-2.0, PostgreSQL 18.1 PostgreSQL"
    assert data_engines.family(project(tmp_path / "two", two)) == "relational"
    other = "Go 1.25.1 BSD-3-Clause, PostgreSQL 18.1 PostgreSQL"
    assert data_engines.family(project(tmp_path / "other", other)) == "relational"


@pytest.mark.parametrize("change", [{"status": "Proposed"}, {"work_type": False}])
def test_ac1_no_accepted_record_or_no_work_type_is_none(tmp_path, change):
    """REQ-082 AC1: brief #2673 answer 4 (nothing is asked)."""
    root = project(tmp_path, "Python 3.12.7 PSF-2.0, PostgreSQL 18.1 PostgreSQL", **change)
    assert data_engines.family(root) == "none"


def test_ac1_no_stack_record_is_none(tmp_path):
    """REQ-082 AC1: brief #2673 answer 4."""
    root = project(tmp_path, "Python 3.12.7 PSF-2.0, PostgreSQL 18.1 PostgreSQL")
    (root / "docs" / "adr" / "0003-stack-options.md").unlink()
    assert data_engines.family(root) == "none"


def test_ac1_the_reader_prints_the_family(tmp_path):
    """REQ-082 AC1: brief #2673 answer 4 (`not known yet` is printed by the reader)."""
    root = project(tmp_path, "Python 3.12.7 PSF-2.0, ZzStore 1.0 MIT")

    def run(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(  # nosec B603 - fixed argument list
            [sys.executable, str(KIT_ROOT / "scripts/agk/data_engines.py"), *args],
            capture_output=True,
            text=True,
            check=False,
        )

    proc = run("--root", str(root))
    assert (proc.returncode, proc.stdout) == (0, "data-engines: not known yet\n")
    assert run("--zz").returncode == 2


# --- the shipped files ---------------------------------------------------------------------------


def test_ac1_the_shipped_profile_and_table_pass():
    """REQ-082 AC1: SPEC-0075 rule 4 (`relational` first), alone and inside the step."""
    assert {p.name for p in FOLDER.glob("*.toml")} == {"relational.toml", "engines.toml"}
    assert cdp.findings(KIT_ROOT, [], FOLDER) == []
    assert not [line for line in check_playbooks.findings(KIT_ROOT) if "data-engines" in line]


def test_ac1_the_table_names_the_first_relational_engines_and_points_at_a_profile():
    """REQ-082 AC1: brief #2673 answers 2 and 8 (a row never points at nothing)."""
    table = tomllib.loads((FOLDER / "engines.toml").read_text(encoding="utf-8"))["engine"]
    assert {row["name"] for row in table} == RELATIONAL
    for row in table:
        assert (FOLDER / f"{row['family']}.toml").is_file() or row["family"] in LATER
    assert set(cdp.ENGINES) == LATER | {"relational"}


def test_ac1_the_relational_profile_holds_what_rule_4_names():
    """REQ-082 AC1: brief #2673 answer 1."""
    data = tomllib.loads((FOLDER / "relational.toml").read_text(encoding="utf-8"))
    assert {"tables", "keys", "fields", "constraints", "indexes"} <= {
        row["id"] for row in data["physical"]
    }
    held = {row["id"]: row["held"] for row in data["constraints"]}
    store = {k for k, v in held.items() if v == "store"}
    assert store == {"primary-key", "unique", "foreign-key", "check", "not-null"}
    assert "test" in held.values()
    assert {row["statement"] for row in data["migrations"]} == {
        "CREATE TABLE",
        "ALTER TABLE",
        "CREATE INDEX",
    }


# --- the form of a profile -----------------------------------------------------------------------


def test_ac1_a_profile_and_a_table_in_form_have_no_finding(tmp_path):
    """REQ-082 AC1: SPEC-0075 rule 4."""
    assert check(tmp_path) == []


@pytest.mark.parametrize(
    ("text", "line"),
    [
        ("format = [", "the file is not TOML (key: file)"),
        (GOOD.replace("format = 1", "format = true"), "format is not 1 (key: format)"),
        (GOOD.replace("format = 1\n", ""), "a key is missing (key: format)"),
        (GOOD.replace('family = "relational"\n', ""), "a key is missing (key: family)"),
        (GOOD.replace('"relational"', "7"), "a value has the wrong type (key: family)"),
        (GOOD.replace('"relational"', '"zz-wrong"'), "a family is unknown (key: family)"),
        (
            GOOD.replace('"relational"', '"document"'),
            "the family is not the file's name (key: family)",
        ),
        ("zz_extra = 1\n" + GOOD, "a key is unknown (key: zz_extra)"),
        (HEAD + PHYSICAL + TYPES + CONSTRAINTS, "a key is missing (key: migrations)"),
        ('types = "zz-wrong"\n' + HEAD, "a value has the wrong type (key: types)"),
        ("types = []\n" + GOOD.replace(TYPES, ""), "a value has the wrong type (key: types)"),
        (GOOD + PHYSICAL, "an id is used twice (key: physical.id)"),
        (
            GOOD.replace('held = "store"\n', ""),
            "a key is missing (key: constraints.held)",
        ),
        (
            GOOD.replace('held = "store"', 'held = "zz-wrong"'),
            "a value is out of form (key: constraints.held)",
        ),
        (
            GOOD.replace('held = "store"', "held = true"),
            "a value has the wrong type (key: constraints.held)",
        ),
        (
            GOOD.replace('statement = "CREATE TABLE"', "statement = 7"),
            "a value has the wrong type (key: migrations.statement)",
        ),
        (HEAD + rows("physical", "zz_extra = 1\n") + TYPES + CONSTRAINTS + MIGRATIONS,
         "a key is unknown (key: physical.zz_extra)"),
        (
            GOOD.replace("(accessed 2026-11-20)", "zz-wrong"),
            "a source has no access date or is out of form (key: types.source)",
        ),
    ],
)  # fmt: skip
def test_ac1_a_profile_out_of_form_fails_naming_the_key_never_the_value(tmp_path, text, line):
    """REQ-082 AC1: SPEC-0075 rule 4 (each problem names the rule, the path class and the key)."""
    found = check(tmp_path, text)
    assert f"{PROFILE}: {line}" in found
    assert all("zz-wrong" not in f for f in found)


def test_ac1_a_line_the_data_guard_flags_fails_without_its_text(tmp_path):
    """REQ-082 AC1: SPEC-0075 rules 3 and 4 (the guard's line scan reads the profile too)."""
    person = "zz.person" + "@" + "shop-customer.net"
    found = check(tmp_path, GOOD.replace("One plain rule", f"ask {person}", 1))
    assert found == [f"{PROFILE}: a line holds what the data guard flags EMAIL (key: line)"]


def test_ac1_a_profile_whose_name_is_no_family_fails_by_its_class_only(tmp_path):
    """REQ-082 AC1: brief #2673 answer 3 (a profile's file name is its family)."""
    found = check(tmp_path, GOOD, name="zz-other")
    line = "the family is not the file's name (key: family)"
    assert found == [f"rule 4: config/data-engines/zz-other.toml: {line}"]


# --- the form of the engine table ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("table", "line"),
    [
        ("engine = [", "the file is not TOML (key: file)"),
        ("", "a key is missing (key: engine)"),
        ('engine = "zz-wrong"\n', "a value has the wrong type (key: engine)"),
        ("zz_extra = 1\n" + ENGINE, "a key is unknown (key: zz_extra)"),
        (ENGINE.replace('name = "ZzBase"\n', ""), "a key is missing (key: engine.name)"),
        (ENGINE.replace('family = "relational"\n', ""), "a key is missing (key: engine.family)"),
        (ENGINE + 'zz_extra = "zz-wrong"\n', "a key is unknown (key: engine.zz_extra)"),
        (ENGINE.replace('"ZzBase"', "true"), "a value has the wrong type (key: engine.name)"),
        (ENGINE.replace('"relational"', "7"), "a value has the wrong type (key: engine.family)"),
        (ENGINE.replace('"relational"', '"zz-wrong"'), "a family is unknown (key: engine.family)"),
        (
            ENGINE + ENGINE.replace("ZzBase", "ZZBASE"),
            "an engine name is used twice (key: engine.name)",
        ),
    ],
)
def test_ac1_a_table_out_of_form_fails_naming_the_key_never_the_value(tmp_path, table, line):
    """REQ-082 AC1: SPEC-0075 rule 4 (the closed table; an engine is named once, in any case)."""
    assert check(tmp_path, table=table) == [f"{TABLE}: {line}"]


def test_ac1_the_playbooks_step_fails_on_a_malformed_table(tmp_path):
    """REQ-082 AC1: SPEC-0075 rule 4 (`check_playbooks.py` runs the check)."""
    check(tmp_path, table=ENGINE.replace('"relational"', '"zz-wrong"'))
    line = f"{TABLE}: a family is unknown (key: engine.family)"
    assert [x for x in check_playbooks.findings(tmp_path) if "data-engines" in x] == [line]


def test_ac1_a_malformed_table_is_never_read_as_a_family(tmp_path):
    """REQ-082 AC1: SPEC-0075 rule 4 (a table that cannot be read guesses nothing)."""
    root = project(tmp_path, "Python 3.12.7 PSF-2.0, ZzBase 1.0 MIT")
    (root / "agk.toml").write_text('[delivery]\nwork_type = "web-app"\n', encoding="utf-8")
    shutil.copytree(KIT_ROOT / "config" / "playbooks", root / "config" / "playbooks")
    check(root)
    assert data_engines.family(root) == "relational"
    for table in ("engine = [", 'engine = "zz"\n', ENGINE.replace('"relational"', '"zz-wrong"')):
        check(root, table=table)
        assert data_engines.family(root) == "not known yet"
