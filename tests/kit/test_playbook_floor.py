"""Tests of the playbook depth floor (SPEC-0072 rule 2 by amendment 303; REQ-079; brief #2365,
ADR-0980).

Every playbook with a role meets the floor of that role: a `shape` starts its `[split]
brief_order` with `foundation`, has three or more phases, two or more layers with at least one
`allow` direction, every layer path a `[testing] map` code, a present step under
`scripts/agk/gates/` for every check gate and no `judgement` gate whose id is in
`config/check-gates.txt`; a `capability` has a present step for every check gate and three or more
`[[discovery]]` items; a `base` is exempt. The role is the playbook's own `role` key, else its row
of `config/playbook-roles.toml`. A playbook below its floor is held on
`config/agk-baseline/playbook-floor.txt` and fails only when its count rises. Invented playbooks in
`tmp_path`; files only, no network.
"""

from __future__ import annotations

import socket
import sys
import tomllib
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))

import check_playbooks  # noqa: E402
import playbook_format  # noqa: E402

SHAPE = """format = 1
work_type = "{name}"
title = "An invented shape for example.com"
[[phases]]
name = "foundation"
order = 1
after = []
[[phases]]
name = "build"
order = 2
after = ["foundation"]
[[phases]]
name = "joins"
order = 3
after = ["build"]
[split]
brief_order = ["foundation", "build", "join"]
depends_on = [["join", "build"]]
[testing]
profile = "balanced"
always_full = []
map = [
  {{ code = "api/**", tests = "tests/api/**" }},
  {{ code = "domain/**", tests = "tests/domain/**" }},
]
[architecture]
layers = [
  {{ name = "api", paths = ["api/**"] }},
  {{ name = "domain", paths = ["domain/**"] }},
]
allow = [{{ from = "api", to = "domain" }}]
[[gates]]
id = "contract-tests"
kind = "check"
text = "Contract tests."
step = "contract-tests"
owner_only = false
[[discovery]]
id = "constraints"
text = "What limits the work?"
"""

CAPABILITY = """format = 1
work_type = "{name}"
title = "An invented module"
[[gates]]
id = "ai-record"
kind = "check"
text = "The record."
step = "ai-feature"
owner_only = false
[[discovery]]
id = "constraints"
text = "One?"
[[discovery]]
id = "success"
text = "Two?"
[[discovery]]
id = "data-rules"
text = "Three?"
"""


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("a floor test opened a socket")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def project(tmp_path: Path, files: dict[str, str], roles: str | None = None) -> Path:
    folder = tmp_path / "config" / "playbooks"
    folder.mkdir(parents=True)
    for name, body in files.items():
        (folder / f"{name}.toml").write_text(body, encoding="utf-8")
    if roles is not None:
        (tmp_path / "config" / "playbook-roles.toml").write_text(roles, encoding="utf-8")
        (tmp_path / "kit").mkdir()
        (tmp_path / "kit" / "manifest.json").write_text("{}\n", encoding="utf-8")  # the kit
    (tmp_path / "config" / "check-gates.txt").write_text("mock-parity\n", encoding="utf-8")
    return tmp_path


def floor_of(root: Path, name: str, role: str) -> list[str]:
    path = root / "config" / "playbooks" / f"{name}.toml"
    return check_playbooks.floor(path, root, role)


def test_a_complete_shape_passes(tmp_path: Path) -> None:
    """REQ-079: brief #2365 answer 2 (a web-app-shaped file meets the floor)."""
    root = project(tmp_path, {"web-app": SHAPE.format(name="web-app")})
    assert floor_of(root, "web-app", "shape") == []


@pytest.mark.parametrize(
    ("old", "new", "key"),
    [
        ('brief_order = ["foundation", ', 'brief_order = ["setup", ', "split.brief_order"),
        ('[[phases]]\nname = "joins"\norder = 3\nafter = ["build"]\n', "", "phases"),
        ('  { name = "domain", paths = ["domain/**"] },\n', "", "architecture.layers"),
        ('allow = [{ from = "api", to = "domain" }]', "allow = []", "architecture.allow"),
        ('  { code = "domain/**", tests = "tests/domain/**" },\n', "", "testing.map"),
        ('step = "contract-tests"', 'step = "no-such-step"', "gates.step"),
    ],
)
def test_a_shape_missing_a_floor_item_fails_naming_it(
    tmp_path: Path, old: str, new: str, key: str
) -> None:
    """REQ-079: brief #2365 answer 2 (each floor item of a shape, named by its key)."""
    body = SHAPE.format(name="web-app")
    assert old in body
    root = project(tmp_path, {"web-app": body.replace(old, new)})
    found = floor_of(root, "web-app", "shape")
    assert len(found) == 1 and f"(key: {key})" in found[0], found
    assert found[0].startswith("SPEC-0072 rule 2: config/playbooks/web-app.toml: ")


def test_a_shape_with_no_architecture_counts_each_item(tmp_path: Path) -> None:
    """REQ-079: brief #2365 answer 2 (mobile on main: one phase, no layers, no map)."""
    body = SHAPE.format(name="mobile").split("[architecture]")[0]
    body = body.replace('[[phases]]\nname = "joins"\norder = 3\nafter = ["build"]\n', "")
    root = project(tmp_path, {"mobile": body})
    keys = [line.rsplit("(key: ", 1)[1] for line in floor_of(root, "mobile", "shape")]
    assert keys == ["phases)", "architecture.layers)", "architecture.allow)"]


def test_a_check_item_shipped_as_judgement_fails_naming_the_id(tmp_path: Path) -> None:
    """REQ-079: brief #2365 answer 2 (an id of `config/check-gates.txt` as `judgement`)."""
    body = SHAPE.format(name="web-app") + (
        '[[gates]]\nid = "mock-parity"\nkind = "judgement"\ntext = "Parity."\nowner_only = false\n'
    )
    root = project(tmp_path, {"web-app": body})
    assert floor_of(root, "web-app", "shape") == [
        "SPEC-0072 rule 2: config/playbooks/web-app.toml: the gate mock-parity is a check item "
        "shipped as a judgement (key: gates.kind)"
    ]


def test_a_step_not_in_the_registry_form_is_a_missing_step(tmp_path: Path) -> None:
    """REQ-079: brief #2365 answer 7 (`ai_feature.py` is there; `ai_feature` is no step)."""
    body = CAPABILITY.format(name="voice-agent").replace('"ai-feature"', '"ai_feature"')
    root = project(tmp_path, {"voice-agent": body})
    found = floor_of(root, "voice-agent", "capability")
    assert len(found) == 1 and "the gate ai-record names no registry step" in found[0], found


def test_a_capability_without_a_step_or_discovery_fails(tmp_path: Path) -> None:
    """REQ-079: brief #2365 answer 3 (a step for every check gate, three discovery items)."""
    root = project(tmp_path, {"ai-feature": CAPABILITY.format(name="ai-feature")})
    assert floor_of(root, "ai-feature", "capability") == []
    body = CAPABILITY.format(name="ai-feature").replace('step = "ai-feature"\n', "")
    body = body.replace('[[discovery]]\nid = "data-rules"\ntext = "Three?"\n', "")
    (root / "config" / "playbooks" / "ai-feature.toml").write_text(body, encoding="utf-8")
    keys = [line.rsplit("(key: ", 1)[1] for line in floor_of(root, "ai-feature", "capability")]
    assert keys == ["gates.step)", "discovery)"]


def test_a_base_is_exempt(tmp_path: Path) -> None:
    """REQ-079: brief #2365 answer 1 (`default` and `pilot` are `base`)."""
    root = project(tmp_path, {"pilot": 'format = 1\nwork_type = "pilot"\n'})
    assert floor_of(root, "pilot", "base") == []


def test_an_unknown_role_is_refused_naming_the_key(tmp_path: Path) -> None:
    """REQ-079: brief #2365 answer 5 (in the table and in a playbook's own `role` key)."""
    body = SHAPE.format(name="web-app").replace("title =", 'role = "gadget"\ntitle =')
    root = project(tmp_path, {"web-app": body}, roles='web-app = "widget"\n')
    found = check_playbooks.floor_findings(root)[1]
    assert "rule 1: config/playbook-roles.toml: the role is refused (key: role)" in found
    assert "rule 1: config/playbooks/web-app.toml: the role is refused (key: role)" in found
    assert not any("gadget" in line or "widget" in line for line in found)
    path = root / "config" / "playbooks" / "web-app.toml"
    assert "rule 1: config/playbooks/web-app.toml: the role is refused (key: role)" in (
        playbook_format.problems(path, root)
    )


def test_a_shipped_playbook_missing_from_the_table_fails(tmp_path: Path) -> None:
    """REQ-079: brief #2365 answer 1 (a shipped playbook missing from the table fails)."""
    root = project(tmp_path, {"web-app": SHAPE.format(name="web-app")}, roles="")
    assert check_playbooks.floor_findings(root)[1] == [
        "rule 1: config/playbooks/web-app.toml: a shipped playbook has no role (key: role)"
    ]


def test_with_no_table_only_a_playbook_naming_its_role_is_checked(tmp_path: Path) -> None:
    """REQ-079: brief #2365 answer 5 (a project's own playbook names its role in `role`)."""
    thin = 'format = 1\nwork_type = "mobile"\n'
    root = project(tmp_path, {"mobile": thin, "web-app": thin + 'role = "shape"\n'})
    rows, problems = check_playbooks.floor_findings(root)
    assert list(rows) == ["config/playbooks/web-app.toml"]
    assert problems and all("web-app.toml" in line for line in problems)


def test_a_project_copy_of_a_shipped_playbook_is_the_kits(tmp_path: Path) -> None:
    """REQ-079: brief #2365 answer 6 (a project with the installed table, no `kit/manifest.json`:
    its verbatim copy of a shipped playbook is held by the kit's governance, not the project's)."""
    thin = 'format = 1\nwork_type = "mobile"\n'
    root = project(tmp_path, {"mobile": thin}, roles='mobile = "shape"\n')
    (root / "kit" / "manifest.json").unlink()
    assert check_playbooks.floor_findings(root) == ({}, [])


def test_the_baseline_holds_a_count_and_fails_a_rise(tmp_path: Path) -> None:
    """REQ-079: brief #2365 answer 4 (held at its count; a rise fails; no padding needed)."""
    thin = SHAPE.format(name="mcp-server").split("[architecture]")[0]
    root = project(tmp_path, {"mcp-server": thin}, roles='mcp-server = "shape"\n')
    rows, problems = check_playbooks.floor_findings(root)
    assert rows == {"config/playbooks/mcp-server.toml": 2}
    assert len(problems) == 2 and all("(key: architecture." in line for line in problems)
    base = root / "config" / "agk-baseline"
    base.mkdir()
    line = "config/playbooks/mcp-server.toml 2\n"
    (base / "playbook-floor.txt").write_text(line, encoding="utf-8")
    assert check_playbooks.floor_findings(root)[1] == []
    path = root / "config" / "playbooks" / "mcp-server.toml"
    path.write_text(thin.replace('["foundation", "build"', '["build"'), encoding="utf-8")
    found = check_playbooks.floor_findings(root)[1]
    assert len(found) == 3 and all("mcp-server.toml" in line for line in found)


def test_the_floor_command_lists_each_held_playbook(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """REQ-079: brief #2365 answer 4 (`check_playbooks.py --floor` lists each with its count)."""
    thin = SHAPE.format(name="mcp-server").split("[architecture]")[0]
    roles = 'mcp-server = "shape"\nweb-app = "shape"\n'
    files = {"mcp-server": thin, "web-app": SHAPE.format(name="web-app")}
    root = project(tmp_path, files, roles=roles)
    (root / "config" / "agk-baseline").mkdir()
    (root / "config" / "agk-baseline" / "playbook-floor.txt").write_text(
        "config/playbooks/mcp-server.toml 2\n", encoding="utf-8"
    )
    assert check_playbooks.main(["--root", str(root), "--floor"]) == 0
    out = capsys.readouterr().out
    assert "floor config/playbooks/mcp-server.toml 2 (held)" in out
    assert "ok floor (2 playbooks, 1 below the floor, held)" in out


def test_the_kit_roles_cover_every_shipped_playbook_and_its_floor_holds() -> None:
    """REQ-079: brief #2365 answers 1, 4 and 8 (the kit's own table, baseline and check-gates)."""
    roles = tomllib.loads((KIT_ROOT / "config" / "playbook-roles.toml").read_text("utf-8"))
    shipped = {p.stem for p in (KIT_ROOT / "config" / "playbooks").glob("*.toml")}
    assert set(roles) == shipped
    assert roles["default"] == roles["pilot"] == "base"
    assert roles["ai-feature"] == roles["voice-agent"] == "capability"
    assert roles["web-app"] == roles["mobile"] == roles["rag-app"] == "shape"
    rows, problems = check_playbooks.floor_findings(KIT_ROOT)
    assert problems == []
    assert "config/playbooks/web-app.toml" not in rows
    assert "config/playbooks/mobile.toml" not in rows


def test_data_pipeline_meets_the_floor_and_has_no_baseline_line() -> None:
    """REQ-079: brief #2381 answers 6 and 10 (no floor line, no baseline line; a rise fails)."""
    rel = "config/playbooks/data-pipeline.toml"
    path = KIT_ROOT / rel
    assert check_playbooks.floor(path, KIT_ROOT, "shape") == []
    assert rel not in check_playbooks.floor_findings(KIT_ROOT)[0]
    held = (KIT_ROOT / "config" / "agk-baseline" / "playbook-floor.txt").read_text("utf-8")
    assert rel not in held


@pytest.mark.parametrize("name", ["api-service", "rag-app", "cloud-migration"])
def test_the_three_data_short_playbooks_meet_the_floor_and_leave_the_baseline(name: str) -> None:
    """REQ-079: brief #2380 answers 4 and 8 (no floor line, no baseline line; a rise fails)."""
    rel = f"config/playbooks/{name}.toml"
    assert check_playbooks.floor(KIT_ROOT / rel, KIT_ROOT, "shape") == []
    assert rel not in check_playbooks.floor_findings(KIT_ROOT)[0]
    held = (KIT_ROOT / "config" / "agk-baseline" / "playbook-floor.txt").read_text("utf-8")
    assert rel not in held


def test_mcp_server_meets_the_floor_and_has_no_baseline_line() -> None:
    """REQ-079: brief #2382 answers 7 and 11 (no floor line, no baseline line; a rise fails)."""
    rel = "config/playbooks/mcp-server.toml"
    path = KIT_ROOT / rel
    assert check_playbooks.floor(path, KIT_ROOT, "shape") == []
    assert rel not in check_playbooks.floor_findings(KIT_ROOT)[0]
    held = (KIT_ROOT / "config" / "agk-baseline" / "playbook-floor.txt").read_text("utf-8")
    assert rel not in held


def test_multi_agent_meets_the_floor_and_has_no_baseline_line() -> None:
    """REQ-079: brief #2383 answers 7 and 11 (no floor line, no baseline line; a rise fails)."""
    rel = "config/playbooks/multi-agent.toml"
    path = KIT_ROOT / rel
    assert check_playbooks.floor(path, KIT_ROOT, "shape") == []
    assert rel not in check_playbooks.floor_findings(KIT_ROOT)[0]
    held = (KIT_ROOT / "config" / "agk-baseline" / "playbook-floor.txt").read_text("utf-8")
    assert rel not in held
