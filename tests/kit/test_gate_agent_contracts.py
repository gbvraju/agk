"""Tests of the `agent-contracts` step of the multi-agent `role-handoff-contracts` gate (brief
#2383, ADR-0987; SPEC-0038 rule 10, SPEC-0072 rules 2, 3 and 7; REQ-079).

A role contract is one JSON file per role under `contracts/agents/roles/` (an object with `name`, an
object `inputSchema` and an object `outputSchema`); a handoff contract is one JSON file per handoff
under `contracts/agents/handoffs/` (`from` and `to`, each the `name` of a role file, and an object
`payloadSchema`). An invented two-role system with one handoff that a `[testing] map` entry covers
is green; no role file, two roles and no handoff, a file that does not parse, a file lacking a key,
a handoff naming no role, two roles with one name and a file no map entry covers each fail. A single
role needs no handoff, a role named by no handoff passes (Q-pf-d-3) and a handoff back to the same
role passes. Before the foundation it prints `not run`. Each failure names the gate id, the rule,
the path class and the key, never a role or file name; `counts` gives the failures per file.
Fixtures in `tmp_path` only: invented data (example.com), no network.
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
from gates import agent_contracts  # noqa: E402

GATE = "role-handoff-contracts"
ROLES = "contracts/agents/roles/"
HANDOFFS = "contracts/agents/handoffs/"
MAP = '[[testing.map]]\ncode = "contracts/agents/**"\ntests = ["tests/contract/agents/**"]\n'
SECRET_WORDS = (
    "zz_planner",
    "zz_writer",
    "planner.json",
    "writer.json",
    "plan-to-write",
    "agents.example.com",
)


def role(name: str = "zz_planner", **drop: bool) -> str:
    body: dict = {
        "name": name,
        "inputSchema": {"type": "object", "properties": {"zz_goal": {"type": "string"}}},
        "outputSchema": {"type": "object", "properties": {"zz_steps": {"type": "array"}}},
    }
    for key in drop:
        body.pop(key, None)
    return json.dumps(body)


def handoff(src: str = "zz_planner", dst: str = "zz_writer", **drop: bool) -> str:
    body: dict = {"from": src, "to": dst, "payloadSchema": {"type": "object"}}
    for key in drop:
        body.pop(key, None)
    return json.dumps(body)


COMPLETE = {
    f"{ROLES}planner.json": role(),
    f"{ROLES}writer.json": role("zz_writer"),
    f"{HANDOFFS}plan-to-write.json": handoff(),
}


def _project(
    tmp_path: Path,
    files: dict[str, str | None],
    tail: str = MAP,
    work_type: str | None = "multi-agent",
    founded: bool = True,
) -> Path:
    root = tmp_path / "agents-home"
    shutil.copytree(KIT_ROOT / "config" / "playbooks", root / "config" / "playbooks")
    toml = 'mode = "init"\n\n'
    if work_type:
        toml += f'[delivery]\nwork_type = "{work_type}"\n\n'
    toml += tail
    found = {"docs/architecture.md": "# Architecture\n"} if founded else {}
    every = {
        "agk.toml": toml,
        "src/agents/planner/run.py": "HOST = 'agents.example.com'\n",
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


def _lines(root: Path, capsys: pytest.CaptureFixture[str]) -> list[str]:
    run_gates.main(["--root", str(root)])
    out = capsys.readouterr().out
    assert not any(word in out for word in SECRET_WORDS), out  # principle 8: never a value
    return [ln for ln in out.splitlines() if f" {GATE}" in ln and not ln.startswith("ok gates (")]


def _fail(rule: str, folder: str, key: str | None = None) -> str:
    cls = f"{folder}; key: {key}" if key else folder
    return f"FAIL gates: {GATE}: {rule} (path class: {cls})"


def test_a_complete_two_role_system_passes(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2383 answers 3 and 11 (two roles and one handoff, mapped, are green)."""
    assert _lines(_project(tmp_path, {}), capsys) == [f"ok {GATE}"]


def test_no_role_file_fails(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2383 answers 3 and 6 (after the foundation a missing contract fails)."""
    root = _project(tmp_path, dict.fromkeys(COMPLETE))
    assert _lines(root, capsys) == [_fail(agent_contracts.NO_ROLE, ROLES)]


def test_two_roles_and_no_handoff_fail(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2383 answer 3 (two or more roles need a handoff file)."""
    root = _project(tmp_path, {f"{HANDOFFS}plan-to-write.json": None})
    assert _lines(root, capsys) == [_fail(agent_contracts.NO_HANDOFF, HANDOFFS)]


def test_a_single_role_needs_no_handoff(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2383 answer 10 (a single-role system: one role file passes)."""
    root = _project(tmp_path, {f"{ROLES}writer.json": None, f"{HANDOFFS}plan-to-write.json": None})
    assert _lines(root, capsys) == [f"ok {GATE}"]


@pytest.mark.parametrize("folder", [ROLES, HANDOFFS])
@pytest.mark.parametrize("text", ["{not json", "[1, 2]", '"zz_planner"', "\xff"])
def test_a_file_that_is_not_a_json_object_fails(
    folder: str, text: str, tmp_path: Path, capsys
) -> None:
    """REQ-079: brief #2383 answer 3 (a file that does not parse fails, never skipped)."""
    root = _project(tmp_path, {f"{folder}extra.json": text})
    assert _lines(root, capsys) == [_fail(agent_contracts.UNPARSED, folder)]


@pytest.mark.parametrize(
    ("key", "bad"),
    [
        ("name", None),
        ("name", ""),
        ("name", 7),
        ("inputSchema", None),
        ("inputSchema", "object"),
        ("outputSchema", None),
        ("outputSchema", []),
    ],
)
def test_a_role_lacking_a_key_fails_naming_it(
    key: str, bad: object, tmp_path: Path, capsys
) -> None:
    """REQ-079: brief #2383 answer 3 (`name`, an object `inputSchema`, an object `outputSchema`)."""
    body = json.loads(role("zz_writer"))
    if bad is None:
        body.pop(key)
    else:
        body[key] = bad
    root = _project(tmp_path, {f"{ROLES}writer.json": json.dumps(body)})
    lines = _lines(root, capsys)
    assert _fail(agent_contracts.KEYS, ROLES, key) in lines
    assert all(ln.startswith(f"FAIL gates: {GATE}: ") for ln in lines)


@pytest.mark.parametrize(
    ("key", "bad"),
    [("from", None), ("from", ""), ("to", None), ("to", 3), ("payloadSchema", None),
     ("payloadSchema", "object")],
)
def test_a_handoff_lacking_a_key_fails_naming_it(
    key: str, bad: object, tmp_path: Path, capsys
) -> None:
    """REQ-079: brief #2383 answer 3 (`from`, `to` and an object `payloadSchema`)."""
    body = json.loads(handoff())
    if bad is None:
        body.pop(key)
    else:
        body[key] = bad
    root = _project(tmp_path, {f"{HANDOFFS}plan-to-write.json": json.dumps(body)})
    assert _lines(root, capsys) == [_fail(agent_contracts.KEYS, HANDOFFS, key)]


@pytest.mark.parametrize("key", ["from", "to"])
def test_a_handoff_naming_no_role_fails(key: str, tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2383 answer 3 and Measured (a handoff to an undefined role fails)."""
    body = json.loads(handoff())
    body[key] = "zz_reviewer"
    root = _project(tmp_path, {f"{HANDOFFS}plan-to-write.json": json.dumps(body)})
    lines = _lines(root, capsys)
    assert lines == [_fail(agent_contracts.UNKNOWN, HANDOFFS, key)]
    assert "zz_reviewer" not in "".join(lines)


def test_a_handoff_back_to_the_same_role_passes(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2383 answer 10 (a loop is allowed; both names exist)."""
    root = _project(tmp_path, {f"{HANDOFFS}loop.json": handoff("zz_writer", "zz_writer")})
    assert _lines(root, capsys) == [f"ok {GATE}"]


def test_a_role_named_by_no_handoff_passes(tmp_path: Path, capsys) -> None:
    """REQ-079: Q-pf-d-3 (reach is read in the trace-based evaluation, not here)."""
    root = _project(tmp_path, {f"{ROLES}reviewer.json": role("zz_reviewer")})
    assert _lines(root, capsys) == [f"ok {GATE}"]


def test_two_roles_with_one_name_fail(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2383 answer 3 (two role files give one `name`)."""
    root = _project(tmp_path, {f"{ROLES}writer.json": role()})
    lines = _lines(root, capsys)
    assert _fail(agent_contracts.DUPLICATE, ROLES, "name") in lines


@pytest.mark.parametrize(
    "tail",
    [
        "",
        '[testing]\nprofile = "balanced"\n',
        '[[testing.map]]\ncode = "src/**"\ntests = ["tests/agents/**"]\n',
        '[[testing.map]]\ncode = "contracts/tools/**"\ntests = ["tests/contract/**"]\n',
    ],
)
def test_a_file_no_map_entry_covers_fails(tail: str, tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2383 answer 3 (covered by a map entry's `code` with a non-empty `tests`)."""
    lines = _lines(_project(tmp_path, {}, tail=tail), capsys)
    assert lines == [
        _fail(agent_contracts.UNMAPPED, ROLES, "testing.map"),
        _fail(agent_contracts.UNMAPPED, HANDOFFS, "testing.map"),
    ]


def test_a_malformed_testing_table_is_refused_naming_it(tmp_path: Path) -> None:
    """REQ-079: brief #2383 answer 8 (`impact.testing_table` refuses it, naming `testing`)."""
    root = _project(tmp_path, {}, tail='[testing]\nmap = "contracts/**"\n')
    with pytest.raises(agent_contracts.CheckError, match=r"\(setting: testing\.map\)$"):
        agent_contracts.check(root, {})


def test_before_the_foundation_it_is_not_run(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2383 answer 6 (`no foundation yet`)."""
    root = _project(tmp_path, dict.fromkeys(COMPLETE), founded=False)
    assert _lines(root, capsys) == [f"not run {GATE}: no foundation yet"]


@pytest.mark.parametrize("work_type", ["web-app", "mcp-server", "rag-app", None])
def test_another_work_type_composes_no_such_step(
    work_type: str | None, tmp_path: Path, capsys
) -> None:
    """REQ-079: brief #2383 answer 8 (`[delivery] work_type`: not in its playbook, not run)."""
    root = _project(tmp_path, dict.fromkeys(COMPLETE), work_type=work_type)
    run_gates.main(["--root", str(root)])
    assert GATE not in capsys.readouterr().out


def test_counts_give_the_failures_per_file(tmp_path: Path) -> None:
    """REQ-079: brief #2383 answer 6 (`counts` for the adopt baseline, SPEC-0072 rule 7)."""
    bad = handoff(dst="zz_reviewer", payloadSchema=True)
    root = _project(tmp_path, {f"{HANDOFFS}plan-to-write.json": bad})
    assert agent_contracts.counts(root, {}) == {f"{HANDOFFS}plan-to-write.json": 2}
    empty = _project(tmp_path / "empty", dict.fromkeys(COMPLETE))
    assert agent_contracts.counts(empty, {}) == {ROLES: 1}
    alone = _project(tmp_path / "alone", {f"{HANDOFFS}plan-to-write.json": None})
    assert agent_contracts.counts(alone, {}) == {HANDOFFS: 1}
    assert agent_contracts.counts(_project(tmp_path / "ok", {}), {}) == {}


def test_a_repeated_failure_is_one_line(tmp_path: Path) -> None:
    """REQ-079: brief #2383 answer 6 (a line names the class, so two files give one line)."""
    files = {
        f"{ROLES}planner.json": role(outputSchema=True),
        f"{ROLES}writer.json": role("zz_writer", outputSchema=True),
    }
    found = agent_contracts.check(_project(tmp_path, files), {})
    assert found == [(agent_contracts.KEYS, f"{ROLES}; key: outputSchema")]
