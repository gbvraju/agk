"""The conductor's guard refuses a verdict whose `Final:` line the router cannot read (brief 238).

A comment `POST` whose body starts with `Verdict:` is read with `common.verdict_problem` and denied,
with the same message the router would reply with, before it is posted. The body comes from `-f
body=...` or from `-F body=@<file>` where the file is in a scratch directory (a verdict has several
lines, which a command line cannot carry). Hook run as Claude Code runs it; no network.
"""

from __future__ import annotations

import json
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / ".claude" / "hooks" / "conductor_guard.py"
sys.path.insert(0, str(ROOT / "scripts" / "agk"))
import common  # noqa: E402

MARK = "conductor guard rule 6"
POST = "gh api --method POST repos/o/r/issues/7/comments"
SHA = "a1b2c3d4e5f6"
# brief #2001 (ADR-0827): an ADR acceptance is posted as `Verdict: cleared <full head>`
GOOD = f"Verdict: cleared {SHA + '0' * 28}\n\nFinal: docs/adr/0001-x.md Proposed -> Accepted\n"
CLEARED = f"Verdict: cleared {SHA}\n\nAll fine.\n"
BAD = f"Verdict: cleared {SHA}\nFinal: flip ADR-0146 to Accepted in one commit.\n"
SHAPE = f"Verdict: fix list {SHA}\nFinal: flip the ADR\n"
REQ = f"Verdict: fix list {SHA}\nFinal: docs/requirements.md planned -> done\n"
NUMBERED_BODY = (
    f"Verdict: fix list {SHA}\n\n1. Fix x.\n\nFinal: docs/adr/0001-x.md Proposed -> Accepted\n"
)


STUB_PULL = json.dumps({"head": {"sha": SHA + "0" * 28}})
STUB_TREE = json.dumps({"truncated": False, "tree": [{"path": "docs/adr/0001-x.md"}]})
STUB_FILES = json.dumps([{"filename": "docs/adr/0001-x.md", "status": "added"}])
GH_STUB = f"""#!/bin/sh
case "$4" in
  repos/o/r/pulls/7) echo '{STUB_PULL}' ;;
  repos/o/r/git/trees/*) echo '{STUB_TREE}' ;;
  repos/o/r/pulls/7/files*) echo '{STUB_FILES}' ;;
  *) exit 1 ;;
esac
"""


def run_hook(command: str, project: Path, tmpdir: Path, *args: str):
    """The hook with a `gh` stub first on `PATH`: its check reads the pull request (brief #854)."""
    bin_dir = tmpdir / "bin"
    bin_dir.mkdir(exist_ok=True)
    gh = bin_dir / "gh"
    gh.write_text(GH_STUB, encoding="utf-8")
    gh.chmod(0o755)
    env = {
        "PATH": f"{bin_dir}:/usr/bin:/bin",
        "CLAUDE_PROJECT_DIR": str(project),
        "TMPDIR": str(tmpdir),
    }
    payload = {"tool_name": "Bash", "tool_input": {"command": command}}
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(HOOK), *args],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
    )


def denial(out) -> dict | None:
    return json.loads(out.stdout)["hookSpecificOutput"] if out.stdout.strip() else None


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    (root / ".git").mkdir(parents=True)
    (root / ".git" / "config").write_text(
        '[remote "origin"]\n\turl = https://github.com/o/r.git\n', encoding="utf-8"
    )
    return root


@pytest.fixture
def tmp(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("systmp")
    (root / "agk-conductor-1").mkdir()
    return root


def body_file(tmp: Path, text: str, name: str = "agk-conductor-1/v.md") -> Path:
    path = tmp / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def by_file(path: object, flag: str = "-F", endpoint: str = "repos/o/r/issues/7/comments") -> str:
    return f"gh api --method POST {endpoint} {flag} body=@{path}"


def test_a_well_formed_verdict_from_a_scratch_file_is_allowed(project, tmp):
    """Brief 238 answer 3 and 4: by file, a well-formed verdict."""
    for text in (GOOD, CLEARED, "Question: Q-1 something\nFinal: plain words\n"):
        out = run_hook(by_file(body_file(tmp, text)), project, tmp)
        assert out.returncode == 0 and denial(out) is None, text
    assert denial(run_hook(by_file(body_file(tmp, GOOD), "--field"), project, tmp)) is None


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (BAD, common.NOT_FIX_LIST),
        (SHAPE, common.FINAL_SHAPE),
        (REQ, common.FINAL_REQUIREMENT),
        (NUMBERED_BODY, common.FINAL_WITH_ITEMS),
    ],
)
def test_a_malformed_verdict_from_a_scratch_file_is_denied_with_the_same_message(
    project, tmp, text, message
):
    """Brief 238 answer 3 and 4: by file, the message of the router."""
    path = body_file(tmp, text)
    found = denial(run_hook(by_file(path), project, tmp))
    assert found is not None and found["permissionDecision"] == "deny"
    assert found["permissionDecisionReason"] == f"{MARK}: {message}"
    assert (
        str(path) not in found["permissionDecisionReason"]
        and SHA not in found["permissionDecisionReason"]
    )


def test_the_message_is_the_one_the_router_replies_with():
    """Brief 238 answer 1 and 3: one function, one text."""
    assert common.verdict_problem(BAD) == common.NOT_FIX_LIST
    assert common.verdict_problem(SHAPE) == common.FINAL_SHAPE
    assert common.verdict_problem(REQ) == common.FINAL_REQUIREMENT
    assert common.verdict_problem(NUMBERED_BODY) == common.FINAL_WITH_ITEMS


def test_a_one_line_verdict_in_a_field_is_allowed_and_a_multi_line_one_is_refused(project, tmp):
    """Brief 238 answer 3: by field. A command line carries one line, so a Final: line cannot be in
    a field; a body with a newline is refused as an unsafe command, not read."""
    assert denial(run_hook(f"{POST} -f 'body=Verdict: cleared {SHA}'", project, tmp)) is None
    multi = f"{POST} -f 'body=Verdict: cleared {SHA}\nFinal: plain words'"
    found = denial(run_hook(multi, project, tmp))
    assert found is not None and MARK in found["permissionDecisionReason"]


def test_the_field_body_is_read_with_the_same_function(tmp):
    """Brief 238 answer 3: by field. The hook reads the value of `body=` with `verdict_problem`."""
    sys.path.insert(0, str(HOOK.parent))
    import conductor_guard

    words = ["gh", "api", "--method", "POST", "repos/o/r/issues/7/comments", "-f", f"body={BAD}"]
    assert conductor_guard.comment_body(words) == BAD
    words = ["gh", "api", "--method", "POST", "repos/o/r/issues/7/comments", "-f", "x=y"]
    assert conductor_guard.comment_body(words) is None


@pytest.mark.parametrize(
    "shape",
    ["outside", "other-dir", "dotdot", "missing", "link", "stdin", "relative", "second-field"],
)
def test_a_file_that_is_not_a_regular_file_of_a_scratch_directory_is_denied(
    project, tmp, tmp_path, shape
):
    """Brief 238 answer 3: only a file of a scratch directory is read; anything else is denied."""
    scratch = tmp / "agk-conductor-1"
    outside = body_file(tmp, GOOD, "notes.md")
    (scratch / "link.md").symlink_to(outside)
    command = {
        "outside": by_file(outside),
        "other-dir": by_file(body_file(tmp, GOOD, "other-dir/v.md")),
        "dotdot": by_file(scratch / ".." / "notes.md"),
        "missing": by_file(scratch / "none.md"),
        "link": by_file(scratch / "link.md"),
        "stdin": by_file("-"),
        "relative": by_file("v.md"),
        "second-field": by_file(body_file(tmp, GOOD)) + " -f x=y",
    }[shape]
    found = denial(run_hook(command, project, tmp))
    assert found is not None and MARK in found["permissionDecisionReason"]


def test_another_repository_a_pull_request_endpoint_and_input_are_denied(project, tmp):
    """Brief 238: the comment target stays the origin repository's issue comments."""
    path = body_file(tmp, GOOD)
    for endpoint in ("repos/x/y/issues/7/comments", "repos/o/r/pulls/7/comments"):
        assert denial(run_hook(by_file(path, endpoint=endpoint), project, tmp)) is not None
    assert denial(run_hook(f"{POST} --input {path}", project, tmp)) is not None


def test_shadow_mode_is_unchanged_and_reads_no_verdict(project, tmp):
    """Brief 238: the shadow's file post still needs a Shadow: first line; a verdict is denied."""
    shadow = body_file(tmp, "Shadow: #7 abc1234 fix list\n\nS1. a.py line 1: x\n")
    assert denial(run_hook(by_file(shadow), project, tmp, "--shadow")) is None
    assert denial(run_hook(by_file(body_file(tmp, GOOD)), project, tmp, "--shadow")) is not None


# --- an owner ask carries its decision packet (brief #2097, ADR-0872) ----------------------------

sys.path.insert(0, str(ROOT / "tests" / "kit"))
from test_steward_owner_question import PACKET, PASTE, SHORT  # noqa: E402

OWNER_STUB = """#!/bin/sh
echo "$4" >> "$TMPDIR/gh-calls"
case "$4" in
  repos/o/r/issues/7) echo '{"number": 7, "pull_request": {}}' ;;
  repos/o/r/issues/9) echo '{"number": 9}' ;;
  *) exit 1 ;;
esac
"""


def owner_run(text: str, project: Path, tmp: Path, number: int):
    bin_dir = tmp / "bin"
    bin_dir.mkdir(exist_ok=True)
    gh = bin_dir / "gh"
    gh.write_text(OWNER_STUB, encoding="utf-8")
    gh.chmod(0o755)
    env = {
        "PATH": f"{bin_dir}:/usr/bin:/bin",
        "CLAUDE_PROJECT_DIR": str(project),
        "TMPDIR": str(tmp),
    }
    command = by_file(body_file(tmp, text), endpoint=f"repos/o/r/issues/{number}/comments")
    payload = {"tool_name": "Bash", "tool_input": {"command": command}}
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(HOOK)], input=json.dumps(payload), capture_output=True, text=True,
        env=env,
    )  # fmt: skip


def calls(tmp: Path) -> list[str]:
    log = tmp / "gh-calls"
    return log.read_text(encoding="utf-8").split() if log.is_file() else []


def test_req066_an_owner_ask_without_a_packet_is_denied_with_no_read(project, tmp):
    """REQ-066 AC3: brief #2097 answer 3, the text check alone denies, naming the part."""
    for number in (7, 9):
        cut = PACKET.replace("Cost: time 2 hours, tokens 40000, CI minutes unknown\n", "")
        for text in (f"Owner needed: {SHORT}\n", f"Owner needed: {SHORT}\n{cut}\n"):
            found = denial(owner_run(text, project, tmp, number))
            assert found is not None and found["permissionDecision"] == "deny", text
            assert found["permissionDecisionReason"].startswith(MARK)
            assert "ADR-0872" in found["permissionDecisionReason"]
        assert "Cost:" in found["permissionDecisionReason"]
    assert calls(tmp) == []


def test_req066_an_owner_ask_with_its_packet_is_allowed_on_a_pull_request_and_an_issue(
    project, tmp
):
    """REQ-066 AC3: brief #2097 answers 3 and 7, a pull request's ask runs its reads after the text
    check; a plain issue's runs the text check only (one read tells it from a pull request)."""
    on_pull = PACKET.replace(PASTE, "Approve: SPEC-0001")
    out = owner_run(f"Owner needed: {SHORT}\n{on_pull}\n\nWho: AGK conductor\n", project, tmp, 7)
    assert out.returncode == 0 and denial(out) is None, out.stdout
    out = owner_run(f"Owner needed: {SHORT}\n{PACKET}\n", project, tmp, 9)
    assert out.returncode == 0 and denial(out) is None, out.stdout
    # answer 7: the kit's own cycle ask (`cycle_wait`'s line), with the packet the conductor adds
    cycle = "Owner needed: #7 and #8 wait on each other (Depends-on); remove one of: x"
    out = owner_run(f"{cycle}\n{on_pull}\n", project, tmp, 7)
    assert out.returncode == 0 and denial(out) is None, out.stdout
    assert calls(tmp) == ["repos/o/r/issues/7", "repos/o/r/issues/9", "repos/o/r/issues/7"]
    kit = "Affects: the kit: every owner ask is checked; projects: none"
    text = f"Owner needed: {SHORT}\n{PACKET.replace(PACKET.splitlines()[1], kit)}\n"
    found = denial(owner_run(text, project, tmp, 9))
    assert found is not None and "setting: Affects:" in found["permissionDecisionReason"]


# --- no rate-limit wait inside the hook (brief #2608 answer 1 (d)) -------------------------------

LIMITED_STUB = """#!/bin/sh
echo "$4" >> "$TMPDIR/gh-calls"
printf 'HTTP/2.0 403 Forbidden\\nx-ratelimit-remaining: 0\\nx-ratelimit-reset: 9999999999\\n\\n{}'
echo 'gh: API rate limit exceeded (HTTP 403)' >&2
exit 1
"""


def test_req078_a_rate_limited_read_refuses_the_verdict_at_once(project, tmp):
    """REQ-078: brief #2608 answer 1 (d), a fake `gh` reports a rate limit with a reset far ahead:
    the guard waits for nothing and refuses naming the rate limit, so the conductor can retry."""
    bin_dir = tmp / "bin"
    bin_dir.mkdir(exist_ok=True)
    gh = bin_dir / "gh"
    gh.write_text(LIMITED_STUB, encoding="utf-8")
    gh.chmod(0o755)
    env = {
        "PATH": f"{bin_dir}:/usr/bin:/bin",
        "CLAUDE_PROJECT_DIR": str(project),
        "TMPDIR": str(tmp),
    }
    payload = {"tool_name": "Bash", "tool_input": {"command": by_file(body_file(tmp, CLEARED))}}
    out = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(HOOK)], input=json.dumps(payload), capture_output=True, text=True,
        env=env, timeout=30,
    )  # fmt: skip
    found = denial(out)
    assert found is not None and found["permissionDecision"] == "deny"
    assert found["permissionDecisionReason"] == (
        f"{MARK}: the pull request cannot be read (rate limit)"
    )
    assert "github: limited, waiting" not in out.stderr
    assert calls(tmp) == ["repos/o/r/pulls/7"]


def test_req078_the_rate_wait_stays_for_every_other_caller():
    """REQ-078: brief #2608 answer 1 (d), only the guard's own process sets the wait to none."""
    import session

    assert session.RATE_WAITS == 5


def test_req066_fix_list_a_check_that_raises_denies(monkeypatch):
    """REQ-066 AC3: fix list item 4 on 10f31c0: an exception other than a refusal or a missing `gh`
    (a policy file that is not UTF-8) denies the post instead of crashing the hook."""
    sys.path.insert(0, str(HOOK.parent))
    import conductor
    import conductor_guard

    def broken(*args, **kwargs):
        raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")

    monkeypatch.setattr(conductor, "full_problem", broken)
    monkeypatch.setattr(conductor, "line_problem", broken)
    words = f"{POST} -f body='Owner needed: {SHORT}'"
    found = conductor_guard.verdict_denial(words)
    assert found is not None and found.startswith(MARK) and "cannot be checked" in found
