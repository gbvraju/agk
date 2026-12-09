"""Tests of the rag-app and voice-agent AI gates read through the one `ai-feature` step (brief
#2363, ADR-0978; SPEC-0038 rule 10; SPEC-0048 rule 23; SPEC-0072 rules 3 and 7; REQ-079).

rag-app's `evaluation-set`, `quality-bars` and `version-pinning`, and voice-agent's `latency-budget`
and `asr-tts-evaluation-set`, are `kind = "check"` gates whose step is `ai-feature`; the step's
table selects, by gate id, the lines of `docs/ai/features.md` each gate needs. A missing bar, pin,
budget or set item fails naming the key, never a value; a complete record passes; the `-met`
gates and rag-app's `privacy-review` stay judgements. Fixtures in `tmp_path` only: invented data
(example.com), no network.
"""

from __future__ import annotations

import shutil
import socket
import sys
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))

import check_playbooks  # noqa: E402
import run_gates  # noqa: E402
from gates import ai_feature  # noqa: E402

RECORD = "docs/ai/features.md"
WHERE = "path class: docs/ai/features.md; key: {}"
RAG_GATES = ("evaluation-set", "quality-bars", "version-pinning")
VOICE_GATES = ("latency-budget", "asr-tts-evaluation-set")
RAG_SET = "evals/answers.md"
VOICE_SET = "evals/speech.md"
RAG = (
    "## retrieval\n\nModel: invented-embedder 3.1.0\nPrompt: none\n"
    f"Evaluation set: {RAG_SET}\nQuality bar: retrieval recall-at-5 >= 0.8\n\n"
    "## answers\n\nModel: invented-large-lm 2026-05-01\nPrompt: prompts/answer.md 1.0.2\n"
    f"Evaluation set: {RAG_SET}\nQuality bar: answer faithfulness >= 0.9\n"
)
VOICE = (
    "## voice-reply\n\nModel: invented-speech 4.0.1\nLatency p95 ms: 700\n"
    f"Evaluation set: {VOICE_SET}\n"
)
SETS = {
    RAG_SET: "version: 1.0.0\n\n- question about help.example.com\n",
    VOICE_SET: "version: 2.0.0\n\n- kind: speech-recognition\n- kind: speech-output\n",
}


def _project(tmp_path: Path, work_type: str, record: str | None, files: dict | None = None) -> Path:
    root = tmp_path / "product"
    shutil.copytree(KIT_ROOT / "config" / "playbooks", root / "config" / "playbooks")
    found = {
        "agk.toml": f'mode = "init"\n\n[delivery]\nwork_type = "{work_type}"\n',
        "docs/architecture.md": "# Architecture\n",
        **SETS,
        **(files or {}),
    }
    if record is not None:
        found[RECORD] = "# AI features\n\n" + record
    for rel, text in found.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    return root


@pytest.fixture(autouse=True)
def _offline(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("AGK_BASE", "GITHUB_BASE_REF", "CI"):
        monkeypatch.delenv(name, raising=False)

    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("no network in a check")

    monkeypatch.setattr(socket, "create_connection", refuse)


def _lines(root: Path, capsys, ids: tuple[str, ...]) -> list[str]:
    run_gates.main(["--root", str(root)])
    out = capsys.readouterr().out.splitlines()
    return [ln for ln in out if any(f" {g}" in f" {ln}" for g in ids) and "gates (" not in ln]


def _fail(gate: str, rule: str, key: str) -> str:
    return f"FAIL gates: {gate}: {rule} ({WHERE.format(key)})"


def _gates(name: str) -> dict[str, dict]:
    path = KIT_ROOT / "config" / "playbooks" / f"{name}.toml"
    return {g["id"]: g for g in check_playbooks.composed(path, KIT_ROOT)[0]}


def test_the_five_gates_are_checks_of_the_one_step() -> None:
    """REQ-079: brief #2363 answers 1 and 6 (same reader; the class stays closed)."""
    for name, ids, kept in (
        ("rag-app", RAG_GATES, ("quality-bars-met", "privacy-review")),
        ("voice-agent", VOICE_GATES, ("latency-budget-met",)),
    ):
        gates = _gates(name)
        assert {g: (gates[g]["kind"], gates[g].get("step")) for g in ids} == {
            g: ("check", "ai-feature") for g in ids
        }
        assert all("reason" not in gates[g] for g in ids)
        assert all(gates[g]["kind"] == "judgement" and "step" not in gates[g] for g in kept)
        assert set(ids) <= set(ai_feature.GATES)


@pytest.mark.parametrize(
    ("work_type", "record", "ids"),
    [("rag-app", RAG, RAG_GATES), ("voice-agent", VOICE, VOICE_GATES)],
)
def test_a_complete_record_passes(work_type: str, record: str, ids, tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2363 answers 2 and 7 (a complete record passes)."""
    root = _project(tmp_path, work_type, record)
    assert _lines(root, capsys, ids) == [f"ok {g}" for g in ids]


@pytest.mark.parametrize(
    ("gate", "old", "new", "rule", "key"),
    [
        (
            "quality-bars",
            "Quality bar: answer faithfulness >= 0.9",
            "Quality bar: faithfulness >= 0.9",
            "BAR_FOR",
            "Quality bar answer",
        ),
        ("quality-bars", "recall-at-5 >= 0.8", "recall-at-5 >= high", "NUMBER", "Quality bar"),
        (
            "version-pinning",
            "invented-embedder 3.1.0",
            "invented-embedder latest",
            "VERSION",
            "Model",
        ),
        ("version-pinning", "Prompt: prompts/answer.md 1.0.2\n", "", "GATE_LINE", "Prompt"),
        (
            "evaluation-set",
            f"Evaluation set: {RAG_SET}\nQuality bar: ret",
            "Quality bar: ret",
            "GATE_LINE",
            "Evaluation set",
        ),
    ],
)
def test_a_missing_bar_pin_or_set_fails_a_rag_app_project(
    gate: str, old: str, new: str, rule: str, key: str, tmp_path: Path, capsys
) -> None:
    """REQ-079: brief #2363 answers 2 and 7 (rag-app fails through the step, naming the key)."""
    assert old in RAG
    root = _project(tmp_path, "rag-app", RAG.replace(old, new, 1))
    lines = _lines(root, capsys, (gate,))
    assert lines == [_fail(gate, getattr(ai_feature, rule), key)]
    assert "0.8" not in lines[0] and "latest" not in lines[0]


def test_an_evaluation_set_with_no_version_line_fails(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2363 answer 2 (the set's file has a version line)."""
    root = _project(tmp_path, "rag-app", RAG, {RAG_SET: "- an invented question\n"})
    assert _lines(root, capsys, ("evaluation-set",)) == [
        _fail("evaluation-set", ai_feature.SET_VERSION, "Evaluation set")
    ]


@pytest.mark.parametrize(
    ("gate", "old", "new", "rule", "key"),
    [
        ("latency-budget", "Latency p95 ms: 700\n", "", "GATE_LINE", "Latency p95 ms"),
        (
            "latency-budget",
            "Latency p95 ms: 700",
            "Latency p95 ms: fast",
            "NUMBER",
            "Latency p95 ms",
        ),
        (
            "asr-tts-evaluation-set",
            f"Evaluation set: {VOICE_SET}\n",
            "",
            "GATE_LINE",
            "Evaluation set",
        ),
    ],
)
def test_a_missing_budget_or_set_fails_a_voice_agent_project(
    gate: str, old: str, new: str, rule: str, key: str, tmp_path: Path, capsys
) -> None:
    """REQ-079: brief #2363 answers 2 and 7 (voice-agent fails through the step)."""
    root = _project(tmp_path, "voice-agent", VOICE.replace(old, new))
    lines = _lines(root, capsys, (gate,))
    assert _fail(gate, getattr(ai_feature, rule), key) in lines
    assert all(ln.startswith(f"FAIL gates: {gate}: ") for ln in lines)


@pytest.mark.parametrize("kind", ["speech-recognition", "speech-output"])
def test_a_speech_set_lacking_one_kind_of_item_fails(kind: str, tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2363 answer 2 (speech recognition and speech output items)."""
    text = SETS[VOICE_SET].replace(f"- kind: {kind}\n", "")
    root = _project(tmp_path, "voice-agent", VOICE, {VOICE_SET: text})
    assert _lines(root, capsys, ("asr-tts-evaluation-set",)) == [
        _fail("asr-tts-evaluation-set", ai_feature.SET_ITEMS, f"Evaluation set {kind}")
    ]


@pytest.mark.parametrize(
    ("work_type", "ids"), [("rag-app", RAG_GATES), ("voice-agent", VOICE_GATES)]
)
def test_no_record_fails_and_no_foundation_is_not_run(
    work_type: str, ids, tmp_path: Path, capsys
) -> None:
    """REQ-079: brief #2363 answer 5 (an existing project with no record)."""
    root = _project(tmp_path, work_type, None)
    assert _lines(root, capsys, ids) == [
        f"FAIL gates: {g}: {ai_feature.MISSING} (path class: {RECORD})" for g in ids
    ]
    (root / "docs" / "architecture.md").unlink()
    assert _lines(root, capsys, ids) == [f"not run {g}: no foundation yet" for g in ids]


def test_an_adopted_rag_app_tree_holds_its_counts_then_ratchets(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2363 answer 3 (`mode = "adopt"`: on the baseline, then ratchet)."""
    root = _project(tmp_path, "rag-app", RAG.replace("Prompt: prompts/answer.md 1.0.2\n", ""))
    toml = root / "agk.toml"
    toml.write_text(toml.read_text(encoding="utf-8").replace('"init"', '"adopt"'), "utf-8")
    assert not any(ln.startswith("FAIL") for ln in _lines(root, capsys, RAG_GATES))
    assert (root / "config" / "agk-baseline" / "version-pinning.txt").is_file()
    (root / RECORD).write_text(
        "# AI features\n\n"
        + RAG.replace("Prompt: prompts/answer.md 1.0.2\n", "").replace("3.1.0", "3"),
        "utf-8",
    )
    assert any(
        ln.startswith("FAIL gates: version-pinning") for ln in _lines(root, capsys, RAG_GATES)
    )


def test_ai_record_still_reads_the_whole_record(tmp_path: Path) -> None:
    """REQ-079: brief #2363 answer 5 (a project naming both: each gate runs once, by its id)."""
    root = _project(tmp_path, "rag-app", RAG)
    assert ai_feature.check(root, {}, gate="version-pinning") == []
    whole = ai_feature.check(root, {})
    assert whole == ai_feature.check(root, {}, gate="ai-record")
    assert (ai_feature.PLACEMENT, f"{RECORD}; key: Placement") in whole


# brief #2383 (ADR-0987): multi-agent's `cost-latency-budgets` reads both budgets of every section
AGENTS = (
    "## planner\n\nModel: invented-large-lm 2026-05-01\nLatency p95 ms: 1200\n"
    "Cost per call usd: 0.02\n\n"
    "## writer\n\nModel: invented-small-lm 1.4.0\nLatency p95 ms: 300\nCost per call usd: 0\n"
)
BUDGETS = "cost-latency-budgets"


def test_the_multi_agent_budgets_are_a_check_of_the_one_step() -> None:
    """REQ-079: brief #2383 answers 4 and 5 (a check of `ai-feature`; `-met` stays judgement)."""
    gates = _gates("multi-agent")
    assert (gates[BUDGETS]["kind"], gates[BUDGETS].get("step")) == ("check", "ai-feature")
    assert "reason" not in gates[BUDGETS]
    met = gates["cost-latency-budgets-met"]
    assert met["kind"] == "judgement" and "step" not in met
    assert ai_feature.GATES[BUDGETS] == ("Latency p95 ms", "Cost per call usd")
    assert ai_feature.GATES["latency-budget"] == ("Latency p95 ms",)


def test_complete_multi_agent_budgets_pass(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2383 answers 4 and 10 (a role that pays no call declares 0, a number)."""
    root = _project(tmp_path, "multi-agent", AGENTS)
    assert _lines(root, capsys, (BUDGETS,)) == [f"ok {BUDGETS}"]


@pytest.mark.parametrize(
    ("old", "new", "rule", "key"),
    [
        ("Cost per call usd: 0\n", "", "GATE_LINE", "Cost per call usd"),
        ("Cost per call usd: 0.02", "Cost per call usd: cheap", "NUMBER", "Cost per call usd"),
        ("Latency p95 ms: 300\n", "", "GATE_LINE", "Latency p95 ms"),
    ],
)
def test_a_missing_or_unnumbered_budget_fails_naming_the_key(
    old: str, new: str, rule: str, key: str, tmp_path: Path, capsys
) -> None:
    """REQ-079: brief #2383 answer 4 (every section declares both budgets as numbers)."""
    assert old in AGENTS
    root = _project(tmp_path, "multi-agent", AGENTS.replace(old, new, 1))
    lines = _lines(root, capsys, (BUDGETS,))
    assert lines == [_fail(BUDGETS, getattr(ai_feature, rule), key)]
    assert "cheap" not in lines[0] and "planner" not in lines[0]


def test_the_voice_latency_budget_still_reads_latency_only(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2383 answer 8 (the new row is read only for its own gate id)."""
    root = _project(tmp_path, "voice-agent", VOICE)
    assert "Cost per call usd" not in VOICE
    assert _lines(root, capsys, ("latency-budget",)) == ["ok latency-budget"]
