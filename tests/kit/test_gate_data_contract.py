"""Tests of the `data-contract` step of the data-pipeline `data-contract` and
`reconciliation-declared` gates (brief #2381, ADR-0985; SPEC-0038 rule 10, SPEC-0072 rules 2, 3
and 7; REQ-079).

A data contract is one JSON Schema file per table or stream, sources under
`contracts/data/source/`, targets under `contracts/data/target/`. A data-pipeline sample with a
foundation and a complete source and target that a `[testing] map` entry covers is green; no file
on a side, a file that does not parse or has no fields, a field with no `type` and a file no map
entry covers each fail `data-contract`; a file whose `x-reconciliation` list lacks `row-count` or
`checksum` fails `reconciliation-declared`. Before the foundation both print `not run`. Each failure
names the gate id, the rule, the path class and the key, never a field, table or file name; `counts`
gives the failures per file. Fixtures in `tmp_path` only: invented data (example.com), no network.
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
from gates import data_contract  # noqa: E402

GATES = ("data-contract", "reconciliation-declared")
SOURCE = "contracts/data/source/"
TARGET = "contracts/data/target/"
MAP = '[[testing.map]]\ncode = "contracts/data/**"\ntests = ["tests/contract/data/**"]\n'
SECRET_WORDS = ("orders", "zz_amount", "zz_shopper", "shop.example.com")


def contract(fields: dict | None = None, reconcile: list | None = None) -> str:
    body: dict = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://shop.example.com/contracts/orders.json",
        "type": "object",
        "properties": (
            {"zz_amount": {"type": "number"}, "zz_shopper": {"type": ["string", "null"]}}
            if fields is None
            else fields
        ),
    }
    body["x-reconciliation"] = ["row-count", "checksum"] if reconcile is None else reconcile
    return json.dumps(body)


COMPLETE = {f"{SOURCE}orders.json": contract(), f"{TARGET}orders.json": contract()}


def _project(
    tmp_path: Path,
    files: dict[str, str | None],
    tail: str = MAP,
    work_type: str | None = "data-pipeline",
    founded: bool = True,
) -> Path:
    root = tmp_path / "pipeline-home"
    shutil.copytree(KIT_ROOT / "config" / "playbooks", root / "config" / "playbooks")
    toml = 'mode = "init"\n\n'
    if work_type:
        toml += f'[delivery]\nwork_type = "{work_type}"\n\n'
    toml += tail
    found = {"docs/architecture.md": "# Architecture\n"} if founded else {}
    every = {
        "agk.toml": toml,
        "pipeline/jobs/nightly.py": "HOST = 'warehouse.example.com'\n",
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


def _fail(gate: str, rule: str, cls: str) -> str:
    return f"FAIL gates: {gate}: {rule} (path class: {cls})"


@pytest.mark.parametrize("gate", GATES)
def test_a_complete_source_and_target_pass(gate: str, tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2381 answers 2 to 4 and 10 (an invented two-table pipeline is green)."""
    files = {f"{SOURCE}shoppers.json": contract(), f"{TARGET}shoppers.json": contract()}
    assert _lines(_project(tmp_path, files), capsys, gate) == [f"ok {gate}"]


@pytest.mark.parametrize("gate", GATES)
@pytest.mark.parametrize("side", [SOURCE, TARGET])
def test_a_side_with_no_contract_file_fails_both_gates(
    gate: str, side: str, tmp_path: Path, capsys
) -> None:
    """REQ-079: brief #2381 answers 2 and 5 (after the foundation a missing contract fails)."""
    root = _project(tmp_path, {f"{side}orders.json": None})
    assert _lines(root, capsys, gate) == [_fail(gate, data_contract.MISSING, side)]


def test_a_yaml_or_misplaced_contract_is_not_read(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2381 answer 9 (JSON only, ADR-0677; a file outside both sides is not read)."""
    files = {
        f"{SOURCE}orders.json": None,
        f"{SOURCE}orders.yaml": "type: object\n",
        "contracts/data/orders.json": contract(),
    }
    assert _lines(_project(tmp_path, files), capsys, "data-contract") == [
        _fail("data-contract", data_contract.MISSING, SOURCE)
    ]


@pytest.mark.parametrize(
    "text",
    [
        "{not json",
        "[1, 2]",
        json.dumps({"type": "object"}),
        contract(fields={}),
        json.dumps({"properties": ["zz_amount"]}),
    ],
)
def test_a_file_that_is_not_an_object_with_fields_fails(text: str, tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2381 answers 2 and 9 (an unparsed file, no or empty `properties`)."""
    root = _project(tmp_path, {f"{TARGET}orders.json": text})
    assert _lines(root, capsys, "data-contract") == [
        _fail("data-contract", data_contract.PROPERTIES, f"{TARGET}; key: properties")
    ]


@pytest.mark.parametrize(
    "field", [{}, {"type": ""}, {"type": []}, {"description": "zz_amount"}, "number"]
)
def test_a_field_with_no_type_fails(field: object, tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2381 answer 2 (a property with no `type`)."""
    text = contract(fields={"zz_amount": {"type": "number"}, "zz_shopper": field})
    root = _project(tmp_path, {f"{SOURCE}orders.json": text})
    assert _lines(root, capsys, "data-contract") == [
        _fail("data-contract", data_contract.TYPE, f"{SOURCE}; key: type")
    ]


@pytest.mark.parametrize(
    "tail",
    [
        "",
        '[testing]\nprofile = "balanced"\n',
        '[[testing.map]]\ncode = "pipeline/**"\ntests = ["tests/pipeline/**"]\n',
        '[[testing.map]]\ncode = "contracts/data/target/**"\ntests = ["tests/contract/**"]\n',
    ],
)
def test_a_file_no_map_entry_covers_fails(tail: str, tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2381 answer 2 (covered by a map entry's `code` with a non-empty `tests`)."""
    lines = _lines(_project(tmp_path, {}, tail=tail), capsys, "data-contract")
    unmapped = [_fail("data-contract", data_contract.UNMAPPED, f"{SOURCE}; key: testing.map")]
    if "target/**" not in tail:
        unmapped.append(
            _fail("data-contract", data_contract.UNMAPPED, f"{TARGET}; key: testing.map")
        )
    assert lines == unmapped


def test_a_broad_map_entry_covers_the_contract(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2381 answer 9 (`contracts/**` covers it as any glob does)."""
    tail = '[[testing.map]]\ncode = "contracts/**"\ntests = ["tests/contract/**"]\n'
    assert _lines(_project(tmp_path, {}, tail=tail), capsys, "data-contract") == [
        "ok data-contract"
    ]


def test_a_malformed_testing_table_is_refused_naming_it(tmp_path: Path) -> None:
    """REQ-079: brief #2381 answer 7 (`impact.testing_table` refuses it, naming `testing`)."""
    root = _project(tmp_path, {}, tail='[testing]\nmap = "contracts/**"\n')
    with pytest.raises(data_contract.CheckError, match=r"\(setting: testing\.map\)$"):
        data_contract.check(root, {}, gate="data-contract")


@pytest.mark.parametrize(
    "reconcile", [[], ["row-count"], ["checksum"], "row-count checksum", [["row-count"]]]
)
def test_a_contract_without_both_reconciliations_fails(
    reconcile: object, tmp_path: Path, capsys
) -> None:
    """REQ-079: brief #2381 answer 3 and Q-pf-b-1 (every contract file of both sides)."""
    text = contract(reconcile=reconcile)  # type: ignore[arg-type]
    root = _project(tmp_path, {f"{TARGET}orders.json": text})
    assert _lines(root, capsys, "reconciliation-declared") == [
        _fail("reconciliation-declared", data_contract.RECONCILE, f"{TARGET}; key: x-reconciliation")
    ]
    assert _lines(root, capsys, "data-contract") == ["ok data-contract"]


def test_a_ref_is_not_resolved(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2381 answer 9 (the referring file's own `properties` are read)."""
    fields = {"zz_amount": {"$ref": "money.json"}}
    root = _project(tmp_path, {f"{SOURCE}orders.json": contract(fields=fields)})
    assert _lines(root, capsys, "data-contract") == [
        _fail("data-contract", data_contract.TYPE, f"{SOURCE}; key: type")
    ]


@pytest.mark.parametrize("gate", GATES)
def test_before_the_foundation_it_is_not_run(gate: str, tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2381 answer 5 (`no foundation yet`, as `injection-set`)."""
    root = _project(tmp_path, {f"{SOURCE}orders.json": None}, founded=False)
    assert _lines(root, capsys, gate) == [f"not run {gate}: no foundation yet"]


@pytest.mark.parametrize("work_type", ["web-app", "api-service", "cloud-migration", None])
def test_another_work_type_composes_no_such_step(
    work_type: str | None, tmp_path: Path, capsys
) -> None:
    """REQ-079: brief #2381 answer 7 (`[delivery] work_type`: not in its playbook, not run)."""
    root = _project(tmp_path, {f"{SOURCE}orders.json": None}, work_type=work_type)
    run_gates.main(["--root", str(root)])
    out = capsys.readouterr().out
    assert all(gate not in out for gate in GATES)


def test_counts_give_the_failures_per_file(tmp_path: Path) -> None:
    """REQ-079: brief #2381 answer 5 (`counts` for the adopt baseline, SPEC-0072 rule 7)."""
    bad = contract(fields={"zz_amount": {}}, reconcile=[])
    files = {
        f"{SOURCE}orders.json": bad,
        f"{SOURCE}shoppers.json": contract(),
        f"{TARGET}orders.json": None,
    }
    root = _project(tmp_path, files)
    assert data_contract.counts(root, {}, gate="data-contract") == {
        f"{SOURCE}orders.json": 1,
        TARGET: 1,
    }
    assert data_contract.counts(root, {}, gate="reconciliation-declared") == {
        f"{SOURCE}orders.json": 1,
        TARGET: 1,
    }
    assert data_contract.counts(_project(tmp_path / "ok", {}), {}, gate="data-contract") == {}


def test_a_repeated_failure_is_one_line(tmp_path: Path) -> None:
    """REQ-079: brief #2381 answer 5 (a line names the class, so two files give one line)."""
    bad = contract(fields={"zz_amount": {}})
    files = {f"{SOURCE}orders.json": bad, f"{SOURCE}shoppers.json": bad}
    found = data_contract.check(_project(tmp_path, files), {}, gate="data-contract")
    assert found == [(data_contract.TYPE, f"{SOURCE}; key: type")]
