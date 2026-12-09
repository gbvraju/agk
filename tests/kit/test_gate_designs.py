"""Tests of the `designs` step (SPEC-0073 rule 8; REQ-080; brief #2399, ADR-0990).

A stack record of a project with more than one layer (or one layer other than `src`) fails its gate
when `## Designs compared` lacks a `- <layer> layer: chosen: <design>; rejected: <design> (<why>)`
line for each layer; with `[quality] designs = 1` the line `...; one design (designs = 1)` passes.
Each failure names `SPEC-0073 rule 8`, `docs/adr/` and the key, never a layer, design or file name.
A record Accepted with no line is a note until its next edit (Q-2399-2); no record is `not run`.
Fixtures in `tmp_path` only: invented data (example.com), no network.
"""

from __future__ import annotations

import shutil
import socket
import sys
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))

import run_gates  # noqa: E402
from gates import designs  # noqa: E402

pytestmark = pytest.mark.usefixtures("no_network")

PLANTED = "Inventedplanteddesign"
RECORD = """# ADR-{n}: stack options

- Status: {status}

## Decision

1. **Options**
   - Option A — Python. Parts: Python 3.12. External services: none. Practices: tests.
   - Option B — Node. Parts: Node 22. External services: none. Practices: tests.
3. **Chosen**: {chosen}
{section}
## Consequences

None.
"""
LAYERS = ("contracts", "api", "domain", "data")  # api-service's four layers


def line(layer: str, rejected: str = "one call per line (more calls at example.com)") -> str:
    return f"- {layer} layer: chosen: {PLANTED} one call per order; rejected: {rejected}\n"


FULL = "\n## Designs compared\n\n" + "".join(line(x) for x in LAYERS)


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("the designs step opened a network connection")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def project(
    tmp_path: Path,
    section: str | None = FULL,
    *,
    work_type: str | None = "api-service",
    quality: str = "",
    status: str = "Proposed",
    n: str = "0002",
) -> Path:
    if not (tmp_path / "config" / "playbooks").exists():
        shutil.copytree(KIT_ROOT / "config" / "playbooks", tmp_path / "config" / "playbooks")
    text = 'mode = "init"\n'
    if work_type:
        text += f'\n[delivery]\nwork_type = "{work_type}"\n'
    (tmp_path / "agk.toml").write_text(text + quality, encoding="utf-8")
    if section is not None:
        adr = tmp_path / "docs" / "adr" / f"{n}-stack-options.md"
        adr.parent.mkdir(parents=True, exist_ok=True)
        chosen = "Option A — example.com's need" if status == "Accepted" else "none yet"
        body = RECORD.format(n=n, status=status, chosen=chosen, section=section)
        adr.write_text(body, encoding="utf-8")
    return tmp_path


def failures(root: Path) -> list[tuple[str, str]]:
    assert designs.applies(root) and designs.skipped(root) is None
    return designs.check(root, {})


def assert_named(found: list[tuple[str, str]], key: str) -> None:
    assert found, "expected a failure"
    for rule, cls in found:
        assert rule.startswith("SPEC-0073 rule 8: ") and f"(setting: {key})" in rule, rule
        assert cls == "docs/adr/"
        assert PLANTED not in rule and "0002" not in rule
        assert not any(f" {x} " in f" {rule} " for x in LAYERS), rule


def test_a_complete_four_layer_record_passes_with_two_and_with_one(tmp_path: Path) -> None:
    """REQ-080."""
    assert failures(project(tmp_path)) == []
    assert failures(project(tmp_path, quality="\n[quality]\ndesigns = 1\n")) == []


def test_no_section_fails_naming_quality_designs(tmp_path: Path) -> None:
    """REQ-080: the brief's Measured: a multi-layer record, no section, fails on quality.designs."""
    found = failures(project(tmp_path, ""))
    assert found == [(designs.NO_SECTION, "docs/adr/")]
    assert_named(found, "quality.designs")


def test_a_layer_with_no_line_fails_naming_architecture_layers(tmp_path: Path) -> None:
    """REQ-080."""
    section = "\n## Designs compared\n\n" + "".join(line(x) for x in LAYERS[:3])
    found = failures(project(tmp_path, section))
    assert found == [(designs.NO_LINE, "docs/adr/")]
    assert_named(found, "architecture.layers")


@pytest.mark.parametrize(
    "bad",
    [
        f"- api layer: {PLANTED}\n",
        f"- api layer: chosen: {PLANTED}\n",
        "- api: chosen: one; rejected: two\n",
    ],
)
def test_a_line_not_in_the_form_fails(tmp_path: Path, bad: str) -> None:
    """REQ-080."""
    section = "\n## Designs compared\n\n" + "".join(line(x) for x in LAYERS) + bad
    found = failures(project(tmp_path, section))
    assert (designs.FORM, "docs/adr/") in found
    assert_named(found, "quality.designs")


@pytest.mark.parametrize(
    "rejected", ["", "   ", f"{PLANTED} one call per order", f"{PLANTED} one call per order (why)"]
)
def test_an_empty_or_same_rejected_design_fails_with_two(tmp_path: Path, rejected: str) -> None:
    """REQ-080."""
    section = "\n## Designs compared\n\n" + "".join(line(x) for x in LAYERS[1:])
    section += line("contracts", rejected)
    found = failures(project(tmp_path, section))
    assert found == [(designs.REJECTED, "docs/adr/")]
    assert_named(found, "quality.designs")


def test_one_design_passes_with_one_and_fails_with_two(tmp_path: Path) -> None:
    """REQ-080."""
    one = "".join(f"- {x} layer: chosen: {PLANTED}; one design (designs = 1)\n" for x in LAYERS)
    section = "\n## Designs compared\n\n" + one
    assert failures(project(tmp_path, section, quality="\n[quality]\ndesigns = 1\n")) == []
    found = failures(project(tmp_path, section))
    assert found == [(designs.REJECTED, "docs/adr/")] * 4
    assert_named(found, "quality.designs")


def test_an_unknown_layer_and_a_layer_twice_fail(tmp_path: Path) -> None:
    """REQ-080."""
    section = FULL + line("billing") + line("api")
    found = failures(project(tmp_path, section))
    assert sorted(found) == sorted([(designs.UNKNOWN, "docs/adr/"), (designs.TWICE, "docs/adr/")])
    assert_named(found, "architecture.layers")


def test_layers_in_another_order_and_wrapped_lines_and_crlf_pass(tmp_path: Path) -> None:
    """REQ-080."""
    lines = [line(x) for x in reversed(LAYERS)]
    lines[0] = lines[0].replace("; rejected:", ";\n  rejected:")
    section = "\n## Designs compared\n\n" + "".join(lines)
    root = project(tmp_path, section)
    path = root / "docs" / "adr" / "0002-stack-options.md"
    path.write_bytes(path.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8"))
    assert failures(root) == []


def test_the_single_src_layer_passes_with_no_section_and_fails_a_line(tmp_path: Path) -> None:
    """REQ-080."""
    root = project(tmp_path, "", work_type="default")
    assert failures(root) == []
    assert failures(project(tmp_path, "\n## Designs compared\n\n", work_type="default")) == []
    found = failures(project(tmp_path, FULL, work_type="default"))
    assert found == [(designs.NOT_EMPTY, "docs/adr/")]
    assert_named(found, "architecture.layers")


def test_an_accepted_record_is_a_note_until_its_next_edit(tmp_path: Path) -> None:
    """REQ-080, Q-2399-2: as amendment 236 holds QUALITY_SECTIONS, a note until its next edit."""
    for section in ("", "\n## Designs compared\n\n", FULL):
        root = project(tmp_path, section, status="Accepted")
        assert designs.applies(root) and designs.skipped(root) == designs.HELD
    assert designs.HELD.endswith("(setting: quality.designs)") and "docs/adr/" not in designs.HELD


def test_answer_7_a_layer_added_after_acceptance_fails_only_on_the_next_edit(
    tmp_path: Path,
) -> None:
    """REQ-080: brief #2399 answer 7: an Accepted four-layer record with three lines is a note;
    the same record set back to Proposed for its edit fails with the NO_LINE line."""
    three = "\n## Designs compared\n\n" + "".join(line(x) for x in LAYERS[:3])
    root = project(tmp_path, three, status="Accepted")
    assert designs.skipped(root) == designs.HELD
    path = root / "docs" / "adr" / "0002-stack-options.md"
    path.write_text(
        path.read_text(encoding="utf-8").replace("- Status: Accepted", "- Status: Proposed"),
        encoding="utf-8",
    )
    assert designs.skipped(root) is None
    assert designs.check(root, {}) == [(designs.NO_LINE, "docs/adr/")]


def test_the_newest_record_by_number_is_read(tmp_path: Path) -> None:
    """REQ-080."""
    project(tmp_path, "", n="0002")
    root = project(tmp_path, FULL, n="0010")
    assert failures(root) == []
    project(tmp_path, FULL, n="0002")
    project(tmp_path, "", n="0010")
    assert failures(root) == [(designs.NO_SECTION, "docs/adr/")]


def test_no_record_is_not_run_and_no_work_type_applies_nothing(tmp_path: Path) -> None:
    """REQ-080."""
    root = project(tmp_path, None)
    assert designs.applies(root) and designs.skipped(root) == designs.NO_RECORD
    assert designs.NO_RECORD == "no stack options yet"
    bare = project(tmp_path / "bare", None, work_type=None)
    assert not designs.applies(bare)


@pytest.mark.parametrize("value", ["7", "true", '"two"'])
def test_a_refused_quality_table_fails_naming_the_setting(tmp_path: Path, value: str) -> None:
    """REQ-080."""
    root = project(tmp_path, quality=f"\n[quality]\ndesigns = {value}\n")
    found = designs.check(root, {})
    assert found == [("the [quality] table is refused (setting: quality.designs)", "docs/adr/")]
    assert value not in found[0][0]


def test_the_runner_runs_the_step_and_names_the_class(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """REQ-080."""
    assert "designs" in run_gates.QUALITY_STEPS
    root = project(tmp_path, "")
    assert run_gates.main(["--root", str(root)]) == 1
    out = capsys.readouterr().out
    want = f"FAIL gates: designs: {designs.NO_SECTION} (path class: docs/adr/)"
    assert want in out and PLANTED not in out
    project(tmp_path, None)
    (root / "docs" / "adr" / "0002-stack-options.md").unlink()
    run_gates.main(["--root", str(root)])
    assert "not run designs: no stack options yet" in capsys.readouterr().out
