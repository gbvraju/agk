"""Tests of brief #2445: a steward note or comment that names a time later than the clock is
refused before it is written (REQ-066 AC1; Covered-by: ADR-0908).

`steward_voice.time_problem` reads each time a text names against NOW; `steward.record` and the
steward guard's `body_problem` both call it. The five lessons' cases are rebuilt with invented
times; a recorded `gh` double stands in for GitHub; no network, invented data only (example.com).
"""

from __future__ import annotations

import inspect
import json
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "agk"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import steward  # noqa: E402
import steward_voice as voice  # noqa: E402
from test_steward_memory import NOW, GitHub  # noqa: E402

HOOK = ROOT / ".claude" / "hooks" / "steward_guard.py"
POST = "gh api --method POST repos/o/r/issues/9/comments"
REFUSAL = (
    "refused: a time later than the clock (setting: date -u; read the clock before writing a time)"
)
CLOCK = datetime(2026, 11, 15, 10, 15, tzinfo=UTC)  # invented: the moment of writing
IST = 330  # minutes east of UTC, the `+05:30` of `[flow] owner_utc_offset`


def at(minutes: int) -> str:
    """The `HH:MMZ` that is MINUTES after CLOCK."""
    return (CLOCK + timedelta(minutes=minutes)).strftime("%H:%MZ")


@pytest.mark.parametrize("ahead", [2, 4, 8])
def test_req066_ac1_a_time_ahead_of_the_clock_is_refused(ahead):
    """REQ-066 AC1: the lessons' miss, a time two, four or eight minutes ahead, is refused."""
    for text in (
        f"Triage: comment 7 posted at {at(ahead)}",
        f"Checked 2026-11-15T{at(ahead)[:5]}Z",
        f"Checked 2026-11-15T{at(ahead)[:5]}:30Z",
        f"Read at {at(ahead)[:5]}:00Z",
        f"Read at {at(ahead)[:5]} UTC",
    ):
        assert voice.time_problem(text, CLOCK, 0) == REFUSAL, text


def test_req066_ac1_one_minute_ahead_and_past_times_are_allowed():
    """REQ-066 AC1: one minute is the allowed skew; a dated past time is compared as written."""
    for text in (
        f"Read at {at(1)}",
        f"Read at {at(0)}",
        f"Read at {at(-30)}",
        "Read 2026-11-14T23:59Z",
        "Read 2026-11-15T10:15:59Z",
        "no time here, a ratio 10:30 and a port example.com:8080",
    ):
        assert voice.time_problem(text, CLOCK, 0) is None, text


def test_req066_ac1_a_no_date_time_just_after_midnight_reads_as_yesterday():
    """REQ-066 AC1: answer 1, more than six hours ahead is yesterday's (written after midnight)."""
    night = datetime(2026, 11, 15, 0, 20, tzinfo=UTC)
    assert voice.time_problem("The run ended at 23:50Z", night, 0) is None
    assert voice.time_problem("The run ended at 06:21Z", night, 0) is None
    assert voice.time_problem("The run ended at 06:19Z", night, 0) == REFUSAL


def test_req066_ac1_a_local_time_is_read_at_the_owner_offset():
    """REQ-066 AC1: answer 5, a zone word is read at a non-zero offset, never at `+00:00`."""
    local = (CLOCK + timedelta(minutes=IST + 4)).strftime("%H:%M")  # four minutes ahead, local
    assert voice.time_problem(f"Owner replied {local} IST", CLOCK, IST) == REFUSAL
    assert voice.time_problem(f"Owner replied {local} IST", CLOCK, 0) is None
    past = (CLOCK + timedelta(minutes=IST - 10)).strftime("%H:%M")
    assert voice.time_problem(f"Owner replied {past} IST", CLOCK, IST) is None
    for word in ("GMT", "Z"):  # the UTC words are not local zone words
        assert voice.time_problem(f"at {local} {word}", CLOCK, IST) is None


def test_req066_ac1_quoted_fenced_and_planned_times_stay():
    """REQ-066 AC1: answers 4 and 7, copied lines and a dated planned time are not refused."""
    ahead = at(4)
    for text in (
        f'Owner said (2026-11-15T{ahead[:5]}Z): "go"',
        f"Asked (2026-11-15T{ahead[:5]}Z): ship it?",
        f"> the log said {ahead}",
        f"Evidence record: run at {ahead}",
        f"Steps:\n```\nstarted {ahead}\n```\ndone",
        "The merge window is due 2026-12-31T00:00Z",
        "Paused until 2026-11-16T09:00Z",
        "See https://example.com/run/2026-11-16T09:00Z-log and id x12:30Zq",
    ):
        assert voice.time_problem(text, CLOCK, 0) is None, text
    assert voice.time_problem("The merge window opens 2026-11-16T09:00Z", CLOCK, 0) == REFUSAL
    assert voice.time_problem(f"due {ahead}", CLOCK, 0) == REFUSAL  # no date: answer 7


def test_req066_ac1_the_refusal_names_the_setting_and_no_value():
    """REQ-066 AC1: the refusal names `date -u` and neither the time nor the text."""
    found = voice.time_problem(f"Triage: secret-plan at {at(5)}", CLOCK, 0)
    assert found == REFUSAL
    assert at(5)[:5] not in found and "secret-plan" not in found


@pytest.fixture
def memory(tmp_path, monkeypatch):
    monkeypatch.setenv("AGK_STEWARD_CACHE", str(tmp_path / "cache.json"))
    (tmp_path / "agk.toml").write_text('review_mode = "solo"\n', encoding="utf-8")
    return tmp_path


def notes(gh: GitHub) -> list[str]:
    return [c["body"] for c in gh.issues.get(1, {"c": []})["c"]]


def test_req066_ac1_record_refuses_a_note_with_a_time_ahead(memory):
    """REQ-066 AC1: answer 2, a refused note writes nothing, exit 2 (the brief's Measured line)."""
    gh = GitHub()
    assert steward.start(memory, "s1", gh, NOW)[0] == 0
    before = notes(gh)
    code, lines = steward.record(memory, "Triage", f"brief #7 at {at(5)}", gh, now=CLOCK)
    assert (code, lines) == (2, [REFUSAL])
    assert notes(gh) == before
    code, _ = steward.record(memory, "Triage", f"brief #7 at {at(-5)}", gh, now=CLOCK)
    assert code == 0 and notes(gh)[-1].startswith(f"Triage: brief #7 at {at(-5)}")


def test_req066_ac1_record_reads_the_owner_offset(memory):
    """REQ-066 AC1: answer 5, `[flow] owner_utc_offset` turns the local forms on."""
    (memory / "agk.toml").write_text(
        'review_mode = "solo"\n[flow]\nowner_utc_offset = "+05:30"\n', encoding="utf-8"
    )
    gh = GitHub()
    local = (CLOCK + timedelta(minutes=IST + 4)).strftime("%H:%M")
    code, lines = steward.record(memory, "Decision", f"owner said yes {local} IST", gh, now=CLOCK)
    assert (code, lines) == (2, [REFUSAL])


def test_req066_ac1_personal_mode_refuses_the_same(memory):
    """REQ-066 AC1: answer 5, the sidecar note is checked the same, and nothing is written."""
    (memory / "agk.toml").write_text(
        'review_mode = "solo"\n[personal]\nforge = "files"\n', encoding="utf-8"
    )
    gh = GitHub()
    steward.start(memory, "s1", gh, NOW)
    path = memory / steward.PERSONAL_FILE
    before = path.read_text(encoding="utf-8") if path.is_file() else ""
    code, lines = steward.record(memory, "Decision", f"typed at {at(3)}", gh, now=CLOCK)
    assert (code, lines) == (2, [REFUSAL])
    assert (path.read_text(encoding="utf-8") if path.is_file() else "") == before
    assert gh.calls == []


def run_hook(root: Path, command: str) -> dict | None:
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(root)}
    proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(HOOK)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env={"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": str(root)},
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)["hookSpecificOutput"] if proc.stdout.strip() else None


def test_req066_ac1_the_guard_denies_a_posted_body_with_a_time_ahead(tmp_path):
    """REQ-066 AC1: answer 3, the guard reads the body file and denies with the same reason."""
    (tmp_path / "agk.toml").write_text('default_branch = "main"\n', encoding="utf-8")
    body = tmp_path / "body.md"
    soon = (datetime.now(UTC) + timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%MZ")
    body.write_text(f"Triage: checked at {soon}\n\nWho: AGK steward\n", encoding="utf-8")
    found = run_hook(tmp_path, f"{POST} -F body=@{body}")
    assert found and found["permissionDecision"] == "deny"
    assert (
        REFUSAL in found["permissionDecisionReason"]
        and soon not in found["permissionDecisionReason"]
    )
    past = (datetime.now(UTC) - timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%MZ")
    body.write_text(f"Triage: checked at {past}\n\nWho: AGK steward\n", encoding="utf-8")
    assert run_hook(tmp_path, f"{POST} -F body=@{body}") is None
    inline = run_hook(tmp_path, f"{POST} -f body='Read at {soon}'")
    assert inline and inline["permissionDecision"] == "deny"


def test_req066_ac1_every_steward_write_path_calls_the_time_check():
    """REQ-066 AC1: answer 8, the class guard: the note writer and the posted-body guard."""
    sys.path.insert(0, str(HOOK.parent))
    import steward_guard

    for module in (steward, steward_guard):  # each writer calls its clock_problem, which reads
        assert "time_problem(" in inspect.getsource(module.clock_problem)  # the one reader
    assert "clock_problem(" in inspect.getsource(steward.record)
    assert inspect.getsource(steward_guard.body_problem).count("clock_problem(") == 2


def test_req066_ac1_a_refused_offset_reads_utc_only_and_says_so(memory):
    """REQ-066 AC1: answer 5, another offset form names `flow.owner_utc_offset`, reads UTC only."""
    (memory / "agk.toml").write_text(
        'review_mode = "solo"\n[flow]\nowner_utc_offset = "IST"\n', encoding="utf-8"
    )
    gh = GitHub()
    code, lines = steward.record(memory, "Decision", f"read at {at(6)}", gh, now=CLOCK)
    assert code == 2 and lines[-1] == REFUSAL
    assert "flow.owner_utc_offset" in lines[0] and '"IST"' not in lines[0]
    local = (CLOCK + timedelta(minutes=IST + 4)).strftime("%H:%M")
    found = steward.clock_problem(memory, f"said {local} IST", CLOCK)
    assert found[0] is None and "flow.owner_utc_offset" in found[1][0]
