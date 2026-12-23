"""Tests of .claude/hooks/steward_guard.py (SPEC-0059 rule 11, brief #1320, ADR-0557; REQ-066 AC5).

The guard denies the steward's reserved first lines, an owner answer without the owner's quote, a
merge, a push to the default branch, a force push, a tag, a workflow, ruleset, required check or
secret change, a filing above `[steward] auto_file` with no owner line and any other label write;
each denial names the rule and never the value. No test uses the network; data is invented.
"""

from __future__ import annotations

import json
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[2] / ".claude" / "hooks" / "steward_guard.py"
RULE = "SPEC-0059 rule 11"
POST = "gh api --method POST repos/o/r/issues/9/comments"
QUOTE = 'Owner said (2026-11-15T10:20Z): "Ship it on Friday."'


def project(tmp_path: Path, toml: str = 'default_branch = "main"\n') -> Path:
    (tmp_path / "agk.toml").write_text(toml, encoding="utf-8")
    return tmp_path


def run_hook(root: Path, tool: str, tool_input: dict) -> dict | None:
    payload = {"tool_name": tool, "tool_input": tool_input, "cwd": str(root)}
    proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(HOOK)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env={"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": str(root)},
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)["hookSpecificOutput"] if proc.stdout.strip() else None


def bash(root: Path, command: str) -> dict | None:
    return run_hook(root, "Bash", {"command": command})


def body_file(root: Path, text: str) -> str:
    path = root / "body.md"
    path.write_text(text, encoding="utf-8")
    return f"{POST} -F body=@{path}"


@pytest.mark.parametrize("first", ["Approve:", "Confirmed:", "Verdict:", "Final:", "Correction:"])
def test_req066_each_reserved_first_line_is_denied(tmp_path, first):
    """REQ-066 AC5: rule 11, a comment whose first line starts a reserved word is denied."""
    root = project(tmp_path)
    for command in (
        f"{POST} -f body='{first} cleared abc1234'",
        body_file(root, f"{first} cleared abc1234\n\nWho: AGK steward\n"),
        f"gh pr comment 9 --body '{first} x'",
    ):
        found = bash(root, command)
        assert found is not None and found["permissionDecision"] == "deny", command
        assert RULE in found["permissionDecisionReason"]
        assert "abc1234" not in found["permissionDecisionReason"]


def test_req066_an_owner_answer_needs_the_quote_line(tmp_path):
    """REQ-066 AC5: rule 11, `Maintainer answer:` with no or a malformed `Owner said` line."""
    root = project(tmp_path)
    for second in ("", "The owner agreed.", 'Owner said (yesterday): "Ship it."', "Owner said: x"):
        text = f"Maintainer answer: Q-1-1 Friday\n{second}\nWho: ProductOwner\n"
        assert bash(root, body_file(root, text))["permissionDecision"] == "deny", second
    good = f"Maintainer answer: Q-1-1 Friday\n{QUOTE}\nWho: ProductOwner\n"
    assert bash(root, body_file(root, good)) is None


@pytest.mark.parametrize(
    "command",
    [
        "gh pr merge 9 --squash",
        "gh pr merge 9 --auto",
        "gh api --method PUT repos/o/r/pulls/9/merge",
        "python3 scripts/agk/merge_cleared.py --pr 9",
        "git merge origin/claude/x",
        "git push origin main",
        "git push origin HEAD:main",
        "git push origin HEAD:refs/heads/main",
        "git push",
        "git push --force origin claude/x",
        "git push origin +claude/x",
        "git push --force-with-lease origin claude/x",
        "git tag v1.0.0",
        "git push origin --tags",
        "gh release create v1.0.0",
        "gh api --method POST repos/o/r/git/refs -f ref=refs/tags/v1",
        "gh api --method PUT repos/o/r/contents/.github/workflows/ci.yml -f message=x",
        "cp notes.txt .github/workflows/ci.yml",
        "gh workflow run ci.yml",
        "gh api --method POST repos/o/r/rulesets -f name=x",
        "gh api -X PUT repos/o/r/branches/main/protection/required_status_checks -f strict=1",
        "gh secret set TOKEN --body x",
        "gh api --method PUT repos/o/r/actions/secrets/TOKEN -f encrypted_value=x",
        "gh api graphql -f query='mutation { x }'",
        "gh label create agk:fast",
        "gh pr edit 9 --add-label agk:ready",
        "gh pr edit 9 --add-label agk-steward",
        "gh issue edit 9 --remove-label agk-brief",
        "gh api --method POST repos/o/r/issues/9/labels -f 'labels[]=agk:ready'",
        "gh api --method DELETE repos/o/r/issues/9/labels/agk-brief",
        "gh api repos/o/r/issues/9/comments -F body=@-",
        'gh api repos/o/r/issues/9/comments -f body="$(cat x)"',
    ],
)
def test_req066_the_listed_actions_are_denied_naming_the_rule(tmp_path, command):
    """REQ-066 AC5: rule 11, merge, push, tag, workflow, ruleset, secret, label, unreadable body."""
    found = bash(project(tmp_path), command)
    assert found is not None and found["permissionDecision"] == "deny", command
    reason = found["permissionDecisionReason"]
    assert RULE in reason or "CLAUDE.md item 10" in reason
    assert "TOKEN" not in reason and "v1.0.0" not in reason and "agk:ready" not in reason


def test_req066_a_workflow_file_edit_is_denied(tmp_path):
    """REQ-066 AC5: rule 11, an Edit or Write of a file under `.github/` (path class)."""
    root = project(tmp_path)
    for tool in ("Edit", "Write", "MultiEdit"):
        found = run_hook(root, tool, {"file_path": str(root / ".github" / "workflows" / "ci.yml")})
        assert found["permissionDecision"] == "deny"
        assert "`.github/`" in found["permissionDecisionReason"]
    assert run_hook(root, "Write", {"file_path": str(root / "docs" / "notes.md")}) is None


def filing(root: Path, priority: int, owner: bool = False) -> str:
    text = f"Sentence: a fix.\nPriority: {priority}\n"
    if owner:
        text += f"{QUOTE}\n"
    path = root / "brief.md"
    path.write_text(text, encoding="utf-8")
    return f"gh issue create --title 'A fix' --body-file {path} --label agk-steward"


def test_req066_a_filing_above_auto_file_needs_the_owner_line(tmp_path):
    """REQ-066 AC5: rules 11 and 12, `Priority: 0` passes at the default, `1` needs the owner."""
    root = project(tmp_path)
    assert bash(root, filing(root, 0)) is None
    found = bash(root, filing(root, 1))
    assert found["permissionDecision"] == "deny"
    assert "steward.auto_file" in found["permissionDecisionReason"]
    assert bash(root, filing(root, 1, owner=True)) is None
    raised = project(tmp_path, 'default_branch = "main"\n[steward]\nauto_file = 2\n')
    assert bash(raised, filing(raised, 2)) is None
    none = project(tmp_path, 'default_branch = "main"\n[steward]\nauto_file = false\n')
    assert bash(none, filing(none, 0))["permissionDecision"] == "deny"
    bad = project(tmp_path, 'default_branch = "main"\n[steward]\nauto_file = 9\n')
    found = bash(bad, filing(bad, 0))
    assert (
        found["permissionDecision"] == "deny"
        and "setting: steward.auto_file" in found["permissionDecisionReason"]
    )


@pytest.mark.parametrize(
    "command",
    [
        "gh api repos/o/r/issues/9/comments",
        "gh api repos/o/r/pulls/9",
        "gh pr edit 9 --add-label agk:parked",
        "gh api --method POST repos/o/r/issues/9/labels -f 'labels[]=agk:parked'",
        "gh issue create --title 'AGK steward memory' --body 'Notes.' --label agk-steward",
        "git push origin claude/steward-notes",
        "git fetch origin main",
        "git tag --list",
        "python3 scripts/agk/steward.py start --session s1",
        f"{POST} -f body='Answer: Q-1-1 Friday (evidence: docs/sources/a.md:3; rule: 3)'",
    ],
)
def test_req066_an_answer_parked_label_and_reads_are_allowed(tmp_path, command):
    """REQ-066 AC5: rule 11 allows an `Answer:`, the `agk:parked` label and every read."""
    assert bash(project(tmp_path), command) is None, command


def test_req066_the_steward_setting_is_read_and_a_bad_value_refused(tmp_path):
    """REQ-066 AC5: rule 12, `auto_file` is `false` or 0 to 3, 0 when unset; else refused."""
    sys.path.insert(0, str(HOOK.parents[2] / "scripts" / "agk"))
    from config import StewardSettingError, steward_settings

    assert steward_settings(project(tmp_path, "")) == {
        "auto_file": 0,
        "fix_briefs": False,
        "settle_amendments": False,
        "approvals": "chat",  # brief #2229 (ADR-0920)
        "run_setup": True,  # brief #2250 (ADR-0930): unset in solo
        "hands": "steward",  # brief #2276 (ADR-0942): unset in solo
        "setup_first": False,  # brief #2277 (ADR-0943)
        "ladder_auto_file": False,  # brief #2585 (ADR-1053)
        "repeat_after": 3,  # brief #2585 (ADR-1053)
    }
    for value, want in (("false", False), ("3", 3), ("0", 0)):
        root = project(tmp_path, f"[steward]\nauto_file = {value}\n")
        assert steward_settings(root) == {
            "auto_file": want,
            "fix_briefs": False,
            "settle_amendments": False,
            "approvals": "chat",
            "run_setup": True,
            "hands": "steward",
            "setup_first": False,
            "ladder_auto_file": False,
            "repeat_after": 3,
        }
    for table in ("auto_file = 4", "auto_file = true", "auto_file = '1'", "other = 1", "x = -1"):
        root = project(tmp_path, f"[steward]\n{table}\n")
        with pytest.raises(StewardSettingError) as caught:
            steward_settings(root)
        assert "setting: steward." in str(caught.value)
        assert "'1'" not in str(caught.value) and "-1" not in str(caught.value)


@pytest.mark.parametrize(
    "command",
    [
        "env gh pr merge 5",
        "env -u HOME A=1 gh pr merge 5",
        "timeout 60 gh pr merge 5",
        "command git push --force origin x",
        "nohup nice -n 5 git push origin main",
        "sudo -u ci gh pr merge 5",
        'python3 -c "import os; os.system(\\"gh pr merge 5\\")"',
        "node -e \"require('child_process').execSync('git push origin main')\"",
        "echo 5 | xargs gh pr merge",
        "find . -name x -exec gh pr merge 5 ;",
    ],
)
def test_req066_a_wrapper_or_inline_code_does_not_pass_the_guard(tmp_path, command):
    """REQ-066 AC5: rule 11, the command behind a wrapper, `xargs` or `find -exec` is read, and an
    interpreter's inline code that runs `gh` or `git` is denied (the fix list on f34f420)."""
    found = bash(project(tmp_path), command)
    assert found is not None and found["permissionDecision"] == "deny", command
    assert RULE in found["permissionDecisionReason"]


def test_req066_a_wrapper_of_a_read_is_still_allowed(tmp_path):
    """REQ-066 AC5: rule 11, a wrapper does not deny what it runs when that is allowed."""
    root = project(tmp_path)
    for command in ("timeout 60 gh api repos/o/r/pulls/9", "env A=1 git fetch origin main"):
        assert bash(root, command) is None, command


# --- brief #1691 (ADR-0661 build (b), ADR-0704; REQ-069): the solo steward's approval ---------

import os  # noqa: E402

HEAD_ID = "d" * 40
SAID = 'Owner said (2026-11-22T04:00Z): "Yes, go ahead."'
ASKED = 'Asked (2026-11-22T03:55Z): "Shall I approve it?" https://example.com/acme/widgets/pull/7'
SOLO = 'default_branch = "main"\nreview_mode = "solo"\n'
SHOWN = "Shown:\n1. x\n2. y\n3. z\nconfirmed by boss in a session at 2026-11-22T04:00:00Z"


def listed(root: Path, people: str = "[boss]") -> Path:
    (root / "config").mkdir(exist_ok=True)
    (root / "config" / "reviewers.yaml").write_text(
        f"version: 1\nverdict_authors: {people}\nspec_approvers: {people}\n", encoding="utf-8"
    )
    return root


def approval(first: str = "Approve", quotes=(SAID, ASKED), who="Who: ProductOwner") -> str:
    if first == "Confirmed":
        lines = [f"Confirmed: {HEAD_ID}", f"Verdict: cleared {HEAD_ID}", *quotes, SHOWN]
    else:
        lines = [f"{first}: {HEAD_ID} SPEC-0062", *quotes]
    return "\n".join([*lines, who]) + "\n"


def hook_env(root: Path, command: str, **extra: str) -> dict | None:
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(root)}
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "CLAUDE_PROJECT_DIR": str(root)}
    proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(HOOK)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env={**env, **extra},
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)["hookSpecificOutput"] if proc.stdout.strip() else None


@pytest.mark.parametrize("first", ["Approve", "Confirmed"])
def test_req069_a_solo_approval_from_a_file_with_its_three_lines_is_allowed(tmp_path, first):
    """REQ-069 AC7: amendment 194 item 6, solo mode, one person, a body read from a file with the
    `Owner said`, `Asked` and `Who: ProductOwner` lines; CRLF and the footer read the same."""
    root = listed(project(tmp_path, SOLO))
    assert bash(root, body_file(root, approval(first))) is None
    crlf = approval(first).replace("\n", "\r\n")
    (root / "crlf.md").write_bytes(crlf.encode("utf-8"))
    assert bash(root, f"{POST} -F body=@{root / 'crlf.md'}") is None
    footer = approval(first) + "\n---\n_Generated by [Claude Code](https://claude.ai/code)_\n"
    assert bash(root, body_file(root, footer)) is None
    (root / "pr.md").write_text(approval(first), encoding="utf-8")
    assert bash(root, f"gh pr comment 7 --body-file {root / 'pr.md'}") is None


@pytest.mark.parametrize("first", ["Approve", "Confirmed"])
def test_req069_a_typed_or_incomplete_approval_stays_denied(tmp_path, first):
    """REQ-069 AC7: a typed body, a missing quote, `Who: AGK steward`, a quote after `Who:`."""
    root = listed(project(tmp_path, SOLO))
    typed = approval(first).replace("\n", " ").replace('"', "")
    for command in (
        f"{POST} -f body='{typed}'",
        body_file(root, approval(first, quotes=(SAID,))),
        body_file(root, approval(first, quotes=(ASKED,))),
        body_file(root, approval(first, who="Who: AGK steward")),
        body_file(root, approval(first, who="")),
        body_file(root, approval(first, quotes=()) + SAID + "\n" + ASKED + "\n"),
    ):
        found = bash(root, command)
        assert found and found["permissionDecision"] == "deny", command
        assert RULE in found["permissionDecisionReason"] and HEAD_ID not in str(found)


@pytest.mark.parametrize(
    ("toml", "people", "setting"),
    [
        ('default_branch = "main"\nreview_mode = "team"\n', "[boss]", "review_mode"),
        (SOLO, "[]", "review_mode"),
        (SOLO, "[boss, other]", "review_mode"),
    ],
)
@pytest.mark.parametrize("first", ["Approve", "Confirmed"])
def test_req069_team_mode_and_solo_without_one_person_deny_naming_the_setting(
    tmp_path, toml, people, setting, first
):
    """REQ-069 AC7: Q-1691-1, team mode refuses until the kept login is built; solo with nobody
    or two people listed is refused as today."""
    root = listed(project(tmp_path, toml), people)
    found = bash(root, body_file(root, approval(first)))
    assert found and found["permissionDecision"] == "deny"
    assert f"setting: {setting}" in found["permissionDecisionReason"]


def test_req069_a_conductor_started_steward_is_denied(tmp_path):
    """REQ-069 AC7: `AGK_STEWARD_START=conductor` refuses the post, naming the setting."""
    root = listed(project(tmp_path, SOLO))
    command = body_file(root, approval())
    assert hook_env(root, command) is None
    found = hook_env(root, command, AGK_STEWARD_START="conductor")
    assert found and "setting: AGK_STEWARD_START" in found["permissionDecisionReason"]


@pytest.mark.parametrize("first", ["Verdict:", "Final:", "Correction:", "Merge:"])
def test_req069_the_other_reserved_first_lines_stay_denied_with_the_three_lines(tmp_path, first):
    """REQ-069 AC7: amendment 194 item 6, `Verdict:`, `Final:`, `Correction:` and `Merge:` stay
    denied in solo mode even with the quote lines and `Who: ProductOwner`."""
    root = listed(project(tmp_path, SOLO))
    body = f"{first} #7 {HEAD_ID}\n{SAID}\n{ASKED}\nWho: ProductOwner\n"
    found = bash(root, body_file(root, body))
    assert found and found["permissionDecision"] == "deny"
    assert "reserved first line" in found["permissionDecisionReason"]


@pytest.mark.parametrize("layout", ["plugin", "installed"])
def test_req069_the_layout_leaves_the_approval_rule_unchanged(tmp_path, layout):
    """REQ-069 AC7: `[kit] layout` plugin or installed: the same guard."""
    root = listed(project(tmp_path, SOLO + f'[kit]\nlayout = "{layout}"\n'))
    assert bash(root, body_file(root, approval())) is None
    assert bash(root, body_file(root, approval(who="Who: AGK steward")))["permissionDecision"]


# --- brief #1715 (ADR-0714): a brief's body and its label -------------------------------------


@pytest.mark.parametrize(
    "command",
    [
        "gh issue create --title t --label agk-brief --body 'Sentence: a fix.'",
        "gh issue edit 5 --add-label agk-brief",
        "gh api --method POST repos/o/r/issues -f title=t -f 'labels[]=agk-brief' -f body=x",
        "gh api --method POST repos/o/r/issues/5/labels -f 'labels[]=agk-brief'",
    ],
)
def test_req066_a_direct_agk_brief_label_stays_denied(tmp_path, command):
    """REQ-066 AC5: brief #1715 answer 2, `steward_owner.py file-brief` is the one route."""
    root = project(tmp_path, 'default_branch = "main"\n[steward]\nfix_briefs = true\n')
    found = bash(root, command)
    assert (
        found["permissionDecision"] == "deny"
        and "(path class: label)" in found["permissionDecisionReason"]
    )


def test_req066_a_direct_issue_body_edit_needs_fix_briefs(tmp_path):
    """REQ-066 AC5: brief #1715 answer 2, an issue body edit is denied unless `fix_briefs = true`;
    a comment edit and a title edit are not body edits."""
    path = tmp_path / "p1.md"
    path.write_text("Sentence: a fix.\nPriority: 1\n", encoding="utf-8")
    edits = (
        f"gh api -X PATCH repos/o/r/issues/5 -F body=@{path}",
        f"gh issue edit 5 --body-file {path}",
        "gh issue edit 5 --body 'Sentence: a fix.'",
    )
    for toml in ('default_branch = "main"\n', "[steward]\nfix_briefs = false\n"):
        root = project(tmp_path, toml)
        for command in edits:
            found = bash(root, command)
            assert found["permissionDecision"] == "deny", command
            assert "(setting: steward.fix_briefs)" in found["permissionDecisionReason"]
        assert bash(root, f"gh api -X PATCH repos/o/r/issues/comments/7 -F body=@{path}") is None
        assert bash(root, "gh issue edit 5 --title 'A fix'") is None
    root = project(tmp_path, "[steward]\nfix_briefs = true\n")
    for command in edits:
        assert bash(root, command) is None, command


# --- a direct maintainers question carries its decision packet (brief #2097, ADR-0872) -----------

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_steward_owner_question import PACKET, SHORT  # noqa: E402


def test_req066_a_direct_maintainers_question_without_a_packet_is_denied(tmp_path):
    """REQ-066 AC5: brief #2097 answer 3, the steward guard reads the packet of a direct post."""
    root = project(tmp_path)
    first = f"Question: Q-9-1 for the maintainers: {SHORT}"
    cut = "\n".join(x for x in PACKET.splitlines() if not x.startswith("Undo:"))
    for text in (f"{first}\n\nWho: AGK steward\n", f"{first}\n{cut}\n\nWho: AGK steward\n"):
        found = bash(root, body_file(root, text))
        assert found is not None and found["permissionDecision"] == "deny", text
        assert "ADR-0872" in found["permissionDecisionReason"]
    assert "Undo:" in found["permissionDecisionReason"]
    assert bash(root, body_file(root, f"{first}\n{PACKET}\n\nWho: AGK steward\n")) is None
    assert bash(root, body_file(root, "Question: Q-9-2 which target lints?\n")) is None


def test_req066_fix_list_the_router_reading_of_a_maintainers_question_is_checked(tmp_path):
    """REQ-066 AC5: fix list item 1 on 10f31c0: any first line the router reads as an owner question
    (`Question: Q-` and `for the maintainers`) is checked, so a word between them slips nothing."""
    root = project(tmp_path)
    first = f"Question: Q-9-1 (urgent) for the maintainers: {SHORT}"
    found = bash(root, body_file(root, f"{first}\n\nWho: AGK steward\n"))
    assert found is not None and found["permissionDecision"] == "deny"
    assert bash(root, body_file(root, f"{first}\n{PACKET}\n\nWho: AGK steward\n")) is None
    assert bash(root, body_file(root, "A note for the maintainers: thanks.\n")) is None


# Brief #2151 (ADR-0890): an owner list offers each filing line in the named yes `file-brief`
# counts (ADR-0733); the 10:10 IST list of 2026-11-29 offered two lines without the `Yes, `.
OFFERED = (
    "Owner list: 2 things need you\n\n"
    "1. Reply `{a}` to file the install list spec fit brief.\n"
    "2. Reply `{b}` to file the lesson repeat brief.\n\nWho: AGK steward\n"
)
OFFER_DENIED = "an offered filing line is not a named yes"


@pytest.mark.parametrize("first", ["Owner list:", "Morning list for the owner:", "Daily:"])
def test_req066_an_owner_list_offering_a_filing_line_without_its_yes_is_denied(tmp_path, first):
    """REQ-066: brief #2151 answers 2 and 7, red on main: the two lines are denied by form."""
    root = project(tmp_path)
    text = OFFERED.format(
        a="File the install list spec fit brief", b="File the lesson repeat brief"
    )
    found = bash(root, body_file(root, text.replace("Owner list:", first, 1)))
    assert found and found["permissionDecision"] == "deny"
    said = found["permissionDecisionReason"]
    assert f"{RULE} denies an owner list" in said and OFFER_DENIED in said
    assert "ADR-0733" in said and "(setting: --name)" in said and "lesson repeat" not in said
    morning = OFFERED.format(
        a="File the tests every change must run brief", b="File the CI variables brief"
    )
    for text in (morning, morning.replace("Owner list:", "Morning list for the owner:", 1)):
        assert bash(root, body_file(root, text))["permissionDecision"] == "deny"  # 05:27 and 07:00


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("Yes, file the install list spec fit brief", "Yes, file the lesson repeat brief"),
        ("yes, file install list spec fit", "Yes file lesson repeat"),
        ("Yes, brief the install list spec fit", "yes, brief lesson repeat"),
        ("Yes, file the install list spec fit brief with amendment 3", "Start #1556"),
    ],
)
def test_req066_an_owner_list_offering_each_named_form_passes(tmp_path, a, b):
    """REQ-066: brief #2151 answers 5 and 7: ADR-0733's four forms and a non-filing line."""
    root = project(tmp_path)
    assert bash(root, body_file(root, OFFERED.format(a=a, b=b))) is None


def test_req066_a_list_with_no_filing_line_a_quote_and_other_comments_pass(tmp_path):
    """REQ-066: brief #2151 answer 5: no filing line, a quoted line and a non-list comment pass."""
    root = project(tmp_path)
    plain = "Owner list: 1 thing needs you\n\n1. Reply `Start #1556`.\n\nWho: AGK steward\n"
    quoted = "Owner list: noted\n\n> You said `File the lesson repeat brief`.\n\nWho: AGK steward\n"
    other = "Note: the owner said `File the lesson repeat brief` at 10:10.\n\nWho: AGK steward\n"
    daily = "Daily: x\n- see `brief #2096` for it\n\nWho: AGK steward\n"  # fix list item 1
    path = "Owner list:\n- `file BRIEF.md` then\n\nWho: AGK steward\n"
    option = "Owner list:\n- `brief --root .`\n\nWho: AGK steward\n"
    for text in (plain, quoted, other, daily, path, option):
        assert bash(root, body_file(root, text)) is None, text


# --- brief #2245 (ADR-0927): `agk-brief` on a found-bug issue only through `promote` -----------


@pytest.mark.parametrize(
    "command",
    [
        "python3 scripts/agk/steward_owner.py promote --issue 5",
        "python3 scripts/agk/steward_owner.py promote --issue 5 --said s.txt"
        " --at 2026-11-22T07:50Z",
    ],
)
def test_req053_the_promote_command_is_allowed(tmp_path, command):
    """REQ-053: brief #2245 answer 5, the steward's one route to `agk-brief` on a found-bug."""
    assert bash(project(tmp_path), command) is None


@pytest.mark.parametrize(
    "command",
    [
        "gh api --method POST repos/o/r/issues/5/labels -f 'labels[]=agk-brief'",
        "gh api --method POST repos/o/r/issues/5/labels -f 'labels[]=found-bug'",
        "gh issue edit 5 --add-label agk-brief",
        "gh api --method DELETE repos/o/r/issues/5/labels/found-bug",
    ],
)
def test_req053_a_direct_brief_or_found_bug_label_write_stays_denied(tmp_path, command):
    """REQ-053: brief #2245 answer 8, no other label write is opened."""
    found = bash(project(tmp_path), command)
    assert found is not None and found["permissionDecision"] == "deny"
    assert RULE in found["permissionDecisionReason"]


@pytest.mark.parametrize(
    "command",
    ["gh repo delete demo --yes", "gh repo archive example-org/demo", "gh repo rename demo2",
     "gh repo edit --visibility public", "gh repo create demo --private"],
)  # fmt: skip
def test_req072_the_gh_repo_verbs_that_change_a_repository_are_denied(tmp_path, command):
    """REQ-072 (brief #2250, ADR-0930): rule 11 by amendment 271: a delete, archive, rename, a
    visibility change and any create but day zero's are denied, naming the path class."""
    found = bash(project(tmp_path), command)
    assert found and found["permissionDecision"] == "deny"
    assert "(path class: gh repo)" in found["permissionDecisionReason"]


def test_req072_gh_repo_reads_and_issues_on_pass(tmp_path):
    """REQ-072 (brief #2250): `gh repo view` and `gh repo edit --enable-issues` stay allowed."""
    root = project(tmp_path)
    assert bash(root, "gh repo view example-org/demo") is None
    assert bash(root, "gh repo edit --enable-issues") is None


# --- brief #2269 (ADR-0937, SPEC-0059 rule 11 by amendment 276): the setup form of the merge ----

KIT_MERGE = HOOK.parents[2] / "scripts" / "agk" / "merge_cleared.py"
SETUP_SHA = "c" * 40
SETUP = f"python3 {KIT_MERGE} --setup --pr 7 {SETUP_SHA}"
SOLO_SETUP = 'default_branch = "main"\nreview_mode = "solo"\n'


def test_req072_the_exact_setup_form_is_allowed_in_solo_with_run_setup_on(tmp_path):
    """REQ-072: brief #2269 answer 3: the kit's own file, those words in that order."""
    assert bash(project(tmp_path, SOLO_SETUP), SETUP) is None


@pytest.mark.parametrize(
    ("toml", "setting"),
    [
        ('default_branch = "main"\nreview_mode = "team"\n', "review_mode"),
        (SOLO_SETUP + "[steward]\nrun_setup = false\n", "steward.run_setup"),
    ],
)
def test_req072_the_setup_form_outside_solo_or_with_run_setup_off_is_denied(
    tmp_path, toml, setting
):
    """REQ-072: brief #2269 answers 3 and 5: the setting is named, never a value."""
    found = bash(project(tmp_path, toml), SETUP)
    assert found is not None and found["permissionDecision"] == "deny"
    assert f"setting: {setting}" in found["permissionDecisionReason"]


@pytest.mark.parametrize(
    "command",
    [
        f"python3 {KIT_MERGE} --pr 7 --sha {SETUP_SHA}",
        f"python3 {KIT_MERGE} --pr 7 --owner",
        f"python3 {KIT_MERGE} --setup --pr 7 {SETUP_SHA} --owner",
        f"python3 {KIT_MERGE} --pr 7 --setup {SETUP_SHA}",
        f"python3 {KIT_MERGE} --setup --pr 7 {SETUP_SHA[:12]}",
        f"python3 {KIT_MERGE} --setup --pr 7 {SETUP_SHA.upper()}",
        f"python3 {KIT_MERGE} --setup --pr x7 {SETUP_SHA}",
        f"python3 /tmp/merge_cleared.py --setup --pr 7 {SETUP_SHA}",
        f"python3 {KIT_MERGE} --setup --pr 7 {SETUP_SHA}; gh pr merge 7",
        f"bash -c 'python3 {KIT_MERGE} --setup --pr 7 {SETUP_SHA} && gh pr merge 7'",
        f"python3 {KIT_MERGE} --sweep",
        "gh pr merge 7 --squash",
        "gh api --method PUT repos/o/r/pulls/7/merge",
        f"AGK_X=1 python3 {KIT_MERGE} --setup --pr 7 {SETUP_SHA} --queue-removed",
    ],
)
def test_req072_every_other_merge_form_stays_denied_for_the_steward(tmp_path, command):
    """REQ-072: brief #2269 answer 7: the class stays closed: only answer 3's exact form passes,
    so a new merge path cannot open without failing this table."""
    found = bash(project(tmp_path, SOLO_SETUP), command)
    assert found is not None and found["permissionDecision"] == "deny", command


# --- brief #2276 (ADR-0942, SPEC-0059 rule 11 by amendment 281): the planning form and the push --

PLANNING = f"python3 {KIT_MERGE} --planning --pr 7 {SETUP_SHA}"


def test_req072_the_steward_pushes_its_named_planning_branch_never_head(tmp_path):
    """REQ-072: brief #2276 answer 2: `git push -u origin <branch>` passes; `HEAD` stays denied."""
    root = project(tmp_path, SOLO_SETUP)
    assert bash(root, "git push -u origin agk/vision") is None
    assert bash(root, "gh pr create --title Vision --body-file body.md") is None
    for command in ("git push -u origin HEAD", "git push -u origin main"):
        found = bash(root, command)
        assert found is not None and found["permissionDecision"] == "deny", command


def test_req072_the_exact_planning_form_is_allowed_in_solo_with_hands_steward(tmp_path):
    """REQ-072: brief #2276 answer 4: the kit's own file, those words in that order; unset
    `hands` reads `"steward"` in solo mode."""
    assert bash(project(tmp_path, SOLO_SETUP), PLANNING) is None
    toml = SOLO_SETUP + '[steward]\nhands = "steward"\n'
    assert bash(project(tmp_path, toml), PLANNING) is None


@pytest.mark.parametrize(
    ("toml", "setting"),
    [
        ('default_branch = "main"\nreview_mode = "team"\n', "review_mode"),
        (SOLO_SETUP + '[steward]\nhands = "person"\n', "steward.hands"),
        (SOLO_SETUP + '[steward]\nhands = "other"\n', "steward.hands"),
    ],
)
def test_req072_the_planning_form_outside_solo_or_with_hands_person_is_denied(
    tmp_path, toml, setting
):
    """REQ-072: brief #2276 answers 4 and 6: the setting is named, never a value."""
    found = bash(project(tmp_path, toml), PLANNING)
    assert found is not None and found["permissionDecision"] == "deny"
    assert f"setting: {setting}" in found["permissionDecisionReason"]


@pytest.mark.parametrize(
    "command",
    [
        f"python3 {KIT_MERGE} --pr 7 --sha {SETUP_SHA}",
        f"python3 {KIT_MERGE} --pr 7 --owner",
        f"python3 {KIT_MERGE} --planning --pr 7 {SETUP_SHA} --owner",
        f"python3 {KIT_MERGE} --pr 7 --planning {SETUP_SHA}",
        f"python3 {KIT_MERGE} --planning --pr 7 {SETUP_SHA[:12]}",
        f"python3 {KIT_MERGE} --planning --pr 7 {SETUP_SHA.upper()}",
        f"python3 {KIT_MERGE} --planning --pr x7 {SETUP_SHA}",
        f"python3 {KIT_MERGE} --planning --setup --pr 7 {SETUP_SHA}",
        f"python3 /tmp/merge_cleared.py --planning --pr 7 {SETUP_SHA}",
        f"python3 {KIT_MERGE} --planning --pr 7 {SETUP_SHA}; gh pr merge 7",
        f"bash -c 'python3 {KIT_MERGE} --planning --pr 7 {SETUP_SHA} && gh pr merge 7'",
        f"python3 {KIT_MERGE} --sweep",
        "gh pr merge 7 --squash",
        "gh api --method PUT repos/o/r/pulls/7/merge",
    ],
)
def test_req072_only_the_setup_and_planning_forms_pass_for_the_steward(tmp_path, command):
    """REQ-072: brief #2276 answer 8: the class stays closed: of every merge form only brief
    #2269's `--setup` and this `--planning` pass, so a new merge path fails this table."""
    found = bash(project(tmp_path, SOLO_SETUP), command)
    assert found is not None and found["permissionDecision"] == "deny", command


# --- brief #2274 (ADR-0940, SPEC-0059 rule 11 by amendment 277): one retry of the first push ------

RETRY = "git push -u origin main"
ID = ("-c", "user.email=member-example-1@example.com", "-c", "user.name=member-example-1")


def first_push_folder(tmp_path: Path, commits: int = 1, branch_on_origin: bool = False) -> Path:
    """A day-zero folder whose create made `origin` (a local bare repository here) but whose push
    was refused: `origin` set, no branch on it, one local commit."""

    def git(*args: str, cwd: Path) -> None:
        subprocess.run(  # nosec B603 B607 - fixed argument list, the scratch repository
            ["git", *ID, *args], cwd=cwd, capture_output=True, check=True
        )

    bare, root = tmp_path / "origin.git", tmp_path / "demo"
    git("init", "-q", "--bare", str(bare), cwd=tmp_path)
    root.mkdir()
    git("init", "-q", "-b", "main", cwd=root)
    for n in range(commits):
        (root / "README.md").write_text(f"# demo {n}\n", encoding="utf-8")
        git("add", "-A", cwd=root)
        git("commit", "-q", "-m", f"Start demo {n}", cwd=root)
    git("remote", "add", "origin", str(bare), cwd=root)
    if branch_on_origin:
        git("push", "-q", "origin", "main:someone-else", cwd=root)
    return root


def test_req073_the_first_push_retry_into_an_empty_origin_is_allowed(tmp_path):
    """REQ-073: brief #2274 answer 4: an empty `origin`, one commit, `run_setup` on (no
    `agk.toml`, the day-zero folder)."""
    assert bash(first_push_folder(tmp_path), RETRY) is None


@pytest.mark.parametrize(
    ("state", "command"),
    [
        ("branch on origin", RETRY),
        ("two commits", RETRY),
        ("run_setup off", RETRY),
        ("empty", "git push origin main"),
        ("empty", "git push -u origin main:main"),
        ("empty", "git push -u --force origin main"),
        ("empty", "git push -u origin HEAD"),
    ],
)
def test_req073_any_other_push_to_the_default_branch_stays_denied(tmp_path, state, command):
    """REQ-073: brief #2274 answers 4 and 7: denied naming the default branch or the setting."""
    root = first_push_folder(
        tmp_path, commits=2 if state == "two commits" else 1,
        branch_on_origin=state == "branch on origin",
    )  # fmt: skip
    if state == "run_setup off":
        (root / "agk.toml").write_text(
            'default_branch = "main"\nreview_mode = "solo"\n[steward]\nrun_setup = false\n',
            encoding="utf-8",
        )
    found = bash(root, command)
    assert found is not None and found["permissionDecision"] == "deny", (state, command)
    text = found["permissionDecisionReason"]
    want = "steward.run_setup" if state == "run_setup off" else "(path class: "
    assert RULE in text and want in text and "demo" not in text
