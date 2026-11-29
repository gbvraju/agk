"""Tests of the mobile foundation's app skeleton (SPEC-0072 rules 4 and 6; REQ-079; brief #2184,
ADR-0906).

A mobile project on the `node` stack gets an Expo-managed React Native app in strict TypeScript
from `config/forms/skeleton/react-native/`: a tab per signed inventory screen (one Home screen
without a signed inventory), each a stub that renders its states, an offline banner, the quality
configuration (strict `tsconfig.json`, an ESLint config with the floor and the React rules,
Prettier, Jest) and one test per screen. The node floor gains the React rules for `mobile` only.
An adopted project and a personal sidecar get questions only; an existing file is kept; a Python
or Flutter tree gets no skeleton; every work type with a stack row has a shape or a said reason.
Invented data only (example.com); fixtures in `tmp_path`; no process but git; no network.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import tomllib
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parents[2]
AGK = KIT_ROOT / "scripts" / "agk"
sys.path.insert(0, str(AGK))

import basics  # noqa: E402
import check_playbooks  # noqa: E402
import design_signoff  # noqa: E402
import playbook_format  # noqa: E402
from gates import node_pack  # noqa: E402
from test_pins import NODE_PARTS, PY_PARTS, record  # noqa: E402

STACK = "docs/adr/0002-stack-options.md"
REACT_RULES = (
    "react-hooks/rules-of-hooks",
    "react-hooks/exhaustive-deps",
    "react-native/no-inline-styles",
)
QUALITY = (
    "App.tsx",
    "app.json",
    "tsconfig.json",
    "eslint.config.mjs",
    ".prettierrc",
    "jest.config.js",
)
INVENTORY = """# Screen inventory

## Requirements

### REQ-101 — Book a table

- Specs: SPEC-0001
- Screens: home, bookings

## Screens

### home

- Flow: open the app
- Pattern: list
- Links to: bookings
- State default: yes
- State empty: yes
- State offline: yes

### bookings

- Flow: see my bookings
- Pattern: list
- Links to: none
- State default: yes
- State error: yes
- State loading: n/a: the list is kept on the phone
- State offline: yes
"""


def git(root: Path, *args: str) -> str:
    done = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *args], cwd=root, capture_output=True, text=True, check=False
    )
    return done.stdout


def project(
    tmp: Path, parts: str = NODE_PARTS, mode: str = "init", extra: str = "", name: str = "sample"
) -> Path:
    root = tmp / name
    (root / "docs" / "adr").mkdir(parents=True)
    shutil.copytree(KIT_ROOT / "config" / "playbooks", root / "config" / "playbooks")
    shutil.copy(KIT_ROOT / "config" / "standards.toml", root / "config")
    toml = f'default_branch = "main"\nmode = "{mode}"\n\n[delivery]\nwork_type = "mobile"\n{extra}'
    (root / "agk.toml").write_text(toml, encoding="utf-8")
    (root / STACK).write_text(
        record(a_parts=parts, status="Accepted", chosen="Option A"), encoding="utf-8"
    )
    shutil.copyfile(KIT_ROOT / "kit" / "templates" / "gitignore", root / ".gitignore")
    git(root, "init", "-q")
    return root


def signed(root: Path, text: str = INVENTORY) -> None:
    """A screen inventory with its `inventory` sign-off row (SPEC-0037 rule 9)."""
    (root / "docs" / "design").mkdir(parents=True, exist_ok=True)
    (root / basics.design_inventory.INVENTORY).write_text(text, encoding="utf-8")
    row = (
        f"| inventory | - | {design_signoff.inventory_digest(root)} | {'a' * 40} | 2026-11-29 "
        "| https://example.com/comment/1 |"
    )
    table = "| kind | version | digest | head | date | comment |\n|---|---|---|---|---|---|\n"
    (root / design_signoff.SIGNOFFS).write_text(f"# Sign-offs\n\n{table}{row}\n", encoding="utf-8")


def write(root: Path, capsys) -> str:
    assert basics.main(["write", "--root", str(root)]) == 0
    return capsys.readouterr().out


def test_req079_a_mobile_node_project_gets_the_app_skeleton_with_a_home_screen(tmp_path, capsys):
    """Answers 1 and 5: no signed inventory, one Home screen stub and its one passing test."""
    root = project(tmp_path)
    out = write(root, capsys)
    assert "not written" not in out, out
    for rel in (*QUALITY, "src/OfflineBanner.tsx", "src/screens/HomeScreen.tsx"):
        assert (root / rel).is_file(), rel
        assert f"wrote {rel}" in out
    assert (root / "src/screens/__tests__/HomeScreen.test.tsx").is_file()
    app = (root / "App.tsx").read_text(encoding="utf-8")
    assert "createBottomTabNavigator" in app and "NavigationContainer" in app
    assert 'name="Home"' in app and "OfflineBanner" in app
    assert "{{" not in app
    expo = json.loads((root / "app.json").read_text(encoding="utf-8"))["expo"]
    assert expo["name"] == "sample" and expo["slug"] == "sample"
    assert not re.search(r"https?://(?!example\.com)", (root / "app.json").read_text("utf-8"))
    screen = (root / "src/screens/HomeScreen.tsx").read_text(encoding="utf-8")
    for state in ("default", "empty", "loading", "error", "offline"):
        assert f'"{state}"' in screen, state
    for rel in root.rglob("*"):
        if rel.is_file() and ".git" not in rel.parts:
            assert "{{" not in rel.read_text(encoding="utf-8") or rel.suffix == ".md", rel


def test_req079_a_signed_inventory_gives_one_tab_one_stub_and_one_test_per_screen(tmp_path, capsys):
    """Answer 1: each signed screen renders its drawn states, offline among them."""
    root = project(tmp_path)
    signed(root)
    write(root, capsys)
    app = (root / "App.tsx").read_text(encoding="utf-8")
    assert 'name="Home"' in app and 'name="Bookings"' in app
    bookings = (root / "src/screens/BookingsScreen.tsx").read_text(encoding="utf-8")
    assert '"error"' in bookings and '"offline"' in bookings and '"loading"' not in bookings
    for name in ("HomeScreen", "BookingsScreen"):
        test = (root / f"src/screens/__tests__/{name}.test.tsx").read_text(encoding="utf-8")
        assert f"import {{ {name}, STATES }}" in test and "render(" in test
    unsigned = project(tmp_path, name="unsigned")
    (unsigned / "docs" / "design").mkdir(parents=True)
    (unsigned / basics.design_inventory.INVENTORY).write_text(INVENTORY, encoding="utf-8")
    write(unsigned, capsys)
    assert not (unsigned / "src/screens/BookingsScreen.tsx").exists()
    assert (unsigned / "src/screens/HomeScreen.tsx").is_file()


def test_req079_the_written_tsconfig_passes_the_type_floor(tmp_path, capsys):
    """Answer 7: `type-floor` (rule 8) holds the written strict config; no package base read."""
    root = project(tmp_path)
    write(root, capsys)
    data = json.loads((root / "tsconfig.json").read_text(encoding="utf-8"))
    assert data["compilerOptions"]["strict"] is True
    assert node_pack.type_floor(root) == []


def test_req079_the_eslint_config_holds_the_floor_with_the_react_rules(tmp_path, capsys):
    """Answers 1 and 3: the written config turns on the recommended floor and the three React
    rules at `error`, and no inline style or `off` weakens it."""
    root = project(tmp_path)
    write(root, capsys)
    text = (root / "eslint.config.mjs").read_text(encoding="utf-8")
    assert "js.configs.recommended" in text
    for rule in REACT_RULES:
        assert re.search(rf'"{re.escape(rule)}": "error"', text), rule
    assert '"off"' not in text
    for rel in root.joinpath("src").rglob("*.tsx"):
        assert "style={{" not in rel.read_text(encoding="utf-8"), rel


def test_req079_the_node_floor_adds_the_react_rules_for_a_mobile_project_only(
    tmp_path, monkeypatch
):
    """Answer 3: `config/standards.toml`'s node entry names the React rules for `mobile`, and
    `node_pack.floor` holds them there and nowhere else, naming the rule id, never a value."""
    entry = next(
        e
        for e in tomllib.loads((KIT_ROOT / "config/standards.toml").read_text(encoding="utf-8"))[
            "standards"
        ]
        if e["stack"] == "node"
    )
    assert entry["rules"]["work_types"] == {"mobile": list(REACT_RULES)}
    assert check_playbooks._entry_problems(entry, None) == []
    on = {code: "error" for code in entry["rules"]["codes"]}
    printed = json.dumps({"rules": on})
    monkeypatch.setattr(
        node_pack, "_run", lambda root, tool, argv: subprocess.CompletedProcess([], 0, printed, "")
    )
    found = [("App.tsx", "app")]
    mobile = project(tmp_path)
    lines = node_pack.floor(mobile, entry, found)
    assert len(lines) == 3 and all("react" in line for line in lines), lines
    assert all("(setting: standards.config)" in line for line in lines)
    web = project(tmp_path, name="web")
    (web / "agk.toml").write_text(
        'default_branch = "main"\n\n[delivery]\nwork_type = "web-app"\n', encoding="utf-8"
    )
    assert node_pack.floor(web, entry, found) == []
    on.update(dict.fromkeys(REACT_RULES, "warn"))
    printed = json.dumps({"rules": on})
    assert node_pack.floor(mobile, entry, found) == []
    bad = {**entry, "rules": {**entry["rules"], "work_types": {"mobile": "react"}}}
    assert check_playbooks._entry_problems(bad, None) == [
        "a `rules` table is not in the format (key: standards.rules)"
    ]


def test_req079_an_adopted_project_and_a_sidecar_get_questions_only(tmp_path, capsys):
    """Answer 4: `mode = "adopt"` and personal mode write nothing and ask one plain question per
    missing part."""
    adopted = project(tmp_path, mode="adopt")
    out = write(adopted, capsys)
    assert not (adopted / "App.tsx").exists() and not (adopted / "src").exists()
    asks = [ln for ln in out.splitlines() if ln.startswith("proposed: ")]
    assert any("App.tsx" in ln and "Shall I add one?" in ln for ln in asks), out
    assert len(asks) == len(set(asks))
    personal = project(tmp_path, name="personal", extra='\n[personal]\nforge = "files"\n')
    out = write(personal, capsys)
    assert not (personal / "App.tsx").exists(), out
    assert "proposed: App.tsx" in out


def test_req079_an_existing_app_file_is_never_written_over(tmp_path, capsys):
    """Answer 4: a project's own `App.tsx` and ESLint config are kept."""
    root = project(tmp_path)
    (root / "App.tsx").write_text("export default function App() { return null; }\n", "utf-8")
    (root / "eslint.config.mjs").write_text("export default [];\n", encoding="utf-8")
    out = write(root, capsys)
    assert "kept App.tsx" in out and "kept eslint.config.mjs" in out
    assert (root / "App.tsx").read_text(encoding="utf-8").startswith("export default function")
    assert (root / "tsconfig.json").is_file()


def test_req079_a_python_or_flutter_tree_gets_no_mobile_skeleton(tmp_path, capsys):
    """Answers 4 and 5: another stack keeps today's refusal naming the stack record."""
    python = project(tmp_path, parts=PY_PARTS)
    out = write(python, capsys)
    assert "not written: basics: no skeleton for this stack yet (setting: stack record)" in out
    assert not (python / "App.tsx").exists() and not (python / "mobile").exists()
    flutter = project(tmp_path, name="flutter")
    (flutter / STACK).unlink()
    (flutter / "pubspec.yaml").write_text("name: sample\n", encoding="utf-8")
    out = write(flutter, capsys)
    assert "not written: basics: no skeleton for this stack yet (setting: stack record)" in out
    assert not (flutter / "App.tsx").exists()


def test_req079_the_skeleton_names_the_parts_the_record_must_hold(tmp_path, capsys):
    """Answer 2 as Q-2184-2 reads it: the build file is written from the parts record
    (`engines.py stack-files`), so the skeleton names each part it imports and the catalogue
    holds a sourced, dated row for each part the brief names, with no version (SPEC-0076 rule 5)."""
    root = project(tmp_path)
    out = write(root, capsys)
    line = next(ln for ln in out.splitlines() if ln.startswith("next: "))
    for name in ("react-native", "expo", "@react-navigation/native", "jest"):
        assert name in line
    assert "docs/parts.md" in line and "engines.py stack-files" in line
    rows = tomllib.loads((KIT_ROOT / "config/parts/node.toml").read_text("utf-8"))["parts"]
    names = {r["name"]: r for r in rows}
    for name in (
        "react-native",
        "expo",
        "@react-navigation/native",
        "jest",
        "@testing-library/react-native",
    ):
        assert name in names, name
        assert "version" not in names[name]
        assert re.search(r"\(accessed \d{4}-\d{2}-\d{2}\)$", names[name]["source"])
    assert {name for name, _ in basics.MOBILE_PARTS} >= {
        "react-native",
        "expo",
        "@react-navigation/native",
    }


def test_req079_every_work_type_with_a_stack_row_has_a_shape_or_a_said_reason():
    """Answer 6: a new work type cannot reach its foundation silently empty."""
    rows = tomllib.loads((KIT_ROOT / "config/stack-defaults.toml").read_text("utf-8"))["default"]
    with_row = {r["work_type"] for r in rows} & set(playbook_format.WORK_TYPES)
    assert "mobile" in with_row
    for work_type in with_row:
        assert work_type in basics.SHAPES or work_type in basics.NO_SKELETON, work_type
    assert set(basics.NO_SKELETON) <= set(playbook_format.WORK_TYPES)
    assert not set(basics.NO_SKELETON) & set(basics.SHAPES)
    assert set(basics.SHAPES) | set(basics.NO_SKELETON) == set(playbook_format.WORK_TYPES)


def test_req079_an_older_playbook_copy_keeps_the_react_rules_in_the_composed_floor(tmp_path):
    """Answer 3: a project's own `mobile.toml` with a node entry of codes only (the form main
    shipped before ADR-0817) composes with no refusal and keeps the React rules."""
    root = project(tmp_path)
    (root / "package.json").write_text('{"name": "sample"}\n', encoding="utf-8")
    shipped = next(
        e
        for e in tomllib.loads((KIT_ROOT / "config/standards.toml").read_text("utf-8"))["standards"]
        if e["stack"] == "node"
    )
    codes = ", ".join(f'"{c}"' for c in shipped["rules"]["codes"])
    book = root / "config/playbooks/mobile.toml"
    book.write_text(
        book.read_text(encoding="utf-8")
        + '\n[[standards]]\nstack = "node"\nlint = "node-lint"\nformat = "node-format"\n'
        + 'type = "node-type"\nconfig = "package.json"\n'
        + f'rules = {{ tool = "eslint", codes = [{codes}] }}\n',
        encoding="utf-8",
    )
    _, entries, problems = check_playbooks.standard(playbook_format.path(root, "mobile"), root)
    assert problems == []
    node = next(e for e in entries if e["stack"] == "node")
    assert node["rules"]["work_types"] == {"mobile": list(REACT_RULES)}
    dropped = book.read_text(encoding="utf-8").replace(
        f"codes = [{codes}] }}", f"codes = [{codes}], work_types = {{ mobile = [] }} }}"
    )
    book.write_text(dropped, encoding="utf-8")
    problems = check_playbooks.standard(playbook_format.path(root, "mobile"), root)[2]
    assert problems == [
        "SPEC-0072 rule 2: config/playbooks/mobile.toml: a pack's `rules` drops a rule code "
        "(key: standards.rules)"
    ]
