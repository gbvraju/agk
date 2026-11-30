"""Tests of the plugin's hooks and agents (SPEC-0071 rule 4, brief #1454, ADR-0612; REQ-078).

A stub plugin root is a copy of the plugin's `.claude-plugin/`, `.claude/hooks/` and
`scripts/agk/` in tmp_path; the projects are git-free trees of invented data. No network, no
gh, no model.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SECRET_SAMPLES = (
    ".env",
    ".env.local",
    "x.pem",
    "x.key",
    "x.p12",
    "x.pfx",
    "id_rsa",
    "x.tfstate",
    "x.tfstate.1",
    "secrets.json",
    "x.log",
    "x.log.1",
)  # data_guard.SAMPLES
MATCHER = "Read|Grep|Glob|Bash|PowerShell|Edit|Write|MultiEdit|NotebookEdit"
PUSH = "git push origin HEAD:main"


@pytest.fixture(scope="module")
def plugin(tmp_path_factory) -> Path:
    stub = tmp_path_factory.mktemp("plugin")
    for part in (".claude-plugin", ".claude/hooks", ".claude/agents", "scripts/agk"):
        shutil.copytree(ROOT / part, stub / part, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(ROOT / ".claude" / "settings.json", stub / ".claude" / "settings.json")
    return stub


def project(base: Path, layout: str, plugin: Path | None = None) -> Path:
    """`clean`: `[kit] layout = "plugin"` and no kit file; `installed`: the project's own hooks."""
    root = base / layout
    root.mkdir()
    if layout == "clean":
        (root / "agk.toml").write_text('[kit]\nlayout = "plugin"\n', encoding="utf-8")
    elif layout == "installed":
        (root / "agk.toml").write_text('version = "0.1.0"\n', encoding="utf-8")
        for part in (".claude/hooks", ".claude/agents", "scripts/agk"):
            shutil.copytree(
                plugin / part, root / part, ignore=shutil.ignore_patterns("__pycache__")
            )
    return root


def hook(script: Path, root: Path, payload: dict, *args: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(root), "HOME": str(root)}
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(script), *args],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
        cwd=root,
    )


def pre(root: Path, tool: str, agent: str | None = None, **tool_input) -> dict:
    payload = {
        "hook_event_name": "PreToolUse",
        "tool_name": tool,
        "tool_input": tool_input,
        "cwd": str(root),
    }
    return {**payload, "agent_type": agent} if agent else payload


def reason(proc: subprocess.CompletedProcess) -> str | None:
    if not proc.stdout.strip():
        return None
    out = json.loads(proc.stdout)["hookSpecificOutput"]
    assert out["permissionDecision"] == "deny"
    return out["permissionDecisionReason"]


def plugin_pre(plugin: Path, root: Path, payload: dict) -> subprocess.CompletedProcess:
    return hook(plugin / ".claude" / "hooks" / "plugin_hooks.py", root, payload, "pre")


# --- the registration (rule 4) -------------------------------------------------------------------


def test_ac1_the_plugin_registers_its_hooks_and_the_manifest_agents():
    """REQ-078 AC1: plugin.json runs both hooks from the plugin and lists the manifest's agents."""
    data = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    (pre_entry,) = data["hooks"]["PreToolUse"]
    (pre_hook,) = pre_entry["hooks"]
    assert pre_entry["matcher"] == MATCHER
    assert (
        pre_hook["command"] == 'python3 "${CLAUDE_PLUGIN_ROOT}/.claude/hooks/plugin_hooks.py" pre'
    )
    assert pre_hook["timeout"] == 10 and pre_hook["onFailure"] == "block"
    ((stop_hook,),) = [e["hooks"] for e in data["hooks"]["Stop"]]
    assert stop_hook["command"].endswith('/.claude/hooks/plugin_hooks.py" stop')
    manifest = json.loads((ROOT / "kit" / "manifest.json").read_text(encoding="utf-8"))
    agents = sorted("./" + p for p in manifest["verbatim"] if p.startswith(".claude/agents/"))
    assert sorted(data["agents"]) == agents
    assert all((ROOT / a).is_file() for a in agents)
    assert ".claude/hooks/plugin_hooks.py" in manifest["verbatim"]


def test_ac1_every_guarded_agent_has_its_guard_in_the_plugin_hook():
    """REQ-078 AC1: each agent whose file names a guard is guarded the same way as `agk:<name>`."""
    spec = importlib.util.spec_from_file_location(
        "plugin_hooks", ROOT / ".claude/hooks/plugin_hooks.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for path in sorted((ROOT / ".claude" / "agents").glob("*.md")):
        text = path.read_text(encoding="utf-8").split("\n---", 1)[0]
        named = [w for w in text.split('"') if w.startswith("/.claude/hooks/")]
        expected = tuple(named[0].removeprefix("/.claude/hooks/").split()) if named else None
        assert module.ROLE_GUARDS.get(path.stem) == expected, path.name


# --- security first: the data guard in both layouts (answer 3) ----------------------------------


@pytest.mark.parametrize("name", SECRET_SAMPLES)
def test_ac1_the_data_guard_refuses_each_secret_shape_alike_in_both_layouts(tmp_path, plugin, name):
    """REQ-078 AC1: a planted secret file is refused from the plugin exactly as when installed."""
    clean, installed = project(tmp_path, "clean"), project(tmp_path, "installed", plugin)
    seen = []
    for root in (clean, installed):
        (root / name).write_text("invented\n", encoding="utf-8")
        for payload in (
            pre(root, "Read", file_path=str(root / name)),
            pre(root, "Bash", command=f"cat {name}"),
        ):
            if root is clean:
                seen.append(reason(plugin_pre(plugin, root, payload)))
            else:
                seen.append(reason(hook(root / ".claude/hooks/data_guard.py", root, payload)))
    assert seen[:2] == seen[2:] and all(seen), seen
    assert all(line.startswith("data guard: ") and name not in line for line in seen)


def test_ac1_a_key_shaped_value_in_an_example_file_is_refused_in_a_clean_project(tmp_path, plugin):
    """REQ-078 AC1: the guard's content scan runs from the plugin too."""
    root = project(tmp_path, "clean")
    key = "api_key = " + hashlib.sha256(b"brief-1454-1").hexdigest()[:40] + "\n"
    (root / ".env.example").write_text(key, encoding="utf-8")
    line = reason(plugin_pre(plugin, root, pre(root, "Read", file_path=str(root / ".env.example"))))
    assert line and line.startswith("data guard: secret-file")
    (root / ".env.example").write_text("API_KEY=\n", encoding="utf-8")
    assert (
        reason(plugin_pre(plugin, root, pre(root, "Read", file_path=str(root / ".env.example"))))
        is None
    )


@pytest.mark.parametrize("layout", ["installed", "none", "kit"])
def test_ac7_the_plugin_adds_no_second_data_guard_where_the_project_runs_its_own(
    tmp_path, plugin, layout
):
    """REQ-078 AC7: an installed project, a non-agk project and the kit's tree keep their own."""
    root = ROOT if layout == "kit" else project(tmp_path, layout, plugin)
    payload = pre(root, "Bash", command="cat .env")
    proc = plugin_pre(plugin, root, payload)
    assert proc.returncode == 0 and proc.stdout == ""


# --- the agents' guards (fact 2: a plugin agent's frontmatter hooks do not fire) -----------------


@pytest.mark.parametrize("layout", ["clean", "installed"])
def test_ac1_a_plugin_conductor_gets_its_guard_in_both_layouts(tmp_path, plugin, layout):
    """REQ-078 AC1: `agk:conductor` is refused a push; the steward and architect likewise."""
    root = project(tmp_path, layout, plugin)
    for agent in (
        "agk:conductor",
        "agk:shadow",
        "agk:steward",
        "agk:architect",
        "agk:architect-review",
    ):
        line = reason(plugin_pre(plugin, root, pre(root, "Bash", agent, command=PUSH)))
        assert line, agent
    assert reason(plugin_pre(plugin, root, pre(root, "Bash", None, command="git status"))) is None


def test_ac7_a_project_agent_and_an_unguarded_tool_get_no_plugin_guard(tmp_path, plugin):
    """REQ-078 AC7: the project's own `conductor` keeps its own hook; Read is not matched."""
    root = project(tmp_path, "installed", plugin)
    assert reason(plugin_pre(plugin, root, pre(root, "Bash", "conductor", command=PUSH))) is None
    assert (
        reason(plugin_pre(plugin, root, pre(root, "Read", "agk:conductor", file_path="README.md")))
        is None
    )
    assert (
        reason(plugin_pre(plugin, root, pre(root, "Bash", "agk:drift-auditor", command=PUSH)))
        is None
    )


@pytest.mark.parametrize("stdin, event", [("not json", "pre"), ("[]", "pre"), ("{}", "other")])
def test_ac1_input_it_cannot_read_denies(tmp_path, plugin, stdin, event):
    """REQ-078 AC1: the plugin hook fails closed, naming no value."""
    root = project(tmp_path, "clean")
    proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(plugin / ".claude/hooks/plugin_hooks.py"), event],
        input=stdin,
        capture_output=True,
        text=True,
        cwd=root,
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(root)},
    )
    if event == "pre":
        assert reason(proc).startswith("plugin hooks: cannot-judge")
    assert proc.returncode == 0 and stdin not in proc.stdout


# --- the stop check from the plugin ---------------------------------------------------------------


def load_stop(plugin: Path):
    sys.path.insert(0, str(plugin / "scripts" / "agk"))
    spec = importlib.util.spec_from_file_location(
        "stop_check_b", plugin / ".claude/hooks/stop_check.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_ac1_the_stop_check_runs_the_gate_and_scripts_from_the_plugin(
    tmp_path, plugin, monkeypatch
):
    """REQ-078 AC1: in a clean project the gate is the plugin's resolver; installed keeps make."""
    monkeypatch.delenv("CLAUDE_PLUGIN_ROOT", raising=False)
    monkeypatch.delitem(sys.modules, "kit_root", raising=False)  # the stub plugin's own copy
    monkeypatch.setattr(sys, "path", list(sys.path))
    stop = load_stop(plugin)
    clean, installed = project(tmp_path, "clean"), project(tmp_path, "installed", plugin)
    gate, moved = stop.kit_forms(str(clean), [("scripts/agk/check_example.py", "--x")])
    kit = (plugin / "scripts" / "agk").resolve()
    assert gate[1:] == [str(kit / "kit_root.py"), "governance"]
    assert moved == [(str(kit / "check_example.py"), "--x")]
    assert stop.kit_forms(str(installed), None) == (stop.MAKE_GATE, None)
    assert stop.kit_forms(str(installed), [("scripts/agk/a.py",)])[1] == [("scripts/agk/a.py",)]


# --- the fix list on 1e0a895 --------------------------------------------------------------------


@pytest.mark.parametrize("agent", ["conductor", "agk:conductor", "other:conductor"])
def test_ac1_every_spelling_of_a_guarded_role_gets_its_guard_in_a_clean_project(
    tmp_path, plugin, agent
):
    """REQ-078 AC1: bare `--agent conductor` (recorded as `agk:conductor`), any spelling, denies."""
    root = project(tmp_path, "clean")
    assert reason(plugin_pre(plugin, root, pre(root, "Bash", agent, command=PUSH)))


def test_ac1_a_session_in_a_subfolder_of_a_clean_project_gets_the_data_guard(tmp_path, plugin):
    """REQ-078 AC1: the project is the git top level, not the session's folder."""
    root = project(tmp_path, "clean")
    subprocess.run(["git", "init", "-q", str(root)], check=True)  # nosec B603 B607 - fixed list
    (root / ".env").write_text("invented\n", encoding="utf-8")
    (root / "src").mkdir()
    sub = root / "src"
    payload = pre(sub, "Read", file_path=str(root / ".env"))
    line = reason(hook(plugin / ".claude/hooks/plugin_hooks.py", sub, payload, "pre"))
    assert line and line.startswith("data guard: secret-file")


def fake_plugin(tmp_path: Path, guard: str, body: str | None) -> Path:
    hooks = tmp_path / "fake" / ".claude" / "hooks"
    hooks.mkdir(parents=True)
    shutil.copy(ROOT / ".claude/hooks/plugin_hooks.py", hooks / "plugin_hooks.py")
    if body is not None:
        (hooks / guard).write_text(body, encoding="utf-8")
    return hooks / "plugin_hooks.py"


CRASH = "import sys\nsys.exit('a failure at /home/member-example-1/private/path')\n"


@pytest.mark.parametrize("body", [None, CRASH, "import time\ntime.sleep(8)\n"])
def test_ac1_a_missing_crashing_or_slow_guard_denies_with_the_fixed_line(tmp_path, body):
    """REQ-078 AC1: no guard message (or path) is passed on, and the hook stays in its budget."""
    script = fake_plugin(tmp_path, "data_guard.py", body)
    root = project(tmp_path, "clean")
    proc = hook(script, root, pre(root, "Bash", command="ls"), "pre")
    assert reason(proc).startswith("plugin hooks: cannot-judge")
    assert "member-example-1" not in proc.stdout + proc.stderr


STOP = 'import json\nprint(json.dumps({"decision": "block", "reason": "stub stop ran"}))\n'


def test_ac1_the_stop_dispatch_runs_the_stop_check_in_a_clean_project_only(tmp_path, plugin):
    """REQ-078 AC1: the Stop hook reaches the plugin's stop check; installed keeps its own."""
    script = fake_plugin(tmp_path, "stop_check.py", STOP)
    clean, installed = project(tmp_path, "clean"), project(tmp_path, "installed", plugin)
    payload = {"hook_event_name": "Stop", "stop_hook_active": False}
    out = hook(script, clean, {**payload, "cwd": str(clean)}, "stop").stdout
    assert json.loads(out) == {"decision": "block", "reason": "stub stop ran"}
    assert hook(script, installed, {**payload, "cwd": str(installed)}, "stop").stdout == ""


def test_ac1_a_crashing_stop_check_blocks_once(tmp_path):
    """REQ-078 AC1: a stop check that cannot run blocks the stop once, then allows it."""
    script = fake_plugin(tmp_path, "stop_check.py", CRASH)
    root = project(tmp_path, "clean")
    first = hook(script, root, {"stop_hook_active": False, "cwd": str(root)}, "stop").stdout
    assert json.loads(first)["reason"].startswith("plugin hooks: cannot-judge")
    assert hook(script, root, {"stop_hook_active": True, "cwd": str(root)}, "stop").stdout == ""


def test_ac1_the_guards_see_the_top_level_as_the_project(tmp_path):
    """REQ-078 AC1: a stop in a subfolder runs the stop check against the project's top level."""
    body = "import json, os\nprint(json.dumps({'reason': os.environ['CLAUDE_PROJECT_DIR']}))\n"
    script = fake_plugin(tmp_path, "stop_check.py", body)
    root = project(tmp_path, "clean")
    subprocess.run(["git", "init", "-q", str(root)], check=True)  # nosec B603 B607 - fixed list
    (root / "src").mkdir()
    out = hook(script, root / "src", {"stop_hook_active": False}, "stop").stdout
    assert Path(json.loads(out)["reason"]).resolve() == root.resolve()


# --- the PowerShell tool (brief #1763, ADR-0738): the five guarded roles refuse it --------------

ROLES = ("agk:steward", "agk:conductor", "agk:shadow", "agk:architect", "agk:architect-review")
PWSH = "Remove-Item -Recurse invented-folder"


def powershell_refused(line: str | None) -> bool:
    return bool(line) and line.endswith("denies the PowerShell tool; use Bash (tool: PowerShell)")


@pytest.mark.parametrize("layout", ["clean", "installed"])
def test_ac1_a_guarded_role_is_refused_the_powershell_tool_in_both_layouts(
    tmp_path, plugin, layout
):
    """REQ-078 AC1: each of the five roles' PowerShell calls reaches its guard and is refused,
    naming the tool and never the command; the main session keeps its PowerShell tool."""
    root = project(tmp_path, layout, plugin)
    for agent in ROLES:
        for tool in ("PowerShell", "powershell"):  # compared without case
            line = reason(plugin_pre(plugin, root, pre(root, tool, agent, command=PWSH)))
            assert powershell_refused(line), (agent, tool, line)
            assert PWSH not in line and "Remove-Item" not in line
    assert reason(plugin_pre(plugin, root, pre(root, "PowerShell", None, command=PWSH))) is None


@pytest.mark.parametrize(
    "guard, args",
    [
        ("steward_guard.py", ()),
        ("conductor_guard.py", ()),
        ("conductor_guard.py", ("--shadow",)),
        ("architect_guard.py", ()),
        ("architect_guard.py", ("--review",)),
    ],
)
def test_ac1_each_installed_role_guard_refuses_the_powershell_tool(tmp_path, plugin, guard, args):
    """REQ-078 AC1: installed, the role file's own hook runs its guard, which refuses it."""
    root = project(tmp_path, "installed", plugin)
    for tool in ("PowerShell", "POWERSHELL"):
        line = reason(
            hook(root / ".claude/hooks" / guard, root, pre(root, tool, command=PWSH), *args)
        )
        assert powershell_refused(line), (guard, args, tool, line)
        assert line.split(":", 1)[0] in ("steward guard", "conductor guard", "architect guard")


def test_ac1_each_guarded_role_file_matches_the_powershell_tool():
    """REQ-078 AC1: the five role files' PreToolUse matchers name PowerShell beside Bash."""
    for name in ("steward", "conductor", "shadow", "architect", "architect-review"):
        front = (ROOT / ".claude" / "agents" / f"{name}.md").read_text(encoding="utf-8")
        front = front.split("\n---", 1)[0]
        matchers = [
            ln.split(":", 1)[1].strip().strip('"')
            for ln in front.splitlines()
            if ln.strip().startswith("- matcher:")
        ]
        assert matchers and all("PowerShell" in m.split("|") for m in matchers), name


# --- the safety floor of a clean project (brief #2218, ADR-0919) --------------------------------

FLOOR = {
    "git push --force origin main": "git history",
    "git reset --hard": "git history",
    "gh pr merge 3 --squash": "direct merge",
    "gh api -X PUT repos/example/shop/pulls/3/merge": "direct merge",
}


def settings_rules(kind: str) -> list[str]:
    """The `Bash(...)` entries of the kit's settings; none in a copy of the tests without them."""
    path = ROOT / ".claude" / "settings.json"
    if not path.is_file():  # collected outside the kit (test_agk_mk copies only tests/kit)
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [r[5:-1] for r in data["permissions"][kind] if r.startswith("Bash(")]


def sample(rule: str) -> str:
    """A command the rule matches: `x` for each wildcard, `:*` as a following word."""
    body = rule[:-2] + " x" if rule.endswith(":*") else rule
    return body.replace("*", "x")


@pytest.mark.parametrize("agent", [None, "agk:builder"])
@pytest.mark.parametrize("command", sorted(FLOOR))
def test_req078_a_clean_project_denies_the_floor_commands_in_every_session(
    tmp_path, plugin, agent, command
):
    """REQ-078: brief #2218 answers 1 and 6 (any session; the class is named, not the command)."""
    root = project(tmp_path, "clean")
    line = reason(plugin_pre(plugin, root, pre(root, "Bash", agent, command=command)))
    assert line and FLOOR[command] in line
    assert command not in line


@pytest.mark.parametrize("command", sorted(FLOOR))
def test_req078_an_installed_project_keeps_its_own_settings_for_the_floor(
    tmp_path, plugin, command
):
    """REQ-078: brief #2218 answer 3 (installed: `.claude/settings.json` decides; nothing twice)."""
    root = project(tmp_path, "installed", plugin)
    assert reason(plugin_pre(plugin, root, pre(root, "Bash", None, command=command))) is None


@pytest.mark.parametrize("rule", settings_rules("deny"))
def test_req078_each_bash_deny_entry_of_the_settings_is_denied_in_a_clean_project(
    tmp_path, plugin, rule
):
    """REQ-078: brief #2218 answer 5 (one list: a new deny rule holds in both layouts)."""
    root = project(tmp_path, "clean")
    command = sample(rule)
    line = reason(plugin_pre(plugin, root, pre(root, "Bash", None, command=command)))
    assert line and line.startswith("plugin hooks: refused"), command


@pytest.mark.parametrize(
    "command",
    [
        "git status && git push --force origin main",
        "git fetch origin; git reset --hard origin/main",
        "  git   push   --force  origin main",
    ],
)
def test_req078_a_floor_command_inside_a_longer_line_is_denied(tmp_path, plugin, command):
    """REQ-078: brief #2218 answer 1 (each part of a compound line is matched)."""
    root = project(tmp_path, "clean")
    assert reason(plugin_pre(plugin, root, pre(root, "Bash", None, command=command)))


def test_req078_the_floor_holds_for_the_powershell_tool(tmp_path, plugin):
    """REQ-078: brief #2218 answer 1 (a Bash or PowerShell command)."""
    root = project(tmp_path, "clean")
    line = reason(plugin_pre(plugin, root, pre(root, "PowerShell", None, command=PUSH + " -f")))
    assert line and "git history" in line


@pytest.mark.parametrize("rule", settings_rules("allow"))
def test_req078_each_allowed_command_of_the_settings_passes_the_floor(tmp_path, plugin, rule):
    """REQ-078: brief #2218 answer 4 (the conductor's merge path and every allowed form pass)."""
    root = project(tmp_path, "clean")
    command = sample(rule)
    assert reason(plugin_pre(plugin, root, pre(root, "Bash", None, command=command))) is None


@pytest.mark.parametrize("command", ["git status", "git push origin claude/brief-1"])
def test_req078_ordinary_commands_pass_the_floor(tmp_path, plugin, command):
    """REQ-078: brief #2218 answer 1 (only the deny list is refused)."""
    root = project(tmp_path, "clean")
    assert reason(plugin_pre(plugin, root, pre(root, "Bash", None, command=command))) is None


def test_req078_a_comment_naming_the_merge_path_does_not_open_the_floor(tmp_path, plugin):
    """REQ-078: brief #2218 answer 4 (a direct merge stays refused whatever the line names)."""
    root = project(tmp_path, "clean")
    command = "gh pr merge 3 --squash # the conductor's merge path"
    assert "direct merge" in reason(
        plugin_pre(plugin, root, pre(root, "Bash", None, command=command))
    )


def test_req078_an_unreadable_agk_toml_fails_closed(tmp_path, plugin):
    """REQ-078: brief #2218 answer 4 (`agk.toml` that cannot be read: the fixed `DENY` line)."""
    root = project(tmp_path, "clean")
    (root / "agk.toml").write_text("[kit\nlayout = ", encoding="utf-8")
    line = reason(plugin_pre(plugin, root, pre(root, "Bash", None, command="git status")))
    assert line and line.startswith("plugin hooks: cannot-judge")
