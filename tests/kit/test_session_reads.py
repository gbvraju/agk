"""A read that meets one passing network error is tried again (brief #2576, ADR-1047).

REQ-071. `session.gh` tries a GET that failed on a network error (what `gh` says when it could not
connect: a timeout, a refused connection; never an HTTP answer such as a 404 or a 403) again, at
most twice, with a short wait between tries; a page read by `session.pages` then fails only when
its last try fails, so the conductor's lease reads through one timed-out page. A write is never
tried again, and a rate limit keeps its own wait. A `gh` stub (or a double of the `gh` call) answers
with invented logins and data; no network.
"""

from __future__ import annotations

import ast
import subprocess  # nosec B404 - only the double's CompletedProcess
from pathlib import Path
from types import SimpleNamespace

import pytest
import session
from test_conductor_commands import (  # noqa: F401 - the fixtures
    PLAN,
    active,
    proj,
    run,
    stub,
    until,
    with_plan,
)
from test_session import REPO, comment

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts" / "agk"
TIMEOUT = 'Get "https://api.github.com/x": dial tcp 192.0.2.1:443: i/o timeout'
REFUSED = "dial tcp 192.0.2.1:443: connect: connection refused"
EP = f"repos/{REPO}/issues/7"


def timeouts(served, text: str = TIMEOUT) -> None:
    """What the stub's `gh` says on every call that has no fixture of its own."""
    (served.dir / "error.txt").write_text(text + "\n", encoding="utf-8")


def plan_reads(served) -> list[str]:
    return [c[1] for c in served.calls() if c[1].startswith(PLAN)]


# --- through the conductor's lease (answers 1, 2 and 5) ----------------------------------------


def test_a_page_that_times_out_once_is_read_and_the_lease_is_shown(proj, stub):  # noqa: F811
    """REQ-071: answer 1: the second of two pages times out once, then answers."""
    marker = active(5)
    with_plan(proj, stub, [])
    (stub.dir / "repos__acme__widgets__issues__61__comments.GET.json").unlink()
    filler = [comment(100 + n, "builder", f"note {n}", None) for n in range(session.PAGE)]
    stub.serve(PLAN, filler, nth=1)  # page 1; call 2 (page 2) has no fixture and times out
    stub.serve(PLAN, [marker], nth=3)  # page 2 again
    timeouts(stub)
    out = run(proj, stub, "lease", "--show")
    assert out.returncode == 0, out.stdout + out.stderr
    assert out.stdout.strip() == f"lease: held by c1 until {until(marker)}"
    reads = plan_reads(stub)
    assert len(reads) == 3 and reads[1] == reads[2] and reads[2].endswith("page=2")


def test_a_page_that_times_out_three_times_fails_as_today(proj, stub):  # noqa: F811
    """REQ-071: answer 2: three failed tries fail the read with the same message."""
    with_plan(proj, stub, [])
    (stub.dir / "repos__acme__widgets__issues__61__comments.GET.json").unlink()
    timeouts(stub)
    out = run(proj, stub, "lease", "--take", "c1")
    assert out.returncode == 1
    assert "the comments of #61 cannot be read" in out.stderr
    assert len(plan_reads(stub)) == 3
    assert all(c[0] == "GET" for c in stub.calls())


@pytest.mark.parametrize("text", ["gh: Not Found (HTTP 404)", "gh: Forbidden (HTTP 403)"])
def test_an_http_answer_is_not_tried_again(proj, stub, text):  # noqa: F811
    """REQ-071: answer 2: GitHub answered, so a 404 or a 403 reads as None at once."""
    with_plan(proj, stub, [])
    (stub.dir / "repos__acme__widgets__issues__61__comments.GET.json").unlink()
    timeouts(stub, text)
    out = run(proj, stub, "lease", "--show")
    assert out.returncode == 1
    assert "the comments of #61 cannot be read" in out.stderr
    assert len(plan_reads(stub)) == 1


# --- `session.gh` itself, with a double of the `gh` call (answers 1 and 2) ---------------------


class Double:
    def __init__(self, *answers: tuple) -> None:
        self.answers = list(answers)
        self.calls: list[list[str]] = []

    def __call__(self, argv):
        self.calls.append(list(argv))
        out, err, code = self.answers.pop(0)
        return subprocess.CompletedProcess(argv, code, out, err)


@pytest.fixture
def quiet(monkeypatch):
    """No read cache, no memo, the gh transport and a clock whose waits are only recorded."""
    slept: list[float] = []
    cache = session.ReadCache()
    cache.place = None
    monkeypatch.setattr(session, "CACHE", cache)
    monkeypatch.setattr(session, "MEMO", None)
    monkeypatch.setattr(session, "LAST_WRITE", None)
    monkeypatch.setattr(session.DIRECT, "mode", "gh")
    monkeypatch.setattr(session, "time", SimpleNamespace(
        time=lambda: 1_900_000_000, monotonic=lambda: 0.0, sleep=slept.append))  # fmt: skip
    monkeypatch.setattr(session, "rate_state", lambda limit=False: None)
    return slept


def test_a_get_is_tried_at_most_three_times_with_a_short_wait(monkeypatch, quiet):
    """REQ-071: answers 1 and 2: two more tries, a few seconds in all, the last error kept."""
    double = Double(("", TIMEOUT, 1), ("", REFUSED, 1), ("", TIMEOUT, 1), ('{"n": 1}', "", 0))
    monkeypatch.setattr(session, "RUN", double)
    assert session.gh(EP) is None
    assert len(double.calls) == 3
    assert len(quiet) == 2 and 0 < sum(quiet) <= 5
    assert session.LAST_ERROR == TIMEOUT


def test_a_get_that_answers_on_its_second_try_is_read(monkeypatch, quiet):
    """REQ-071: answer 1: a refused connection, then the answer."""
    double = Double(("", REFUSED, 1), ('{"n": 1}', "", 0))
    monkeypatch.setattr(session, "RUN", double)
    assert session.gh(EP) == {"n": 1}
    assert len(double.calls) == 2 and session.LAST_ERROR == ""


@pytest.mark.parametrize("method", ["POST", "PATCH"])
def test_a_write_is_never_tried_again(monkeypatch, quiet, method):
    """REQ-071: answer 1: a write that timed out may have landed, so it is not sent twice."""
    double = Double(("", TIMEOUT, 1), ('{"id": 9}', "", 0))
    monkeypatch.setattr(session, "RUN", double)
    assert session.gh(f"{EP}/comments", "-f", "body=hi", method=method) is None
    assert len(double.calls) == 1


def test_a_rate_limit_keeps_its_own_wait(monkeypatch, quiet):
    """REQ-071: answer 2: the limit's retry-after is waited, not the network wait."""
    limited = "HTTP/2.0 403 Forbidden\r\nRetry-After: 7\r\n\r\n{}"
    double = Double((limited, "gh: API rate limit exceeded (HTTP 403)\n", 1), ('{"n": 1}', "", 0))
    monkeypatch.setattr(session, "RUN", double)
    assert session.gh(EP) == {"n": 1}
    assert quiet == [7.0]


# --- the class stays closed (answer 6) ----------------------------------------------------------

# Each kit function that runs `gh api` itself rather than through `session.gh`, as of brief #2576:
# writes, one-off identity or limit reads, and commands with their own transport or retry. A new
# reader belongs in `session.gh`, which retries a passing network error; adding one here is a
# reviewed choice.
DIRECT_CALLERS = frozenset({
    ("common.py", "signed_in_login"),
    ("day_zero.py", "noreply"),
    ("doctor.py", "read"),
    ("evidence.py", "gh"),
    ("failures.py", "gh_pages"),
    ("failures.py", "gh_send"),
    ("failures.py", "repository_answers"),
    ("gh_get.py", "core_limit"),
    ("gh_get.py", "fetch"),
    ("local_mode.py", "call"),
    ("merge_cleared.py", "gh_api"),
    ("metrics.py", "gh"),
    ("minutes.py", "one"),
    ("plan_intake.py", "brief_command"),
    ("plan_intake.py", "milestone_command"),
    ("plan_intake.py", "question_command"),
    ("prepush.py", "github_comments"),
    ("prepush.py", "read_comment"),
    ("prepush.py", "record_issue_open"),
    ("route.py", "search_once"),
    ("route.py", "write"),
    ("scorecard.py", "ensure_label"),
    ("scorecard.py", "gh_write"),
    ("session.py", "rate_state"),
    ("session.py", "run_gh"),
    ("setup.py", "gh_get"),
    ("steward.py", "gh_api"),
    ("steward_owner.py", "gh_refusal"),
    ("workflow_apply.py", "gh"),
})  # fmt: skip


def gh_api_callers(path: Path) -> set[tuple[str, str]]:
    """(file, function) for each function whose body holds a list or tuple `"gh", "api", ...`."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[tuple[str, str]] = set()

    def visit(node: ast.AST, owner: str) -> None:
        for child in ast.iter_child_nodes(node):
            name = owner
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = child.name
            elif isinstance(child, (ast.List, ast.Tuple)) and len(child.elts) >= 2:
                first = [e.value if isinstance(e, ast.Constant) else None for e in child.elts[:2]]
                if first == ["gh", "api"]:
                    found.add((path.name, owner))
            visit(child, name)

    visit(tree, "<module>")
    return found


def test_every_function_that_calls_gh_api_itself_is_named():
    """REQ-071: answer 6: a new read helper that skips `session.gh` fails this test."""
    found: set[tuple[str, str]] = set()
    for path in sorted(SCRIPTS.glob("*.py")):
        found |= gh_api_callers(path)
    new, gone = sorted(found - DIRECT_CALLERS), sorted(DIRECT_CALLERS - found)
    assert new == [], f"read through session.gh, or name it in DIRECT_CALLERS: {new}"
    assert gone == [], f"a named caller is gone: remove it from DIRECT_CALLERS: {gone}"
