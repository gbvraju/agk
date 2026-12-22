"""One autopilot setting, one command and a relaxed budget (brief #1390, ADR-0587).

REQ-071. SPEC-0064 build (d), rules 7, 8 and 11. `[autopilot] mode` is `off`, `assist` or `on`
(`assist` when the table has no `mode`; today's settings while the table is absent), refused naming
the setting; `daily_budget` is absent or `"off"` by default and limits nothing; a figure reached
stops new build and fix jobs only, and `autopilot.py budget off [--today]` relaxes it in the git
directory. `autopilot.py on|off` installs or removes the one scheduler entry and runs the machine
checks, which warn naming the setting and change no power setting; `agk doctor` warns
`autopilot-settings` while the old settings are set. The scheduler, `gh`, the adapter, the memory,
the spend and the clock are test doubles; data is invented (`example.com`, `cb-example-1`).
"""

from __future__ import annotations

import json
import os
import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

NOW = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
KINDS = ("review", "build", "fix", "steward", "conductor")


def project(tmp_path, toml: str = ""):
    root = tmp_path / "proj"
    root.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(root)], check=True)  # nosec B603 B607 - fixed list
    (root / "agk.toml").write_text(toml, encoding="utf-8")
    return root


def tracked_changes(root) -> str:
    done = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=all"],
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    return done.stdout


class Machine:
    """The commands a machine answers: a crontab, `gh`, the sleep state; every call is kept."""

    def __init__(self, crontab: str = "", gh: int = 0, sleep: str = "masked"):
        self.crontab, self.gh, self.sleep, self.calls = crontab, gh, sleep, []
        self.read = (0, "")  # (code, error output) of `crontab -l` when it fails

    def __call__(self, argv, given=None):
        self.calls.append(list(argv))
        if argv[:2] == ["crontab", "-l"]:
            return self.read if self.read[0] else (0, self.crontab)
        if argv == ["crontab", "-"]:
            self.crontab = given
            return 0, ""
        if argv[:2] == ["gh", "auth"]:
            return self.gh, ""
        if argv[:1] == ["systemctl"]:
            return 0, self.sleep + "\n"
        return 0, ""


@pytest.fixture
def machine(monkeypatch):
    import autopilot
    import conductor

    found = Machine()
    monkeypatch.setattr(autopilot, "run_command", found)
    monkeypatch.setattr(conductor, "memory_line", lambda root: ("watchdog: memory 16 GB", True))
    monkeypatch.setattr(autopilot, "day_spend", lambda root, day: 1000)
    monkeypatch.setattr(autopilot, "PROC_VERSION", Path("/nonexistent/agk-example"))  # not WSL
    return found


ON = '[autopilot]\nmode = "on"\n'
ADAPTER = f'[flow]\nlaunch_adapter = "{sys.executable} -c pass"\n'


# --- rule 7: the setting ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "toml, mode",
    [
        ("", None),
        ("[autopilot]\n", "assist"),
        ('[autopilot]\nmode = "off"\n', "off"),
        ('[autopilot]\nmode = "assist"\n', "assist"),
        ('[autopilot]\nmode = "on"\n', "on"),
    ],
)
def test_the_mode_is_read_with_assist_when_unset_and_none_without_the_table(tmp_path, toml, mode):
    """REQ-071 AC5: rule 7 (Q-S0064-2: assist for a new table; no table keeps today's settings)."""
    import config

    found = config.autopilot_settings(project(tmp_path, toml))
    assert found["mode"] == mode and found["interval_minutes"] == 5
    assert found["daily_budget"] is None


@pytest.mark.parametrize(
    "toml, setting",
    [
        ('[autopilot]\nmode = "turbo-secret"\n', "autopilot.mode"),
        ('[autopilot]\nmode = "turbo-secret"\nshow_jobs = 3\n', "autopilot.mode"),
        ("[autopilot]\ninterval_minutes = 0\n", "autopilot.interval_minutes"),
        ('[autopilot]\ndaily_budget = "turbo-secret"\n', "autopilot.daily_budget"),
        ("[autopilot]\ndaily_budget = 0\n", "autopilot.daily_budget"),
        ("[autopilot]\ndaily_budget = true\n", "autopilot.daily_budget"),
        ('[autopilot]\ncolour = "turbo-secret"\n', "autopilot.colour"),
        ('autopilot = "turbo-secret"\n', "autopilot"),
    ],
)
def test_another_value_is_refused_naming_the_setting_never_the_value(tmp_path, toml, setting):
    """REQ-071 AC5: rule 7 (refused naming the setting)."""
    import config

    with pytest.raises(config.AutopilotSettingError) as caught:
        config.autopilot_settings(project(tmp_path, toml))
    assert f"(setting: {setting})" in str(caught.value)
    assert "turbo-secret" not in str(caught.value)


def test_the_budget_is_a_whole_number_of_tokens_or_off(tmp_path):
    """REQ-071 AC6: rule 8 (absent or "off" is no limit)."""
    import config

    assert config.autopilot_settings(project(tmp_path, '[autopilot]\ndaily_budget = "off"\n'))[
        "daily_budget"
    ] is None  # fmt: skip
    other = tmp_path / "other"
    other.mkdir()
    assert config.autopilot_settings(project(other, "[autopilot]\ndaily_budget = 50000\n"))[
        "daily_budget"
    ] == 50000  # fmt: skip


@pytest.mark.parametrize(
    "mode, allowed",
    [
        ("off", set()),
        ("assist", {"review", "steward", "conductor"}),
        ("on", set(KINDS)),
        (None, set(KINDS)),  # no table: today's settings decide, as before this build
    ],
)
def test_off_starts_nothing_assist_needs_the_yes_for_a_builder_on_starts_all(mode, allowed):
    """REQ-071 AC5: rule 7 (Q-S0064-8: in assist only the owner's recorded yes starts a builder)."""
    import autopilot

    assert {k for k in KINDS if autopilot.mode_allows(mode, k)} == allowed
    assert autopilot.mode_allows("assist", "build", owner_yes=True)
    assert not autopilot.mode_allows("off", "build", owner_yes=True)


def test_off_prints_the_commands_a_person_would_run(tmp_path, machine, monkeypatch, capsys):
    """REQ-071 AC5: rule 7 (`off`: nothing starts by itself; the commands are printed)."""
    import autopilot

    root = project(tmp_path, '[autopilot]\nmode = "off"\n')
    monkeypatch.setattr(autopilot, "status", lambda root: 0)
    assert autopilot.main(["status", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "autopilot: mode off; nothing starts by itself" in out
    assert "python3 scripts/agk/conductor.py watchdog --pass" in out


def test_the_old_settings_are_named_while_no_autopilot_table_is_set(tmp_path):
    """REQ-071 AC5: rule 7 (read for one release; doctor's `autopilot-settings` names them)."""
    import doctor

    import config

    root = project(tmp_path, '[flow]\nauto_start = true\nlaunch_adapter = "x"\n[capacity]\n')
    assert config.autopilot_settings(root)["legacy"] == ["auto_start", "launch_adapter", "capacity"]
    found = doctor.autopilot_settings_result(root)
    assert found.status == "fail"
    assert "auto_start" in found.message and "[capacity]" in found.message
    assert '"x"' not in found.message and doctor.CHECKS["autopilot-settings"][0] == "warn"
    quiet = tmp_path / "quiet"
    quiet.mkdir()
    assert doctor.autopilot_settings_result(
        project(quiet, '[autopilot]\nmode = "on"\n')
    ).status == ("ok")


# --- rule 8: the budget -----------------------------------------------------------------------


def test_with_no_budget_nothing_is_stopped_and_the_spend_is_shown(tmp_path, machine):
    """REQ-071 AC6: rule 8 (the default limits nothing; the day's spend still shows)."""
    import autopilot

    root = project(tmp_path, '[autopilot]\nmode = "on"\n')
    for kind in KINDS:
        assert autopilot.job_allowed(root, kind, NOW)[0]
    assert autopilot.budget_line(root, NOW) == "budget: off; spend 2026-11-16: 1000 tokens"


def test_a_reached_budget_stops_build_and_fix_only_and_says_so_once(tmp_path, machine, monkeypatch):
    """REQ-071 AC6: rule 8 (review and owner-answer jobs still run; the owner is told once)."""
    import autopilot

    root = project(tmp_path, '[autopilot]\nmode = "on"\ndaily_budget = 1000\n')
    allowed = {k: autopilot.job_allowed(root, k, NOW) for k in KINDS}
    assert {k for k, (ok, _) in allowed.items() if ok} == {"review", "steward", "conductor"}
    assert "budget reached (setting: autopilot.daily_budget)" in allowed["build"][1]
    assert autopilot.budget_note(root, NOW) and not autopilot.budget_note(root, NOW)
    assert autopilot.budget_note(root, NOW + timedelta(days=1))  # a new UTC day tells again
    monkeypatch.setattr(autopilot, "day_spend", lambda root, day: 999)
    assert autopilot.job_allowed(root, "build", NOW)[0]


def test_an_unreadable_spend_is_unknown_never_zero_and_stops_a_set_budget(
    tmp_path, machine, monkeypatch
):
    """REQ-071 AC6: rule 8 (Q-S0064-6: unknown stops new build jobs only while a figure is set)."""
    import autopilot

    monkeypatch.setattr(autopilot, "day_spend", lambda root, day: None)
    root = project(tmp_path, ON + "daily_budget = 1000\n")
    assert "spend 2026-11-16: unknown" in autopilot.budget_line(root, NOW)
    assert " 0 tokens" not in autopilot.budget_line(root, NOW)
    assert not autopilot.job_allowed(root, "fix", NOW)[0]
    assert autopilot.job_allowed(root, "review", NOW)[0]


def test_budget_off_relaxes_at_once_and_today_ends_with_the_utc_day(tmp_path, machine, capsys):
    """REQ-071 AC6: rule 8 (kept in the git directory; no tracked file changes)."""
    import autopilot

    root = project(tmp_path, ON + "daily_budget = 1000\n")
    before = tracked_changes(root)
    assert autopilot.main(["budget", "off", "--today", "--root", str(root)], now=NOW) == 0
    assert autopilot.job_allowed(root, "build", NOW)[0]
    assert "relaxed for 2026-11-16" in autopilot.budget_line(root, NOW)
    assert not autopilot.job_allowed(root, "build", NOW + timedelta(days=1))[0]
    assert autopilot.main(["budget", "off", "--root", str(root)], now=NOW) == 0
    assert autopilot.job_allowed(root, "build", NOW + timedelta(days=9))[0]
    assert "relaxed until set again" in autopilot.budget_line(root, NOW)
    assert autopilot.main(["budget", "on", "--root", str(root)], now=NOW) == 0
    assert not autopilot.job_allowed(root, "build", NOW)[0]
    assert tracked_changes(root) == before
    assert (root / ".git" / "agk" / "autopilot.json").is_file()


# --- rules 7 and 11: the command and the machine checks ---------------------------------------


def test_on_installs_one_entry_and_edits_no_tracked_file(tmp_path, machine, capsys, monkeypatch):
    """REQ-071 AC5: rule 7 (one command, no file edit; the protected mode change is printed)."""
    import autopilot

    monkeypatch.setattr(autopilot, "PLATFORM", "linux")
    root = project(tmp_path, ADAPTER)
    (root / ".gitignore").write_text(".claude/settings.local.json\n", encoding="utf-8")  # #2525
    machine.crontab = "0 1 * * * echo kept-example\n"
    before = tracked_changes(root)
    assert autopilot.main(["on", "--root", str(root)], now=NOW) == 0
    assert autopilot.main(["on", "--root", str(root)], now=NOW) == 0
    lines = machine.crontab.splitlines()
    assert lines[0] == "0 1 * * * echo kept-example"
    ours = [x for x in lines if x.endswith(autopilot.ENTRY_TAG)]
    assert len(ours) == 1 and ours[0].startswith("*/5 * * * * ")
    assert "conductor.py watchdog --pass" in ours[0]
    out = capsys.readouterr().out
    assert 'mode = "on"' in out and "ADR" in out  # printed, never written
    assert tracked_changes(root) == before
    assert autopilot.main(["off", "--root", str(root)], now=NOW) == 0
    assert machine.crontab.splitlines() == ["0 1 * * * echo kept-example"]


@pytest.mark.parametrize(
    "answer, written",
    [
        ((1, "no crontab for cb-example-1\n"), True),  # no crontab yet: an empty one
        ((1, "crontab: cannot open the spool (permission denied)\n"), False),
        ((127, ""), False),  # crontab does not run
    ],
)
def test_a_failed_crontab_read_writes_nothing_but_no_crontab_is_empty(
    tmp_path, machine, monkeypatch, capsys, answer, written
):
    """REQ-071 AC5: rule 7 (a failed read never wipes the person's other entries)."""
    import autopilot

    monkeypatch.setattr(autopilot, "PLATFORM", "linux")
    root = project(tmp_path, ADAPTER)
    machine.crontab, machine.read = "0 1 * * * echo kept-example\n", answer
    code = autopilot.main(["on", "--root", str(root)], now=NOW)
    wrote = ["crontab", "-"] in machine.calls
    assert wrote is written and code == (0 if written else 1)
    if written:
        assert machine.crontab.endswith(autopilot.ENTRY_TAG + "\n")
        assert "kept-example" not in machine.crontab  # the double's empty crontab was read
    else:
        assert machine.crontab == "0 1 * * * echo kept-example\n"
        assert "(setting: crontab)" in capsys.readouterr().out


def test_on_and_off_on_windows_use_one_named_task(tmp_path, machine, monkeypatch):
    """REQ-071 AC5: rule 7 (the Windows Task Scheduler entry, created and removed by name)."""
    import autopilot

    monkeypatch.setattr(autopilot, "PLATFORM", "win32")
    root = project(tmp_path, ADAPTER + '[autopilot]\nmode = "assist"\ninterval_minutes = 7\n')
    autopilot.main(["on", "--root", str(root)], now=NOW)
    autopilot.main(["off", "--root", str(root)], now=NOW)
    made = [c for c in machine.calls if c[:1] == ["schtasks"]]
    assert made[0][:6] == ["schtasks", "/Create", "/SC", "MINUTE", "/MO", "7"]
    assert autopilot.TASK_NAME in made[0] and made[1][:2] == ["schtasks", "/Delete"]


def test_the_machine_checks_warn_naming_the_setting(tmp_path, machine, monkeypatch, capsys):
    """REQ-071 AC7: rule 11 (gh, the adapter, memory, sleep; each warning names its setting)."""
    import autopilot
    import conductor

    monkeypatch.setattr(autopilot, "PLATFORM", "linux")
    machine.gh, machine.sleep = 1, "enabled"
    monkeypatch.setattr(conductor, "memory_line", lambda root: ("watchdog: memory 1 GB", False))
    root = project(tmp_path, '[flow]\nlaunch_adapter = "no-such-adapter-example"\n')
    warnings = [x for x in autopilot.machine_checks(root) if x.startswith("warn:")]
    joined = "\n".join(warnings)
    assert "(setting: gh auth login)" in joined
    assert "(setting: flow.launch_adapter)" in joined
    assert "(setting: capacity.builder_memory_gb)" in joined
    assert "sleep" in joined and "(verify" in joined
    assert len(warnings) == 4


def test_the_checks_pass_on_a_ready_machine_and_never_change_a_power_setting(
    tmp_path, machine, monkeypatch
):
    """REQ-071 AC7: rule 11 (only reads: never powercfg, pmset or a systemctl change)."""
    import autopilot

    for platform in ("linux", "darwin", "win32"):
        monkeypatch.setattr(autopilot, "PLATFORM", platform)
        root = project(tmp_path / platform, ADAPTER)
        lines = autopilot.machine_checks(root)
        assert lines and all(x.startswith(("ok:", "warn:")) for x in lines)
        if platform == "linux":
            assert not [x for x in lines if x.startswith("warn:")]
    for call in machine.calls:
        assert call[0] not in ("powercfg", "pmset", "caffeinate")
        assert call[:1] != ["systemctl"] or call[1] == "is-enabled"


def test_retry_records_the_pull_request_and_refuses_another_word(tmp_path, machine, capsys):
    """REQ-071 AC2: rule 9 (`agk autopilot retry <n>` lifts a hold; kept in the git directory)."""
    import autopilot

    root = project(tmp_path)
    before = tracked_changes(root)
    assert autopilot.main(["retry", "41", "--root", str(root)], now=NOW) == 0
    assert autopilot.retries(root) == {"41": "2026-11-16T12:00:00Z"}
    assert autopilot.main(["retry", "forty", "--root", str(root)], now=NOW) == 2
    assert tracked_changes(root) == before


# --- brief #2492 (ADR-1027, amendment 327): two sides of one laptop ----------------------------

WIN = "pwsh -NoProfile -File scripts/start-session-windows.ps1"
LIN = "bash scripts/start-session-local.sh"
BOTH = f'[autopilot]\nmode = "on"\nadapter_windows = "{WIN}"\nadapter_wsl = "{LIN}"\n'


def test_each_side_has_its_own_adapter_and_unset_is_none(tmp_path):
    """REQ-071: brief #2492 answer 6: both side adapters are read; unset is None."""
    import config

    found = config.autopilot_settings(project(tmp_path, BOTH + 'primary = "wsl"\n'))
    assert (found["adapter_windows"], found["adapter_wsl"], found["primary"]) == (WIN, LIN, "wsl")
    bare = config.autopilot_settings(project(tmp_path / "b", "[autopilot]\n"))
    assert (bare["adapter_windows"], bare["adapter_wsl"], bare["primary"]) == (None, None, None)
    gone = config.autopilot_settings(project(tmp_path / "c", ""))
    assert (gone["adapter_windows"], gone["adapter_wsl"], gone["primary"]) == (None, None, None)


@pytest.mark.parametrize(
    ("line", "setting"),
    [
        ("adapter_windows = 3", "autopilot.adapter_windows"),
        ('adapter_windows = ""', "autopilot.adapter_windows"),
        ('adapter_wsl = ["turbo-secret"]', "autopilot.adapter_wsl"),
        ('adapter_wsl = "   "', "autopilot.adapter_wsl"),
        (f'adapter_wsl = "{WIN}"', "autopilot.adapter_wsl"),
    ],
)
def test_a_side_adapter_of_another_kind_is_refused_naming_its_key(tmp_path, line, setting):
    """REQ-071: brief #2492 answer 6: a non-string, an empty value or a `.ps1` on the WSL side."""
    import config

    root = project(tmp_path, f"[autopilot]\n{line}\n")
    with pytest.raises(config.AutopilotSettingError) as caught:
        config.autopilot_settings(root)
    assert str(caught.value).endswith(f"(setting: {setting})")
    assert "turbo-secret" not in str(caught.value) and ".ps1" not in str(caught.value)


@pytest.mark.parametrize(
    "toml",
    [
        BOTH,  # both adapters and no primary
        BOTH + 'primary = "linux"\n',  # another value
        BOTH + "primary = true\n",
        f'[autopilot]\nadapter_windows = "{WIN}"\nprimary = "wsl"\n',  # a side with no adapter
    ],
)
def test_the_primary_is_refused_naming_its_key(tmp_path, toml):
    """REQ-071: brief #2492 answer 6: `primary` is required with both, `wsl` or `windows`, and
    names a side with an adapter."""
    import config

    with pytest.raises(config.AutopilotSettingError) as caught:
        config.autopilot_settings(project(tmp_path, toml))
    assert str(caught.value).endswith("(setting: autopilot.primary)")


def test_one_side_or_none_keeps_a_single_supervisor_and_adapter_covers_a_side(tmp_path):
    """REQ-071: brief #2492 answer 6: one side adapter needs no primary; `adapter` serves a side."""
    import config

    one = config.autopilot_settings(project(tmp_path, f'[autopilot]\nadapter_wsl = "{LIN}"\n'))
    assert one["primary"] is None
    toml = f'[autopilot]\nadapter = "{LIN}"\nadapter_windows = "{WIN}"\nprimary = "wsl"\n'
    assert config.autopilot_settings(project(tmp_path / "b", toml))["primary"] == "wsl"


@pytest.mark.parametrize(
    ("env", "platform", "kernel", "side"),
    [
        ({}, "win32", "", "windows"),
        ({"WSL_DISTRO_NAME": "Ubuntu-24.04"}, "linux", "", "wsl"),
        ({}, "linux", "Linux version 6.6.0-microsoft-standard-WSL2", "wsl"),
        ({}, "linux", "Linux version 6.8.0-generic", None),
        ({}, "darwin", "", None),
    ],
)
def test_the_side_of_the_supervisor(tmp_path, env, platform, kernel, side):
    """REQ-071: brief #2492 answer 1: `wsl` under WSL, `windows` on win32, else none."""
    import launch

    version = tmp_path / "version"
    version.write_text(kernel, encoding="utf-8")
    assert launch.supervisor_side(env, platform, version) == side


@pytest.mark.parametrize(
    ("toml", "side", "found"),
    [
        (BOTH + 'primary = "wsl"\n', "wsl", (LIN, "autopilot.adapter_wsl")),
        (BOTH + 'primary = "wsl"\n', "windows", (WIN, "autopilot.adapter_windows")),
        (
            f'[autopilot]\nadapter = "{LIN}"\nadapter_windows = "{WIN}"\nprimary = "wsl"\n',
            "wsl",
            (LIN, "autopilot.adapter_wsl"),
        ),  # fmt: skip
        (f'[autopilot]\nadapter_windows = "{WIN}"\n', "wsl", (None, "autopilot.adapter_wsl")),
        (
            BOTH + 'primary = "wsl"\nadapter = "x-example"\n',
            None,
            ("x-example", "autopilot.adapter"),
        ),
        (f'[autopilot]\nadapter = "{LIN}"\n', "wsl", (LIN, "autopilot.adapter")),
    ],
)
def test_each_side_starts_jobs_with_its_own_adapter(tmp_path, toml, side, found):
    """REQ-071: brief #2492 answer 1: a side's own adapter, else `adapter`; a side with neither
    names `autopilot.adapter_<side>`; Linux and macOS read `adapter` alone, as today."""
    import launch

    assert launch.autopilot_adapter(project(tmp_path, toml), side) == found


def test_the_old_flow_settings_on_a_side_name_the_table_that_runs_both(tmp_path, monkeypatch):
    """REQ-071: brief #2492 answer 6: `[flow] auto_start` and `launch_adapter` without
    `[autopilot]` keep one supervisor, and status names `[autopilot]` as the way to run both."""
    import autopilot
    import launch

    root = project(tmp_path, f'[flow]\nauto_start = true\nlaunch_adapter = "{LIN}"\n')
    monkeypatch.setattr(launch, "supervisor_side", lambda *a, **k: "wsl")
    lines = autopilot.supervisor_lines(root, NOW)
    assert lines == [
        "supervisor: one side; run both with [autopilot] adapter_windows, adapter_wsl and primary "
        "(setting: autopilot.primary)"
    ]
    monkeypatch.setattr(launch, "supervisor_side", lambda *a, **k: None)
    assert autopilot.supervisor_lines(root, NOW) == []  # Linux and macOS: unchanged


# --- brief #2525: an unattended conductor never stops for a permission prompt -----------------

LOCAL = ".claude/settings.local.json"
PERSON = {"permissions": {"allow": ["Bash(echo example:*)"], "deny": ["Read(x)"]}, "model": "m"}


def local_file(root: Path, text: str | None = None) -> Path:
    path = root / LOCAL
    path.parent.mkdir(parents=True, exist_ok=True)
    if text is not None:
        path.write_text(text, encoding="utf-8")
    return path


def test_req071_the_scratch_rules_name_this_machines_temp_folder_in_the_absolute_form(
    tmp_path, monkeypatch
):
    """REQ-071: brief #2525 answer 2 and Q-2525-1 (realpath of the temp folder, `//` absolute)."""
    import tempfile

    import common

    spaced = tmp_path / "Temp Folder"
    spaced.mkdir()
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(spaced))
    real = Path(os.path.realpath(spaced)).as_posix()
    assert common.scratch_rules() == [f"Edit(/{real}/agk-*/**)", f"Write(/{real}/agk-*/**)"]
    assert common.claude_path("C:\\Users\\example\\AppData\\Local\\Temp") == (
        "//c/Users/example/AppData/Local/Temp"
    )


def test_req071_the_merge_adds_once_and_keeps_every_rule_and_key_of_the_person(tmp_path):
    """REQ-071: brief #2525 answer 2 (add only what is missing, keep the rest, trailing newline)."""
    import common

    path = local_file(tmp_path, json.dumps(PERSON))
    assert common.merge_scratch_rules(tmp_path) == "local rules: added 2 (scratch folder)"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["model"] == "m" and data["permissions"]["deny"] == ["Read(x)"]
    assert data["permissions"]["allow"] == ["Bash(echo example:*)", *common.scratch_rules()]
    assert path.read_text(encoding="utf-8").endswith("}\n")
    assert common.merge_scratch_rules(tmp_path) == "local rules: present"
    assert json.loads(path.read_text(encoding="utf-8")) == data


@pytest.mark.parametrize("text", [None, "", "\n", '{"model": "m"}', "\ufeff{}"])
def test_req071_an_absent_empty_bare_or_bom_file_gets_the_rules(tmp_path, text):
    """REQ-071: brief #2525 answer 7 (absent, empty, no `permissions` key, a BOM)."""
    import common

    path = local_file(tmp_path, text)
    assert common.merge_scratch_rules(tmp_path) == "local rules: added 2 (scratch folder)"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["permissions"]["allow"] == common.scratch_rules()


@pytest.mark.parametrize(
    "text, where",
    [
        ('{"permissions": {}}x', "line 1 column 20"),
        ('{\n  "permissions": {"allow": [\n', "line 3 column 1"),
    ],
)
def test_req071_a_file_that_does_not_load_is_named_and_left_alone(tmp_path, text, where):
    """REQ-071: brief #2525 answer 3 and Q-2525-2 (line and column, never a value, no repair)."""
    import common

    path = local_file(tmp_path, text)
    line = common.merge_scratch_rules(tmp_path)
    assert line == f"warn: {LOCAL} does not load: {where} (setting: {LOCAL})"
    assert path.read_text(encoding="utf-8") == text
    assert common.settings_problems(tmp_path) == [line]


def test_req071_a_link_a_folder_bad_bytes_or_an_allow_not_a_list_is_never_written(tmp_path):
    """REQ-071: brief #2525 answers 5 and 7 (named by the setting, never its value)."""
    import common

    cases = {}
    link = local_file(tmp_path / "link")
    (tmp_path / "target.json").write_text("{}", encoding="utf-8")
    link.symlink_to(tmp_path / "target.json")
    cases["link"] = None
    local_file(tmp_path / "folder").mkdir()
    cases["folder"] = None
    local_file(tmp_path / "bytes").write_bytes(b'{"x": "\xff"}')
    cases["bytes"] = b'{"x": "\xff"}'
    local_file(tmp_path / "notlist", '{"permissions": {"allow": "Read"}}')
    cases["notlist"] = b'{"permissions": {"allow": "Read"}}'
    for name, before in cases.items():
        line = common.merge_scratch_rules(tmp_path / name)
        assert line.startswith(f"warn: {LOCAL} ") and line.endswith(f"(setting: {LOCAL})"), line
        if before is not None:
            assert (tmp_path / name / LOCAL).read_bytes() == before
    assert (tmp_path / "target.json").read_text(encoding="utf-8") == "{}"


@pytest.mark.parametrize("temp", ["/tmp", "fresh"])  # nosec B108 - a folder name, never written
def test_req071_the_plugin_rules_written_first_are_kept(tmp_path, monkeypatch, temp):
    """REQ-071: brief #2525 answer 5 (`[kit] layout = "plugin"`: local_rules, then the merge).
    The merge adds only the scratch rules the copied rules lack: with the temp folder at `/tmp`
    the kit's own `Edit(//tmp/agk-*/**)` (brief #2569) is already there."""
    import tempfile

    import common

    if temp == "fresh":
        (tmp_path / "temp").mkdir()
        temp = str(tmp_path / "temp")
    monkeypatch.setattr(tempfile, "gettempdir", lambda: temp)
    kit = Path(__file__).resolve().parents[2]
    path = local_file(tmp_path)
    path.write_bytes(common.local_rules(kit))
    before = json.loads(path.read_text(encoding="utf-8"))["permissions"]
    missing = [rule for rule in common.scratch_rules() if rule not in before["allow"]]
    assert missing, "a scratch rule the kit's settings lack is added"
    line = common.merge_scratch_rules(tmp_path)
    assert line == f"local rules: added {len(missing)} (scratch folder)"
    after = json.loads(path.read_text(encoding="utf-8"))["permissions"]
    assert after["allow"] == [*before["allow"], *missing]
    assert all(rule in after["allow"] for rule in common.scratch_rules())
    assert {k: v for k, v in after.items() if k != "allow"} == {
        k: v for k, v in before.items() if k != "allow"
    }


def test_req071_the_machine_checks_name_a_settings_file_that_does_not_load(
    tmp_path, machine, monkeypatch
):
    """REQ-071: brief #2525 answer 3 (both settings files are read; a good one is ok)."""
    import autopilot

    monkeypatch.setattr(autopilot, "PLATFORM", "linux")
    root = project(tmp_path, ADAPTER)
    assert "ok: the settings files load" in autopilot.machine_checks(root)
    local_file(root, "{}\n,")
    (root / ".claude" / "settings.json").write_text("[", encoding="utf-8")
    warns = [x for x in autopilot.machine_checks(root) if x.startswith("warn:")]
    assert warns == [
        "warn: .claude/settings.json does not load: line 1 column 2 "
        "(setting: .claude/settings.json)",
        f"warn: {LOCAL} does not load: line 2 column 1 (setting: {LOCAL})",
    ]


def test_req071_autopilot_on_merges_the_rules_before_the_checks(
    tmp_path, machine, capsys, monkeypatch
):
    """REQ-071: brief #2525 answer 2 (`autopilot.py on`)."""
    import autopilot

    monkeypatch.setattr(autopilot, "PLATFORM", "linux")
    root = project(tmp_path, ADAPTER)
    assert autopilot.main(["on", "--root", str(root)], now=NOW) == 0
    assert "local rules: added 2 (scratch folder)" in capsys.readouterr().out
    assert autopilot.main(["on", "--root", str(root)], now=NOW) == 0
    assert "local rules: present" in capsys.readouterr().out


def stub_adapter(tmp_path: Path) -> str:
    """An adapter that keeps the settings file it found (the Windows adapter copies it)."""
    script = tmp_path / "adapter.py"
    script.write_text(
        "import pathlib, sys\nsys.stdin.read()\n"
        f"seen = pathlib.Path({str(LOCAL)!r})\n"
        f"pathlib.Path({str(tmp_path / 'seen.txt')!r}).write_text("
        "seen.read_text() if seen.is_file() else 'none')\n",
        encoding="utf-8",
    )
    return f"{sys.executable} {script}"


@pytest.mark.parametrize(
    "toml",
    ['execution = "hosted"\n', 'execution = "local"\n', '[personal]\nforge = "files"\n'],
)
def test_req071_a_role_start_merges_the_rules_before_the_adapter_runs(
    tmp_path, monkeypatch, capsys, toml
):
    """REQ-071: brief #2525 answers 2 and 5 (each execution mode and a personal sidecar get the
    merged file before any adapter starts; the line goes to stderr, the start line stays)."""
    import common
    import launch

    root = project(tmp_path / "checkout", toml)
    monkeypatch.chdir(root)
    args = ["role", "--role", "steward", "--session", "steward-1"]
    assert launch.main([*args, "--adapter", stub_adapter(tmp_path)]) == 0
    seen = json.loads((tmp_path / "seen.txt").read_text(encoding="utf-8"))
    assert seen["permissions"]["allow"] == common.scratch_rules()
    out, err = capsys.readouterr()
    assert out.strip() == "started steward steward-1"
    assert "local rules: added 2 (scratch folder)" in err


def test_req071_a_paused_kit_starts_nothing_and_writes_nothing(tmp_path, monkeypatch, capsys):
    """REQ-071: brief #2525 answer 5 (`paused = true`: the supervisor starts no role)."""
    import conductor

    root = project(tmp_path, 'paused = true\n' + ADAPTER)
    assert conductor.watchdog(root, "conductor-next") == 0
    assert "agk paused" in capsys.readouterr().out
    assert not (root / LOCAL).exists()


def claude_rule_matches(rule: str, command: str) -> bool:
    """Claude Code's `Bash(...)` rule: `*` any text, a trailing `:*` a prefix (verify)."""
    if not (rule.startswith("Bash(") and rule.endswith(")")):
        return False
    body = rule[5:-1]
    if body.endswith(":*"):
        return command.startswith(body[:-2])
    return re.fullmatch(".*".join(re.escape(x) for x in body.split("*")), command) is not None


def test_req071_each_first_command_of_the_conductor_matches_an_allow_rule():
    """REQ-071: brief #2525 answer 8 (the class stays closed: the lease take and the pause check
    of `.claude/agents/conductor.md` each match a rule of `.claude/settings.json`)."""
    kit = Path(__file__).resolve().parents[2]
    role = (kit / ".claude" / "agents" / "conductor.md").read_text(encoding="utf-8")
    allow = json.loads((kit / ".claude" / "settings.json").read_text(encoding="utf-8"))
    allow = allow["permissions"]["allow"]
    named = [
        re.search(r"`(python3 scripts/agk/conductor\.py lease --take <name>)`", role),
        re.search(r"`(gh api -H \"Accept: application/vnd\.github\.raw\" [^`]+agk\.toml)`", role),
    ]
    assert all(named), "the role file no longer names its first commands"
    for found in named:
        command = found.group(1).replace("{owner}/{repo}", "o/r").replace("<name>", "c-1")
        assert any(claude_rule_matches(r, command) for r in allow), command


def test_req071_a_write_that_fails_is_named_leaves_no_spare_file_and_the_start_goes_ahead(
    tmp_path, monkeypatch, capsys
):
    """REQ-071: brief #2525 answer 3 and fix list 7808452237 item 2 (a read-only folder, a full
    disk or a file held open: one `warn:` line, no `.tmp` left, the adapter still runs)."""
    import common
    import launch

    def refuse(*_args, **_kwargs):
        raise PermissionError("example")

    monkeypatch.setattr(common.os, "replace", refuse)
    root = project(tmp_path / "checkout")
    warn = f"warn: {LOCAL} cannot be written (setting: {LOCAL})"
    assert common.merge_scratch_rules(root) == warn
    assert sorted(p.name for p in (root / ".claude").iterdir()) == []
    monkeypatch.chdir(root)
    args = ["role", "--role", "steward", "--session", "steward-1"]
    assert launch.main([*args, "--adapter", stub_adapter(tmp_path)]) == 0
    out, err = capsys.readouterr()
    assert out.strip() == "started steward steward-1" and warn in err
    assert (tmp_path / "seen.txt").read_text(encoding="utf-8") == "none"
    assert not list((root / ".claude").glob("*.tmp"))
