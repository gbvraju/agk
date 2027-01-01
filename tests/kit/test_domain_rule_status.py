"""Tests of a business rule's status (SPEC-0074 rules 7 and 9; REQ-081 AC4; brief #2696, ADR-1095).

`domain_model.py rule` writes `inferred` for every source, with or without `--inferred`; only
`confirm`, run after the person's recorded yes, writes `confirmed`. The class stays closed: a new
command joins `SAMPLES` or the test fails, and no function but `cmd_confirm` holds the word outside
the list that the reader checks. Fixtures in `tmp_path` only: invented data, no network.
"""

from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
AGK = KIT_ROOT / "scripts" / "agk"
sys.path.insert(0, str(AGK))

import domain_model  # noqa: E402

PACK = """format = 1
domain = "zz-shop"
title = "An invented shop for the tests"
as_of = "2026-11-25"

[[terms]]
term = "basket"
meaning = "The items a buyer holds before paying"
synonyms = ["cart"]

[[regulations]]
id = "zz-rule"
title = "An invented consumer rule"
jurisdiction = "global"
source = "https://example.com/zz-rule"
as_of = "2026-11-25"
critical = true
"""
PLANNING = {
    "github": "",
    "local": 'execution = "local"\n',
    "personal": '[personal]\nforge = "files"\n',
}
# One working call of every command but `confirm`: a new command needs its own line here.
SAMPLES = {
    "init": ["--area", "orders"],
    "rule": ["--area", "orders", "--text", "a guest may book", "--source", "interview"]
    + ["--where", "notes", "--owner", "ops"],
    "classify": ["--item", "buyer e-mail", "--class", "personal"],
    "entity": ["--name", "Order", "--meaning", "What a buyer pays for."],
    "regulation": ["--id", "zz-shop.zz-rule", "--scope", "in", "--reason", "buyers are consumers"],
}


def project(root: Path, settings: str = "") -> Path:
    (root / "config" / "domains").mkdir(parents=True)
    (root / "config" / "domains" / "zz-shop.toml").write_text(PACK, encoding="utf-8")
    text = f'mode = "init"\n{settings}[domain]\npacks = ["zz-shop"]\n'
    (root / "agk.toml").write_text(text, encoding="utf-8")
    return root


def run(root: Path, *args: str) -> int:
    return domain_model.main(["--root", str(root), *args])


def write_rule(root: Path, source: str, *more: str) -> int:
    args = ["--text", "a guest may book", "--source", source, "--where", "notes", "--owner", "ops"]
    return run(root, "rule", "--area", "orders", *args, *more)


def rules_text(root: Path) -> str:
    return (root / "docs" / "domain" / "rules-orders.md").read_text(encoding="utf-8")


def statuses(root: Path) -> list[str]:
    return [r.status for r in domain_model.rules(root)]


@pytest.mark.parametrize("more", [(), ("--inferred",)], ids=["bare", "with-inferred"])
@pytest.mark.parametrize("source", domain_model.SOURCES)
def test_req081_a_rule_of_any_source_is_born_inferred(tmp_path, source, more):
    """REQ-081 AC4: answers 1 and 4 (`--inferred` is accepted and changes nothing; the source
    stays named)."""
    project(tmp_path)
    assert write_rule(tmp_path, source, *more) == 0
    line = f"- BR-1: a guest may book; source: {source}, notes; owner: ops; inferred\n"
    assert rules_text(tmp_path).endswith(line)
    assert domain_model.findings(tmp_path) == []


@pytest.mark.parametrize("settings", PLANNING.values(), ids=list(PLANNING))
def test_req081_only_confirm_makes_a_rule_confirmed_in_every_planning(tmp_path, settings):
    """REQ-081 AC4: answers 2, 4 and 6 (only the status word changes; a second `confirm` is
    refused)."""
    project(tmp_path, settings)
    assert write_rule(tmp_path, "customer material") == 0
    before = rules_text(tmp_path)
    assert statuses(tmp_path) == ["inferred"]
    assert run(tmp_path, "confirm", "--id", "BR-1") == 0
    after = rules_text(tmp_path)
    assert after == before.removesuffix("inferred\n") + "confirmed\n"
    assert run(tmp_path, "confirm", "--id", "BR-1") == 1
    assert rules_text(tmp_path) == after


def test_req081_a_rule_already_written_keeps_its_line(tmp_path):
    """REQ-081 AC4: answer 3 (no rewrite of a project's file; the check accepts it as before)."""
    project(tmp_path)
    old = "- BR-1: a refund is free; source: interview, notes; owner: ops; confirmed\n"
    path = tmp_path / "docs" / "domain" / "rules-orders.md"
    path.parent.mkdir(parents=True)
    path.write_text(f"# Rules: orders\n\n{old}", encoding="utf-8")
    assert write_rule(tmp_path, "interview") == 0
    assert old in rules_text(tmp_path)
    assert statuses(tmp_path) == ["confirmed", "inferred"]
    assert domain_model.findings(tmp_path) == []


def commands() -> set[str]:
    found = [a for a in domain_model.parser()._actions if isinstance(a, argparse._SubParsersAction)]
    return set(found[0].choices)


def test_req081_no_command_but_confirm_writes_a_confirmed_rule(tmp_path):
    """REQ-081 AC4: answer 8 (every command of the parser runs; none leaves a confirmed rule)."""
    assert set(SAMPLES) == commands() - {"confirm"}, "give the new command a line in SAMPLES"
    project(tmp_path)
    for name, args in SAMPLES.items():
        assert run(tmp_path, name, *args) == 0, name
        assert "confirmed" not in statuses(tmp_path), name
    assert statuses(tmp_path) == ["inferred"]


def holders(source: str) -> set[str]:
    """The top-level functions and names whose code holds the word or reads the status list, their
    docstrings aside."""
    found = set()
    for node in ast.parse(source).body:
        if isinstance(node, ast.Expr):
            continue  # the module's own text
        docs = {
            id(d.body[0].value)
            for d in ast.walk(node)
            if isinstance(d, ast.FunctionDef | ast.ClassDef) and isinstance(d.body[0], ast.Expr)
        }
        for part in ast.walk(node):
            word = (
                isinstance(part, ast.Constant)
                and isinstance(part.value, str)
                and "confirmed" in part.value
                and id(part) not in docs
            )
            listed = isinstance(part, ast.Name) and part.id == "STATUSES"
            if word or listed:
                found.add(getattr(node, "name", None) or ast.unparse(node).split(" = ")[0])
    return found


def test_req081_no_code_but_confirm_holds_the_word_it_could_write():
    """REQ-081 AC4: answer 8 (the status list and its reader `parse_rule` only check a line)."""
    source = (AGK / "domain_model.py").read_text(encoding="utf-8")
    assert holders(source) == {"STATUSES", "parse_rule", "cmd_confirm"}
    planted = source + '\n\ndef cmd_new():\n    """confirmed"""\n    return "; confirmed"\n'
    assert "cmd_new" in holders(planted)
    assert "cmd_new" not in holders(planted.replace('"; confirmed"', '"; inferred"'))
