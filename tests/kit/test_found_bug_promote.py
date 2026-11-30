"""A found-bug issue is promoted in place to a brief by priority (brief #2245, ADR-0927,
amendments 265 and 266 of SPEC-0046 rule 4 and SPEC-0059 rule 11; REQ-053).

`steward_owner.py promote --issue N` reads the issue, runs the brief check on its body and adds
`agk-brief` beside `found-bug`, at or below `[steward] auto_file` alone and above it only on the
owner's named yes. A recorded `gh` double stands in for GitHub; no network, invented data only
(example.com).
"""

from __future__ import annotations

import re
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "agk"))

import check_brief  # noqa: E402
import steward_owner  # noqa: E402

REPO = "acme/widgets"
NOW = datetime(2026, 11, 22, 8, 0, tzinfo=UTC)
AT = "2026-11-22T07:50Z"
SOLO = 'review_mode = "solo"\n'
RECORD = (
    "Failure-signature: 0123456789ab\n"
    "Test: tests/test_login.py::test_sign_in\n"
    "Reproduce: python3 -m pytest -q tests/test_login.py\n"
    "Evidence: AssertionError at https://example.com/runs/1\n"
)
SECTIONS = (
    '\nSentence: "A person signs in on the login page again."\n'
    "Evidence: traced on main at abc1234 (read 2026-11-22).\n"
    "Advances: REQ-001\n"
    "Priority: 0\n"
    "Touches: app/login.py\n"
    "Reserved: none\n"
    "\nWho: AGK steward\n"
)
FIT = (
    "Spec fit: SPEC-0001 rule 2 change by amendment 7\n"
    "> 1. **SPEC-0001 rule 2.** Insert: \"a line\".\n"
    ">    Class: behaviour\n"
)


class GitHub:
    """`session.gh` recorded: found-bug issue #5, its label write and comments."""

    def __init__(self, body: str = RECORD + SECTIONS, labels=("found-bug",), **issue) -> None:
        self.issue = {
            "number": 5, "title": "tests/test_login.py fails", "state": "open", "body": body,
            "labels": [{"name": n} for n in labels], **issue,
        }  # fmt: skip
        self.labelled: list = []
        self.comments: list = []
        self.calls: list = []

    def __call__(self, endpoint: str, *extra: str, method: str = "GET"):
        self.calls.append((method, endpoint))
        if method == "GET" and endpoint == f"repos/{REPO}/issues/5":
            return dict(self.issue)
        if method == "POST" and endpoint == f"repos/{REPO}/issues/5/labels":
            self.labelled.append([x.split("=", 1)[1] for x in extra if x.startswith("labels")])
            return [{"name": "found-bug"}, {"name": "agk-brief"}]
        if method == "POST" and endpoint == f"repos/{REPO}/issues/5/comments":
            path = next(x for x in extra if x.startswith("body=@"))[6:]
            self.comments.append(Path(path).read_text(encoding="utf-8"))
            return {"id": 3}
        raise AssertionError((method, endpoint))


@pytest.fixture
def root(tmp_path, monkeypatch):
    (tmp_path / "agk.toml").write_text(SOLO, encoding="utf-8")
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "neutrality.txt").write_text("zebracorp\n", encoding="utf-8")
    people(tmp_path, "[boss]")
    monkeypatch.delenv("AGK_STEWARD_START", raising=False)
    monkeypatch.setenv("AGK_STEWARD_CACHE", str(tmp_path / "state" / "memory.json"))
    monkeypatch.setattr(steward_owner.session, "repo_name", lambda root: REPO)
    records: list = []
    monkeypatch.setattr(
        steward_owner.steward,
        "record",
        lambda r, kind, text, gh: records.append((kind, text)) or (0, ["recorded"]),
    )
    monkeypatch.setattr(check_brief, "brief_result", lambda body, *a, **k: (shapeless(body), []))
    gh = GitHub()
    monkeypatch.setattr(steward_owner.session, "gh", gh)
    return tmp_path, records, gh


def shapeless(body: str) -> list[str]:
    return [] if "Sentence:" in body else ["rule 2: no Sentence"]


def people(base: Path, who: str) -> None:
    (base / "config" / "reviewers.yaml").write_text(
        f"version: 1\nverdict_authors: {who}\nspec_approvers: {who}\n", encoding="utf-8"
    )


def toml(base: Path, text: str) -> None:
    (base / "agk.toml").write_text(text, encoding="utf-8")


def promote(base: Path, said: str | None = None, at: str = AT, by: str | None = None):
    words = None
    if said is not None:
        words = base / "said.txt"
        words.write_text(said + "\n", encoding="utf-8")
    return steward_owner.promote(base, 5, words, at if said is not None else None, by, NOW)


def test_req053_a_record_without_brief_sections_is_not_promoted_and_nothing_is_written(root):
    """REQ-053: answer 2, a body that fails the brief check stays `found-bug` only."""
    base, records, gh = root
    gh.issue["body"] = RECORD
    code, lines = promote(base)
    assert code == 1, lines
    assert "rule 2: no Sentence" in "\n".join(lines)
    assert gh.labelled == [] and records == [] and gh.comments == []


def test_req053_priority_0_at_auto_file_0_is_promoted_keeping_found_bug(root):
    """REQ-053: answers 2 and 3, one label write of `agk-brief` alone, one Decision note."""
    base, records, gh = root
    code, lines = promote(base)
    assert code == 0, lines
    assert gh.labelled == [["agk-brief"]]
    assert ("POST", f"repos/{REPO}/issues/5") not in gh.calls  # the body is never edited
    assert records and records[0][0] == "Decision" and records[0][1].startswith("#5 promoted: ")
    assert lines[0] == "promoted: #5 (agk-brief, found-bug kept)"


def test_req053_priority_2_waits_for_the_named_yes(root):
    """REQ-053: answer 3, above `auto_file` only on `Yes, file the found-bug <N> brief`."""
    base, _, gh = root
    gh.issue["body"] = RECORD + SECTIONS.replace("Priority: 0", "Priority: 2")
    code, lines = promote(base)
    assert code == 1 and "setting: steward.auto_file" in lines[-1] and gh.labelled == []
    code, lines = promote(base, said="Yes, go ahead.")
    assert code == 1 and gh.labelled == []  # a plain yes is not the named yes
    code, lines = promote(base, said="Yes, file the found-bug 4 brief")
    assert code == 1 and gh.labelled == []  # another issue's name
    code, lines = promote(base, said="Yes, file the found-bug 5 brief")
    assert code == 0, lines
    assert gh.labelled == [["agk-brief"]]


def test_req053_a_spec_change_waits_for_the_yes_with_its_amendment(root):
    """REQ-053: answer 3, a `Spec fit:` change needs its amendment named in the yes."""
    base, _, gh = root
    gh.issue["body"] = RECORD + FIT + SECTIONS
    assert promote(base)[0] == 1 and gh.labelled == []
    code, lines = promote(base, said="Yes, file the found-bug 5 brief")
    assert code == 1 and "amendment 7" in "\n".join(lines) and gh.labelled == []
    code, lines = promote(base, said="Yes, file the found-bug 5 brief with amendment 7")
    assert code == 0, lines
    assert gh.labelled == [["agk-brief"]]
    assert gh.comments and gh.comments[0].startswith("Maintainer answer: amendment 7 approved")


def test_req053_auto_file_false_promotes_nothing_without_the_yes(root):
    base, _, gh = root
    toml(base, SOLO + "[steward]\nauto_file = false\n")
    assert promote(base)[0] == 1 and gh.labelled == []
    assert promote(base, said="Yes, file the found-bug 5 brief")[0] == 0


def test_req053_auto_file_3_promotes_every_priority(root):
    base, _, gh = root
    toml(base, SOLO + "[steward]\nauto_file = 3\n")
    gh.issue["body"] = RECORD + SECTIONS.replace("Priority: 0", "Priority: 3")
    assert promote(base)[0] == 0 and gh.labelled == [["agk-brief"]]


def test_req053_a_malformed_auto_file_is_refused_naming_the_setting_never_the_value(root):
    base, _, gh = root
    toml(base, SOLO + "[steward]\nauto_file = 9\n")
    with pytest.raises(steward_owner.CheckError) as caught:
        promote(base)
    assert "steward.auto_file" in str(caught.value) and "9" not in str(caught.value)
    assert gh.labelled == []


def test_req053_personal_mode_is_refused_naming_the_setting(root, monkeypatch):
    base, _, gh = root
    monkeypatch.setattr(steward_owner, "personal_table", lambda root: {"forge": "files"})
    code, lines = promote(base)
    assert code == 2 and "[personal] forge" in lines[0] and gh.calls == []


def test_req053_team_mode_needs_a_spec_approvers_yes(root):
    base, _, gh = root
    toml(base, 'review_mode = "team"\n')
    gh.issue["body"] = RECORD + SECTIONS.replace("Priority: 0", "Priority: 2")
    code, lines = promote(base, said="Yes, file the found-bug 5 brief", by="someone")
    assert code == 2 and "spec_approvers" in lines[0] and gh.labelled == []
    assert promote(base, said="Yes, file the found-bug 5 brief", by="boss")[0] == 0


def test_req053_a_yes_older_than_four_owner_waits_is_refused(root):
    base, _, gh = root
    toml(base, SOLO + "[flow]\nowner_wait_minutes = 10\n")
    gh.issue["body"] = RECORD + SECTIONS.replace("Priority: 0", "Priority: 2")
    old = (NOW - timedelta(minutes=41)).strftime("%Y-%m-%dT%H:%MZ")
    code, lines = promote(base, said="Yes, file the found-bug 5 brief", at=old)
    assert code == 2 and "owner_wait_minutes" in lines[0] and gh.labelled == []


@pytest.mark.parametrize(
    ("change", "setting"),
    [
        ({"state": "closed"}, "state"),
        ({"pull_request": {}}, "state"),
        ({"labels": [{"name": "bug"}]}, "found-bug"),
    ],
)
def test_req053_only_an_open_found_bug_issue_is_promoted(root, change, setting):
    """REQ-053: answers 2 and 8, the only label it adds is `agk-brief`, only on an open
    `found-bug` issue."""
    base, _, gh = root
    gh.issue.update(change)
    code, lines = promote(base)
    assert code == 2 and f"setting: {setting}" in lines[0] and gh.labelled == []


def test_req053_an_issue_already_a_brief_writes_nothing(root):
    base, _, gh = root
    gh.issue["labels"] = [{"name": "found-bug"}, {"name": "agk-brief"}]
    code, lines = promote(base)
    assert code == 0 and "already" in lines[0] and gh.labelled == []


def test_req053_a_steward_the_supervisor_started_promotes_nothing(root, monkeypatch):
    base, _, gh = root
    monkeypatch.setenv("AGK_STEWARD_START", "conductor")
    code, lines = promote(base)
    assert code == 2 and "AGK_STEWARD_START" in lines[0] and gh.calls == []


def test_req053_the_cli_passes_the_issue_through(root, monkeypatch):
    base, _, _ = root
    seen: dict = {}
    monkeypatch.setattr(steward_owner, "repo_root", lambda: base)
    monkeypatch.setattr(
        steward_owner, "promote", lambda r, n, s, a, b, now: seen.update(n=n) or (0, [])
    )
    assert steward_owner.main(["promote", "--issue", "5"]) == 0 and seen == {"n": 5}


# --- answer 8: the class stays closed in every instruction that files a bug ----------------------

KIT = Path(__file__).resolve().parents[2]
INSTRUCTIONS = (
    "config/session-rules.md",
    ".claude/agents/conductor.md",
    "kit/templates/runtime/builder.txt",
)
SECOND = re.compile(
    r"files? (?:a|one) (?:fix|second|red-branch) brief|`The default branch is red` brief", re.I
)


def bug_lines(rel: str) -> list[str]:
    text = (KIT / rel).read_text(encoding="utf-8")
    return [x for x in text.splitlines() if "`found-bug`" in x]


@pytest.mark.parametrize("rel", INSTRUCTIONS)
def test_req053_no_instruction_files_a_second_brief_for_a_bug(rel):
    """REQ-053: answer 8, each line that tells a session to file a bug names the `Test:` line,
    one issue per bug, and never a second brief beside it."""
    for line in bug_lines(rel):
        assert not SECOND.search(line), (rel, line)
        if "files one bug brief" in line:
            assert "`Test: <id>`" in line, (rel, line)
            assert "one issue from report to fix" in line, (rel, line)
            assert "`steward_owner.py promote`" in line, (rel, line)


def test_req053_rule_34_is_the_one_filing_instruction():
    assert [r for r in INSTRUCTIONS if any("files one bug brief" in x for x in bug_lines(r))] == [
        "config/session-rules.md"
    ]
