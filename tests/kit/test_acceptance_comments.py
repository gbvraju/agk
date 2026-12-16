# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""An accepted acceptance record passes in CI, the merge queue, the default branch and a local push
(brief #2426, ADR-1004; SPEC-0051 rule 6 as amendment 312 says it, rule 12 build (c); REQ-058 AC3).

`check_acceptance.py` needs the owner's yes only for an `accepted` record that is new or changed
against the merge base; it reads the comments from `--comments FILE`, else from the file that
`AGK_PR_COMMENTS` names; `--queue` checks every rule but the yes; the governance step passes the
comments by event; `prepush.py --pr-comments FILE` sets the variable for its governance run.
Invented data only (example.com); no network.
"""

from __future__ import annotations

import json
import os
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import prepush  # noqa: E402
from test_check_acceptance import (  # noqa: E402
    ANSWER,
    DEFINED,
    REL,
    SCRIPT,
    comment,
    commit,
    discovery,
    git,
    people,
    record,
    refused,
    saved,
    write,
    yes,
)

VARIABLE = "AGK_PR_COMMENTS"
# The environment a CI job or a person's shell may carry; each test sets only what it means to.
SCRUBBED = ("AGK_BASE", "GITHUB_BASE_REF", "CI", VARIABLE)
WORKFLOW = ROOT / ".github" / "workflows" / "governance.yml"
PROPOSAL = ROOT / ".agk" / "workflow-proposals" / "governance.yml"
OK = "ok acceptance (1 records)\n"


def check(root: Path, *args: str, comments: str | None = None) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k not in SCRUBBED}
    if comments is not None:
        env[VARIABLE] = comments
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(SCRIPT), *args, "--root", str(root)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        env=env,
    )


def accepted_on_main(root: Path) -> str:
    """The default branch after an accepted record merged: proposed (the yes's head), then the
    status-only commit, both on `main`. Returns the head the yes named."""
    people(root)
    text = record(discovery(root, ANSWER))
    write(root, "def test_signup():\n    assert True\n", "tests/test_example.py")
    write(root, text)
    git(root, "init", "-q", "-b", "main")
    head = commit(root)
    write(root, text.replace("- Status: proposed", "- Status: accepted"))
    commit(root)
    return head


def branch_off(root: Path) -> None:
    git(root, "checkout", "-q", "-b", "claude/brief-9000")


def change_evidence(root: Path) -> None:
    path = root / REL
    write(root, "count: 3\n", "docs/runs/run-1.md")
    path.write_text(
        path.read_text(encoding="utf-8").replace(DEFINED, "run docs/runs/run-1.md"),
        encoding="utf-8",
    )
    commit(root)


# answer 1 and answer 9: the base


def test_an_accepted_record_passes_on_the_default_branch_with_no_comments(tmp_path: Path):
    """REQ-058 AC3: answer 9, the pass condition holds on the default branch after the merge."""
    accepted_on_main(tmp_path)
    result = check(tmp_path)
    assert (result.returncode, result.stdout) == (0, OK), result.stdout + result.stderr


def test_an_unchanged_accepted_record_passes_on_a_later_pull_request(tmp_path: Path):
    """REQ-058 AC3: answer 1, the same text at the merge base: its yes was read at acceptance."""
    accepted_on_main(tmp_path)
    branch_off(tmp_path)
    write(tmp_path, "an unrelated change\n", "docs/notes.md")
    commit(tmp_path)
    assert check(tmp_path).stdout == OK
    assert check(tmp_path, "--comments", saved(tmp_path)).stdout == OK


def test_a_changed_accepted_record_fails_without_a_new_yes_and_passes_with_one(tmp_path: Path):
    """REQ-058 AC3: answers 1 and 8, a record accepted at the base and edited needs a new yes."""
    accepted_on_main(tmp_path)
    branch_off(tmp_path)
    path = tmp_path / REL
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("- Status: accepted", "- Status: proposed"), encoding="utf-8")
    change_evidence(tmp_path)
    asked = git(tmp_path, "rev-parse", "HEAD")
    path.write_text(
        path.read_text(encoding="utf-8").replace("- Status: proposed", "- Status: accepted"),
        encoding="utf-8",
    )
    commit(tmp_path)
    refused(check(tmp_path), 6)
    refused(check(tmp_path, "--comments", saved(tmp_path)), 6)
    result = check(tmp_path, "--comments", saved(tmp_path, comment(yes(asked))))
    assert (result.returncode, result.stdout) == (0, OK), result.stdout


def test_a_new_accepted_record_needs_the_yes(tmp_path: Path):
    """REQ-058 AC3: answer 1, a record new against the base needs the yes as before."""
    write(tmp_path, "README\n", "README.md")
    git(tmp_path, "init", "-q", "-b", "main")
    commit(tmp_path)
    branch_off(tmp_path)
    people(tmp_path)
    text = record(discovery(tmp_path, ANSWER))
    write(tmp_path, "def test_signup():\n    assert True\n", "tests/test_example.py")
    write(tmp_path, text)
    head = commit(tmp_path)
    write(tmp_path, text.replace("- Status: proposed", "- Status: accepted"))
    commit(tmp_path)
    refused(check(tmp_path), 6)
    assert check(tmp_path, "--comments", saved(tmp_path, comment(yes(head)))).stdout == OK


def test_with_no_base_the_yes_is_still_needed(tmp_path: Path):
    """REQ-058 AC3: answer 1, no base resolves outside CI: fail closed, as today."""
    accepted_on_main(tmp_path)
    git(tmp_path, "branch", "-q", "-m", "main", "trunk")
    refused(check(tmp_path), 6)


# answer 2: the variable


def test_the_variable_names_the_comments_file(tmp_path: Path):
    """REQ-058 AC3: answer 2, AGK_PR_COMMENTS is read when --comments is not given."""
    accepted_on_main(tmp_path)
    branch_off(tmp_path)
    change_evidence(tmp_path)  # changed and still `accepted`: needs a yes no head can give
    refused(check(tmp_path, comments=saved(tmp_path)), 6)


def test_the_variable_feeds_a_yes(tmp_path: Path):
    """REQ-058 AC3: answer 2, a yes read from the variable's file passes a new record."""
    write(tmp_path, "README\n", "README.md")
    git(tmp_path, "init", "-q", "-b", "main")
    commit(tmp_path)
    branch_off(tmp_path)
    people(tmp_path)
    text = record(discovery(tmp_path, ANSWER))
    write(tmp_path, "def test_signup():\n    assert True\n", "tests/test_example.py")
    write(tmp_path, text)
    head = commit(tmp_path)
    write(tmp_path, text.replace("- Status: proposed", "- Status: accepted"))
    commit(tmp_path)
    good = saved(tmp_path, comment(yes(head)))
    assert check(tmp_path, comments=good).stdout == OK
    other = tmp_path / "other.json"
    other.write_text("[]", encoding="utf-8")
    refused(check(tmp_path, "--comments", str(other), comments=good), 6)  # the option wins


@pytest.mark.parametrize("case", ["missing", "folder", "not-json", "link"])
def test_a_bad_variable_file_is_refused_naming_the_setting(tmp_path: Path, case: str):
    """REQ-058 AC3: answer 2, prepush's rules: a regular file, not a link, holding JSON."""
    accepted_on_main(tmp_path)
    path = tmp_path / "pr.json"
    if case == "folder":
        path.mkdir()
    elif case == "not-json":
        path.write_text("Approve: acceptance example\n", encoding="utf-8")
    elif case == "link":
        path.symlink_to(saved(tmp_path))
    result = check(tmp_path, comments=str(path))
    assert result.returncode == 1, result.stdout + result.stderr
    assert result.stdout == (
        "FAIL acceptance: the comments file cannot be read (setting: AGK_PR_COMMENTS)\n"
    )
    assert str(tmp_path) not in result.stdout and "Traceback" not in result.stderr


def test_an_empty_variable_is_no_file(tmp_path: Path):
    """REQ-058 AC3: answer 2, `AGK_PR_COMMENTS=` reads as unset (make passes it through)."""
    accepted_on_main(tmp_path)
    assert check(tmp_path, comments="").stdout == OK


# answer 3: the queue


def test_the_queue_passes_a_newly_accepted_record(tmp_path: Path):
    """REQ-058 AC3: answer 3, the yes is the pull request's run's, never the queue's."""
    accepted_on_main(tmp_path)
    branch_off(tmp_path)
    change_evidence(tmp_path)
    refused(check(tmp_path), 6)
    result = check(tmp_path, "--queue")
    assert (result.returncode, result.stdout) == (0, OK), result.stdout


def test_the_queue_still_fails_a_stale_record(tmp_path: Path):
    """REQ-058 AC3: answer 3, every rule but the yes is still checked."""
    accepted_on_main(tmp_path)
    path = tmp_path / REL
    lines = path.read_text(encoding="utf-8").split("\n")
    at = next(i for i, ln in enumerate(lines) if ln.startswith("- Success digest: "))
    lines[at] = "- Success digest: " + "0" * 64
    path.write_text("\n".join(lines), encoding="utf-8")
    refused(check(tmp_path, "--queue"), 2)


def test_the_queue_is_a_usage_error_elsewhere():
    """REQ-058 AC3: answer 3, `--queue` belongs to the check alone, and reads no comments."""
    both = ["--queue", "--comments", "x.json"]
    for args in (["status", "--queue"], ["draft", "example-signup", "--queue"], both):
        result = subprocess.run(  # nosec B603 - fixed argument list, no shell
            [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, timeout=60
        )
        assert result.returncode == 2 and "usage:" in result.stderr


# answer 4: the workflow


def governance_text() -> str:
    return (PROPOSAL if PROPOSAL.is_file() else WORKFLOW).read_text(encoding="utf-8")


def test_the_step_passes_the_comments_by_event():
    """REQ-058 AC3: answer 4, pull_request the comments, merge_group --queue, else no option."""
    text = governance_text()
    step = text.split("      - name: check_acceptance\n", 1)[1].split("\n      - name:", 1)[0]
    assert "EVENT: ${{ github.event_name }}" in step
    assert (
        'if [ "$EVENT" = pull_request ]; then\n'
        "            python scripts/agk/check_acceptance.py"
        ' --comments "$RUNNER_TEMP/comments.json"\n'
        '          elif [ "$EVENT" = merge_group ]; then\n'
        "            python scripts/agk/check_acceptance.py --queue\n"
        "          else\n"
        "            python scripts/agk/check_acceptance.py\n"
        "          fi"
    ) in step
    assert "steps.paused.outputs.paused != 'true'" in step


def test_the_comments_are_saved_on_every_event_before_the_step():
    """REQ-058 AC3: answer 4, the file the step reads exists on every event (`[]` off a PR)."""
    text = governance_text()
    saving = text.index('--out "$RUNNER_TEMP/comments.json"')
    assert "echo '[]' > \"$RUNNER_TEMP/comments.json\"" in text
    assert saving < text.index("      - name: check_acceptance\n")


# answer 5: before a local push


def test_prepush_takes_the_option_and_names_it_in_its_usage():
    """REQ-058 AC3: answer 5, `--pr-comments FILE`."""
    assert prepush.parse_args(["--pr-comments", "x.json"])["pr_comments"] == "x.json"
    assert prepush.parse_args([])["pr_comments"] is None
    assert "[--pr-comments FILE]" in prepush.USAGE
    with pytest.raises(prepush.Usage):
        prepush.parse_args(["--pr-comments"])


def test_prepush_sets_the_variable_for_the_governance_run_only(tmp_path: Path, monkeypatch):
    """REQ-058 AC3: answer 5, the absolute path, in the governance step's environment."""
    seen: list[dict] = []
    monkeypatch.setattr(prepush.kit_root, "gate", lambda _root: ["governance-gate"])
    monkeypatch.setattr(
        prepush, "ran_step", lambda c, r, e=None: seen.append(e) or prepush.Step("ok", "")
    )
    monkeypatch.delenv(VARIABLE, raising=False)
    path = tmp_path / "pr.json"
    path.write_text("[]", encoding="utf-8")
    prepush.governance(tmp_path, "main", None, str(path))
    prepush.governance(tmp_path, "main", None)
    assert seen[0][VARIABLE] == str(path.resolve()) and Path(seen[0][VARIABLE]).is_absolute()
    assert VARIABLE not in seen[1]
    assert VARIABLE not in os.environ


@pytest.mark.parametrize("case", ["missing", "link", "object"])
def test_prepush_refuses_a_bad_file_naming_the_option(tmp_path: Path, case: str):
    """REQ-058 AC3: answer 5, a file `given_comments` refuses stops the run before any step."""
    work = tmp_path / "work"
    work.mkdir()
    write(work, "example\n", "README.md")
    git(work, "init", "-q", "-b", "main")
    commit(work)
    path = tmp_path / "pr.json"
    if case == "link":
        real = tmp_path / "real.json"
        real.write_text("[]", encoding="utf-8")
        path.symlink_to(real)
    elif case == "object":
        path.write_text(json.dumps({"id": 1}), encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k not in SCRUBBED}
    done = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(SCRIPTS / "prepush.py"), "--base", "main", "--pr-comments", str(path)],
        cwd=work,
        capture_output=True,
        text=True,
        timeout=120,
        env=env,
    )
    assert done.returncode == 2, done.stdout + done.stderr
    assert "prepush: the option is refused (option: --pr-comments)" in done.stdout
    assert "prepush: pr-body" not in done.stdout and str(tmp_path) not in done.stdout


def test_a_queued_run_keeps_the_option(tmp_path: Path, monkeypatch):
    """REQ-058 AC3: answer 5, the heavy queue runs the same governance."""
    seen: list = []
    monkeypatch.setattr(prepush.heavy_lock, "queue_self", lambda *a: seen.append(a[3]) or 0)
    path = tmp_path / "pr.json"
    path.write_text("[]", encoding="utf-8")
    options = prepush.parse_args(["--record", "--queue", "--pr-comments", str(path)])
    assert prepush.queued(options) == 0
    assert seen == [["--record", "auto", "--pr-comments", os.path.abspath(path)]]


def test_the_new_test_is_mapped():
    """REQ-058 AC3: answer 10, the testing map names this file for both scripts."""
    from impact import testing_table

    table = testing_table(ROOT) or {}
    for code in ("scripts/agk/check_acceptance.py", "scripts/agk/prepush.py"):
        tests = [t for e in table.get("map", []) if e["code"] == code for t in e["tests"]]
        assert "tests/kit/test_acceptance_comments.py" in tests, code
