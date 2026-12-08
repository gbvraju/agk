"""Tests of the architecture record and the `layers` step (SPEC-0072 rules 5 and 8; REQ-079
AC4 and AC6; brief #1588, ADR-0668).

On a sample feature build of a work-type project a disallowed layer import, absolute or relative,
fails naming both layers and the path class and no value; an allowed one, a standard library
import and a project with no work type pass; a Node stack reads its `.ts` files, not `.py` ones; the
foundation writes `docs/architecture.md` from the template once; the record is a protected path of
every project template; a build brief without `Layer:`, with an unknown layer or missing a layer
its `Touches:` meets is refused, while the foundation brief and a project with no work type need
none; and the builder prompt names the record. Fixtures in `tmp_path` only: invented data, no
network.
"""

from __future__ import annotations

import shutil
import socket
import sys
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
AGK = KIT_ROOT / "scripts" / "agk"
sys.path.insert(0, str(AGK))

import check_brief  # noqa: E402
import run_gates  # noqa: E402
from gates import layers  # noqa: E402

PLAYBOOKS = KIT_ROOT / "config" / "playbooks"
PLANTED = "INVENTEDPLANTEDWORD"
SAMPLE = {
    "contracts/__init__.py": "",
    "contracts/orders.py": "SHAPE = {'site': 'https://example.com'}\n",
    "api/__init__.py": "",
    "api/routes.py": "import json\nfrom domain import rules\nfrom contracts.orders import SHAPE\n",
    "domain/__init__.py": "",
    "domain/rules.py": "import data.store\nfrom . import helpers\n",
    "domain/helpers.py": "",
    "data/__init__.py": "",
    "data/store.py": "import os\n",
}


def _project(tmp_path: Path, work_type: str | None = "api-service") -> Path:
    shutil.copytree(PLAYBOOKS, tmp_path / "config" / "playbooks")
    text = 'mode = "init"\n'
    if work_type:
        text += f'\n[delivery]\nwork_type = "{work_type}"\n'
    (tmp_path / "agk.toml").write_text(text, encoding="utf-8")
    for rel, body in SAMPLE.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(body, encoding="utf-8")
    return tmp_path


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("the layers step opened a network connection")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def _gates(root: Path, capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
    code = run_gates.main(["--root", str(root)])
    return code, capsys.readouterr().out


def test_allowed_imports_pass(tmp_path: Path, no_network: None, capsys) -> None:
    """REQ-079 AC4."""
    code, out = _gates(_project(tmp_path), capsys)
    assert code == 0, out
    assert "ok layers\n" in out


@pytest.mark.parametrize(
    ("rel", "body"),
    [
        ("data/store.py", f"from api import routes  # {PLANTED}\n"),
        ("data/store.py", f"import api.routes as {PLANTED.lower()}\n"),
        ("data/deep/repo.py", "from ...api import routes\n"),
    ],
)
def test_a_disallowed_import_fails_naming_both_layers_and_the_path_class(
    rel: str, body: str, tmp_path: Path, no_network: None, capsys
) -> None:
    """REQ-079 AC4: data may not import api; the line names no file, module or value."""
    root = _project(tmp_path)
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    (root / rel).write_text(body, encoding="utf-8")
    code, out = _gates(root, capsys)
    assert code == 1
    assert "FAIL gates: layers: SPEC-0072 rule 5: " in out
    assert "(path class: data/**; layers: data to api)" in out
    for value in (PLANTED, PLANTED.lower(), "routes", "store.py", "repo.py"):
        assert value not in out


def test_a_reverse_direction_is_refused_too(tmp_path: Path, capsys) -> None:
    """REQ-079 AC4: `allow` names api to domain, never domain to api."""
    root = _project(tmp_path)
    (root / "domain/back.py").write_text("from api.routes import x\n", encoding="utf-8")
    code, out = _gates(root, capsys)
    assert code == 1 and "(path class: domain/**; layers: domain to api)" in out


def test_an_unreadable_source_file_fails_naming_its_layer(tmp_path: Path, capsys) -> None:
    """REQ-079 AC4: a file the reader cannot parse is never a silent pass."""
    root = _project(tmp_path)
    (root / "api/broken.py").write_text("def (:\n", encoding="utf-8")
    code, out = _gates(root, capsys)
    assert code == 1 and "FAIL gates: layers: " in out and "(path class: api/**" in out


def test_no_work_type_constrains_nothing(tmp_path: Path, no_network: None, capsys) -> None:
    """REQ-079 AC4: `default.toml`'s one `src` layer; the same import is green."""
    root = _project(tmp_path, None)
    (root / "data/store.py").write_text("from api import routes\n", encoding="utf-8")
    code, out = _gates(root, capsys)
    # `default.toml`'s two checks since brief #1593 (ADR-0673); no `layers` line
    gates = "not run tests-first: no work type\nok secrets\nok environment-settings\n"
    gates += "ok gates (3 check gates; not run: tests-first)\n"  # brief #1590 (ADR-0670)
    assert code == 0 and out == gates


STACK_RECORD = (
    "# ADR-0003: Stack options\n\n- Status: Accepted\n\n"
    "1. **Options**:\n   - Option A — Parts: node 22.11.0 MIT. Why: invented.\n"
    "3. **Chosen**: Option A\n"
)


def test_a_node_stack_reads_typescript_not_python(tmp_path: Path, capsys) -> None:
    """REQ-079 AC4, brief #2362 (ADR-0977): a `node` stack is read by its own reader, so its
    `.ts` import fails and a `.py` file is not read; never `no reader for node`."""
    root = _project(tmp_path)
    (root / "docs" / "adr").mkdir(parents=True)
    (root / "docs/adr/0003-stack-options.md").write_text(STACK_RECORD, encoding="utf-8")
    (root / "data/store.py").write_text("from api import routes\n", encoding="utf-8")
    (root / "api/routes.ts").write_text("export const r = 1;\n", encoding="utf-8")
    (root / "data/store.ts").write_text("import { r } from '../api/routes';\n", encoding="utf-8")
    code, out = _gates(root, capsys)
    # brief #1909 (ADR-0791): an init project with no `package.json` and no architecture record
    # waits for its foundation, so pins is not run (brief #1776 failed it here)
    assert code == 1 and "no reader for node" not in out
    assert "(path class: data/**; layers: data to api)" in out
    assert "not run pins: no foundation yet\n" in out
    fails = [ln for ln in out.splitlines() if ln.startswith("FAIL")]
    assert len(fails) == 1 and "layers" in fails[0], fails


def test_windows_line_ends_and_paths_compare_by_forward_slash(tmp_path: Path, capsys) -> None:
    """REQ-079 AC4."""
    root = _project(tmp_path)
    (root / "data/store.py").write_bytes(b"import os\r\nfrom api import routes\r\n")
    code, out = _gates(root, capsys)
    assert code == 1 and "(path class: data/**; layers: data to api)" in out


# --- the architecture record (rule 5) ------------------------------------------------------------


def test_the_foundation_writes_the_record_from_the_template_once(tmp_path: Path, capsys) -> None:
    """REQ-079 AC4: the layers, their paths, the allowed directions and the stack record's ADR."""
    template = (KIT_ROOT / "config/forms/architecture.md").read_text(encoding="utf-8")
    assert "{{layers}}" in template and "{{allow}}" in template and "{{stack_adr}}" in template
    root = _project(tmp_path)
    (root / "docs" / "adr").mkdir(parents=True)
    (root / "docs/adr/0003-stack-options.md").write_text(STACK_RECORD, encoding="utf-8")
    assert layers.main(["--root", str(root), "--write-record"]) == 0
    text = (root / "docs/architecture.md").read_text(encoding="utf-8")
    assert "| `api` | `api/**` |" in text and "- `domain` may import `data`" in text
    assert "ADR-0003" in text and "{{" not in text
    # brief #1952 (SPEC-0073 rule 8, REQ-080 AC5): the three quality sections, each marked
    import front_door  # noqa: PLC0415

    body = dict(front_door.sections_of(text.split("\n")))
    for name in front_door.QUALITY_SECTIONS:
        assert any(front_door.MARKER in ln for ln in body.get(name, [])), name
    capsys.readouterr()
    (root / "docs/architecture.md").write_text("kept\n", encoding="utf-8")
    assert layers.main(["--root", str(root), "--write-record"]) == 1
    assert "exists" in capsys.readouterr().out
    assert (root / "docs/architecture.md").read_text(encoding="utf-8") == "kept\n"


def test_no_work_type_writes_no_record(tmp_path: Path, capsys) -> None:
    """REQ-079 AC6: the record needs a work type, refused naming the setting."""
    root = _project(tmp_path, None)
    assert layers.main(["--root", str(root), "--write-record"]) == 1
    assert "(setting: work_type)" in capsys.readouterr().out
    assert not (root / "docs/architecture.md").exists()


@pytest.mark.parametrize(
    "rel",
    [
        "kit/templates/protected-paths.txt",
        "kit/templates/protected-paths.adopt.txt",
        "kit/templates/reviewers.yaml",
        "kit/templates/reviewers.adopt.yaml",
    ],
)
def test_the_record_is_a_protected_path_of_every_project(rel: str) -> None:
    """REQ-079 AC4: the record changes only by an ADR in the project."""
    assert "docs/architecture.md" in (KIT_ROOT / rel).read_text(encoding="utf-8")


def test_the_builder_prompt_reads_the_record_and_the_pack() -> None:
    """REQ-079 AC6: write to the standard, not only check it (rule 8). The agent file holds no
    rule of its own (its rule budget) and points to the task text, which holds this one."""
    text = (KIT_ROOT / "kit/templates/runtime/builder.txt").read_text(encoding="utf-8")
    assert "docs/architecture.md" in text and "pack" in text
    agent = (KIT_ROOT / ".claude/agents/builder.md").read_text(encoding="utf-8")
    assert "kit/templates/runtime/builder.txt" in agent


# --- the Layer: line (rule 8) --------------------------------------------------------------------

BRIEF = 'Sentence: "x"\nTouches: api/routes.py, domain/**, tests/api/**\n'


@pytest.mark.parametrize(
    ("extra", "found"),
    [
        ("", "SPEC-0072 rule 8: a build brief of a work-type project has no Layer: line"),
        ("Layer: api, domain\nLayer: api\n", "SPEC-0072 rule 8: a build brief of a work-type"),
        ("Layer: api, domain, " + PLANTED + "\n", "SPEC-0072 rule 8: a Layer: entry is no layer"),
        ("Layer: api\n", "SPEC-0072 rule 8: the Layer: line misses a layer that Touches meets"),
    ],
)
def test_a_brief_without_a_sound_layer_line_is_refused(
    extra: str, found: str, tmp_path: Path
) -> None:
    """REQ-079 AC6, Q-S0072-15."""
    root = _project(tmp_path)
    problems = check_brief.layer_problems(BRIEF + extra, root)
    assert problems and problems[0].startswith(found)
    assert PLANTED not in " ".join(problems)


def test_a_sound_layer_line_passes(tmp_path: Path) -> None:
    """REQ-079 AC6."""
    assert check_brief.layer_problems(BRIEF + "Layer: api, domain\n", _project(tmp_path)) == []


def test_the_foundation_brief_and_no_work_type_need_no_line(tmp_path: Path) -> None:
    """REQ-079 AC6: the foundation brief itself, and a project with no work type, need none."""
    assert check_brief.layer_problems(BRIEF + "Kind: foundation\n", _project(tmp_path)) == []
    other = tmp_path / "other"
    other.mkdir()
    assert check_brief.layer_problems(BRIEF, _project(other, None)) == []


def test_the_written_record_says_its_protected_class(tmp_path: Path, capsys) -> None:
    """REQ-036: brief #1829 answer 4, one `protected:` line from the project's own list, never
    a value, so the foundation build's ADR names the class."""
    root = _project(tmp_path)
    shutil.copy(KIT_ROOT / "kit/templates/protected-paths.txt", root / "config")
    assert layers.main(["--root", str(root), "--write-record"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[-2:] == [
        "ok layers: wrote docs/architecture.md",
        "protected: `docs/architecture.md` (name them in this change's ADR)",
    ]


# --- brief #1842 (ADR-0767): a layer set that holds no file of the product ---------------------

EMPTY = "SPEC-0072 rule 5: no source file is in any layer (key: architecture.layers)"


def _elsewhere(tmp_path: Path, mode: str | None) -> Path:
    """The api-service layers and a tree in none of them (`app/`), with a crossing import."""
    root = tmp_path
    shutil.copytree(PLAYBOOKS, root / "config" / "playbooks")
    text = f'mode = "{mode}"\n' if mode else ""
    (root / "agk.toml").write_text(text + '\n[delivery]\nwork_type = "api-service"\n', "utf-8")
    for rel, body in {
        "app/main.py": "from app.core import orders\n",
        "app/core/orders.py": "",
    }.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(body, encoding="utf-8")
    return root


def test_req079_no_file_in_any_layer_fails_in_adopt(tmp_path: Path, capsys) -> None:
    """REQ-079 (brief #1842 answer 3): exit 1 from both commands; no baseline is written from it."""
    root = _elsewhere(tmp_path, "adopt")
    assert layers.main(["--root", str(root)]) == 1
    assert capsys.readouterr().out == f"FAIL layers: {EMPTY}\n"
    code, out = _gates(root, capsys)
    assert code == 1 and f"FAIL gates: layers: {EMPTY}\n" in out
    assert "ok layers" not in out and "baseline layers" not in out
    assert not (root / "config/agk-baseline/layers.txt").exists()


def test_req079_an_empty_baseline_does_not_hold_it(tmp_path: Path, capsys) -> None:
    """REQ-079 (brief #1842 answer 8): a baseline written from no file counts no file."""
    root = _elsewhere(tmp_path, "adopt")
    (root / "config/agk-baseline").mkdir(parents=True)
    (root / "config/agk-baseline/layers.txt").write_text("", encoding="utf-8")
    code, out = _gates(root, capsys)
    assert code == 1 and f"FAIL gates: layers: {EMPTY}\n" in out


@pytest.mark.parametrize("mode", ["init", None, "other-example"])
def test_req079_no_file_in_any_layer_is_not_run_outside_adopt(mode, tmp_path: Path, capsys):
    """REQ-079 (brief #1842 answer 3): `not run`, never `ok`."""
    root = _elsewhere(tmp_path, mode)
    assert layers.main(["--root", str(root)]) == 0
    assert capsys.readouterr().out == "layers: not run: no source file in any layer yet\n"
    code, out = _gates(root, capsys)
    assert "not run layers: no source file in any layer yet\n" in out and "ok layers" not in out


def test_req079_some_layers_empty_still_pass(tmp_path: Path, capsys) -> None:
    """REQ-079: a set where one layer holds a file passes as today."""
    root = _elsewhere(tmp_path, "adopt")
    (root / "api").mkdir()
    (root / "api/routes.py").write_text("import json\n", encoding="utf-8")
    assert layers.main(["--root", str(root)]) == 0
    assert capsys.readouterr().out == "ok layers\n"


def test_req079_write_record_refuses_layers_that_hold_no_code_in_adopt(tmp_path: Path, capsys):
    """REQ-079 (brief #1842 answer 3): exit 1, the next command named, nothing written."""
    root = _elsewhere(tmp_path, "adopt")
    assert layers.main(["--root", str(root), "--write-record"]) == 1
    assert capsys.readouterr().out == (
        "FAIL layers: SPEC-0072 rule 5: the record needs layers that hold the code"
        " (key: architecture.layers); next: layers.py --draft\n"
    )
    assert not (root / "docs/architecture.md").exists()


def test_req079_write_record_in_init_writes_as_today(tmp_path: Path, capsys) -> None:
    """REQ-079: the foundation writes the skeleton folders after the record."""
    root = _elsewhere(tmp_path, "init")
    assert layers.main(["--root", str(root), "--write-record"]) == 0
    assert (root / "docs/architecture.md").is_file()


@pytest.mark.parametrize("section", ["Quality scenarios", "Threats", "Operations"])
def test_req080_write_record_refuses_a_template_without_a_quality_section(
    tmp_path: Path, capsys, monkeypatch: pytest.MonkeyPatch, section: str
) -> None:
    """Fix list on a9780186 item 2 (brief #1952 answer 10): the writer reads the one tuple, so a
    template that lacks one of the quality sections writes nothing and names the path class."""
    template = (KIT_ROOT / "config/forms/architecture.md").read_text(encoding="utf-8")
    cut = tmp_path / "architecture.md"
    cut.write_text(template.replace(f"\n## {section}\n", "\n## Other\n"), encoding="utf-8")
    monkeypatch.setattr(layers, "TEMPLATE", cut)
    root = _project(tmp_path / "project")
    assert layers.main(["--root", str(root), "--write-record"]) == 1
    out = capsys.readouterr().out
    assert "the template lacks a section (path class: config/forms/)" in out
    assert not (root / "docs/architecture.md").exists()
