"""Builders as short jobs, resumed from a sectioned summary, held after two failures.

REQ-071 AC2: *every AI session is a short job that ends* (SPEC-0064 rules 4 and 9, build (c),
brief #1389, ADR-0586). An ended builder waits for its event with no session open; the supervisor
starts one `fix` job on a verdict, a correction, an answer, a conflict or a red check, whose prompt
says to end at its `Report:` and never run `watch`; a job that fails or ends with no progress twice
in a row is held until the head or a listed author's comment changes; `session.py summary`
refuses a summary missing a fixed section. The recorded double of `test_watchdog_builders` (saved
GitHub answers through the `gh` stub, an adapter double, a fake process table); invented names,
no network.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from test_conductor_watchdog import starts, stub, world  # noqa: F401
from test_session import REPO, SHA, Stub, comment, iso, pull, session
from test_watchdog_builders import builder_line, builders, pr_comments, watchdog  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "agk"))

import conductor  # noqa: E402
import launch  # noqa: E402

NEW = "b" * 40


def fix_list(builders, minutes: int = 60, *more: dict) -> None:  # noqa: F811
    """Its `Report:` two hours ago, then a fix list MINUTES ago, then MORE."""
    pr_comments(
        builders,
        comment(2, "builder", "Report: aaaaaaa ready for review", iso(timedelta(hours=-2))),
        comment(3, "boss", "Verdict: fix list aaaaaaa", iso(timedelta(minutes=-minutes))),
        *more,
    )


def age_restart(builders) -> None:  # noqa: F811
    """Move the last restart two hours back, past the one restart per hour."""
    root = builders["repo"].root
    memo = conductor.builder_memo(root)
    memo["restarts"][builders["name"]] = conductor.stamp_of(datetime.now(UTC) - timedelta(hours=2))
    conductor.keep_builder_memo(root, memo)


def new_head(builders, sha: str = NEW) -> None:  # noqa: F811
    head = {"sha": sha, "ref": "claude/brief-7"}
    builders["stub"].serve(
        f"repos/{REPO}/pulls",
        [{"number": 70, "state": "open", "body": "Brief: #7", "head": head, "labels": [],
          "user": {"login": "builder"}, "created_at": iso(timedelta(hours=-2))}],
    )  # fmt: skip
    builders["stub"].serve(
        f"repos/{REPO}/commits/{sha}", {"commit": {"committer": {"date": iso(timedelta(hours=-2))}}}
    )


# --- rule 4: a builder job ends at ready; the next starts only on its event -------------------


def test_an_ended_builder_whose_report_is_newest_waits_with_no_session(builders, capsys):  # noqa: F811
    """REQ-071 AC2: a build job ends at ready with its Report:; no job starts until the verdict."""
    builders["table"].clear()
    pr_comments(builders, comment(2, "builder", "Report: aaaaaaa ready for review", iso()))
    code, out = watchdog(builders, capsys)
    assert code == 0
    assert (
        builder_line(out)
        == f"watchdog: builder {builders['name']} #7 ended -> left (waits for an event)"
    )
    assert starts(builders) == []
    assert conductor.held_builder_lines(builders["repo"].root) == []  # nothing waits on a person


def test_a_verdict_starts_one_fix_job_that_ends_without_watch(builders, capsys, monkeypatch):  # noqa: F811
    """REQ-071 AC2: the next job starts only on the verdict, as a `fix` job of the pull request,
    resumed from the summary, and its prompt says it never runs `session.py watch`."""
    seen: list = []
    real = launch.start_with

    def spy(*args):
        seen.append(args[5] if len(args) > 5 else None)
        return real(*args)

    monkeypatch.setattr(launch, "start_with", spy)
    builders["table"].clear()
    fix_list(builders)
    _, out = watchdog(builders, capsys)
    assert builder_line(out) == f"watchdog: builder {builders['name']} #7 ended -> restarted"
    got = starts(builders)
    assert len(got) == 1 and seen == [[("fix", 70)]]
    prompt = got[0]["prompt"]
    assert "resume --pr 70" in prompt and "one short job" in prompt
    assert "never run `session.py watch`" in prompt and "working summary" in prompt
    _, out = watchdog(builders, capsys)  # a second pass within the hour starts none
    assert len(starts(builders)) == 1


FINAL_ONLY = "Final: docs/adr/0999-an-example-decision.md Proposed -> Accepted"


@pytest.mark.parametrize(
    "first", [f"Verdict: fix list {'a' * 40}\n\n{FINAL_ONLY}", f"Verdict: cleared {'a' * 40}"]
)
def test_a_verdict_that_clears_the_head_starts_no_fix_job(builders, capsys, first):  # noqa: F811
    """REQ-046 (brief #1879 answer 2, Q-1879-3): a Final-only fix list on the head, or a
    `Verdict: cleared`, is owed nothing: the ended builder is left waiting, no job starts."""
    builders["table"].clear()
    pr_comments(
        builders,
        comment(2, "builder", "Report: aaaaaaa ready for review", iso(timedelta(hours=-2))),
        comment(3, "boss", first, iso(timedelta(minutes=-60))),
    )
    _, out = watchdog(builders, capsys)
    assert (
        builder_line(out)
        == f"watchdog: builder {builders['name']} #7 ended -> left (waits for an event)"
    )
    assert starts(builders) == []


def test_a_label_event_after_a_final_only_fix_list_still_starts_the_job(builders, capsys):  # noqa: F811
    """REQ-046 (brief #1879 answer 2): a conflict label on that head is an event as today."""
    builders["table"].clear()
    pr_comments(
        builders,
        comment(2, "builder", "Report: aaaaaaa ready for review", iso(timedelta(hours=-2))),
        comment(3, "boss", f"Verdict: fix list {'a' * 40}\n\n{FINAL_ONLY}", 
                iso(timedelta(hours=-1))),
    )
    head = {"sha": "a" * 40, "ref": "claude/brief-7"}
    builders["stub"].serve(
        f"repos/{REPO}/pulls",
        [{"number": 70, "state": "open", "body": "Brief: #7", "head": head,
          "labels": [{"name": "agk:conflict"}], "user": {"login": "builder"}, "created_at": iso()}],
    )  # fmt: skip
    _, out = watchdog(builders, capsys)
    assert builder_line(out) == f"watchdog: builder {builders['name']} #7 ended -> restarted"


@pytest.mark.parametrize("label", ["agk:conflict", "agk:ci-red"])
def test_a_conflict_or_a_red_check_starts_the_next_job(builders, capsys, label):  # noqa: F811
    """REQ-071 AC2: a merge-of-main or conflict need and a red check are events too."""
    builders["table"].clear()
    pr_comments(
        builders,
        comment(2, "builder", "Report: aaaaaaa ready for review", iso(timedelta(hours=-2))),
    )
    head = {"sha": "a" * 40, "ref": "claude/brief-7"}
    builders["stub"].serve(
        f"repos/{REPO}/pulls",
        [{"number": 70, "state": "open", "body": "Brief: #7", "head": head,
          "labels": [{"name": label}], "user": {"login": "builder"}, "created_at": iso()}],
    )  # fmt: skip
    _, out = watchdog(builders, capsys)
    assert builder_line(out) == f"watchdog: builder {builders['name']} #7 ended -> restarted"


def test_a_job_with_a_fresh_lock_heartbeat_is_never_stopped():
    """REQ-071 AC2: #1355's signs of work keep a job live, so the supervisor never cuts it."""
    now = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
    args = (True, False, now - timedelta(hours=3), now - timedelta(hours=2), now, 60, True)
    assert conductor.builder_state(*args) == "idle"
    assert conductor.builder_state(*args, busy=["lock"]) == "live"
    assert conductor.builder_action("live", final=False, parked=False, recent=False, room=True,
                                    safe=True) == ("left", None)  # fmt: skip


# --- rule 9: a job failing twice for one pull request is held ---------------------------------


def test_a_job_failing_twice_is_held_until_the_head_changes(builders, capsys):  # noqa: F811
    """REQ-071 AC2: no progress twice in a row is `held (failed twice)`, named for the next
    conductor pass and `agk status`, not retried until a new head."""
    builders["table"].clear()
    name = builders["name"]
    fix_list(builders)
    _, out = watchdog(builders, capsys)  # the fix job starts
    assert builder_line(out) == f"watchdog: builder {name} #7 ended -> restarted"
    age_restart(builders)
    _, out = watchdog(builders, capsys)  # it ended with nothing new: one failure, one retry
    assert builder_line(out) == f"watchdog: builder {name} #7 ended -> restarted"
    age_restart(builders)
    for _ in range(2):  # the second failure holds it, and it stays held
        _, out = watchdog(builders, capsys)
        assert builder_line(out) == f"watchdog: builder {name} #7 ended -> held (failed twice)"
        age_restart(builders)
    assert len(starts(builders)) == 2
    assert conductor.held_builder_lines(builders["repo"].root) == [
        f"NEEDS-YOU: builder {name} #7 held (failed twice)"
    ]
    new_head(builders)
    _, out = watchdog(builders, capsys)
    assert builder_line(out) == f"watchdog: builder {name} #7 ended -> restarted"
    assert conductor.held_builder_lines(builders["repo"].root) == []


def test_a_held_job_is_retried_on_a_new_comment_by_a_listed_author(builders, capsys):  # noqa: F811
    """REQ-071 AC2: a listed author's newer comment releases the hold."""
    builders["table"].clear()
    fix_list(builders, 90)
    for _ in range(3):
        watchdog(builders, capsys)
        age_restart(builders)
    _, out = watchdog(builders, capsys)
    assert out.count("held (failed twice)") == 1
    fix_list(
        builders, 90, comment(4, "boss", "Verdict: fix list aaaaaaa", iso(timedelta(minutes=-5)))
    )
    _, out = watchdog(builders, capsys)
    assert builder_line(out) == f"watchdog: builder {builders['name']} #7 ended -> restarted"


def test_a_job_that_made_progress_clears_the_count_and_waits(builders, capsys):  # noqa: F811
    """REQ-071 AC2: a job that posted its Report: is no failure; its pull request waits."""
    builders["table"].clear()
    fix_list(builders)
    watchdog(builders, capsys)
    age_restart(builders)
    done = comment(5, "builder", "Report: aaaaaaa fix list applied", iso())
    fix_list(builders, 60, done)
    _, out = watchdog(builders, capsys)
    assert (
        builder_line(out)
        == f"watchdog: builder {builders['name']} #7 ended -> left (waits for an event)"
    )
    assert conductor.builder_memo(builders["repo"].root)["jobs"][builders["name"]]["fails"] == 0


@pytest.mark.parametrize(
    "code, mark, fails", [("0", "moved", 0), ("1", "moved", 1), (None, "same", 1), ("0", "same", 1)]
)
def test_a_job_fails_on_an_exit_code_or_no_progress(code, mark, fails):
    """REQ-071 AC2: a code other than 0, or the same head, posts and summary, is a failure;
    an end is counted once."""
    job = {"open": True, "mark": "same", "fails": 0}
    facts = {"mark": mark}
    conductor.job_ended(job, facts, code)
    assert job["fails"] == fails and job["open"] is False
    conductor.job_ended(job, facts, code)
    assert job["fails"] == fails


# --- brief #2645: a hand-over is final only while nothing newer is owed (ADR-1075) --------------

HANDED = "Report: aaaaaaa handing over: blocked: Q-1-1"
BLOCKED = "Report: none handing over: blocked: Q-1-1"  # on the brief: it had no pull request
ANSWER = "Maintainer answer: Q-1-1 A"


def ago(minutes: int) -> str:
    return iso(timedelta(minutes=-minutes))


def left_final(builders) -> str:  # noqa: F811
    return f"watchdog: builder {builders['name']} #7 ended -> left (final report)"


def restarted(builders) -> str:  # noqa: F811
    return f"watchdog: builder {builders['name']} #7 ended -> restarted"


def taken(builders, minutes: int, *more: dict) -> None:  # noqa: F811
    """The builder's take of brief #7 MINUTES ago, then MORE on the brief."""
    builders["stub"].serve(
        f"repos/{REPO}/issues/7/comments",
        [comment(1, "builder", f"taken: {builders['name']} 2026-11-15", ago(minutes)), *more],
    )


@pytest.mark.parametrize("line", [ANSWER, "Answer: Q-1-1 A", "Correction: use A"])
def test_an_answer_after_a_handover_starts_one_fix_job(builders, capsys, monkeypatch, line):  # noqa: F811
    """REQ-057: a person's answer, the steward's relayed one and a correction each restart it."""
    seen: list = []
    real = launch.start_with

    def spy(*args):
        seen.append(args[5])
        return real(*args)

    monkeypatch.setattr(launch, "start_with", spy)
    builders["table"].clear()
    pr_comments(builders, comment(2, "builder", HANDED, ago(90)), comment(3, "boss", line, ago(5)))
    _, out = watchdog(builders, capsys)
    assert builder_line(out) == restarted(builders)
    assert seen == [[("fix", 70)]] and "resume --pr 70" in starts(builders)[0]["prompt"]


def test_a_handover_with_no_newer_answer_stays_final(builders, capsys):  # noqa: F811
    """REQ-057: no answer, or one older than the hand-over, starts nothing."""
    builders["table"].clear()
    handed = comment(3, "builder", HANDED, ago(30))
    for said in ([handed], [comment(2, "boss", ANSWER, ago(40)), handed]):
        pr_comments(builders, *said)
        _, out = watchdog(builders, capsys)
        assert builder_line(out) == left_final(builders)
    assert starts(builders) == []


def test_a_late_answer_finds_a_session_with_an_old_take(builders, capsys):  # noqa: F811
    """REQ-057: the take is 6 hours old (`claim_hours` is 5), the answer 10 minutes."""
    builders["table"].clear()
    taken(builders, 360)
    pr_comments(
        builders, comment(2, "builder", HANDED, ago(350)), comment(3, "boss", ANSWER, ago(10))
    )
    _, out = watchdog(builders, capsys)
    assert builder_line(out) == restarted(builders)


def test_two_answers_start_one_job_and_an_acted_on_answer_none(builders, capsys):  # noqa: F811
    """REQ-057: two answers are one event; after the builder's newer `Progress:` none is owed."""
    builders["table"].clear()
    said = [
        comment(2, "builder", HANDED, ago(90)),
        comment(3, "boss", ANSWER, ago(20)),
        comment(4, "boss", "Maintainer answer: Q-1-2 B", ago(10)),
    ]
    pr_comments(builders, *said)
    _, out = watchdog(builders, capsys)
    assert builder_line(out) == restarted(builders)
    pr_comments(builders, *said, comment(5, "builder", "Progress: aaaaaaa done 1/2", iso()))
    age_restart(builders)
    _, out = watchdog(builders, capsys)
    assert "ended -> left (waits for an event)" in builder_line(out)
    assert len(starts(builders)) == 1


def test_every_final_form_is_lifted_only_by_a_newer_ruling():
    """REQ-057: the class stays closed: no stopping report strands an item a person ruled on."""
    at = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
    later = at + timedelta(minutes=1)
    assert "over cap " in conductor.FINAL_FORMS and len(conductor.FINAL_FORMS) > 1
    for form in conductor.FINAL_FORMS:
        report = f"Report: aaaaaaa {form}1/2"
        assert conductor.final_report(report, at, None, None) is True, form
        assert conductor.final_report(report, at, at, at) is True, form
        assert conductor.final_report(report, at, later, later) is False, form
    over = "Report: aaaaaaa over cap 9/8 tokens"
    assert conductor.final_report(over, at, later, None) is True  # a verdict alone is no ruling
    assert conductor.final_report("Report: aaaaaaa ready for review", at, None, None) is False


@pytest.mark.parametrize("form", conductor.FINAL_FORMS)
def test_a_persons_ruling_after_each_final_form_starts_a_job(builders, capsys, form):  # noqa: F811
    """REQ-057: the same through a whole watchdog pass, for every form of the list."""
    builders["table"].clear()
    stop = comment(2, "builder", f"Report: aaaaaaa {form}1/2", ago(90))
    pr_comments(builders, stop, comment(3, "boss", ANSWER, ago(5)))
    _, out = watchdog(builders, capsys)
    assert builder_line(out) == restarted(builders)


@pytest.mark.parametrize(
    "take, answer, line",
    [
        (120, None, left_final),  # it waits for its answer, not for the next hour
        (120, 10, restarted),
        (360, 10, restarted),  # the age counts from the answer
        (720, 310, None),  # an answer older than `claim_hours` finds no session, as before
        (360, None, None),
    ],
)
def test_a_handover_on_the_brief_is_answered_the_same_way(builders, capsys, take, answer, line):  # noqa: F811
    """REQ-057: a builder blocked before it had a pull request asks, and is answered, there."""
    builders["table"].clear()
    builders["stub"].serve(f"repos/{REPO}/pulls", [])
    more = [comment(2, "builder", BLOCKED, ago(take - 5))]
    if answer is not None:
        more.append(comment(3, "boss", ANSWER, ago(answer)))
    taken(builders, take, *more)
    _, out = watchdog(builders, capsys)
    found = [x for x in out.splitlines() if x.startswith("watchdog: builder ")]
    assert found == ([line(builders)] if line else [])
    assert len(starts(builders)) == (line is restarted)


def test_a_late_answer_never_revives_a_take_another_session_followed(builders, capsys):  # noqa: F811
    """REQ-057: a newer take of the brief holds it, so the old session stays away."""
    builders["table"].clear()
    builders["stub"].serve(f"repos/{REPO}/pulls", [])
    taken(
        builders,
        400,
        comment(2, "builder", BLOCKED, ago(390)),
        comment(3, "builder", "taken: b-other 2026-11-15", ago(60)),
        comment(4, "boss", ANSWER, ago(10)),
    )
    _, out = watchdog(builders, capsys)
    assert not [x for x in out.splitlines() if x.startswith("watchdog: builder ")]
    assert starts(builders) == []


@pytest.mark.parametrize("take", [200, 400])  # younger and older than `claim_hours`
@pytest.mark.parametrize("second, line", [(None, left_final), (10, restarted)])
def test_a_second_handover_waits_for_its_answer(builders, capsys, take, second, line):  # noqa: F811
    """REQ-057: take, block 1, answer 1, block 2: answer 1 never lifts block 2, its own does."""
    builders["table"].clear()
    builders["stub"].serve(f"repos/{REPO}/pulls", [])
    more = [
        comment(2, "builder", BLOCKED, ago(take - 5)),
        comment(3, "boss", ANSWER, ago(100)),
        comment(4, "builder", "Report: none handing over: blocked: Q-1-2", ago(90)),
    ]
    if second is not None:
        more.append(comment(5, "boss", "Maintainer answer: Q-1-2 B", ago(second)))
    taken(builders, take, *more)
    _, out = watchdog(builders, capsys)
    found = [x for x in out.splitlines() if x.startswith("watchdog: builder ")]
    if take > 300 and second is None:
        assert found == []  # the old take is revived by no answer to block 2
    else:
        assert found == [line(builders)]
    assert len(starts(builders)) == (line is restarted)


LISTED = [("stranger", left_final), ("boss", restarted), ("o", restarted)]  # `o` approves specs


@pytest.mark.parametrize("who, line", LISTED)
@pytest.mark.parametrize("said", [ANSWER, "Answer: Q-1-1 A", "Correction: use A"])
def test_only_a_listed_account_lifts_a_handover(builders, capsys, said, who, line):  # noqa: F811
    """REQ-057: on a public repository a stranger's comment starts no builder job."""
    builders["table"].clear()
    pr_comments(builders, comment(2, "builder", HANDED, ago(90)), comment(3, who, said, ago(5)))
    _, out = watchdog(builders, capsys)
    assert builder_line(out) == line(builders)
    assert len(starts(builders)) == (line is restarted)


@pytest.mark.parametrize("who, line", LISTED)
def test_only_a_listed_account_lifts_a_handover_on_the_brief(builders, capsys, who, line):  # noqa: F811
    """REQ-057: the same on the brief, before the builder has a pull request."""
    builders["table"].clear()
    builders["stub"].serve(f"repos/{REPO}/pulls", [])
    taken(
        builders,
        120,
        comment(2, "builder", BLOCKED, ago(110)),
        comment(3, who, ANSWER, ago(10)),
    )
    _, out = watchdog(builders, capsys)
    assert builder_line(out) == line(builders)
    assert len(starts(builders)) == (line is restarted)


def test_a_stranger_never_revives_an_old_take(builders, capsys):  # noqa: F811
    """REQ-057: the age of a take counts from a listed account's answer alone."""
    builders["table"].clear()
    builders["stub"].serve(f"repos/{REPO}/pulls", [])
    taken(
        builders,
        400,
        comment(2, "builder", BLOCKED, ago(390)),
        comment(3, "stranger", ANSWER, ago(10)),
    )
    _, out = watchdog(builders, capsys)
    assert not [x for x in out.splitlines() if x.startswith("watchdog: builder ")]
    assert starts(builders) == []


def test_a_stranger_after_a_served_answer_starts_nothing(builders, capsys):  # noqa: F811
    """REQ-057: a listed answer the builder acted on does not open the item to a stranger's."""
    builders["table"].clear()
    pr_comments(
        builders,
        comment(2, "builder", HANDED, ago(90)),
        comment(3, "boss", ANSWER, ago(60)),
        comment(4, "builder", "Progress: aaaaaaa done 1/2", ago(30)),
        comment(5, "stranger", ANSWER, ago(5)),
    )
    _, out = watchdog(builders, capsys)
    assert "ended -> left (waits for an event)" in builder_line(out)
    assert starts(builders) == []


# --- brief #2650: an `over cap` report is final only while no person ruled after it (ADR-1077) ---

OVER = "Report: aaaaaaa over cap 12.2/12 hours"  # the cap of `Size: M`
FIX = "Verdict: fix list aaaaaaa"


def sized(builders, size: str, state: str = "open") -> None:  # noqa: F811
    """Brief #7 with the line `Size: <SIZE>` now."""
    issue = {"number": 7, "state": state, "body": f"Text.\nSize: {size}\n"}
    builders["stub"].serve(f"repos/{REPO}/issues/7", issue)


def over_cap(builders, *more: dict) -> None:  # noqa: F811
    """The ended builder's over-cap report 90 minutes ago, then MORE."""
    builders["table"].clear()
    pr_comments(builders, comment(2, "builder", OVER, ago(90)), *more)


@pytest.mark.parametrize("who, line", LISTED)
def test_only_a_listed_persons_answer_lifts_an_over_cap_report(
    builders,  # noqa: F811
    capsys,
    monkeypatch,
    who,
    line,
):
    """REQ-057: the ruling and the conductor's fix list after it start one fix job; the same
    line by an account that is not listed starts none."""
    seen: list = []
    real = launch.start_with

    def spy(*args):
        seen.append(args[5])
        return real(*args)

    monkeypatch.setattr(launch, "start_with", spy)
    sized(builders, "M")
    over_cap(builders, comment(3, who, ANSWER, ago(20)), comment(4, "boss", FIX, ago(10)))
    _, out = watchdog(builders, capsys)
    assert builder_line(out) == line(builders)
    assert seen == ([[("fix", 70)]] if line is restarted else [])


@pytest.mark.parametrize(
    "who, said",
    [
        ("builder", ANSWER),  # its own line
        ("builder", "Progress: aaaaaaa done 1/2; next: 2"),
        ("boss", FIX),  # the conductor's lines
        ("boss", "Correction: use A"),
        ("boss", "Answer: Q-1-1 A"),
    ],
)
def test_a_line_that_is_no_ruling_leaves_an_over_cap_report_final(builders, capsys, who, said):  # noqa: F811
    """REQ-057: with the size unchanged, only a listed person's `Maintainer answer:` lifts it."""
    sized(builders, "M")
    over_cap(builders, comment(3, who, said, ago(20)), comment(4, "boss", FIX, ago(10)))
    _, out = watchdog(builders, capsys)
    assert builder_line(out) == left_final(builders) and starts(builders) == []


def test_a_solo_owner_rules_from_the_account_the_builder_posts_with(builders, capsys):  # noqa: F811
    """REQ-057: in solo mode the one person's account is the builder's too (#2638): the answer
    counts because the account is listed."""
    builders["table"].clear()
    sized(builders, "M")
    head = {"sha": "a" * 40, "ref": "claude/brief-7"}
    builders["stub"].serve(
        f"repos/{REPO}/pulls",
        [{"number": 70, "state": "open", "body": "Brief: #7", "head": head, "labels": [],
          "user": {"login": "o"}, "created_at": iso(timedelta(hours=-2))}],
    )  # fmt: skip
    pr_comments(builders, comment(2, "o", OVER, ago(90)), comment(3, "o", ANSWER, ago(20)))
    _, out = watchdog(builders, capsys)
    assert builder_line(out) == restarted(builders)


def test_an_answer_older_than_the_over_cap_report_is_no_ruling(builders, capsys):  # noqa: F811
    """REQ-057: a person's answer to an earlier question does not lift a later stop."""
    sized(builders, "M")
    over_cap(builders, comment(1, "boss", ANSWER, ago(100)), comment(4, "boss", FIX, ago(10)))
    _, out = watchdog(builders, capsys)
    assert builder_line(out) == left_final(builders) and starts(builders) == []


@pytest.mark.parametrize("size, line", [("L", restarted), ("M", left_final), ("S", left_final)])
@pytest.mark.parametrize("verdict", [True, False])
def test_a_raised_size_line_restarts_an_over_cap_builder(builders, capsys, size, line, verdict):  # noqa: F811
    """REQ-057: a larger `Size:` is a ruling with no answer beside it, whether or not a verdict
    follows (SPEC-0049 rule 10); the same or a smaller one is not."""
    sized(builders, size)
    over_cap(builders, *([comment(4, "boss", FIX, ago(10))] if verdict else []))
    _, out = watchdog(builders, capsys)
    assert builder_line(out) == line(builders)
    assert len(starts(builders)) == (line is restarted)


def test_a_raised_size_starts_one_job_not_one_per_pass(builders, capsys):  # noqa: F811
    """REQ-057: the edit has no time of its own, so the builder's next move ends the event."""
    sized(builders, "L")
    over_cap(builders)
    watchdog(builders, capsys)
    over_cap(builders, comment(5, "builder", "Progress: aaaaaaa done 1/2; next: 2", iso()))
    age_restart(builders)
    _, out = watchdog(builders, capsys)
    assert "ended -> left (waits for an event)" in builder_line(out)
    assert len(starts(builders)) == 1


def test_two_rulings_start_one_job(builders, capsys):  # noqa: F811
    """REQ-057: two answers and a raised size are one event, served by one job."""
    sized(builders, "L")
    said = [comment(3, "boss", ANSWER, ago(20)), comment(4, "o", ANSWER, ago(10))]
    over_cap(builders, *said)
    _, out = watchdog(builders, capsys)
    assert builder_line(out) == restarted(builders)
    over_cap(builders, *said, comment(5, "builder", "Report: aaaaaaa fix list applied", iso()))
    age_restart(builders)
    _, out = watchdog(builders, capsys)
    assert "ended -> left (waits for an event)" in builder_line(out)
    assert len(starts(builders)) == 1


@pytest.mark.parametrize(
    "who, report", [("builder", "Report: aaaaaaa over cap by a lot"), ("stranger", OVER)]
)
def test_a_raised_size_is_judged_on_the_builders_own_figure(builders, capsys, who, report):  # noqa: F811
    """REQ-057: a report with no figure, or one by another account, is lifted by no size."""
    sized(builders, "L")
    builders["table"].clear()
    pr_comments(builders, comment(2, who, report, ago(90)))
    _, out = watchdog(builders, capsys)
    assert builder_line(out) == left_final(builders) and starts(builders) == []


def test_a_ruling_starts_nothing_on_a_closed_brief(builders, capsys):  # noqa: F811
    """REQ-057: closing the brief is a ruling too, and it starts no job."""
    sized(builders, "L", "closed")
    over_cap(builders, comment(3, "boss", ANSWER, ago(5)))
    watchdog(builders, capsys)
    assert starts(builders) == []


def closed_pull(builders, monkeypatch, **more) -> None:  # noqa: F811
    """#70 is closed, not open: only a read of the closed pull requests shows it."""
    found = {
        "number": 70,
        "state": "closed",
        "body": "Brief: #7",
        "head": {"sha": "a" * 40, "ref": "claude/brief-7"},
        "labels": [],
        "user": {"login": "builder"},
        "merged_at": None,
        "updated_at": ago(3),
        **more,
    }
    builders["stub"].serve(f"repos/{REPO}/pulls", [])
    real = conductor.session.gh

    def gh(endpoint, *extra, **how):
        shut = endpoint.startswith(f"repos/{REPO}/pulls?") and "state=closed" in endpoint
        return [found] if shut else real(endpoint, *extra, **how)

    monkeypatch.setattr(conductor.session, "gh", gh)


@pytest.mark.parametrize("take, hours", [(120, None), (800, 24)])
@pytest.mark.parametrize("size, answer", [("M", False), ("M", True), ("L", False)])
def test_a_closed_over_cap_pull_request_starts_nothing(
    builders,  # noqa: F811
    capsys,
    monkeypatch,
    take,
    hours,
    size,
    answer,
):
    """REQ-057: closing the pull request is a ruling while its brief stays open and its take is
    live (younger than `claim_hours`), whatever else a person said: no job starts."""
    if hours:
        builders["repo"].commit({"agk.toml": builders["toml"] + f"claim_hours = {hours}\n"})
    sized(builders, size)
    taken(builders, take)
    over_cap(builders, *([comment(3, "boss", ANSWER, ago(20))] if answer else []))
    closed_pull(builders, monkeypatch)
    _, out = watchdog(builders, capsys)
    assert builder_line(out) == left_final(builders) and starts(builders) == []


@pytest.mark.parametrize(
    "take, said, more",
    [
        (60, ("builder", OVER), {}),  # taken again after the stop: new work
        (120, ("builder", "Report: aaaaaaa ready for review"), {}),  # it stopped at no cap
        (120, ("stranger", OVER), {}),  # another account's line stops no builder
        (120, ("stranger", OVER), {"user": {"login": "stranger"}}),  # nor its pull request
        (120, ("builder", OVER), {"merged_at": ago(3)}),  # merged: the brief's next build
        (120, ("builder", OVER), {"body": "Brief: #8", "head": {"ref": "claude/brief-8"}}),
    ],
)
def test_a_builder_with_no_closed_over_cap_pull_request_starts_as_before(
    builders,  # noqa: F811
    capsys,
    monkeypatch,
    take,
    said,
    more,
):
    """REQ-057: only the over-cap pull request of this very take, closed unmerged, holds it."""
    sized(builders, "M")
    taken(builders, take)
    builders["table"].clear()
    pr_comments(builders, comment(2, *said, ago(90)))
    closed_pull(builders, monkeypatch, **more)
    _, out = watchdog(builders, capsys)
    assert builder_line(out) == restarted(builders)


# --- the summary's fixed sections (Q-S0064-1 as ruled)-----------------------------------------

SECTIONED = (
    "Built: the short jobs.\n"
    "Decisions and why: one job per event, so no session waits.\n"
    "Alternatives rejected: one session across fix lists.\n"
    "Risks: a label that stays after the fix.\n"
    "How to run the tests: pytest tests/kit/test_autopilot_build_jobs.py\n"
    "Where it is stuck: nowhere.\n"
)
PR = f"repos/{REPO}/pulls/7"
COMMENTS = f"repos/{REPO}/issues/7/comments"


@pytest.fixture
def proj(repo, tmp_path):
    repo.git("remote", "add", "origin", f"https://github.com/{REPO}.git")
    repo.write("config/reviewers.yaml", "version: 1\nverdict_authors: [boss]\n")
    return repo


def test_a_summary_with_every_section_is_posted(proj, tmp_path):
    """REQ-071 AC2: the five sections fit `[flow] summary_lines` and the summary is accepted."""
    double = Stub(tmp_path)
    double.serve(PR, pull())
    double.serve(COMMENTS, [])
    text = tmp_path / "summary.md"
    text.write_text(SECTIONED, encoding="utf-8")
    out = session(proj, double, "summary", "--pr", "7", "--file", str(text))
    assert out.returncode == 0, out.stdout + out.stderr
    assert out.stdout.strip() == f"summary: posted at {SHA[:7]}"


@pytest.mark.parametrize(
    "section",
    ["Decisions and why:", "Alternatives rejected:", "Risks:", "How to run the tests:",
     "Where it is stuck:"],
)  # fmt: skip
def test_a_summary_missing_a_section_is_refused_naming_it(proj, tmp_path, section):
    """REQ-071 AC2: a summary missing one fixed section is refused naming it; nothing posted."""
    double = Stub(tmp_path)
    double.serve(PR, pull())
    double.serve(COMMENTS, [])
    text = tmp_path / "summary.md"
    text.write_text(
        "".join(x + "\n" for x in SECTIONED.splitlines() if not x.startswith(section)),
        encoding="utf-8",
    )
    out = session(proj, double, "summary", "--pr", "7", "--file", str(text))
    assert out.returncode == 1
    assert f"summary: refused: the section `{section}` is missing" in out.stdout
    assert [c for c in double.calls() if c[0] != "GET"] == []


# --- the texts: session rules 10 and 18 and the builder's task --------------------------------


def test_the_rules_and_the_builder_text_say_a_job_ends_and_never_watches():
    """REQ-071 AC2: no job runs `session.py watch`; the builder text names the five sections."""
    rules = (ROOT / "config" / "session-rules.md").read_text(encoding="utf-8")
    ten = next(x for x in rules.splitlines() if x.startswith("10. "))
    assert "short job" in ten and "never running `watch`" in ten and "failed twice" in ten
    eighteen = next(x for x in rules.splitlines() if x.startswith("18. "))
    assert "A short job (rule 10) ends at its `Report:`" in eighteen
    body = (ROOT / "kit" / "templates" / "runtime" / "builder.txt").read_text(encoding="utf-8")
    jobs = next(x for x in body.split("\n\n") if x.startswith("SHORT JOBS"))
    assert "Never run `session.py watch`" in jobs and "held" in jobs
    for words in ("Decisions and why:", "Alternatives rejected:", "Risks:",
                  "How to run the tests:", "Where it is stuck:"):  # fmt: skip
        assert words in body, words
