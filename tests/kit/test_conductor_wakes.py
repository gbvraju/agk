"""conductor.py watch wakes on an owner's answer or approval (brief #1112, ADR-0475; REQ-039).

`new_lines` also returns a new `Answer: Q-…` or `Maintainer answer: Q-…` and a new `Approve:` by a
spec approver; `waiting_on` keeps reading `Question:` and `Report:` only. A `gh` stub serves saved
copies of the GitHub responses; invented names, no network, GET only.
"""

from __future__ import annotations

import sys
from pathlib import Path

from test_conductor_commands import SHORT, ago, brief, pr, proj, run, serve_pr, stub  # noqa: F401
from test_session import REPO, comment

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "agk"))

import conductor  # noqa: E402


def watch_once(proj, stub) -> list[str]:  # noqa: F811
    out = run(proj, stub, "watch", "--since", ago(60), "--once")
    assert out.returncode == 0, out.stderr
    assert all(c[0] == "GET" for c in stub.calls())
    return out.stdout.splitlines()


def test_1112a_a_maintainer_answer_or_an_answer_naming_a_q_id_wakes_the_watch(proj, stub):  # noqa: F811
    """REQ-039: brief #1112 answer 1 and test (a)."""
    stub.serve(f"repos/{REPO}/issues", [brief(9)])
    stub.serve(
        f"repos/{REPO}/issues/9/comments",
        [
            comment(1, "builder", "Question: Q-9-1 which spec?", ago(20)),
            comment(2, "owner", "Maintainer answer: Q-9-1 the second one\n\nmore", ago(5)),
            comment(3, "boss", "Answer: Q-9-2 yes", ago(4)),
            comment(4, "owner", "Answer: no id here", ago(3)),
            comment(5, "owner", "Maintainer answer: Q-9-3 too old", ago(120)),
        ],
    )
    assert watch_once(proj, stub) == [
        "9 Question: Q-9-1 which spec?",
        "9 Maintainer answer: Q-9-1 the second one",
        "9 Answer: Q-9-2 yes",
    ]


def test_1112b_an_approve_wakes_the_watch_only_from_a_spec_approver(proj, stub):  # noqa: F811
    """REQ-039: brief #1112 answer 1 and test (b)."""
    serve_pr(
        stub,
        pr(7),
        [
            comment(1, "owner", f"Approve: {SHORT} SPEC-0001", ago(5)),
            comment(2, "stranger", f"Approve: {SHORT} SPEC-0002", ago(4)),
            comment(3, "boss", f"Approve: {SHORT} SPEC-0003", ago(3)),
        ],
    )
    assert watch_once(proj, stub) == [f"7 Approve: {SHORT} SPEC-0001"]


def test_1112b_with_nothing_but_an_unlisted_approve_the_watch_has_nothing_new(proj, stub):  # noqa: F811
    """REQ-039: brief #1112 test (b), the other author wakes nothing."""
    serve_pr(stub, pr(7), [comment(1, "stranger", f"Approve: {SHORT} SPEC-0001", ago(5))])
    assert watch_once(proj, stub) == ["nothing new"]


def test_1112c_waiting_on_still_ignores_an_answer_and_an_approve():
    """REQ-039: brief #1112 answer 1 and test (c): `waiting_on` keeps `TRIGGERS`."""
    asked = comment(1, "builder", "Question: Q-9-1 which spec?", "2026-11-12T10:00:00Z")
    said = [
        asked,
        comment(2, "owner", "Maintainer answer: Q-9-1 the second", "2026-11-12T10:05:00Z"),
        comment(3, "owner", "Answer: Q-9-1 the second", "2026-11-12T10:06:00Z"),
        comment(4, "owner", f"Approve: {SHORT} SPEC-0001", "2026-11-12T10:07:00Z"),
    ]
    assert conductor.waiting_on(said, {"boss"}) == asked
    assert conductor.TRIGGERS == ("Question:", "Report:")
    assert conductor.WAKES[:2] == conductor.TRIGGERS


# --- brief #2418 answer 3: watch wakes on the owner's lines on a problem issue ---------------------


def problem(n: int) -> dict:
    return {
        "number": n, "labels": [{"name": "agk-problem"}], "title": "Orders are lost",
        "body": "Problem: Orders at example.com are lost when payment times out.",
    }  # fmt: skip


def via_app(item: dict) -> dict:
    return {**item, "performed_via_github_app": {"slug": "claude"}}


def test_2418_watch_wakes_on_the_owners_lines_on_a_problem_issue(proj, stub):  # noqa: F811
    """REQ-055 AC7: brief #2418 answer 3 and test 9 (`Auto-pilot: on` and an answer, by a listed
    approver only; never a stranger, the conductor's round or an agent app)."""
    proj.write("agk.toml", 'agent_apps = ["claude"]\n[flow]\nconductor_poll_seconds = 1\n')
    stub.serve(f"repos/{REPO}/issues", [problem(12)])
    stub.serve(
        f"repos/{REPO}/issues/12/comments",
        [
            comment(1, "owner", "Auto-pilot: on", ago(30)),
            comment(2, "boss", "Discovery: round 1\n- users: who?", ago(25)),
            comment(3, "owner", "The shop's buyers, at example.com.", ago(20)),
            comment(4, "stranger", "an answer from someone else", ago(15)),
            via_app(comment(5, "owner", "an answer through an app", ago(10))),
            comment(6, "owner", "Approve: SPEC-0001", ago(8)),
            comment(7, "owner", "an old answer", ago(120)),
        ],
    )
    assert watch_once(proj, stub) == [
        "12 Auto-pilot: on",
        "12 The shop's buyers, at example.com.",
    ]


def test_2418_wakes_reads_a_problem_issue_by_its_own_rule():
    """REQ-055 AC7: brief #2418 answer 3 (`wakes` with `problem=True`)."""
    owner = {"owner"}
    on = comment(1, "owner", "Auto-pilot: on")
    answer = comment(2, "owner", "Buyers at example.com.")
    assert conductor.wakes(on, owner, problem=True)
    assert conductor.wakes(answer, owner, problem=True)
    assert not conductor.wakes(answer, owner)  # on a brief, an answer needs a `Q-` id
    assert not conductor.wakes(comment(3, "stranger", "Buyers."), owner, problem=True)
    assert not conductor.wakes(via_app(answer), owner, problem=True, apps={"claude"})
    for line in ("Discovery: round 1", "Verdict: cleared", "Confirmed: yes", "Auto-pilot: off"):
        assert not conductor.wakes(comment(4, "owner", line), owner, problem=True), line
    assert not conductor.wakes(comment(5, "owner", ""), owner, problem=True)
