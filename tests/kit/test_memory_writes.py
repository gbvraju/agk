"""The steward's memory has one writer, a draft's numbers are checked at filing and every owner
question can close (brief #2298 answers 3 to 5 and 8, ADR-0953, amendment 294; REQ-066).

A recorded `gh` double that counts each write; a throwaway git clone for the numbers on the
default branch; no network, no model, invented data only (example.com).
"""

from __future__ import annotations

import ast
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))

import session  # noqa: E402
import steward  # noqa: E402
import steward_owner  # noqa: E402

NOW = datetime.now(UTC)


def at(minutes: int) -> str:
    return (NOW - timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M")


def note(cid: int, body: str, minutes: int = 30) -> dict:
    when = (NOW - timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"id": cid, "body": body, "created_at": when, "updated_at": when}


class Gh:
    """Each POST is recorded and answered with a new comment."""

    def __init__(self) -> None:
        self.posts: list[str] = []

    def __call__(self, method: str, endpoint: str, fields: dict | None = None):
        assert method == "POST", (method, endpoint)
        self.posts.append((fields or {}).get("body", ""))
        return note(900 + len(self.posts), self.posts[-1], 0)


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setenv("AGK_STEWARD_CACHE", str(tmp_path / "cache.json"))
    (tmp_path / "agk.toml").write_text('default_branch = "main"\n', encoding="utf-8")
    return tmp_path


def hold(root: Path, comments: list[dict], mine: str | None = None) -> None:
    cache: dict = {"issue": 7, "comments": comments}
    if mine:
        cid = next(c["id"] for c in comments if f"steward {mine} " in c["body"])
        cache["running"] = {"session": mine, "id": cid, "issue": 7, "at": at(10)}
    steward.save_cache(root, cache)


FOREIGN = note(1, f"Started: steward st-other {at(5)}Z", 5)
OLD = note(1, f"Started: steward st-other {at(180)}Z", 180)


# --- answer 3: no memory write while another steward runs ---------------------------------------

# Each caller of `steward.record` (answer 8), with a kind and text it writes.
CALLERS = [
    ("steward_owner.file_brief", "Decision", "#9001 filed as a brief: the person's yes"),
    ("domain_ask", "Decision", "Q-9001-1: the domain answer recorded"),
    ("eval_record", "Setup", "eval-record 2026-12-02: accepted because the person said yes"),
    ("packs", "Setup", 'pack: on because the person said "yes" at 2026-12-02T08:00Z'),
    ("parts_record", "Decision", "parts: drafted for example.com"),
]


@pytest.mark.parametrize(("caller", "kind", "text"), CALLERS)
def test_2298_req066_a_foreign_live_start_refuses_every_writer(root, caller, kind, text):
    """Answer 3 and 8: under another steward's live start, with none of this clone's own, the
    write is refused naming the rule and nothing is posted (failed on main: it posted)."""
    hold(root, [FOREIGN])
    gh = Gh()
    code, lines = steward.record(root, kind, text, gh)
    assert code == 2 and not gh.posts, caller
    assert "SPEC-0059 rule 8" in lines[0] and "st-other" not in lines[0]


@pytest.mark.parametrize(("caller", "kind", "text"), CALLERS)
def test_2298_req066_with_no_steward_running_the_write_goes_on(root, caller, kind, text):
    """Answer 3: no live start at all (the person's own accept), or an old one: as today."""
    for comments in ([], [OLD]):
        hold(root, comments)
        gh = Gh()
        assert steward.record(root, kind, text, gh)[0] == 0 and len(gh.posts) == 1, caller


def test_2298_req066_this_clones_own_live_start_writes(root):
    """Answer 3: the live start is this clone's own: the write goes on."""
    hold(root, [FOREIGN], mine="st-other")
    gh = Gh()
    assert steward.record(root, "Decision", "Q-1-1: kept", gh)[0] == 0 and gh.posts


def test_2298_req066_end_is_refused_under_a_foreign_live_start(root):
    """Answer 3: `end` writes its `Ended:` line through the same one writer."""
    hold(root, [FOREIGN])
    gh = Gh()
    assert steward.end(root, "st-mine", gh, NOW)[0] == 2 and not gh.posts


def test_2298_req066_every_caller_writes_through_the_one_writer():
    """Answer 8: no script but steward.py posts a memory entry except through `record` or
    `write`, which hold the check (the start's own harvest posts inside `start`)."""
    allowed = {"steward.py", "steward_onboard.py"}
    for path in sorted(SCRIPTS.glob("*.py")):
        if path.name in allowed:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                if node.value.id == "steward" and node.attr in ("post", "personal_append"):
                    raise AssertionError(f"{path.name} writes the memory past the check")


def test_2298_req066_file_brief_checks_before_it_files():
    """Answer 3 and 4: `file_brief` calls the filing check before the one POST that files."""
    source = ast.unparse(
        next(
            n
            for n in ast.parse((SCRIPTS / "steward_owner.py").read_text(encoding="utf-8")).body
            if isinstance(n, ast.FunctionDef) and n.name == "file_brief"
        )
    )
    assert 0 < source.index("filing_refusal(") < source.index("post_file(")


def test_2298_req066_the_filing_check_refuses_under_a_foreign_start(root, monkeypatch):
    """Answer 3: nothing is filed that cannot be recorded."""
    hold(root, [FOREIGN])
    monkeypatch.setattr(session, "survey", lambda *a, **k: pytest.fail("no survey needed"))
    refusal = steward_owner.filing_refusal(root, "Reserved: ADR-9001\n")
    assert refusal and "SPEC-0059 rule 8" in refusal


# --- answer 4: a draft's numbers are checked at filing ------------------------------------------


def clone(root: Path) -> Path:
    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)  # nosec

    (root / "docs" / "adr").mkdir(parents=True)
    (root / "docs" / "specs").mkdir()
    (root / "docs" / "adr" / "0932-an-example.md").write_text("x\n", encoding="utf-8")
    (root / "docs" / "specs" / "0070-an-example.md").write_text("x\n", encoding="utf-8")
    (root / "docs" / "requirements.md").write_text("### REQ-090 An example\n", encoding="utf-8")
    git("init", "-q", "-b", "main")
    git("-c", "user.email=b@example.com", "-c", "user.name=b", "commit", "-qam", "x", "--allow-empty")
    git("add", "-A")
    git("-c", "user.email=b@example.com", "-c", "user.name=b", "commit", "-qm", "y")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    return root


def empty_survey() -> session.Survey:
    return session.Survey(repo="example/widgets", me="", max_builders=1, hours=6, prs=[],
                          builders=[])  # fmt: skip


@pytest.mark.parametrize(
    ("own", "taken"),
    [
        (["ADR-0932"], "ADR-0932"),
        (["ADR-0933", "SPEC-0070"], "SPEC-0070"),
        (["REQ-090"], "REQ-090"),
        (["ADR-0933", "SPEC-0071", "REQ-091"], None),
    ],
)
def test_2298_req066_a_number_on_the_default_branch_is_taken(root, own, taken):
    """Answer 4: an ADR, spec or requirement the default branch holds is taken."""
    assert session.number_taken(clone(root), empty_survey(), own) == taken


def test_2298_req066_a_number_an_open_brief_reserves_is_taken(root):
    """Answer 4: an open brief's `Reserved:` line, or a live take, holds its numbers (F2)."""
    s = empty_survey()
    s.briefs = {2259: {"number": 2259, "body": "Reserved: ADR-0933\n"}}
    assert session.number_taken(clone(root), s, ["ADR-0933"]) == "ADR-0933"


def test_2298_req066_filing_refuses_a_taken_number_and_prints_the_free_ones(root, monkeypatch):
    """Answer 4: refused naming the kind, never the number; the next free numbers printed."""
    hold(root, [])
    monkeypatch.setattr(session, "repo_name", lambda r: "example/widgets")
    monkeypatch.setattr(session, "survey", lambda *a, **k: empty_survey())
    monkeypatch.setattr(session, "number_taken", lambda r, s, own: "ADR-0932")
    top = {"req": 90, "spec": 70, "adr": 935, "rule": 39}
    monkeypatch.setattr(session, "numbers_in_use", lambda r, s: top)
    refusal = steward_owner.filing_refusal(root, "Reserved: ADR-0932 (verify)\n")
    assert refusal is not None
    assert "ADR number" in refusal and "0932" not in refusal
    assert "REQ-091" in refusal and "SPEC-0071" in refusal and "ADR-0936" in refusal
    monkeypatch.setattr(session, "number_taken", lambda r, s, own: None)
    assert steward_owner.filing_refusal(root, "Reserved: ADR-0936\n") is None


def test_2298_req066_a_draft_with_no_reserved_line_files_as_today(root, monkeypatch):
    """Answer 7: no `Reserved:` line, nothing to check; no survey is read."""
    hold(root, [])
    monkeypatch.setattr(session, "survey", lambda *a, **k: pytest.fail("no survey needed"))
    assert steward_owner.filing_refusal(root, "Size: S\n") is None


# --- answer 5: every owner question can close ---------------------------------------------------


@pytest.mark.parametrize(
    "text", ["five evidence accepts wait", "accept #1501 or not?", "Q-x about totals?"]
)
def test_2298_req066_an_owner_question_names_its_q_id(root, text):
    """Answer 5: a first line with no `Q-<n>-<k>` or `Q-S<spec>-<k>` is refused naming the form."""
    hold(root, [])
    gh = Gh()
    code, lines = steward.record(root, "Owner question", text, gh)
    assert code == 2 and not gh.posts and "Q-<n>-<k>" in lines[0]


@pytest.mark.parametrize("text", ["Q-2298-1 should drafts hold numbers?", "Q-S0059-2 the form?"])
def test_2298_req066_an_owner_question_with_its_q_id_is_recorded(root, text):
    hold(root, [])
    gh = Gh()
    assert steward.record(root, "Owner question", text, gh)[0] == 0 and gh.posts


def test_2298_req066_a_decision_closes_an_old_entry_by_its_comment():
    """Answer 5: `Closes: comment <id>` closes an `Owner question:` with no Q id (F3)."""
    old = note(41, "Owner question: five evidence accepts wait\n\nWho: AGK steward", 600)
    other = note(42, "Owner question: accept #1501 or not?\n\nWho: AGK steward", 590)
    asked = note(43, "Owner question: Q-7-1 ship on Friday?", 580)
    closes = note(44, "Decision: the owner closed the stale questions\nCloses: comment 41", 5)
    open_ids = [c["id"] for c in steward.open_question_items([old, other, asked, closes])]
    assert open_ids == [42, 43]
    answered = note(45, "Decision: Q-7-1 yes, Friday", 4)
    assert [c["id"] for c in steward.open_question_items([old, asked, closes, answered])] == []


def test_2298_req066_a_closes_line_naming_no_owner_question_is_ignored_and_reported(root):
    """Answer 7: the line names a comment that is not an owner question: it closes nothing, and
    `record` says so."""
    term = note(51, "Term: a widget is a part.", 60)
    asked = note(52, "Owner question: accept #1501 or not?", 50)
    hold(root, [term, asked])
    gh = Gh()
    code, lines = steward.record(root, "Decision", "stale\nCloses: comment 51", gh)
    assert code == 0 and any(x.startswith("warning: Closes: comment 51") for x in lines)
    closes = note(53, "Decision: stale\nCloses: comment 51", 1)
    assert [c["id"] for c in steward.open_question_items([term, asked, closes])] == [52]
