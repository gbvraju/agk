"""Tests of scripts/agk/gh_get.py, the governance workflow's fetch helper (brief #2436, ADR-1011).

A rate limit whose reset is near is waited out and the read retried; past the wait, or on another
failure, the output file holds an `unread` record naming the class, never a wrong value. A `gh` stub
and a fake clock only: no real sleep, no socket.
"""

from __future__ import annotations

import json
import re
import socket
import subprocess  # nosec B404 - CompletedProcess records for the gh stub only, nothing is run
import time
from pathlib import Path

import gh_get
import pytest

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "governance.yml"
# The proposal is the workflow read until /agk:workflow-apply applies it (ADR-0505, Q-2436-1).
PROPOSAL = ROOT / ".agk" / "workflow-proposals" / "governance.yml"

NOW = 1_800_000_000.0
LIMIT_403 = "gh: API rate limit exceeded for installation ID 1. (HTTP 403)"
LIMIT_403_COLON = "HTTP 403: API rate limit exceeded for installation ID 1."
LIMIT_429 = "gh: Too Many Requests (HTTP 429)"
SECONDARY = "gh: You have exceeded a secondary rate limit. (HTTP 403)"


def governance_text() -> str:
    return (PROPOSAL if PROPOSAL.is_file() else WORKFLOW).read_text(encoding="utf-8")


class Stub:
    """`gh api` answers in order; `rate_limit` answers from `core`; the clock moves on sleep."""

    def __init__(self, answers, core=(0, NOW + 120)):
        self.answers = list(answers)
        self.core = core
        self.calls: list[list[str]] = []
        self.slept: list[float] = []
        self.now = NOW

    def run(self, argv):
        self.calls.append(list(argv))
        if argv[-1] == "rate_limit":
            if self.core is None:
                return subprocess.CompletedProcess(argv, 1, "", "boom")
            left, reset = self.core
            body = {"resources": {"core": {"remaining": left, "limit": 5000, "reset": reset}}}
            return subprocess.CompletedProcess(argv, 0, json.dumps(body), "")
        code, out, err = self.answers.pop(0)
        return subprocess.CompletedProcess(argv, code, out, err)

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds

    def clock(self):
        return self.now


@pytest.fixture
def stub(monkeypatch):
    def make(answers, core=(0, NOW + 120)):
        s = Stub(answers, core)
        monkeypatch.setattr(gh_get, "run_gh", s.run)
        monkeypatch.setattr(gh_get, "sleep", s.sleep)
        monkeypatch.setattr(gh_get, "clock", s.clock)
        return s

    return make


@pytest.fixture(autouse=True)
def no_network_no_sleep(monkeypatch):
    def refuse(*_a, **_k):
        raise AssertionError("a test of gh_get used a real socket or sleep")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(time, "sleep", refuse)


def fetch(tmp_path, *extra):
    out = tmp_path / "out.json"
    code = gh_get.main(["repos/o/r/issues/12", "--out", str(out), *extra])
    return code, out.read_text(encoding="utf-8")


@pytest.mark.parametrize("message", [LIMIT_403, LIMIT_403_COLON, LIMIT_429])
def test_a_near_reset_is_waited_out_and_the_read_retried(stub, tmp_path, message):
    """REQ-041 AC1: both 403 forms and a 429 wait to the reset plus one second, then succeed."""
    s = stub([(1, "", message), (0, '{"number": 12}', "")])
    code, text = fetch(tmp_path)
    assert code == 0 and json.loads(text) == {"number": 12}
    assert s.slept == [121.0]
    assert [c for c in s.calls if c[-1] != "rate_limit"][0][:4] == ["gh", "api", "--method", "GET"]


def test_a_far_reset_writes_unread_at_once_naming_the_reset(stub, tmp_path, capsys):
    """REQ-041 AC1: a reset 59 minutes away is not waited for; the record names it."""
    s = stub([(1, "", LIMIT_403)], core=(0, NOW + 59 * 60))
    code, text = fetch(tmp_path)
    reset = time.strftime("%H:%M UTC", time.gmtime(NOW + 59 * 60))
    assert code == 0 and s.slept == []
    assert json.loads(text) == {"unread": "rate-limited", "resets": reset}
    assert capsys.readouterr().out == f"unread: rate-limited issues/n (resets {reset})\n"


def test_rate_waits_bounds_the_retries(stub, tmp_path):
    """REQ-041 AC1: at most RATE_WAITS waits, then `unread`."""
    s = stub([(1, "", LIMIT_403)] * (gh_get.RATE_WAITS + 1))
    code, text = fetch(tmp_path)
    assert code == 0 and len(s.slept) == gh_get.RATE_WAITS
    assert json.loads(text)["unread"] == "rate-limited"


def test_a_secondary_limit_waits_doubling_within_the_bound(stub, tmp_path):
    """REQ-041 AC1: the core limit not spent is a secondary limit: 60 s, doubled per try."""
    s = stub([(1, "", SECONDARY), (1, "", SECONDARY), (0, "[]", "")], core=(4000, NOW + 3000))
    code, text = fetch(tmp_path)
    assert code == 0 and text == "[]" and s.slept == [60.0, 120.0]


def test_an_unreadable_rate_limit_is_waited_as_a_secondary_limit(stub, tmp_path):
    """REQ-041 AC1: `rate_limit` cannot be read: the doubling wait, never a hang."""
    s = stub([(1, "", LIMIT_429), (0, "{}", "")], core=None)
    assert fetch(tmp_path) == (0, "{}") and s.slept == [60.0]


def test_a_404_is_refused_without_a_wait(stub, tmp_path, capsys):
    """REQ-041 AC1: a deleted issue is `refused`, never `merged: false`."""
    s = stub([(1, "", "gh: Not Found (HTTP 404)")])
    code, text = fetch(tmp_path)
    assert code == 0 and json.loads(text) == {"unread": "refused"} and s.slept == []
    assert capsys.readouterr().out == "unread: refused issues/n\n"


def test_another_failure_is_failed_and_a_missing_gh_too(stub, tmp_path, monkeypatch):
    """REQ-041 AC1: a 502 or no `gh` on the runner is `failed`."""
    stub([(1, "", "gh: Bad Gateway (HTTP 502)")])
    assert json.loads(fetch(tmp_path)[1]) == {"unread": "failed"}

    def missing(argv):
        raise FileNotFoundError(argv[0])

    monkeypatch.setattr(gh_get, "run_gh", missing)
    assert json.loads(fetch(tmp_path)[1]) == {"unread": "failed"}


def test_a_page_that_fails_gives_unread_never_a_partial_list(stub, tmp_path):
    """REQ-041 AC1: page 2 failing: the whole file is `unread`."""
    s = stub([(1, '[{"number": 1}]', "gh: Server Error (HTTP 500)")])
    code, text = fetch(tmp_path, "--paginate", "--jq", ".[]")
    assert json.loads(text) == {"unread": "failed"}
    assert s.calls[0][-3:] == ["--paginate", "--jq", ".[]"]


def test_fallback_writes_the_steps_empty_value_and_fail_unread_exits_1(stub, tmp_path):
    """REQ-041 AC1: the empty-fallback steps keep their value; `--fail-unread` fails the step."""
    stub([(1, "", "gh: Not Found (HTTP 404)")])
    assert fetch(tmp_path, "--fallback", "[]") == (0, "[]\n")
    stub([(1, "", "gh: Not Found (HTTP 404)")])
    assert fetch(tmp_path, "--fallback", "") == (0, "")
    stub([(1, "", "gh: Not Found (HTTP 404)")])
    assert fetch(tmp_path, "--fail-unread")[0] == 1


def test_usage_is_refused(tmp_path):
    """REQ-041 AC1"""
    assert gh_get.main([]) == 2
    assert gh_get.main(["repos/o/r/issues", "--out"]) == 2
    assert gh_get.main(["repos/o/r/issues", "--bogus", "x", "--out", str(tmp_path / "f")]) == 2


def test_the_cause_reads_every_class():
    """REQ-041 AC1: the text the checks print for an `unread` record."""
    from common import unread_cause

    assert unread_cause({"unread": "rate-limited", "resets": "20:59 UTC"}) == (
        "rate-limited, resets 20:59 UTC"
    )
    assert unread_cause({"unread": "refused"}) == "refused"
    assert unread_cause({"unread": "something else"}) == "failed"
    assert unread_cause({"number": 3}) is None


# --- the workflow (answer 2 and answer 8) --------------------------------------------------


def step(name: str) -> str:
    text = governance_text()
    return text.split(f"      - name: {name}\n", 1)[1].split("      - name:", 1)[0]


@pytest.mark.parametrize(
    "name",
    [
        "Open briefs",
        "PR states and open pull requests",
        "PR comments",
        "PR draft state",
        "Status-only final commit",
        "Latest full run",
    ],
)
def test_the_workflow_fetch_steps_call_the_helper(name):
    """REQ-041 AC1: answer 2 (each fetch step reads GitHub through gh_get.py)."""
    assert "scripts/agk/gh_get.py" in step(name), name


def test_no_workflow_read_writes_a_value_on_failure():
    """REQ-041 AC1: answer 8 (a failed read is never a value; `Record comments` is unchanged)."""
    text = governance_text()
    records = step("Record comments")
    bare = [
        ln.strip()
        for ln in text.splitlines()
        if re.search(r"\bgh api\b", ln) and ln not in records.splitlines()
    ]
    assert bare == [], bare
    assert 'merged\\": false' not in text and '"merged": false' not in text
