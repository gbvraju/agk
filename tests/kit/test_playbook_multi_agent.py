"""Tests of the shipped multi-agent playbook (SPEC-0038 rules 1, 10 and 12 build (l)).

REQ-045 AC6. `config/playbooks/multi-agent.toml` passes the playbook check, and
`check_playbooks.py` passes with twelve playbooks. It holds exactly the multi-agent gates of rule
10: role and handoff contracts, `check` (a contract file for each role and handoff, with tests
mapped); trace-based evaluation, `judgement`; and cost and latency budgets, `check` that they are
declared as numbers and `judgement` that a recorded run meets them. Role and handoff contracts run
the `agent-contracts` step and the declared budgets the `ai-feature` step, on three phases and four
mapped layers (brief #2383, ADR-0987). Every speed claim is `expected`, and the file names no
vendor, product or tool (brief #780 answer 1). It is shipped verbatim. Reads committed files only: no network.
"""

from __future__ import annotations

import json
import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import tomllib
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parents[2]
REL = "config/playbooks/multi-agent.toml"
PLAYBOOK = KIT_ROOT / REL
SCRIPTS = KIT_ROOT / "scripts" / "agk"
# brief #2383 (ADR-0987): the two checks restated as judgements (ADR-0666) run as checks again
CHECKS = {"role-handoff-contracts", "cost-latency-budgets"}
STEPS = {"role-handoff-contracts": "agent-contracts", "cost-latency-budgets": "ai-feature"}
JUDGEMENTS = {"trace-based-evaluation", "cost-latency-budgets-met"}
LAYERS = {  # Q-pf-d-2: the layer paths
    "contracts": "contracts/agents/**",
    "orchestration": "src/orchestration/**",
    "agents": "src/agents/**",
    "tools": "src/tools/**",
}


def data() -> dict:
    return tomllib.loads(PLAYBOOK.read_text(encoding="utf-8"))


def gates() -> dict[str, dict]:
    # SPEC-0072 rule 2 (ADR-0665): the no-screen `accessibility` gate is not one of this spec
    return {g["id"]: g for g in data()["gates"] if g["id"] != "accessibility"}


def test_the_playbook_passes_the_check() -> None:
    sys.path.insert(0, str(SCRIPTS))
    import playbook_format

    assert playbook_format.problems(PLAYBOOK, KIT_ROOT) == []
    assert data()["work_type"] == "multi-agent" == PLAYBOOK.stem
    assert data()["format"] == playbook_format.FORMAT


def test_check_playbooks_passes_with_twelve_playbooks() -> None:
    out = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, "-I", str(SCRIPTS / "check_playbooks.py"), "--root", str(KIT_ROOT)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert out.returncode == 0, out.stdout
    gates = "not run tests-first: no work type\nok secrets\nok environment-settings\n"
    gates += "ok gates (3 check gates; not run: tests-first)\n"  # briefs #1593 and #1590
    assert out.stdout == "ok playbooks (12 playbooks)\n" + gates


def test_exactly_the_multi_agent_gates_of_rule_10() -> None:
    by_id = gates()
    assert set(by_id) == CHECKS | JUDGEMENTS
    assert {gid for gid, g in by_id.items() if g["kind"] == "check"} == CHECKS
    assert {gid for gid, g in by_id.items() if g["kind"] == "judgement"} == JUDGEMENTS
    contracts = by_id["role-handoff-contracts"]["text"].lower()
    for word in ("role and handoff contracts", "contract file", "each role", "handoff", "mapped"):
        assert word in contracts, word
    assert "trace-based evaluation" in by_id["trace-based-evaluation"]["text"].lower()
    budgets = by_id["cost-latency-budgets"]["text"].lower()
    for word in ("cost", "latency", "budgets", "declared as numbers"):
        assert word in budgets, word
    met = by_id["cost-latency-budgets-met"]["text"].lower()
    for word in ("recorded run", "meets", "cost", "latency"):
        assert word in met, word


def test_every_check_gate_names_its_step_and_no_judgement_gate_does() -> None:
    by_id = gates()
    assert {gid: by_id[gid]["step"] for gid in CHECKS} == STEPS
    assert all("step" not in by_id[gid] for gid in JUDGEMENTS)


def test_no_check_gate_carries_a_reason() -> None:
    """REQ-079: brief #2383 answer 5 (the stronger kind, its `reason` removed)."""
    assert all("reason" not in gates()[gid] for gid in CHECKS)


def test_the_phases_follow_contract_agent_orchestration() -> None:
    """REQ-079: brief #2383 answer 1 (three phases, no lane)."""
    playbook = data()
    phases = [(p["name"], p["order"], p["after"]) for p in playbook["phases"]]
    assert phases == [
        ("contract", 1, []),
        ("agent", 2, ["contract"]),
        ("orchestration", 3, ["agent"]),
    ]
    assert playbook["split"] == {
        "brief_order": ["foundation", "contract", "agent", "orchestration"],
        "depends_on": [["agent", "contract"], ["orchestration", "agent"]],
    }
    assert playbook["lanes"] == []


def test_the_layers_are_mapped_with_their_directions() -> None:
    """REQ-079: brief #2383 answer 2 (four layers; orchestration to agents, agents to tools)."""
    arch = data()["architecture"]
    assert [(layer["name"], layer["paths"]) for layer in arch["layers"]] == [
        (name, [path]) for name, path in LAYERS.items()
    ]
    assert [(a["from"], a["to"]) for a in arch["allow"]] == [
        ("orchestration", "agents"),
        ("agents", "tools"),
    ]
    mapped = {m["code"]: m["tests"] for m in data()["testing"]["map"]}
    assert mapped == {
        "contracts/agents/**": "tests/contract/agents/**",
        **{path: f"tests/{name}/**" for name, path in LAYERS.items() if name != "contracts"},
    }


def test_no_gate_is_owner_only() -> None:
    # rule 10 marks no multi-agent gate as the owner's action
    assert all(g["owner_only"] is False for g in gates().values())


def test_no_governance_step_is_added_for_the_check_gates() -> None:
    # the runner loads each step by name, no workflow change (brief #2383 answer 9)
    mk = (KIT_ROOT / "agk.mk").read_text(encoding="utf-8")
    for gid in CHECKS:
        assert gid not in mk, gid
    workflows = KIT_ROOT / ".github" / "workflows"
    for wf in sorted(workflows.glob("*.yml")) if workflows.is_dir() else []:
        text = wf.read_text(encoding="utf-8")
        assert all(gid not in text for gid in CHECKS), wf.name


def test_nothing_beyond_the_brief_is_invented() -> None:
    # no heavy step or batching is invented; the contracts run in full (brief #2383 answer 2)
    playbook = data()
    assert playbook["heavy_steps"] == []
    assert playbook["milestones"]["shape"] == "per-brief"
    testing = playbook["testing"]
    assert testing["profile"] == "balanced"
    assert testing["always_full"] == ["contracts/agents/**"]


def test_the_evidence_names_the_gates_records() -> None:
    evidence = data()["evidence"]
    assert len(evidence) == 4
    assert any("contract file" in item and "test glob" in item for item in evidence)
    assert any("trace" in item for item in evidence)
    assert any("declared" in item and "budgets" in item for item in evidence)
    assert any("recorded run" in item and "budgets" in item for item in evidence)


def test_every_claim_is_expected() -> None:
    claims = data()["claims"]
    assert claims
    assert all(c["basis"] == "expected" and "record" not in c for c in claims)


def test_the_playbook_names_no_vendor_product_or_tool() -> None:
    text = PLAYBOOK.read_text(encoding="utf-8")
    assert "://" not in text and "www." not in text
    assert all(host.endswith("example.com") for host in re.findall(r"@([\w.-]+)", text))
    assert not re.search(r"\b\d+\.\d+(\.\d+)?\b", text)
    lowered = text.lower()
    for word in ("anthropic", "claude", "openai", "gpt", "gemini", "google", "microsoft",
                 "github", "copilot", "cursor", "slack", "python", "typescript", "node",
                 "langchain", "langgraph", "autogen", "crewai", "opentelemetry", "sdk", "secret"):
        assert not re.search(rf"\b{re.escape(word)}s?\b", lowered), word
    assert "reviewed" not in data(), "rule 2 allows no key outside the format (Q-651-1)"


def test_the_playbook_is_shipped_verbatim() -> None:
    manifest = json.loads((KIT_ROOT / "kit" / "manifest.json").read_text(encoding="utf-8"))
    assert REL in manifest["verbatim"]
    assert manifest["verbatim"] == sorted(manifest["verbatim"])
