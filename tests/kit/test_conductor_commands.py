"""conductor.py watch and sweep: the conductor's routines as kit commands (brief #643 build (a)).

REQ-037. `watch` ends on any builder `Question:` or `Report:` on an open brief or an open pull
request (conductor catch log row 1); `sweep` prints every open pull request by what it waits for,
an unanswered question or report older than `conductor_late_minutes` marked `LATE` (row 13). A
`gh` stub serves saved copies of the GitHub responses; no network, GET only, nothing written.
REQ-041 (brief #669, ADR-0322): `sweep` lists a taken brief with no branch, no pull request and
no post after its take, older than `silent_minutes`, as `SILENT`."""

from __future__ import annotations

import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from datetime import datetime, timedelta

import pytest
from test_session import REPO, SCRIPTS, SHA, Stub, clean_env, comment, iso

OTHER = "b" * 40
MAIN = "d" * 40  # the default branch's head (brief #736)
SHORT = SHA[:7]
GREEN = [{"id": 1, "name": "proof", "status": "completed", "conclusion": "success"}]
RUNNING = [{"id": 1, "name": "proof", "status": "in_progress", "conclusion": None}]
RED = [{"id": 1, "name": "proof", "status": "completed", "conclusion": "failure"}]


@pytest.fixture
def stub(tmp_path):
    return Stub(tmp_path)


@pytest.fixture
def proj(repo, stub):
    repo.git("remote", "add", "origin", f"https://github.com/{REPO}.git")
    repo.write(
        "config/reviewers.yaml",
        "version: 1\nverdict_authors: [boss]\nspec_approvers: [owner]\n",
    )
    # Caps off (amendment 316): the sweep tests here are not about caps; test_caps*.py set them.
    repo.write("agk.toml", "[flow]\nconductor_poll_seconds = 1\n\n[caps]\nenabled = false\n")
    stub.serve(f"repos/{REPO}", {"default_branch": "main"})
    stub.serve(f"repos/{REPO}/branches/main", {"commit": {"sha": MAIN}})
    stub.serve(f"repos/{REPO}/commits/{MAIN}/check-runs", {"total_count": 0, "check_runs": []})
    stub.serve(f"repos/{REPO}/commits/{MAIN}/status", {"state": "", "statuses": []})
    stub.serve(f"repos/{REPO}/issues", [])
    stub.serve(f"repos/{REPO}/pulls", [])
    return repo


def run(proj, stub, *args: str):
    env = clean_env()
    env.update(PATH=f"{stub.bin}:{env['PATH']}", GH_STUB_DIR=str(stub.dir), AGK_READ_CACHE="off")
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(SCRIPTS / "conductor.py"), *args],
        cwd=proj.root,
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )


def ago(minutes: int) -> str:
    return iso(timedelta(minutes=-minutes))


def pr(n: int, head: str = SHA, draft: bool = False, body: str = "Brief: #9\n") -> dict:
    return {
        "number": n, "draft": draft, "user": {"login": "builder"}, "head": {"sha": head},
        "labels": [], "body": body, "created_at": ago(90), "mergeable_state": "clean",
    }  # fmt: skip


def serve_pr(stub, item: dict, comments: list, checks: list | None = None) -> None:
    stub.serve(f"repos/{REPO}/pulls", [item])
    serve_one(stub, item, comments, checks)


def serve_one(stub, item: dict, comments: list, checks: list | None = None) -> None:
    """One open pull request's reads; a builder's files and compare are quiet (brief #755)."""
    stub.serve(f"repos/{REPO}/issues/{item['number']}/comments", comments)
    head = item["head"]["sha"]
    stub.serve(f"repos/{REPO}/pulls/{item['number']}/files", [])
    stub.serve(f"repos/{REPO}/compare/{head}...main", {"ahead_by": 0, "files": [], "commits": []})
    runs = GREEN if checks is None else checks
    stub.serve(f"repos/{REPO}/commits/{head}/check-runs", {"check_runs": runs})
    stub.serve(f"repos/{REPO}/commits/{head}/status", {"state": "success", "statuses": []})


def sweep(proj, stub) -> list[str]:
    out = run(proj, stub, "sweep")
    assert out.returncode == 0, out.stdout + out.stderr
    assert all(c[0] == "GET" for c in stub.calls())
    return out.stdout.splitlines()


def verdict(kind: str, sha: str = SHA, minutes: int = 20) -> dict:
    return comment(5, "boss", f"Verdict: {kind} {sha}\n\n1. A finding.", ago(minutes))


# --- sweep: one fixture per state -------------------------------------------------------------


@pytest.mark.parametrize(
    ("item", "comments", "checks", "state"),
    [
        (pr(7, draft=True), [], None, "draft"),
        (pr(7), [], None, "ready: no verdict"),
        (pr(7), [verdict("fix list")], None, f"fix list on {SHORT}"),
        (pr(7), [verdict("cleared")], None, f"cleared on {SHORT}"),
        (pr(7, head=OTHER), [verdict("cleared")], None, "cleared, head moved"),
        (pr(7, head=OTHER), [verdict("fix list")], None, "ready: no verdict"),
        (pr(7), [], RUNNING, "checks pending"),
        (pr(7), [verdict("cleared")], RED, "red"),
        (
            pr(7, body="Brief: #9\nApproval: SPEC-0042\n"),
            [verdict("cleared")],
            None,
            f"waiting: Approve SPEC-0042 at {SHORT}",
        ),
    ],
)
def test_sweep_names_each_state(proj, stub, item, comments, checks, state):
    serve_pr(stub, item, comments, checks)
    lines = sweep(proj, stub)
    assert lines[0] == f"#7 {item['head']['sha'][:7]} {state} 1h"


def test_sweep_counts_an_approval_of_the_head(proj, stub):
    item = pr(7, body="Brief: #9\nApproval: SPEC-0042\n")
    approve = comment(6, "owner", f"Approve: {SHA} SPEC-0042", ago(10))
    serve_pr(stub, item, [verdict("cleared"), approve])
    assert sweep(proj, stub)[0] == f"#7 {SHORT} cleared on {SHORT} 1h"


def test_sweep_marks_an_unanswered_question_and_late(proj, stub):
    asked = comment(6, "builder", "Question: Q-9-2 which file?", ago(45))
    serve_pr(stub, pr(7), [verdict("fix list", minutes=60), asked])
    assert sweep(proj, stub)[0] == f"#7 {SHORT} blocked: Question Q-9-2 unanswered 45m LATE"


def test_sweep_a_fresh_question_is_not_late(proj, stub):
    asked = comment(6, "builder", "Question: Q-9-2 which file?", ago(5))
    serve_pr(stub, pr(7), [asked])
    assert sweep(proj, stub)[0] == f"#7 {SHORT} blocked: Question Q-9-2 unanswered 5m"


def test_sweep_an_answered_question_does_not_block(proj, stub):
    asked = comment(6, "builder", "Question: Q-9-2 which file?", ago(45))
    serve_pr(stub, pr(7), [asked, verdict("fix list", minutes=30)])
    assert sweep(proj, stub)[0] == f"#7 {SHORT} fix list on {SHORT} 1h"


def test_sweep_marks_an_old_unanswered_report_late(proj, stub):
    report = comment(6, "builder", f"Report: {SHORT} ready for review", ago(40))
    serve_pr(stub, pr(7), [report])
    assert sweep(proj, stub)[0] == f"#7 {SHORT} ready: no verdict 1h LATE"


def test_sweep_the_late_threshold_is_a_setting(proj, stub):
    proj.write("agk.toml", "[flow]\nconductor_late_minutes = 60\n")
    report = comment(6, "builder", f"Report: {SHORT} ready for review", ago(40))
    serve_pr(stub, pr(7), [report])
    assert sweep(proj, stub)[0] == f"#7 {SHORT} ready: no verdict 1h"


def test_sweep_reports_the_default_branch_and_a_red_issue(proj, stub):
    failed = [{"id": 1, "name": "governance", "status": "completed", "conclusion": "failure"}]
    stub.serve(f"repos/{REPO}/commits/{MAIN}/check-runs", {"total_count": 1, "check_runs": failed})
    red = {
        "number": 50, "title": "The default branch is red",
        "user": {"login": "github-actions[bot]"}, "body": "Advances: none\nPriority: 0\n",
    }  # fmt: skip
    stub.serve(f"repos/{REPO}/issues", [red])
    lines = sweep(proj, stub)
    assert lines == ["no open pull request", "main: failure at ddddddd", "red-branch issue: #50"]


def test_sweep_fails_when_github_cannot_be_read(proj, stub):
    stub.serve(f"repos/{REPO}/pulls", "FAIL")
    out = run(proj, stub, "sweep")
    assert out.returncode == 1
    assert "cannot be read" in out.stderr


# --- sweep: overlap, re-prove and BEHIND lines (SPEC-0050 rule 5, brief #755) ------------------

THIRD = "c" * 40
OLD, NEW = "1" * 40, "2" * 40  # commits of the default branch after a merge base


def changed(*names: str, status: str = "modified") -> list[dict]:
    return [{"filename": n, "status": status} for n in names]


def builders(stub, *items: dict) -> None:
    stub.serve(f"repos/{REPO}/pulls", list(items))
    for item in items:
        serve_one(stub, item, [])


def main_changed(stub, head: str, files: list[dict], ahead: int = 2, by: tuple = ()) -> None:
    """The compare of HEAD with main: FILES changed after the merge base, by the commits BY (pairs
    of sha and subject, oldest first); every one of them is listed as changing each file."""
    commits = [{"sha": s, "commit": {"message": m}} for s, m in by]
    stub.serve(
        f"repos/{REPO}/compare/{head}...main",
        {
            "ahead_by": ahead,
            "files": files,
            "commits": commits,
            "merge_base_commit": {"commit": {"committer": {"date": ago(600)}}},
        },
    )
    stub.serve(f"repos/{REPO}/commits", [{"sha": s} for s, _ in reversed(by)])


def proof_of(lines: list[str]) -> list[str]:
    return [x for x in lines if x.startswith(("overlap:", "re-prove:", "BEHIND"))]


def test_sweep_prints_an_overlap_of_two_briefs_once_naming_the_first_file(proj, stub):
    """REQ-057 AC3: rule 5, two builder pull requests of different briefs that both modify a file
    give one `overlap:` line, the smaller number first and the first shared file in sorted order."""
    a, b = pr(7, body="Brief: #9\n"), pr(8, head=OTHER, body="Brief: #10\n")
    builders(stub, b, a)
    stub.serve(f"repos/{REPO}/pulls/7/files", changed("scripts/agk/example.py", "docs/x.txt"))
    stub.serve(f"repos/{REPO}/pulls/8/files", changed("scripts/agk/example.py", "docs/x.txt"))
    assert proof_of(sweep(proj, stub)) == ["overlap: #7 #8 docs/x.txt"]


def test_sweep_overlap_counts_an_added_file_and_a_renamed_old_name(proj, stub):
    """REQ-057 AC3: rule 5, a file both add, or one renames from, is a file both change."""
    a, b = pr(7, body="Brief: #9\n"), pr(8, head=OTHER, body="Brief: #10\n")
    builders(stub, a, b)
    moved = [{"filename": "docs/new.txt", "status": "renamed", "previous_filename": "docs/old.txt"}]
    stub.serve(f"repos/{REPO}/pulls/7/files", moved)
    stub.serve(f"repos/{REPO}/pulls/8/files", changed("docs/old.txt", status="removed"))
    assert proof_of(sweep(proj, stub)) == ["overlap: #7 #8 docs/old.txt"]


def test_sweep_no_overlap_for_one_brief_or_shared_mechanical_files(proj, stub):
    """REQ-057 AC3: rules 1 and 5, two builds of one brief are not rivals, and the shared-mechanical
    files (`changelog.d/`, the `merge=union` lines of `.gitattributes`) never overlap."""
    proj.write(".gitattributes", "docs/runs/log.md merge=union\n")
    a, b = pr(7, body="Brief: #9\n"), pr(8, head=OTHER, body="Brief: #9\n")
    c = pr(11, head=THIRD, body="Brief: #12\n")
    builders(stub, a, b, c)
    stub.serve(f"repos/{REPO}/pulls/7/files", changed("scripts/agk/example.py"))
    stub.serve(f"repos/{REPO}/pulls/8/files", changed("scripts/agk/example.py"))
    shared = changed("changelog.d/one.md", "docs/runs/log.md")
    stub.serve(f"repos/{REPO}/pulls/11/files", shared)
    stub.serve(f"repos/{REPO}/pulls/7/files", changed("scripts/agk/example.py") + shared)
    assert proof_of(sweep(proj, stub)) == []


def test_sweep_a_pull_request_with_no_brief_line_is_never_read(proj, stub):
    """REQ-057 AC3: rule 5, only builder pull requests (a `Brief: #n` line) are judged."""
    serve_pr(stub, pr(7, body="A person's change.\n"), [])
    stub.serve(f"repos/{REPO}/pulls/7/files", "FAIL")
    assert proof_of(sweep(proj, stub)) == []
    assert not [c for c in stub.calls() if "/files" in c[1] or "/compare/" in c[1]]


def test_sweep_prints_a_re_prove_naming_the_earliest_merged_change(proj, stub):
    """REQ-057 AC4: rules 5 and 6, a pull request changing `agk.toml` after merged pull requests
    changed it since its merge base gives one `re-prove:` line naming the earliest of them."""
    builders(stub, pr(7))
    stub.serve(f"repos/{REPO}/pulls/7/files", changed("agk.toml", "scripts/agk/example.py"))
    by = ((OLD, "Intake: a requirement (#41)\n\nbody"), (NEW, "A later change (#42)"))
    main_changed(stub, SHA, changed("agk.toml", "docs/y.md"), by=by)
    assert proof_of(sweep(proj, stub)) == [
        "re-prove: #7 agk.toml (changed by #41) light",
        "BEHIND #7 2",
    ]


def test_sweep_re_prove_names_the_first_shared_file_sorted(proj, stub):
    """REQ-057 AC4: rule 5, of several files in the re-prove state the first in sorted order."""
    builders(stub, pr(7))
    stub.serve(f"repos/{REPO}/pulls/7/files", changed("docs/z.md", "agk.toml"))
    main_changed(stub, SHA, changed("docs/z.md", "agk.toml"), ahead=1, by=((OLD, "A (#41)"),))
    assert proof_of(sweep(proj, stub))[0] == "re-prove: #7 agk.toml (changed by #41)"


def test_sweep_after_a_merge_of_main_or_for_another_file_prints_no_re_prove(proj, stub):
    """REQ-057 AC4: rule 6, a branch that merged main has no later change; an unrelated pull
    request shares no file with main's changes; neither gives a `re-prove:` line."""
    a, b = pr(7, body="Brief: #9\n"), pr(8, head=OTHER, body="Brief: #10\n")
    builders(stub, a, b)
    stub.serve(f"repos/{REPO}/pulls/7/files", changed("agk.toml"))
    stub.serve(f"repos/{REPO}/pulls/8/files", changed("scripts/agk/example.py"))
    main_changed(stub, SHA, [], ahead=0)
    main_changed(stub, OTHER, changed("agk.toml"), ahead=1, by=((OLD, "A (#41)"),))
    assert proof_of(sweep(proj, stub)) == ["BEHIND #8 1"]


def test_sweep_a_rename_on_main_re_proves_by_its_old_name(proj, stub):
    """REQ-057 AC4: rule 6, a file renamed from or to on main is a file main changed."""
    builders(stub, pr(7))
    stub.serve(f"repos/{REPO}/pulls/7/files", changed("docs/old.md"))
    moved = [{"filename": "docs/new.md", "status": "renamed", "previous_filename": "docs/old.md"}]
    main_changed(stub, SHA, moved, ahead=1, by=((OLD, "Rename (#41)"),))
    expected = ["re-prove: #7 docs/old.md (changed by #41)", "BEHIND #7 1"]
    assert proof_of(sweep(proj, stub)) == expected


@pytest.mark.parametrize("failing", ["pulls/7/files", "compare/{}...main", "commits"])
def test_sweep_a_read_that_fails_is_printed_as_unknown(proj, stub, failing):
    """REQ-057 AC4: rule 5, Q-S0050-5, a failed read is `unknown`, never a clean pull request."""
    builders(stub, pr(7))
    stub.serve(f"repos/{REPO}/pulls/7/files", changed("agk.toml"))
    main_changed(stub, SHA, changed("agk.toml"), ahead=3, by=((OLD, "A (#41)"),))
    stub.serve(f"repos/{REPO}/{failing.format(SHA)}", "FAIL")
    assert proof_of(sweep(proj, stub))[0] == "re-prove: #7 unknown (cannot be read)"
    assert "re-prove: #7 agk.toml (changed by #41)" not in sweep(proj, stub)


def test_sweep_a_change_on_main_with_no_pull_request_number_is_unknown(proj, stub):
    """REQ-057 AC4: rule 5, a change whose pull request cannot be named is never printed clean."""
    builders(stub, pr(7))
    stub.serve(f"repos/{REPO}/pulls/7/files", changed("agk.toml"))
    main_changed(stub, SHA, changed("agk.toml"), ahead=1, by=((OLD, "A direct commit"),))
    stub.serve(f"repos/{REPO}/commits/{OLD}/pulls", [])
    assert proof_of(sweep(proj, stub))[0] == "re-prove: #7 unknown (cannot be read)"


def test_sweep_names_the_pull_request_of_a_commit_without_a_number(proj, stub):
    """REQ-057 AC4: rule 5, a merge commit's pull request is read when its subject has none."""
    builders(stub, pr(7))
    stub.serve(f"repos/{REPO}/pulls/7/files", changed("agk.toml"))
    main_changed(stub, SHA, changed("agk.toml"), ahead=1, by=((OLD, "Merge branch x"),))
    stub.serve(f"repos/{REPO}/commits/{OLD}/pulls", [{"number": 43, "merged_at": ago(60)}])
    assert proof_of(sweep(proj, stub))[0] == "re-prove: #7 agk.toml (changed by #43) light"


@pytest.mark.parametrize("setting", ["", "max_behind_merges = 3\n"])
def test_sweep_prints_behind_with_or_without_the_setting(proj, stub, setting):
    """REQ-057 AC3: rule 5, `BEHIND #<pr> <n>` is the compare's `ahead_by`, printed whether or not
    `[flow] max_behind_merges` is set; a pull request level with main gives none."""
    proj.write("agk.toml", f"[flow]\nconductor_poll_seconds = 1\n{setting}")
    a, b = pr(7, body="Brief: #9\n"), pr(8, head=OTHER, body="Brief: #10\n")
    builders(stub, a, b)
    stub.serve(f"repos/{REPO}/pulls/7/files", changed("scripts/agk/a.py"))
    stub.serve(f"repos/{REPO}/pulls/8/files", changed("scripts/agk/b.py"))
    main_changed(stub, SHA, changed("docs/y.md"), ahead=4, by=((OLD, "A (#41)"),))
    assert proof_of(sweep(proj, stub)) == ["BEHIND #7 4"]


@pytest.mark.parametrize("path", ["docs/guides/a.md", "agk.toml"])
def test_sweep_no_overlap_for_prose_or_a_shared_index_and_still_a_re_prove(proj, stub, path):
    """REQ-057 AC3 and AC9: amendment 141 item 8, the table of rule 3; rule 6 does not change."""
    a, b = pr(7, body="Brief: #9\n"), pr(8, head=OTHER, body="Brief: #10\n")
    builders(stub, a, b)
    stub.serve(f"repos/{REPO}/pulls/7/files", changed(path))
    stub.serve(f"repos/{REPO}/pulls/8/files", changed(path))
    main_changed(stub, SHA, changed(path), ahead=1, by=((OLD, "A (#41)"),))
    light = " light" if path == "agk.toml" else ""  # a shared index alone (amendment 171)
    assert proof_of(sweep(proj, stub)) == [
        f"re-prove: #7 {path} (changed by #41){light}",
        "BEHIND #7 1",
    ]


def test_sweep_the_new_lines_follow_the_pull_request_lines(proj, stub):
    """REQ-057 AC3: rule 5, the lines come after the per-pull-request lines, overlaps first."""
    a, b = pr(7, body="Brief: #9\n"), pr(8, head=OTHER, body="Brief: #10\n")
    builders(stub, a, b)
    stub.serve(f"repos/{REPO}/pulls/7/files", changed("scripts/agk/example.py"))
    stub.serve(f"repos/{REPO}/pulls/8/files", changed("scripts/agk/example.py"))
    main_changed(stub, SHA, changed("scripts/agk/example.py"), ahead=1, by=((OLD, "A (#41)"),))
    assert sweep(proj, stub) == [
        f"#7 {SHORT} ready: no verdict 1h",
        f"#8 {OTHER[:7]} ready: no verdict 1h",
        "overlap: #7 #8 scripts/agk/example.py",
        "re-prove: #7 scripts/agk/example.py (changed by #41)",
        "BEHIND #7 1",
        "main: no run at ddddddd",
    ]


def test_1071g_sweep_prints_a_handover_line_with_its_minutes(proj, stub):
    """REQ-039: brief #1071 answer 4 and test (g) (`HANDOVER #<pr> <minutes>m`)."""
    item = pr(7)
    item["labels"] = [{"name": "agk:handover"}]
    gone = comment(6, "builder", f"Report: {SHORT} handing over: six hours", ago(42))
    serve_pr(stub, item, [verdict("fix list", minutes=60), gone])
    assert "HANDOVER #7 42m" in sweep(proj, stub)


def test_1740_7a_a_handover_in_reprove_names_the_step(proj, stub):
    """REQ-057: brief #1740 answer 3 and test 7 (a): `HANDOVER #<pr> ... re-prove <file> #<m>`."""
    item = pr(7, body="Brief: #1715\n")
    item["labels"] = [{"name": "agk:handover"}]
    gone = comment(6, "builder", f"Report: {SHORT} handing over: blocked: owner-needed", ago(42))
    serve_pr(stub, item, [verdict("cleared", minutes=60), gone])
    steward = ".claude/agents/steward.md"
    stub.serve(f"repos/{REPO}/pulls/7/files", changed(steward))
    main_changed(stub, SHA, changed(steward), ahead=1, by=((OLD, "Steward (#1719)"),))
    out = sweep(proj, stub)
    assert "re-prove: #7 .claude/agents/steward.md (changed by #1719)" in out
    assert f"HANDOVER #7 42m re-prove {steward} #1719" in out


def test_1740_a_light_or_unknown_reprove_names_no_step():
    """REQ-057: brief #1740 answer 3 (only a full `re-prove:` line names a step)."""
    sys.path.insert(0, str(SCRIPTS))
    import conductor  # noqa: PLC0415 - the command's own module, for one pure function

    lines = [
        "re-prove: #7 agk.toml (changed by #41) light",
        "re-prove: #8 unknown (cannot be read)",
        "re-prove: #9 docs/x.md (changed by #42)",
    ]
    assert conductor.reprove_steps(lines) == {9: "docs/x.md #42"}


def test_a_quiet_sweep_is_unchanged_byte_for_byte(proj, stub):
    """REQ-057 AC7: rule 5, with no overlap, no re-prove and nothing behind, nothing more."""
    serve_pr(stub, pr(7), [verdict("cleared")])
    out = run(proj, stub, "sweep")
    assert out.returncode == 0, out.stderr
    assert out.stdout == f"#7 {SHORT} cleared on {SHORT} 1h\nmain: no run at ddddddd\n"
    assert all(c[0] == "GET" for c in stub.calls())


# --- watch ------------------------------------------------------------------------------------


def brief(n: int) -> dict:
    return {"number": n, "labels": [{"name": "agk-brief"}], "title": "a brief"}


def test_watch_once_lists_questions_and_reports_on_briefs_and_pull_requests(proj, stub):
    stub.serve(f"repos/{REPO}/issues", [brief(9)])
    stub.serve(
        f"repos/{REPO}/issues/9/comments",
        [comment(1, "builder", "Question: Q-9-1 which spec?\n\nmore", ago(5))],
    )
    serve_pr(
        stub,
        pr(7),
        [
            comment(2, "builder", f"Report: {SHORT} ready for review", ago(4)),
            comment(3, "builder", f"Progress: {SHORT} done 1/3; next: tests", ago(3)),
            comment(4, "builder", "Report: an old one", ago(120)),
        ],
    )
    out = run(proj, stub, "watch", "--since", ago(60), "--once")
    assert out.returncode == 0, out.stderr
    assert out.stdout.splitlines() == [
        "9 Question: Q-9-1 which spec?",
        f"7 Report: {SHORT} ready for review",
    ]
    assert all(c[0] == "GET" for c in stub.calls())


def test_watch_once_with_nothing_new_prints_nothing_new(proj, stub):
    out = run(proj, stub, "watch", "--once")
    assert out.returncode == 0
    assert out.stdout.strip() == "nothing new"


def test_watch_prints_a_network_error_and_retries(proj, stub):
    stub.serve(f"repos/{REPO}/issues", "FAIL", nth=1)
    stub.serve(f"repos/{REPO}/issues", [brief(9)], nth=2)
    stub.serve(f"repos/{REPO}/issues/9/comments", [comment(1, "builder", "Report: done", ago(0))])
    out = run(proj, stub, "watch", "--since", ago(10))
    assert out.returncode == 0, out.stderr
    assert "cannot be read; retrying" in out.stderr
    assert out.stdout.splitlines() == ["9 Report: done"]


def test_watch_refuses_a_bad_since(proj, stub):
    out = run(proj, stub, "watch", "--since", "yesterday")
    assert out.returncode == 2
    assert "--since" in out.stderr


# --- sweep: a silent builder (brief #669, ADR-0322) -------------------------------------------


def taken_brief(stub, comments: list, branch: bool = False, number: int = 9) -> None:
    stub.serve(f"repos/{REPO}/issues", [brief(number)])
    stub.serve(f"repos/{REPO}/issues/{number}/comments", comments)
    refs = [{"ref": f"refs/heads/claude/brief-{number}"}] if branch else []
    stub.serve(f"repos/{REPO}/git/matching-refs/heads/claude/brief-{number}", refs)


def take(minutes: int, who: str = "b9", cid: int = 1) -> dict:
    return comment(cid, "builder", f"taken: {who} 2026-11-06", ago(minutes))


SILENT = "SILENT 9 b9 45; re-fire: Session name: b9. Item: brief #9."


def test_sweep_marks_a_silent_builder(proj, stub):
    taken_brief(stub, [take(45)])
    assert sweep(proj, stub)[-1] == SILENT


def test_sweep_a_fresh_take_is_not_silent(proj, stub):
    taken_brief(stub, [take(10)])
    assert not [x for x in sweep(proj, stub) if x.startswith("SILENT")]


def test_sweep_the_silent_threshold_is_a_setting(proj, stub):
    proj.write("agk.toml", "[flow]\nsilent_minutes = 60\n")
    taken_brief(stub, [take(45)])
    assert not [x for x in sweep(proj, stub) if x.startswith("SILENT")]


@pytest.mark.parametrize(
    "later",
    [
        f"Progress: {SHORT} done 1/3; next: tests",
        f"Report: {SHORT} pushed the tests",
        "Question: Q-9-1 which spec?",
    ],
)
def test_sweep_a_post_after_the_take_is_not_silent(proj, stub, later):
    taken_brief(stub, [take(45), comment(2, "builder", later, ago(30))])
    assert not [x for x in sweep(proj, stub) if x.startswith("SILENT")]


def test_sweep_a_post_before_the_take_does_not_count(proj, stub):
    taken_brief(stub, [comment(1, "builder", "Report: an older run", ago(90)), take(45, cid=2)])
    assert sweep(proj, stub)[-1] == SILENT


def test_sweep_an_escalated_brief_is_never_silent(proj, stub):
    escalate = comment(1, "builder", f"Report: {SHORT} escalate: a conflict", ago(90))
    taken_brief(stub, [escalate, take(45, cid=2)])
    assert not [x for x in sweep(proj, stub) if x.startswith("SILENT")]


def test_sweep_a_pushed_branch_is_not_silent(proj, stub):
    taken_brief(stub, [take(45)], branch=True)
    assert not [x for x in sweep(proj, stub) if x.startswith("SILENT")]


def test_sweep_an_open_pull_request_is_not_silent(proj, stub):
    taken_brief(stub, [take(45)])
    serve_pr(stub, pr(7, draft=True), [])
    lines = sweep(proj, stub)
    assert lines[0] == f"#7 {SHORT} draft 1h"
    assert not [x for x in lines if x.startswith("SILENT")]


def test_sweep_a_pull_request_merged_after_the_take_is_not_silent(proj, stub):
    taken_brief(stub, [take(45)])
    merged = {**pr(8), "state": "closed", "created_at": ago(40), "merged_at": ago(5)}
    stub.serve(f"repos/{REPO}/pulls", [merged], nth=2)  # the second read is state=all
    assert not [x for x in sweep(proj, stub) if x.startswith("SILENT")]


def test_sweep_a_released_take_is_not_silent(proj, stub):
    taken_brief(stub, [take(45), comment(2, "builder", "released: b9", ago(40))])
    assert not [x for x in sweep(proj, stub) if x.startswith("SILENT")]


def test_sweep_names_the_newest_take(proj, stub):
    old = comment(1, "builder", "taken: b8 2026-11-06", ago(200))
    late = comment(2, "builder", "released: b8", ago(100))
    taken_brief(stub, [old, late, take(45, cid=3)])
    assert sweep(proj, stub)[-1] == SILENT


def test_sweep_fails_when_a_branch_cannot_be_read(proj, stub):
    taken_brief(stub, [take(45)])
    stub.serve(f"repos/{REPO}/git/matching-refs/heads/claude/brief-9", "FAIL")
    out = run(proj, stub, "sweep")
    assert out.returncode == 1
    assert "cannot be read" in out.stderr
    assert "SILENT" not in out.stdout


# --- rerun, check-verdict and lease (brief #700, ADR-0330) -------------------------------------

SHA12 = SHA[:12]
RUNS = f"repos/{REPO}/actions/runs"


def run_of(rid: int, conclusion: str | None, name: str = "proof") -> dict:
    return {
        "id": rid, "name": name, "event": "pull_request", "head_sha": SHA,
        "status": "completed" if conclusion else "in_progress", "conclusion": conclusion,
    }  # fmt: skip


def serve_runs(stub, item: dict, runs: list) -> None:
    stub.serve(f"repos/{REPO}/pulls/{item['number']}", item)
    stub.serve(RUNS, {"workflow_runs": runs})


def posts(stub) -> list[list]:
    return [c for c in stub.calls() if c[0] != "GET"]


def test_rerun_lists_each_cancelled_run_and_reruns_nothing_without_apply(proj, stub):
    serve_runs(stub, pr(7), [run_of(1, "cancelled"), run_of(2, "success", "governance")])
    out = run(proj, stub, "rerun", "--pr", "7")
    assert out.returncode == 0, out.stderr
    assert out.stdout.splitlines() == [
        f"rerun: #7 {SHA12}: run 1 (proof) cancelled; add --apply to rerun it",
    ]
    assert posts(stub) == []


def test_rerun_with_apply_reruns_each_cancelled_run(proj, stub):
    serve_runs(stub, pr(7), [run_of(1, "cancelled"), run_of(3, "cancelled", "governance")])
    out = run(proj, stub, "rerun", "--pr", "7", "--apply")
    assert out.returncode == 0, out.stderr
    assert out.stdout.splitlines() == [
        f"rerun: #7 {SHA12}: run 1 (proof) cancelled; rerun",
        f"rerun: #7 {SHA12}: run 3 (governance) cancelled; rerun",
    ]
    assert [c[:2] for c in posts(stub)] == [
        ["POST", f"{RUNS}/1/rerun"],
        ["POST", f"{RUNS}/3/rerun"],
    ]


def test_rerun_reads_the_runs_of_the_head_by_pull_request_event(proj, stub):
    serve_runs(stub, pr(7), [])
    run(proj, stub, "rerun", "--pr", "7")
    asked = [c[1] for c in stub.calls() if c[1].startswith(RUNS)]
    assert asked == [f"{RUNS}?event=pull_request&head_sha={SHA}&per_page=100"]


def test_rerun_with_only_skipped_runs_prints_the_step_and_does_it_only_with_apply(proj, stub):
    serve_runs(stub, pr(7), [run_of(1, "skipped"), run_of(2, "skipped", "governance")])
    out = run(proj, stub, "rerun", "--pr", "7")
    assert out.returncode == 0, out.stderr
    assert out.stdout.splitlines() == [
        f"rerun: #7 {SHA12}: every run of the head skipped (a push to a ready pull request); "
        f"the step: POST repos/{REPO}/pulls/7/ccr/convert_to_draft, then "
        f"POST repos/{REPO}/pulls/7/ccr/ready_for_review; add --apply to do it",
    ]
    assert posts(stub) == []
    out = run(proj, stub, "rerun", "--pr", "7", "--apply")
    assert out.returncode == 0, out.stderr
    assert out.stdout.splitlines()[-1] == (
        f"rerun: #7 {SHA12}: converted to draft and back; its runs start"
    )
    assert [c[:2] for c in posts(stub)] == [
        ["POST", f"repos/{REPO}/pulls/7/ccr/convert_to_draft"],
        ["POST", f"repos/{REPO}/pulls/7/ccr/ready_for_review"],
    ]


def test_rerun_leaves_a_draft_alone_whose_runs_skip_by_design(proj, stub):
    serve_runs(stub, pr(7, draft=True), [run_of(1, "skipped")])
    out = run(proj, stub, "rerun", "--pr", "7", "--apply")
    assert out.returncode == 0, out.stderr
    assert out.stdout.splitlines() == [
        f"rerun: #7 {SHA12}: every run of the head skipped; the pull request is a draft, "
        "whose runs skip until it is marked ready",
    ]
    assert posts(stub) == []


@pytest.mark.parametrize(
    ("runs", "line"),
    [
        ([], "no run of the head"),
        ([run_of(1, "success"), run_of(2, "skipped", "governance")], "nothing to rerun"),
        ([run_of(1, "failure")], "nothing to rerun"),
        ([run_of(1, None)], "nothing to rerun"),
    ],
)
def test_rerun_with_nothing_cancelled_says_so(proj, stub, runs, line):
    serve_runs(stub, pr(7), runs)
    out = run(proj, stub, "rerun", "--pr", "7", "--apply")
    assert out.returncode == 0, out.stderr
    assert out.stdout.splitlines() == [f"rerun: #7 {SHA12}: {line}"]
    assert posts(stub) == []


def test_rerun_a_run_of_another_event_is_not_a_run_of_the_head(proj, stub):
    other = {**run_of(1, "cancelled"), "event": "push"}
    serve_runs(stub, pr(7), [other])
    out = run(proj, stub, "rerun", "--pr", "7", "--apply")
    assert out.stdout.splitlines() == [f"rerun: #7 {SHA12}: no run of the head"]
    assert posts(stub) == []


def test_rerun_fails_when_the_pull_request_or_its_runs_cannot_be_read(proj, stub):
    stub.serve(f"repos/{REPO}/pulls/7", "FAIL")
    out = run(proj, stub, "rerun", "--pr", "7")
    assert out.returncode == 1 and "cannot be read" in out.stderr
    serve_runs(stub, pr(7), [])
    stub.serve(RUNS, "FAIL")
    out = run(proj, stub, "rerun", "--pr", "7")
    assert out.returncode == 1 and "cannot be read" in out.stderr


def test_rerun_fails_when_a_rerun_is_refused(proj, stub):
    serve_runs(stub, pr(7), [run_of(1, "cancelled")])
    stub.serve(f"{RUNS}/1/rerun", "FAIL", method="POST")
    out = run(proj, stub, "rerun", "--pr", "7", "--apply")
    assert out.returncode == 1
    assert "cannot be rerun" in out.stderr


@pytest.mark.parametrize(
    "args",
    [
        ["rerun"],
        ["rerun", "--pr"],
        ["rerun", "--pr", "x"],
        ["rerun", "--pr", "0"],
        ["rerun", "--apply", "--pr", "7"],
        ["rerun", "--pr", "7", "--apply", "--apply"],
        ["rerun", "--pr", "7", "--force"],
    ],
)
def test_rerun_any_other_form_is_a_usage_error(proj, stub, args):
    out = run(proj, stub, *args)
    assert out.returncode == 2
    assert "rerun --pr N [--apply]" in out.stderr
    assert stub.calls() == []


# --- check-verdict ----------------------------------------------------------------------------

GOOD = f"Verdict: fix list {SHA}\n\nFinal: docs/adr/0001-the-adr.md Proposed -> Accepted\n"


def check(proj, stub, text: str):
    path = proj.root / "verdict.md"
    path.write_text(text, encoding="utf-8")
    return run(proj, stub, "check-verdict", str(path))


def test_check_verdict_prints_ok_for_a_well_formed_verdict(proj, stub):
    cleared = f"Verdict: cleared {SHA}\n\nAll fine.\n"
    for text in (GOOD, cleared, f"Verdict: rejected {SHA[:7]}\nwhy\n"):
        out = check(proj, stub, text)
        assert out.returncode == 0 and out.stdout.strip() == "ok", text
    assert stub.calls() == []


def test_check_verdict_prints_the_problem_of_a_final_line_and_exits_1(proj, stub):
    out = check(proj, stub, f"Verdict: cleared {SHA}\nFinal: flip ADR-0146 to Accepted\n")
    assert out.returncode == 1
    assert out.stdout.strip().startswith("SPEC-0021 rule 1:")
    assert "ADR-0146" not in out.stdout  # the rule and the shape, never the body


def test_check_verdict_accepts_a_first_line_that_ends_conductor_fallback(proj, stub):
    """REQ-046: brief #1013 answer 4 (ADR-0431): the fallback marks a verdict, nothing more."""
    for kind in ("cleared", "fix list", "rejected"):
        out = check(proj, stub, f"Verdict: {kind} {SHA} (conductor fallback)\n\n1. One.\n")
        assert out.returncode == 0 and out.stdout.strip() == "ok", kind
    for text in (
        f"Verdict: cleared {SHA} (fallback)\n",
        f"Verdict: cleared {SHA}(conductor fallback)\n",
    ):
        assert check(proj, stub, text).returncode == 1, text


def test_check_verdict_a_first_line_that_names_no_head_is_a_problem(proj, stub):
    for text in ("Verdict: cleared\n", "Report: done\n", "", "Verdict: fix list main\n"):
        out = check(proj, stub, text)
        assert out.returncode == 1, text
        assert out.stdout.strip() == (
            "the first line is not `Verdict: cleared|fix list|rejected <sha>` (session rule 1)"
        )


def test_check_verdict_fails_when_the_file_cannot_be_read(proj, stub):
    out = run(proj, stub, "check-verdict", str(proj.root / "missing.md"))
    assert out.returncode == 1
    assert "cannot be read" in out.stderr
    assert run(proj, stub, "check-verdict").returncode == 2
    assert run(proj, stub, "check-verdict", "a", "b").returncode == 2


# --- lease ------------------------------------------------------------------------------------

PLAN = f"repos/{REPO}/issues/61/comments"
OFF = "lease: off (setting: plan_issue in the flow table of agk.toml)"
FREE = ["lease: free", "restart: due (no live start)"]  # brief #2482: a free lease adds the line
NONE = [*FREE, "last: none"]  # brief #2607: and a third, the last holder and since when


def free_since(out, kind: str, who: str = "c1") -> bool:
    """The free lines of brief #2607: FREE, then `last: <who> <kind> <UTC> (<m> min ago)`."""
    lines = out.stdout.splitlines()
    utc = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ"
    return lines[:2] == FREE and len(lines) == 3 and bool(
        re.fullmatch(rf"last: {who} {kind} {utc} \(\d+ min ago\)", lines[2])
    )


def with_plan(proj, stub, comments: list) -> None:
    proj.write("agk.toml", "[flow]\nconductor_poll_seconds = 1\nplan_issue = 61\n")
    stub.serve(PLAN, comments)


def active(minutes: int, who: str = "c1", cid: int = 5, kind: str = "active") -> dict:
    return comment(cid, "boss", f"Conductor: {kind} {ago(minutes)} {who}", ago(minutes))


def until(marker: dict) -> str:
    """The end of the lease the marker holds: its time plus 10 minutes."""
    start = datetime.strptime(marker["body"].split()[2], "%Y-%m-%dT%H:%M:%SZ")
    return (start + timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ")


def test_lease_is_off_without_the_setting(proj, stub):
    out = run(proj, stub, "lease", "--show")
    assert out.returncode == 0 and out.stdout.strip() == OFF
    for args in (["--take", "c1"], ["--release", "c1"]):
        out = run(proj, stub, "lease", *args)
        assert out.returncode == 1 and out.stdout.strip() == OFF
    assert stub.calls() == []


def test_lease_show_prints_free_without_a_marker(proj, stub):
    with_plan(proj, stub, [comment(1, "builder", "Request: b1 new")])
    out = run(proj, stub, "lease", "--show")
    assert out.returncode == 0 and out.stdout.splitlines() == NONE
    assert all(c[0] == "GET" for c in stub.calls())


def test_lease_show_names_a_valid_holder_and_its_end(proj, stub):
    marker = active(5)
    with_plan(proj, stub, [marker])
    out = run(proj, stub, "lease", "--show")
    assert out.returncode == 0
    assert out.stdout.strip() == f"lease: held by c1 until {until(marker)}"


@pytest.mark.parametrize(
    ("marker", "kind"), [(active(11), "lapsed"), (active(10, kind="released"), "released")]
)
def test_lease_show_an_expired_or_released_marker_is_free(proj, stub, marker, kind):
    with_plan(proj, stub, [marker])
    out = run(proj, stub, "lease", "--show")
    assert out.returncode == 0 and free_since(out, kind), out.stdout
    assert all(c[0] == "GET" for c in stub.calls())


def test_lease_take_posts_the_marker_when_there_is_none(proj, stub):
    with_plan(proj, stub, [])
    out = run(proj, stub, "lease", "--take", "c2")
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip().startswith("lease: taken by c2 until ")
    made = posts(stub)
    assert len(made) == 1 and made[0][:2] == ["POST", PLAN]
    body = made[0][2][made[0][2].index("-f") + 1]
    assert body.startswith("body=Conductor: active 20") and " c2 since " in body  # ADR-0402
    assert body.split()[2].endswith("Z")


def test_lease_take_edits_the_marker_in_place_when_it_is_free(proj, stub):
    with_plan(proj, stub, [active(55), comment(6, "builder", "Request: b1 new")])
    stub.serve(f"repos/{REPO}/issues/comments/5", {}, method="PATCH")
    out = run(proj, stub, "lease", "--take", "c2")
    assert out.returncode == 0, out.stderr
    made = posts(stub)
    assert len(made) == 1 and made[0][:2] == ["PATCH", f"repos/{REPO}/issues/comments/5"]
    assert "Conductor: active" in made[0][2][made[0][2].index("-f") + 1]


def test_lease_take_by_the_holder_renews_it(proj, stub):
    mine(proj)  # brief #2439: the holder is this checkout, whose mark names it
    with_plan(proj, stub, [active(5)])
    stub.serve(f"repos/{REPO}/issues/comments/5", {}, method="PATCH")
    out = run(proj, stub, "lease", "--take", "c1")
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip().startswith("lease: taken by c1 until ")
    assert [c[:2] for c in posts(stub)] == [["PATCH", f"repos/{REPO}/issues/comments/5"]]


HELD_BY = "ab" * 8  # brief #2439: an invented session token of this checkout


def fresh(seconds: int, who: str = "c1") -> dict:
    """A marker written SECONDS ago (brief #1554 answer 1) by this checkout's session."""
    stamp = iso(timedelta(seconds=-seconds))
    return comment(
        5, "boss", f"Conductor: active {stamp} {who} since {stamp} token {HELD_BY}", stamp
    )


def test_1554_a_take_by_the_holder_of_a_fresh_lease_writes_nothing(proj, stub):
    """REQ-041: brief #1554 answer 1 (30 s after its last write the holder's take makes no
    request that writes, prints the same line with the lease's current end and keeps the mark)."""
    marker = fresh(30)
    mine(proj, f"c1 {HELD_BY}")
    with_plan(proj, stub, [marker])
    out = run(proj, stub, "lease", "--take", "c1")
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == f"lease: taken by c1 until {until(marker)}"
    assert posts(stub) == []
    assert (proj.root / ".git" / "agk" / "lease").read_text(encoding="utf-8").split() == [
        "c1",
        HELD_BY,
    ]


def test_1554_a_take_by_the_holder_at_240_seconds_writes_once(proj, stub):
    """REQ-041: brief #1554 answer 1 (`RENEW_EVERY` old or older: renewed as before)."""
    mine(proj, f"c1 {HELD_BY}")
    with_plan(proj, stub, [fresh(240)])
    stub.serve(f"repos/{REPO}/issues/comments/5", {}, method="PATCH")
    out = run(proj, stub, "lease", "--take", "c1")
    assert out.returncode == 0, out.stderr
    assert [c[:2] for c in posts(stub)] == [["PATCH", f"repos/{REPO}/issues/comments/5"]]


@pytest.mark.parametrize(("minutes", "code"), [(9, 3), (11, 0)])
def test_1554_another_names_take_reads_the_lease_as_before(proj, stub, minutes, code):
    """REQ-041: brief #1554 answer 1 (`LEASE_MINUTES` stays 10: 9 minutes refused, 11 taken)."""
    with_plan(proj, stub, [active(minutes)])
    stub.serve(f"repos/{REPO}/issues/comments/5", {}, method="PATCH")
    out = run(proj, stub, "lease", "--take", "c2")
    assert out.returncode == code, out.stdout + out.stderr
    assert len(posts(stub)) == (0 if code else 1)


def test_1554_a_release_of_a_fresh_lease_always_writes(proj, stub):
    """REQ-041: brief #1554 answer 1 (`--release` is never skipped)."""
    mine(proj, f"c1 {HELD_BY}")
    with_plan(proj, stub, [fresh(10)])
    stub.serve(f"repos/{REPO}/issues/comments/5", {}, method="PATCH")
    out = run(proj, stub, "lease", "--release", "c1")
    assert out.returncode == 0 and out.stdout.strip() == "lease: released by c1"
    assert [c[:2] for c in posts(stub)] == [["PATCH", f"repos/{REPO}/issues/comments/5"]]


def test_lease_take_is_refused_while_another_name_holds_a_valid_lease(proj, stub):
    marker = active(5)
    with_plan(proj, stub, [marker])
    out = run(proj, stub, "lease", "--take", "c2")
    assert out.returncode == 3
    assert out.stdout.strip() == (
        f"lease: held by c1 until {until(marker)} "
        "(setting: plan_issue in the flow table of agk.toml)"
    )
    assert posts(stub) == []


def test_lease_release_by_the_holder_marks_the_comment_released(proj, stub):
    mine(proj)
    with_plan(proj, stub, [active(5)])
    stub.serve(f"repos/{REPO}/issues/comments/5", {}, method="PATCH")
    out = run(proj, stub, "lease", "--release", "c1")
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "lease: released by c1"
    made = posts(stub)
    assert made[0][:2] == ["PATCH", f"repos/{REPO}/issues/comments/5"]
    body = made[0][2][made[0][2].index("-f") + 1]
    assert body.startswith("body=Conductor: released 20") and body.endswith(
        " c1\n\nWho: AGK conductor"
    )


def test_lease_release_by_another_name_is_refused_and_a_free_lease_needs_no_write(proj, stub):
    with_plan(proj, stub, [active(5)])
    out = run(proj, stub, "lease", "--release", "c2")
    assert out.returncode == 3 and posts(stub) == []
    with_plan(proj, stub, [active(55)])
    out = run(proj, stub, "lease", "--release", "c2")
    assert out.returncode == 0 and out.stdout.strip() == "lease: free" and posts(stub) == []


def stranger(minutes: int, who: str = "x9", cid: int = 7) -> dict:
    """A marker posted by an account that is not a listed verdict author."""
    return comment(cid, "stranger", f"Conductor: active {ago(minutes)} {who}", ago(minutes))


def test_lease_a_marker_by_an_unlisted_account_holds_nothing(proj, stub):
    with_plan(proj, stub, [stranger(10)])
    out = run(proj, stub, "lease", "--show")
    assert out.returncode == 0 and out.stdout.splitlines() == NONE


def test_lease_take_never_edits_a_marker_of_an_unlisted_account(proj, stub):
    with_plan(proj, stub, [active(55), stranger(10)])
    stub.serve(f"repos/{REPO}/issues/comments/5", {}, method="PATCH")
    out = run(proj, stub, "lease", "--take", "c2")
    assert out.returncode == 0, out.stderr
    assert [c[:2] for c in posts(stub)] == [["PATCH", f"repos/{REPO}/issues/comments/5"]]


def test_lease_take_posts_its_own_marker_when_only_an_unlisted_one_exists(proj, stub):
    with_plan(proj, stub, [stranger(10)])
    out = run(proj, stub, "lease", "--take", "c2")
    assert out.returncode == 0, out.stderr
    assert [c[:2] for c in posts(stub)] == [["POST", PLAN]]


def test_lease_fails_when_the_plan_issue_cannot_be_read_or_written(proj, stub):
    with_plan(proj, stub, [])
    stub.serve(PLAN, "FAIL")
    out = run(proj, stub, "lease", "--show")
    assert out.returncode == 1 and "cannot be read" in out.stderr
    with_plan(proj, stub, [])
    stub.serve(PLAN, "FAIL", method="POST")
    out = run(proj, stub, "lease", "--take", "c2")
    assert out.returncode == 1 and "cannot be written" in out.stderr


def test_lease_a_plan_issue_that_is_no_number_names_the_setting(proj, stub):
    proj.write("agk.toml", '[flow]\nplan_issue = "sixty-one"\n')
    out = run(proj, stub, "lease", "--show")
    assert out.returncode == 1 and "plan_issue" in out.stderr and "sixty" not in out.stderr


@pytest.mark.parametrize(
    "args",
    [
        ["lease"],
        ["lease", "--take"],
        ["lease", "--take", "--show"],
        ["lease", "--show", "c1"],
        ["lease", "--take", "c1", "--release", "c1"],
        ["lease", "--hold", "c1"],
        ["lease", "--take", "a b"],
    ],
)
def test_lease_any_other_form_is_a_usage_error(proj, stub, args):
    out = run(proj, stub, *args)
    assert out.returncode == 2
    assert "lease (--show | --take NAME | --release NAME)" in out.stderr
    assert stub.calls() == []


def test_the_lease_take_leaves_a_local_mark_that_release_removes(proj, stub):
    with_plan(proj, stub, [])
    assert run(proj, stub, "lease", "--take", "c2").returncode == 0
    mark = proj.root / ".git" / "agk" / "lease"
    name, token = mark.read_text(encoding="utf-8").split()  # brief #2439: `<name> <token>`
    assert name == "c2" and len(token) == 16
    with_plan(proj, stub, [active(1, who="c2")])
    stub.serve(f"repos/{REPO}/issues/comments/5", {}, method="PATCH")
    assert run(proj, stub, "lease", "--release", "c2").returncode == 0
    assert not mark.exists()


# --- the lease of 10 minutes, renewed at every watch pass (brief #776, the 09:36Z addition) -----


def mine(proj, name: str = "c1") -> None:
    """This checkout took the lease as `name`."""
    mark = proj.root / ".git" / "agk" / "lease"
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.write_text(f"{name}\n", encoding="utf-8")


def test_a_lease_not_renewed_for_ten_minutes_reads_free(proj, stub):
    """REQ-041"""
    with_plan(proj, stub, [active(9)])
    assert run(proj, stub, "lease", "--show").stdout.startswith("lease: held by c1")
    with_plan(proj, stub, [active(11)])
    assert free_since(run(proj, stub, "lease", "--show"), "lapsed")


def test_a_watch_pass_renews_this_checkouts_lease(proj, stub):
    """REQ-041"""
    with_plan(proj, stub, [active(9)])
    mine(proj)
    stub.serve(f"repos/{REPO}/issues/comments/5", {}, method="PATCH")
    out = run(proj, stub, "watch", "--once")
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "nothing new"
    made = posts(stub)
    assert len(made) == 1 and made[0][:2] == ["PATCH", f"repos/{REPO}/issues/comments/5"]
    assert "Conductor: active" in made[0][2][made[0][2].index("-f") + 1]


def test_a_watch_pass_writes_nothing_without_a_lease_of_its_own(proj, stub):
    """REQ-041: no name in this checkout, or no plan issue: only reads."""
    with_plan(proj, stub, [active(9)])
    assert run(proj, stub, "watch", "--once").returncode == 0
    assert posts(stub) == []
    proj.write("agk.toml", "[flow]\nconductor_poll_seconds = 1\n")
    mine(proj)
    assert run(proj, stub, "watch", "--once").returncode == 0
    assert posts(stub) == []


def test_a_watch_pass_ends_when_another_conductor_holds_the_lease(proj, stub):
    """REQ-041: exit 3 and nothing written, so that this run ends."""
    with_plan(proj, stub, [active(1, who="c2")])
    mine(proj)
    out = run(proj, stub, "watch", "--once")
    assert out.returncode == 3 and "held by c2" in out.stdout
    assert posts(stub) == []


# --- the conductor's report lists every slot (brief #776 answer 5) ------------------------------


def pool(proj, stub, markers: list) -> None:
    proj.write("agk.toml", '[flow]\nbuilder_start = "assign"\nbuilder_slots = 3\n')
    stub.serve(f"repos/{REPO}/issues", [{"number": 204, "title": "Assignments"}])
    stub.serve(f"repos/{REPO}/issues/204/comments", markers)


def slot_marker(name: str, cid: int, minutes: int, state: str = "active") -> dict:
    return comment(cid, "boss", f"Slot: {state} {ago(minutes)} {name} r{cid}", ago(minutes))


def test_the_report_lists_every_slot_working_idle_or_dead(proj, stub):
    """REQ-041"""
    brief = {
        "number": 9,
        "title": "A brief",
        "labels": [{"name": "agk-brief"}],
        "state": "open",
        "created_at": ago(90),
    }
    assignments = {"number": 204, "title": "Assignments", "labels": [{"name": "agk-conductor"}]}
    pool(proj, stub, [slot_marker("s1", 1, 2), slot_marker("s2", 2, 3), slot_marker("s3", 3, 40)])
    stub.serve(f"repos/{REPO}/issues", [brief, assignments], nth=1)  # sweep's list of open issues
    stub.serve(f"repos/{REPO}/issues/9/comments", [comment(50, "boss", f"taken: s1 {iso()[:10]}")])
    lines = sweep(proj, stub)
    assert "slot s1: working (#9)" in lines
    assert "slot s2: idle" in lines
    dead = [x for x in lines if x.startswith("slot s3:")]
    assert len(dead) == 1 and dead[0].startswith("slot s3: dead since 20")


def test_the_report_says_a_slot_never_taken_is_dead(proj, stub):
    """REQ-041: unknown time, never a made-up one."""
    pool(proj, stub, [])
    lines = sweep(proj, stub)
    assert "slot s1: dead (no lease yet)" in lines


def test_the_report_has_no_slot_line_with_builder_start_start(proj, stub):
    """REQ-041"""
    lines = sweep(proj, stub)
    assert not [x for x in lines if x.startswith("slot ")]


# --- a slot with no run log (brief #1019, ADR-0434): the type fix keeps the output -------------


def test_1019_an_assign_to_a_slot_with_no_run_log_is_unacted_only_after_75_minutes(
    monkeypatch, tmp_path
):
    """REQ-016: brief #1019 answer 3 (no slot marker at all, so no run log to read)."""
    from datetime import UTC

    from test_builder_slots import Pool, ago, conductor

    old = Pool(monkeypatch, tmp_path / "old", [comment(2, "boss", "Assign: s1 #12", ago(90))])
    lines = conductor.unacted_lines(old.root, REPO, datetime.now(UTC))
    assert len(lines) == 1 and lines[0].startswith("UNACTED: Assign: s1 #12 (90 min")
    assert lines[0].endswith("; no run recorded)")
    new = Pool(monkeypatch, tmp_path / "new", [comment(2, "boss", "Assign: s1 #12", ago(30))])
    assert conductor.unacted_lines(new.root, REPO, datetime.now(UTC)) == []


# --- brief #2002 (ADR-0828): an amendment approved at filing is not asked again -----------------

sys.path.insert(0, str(SCRIPTS))

import base64  # noqa: E402

import check_amendments  # noqa: E402
import conductor  # noqa: E402

AMENDMENT_FILE = (
    "# Proposed spec amendments 254 (SPEC-0901; REQ-001)\n\nHeader text.\n\n## Items\n\n"
    '1. **SPEC-0901 rule 2.** Append "x"\n   (amendment 254).\n   Class: behaviour\n\n'
    "No other rule changes.\n"
)
FILED_DIGEST = check_amendments.items_digest(AMENDMENT_FILE)
ASK_254 = (
    "Owner needed: amendment 254 changes SPEC-0901.\n\nMaintainer answer: amendment 254 approved\n"
)
FILED_REFUSED = (
    "refused: amendment 254 was approved at filing on brief #9; no ask (setting: Spec fit:)"
)


def filing_approval(
    digest: str = FILED_DIGEST, login: str = "owner", form: str = "relayed"
) -> dict:
    """The steward's relayed form (fix list 7202066567 item 5), `bare` or the approver's `own`."""
    lines = ["Maintainer answer: amendment 254 approved"]
    if form == "relayed":
        lines += ['Owner said (2026-11-26T11:05Z): "Yes, file it with amendment 254"',
                  'Asked: "file the example brief"']  # fmt: skip
    lines.append(f"Text: {digest}")
    lines += ["Who: ProductOwner"] if form == "relayed" else []
    body = "\n".join(lines) + "\n"
    return {"id": 5, "user": {"login": login}, "body": body, "created_at": "2026-11-26T11:06:00Z"}


@pytest.fixture
def filed(tmp_path, monkeypatch):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "reviewers.yaml").write_text(
        "version: 1\nverdict_authors: [owner]\nspec_approvers: [owner]\n", encoding="utf-8"
    )
    (tmp_path / "agk.toml").write_text('review_mode = "solo"\n', encoding="utf-8")
    state = {"body": "Brief: #9\n", "comments": [filing_approval()], "file": AMENDMENT_FILE}
    seen: list = []

    def read_one(endpoint: str, what: str) -> dict:
        seen.append(endpoint)
        if endpoint == f"repos/{REPO}/pulls/16":
            return {"body": state["body"], "head": {"sha": SHA}}
        if endpoint.startswith(f"repos/{REPO}/contents/docs/runs/proposed-spec-amendments-254.md"):
            assert endpoint.endswith(f"?ref={SHA}")
            return {"content": base64.b64encode(state["file"].encode()).decode()}
        raise conductor.CheckError(f"{what} cannot be read")

    def read(endpoint: str, what: str) -> list:
        seen.append(endpoint)
        if endpoint == f"repos/{REPO}/issues/9/comments" and state["comments"] is not None:
            return state["comments"]
        raise conductor.CheckError(f"{what} cannot be read")

    monkeypatch.setattr(conductor, "read_one", read_one)
    monkeypatch.setattr(conductor, "read", read)
    return tmp_path, state, seen


def test_req066_2002_an_ask_for_an_amendment_approved_on_its_brief_is_refused(filed):
    """REQ-066: answer 6, the Measured after: the approval on the brief, whose Text digest equals
    the items of the file at the head, refuses the `Owner needed:`."""
    root, _, seen = filed
    assert conductor.filed_problem(REPO, 16, ASK_254, root) == FILED_REFUSED
    assert f"repos/{REPO}/issues/9/comments" in seen


@pytest.mark.parametrize(
    "change",
    [
        "digest",
        "login",
        "no brief",
        "unreadable brief",
        "corrected",
        "edited file",
        "other ask",
        "bare in solo",
        "relayed in team",
    ],
)
def test_req066_2002_the_ask_stays_allowed_when_the_filing_approval_does_not_hold(filed, change):
    """REQ-066: answers 6 and 10: a different digest, an approval by someone not listed, no
    `Brief:` line, a brief that cannot be read, a later `Correction:` and an ask for another
    amendment each leave the ask allowed, as today."""
    root, state, _ = filed
    body = ASK_254
    if change == "digest":
        state["comments"] = [filing_approval("0" * 16)]
    elif change == "login":
        state["comments"] = [filing_approval(login="someone")]
    elif change == "no brief":
        state["body"] = "no brief line\n"
    elif change == "unreadable brief":
        state["comments"] = None
    elif change == "corrected":
        state["comments"] = [
            filing_approval(),
            {
                "id": 6,
                "user": {"login": "owner"},
                "body": "Correction: amendment 254 is withdrawn",
                "created_at": "2026-11-26T12:00:00Z",
            },
        ]
    elif change == "bare in solo":  # fix list 7202066567 item 3: the relayed form is required
        state["comments"] = [filing_approval(form="bare")]
    elif change == "relayed in team":
        (root / "agk.toml").write_text('review_mode = "team"\n', encoding="utf-8")
    elif change == "edited file":
        state["file"] = AMENDMENT_FILE.replace('"x"', '"y"')
    else:
        body = ASK_254.replace("254", "255")
    assert conductor.filed_problem(REPO, 16, body, root) is None


def test_req066_2002_full_problem_runs_the_filed_check_on_an_owner_ask(filed, monkeypatch):
    """REQ-066: answer 6: `check-verdict --pr` and the guard reach it through `full_problem`."""
    root, _, _ = filed
    monkeypatch.setattr(conductor, "size_ask_problem", lambda *a: None)
    monkeypatch.setattr(conductor, "closing_problem", lambda *a: None)
    from test_steward_owner_question import packed  # brief #2097: an owner ask's packet

    assert conductor.full_problem(REPO, 16, packed(ASK_254), root) == FILED_REFUSED


def test_req066_2002_in_team_mode_only_the_approvers_own_answer_counts(filed):
    """REQ-066: answer 9 and fix list 7202066567 item 3: in team mode the spec approver's own
    `Maintainer answer:` with the digest refuses the ask; a relayed one never does."""
    root, state, _ = filed
    (root / "agk.toml").write_text('review_mode = "team"\n', encoding="utf-8")
    state["comments"] = [filing_approval(form="own")]
    assert conductor.filed_problem(REPO, 16, ASK_254, root) == FILED_REFUSED


# --- sweep: the PROBLEM lines of the open problem issues (brief #2418 answer 2) -----------------

PROBLEM_BODY = "Problem: Orders at example.com are lost when payment times out."
ENTRY_WAIT = "a problem issue that passes check-issue"


def problem(n: int = 12, body: str = PROBLEM_BODY) -> dict:
    return {
        "number": n, "labels": [{"name": "agk-problem"}], "title": "Orders are lost",
        "body": body, "user": {"login": "owner"}, "comments": 0,
    }  # fmt: skip


def problem_sweep(proj, stub, comments, item: dict | None = None) -> list[str]:
    stub.serve(f"repos/{REPO}/issues", [item or problem()])
    stub.serve(f"repos/{REPO}/issues/12/comments", comments)
    return [x for x in sweep(proj, stub) if "problem" in x.lower() or x.startswith("PROBLEM")]


def test_2418_sweep_prints_phase_1_and_needs_you_for_an_entry_that_fails(proj, stub):
    """REQ-055 AC7: brief #2418 answers 2 and 7 (phase 1 names the rule, never the words)."""
    lines = problem_sweep(proj, stub, [], problem(body="no problem line here"))
    assert lines == [
        f"PROBLEM #12: phase 1 the entry; waits for {ENTRY_WAIT}",
        f"NEEDS-YOU: problem #12 {ENTRY_WAIT}",
    ]


def test_2418_sweep_names_a_round_that_waits_for_the_person(proj, stub):
    """REQ-055 AC7: brief #2418 answers 2 and 5 (auto-pilot on: the round, and the person)."""
    proj.write("agk.toml", '[flow]\nconductor_poll_seconds = 1\nassign = "conductor"\n')
    said = [
        comment(1, "owner", "Auto-pilot: on", ago(30)),
        comment(2, "boss", "Discovery: round 1\n- users: who buys?", ago(20)),
    ]
    assert problem_sweep(proj, stub, said) == [
        "PROBLEM #12 orders-are-lost: phase 2 discovery; auto-pilot on; waits for the person's"
        " answer to round 1",
        "NEEDS-YOU: problem #12 the person's answer to round 1",
    ]


def test_2418_sweep_without_auto_pilot_prints_the_plain_phase_and_needs_nobody(proj, stub):
    """REQ-055 AC7: brief #2418 answer 5 (any other `assign`: the plain phase, no drive)."""
    said = [comment(1, "owner", "Auto-pilot: on", ago(30))]
    assert problem_sweep(proj, stub, said) == [
        "PROBLEM #12 orders-are-lost: phase 2 discovery;"
        " waits for docs/discovery/orders-are-lost.md"
    ]


def test_2418_sweep_names_a_design_that_waits_for_the_go(proj, stub):
    """REQ-055 AC7: brief #2418 answer 2 (phase 5: the go is the person's)."""
    from test_front_door_design import DEMO, demo, discovery, record
    from test_front_door_design import design as architecture

    root = proj.root
    discovery(root, "no")
    record(root, accessed=datetime.now().strftime("%Y-%m-%d"))
    architecture(root, f"Demo: {DEMO}")
    demo(root)
    assert problem_sweep(proj, stub, []) == [
        "PROBLEM #12 orders-are-lost: phase 5 the go; waits for the go",
        "NEEDS-YOU: problem #12 the go",
    ]


def test_2418_sweep_prints_unknown_on_a_failed_read_and_every_other_line(proj, stub):
    """REQ-055 AC7: brief #2418 answer 2 (a read that fails is `unknown`, never quiet)."""
    stub.serve(f"repos/{REPO}/issues", [problem()])
    stub.serve(f"repos/{REPO}/issues/12/comments", "FAIL")
    lines = sweep(proj, stub)
    assert "PROBLEM #12 unknown (cannot be read)" in lines
    assert lines[0] == "no open pull request"


def test_2418_sweep_prints_no_problem_line_in_personal_mode_or_for_a_closed_issue(proj, stub):
    """REQ-055 AC7: brief #2418 answers 5 and 7 (rule 13: the vision door only; closed: none)."""
    proj.write("agk.toml", '[flow]\nconductor_poll_seconds = 1\n\n[personal]\nforge = "files"\n')
    assert problem_sweep(proj, stub, []) == []
    proj.write("agk.toml", "[flow]\nconductor_poll_seconds = 1\n")
    stub.serve(f"repos/{REPO}/issues", [])
    assert [x for x in sweep(proj, stub) if x.startswith("PROBLEM")] == []


def test_2418_a_problem_that_is_also_a_brief_gets_its_line_and_no_builder_offer(proj, stub):
    """REQ-055 AC7: brief #2418 answer 7 (both labels: a PROBLEM line from its body)."""
    item = problem()
    item["labels"].append({"name": "agk-brief"})
    lines = problem_sweep(proj, stub, [], item)
    assert lines[0].startswith("PROBLEM #12 orders-are-lost: phase 2 discovery")


# --- brief #2428 (ADR-0999, SPEC-0010 rule 28): statuses follow their proof on a schedule ---------

import inspect  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
from datetime import UTC  # noqa: E402

PROOF_AREA = (
    '[proof.t]\ndirs = ["tests"]\npatterns = ["test_*.py"]\ncommand = "python3 run.py {files}"\n'
)
NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)


def status_repo(repo, flow: str = "", extra: str = "") -> str:
    """A repository on its default-branch tip with a `[proof]` table; the tip's sha."""
    toml = f'default_branch = "main"\n{extra}[flow]\n{flow}\n{PROOF_AREA}'
    repo.commit({"agk.toml": toml, "notes.txt": "one\n"})
    tip = repo.git("rev-parse", "HEAD").strip()
    repo.git("update-ref", "refs/remotes/origin/main", tip)
    return tip


def save_status(repo, head: str, hours_ago: float = 1, **outcomes) -> None:
    base = repo.root / repo.git("rev-parse", "--git-dir").strip() / "agk"
    base.mkdir(parents=True, exist_ok=True)
    data = {"time": (NOW - timedelta(hours=hours_ago)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "head": head, "to-done": [], "proof-fails": [], "unknown": [], "no-proof": [],
            "failing": {}}  # fmt: skip
    data.update({k.replace("_", "-"): v for k, v in outcomes.items()})
    (base / "req-status.json").write_text(json.dumps(data), encoding="utf-8")


def status_pass(repo, state: dict, swept: str = "", capsys=None) -> tuple[list, str]:
    started: list = []

    def start(root):
        started.append(root)
        return os.getpid()  # alive while the test runs

    conductor.pass_status(repo.root, state, swept, NOW, start)
    out = capsys.readouterr().out if capsys else ""
    return started, out


def test_2428_the_pass_starts_one_status_run_per_new_tip(repo, capsys):
    """REQ-003 AC4: brief #2428 answer 2: started once, detached, never waited on."""
    tip = status_repo(repo)
    state: dict = {}
    started, out = status_pass(repo, state, capsys=capsys)
    assert len(started) == 1
    assert out == f"watchdog: status: started on {tip[:7]}\n"
    assert state["status_run"]["tip"] == tip
    started, out = status_pass(repo, state, capsys=capsys)  # the run still lives
    assert started == [] and out == "watchdog: status: a status run still lives\n"
    save_status(repo, tip, hours_ago=30)
    state.pop("status_run")
    started, out = status_pass(repo, state, capsys=capsys)  # already run on this tip
    assert started == [] and out == f"watchdog: status: already run on {tip[:7]}\n"


@pytest.mark.parametrize(
    "case, want",
    [
        ("off", "off (setting: flow.status_hours)"),
        ("paused", "agk paused"),
        ("red", "the default branch is red"),
        ("dirty", "the main folder is not on the default branch tip"),
        ("behind", "the main folder is not on the default branch tip"),
        ("recent", "the last run is newer than status_hours"),
        ("personal", "personal mode"),
        ("noproof", "no [proof] table"),
    ],
)
def test_2428_the_pass_starts_nothing_and_says_why(repo, capsys, case, want):
    """REQ-003 AC4: brief #2428 answers 2, 7 and 9: off, paused, red, a dirty or moved main folder,
    within `status_hours`, personal mode and no `[proof]` table each start nothing."""
    flow = "status_hours = 0\n" if case == "off" else ""
    extra = {"paused": "paused = true\n", "personal": '[personal]\nforge = "files"\n'}.get(case, "")
    tip = status_repo(repo, flow, extra if case != "personal" else "")
    if case == "personal":
        (repo.root / "agk.toml").write_text(
            (repo.root / "agk.toml").read_text() + extra, encoding="utf-8"
        )
        repo.git("commit", "-qam", "personal")
        repo.git("update-ref", "refs/remotes/origin/main", repo.git("rev-parse", "HEAD").strip())
    if case == "noproof":
        repo.commit({"agk.toml": 'default_branch = "main"\n'})
        repo.git("update-ref", "refs/remotes/origin/main", repo.git("rev-parse", "HEAD").strip())
    if case == "dirty":
        (repo.root / "notes.txt").write_text("changed\n", encoding="utf-8")
    if case == "behind":
        repo.commit({"notes.txt": "two\n"})
        repo.git("update-ref", "refs/remotes/origin/main", tip)
        repo.git("checkout", "-q", "--detach", "HEAD")
    if case == "recent":
        save_status(repo, "f" * 40, hours_ago=2)
    swept = "red-branch issue: #50\n" if case == "red" else ""
    started, out = status_pass(repo, {}, swept, capsys)
    assert started == []
    assert out == f"watchdog: status: {want}\n"


def test_2428_the_pass_prints_a_refused_setting_and_starts_nothing(repo, capsys):
    """REQ-003 AC4: brief #2428 answer 7: the refusal names the setting, never the value."""
    status_repo(repo, "status_hours = -3\n")
    started, out = status_pass(repo, {}, "", capsys)
    assert started == []
    assert out == (
        "watchdog: status: [flow] status_hours must be a whole number from 0 to 720 "
        "(setting: flow.status_hours)\n"
    )


def test_2428_the_sweep_prints_status_due_and_needs_you_from_the_saved_run(repo):
    """REQ-003 AC4: brief #2428 answer 3: read from the saved file, no test run, no call."""
    tip = status_repo(repo)
    save_status(
        repo, tip, to_done=["REQ-010", "REQ-011"], proof_fails=["REQ-020"],
        failing={"REQ-020": ["tests/test_a.py", "tests/test_b.py"]},
    )  # fmt: skip
    lines = conductor.status_lines(repo.root, [], NOW)
    assert lines == [
        f"STATUS-DUE: REQ-010 REQ-011 planned -> done on {tip[:7]}; run: python3 "
        "scripts/agk/req_status.py apply --req REQ-010 --req REQ-011 in one status-only pull "
        "request",
        "NEEDS-YOU: REQ-020 done but proof fails (tests/test_a.py, tests/test_b.py)",
    ]
    open_status = [{"number": 3, "title": "Requirement status: REQ-010 follow their proof"}]
    assert conductor.status_lines(repo.root, open_status, NOW) == lines[1:]


def test_2428_the_sweep_asks_for_a_check_when_no_run_is_newer_than_the_setting(repo):
    """REQ-003 AC4: brief #2428 answer 3 and 9: `STATUS-CHECK due` for a cloud conductor; a save
    on an older tip within the setting shows nothing until a run on the current tip."""
    tip = status_repo(repo)
    want = ["STATUS-CHECK due; run: python3 scripts/agk/req_status.py report --save"]
    assert conductor.status_lines(repo.root, [], NOW) == want
    save_status(repo, "f" * 40, hours_ago=30, to_done=["REQ-010"])
    assert conductor.status_lines(repo.root, [], NOW) == want
    save_status(repo, "f" * 40, hours_ago=2, to_done=["REQ-010"])
    assert conductor.status_lines(repo.root, [], NOW) == []
    save_status(repo, tip, hours_ago=200)  # on the tip: nothing due, nothing to check
    assert conductor.status_lines(repo.root, [], NOW) == []


@pytest.mark.parametrize(
    "flow, extra, want",
    [
        ("status_hours = 0\n", "", []),
        ("", "paused = true\n", []),
        ("status_hours = 721\n", "", [
            "[flow] status_hours must be a whole number from 0 to 720 (setting: flow.status_hours)"
        ]),
    ],
)  # fmt: skip
def test_2428_the_sweep_prints_no_status_line_when_off_or_paused(repo, flow, extra, want):
    """REQ-003 AC4: brief #2428 answer 7: 0 off and paused print nothing; a refused value prints
    its one line."""
    tip = status_repo(repo, flow, extra)
    save_status(repo, tip, to_done=["REQ-010"])
    assert conductor.status_lines(repo.root, [], NOW) == want


def test_2428_the_quiet_pass_wakes_for_a_status_run_due(repo):
    """REQ-003 AC4: brief #2428 answer 2: a new tip with no fresh save is a change of the pass."""
    tip = status_repo(repo)
    assert conductor.status_due(repo.root, {}, NOW) is True
    save_status(repo, tip)
    assert conductor.status_due(repo.root, {}, NOW) is False
    assert "status_due(root" in inspect.getsource(conductor.watchdog_pass)


def test_2428_the_pass_stays_quiet_on_a_tip_it_cannot_run_on(repo, capsys):
    """REQ-003 AC4: fix list on 1d754c2 item 1: a main folder off the tip or dirty, and a tip the
    pass already tried (a run that ended before its save), keep the pass quiet, and `pass_status`
    starts nothing there."""
    tip = status_repo(repo)
    (repo.root / "notes.txt").write_text("changed\n", encoding="utf-8")
    assert conductor.status_due(repo.root, {}, NOW) is False
    repo.git("checkout", "-q", "--", "notes.txt")
    repo.commit({"notes.txt": "two\n"})  # a checkout kept on a feature branch
    assert conductor.status_due(repo.root, {}, NOW) is False
    repo.git("checkout", "-q", tip)
    tried = {"status_run": {"pid": 0, "tip": tip}}  # pid 0: the run has ended, no save
    assert conductor.status_due(repo.root, tried, NOW) is False
    started, out = status_pass(repo, tried, "", capsys)
    assert started == [] and out == f"watchdog: status: already started on {tip[:7]}\n"
    assert conductor.status_due(repo.root, {"status_run": {"pid": 0, "tip": "f" * 40}}, NOW)
