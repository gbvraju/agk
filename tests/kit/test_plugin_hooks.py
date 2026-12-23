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


# set per test only: the cloud's (brief #2490) and a job's (brief #2551), which the session
# that runs these tests may hold itself
CLOUD_VARS = (
    "CLAUDE_CODE_REMOTE",
    "AGK_AGENT",
    "AGK_PROJECT",
    "AGK_JOB_KIND",
    "CLAUDE_CODE_ENTRYPOINT",
)


def hook(
    script: Path, root: Path, payload: dict, *args: str, env: dict | None = None
) -> subprocess.CompletedProcess:
    base = {k: v for k, v in os.environ.items() if k not in CLOUD_VARS}
    env = {**base, "CLAUDE_PROJECT_DIR": str(root), "HOME": str(root), **(env or {})}
    env = {k: v for k, v in env.items() if v is not None}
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


def plugin_pre(
    plugin: Path, root: Path, payload: dict, env: dict | None = None
) -> subprocess.CompletedProcess:
    return hook(plugin / ".claude" / "hooks" / "plugin_hooks.py", root, payload, "pre", env=env)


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
    shutil.copy(ROOT / ".claude/settings.json", hooks.parent / "settings.json")  # the floor's list
    if body is not None:
        (hooks / guard).write_text(body, encoding="utf-8")
    return hooks / "plugin_hooks.py"


CRASH = "import sys\nsys.exit('a failure at /home/member-example-1/private/path')\n"


@pytest.mark.parametrize(
    "body, cause",
    [
        (None, "data_guard.py missing"),
        (CRASH, "data_guard.py crash"),
        ("import time\ntime.sleep(12)\n", "data_guard.py timeout"),
    ],
)
def test_ac1_a_missing_crashing_or_slow_guard_denies_with_the_fixed_line(tmp_path, body, cause):
    """REQ-078 AC1: no guard message (or path) is passed on, and the hook stays in its budget;
    brief #2608 answer 1 (b): the line names the guard and the cause."""
    script = fake_plugin(tmp_path, "data_guard.py", body)
    root = project(tmp_path, "clean")
    proc = hook(script, root, pre(root, "Bash", command="ls"), "pre")
    assert reason(proc) == f"plugin hooks: cannot-judge ({cause}): ask the person to run it"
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


# --- a cloud session's role and project (brief #2490, ADR-1025; REQ-073) -------------------------

CANARY = "agk-guard-canary"
GUARDED = ("architect", "architect-review", "conductor", "shadow", "steward")
CLOUD = {"CLAUDE_CODE_REMOTE": "true", "CLAUDE_PROJECT_DIR": None}


def clone(base: Path, name: str, toml: str = 'version = "0.1.0"\n') -> Path:
    """A git clone of invented data holding `agk.toml` (no remote, no network)."""
    root = base / name
    root.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(root)], check=True)  # nosec B603 B607 - fixed list
    (root / "agk.toml").write_text(toml, encoding="utf-8")
    return root


def workspace(base: Path, *names: str) -> Path:
    """A cloud workspace: a folder that is no git repository, holding clones."""
    space = base / "workspace"
    space.mkdir()
    for name in names:
        clone(space, name)
    return space


def allowed(proc: subprocess.CompletedProcess) -> bool:
    """Allowed, and not a crash that a blank output would hide."""
    return proc.returncode == 0 and reason(proc) is None


def bash(root: Path, command: str, agent: str | None = None) -> dict:
    return pre(root, "Bash", agent, command=command)


def test_req073_the_role_comes_from_agk_agent_when_the_session_has_no_agent_type(tmp_path, plugin):
    """REQ-073: brief #2490 answer 1 (a cloud main session has no agent type)."""
    root = project(tmp_path, "clean")
    line = reason(plugin_pre(plugin, root, bash(root, PUSH), {"AGK_AGENT": "conductor"}))
    assert line and line.startswith("conductor guard")
    assert allowed(plugin_pre(plugin, root, bash(root, PUSH)))  # unset: today's behaviour


@pytest.mark.parametrize("role", [*GUARDED, "builder"])
def test_req073_the_canary_names_each_role_from_agk_agent(tmp_path, plugin, role):
    """REQ-073: brief #2490 answer 4 (refused naming the role and the project, for every role)."""
    root = project(tmp_path, "clean")
    line = reason(plugin_pre(plugin, root, bash(root, CANARY), {"AGK_AGENT": role}))
    assert line == f"guard active: {role}, project {root}"


def test_req073_the_canary_with_no_role_and_in_a_compound_line(tmp_path, plugin):
    """REQ-073: brief #2490 answers 4 and 8 (no role names `none`; a compound line is refused)."""
    root = project(tmp_path, "clean")
    assert reason(plugin_pre(plugin, root, bash(root, CANARY))) == (
        f"guard active: none, project {root}"
    )
    line = reason(plugin_pre(plugin, root, bash(root, f"cd /tmp && {CANARY}")))
    assert line == f"guard active: none, project {root}"
    space = tmp_path / "empty"
    space.mkdir()
    line = reason(plugin_pre(plugin, space, bash(space, CANARY), {"CLAUDE_PROJECT_DIR": None}))
    assert line == "guard active: none, project none"  # every session, even outside a project


def test_req073_the_canary_names_a_role_from_the_agent_type(tmp_path, plugin):
    """REQ-073: brief #2490 answer 4 (a laptop's `--agent` names the role as today)."""
    root = project(tmp_path, "clean")
    line = reason(plugin_pre(plugin, root, bash(root, CANARY, "agk:conductor")))
    assert line == f"guard active: conductor, project {root}"


@pytest.mark.parametrize("value", ["other", "agk:conductor", "Conductor"])
def test_req073_an_unknown_agk_agent_refuses_every_call_naming_the_setting(tmp_path, plugin, value):
    """REQ-073: brief #2490 answer 6 (the setting is named, never the value)."""
    root = project(tmp_path, "clean")
    (root / "notes.md").write_text("invented\n", encoding="utf-8")
    payload = pre(root, "Read", file_path=str(root / "notes.md"))
    line = reason(plugin_pre(plugin, root, payload, {"AGK_AGENT": value}))
    assert line and "(setting: AGK_AGENT)" in line and value not in line


def test_req073_a_builder_from_agk_agent_runs_no_role_guard(tmp_path, plugin):
    """REQ-073: brief #2490 answer 6 (`builder`: the data and relay guards only, as today)."""
    root = project(tmp_path, "clean")
    proc = plugin_pre(plugin, root, bash(root, PUSH), {"AGK_AGENT": "builder"})
    assert allowed(proc)
    force = bash(root, "git push --force origin HEAD")
    assert "git history" in reason(plugin_pre(plugin, root, force, {"AGK_AGENT": "builder"}))
    (root / ".env").write_text("invented\n", encoding="utf-8")
    payload = pre(root, "Read", file_path=str(root / ".env"))
    line = reason(plugin_pre(plugin, root, payload, {"AGK_AGENT": "builder"}))
    assert line and line.startswith("data guard: secret-file")


def test_req073_a_mismatch_runs_both_guards_and_names_both_roles(tmp_path, plugin):
    """REQ-073: brief #2490 answer 1 and Q-B37-1 (each refusal stands; never weaker than either)."""
    root = project(tmp_path, "clean")
    payload = bash(root, "echo agk-guard-probe", "agk:steward")
    assert allowed(plugin_pre(plugin, root, payload))  # the steward alone allows it
    env = {**CLOUD, "CLAUDE_PROJECT_DIR": str(root), "AGK_AGENT": "conductor"}
    line = reason(plugin_pre(plugin, root, payload, env))
    assert line and line.startswith("conductor guard")
    assert "agent steward" in line and "AGK_AGENT conductor" in line
    line = reason(plugin_pre(plugin, root, bash(root, CANARY, "agk:steward"), env))
    assert line == f"guard active: steward and conductor, project {root}"


def test_req073_on_a_laptop_a_subagent_keeps_todays_guard(tmp_path, plugin):
    """REQ-073: brief #2490 answer 7 (laptop unchanged: an agent type decides there alone)."""
    root = project(tmp_path, "clean")
    payload = bash(root, "echo agk-guard-probe", "agk:reader")
    assert allowed(plugin_pre(plugin, root, payload, {"AGK_AGENT": "conductor"}))
    env = {**CLOUD, "CLAUDE_PROJECT_DIR": str(root), "AGK_AGENT": "conductor"}
    line = reason(plugin_pre(plugin, root, payload, env))  # the cloud: the role still holds
    assert line and line.startswith("conductor guard")


def test_req073_the_one_agk_clone_of_a_workspace_is_the_project(tmp_path, plugin):
    """REQ-073: brief #2490 answer 2 (a workspace folder of clones; the guards see the clone)."""
    space = workspace(tmp_path, "kit")
    (space / "notes").mkdir()  # a folder that is no clone is not counted
    env = {**CLOUD, "AGK_AGENT": "conductor"}
    line = reason(plugin_pre(plugin, space, bash(space, CANARY), env))
    assert line == f"guard active: conductor, project {space / 'kit'}"
    line = reason(plugin_pre(plugin, space, bash(space, PUSH), env))
    assert line and line.startswith("conductor guard")


@pytest.mark.parametrize("names", [("kit", "portal"), ()])
@pytest.mark.parametrize("role", ["steward", "builder"])
def test_req073_a_workspace_with_no_single_project_refuses_a_role(tmp_path, plugin, names, role):
    """REQ-073: brief #2490 answers 2, 6 and 8 (two clones or none: any role of `AGK_AGENT`, the
    builder too, is refused naming `AGK_PROJECT`; with no role the call goes on, as a session
    outside a project today)."""
    space = workspace(tmp_path, *names)
    (space / ".env").write_text("invented\n", encoding="utf-8")
    payload = pre(space, "Read", file_path=str(space / ".env"))
    line = reason(plugin_pre(plugin, space, payload, {**CLOUD, "AGK_AGENT": role}))
    assert line and "(setting: AGK_PROJECT)" in line and str(space) not in line
    assert allowed(plugin_pre(plugin, space, payload, CLOUD))


@pytest.mark.parametrize("role", ["conductor", "builder"])
def test_req073_in_the_cloud_a_role_outside_an_agk_project_is_refused(tmp_path, plugin, role):
    """REQ-073: brief #2490 answers 2 and 8 (in the cloud a role whose folder is a clone with no
    `agk.toml` would lose its data and relay guards: refused naming `AGK_PROJECT`; no role, or a
    laptop, as today)."""
    other = clone(tmp_path, "other")
    (other / "agk.toml").unlink()
    payload = bash(other, "git status")
    line = reason(plugin_pre(plugin, other, payload, {**CLOUD, "AGK_AGENT": role}))
    assert line and "(setting: AGK_PROJECT)" in line and str(other) not in line
    assert allowed(plugin_pre(plugin, other, payload, CLOUD))
    laptop = {"CLAUDE_PROJECT_DIR": None, "AGK_AGENT": "builder"}
    assert allowed(plugin_pre(plugin, other, payload, laptop))


def test_req073_on_a_laptop_a_folder_outside_a_project_keeps_todays_steward(tmp_path, plugin):
    """REQ-073: brief #2490 answer 7 (no workspace search on a laptop: plain claude in an empty
    folder still opens the plugin's steward, SPEC-0066 rule 4)."""
    space = workspace(tmp_path, "kit", "portal")
    payload = pre(space, "Read", file_path=str(space / "kit" / "agk.toml"))
    env = {"CLAUDE_PROJECT_DIR": None}
    assert allowed(plugin_pre(plugin, space, {**payload, "agent_type": "agk:steward"}, env))


def test_req073_agk_project_names_the_project_even_from_another_clone(tmp_path, plugin):
    """REQ-073: brief #2490 answers 2 and 8 (two clones: `AGK_PROJECT` picks one; a session that
    moves into the other clone is still judged against it)."""
    space = workspace(tmp_path, "kit", "portal")
    env = {**CLOUD, "AGK_AGENT": "conductor", "AGK_PROJECT": str(space / "kit")}
    for cwd in (space, space / "portal"):
        line = reason(plugin_pre(plugin, cwd, bash(cwd, CANARY), env))
        assert line == f"guard active: conductor, project {space / 'kit'}"


@pytest.mark.parametrize("kind", ["missing", "no-toml", "no-git"])
def test_req073_an_agk_project_that_is_no_agk_clone_is_refused(tmp_path, plugin, kind):
    """REQ-073: brief #2490 answer 6 (`AGK_PROJECT` names the setting, never the path)."""
    space = workspace(tmp_path, "kit")
    target = space / "elsewhere"
    if kind == "no-toml":
        target = clone(space, "elsewhere")
        (target / "agk.toml").unlink()
    elif kind == "no-git":
        target.mkdir()
        (target / "agk.toml").write_text('version = "0.1.0"\n', encoding="utf-8")
    env = {**CLOUD, "AGK_PROJECT": str(target)}
    line = reason(plugin_pre(plugin, space, bash(space, "git status"), env))
    assert line and "(setting: AGK_PROJECT)" in line and str(target) not in line


def test_req073_in_the_cloud_an_installed_project_runs_every_guard_from_the_plugin(
    tmp_path, plugin
):
    """REQ-073: brief #2490 answer 3 (the cloud loads no project settings, so the plugin's data
    guard, floor and role guard run for an installed project too; elsewhere as today)."""
    root = project(tmp_path, "installed", plugin)
    (root / ".env").write_text("invented\n", encoding="utf-8")
    read = pre(root, "Read", file_path=str(root / ".env"))
    cloud = {"CLAUDE_CODE_REMOTE": "true"}
    for value in (None, "false", "1"):
        assert allowed(plugin_pre(plugin, root, read, {"CLAUDE_CODE_REMOTE": value}))
    line = reason(plugin_pre(plugin, root, read, cloud))
    assert line and line.startswith("data guard: secret-file")
    force = bash(root, "git push --force origin HEAD")
    assert allowed(plugin_pre(plugin, root, force))  # its own settings hold it there
    assert "git history" in reason(plugin_pre(plugin, root, force, cloud))
    line = reason(plugin_pre(plugin, root, bash(root, PUSH, "conductor"), cloud))
    assert line and line.startswith("conductor guard")  # the project's agent file loads no hook


def load_hooks(plugin: Path):
    spec = importlib.util.spec_from_file_location(
        "plugin_hooks_cloud", plugin / ".claude" / "hooks" / "plugin_hooks.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_req073_in_the_cloud_the_relay_guard_and_stop_check_run_from_the_plugin(
    tmp_path, plugin, monkeypatch
):
    """REQ-073: brief #2490 answer 3 (each project-registered guard runs from the plugin)."""
    hooks = load_hooks(plugin)
    root = project(tmp_path, "installed", plugin)
    for name in CLOUD_VARS:
        monkeypatch.delenv(name, raising=False)
    payload = bash(root, "git status")
    assert hooks.plan("pre", payload, root) == []
    assert hooks.plan("stop", {}, root) == []
    monkeypatch.setenv("CLAUDE_CODE_REMOTE", "true")
    assert hooks.plan("pre", payload, root) == [("data_guard.py",), ("relay_guard.py",)]
    assert hooks.plan("stop", {}, root) == [("stop_check.py",)]
    none = tmp_path / "plain"
    none.mkdir()
    assert hooks.plan("pre", payload, none) == []  # not an agk project: nothing added


@pytest.mark.parametrize(
    "toml", ['[kit]\nlayout = "plugin"\n', 'version = "0.1.0"\n', '[personal]\nforge = "files"\n']
)
def test_req073_a_cloud_role_is_guarded_in_every_layout_and_in_personal_mode(
    tmp_path, plugin, toml
):
    """REQ-073: brief #2490 answer 6 (clean, installed and `[personal] forge = "files"` alike)."""
    root = clone(tmp_path, "proj", toml)
    env = {**CLOUD, "AGK_AGENT": "conductor"}
    line = reason(plugin_pre(plugin, root, bash(root, PUSH), env))
    assert line and line.startswith("conductor guard")


def test_req073_an_unreadable_agk_toml_of_the_found_project_fails_closed(tmp_path, plugin):
    """REQ-073: brief #2490 answer 6 (denied as today, with the fixed line)."""
    space = workspace(tmp_path, "kit")
    (space / "kit" / "agk.toml").write_text("[kit\nlayout = ", encoding="utf-8")
    line = reason(plugin_pre(plugin, space, bash(space, "git status"), CLOUD))
    assert line and line.startswith("plugin hooks: cannot-judge")


# --- one shared budget, a named cause, a kept line (brief #2608, ADR-1059) -----------------------

SLEEP = "import time\ntime.sleep({})\n"
CANNOT = "plugin hooks: cannot-judge ({}): ask the person to run it"


def fake_guards(tmp_path: Path, guards: dict[str, str], scripts: bool = False) -> Path:
    """A plugin folder of fake guards; `scripts`: with the kit's scripts, so a line is kept."""
    script = fake_plugin(tmp_path, "unused.py", None)
    for name, body in guards.items():
        (script.parent / name).write_text(body, encoding="utf-8")
    if scripts:
        shutil.copytree(
            ROOT / "scripts" / "agk",
            script.parents[2] / "scripts" / "agk",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
    return script


def own_guards(root: Path) -> Path:
    """An installed project's own data and relay guards, so the plugin runs only the role's."""
    (root / ".claude" / "hooks").mkdir(parents=True)
    for name in ("data_guard.py", "relay_guard.py"):
        (root / ".claude" / "hooks" / name).write_text("", encoding="utf-8")
    return root


def timed(script: Path, root: Path, payload: dict, env: dict | None = None):
    import time

    began = time.monotonic()
    proc = hook(script, root, payload, "pre", env=env)
    return proc, time.monotonic() - began


@pytest.mark.parametrize(
    "env",
    [
        {"CLAUDE_CODE_REMOTE": "true"},
        {"AGK_JOB_KIND": "build"},
        {"CLAUDE_CODE_ENTRYPOINT": "sdk-cli"},
    ],
)
def test_req078_three_guards_share_the_budget_and_the_third_is_denied_as_its_timeout(
    tmp_path, env
):
    """REQ-078: brief #2608 answers 1 (a) and 3, the cloud and a job: data, relay and role guards
    of 4 s each share 9 s; the third is denied naming itself, and the hook ends under 10 s."""
    four = SLEEP.format(4)
    script = fake_guards(
        tmp_path, {"data_guard.py": four, "relay_guard.py": four, "conductor_guard.py": four}
    )
    root = clone(tmp_path, "proj")
    proc, took = timed(script, root, bash(root, "git status"), {**env, "AGK_AGENT": "conductor"})
    assert reason(proc) == CANNOT.format("conductor_guard.py timeout")
    assert took < 10


def test_req078_a_persons_laptop_gives_the_one_role_guard_the_whole_budget(tmp_path):
    """REQ-078: brief #2608 answer 3, neither the cloud nor a job: one role guard up to 9 s."""
    script = fake_guards(tmp_path, {"conductor_guard.py": SLEEP.format(6)})
    root = own_guards(clone(tmp_path, "proj"))
    proc, took = timed(script, root, bash(root, "git status", "agk:conductor"))
    assert allowed(proc), proc.stdout
    assert 6 <= took < 10


def test_req078_two_role_guards_share_the_budget(tmp_path):
    """REQ-078: brief #2608 answer 2, two role guards (the input's agent type and `AGK_AGENT`
    differ, in the cloud) share it: the second starts with under 1 s left and is denied as its
    timeout."""
    script = fake_guards(
        tmp_path,
        {
            "data_guard.py": "",
            "relay_guard.py": "",
            "conductor_guard.py": SLEEP.format(8.5),
            "steward_guard.py": "",
        },
    )
    root = clone(tmp_path, "proj")
    payload = bash(root, "git status", "agk:conductor")
    env = {"CLAUDE_CODE_REMOTE": "true", "AGK_AGENT": "steward"}
    proc, took = timed(script, root, payload, env)
    assert reason(proc) == CANNOT.format("steward_guard.py timeout")
    assert took < 10


@pytest.mark.parametrize(
    "cause",
    ["missing", "crash", "timeout", "hook input", "setting agk.toml", "setting plugin settings"],
)
def test_req078_each_cause_is_named_with_no_path_and_kept_in_the_refusal_log(tmp_path, cause):
    """REQ-078: brief #2608 answers 1 (b) and (c): the line names one class and no path, command
    or guard message, and the denial is one line of the refusal log, hook `plugin hooks`."""
    body = {"missing": None, "crash": CRASH, "timeout": SLEEP.format(12)}.get(cause, "")
    guards = {} if body is None else {"data_guard.py": body}
    script = fake_guards(tmp_path, {**guards, "relay_guard.py": ""}, scripts=True)
    root = project(tmp_path, "clean")
    subprocess.run(["git", "init", "-q", str(root)], check=True)  # nosec B603 B607 - fixed list
    payload: object = pre(root, "Bash", command="ls /home/member-example-1")
    if cause == "setting agk.toml":
        (root / "agk.toml").write_text("[kit\nlayout = ", encoding="utf-8")
    if cause == "setting plugin settings":
        (script.parents[1] / "settings.json").write_text("{not json", encoding="utf-8")
    stdin = "not json" if cause == "hook input" else json.dumps(payload)
    env = {k: v for k, v in os.environ.items() if k not in CLOUD_VARS}
    proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(script), "pre"],
        input=stdin,
        capture_output=True,
        text=True,
        cwd=root,
        env={**env, "CLAUDE_PROJECT_DIR": str(root), "HOME": str(root)},
    )
    named = cause if cause in ("hook input",) or cause.startswith("setting") else (
        f"data_guard.py {cause}"
    )
    line = reason(proc)
    assert line == CANNOT.format(named)
    assert "member-example-1" not in proc.stdout + proc.stderr and str(root) not in line
    log = root / ".git" / "agk" / "refusals.log"
    (kept,) = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()]
    assert kept["hook"] == "plugin hooks" and kept["reason"] == named


def kept_lines(root: Path) -> list[dict]:
    log = root / ".git" / "agk" / "refusals.log"
    if not log.is_file():
        return []
    return [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()]


def test_req078_a_cloud_denial_is_kept_in_the_log_of_the_clone_the_hook_found(tmp_path):
    """REQ-078: brief #2608 answer 1 (c) in a cloud workspace: the session's folder is no git
    repository, so the line goes to the one clone the hook found, not nowhere."""
    script = fake_guards(tmp_path, {"data_guard.py": CRASH, "relay_guard.py": ""}, scripts=True)
    space = workspace(tmp_path, "proj")
    proc = hook(script, space, bash(space, "ls"), "pre", env={**CLOUD, "AGK_AGENT": "builder"})
    assert reason(proc) == CANNOT.format("data_guard.py crash")
    (kept,) = kept_lines(space / "proj")
    assert kept["hook"] == "plugin hooks" and kept["reason"] == "data_guard.py crash"


def test_req078_a_denial_is_kept_in_the_log_of_agk_project_not_of_the_session_folder(tmp_path):
    """REQ-078: brief #2608 answer 1 (c) with `AGK_PROJECT` naming one clone while the session
    works in another: the line goes to the named project's log only."""
    script = fake_guards(tmp_path, {"data_guard.py": CRASH, "relay_guard.py": ""}, scripts=True)
    space = workspace(tmp_path, "kit", "portal")
    env = {**CLOUD, "AGK_AGENT": "builder", "AGK_PROJECT": str(space / "kit")}
    portal = space / "portal"
    proc = hook(script, portal, bash(portal, "ls"), "pre", env=env)
    assert reason(proc) == CANNOT.format("data_guard.py crash")
    (kept,) = kept_lines(space / "kit")
    assert kept["reason"] == "data_guard.py crash"
    assert kept_lines(portal) == []


def test_req078_a_refusal_log_that_cannot_be_written_changes_nothing(tmp_path):
    """REQ-078: brief #2608 answer 2, the log's folder read-only: no line, the same denial."""
    script = fake_guards(tmp_path, {"data_guard.py": CRASH}, scripts=True)
    root = project(tmp_path, "clean")
    subprocess.run(["git", "init", "-q", str(root)], check=True)  # nosec B603 B607 - fixed list
    (root / ".git" / "agk").write_text("a file where the folder would be", encoding="utf-8")
    proc = hook(script, root, pre(root, "Bash", command="ls"), "pre")
    assert reason(proc) == CANNOT.format("data_guard.py crash")


def test_req078_a_guard_that_ends_inside_the_budget_with_no_output_is_allowed(tmp_path):
    """REQ-078: brief #2608 answer 2, exit 0 and no output after most of the budget: allowed."""
    script = fake_guards(tmp_path, {"data_guard.py": SLEEP.format(7), "relay_guard.py": ""})
    root = project(tmp_path, "clean")
    assert allowed(hook(script, root, pre(root, "Bash", command="ls"), "pre"))


def registered_timeout() -> float:
    data = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    ((entry,),) = [e["hooks"] for e in data["hooks"]["PreToolUse"]]
    return float(entry["timeout"])


def test_req078_the_budget_is_at_least_one_second_below_the_registered_timeout(plugin):
    """REQ-078: brief #2608 answer 3, a later change of either value fails here (Q-1214b-1)."""
    hooks = load_hooks(plugin)
    assert hooks.HOOK_SECONDS <= registered_timeout() - 1
    assert not hasattr(hooks, "GUARD_SECONDS")


def test_req078_every_deny_of_the_hook_names_a_cause():
    """REQ-078: brief #2608 answer 6, the class stays closed: each `deny` call passes a cause."""
    import ast

    tree = ast.parse((ROOT / ".claude/hooks/plugin_hooks.py").read_text(encoding="utf-8"))
    calls = [
        n
        for n in ast.walk(tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "deny"
    ]
    assert calls and all(len(c.args) == 3 for c in calls)
    hooks = load_hooks(ROOT)
    for cause in hooks.CAUSES:
        assert hooks.CAUSE.fullmatch(cause)
    for guard in ("conductor_guard.py", "data_guard.py"):
        for kind in ("timeout", "crash", "missing"):
            assert hooks.CAUSE.fullmatch(f"{guard} {kind}")
    assert not hooks.CAUSE.fullmatch("/home/member-example-1/data_guard.py crash")


class Clock:
    """A fake `time.monotonic` that each fake run moves on by the whole time it was given."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.given: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def run(self, argv, *args, timeout=None, **kwargs):
        assert timeout is not None and timeout > 0
        self.given.append(timeout)
        self.now += timeout
        code = 128 if argv[0] == "git" else 0
        return subprocess.CompletedProcess(argv, code, stdout=b"" if argv[0] != "git" else "",
                                           stderr=b"" if argv[0] != "git" else "")  # fmt: skip


@pytest.mark.parametrize("remote", [None, "true"])
@pytest.mark.parametrize("job_kind", [None, "build"])
@pytest.mark.parametrize("agent", [None, "agk:conductor", "agk:steward"])
@pytest.mark.parametrize("own", [None, "conductor", "steward", "shadow"])
def test_req078_one_call_is_never_given_more_than_the_registered_timeout(
    tmp_path, plugin, monkeypatch, remote, job_kind, agent, own
):
    """REQ-078: brief #2608 answer 6, every combination of the cloud, a job and two roles: the
    git call and the guards of one Bash call are given at most the registered timeout in all."""
    import io

    hooks = load_hooks(plugin)
    root = clone(tmp_path, "proj")
    for name, value in (
        ("CLAUDE_CODE_REMOTE", remote),
        ("AGK_JOB_KIND", job_kind),
        ("AGK_AGENT", own),
    ):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)
    for name in ("AGK_PROJECT", "CLAUDE_CODE_ENTRYPOINT"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(root))
    clock = Clock()
    monkeypatch.setattr(hooks, "monotonic", clock.monotonic)
    monkeypatch.setattr(hooks.subprocess, "run", clock.run)
    data = json.dumps(bash(root, "git status", agent)).encode("utf-8")
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(data)))
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(io.BytesIO()))
    assert hooks.main(["pre"]) == 0
    assert sum(clock.given) <= registered_timeout()
