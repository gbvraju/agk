"""conductor.py sweep: the default branch line reads its required checks (brief #736).

REQ-037. The sweep's line `<branch>: <state> at <sha7>` reads the newest run of each check named
in `required_checks` on the default branch's head, never the newest run of any workflow: a
skipped `agk-route` run over a failed `governance` run prints `failure`, all passed prints
`success`, one still running prints `pending` and none reported prints `no run`. A `gh` stub
serves saved copies of the GitHub responses; no network, GET only, nothing written.

REQ-057 (brief #2630, ADR-1071): a brief whose newest `Question:` names a refused command and
whose newest answer says it needs a person prints `NEEDS-YOU: brief #<n> <command>` until a later
`Report:` or push, and the builder's prompt names only command forms its permissions allow."""

from __future__ import annotations

import json
import re
from datetime import timedelta
from pathlib import Path

from test_conductor_commands import proj, run, stub  # noqa: F401 - fixtures
from test_session import REPO, comment, iso

ROOT = Path(__file__).resolve().parents[2]

HEAD = "c" * 40
LINE = f"main: {{}} at {HEAD[:7]}"


def check(cid: int, name: str, status: str, conclusion: str | None) -> dict:
    return {"id": cid, "name": name, "status": status, "conclusion": conclusion}


def serve_head(stub, checks: list, statuses: list | None = None) -> None:  # noqa: F811
    stub.serve(f"repos/{REPO}/branches/main", {"name": "main", "commit": {"sha": HEAD}})
    stub.serve(
        f"repos/{REPO}/commits/{HEAD}/check-runs",
        {"total_count": len(checks), "check_runs": checks},
    )
    stub.serve(f"repos/{REPO}/commits/{HEAD}/status", {"state": "", "statuses": statuses or []})
    # the read the sweep made before the fix: its newest run is a skipped router run
    stub.serve(
        f"repos/{REPO}/actions/runs",
        {"workflow_runs": [{"name": "agk-route", "head_sha": HEAD, "status": "completed",
                            "conclusion": "skipped"}]},
    )  # fmt: skip


def branch_line(proj, stub) -> str:  # noqa: F811
    out = run(proj, stub, "sweep")
    assert out.returncode == 0, out.stdout + out.stderr
    assert all(c[0] == "GET" for c in stub.calls())
    return [x for x in out.stdout.splitlines() if x.startswith("main:")][0]


def test_a_skipped_router_run_over_a_failed_governance_run_is_failure(proj, stub):  # noqa: F811
    serve_head(
        stub,
        [
            check(9, "agk-route", "completed", "skipped"),
            check(5, "governance", "completed", "failure"),
        ],
    )
    assert branch_line(proj, stub) == LINE.format("failure")


def test_all_required_passed_is_success(proj, stub):  # noqa: F811
    serve_head(
        stub,
        [check(3, "proof", "completed", "success"), check(4, "governance", "completed", "success"),
         check(9, "agk-route", "completed", "skipped")],
    )  # fmt: skip
    assert branch_line(proj, stub) == LINE.format("success")


def test_one_required_still_running_is_pending(proj, stub):  # noqa: F811
    serve_head(
        stub,
        [check(3, "proof", "completed", "success"), check(4, "governance", "in_progress", None)],
    )
    assert branch_line(proj, stub) == LINE.format("pending")


def test_none_reported_is_no_run(proj, stub):  # noqa: F811
    serve_head(stub, [check(9, "agk-route", "completed", "success")])
    assert branch_line(proj, stub) == LINE.format("no run")


def test_a_failed_required_status_is_failure(proj, stub):  # noqa: F811
    serve_head(stub, [], [{"id": 1, "context": "governance", "state": "failure"}])
    assert branch_line(proj, stub) == LINE.format("failure")


def test_a_newer_rerun_that_passed_replaces_an_older_failure(proj, stub):  # noqa: F811
    serve_head(
        stub,
        [
            check(4, "governance", "completed", "failure"),
            check(8, "governance", "completed", "success"),
        ],
    )
    assert branch_line(proj, stub) == LINE.format("success")


def test_the_checks_that_cannot_be_read_fail_the_sweep(proj, stub):  # noqa: F811
    serve_head(stub, [])
    stub.serve(f"repos/{REPO}/commits/{HEAD}/check-runs", "FAIL")
    out = run(proj, stub, "sweep")
    assert out.returncode == 1
    assert "cannot be read" in out.stderr


# --- a builder waiting on a person after a refused command (brief #2630, REQ-057) -------------

REFUSED = "git push -u origin claude/brief-2615"
ASK = (
    "Question: Q-2615-2 for the maintainers: the push was refused; may a person push it?\n\n"
    f"The refused command, run alone: `{REFUSED}`. The guard answered `This command requires "
    "approval`."
)
PERSON = "Answer: Q-2615-2: this needs a person. The conductor cannot push."
SETTLED = "Answer: Q-2615-2: the rules settle it: push with the allowed form."
WAIT_LINE = f"NEEDS-YOU: brief #2615 {REFUSED}"


def ago(minutes: int) -> str:
    return iso(timedelta(minutes=-minutes))


def waiting_brief(stub, comments: list, number: int = 2615) -> None:  # noqa: F811
    stub.serve(
        f"repos/{REPO}/issues",
        [{"number": number, "labels": [{"name": "agk-brief"}], "title": "a brief"}],
    )
    stub.serve(f"repos/{REPO}/issues/{number}/comments", comments)
    stub.serve(f"repos/{REPO}/git/matching-refs/heads/claude/brief-{number}", [])


def needs(proj, stub) -> list[str]:  # noqa: F811
    serve_head(stub, [check(4, "governance", "completed", "success")])
    out = run(proj, stub, "sweep")
    assert out.returncode == 0, out.stdout + out.stderr
    assert all(c[0] == "GET" for c in stub.calls())
    return [x for x in out.stdout.splitlines() if x.startswith("NEEDS-YOU: brief #")]


def test_a_refused_command_answered_needs_a_person_is_one_line(proj, stub):  # noqa: F811
    waiting_brief(stub, [comment(1, "builder", ASK, ago(60)), comment(2, "boss", PERSON, ago(50))])
    assert needs(proj, stub) == [WAIT_LINE]


def test_a_later_report_removes_the_line(proj, stub):  # noqa: F811
    later = comment(3, "builder", "Report: 5a59eda ready for review", ago(5))
    waiting_brief(
        stub, [comment(1, "builder", ASK, ago(60)), comment(2, "boss", PERSON, ago(50)), later]
    )
    assert needs(proj, stub) == []


def test_an_answer_that_settles_it_adds_no_line(proj, stub):  # noqa: F811
    waiting_brief(stub, [comment(1, "builder", ASK, ago(60)), comment(2, "boss", SETTLED, ago(50))])
    assert needs(proj, stub) == []


def test_an_unanswered_question_or_one_with_no_command_adds_no_line(proj, stub):  # noqa: F811
    plain = "Question: Q-2615-3 for the maintainers: which spec?"
    waiting_brief(
        stub,
        [comment(1, "builder", ASK, ago(60)), comment(2, "boss", PERSON, ago(50)),
         comment(3, "builder", plain, ago(40)), comment(4, "boss", PERSON, ago(30))],
    )  # fmt: skip
    assert needs(proj, stub) == []
    waiting_brief(stub, [comment(1, "builder", ASK, ago(60))])
    assert needs(proj, stub) == []


def test_a_long_command_is_cut_at_a_word(proj, stub):  # noqa: F811
    long = "git push origin " + " ".join(f"word{i:03d}" for i in range(30))
    ask = ASK.replace(REFUSED, long)
    waiting_brief(stub, [comment(1, "builder", ask, ago(60)), comment(2, "boss", PERSON, ago(50))])
    [line] = needs(proj, stub)
    shown = line.removeprefix("NEEDS-YOU: brief #2615 ")
    assert len(shown) <= 120 and shown.endswith("...")
    assert long.startswith(shown.removesuffix("...")) and long[len(shown) - 3] == " "


def test_a_question_on_the_pull_request_names_its_brief(proj, stub):  # noqa: F811
    waiting_brief(stub, [], number=2615)
    body = "Brief: #2615\n"
    pull = {"number": 77, "draft": True, "user": {"login": "builder"}, "body": body,
            "head": {"sha": HEAD, "ref": "claude/brief-2615"}, "created_at": ago(120),
            "labels": [], "title": "t"}  # fmt: skip
    stub.serve(f"repos/{REPO}/pulls", [pull])
    stub.serve(f"repos/{REPO}/pulls/77", pull)
    stub.serve(
        f"repos/{REPO}/issues/77/comments",
        [comment(1, "builder", ASK, ago(60)), comment(2, "boss", PERSON, ago(50))],
    )
    stub.serve(
        f"repos/{REPO}/pulls/77/commits",
        [{"sha": HEAD, "commit": {"committer": {"date": ago(90)}}}],
    )
    assert WAIT_LINE in needs(proj, stub)


def test_personal_mode_prints_none(proj, stub):  # noqa: F811
    proj.write("agk.toml", '[caps]\nenabled = false\n\n[personal]\nforge = "files"\n')
    waiting_brief(stub, [comment(1, "builder", ASK, ago(60)), comment(2, "boss", PERSON, ago(50))])
    out = run(proj, stub, "sweep")
    assert "NEEDS-YOU: brief #" not in out.stdout


# --- the builder's prompt names only the command forms its permissions allow (brief #2630) -----

PROMPT = ROOT / "kit" / "templates" / "runtime" / "builder.txt"
SETTINGS = ROOT / ".claude" / "settings.json"
PLACEHOLDER = re.compile(r"<[^<>]+>")


def allowed(command: str, rules: list[str]) -> bool:
    """Whether a `Bash(...)` allow rule matches the command: `*` any text, a final `:*` a prefix."""
    for rule in rules:
        if not (rule.startswith("Bash(") and rule.endswith(")")):
            continue
        pattern = rule[5:-1]
        pattern = pattern[:-2] + "*" if pattern.endswith(":*") else pattern
        if re.fullmatch(".*".join(map(re.escape, pattern.split("*"))), command):
            return True
    return False


def prompt_forms() -> list[str]:
    """Each command the prompt tells a builder to run that a job's permissions decide: every
    backticked `git ...` and `python3 <kit>/...` span, placeholders filled with plain words."""
    found = []
    for span in re.findall(r"`([^`\n]+)`", PROMPT.read_text(encoding="utf-8")):
        if span.startswith(("git ", "python3 <kit>/")):
            span = span.replace("<kit>", "scripts/agk")
            found.append(PLACEHOLDER.sub("x", span))
    return found


def test_the_prompt_names_both_push_forms():
    forms = prompt_forms()
    assert "git push -u origin HEAD" in forms
    assert "git push origin claude/brief-x" in forms


def test_every_command_form_of_the_prompt_is_allowed():
    rules = json.loads(SETTINGS.read_text(encoding="utf-8"))["permissions"]["allow"]
    refused = [f for f in prompt_forms() if not allowed(f, rules)]
    assert refused == [], f"the builder prompt names forms its permissions refuse: {refused}"
    assert not allowed(REFUSED, rules)  # the form brief #2615 was refused for stays refused
