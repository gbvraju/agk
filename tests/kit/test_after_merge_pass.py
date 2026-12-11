"""Under `actions = "events"` or `"off"` the supervisor's pass checks a person's merge (REQ-039).

Brief #2413 (ADR-0653 decision 5, amendment 190 item 2, build (d) of #1555): on the lease, the
pass reads the default branch's fetched tip against the tip it kept, lists the first-parent commits
between them with local git, and treats each one without `common.MERGED_BY` as a person's merge.
For any such merge it runs `merge_cleared.governance` once on the tip under the `merge-cleared`
lock: red opens or updates the red-branch issue through `merge_cleared.file_red`, green closes an
open one (Q-1555d-2). Each such merge's pull request has its brief closed by `route.finish_brief`,
and the health issues are written once per pass. `full` or absent, paused, personal mode and a
first pass check nothing. A temporary repository, recorded answers, stubbed writers, invented data
(example names), no network. REQ-039 AC5
"""

from __future__ import annotations

import contextlib
import inspect
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))

import common  # noqa: E402
import conductor  # noqa: E402
import merge_cleared  # noqa: E402
import route  # noqa: E402
import session  # noqa: E402

REPO = "example-owner/example-repo"
EVENTS = 'default_branch = "main"\nexecution = "local"\nactions = "events"\n'


def git(root: Path, *args: str) -> str:
    done = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *args], cwd=root, capture_output=True, text=True, check=True
    )  # fmt: skip
    return done.stdout.strip()


def commit(root: Path, message: str, toml: str | None = None) -> str:
    if toml is not None:
        (root / "agk.toml").write_text(toml, encoding="utf-8")
    (root / "notes.txt").write_text(message, encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", message)
    sha = git(root, "rev-parse", "HEAD")
    git(root, "update-ref", "refs/remotes/origin/main", sha)
    return sha


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A repository whose origin/main the test moves, and every GitHub call recorded."""
    root = tmp_path / "project"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "builder@example.com")
    git(root, "config", "user.name", "Example Builder")
    calls: dict = {"governance": [], "red": [], "brief": [], "health": 0, "writes": [], "locks": 0}
    calls["result"] = None  # the governance step: None green, else the failing step
    calls["pulls"] = {}  # sha -> the answer of GET commits/{sha}/pulls
    calls["issues"] = []  # the open agk-brief issues

    def governance(root_, branch, merged, wait, text, repo=""):
        calls["governance"].append((branch, merged, text, repo))
        if isinstance(calls["result"], BaseException):
            raise calls["result"]
        return calls["result"]

    @contextlib.contextmanager
    def lock(root_):
        calls["locks"] += 1
        yield

    def gh(endpoint, *extra, method="GET"):
        assert method == "GET"
        sha = endpoint.removeprefix(f"repos/{REPO}/commits/").removesuffix("/pulls")
        return calls["pulls"].get(sha)

    def pages(endpoint):
        assert endpoint.startswith(f"repos/{REPO}/issues?state=open")
        return calls["issues"]

    def health(root_, repo, labels, dry):
        assert not dry
        calls["health"] += 1

    def finish(repo, n, dry):
        assert not dry
        calls["brief"].append(n)
        return None

    monkeypatch.setattr(merge_cleared, "governance", governance)
    monkeypatch.setattr(merge_cleared, "merge_lock", lock)
    monkeypatch.setattr(
        merge_cleared, "file_red", lambda r, s, m: calls["red"].append((s, m)) or True
    )
    monkeypatch.setattr(
        merge_cleared, "write_once", lambda a, env=None: calls["writes"].append(a) or (0, "", "")
    )
    monkeypatch.setattr(session, "gh", gh)
    monkeypatch.setattr(session, "pages", pages)
    monkeypatch.setattr(route, "route_health", health)
    monkeypatch.setattr(route, "finish_brief", finish)
    calls["root"] = root
    return calls


def person(root: Path, n: int, text: str = "") -> str:
    return commit(root, f"A person's change (#{n})\n\n{text}".rstrip())


def guarded(root: Path, n: int) -> str:
    return commit(root, f"A guarded change (#{n})\n\n{common.MERGED_BY}")


def pull(n: int, body: str = "") -> list[dict]:
    return [
        {"number": n, "merged_at": "2026-12-10T10:00:00Z", "body": body, "base": {"ref": "main"}}
    ]


def run(world, state: dict) -> None:
    conductor.after_merge_pass(world["root"], REPO, state)


def test_the_first_pass_keeps_the_tip_and_checks_nothing(world):
    """REQ-039 AC5: brief #2413 answer 2 (Q-1555d-1)."""
    tip = commit(world["root"], "start", EVENTS)
    state: dict = {}
    run(world, state)
    assert state[conductor.AFTER_MERGE_KEY] == tip
    assert world["governance"] == [] and world["brief"] == []


def test_a_persons_merge_and_a_red_run_open_the_issue(world):
    """REQ-039 AC5: brief #2413 answer 3 (red: the router's writer, naming the step and the tip)."""
    start = commit(world["root"], "start", EVENTS)
    tip = person(world["root"], 7)
    world["pulls"][tip] = pull(7, "Brief: #5\nFinishes: #5\n")
    world["result"] = "make governance"
    state = {conductor.AFTER_MERGE_KEY: start}
    run(world, state)
    assert world["governance"] == [("main", tip, "Brief: #5\nFinishes: #5\n", REPO)]
    assert world["locks"] == 1
    assert world["red"] == [("make governance", tip)]
    assert state[conductor.AFTER_MERGE_KEY] == tip


def test_the_issue_it_writes_is_the_one_that_holds_the_next_guarded_merge():
    """REQ-039 AC5: brief #2413 answer 12 (the next guarded merge is held on that title)."""
    assert route.RED_TITLE == merge_cleared.RED_TITLE
    assert merge_cleared.red_issues([{"number": 3, "title": route.RED_TITLE}])
    assert 'raise Held("the default branch is red (rule 5)")' in inspect.getsource(merge_cleared)


def test_green_closes_an_open_red_issue(world):
    """REQ-039 AC5: brief #2413 answer 3 (Q-1555d-2: SPEC-0032 rule 7's first sentence)."""
    start = commit(world["root"], "start", EVENTS)
    tip = person(world["root"], 8)
    world["pulls"][tip] = pull(8)
    world["issues"] = [
        {"number": 31, "title": merge_cleared.RED_TITLE, "state": "open"},
        {"number": 32, "title": "Another brief", "state": "open"},
    ]
    state = {conductor.AFTER_MERGE_KEY: start}
    run(world, state)
    assert world["red"] == []
    endpoints = [a[2] for a in world["writes"]]
    assert endpoints == [f"repos/{REPO}/issues/31/comments", f"repos/{REPO}/issues/31"]
    assert "state=closed" in world["writes"][1]
    assert tip in world["writes"][0][-1]


def test_green_with_no_red_issue_writes_nothing(world):
    """REQ-039 AC5: brief #2413 answer 3."""
    start = commit(world["root"], "start", EVENTS)
    tip = person(world["root"], 9)
    world["pulls"][tip] = pull(9)
    run(world, {conductor.AFTER_MERGE_KEY: start})
    assert world["writes"] == [] and world["red"] == []


def test_each_persons_merge_closes_its_brief_once_and_one_run_on_the_tip(world):
    """REQ-039 AC5: brief #2413 answers 4 and 10 (several merges: one run, each brief)."""
    start = commit(world["root"], "start", EVENTS)
    first = person(world["root"], 10)
    tip = person(world["root"], 11)
    world["pulls"][first] = pull(10, "Brief: #1\n")
    world["pulls"][tip] = pull(11, "Brief: #2\n")
    state = {conductor.AFTER_MERGE_KEY: start}
    run(world, state)
    assert sorted(world["brief"]) == [10, 11]
    assert world["governance"] == [("main", tip, "Brief: #2\n", REPO)]
    run(world, state)  # the same tip again: nothing more
    assert sorted(world["brief"]) == [10, 11] and len(world["governance"]) == 1


def test_a_guarded_merge_is_skipped(world):
    """REQ-039 AC5: brief #2413 answer 2 (the mark of merge_cleared.py)."""
    start = commit(world["root"], "start", EVENTS)
    tip = guarded(world["root"], 12)
    state = {conductor.AFTER_MERGE_KEY: start}
    run(world, state)
    assert world["governance"] == [] and world["brief"] == []
    assert state[conductor.AFTER_MERGE_KEY] == tip


def test_a_direct_push_runs_with_an_empty_body(world):
    """REQ-039 AC5: brief #2413 answer 3 (no pull request: an empty body)."""
    start = commit(world["root"], "start", EVENTS)
    tip = commit(world["root"], "a direct push")
    world["pulls"][tip] = []
    run(world, {conductor.AFTER_MERGE_KEY: start})
    assert world["governance"] == [("main", tip, "", REPO)] and world["brief"] == []


def test_an_unreadable_pull_request_still_runs_and_skips_the_brief(world, capsys):
    """REQ-039 AC5: brief #2413 answer 10."""
    start = commit(world["root"], "start", EVENTS)
    tip = person(world["root"], 13)
    run(world, {conductor.AFTER_MERGE_KEY: start})
    assert world["governance"] == [("main", tip, "", REPO)] and world["brief"] == []
    assert "brief close skipped" in capsys.readouterr().out


def test_an_interrupted_run_keeps_the_old_tip(world):
    """REQ-039 AC5: brief #2413 answer 3 (kept only after the run finished)."""
    start = commit(world["root"], "start", EVENTS)
    tip = person(world["root"], 14)
    world["pulls"][tip] = pull(14)
    world["result"] = KeyboardInterrupt()
    state = {conductor.AFTER_MERGE_KEY: start}
    with pytest.raises(KeyboardInterrupt):
        run(world, state)
    assert state[conductor.AFTER_MERGE_KEY] == start
    world["result"] = OSError("cut off")
    run(world, state)
    assert state[conductor.AFTER_MERGE_KEY] == start and world["red"] == []


def test_a_rewritten_default_branch_keeps_the_tip_and_names_the_command(world, capsys):
    """REQ-039 AC5: brief #2413 answer 10 (the kept tip not an ancestor)."""
    commit(world["root"], "start", EVENTS)
    state = {conductor.AFTER_MERGE_KEY: "1" * 40}
    run(world, state)
    assert world["governance"] == []
    assert state[conductor.AFTER_MERGE_KEY] == git(world["root"], "rev-parse", "HEAD")
    assert "failures.py run --on default" in capsys.readouterr().out


@pytest.mark.parametrize("toml", ['default_branch = "main"\n', EVENTS.replace("events", "full")])
def test_full_or_absent_runs_nothing(world, toml):
    """REQ-039 AC5: brief #2413 answer 1 (the router and governance on push do it)."""
    start = commit(world["root"], "start", toml)
    person(world["root"], 15)
    state = {conductor.AFTER_MERGE_KEY: start}
    run(world, state)
    assert world["governance"] == [] and world["health"] == 0
    assert conductor.AFTER_MERGE_KEY not in state


def test_off_runs_the_step(world):
    """REQ-039 AC5: brief #2413 answer 8."""
    start = commit(world["root"], "start", EVENTS.replace("events", "off"))
    tip = person(world["root"], 16)
    world["pulls"][tip] = pull(16)
    run(world, {conductor.AFTER_MERGE_KEY: start})
    assert len(world["governance"]) == 1 and world["health"] == 1


def test_paused_runs_nothing(world):
    """REQ-039 AC5: brief #2413 answer 1 (`paused = true` on the default branch)."""
    start = commit(world["root"], "start", "paused = true\n" + EVENTS)
    person(world["root"], 17)
    run(world, {conductor.AFTER_MERGE_KEY: start})
    assert world["governance"] == [] and world["health"] == 0


def test_personal_mode_runs_nothing(world):
    """REQ-039 AC5: brief #2413 answer 9 (the setting is refused there; nothing runs)."""
    start = commit(world["root"], "start", EVENTS + '[personal]\nforge = "files"\n')
    person(world["root"], 18)
    run(world, {conductor.AFTER_MERGE_KEY: start})
    assert world["governance"] == [] and world["health"] == 0


def test_the_health_issues_once_per_pass(world):
    """REQ-039 AC5: brief #2413 answer 5."""
    start = commit(world["root"], "start", EVENTS)
    state = {conductor.AFTER_MERGE_KEY: start}
    run(world, state)
    assert world["health"] == 1
    run(world, state)
    assert world["health"] == 2


def test_a_new_tip_is_a_change_for_the_quiet_test(world):
    """REQ-039 AC5: brief #2413 answer 10 (one local git read wakes the step)."""
    start = commit(world["root"], "start", EVENTS)
    assert conductor.after_merge_due(world["root"], {conductor.AFTER_MERGE_KEY: start}) is False
    person(world["root"], 19)
    assert conductor.after_merge_due(world["root"], {conductor.AFTER_MERGE_KEY: start}) is True
    commit(world["root"], "full again", EVENTS.replace("events", "full"))
    assert conductor.after_merge_due(world["root"], {conductor.AFTER_MERGE_KEY: start}) is False


def test_the_pass_runs_it_on_the_lease_and_a_member_machine_runs_nothing():
    """REQ-039 AC5: brief #2413 answers 1 and 9 (the lease holder only; `refused_here` first)."""
    source = inspect.getsource(conductor.watchdog_pass)
    assert source.index("refused_here(root)") < source.index("after_merge_pass(root, repo, state)")
    assert source.index('lease, root, "--take"') < source.index("after_merge_pass(")
    assert source.index("holder[0] == name") < source.index("after_merge_pass(")
    assert source.index("after_merge_pass(") < source.index("conductor_job(")
    assert source.index("after_merge_due(root, state)") < source.index("refused_here(root)")
