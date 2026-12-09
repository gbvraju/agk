"""Tests of the `tool-contracts` step of the mcp-server `tool-schema-contract-tests` and
`permission-scopes` gates (brief #2382, ADR-0986; SPEC-0038 rule 10, SPEC-0072 rules 2, 3 and 7;
REQ-079).

A tool contract is one JSON file per tool under `contracts/tools/`: an object with `name`,
`description`, an object `inputSchema` and a top-level `x-scopes` list. An mcp-server sample with a
foundation and two complete tools that a `[testing] map` entry covers is green; no tool file, a file
that does not parse, a file lacking one of the three keys, two files with one `name` and a file no
map entry covers each fail `tool-schema-contract-tests`; a missing, empty or non-string `x-scopes`,
a wildcard and `none` beside another scope each fail `permission-scopes`. Before the foundation both
print `not run`. Each failure names the gate id, the rule, the path class and the key, never a tool,
scope or file name; `counts` gives the failures per file. Fixtures in `tmp_path` only: invented data
(example.com), no network.
"""

from __future__ import annotations

import json
import shutil
import socket
import sys
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))

import run_gates  # noqa: E402
from gates import tool_contracts  # noqa: E402

CONTRACT_GATE = "tool-schema-contract-tests"
SCOPES_GATE = "permission-scopes"
GATES = (CONTRACT_GATE, SCOPES_GATE)
FOLDER = "contracts/tools/"
MAP = '[[testing.map]]\ncode = "contracts/tools/**"\ntests = ["tests/contract/tools/**"]\n'
SECRET_WORDS = ("zz_lookup", "zz_notes", "zz-files", "tools.example.com", "lookup.json")


def tool(name: str = "zz_lookup", scopes: object = ("zz-files:read",), **drop: bool) -> str:
    body: dict = {
        "name": name,
        "description": "Looks up an order on tools.example.com.",
        "inputSchema": {"type": "object", "properties": {"zz_id": {"type": "string"}}},
        "x-scopes": list(scopes) if isinstance(scopes, tuple) else scopes,
    }
    for key in drop:
        body.pop(key, None)
    return json.dumps(body)


COMPLETE = {
    f"{FOLDER}lookup.json": tool(),
    f"{FOLDER}notes.json": tool(name="zz_notes", scopes=("none",)),
}


def _project(
    tmp_path: Path,
    files: dict[str, str | None],
    tail: str = MAP,
    work_type: str | None = "mcp-server",
    founded: bool = True,
) -> Path:
    root = tmp_path / "tools-home"
    shutil.copytree(KIT_ROOT / "config" / "playbooks", root / "config" / "playbooks")
    toml = 'mode = "init"\n\n'
    if work_type:
        toml += f'[delivery]\nwork_type = "{work_type}"\n\n'
    toml += tail
    found = {"docs/architecture.md": "# Architecture\n"} if founded else {}
    every = {
        "agk.toml": toml,
        "src/server/app.py": "HOST = 'tools.example.com'\n",
        **found,
        **COMPLETE,
        **files,
    }
    for rel, text in every.items():
        if text is None:
            continue
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    return root


@pytest.fixture(autouse=True)
def _offline(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("AGK_BASE", "GITHUB_BASE_REF", "CI"):
        monkeypatch.delenv(name, raising=False)

    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("the step opened a network connection")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def _lines(root: Path, capsys: pytest.CaptureFixture[str], gate: str) -> list[str]:
    run_gates.main(["--root", str(root)])
    out = capsys.readouterr().out
    assert not any(word in out for word in SECRET_WORDS), out  # principle 8: never a value
    return [ln for ln in out.splitlines() if f" {gate}" in ln and not ln.startswith("ok gates (")]


def _fail(gate: str, rule: str, key: str | None) -> str:
    cls = f"{FOLDER}; key: {key}" if key else FOLDER
    return f"FAIL gates: {gate}: {rule} (path class: {cls})"


@pytest.mark.parametrize("gate", GATES)
def test_a_complete_two_tool_server_passes(gate: str, tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2382 answers 3, 4 and 11 (an invented two-tool server is green)."""
    assert _lines(_project(tmp_path, {}), capsys, gate) == [f"ok {gate}"]


@pytest.mark.parametrize("gate", GATES)
def test_no_tool_file_fails_both_gates(gate: str, tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2382 answers 3 and 6 (after the foundation a missing tool file fails)."""
    root = _project(tmp_path, dict.fromkeys(COMPLETE))
    assert _lines(root, capsys, gate) == [_fail(gate, tool_contracts.MISSING, None)]


@pytest.mark.parametrize("text", ["{not json", "[1, 2]", '"zz_lookup"', "\xff"])
def test_a_file_that_is_not_a_json_object_fails(text: str, tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2382 answers 3 and 10 (not JSON: fails as unparsed, never skipped)."""
    root = _project(tmp_path, {f"{FOLDER}lookup.json": text})
    assert _lines(root, capsys, CONTRACT_GATE) == [
        _fail(CONTRACT_GATE, tool_contracts.UNPARSED, None)
    ]
    assert _lines(root, capsys, SCOPES_GATE) == [
        _fail(SCOPES_GATE, tool_contracts.SCOPES, "x-scopes")
    ]


def test_a_non_json_file_in_the_folder_fails_as_unparsed(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2382 answer 10 (a file under `contracts/tools/` that is not JSON)."""
    root = _project(tmp_path, {f"{FOLDER}lookup.yaml": "name: zz_lookup\n"})
    assert _lines(root, capsys, CONTRACT_GATE) == [
        _fail(CONTRACT_GATE, tool_contracts.UNPARSED, None)
    ]


@pytest.mark.parametrize(
    ("key", "bad"),
    [
        ("name", None),
        ("name", ""),
        ("name", 7),
        ("description", None),
        ("description", " "),
        ("inputSchema", None),
        ("inputSchema", "object"),
        ("inputSchema", []),
    ],
)
def test_a_file_lacking_a_key_fails_naming_it(
    key: str, bad: object, tmp_path: Path, capsys
) -> None:
    """REQ-079: brief #2382 answer 3 (`name`, `description` and an object `inputSchema`)."""
    body = json.loads(tool())
    if bad is None:
        body.pop(key)
    else:
        body[key] = bad
    root = _project(tmp_path, {f"{FOLDER}lookup.json": json.dumps(body)})
    assert _lines(root, capsys, CONTRACT_GATE) == [
        _fail(CONTRACT_GATE, tool_contracts.KEYS, key)
    ]


def test_an_output_schema_is_optional(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2382 answer 3 (`outputSchema` optional)."""
    body = json.loads(tool())
    body["outputSchema"] = {"type": "object"}
    root = _project(tmp_path, {f"{FOLDER}lookup.json": json.dumps(body)})
    assert _lines(root, capsys, CONTRACT_GATE) == [f"ok {CONTRACT_GATE}"]


def test_two_files_with_one_name_fail(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2382 answer 10 (a client sees one tool, so the second fails on `name`)."""
    root = _project(tmp_path, {f"{FOLDER}notes.json": tool()})
    assert _lines(root, capsys, CONTRACT_GATE) == [
        _fail(CONTRACT_GATE, tool_contracts.DUPLICATE, "name")
    ]


@pytest.mark.parametrize(
    "tail",
    [
        "",
        '[testing]\nprofile = "balanced"\n',
        '[[testing.map]]\ncode = "src/**"\ntests = ["tests/server/**"]\n',
        '[[testing.map]]\ncode = "contracts/data/**"\ntests = ["tests/contract/**"]\n',
    ],
)
def test_a_file_no_map_entry_covers_fails(tail: str, tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2382 answer 3 (covered by a map entry's `code` with a non-empty `tests`)."""
    lines = _lines(_project(tmp_path, {}, tail=tail), capsys, CONTRACT_GATE)
    assert lines == [_fail(CONTRACT_GATE, tool_contracts.UNMAPPED, "testing.map")]


def test_a_malformed_testing_table_is_refused_naming_it(tmp_path: Path) -> None:
    """REQ-079: brief #2382 answer 8 (`impact.testing_table` refuses it, naming `testing`)."""
    root = _project(tmp_path, {}, tail='[testing]\nmap = "contracts/**"\n')
    with pytest.raises(tool_contracts.CheckError, match=r"\(setting: testing\.map\)$"):
        tool_contracts.check(root, {}, gate=CONTRACT_GATE)


@pytest.mark.parametrize(
    "scopes",
    [None, [], "zz-files:read", [""], [7], [["zz-files:read"]], ["none", "zz-files:read"]],
)
def test_a_missing_or_malformed_scope_list_fails(scopes: object, tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2382 answer 4 and Q-pf-c-2 (`none` alone; an omitted list fails)."""
    text = tool(**{"x-scopes": True}) if scopes is None else tool(scopes=scopes)
    root = _project(tmp_path, {f"{FOLDER}lookup.json": text})
    assert _lines(root, capsys, SCOPES_GATE) == [
        _fail(SCOPES_GATE, tool_contracts.SCOPES, "x-scopes")
    ]
    assert _lines(root, capsys, CONTRACT_GATE) == [f"ok {CONTRACT_GATE}"]


@pytest.mark.parametrize("scopes", [["*"], ["zz-files:*"], ["zz-files:read", "zz-*:write"]])
def test_a_wildcard_scope_fails(scopes: list[str], tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2382 answers 4 and 10 (`*` anywhere in an entry fails)."""
    root = _project(tmp_path, {f"{FOLDER}lookup.json": tool(scopes=scopes)})
    assert _lines(root, capsys, SCOPES_GATE) == [
        _fail(SCOPES_GATE, tool_contracts.WILDCARD, "x-scopes")
    ]


@pytest.mark.parametrize("gate", GATES)
def test_before_the_foundation_it_is_not_run(gate: str, tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2382 answer 6 (`no foundation yet`, as `injection-set`)."""
    root = _project(tmp_path, dict.fromkeys(COMPLETE), founded=False)
    assert _lines(root, capsys, gate) == [f"not run {gate}: no foundation yet"]


@pytest.mark.parametrize("work_type", ["web-app", "api-service", "data-pipeline", None])
def test_another_work_type_composes_no_such_step(
    work_type: str | None, tmp_path: Path, capsys
) -> None:
    """REQ-079: brief #2382 answer 8 (`[delivery] work_type`: not in its playbook, not run)."""
    root = _project(tmp_path, dict.fromkeys(COMPLETE), work_type=work_type)
    run_gates.main(["--root", str(root)])
    out = capsys.readouterr().out
    assert all(gate not in out for gate in GATES)


def test_counts_give_the_failures_per_file(tmp_path: Path) -> None:
    """REQ-079: brief #2382 answer 6 (`counts` for the adopt baseline, SPEC-0072 rule 7)."""
    bad = tool(scopes=["*"], description=True)
    root = _project(tmp_path, {f"{FOLDER}lookup.json": bad})
    assert tool_contracts.counts(root, {}, gate=CONTRACT_GATE) == {f"{FOLDER}lookup.json": 1}
    assert tool_contracts.counts(root, {}, gate=SCOPES_GATE) == {f"{FOLDER}lookup.json": 1}
    empty = _project(tmp_path / "empty", dict.fromkeys(COMPLETE))
    assert tool_contracts.counts(empty, {}, gate=SCOPES_GATE) == {FOLDER: 1}
    assert tool_contracts.counts(_project(tmp_path / "ok", {}), {}, gate=CONTRACT_GATE) == {}


def test_a_repeated_failure_is_one_line(tmp_path: Path) -> None:
    """REQ-079: brief #2382 answer 6 (a line names the class, so two files give one line)."""
    files = {
        f"{FOLDER}lookup.json": tool(scopes=["*"]),
        f"{FOLDER}notes.json": tool("zz_notes", ["*"]),
    }
    found = tool_contracts.check(_project(tmp_path, files), {}, gate=SCOPES_GATE)
    assert found == [(tool_contracts.WILDCARD, f"{FOLDER}; key: x-scopes")]
