"""Tests of the `ai-feature` capability module (brief #2359, ADR-0974; SPEC-0038 rules 1 and 10 as
amendment 300 proposes; SPEC-0048 rule 23; SPEC-0072 rules 3 and 7; REQ-079).

`config/playbooks/ai-feature.toml` is a work type and a module. Its `ai-record` gate runs the
`ai-feature` step on `docs/ai/features.md`: a complete on-device, cloud and hybrid section each
pass;
each missing line, a floating version, a value that is not a number, an evaluation set with no
version line, a missing fallback case and two features in one section each fail naming the key,
never a value. Its `fallbacks-tested` gate runs the `ai-fallbacks` step: no file under `tests/ai/`,
or no `[testing] map` glob naming one, fails. Before the foundation both print `not run`; an adopted
tree holds the counts on its baseline. The playbook passes `check_playbooks.py` alone and as a
module of a derived playbook, and an invented on-device summary feature runs end to end. Fixtures
in `tmp_path` only: invented data (example.com), no network.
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
import playbook_format  # noqa: E402
import run_gates  # noqa: E402
from gates import ai_fallbacks, ai_feature  # noqa: E402

RECORD = "docs/ai/features.md"
SET = "evals/note-summary.md"
FALLBACKS = (
    "Fallback: offline -> show the saved notes without a summary\n"
    "Fallback: model-unavailable -> show the full note text\n"
    "Fallback: low-memory -> summarise the first page only\n"
    "Fallback: timeout -> show the full note text after 3 seconds\n"
    "Fallback: unsafe-output -> drop the summary and say so\n"
)
COMMON = (
    "Reason: privacy\n"
    "Prompt: prompts/summary.md 1.2.0\n"
    f"Evaluation set: {SET}\n"
    "Quality bar: rouge-l >= 0.42\n"
    "Latency p95 ms: 900\n"
)
ON_DEVICE = (
    "## note-summary\n\nPlacement: on-device\nModel: invented-small-lm 2.1.0\n"
    + COMMON
    + "Model size MB: 380\nPeak memory MB: 640\n"
    + FALLBACKS
    + "Leaves the device: nothing\n"
)
CLOUD = (
    "## reply-draft\n\nPlacement: cloud\nModel: invented-large-lm 2026-05-01\n"
    + COMMON
    + "Cost per call usd: 0.002\n"
    + FALLBACKS.replace(
        "low-memory -> summarise the first page only",
        "low-memory -> not applicable: runs in the cloud",
    )
    + "Leaves the device: note text\n"
)
HYBRID = (
    "## tag-suggest\n\nPlacement: hybrid\nModel: invented-tagger 1.0.3\n"
    + COMMON
    + "Cost per call usd: 0.0004\nModel size MB: 40\nPeak memory MB: 120\n"
    + FALLBACKS
    + "Leaves the device: note titles\n"
)
TEST = "def test_offline_fallback() -> None:\n    assert 'saved'.startswith('s')\n"
MAP = '[[testing.map]]\ncode = "app/**"\ntests = ["tests/ai/**"]\n'
GOOD = {RECORD: "# AI features\n\n" + ON_DEVICE, SET: "version: 1.0.0\n\n- note one\n"}
TESTS = {"tests/ai/test_fallbacks.py": TEST}
WHERE = "path class: docs/ai/features.md; key: {}"


def _project(
    tmp_path: Path,
    files: dict[str, str],
    tail: str = MAP,
    work_type: str = "ai-feature",
    top: str = "",
    founded: bool = True,
) -> Path:
    root = tmp_path / "notes"
    shutil.copytree(KIT_ROOT / "config" / "playbooks", root / "config" / "playbooks")
    toml = f'mode = "init"\n{top}\n[delivery]\nwork_type = "{work_type}"\n\n{tail}'
    found = {"docs/architecture.md": "# Architecture\n"} if founded else {}
    for rel, text in {
        "agk.toml": toml,
        "app/notes.py": "HOST = 'notes.example.com'\n",
        **found,
        **files,
    }.items():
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


def _lines(root: Path, capsys: pytest.CaptureFixture[str]) -> list[str]:
    run_gates.main(["--root", str(root)])
    out = capsys.readouterr().out.splitlines()
    return [
        ln for ln in out if ("ai-record" in ln or "fallbacks-tested" in ln) and "gates (" not in ln
    ]


def _record(root: Path, capsys, record: str) -> list[str]:
    (root / RECORD).parent.mkdir(parents=True, exist_ok=True)
    (root / RECORD).write_text("# AI features\n\n" + record, encoding="utf-8")
    return [ln for ln in _lines(root, capsys) if "ai-record" in ln]


@pytest.mark.parametrize("section", [ON_DEVICE, CLOUD, HYBRID, ON_DEVICE + "\n" + CLOUD])
def test_a_complete_section_of_each_placement_is_green(
    section: str, tmp_path: Path, capsys
) -> None:
    """REQ-079: brief #2359 answers 2 to 4 (on-device, cloud, hybrid, two sections)."""
    root = _project(tmp_path, {**GOOD, **TESTS})
    assert _record(root, capsys, section) == ["ok ai-record"]
    assert _lines(root, capsys) == ["ok ai-record", "ok fallbacks-tested"]


def _fail(rule: str, key: str) -> str:
    return f"FAIL gates: ai-record: {rule} ({WHERE.format(key)})"


@pytest.mark.parametrize(
    ("line", "key"),
    [
        ("Placement: on-device\n", "Placement"),
        ("Reason: privacy\n", "Reason"),
        ("Model: invented-small-lm 2.1.0\n", "Model"),
        ("Prompt: prompts/summary.md 1.2.0\n", "Prompt"),
        (f"Evaluation set: {SET}\n", "Evaluation set"),
        ("Quality bar: rouge-l >= 0.42\n", "Quality bar"),
        ("Latency p95 ms: 900\n", "Latency p95 ms"),
        ("Model size MB: 380\n", "Model size MB"),
        ("Peak memory MB: 640\n", "Peak memory MB"),
        ("Leaves the device: nothing\n", "Leaves the device"),
    ],
)
def test_each_missing_line_is_red_naming_the_key(
    line: str, key: str, tmp_path: Path, capsys
) -> None:
    """REQ-079: brief #2359 answers 2 and 3 (a section missing a line its placement needs)."""
    root = _project(tmp_path, {**GOOD, **TESTS})
    rule = ai_feature.PLACEMENT if key == "Placement" else ai_feature.LINE
    assert _record(root, capsys, ON_DEVICE.replace(line, "")) == [_fail(rule, key)]


@pytest.mark.parametrize(
    ("section", "key"),
    [(CLOUD, "Cost per call usd"), (HYBRID, "Cost per call usd"), (HYBRID, "Model size MB")],
)
def test_a_line_only_some_placements_need_is_red_where_needed(
    section: str, key: str, tmp_path: Path, capsys
) -> None:
    """REQ-079: brief #2359 answers 2 and 8 (a hybrid needs the cost and the on-device lines)."""
    root = _project(tmp_path, {**GOOD, **TESTS})
    kept = "".join(ln + "\n" for ln in section.splitlines() if not ln.startswith(key))
    assert _record(root, capsys, kept) == [_fail(ai_feature.LINE, key)]


@pytest.mark.parametrize(
    ("old", "new", "key"),
    [
        ("invented-small-lm 2.1.0", "invented-small-lm latest", "Model"),
        ("invented-small-lm 2.1.0", "invented-small-lm *", "Model"),
        ("invented-small-lm 2.1.0", "invented-small-lm ^2.1", "Model"),
        ("invented-small-lm 2.1.0", "invented-small-lm 2", "Model"),
        ("invented-small-lm 2.1.0", "invented-small-lm 2.x", "Model"),
        ("invented-small-lm 2.1.0", "invented-small-lm", "Model"),
        ("prompts/summary.md 1.2.0", "prompts/summary.md latest", "Prompt"),
    ],
)
def test_a_version_that_is_not_exact_is_red(
    old: str, new: str, key: str, tmp_path: Path, capsys
) -> None:
    """REQ-079: brief #2359 answer 3 (`latest`, `*`, a range, a bare major), never the value."""
    root = _project(tmp_path, {**GOOD, **TESTS})
    lines = _record(root, capsys, ON_DEVICE.replace(old, new))
    assert lines == [_fail(ai_feature.VERSION, key)]
    assert "latest" not in "".join(lines)


@pytest.mark.parametrize(
    ("old", "new", "key"),
    [
        ("Latency p95 ms: 900", "Latency p95 ms: fast", "Latency p95 ms"),
        ("Model size MB: 380", "Model size MB: about 380", "Model size MB"),
        ("Peak memory MB: 640", "Peak memory MB: -1", "Peak memory MB"),
        ("Quality bar: rouge-l >= 0.42", "Quality bar: rouge-l >= good", "Quality bar"),
        ("Quality bar: rouge-l >= 0.42", "Quality bar: 0.42", "Quality bar"),
    ],
)
def test_a_value_that_is_not_a_number_is_red(
    old: str, new: str, key: str, tmp_path: Path, capsys
) -> None:
    """REQ-079: brief #2359 answer 3 (a value that is not a number where a number is asked)."""
    root = _project(tmp_path, {**GOOD, **TESTS})
    assert _record(root, capsys, ON_DEVICE.replace(old, new)) == [_fail(ai_feature.NUMBER, key)]


def test_a_placement_outside_the_three_is_red(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2359 answer 2."""
    root = _project(tmp_path, {**GOOD, **TESTS})
    record = ON_DEVICE.replace("Placement: on-device", "Placement: edge")
    assert _record(root, capsys, record) == [_fail(ai_feature.PLACEMENT, "Placement")]


@pytest.mark.parametrize(
    "case", ["offline", "model-unavailable", "low-memory", "timeout", "unsafe-output"]
)
def test_a_fallback_case_not_listed_is_red(case: str, tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2359 answers 2 and 3 (each of the five cases)."""
    root = _project(tmp_path, {**GOOD, **TESTS})
    kept = "".join(
        ln + "\n" for ln in ON_DEVICE.splitlines() if not ln.startswith(f"Fallback: {case} ")
    )
    assert _record(root, capsys, kept) == [_fail(ai_feature.FALLBACK, f"Fallback {case}")]


@pytest.mark.parametrize(
    "line",
    [
        "Fallback: offline ->",
        "Fallback: offline -> not applicable:",
        "Fallback: offline show nothing",
    ],
)
def test_a_fallback_without_a_behaviour_or_reason_is_red(line: str, tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2359 answer 2 (`not applicable: <reason>` needs its reason)."""
    root = _project(tmp_path, {**GOOD, **TESTS})
    record = ON_DEVICE.replace("Fallback: offline -> show the saved notes without a summary", line)
    assert _record(root, capsys, record) == [_fail(ai_feature.FALLBACK, "Fallback offline")]


def test_two_features_in_one_section_are_refused(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2359 answer 8 (one feature per section)."""
    root = _project(tmp_path, {**GOOD, **TESTS})
    record = ON_DEVICE + CLOUD.split("\n\n", 1)[1]
    assert _fail(ai_feature.TWICE, "Placement") in _record(root, capsys, record)


@pytest.mark.parametrize(
    ("files", "rule"),
    [
        ({SET: "- note one\n"}, "SET_VERSION"),
        ({SET: "Version 1\n- note one\n"}, "SET_VERSION"),
        ({}, "SET_MISSING"),
    ],
)
def test_an_evaluation_set_without_a_version_line_is_red(
    files: dict, rule: str, tmp_path: Path, capsys
) -> None:
    """REQ-079: brief #2359 answer 3 (an evaluation set file without a `version:` line)."""
    good = {RECORD: GOOD[RECORD], **files} if files else {RECORD: GOOD[RECORD]}
    root = _project(tmp_path, {**good, **TESTS})
    assert _record(root, capsys, ON_DEVICE) == [_fail(getattr(ai_feature, rule), "Evaluation set")]


def test_no_record_and_an_empty_record_are_red(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2359 answer 3 (a missing record), answer 9 (the class stays closed)."""
    root = _project(tmp_path, TESTS)
    assert [ln for ln in _lines(root, capsys) if "ai-record" in ln] == [
        f"FAIL gates: ai-record: {ai_feature.MISSING} (path class: {RECORD})"
    ]
    assert _record(root, capsys, "") == [
        f"FAIL gates: ai-record: {ai_feature.EMPTY} (path class: {RECORD})"
    ]


@pytest.mark.parametrize(
    ("files", "tail", "rule", "setting"),
    [
        ({}, MAP, "NO_TESTS", "test_dirs"),
        ({"tests/ai/README.md": "# Fallback tests\n"}, MAP, "NO_TESTS", "test_dirs"),
        (TESTS, "", "UNMAPPED", "testing.map"),
        (
            TESTS,
            '[[testing.map]]\ncode = "app/**"\ntests = ["tests/unit/**"]\n',
            "UNMAPPED",
            "testing.map",
        ),
    ],
)
def test_unmapped_fallback_tests_are_red(
    files: dict, tail: str, rule: str, setting: str, tmp_path: Path, capsys
) -> None:
    """REQ-079: brief #2359 answers 3 and 4 (`fallbacks-tested`: the map names its tests)."""
    root = _project(tmp_path, {**GOOD, **files}, tail=tail)
    assert [ln for ln in _lines(root, capsys) if "fallbacks-tested" in ln] == [
        f"FAIL gates: fallbacks-tested: {getattr(ai_fallbacks, rule)}"
        f" (path class: tests/ai/; setting: {setting})"
    ]


def test_a_test_dirs_value_that_is_not_folders_is_refused(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2359 answer 6 (`[testing] test_dirs`, refused naming the setting)."""
    root = _project(tmp_path, {**GOOD, **TESTS}, top='test_dirs = "tests"\n')
    assert run_gates.main(["--root", str(root)]) != 0
    out = capsys.readouterr().out
    assert "setting: test_dirs" in out


def test_before_the_foundation_both_steps_are_not_run(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2359 answer 3 (`no foundation yet`)."""
    root = _project(tmp_path, {}, founded=False)
    assert _lines(root, capsys) == [
        "not run ai-record: no foundation yet",
        "not run fallbacks-tested: no foundation yet",
    ]


def test_an_adopted_tree_holds_the_counts_on_its_baseline(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2359 answer 6 (`mode = "adopt"`, SPEC-0072 rule 7), then the ratchet."""
    root = _project(
        tmp_path, {RECORD: "# AI features\n\n" + ON_DEVICE.replace("Reason: privacy\n", "")}
    )
    toml = root / "agk.toml"
    toml.write_text(
        toml.read_text(encoding="utf-8").replace('mode = "init"', 'mode = "adopt"'), "utf-8"
    )
    first = _lines(root, capsys)
    assert not any(ln.startswith("FAIL") for ln in first), first
    assert (root / "config" / "agk-baseline" / "ai-record.txt").is_file()
    (root / RECORD).write_text(
        "# AI features\n\n"
        + ON_DEVICE.replace("Reason: privacy\n", "").replace(
            "Prompt: prompts/summary.md 1.2.0\n", ""
        ),
        "utf-8",
    )
    assert any(ln.startswith("FAIL gates: ai-record") for ln in _lines(root, capsys))


def test_the_playbook_passes_its_check_alone(tmp_path: Path) -> None:
    """REQ-079: brief #2359 answer 1 and Q-1208c-1 (declarable alone; `check_playbooks.py`)."""
    assert "ai-feature" in playbook_format.WORK_TYPES
    path = KIT_ROOT / "config" / "playbooks" / "ai-feature.toml"
    assert check_playbooks.findings(KIT_ROOT, [path]) == []
    gates = {g["id"]: g for g in check_playbooks.composed(path, KIT_ROOT)[0]}
    assert {gid: (g["kind"], g.get("step")) for gid, g in gates.items() if gid in ai_ids()} == {
        "ai-record": ("check", "ai-feature"),
        "placement-confirmed": ("judgement", None),
        "quality-bar-met": ("judgement", None),
        "budgets-met": ("judgement", None),
        "fallbacks-tested": ("check", "ai-fallbacks"),
    }
    data = playbook_format.load(path)
    assert data["split"]["brief_order"] == ["foundation", "choose", "evaluate", "build"]
    items = playbook_format.grill_items(path)
    assert len(items) == 5 and [c for *_, c in items] == [True, True, True, True, False]


def ai_ids() -> set[str]:
    return {
        "ai-record",
        "placement-confirmed",
        "quality-bar-met",
        "budgets-met",
        "fallbacks-tested",
    }


DERIVED = (
    'format = 1\nwork_type = "voice-notes"\ntitle = "An invented voice-notes app"\n'
    "modules = {modules}\nheavy_steps = []\nevidence = []\nlanes = []\nclaims = []\ngates = []\n"
    '\n[[phases]]\nname = "build"\norder = 1\nafter = []\n'
    '\n[split]\nbrief_order = ["foundation", "build"]\ndepends_on = []\n'
    '\n[testing]\nprofile = "balanced"\nalways_full = []\nmap = []\n'
    '\n[milestones]\nshape = "per-brief"\nbatch_by = "not batched"\n'
) + "".join(
    f'\n[[discovery]]\nid = "{i}"\ntext = "An invented question about {i}?"\n'
    for i in playbook_format.DISCOVERY_IDS
)


def _derived(root: Path, modules: str) -> Path:
    (root / "docs" / "research").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "research" / "voice-notes.md").write_text("# Voice notes\n", encoding="utf-8")
    path = root / "config" / "playbooks" / "voice-notes.toml"
    path.write_text(DERIVED.format(modules=modules), encoding="utf-8")
    return path


def test_the_playbook_composes_as_a_module_of_a_derived_playbook(tmp_path: Path) -> None:
    """REQ-079: brief #2359 answer 6 (`modules = ["ai-feature"]`, SPEC-0048 rule 23)."""
    root = _project(tmp_path, {}, work_type="voice-notes")
    path = _derived(root, '["mobile", "ai-feature"]')
    assert check_playbooks.findings(root, [path]) == []
    ids = {g["id"] for g in check_playbooks.composed(path, root)[0]}
    assert ai_ids() <= ids and "device-matrix" in ids


def test_an_invented_on_device_summary_feature_runs_end_to_end(tmp_path: Path, capsys) -> None:
    """REQ-079: brief #2359 answer 9 (the measured `after`: a missing pin or fallback fails naming
    the key; the complete record passes)."""
    root = _project(tmp_path, {**GOOD, **TESTS}, work_type="voice-notes")
    _derived(root, '["ai-feature"]')
    assert _lines(root, capsys) == ["ok ai-record", "ok fallbacks-tested"]
    unpinned = ON_DEVICE.replace("2.1.0", "latest").replace(
        "Fallback: timeout -> show the full note text after 3 seconds\n", ""
    )
    assert _record(root, capsys, unpinned) == [
        _fail(ai_feature.VERSION, "Model"),
        _fail(ai_feature.FALLBACK, "Fallback timeout"),
    ]
