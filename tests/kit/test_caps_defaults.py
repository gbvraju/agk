"""Build caps are on by default (brief #2459, amendment 316 to SPEC-0049, ADR-1007).

REQ-056 AC1: `config.caps_settings` gives the kit's default caps (`config.DEFAULT_CAPS`, the
owner's values of Q-B9-1) when `agk.toml` has no `[caps]` table; a table holding only
`enabled = false` gives no cap; `enabled` in any other form or place is refused naming
`caps.enabled`, never the value; a full table still wins whole and a table missing a size is still
refused. The sweep prints an `OVER` line with no table at all, so a later change that makes the
defaults None again fails here. REQ-056 AC6: `check_protected_changes.py` asks the
`Caps-evidence:` line only for a table that holds numbers. Fixtures in `tmp_path`, saved responses
through a `gh` stub, invented data, no network. The tests were written first (answer 10).
"""

from __future__ import annotations

import pytest
import test_caps as tc
import test_caps_evidence as tce
import test_conductor_commands as tcc
from test_conductor_commands import ago, sweep
from test_session import comment

import config

stub = tcc.stub  # the fixtures of the sweep tests, shared
proj = tcc.proj
ODD = 987654321  # a value that a refusal must never print
DEFAULTS = {
    "S": {"tokens": 50_000_000, "hours": 4},
    "M": {"tokens": 150_000_000, "hours": 12},
    "L": {"tokens": 300_000_000, "hours": 24},
}
OFF = "[caps]\nenabled = false\n"


# --- the reader (answers 1 and 2) -------------------------------------------------------------


def test_no_table_gives_the_default_caps(tmp_path):
    """REQ-056 AC1: answer 1, no `[caps]` table gives the owner's defaults (Q-B9-1)."""
    assert config.DEFAULT_CAPS == DEFAULTS
    assert config.caps_settings(tc.root_with(tmp_path, "[flow]\n")) == DEFAULTS


def test_the_defaults_are_a_copy(tmp_path):
    """REQ-056 AC1: answer 1, a caller that changes what it was given never moves the defaults."""
    caps = config.caps_settings(tc.root_with(tmp_path, "[flow]\n"))
    caps["S"]["hours"] = 1
    assert config.DEFAULT_CAPS == DEFAULTS


def test_the_off_table_gives_no_cap(tmp_path):
    """REQ-056 AC1: answer 2, a table holding only `enabled = false` caps nothing."""
    assert config.caps_settings(tc.root_with(tmp_path, OFF)) is None


def test_a_full_table_still_wins_whole(tmp_path):
    """REQ-056 AC1: answer 1, a full table replaces the defaults, with or without `enabled = true`."""
    for text in (tc.FULL, tc.FULL.replace("[caps]\n", "[caps]\nenabled = true\n")):
        assert config.caps_settings(tc.root_with(tmp_path, text)) == {
            "S": {"tokens": 1000, "hours": 2},
            "M": {"tokens": 5000, "hours": 4},
            "L": {"tokens": 9000, "hours": 8},
        }


def test_a_table_missing_a_size_is_still_refused(tmp_path):
    """REQ-056 AC1: answer 1, no per-size merge with the defaults."""
    text = tc.FULL.replace("M = { tokens = 5000, hours = 4 }\n", "")
    with pytest.raises(config.CapsSettingError) as raised:
        config.caps_settings(tc.root_with(tmp_path, text))
    assert str(raised.value).endswith("(setting: caps.M)")


@pytest.mark.parametrize(
    "text",
    [
        f"[caps]\nenabled = {ODD}\n",
        f'[caps]\nenabled = "{ODD}"\n',
        tc.FULL.replace("[caps]\n", f"[caps]\nenabled = {ODD}\n"),
        tc.FULL.replace("[caps]\n", "[caps]\nenabled = false\n"),
        "[caps]\nenabled = false\nS = { tokens = 1, hours = 1 }\n",
        "[caps]\nenabled = true\n",
    ],
)
def test_enabled_in_another_form_is_refused_naming_the_setting(tmp_path, text):
    """REQ-056 AC1: answer 2, a non-boolean, `false` beside a size and `true` alone are refused
    naming caps.enabled, never the value."""
    with pytest.raises(config.CapsSettingError) as raised:
        config.caps_settings(tc.root_with(tmp_path, text))
    message = str(raised.value)
    assert message.endswith("(setting: caps.enabled)")
    assert str(ODD) not in message


# --- the sweep (answer 9: the class stays closed) ----------------------------------------------


def test_the_sweep_with_no_table_marks_a_build_past_the_default_hours(proj, stub):
    """REQ-056 AC1: answer 9, no table, a size M build 13 hours into its turn prints OVER."""
    proj.write("agk.toml", "[flow]\nconductor_poll_seconds = 1\n")
    report = comment(2, "builder", "Progress: abc1234 done 1/4; next: 2; Usage: 10 tokens", ago(5))
    tc.open_build(stub, "Brief: #9\n", [report], [tc.take_hours_ago(13)])
    lines = sweep(proj, stub)
    assert "OVER #9 13.0/12 hours #7" in lines
    assert not [x for x in lines if x.startswith("UNKNOWN")]


def test_the_sweep_with_the_off_table_marks_nothing(proj, stub):
    """REQ-056 AC1: answer 2, `enabled = false` is today's behaviour: no line, no brief read."""
    proj.write("agk.toml", OFF)
    tc.open_build(stub, "Brief: #9\n", [], [tc.take_hours_ago(30)])
    lines = sweep(proj, stub)
    assert not [x for x in lines if x.startswith(("OVER", "UNKNOWN"))]
    assert not [c for c in stub.calls() if c[1].endswith("issues/9")]


# --- the evidence line (answer 3) --------------------------------------------------------------

NUMBERS = tce.NEW_CAPS_TOML
OFF_TOML = tce.NO_CAPS_TOML + "\n" + OFF


@pytest.mark.parametrize(
    ("base", "new"),
    [
        (tce.NO_CAPS_TOML, OFF_TOML),  # adding the off table
        (OFF_TOML, tce.NO_CAPS_TOML),  # removing it, so the defaults apply
        (NUMBERS, tce.NO_CAPS_TOML),  # removing a table with numbers, so the defaults apply
        (NUMBERS, OFF_TOML),  # turning a table with numbers off
    ],
)
def test_no_evidence_line_without_numbers(repo, tmp_path, base, new):
    """REQ-056 AC6: answer 3, a change that leaves no numbers needs only the ADR."""
    tce.make_base(repo, base)
    tce.change(repo, new)
    proc = tce.check(repo, tmp_path)
    assert proc.returncode == 0, proc.stdout


@pytest.mark.parametrize("base", [tce.NO_CAPS_TOML, OFF_TOML, tce.BASE_TOML])
def test_numbers_still_need_the_evidence_line(repo, tmp_path, base):
    """REQ-056 AC6: answer 3, a table with numbers, new or changed, still needs the line."""
    tce.make_base(repo, base)
    tce.change(repo, NUMBERS)
    proc = tce.check(repo, tmp_path)
    assert proc.returncode == 1
    assert "SPEC-0049 rule 13" in proc.stdout
    assert tce.CAP_FIGURE not in proc.stdout
    assert tce.check(repo, tmp_path, tce.GOOD).returncode == 0


def test_enabled_true_beside_the_same_numbers_needs_no_line(repo, tmp_path):
    """REQ-056 AC6: answer 3, `enabled` is ignored when the numbers are compared."""
    tce.make_base(repo, tce.BASE_TOML)
    tce.change(repo, tce.BASE_TOML.replace("[caps]\n", "[caps]\nenabled = true\n"))
    proc = tce.check(repo, tmp_path)
    assert proc.returncode == 0, proc.stdout
