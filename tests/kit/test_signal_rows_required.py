"""Tests of the signal row an added kit ADR carries (brief #2424, ADR-1018; REQ-012).

In the kit, a pull request that adds an ADR dated on or after the signal registry's `from` also adds
its row as `config/signals.d/<nnnn>.toml` (one file per row: brief #2646, ADR-1076), or
`check_adrs.py` fails naming the ADR and the file; `metrics.py --signals --draft` prints the missing
rows and writes nothing. Fixture repositories only (the `repo` fixture); invented data, no network.
"""

from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT / "scripts" / "agk"))

import metrics  # noqa: E402

REGISTRY = "config/signals.toml"
ROW_FILE = "config/signals.d/0002.toml"
HEAD = 'from = "2026-11-27"\n'
SETTING = f"(ADR-1018; setting: {REGISTRY})"


def adr(num: str, date: str = "2026-12-01", title: str = "A new decision") -> str:
    return (
        f"# ADR-{num}: {title}\n\n- Status: Proposed\n- Date: {date}\n- Deciders: maintainers\n"
        "- Related: none\n- Requirements: REQ-012\n\n"
        "## Context\n\nc\n\n## Decision\n\nd\n\n## Consequences\n\nq\n\n## Residual\n\nr\n"
    )


def row(feature: str, reason: str = "a governance check, no runtime event", rid: str = "x") -> str:
    return (
        f'\n[[signal]]\nid = "{rid}"\nfeature = "{feature}"\nsince = "2026-12-01"\n'
        f'kind = "none"\nreason = "{reason}"\n'
    )


def start(repo, registry: str | None = HEAD, old: str = "2026-11-01") -> None:
    """main: one old ADR (and the registry when given); then a feature branch."""
    files = {"docs/adr/0001-first.md": adr("0001", old)}
    if registry is not None:
        files[REGISTRY] = registry
    repo.commit(files, "base")
    repo.branch()


def check(repo):
    return repo.run("check_adrs.py", "--base", "main")


def test_req012_an_added_adr_with_no_row_fails_naming_it(repo):
    """REQ-012 AC1: answer 1, the one line per ADR."""
    start(repo)
    repo.commit({"docs/adr/0002-new.md": adr("0002")})
    proc = check(repo)
    assert proc.returncode == 1
    assert f"FAIL adrs: ADR-0002 has no row in {ROW_FILE} {SETTING}" in proc.stdout


def test_req012_a_none_row_with_its_reason_passes(repo):
    """REQ-012 AC1: answer 3, a `none` row counts; REQ-057: read from the ADR's own file."""
    start(repo)
    repo.commit({"docs/adr/0002-new.md": adr("0002"), ROW_FILE: row("ADR-0002")})
    proc = check(repo)
    assert proc.returncode == 0, proc.stdout


def test_req012_the_drafts_verify_reason_fails_once(repo):
    """REQ-012 AC1: answer 2, a pasted draft never passes as is."""
    start(repo)
    draft = row("ADR-0002", reason=metrics.DRAFT_REASON)
    repo.commit({"docs/adr/0002-new.md": adr("0002"), REGISTRY: HEAD + draft})
    proc = check(repo)
    assert proc.returncode == 1
    lines = [ln for ln in proc.stdout.splitlines() if REGISTRY in ln]
    assert lines == [f"FAIL adrs: {REGISTRY} refused (field: reason; {SETTING[1:]}"]


def test_req012_an_adr_dated_before_from_is_not_asked(repo):
    """REQ-012 AC1: answer 5, `from`."""
    start(repo)
    repo.commit({"docs/adr/0002-new.md": adr("0002", "2026-11-26")})
    assert check(repo).returncode == 0


def test_req012_no_registry_reads_nothing(repo):
    """REQ-012 AC1: answer 5, every project and personal mode."""
    start(repo, registry=None)
    repo.commit({"docs/adr/0002-new.md": adr("0002")})
    proc = check(repo)
    assert proc.returncode == 0, proc.stdout
    assert REGISTRY not in proc.stdout


def test_req012_a_refused_registry_names_the_field_never_the_value(repo):
    """REQ-012 AC1: answer 1, the refusal names the setting and no value."""
    start(repo)
    bad = HEAD + row("ADR-0002").replace('kind = "none"', 'kind = "zz-invented-kind"')
    repo.commit({"docs/adr/0002-new.md": adr("0002"), REGISTRY: bad})
    proc = check(repo)
    assert proc.returncode == 1
    assert f"{REGISTRY} refused (field: kind; ADR-1018; setting: {REGISTRY})" in proc.stdout
    assert "zz-invented-kind" not in proc.stdout


def test_req012_a_brief_row_does_not_count_and_only_added_adrs_are_read(repo):
    """REQ-012 AC1: answer 7, a `brief #n` row; an ADR changed, not added, is not asked."""
    start(repo, old="2026-12-01")  # on main already, with no row: the backlog, not this rule
    repo.commit({"docs/adr/0002-new.md": adr("0002"), REGISTRY: HEAD + row("brief #2424")})
    proc = check(repo)
    assert proc.returncode == 1
    assert "ADR-0002 has no row" in proc.stdout
    assert "ADR-0001" not in proc.stdout


def test_req012_draft_prints_one_block_per_unrowed_adr_and_writes_nothing(repo):
    """REQ-012 AC1: answer 2."""
    start(repo, old="2026-12-01")
    repo.commit(
        {
            "docs/adr/0002-new.md": adr("0002", title="Every thing: is (shown) " + "long " * 12),
            "docs/adr/0003-rowed.md": adr("0003"),
            "docs/adr/0004-old.md": adr("0004", "2026-11-26"),
            REGISTRY: HEAD + row("ADR-0003"),
        }
    )
    proc = repo.run("metrics.py", "--signals", "--draft")
    assert proc.returncode == 0, proc.stderr
    rows = tomllib.loads(proc.stdout)["signal"]
    assert [r["feature"] for r in rows] == ["ADR-0001", "ADR-0002"]
    named = [ln for ln in proc.stdout.splitlines() if ln.startswith("# ")]  # brief #2646
    assert named == ["# config/signals.d/0001.toml", "# config/signals.d/0002.toml"]
    second = rows[1]
    assert re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", second["id"]) and len(second["id"]) <= 40
    assert second["id"].startswith("every-thing-is-shown-long")
    assert (str(second["since"]), second["kind"]) == ("2026-12-01", "none")
    assert second["reason"] == metrics.DRAFT_REASON
    assert repo.git("status", "--porcelain") == ""


def test_req012_a_pasted_draft_is_refused_by_the_reader():
    """REQ-012 AC1: answer 2, `signal_rows` refuses the `(verify)` reason."""
    text = HEAD + row("ADR-0002", reason=metrics.DRAFT_REASON)
    try:
        metrics.signal_rows(text)
    except metrics.SignalRefused as exc:
        assert str(exc) == "reason"
    else:
        raise AssertionError("a draft row passed signal_rows")


def test_req012_draft_with_no_registry_says_so(repo):
    """REQ-012 AC1: answer 5."""
    start(repo, registry=None)
    proc = repo.run("metrics.py", "--signals", "--draft")
    assert proc.returncode == 0
    assert "signals: none declared (path class: config/)" in proc.stdout


def test_req012_the_kit_guards_the_class():
    """REQ-012 AC1: answer 8, ADR-1018 and its own row, and the rule as a whole test."""
    path = next((KIT / "docs" / "adr").glob("1018-*.md"))
    text = path.read_text(encoding="utf-8")
    assert re.search(r"^- Status: (Proposed|Accepted)$", text, re.M), "ADR-1018: brief #2424"
    for name in ("`scripts/agk/`", "`tests/kit/`", "`config/`", "`agk.toml`"):
        assert name in text, f"ADR-1018 names {name}: brief #2424"
    _, rows = metrics.signal_rows(*metrics.signal_texts(KIT))
    assert "ADR-1018" in {r["feature"] for r in rows}, "ADR-1018's row: brief #2424"
    testing = tomllib.loads((KIT / "agk.toml").read_text(encoding="utf-8"))["testing"]
    me = "tests/kit/test_signal_rows_required.py"
    assert me in testing["whole_tests"], "whole_tests: brief #2424"
    for code in ("scripts/agk/check_adrs.py", "scripts/agk/metrics.py"):
        assert any(e["code"] == code and me in e["tests"] for e in testing["map"]), code
