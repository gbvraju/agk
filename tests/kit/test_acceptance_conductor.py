"""The conductor closes the acceptance loop (brief #2430; SPEC-0051 rule 8, build (e); REQ-058 AC4).

`check_acceptance.py goals` prints one `Goal: <slug> G-<n>` line per `not met` goal of an accepted
record and `due` one `Accept: <slug>` line per discovery document with goals and no record; with
`--issues FILE` neither prints a line that an open issue already carries, and the conductor's role
file tells it to file one brief per printed line. Invented data only (example.com), fixtures in
`tmp_path`, no network.
"""

from __future__ import annotations

import json
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_check_acceptance import (  # noqa: E402
    ANSWER,
    HIDDEN,
    Q1,
    Q2,
    SLUG,
    digest_of,
    discovery,
    record,
    run,
    write,
)

G1, G2 = f"Goal: {SLUG} G-1", f"Goal: {SLUG} G-2"
ACCEPT = f"Accept: {SLUG}"
BOTH_UNMET = [f'- G-1: "{Q1}" -> not met', f'- G-2: "{Q2}" -> not met']


@pytest.fixture
def project(tmp_path: Path) -> Path:
    write(tmp_path, "def test_signup():\n    assert True\n", "tests/test_example.py")
    return tmp_path


def issues(root: Path, *bodies: str | None, **more: object) -> str:
    """A saved list of open issues, one per body."""
    path = root / "issues.json"
    rows = [{"number": n, "state": "open", "body": b, **more} for n, b in enumerate(bodies, 1)]
    path.write_text(json.dumps(rows), encoding="utf-8")
    return str(path)


def printed(root: Path, *args: str) -> list[str]:
    done = run(root, *args)
    assert done.returncode == 0, done.stdout + done.stderr
    for word in HIDDEN:  # never a quote of the answer
        assert word not in done.stdout + done.stderr
    return done.stdout.splitlines()


def tree(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_req058_ac4_goals_prints_the_unmet_goals_of_an_accepted_record_only(project: Path):
    """REQ-058 AC4: answer 1, the `not met` ids in goal order, no quote, nothing written."""
    digest = discovery(project, ANSWER)
    write(project, record(digest, status="accepted"))
    before = tree(project)
    assert printed(project, "goals") == [G2]
    assert tree(project) == before
    write(project, record(digest, BOTH_UNMET, status="accepted"))
    assert printed(project, "goals") == [G1, G2]
    assert printed(project, "goals", "--issues", issues(project)) == [G1, G2]  # no open brief


@pytest.mark.parametrize("case", ["proposed", "stale", "all-met", "no-record"])
def test_req058_ac4_goals_prints_nothing_for_any_other_state(project: Path, case: str):
    """REQ-058 AC4: answers 1 and 6, a proposed or stale record, one with every goal met and a
    project with no record name no goal."""
    digest = discovery(project, ANSWER)
    met = [f'- G-1: "{Q1}, and {Q2}" -> test tests/test_example.py::test_signup']
    text = {
        "proposed": record(digest),
        "stale": record(digest_of("an earlier invented answer"), status="accepted"),
        "all-met": record(digest, met, status="accepted"),
    }.get(case)
    if text is not None:
        write(project, text)
    assert printed(project, "goals") == []


def test_req058_ac4_goals_leaves_out_a_goal_an_open_brief_carries(project: Path):
    """REQ-058 AC4: answer 1, SPEC-0051's dry run: an open brief with `Goal: example-signup G-2`
    on a line of its own gives no second brief for it, with CRLF line ends too."""
    write(project, record(discovery(project, ANSWER), BOTH_UNMET, status="accepted"))
    carried = issues(project, None, f"An invented brief.\r\n{G2}\r\nSize: S")
    assert printed(project, "goals", "--issues", carried) == [G1]


@pytest.mark.parametrize("body", [f"It follows `{G2}`.", f"{G2}0", f"> {G2}", ""])
def test_req058_ac4_a_line_named_inside_other_words_is_no_match(project: Path, body: str):
    """REQ-058 AC4: answer 6, a quoted, longer or in-sentence mention is not the brief's line."""
    write(project, record(discovery(project, ANSWER), status="accepted"))
    assert printed(project, "goals", "--issues", issues(project, body)) == [G2]


def test_req058_ac4_a_closed_brief_does_not_hold_its_goal(project: Path):
    """REQ-058 AC4: answer 6, a goal whose brief closed without a fix is named again."""
    write(project, record(discovery(project, ANSWER), status="accepted"))
    assert printed(project, "goals", "--issues", issues(project, G2, state="closed")) == [G2]


def test_req058_ac4_due_lists_a_discovery_document_with_no_record(project: Path):
    """REQ-058 AC4: answer 2, `due` names the document until a record exists or an open brief
    carries its line, and writes nothing."""
    digest = discovery(project, ANSWER)
    before = tree(project)
    assert printed(project, "due") == [ACCEPT]
    assert tree(project) == before
    assert printed(project, "due", "--issues", issues(project, f"Words.\n{ACCEPT}\n")) == []
    assert printed(project, "due", "--issues", issues(project, G2)) == [ACCEPT]
    write(project, record(digest))
    assert printed(project, "due") == []


@pytest.mark.parametrize("answer", [None, "not known yet"])
def test_req058_ac4_due_skips_a_document_with_no_goals(project: Path, answer: str | None):
    """REQ-058 AC4: answer 6, an `open` or `not known yet` success answer is not due."""
    discovery(project, answer)
    assert printed(project, "due") == []


def test_req058_ac4_a_project_with_nothing_prints_nothing(tmp_path: Path):
    """REQ-058 AC4: answer 5, no discovery document and no record, as in the kit itself."""
    assert printed(tmp_path, "goals") == [] and printed(tmp_path, "due") == []


@pytest.mark.parametrize("command", ["goals", "due"])
@pytest.mark.parametrize("text", [None, "", "{", '{"message": "Not Found"}', '["x"]'])
def test_req058_ac4_an_unread_issue_list_is_refused(project: Path, command: str, text: str | None):
    """REQ-058 AC4: a failed GET must not read as `no open brief`, which would file each brief a
    second time; the refusal names the option and never the path."""
    write(project, record(discovery(project, ANSWER), status="accepted"))
    path = project / "quokka-issues.json"
    if text is not None:
        path.write_text(text, encoding="utf-8")
    done = run(project, command, "--issues", str(path))
    said = done.stdout + done.stderr
    assert done.returncode == 1, said
    assert "(option: --issues)" in said and "quokka" not in said
    assert "Goal:" not in said and "Accept:" not in said


@pytest.mark.parametrize(
    "args",
    [["goals", "--comments", "x.json"], ["due", "--queue"], ["goals", "--issues"], ["goals", "x"]],
)
def test_req058_ac4_the_two_commands_take_their_options_only(tmp_path: Path, args: list[str]):
    """REQ-058 AC4: answers 1 and 2, `goals|due [--issues FILE] [--root DIR]`."""
    done = run(tmp_path, *args)
    assert done.returncode == 2 and done.stderr.startswith("usage: check_acceptance.py")


def test_req058_ac4_the_check_and_status_take_no_issue_list(tmp_path: Path):
    """REQ-058 AC4: `--issues` belongs to `goals` and `due` alone."""
    given = issues(tmp_path)
    assert run(tmp_path, "--issues", given).returncode == 2
    assert run(tmp_path, "status", "--issues", given).returncode == 2


def test_req058_ac4_the_conductor_files_the_briefs_and_never_marks_a_goal_met():
    """REQ-058 AC4: answers 3 and 7, the rule's sentence is in the role file. The brief for an
    `Accept:` line holds that line, or `due --issues` names it again on each pass; the GET asks
    for 100 issues, because a brief missing from the list is filed a second time."""
    text = (ROOT / ".claude" / "agents" / "conductor.md").read_text(encoding="utf-8")
    rule = next(ln for ln in text.splitlines() if "Acceptance (SPEC-0051 rule 8):" in ln)
    for part in (
        "with one GET (`per_page=100`)",
        '`check_acceptance.py due --issues "FILE"`',
        '`goals --issues "FILE"`',
        "whose plan's milestones hold no open brief",
        "file one brief holding that line that runs the `accept` skill",
        "holding that line and the goal's quote as data",
        "the one brief creation",
        "never mark a goal met or close its brief",
    ):
        assert part in rule, part


def test_req058_ac4_a_change_of_the_script_or_the_role_file_runs_this_test():
    """REQ-058 AC4: answer 8, the testing map names this file for both."""
    folder = ROOT / "tests" / "kit" / "testing-map"
    rows = tomllib.loads((folder / "brief-2430.toml").read_text(encoding="utf-8"))["map"]
    named = {r["code"] for r in rows if "tests/kit/test_acceptance_conductor.py" in r["tests"]}
    assert named == {"scripts/agk/check_acceptance.py", ".claude/agents/conductor.md"}
