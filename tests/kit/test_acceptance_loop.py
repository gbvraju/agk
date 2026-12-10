"""The acceptance record has a writer and an owner's yes (brief #2420, ADR-1005, amendment 312;
SPEC-0051 rules 3 and 6; REQ-058 AC3).

`check_acceptance.py draft <slug>` prints the record rule 3 asks for, which the check passes as
`proposed`, and refuses naming the rule and never a value; the steward's `line_form` takes
`Approve: acceptance <slug> <head>` pinned to the head; in solo mode the steward's post of the
person's recorded chat yes counts for `acceptance_heads`; every `Approve:` form a check reads has
an ask path; and the `accept` skill names `draft` and the check. Invented data only (example.com),
fixtures in `tmp_path`, no network.
"""

from __future__ import annotations

import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "agk"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import reviewers  # noqa: E402
import steward_owner  # noqa: E402
from test_check_acceptance import (  # noqa: E402
    ANSWER,
    HIDDEN,
    OWNER,
    REL,
    SCRIPT,
    SLUG,
    SOLO_TOML,
    comment,
    commit,
    confirmed,
    discovery,
    git,
    people,
    saved,
    write,
)

HEAD = "a" * 40
MOVED = "b" * 40
LINK = "https://example.com/acme/widgets/pull/7"
APP = {"performed_via_github_app": {"slug": "claude"}}
SKILL = ROOT / "skills" / "accept" / "SKILL.md"


def run(root: Path, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(SCRIPT), *args, "--root", str(root)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        cwd=cwd or root,
    )


def refused(result: subprocess.CompletedProcess, rule: int, name: str) -> None:
    lines = result.stdout.strip().splitlines()
    assert result.returncode == 1, result.stdout + result.stderr
    assert len(lines) == 1, result.stdout
    assert lines[0].startswith(f"FAIL acceptance: rule {rule}: {name}: "), lines[0]
    for word in HIDDEN:
        assert word not in result.stdout + result.stderr


def test_req058_ac3_draft_prints_a_record_the_check_passes_as_proposed(tmp_path: Path):
    """REQ-058 AC3: answer 2, the draft is rule 3's record, one goal quoting the whole answer,
    `not met`; it writes nothing, and saved as the record it passes the check (red on main:
    `draft` was a usage error)."""
    digest = discovery(tmp_path, ANSWER)
    done = run(tmp_path, "draft", SLUG)
    assert done.returncode == 0, done.stdout + done.stderr
    assert not (tmp_path / "docs" / "acceptance").exists()
    lines = done.stdout.splitlines()
    assert lines[0] == "# Acceptance: Example signup"
    assert f"- Discovery: docs/discovery/{SLUG}.md" in lines
    assert f"- Success digest: {digest}" in lines
    assert "- Status: proposed" in lines and "## Goals" in lines
    assert f'- G-1: "{ANSWER}" -> not met' in lines
    write(tmp_path, done.stdout)
    assert run(tmp_path).stdout == "ok acceptance (1 records)\n"
    assert run(tmp_path, "status").stdout == f"{SLUG} proposed\n"


@pytest.mark.parametrize("case", ["not-a-slug", "missing", "broken", "open"])
def test_req058_ac3_draft_refuses_naming_the_rule_and_never_the_answer(tmp_path: Path, case: str):
    """REQ-058 AC3: answer 2, a name that is no slug, a missing or failing discovery document
    and an open answer are refused naming the rule and the file, never a value."""
    if case == "open":
        discovery(tmp_path, None)
    elif case == "broken":
        discovery(tmp_path, ANSWER)
        path = tmp_path / "docs" / "discovery" / f"{SLUG}.md"
        path.write_text(path.read_text(encoding="utf-8").replace("ten a day", "nine"), "utf-8")
    slug = "Quokka_Signup" if case == "not-a-slug" else SLUG
    done = run(tmp_path, "draft", slug)
    rule, name = {"not-a-slug": (3, "docs/acceptance"), "missing": (3, REL)}.get(case, (2, REL))
    refused(done, rule, name)
    assert "Quokka_Signup" not in done.stdout


@pytest.mark.parametrize("args", [["draft"], ["draft", SLUG, "--comments", "x.json"]])
def test_req058_ac3_draft_takes_one_slug_and_the_root_only(args: list[str]):
    """REQ-058 AC3: answer 2, `draft <slug> [--root DIR]`; anything else is a usage error."""
    done = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, timeout=60, cwd=ROOT
    )
    assert done.returncode == 2 and done.stderr.startswith("usage: check_acceptance.py")


def test_req058_ac3_the_steward_asks_the_acceptance_line_pinned_to_the_head():
    """REQ-058 AC3: answer 4, `line_form` takes the line for the asked head and refuses another
    (red on main: `not a line this command writes`)."""
    line = f"Approve: acceptance {SLUG} {HEAD}"
    assert steward_owner.line_form(ROOT, "Q-7-1", line, HEAD) == "signoff"
    assert steward_owner.line_form(ROOT, "Q-7-1", line, MOVED) is None


def chat_yes_comment(line: str, login: str = OWNER, asked: str = HEAD, quote: bool = True):
    """The steward's post of the person's recorded chat yes, as `approve` writes it."""
    said = ['Owner said (2026-12-10T10:48Z): "Yes"'] if quote else []
    ask = f'Asked (2026-12-10T10:40Z): "Shall I accept it?" {LINK}#issuecomment-41 {asked}'
    body = "\n".join([line, *said, ask, "Who: ProductOwner"])
    return {"id": 42, "user": {"login": login}, "body": body, **APP}


@pytest.fixture
def chat(monkeypatch):
    monkeypatch.setattr(reviewers, "chat_here", lambda: True)


def heads(items, approvers=(OWNER,), slug: str = SLUG) -> set[str]:
    return reviewers.acceptance_heads(list(items), list(approvers), slug, ["claude"], OWNER, True)


def test_req058_ac3_solo_the_recorded_chat_yes_counts(chat):
    """REQ-058 AC3: answer 5 (amendment 312 item 2), the steward's post of the person's recorded
    yes counts in solo mode, though GitHub marks it with the agent app (red on main)."""
    assert heads([chat_yes_comment(f"Approve: acceptance {SLUG} {HEAD}")]) == {HEAD}


@pytest.mark.parametrize(
    "item",
    [
        chat_yes_comment(f"Approve: acceptance {SLUG} {HEAD}", login="someone-else"),
        chat_yes_comment(f"Approve: acceptance {SLUG} {HEAD}", quote=False),
        chat_yes_comment(f"Approve: acceptance {SLUG} {HEAD}", asked=MOVED),
        chat_yes_comment(f"Approve: acceptance another-slug {HEAD}"),
        {**comment(f"Approve: acceptance {SLUG} {HEAD}"), **APP},
    ],
    ids=["unlisted", "no-quote", "other-head", "other-slug", "agent-app-line"],
)
def test_req058_ac3_solo_anything_else_counts_for_nothing(chat, item):
    """REQ-058 AC3: answer 5, an unlisted login, a post without the quote, for another head or
    slug, or a bare line by an agent app is not the person's yes."""
    assert heads([item]) == set()


def test_req058_ac3_solo_two_people_or_team_mode_read_no_chat_yes(chat):
    """REQ-058 AC3: answer 6, with two people or in team mode the chat yes is never counted."""
    item = chat_yes_comment(f"Approve: acceptance {SLUG} {HEAD}")
    assert heads([item], approvers=(OWNER, "second")) == set()
    assert reviewers.acceptance_heads([item], [OWNER], SLUG, ["claude"], None, False) == set()


def test_req058_ac3_solo_the_confirmation_still_counts(chat):
    """REQ-058 AC3: answer 5, a person's `Confirmed:` comment counts as before."""
    item = comment(confirmed(HEAD, f"Approve: acceptance {SLUG} {HEAD}"))
    assert heads([item]) == {HEAD}


def test_req058_ac3_the_check_counts_the_solo_chat_yes(tmp_path: Path):
    """REQ-058 AC3: answer 5 end to end, `check_acceptance.py --comments` passes an accepted
    record on the steward's post of the recorded yes for the proposed head."""
    people(tmp_path, SOLO_TOML + 'agent_apps = ["claude"]\n')
    discovery(tmp_path, ANSWER)
    text = run(tmp_path, "draft", SLUG).stdout
    write(tmp_path, text)
    git(tmp_path, "init", "-q")
    head = commit(tmp_path)
    write(tmp_path, text.replace("- Status: proposed", "- Status: accepted"))
    commit(tmp_path)
    yes = chat_yes_comment(f"Approve: acceptance {SLUG} {head}", asked=head)
    done = run(tmp_path, "--comments", saved(tmp_path, yes))
    assert (done.returncode, done.stdout) == (0, "ok acceptance (1 records)\n"), done.stderr


# Answer 9: an example line for each `Approve:` reader of `reviewers.py`. A reader added
# without an entry here fails, and each line must be one the steward can ask and post.
LINES = {
    "APPROVE": f"Approve: {HEAD} SPEC-0051",
    "APPROVE_SHORT": f"Approve: {HEAD} SPEC-0051",  # the steward always pins the head
    "APPROVE_ACCEPTANCE": f"Approve: acceptance {SLUG} {HEAD}",
    "APPROVE_INVENTORY": f"Approve: inventory {HEAD}",
    "APPROVE_DESIGN": f"Approve: design v1 {HEAD}",
    "APPROVE_PLAN": f"Approve: plan {HEAD}",
    "APPROVE_SCOPE": f"Approve: scope SC-1 {HEAD}",
}


def test_req058_ac3_every_approve_form_a_check_reads_has_an_ask_path():
    """REQ-058 AC3: answer 9, the class stays closed: each `Approve:` reader has a line the
    steward's `line_form` accepts for the asked head, and the line is the reader's form."""
    readers = {
        name: value
        for name, value in vars(reviewers).items()
        if name.startswith("APPROVE") and isinstance(value, re.Pattern)
    }
    assert set(readers) == set(LINES)
    for name, line in LINES.items():
        bare = line if name != "APPROVE_SHORT" else "Approve: SPEC-0051"
        assert readers[name].fullmatch(bare), name
        assert steward_owner.line_form(ROOT, "Q-7-1", line, HEAD), name


def test_req058_ac3_the_accept_skill_names_the_draft_and_the_check():
    """REQ-058 AC3: answer 3, the skill runs `draft` and the check, opens the record as
    `proposed`, leaves the yes to the owner and names no kit term to the owner."""
    text = SKILL.read_text(encoding="utf-8")
    head = text.split("---")[1]
    assert "name: accept" in head and "disable-model-invocation: true" in head
    assert "check_acceptance.py draft" in text and "docs/acceptance/" in text
    assert "python3 scripts/agk/check_acceptance.py" in text
    assert "- Status: proposed" in text and "never the session's" in text
    assert "steward_owner.py ask" in text


def test_req058_ac3_the_mapped_tests_name_this_file():
    """REQ-058 AC3: answer 10, the `[[testing.map]]` entries of the three scripts run it."""
    import tomllib

    entries = tomllib.loads((ROOT / "agk.toml").read_text(encoding="utf-8"))["testing"]["map"]
    for code in ("check_acceptance.py", "steward_owner.py", "reviewers.py"):
        named = [e for e in entries if e.get("code") == f"scripts/agk/{code}"]
        assert named and all("tests/kit/test_acceptance_loop.py" in e["tests"] for e in named)


def test_req058_ac3_the_record_path_is_the_check_folder():
    """REQ-058 AC3: answer 3, the skill saves the draft where the check reads it."""
    assert REL == f"docs/acceptance/{SLUG}.md"
    assert "docs/acceptance/<slug>.md" in SKILL.read_text(encoding="utf-8")
