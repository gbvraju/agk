"""The conductor's builder start reads the adapter where the supervisor does (brief #2548).

REQ-071. `launch.start_adapter(root, ref=None)` gives the conductor's start adapter by the rule of
`launch.autopilot_adapter`: with an `[autopilot]` table its `adapter` (a side's own adapter first on
a laptop with two sides), never `[flow] launch_adapter`; without one, `[flow] launch_adapter`. The
conductor guard's `configured_adapter` and `conductor.configured_start_adapter` read it in place of
the adapter half of `launch_settings`, with their rule unchanged: the same adapter and
`auto_start = true` in the checkout and at `origin/<default branch>`, else None. Every reader of the
session adapter in `scripts/agk/` and `.claude/hooks/` goes through that one rule (answer 7).
Temporary projects whose checkout and `origin/main` each test sets; invented data; no network.
"""

from __future__ import annotations

import ast
import json
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "agk"))

import conductor  # noqa: E402
import launch  # noqa: E402
from common import CheckError  # noqa: E402

HOOK = ROOT / ".claude" / "hooks" / "conductor_guard.py"
RULE = "conductor guard rule 6: this command is not on the conductor's list"
NEW = "bash scripts/start-session-local.sh"  # the adapter `/agk:wsl` writes, `[autopilot] adapter`
OLD = "scripts/start-session.sh --cloud"  # an older `[flow] launch_adapter`
WIN = "pwsh -NoProfile -File scripts/start-session-windows.ps1"
WSL = "bash scripts/start-session-wsl.sh"
SIDES = f'adapter = "{NEW}"\nadapter_windows = "{WIN}"\nadapter_wsl = "{WSL}"\nprimary = "wsl"\n'


def git(root: Path, *args: str, text: str | None = None) -> str:
    env = {
        "PATH": "/usr/bin:/bin",
        "GIT_CONFIG_NOSYSTEM": "1",
        "HOME": str(root),
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.com",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.com",
    }
    return subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "-C", str(root), *args], input=text, capture_output=True, text=True, check=True,
        env=env,
    ).stdout.strip()  # fmt: skip


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    (root / "scripts" / "agk").mkdir(parents=True)
    for name in ("session.py", "launch.py"):
        (root / "scripts" / "agk" / name).write_text("print('x')\n", encoding="utf-8")
    git(root, "init", "-q")
    git(root, "remote", "add", "origin", "https://github.com/o/r.git")
    return root


@pytest.fixture
def no_side(monkeypatch, tmp_path):
    """A Linux machine that is not WSL: no `WSL_DISTRO_NAME`, a `/proc/version` without Microsoft."""
    version = tmp_path / "version"
    version.write_text("Linux version 6.1.0 (builder@example.com)\n", encoding="utf-8")
    monkeypatch.delenv("WSL_DISTRO_NAME", raising=False)
    monkeypatch.setattr(launch, "PROC_VERSION", version)


def settings(project: Path, here: str, there: str | None | bool = True) -> None:
    """The checkout's agk.toml is HERE; `origin/main`'s is the same unless THERE is a text."""
    full = f'default_branch = "main"\n{here}'
    (project / "agk.toml").write_text(full, encoding="utf-8")
    other = full if there is True else f'default_branch = "main"\n{there}'
    blob = git(project, "hash-object", "-w", "--stdin", text=other)
    tree = git(project, "mktree", text=f"100644 blob {blob}\tagk.toml\n")
    commit = git(project, "commit-tree", tree, "-m", "main", text="")
    git(project, "update-ref", "refs/remotes/origin/main", commit)


def pilot(table: str = f'adapter = "{NEW}"\n', flow: str = "auto_start = true\n") -> str:
    return f"[flow]\n{flow}[autopilot]\n{table}"


# --- answer 1: one reading -----------------------------------------------------------------------


def test_the_autopilot_adapter_is_the_start_adapter_beside_the_flow_one(project, no_side):
    """REQ-071: answer 4, `[autopilot] adapter` present: `[flow] launch_adapter` is not read."""
    settings(project, pilot(flow=f'auto_start = true\nlaunch_adapter = "{OLD}"\n'))
    assert launch.start_adapter(project) == NEW
    assert launch.start_adapter(project, "origin/main") == NEW


def test_without_an_autopilot_table_the_flow_adapter_is_the_start_adapter(project, no_side):
    """REQ-071: answer 4, no `[autopilot]` table: `[flow] launch_adapter` as today (Q-C3-1)."""
    settings(project, f'[flow]\nauto_start = true\nlaunch_adapter = "{OLD}"\n')
    assert launch.start_adapter(project) == OLD
    assert launch.start_adapter(project, "origin/main") == OLD


def test_an_autopilot_table_without_an_adapter_gives_none(project, no_side):
    """REQ-071: answer 1, the table decides; the old key beside it is never a fallback."""
    settings(project, pilot('mode = "on"\n', f'auto_start = true\nlaunch_adapter = "{OLD}"\n'))
    assert launch.start_adapter(project) is None


@pytest.mark.parametrize(("side", "found"), [("wsl", WSL), ("windows", WIN), (None, NEW)])
def test_each_side_reads_its_own_adapter_as_the_supervisor_does(project, side, found):
    """REQ-071: answer 4, `adapter_windows`, `adapter_wsl`, `primary` (brief #2492): the side's
    adapter, `adapter` where the machine has no side; in the checkout and at the ref alike."""
    settings(project, pilot(SIDES))
    assert launch.start_adapter(project, side=side) == found
    assert launch.start_adapter(project, "origin/main", side=side) == found
    assert launch.start_adapter(project, side=side) == launch.autopilot_adapter(project, side)[0]


def test_a_side_without_its_own_adapter_reads_adapter(project):
    """REQ-071: answer 4, one side adapter set: the other side reads `adapter`."""
    settings(project, pilot(f'adapter = "{NEW}"\nadapter_wsl = "{WSL}"\n'))
    assert launch.start_adapter(project, "origin/main", side="windows") == NEW


@pytest.mark.parametrize("value", ["3", "true", '["turbo-secret-x"]', '"   "'])
def test_an_adapter_of_the_wrong_kind_is_refused_naming_the_setting(project, no_side, value):
    """REQ-071: answer 5, refused naming `autopilot.adapter`, never the value; at the ref too."""
    settings(project, pilot(f"adapter = {value}\n"))
    for ref in (None, "origin/main"):
        with pytest.raises(CheckError) as err:
            launch.start_adapter(project, ref)
        assert "autopilot.adapter" in str(err.value) and "turbo" not in str(err.value)


# --- answer 2: the re-plan's adapter --------------------------------------------------------------


def test_the_re_plan_starts_with_the_autopilot_adapter(project, no_side):
    """REQ-071: answer 2, after `/agk:wsl` (no `[flow] launch_adapter`) the start keeps its adapter."""
    settings(project, pilot())
    assert conductor.configured_start_adapter(project) == NEW


def test_the_re_plan_never_reads_the_flow_adapter_beside_the_table(project, no_side):
    """REQ-071: answer 4, `[flow] launch_adapter` beside `[autopilot] adapter` is not read."""
    settings(project, pilot(flow=f'auto_start = true\nlaunch_adapter = "{OLD}"\n'))
    assert conductor.configured_start_adapter(project) == NEW


def test_the_re_plan_reads_the_flow_adapter_without_the_table(project, no_side):
    """REQ-071: answer 4, no `[autopilot]` table: `[flow] launch_adapter` as today."""
    settings(project, f'[flow]\nauto_start = true\nlaunch_adapter = "{OLD}"\n')
    assert conductor.configured_start_adapter(project) == OLD


@pytest.mark.skipif(sys.platform != "linux", reason="the WSL side is read on Linux only")
def test_the_re_plan_on_the_wsl_side_starts_with_the_wsl_adapter(project, monkeypatch):
    """REQ-071: answer 4, on the WSL side of a laptop with two sides, `adapter_wsl`."""
    monkeypatch.setenv("WSL_DISTRO_NAME", "Ubuntu-example")
    settings(project, pilot(SIDES))
    assert conductor.configured_start_adapter(project) == WSL


@pytest.mark.parametrize(
    ("here", "there"),
    [
        (pilot(flow="auto_start = false\n"), True),
        (pilot(flow=""), True),
        (pilot(), pilot(flow="auto_start = false\n")),
        (pilot(flow="auto_start = false\n"), pilot()),
    ],
)
def test_without_auto_start_in_both_places_the_re_plan_has_no_adapter(
    project, no_side, here, there
):
    """REQ-071: answer 4, `auto_start` off, or different in the checkout and on the default
    branch: no adapter, as today."""
    settings(project, here, there)
    assert conductor.configured_start_adapter(project) is None


@pytest.mark.parametrize(
    ("here", "there"),
    [
        (pilot(), f'[flow]\nauto_start = true\nlaunch_adapter = "{OLD}"\n'),
        (f'[flow]\nauto_start = true\nlaunch_adapter = "{OLD}"\n', pilot()),
        (f'[flow]\nauto_start = true\nlaunch_adapter = "{NEW}"\n', pilot('mode = "on"\n')),
    ],
)
def test_a_table_in_one_place_only_gives_no_adapter(project, no_side, here, there):
    """REQ-071: answer 5, an `[autopilot]` table on the default branch but not in the checkout, or
    the reverse: the two places differ, so no adapter (today's rule)."""
    settings(project, here, there)
    assert conductor.configured_start_adapter(project) is None


def test_a_wrong_kind_of_adapter_gives_the_re_plan_no_adapter(project, no_side):
    """REQ-071: answer 5, a refused setting starts nothing."""
    settings(project, pilot("adapter = 3\n"))
    assert conductor.configured_start_adapter(project) is None


# --- answer 2: the guard's decision ---------------------------------------------------------------


def plan_file(tmp: Path) -> Path:
    path = tmp / "agk-conductor-1" / "plan.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"start": []}\n', encoding="utf-8")
    return path


def decision(project: Path, tmp: Path, adapter: str) -> str:
    """`allow` or `deny` of the conductor guard for the adapter start of a plan with ADAPTER."""
    tmp.mkdir(exist_ok=True)
    command = f"python3 scripts/agk/launch.py prompts --plan {plan_file(tmp)} --adapter "
    command += json.dumps(adapter)
    env = {"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": str(project), "TMPDIR": str(tmp)}
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(project)}
    out = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(HOOK)], input=json.dumps(payload), capture_output=True, text=True,
        env=env, cwd=str(project),
    )  # fmt: skip
    if out.returncode == 0 and out.stdout == "":
        return "allow"
    found = json.loads(out.stdout)["hookSpecificOutput"]
    assert found["permissionDecisionReason"] == RULE
    return found["permissionDecision"]


def test_the_guard_allows_the_autopilot_adapter_after_the_move_to_wsl(project, tmp_path):
    """REQ-071: answer 2, `[autopilot] adapter` with no `[flow] launch_adapter`: allowed."""
    settings(project, pilot())
    assert decision(project, tmp_path / "t", NEW) == "allow"


def test_the_guard_allows_only_the_autopilot_adapter_beside_the_flow_one(project, tmp_path):
    """REQ-071: answer 4, the old key beside the table is not read: its command is refused."""
    settings(project, pilot(flow=f'auto_start = true\nlaunch_adapter = "{OLD}"\n'))
    assert decision(project, tmp_path / "t", NEW) == "allow"
    assert decision(project, tmp_path / "t", OLD) == "deny"


def test_the_guard_reads_the_flow_adapter_without_the_table(project, tmp_path):
    """REQ-071: answer 4, no `[autopilot]` table: `[flow] launch_adapter` as today."""
    settings(project, f'[flow]\nauto_start = true\nlaunch_adapter = "{OLD}"\n')
    assert decision(project, tmp_path / "t", OLD) == "allow"


@pytest.mark.parametrize(
    ("here", "there"),
    [
        (pilot(flow="auto_start = false\n"), True),
        (pilot(), pilot(flow="auto_start = false\n")),
        (pilot(), f'[flow]\nauto_start = true\nlaunch_adapter = "{NEW}"\n'),
        (pilot("adapter = 3\n"), True),
    ],
)
def test_the_guard_refuses_the_start_where_the_settings_do_not_agree(project, tmp_path, here, there):
    """REQ-071: answers 4 and 5, `auto_start` off or different, a table in one place only, or an
    adapter of the wrong kind: the form is refused, as today."""
    settings(project, here, there)
    assert decision(project, tmp_path / "t", NEW) == "deny"


@pytest.mark.skipif(sys.platform != "linux", reason="the WSL side is read on Linux only")
def test_the_guard_on_the_wsl_side_allows_the_wsl_adapter(project, monkeypatch):
    """REQ-071: answer 4, the guard allows the adapter of its own side, the one the re-plan names."""
    sys.path.insert(0, str(ROOT / ".claude" / "hooks"))
    import conductor_guard

    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(project))
    monkeypatch.setenv("WSL_DISTRO_NAME", "Ubuntu-example")
    settings(project, pilot(SIDES))
    assert conductor_guard.configured_adapter() == WSL == conductor.configured_start_adapter(project)


# --- answer 7: the class stays closed ------------------------------------------------------------

# The one home of the rule: `launch.py` reads `[flow] launch_adapter` in the functions below and
# nowhere else. `wsl.py adapter_value` is the writer's reading of a settings text by the same rule
# (brief #2215), left as it is by answer 1.
RULE_HOMES = {("scripts/agk/launch.py", "launch_settings"), ("scripts/agk/wsl.py", "adapter_value")}


def readers(path: Path) -> list[str]:
    """`<function>:<line>` of each place in PATH that reads the adapter by one key alone: the key
    `launch_adapter` written as a `.get` argument or a subscript, or `launch_settings` used other
    than as `launch_settings(...)[0]` (its `auto_start` half)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}

    def owner(node: ast.AST) -> str:
        while node in parents:
            node = parents[node]
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                return node.name
        return "<module>"

    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and node.value == "launch_adapter":
            up = parents.get(node)
            get = isinstance(up, ast.Call) and getattr(up.func, "attr", "") == "get"
            if get or isinstance(up, ast.Subscript):
                found.append(node)
        name = node.attr if isinstance(node, ast.Attribute) else getattr(node, "id", None)
        if name == "launch_settings":
            call = parents.get(node)
            index = parents.get(call)
            first = isinstance(index, ast.Subscript) and getattr(index.slice, "value", None) == 0
            if not (isinstance(call, ast.Call) and call.func is node and first):
                found.append(node)
    return [f"{owner(n)}:{n.lineno}" for n in sorted(found, key=lambda n: n.lineno)]


def test_every_reader_of_the_session_adapter_goes_through_the_one_rule():
    """REQ-071: answer 7, no reader in `scripts/agk/` or `.claude/hooks/` reads one key alone; each
    goes through `start_adapter` or `autopilot_adapter`."""
    kit, hooks = ROOT / "scripts" / "agk", ROOT / ".claude" / "hooks"
    files = sorted([*kit.glob("*.py"), *hooks.glob("*.py")])
    bad = []
    for path in files:
        rel = path.relative_to(ROOT).as_posix()
        for where in readers(path):
            if (rel, where.split(":")[0]) not in RULE_HOMES:
                bad.append(f"{rel} {where}")
    assert len(files) > 50 and bad == []


def test_the_class_test_finds_a_reader_of_one_key(tmp_path):
    """REQ-071: answer 7, the check itself: each way of reading one key alone is found."""
    path = tmp_path / "late.py"
    path.write_text(
        "def a(flow):\n    return flow.get('launch_adapter')\n"
        "def b(root):\n    return launch.launch_settings(root)[1]\n"
        "def c(root):\n    auto, adapter = launch.launch_settings(root)\n"
        "READ = launch.launch_settings\n"
        "def d(root):\n    return launch.launch_settings(root)[0]\n",
        encoding="utf-8",
    )
    assert readers(path) == ["a:2", "b:4", "c:6", "<module>:7"]
