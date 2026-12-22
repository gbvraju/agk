"""`session.py report`: a builder's `Report:` carries the usage figure `usage.py` measures.

REQ-052 AC4 (brief #2435, SPEC-0045 rule 8, SPEC-0049 rules 4, 5, 9 and 14, Covered-by ADR-0835).
A builder posts each `Report:` with `session.py report --pr N --file FILE`, which ends its first
line with the `Usage:` figure `usage.py --helpers` measures since the author's previous `Report:`
(else since the take) and puts the `Reads:` line second, replacing any typed one. Metrics counts
the reports whose `Usage: not shown` has no class, which `usage.py` never prints. A `gh` stub, an
invented transcript in `tmp_path`, invented names; no network.
"""

from __future__ import annotations

import json
import os
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest
from test_session import REPO, SHA, Stub, clean_env, comment, pull

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))

import metrics  # noqa: E402

PR = f"repos/{REPO}/pulls/7"
COMMENTS = f"repos/{REPO}/issues/7/comments"
BRIEF_COMMENTS = f"repos/{REPO}/issues/5/comments"
SID = "s-0001"


def entry(mid: str, when: str, tokens: int) -> str:
    usage = {
        "input_tokens": tokens,
        "cache_creation_input_tokens": 0,
        "cache_read_input_tokens": 0,
        "output_tokens": 1,
    }
    return json.dumps(
        {"timestamp": when, "type": "assistant", "message": {"id": mid, "usage": usage}}
    )


@pytest.fixture
def proj(repo):
    repo.git("remote", "add", "origin", f"https://github.com/{REPO}.git")
    repo.write("config/reviewers.yaml", "version: 1\nverdict_authors: [boss]\n")
    return repo


@pytest.fixture
def home(tmp_path) -> Path:
    """An invented runtime home with one transcript: 100 tokens at 10:00, 7 at 12:00."""
    folder = tmp_path / "claude" / "projects" / "p"
    folder.mkdir(parents=True)
    lines = [entry("m1", "2026-11-10T10:00:00Z", 99), entry("m2", "2026-11-10T12:00:00Z", 6)]
    (folder / f"{SID}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return tmp_path / "claude"


def run(proj, stub: Stub, home: Path, *args: str, sid: str = SID):
    env = clean_env()
    env.update(
        PATH=f"{stub.bin}{os.pathsep}{os.environ['PATH']}",
        GH_STUB_DIR=str(stub.dir),
        CLAUDE_CONFIG_DIR=str(home),
        CLAUDE_CODE_SESSION_ID=sid,
    )
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(SCRIPTS / "session.py"), "report", *args],
        cwd=proj.root,
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )


def world(tmp_path, comments: list | str, brief: list | None = None) -> Stub:
    stub = Stub(tmp_path)
    stub.serve(PR, pull() | {"body": "Brief: #5\n"})
    stub.serve(COMMENTS, comments)
    stub.serve(BRIEF_COMMENTS, brief or [])
    return stub


def report_file(tmp_path, text: str) -> Path:
    path = tmp_path / "report.md"
    path.write_text(text, encoding="utf-8")
    return path


def posted(stub: Stub) -> str:
    posts = [c for c in stub.calls() if c[0] == "POST"]
    assert len(posts) == 1, posts
    fields = posts[0][2]
    return fields[fields.index("-f") + 1].removeprefix("body=")


def test_the_report_ends_its_first_line_with_the_measured_usage_since_the_previous(
    proj, tmp_path, home
):
    """REQ-052 AC4: answer 1, `--since` is the time of the author's previous `Report:`, the
    figure ends the first line (where metrics and caps read it) and `Reads:` is the second."""
    stub = world(
        tmp_path,
        [
            comment(1, "builder", "Report: 1111111 draft; Usage: 5 tokens", "2026-11-10T11:00:00Z"),
            comment(2, "boss", "Report: 2222222 not mine", "2026-11-10T11:30:00Z"),
        ],
    )
    text = "Report: abc1234 ready for review\n\nTests green.\nWho: AGK builder\n"
    out = run(proj, stub, home, "--pr", "7", "--file", str(report_file(tmp_path, text)))
    assert out.returncode == 0, out.stdout + out.stderr
    usage = "Usage: 7 tokens (input 6, cache write 0, cache read 0, output 1)"
    assert out.stdout.splitlines() == [f"report: posted at {SHA[:7]}", usage]
    lines = posted(stub).splitlines()
    assert lines[0] == f"Report: abc1234 ready for review; {usage}"
    assert lines[1].startswith("Reads: 0 large of 0; carried 0 tokens")
    assert lines[2:] == ["", "Tests green.", "Who: AGK builder"]


def test_a_typed_usage_or_reads_line_is_replaced(proj, tmp_path, home):
    """REQ-052 AC4: answer 6, a typed figure (first line or its own line) gives way to the
    measured one; a first report measures since the author's newest `taken:` on the brief."""
    stub = world(
        tmp_path,
        [],
        brief=[comment(3, "builder", "taken: builder-c 2026-11-10", "2026-11-10T11:00:00Z")],
    )
    text = "Report: abc1234 draft; Usage: not shown\nReads: 9 large of 9\nUsage: 12 tokens\nWho: x"
    out = run(proj, stub, home, "--pr", "7", "--file", str(report_file(tmp_path, text)))
    assert out.returncode == 0, out.stdout + out.stderr
    lines = posted(stub).splitlines()
    assert lines[0] == (
        "Report: abc1234 draft; Usage: 7 tokens (input 6, cache write 0, cache read 0, output 1)"
    )
    assert lines[1].startswith("Reads: 0 large of 0")
    assert lines[2:] == ["Who: x"]


def test_unread_comments_measure_the_whole_session_and_say_so(proj, tmp_path, home):
    """REQ-052 AC4: answer 6, comments that cannot be read give no `--since`, never a guess."""
    stub = world(tmp_path, "FAIL")
    out = run(proj, stub, home, "--pr", "7", "--file", str(report_file(tmp_path, "Report: a b\n")))
    assert out.returncode == 0, out.stdout + out.stderr
    first = posted(stub).splitlines()[0]
    assert first == (
        "Report: a b; Usage: 107 tokens (input 105, cache write 0, cache read 0, output 2)"
        " (since: unread)"
    )


def test_an_unread_brief_on_a_first_report_says_so(proj, tmp_path, home):
    """REQ-052 AC4: answer 6, a first `Report:` whose brief comments cannot be read (the pull
    request's are read) measures the whole session and marks it, never as since the take."""
    stub = world(tmp_path, [], brief="FAIL")
    out = run(proj, stub, home, "--pr", "7", "--file", str(report_file(tmp_path, "Report: a b\n")))
    assert out.returncode == 0, out.stdout + out.stderr
    assert posted(stub).splitlines()[0] == (
        "Report: a b; Usage: 107 tokens (input 105, cache write 0, cache read 0, output 2)"
        " (since: unread)"
    )


@pytest.mark.parametrize(
    ("reason", "restarts"),
    [("blocked: Q-1 waits for the owner", True), ("to builder-d", False), ("done", False)],
)
def test_a_hand_over_posted_by_the_command_is_still_a_hand_over(
    proj, tmp_path, home, reason, restarts
):
    """REQ-052 AC4: answer 6, a `Report: <head> handing over: <reason>` line with its usage
    suffix is read as a hand-over by `route.py` and `session.py`, with the same restart rule."""
    import route  # noqa: PLC0415 - route imports session; only this test needs it
    import session  # noqa: PLC0415

    stub = world(tmp_path, [])
    text = f"Report: abc1234 handing over: {reason}\nWho: AGK builder\n"
    out = run(proj, stub, home, "--pr", "7", "--file", str(report_file(tmp_path, text)))
    assert out.returncode == 0, out.stdout + out.stderr
    first = posted(stub).splitlines()[0]
    assert first.startswith(f"Report: abc1234 handing over: {reason}; Usage: 107 tokens (")
    assert session.HANDED_OVER.match(first)
    assert (found := route.handover_reason(first)) is not None
    assert found.startswith(reason)
    said = comment(9, "builder", first, "2026-11-10T13:00:00Z")
    f = {"author": "builder", "authors": [], "comments": [said], "commit": {}}
    assert (route.handed_over(f) is not None) is restarts


def test_no_session_id_is_a_measured_not_shown_line(proj, tmp_path, home):
    """REQ-052 AC4: answer 4, a runtime with no session id posts the classed line, never 0."""
    stub = world(tmp_path, [])
    out = run(
        proj, stub, home, "--pr", "7", "--file", str(report_file(tmp_path, "Report: a b\n")), sid=""
    )
    assert out.returncode == 0, out.stdout + out.stderr
    lines = posted(stub).splitlines()
    assert lines[:2] == [
        "Report: a b; Usage: not shown (no-session-id)",
        "Reads: not shown (no-session-id)",
    ]


@pytest.mark.parametrize("text", [None, "", "Progress: abc done 1/2; next: x\n"])
def test_a_file_that_is_not_a_report_is_refused_naming_the_option(proj, tmp_path, home, text):
    """REQ-052 AC4: answer 1, a missing or empty file or one not a `Report:` posts nothing,
    exit 2, naming `--file` and never its text."""
    stub = world(tmp_path, [])
    path = tmp_path / "report.md" if text is None else report_file(tmp_path, text)
    out = run(proj, stub, home, "--pr", "7", "--file", str(path))
    assert out.returncode == 2
    assert "option: --file" in out.stdout
    assert "Progress" not in out.stdout
    assert [c for c in stub.calls() if c[0] != "GET"] == []


def test_a_failed_post_exits_1(proj, tmp_path, home):
    """REQ-052 AC4: answer 1, a post that fails exits 1 with its class."""
    stub = world(tmp_path, [])
    stub.serve(COMMENTS, "FAIL", method="POST")
    out = run(proj, stub, home, "--pr", "7", "--file", str(report_file(tmp_path, "Report: a b\n")))
    assert out.returncode == 1
    assert out.stdout.strip() == "report: not posted (the comment cannot be written)"


def test_the_prompt_and_the_rule_name_the_command():
    """REQ-052 AC4: answer 7, the class stays closed: the runtime prompt and session rule 17
    name `session.py report`."""
    prompt = (ROOT / "kit" / "templates" / "runtime" / "builder.txt").read_text(encoding="utf-8")
    rules = (ROOT / "config" / "session-rules.md").read_text(encoding="utf-8")
    rule17 = next(x for x in rules.splitlines() if x.startswith("17. "))
    assert "session.py report --pr <n> --file <file>" in prompt
    assert "`session.py report`" in rule17
    assert "`Usage: not shown`, split or classed (from `usage.py`" in rule17  # ADR-0835 dec. 4


def test_metrics_counts_typed_not_shown_lines():
    """REQ-052 AC4: answer 3, a `Usage: not shown` with no class is typed; none, byte for byte."""
    typed = [
        comment(1, "b", "Report: a ready; Usage: not shown", "2026-11-10T09:00:00Z"),
        comment(2, "b", "Report: b; Usage: not shown (no-transcript)", "2026-11-10T10:00:00Z"),
        comment(3, "b", "Report: c ready; Usage: 5 tokens", "2026-11-10T11:00:00Z"),
    ]

    class Src:
        def __init__(self, items):
            self.items = items

        def get(self, name, endpoint, until=None):
            return self.items

    details = [{"number": 7}]
    assert metrics.coverage_line(Src(typed), details) == "usage reported: 1 of 3 reports; typed 1"
    assert metrics.coverage_line(Src(typed[1:]), details) == "usage reported: 1 of 2 reports"
