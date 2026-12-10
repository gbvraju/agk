"""conductor.py plan-body keeps one marked block of the plan issue's body (brief #2444, ADR-1019).

REQ-037 AC1. The conductor's pass keeps one block between `<!-- agk-plan-tracker -->` and
`<!-- /agk-plan-tracker -->` of the `[flow] plan_issue` body current: each milestone's counts, one
`#<brief> merged #<pr>` line per merged build, a `slipped:` line for a milestone past due with
work open and `complete: ready to close` for one with nothing open. The body outside the markers
is never changed; an owner's `why:` is kept word for word. A fake `gh` serves recorded REST answers
with invented numbers; no network.
"""

from __future__ import annotations

import inspect
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "agk"))

import conductor  # noqa: E402
import session  # noqa: E402
from common import CheckError  # noqa: E402

REPO = "example/plan"
NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
OWNER_TEXT = "# Plan\n\nTracker rules: the conductor keeps the block below.\n"


def milestone(n, title, shut, still, due=None, state="open"):
    return {
        "number": n, "title": title, "closed_issues": shut, "open_issues": still,
        "due_on": f"{due}T07:00:00Z" if due else None, "state": state,
    }  # fmt: skip


def brief(n, title, state="closed", reason="completed"):
    return {"number": n, "state": state, "state_reason": reason, "milestone": {"title": title}}


def pull(n, brief_no, merged=True, updated="2026-12-10T11:00:00Z"):
    return {
        "number": n, "body": f"Summary: x\nBrief: #{brief_no}\n", "updated_at": updated,
        "merged_at": updated if merged else None,
    }  # fmt: skip


MILESTONES = [
    milestone(1, "Wave 1", 3, 0, "2026-11-09"),
    milestone(2, "v1 acceptance run", 0, 1, "2026-12-04"),
    milestone(3, "Wave 5", 2, 1),
    milestone(4, "Wave 9", 0, 0),
]
CLOSED = [brief(11, "Wave 1"), brief(12, "Wave 1"), brief(13, "Wave 1", reason="not_planned"),
          brief(31, "Wave 5"), brief(32, "Wave 5")]  # fmt: skip
OPEN = [brief(21, "v1 acceptance run", state="open", reason=None), brief(33, "Wave 5", "open", None)]
PULLS = [pull(101, 11), pull(102, 12), pull(103, 31), pull(104, 32), pull(105, 99),
         pull(106, 12, merged=False)]  # fmt: skip


class Fake:
    """A `gh api` stand-in: GETs served by path, writes recorded, nothing sent."""

    def __init__(self, body=OWNER_TEXT, pulls=PULLS, milestones=MILESTONES, closed=CLOSED):
        self.body, self.pulls, self.milestones, self.closed = body, pulls, milestones, closed
        self.writes: list[tuple[str, str, tuple]] = []
        self.reads: list[str] = []
        self.updated = ["2026-12-10T10:00:00Z"]

    def gh(self, endpoint, *extra, method="GET"):
        if method != "GET":
            self.writes.append((method, endpoint, extra))
            return {}
        self.reads.append(endpoint)
        parts = urlsplit(endpoint)
        query = {k: v[0] for k, v in parse_qs(parts.query).items()}
        page = int(query.get("page", "1"))
        path = parts.path.removeprefix(f"repos/{REPO}/")
        if path == "milestones":
            return self.milestones if page == 1 else []
        if path == "pulls":
            return self.pulls if page == 1 else []
        if path == "issues":
            items = self.closed if query.get("state") == "closed" else OPEN
            return items if page == 1 else []
        if path == "issues/661":
            stamp = self.updated.pop(0) if len(self.updated) > 1 else self.updated[0]
            return {"number": 661, "body": self.body, "updated_at": stamp}
        return None

    def pages(self, endpoint):
        return self.gh(endpoint)


@pytest.fixture
def fake(monkeypatch):
    made = Fake()
    monkeypatch.setattr(session, "gh", made.gh)
    monkeypatch.setattr(session, "pages", made.pages)
    monkeypatch.setattr(session, "repo_name", lambda root: REPO)
    return made


def project(tmp_path, toml="[flow]\nplan_issue = 661\n"):
    (tmp_path / "agk.toml").write_text(toml, encoding="utf-8")
    return tmp_path


def run(root, *flags, now=NOW, **kw):
    return conductor.plan_body(root, *flags, now=now, **kw)


def written(fake) -> str:
    (method, endpoint, extra), = fake.writes
    assert (method, endpoint) == ("PATCH", f"repos/{REPO}/issues/661")
    assert extra[0] == "-f" and extra[1].startswith("body=")
    return extra[1][len("body="):]


def block_of(body: str) -> str:
    return body[body.index(conductor.PLAN_OPEN):]


# --- answers 1 to 4: the block ----------------------------------------------------------------


def test_the_block_lists_every_milestone_with_its_lines(tmp_path, fake, capsys):
    """REQ-037 AC1: counts, merged lines from `Brief:` bodies, not planned, slipped, complete."""
    assert run(project(tmp_path)) == 0
    out = capsys.readouterr().out
    assert fake.writes == []  # without --write nothing is written
    assert conductor.PLAN_OPEN in out and conductor.PLAN_CLOSE in out
    assert "## Tracker (kept by conductor.py plan-body, 2026-12-10T12:00:00Z)" in out
    lines = out.splitlines()
    first = lines.index("- Wave 1: 3 of 3 closed; due 2026-11-09")
    assert lines[first + 1 : first + 5] == [
        "  - #11 merged #101", "  - #12 merged #102", "  - #13 not planned",
        "  - complete: ready to close",
    ]  # fmt: skip
    slip = lines.index("- v1 acceptance run: 0 of 1 closed; due 2026-12-04")
    assert lines[slip + 1] == "  - slipped: 1 open since 2026-12-04; why: not stated"
    assert first < slip  # due-date order
    wave5 = lines.index("- Wave 5: 2 of 3 closed; no due date")
    assert lines[wave5 + 1 : wave5 + 3] == ["  - #31 merged #103", "  - #32 merged #104"]
    assert "- Wave 9: 0 of 0 closed; no due date" in lines
    assert "#99" not in out and "#106" not in out  # no milestone; not merged
    assert "complete" not in lines[wave5 + 3] and slip < wave5  # undated last
    assert "reads: " in out  # a first run reads back through every closed page


def test_write_appends_once_and_keeps_the_owner_text(tmp_path, fake, capsys):
    """REQ-037 AC1: a body with no markers gets the block after a blank line, text unchanged."""
    assert run(project(tmp_path), write=True) == 0
    body = written(fake)
    assert body.startswith(OWNER_TEXT + "\n" + conductor.PLAN_OPEN)
    assert body.endswith(conductor.PLAN_CLOSE)
    assert "written" in capsys.readouterr().out


def test_the_body_outside_the_markers_is_unchanged_byte_for_byte(tmp_path, fake):
    """REQ-037 AC1: only the marked block is replaced."""
    before, after = "Owner text — line\r\n\n", "\n\nTail the owner wrote.\n"
    fake.body = f"{before}{conductor.PLAN_OPEN}\nold\n{conductor.PLAN_CLOSE}{after}"
    assert run(project(tmp_path), write=True) == 0
    body = written(fake)
    assert body.startswith(before + conductor.PLAN_OPEN)
    assert body.endswith(conductor.PLAN_CLOSE + after)
    assert "\nold\n" not in body


def test_no_patch_when_nothing_changed_but_the_time(tmp_path, fake, capsys):
    """REQ-037 AC1 (answer 5): the built block equals the body's, the time line aside."""
    root = project(tmp_path)
    run(root, write=True)
    fake.body, fake.writes = written(fake), []
    capsys.readouterr()
    assert run(root, write=True, now=NOW + timedelta(hours=2)) == 0
    assert fake.writes == []
    assert "unchanged" in capsys.readouterr().out


def test_kept_lines_and_an_owners_why_survive_a_later_pass(tmp_path, fake):
    """REQ-037 AC1 (answers 2 and 3): earlier lines are kept; `why:` text is kept word for word."""
    root = project(tmp_path)
    run(root, write=True)
    owner_why = "why: the run waits for the owner's laptop — back on 14 Dec"
    fake.body = written(fake).replace("why: not stated", owner_why)
    fake.writes, fake.pulls = [], [pull(107, 33, updated="2026-12-10T13:00:00Z")]
    fake.closed = []
    assert run(root, write=True, now=NOW + timedelta(hours=2)) == 0
    body = written(fake)
    assert owner_why in body and "  - #11 merged #101" in body and "  - #33 merged #107" in body
    assert "not stated" not in body


def test_a_later_pass_reads_only_pull_requests_since_the_block(tmp_path, fake, capsys):
    """REQ-037 AC1 (answer 2): pages stop at the first pull request older than the block."""
    root = project(tmp_path)
    run(root, write=True)
    fake.body, fake.writes, fake.reads = written(fake), [], []
    capsys.readouterr()
    run(root, now=NOW + timedelta(hours=2))
    closed = [r for r in fake.reads if "issues?" in r and "state=closed" in r]
    assert closed and all("since=2026-12-10T12:00:00Z" in r for r in closed)
    assert "reads: " not in capsys.readouterr().out


def test_a_body_changed_between_the_reads_is_left_for_the_next_pass(tmp_path, fake, capsys):
    """REQ-037 AC1 (answer 5): `updated_at` differs on the second GET: no PATCH."""
    fake.updated = ["2026-12-10T10:00:00Z", "2026-12-10T10:05:00Z"]
    assert run(project(tmp_path), write=True) == 0
    assert fake.writes == []
    assert "next pass" in capsys.readouterr().out


def test_one_hand_edited_marker_writes_nothing(tmp_path, fake, capsys):
    """REQ-037 AC1 (answer 8): one marker missing: nothing is written and the pass says so."""
    fake.body = f"text\n{conductor.PLAN_OPEN}\nhalf a block\n"
    assert run(project(tmp_path), write=True) == 1
    assert fake.writes == []
    assert "markers" in capsys.readouterr().out


def test_the_length_limit_folds_complete_milestones_then_refuses(tmp_path, fake, capsys):
    """REQ-037 AC1 (answer 8): near the limit a complete milestone's lines fold into a count;
    above it nothing is written."""
    fake.closed = CLOSED + [brief(200 + i, "Wave 1") for i in range(30)]
    fake.pulls = PULLS + [pull(300 + i, 200 + i) for i in range(30)]
    fake.body = "x" * (conductor.PLAN_LIMIT - 600)
    assert run(project(tmp_path), write=True) == 0
    body = written(fake)
    assert "  - 32 merged (listed in the closed milestone)" in body
    assert "  - #13 not planned" in body and "#200 merged" not in body
    assert "  - #31 merged #103" in body  # an open milestone keeps its lines
    assert len(body) <= conductor.PLAN_LIMIT
    fake.writes, fake.body = [], "x" * conductor.PLAN_LIMIT
    assert run(project(tmp_path), write=True) == 1
    assert fake.writes == []
    assert "plan-body: the body would pass the limit" in capsys.readouterr().out


def test_close_complete_closes_only_complete_milestones(tmp_path, fake, capsys):
    """REQ-037 AC1 (answer 4, Q-B32-1): only the open milestone with nothing open is closed."""
    assert run(project(tmp_path), close=True) == 0
    assert fake.writes == [("PATCH", f"repos/{REPO}/milestones/1", ("-f", "state=closed"))]
    assert "Wave 1" in capsys.readouterr().out


def test_why_sets_only_that_milestones_line(tmp_path, fake):
    """REQ-037 AC1 (Q-B32-2): `--why <milestone> FILE` writes the owner's words on that line."""
    note = tmp_path / "why.txt"
    note.write_text("the acceptance run moved to next week\n", encoding="utf-8")
    assert run(project(tmp_path), why=("v1 acceptance run", str(note))) == 0
    assert "why: the acceptance run moved to next week" in written(fake)
    fake.writes = []
    with pytest.raises(CheckError):
        run(project(tmp_path), why=("No such milestone", str(note)))
    assert fake.writes == []


# --- answer 6: settings ------------------------------------------------------------------------


def test_an_unset_plan_issue_reads_nothing(tmp_path, fake, capsys):
    """REQ-037 AC1: `[flow] plan_issue` unset: nothing read or written, the setting named."""
    assert run(project(tmp_path, "[flow]\n"), write=True) == 0
    assert fake.reads == [] and fake.writes == []
    assert "plan-body: no plan issue (setting: flow.plan_issue)" in capsys.readouterr().out


def test_personal_mode_reads_nothing(tmp_path, fake, capsys):
    """REQ-037 AC1: `[personal] forge = "files"`: not run, the setting named."""
    root = project(tmp_path, '[personal]\nforge = "files"\n[flow]\nplan_issue = 661\n')
    assert run(root, write=True) == 0
    assert fake.reads == [] and fake.writes == []
    assert "plan-body: not run (setting: personal.forge)" in capsys.readouterr().out


def test_the_command_line_forms(tmp_path):
    """REQ-037 AC1: the forms parse; a wrong one prints the usage (exit 2)."""
    assert conductor.plan_args(["plan-body"]) == (False, False, False, None)
    assert conductor.plan_args(["plan-body", "--write", "--since-start"]) == (
        True, True, False, None)  # fmt: skip
    assert conductor.plan_args(["plan-body", "--close-complete"]) == (False, False, True, None)
    assert conductor.plan_args(["plan-body", "--why", "Wave 1", "f.txt"]) == (
        False, False, False, ("Wave 1", "f.txt"))  # fmt: skip
    assert conductor.plan_args(["plan-body", "--bogus"]) is None
    assert "plan-body" in conductor.USAGE
    out = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(ROOT / "scripts" / "agk" / "conductor.py"), "plan-body", "--bogus"],
        capture_output=True, text=True, timeout=60, cwd=tmp_path,
    )  # fmt: skip
    assert out.returncode == 2


# --- answers 5 and 9: the pass and the class ---------------------------------------------------


def test_the_pass_writes_at_most_once_an_hour_from_the_lease_holder(tmp_path, monkeypatch):
    """REQ-037 AC1 (answer 5): `plan_pass` runs `plan-body --write` once an hour."""
    calls = []
    monkeypatch.setattr(conductor, "plan_body", lambda root, write=False: calls.append(write) or 0)
    root, state = project(tmp_path), {}
    conductor.plan_pass(root, state, NOW)
    conductor.plan_pass(root, state, NOW + timedelta(minutes=30))
    conductor.plan_pass(root, state, NOW + timedelta(minutes=61))
    assert calls == [True, True]
    calls.clear()
    conductor.plan_pass(project(tmp_path, "[flow]\n"), {}, NOW)
    assert calls == []


def test_the_watchdog_pass_calls_plan_body_while_plan_issue_is_set(tmp_path, monkeypatch):
    """REQ-037 AC1 (answer 9, the class guard): `watchdog_pass` runs the step after the lease."""
    seen = []
    monkeypatch.setattr(conductor, "job_running", lambda *a: False)
    monkeypatch.setattr(conductor, "change_reads", lambda *a: (False, "d"))
    monkeypatch.setattr(conductor, "refused_here", lambda root: False)
    monkeypatch.setattr(session, "quietly", lambda *a: (0, ""))
    monkeypatch.setattr(conductor, "pass_state", lambda root: {})
    monkeypatch.setattr(conductor, "keep_state", lambda root, state: None)
    monkeypatch.setattr(conductor, "plan_comments", lambda repo, issue: [])
    monkeypatch.setattr(conductor, "verdict_authors", lambda root: ["boss"])
    monkeypatch.setattr(conductor, "lease_holder", lambda *a: ("cb-example-1", NOW + timedelta(9)))
    monkeypatch.setattr(conductor, "plan_pass", lambda root, state, now: seen.append(root))

    def stop(root):
        raise CheckError("stop here")

    monkeypatch.setattr(conductor, "pass_facts", stop)
    root = project(tmp_path)
    assert conductor.watchdog_pass(root, "cb-example-1", REPO, "adapter") == 1
    assert seen == [root]
    assert "plan_pass(" in inspect.getsource(conductor.watchdog_pass)


def test_adr_1019_records_the_tracker():
    """REQ-037 AC1: ADR-1019 is Proposed or Accepted and names the path classes."""
    found = sorted((ROOT / "docs" / "adr").glob("1019-*.md"))
    assert len(found) == 1
    text = found[0].read_text(encoding="utf-8")
    assert "- Status: Proposed" in text or "- Status: Accepted" in text
    for name in ("`scripts/agk/`", "`tests/kit/`", "`agk.toml`"):
        assert name in text


def test_the_test_is_mapped_and_a_whole_test():
    """REQ-037 AC1: `conductor.py`'s map entry and `testing.whole_tests` name this test."""
    import tomllib

    data = tomllib.loads((ROOT / "agk.toml").read_text(encoding="utf-8"))
    me = "tests/kit/test_plan_body.py"
    assert me in data["testing"]["whole_tests"]
    entry = [m for m in data["testing"]["map"] if m["code"] == "scripts/agk/conductor.py"]
    assert me in entry[0]["tests"]
