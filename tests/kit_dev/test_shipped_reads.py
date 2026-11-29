"""No shipped kit script reads the kit folder beside itself (brief #2142, ADR-0886;
SPEC-0001 rule 7; REQ-009).

An installed project holds no `kit/` (SPEC-0001 rule 7), so a shipped script (a `scripts/agk/`
file of the manifest's `verbatim`) that builds a path to `kit/` from its own location meets a file
the install never copied. This test parses each shipped script and fails, naming the script and
the line, on a `/` join or a `joinpath` whose left side starts at `__file__` (directly, through a
name assigned from it in the module or the function, or through another kit module's constant one
level away) and whose first added segment is `kit` (a string literal or a module constant holding
one). A kit-only script is not checked, and there is no allow list: every shipped script passes.
File reads only; no network.
"""

from __future__ import annotations

import ast
import importlib.util
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import textwrap

import pytest
from conftest import KIT_ROOT, clean_env, manifest

SCRIPTS = "scripts/agk/"


def shipped() -> list[str]:
    return sorted(p for p in manifest()["verbatim"] if p.startswith(SCRIPTS) and p.endswith(".py"))


def _module(rel: str) -> ast.Module:
    return ast.parse((KIT_ROOT / rel).read_text(encoding="utf-8"), filename=rel)


def _assigns(body: list[ast.stmt]) -> list[tuple[str, ast.expr]]:
    out = []
    for node in body:
        if isinstance(node, ast.Assign):
            out += [(t.id, node.value) for t in node.targets if isinstance(t, ast.Name)]
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value:
            out.append((node.target.id, node.value))
    return out


class _Module:
    """One script's facts: its string constants, the names that start at `__file__`, its imports."""

    def __init__(self, tree: ast.Module, others: dict[str, _Module] | None = None) -> None:
        self.strings: dict[str, str] = {}
        self.rooted: set[str] = set()
        self.others = others or {}
        for name, value in _assigns(tree.body):
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                self.strings[name] = value.value
            elif self.starts_here(value, set()):
                self.rooted.add(name)

    def starts_here(self, node: ast.AST, local: set[str]) -> bool:
        for sub in ast.walk(node):
            if isinstance(sub, ast.Name) and (
                sub.id == "__file__" or sub.id in self.rooted | local
            ):
                return True
            if isinstance(sub, ast.Attribute) and sub.attr == "__file__":
                return True
            if isinstance(sub, ast.Attribute) and isinstance(sub.value, ast.Name):
                other = self.others.get(sub.value.id)
                if other is not None and sub.attr in other.rooted:  # one level, as answer 4 says
                    return True
        return False

    def segment(self, node: ast.AST) -> str | None:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.Name):
            return self.strings.get(node.id)
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            other = self.others.get(node.value.id)
            return other.strings.get(node.attr) if other is not None else None
        return None


def _is_kit(segment: str | None) -> bool:
    return segment is not None and segment.strip("/").split("/")[0] == "kit"


def beside_reads(tree: ast.Module, others: dict[str, _Module] | None = None) -> list[int]:
    """The line of each join that puts `kit/` beside the script's own location."""
    facts = _Module(tree, others)
    scopes: list[tuple[ast.AST, set[str]]] = [(tree, set())]
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            local = set()
            for name, value in _assigns(list(ast.walk(node))):  # every assignment in the function
                if facts.starts_here(value, local):
                    local.add(name)
            scopes.append((node, local))
    lines = set()
    for scope, local in scopes:
        for node in ast.walk(scope):
            if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
                if facts.starts_here(node.left, local) and _is_kit(facts.segment(node.right)):
                    lines.add(node.lineno)
            elif (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "joinpath"
                and node.args
                and facts.starts_here(node.func.value, local)
                and _is_kit(facts.segment(node.args[0]))
            ):
                lines.add(node.lineno)
    return sorted(lines)


def _imports(tree: ast.Module) -> list[str]:
    names = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names if a.asname is None]
    return names


def _others(tree: ast.Module) -> dict[str, _Module]:
    out = {}
    for name in _imports(tree):
        rel = f"{SCRIPTS}{name}.py"
        if (KIT_ROOT / rel).is_file():
            out[name] = _Module(_module(rel))
    return out


@pytest.mark.parametrize("rel", shipped())
def test_shipped_script_reads_no_kit_beside_itself(rel):
    """REQ-009: a shipped script reads kit files through the resolver, never beside itself."""
    tree = _module(rel)
    found = beside_reads(tree, _others(tree))
    assert not found, f"{rel} reads kit/ beside itself at line(s) {found} (path class: kit/)"


def test_shipped_list_is_not_empty():
    """REQ-009: the guard reads the manifest's shipped scripts."""
    assert len(shipped()) > 50


def _lines(source: str, others: dict[str, str] | None = None) -> list[int]:
    known = {k: _Module(ast.parse(textwrap.dedent(v))) for k, v in (others or {}).items()}
    return beside_reads(ast.parse(textwrap.dedent(source)), known)


@pytest.mark.parametrize(
    "source",
    [
        'X = Path(__file__).resolve().parents[2] / "kit" / "templates"\n',
        'KIT = Path(__file__).resolve().parents[2]\nT = KIT / "kit/hashes.json"\n',
        'REL = "kit/templates/a.md"\nT = Path(__file__).parents[2] / REL\n',
        "def f(kit=None):\n    p = kit or Path(__file__).parents[2]\n"
        '    return p / "kit" / "manifest.json"\n',
        'R = Path(__file__).parents[2]\nT = R.joinpath("kit", "a.md")\n',
        'import survey\nT = Path(survey.__file__).parents[2] / "kit"\n',
    ],
)
def test_guard_fails_a_read_beside_itself(source):
    """REQ-009: the guard's own test: each form of a read beside the script."""
    assert _lines(source)


def test_guard_follows_an_imported_constant_one_level():
    """REQ-009: another kit module's constant is followed one level (answer 4)."""
    other = {"helper": "KIT = Path(__file__).resolve().parents[2]\nREL = 'kit/x.md'\n"}
    assert _lines("import helper\nT = helper.KIT / 'kit' / 'x'\n", other) == [2]
    assert _lines("import helper\nT = ROOT / helper.REL\nROOT = 1\n", other) == []
    assert _lines("import helper\nT = Path(helper.KIT) / helper.REL\n", other) == [2]


@pytest.mark.parametrize(
    "source",
    [
        'T = Path(__file__).resolve().parents[2] / "config/forms" / "parts.md"\n',
        'T = Path(__file__).resolve().parent / "kitchen.py"\n',
        'def f(root):\n    return root / "kit" / "manifest.json"\n',
        'def f(root):\n    return kit_root.kit_file(root, "config/forms/parts.md")\n',
    ],
)
def test_guard_passes_a_resolved_or_project_read(source):
    """REQ-009: a resolved read, a project read and a non-kit folder pass."""
    assert _lines(source) == []


def _stack_record() -> str:
    """The stack record of `tests/kit/test_pins.py`, Python chosen (loaded by path: no conftest)."""
    path = KIT_ROOT / "tests" / "kit" / "test_pins.py"
    spec = importlib.util.spec_from_file_location("pins_record_2142", path)
    assert spec and spec.loader
    pins = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pins)
    return pins.record(status="Accepted", chosen="Option A")


def test_an_installed_project_writes_its_foundation_files(shared_copy):
    """REQ-009: answer 6: a project installed by `init.py` (no `kit/`) writes its foundation files
    with its own `basics.py`, the forms read from its `config/forms/`."""
    root = shared_copy
    assert not (root / "kit").exists()
    with (root / "agk.toml").open("a", encoding="utf-8") as handle:
        handle.write('\n[delivery]\nwork_type = "api-service"\n')
    (root / "docs" / "adr" / "0002-stack-options.md").write_text(_stack_record(), encoding="utf-8")
    done = subprocess.run(  # nosec B603 - the installed project's own script, no shell
        [sys.executable, str(root / "scripts/agk/basics.py"), "write", "--root", str(root)],
        capture_output=True,
        text=True,
        env=clean_env(),
    )
    assert done.returncode == 0, done.stdout + done.stderr
    for rel in (".env.example", "docs/deploy.md", "api/app.py", "api/logs.py"):
        assert f"wrote {rel}" in done.stdout.splitlines(), done.stdout
    assert "kept README.md" in done.stdout.splitlines()  # the install's own README is kept
    assert "{{" not in (root / "docs" / "deploy.md").read_text(encoding="utf-8")
