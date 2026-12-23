"""A solo person works only in the steward chat: a recorded chat yes counts, and GitHub is the
record (brief #2186, ADR-0908, REQ-066).

In solo mode with one person listed, an `Approve:`, `Confirmed:` or `Owner lift:` that
`steward_owner.py approve` posts on the person's recorded yes counts though GitHub marks it with an
app of `agent_apps`, when it carries the `Owner said` quote and an `Asked` line naming the ask's
comment and the asked head; any other app-marked approval still counts for nothing, and team mode
is unchanged. A posted `Owner lift: #<n> <head>` lifts a protected-class or release hold of
`merge_cleared.py` for that head. A recorded `gh` double stands in for GitHub; no network, invented
data only (example.com).
"""

from __future__ import annotations

import json
import sys
import tomllib
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "agk"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / ".claude" / "hooks"))

import merge_cleared  # noqa: E402
import reviewers  # noqa: E402
import steward_owner  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_steward_owner_question import PARTS  # noqa: E402

NOW = datetime(2026, 11, 22, 4, 0, tzinfo=UTC)
REPO = "acme/widgets"
HEAD = "a" * 40
MOVED = "b" * 40
LINK = "https://example.com/acme/widgets/pull/7"
ASK = "The login page is built and every check passed. Shall I approve it? I recommend yes."
AT = "2026-11-22T03:58Z"
SOLO = 'review_mode = "solo"\nagent_apps = ["claude"]\n'
ONE = "version: 1\nverdict_authors: [boss]\nspec_approvers: [boss]\n"
APP = {"performed_via_github_app": {"slug": "claude"}}
CONFIRM = (
    f"Confirmed: {HEAD}\nVerdict: cleared {HEAD}\nShown:\n1. x\n2. y\n3. z\n"
    "confirmed by boss in a session at 2026-11-22T04:04:00Z"
)
LIFT = f"Owner lift: #7 {HEAD}"


def place_reads(endpoint: str) -> list | None:
    """Brief #2446: the target carries amendment 194, no verdict and no other open pull request."""
    if "/pulls/7/files?" in endpoint:
        return [{"filename": "docs/runs/proposed-spec-amendments-194.md", "status": "added"}]
    if "/issues/7/comments?" in endpoint or "/pulls?state=open" in endpoint:
        return []
    return None


class GitHub:
    """`session.gh` recorded: pull request #7 at a head; each posted comment is read back as
    GitHub shows a cloud session's post, marked with the agent app."""

    def __init__(self) -> None:
        self.head, self.calls, self.bodies, self.posted = HEAD, [], [], []

    def __call__(self, endpoint: str, *extra: str, method: str = "GET"):
        self.calls.append((method, endpoint, extra))
        if method == "GET" and endpoint.endswith("/pulls/7"):
            return {"number": 7, "state": "open", "head": {"sha": self.head}, "html_url": LINK}
        if method == "GET" and (listed := place_reads(endpoint)) is not None:
            return listed  # brief #2446: the place of the line, read before the ask and the post
        if method == "POST" and endpoint.endswith("/issues/7/comments"):
            field = extra[1]
            text = (
                Path(field[6:]).read_text(encoding="utf-8")
                if field.startswith("body=@")
                else field.split("=", 1)[1]
            )
            self.bodies.append(text)
            cid = 40 + len(self.bodies)
            self.posted.append({"id": cid, "body": text, "user": {"login": "boss"}, **APP})
            return {"id": cid, "html_url": f"{LINK}#issuecomment-{cid}"}
        if method == "GET" and "/issues/comments/" in endpoint:
            cid = int(endpoint.rsplit("/", 1)[1])
            return next(x for x in self.posted if x["id"] == cid)
        raise AssertionError((method, endpoint))


@pytest.fixture
def root(tmp_path, monkeypatch):
    (tmp_path / "agk.toml").write_text(SOLO, encoding="utf-8")
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "reviewers.yaml").write_text(ONE, encoding="utf-8")
    monkeypatch.setenv("AGK_STEWARD_CACHE", str(tmp_path / "state" / "memory.json"))
    monkeypatch.delenv("AGK_STEWARD_START", raising=False)
    monkeypatch.setenv("CLAUDE_CODE_REMOTE", "true")  # the steward runs in a cloud session
    monkeypatch.setenv("AGK_SESSION", "s1")
    monkeypatch.setattr(steward_owner.session, "repo_name", lambda root: REPO)
    records: list = []
    monkeypatch.setattr(
        steward_owner.steward,
        "record",
        lambda r, kind, text, gh: records.append((kind, text)) or (0, ["recorded"]),
    )
    gh = GitHub()
    monkeypatch.setattr(steward_owner.session, "gh", gh)
    return tmp_path, records, gh


def write(base: Path, name: str, text: str) -> Path:
    path = base / name
    path.write_bytes(text.encode("utf-8"))
    return path


def ask(base: Path, line: str, qid: str = "Q-7-1", minutes: float = 5):
    return steward_owner.ask_target(
        base, qid, "pr:7", ASK, write(base, f"line-{qid}.txt", line + "\n"),
        NOW - timedelta(minutes=minutes), "\n".join([*PARTS, *line.splitlines()]),
    )  # fmt: skip


def approve(base: Path, words: str = "Yes, go ahead.", qid: str = "Q-7-1"):
    return steward_owner.approve(base, qid, write(base, "said.txt", words + "\n"), AT, None, NOW)


def chat_comment(line: str, head: str = HEAD, quote: bool = True) -> dict:
    """An approval as `approve` posts it in a cloud session: app-marked, by the person."""
    quotes = [f'Owner said ({AT}): "Yes"'] if quote else []
    quotes.append(f'Asked (2026-11-22T03:55Z): "{ASK}" {LINK}#issuecomment-41 {head}')
    lines = line.splitlines()
    shown = lines.index("Shown:") if "Shown:" in lines else len(lines)
    body = "\n".join([*lines[:shown], *quotes, *lines[shown:], "Who: ProductOwner"])
    return {"id": 42, "user": {"login": "boss"}, "body": body, **APP}


def test_req066_an_app_marked_approval_with_the_quote_counts_in_solo_mode(root):
    """REQ-066: answer 2, the steward's spec approval, posted from a cloud session and marked
    with the agent app, carries the `Owner said` quote for the asked head: it counts (red on
    main: an app-marked approval counted for nothing)."""
    base, records, gh = root
    ask(base, f"Approve: {HEAD} SPEC-0062")
    code, lines = approve(base)
    assert code == 0, lines
    assert lines[0] == f"posted on #7: Approve: {HEAD} SPEC-0062"
    body = gh.bodies[-1].splitlines()
    assert body[-2] == f'Asked (2026-11-22T03:55Z): "{ASK}" {LINK}#issuecomment-41 {HEAD}'
    assert not any("does not count" in text for _, text in records)
    found = reviewers.approval_shas(gh.posted, [], ["boss"], agent_apps=["claude"], solo=True)
    assert found == {"SPEC-0062": [HEAD]}


@pytest.mark.parametrize("line", [CONFIRM, f"Approve: plan {HEAD}", f"Approve: design v1 {HEAD}"])
def test_req066_the_confirmation_and_sign_offs_count_from_the_chat(line):
    """REQ-066: answer 2, the `Confirmed:` text and the sign-off lines read the same way."""
    item = chat_comment(line)
    if line == CONFIRM:
        derived = reviewers.confirmed_comments([item], ["claude"], "boss")
        assert any(x["body"].startswith(f"Verdict: cleared {HEAD}") for x in derived[1:])
    elif line.startswith("Approve: plan"):
        assert reviewers.plan_approvals([item], ["boss"], ["claude"], True) == {HEAD}
    else:
        assert reviewers.design_approvals([item], ["boss"], ["claude"], True) == {
            ("design", "v1", HEAD)
        }


@pytest.mark.parametrize(
    "item",
    [
        chat_comment(f"Approve: {HEAD} SPEC-0062", quote=False),  # no `Owner said` quote
        chat_comment(f"Approve: {HEAD} SPEC-0062", head=MOVED),  # asked about another head
        {"id": 43, "user": {"login": "boss"}, "body": f"Approve: {HEAD} SPEC-0062", **APP},
        {**chat_comment(f"Approve: {HEAD} SPEC-0062"), "user": {"login": "someone"}},
    ],
)
def test_req066_without_the_quote_for_the_asked_head_it_does_not_count(item):
    """REQ-066: answer 2, any other app-marked approval still counts for nothing."""
    assert reviewers.approval_shas([item], [], ["boss"], agent_apps=["claude"], solo=True) == {}
    assert not reviewers.chat_yes(item, True, ["boss"])


def test_req066_team_mode_is_unchanged():
    """REQ-066: answer 5, `team`: each approver acts for themself; the quoted app-marked line
    counts for nothing, and neither does it with two people listed in solo mode."""
    item = chat_comment(f"Approve: {HEAD} SPEC-0062")
    assert reviewers.approval_shas([item], [], ["boss"], agent_apps=["claude"], solo=False) == {}
    two = ["boss", "lead"]
    assert reviewers.approval_shas([item], [], two, agent_apps=["claude"], solo=True) == {}
    assert reviewers.confirmed_comments([chat_comment(CONFIRM)], ["claude"], None) == [
        chat_comment(CONFIRM)
    ]


def test_req066_a_stale_yes_or_a_moved_head_is_refused_and_asked_again(root):
    """REQ-066: answer 6, a yes older than the `[flow] owner_wait_minutes` limit, or for a head
    that moved, posts nothing; a yes with a condition is not a yes."""
    base, _, gh = root
    (base / "agk.toml").write_text(SOLO + "[flow]\nowner_wait_minutes = 10\n", encoding="utf-8")
    ask(base, f"Approve: {HEAD} SPEC-0062", minutes=41)
    code, lines = approve(base)
    assert code == 2 and "owner_wait_minutes" in lines[0] and len(gh.bodies) == 1
    ask(base, f"Approve: {HEAD} SPEC-0062", qid="Q-7-2")
    gh.head = MOVED
    code, lines = approve(base, qid="Q-7-2")
    assert code == 2 and "head moved" in lines[0] and len(gh.bodies) == 2
    gh.head = HEAD
    ask(base, f"Approve: {HEAD} SPEC-0062", qid="Q-7-3")
    code, _ = approve(base, "Yes, but later", qid="Q-7-3")
    assert code == 2 and len(gh.bodies) == 3


# --- answer 3: the owner lift ------------------------------------------------------------------


def pull_of(sha: str = HEAD) -> dict:
    return {
        "number": 7, "body": "Brief: none\n", "changed_files": 0, "commits": 0,
        "head": {"sha": sha}, "draft": False, "mergeable_state": "clean", "labels": [],
    }  # fmt: skip


@pytest.fixture
def held(monkeypatch, tmp_path):
    """A pull request whose only hold is a protected class (rule 5), in a solo project."""
    (tmp_path / "agk.toml").write_text(SOLO, encoding="utf-8")
    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / "config" / "reviewers.yaml").write_text(ONE, encoding="utf-8")
    for name in ("unapproved", "approved_still_draft", "outside_author", "design_unapproved"):
        monkeypatch.setattr(merge_cleared, name, lambda *a, **k: False)
    monkeypatch.setattr(merge_cleared, "read_pages", lambda *a, **k: [])
    monkeypatch.setattr(merge_cleared, "protected_class", lambda files: "`kit`")
    monkeypatch.setattr(merge_cleared, "brief_correction_unmet", lambda *a, **k: None)
    return tmp_path


SIGNERS = merge_cleared.Signers(["claude"], True, "boss")  # the default branch's solo reading


def lifts(root: Path, comments: list, sha: str = HEAD, signers=SIGNERS):
    return merge_cleared.hold_list(
        REPO, 7, pull_of(sha), comments, ["boss"], [], root=root, signers=signers
    )


def test_req066_an_owner_lift_lifts_a_protected_class_hold(held):
    """REQ-066: answer 3, the steward's `Owner lift:` for the head lifts the owner-only hold;
    the conductor then merges through `merge_cleared.py` (principle 2's one path)."""
    with pytest.raises(merge_cleared.Held) as err:
        lifts(held, [])
    assert str(err.value).startswith("protected class")
    assert lifts(held, [chat_comment(LIFT)]) is None


@pytest.mark.parametrize(
    "comment",
    [
        chat_comment(LIFT, quote=False),
        chat_comment(f"Owner lift: #8 {HEAD}"),  # another pull request
        {**chat_comment(LIFT), "user": {"login": "someone"}},
    ],
)
def test_req066_an_owner_lift_not_in_its_form_lifts_nothing(held, comment):
    """REQ-066: answer 3, without the quote, for another pull request or by another login."""
    with pytest.raises(merge_cleared.Held):
        lifts(held, [comment])


def test_req066_an_owner_lift_for_a_moved_head_or_in_team_mode_lifts_nothing(held):
    """REQ-066: answers 5 and 6, a lift names one head; team mode keeps the owner's command."""
    with pytest.raises(merge_cleared.Held):
        lifts(held, [chat_comment(LIFT)], sha=MOVED)
    team = merge_cleared.Signers(["claude"], False, None)
    with pytest.raises(merge_cleared.Held):
        lifts(held, [chat_comment(LIFT)], signers=team)
    with pytest.raises(merge_cleared.Held):  # a malformed `agent_apps` lifts nothing
        lifts(held, [chat_comment(LIFT)], signers=merge_cleared.Signers(None, True, "boss"))


def test_req066_an_owner_lift_never_lifts_a_licence_widening(held, monkeypatch):
    """REQ-066: answer 3 names a protected class and a release; the other owner-only holds
    (a licence widening, an outside author) still wait for the owner's own command."""
    monkeypatch.setattr(merge_cleared, "protected_class", lambda files: None)
    monkeypatch.setattr(merge_cleared, "licence_widened", lambda files: True)
    with pytest.raises(merge_cleared.Held) as err:
        lifts(held, [chat_comment(LIFT)])
    assert str(err.value) == merge_cleared.LICENCE_HOLD


def test_req066_the_steward_guard_passes_the_lift_only_in_its_form(root):
    """REQ-066: answer 3, written only by `steward_owner.py`: the guard passes the lift from a
    file with the closing lines in solo mode with one person, and denies it typed inline."""
    import steward_guard  # in the test: a copied kit without `.claude/` still collects this file

    base, _, _ = root
    good = chat_comment(LIFT)["body"]
    assert steward_guard.body_problem(good, False, base) is None
    assert steward_guard.body_problem(good, True, base) is not None
    assert steward_guard.body_problem(LIFT, False, base) is not None


def test_req066_the_conductor_guard_never_posts_a_lift():
    """REQ-066: answer 3, no other session writes the lift line."""
    import conductor_guard

    command = f"gh api -X POST repos/{REPO}/issues/7/comments -f 'body={LIFT}'"
    assert conductor_guard.confirmed_denial(command) is not None


# --- answer 7: the class stays closed ----------------------------------------------------------


def test_req066_the_solo_cloud_path_never_hands_the_person_a_github_step(root, held):
    """REQ-066: answer 7, the solo path in a cloud session from the spec approval through the
    confirmation and the owner lift to the merge check: every step posts its own line and none
    prints a line to paste or a command for the person to run on GitHub."""
    base, _, gh = root
    (base / "agk.toml").write_text(SOLO + "[flow]\nauto_merge = true\n", encoding="utf-8")
    printed: list[str] = []
    for number, line in enumerate((f"Approve: {HEAD} SPEC-0062", CONFIRM, LIFT), start=1):
        ask(base, line, qid=f"Q-7-{number}")
        code, lines = approve(base, qid=f"Q-7-{number}")
        assert code == 0, lines
        printed += lines
    assert not any(x.startswith(("paste on", "run in your own terminal")) for x in printed)
    assert not any("--owner" in x or "merge_cleared" in x for x in printed)
    assert reviewers.approval_shas(gh.posted, [], ["boss"], agent_apps=["claude"], solo=True)
    assert lifts(held, gh.posted) is None


def test_req066_with_auto_merge_off_the_lift_says_once_the_owner_merges(root):
    """REQ-066: answer 5, `auto_merge` false: the lift is posted and the steward says the held
    merge still waits for the person's own command."""
    base, _, gh = root
    ask(base, LIFT)
    code, lines = approve(base)
    assert code == 0 and lines[0] == f"posted on #7: {LIFT}"
    assert sum("setting: [flow] auto_merge" in x for x in lines) == 1


def test_req066_the_ask_keeps_its_comment_id(root):
    """REQ-066: answer 1, the ask's comment id is kept so the posted line names it."""
    base, _, _ = root
    ask(base, f"Approve: {HEAD} SPEC-0062")
    state = json.loads(steward_owner.asks_file(base).read_text(encoding="utf-8"))
    assert state[-1]["comment"] == 41 and state[-1]["head"] == HEAD


# --- brief #2611 (ADR-1062): a chat yes is never spent on a workflow change ---------------------

WORKFLOW = {"filename": ".github/workflows/x.yml", "status": "modified"}
REFUSED = [
    "refused: a chat lift never merges a workflow change (setting: --line, SPEC-0039 rule 5)",
    "route: python3 scripts/agk/merge_cleared.py --pr 7 --owner",
    "route: /agk:workflow-apply 7",
]


def serve(monkeypatch, gh: GitHub, files: list | None, **pull) -> None:
    """Pull request #7 changes FILES (None: the listing cannot be read), with PULL's fields."""

    def answer(endpoint: str, *extra: str, method: str = "GET"):
        if method == "GET" and "/pulls/7/files?" in endpoint:
            gh.calls.append((method, endpoint, extra))
            return files
        found = gh(endpoint, *extra, method=method)
        return {**found, **pull} if endpoint.endswith("/pulls/7") else found

    monkeypatch.setattr(steward_owner.session, "gh", answer)


def file_reads(gh: GitHub) -> int:
    return sum("/pulls/7/files?" in endpoint for _, endpoint, _ in gh.calls)


@pytest.mark.parametrize("mode", ["solo", "team"])
@pytest.mark.parametrize(
    "files",
    [
        [WORKFLOW],
        [{"filename": "constitution/x.md", "status": "modified"}, WORKFLOW],
        [
            {
                "filename": "docs/x.yml",
                "status": "renamed",
                "previous_filename": ".github/workflows/x.yml",
            }
        ],
    ],
    ids=["a change", "beside another class", "a rename out of the folder"],
)
def test_req066_a_lift_of_a_workflow_change_is_refused_with_the_owners_route(
    root, monkeypatch, files, mode
):
    """REQ-066: brief #2611 answers 1 to 3 (red on main: asked, recorded and posted)."""
    base, records, gh = root
    (base / "agk.toml").write_text(SOLO.replace("solo", mode), encoding="utf-8")
    monkeypatch.delenv("AGK_SESSION")  # answer 3: no session is needed to be refused
    serve(monkeypatch, gh, files)
    assert ask(base, LIFT) == (2, REFUSED)
    assert records == [] and gh.bodies == [] and not steward_owner.asks_file(base).exists()


def test_req066_a_lift_beside_a_workflow_proposal_stands_with_one_note(root, monkeypatch):
    """REQ-066: brief #2611 answer 2, governance already fails while a proposal is on the head."""
    base, records, gh = root
    serve(monkeypatch, gh, [{"filename": ".agk/workflow-proposals/x.yml", "status": "added"}])
    code, lines = ask(base, LIFT)
    assert code == 0 and len(records) == 1 and len(gh.bodies) == 1
    notes = [x for x in lines if x.startswith("note:")]
    assert len(notes) == 1 and "/agk:workflow-apply 7" in notes[0]


def test_req066_the_install_pull_request_may_be_lifted(root, monkeypatch):
    """REQ-066: brief #2611 answer 2, `merge_cleared.py --setup` merges it as the person."""
    base, records, gh = root
    serve(monkeypatch, gh, [WORKFLOW], head={"sha": HEAD, "ref": "agk/install"})
    code, lines = ask(base, LIFT)
    assert code == 0 and len(records) == 1, lines


def test_req066_a_release_lift_is_asked_as_before(root, monkeypatch):
    """REQ-066: brief #2611 answer 2, one file listing and no note."""
    base, records, gh = root
    serve(monkeypatch, gh, [{"filename": "agk.toml", "status": "modified"}])
    code, lines = ask(base, LIFT)
    assert code == 0 and len(records) == 1 and file_reads(gh) == 1
    assert not any(x.startswith(("note:", "route:")) for x in lines)


def test_req066_a_lift_whose_files_cannot_be_read_is_refused(root, monkeypatch):
    """REQ-066: brief #2611 answer 2, never an ask on a guess."""
    base, records, gh = root
    serve(monkeypatch, gh, None)
    assert ask(base, LIFT) == (2, ["refused: the target cannot be read (setting: --target)"])
    assert records == [] and gh.bodies == []


def test_req066_a_lift_of_a_closed_pull_request_reads_no_file(root, monkeypatch):
    """REQ-066: brief #2611 answer 2, refused as before, before any file read."""
    base, _, gh = root
    serve(monkeypatch, gh, [WORKFLOW], state="closed")
    code, lines = ask(base, LIFT)
    assert code == 2 and "the target is closed" in lines[0] and file_reads(gh) == 0


@pytest.mark.parametrize(
    "line",
    [
        CONFIRM,
        f"Approve: {HEAD} SPEC-0062",
        f"Approve: plan {HEAD}",
        "Maintainer answer: Q-7-1 yes",
        f"Maintainer answer: accept {HEAD}",
    ],
)
def test_req066_the_other_forms_never_read_the_files_of_a_workflow_change(root, monkeypatch, line):
    """REQ-066: brief #2611 answer 3, `--line`: only the lift form gains the read."""
    base, _, gh = root
    serve(monkeypatch, gh, [WORKFLOW])
    code, lines = ask(base, line)
    assert code == 0, lines
    assert file_reads(gh) == 0


def test_req066_personal_mode_refuses_a_lift_as_before(root, monkeypatch):
    """REQ-066: brief #2611 answer 3, `[personal]`: no pull request, so no lift and no read."""
    base, records, gh = root
    monkeypatch.setattr(steward_owner, "personal_table", lambda r: {"forge": "files"})
    code, lines = steward_owner.ask_target(
        base, "Q-7-1", "SPEC-0062", ASK, write(base, "line.txt", LIFT + "\n"), NOW,
        "\n".join([*PARTS, LIFT]),
    )  # fmt: skip
    assert code == 2 and "not a line this command writes" in lines[0]
    assert records == [] and gh.calls == []


def test_req066_the_ask_and_the_merge_read_one_list_of_unlifted_classes():
    """REQ-066: brief #2611 answer 6, the class stays closed: one tuple, one reader, and every
    entry a protected class of the merge."""
    import common

    assert merge_cleared.CHAT_UNLIFTED is common.CHAT_UNLIFTED
    assert merge_cleared.chat_unlifted is steward_owner.chat_unlifted is common.chat_unlifted
    assert ".github/workflows/" in common.CHAT_UNLIFTED
    assert set(common.CHAT_UNLIFTED) <= set(merge_cleared.PROTECTED)


# --- brief #2229 (ADR-0920): the person chooses at setup how they approve ---------------------

GITHUB = SOLO + '[steward]\napprovals = "github"\n'


def test_req069_under_github_a_chat_post_does_not_count_and_approve_prints_it(root, monkeypatch):
    """REQ-069: brief #2229 answer 1, `approvals = "github"`: a valid chat post counts for nothing
    and `approve` prints the line to paste instead of posting it (red on main: it counts)."""
    base, _, gh = root
    (base / "agk.toml").write_text(GITHUB, encoding="utf-8")
    monkeypatch.setattr(reviewers, "chat_here", lambda: False)
    item = chat_comment(f"Approve: {HEAD} SPEC-0062")
    assert not reviewers.chat_yes(item, True, ["boss"])
    assert reviewers.approval_shas([item], [], ["boss"], agent_apps=["claude"], solo=True) == {}
    ask(base, f"Approve: {HEAD} SPEC-0062")
    code, lines = approve(base)
    assert code == 0 and lines[0] == f"paste on #7 ({LINK}):" and len(gh.bodies) == 1


@pytest.mark.parametrize("table", ["", '[steward]\napprovals = "chat"\n'])
def test_req069_under_chat_or_absent_the_chat_post_counts(table):
    """REQ-069: brief #2229 answer 4, `"chat"` and an absent key (Q-2229-1) read as ADR-0908."""
    assert reviewers.chat_approvals({"review_mode": "solo", **tomllib.loads(table)})
    assert reviewers.chat_yes(chat_comment(f"Approve: {HEAD} SPEC-0062"), True, ["boss"], True)


@pytest.mark.parametrize("value", ['"slack"', "true", '["chat"]', "1"])
def test_req069_a_bad_approvals_value_is_refused_naming_the_setting(tmp_path, value):
    """REQ-069: brief #2229 answer 4, any other value is refused naming `steward.approvals`."""
    import config

    (tmp_path / "agk.toml").write_text(f"[steward]\napprovals = {value}\n", encoding="utf-8")
    with pytest.raises(config.StewardSettingError) as err:
        config.steward_settings(tmp_path)
    assert "setting: steward.approvals" in str(err.value) and value not in str(err.value)
    assert not reviewers.chat_approvals({"steward": {"approvals": value}})
    (tmp_path / "agk.toml").write_text("", encoding="utf-8")
    assert config.steward_settings(tmp_path)["approvals"] == "chat"


def test_req069_under_github_no_reader_counts_a_steward_post(held, monkeypatch):
    """REQ-069: brief #2229 answer 6, the class stays closed: every reader of a steward-posted
    approval goes through `chat_yes`, and under `"github"` none counts it."""
    monkeypatch.setattr(reviewers, "chat_here", lambda: False)
    approve_item = chat_comment(f"Approve: {HEAD} SPEC-0062")
    found = reviewers.approval_shas([approve_item], [], ["boss"], agent_apps=["claude"], solo=True)
    assert found == {}
    assert reviewers.plan_approvals([chat_comment(f"Approve: plan {HEAD}")], ["boss"], ["claude"],
                                    True) == set()  # fmt: skip
    confirmed = reviewers.confirmed_comments([chat_comment(CONFIRM)], ["claude"], "boss")
    assert not any(x["body"].startswith("Verdict:") for x in confirmed[1:])
    github = merge_cleared.Signers(["claude"], True, "boss", False)
    with pytest.raises(merge_cleared.Held):
        lifts(held, [chat_comment(LIFT)], signers=github)
    rules = merge_cleared.Rules(tomllib.loads(GITHUB), {"verdict_authors": ["boss"]}, [], [], [])
    assert merge_cleared.signers_of(rules).chat is False


def test_req069_setup_asks_how_the_person_approves_only_in_solo_mode(tmp_path):
    """REQ-069: brief #2229 answer 2, the solo answer adds the approval question; its answer is a
    `Setup:` entry and an `--approvals` word in the install command; team mode never asks."""
    import steward

    _, lines = steward.setup_lines(tmp_path, False, None, "alone")
    assert f"ask: {steward.APPROVALS_QUESTION}" in lines
    assert not any(x.startswith("run: ") for x in lines)
    _, lines = steward.setup_lines(tmp_path, False, None, "alone", "on GitHub myself")
    assert 'Setup: approvals: github because the person said "on GitHub myself"' in lines
    assert lines[-1].endswith("--solo --approvals github")
    _, lines = steward.setup_lines(tmp_path, False, None, "with a team")
    assert not any(steward.APPROVALS_QUESTION in x for x in lines)


def test_req069_init_writes_the_choice_under_steward(tmp_path):
    """REQ-069: brief #2229 answer 2, `init.py --approvals chat|github` writes `[steward]`."""
    import init

    rest, setup = init.setup_args(["x", "--approvals", "github"])
    assert rest == ["x"] and setup == {"approvals": "github"}
    with pytest.raises(init.Refusal, match="setting: steward.approvals"):
        init.setup_args(["--approvals", "slack"])
    items = {
        "agk.toml": b'review_mode = "team"\n',
        "config/reviewers.yaml": b"version: 1\n",
        "docs/adr/0001-x.md": b"# x\n",
    }
    init.apply_setup(items, {"approvals": "chat"})
    assert tomllib.loads(items["agk.toml"].decode())["steward"] == {"approvals": "chat"}
