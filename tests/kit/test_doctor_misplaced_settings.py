"""Brief #1245 (REQ-039, ADR-0527): a setting written in the wrong table of agk.toml is reported.

The kit reads each of its table settings from one table (`config.TABLE_KEYS`); the doctor's
`misplaced-settings` check names any such key found at the top level or in another table, with the
table it is in and the table it belongs to, never its value. The settings are invented.
"""

from __future__ import annotations

import os
import tomllib
from pathlib import Path

import doctor
import impact
import launch
from test_doctor import checks_of, run_case
from test_doctor import doctor as run_doctor

import config

KIT_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = KIT_ROOT / "kit" / "templates" / "agk.toml"
FLOW_KEYS = ("auto_start", "launch_adapter", "min_free_memory_mb")


def found(text: str) -> list[tuple[str, str, tuple[str, ...]]]:
    return config.misplaced_settings(tomllib.loads(text))


# --- answer 2: the known keys, listed once ----------------------------------------------------


def test_the_list_names_the_thirteen_tables():
    """REQ-039: brief #1245 answer 2; the `[steward]` table of brief #1320 (ADR-0557) is the
    seventh (brief #1338); the `[kit]` table of SPEC-0071 (brief #1455, ADR-0613) the eighth; the
    `[quality]` table of SPEC-0073 (brief #1933, ADR-0801) the ninth; the `[domain]` table of
    SPEC-0074 (brief #1935, ADR-0804) the tenth; the `[packs]` table of SPEC-0077 (brief #2031,
    ADR-0838) the eleventh; the `[parts]` table of SPEC-0076 (brief #2068, ADR-0858) the twelfth;
    the `[data]` table of SPEC-0075 (brief #2667, ADR-1083) the thirteenth."""
    assert set(config.TABLE_KEYS) == {
        "flow",
        "testing",
        "capacity",
        "plan",
        "design",
        "delivery",
        "steward",
        "quality",
        "domain",
        "packs",
        "parts",
        "data",
        "kit",
    }
    assert {"auto_start", "launch_adapter", "min_free_memory_mb"} <= config.TABLE_KEYS["flow"]
    assert config.TABLE_KEYS["delivery"] == frozenset({"work_type", "modules"})  # amendment 301
    assert config.TABLE_KEYS["steward"] == frozenset(
        {
            "auto_file",
            "fix_briefs",
            "settle_amendments",
            "approvals",
            "run_setup",
            "hands",  # #2276
            "setup_first",  # #2277
            "ladder_auto_file",  # #2585
            "repeat_after",  # #2585
        }
    )


def test_the_list_agrees_with_the_readers_of_each_table():
    """REQ-039: brief #1245 answer 2 (one list: a reader's own key set is the same one)."""
    assert config.TABLE_KEYS["testing"] == frozenset(impact.KEYS)
    assert config.TABLE_KEYS["capacity"] == frozenset(
        {"profile", "builders_run", *config.CAPACITY_NUMBERS}
    )


def test_the_repository_own_settings_are_all_in_their_tables():
    """REQ-039: brief #1245 answer 2 (the kit's own agk.toml reads clean)."""
    assert found((KIT_ROOT / "agk.toml").read_text(encoding="utf-8")) == []


# --- answers 1 and 4: the check ---------------------------------------------------------------


def test_a_flow_key_in_another_table_names_both_tables():
    """REQ-039: brief #1245 answers 1 and 4."""
    text = '[design]\nrender = "make page"\nauto_start = true\n'
    assert found(text) == [("auto_start", "design", ("flow",))]
    res = doctor.misplaced_settings_result(tomllib.loads(text))
    assert res.status == "fail"
    assert "auto_start" in res.message and "[design]" in res.message and "[flow]" in res.message
    assert "true" not in res.message and "make page" not in res.message


def test_the_same_key_in_flow_passes():
    """REQ-039: brief #1245 answer 4."""
    text = '[design]\nrender = "make page"\n\n[flow]\nauto_start = true\n'
    assert found(text) == []
    assert doctor.misplaced_settings_result(tomllib.loads(text)).status == "ok"


def test_a_key_at_the_top_level_is_named_as_the_top_level():
    """REQ-039: brief #1245 answer 1."""
    text = 'mode = "init"\nmin_free_memory_mb = 2048\nlaunch_adapter = "sh run.sh"\n'
    assert found(text) == [
        ("launch_adapter", "top level", ("flow",)),
        ("min_free_memory_mb", "top level", ("flow",)),
    ]
    res = doctor.misplaced_settings_result(tomllib.loads(text))
    assert res.status == "fail" and "the top level" in res.message
    assert "2048" not in res.message and "run.sh" not in res.message


def test_a_key_of_two_tables_is_at_home_in_either():
    """REQ-039: brief #1245 answer 1 (`max_builders` is read from `[flow]` and `[capacity]`)."""
    assert found("[capacity]\nmax_builders = 2\n\n[flow]\nmax_builders = 3\n") == []
    assert found("[testing]\nmax_builders = 2\n") == [
        ("max_builders", "testing", ("capacity", "flow"))
    ]


def test_each_table_key_out_of_place_is_reported():
    """REQ-039: brief #1245 answer 1 (every table of the list, not only `[flow]`)."""
    text = (
        "[engines]\n"
        'work_type = "web-app"\n'
        "iteration_days = 5\n"
        "ui_paths = []\n"
        'pr_tests = "full"\n'
        'builders_run = "here"\n'
    )
    assert {(k, w) for k, w, _ in found(text)} == {
        ("work_type", "engines"),
        ("iteration_days", "engines"),
        ("ui_paths", "engines"),
        ("pr_tests", "engines"),
        ("builders_run", "engines"),
    }


def test_a_top_level_setting_and_an_unknown_key_are_not_this_check():
    """REQ-039: brief #1245 answer 1 (only the kit's table keys; other refusals stay theirs)."""
    assert found('default_branch = "main"\npr_mode = "strict"\nsomething_else = 1\n') == []
    assert found("[flow]\nnot_a_kit_key = 1\n") == []


def test_a_top_level_setting_after_the_kit_table_belongs_at_the_top_level():
    """REQ-039: brief #2615 answers 1 and 5, `execution` appended after `[kit]` is a `[kit]` key to
    TOML; it is named with its table and the top level, never its value."""
    text = 'mode = "init"\n\n[kit]\nlayout = "plugin"\nexecution = "local"\n'
    assert found(text) == [("execution", "kit", ("top level",))]
    res = doctor.misplaced_settings_result(tomllib.loads(text))
    assert res.status == "fail"
    assert "execution is in [kit], it belongs at the top level" in res.message
    assert "local" not in res.message and "plugin" not in res.message


def test_every_top_level_setting_inside_a_listed_table_is_named():
    """REQ-039: brief #2615 answer 1, a `DEFAULT_CONFIG` key and a `TOP_KEYS` key alike."""
    text = '[flow]\nauto_start = true\npr_mode = "flow"\npaused = true\n'
    assert found(text) == [("paused", "flow", ("top level",)), ("pr_mode", "flow", ("top level",))]


def test_a_key_of_the_top_level_and_its_own_table_is_not_named():
    """REQ-039: brief #2615 answer 2, a key in both homes stays unreported in its table, and a
    table with no `TABLE_KEYS` row is judged by name only."""
    top = config.TOP_KEYS | frozenset(config.DEFAULT_CONFIG)
    for table, keys in config.TABLE_KEYS.items():
        for key in sorted(keys & top):
            assert found(f"[{table}]\n{key} = 1\n") == [], (table, key)
    assert found('[engines]\nexecution = "local"\n') == []
    assert found('[autopilot]\nmode = "init"\n') == []


def test_an_inline_or_dotted_kit_table_reads_the_same():
    """REQ-039: brief #2615 answer 2, `kit = { ... }` and `kit.execution` are the `[kit]` table."""
    want = [("execution", "kit", ("top level",))]
    assert found('kit = { layout = "plugin", execution = "local" }\n') == want
    assert found('kit.layout = "plugin"\nkit.execution = "local"\n') == want


def test_an_installed_project_without_a_kit_table_is_unchanged():
    """REQ-039: brief #2615 answer 2."""
    assert found('execution = "local"\nactions = "events"\n\n[flow]\nauto_start = true\n') == []


def test_a_misplaced_execution_is_named_beside_the_actions_refusal(tmp_path):
    """REQ-039: brief #2615 answer 3, `actions = "off"` needs local execution; the `execution`
    written inside `[kit]` is refused by the actions setting and named by this check."""
    text = 'actions = "off"\n\n[kit]\nplugin_version = "1.0.0"\nexecution = "local"\n'
    (tmp_path / "agk.toml").write_text(text, encoding="utf-8")
    try:
        config.actions_mode(tmp_path)
    except config.ActionsSettingError as exc:
        assert "setting: actions, execution" in str(exc)
    else:
        raise AssertionError("actions = off read as allowed without top-level execution")
    res = doctor.misplaced_settings_result(tomllib.loads(text))
    assert res.status == "fail" and "execution is in [kit]" in res.message


def test_no_misplaced_key_is_ok():
    """REQ-039: brief #1245 answer 1."""
    res = doctor.misplaced_settings_result({})
    assert res.status == "ok"


def test_the_check_is_a_line_of_the_doctor_report(tmp_path):
    """REQ-039: brief #1245 answer 1 (one `misplaced-settings` line in the report)."""
    assert "misplaced-settings" in doctor.CHECKS
    proc, _, dirs = run_case("ok", tmp_path, "--json")
    assert checks_of(proc.stdout)["misplaced-settings"]["status"] == "ok"
    toml = dirs["root"] / "agk.toml"
    toml.write_text("auto_start = true\n" + toml.read_text(encoding="utf-8"), encoding="utf-8")
    args = ["--api-dir", str(dirs["api"]), "--repo", "example-owner/example-repo", "--json"]
    proc = run_doctor(*args, "--kit-root", str(dirs["kit"]), str(dirs["root"]),
                      path=f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}")  # fmt: skip
    entry = checks_of(proc.stdout)["misplaced-settings"]
    assert entry["status"] == "fail" and entry["severity"] == "warn"
    assert "auto_start" in entry["message"] and "[flow]" in entry["message"]
    assert "true" not in entry["message"]
    assert proc.returncode != 0


# --- answer 3: the template -------------------------------------------------------------------


def uncommented_flow(text: str, header: bool = True) -> str:
    """The template with the lines of its commented flow block uncommented where they stand: each
    `# <key> = <value>` line of a flow key after the `[flow]` line, and that line with HEADER
    (brief #2170, ADR-0897: the line is live, with `brief_study_fails_from` set under it)."""
    keys = config.TABLE_KEYS["flow"]
    out, block = [], False
    for line in text.splitlines():
        if line == "[flow]":
            block = True
            out.append(line if header else "# [flow]")
            continue
        if block and line.split(" = ", 1)[0] in keys:
            out.append(line)
            continue
        body = line[2:] if block and line.startswith("# ") else None
        if body is not None and body.split(" = ", 1)[0] in keys and " = " in body:
            out.append(body)
        else:
            block = False
            out.append(line)
    return "\n".join(out) + "\n"


def template_text() -> str:
    return TEMPLATE.read_text(encoding="utf-8").replace("{{", "").replace("}}", "")


def test_the_template_says_where_the_flow_keys_go_and_sets_nothing():
    """REQ-039: brief #1245 answer 3 (the comment block says the keys go in the [flow] table); the
    one key it sets is the study day of brief #2170 (ADR-0897)."""
    text = template_text()
    lines = text.splitlines()
    note = lines[lines.index("[flow]") - 1]
    assert "[flow] table" in note and "misplaced-settings" in note
    assert set(tomllib.loads(text)["flow"]) == {"brief_study_fails_from"}
    assert found(text) == []


def test_the_template_flow_block_uncommented_in_place_reads_from_flow(tmp_path):
    """REQ-039: brief #1245 answer 4 (uncommenting the flow block puts its keys in `[flow]`)."""
    text = uncommented_flow(template_text())
    data = tomllib.loads(text)
    assert "auto_start" in data["flow"] and "launch_adapter" in data["flow"]
    assert found(text) == []
    text = text.replace('launch_adapter = ""', 'launch_adapter = "sh scripts/run.sh"')
    text = text.replace("auto_start = false", "auto_start = true")
    (tmp_path / "agk.toml").write_text(text, encoding="utf-8")
    assert launch.launch_settings(tmp_path) == (True, "sh scripts/run.sh")


def test_the_flow_keys_uncommented_without_the_table_line_are_reported():
    """REQ-039: brief #1245 answers 1 and 4 (the rehearsal: the keys alone, never silent)."""
    text = uncommented_flow(template_text(), header=False)
    named = {key for key, where, homes in found(text)}
    assert {"auto_start", "launch_adapter"} <= named
    assert all("flow" in homes for _, _, homes in found(text))
    res = doctor.misplaced_settings_result(tomllib.loads(text))
    assert res.status == "fail" and "auto_start is at the top level" in res.message
