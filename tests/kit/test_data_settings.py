"""Tests of the optional `[data]` table of `agk.toml` (SPEC-0075 rule 10; REQ-082 AC1 and AC6; brief
#2667, ADR-1083).

`config.data_settings` reads `model`, `migrations`, `patterns` and `review` in the form of
`parts_settings`: each set, absent, unknown or of the wrong type (a `bool` is never a word, a string
is never a list). A refusal is `the [data] table is refused (setting: data.<key>)` and never the
value. A `[data]` key in another table is reported by `misplaced_settings` and never read, but a key
of the same name that another table reads itself is that table's own. `doctor.py` prints the line,
the `playbooks` step fails a refused table and `uninstall.py` removes it through `KIT_SETTINGS`.
Fixtures in `tmp_path` only: invented data (`example.com`), no network.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))

import check_playbooks  # noqa: E402
import doctor  # noqa: E402
import uninstall  # noqa: E402

import config  # noqa: E402

DEFAULTS = {"model": "optional", "migrations": [], "patterns": [], "review": "fresh"}
OWN = "config/data-patterns/zz-topic.toml"
TOPIC = """format = 1
topic = "zz-topic"

[[patterns]]
id = "zz-one"
text = "Keep one thing in one place"
when = "a small product"
trade_offs = "one more read"
engines = ["relational"]
source = "https://example.com/zz-one (accessed 2026-11-20)"
"""


def settings(root: Path, text: str) -> dict:
    (root / "agk.toml").write_text(text, encoding="utf-8")
    return config.data_settings(root)


def refused(root: Path, text: str) -> str:
    (root / "agk.toml").write_text(text, encoding="utf-8")
    with pytest.raises(config.DataSettingError) as caught:
        config.data_settings(root)
    return str(caught.value)


def topic(root: Path, text: str = TOPIC) -> None:
    (root / OWN).parent.mkdir(parents=True, exist_ok=True)
    (root / OWN).write_text(text, encoding="utf-8")


# --- each value ----------------------------------------------------------------------------------


def test_ac6_no_agk_toml_and_no_table_hold_the_defaults(tmp_path):
    """REQ-082 AC6: SPEC-0075 rule 10 (with no table every result is today's)."""
    assert config.data_settings(tmp_path) == DEFAULTS
    assert settings(tmp_path, '[flow]\nassign = "next"\n') == DEFAULTS
    assert settings(tmp_path, "[data]\n") == DEFAULTS


@pytest.mark.parametrize(
    ("line", "key", "value"),
    [
        ('model = "required"', "model", "required"),
        ('model = "optional"', "model", "optional"),
        ('model = "off"', "model", "off"),
        ('migrations = ["db/migrations/*.sql"]', "migrations", ["db/migrations/*.sql"]),
        ("migrations = []", "migrations", []),
        ('review = "fresh"', "review", "fresh"),
        ('review = "conductor"', "review", "conductor"),
    ],
)
def test_ac6_each_key_set_is_read(tmp_path, line, key, value):
    """REQ-082 AC6: SPEC-0075 rule 10 (a glob is matched against files by build (f) only)."""
    assert settings(tmp_path, f"[data]\n{line}\n") == {**DEFAULTS, key: value}


@pytest.mark.parametrize(
    ("line", "key"),
    [
        ('model = "zz-wrong"', "model"),
        ("model = 1", "model"),
        ("model = true", "model"),
        ('model = ["required"]', "model"),
        ('migrations = "zz-wrong"', "migrations"),
        ('migrations = ["db/*.sql", 7]', "migrations"),
        ("migrations = [true]", "migrations"),
        ('patterns = "zz-wrong"', "patterns"),
        ("patterns = [7]", "patterns"),
        ('review = "zz-wrong"', "review"),
        ("review = false", "review"),
        ('engine = "zz-wrong"', "engine"),
        ('zz_unknown = "zz-wrong"', "zz_unknown"),
    ],
)
def test_ac6_a_value_out_of_form_is_refused_naming_the_setting(tmp_path, line, key):
    """REQ-082 AC6: SPEC-0075 rule 10 (an `engine` key is refused; never the value)."""
    message = refused(tmp_path, f"[data]\n{line}\n")
    assert message == f"the [data] table is refused (setting: data.{key})"


def test_ac6_a_data_that_is_not_a_table_or_an_unreadable_file_is_refused(tmp_path):
    """REQ-082 AC6: SPEC-0075 rule 10 (the table is refused, naming the setting)."""
    expected = "the [data] table is refused (setting: data)"
    assert refused(tmp_path, 'data = "zz-wrong"\n') == expected
    assert refused(tmp_path, "[data\nmodel = 1\n") == expected


# --- patterns: a file that is there and passes the check -----------------------------------------


def test_ac6_a_named_catalogue_file_that_passes_is_read(tmp_path):
    """REQ-082 AC6: SPEC-0075 rule 10 (`patterns`: files under `config/data-patterns/`)."""
    topic(tmp_path)
    found = settings(tmp_path, f'[data]\npatterns = ["{OWN}"]\n')
    assert found == {**DEFAULTS, "patterns": [OWN]}


@pytest.mark.parametrize(
    "name",
    [
        "config/data-patterns/zz-missing.toml",
        "zz-topic.toml",
        "config/other/zz-topic.toml",
        "config/data-patterns/../data-patterns/zz-topic.toml",
        "config/data-patterns/",
        "",
    ],
)
def test_ac6_a_name_with_no_catalogue_file_is_refused(tmp_path, name):
    """REQ-082 AC6: SPEC-0075 rule 10 (a name with no file, or a path outside the folder)."""
    topic(tmp_path)
    message = refused(tmp_path, f'[data]\npatterns = ["{name}"]\n')
    assert message == "the [data] table is refused (setting: data.patterns)"


def test_ac1_a_named_file_that_fails_the_check_is_refused(tmp_path):
    """REQ-082 AC1: SPEC-0075 rule 10 (a file that fails `check_data_patterns.py`)."""
    topic(tmp_path, TOPIC.replace('["relational"]', '["zz-wrong"]'))
    message = refused(tmp_path, f'[data]\npatterns = ["{OWN}"]\n')
    assert message == "the [data] table is refused (setting: data.patterns)"


# --- the tables: misplaced, and a name another table reads itself --------------------------------


@pytest.mark.parametrize(
    ("line", "key"),
    [
        ('model = "required"', "model"),
        ('migrations = ["db/*.sql"]', "migrations"),
        ('patterns = ["zz"]', "patterns"),
        ('review = "fresh"', "review"),
    ],
)
def test_ac6_a_data_key_in_another_table_is_reported_and_never_read(tmp_path, line, key):
    """REQ-082 AC6: SPEC-0075 rule 10 (a misplaced key, by `misplaced_settings`)."""
    (tmp_path / "agk.toml").write_text(f"[flow]\n{line}\n", encoding="utf-8")
    found = config.misplaced_settings(config.config_source(tmp_path))
    assert found == [(key, "flow", ("data",))]
    assert config.data_settings(tmp_path) == DEFAULTS


@pytest.mark.parametrize(
    "text",
    [
        '[guard]\npatterns = [{ name = "employee", regex = "EMP-[0-9]{5}" }]\n',
        '[models]\nreview = { tier = "strongest", effort = "high" }\n',
        '[engines]\nreview = "zz-skill"\n',
        '[proof.migrations]\ndirs = ["db/tests"]\n',
    ],
)
def test_ac6_a_same_named_key_of_a_table_that_reads_it_is_not_misplaced(tmp_path, text):
    """REQ-082 AC6: SPEC-0075 rule 10 (with no `[data]` table every other result is today's: the
    guard's own patterns, the review kind, the review engine and a project's proof area)."""
    (tmp_path / "agk.toml").write_text(text, encoding="utf-8")
    assert config.misplaced_settings(config.config_source(tmp_path)) == []


@pytest.mark.parametrize(
    "extra",
    [
        'review_mode = "solo"\n',
        'review_mode = "team"\n',
        'execution = "local"\n',
        '[delivery]\nwork_type = "web-app"\n',
        '[kit]\nlayout = "plugin"\n',
        '[personal]\nforge = "files"\n',
    ],
)
def test_ac6_modes_and_layouts_read_the_table_the_same(tmp_path, extra):
    """REQ-082 AC6: SPEC-0075 rule 10 (file-only: the same result in every mode and layout)."""
    found = settings(tmp_path, f'{extra}\n[data]\nmodel = "required"\n')
    assert found == {**DEFAULTS, "model": "required"}


def test_ac6_the_pyproject_table_is_read_the_same(tmp_path):
    """REQ-082 AC6: SPEC-0075 rule 10 (`[tool.agk.data]` with no `agk.toml`, `config_source`)."""
    (tmp_path / "pyproject.toml").write_text(
        '[tool.agk.data]\nreview = "conductor"\n', encoding="utf-8"
    )
    assert config.data_settings(tmp_path) == {**DEFAULTS, "review": "conductor"}


# --- doctor, the playbooks step and uninstall ----------------------------------------------------


def test_ac6_doctor_prints_the_data_settings(tmp_path):
    """REQ-082 AC6: SPEC-0075 rule 10 (`doctor.py` prints the table, `off` too)."""
    found = doctor.data_settings_result(tmp_path)
    assert (found.status, found.message) == ("ok", "(model optional, review fresh)")
    settings(tmp_path, '[data]\nmodel = "off"\nreview = "conductor"\n')
    assert doctor.data_settings_result(tmp_path).message == "(model off, review conductor)"
    settings(tmp_path, '[data]\nmodel = "required"\nmigrations = ["db/*.sql"]\n')
    message = "(model required, review fresh, migrations 1)"
    assert doctor.data_settings_result(tmp_path).message == message
    topic(tmp_path)
    settings(tmp_path, f'[data]\npatterns = ["{OWN}"]\n')
    message = "(model optional, review fresh, patterns 1)"
    assert doctor.data_settings_result(tmp_path).message == message


def test_ac6_doctor_names_the_refused_key_never_the_value(tmp_path):
    """REQ-082 AC6: SPEC-0075 rule 10 (a refusal names the setting and no value)."""
    (tmp_path / "agk.toml").write_text('[data]\nmodel = "zz-wrong"\n', encoding="utf-8")
    found = doctor.data_settings_result(tmp_path)
    assert found.status == "fail"
    assert found.message == "the [data] table is refused (setting: data.model)"


def test_ac6_the_playbooks_step_fails_a_refused_table(tmp_path):
    """REQ-082 AC6: SPEC-0075 rule 10 (each refusal exits 1, in governance too)."""
    (tmp_path / "agk.toml").write_text('[data]\nmodel = "zz-wrong"\n', encoding="utf-8")
    line = "rule 10: the [data] table is refused (setting: data.model)"
    assert line in check_playbooks.findings(tmp_path)


def test_ac6_uninstall_removes_the_table_and_names_an_unknown_key():
    """REQ-082 AC6: SPEC-0075 rule 10 (`uninstall.py` removes it through `KIT_SETTINGS`)."""
    assert uninstall.foreign_settings({"data": dict(DEFAULTS)}) == []
    assert uninstall.foreign_settings({"data": {"zz_unknown": 1}}) == ["data.zz_unknown"]


def test_ac6_the_class_stays_closed_data_is_a_kit_table():
    """REQ-082 AC6: brief #2667 answer 8 (`TABLE_KEYS`, `KIT_SETTINGS`, doctor)."""
    assert config.TABLE_KEYS["data"] == frozenset(DEFAULTS)
    assert "data" in config.KIT_SETTINGS
    severity, _, fail_text, fix = doctor.CHECKS["data-settings"]
    assert severity == "warn" and "agk.toml" in fail_text
    assert "[data]" in fix and "ADR" in fix


def test_ac6_the_kit_itself_has_no_data_table():
    """REQ-082 AC6: SPEC-0075 rule 11 (the kit keeps no product data: the defaults)."""
    assert "data" not in config.config_source(KIT_ROOT)
    assert config.data_settings(KIT_ROOT) == DEFAULTS
