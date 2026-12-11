"""The steward's pinned ask refuses an owner line where the kit will not read it: an amendment
approval on a pull request that neither carries the amendment nor asks for it, an amendment another
open pull request also adds, and a spec approval while a fix list is open on the head (brief #2446,
ADR-0908; REQ-066 AC1; SPEC-0062 rules 13 and 14, SPEC-0059 rule 18).

Each of the four steward lessons is rebuilt with invented numbers. A recorded `gh` double stands in
for GitHub (each call kept); no network, no model, invented data only (example.com).
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "agk"))

import steward_owner  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_steward_owner_question import PARTS  # noqa: E402

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
AT = "2026-12-10T11:58Z"
REPO = "acme/widgets"
HEAD = "a" * 40
OTHER = "c" * 40
LINK = "https://example.com/acme/widgets/pull/7"
ASK = "The text of the change is ready and every check passed. Shall I approve it? I recommend yes."
AMEND = "Maintainer answer: amendment 31 approved"
SPEC = f"Approve: {HEAD} SPEC-0062"
FILE = "docs/runs/proposed-spec-amendments-31.md"
PEOPLE = "version: 1\nverdict_authors: [boss]\nspec_approvers: [boss]\n"


def comment(body: str, login: str = "boss", cid: int = 1) -> dict:
    return {"id": cid, "user": {"login": login}, "body": body, "created_at": "2026-12-10T11:00:00Z"}


class GitHub:
    """`session.gh` recorded: pull request #7 at HEAD, its files, comments and the open list."""

    def __init__(self) -> None:
        self.files: list[dict] | None = []
        self.comments: list[dict] = []
        self.open: list[dict] = [{"number": 7, "head": {"sha": HEAD}, "base": {"ref": "main"}}]
        self.calls: list[tuple] = []
        self.bodies: list[str] = []

    def __call__(self, endpoint: str, *extra: str, method: str = "GET"):
        self.calls.append((method, endpoint, extra))
        if method == "GET" and endpoint == f"repos/{REPO}/pulls/7":
            return {"number": 7, "state": "open", "head": {"sha": HEAD}, "html_url": LINK}
        if method == "GET" and endpoint.startswith(f"repos/{REPO}/pulls/7/files"):
            return self.files
        if method == "GET" and endpoint.startswith(f"repos/{REPO}/issues/7/comments"):
            return self.comments
        if method == "GET" and endpoint.startswith(f"repos/{REPO}/pulls?state=open"):
            return self.open
        if method == "POST" and endpoint.endswith("/issues/7/comments"):
            self.bodies.append(extra[1])
            return {"id": 9, "html_url": f"{LINK}#issuecomment-9"}
        raise AssertionError((method, endpoint))

    def gets(self) -> int:
        return sum(1 for c in self.calls if c[0] == "GET")


@pytest.fixture
def root(tmp_path, monkeypatch):
    (tmp_path / "agk.toml").write_text('review_mode = "solo"\n', encoding="utf-8")
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "reviewers.yaml").write_text(PEOPLE, encoding="utf-8")
    monkeypatch.setenv("AGK_STEWARD_CACHE", str(tmp_path / "state" / "memory.json"))
    monkeypatch.delenv("AGK_STEWARD_START", raising=False)
    monkeypatch.delenv("CLAUDE_CODE_REMOTE", raising=False)
    monkeypatch.setenv("AGK_SESSION", "s1")
    monkeypatch.setattr(steward_owner.session, "repo_name", lambda root: REPO)
    monkeypatch.setattr(
        steward_owner.steward, "record", lambda r, kind, text, gh: (0, ["recorded"])
    )
    gh = GitHub()
    monkeypatch.setattr(steward_owner.session, "gh", gh)
    heads: dict[str, list[str] | None] = {}  # head sha -> the files it adds; None: not fetched
    monkeypatch.setattr(steward_owner, "head_adds", lambda r, pull: heads.get(pull["head"]["sha"]))
    return tmp_path, gh, heads


def ask(base: Path, line: str) -> tuple[int, list[str]]:
    path = base / "line.txt"
    path.write_text(line + "\n", encoding="utf-8")
    return steward_owner.ask_target(
        base, "Q-7-1", "pr:7", ASK, path, NOW - timedelta(minutes=5), "\n".join([*PARTS, line])
    )


def approve(base: Path) -> tuple[int, list[str]]:
    said = base / "said.txt"
    said.write_text("Yes, go ahead.\n", encoding="utf-8")
    return steward_owner.approve(base, "Q-7-1", said, AT, None, NOW)


def other_pull(gh: GitHub, heads: dict, adds: list[str] | None) -> None:
    gh.open.append({"number": 8, "head": {"sha": OTHER}, "base": {"ref": "main"}})
    heads[OTHER] = adds


def test_req066_an_amendment_asked_where_neither_file_nor_ask_is_refused(root):
    """REQ-066 AC1: answer 1, lessons 7156233742 and 7158497294: the line is asked on a pull
    request the kit does not read it on; nothing is asked or posted."""
    base, gh, _ = root
    code, lines = ask(base, AMEND)
    assert code == 2 and lines == [
        "refused: the kit reads amendment 31 on another pull request (setting: --target)"
    ]
    assert gh.bodies == []


def test_req066_the_refusal_names_the_pull_request_that_adds_the_file(root):
    """REQ-066 AC1: answer 1, the open list read in answer 2 finds the carrier and names it."""
    base, gh, heads = root
    other_pull(gh, heads, [FILE])
    code, lines = ask(base, AMEND)
    assert code == 2 and lines == [
        "refused: the kit reads amendment 31 on another pull request, #8 (setting: --target)"
    ]


@pytest.mark.parametrize("status", ["added", "modified"])
def test_req066_an_amendment_asked_where_the_file_is_carried_stands(root, status):
    """REQ-066 AC1: answer 1, the target adds or changes the amendment file."""
    base, gh, _ = root
    gh.files = [{"filename": "README.md", "status": "modified"}]
    gh.files.append({"filename": FILE, "status": status})
    code, lines = ask(base, AMEND)
    assert code == 0 and "asked on #7" in lines, lines


def test_req066_an_amendment_the_conductor_asked_for_stands_and_only_from_a_listed_author(root):
    """REQ-066 AC1: answer 1, the newest `Owner needed:` by a listed author holds the exact line."""
    base, gh, _ = root
    gh.comments = [comment(f"Owner needed: approve the amendment\n\n{AMEND}", login="stranger")]
    assert ask(base, AMEND)[0] == 2
    gh.comments.append(comment(f"Owner needed: approve the amendment\n\n{AMEND}", cid=2))
    code, lines = ask(base, AMEND)
    assert code == 0, lines
    gh.comments.append(comment("Owner needed: a merge of #7, please", cid=3))  # newest asks else
    assert ask(base, AMEND)[0] == 2


def test_req066_an_amendment_another_open_pull_request_adds_is_refused(root):
    """REQ-066 AC1: answer 2, lesson 7207580475: two open pull requests add the same file."""
    base, gh, heads = root
    gh.files = [{"filename": FILE, "status": "added"}]
    other_pull(gh, heads, [FILE])
    code, lines = ask(base, AMEND)
    assert code == 2 and lines == [
        "refused: amendment 31 is also added by #8; renumber first (setting: --target)"
    ]
    assert gh.bodies == []


def test_req066_an_unfetched_head_warns_once_and_the_ask_stands(root):
    """REQ-066 AC1: answer 2, Q-2446-1: a head not in the clone is counted and named once."""
    base, gh, heads = root
    gh.files = [{"filename": FILE, "status": "added"}]
    other_pull(gh, heads, None)
    gh.open.append({"number": 9, "head": {"sha": "d" * 40}, "base": {"ref": "main"}})
    code, lines = ask(base, AMEND)
    assert code == 0, lines
    assert [x for x in lines if x.startswith("warning:")] == [
        "warning: 2 open heads not in this clone; the duplicate check is partial"
    ]


def test_req066_an_amendment_ask_reads_at_most_five_times(root):
    """REQ-066 AC1: answer 6, at most five GETs per amendment ask and no write but the post."""
    base, gh, heads = root
    gh.files = [{"filename": FILE, "status": "added"}]
    other_pull(gh, heads, [])
    assert ask(base, AMEND)[0] == 0
    assert gh.gets() <= 5
    assert [c[0] for c in gh.calls if c[0] != "GET"] == ["POST"]


def test_req066_a_spec_approval_under_an_open_fix_list_is_refused(root):
    """REQ-066 AC1: answer 3, lesson 7211245261: a fix list with items is open on the head."""
    base, gh, _ = root
    gh.comments = [comment(f"Verdict: fix list {HEAD[:12]}\n\n1. Name the rule in the text.")]
    code, lines = ask(base, SPEC)
    assert code == 2 and lines == [
        "refused: a fix list is open on this head; ask after the fix (setting: --target)"
    ]
    assert gh.gets() <= 2


@pytest.mark.parametrize(
    "comments",
    [
        [  # the fix list answered by a newer cleared verdict
            comment(f"Verdict: fix list {HEAD[:12]}\n\n1. Fixed later."),
            comment(f"Verdict: cleared {HEAD[:12]}\n\nAll good.", cid=2),
        ],
        [comment(f"Verdict: fix list {'b' * 12}\n\n1. An older head.")],
        [comment(f"Verdict: fix list {HEAD[:12]}\n\n1. Not a listed author.", "stranger")],
        [comment(f"Verdict: fix list {HEAD[:12]}\n\nNothing numbered.")],
        [],
    ],
)
def test_req066_a_spec_approval_stands_without_an_open_fix_list(root, comments):
    """REQ-066 AC1: answer 3, a cleared verdict, an older head, unlisted author, no item or none."""
    base, gh, _ = root
    gh.comments = comments
    code, lines = ask(base, SPEC)
    assert code == 0, lines


def test_req066_approve_refuses_after_a_fix_list_posted_since_the_ask(root):
    """REQ-066 AC1: answer 4, a fix list between the ask and the yes stops the post."""
    base, gh, _ = root
    assert ask(base, SPEC)[0] == 0
    gh.comments = [comment(f"Verdict: fix list {HEAD}\n\n1. Name the rule in the text.")]
    code, lines = approve(base)
    assert code == 2 and lines == [
        "refused: a fix list is open on this head; ask after the fix (setting: --target)"
    ]
    assert len(gh.bodies) == 1  # the question only


def test_req066_approve_refuses_an_amendment_whose_file_left_the_target(root):
    """REQ-066 AC1: answer 4, answer 1 read again on the yes."""
    base, gh, _ = root
    gh.files = [{"filename": FILE, "status": "added"}]
    assert ask(base, AMEND)[0] == 0
    gh.files = []
    assert approve(base)[0] == 2 and len(gh.bodies) == 1


def test_req066_an_unreadable_target_is_refused(root):
    """REQ-066 AC1: answer 7, never an ask on a guess."""
    base, gh, _ = root
    gh.files = None
    assert ask(base, AMEND) == (2, ["refused: the target cannot be read (setting: --target)"])


def test_req066_personal_mode_reads_nothing(root, monkeypatch):
    """REQ-066 AC1: answer 5, a record id: no pull request, nothing read, named once."""
    base, gh, _ = root
    monkeypatch.setattr(steward_owner, "personal_table", lambda r: {"forge": "files"})
    path = base / "line.txt"
    path.write_text(AMEND + "\n", encoding="utf-8")
    code, lines = steward_owner.ask_target(
        base, "Q-7-1", "SPEC-0062", ASK, path, NOW, "\n".join([*PARTS, AMEND])
    )
    assert code == 0, lines
    assert gh.calls == []
    note = "note: the place of the line is not read here (setting: personal.forge)"
    assert lines.count(note) == 1


def test_req066_every_line_form_names_its_place_rule():
    """REQ-066 AC1: answer 8, the class stays closed: a form with no place rule fails here."""
    forms = {form for form, _ in (*steward_owner.POSTED, *steward_owner.PRINTED)}
    assert forms <= set(steward_owner.PLACE)
    assert all(isinstance(v, str) and v for v in steward_owner.PLACE.values())


def test_req066_the_duplicate_check_reads_local_git_only(tmp_path):
    """REQ-066 AC1: answer 2, a fetched head's added files from its merge base; an unfetched head
    is None (a temporary repository, no network)."""
    def git(*args: str) -> str:
        who = ("-c", "user.name=t", "-c", "user.email=t@example.com")
        done = steward_owner.git_out(tmp_path, *who, *args)
        assert done.returncode == 0, done.stderr
        return done.stdout.strip()

    git("init", "-q", "-b", "main")
    (tmp_path / "README.md").write_text("x\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", "base")
    git("update-ref", "refs/remotes/origin/main", git("rev-parse", "HEAD"))
    (tmp_path / "docs" / "runs").mkdir(parents=True)
    (tmp_path / FILE).write_text("1. x\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("y\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", "amendment")
    pull = {"head": {"sha": git("rev-parse", "HEAD")}, "base": {"ref": "main"}}
    assert steward_owner.head_adds(tmp_path, pull) == [FILE]
    unfetched = {"head": {"sha": "e" * 40}, "base": {"ref": "main"}}
    assert steward_owner.head_adds(tmp_path, unfetched) is None
