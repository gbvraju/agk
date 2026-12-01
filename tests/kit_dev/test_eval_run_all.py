"""Tests of `eval_run.py all` (SPEC-0077 rules 9 and 10; REQ-084 AC8; brief #2263, ADR-0933).

One command runs every reference product three times with `--resume`, prints the medians, writes
the eval record with `eval_record.write` and prints the one accept command; it never accepts. The
run stands in for the architect from the product file, the gates read the sidecar's settings and
the reviewer's reasons are kept. A stub adapter writes fixed reviews: no model, no network.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tomllib
from datetime import UTC, datetime
from pathlib import Path

import pytest
from conftest import KIT_ROOT

sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))

import eval_run  # noqa: E402

LAYERS = eval_run.LAYERS
DAY = datetime.now(UTC).date().isoformat()
STUB = r"""
import json, os, pathlib, subprocess, sys
prompt = sys.stdin.read()
log = pathlib.Path(os.environ["STUB_LOG"])
with log.open("a", encoding="utf-8") as out:
    out.write(json.dumps({"agent": os.environ["AGK_AGENT"], "cwd": os.getcwd()}) + "\n")
n = len(log.read_text(encoding="utf-8").splitlines())
home = pathlib.Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects" / "p"
home.mkdir(parents=True, exist_ok=True)
usage = {"input_tokens": 100, "output_tokens": 10, "cache_creation_input_tokens": 5,
         "cache_read_input_tokens": 20}
entry = {"type": "assistant", "cwd": os.getcwd(), "sessionId": f"s{n}",
         "message": {"id": f"m{n}", "model": "model-a", "usage": usage}}
(home / f"s{n}.jsonl").write_text(json.dumps(entry) + "\n", encoding="utf-8")
if os.environ["AGK_AGENT"] == "architect-review":
    low = int(os.environ.get("STUB_LOW", "3"))
    rows = "".join(
        f'[[layer]]\nname = "{x}"\nscore = {low if x == "architecture" else 4}\n'
        f'reason = "invented {x} reason"\n\n'
        for x in ("problem", "scope", "domain-rules", "architecture", "threats", "data",
                  "usability", "code"))
    pathlib.Path("review.toml").write_text('accepted = ["AC1", "AC2"]\n\n' + rows,
                                           encoding="utf-8")
    sys.exit(0)
pathlib.Path("README.md").write_text("invented\n", encoding="utf-8")
git = ["git", "-c", "user.name=e", "-c", "user.email=e@example.invalid", "-c",
       "commit.gpgsign=false"]
subprocess.run([*git, "add", "-A"], check=True)
subprocess.run([*git, "commit", "-qm", "invented", "--no-verify"], check=True)
sys.exit(3 if os.environ.get("STUB_FAIL") == str(n) else 0)
"""


@pytest.fixture
def stub(tmp_path: Path, monkeypatch) -> dict:
    """A stub adapter, a scratch home and a record tree with the kit's rubric and settings."""
    (tmp_path / "stub.py").write_text(STUB, "utf-8")
    (tmp_path / "said.txt").write_text("Yes\n", "utf-8")
    records = tmp_path / "records"
    (records / "evals").mkdir(parents=True)
    shutil.copy(KIT_ROOT / "evals" / "rubric.toml", records / "evals" / "rubric.toml")
    shutil.copy(KIT_ROOT / "agk.toml", records / "agk.toml")
    monkeypatch.setattr(eval_run, "RECORDS", records)
    for name in ("CI", "GITHUB_ACTIONS", "GH_TOKEN", "GITHUB_TOKEN", "STUB_FAIL", "STUB_LOW"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    monkeypatch.setenv("STUB_LOG", str(tmp_path / "stub.log"))
    return {"root": tmp_path, "records": records, "out": tmp_path / "out"}


def run_all(stub: dict, *more: str) -> int:
    root = stub["root"]
    args = ["all", "--adapter", f"{sys.executable} {root / 'stub.py'}"]
    args += [
        "--said",
        str(root / "said.txt"),
        "--at",
        "2026-12-01T16:30Z",
        "--out",
        str(stub["out"]),
    ]
    return eval_run.main([*args, *more])


def record(stub: dict) -> Path:
    return stub["records"] / "docs" / "runs" / "evals" / f"{DAY}.md"


def calls(stub: dict) -> int:
    log = stub["root"] / "stub.log"
    return len(log.read_text("utf-8").splitlines()) if log.is_file() else 0


def accepted_record(stub: dict, day: str, score: int) -> None:
    """An accepted record of DAY with every median at SCORE, for both products."""
    rows = [
        f"| {p} | {x} | {score} | {score} | {score} | {score} |"
        for p in ("booking-web", "payments-api")
        for x in LAYERS
    ]
    text = "\n".join(
        [
            f"# Eval record {day}",
            "",
            "- Status: accepted",
            '- Accepted: the person said "yes" at 2026-11-29T12:44Z',
            "- Kit: 0.65.1 at " + "a" * 40,
            f"- Rubric: {'b' * 64}",
            "- Tolerance: 0",
            "- Cost per accepted feature: unknown",
            "- Compared with: none (first record)",
            "- Regressions: none",
            "",
            "| product | layer | run 1 | run 2 | run 3 | median |",
            "| --- | --- | --- | --- | --- | --- |",
            *rows,
            "",
        ]
    )
    folder = stub["records"] / "docs" / "runs" / "evals"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{day}.md").write_text(text, "utf-8")


def test_ac8_all_runs_both_products_writes_one_record_and_prints_the_accept_line(stub, capsys):
    """REQ-084 AC8: SPEC-0077 rules 9 and 10 (brief #2263 answer 1: never accepts)."""
    assert run_all(stub) == 0
    out = capsys.readouterr().out
    assert calls(stub) == 12  # two products, three runs, a build and a review each
    text = record(stub).read_text("utf-8")
    assert (
        "- Status: proposed" in text and "| payments-api | architecture | 3 | 3 | 3 | 3 |" in text
    )
    assert "booking-web architecture 3" in out and f"wrote docs/runs/evals/{DAY}.md" in out
    lines = out.strip().splitlines()
    assert lines[-1] == (
        f"accept: python3 scripts/agk/eval_record.py accept {DAY} --said FILE --at <UTC>"
    )
    summary = lines[-2]
    assert summary == f"Summary: The eval record of {DAY} for 2 products, no regressions"
    assert len(summary) - len("Summary: ") <= 120
    assert not (stub["out"] / eval_run.LOCK).exists()


def test_ac8_reasons_are_kept_and_the_lowest_layers_reasons_printed(stub, capsys):
    """REQ-084 AC8: SPEC-0077 rule 9 (brief #2263 answer 5)."""
    assert run_all(stub, "--products", "booking-web") == 0
    rec = json.loads((stub["out"] / "booking-web" / "run-1.json").read_text("utf-8"))
    assert rec["reasons"] == {x: f"invented {x} reason" for x in LAYERS}
    out = capsys.readouterr().out
    shown = [x for x in out.splitlines() if " reason: " in x]
    assert shown == [
        f"booking-web architecture run {n} reason: invented architecture reason" for n in (1, 2, 3)
    ]


def test_ac8_a_reason_is_cut_to_300_characters(stub, capsys):
    """REQ-084 AC8: SPEC-0077 rule 9 (brief #2263 answer 5)."""
    assert run_all(stub, "--products", "booking-web") == 0
    path = stub["out"] / "booking-web" / "run-2.json"
    rec = json.loads(path.read_text("utf-8"))
    rec["reasons"]["architecture"] = "x" * 400
    path.write_text(json.dumps(rec), "utf-8")
    lines = eval_run.reason_lines(stub["out"], ["booking-web"])
    assert lines[1] == "booking-web architecture run 2 reason: " + "x" * 300


def test_ac8_an_incomplete_product_writes_no_record(stub, capsys):
    """REQ-084 AC8: SPEC-0077 rule 9 (brief #2263 answer 1)."""
    os.environ["STUB_FAIL"] = "3"  # the second run's build of the first product
    try:
        assert run_all(stub) == 1
    finally:
        del os.environ["STUB_FAIL"]
    out = capsys.readouterr().out
    assert "booking-web incomplete (2 of 3 runs complete)" in out
    assert not record(stub).exists() and "accept:" not in out


def test_ac8_a_second_all_keeps_complete_runs_and_prints_the_accept_line_again(stub, capsys):
    """REQ-084 AC8: SPEC-0077 rule 10 (brief #2263 answer 7: write refuses, accept is printed)."""
    assert run_all(stub) == 0
    capsys.readouterr()
    assert run_all(stub) == 0
    out = capsys.readouterr().out
    assert calls(stub) == 12  # nothing ran again
    assert "ok eval: booking-web: 3 runs kept" in out and "refused: a record exists" in out
    assert (
        out.strip()
        .splitlines()[-1]
        .startswith(f"accept: python3 scripts/agk/eval_record.py accept {DAY}")
    )


def test_ac8_a_regression_prints_the_rerun_line_and_fresh_replaces_the_proposed_record(
    stub, capsys
):
    """REQ-084 AC8: SPEC-0077 rule 10 (brief #2263 answer 2: replaced, never accepted)."""
    accepted_record(stub, "2026-11-29", 3)
    os.environ["STUB_LOW"] = "2"
    try:
        assert run_all(stub) == 1
    finally:
        del os.environ["STUB_LOW"]
    out = capsys.readouterr().out
    assert "regression: booking-web architecture 2 (was 3, tolerance 0)" in out
    assert "booking-web architecture run 1 reason: invented architecture reason" in out
    assert out.strip().splitlines()[-1] == (
        "re-run: python3 scripts/agk/eval_run.py all ... --products"
        " booking-web,payments-api --fresh"
    )
    assert "accept:" not in out and "- Status: proposed" in record(stub).read_text("utf-8")
    assert run_all(stub, "--products", "booking-web", "--fresh") == 1  # payments-api still low
    out = capsys.readouterr().out
    assert out.strip().splitlines()[-1].endswith("--products payments-api --fresh")
    assert (stub["out"] / "booking-web" / "run-1.json.old").is_file()
    assert calls(stub) == 18  # booking-web ran again, payments-api was kept
    assert "| booking-web | architecture | 3 | 3 | 3 | 3 |" in record(stub).read_text("utf-8")
    assert "payments-api architecture 2 (was 3" in out  # its kept runs still regress


def test_ac8_fresh_never_touches_an_accepted_record(stub, capsys):
    """REQ-084 AC8: SPEC-0077 rule 10 (brief #2263 answer 2)."""
    accepted_record(stub, DAY, 4)
    before = record(stub).read_text("utf-8")
    assert run_all(stub, "--products", "booking-web", "--fresh") == 2
    err = capsys.readouterr().err
    assert "(path class: docs/runs/evals/)" in err and calls(stub) == 0
    assert record(stub).read_text("utf-8") == before


@pytest.mark.parametrize(
    ("more", "option"),
    [
        (("--products", "spaceship"), "--products"),
        (("--products", "booking-web,booking-web"), "--products"),
        (("--fresh",), "--fresh"),
        (("--product", "booking-web"), "--product"),
        (("--adapter", ""), "--adapter"),
        (("--minutes", "601"), "--minutes"),
    ],
)
def test_ac8_all_refusals_name_the_option_and_start_nothing(stub, capsys, more, option):
    """REQ-084 AC8: SPEC-0077 rule 9 (brief #2263 answer 6)."""
    assert run_all(stub, *more) == 2
    assert f"(option: {option})" in capsys.readouterr().err
    assert calls(stub) == 0


def test_ac8_all_under_ci_is_refused_naming_the_setting(stub, capsys, monkeypatch):
    """REQ-084 AC8: SPEC-0077 rule 9 (brief #2263 answer 6)."""
    monkeypatch.setenv("CI", "true")
    assert run_all(stub) == 2
    assert "(setting: CI)" in capsys.readouterr().err and calls(stub) == 0


def test_ac8_all_without_a_yes_starts_nothing(stub, capsys):
    """REQ-084 AC8: SPEC-0077 rule 9 (brief #2263 answer 6)."""
    (stub["root"] / "said.txt").write_text("maybe later\n", "utf-8")
    assert run_all(stub) == 1
    assert "(option: --said)" in capsys.readouterr().err and calls(stub) == 0


def test_ac8_a_second_all_on_one_folder_is_refused_and_a_stopped_lock_is_taken(stub, capsys):
    """REQ-084 AC8: SPEC-0077 rule 9 (brief #2263 answer 7)."""
    stub["out"].mkdir()
    (stub["out"] / eval_run.LOCK).write_text(f"{os.getpid()}\n", "ascii")
    assert run_all(stub) == 2
    assert "(option: --out)" in capsys.readouterr().err and calls(stub) == 0
    (stub["out"] / eval_run.LOCK).write_text("999999999\n", "ascii")  # no such process
    assert run_all(stub, "--products", "booking-web") == 0


def test_ac8_a_record_without_reasons_still_resumes(stub, capsys):
    """REQ-084 AC8: SPEC-0077 rule 9 (brief #2263 answer 5: an optional key)."""
    assert run_all(stub, "--products", "booking-web") == 0
    path = stub["out"] / "booking-web" / "run-1.json"
    rec = json.loads(path.read_text("utf-8"))
    del rec["reasons"]
    path.write_text(json.dumps(rec), "utf-8")
    assert eval_run.record_problems(rec, "booking-web", 1) == []
    assert run_all(stub, "--products", "booking-web") == 0
    assert calls(stub) == 6
    bad = {**rec, "reasons": {"architecture": 3}}
    assert ("rule 9", "a value of the wrong type", "reasons") in eval_run.record_problems(
        bad, "booking-web", 1
    )


def test_ac8_the_product_files_answer_the_stack_choice_and_a_wrong_type_fails(tmp_path):
    """REQ-084 AC8: SPEC-0072 rule 13 (brief #2263 answer 3)."""
    for name in ("booking-web", "payments-api"):
        data = tomllib.loads((KIT_ROOT / "evals" / name / "product.toml").read_text("utf-8"))
        assert data["answers"]["stack_choice"] == "the recommended option"
    root = tmp_path / "kit"
    shutil.copytree(KIT_ROOT / "evals", root / "evals")
    shutil.copytree(KIT_ROOT / "config" / "playbooks", root / "config" / "playbooks")
    path = root / "evals" / "booking-web" / "product.toml"
    path.write_text(
        path.read_text("utf-8").replace(
            'stack_choice = "the recommended option"', "stack_choice = 3"
        ),
        "utf-8",
    )
    fails, _ = eval_run.check(root)
    assert fails == [
        "FAIL evals: product file booking-web: rule 9: a value of the wrong type (setting: answers)"
    ]


def test_ac8_the_build_prompt_asks_for_the_stand_in_architect_the_gate_and_the_merge():
    """REQ-084 AC8: SPEC-0072 rule 13 (brief #2263 answer 3)."""
    prompt = " ".join(eval_run.BUILD_PROMPT.split())
    for words in (
        "stack_choice",
        "accept the stack ADR in its own change, before any build",
        "each brief on its own branch",
        "the foundation first",
        "`personal.py gate --approve` passes",
        "merged into the product's main",
        "scratch product and sidecar only",
    ):
        assert words in prompt, words


def test_ac8_every_step_a_rubric_criterion_names_is_asked_for_by_the_build_prompt():
    """REQ-084 AC8: SPEC-0077 rule 9 (brief #2263 answer 9: the class stays closed)."""
    rubric = tomllib.loads((KIT_ROOT / "evals" / "rubric.toml").read_text("utf-8"))
    prompt = eval_run.BUILD_PROMPT.lower()
    named = 0
    for layer in rubric["layer"]:
        for crit in layer["criteria"]:
            for step in ("merged", "architect"):
                if step in crit["text"].lower():
                    named += 1
                    assert step in prompt, (layer["name"], step)
    assert named >= 2  # the first architecture criterion names both


def gated(tmp_path: Path) -> tuple[Path, Path]:
    import personal_state

    product, sidecar = tmp_path / "product", tmp_path / "sidecar"
    product.mkdir()
    (product / "README.md").write_text("invented\n", "utf-8")
    eval_run.git(product, "init", "-q", "-b", "main")
    eval_run.git(product, "add", "-A")
    eval_run.git(
        product,
        "-c",
        "user.name=e",
        "-c",
        "user.email=e@example.invalid",
        "-c",
        "commit.gpgsign=false",
        "commit",
        "-qm",
        "invented",
        "--no-verify",
    )
    personal_state.make_sidecar(sidecar, "eval-person")
    return product, sidecar


def test_ac8_the_gates_read_the_sidecar_and_no_playbook_records_not_run(tmp_path, monkeypatch):
    """REQ-084 AC8: SPEC-0072 rule 11 (brief #2263 answer 4: never three zeros)."""
    import run_gates

    product, sidecar = gated(tmp_path)
    found = eval_run.gates_of(product, sidecar)
    assert found == {"gates": "not-run (setting: work_type)"}
    seen = {}

    def results(root: Path, write: bool = False):
        seen["toml"] = (root / "agk.toml").read_text("utf-8")
        seen["readme"] = (root / "README.md").is_file()
        return [(True, "a"), (False, "b"), (None, "c"), (run_gates.NOTE, "d")]

    monkeypatch.setattr(run_gates, "missing", lambda root: None)
    monkeypatch.setattr(run_gates, "results", results)
    found = eval_run.gates_of(product, sidecar)
    assert found == {"gates_passed": 1, "gates_failed": 1, "gates_not_run": 1}
    assert seen == {"toml": (sidecar / "agk.toml").read_text("utf-8"), "readme": True}


def test_ac8_an_unreadable_playbook_records_not_run_naming_the_setting(tmp_path):
    """REQ-084 AC8: SPEC-0072 rule 11 (brief #2263 answer 4)."""
    product, sidecar = gated(tmp_path)
    path = sidecar / "agk.toml"
    path.write_text(path.read_text("utf-8") + '\n[delivery]\nwork_type = "spaceship"\n', "utf-8")
    assert eval_run.gates_of(product, sidecar) == {"gates": "not-run (setting: work_type)"}
