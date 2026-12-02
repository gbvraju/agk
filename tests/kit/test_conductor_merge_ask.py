"""A merge ask names only the owner command (brief #2287, ADR-0949; REQ-039).

#2284 was cleared, the conductor's merge was refused by its session, and it asked the owner in an
`Owner needed:` naming `merge_cleared.py --pr 2284 --sha ...`. The owner wait knows a merge ask
only by `merge_cleared.OWNER_COMMAND`, so it read that ask as an ordinary `owner-needed` and parked
the cleared head. The post check (`conductor.py line_problem`, run by `check-verdict` and the
guard, and the steward's `packet_check`, which it reads) now refuses a merge line in any other
form. Invented logins; no network.
"""

from __future__ import annotations

import subprocess  # nosec B404 - runs the kit's own conductor.py, no shell
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "agk"))

import conductor  # noqa: E402
import session  # noqa: E402
import steward_owner  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_steward_owner_question import packed  # noqa: E402  (brief #2097: an ask's packet)

SHA = "4f160dcb" + "0" * 32  # invented, 40 hex
REFUSED = "refused: a merge ask names the owner command (setting: Owner needed:)"
NOW = datetime(2026, 12, 2, 3, 45, tzinfo=UTC)
LISTED = {"conductor-example"}
ANSWERERS = {"conductor-example", "owner-example"}
PLAIN = {"minutes": 30, "rest": None, "offset": 0}
OWNER_FORM = "python3 scripts/agk/merge_cleared.py --pr 7 --owner"
RUN_TEXT = "kit/templates/runtime/conductor.txt"  # its scripts in the `<kit>` form (REQ-078)


def ask(command: str, quoted: bool = False) -> str:
    run = f"`{command}`" if quoted else command
    return packed(
        f"Owner needed: #7 is cleared; its merge was refused here.\n\nRun: {run}\n", kit=True
    )


def check(tmp_path: Path, body: str) -> tuple[int, str]:
    path = tmp_path / "ask.md"
    path.write_text(body, encoding="utf-8")
    done = subprocess.run(  # nosec B603 - the kit's own script, fixed arguments, no shell
        [sys.executable, str(ROOT / "scripts/agk/conductor.py"), "check-verdict", str(path)],
        capture_output=True,
        text=True,
        cwd=ROOT,
        check=False,
    )
    return done.returncode, done.stdout.strip()


@pytest.mark.parametrize(
    "command",
    [
        f"python3 scripts/agk/merge_cleared.py --pr 7 --sha {SHA}",
        f"python3 scripts/agk/merge_cleared.py --pr 7 --owner --sha {SHA}",
        "python3 scripts/agk/merge_cleared.py --pr 7",
    ],
)
def test_2287_1_check_verdict_refuses_a_merge_ask_in_another_form(tmp_path, command):
    """REQ-039: answer 1, the refusal names the setting, never a value."""
    code, out = check(tmp_path, ask(command))
    assert (code, out) == (1, REFUSED)
    assert SHA not in out


def test_2287_1_the_owner_form_passes(tmp_path):
    """REQ-039: answer 1, the owner form is the one merge ask."""
    assert check(tmp_path, ask(OWNER_FORM)) == (0, "ok")


def test_2287_5_a_quoted_sha_form_is_refused_too(tmp_path):
    """REQ-039: answer 5 and Q-2287-1, the `--sha` form quoted as history is refused too."""
    body = ask(OWNER_FORM) + f"\nEarlier: `merge_cleared.py --pr 7 --sha {SHA}` was refused.\n"
    assert check(tmp_path, body) == (1, REFUSED)


def test_2287_6_both_posters_hold_the_same_ask():
    """REQ-039: answer 6, the conductor's check and the steward's `packet_check` agree."""
    bad, good = ask(f"python3 scripts/agk/merge_cleared.py --pr 7 --sha {SHA}"), ask(OWNER_FORM)
    assert conductor.line_problem(bad, ROOT) == REFUSED
    assert steward_owner.packet_check(ROOT, bad) == REFUSED
    assert conductor.line_problem(good, ROOT) is None
    assert steward_owner.packet_check(ROOT, good) is None


def test_2287_7_an_owner_form_ask_on_a_cleared_head_hands_over():
    """REQ-039: answer 7, the owner wait hands the owner-form ask over and never parks it."""

    def at(cid: int, body: str, minutes: float) -> dict:
        when = (NOW - timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
        return {"id": cid, "user": {"login": "conductor-example"}, "body": body, "created_at": when}

    pr = {
        "number": 7,
        "user": {"login": "builder-example"},
        "created_at": "2026-12-02T01:00:00Z",
        "head": {"sha": SHA},
        "labels": [],
        "draft": False,
    }
    said = [at(1, f"Verdict: cleared {SHA}", 41), at(2, ask(OWNER_FORM), 30)]
    assert session.owner_step(pr, said, PLAIN, NOW, LISTED, ANSWERERS) == (
        "handover",
        "owner-merge",
    )


def test_2287_2_the_role_texts_give_the_owner_form():
    """REQ-039: answer 2, the conductor's role file and run text give the one merge-ask line."""
    for name, kit in ((".claude/agents/conductor.md", "scripts/agk"), (RUN_TEXT, "<kit>")):
        line = f"python3 {kit}/merge_cleared.py --pr <n> --owner"
        text = (ROOT / name).read_text(encoding="utf-8")
        assert f"merge ask names only `{line}`" in text, name
