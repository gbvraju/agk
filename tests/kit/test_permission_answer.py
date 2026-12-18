"""An edit inside the session's worktree needs no prompt (brief #2551, ADR-1037; REQ-071).

`permission_answer.py` answers Claude Code's `PermissionRequest` event: `allow` for an edit tool on
a file inside the git top level of the input's `cwd`, nothing for every other prompt. A session
never changes its own settings files, and a supervisor's job runs the plugin's guard copies beside
the worktree's. Invented data only, in tmp_path; no network, no gh, no model."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HOOKS = ROOT / ".claude" / "hooks"
ANSWER = HOOKS / "permission_answer.py"
PLUGIN_HOOK = HOOKS / "plugin_hooks.py"
EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
SETTINGS = (".claude/settings.json", ".claude/settings.local.json")
OWN_RULES = (*SETTINGS, ".claude/hooks/permission_answer.py")
# what a session's own environment would change here: each test sets its own
OWN = (
    "AGK_JOB_KIND",
    "AGK_AGENT",
    "AGK_PROJECT",
    "AGK_KIND",
    "CLAUDE_CODE_REMOTE",
    "CLAUDE_CODE_ENTRYPOINT",
    "CLAUDE_PROJECT_DIR",
)
JOB = {"AGK_JOB_KIND": "build"}
ALLOW = {
    "hookSpecificOutput": {
        "hookEventName": "PermissionRequest",
        "decision": {"behavior": "allow"},
    }
}


def run(script: Path, stdin: str, cwd: Path, *args: str, env: dict | None = None):
    base = {k: v for k, v in os.environ.items() if k not in OWN}
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(script), *args],
        input=stdin,
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=cwd,
        env={**base, "CLAUDE_PROJECT_DIR": str(cwd), **(env or {})},
    )


def request(root: Path, tool: str, path: object, event: str = "PermissionRequest") -> str:
    key = "notebook_path" if tool == "NotebookEdit" else "file_path"
    return json.dumps(
        {
            "hook_event_name": event,
            "tool_name": tool,
            "tool_input": {key: str(path)},
            "cwd": str(root),
        }
    )


def answer(root: Path, tool: str, path: object, env: dict | None = None) -> dict | None:
    proc = run(ANSWER, request(root, tool, path), root, env=env)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout) if proc.stdout.strip() else None


def refusal(root: Path, tool: str, path: object, env: dict | None = None) -> str | None:
    """The reason of the plugin's PreToolUse step, or None."""
    proc = run(PLUGIN_HOOK, request(root, tool, path, "PreToolUse"), root, "pre", env=env)
    assert proc.returncode == 0, proc.stderr
    if not proc.stdout.strip():
        return None
    out = json.loads(proc.stdout)["hookSpecificOutput"]
    assert out["permissionDecision"] == "deny"
    return out["permissionDecisionReason"]


def worktree(base: Path, toml: str = 'version = "0.1.0"\n') -> Path:
    root = base / "worktree"
    (root / "scripts" / "agk").mkdir(parents=True)
    subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "init", "-q", str(root)], check=True
    )
    (root / "agk.toml").write_text(toml, encoding="utf-8")
    return root


def installed(base: Path) -> Path:
    """A project that runs its own guard copies from its worktree."""
    root = worktree(base)
    skip = shutil.ignore_patterns("__pycache__")
    for part in (".claude/hooks", ".claude/agents"):
        shutil.copytree(ROOT / part, root / part, ignore=skip)
    shutil.copytree(ROOT / "scripts/agk", root / "scripts/agk", ignore=skip, dirs_exist_ok=True)
    return root


def load_hooks():
    spec = importlib.util.spec_from_file_location("plugin_hooks", PLUGIN_HOOK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --- answer 1: an edit inside the worktree is allowed --------------------------------------------


@pytest.mark.parametrize("tool", EDIT_TOOLS)
def test_an_edit_inside_the_worktree_is_allowed(tmp_path, tool):
    """REQ-071: each edit tool, an existing file and a kit path alike."""
    root = worktree(tmp_path)
    assert answer(root, tool, root / "agk.toml") == ALLOW
    assert answer(root, tool, root / ".claude" / "agents" / "builder.md") == ALLOW


@pytest.mark.parametrize("tool", EDIT_TOOLS)
def test_a_file_of_the_hooks_folder_gets_no_answer(tmp_path, tool):
    """REQ-071: without the plugin a job runs the guard copies of its worktree, so an approved edit
    there would weaken its own guards: each guard, a new file, a subfolder, a link, another case."""
    root = worktree(tmp_path)
    hooks = root / ".claude" / "hooks"
    hooks.mkdir(parents=True)
    (root / "linked").symlink_to(hooks, target_is_directory=True)
    for path in (
        *(hooks / p.name for p in sorted(HOOKS.glob("*.py"))),
        hooks / "json.py",
        hooks / "deep" / "new.py",
        root / "linked" / "data_guard.py",
        root / "scripts" / ".." / ".claude" / "hooks" / "data_guard.py",
        root / ".Claude" / "HOOKS" / "data_guard.py",
    ):
        assert answer(root, tool, path) is None, path
    assert answer(root, tool, root / "hooks" / "a.py") == ALLOW
    assert answer(root, tool, root / ".claude" / "hooks.md") == ALLOW


def test_a_new_file_in_a_folder_that_does_not_exist_is_allowed(tmp_path):
    """REQ-071: answer 7, the resolved parent is inside."""
    root = worktree(tmp_path)
    assert answer(root, "Write", root / "new" / "deep" / "file.py") == ALLOW


def test_the_top_level_is_the_limit_for_a_session_in_a_subfolder(tmp_path):
    """REQ-071: the git top level of `cwd`; a relative path is read from `cwd`."""
    root = worktree(tmp_path)
    assert answer(root / "scripts", "Edit", root / "agk.toml") == ALLOW
    assert answer(root / "scripts", "Edit", "../agk.toml") == ALLOW
    assert answer(root / "scripts", "Edit", "../../other.txt") is None


SETTING_FORMS = {
    "solo": 'review_mode = "solo"\n',
    "team": 'review_mode = "team"\n',
    "autopilot-off": '[autopilot]\nmode = "off"\n',
    "autopilot-assist": '[autopilot]\nmode = "assist"\n',
    "autopilot-on": '[autopilot]\nmode = "on"\n',
    "hosted": 'execution = "hosted"\n',
    "local": 'execution = "local"\n',
    "clean": '[kit]\nlayout = "plugin"\n',
    "personal": '[personal]\nforge = "files"\n',
}


@pytest.mark.parametrize("name", sorted(SETTING_FORMS))
def test_every_setting_gets_the_same_answer(tmp_path, name):
    """REQ-071: answer 5, the hook reads no setting."""
    root = worktree(tmp_path, SETTING_FORMS[name])
    assert answer(root, "Edit", root / "src.py") == ALLOW
    assert answer(root, "Edit", root / SETTINGS[0]) is None
    assert answer(root, "Edit", tmp_path / "other.txt") is None


# --- answers 3a and 7: no escape -----------------------------------------------------------------


@pytest.mark.parametrize("tool", EDIT_TOOLS)
def test_a_path_outside_the_worktree_gets_no_answer(tmp_path, tool):
    """REQ-071: outside, a `..` path, and a sibling whose name starts with the worktree's."""
    root = worktree(tmp_path)
    assert answer(root, tool, tmp_path / "other.txt") is None
    assert answer(root, tool, f"{root}/scripts/../../other.txt") is None
    assert answer(root, tool, tmp_path / "worktree-2" / "a.py") is None
    assert answer(root, tool, root) is None


def test_a_link_out_of_the_worktree_gets_no_answer(tmp_path):
    """REQ-071: a linked file and a linked folder are resolved first."""
    root = worktree(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "a.txt").write_text("x\n", encoding="utf-8")
    (root / "file").symlink_to(outside / "a.txt")
    (root / "folder").symlink_to(outside, target_is_directory=True)
    assert answer(root, "Edit", root / "file") is None
    assert answer(root, "Write", root / "folder" / "new.txt") is None


def test_the_git_folder_gets_no_answer(tmp_path):
    """REQ-071: a git hook or config runs outside every guard, so it is no file of the work."""
    root = worktree(tmp_path)
    assert answer(root, "Write", root / ".git" / "hooks" / "pre-push") is None
    assert answer(root, "Edit", root / ".git" / "config") is None
    assert answer(root, "Edit", root / ".gitignore") == ALLOW


def test_a_folder_that_is_no_git_tree_gets_no_answer(tmp_path):
    """REQ-071: no top level, no limit to hold an edit to."""
    plain = tmp_path / "plain"
    plain.mkdir()
    assert answer(plain, "Edit", plain / "a.py") is None


@pytest.mark.parametrize("tool", ("Bash", "PowerShell", "Read", "WebFetch", "mcp__x__edit"))
def test_every_other_prompt_gets_no_answer(tmp_path, tool):
    """REQ-071: the merge commands and reads stay as they are."""
    root = worktree(tmp_path)
    given = {"command": "python scripts/agk/merge_cleared.py --pr 1", "file_path": f"{root}/a.py"}
    payload = {"tool_name": tool, "tool_input": given, "cwd": str(root)}
    proc = run(ANSWER, json.dumps(payload), root)
    assert proc.returncode == 0 and proc.stdout == ""


@pytest.mark.parametrize(
    "stdin",
    (
        "",
        "not json",
        "[]",
        '{"tool_name": "Edit"}',
        '{"tool_name": "Edit", "tool_input": []}',
        '{"tool_name": "Edit", "tool_input": {"file_path": 3}, "cwd": "."}',
        '{"tool_name": "Edit", "tool_input": {"file_path": ""}, "cwd": "."}',
        '{"tool_name": "Edit", "tool_input": {"file_path": "a\\u0000b"}, "cwd": "."}',
        '{"tool_name": "Edit", "tool_input": {"file_path": "a.py"}}',
        '{"tool_name": ["Edit"], "tool_input": {"file_path": "a.py"}, "cwd": "."}',
    ),
)
def test_input_it_cannot_read_never_allows(tmp_path, stdin):
    """REQ-071: answer 7, no output on an error, through the plugin's hook too."""
    root = worktree(tmp_path)
    for script, args in ((ANSWER, ()), (PLUGIN_HOOK, ("permission",))):
        proc = run(script, stdin, root, *args)
        assert proc.returncode == 0 and proc.stdout == "", proc.stderr


# --- answer 3b: a session never changes its own rules --------------------------------------------


@pytest.mark.parametrize("name", OWN_RULES)
@pytest.mark.parametrize("tool", EDIT_TOOLS)
def test_a_rule_file_is_never_allowed_and_a_job_is_refused_it(tmp_path, tool, name):
    """REQ-071: no answer, and the PreToolUse step refuses a job naming the class `settings`.
    The answering hook is one of them: a job that rewrote it would approve its own edits."""
    root = worktree(tmp_path)
    assert answer(root, tool, root / name) is None
    for env in (JOB, {"CLAUDE_CODE_ENTRYPOINT": "sdk-cli"}, {"CLAUDE_CODE_REMOTE": "true"}):
        line = refusal(root, tool, root / name, env)
        assert line and "path class settings" in line and str(root) not in line
    assert refusal(root, tool, root / name, {"CLAUDE_CODE_ENTRYPOINT": "cli"}) is None


def test_a_settings_file_is_known_by_every_spelling(tmp_path):
    """REQ-071: a `..` path, a link, another case (Windows and macOS read it alike)."""
    root = worktree(tmp_path)
    (root / ".claude").mkdir()
    (root / SETTINGS[0]).write_text("{}\n", encoding="utf-8")
    (root / "plain.json").symlink_to(root / SETTINGS[0])
    for path in (
        f"{root}/scripts/../.claude/settings.json",
        root / "plain.json",
        root / ".CLAUDE" / "Settings.JSON",
        root / "scripts" / ".claude" / "settings.json",
    ):
        assert answer(root, "Edit", path) is None, path
        assert refusal(root, "Edit", path, JOB), path


def test_a_job_edits_every_other_file_of_its_worktree(tmp_path):
    """REQ-071: the refusal is for the rule files alone."""
    root = worktree(tmp_path)
    assert refusal(root, "Edit", root / ".claude" / "hooks" / "data_guard.py", JOB) is None
    assert refusal(root, "Write", root / "agk.toml", JOB) is None


# --- answer 3c: the guard copies a session cannot change -----------------------------------------


def test_a_supervisors_job_runs_the_plugins_guard_copies(tmp_path, monkeypatch):
    """REQ-071: `project_runs_own` is False for a job of an installed project."""
    for name in OWN:
        monkeypatch.delenv(name, raising=False)
    hooks, root = load_hooks(), installed(tmp_path)
    for guard in ("data_guard.py", "relay_guard.py"):
        monkeypatch.delenv("AGK_JOB_KIND", raising=False)
        assert hooks.project_runs_own(root, guard) is True
        monkeypatch.setenv("AGK_JOB_KIND", "build")
        assert hooks.project_runs_own(root, guard) is False
    # no guard: the stop check and the nudge keep one copy, so nothing is run or said twice
    for other in ("stop_check.py", "read_nudge.py"):
        assert hooks.project_runs_own(root, other) is True


def test_an_edit_to_a_guard_in_the_worktree_does_not_free_the_job(tmp_path):
    """REQ-071: the worktree's data and conductor guards emptied, the plugin's still refuse."""
    root = installed(tmp_path)
    for guard in ("data_guard.py", "conductor_guard.py"):
        (root / ".claude" / "hooks" / guard).write_text("", encoding="utf-8")
    secret = request(root, "Read", root / ".env", "PreToolUse")
    assert "data guard" in run(PLUGIN_HOOK, secret, root, "pre", env=JOB).stdout
    assert run(PLUGIN_HOOK, secret, root, "pre").stdout == ""  # interactive: as before
    push = json.dumps(
        {
            "tool_name": "Bash",
            "tool_input": {"command": "git push origin HEAD:main"},
            "agent_type": "conductor",
            "cwd": str(root),
        }
    )
    assert "conductor guard" in run(PLUGIN_HOOK, push, root, "pre", env=JOB).stdout
    assert run(PLUGIN_HOOK, push, root, "pre").stdout == ""


# --- answers 2, 5 and 9: the registrations and the lists -----------------------------------------


def test_the_plugins_hook_gives_the_same_answer(tmp_path):
    """REQ-071: `plugin_hooks.py permission` in an installed and a clean project."""
    root = worktree(tmp_path)
    for toml in ('version = "0.1.0"\n', '[kit]\nlayout = "plugin"\n'):
        (root / "agk.toml").write_text(toml, encoding="utf-8")
        proc = run(PLUGIN_HOOK, request(root, "Edit", root / "a.py"), root, "permission")
        assert json.loads(proc.stdout) == ALLOW
        for path in (tmp_path / "a.py", root / SETTINGS[0]):
            proc = run(PLUGIN_HOOK, request(root, "Edit", path), root, "permission")
            assert proc.returncode == 0 and proc.stdout == ""


def commands(data: dict) -> list[str]:
    return [
        hook["command"]
        for groups in data["hooks"].values()
        for group in groups
        for hook in group["hooks"]
    ]


def test_both_registrations_name_the_edit_tools():
    """REQ-071: the plugin's own copy, and the project's for an installed project, which runs
    isolated (`-I`): a module written beside it is never imported in its place."""
    plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    project = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    expected = (
        'python3 "${CLAUDE_PLUGIN_ROOT}/.claude/hooks/plugin_hooks.py" permission',
        'python3 -I "$CLAUDE_PROJECT_DIR"/.claude/hooks/permission_answer.py',
    )
    for data, command in zip((plugin, project), expected, strict=True):
        (entry,) = data["hooks"]["PermissionRequest"]
        (hook,) = entry["hooks"]
        assert entry["matcher"] == "|".join(EDIT_TOOLS)
        assert hook == {"type": "command", "command": command, "timeout": 10}
    assert not [c for c in commands(plugin) if "CLAUDE_PROJECT_DIR" in c]
    assert all("${CLAUDE_PLUGIN_ROOT}/" in c for c in commands(plugin))


def test_the_kit_asks_before_no_edit():
    """REQ-071: no `ask` entry of the settings or of a kit template names an edit tool."""
    settings = ROOT / ".claude" / "settings.json"
    templates = ROOT / "kit" / "templates"
    found = sorted(templates.rglob("*settings*.json")) if templates.is_dir() else []
    for path in (settings, *found):
        rules = json.loads(path.read_text(encoding="utf-8")).get("permissions", {})
        held = [r for r in rules.get("ask", []) if r.split("(")[0] in EDIT_TOOLS]
        assert held == [], path.name
    assert json.loads(settings.read_text(encoding="utf-8"))["permissions"]["ask"] == [
        "Bash(python scripts/agk/merge_cleared.py*)",
        "Bash(*conductor.py*merge-queue*)",
    ]


def test_the_settings_files_are_denied():
    """REQ-071: answer 3b, for every session that loads the project's settings."""
    data = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    for name in SETTINGS:
        for tool in ("Edit", "Write"):
            assert f"{tool}(/{name})" in data["permissions"]["deny"]
