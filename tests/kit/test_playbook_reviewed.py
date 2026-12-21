# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The `reviewed` key of a playbook, its freshness and the scorecard's `stale_playbooks` row.

REQ-055 (SPEC-0048 rule 25 by amendment 129) and REQ-054 (SPEC-0047 rules 1 and 3 by amendment
313); brief #2429, ADR-1006. The key is a TOML local date and optional; each playbook the kit ships
carries it. `check-playbook --date` flags a gate source or a review more than 180 days old and a
playbook with no review date; the two old dates fail when a design names the playbook, and a
missing one never does. The row counts the flagged playbooks from files only. Invented data in
`tmp_path`, no network.
"""

from __future__ import annotations

import datetime
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import tomllib
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = KIT_ROOT / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))

import playbook_format  # noqa: E402
import scorecard  # noqa: E402

import config  # noqa: E402

TODAY = datetime.date(2026, 11, 8)
DAY_180 = TODAY - datetime.timedelta(days=180)
DAY_181 = TODAY - datetime.timedelta(days=181)
SHIPPED = sorted((KIT_ROOT / "config" / "playbooks").glob("*.toml"))
REL = "config/playbooks/web-app.toml"
SOURCE = "https://standards.example.com/signing"


def body() -> str:
    """The shipped web-app playbook without its review date."""
    text = (KIT_ROOT / REL).read_text(encoding="utf-8")
    return "".join(ln for ln in text.splitlines(True) if not ln.startswith("reviewed = "))


def place(root: Path, reviewed: str | None = None, name: str = "web-app") -> Path:
    path = root / "config" / "playbooks" / f"{name}.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    line = "" if reviewed is None else f"reviewed = {reviewed}\n"
    path.write_text(line + body(), encoding="utf-8")
    return path


def small(root: Path, name: str, text: str) -> Path:
    """An invented playbook of a few keys: freshness reads only the dates."""
    path = root / "config" / "playbooks" / f"{name}.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def gate(accessed: datetime.date) -> str:
    return f'[[gates]]\nsource = "{SOURCE} (accessed {accessed})"\n'


def check(root: Path) -> subprocess.CompletedProcess:
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        [
            sys.executable,
            str(SCRIPTS / "front_door.py"),
            "check-playbook",
            "--date",
            str(TODAY),
            "--root",
            str(root),
        ],
        capture_output=True,
        text=True,
        cwd=root,
        check=False,
    )


def cite(root: Path) -> None:
    path = root / "docs" / "design" / "architecture" / "shop.md"
    path.parent.mkdir(parents=True)
    path.write_text(f"# Architecture\n\nUses `{REL}`.\n", encoding="utf-8")


# --- the key ---


def test_a_local_date_is_accepted_and_the_key_is_optional(tmp_path: Path) -> None:
    """REQ-055: answer 2, `reviewed = <date>` passes the format, and so does a playbook without."""
    path = place(tmp_path, str(TODAY))
    assert playbook_format.problems(path, tmp_path) == []
    assert playbook_format.reviewed_date(path) == TODAY
    path = place(tmp_path)
    assert playbook_format.problems(path, tmp_path) == []
    assert playbook_format.reviewed_date(path) is None


@pytest.mark.parametrize(
    "value",
    ['"2026-11-08"', "2026-11-08T10:00:00Z", "2026-11-08T10:00:00", "20261108", "true"],
    ids=["string", "offset-date-time", "local-date-time", "number", "boolean"],
)
def test_another_form_is_refused_by_name_and_never_by_value(tmp_path: Path, value: str) -> None:
    """REQ-055: answer 2, only a TOML local date; the refusal names the key and the file."""
    path = place(tmp_path, value)
    found = playbook_format.problems(path, tmp_path)
    assert found == [f"rule 2: {REL}: `reviewed` has the wrong type"]
    assert playbook_format.reviewed_date(path) is None


def test_the_kit_ships_twelve_playbooks() -> None:
    """REQ-055: the test below covers every shipped file, not an empty list."""
    assert len(SHIPPED) >= 12


@pytest.mark.parametrize("path", SHIPPED, ids=[p.stem for p in SHIPPED])
def test_each_shipped_playbook_carries_its_date_after_the_title(path: Path) -> None:
    """REQ-055: answer 3, a shipped playbook without a review date fails here."""
    assert playbook_format.reviewed_date(path) is not None
    keys = list(tomllib.loads(path.read_text(encoding="utf-8")))
    assert keys[keys.index("title") + 1] == "reviewed"


def test_the_spec_no_longer_waits_for_amendment_129() -> None:
    """REQ-055: answer 9, the reserved amendment is applied, not left waiting."""
    (spec,) = (KIT_ROOT / "docs" / "specs").glob("0048-*.md")
    assert "Until amendment 129 is approved" not in spec.read_text(encoding="utf-8")


# --- the freshness ---


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (f"reviewed = {DAY_180}\n" + gate(DAY_180), None),
        (f"reviewed = {TODAY}\n" + gate(DAY_181), "a gate source is more than 180 days old"),
        (gate(DAY_181), "a gate source is more than 180 days old"),
        (gate(TODAY), "no reviewed date"),
        (f"reviewed = {DAY_181}\n", "reviewed more than 180 days before the date"),
        (f"reviewed = {TODAY + datetime.timedelta(days=30)}\n", None),
        ("not toml", "no reviewed date"),
    ],
    ids=["180-days", "source", "source-first", "none", "review", "after-the-date", "unreadable"],
)
def test_the_first_reason_is_given(tmp_path: Path, text: str, reason: str | None) -> None:
    """REQ-055: answers 4 and 8, one helper with the three reasons in order."""
    assert playbook_format.freshness(small(tmp_path, "one", text), TODAY) == reason


def test_a_missing_date_is_flagged_and_never_fails(tmp_path: Path) -> None:
    """REQ-055: amendment 129, a project's playbook without the key stays green, even when a
    design names it (`Q-B5b-2`)."""
    place(tmp_path)
    cite(tmp_path)
    done = check(tmp_path)
    assert done.returncode == 0, done.stdout
    assert f"rule 25: {REL}: no reviewed date" in done.stdout


def test_an_old_review_is_flagged_and_fails_only_when_a_design_names_it(tmp_path: Path) -> None:
    """REQ-055: answer 4, 181 days; the line holds no date."""
    place(tmp_path, str(DAY_181))
    line = f"rule 25: {REL}: reviewed more than 180 days before the date"
    done = check(tmp_path)
    assert done.returncode == 0, done.stdout
    assert line in done.stdout and str(DAY_181) not in done.stdout
    cite(tmp_path)
    done = check(tmp_path)
    assert done.returncode == 1
    assert line in done.stdout


def test_a_review_of_180_days_is_not_flagged(tmp_path: Path) -> None:
    """REQ-055: rule 25, more than 180 days, so 180 is fresh."""
    place(tmp_path, str(DAY_180))
    done = check(tmp_path)
    assert done.returncode == 0, done.stdout
    assert "flag" not in done.stdout


# --- the scorecard row ---


def test_the_row_counts_the_stale_playbooks_of_a_project(tmp_path: Path) -> None:
    """REQ-054: amendment 313, one per file with any of the reasons, an unreadable one included."""
    assert scorecard.stale_playbooks(tmp_path, TODAY) == "0"
    small(tmp_path, "fresh", f"reviewed = {TODAY}\n")
    assert scorecard.stale_playbooks(tmp_path, TODAY) == "0"
    small(tmp_path, "old", f"reviewed = {DAY_181}\n")
    small(tmp_path, "undated", 'title = "invented"\n')
    small(tmp_path, "source", f"reviewed = {TODAY}\n" + gate(DAY_181))
    small(tmp_path, "broken", "not toml")
    assert scorecard.stale_playbooks(tmp_path, TODAY) == "4"


def test_a_list_that_cannot_be_read_is_unknown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-054: answer 8, a refused list (a clean project with no plugin) is never 0."""

    def refuse(_root: Path) -> list[Path]:
        raise playbook_format.Refused("no plugin")

    monkeypatch.setattr(playbook_format, "playbooks", refuse)
    assert scorecard.stale_playbooks(tmp_path, TODAY) == "unknown"


def test_a_clean_project_counts_the_plugins_playbooks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-054: answers 6 and 8, `[kit] layout = "plugin"`: the plugin's files count but for a name
    the project holds, and with no plugin the row is unknown."""
    root, plugin = tmp_path / "project", tmp_path / "plugin"
    small(root, "web-app", f"reviewed = {TODAY}\n")
    (root / "agk.toml").write_text('[kit]\nlayout = "plugin"\n', encoding="utf-8")
    small(plugin, "web-app", f"reviewed = {DAY_181}\n")
    small(plugin, "mobile", f"reviewed = {DAY_181}\n")
    monkeypatch.setattr(playbook_format.kit_root, "plugin_root", lambda _root: plugin)
    assert scorecard.stale_playbooks(root, TODAY) == "1"

    def none(_root: Path) -> Path:
        raise playbook_format.Refused("no plugin (setting: CLAUDE_PLUGIN_ROOT)")

    monkeypatch.setattr(playbook_format.kit_root, "plugin_root", none)
    assert scorecard.stale_playbooks(root, TODAY) == "unknown"


def test_the_kit_has_no_stale_playbook_on_its_newest_review_day() -> None:
    """REQ-054: the shipped files; the date is theirs, so the test never ages."""
    newest = max(d for p in SHIPPED if (d := playbook_format.reviewed_date(p)))
    assert scorecard.stale_playbooks(KIT_ROOT, newest) == "0"


@pytest.mark.parametrize("value", ['"none"', "1.5", "-1", "true"])
def test_a_line_that_is_not_a_whole_number_is_refused_by_name(tmp_path: Path, value: str) -> None:
    """REQ-054: answer 6, `[scorecard] stale_playbooks` is a whole number, 0 by default."""
    assert config.SCORECARD_LINES["stale_playbooks"] == 0
    toml = tmp_path / "agk.toml"
    toml.write_text(f"[scorecard]\nstale_playbooks = {value}\n", encoding="utf-8")
    with pytest.raises(config.ScorecardSettingError, match=r"setting: scorecard\.stale_playbooks"):
        config.scorecard_settings(tmp_path)
    toml.write_text("[scorecard]\nstale_playbooks = 3\n", encoding="utf-8")
    assert config.scorecard_settings(tmp_path)["lines"]["stale_playbooks"] == 3
