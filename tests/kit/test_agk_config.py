"""Tests of agk.toml configuration, default-branch resolution and detection (SPEC-0002 5, 7, 8)."""

from __future__ import annotations

from pathlib import Path

import common
import pytest

DEFAULTS = {
    "default_branch": "main",
    "test_dirs": ["tests"],
    "lint_paths": ["scripts/agk", ".claude/hooks"],
    "project_tests": "",
    "unused_code": "",  # brief 244 build b (ADR-0177)
    "coverage": "",
    "mutation": "",  # brief 449 (ADR-0240)
    "test_patterns": ["test_*.py"],
    "mode": "",
    "inbox_hours": 48,
    "ac_coverage": "warn",
    "proof_timeout": 900,
    "pr_mode": "strict",
    "required_checks": ["proof", "governance"],
    "agent_apps": ["claude"],
    "review_mode": "team",  # brief 277 (ADR-0179)
    "minutes_warn": 80,  # brief 324 (ADR-0184)
}


def test_ac1_defaults_when_no_config_exists(tmp_path):
    """REQ-010 AC1: rule 5."""
    assert common.load_config(tmp_path) == DEFAULTS


def test_ac1_agk_toml_is_read(tmp_path):
    """REQ-010 AC1: rule 5."""
    text = 'default_branch = "master"\ntest_dirs = ["pkg/tests"]\nlint_paths = ["x"]\n'
    (tmp_path / "agk.toml").write_text(text)
    cfg = common.load_config(tmp_path)
    assert cfg["default_branch"] == "master"
    assert cfg["test_dirs"] == ["pkg/tests"] and cfg["lint_paths"] == ["x"]


def test_ac1_inbox_hours_defaults_to_48_and_is_read_from_agk_toml(tmp_path):
    """REQ-010 AC1: rule 5; REQ-018 AC2: SPEC-0009 rule 7 carries the setting."""
    assert common.load_config(tmp_path)["inbox_hours"] == 48
    (tmp_path / "agk.toml").write_text("inbox_hours = 24\n")
    assert common.load_config(tmp_path)["inbox_hours"] == 24


def test_ac1_pyproject_tool_agk_is_the_fallback(tmp_path):
    """REQ-010 AC1: rule 5 (earlier installs)."""
    (tmp_path / "pyproject.toml").write_text('[tool.agk]\ntest_dirs = ["spec"]\n')
    cfg = common.load_config(tmp_path)
    assert cfg["test_dirs"] == ["spec"] and cfg["default_branch"] == "main"


def test_ac1_agk_toml_wins_over_pyproject(tmp_path):
    """REQ-010 AC1: rule 5."""
    (tmp_path / "agk.toml").write_text('test_dirs = ["a"]\n')
    (tmp_path / "pyproject.toml").write_text('[tool.agk]\ntest_dirs = ["b"]\n')
    assert common.load_config(tmp_path)["test_dirs"] == ["a"]


def test_ac1_check_requirements_uses_test_dirs_from_agk_toml(repo):
    """REQ-010 AC1: rule 5."""
    repo.commit(
        {
            "docs/requirements.md": "### REQ-001 — t\n\n- Status: done\n",
            "pkg/tests/test_t.py": "# REQ-001\n",
            "agk.toml": 'test_dirs = ["pkg/tests"]\n',
        }
    )
    assert repo.run("check_requirements.py").returncode == 0


def test_ac1_config_cli_prints_values_and_refuses_unknown_keys(repo):
    """REQ-010 AC1: rule 10 (agk.mk reads lint_paths through config.py)."""
    repo.commit({"agk.toml": 'lint_paths = ["a", "b/c"]\n'})
    proc = repo.run("config.py", "lint_paths")
    assert proc.returncode == 0 and proc.stdout.strip() == "a b/c"
    assert repo.run("config.py", "default_branch").stdout.strip() == "main"
    bad = repo.run("config.py", "nope")
    assert bad.returncode == 1 and "nope" in bad.stdout + bad.stderr


def on_branch(repo, branch, files):
    repo.commit({"src.txt": "1\n"}, "base")
    repo.git("branch", "-m", branch)
    repo.git("checkout", "-q", "-b", "feature")
    repo.commit(files)


def test_ac1_base_resolves_the_configured_default_branch(repo):
    """REQ-010 AC1: rule 8 (a master repository with default_branch = master is not skipped)."""
    on_branch(repo, "master", {"agk.toml": 'default_branch = "master"\n'})
    proc = repo.run("check_build_state.py")
    assert proc.returncode == 0 and "skipped" not in proc.stdout


def test_ac1_unconfigured_master_repository_still_skips_outside_ci(repo):
    """REQ-010 AC1: rule 8 (the default is main)."""
    on_branch(repo, "master", {"src.txt": "2\n"})
    assert "skipped" in repo.run("check_build_state.py").stdout


def test_ac1_ci_with_master_default_resolves_without_a_main_branch(repo):
    """REQ-010 AC1: rule 8 (a push event in CI has no AGK_BASE)."""
    on_branch(repo, "master", {"agk.toml": 'default_branch = "master"\n'})
    proc = repo.run("check_build_state.py", CI="true")
    assert proc.returncode == 0, proc.stdout


def git_dir(tmp_path: Path) -> Path:
    git = tmp_path / ".git"
    (git / "refs" / "remotes" / "origin").mkdir(parents=True)
    return git


def test_ac1_detect_default_branch_from_origin_head(tmp_path):
    """REQ-010 AC1: rule 7."""
    git = git_dir(tmp_path)
    (git / "refs" / "remotes" / "origin" / "HEAD").write_text("ref: refs/remotes/origin/master\n")
    (git / "HEAD").write_text("ref: refs/heads/other\n")
    assert common.detect_default_branch(tmp_path) == "master"


def test_ac1_detect_default_branch_from_head_without_origin(tmp_path):
    """REQ-010 AC1: rule 7."""
    git = tmp_path / ".git"
    git.mkdir()
    (git / "HEAD").write_text("ref: refs/heads/trunk\n")
    (git / "config").write_text("[core]\n\tbare = false\n")
    assert common.detect_default_branch(tmp_path) == "trunk"


def test_ac1_detect_default_branch_is_none_when_origin_exists_without_head(tmp_path):
    """REQ-010 AC1: rule 7."""
    git = git_dir(tmp_path)
    (git / "HEAD").write_text("ref: refs/heads/trunk\n")
    assert common.detect_default_branch(tmp_path) is None


def test_ac1_detect_default_branch_is_none_without_a_git_directory(tmp_path):
    """REQ-010 AC1: rule 7."""
    assert common.detect_default_branch(tmp_path) is None
    (tmp_path / ".git").write_text("gitdir: elsewhere\n")
    assert common.detect_default_branch(tmp_path) is None


def test_ac1_project_tests_is_read_and_printed(repo):
    """REQ-010 AC1: rule 5 (project_tests)."""
    repo.commit({"agk.toml": 'project_tests = "echo hi; exit 0"\n'})
    assert common.load_config(repo.root)["project_tests"] == "echo hi; exit 0"
    assert repo.run("config.py", "project_tests").stdout.strip() == "echo hi; exit 0"


def test_ac1_project_tests_is_empty_by_default(repo):
    """REQ-010 AC1: rule 5 (adopt leaves it empty)."""
    assert repo.run("config.py", "project_tests").stdout.strip() == ""


def test_ac1_test_patterns_and_mode_are_read(tmp_path):
    """REQ-010 AC1: rules 5 and 9."""
    (tmp_path / "agk.toml").write_text('mode = "adopt"\ntest_patterns = ["*_test.py"]\n')
    cfg = common.load_config(tmp_path)
    assert cfg["mode"] == "adopt" and cfg["test_patterns"] == ["*_test.py"]


def test_req066_steward_fix_briefs_is_false_by_default_and_a_non_boolean_refused(tmp_path):
    """REQ-066 AC5: brief #1715 answer 3, `[steward] fix_briefs` is `true` or `false` (default
    `false`, Q-1715-1); a number or a string is refused naming the setting, never the value."""
    import pytest

    from config import StewardSettingError, steward_settings

    assert steward_settings(tmp_path)["fix_briefs"] is False
    for value, want in (("true", True), ("false", False)):
        (tmp_path / "agk.toml").write_text(f"[steward]\nfix_briefs = {value}\n", encoding="utf-8")
        assert steward_settings(tmp_path)["fix_briefs"] is want
    for value in ("1", "'yes'", "0"):
        (tmp_path / "agk.toml").write_text(f"[steward]\nfix_briefs = {value}\n", encoding="utf-8")
        with pytest.raises(StewardSettingError) as caught:
            steward_settings(tmp_path)
        assert str(caught.value) == "the [steward] table is refused (setting: steward.fix_briefs)"


FORMS = ["tests", "tests/", "./tests", "tests\\", ".\\tests", ".\\tests\\", "././tests//"]


def test_req079_load_config_reads_each_written_form_of_test_dirs_as_one_folder(tmp_path):
    """REQ-079: brief #1839 answer 2 (back slashes, `./` and a trailing `/`; a nested folder)."""
    entries = ", ".join(f"'{f}'" for f in [*FORMS, "tests\\unit", "web\\e2e", ".", "./", ""])
    (tmp_path / "agk.toml").write_text(f"test_dirs = [{entries}]\n", encoding="utf-8")
    got = common.load_config(tmp_path)["test_dirs"]
    assert got == ["tests"] * len(FORMS) + ["tests/unit", "web/e2e", ".", ".", "."]
    assert common.test_dirs(tmp_path, [".\\tests\\"]) == ["tests"]


def test_req079_a_non_string_or_non_list_test_dirs_is_left_for_its_reader_to_refuse(tmp_path):
    """REQ-079: brief #1839 answer 2 (environment_settings still refuses `[1]` naming test_dirs)."""
    (tmp_path / "agk.toml").write_text("test_dirs = [1, 'tests\\']\n", encoding="utf-8")
    assert common.load_config(tmp_path)["test_dirs"] == [1, "tests"]
    (tmp_path / "agk.toml").write_text("test_dirs = 'tests'\n", encoding="utf-8")
    assert common.load_config(tmp_path)["test_dirs"] == "tests"
    (tmp_path / "agk.toml").write_text("test_dirs = []\n", encoding="utf-8")
    assert common.load_config(tmp_path)["test_dirs"] == []


@pytest.mark.parametrize("form", FORMS)
def test_req079_the_markers_are_found_for_each_written_form(repo, form):
    """REQ-079: brief #1839 answers 2 and 7 (the REQ markers on Linux as on Windows)."""
    repo.commit(
        {
            "docs/requirements.md": "### REQ-001 — t\n\n- Status: done\n",
            "tests/test_t.py": "# REQ-001\n",
            "agk.toml": f"test_dirs = ['{form}']\n",
        }
    )
    found = common.find_ac_markers(
        repo.root, common.load_config(repo.root)["test_dirs"], ["test_*.py"], []
    )
    assert found, form
    assert repo.run("check_requirements.py").returncode == 0


@pytest.mark.parametrize(
    ("text", "want"),
    [("", "hold"), ('touched_files = "hold"\n', "hold"), ('touched_files = "meet"\n', "meet")],
)
def test_req079_touched_files_is_hold_by_default_or_meet(text, want, tmp_path):
    """REQ-079: brief #1844 answer 1 (`config.touched_files`)."""
    import config  # noqa: PLC0415 - the reader of the top-level key

    (tmp_path / "agk.toml").write_text(text, encoding="utf-8")
    assert config.touched_files(tmp_path) == want


@pytest.mark.parametrize("value", ['"Meet"', '"strict"', "true", "1"])
def test_req079_another_touched_files_value_is_refused_naming_the_setting(value, tmp_path):
    """REQ-079: brief #1844 answer 5 (never the value)."""
    import config  # noqa: PLC0415 - the reader of the top-level key

    (tmp_path / "agk.toml").write_text(f"touched_files = {value}\n", encoding="utf-8")
    with pytest.raises(common.CheckError) as err:
        config.touched_files(tmp_path)
    assert str(err.value) == "not an accepted value (setting: touched_files)"


def test_req072_steward_hands_follows_review_mode_and_refuses_another_value(tmp_path):
    """REQ-072: brief #2276 answer 1 (ADR-0942): `[steward] hands` is `"steward"` or `"person"`;
    unset, `"steward"` in solo mode, `"person"` in team mode and in personal mode; another value
    is refused naming `steward.hands`, never the value."""
    import pytest

    from config import StewardSettingError, steward_settings

    assert steward_settings(tmp_path)["hands"] == "steward"  # solo when review_mode is unset
    cases = (
        ('review_mode = "solo"\n', "steward"),
        ('review_mode = "team"\n', "person"),
        ('review_mode = "solo"\n[personal]\nforge = "files"\n', "person"),
        ('review_mode = "team"\n[steward]\nhands = "steward"\n', "steward"),
        ('review_mode = "solo"\n[steward]\nhands = "person"\n', "person"),
        ('[personal]\nforge = "files"\n[steward]\nhands = "steward"\n', "person"),
    )
    for text, want in cases:
        (tmp_path / "agk.toml").write_text(text, encoding="utf-8")
        assert steward_settings(tmp_path)["hands"] == want, text
    for value in ('"agent"', "true", "1", '""'):
        (tmp_path / "agk.toml").write_text(f"[steward]\nhands = {value}\n", encoding="utf-8")
        with pytest.raises(StewardSettingError) as caught:
            steward_settings(tmp_path)
        assert str(caught.value) == "the [steward] table is refused (setting: steward.hands)"


@pytest.mark.parametrize(
    "text, want",
    [("", 24), ("[flow]\n", 24), ("[flow]\nstatus_hours = 0\n", 0),
     ("[flow]\nstatus_hours = 24\n", 24), ("[flow]\nstatus_hours = 720\n", 720),
     ("[flow]\nstatus_hours = 1\n", 1)],
)  # fmt: skip
def test_req003_status_hours_is_a_whole_number_from_0_to_720(text, want, tmp_path):
    """REQ-003 AC4: brief #2428 answer 7 (ADR-0999): `[flow] status_hours`, 24 when unset, 0 off."""
    from config import KIT_SETTINGS, TABLE_KEYS, status_hours

    (tmp_path / "agk.toml").write_text(text, encoding="utf-8")
    assert status_hours(tmp_path) == want
    assert "status_hours" in TABLE_KEYS["flow"] and "flow" in KIT_SETTINGS  # a known key


@pytest.mark.parametrize("value", ["true", "-1", "1.5", '"24"', "721", "[24]"])
def test_req003_another_status_hours_is_refused_naming_the_setting(value, tmp_path):
    """REQ-003 AC4: brief #2428 answer 7: refused naming `flow.status_hours`, never the value."""
    from config import StatusHoursSettingError, status_hours

    (tmp_path / "agk.toml").write_text(f"[flow]\nstatus_hours = {value}\n", encoding="utf-8")
    with pytest.raises(StatusHoursSettingError) as caught:
        status_hours(tmp_path)
    assert str(caught.value) == (
        "[flow] status_hours must be a whole number from 0 to 720 (setting: flow.status_hours)"
    )
