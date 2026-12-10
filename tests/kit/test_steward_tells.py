"""The steward reads the Tells sent to it at each start and refresh (brief #2447, ADR-0953; REQ-066
AC1).

`steward.py start` and `steward.py refresh` list each unread `Tell: <session> ...` line by a listed
author on the open `agk-conductor` issue as `tell: comment <id>: <line>`, oldest first, and move
the session's inbox mark only after the lines are printed. An unreadable issue prints one `unknown`
line and moves nothing; personal mode reads nothing. The GitHub responses are recorded copies with
invented logins; the settings are real `agk.toml` and `config/reviewers.yaml` files in a temporary
project; no network, invented data only (example.com).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))

import session  # noqa: E402
import steward  # noqa: E402

REPO = "example/kit"
ISSUE = 204
ME = "st-example"
UNKNOWN = "tell: unknown (the conductor issue cannot be read)"
PERSONAL = "tell: none (setting: personal.forge)"


def said(cid: int, text: str, who: str = "owner") -> dict:
    return {
        "id": cid,
        "user": {"login": who},
        "body": text,
        "created_at": "2026-11-23T19:42:00Z",
        "issue_url": f"https://api.github.example.com/repos/{REPO}/issues/{ISSUE}",
    }


@pytest.fixture
def gh(monkeypatch, tmp_path):
    """Recorded GitHub: the `comments` of the agk-conductor issue and the GETs made; a project
    folder with `agk.toml` and `config/reviewers.yaml` listing `@owner`."""
    root = tmp_path / "project"
    (root / "config").mkdir(parents=True)
    (root / "agk.toml").write_text('default_branch = "main"\n', encoding="utf-8")
    reviewers = 'version: 1\nteams:\n  maintainers: {github_team: "@owner"}\n'
    (root / "config" / "reviewers.yaml").write_text(reviewers, encoding="utf-8")

    class Gh:
        comments: list[dict] = []
        gets: list[str] = []
        broken: set[str] = set()
        no_issue = False
        folder = root
        mark = tmp_path / f"inbox-{ME}"

    def pages(endpoint):
        Gh.gets.append(endpoint)
        if endpoint.startswith(f"repos/{REPO}/issues?state=open&labels=agk-conductor"):
            if "issues" in Gh.broken:
                return None
            return [] if Gh.no_issue else [{"number": ISSUE, "labels": [{"name": "agk-conductor"}]}]
        if endpoint.startswith(f"repos/{REPO}/issues/{ISSUE}/comments"):
            return None if "comments" in Gh.broken else list(Gh.comments)
        return []

    monkeypatch.setattr(session, "pages", pages)
    monkeypatch.setattr(session, "repo_name", lambda root: REPO)
    monkeypatch.setattr(session, "inbox_mark", lambda root, me: tmp_path / f"inbox-{me}")
    monkeypatch.setattr(steward, "repo_root", lambda: root)
    monkeypatch.setattr(steward, "start", lambda *a, **k: (0, ["memory: #300"]))
    monkeypatch.setattr(steward, "refresh", lambda *a, **k: (0, ["refresh: nothing new"]))
    steward.TELL_MARK.clear()
    return Gh


def marked(gh) -> int | None:
    return int(gh.mark.read_text(encoding="utf-8")) if gh.mark.exists() else None


TWO = [
    said(12, f"Tell: {ME} the owner said yes to the export plan"),
    said(11, f"Tell: {ME} re-run the test plan"),
]


def test_req066_start_prints_each_unread_tell_oldest_first_and_moves_the_mark_after(gh, capsys):
    """REQ-066 AC1: brief #2447 answer 1, one line per Tell with its comment id, oldest first;
    reading them moves no mark, the start's print does."""
    gh.comments = list(TWO)
    lines = steward.tell_lines(gh.folder, ME)
    assert lines == [
        f"tell: comment 11: Tell: {ME} re-run the test plan",
        f"tell: comment 12: Tell: {ME} the owner said yes to the export plan",
    ]
    assert marked(gh) is None  # read, not yet printed
    steward.TELL_MARK.clear()
    assert steward.main(["start", "--session", ME]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out == ["memory: #300", *lines]
    assert marked(gh) == 12
    assert steward.main(["start", "--session", ME]) == 0  # read once: not listed again
    assert capsys.readouterr().out.splitlines() == ["memory: #300"]


def test_req066_a_failed_start_prints_no_tell_and_moves_no_mark(gh, capsys, monkeypatch):
    """REQ-066 AC1: brief #2447 answer 1, a start that fails before printing moves nothing."""
    gh.comments = list(TWO)
    monkeypatch.setattr(steward, "start", lambda *a, **k: (1, ["steward already running"]))
    assert steward.main(["start", "--session", ME]) == 1
    assert "tell:" not in capsys.readouterr().out
    assert marked(gh) is None


def test_req066_a_tell_by_an_unlisted_author_or_for_another_session_is_hidden(gh):
    """REQ-066 AC1: brief #2447 answer 3, only a listed author's Tell to this session is shown."""
    gh.comments = [
        said(21, f"Tell: {ME} approve the release", who="someone"),
        said(22, "Tell: st-other the plan is ready"),
        said(23, f"Tell: {ME} the plan is ready"),
    ]
    assert steward.tell_lines(gh.folder, ME) == [f"tell: comment 23: Tell: {ME} the plan is ready"]


@pytest.mark.parametrize("broken", ["issues", "comments"])
def test_req066_an_unreadable_conductor_issue_prints_unknown_and_moves_nothing(
    gh, capsys, broken
):
    """REQ-066 AC1: brief #2447 answer 4, the start goes on with one `unknown` line."""
    gh.comments = list(TWO)
    gh.broken = {broken}
    assert steward.main(["start", "--session", ME]) == 0
    assert capsys.readouterr().out.splitlines() == ["memory: #300", UNKNOWN]
    assert marked(gh) is None


def test_req066_no_conductor_issue_open_prints_no_line(gh, capsys):
    """REQ-066 AC1: brief #2447 answer 5, no open `agk-conductor` issue: no line."""
    gh.no_issue = True
    assert steward.main(["start", "--session", ME]) == 0
    assert capsys.readouterr().out.splitlines() == ["memory: #300"]


def test_req066_refresh_prints_only_the_tells_newer_than_the_mark(gh, capsys):
    """REQ-066 AC1: brief #2447 answer 2, a Tell posted during a run is listed at the refresh."""
    gh.comments = [TWO[1]]
    assert steward.main(["start", "--session", ME]) == 0
    capsys.readouterr()
    gh.comments = [TWO[1], TWO[0]]
    assert steward.main(["refresh", "--session", ME]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "refresh: nothing new",
        f"tell: comment 12: Tell: {ME} the owner said yes to the export plan",
    ]
    assert marked(gh) == 12


def test_req066_personal_mode_reads_nothing_and_says_so_once(gh, capsys):
    """REQ-066 AC1: brief #2447 answer 5, `[personal] forge = "files"`: no forge, no read."""
    (gh.folder / "agk.toml").write_text('[personal]\nforge = "files"\n', encoding="utf-8")
    gh.comments = list(TWO)
    assert steward.main(["start", "--session", ME]) == 0
    assert capsys.readouterr().out.splitlines() == ["memory: #300", PERSONAL]
    assert gh.gets == [] and marked(gh) is None


def test_req066_the_steward_role_starts_with_the_command_that_reads_its_tells(gh, monkeypatch):
    """REQ-066 AC1: brief #2447 answer 8, the class guard: the role file's start and refresh
    commands are the ones that read the session's Tells; dropping the read fails here."""
    role = (KIT_ROOT / ".claude" / "agents" / "steward.md").read_text(encoding="utf-8")
    assert "scripts/agk/steward.py start --session <session>" in role
    assert "scripts/agk/steward.py refresh --session <session>" in role
    read: list[tuple[str, str]] = []
    monkeypatch.setattr(steward, "tell_lines", lambda root, me: read.append(("read", me)) or [])
    assert steward.main(["start", "--session", ME]) == 0
    assert steward.main(["refresh", "--session", ME]) == 0
    assert read == [("read", ME), ("read", ME)]
