"""The steward runs the day-zero GitHub commands and sends the setup settings change itself after
the person's one yes, with `[steward] run_setup` on (brief #2250, ADR-0930; SPEC-0065 rule 9 by
amendment 269, SPEC-0066 rule 4 by amendment 270, SPEC-0059 rule 11 by amendment 271; REQ-072).

The guard is run as the hook runs it, on scratch git folders with invented names (example.com);
`gh` is never run (the guard only reads the command), no network, no model.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess  # nosec B404 - the tests' own scratch repositories, fixed argument lists
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts" / "agk"
HOOK = ROOT / ".claude" / "hooks" / "steward_guard.py"
sys.path.insert(0, str(SCRIPTS))
import day_zero  # noqa: E402
from common import CheckError  # noqa: E402

import config  # noqa: E402

_spec = importlib.util.spec_from_file_location("agk_setup_2250", SCRIPTS / "setup.py")
setup = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(setup)

WHO = ("-c", "user.email=member-example-1@example.com", "-c", "user.name=member-example-1")
CREATE = "gh repo create demo --private --source . --remote origin --push"
SKILL = ROOT / "skills" / "setup" / "SKILL.md"
GUIDE = ROOT / "docs" / "guides" / "steward-first-run.md"
AGENT = ROOT / ".claude" / "agents" / "steward.md"


def git(root: Path, *args: str) -> str:
    done = subprocess.run(  # nosec B603 B607 - fixed argument list, the scratch repository
        ["git", "-C", str(root), *WHO, *args], capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


def folder(tmp_path: Path, commits: int = 1, toml: str | None = None, remote: bool = False) -> Path:
    root = tmp_path / "demo"
    root.mkdir(parents=True)
    if toml is not None:
        (root / "agk.toml").write_text(toml, encoding="utf-8")
    git(root, "init", "-q", "-b", "main")
    for n in range(commits):
        (root / "README.md").write_text(f"# demo {n}\n", encoding="utf-8")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", f"Start demo {n}")
    if remote:
        git(root, "remote", "add", "origin", "https://example.com/example-org/demo.git")
    return root


def guard(root: Path, command: str) -> str | None:
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(root)}
    proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(HOOK)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env={"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": str(root), "HOME": str(root)},
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)["hookSpecificOutput"] if proc.stdout.strip() else None
    return out["permissionDecisionReason"] if out else None


def test_req072_the_day_zero_create_is_allowed_into_an_empty_start(tmp_path):
    """REQ-072: answer 3: one commit, no `origin`: the exact form passes, private or public."""
    root = folder(tmp_path)
    assert guard(root, CREATE) is None
    assert guard(root, CREATE.replace("--private", "--public")) is None


@pytest.mark.parametrize("state", ["origin", "two commits"])
def test_req072_the_create_is_denied_on_a_folder_with_history(tmp_path, state):
    """REQ-072: answer 3: an `origin` already set or a second commit denies it, naming `gh repo`."""
    root = folder(tmp_path, commits=2 if state == "two commits" else 1, remote=state == "origin")
    found = guard(root, CREATE)
    assert found and "SPEC-0059 rule 11" in found and "(path class: gh repo)" in found
    assert "demo" not in found


@pytest.mark.parametrize(
    "command",
    [
        "gh repo create demo --private",
        "gh repo create demo --private --source ../other --remote origin --push",
        "gh repo create demo --internal --source . --remote origin --push",
        "gh repo create demo --private --source . --remote origin --push --clone",
        "gh repo delete demo --yes",
        "gh repo archive example-org/demo",
        "gh repo rename demo2",
        "gh repo edit --visibility public",
        "gh repo edit --visibility=public --accept-visibility-change-consequences",
    ],
)
def test_req072_every_other_gh_repo_change_is_denied(tmp_path, command):
    """REQ-072: answer 3: any other create, a delete, archive, rename or visibility change."""
    found = guard(folder(tmp_path), command)
    assert found and "(path class: gh repo)" in found


def test_req072_issues_on_and_the_branch_push_stay_allowed(tmp_path):
    """REQ-072: answers 3 and 4: `--enable-issues` and a push of a named branch pass; the default
    branch, by its configured name, is denied."""
    root = folder(tmp_path, toml='default_branch = "trunk"\n', remote=True)
    assert guard(root, "gh repo edit --enable-issues") is None
    assert guard(root, "git push -u origin agk/setup-settings-2026-11-30") is None
    assert "default branch" in (guard(root, "git push origin trunk") or "")


def test_req072_run_setup_off_denies_the_create_naming_the_setting(tmp_path):
    """REQ-072: answer 1: with `run_setup = false` the person runs the create; the guard says so."""
    root = folder(tmp_path, toml='review_mode = "solo"\n[steward]\nrun_setup = false\n')
    found = guard(root, CREATE)
    assert found and "(setting: steward.run_setup)" in found


@pytest.mark.parametrize(
    ("toml", "expected"),
    [
        (None, True),
        ("", True),
        ('review_mode = "solo"\n', True),
        ('review_mode = "team"\n', False),
        ('review_mode = "team"\n[steward]\nrun_setup = true\n', True),
        ('review_mode = "solo"\n[steward]\nrun_setup = false\n', False),
    ],
)
def test_req072_run_setup_reads_its_default_from_the_review_mode(tmp_path, toml, expected):
    """REQ-072: answers 1 and 5: unset is on in solo (and with no agk.toml), off in team."""
    if toml is not None:
        (tmp_path / "agk.toml").write_text(toml, encoding="utf-8")
    assert config.steward_settings(tmp_path)["run_setup"] is expected


def test_req072_a_run_setup_that_is_not_a_switch_is_refused(tmp_path):
    """REQ-072: answer 1: another value or type is refused, naming the setting, never the value."""
    (tmp_path / "agk.toml").write_text('[steward]\nrun_setup = "yes"\n', encoding="utf-8")
    with pytest.raises(CheckError) as found:
        config.steward_settings(tmp_path)
    assert str(found.value) == "the [steward] table is refused (setting: steward.run_setup)"


def settings_lines(tmp_path: Path, toml: str) -> tuple[Path, list[str]]:
    root = folder(tmp_path, toml=toml)
    bare = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)  # nosec B603 B607
    git(root, "remote", "add", "origin", str(bare))
    git(root, "push", "-q", "origin", "main")
    git(root, "fetch", "-q", "origin")
    (root / "docs" / "adr").mkdir(parents=True)
    lines = setup.write_settings(root, lambda base: [("flow", "max_builders", 2)], "2026-11-30")
    return root, lines


def test_req072_the_settings_lines_name_who_runs_them(tmp_path):
    """REQ-072: answer 4: solo shows no `then you run` line; team keeps today's line."""
    _, solo = settings_lines(tmp_path / "a", 'review_mode = "solo"\n')
    assert not any(x.startswith("then you run") for x in solo)
    assert any(x.startswith("then the steward runs") for x in solo)
    _, team = settings_lines(tmp_path / "b", 'review_mode = "team"\n')
    assert any(x.startswith("then you run") for x in team)


def test_req072_every_printed_line_is_judged_by_the_guard(tmp_path):
    """REQ-072: answer 7: each day-zero line and each settings line passes in its stated state,
    and the create and the push are denied in another, so a new printed line the guard does not
    judge fails here."""
    fresh = tmp_path / "fresh"
    fresh.mkdir()
    listed = day_zero.steps("demo", "posix")
    for n, line in enumerate(listed, 1):
        where = folder(tmp_path / f"s{n}", remote=n > 5) if n >= 4 else fresh
        assert guard(where, line) is None, line
    assert guard(folder(tmp_path / "late", commits=2), listed[4])
    root, lines = settings_lines(tmp_path / "set", 'review_mode = "solo"\n')
    start = lines.index(next(x for x in lines if x.startswith("then"))) + 1
    sent = [x.strip() for x in lines[start:]]
    assert len(sent) == 4
    for line in sent:
        assert guard(root, line) is None, line
    push = next(x for x in sent if x.startswith("git push"))
    assert guard(root, push.rsplit(" ", 1)[0] + " main")


def test_req072_the_texts_name_the_switch_and_who_runs_each_line():
    """REQ-072: answers 2 and 4: the guide, the skill and the role file name `run_setup`, the
    steward running the lines when on and the person when off; the sign-in stays the person's."""
    guide = GUIDE.read_text(encoding="utf-8").split("## Day zero", 1)[1].split("\n## ", 1)[0]
    assert "run_setup" in guide and "gh auth login --web" in guide
    assert "run it yourself" in guide and "let the person run it" in guide
    assert "password" in guide and "never" in guide
    skill = SKILL.read_text(encoding="utf-8")
    assert skill.count("run_setup") >= 2 and "You never run those commands yourself" not in skill
    assert "never merge" in skill
    agent = AGENT.read_text(encoding="utf-8")
    assert "run_setup" in agent and "never run the commands it prints for them" not in agent
