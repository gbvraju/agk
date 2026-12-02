"""The setup install form has a caller: the plan names every tool the install form installs, the
setup skill runs `install` on the plan's one yes, and the steward's day zero installs the tools
before the GitHub offer (brief #2249, SPEC-0065 rules 5, 7 and 8 (amendment 268), ADR-0929;
REQ-072).

A saved machine read and a stub package manager (a recorder of the install calls); no network, no
model, no real install. Invented names of example.com only.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))
if not (ROOT / "kit" / "manifest.json").is_file():  # an install, or a copy of the kit's tests
    pytest.skip("reads the kit's own skill and guide (kit/ is kit-only)", allow_module_level=True)
_spec = importlib.util.spec_from_file_location("agk_setup_wired", SCRIPTS / "setup.py")
setup = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(setup)

SKILL = (ROOT / "skills" / "setup" / "SKILL.md").read_text(encoding="utf-8")
GUIDE = (ROOT / "docs" / "guides" / "steward-first-run.md").read_text(encoding="utf-8")
ENGINES = ("podman", "docker")  # the engine row, not a tool row, in the plan

def machine(os_name="Linux", tools=None, **over) -> dict:
    found = {
        "os": os_name, "os_version": "1.0", "wsl": "absent", "memory_total_gb": 16,
        "memory_available_gb": 12, "cores": 8, "disk_free_gb": 100, "admin": True,
        "tools": dict.fromkeys(setup.MINIMUM) | {"python": "3.12.3"} | (tools or {}),
        "winget": "allowed", "package_manager": "apt", "sudo": True, "proxy": "none",
        "remote": "example-org/example-project",
    }  # fmt: skip
    return found | over


def write(tmp_path, fake, toml='review_mode = "solo"\n') -> list[str]:
    root = tmp_path / "project"
    root.mkdir(exist_ok=True)
    if toml is not None:
        (root / "agk.toml").write_text(toml, encoding="utf-8")
    m, g = tmp_path / "machine.json", tmp_path / "github.json"
    m.write_text(json.dumps(fake), encoding="utf-8")
    g.write_text(json.dumps({"lease": "free", "running": 0}), encoding="utf-8")
    return ["--machine", str(m), "--github", str(g), "--root", str(root)]


def call(capsys, form, flags, *more):
    code = setup.main([form, *flags, *more])
    return code, capsys.readouterr().out


class Stub:
    """The stub package manager: each install call is recorded and its tool then reads back at
    its minimum version."""

    def __init__(self, monkeypatch):
        self.calls: list[list[str]] = []
        monkeypatch.setattr(setup, "run_cmd", self.run)
        self.read: dict[str, str] = {}
        monkeypatch.setattr(setup, "linux_version", lambda name: self.read.get(name))
        monkeypatch.setattr(setup, "installed_version", lambda name: self.read.get(name))

    def run(self, args, cwd):
        self.calls.append(list(args))
        tool = setup.linux_tool_of(args) or setup.tool_of(args)
        if tool:
            self.read[tool] = setup.MINIMUM[tool] or "1.0"
        return 0

    def tools(self) -> list[str]:
        return [t for c in self.calls if (t := setup.linux_tool_of(c) or setup.tool_of(c))]


def rows_of(capsys, flags) -> dict:
    code, out = call(capsys, "plan", flags, "--json")
    assert code == 0, out
    return {r["step"]: r for r in json.loads(out)["steps"]}


def test_the_plan_names_gitleaks_waiting_and_to_install(tmp_path, capsys):
    """Answer 1: without gitleaks the plan has a `gitleaks` row `waiting` with its floor, and the
    `Tools <side>:` line's `to install:` part names it (failed on main: no gitleaks row)."""
    flags = write(tmp_path, machine(tools={"git": "2.45.0", "gh": "2.60.0", "claude": "2.1.0",
                                            "node": "22.1.0"}))  # fmt: skip
    rows = rows_of(capsys, flags)
    assert rows["gitleaks"]["result"] == "waiting"
    assert setup.MINIMUM["gitleaks"] in rows["gitleaks"]["note"]
    _, out = call(capsys, "plan", flags)
    tools_line = next(ln for ln in out.splitlines() if ln.strip().startswith("Tools "))
    assert tools_line.strip().startswith("Tools on this machine: ")  # its side (brief #2273)
    assert "gitleaks" in tools_line.split("to install:", 1)[1]


def test_gitleaks_at_its_floor_is_skipped(tmp_path, capsys):
    """Answer 1 and 6: at or above the floor the row is `skipped`; the install form leaves it."""
    flags = write(tmp_path, machine(tools={"gitleaks": "8.30.1"}))
    assert rows_of(capsys, flags)["gitleaks"]["result"] == "skipped"
    flags = write(tmp_path, machine(tools={"gitleaks": "8.31.0"}))
    assert rows_of(capsys, flags)["gitleaks"]["result"] == "skipped"


def test_gitleaks_is_read_by_its_version_command(monkeypatch):
    """Answer 1: gitleaks tells its version by `gitleaks version`, as `linux_version` reads it."""
    seen = []
    monkeypatch.setattr(setup.shutil, "which", lambda name, path=None: f"/usr/bin/{name}")
    monkeypatch.setattr(setup, "capture", lambda args, cwd=None: seen.append(args) or "8.30.1")
    assert setup.tool_version("gitleaks") == "8.30.1"
    assert seen[-1][1:] == ["version"]


@pytest.mark.parametrize("os_name", ["Linux", "Windows"])
def test_the_plans_tool_rows_equal_the_install_forms(tmp_path, capsys, monkeypatch, os_name):
    """Answer 1: per platform the plan's tool rows are the install form's tools, so the two lists
    cannot drift again."""
    Stub(monkeypatch)
    flags = write(tmp_path, machine(os_name))
    plan = {s for s in rows_of(capsys, flags) if s in setup.MINIMUM}
    code, out = call(capsys, "install", flags, "--json")
    assert code == 1  # no yes: nothing installed
    install = {r["step"] for r in json.loads(out)["steps"]} - set(ENGINES)
    assert plan == install


@pytest.mark.parametrize(
    "toml",
    [
        'execution = "local"\nreview_mode = "solo"\n',
        'execution = "local"\nreview_mode = "team"\n',
        'review_mode = "solo"\n[kit]\nlayout = "installed"\n',
        'review_mode = "solo"\n[kit]\nlayout = "plugin"\n',
        'review_mode = "solo"\n[personal]\nforge = "files"\n',
        'review_mode = "solo"\n[delivery]\nwork_type = "mobile"\n',
        None,  # day zero: no agk.toml, the defaults apply
    ],
)
def test_one_yes_installs_the_missing_tools_in_every_setting(tmp_path, capsys, monkeypatch, toml):
    """Answer 4: the same machine install in local, solo, team, either layout, personal and mobile
    mode and with no agk.toml; gh and gitleaks are installed on the yes."""
    stub = Stub(monkeypatch)
    flags = write(tmp_path, machine(), toml)
    code, out = call(capsys, "install", flags, "--json", "--yes")
    assert code == 0, out
    assert {"gh", "gitleaks"} <= set(stub.tools())


def test_without_the_yes_nothing_is_installed_naming_the_setting(tmp_path, capsys, monkeypatch):
    """Answer 4 and 6: no yes, no install; the refusal names `--yes`."""
    stub = Stub(monkeypatch)
    code, out = call(capsys, "install", write(tmp_path, machine()))
    assert code == 1 and "(setting: --yes)" in out and not stub.calls


def test_a_hosted_project_installs_as_today_and_the_skill_skips_it(tmp_path, capsys, monkeypatch):
    """Answer 4: `execution = "hosted"` leaves the install form as it was; the skill's install
    step names hosted as the case it skips."""
    stub = Stub(monkeypatch)
    flags = write(tmp_path, machine(), 'execution = "hosted"\nreview_mode = "solo"\n')
    code, out = call(capsys, "install", flags)
    assert code == 1 and not stub.calls
    step = install_step()
    assert re.search(r'`execution = "hosted"`[^.]*skip', step), step


def test_a_tool_at_its_floor_is_never_reinstalled(tmp_path, capsys, monkeypatch):
    """Answer 6: tools already there are `skipped` and get no install call."""
    stub = Stub(monkeypatch)
    have = {n: v for n, v in setup.MINIMUM.items() if v}
    flags = write(tmp_path, machine(tools=have | {"claude": "2.1.0", "make": "4.3"}))
    code, out = call(capsys, "install", flags, "--json", "--yes")
    assert code == 0 and not stub.tools(), out


def test_macos_installs_nothing_and_says_so(tmp_path, capsys, monkeypatch):
    """Answer 5, Q-S0065-3: macOS prints its one line and installs nothing."""
    stub = Stub(monkeypatch)
    code, out = call(capsys, "install", write(tmp_path, machine("Darwin")), "--yes")
    assert code == 1 and out.strip() == setup.MAC_LINE and not stub.calls


def install_step() -> str:
    """The setup skill's install paragraph of `/agk:setup`."""
    body = SKILL.split("\n## /agk:setup\n", 1)[1].split("\n## ", 1)[0]
    found = re.search(r"\n\d+\. (?:(?!\n\d+\. ).)*?install --json.*?(?=\n\d+\. )", body, re.S)
    assert found, "the setup skill names no install step"
    return found[0]


def test_the_skill_installs_on_the_plans_one_yes():
    """Answer 2: after the plan's waiting steps and before the settings step, the skill runs
    `install --json` (no yes), then `install --yes` on the same one yes of the plan."""
    body = SKILL.split("\n## /agk:setup\n", 1)[1].split("\n## ", 1)[0]
    dry, wet = body.index("setup.py\" install --json"), body.index("setup.py\" install --yes")
    assert body.index("For each `waiting` step") < dry < wet < body.index("setup.py\" settings")
    step = install_step()
    assert "administrator" in step and "no second yes" in step


def test_every_yes_form_has_a_caller_in_the_skill():
    """Answer 7: each form whose branch of `main` reads `args.yes` is run with `--yes` by a step
    of the setup skill, so a built form with no caller fails on its own pull request."""
    tree = ast.parse((SCRIPTS / "setup.py").read_text(encoding="utf-8"))
    main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    forms = set()
    for node in ast.walk(main):
        if not isinstance(node, ast.If):
            continue
        test = node.test
        if not (isinstance(test, ast.Compare) and ast.unparse(test.left) == "args.form"):
            continue
        names = [c.value for c in ast.walk(test) if isinstance(c, ast.Constant)]
        if "args.yes" in "\n".join(ast.unparse(s) for s in node.body):
            forms.update(n for n in names if isinstance(n, str))
    assert {"install", "settings", "wsl", "mobile", "restart", "back"} <= forms
    missing = [f for f in sorted(forms) if f'setup.py" {f} --yes' not in SKILL]
    assert not missing, f"setup.py forms with --yes and no caller in the setup skill: {missing}"


def test_day_zero_installs_the_tools_before_the_github_offer():
    """Answer 3: the first-run guide's Day zero runs `install --json`, asks once and installs on
    the yes, before the GitHub offer; macOS, a stop or a failed row ends the path plainly."""
    day = GUIDE.split("\n## Day zero\n", 1)[1].split("\n## ", 1)[0]
    dry, offer = day.index("setup.py install --json"), day.index("offer: github")
    assert dry < day.index("install --yes") < offer
    assert "Shall I install them?" in day
    assert "macOS" in day and "`failed`" in day and "`stop:`" in day
    assert re.search(r"`gh` and `git` are `skipped` or `done`", day)


# --- brief #2298 answer 1 (ADR-0953): the plan names every tool the checks run -----------------

SHELL = {"echo", "@echo"}  # shell builtins of a recipe, not tools to install


def recipe_tools() -> set[str]:
    """The tools the targets of `agk.mk` run: each recipe's first word (`$(PY)` is python), each
    `-m <module>` of `agk.mk` and the kit's `agk-kit.mk`, and make itself."""
    found = {"make"}
    for name in ("agk.mk", "kit/agk-kit.mk"):
        text = (ROOT / name).read_text(encoding="utf-8")
        found |= set(re.findall(r"-m ([a-z_]+)", text))
        if name == "agk.mk":
            for line in text.splitlines():
                if line.startswith("\t") and (word := line.split()[0]) not in SHELL:
                    found.add("python" if word.lstrip("@") == "$(PY)" else word.lstrip("@"))
    return found


def test_2298_every_tool_a_target_runs_is_in_minimum():
    """Answer 1 and 8: a tool a target of `agk.mk` runs and `MINIMUM` lacks fails here (failed on
    main: ruff, make and pytest)."""
    assert {"ruff", "make", "pytest", "python"} <= recipe_tools()
    assert recipe_tools() - set(setup.MINIMUM) == set()


def test_2298_ruff_and_pytest_floors_are_the_ci_pins():
    """Answer 1: the floors are the kit's own pins in `config/ci-tools.txt`; make takes any."""
    text = (ROOT / "config" / "ci-tools.txt").read_text(encoding="utf-8")
    pins = dict(re.findall(r"(?m)^([a-z-]+)==(\S+)$", text))
    assert setup.MINIMUM["ruff"] == pins["ruff"] and setup.MINIMUM["pytest"] == pins["pytest"]
    assert setup.MINIMUM["make"] is None


@pytest.mark.parametrize("os_name", ["Linux", "Windows"])
def test_2298_the_plan_lists_ruff_make_and_pytest(tmp_path, capsys, os_name):
    """Answer 1: missing, each is a `waiting` row and on the plan's `to install:` part."""
    flags = write(tmp_path, machine(os_name))
    rows = rows_of(capsys, flags)
    assert all(rows[t]["result"] == "waiting" for t in ("ruff", "make", "pytest"))
    _, out = call(capsys, "plan", flags)
    line = next(ln for ln in out.splitlines() if ln.strip().startswith("Tools "))
    assert all(t in line.split("to install:", 1)[1] for t in ("ruff", "make", "pytest"))


@pytest.mark.parametrize("os_name", ["Linux", "Windows"])
def test_2298_the_yes_installs_them_by_package_and_pip(tmp_path, capsys, monkeypatch, os_name):
    """Answer 1: make by the platform's package, ruff and pytest by `pip --user` at their pins;
    a lower ruff is upgraded on the same yes."""
    stub = Stub(monkeypatch)
    flags = write(tmp_path, machine(os_name, tools={"ruff": "0.1.0"}))
    code, out = call(capsys, "install", flags, "--json", "--yes")
    assert code == 0, out
    assert {"ruff", "make", "pytest"} <= set(stub.tools())
    pip = [c for c in stub.calls if "pip" in c]
    assert [c[-1] for c in pip] == [f"ruff=={setup.MINIMUM['ruff']}",
                                    f"pytest=={setup.MINIMUM['pytest']}"]  # fmt: skip
    assert all("--user" in c for c in pip)


def test_2298_a_pip_tool_is_read_through_python(monkeypatch):
    """Answer 1: ruff and pytest are read by `python -m <tool> --version`, off the PATH."""
    seen = []
    monkeypatch.setattr(setup, "capture", lambda args, cwd=None: seen.append(args) or "ruff 0.17.4")
    assert setup.tool_version("ruff") == "0.17.4"
    assert seen[-1][1:] == ["-m", "ruff", "--version"]
