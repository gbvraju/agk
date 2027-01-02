"""Tests of the evaluation set and its checks (SPEC-0077 rule 9; REQ-084 AC7, AC8; ADR-0846).

Brief #2042 build (a).

`evals/` holds two invented reference products and the rubric; `eval_run.py check` fails a malformed
product, rubric or run record naming the file class and the key, never a value; `median DIR` prints
the median of three complete runs per product and layer and the cost per accepted feature, and
`incomplete (<k> of 3 runs complete)` otherwise, never 0. Nothing under `evals/` is installed. Files
only; no network, no model.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
from conftest import KIT_ROOT, manifest

SCRIPT = KIT_ROOT / "scripts" / "agk" / "eval_run.py"
EVALS = KIT_ROOT / "evals"
LAYERS = (
    "problem",
    "scope",
    "domain-rules",
    "architecture",
    "threats",
    "data",
    "usability",
    "code",
)


def run(*args: str, cwd: Path = KIT_ROOT, script: Path = SCRIPT) -> subprocess.CompletedProcess:
    env = {"PATH": "/usr/bin:/bin", "HOME": str(cwd)}
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """A saved copy of the shipped `evals/` with the kit's playbook stems beside it."""
    root = tmp_path / "kit"
    shutil.copytree(EVALS, root / "evals")
    shutil.copytree(KIT_ROOT / "config" / "playbooks", root / "config" / "playbooks")
    return root


def edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, old
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_ac7_the_shipped_set_passes_its_check():
    """REQ-084 AC7: SPEC-0077 rule 9 (three products and eight layers; brief #2364)."""
    proc = run("check")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout.strip() == "ok evals: 3 products, 8 layers"


def test_ac7_the_products_are_invented_and_complete():
    """REQ-084 AC7: SPEC-0077 rule 9 (answer 1: the booking web app and the payments API)."""
    found = {}
    for name in ("booking-web", "payments-api"):
        data = tomllib.loads((EVALS / name / "product.toml").read_text("utf-8"))
        assert data["id"] == name and data["format"] == 1
        assert 3 <= len(data["acceptance"]) <= 12
        found[name] = (data["work_type"], data["domain"])
    assert found == {
        "booking-web": ("web-app", "none"),
        "payments-api": ("api-service", "payments"),
    }
    rubric = tomllib.loads((EVALS / "rubric.toml").read_text("utf-8"))
    assert tuple(layer["name"] for layer in rubric["layer"]) == LAYERS
    assert rubric["tolerance"] == 0 and rubric["scale"] == 6


@pytest.mark.parametrize(
    ("file", "old", "new", "line"),
    [
        (
            "booking-web/product.toml",
            'work_type = "web-app"',
            'work_type = "spaceship"',
            "FAIL evals: product file booking-web: rule 9: a value outside its list"
            " (setting: work_type)",
        ),
        (
            "payments-api/product.toml",
            'domain = "payments"',
            'domain = "casino"',
            "FAIL evals: product file payments-api: rule 9: a value outside its list"
            " (setting: domain)",
        ),
        (
            "booking-web/product.toml",
            "format = 1",
            "format = true",
            "FAIL evals: product file booking-web: rule 9: a value of the wrong type"
            " (setting: format)",
        ),
        (
            "booking-web/product.toml",
            'id = "AC2"',
            'id = "AC1"',
            "FAIL evals: product file booking-web: rule 9: a repeated acceptance id"
            " (setting: acceptance.id)",
        ),
        (
            "booking-web/product.toml",
            "https://studio.example.com",
            "https://studio.example.org",
            "FAIL evals: product file booking-web: rule 9: a host other than example.com"
            " (setting: host)",
        ),
        (
            "booking-web/product.toml",
            'title = "',
            'colour = "blue"\ntitle = "',
            "FAIL evals: product file booking-web: rule 9: an unknown key (setting: colour)",
        ),
        (
            "rubric.toml",
            "tolerance = 0",
            "tolerance = true",
            "FAIL evals: rubric: rule 10: a value of the wrong type (setting: rubric.tolerance)",
        ),
        (
            "rubric.toml",
            "tolerance = 0",
            "tolerance = 7",
            "FAIL evals: rubric: rule 10: a value outside 0 to 6 (setting: rubric.tolerance)",
        ),
        (
            "rubric.toml",
            "scale = 6",
            "scale = 6\nruns = 3",
            "FAIL evals: rubric: rule 9: an unknown key (setting: runs)",
        ),
    ],
)
def test_ac7_a_malformed_file_fails_naming_its_class_and_key(tree, file, old, new, line):
    """REQ-084 AC7: SPEC-0077 rule 9 (answers 2, 3 and 6)."""
    edit(tree / "evals" / file, old, new)
    proc = run("check", "--root", str(tree))
    assert proc.returncode == 1
    assert line in proc.stdout.splitlines(), proc.stdout
    for value in ("spaceship", "casino", "example.org", "blue"):
        assert value not in proc.stdout


def test_ac7_a_layer_out_of_order_or_without_a_source_fails(tree):
    """REQ-084 AC7: SPEC-0077 rule 9 (the layers in rule 9's order, each criterion sourced)."""
    rubric = tree / "evals" / "rubric.toml"
    text = rubric.read_text("utf-8")
    edit(rubric, 'name = "problem"', 'name = "PLACEHOLDER"')
    edit(rubric, 'name = "scope"', 'name = "problem"')
    edit(rubric, 'name = "PLACEHOLDER"', 'name = "scope"')
    proc = run("check", "--root", str(tree))
    assert "FAIL evals: rubric: rule 9: a layer missing or out of order (setting: layer.name)" in (
        proc.stdout.splitlines()
    )
    rubric.write_text(re.sub(r'source = "[^"]*"', 'source = ""', text, count=1), "utf-8")
    proc = run("check", "--root", str(tree))
    assert proc.returncode == 1
    assert "FAIL evals: rubric: rule 9: a criterion with no source (setting: criteria.source)" in (
        proc.stdout.splitlines()
    )


def test_ac7_a_file_that_is_not_toml_or_holds_a_secret_fails_naming_its_class(tree):
    """REQ-084 AC7: SPEC-0077 rule 9 (answer 7: never the file's text)."""
    product = tree / "evals" / "payments-api" / "product.toml"
    product.write_text("this is = = not toml\n", "utf-8")
    proc = run("check", "--root", str(tree))
    assert proc.returncode == 1
    assert "FAIL evals: product file payments-api: rule 9: not TOML (setting: file)" in (
        proc.stdout.splitlines()
    )
    assert "not toml" not in proc.stdout
    shutil.copy(EVALS / "payments-api" / "product.toml", product)
    token = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"
    edit(product, 'problem = "', f'problem = "{token} ')
    proc = run("check", "--root", str(tree))
    assert proc.returncode == 1
    assert "FAIL evals: product file payments-api: rule 9: a line the secret scan flags" in (
        proc.stdout
    )
    assert token not in proc.stdout


def record(n: int, product: str = "booking-web", **over) -> dict:
    data = {
        "product": product,
        "run": n,
        "kit": {"version": "0.66.0", "sha": "abc1234"},
        "tier": "strongest",
        "models": ["model-a"],
        "status": "complete",
        "objective": {"tests_passed": 10, "tests_failed": 0, "accessibility": "not-run"},
        "process": {"questions": 2, "records": 5, "rounds": 1, "minutes": 90},
        "cost": {
            "input": 1000,
            "cache_write": 10,
            "cache_read": 100,
            "output": 50,
            "other": 0,
            "total": 1160,
            "usd": 3.0 * n,
        },
        "review": {layer: n + 2 for layer in LAYERS},
        "accepted": ["AC1", "AC2", "AC3"],
    }
    data.update(over)
    return data


def write_runs(root: Path, records: list[dict]) -> Path:
    for rec in records:
        folder = root / rec["product"]
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"run-{rec['run']}.json").write_text(json.dumps(rec), "utf-8")
    return root


def test_ac8_the_median_of_three_complete_runs_and_the_cost_per_accepted_feature(tmp_path):
    """REQ-084 AC8: SPEC-0077 rule 9 (answer 3: the median and the cost per accepted feature)."""
    runs = write_runs(tmp_path / "runs", [record(1), record(3), record(2)])
    proc = run("median", str(runs))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    lines = proc.stdout.splitlines()
    assert "booking-web problem 4" in lines and "booking-web code 4" in lines
    assert "booking-web cost per accepted feature 2.00 usd" in lines


def test_ac8_an_incomplete_run_gives_no_median_and_never_0(tmp_path):
    """REQ-084 AC8: SPEC-0077 rule 9 (`Q-PG-3`: incomplete is never scored 0)."""
    stuck = record(3, status="incomplete", stage="scope", review={}, accepted=[])
    runs = write_runs(tmp_path / "runs", [record(1), record(2), stuck])
    proc = run("median", str(runs))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout.splitlines() == ["booking-web incomplete (2 of 3 runs complete)"]
    assert " 0" not in proc.stdout


def test_ac8_money_not_priced_or_nothing_accepted_is_unknown(tmp_path):
    """REQ-084 AC8: SPEC-0077 rule 9 (a missing figure is `unknown`, never 0)."""
    cost = dict(record(1)["cost"], usd="not priced (setting: cost.prices)")
    runs = write_runs(
        tmp_path / "runs", [record(1, cost=cost), record(2, accepted=[]), record(3, accepted=[])]
    )
    proc = run("median", str(runs))
    assert "booking-web cost per accepted feature unknown" in proc.stdout.splitlines()


@pytest.mark.parametrize(
    ("over", "line"),
    [
        ({"tier": "fast"}, "a value outside its list (setting: tier)"),
        ({"status": "incomplete"}, "a missing key (setting: stage)"),
        ({"stage": "scope"}, "a stage on a complete run (setting: stage)"),
        ({"review": {layer: 7 for layer in LAYERS}}, "a score outside 0 to 6 (setting: review)"),
        ({"accepted": ["AC1", "AC1"]}, "a repeated acceptance id (setting: accepted)"),
        ({"cost": {"input": True}}, "a value of the wrong type (setting: cost.input)"),
        ({"surprise": 1}, "an unknown key (setting: surprise)"),
    ],
)
def test_ac8_a_malformed_run_record_is_refused_naming_its_class(tmp_path, over, line):
    """REQ-084 AC8: SPEC-0077 rule 9 (answer 3: the record form's every part)."""
    base = record(1)
    if "cost" in over:
        over = {"cost": dict(base["cost"], **over["cost"])}
    runs = write_runs(tmp_path / "runs", [record(1, **over), record(2), record(3)])
    proc = run("median", str(runs))
    assert proc.returncode == 1
    assert f"FAIL evals: run record booking-web run-1: rule 9: {line}" in proc.stdout.splitlines()


def test_ac8_a_run_record_that_is_not_json_is_refused_without_its_text(tmp_path):
    """REQ-084 AC8: SPEC-0077 rule 9 (answer 7)."""
    runs = write_runs(tmp_path / "runs", [record(2), record(3)])
    (runs / "booking-web" / "run-1.json").write_text("{secret words", "utf-8")
    proc = run("median", str(runs))
    assert proc.returncode == 1
    assert "FAIL evals: run record booking-web run-1: rule 9: not JSON (setting: file)" in (
        proc.stdout.splitlines()
    )
    assert "secret words" not in proc.stdout


def test_ac8_options_out_of_form_are_refused_with_exit_2(tmp_path):
    """REQ-084 AC8: SPEC-0077 rule 9 (answer 6: the option is named)."""
    proc = run("median", str(tmp_path / "missing"))
    assert proc.returncode == 2
    assert "(option: DIR)" in proc.stderr
    assert run("check", "--root").returncode == 2
    assert run("dance").returncode == 2


def test_ac7_the_script_refuses_outside_the_kit_repository(tmp_path):
    """REQ-084 AC7: SPEC-0077 rule 9 (answer 6: `[kit] layout`, the plugin's copy in a project)."""
    copy = tmp_path / "project" / "scripts" / "agk" / "eval_run.py"
    copy.parent.mkdir(parents=True)
    shutil.copy(SCRIPT, copy)
    for args in (["check"], ["median", str(tmp_path)]):
        proc = run(*args, cwd=tmp_path / "project", script=copy)
        assert proc.returncode == 2
        assert "(path class: evals/)" in proc.stderr


def test_ac7_evals_is_never_installed():
    """REQ-084 AC7: SPEC-0077 rule 9 (answer 1: kit-only, in no installer list)."""
    m = manifest()
    listed = [*m["verbatim"], *m.get("experimental", []), *m["templates"], *m["templates"].values()]
    listed += [*m.get("snapshot", [])]
    assert not [p for p in listed if p.startswith("evals")]
    assert "scripts/agk/eval_run.py" not in m["verbatim"]
    sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))
    import upgrade

    assert not [p for p in upgrade.installed_set(m, "init")[0] if p.startswith("evals")]


def test_ac7_the_class_stays_closed():
    """REQ-084 AC7: SPEC-0077 rule 9 (answer 9: no check, gate, workflow or step reads it)."""
    pattern = re.compile(r"\beval_run\b|[\"']evals/")
    for path in (KIT_ROOT / "scripts" / "agk").rglob("*.py"):
        if path.name not in ("eval_run.py", "eval_record.py"):  # rule 10's record (ADR-0847)
            assert not pattern.search(path.read_text("utf-8")), path.name
    named = [*(KIT_ROOT / ".github" / "workflows").glob("*.yml"), KIT_ROOT / "agk.mk"]
    for path in named:
        assert "eval_run" not in path.read_text("utf-8"), path.name


def test_ac7_evals_is_a_protected_class():
    """REQ-084 AC7: SPEC-0077 rule 10 (`Q-PG-7`: a rubric change carries an ADR)."""
    lines = (KIT_ROOT / "config" / "protected-paths.txt").read_text("utf-8").splitlines()
    assert "evals/" in lines
    assert "evals/" in (KIT_ROOT / "config" / "reviewers.yaml").read_text("utf-8")


# Build (b): `eval_run.py run` (brief #2042 answers 4, 5, 6, 7 and 8; ADR-0846 decision 8).

STUB = r"""
import json, os, pathlib, subprocess, sys
prompt = sys.stdin.read()
log = pathlib.Path(os.environ["STUB_LOG"])
names = ("AGK_TIER", "AGK_KIND", "AGK_AGENT", "AGK_MODEL", "GH_TOKEN", "GITHUB_TOKEN", "AGK_HOME",
         "GH_CONFIG_DIR")
seen = {k: os.environ.get(k) for k in names}
seen["data"] = "product file (data)" in prompt
seen["cwd"] = os.getcwd()
with log.open("a", encoding="utf-8") as out:
    out.write(json.dumps(seen) + "\n")
n = len(log.read_text(encoding="utf-8").splitlines())
if os.environ.get("STUB_STOP") == str(n):  # the machine stops: the run loop dies here
    os.kill(os.getppid(), 9)
    sys.exit(0)
home = pathlib.Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects" / "p"
home.mkdir(parents=True, exist_ok=True)
usage = {"input_tokens": 100, "output_tokens": 10, "cache_creation_input_tokens": 5,
         "cache_read_input_tokens": 20}
entry = {"type": "assistant", "cwd": os.getcwd(), "sessionId": f"s{n}",
         "message": {"id": f"m{n}", "model": "model-a", "usage": usage}}
(home / f"s{n}.jsonl").write_text(json.dumps(entry) + "\n", encoding="utf-8")
if os.environ["AGK_AGENT"] == "architect-review":
    if os.environ.get("STUB_REVIEW") == "bad":
        pathlib.Path("review.toml").write_text("[[layer\n", encoding="utf-8")
        sys.exit(0)
    rows = "".join(f'[[layer]]\nname = "{x}"\nscore = 4\nreason = "invented"\n\n'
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
BLOCK = (
    "import socket\n\n\nclass _Blocked(socket.socket):\n"
    "    def __init__(self, *a, **k):\n        raise OSError('network blocked')\n\n\n"
    "def _no(*a, **k):\n    raise OSError('network blocked')\n\n\n"
    "socket.socket = _Blocked\nsocket.create_connection = _no\n"
)
GH = '#!/bin/sh\necho called >> "$GH_LOG"\nexit 1\n'


@pytest.fixture
def stub(tmp_path: Path) -> dict:
    """A stub adapter, a recording `gh` on PATH, a blocked socket module and a scratch home."""
    (tmp_path / "bin").mkdir()
    (tmp_path / "stub.py").write_text(STUB, "utf-8")
    (tmp_path / "bin" / "gh").write_text(GH, "utf-8")
    (tmp_path / "bin" / "gh").chmod(0o755)
    (tmp_path / "site").mkdir()
    (tmp_path / "site" / "sitecustomize.py").write_text(BLOCK, "utf-8")
    (tmp_path / "said.txt").write_text("Yes\n", "utf-8")
    env = {
        "PATH": f"{tmp_path / 'bin'}:/usr/bin:/bin",
        "HOME": str(tmp_path / "home"),
        "CLAUDE_CONFIG_DIR": str(tmp_path / "claude"),
        "PYTHONPATH": str(tmp_path / "site"),
        "STUB_LOG": str(tmp_path / "stub.log"),
        "GH_LOG": str(tmp_path / "gh.log"),
        "GH_TOKEN": "invented-value",
        "GITHUB_TOKEN": "invented-value",
    }
    return {"root": tmp_path, "env": env}


def run_eval(stub: dict, *more: str, **env: str) -> subprocess.CompletedProcess:
    root = stub["root"]
    given = {
        "--product": "booking-web",
        "--adapter": f"{sys.executable} {root / 'stub.py'}",
        "--said": str(root / "said.txt"),
        "--at": "2026-11-27T19:30:00Z",
        "--out": str(root / "out"),
    }
    flags = [x for x in more if x == "--resume"]
    more = tuple(x for x in more if x != "--resume")
    given.update(zip(more[0::2], more[1::2], strict=True))  # an option given replaces its default
    args = ["run", *(x for pair in given.items() for x in pair), *flags]
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        env={**stub["env"], **env},
    )


def stub_calls(stub: dict) -> list[dict]:
    log = stub["root"] / "stub.log"
    if not log.is_file():
        return []
    return [json.loads(x) for x in log.read_text("utf-8").splitlines()]


def test_ac8_run_writes_three_records_with_no_github_call(stub):
    """REQ-084 AC8: SPEC-0077 rule 9 (answers 4 and 5: three runs, each with a fresh review)."""
    proc = run_eval(stub)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    out = stub["root"] / "out"
    records = [json.loads((out / "booking-web" / f"run-{n}.json").read_text()) for n in (1, 2, 3)]
    assert [r["status"] for r in records] == ["complete"] * 3
    assert all(r["tier"] == "strongest" and r["models"] == ["model-a"] for r in records)
    assert records[0]["accepted"] == ["AC1", "AC2"]
    assert records[0]["review"] == {layer: 4 for layer in LAYERS}
    cost = records[0]["cost"]
    assert (cost["input"], cost["output"], cost["cache_write"], cost["cache_read"]) == (
        200,
        20,
        10,
        40,
    )
    assert cost["usd"] == "not priced (setting: cost.prices)"  # the kit prices no `model-a`
    # brief #2612: the stub build leaves no prototype, and no gitleaks is on this test's PATH
    objective = records[0]["objective"]
    assert objective["accessibility"] == "not-run (path class: docs/design/prototype/)"
    assert objective["scan"] == "not-run (tool: gitleaks)"
    assert objective["lint"] == "not-run (setting: standards)"
    assert records[0]["objective"]["tests"] == "not-run (setting: personal.test_command)"
    calls = stub_calls(stub)
    assert len(calls) == 6
    builds, reviews = calls[0::2], calls[1::2]
    assert all(c["AGK_TIER"] == "strongest" and c["data"] for c in calls)
    assert all(c["GH_TOKEN"] is None and c["GITHUB_TOKEN"] is None for c in calls)
    assert all(c["AGK_MODEL"] is None for c in calls)  # the kit sets no [models.names] strongest
    assert [c["AGK_AGENT"] for c in reviews] == ["architect-review"] * 3
    assert all(c["AGK_KIND"] == "build" and c["cwd"].endswith("product") for c in builds)
    assert all(not c["cwd"].endswith("product") for c in reviews)
    assert all(Path(c["GH_CONFIG_DIR"]).is_dir() for c in calls)
    assert not (stub["root"] / "gh.log").exists()
    assert run("median", str(out)).returncode == 0


def test_ac8_a_failed_run_or_review_is_incomplete_and_the_next_run_starts(stub):
    """REQ-084 AC8: SPEC-0077 rule 9 (answers 5 and 7: incomplete, never 0)."""
    proc = run_eval(stub, STUB_FAIL="3")  # the second run's build session (calls 1, 2, then 3)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    folder = stub["root"] / "out" / "booking-web"
    second = json.loads((folder / "run-2.json").read_text())
    assert second["status"] == "incomplete" and second["review"] == {}
    assert json.loads((folder / "run-3.json").read_text())["status"] == "complete"
    shown = run("median", str(stub["root"] / "out"))
    assert shown.stdout.splitlines() == ["booking-web incomplete (2 of 3 runs complete)"]


def test_ac8_a_malformed_review_leaves_the_run_incomplete_at_review(stub):
    """REQ-084 AC8: SPEC-0077 rule 9 (answer 5: a malformed review is never scored 0)."""
    proc = run_eval(stub, STUB_REVIEW="bad")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    rec = json.loads((stub["root"] / "out" / "booking-web" / "run-1.json").read_text())
    assert (rec["status"], rec["stage"], rec["review"]) == ("incomplete", "review", {})


def test_ac8_an_adapter_that_cannot_start_is_incomplete(stub):
    """REQ-084 AC8: SPEC-0077 rule 9 (answer 7)."""
    root = stub["root"]
    args = ["--adapter", str(root / "missing-adapter")]
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "run", "--product", "payments-api", *args]
        + ["--said", str(root / "said.txt"), "--at", "2026-11-27T19:30:00Z"]
        + ["--out", str(root / "out")],
        capture_output=True,
        text=True,
        check=False,
        env=stub["env"],
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    for n in (1, 2, 3):
        rec = json.loads((root / "out" / "payments-api" / f"run-{n}.json").read_text())
        assert rec["status"] == "incomplete" and rec["cost"]["total"] == "unknown"


@pytest.mark.parametrize(
    ("more", "env", "line", "code"),
    [
        ((), {"CI": "true"}, "(setting: CI)", 2),
        ((), {"GITHUB_ACTIONS": "true"}, "(setting: CI)", 2),
        (("--minutes", "0"), {}, "(option: --minutes)", 2),
        (("--minutes", "601"), {}, "(option: --minutes)", 2),
        (("--at", "yesterday"), {}, "(option: --at)", 2),
        (("--product", "spaceship"), {}, "(option: --product)", 2),
        (("--product", "../evals"), {}, "(option: --product)", 2),
        (("--adapter", ""), {}, "(option: --adapter)", 2),
        (("--colour", "red"), {}, "(option: --colour)", 2),
        (("--out", str(KIT_ROOT / "build")), {}, "(path class: the kit's work tree)", 2),
        (("--said", "/nonexistent/said.txt"), {}, "(option: --said)", 2),
    ],
)
def test_ac8_run_refusals_name_the_option_or_setting_and_start_nothing(stub, more, env, line, code):
    """REQ-084 AC8: SPEC-0077 rule 9 (answer 6: each option and setting, nothing started)."""
    proc = run_eval(stub, *more, **env)
    assert proc.returncode == code, proc.stdout + proc.stderr
    assert line in proc.stderr
    assert stub_calls(stub) == [] and not (stub["root"] / "out").exists()


def test_ac8_run_without_a_yes_starts_nothing_and_writes_nothing(stub):
    """REQ-084 AC8: SPEC-0077 rule 9 (`Q-PG-5`: the person's yes in `--said`)."""
    (stub["root"] / "said.txt").write_text("maybe later\n", "utf-8")
    proc = run_eval(stub)
    assert proc.returncode == 1
    assert "(option: --said)" in proc.stderr
    assert stub_calls(stub) == [] and not (stub["root"] / "out").exists()


def test_ac8_in_team_mode_only_a_spec_approver_yes_starts_a_run(stub, monkeypatch, capsys):
    """REQ-084 AC8: SPEC-0077 rule 9 (answer 6: `review_mode = "team"`, `spec_approvers`)."""
    sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))
    import eval_run
    import steward_owner

    monkeypatch.setattr(steward_owner, "review_mode", lambda root: "team")
    monkeypatch.setattr("reviewers.spec_approvers", lambda root: ["approver-a"])
    for key in ("CI", "GITHUB_ACTIONS"):
        monkeypatch.delenv(key, raising=False)
    root = stub["root"]
    argv = ["run", "--product", "booking-web", "--adapter", f"{sys.executable} {root / 'stub.py'}"]
    argv += ["--said", str(root / "said.txt"), "--at", "2026-11-27T19:30:00Z"]
    argv += ["--out", str(root / "out"), "--by", "someone-else"]
    assert eval_run.main(argv) == 2
    assert "(setting: spec_approvers)" in capsys.readouterr().err
    assert stub_calls(stub) == [] and not (root / "out").exists()


# Brief #2164: `run --resume` keeps each complete run of the same kit (ADR-0896).


def test_ac8_a_stopped_evaluation_resumes_and_keeps_its_complete_run(stub):
    """REQ-084 AC8: brief #2164 answers 1 and 5 (stopped after run 1, resumed; a leftover scratch
    folder is removed)."""
    stopped = run_eval(stub, STUB_STOP="3")  # the second run's build: the loop dies there
    assert stopped.returncode != 0
    folder = stub["root"] / "out" / "booking-web"
    assert (folder / "run-1.json").is_file() and not (folder / "run-2.json").exists()
    assert (folder / "scratch-2").is_dir()  # left by the stopped run
    first = (folder / "run-1.json").read_text("utf-8")
    proc = run_eval(stub, "--resume")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout.splitlines()[:3] == ["run 1: kept", "run 2: complete", "run 3: complete"]
    assert (folder / "run-1.json").read_text("utf-8") == first
    assert len(stub_calls(stub)) == 3 + 4  # two calls of run 1, the stopped one, then runs 2 and 3
    assert run("median", str(stub["root"] / "out")).returncode == 0


def test_ac8_resume_runs_again_a_run_of_another_kit_and_an_unreadable_record(stub):
    """REQ-084 AC8: brief #2164 answer 4 (another `kit.sha`; a record failing `record_problems`
    is kept as `.old`)."""
    assert run_eval(stub).returncode == 0
    folder = stub["root"] / "out" / "booking-web"
    rec = json.loads((folder / "run-1.json").read_text("utf-8"))
    rec["kit"]["sha"] = "0" * 40
    (folder / "run-1.json").write_text(json.dumps(rec), "utf-8")
    (folder / "run-2.json").write_text("{", "utf-8")
    proc = run_eval(stub, "--resume")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    lines = proc.stdout.splitlines()
    assert lines[:2] == ["run 1: another kit, run again", "run 1: complete"]
    assert lines[2:5] == ["run 2: unreadable, run again", "run 2: complete", "run 3: kept"]
    assert (folder / "run-2.json.old").read_text("utf-8") == "{"
    assert json.loads((folder / "run-1.json").read_text("utf-8"))["kit"]["sha"] != "0" * 40
    assert len(stub_calls(stub)) == 6 + 4


def test_ac8_resume_runs_again_an_incomplete_run_and_keeps_three_complete_runs(stub):
    """REQ-084 AC8: brief #2164 answers 1 and 4 (`incomplete` runs again; all kept runs nothing)."""
    assert run_eval(stub, STUB_FAIL="3").returncode == 0  # run 2 incomplete
    proc = run_eval(stub, "--resume")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout.splitlines()[:3] == ["run 1: kept", "run 2: complete", "run 3: kept"]
    again = run_eval(stub, "--resume")
    assert again.returncode == 0, again.stdout + again.stderr
    assert again.stdout.splitlines() == [
        "run 1: kept",
        "run 2: kept",
        "run 3: kept",
        "ok eval: booking-web: 3 runs kept",
    ]
    assert len(stub_calls(stub)) == 5 + 2


def test_ac8_resume_with_no_product_folder_runs_all_three(stub):
    """REQ-084 AC8: brief #2164 answer 3."""
    proc = run_eval(stub, "--resume")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout.splitlines()[-1] == "ok eval: booking-web: 3 runs written"
    assert len(stub_calls(stub)) == 6


def test_ac8_without_resume_a_folder_holding_the_product_is_refused_naming_it(stub):
    """REQ-084 AC8: brief #2164 answer 1 (the refusal stays and names `--resume`)."""
    (stub["root"] / "out" / "booking-web").mkdir(parents=True)
    proc = run_eval(stub)
    assert proc.returncode == 2
    assert "(option: --out)" in proc.stderr and "--resume" in proc.stderr
    assert stub_calls(stub) == []
    twice = run_eval(stub, "--resume", "--resume")
    assert twice.returncode == 2 and "(option: --resume)" in twice.stderr


def test_ac8_a_kept_run_must_name_the_tier_model():
    """REQ-084 AC8: brief #2164 answer 2 (`tier_ok` holds for a kept run)."""
    sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))
    import eval_run

    rec = {"status": "complete", "kit": {"sha": "abc"}, "models": ["model-a"]}
    assert eval_run.kept(rec, "abc", None) is None
    assert eval_run.kept(rec, "abc", "model-a") is None
    assert eval_run.kept(rec, "abc", "model-b") == "another tier model"
    assert eval_run.kept(rec, "def", None) == "another kit"
    assert eval_run.kept({**rec, "status": "incomplete"}, "abc", None) == "incomplete"


def test_ac8_the_cost_is_priced_by_kind_and_a_reply_of_another_model_fails_the_tier():
    """REQ-084 AC8: SPEC-0077 rule 9 (answer 6: `[cost] prices`; answer 7 and `Q-PG-8`)."""
    from decimal import Decimal

    sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))
    import eval_run

    tokens = {"input": 1_000_000, "output": 1_000_000, "cache_write": 0, "cache_read": 0}
    replies = [{"model": "model-a", "tokens": tokens}]
    prices = {"model-a": {"input": Decimal("1"), "output": Decimal("2")}}
    cost = eval_run.cost_of(replies, prices)
    assert cost["usd"] == 3.0 and cost["total"] == 2_000_000 and cost["other"] == "unknown"
    assert eval_run.cost_of(replies, {})["usd"] == "not priced (setting: cost.prices)"
    assert eval_run.cost_of([], prices)["input"] == "unknown"
    missing = [{"model": "model-a", "tokens": dict(tokens, output=None)}]
    assert eval_run.cost_of(missing, prices)["usd"] == "unknown"
    assert eval_run.tier_ok(["model-a"], "model-a")
    assert not eval_run.tier_ok(["model-a", "model-b"], "model-a")
    assert eval_run.tier_ok(["model-a", "model-b"], None)  # unset: recorded, `(verify)`


# Brief #2153: the median prices a saved run that was not priced when saved (REQ-084).
NOT_PRICED = "not priced (setting: cost.prices)"


def eval_module():
    sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))
    import eval_run

    return eval_run


def unpriced(n: int, **over) -> dict:
    """A complete run saved before the prices were set: 1M input and 1M output tokens."""
    cost = {"input": 1_000_000, "cache_write": 0, "cache_read": 0, "output": 1_000_000}
    cost.update(other="unknown", total=2_000_000, usd=NOT_PRICED)
    return record(n, cost=dict(cost, **over.pop("cost", {})), **over)


def prices_of(**rows: dict) -> dict:
    from decimal import Decimal

    return {m: {k: Decimal(str(v)) for k, v in row.items()} for m, row in rows.items()}


ROW = {"input": 1, "output": 2, "cache_write": 1.25, "cache_read": 0.1}


def test_ac8_the_median_prices_unpriced_runs_from_their_saved_tokens(tmp_path):
    """REQ-084 AC8: SPEC-0077 rule 9 (brief #2153 answers 2 and 5: priced at median, never 0)."""
    eval_run = eval_module()
    runs = write_runs(tmp_path / "runs", [unpriced(1), unpriced(2), unpriced(3)])
    before = {p: p.read_bytes() for p in runs.rglob("*.json")}
    fails, report = eval_run.median(runs, prices_of(**{"model-a": ROW}))
    assert fails == []
    # 1M input at 1 usd and 1M output at 2 usd over three accepted features
    assert "booking-web cost per accepted feature 1.00 usd (priced at median)" in report
    assert {p: p.read_bytes() for p in runs.rglob("*.json")} == before  # never rewritten


def test_ac8_a_mix_of_saved_and_median_priced_runs_gives_one_marked_median(tmp_path):
    """REQ-084 AC8: SPEC-0077 rule 9 (brief #2153 answer 4: a saved `usd` is kept)."""
    eval_run = eval_module()
    runs = write_runs(tmp_path / "runs", [record(1), record(3), unpriced(2)])
    _, report = eval_run.median(runs, prices_of(**{"model-a": ROW}))
    # per feature: 1.00 (saved 3.0), 3.00 (saved 9.0) and 1.00 (priced): median 1.00
    assert "booking-web cost per accepted feature 1.00 usd (priced at median)" in report
    saved_runs = write_runs(tmp_path / "saved", [record(1), record(2), record(3)])
    _, saved = eval_run.median(saved_runs, {})
    assert "booking-web cost per accepted feature 2.00 usd" in saved  # no mark when none priced


@pytest.mark.parametrize(
    "over",
    [
        {"models": ["model-a", "model-z"]},  # brief #2172: two models with rows give `at most`
        {"models": ["model-z"]},
        {"cost": {"cache_read": "unknown"}},
    ],
)
def test_ac8_two_models_a_missing_row_or_an_unknown_kind_stay_unknown(tmp_path, over):
    """REQ-084 AC8: SPEC-0077 rule 9 (brief #2153 answer 3: never a guess, never 0)."""
    eval_run = eval_module()
    runs = write_runs(tmp_path / "runs", [unpriced(1), unpriced(2), unpriced(3, **over)])
    _, report = eval_run.median(runs, prices_of(**{"model-a": ROW, "model-b": ROW}))
    assert "booking-web cost per accepted feature unknown" in report


def test_ac8_a_negative_price_is_refused_naming_the_setting(tmp_path, monkeypatch, capsys):
    """REQ-084 AC8: SPEC-0077 rule 9 (brief #2153 answer 3: the setting, never the value)."""
    eval_run = eval_module()
    kit = tmp_path / "kit"
    (kit / "kit").mkdir(parents=True)
    (kit / "kit" / "manifest.json").write_text("{}", "utf-8")
    (kit / "evals").mkdir()
    (kit / "agk.toml").write_text("[cost.prices.model-a]\ninput = -7.5\n", "utf-8")
    runs = write_runs(tmp_path / "runs", [unpriced(1), unpriced(2), unpriced(3)])
    monkeypatch.setattr(eval_run, "KIT", kit)
    assert eval_run.main(["median", str(runs)]) == 2
    err = capsys.readouterr().err
    assert "(setting: cost.prices.input)" in err and "-7.5" not in err


def test_ac8_the_kit_prices_its_own_runs_and_ships_no_price():
    """REQ-084 AC8: SPEC-0077 rule 9 (brief #2153 answer 1; ADR-0544 decision 5 for projects)."""
    sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))
    import metrics

    prices = metrics.cost_prices(KIT_ROOT)
    assert prices and all(
        set(row) == {"input", "output", "cache_write", "cache_read"} for row in prices.values()
    )
    shipped = tomllib.loads((KIT_ROOT / "kit" / "templates" / "agk.toml").read_text("utf-8"))
    assert "prices" not in shipped.get("cost", {})


# Brief #2172: a two-model run saves its tokens by model; a saved run is priced at most (REQ-084).
TWO = ["model-a", "model-b"]
DEAR = {"input": 3, "output": 4, "cache_write": 3.75, "cache_read": 0.3}


def by_model(n: int, **over) -> dict:
    """A two-model run saved not priced with its tokens by model: 1M input and 1M output each."""
    each = {"input": 1_000_000, "output": 1_000_000, "cache_write": 0, "cache_read": 0}
    rec = unpriced(n, models=TWO, cost={"input": 2_000_000, "output": 2_000_000})
    rec["cost"]["by_model"] = {m: dict(each) for m in TWO}
    rec.update(over)
    return rec


def test_ac8_a_two_model_run_saves_its_tokens_by_model():
    """REQ-084 AC8: brief #2172 answer 1 (the totals unchanged; a figure not read is `unknown`)."""
    eval_run = eval_module()
    tokens = {"input": 10, "output": 20, "cache_write": 0, "cache_read": 5}
    replies = [{"model": m, "tokens": tokens} for m in (*TWO, "model-a")]
    replies.append({"model": "model-b", "tokens": dict(tokens, output=None)})
    cost = eval_run.cost_of(replies, {})
    assert cost["input"] == 40 and cost["output"] == "unknown"
    assert cost["by_model"]["model-a"] == {
        "input": 20,
        "output": 40,
        "cache_write": 0,
        "cache_read": 10,
    }
    assert cost["by_model"]["model-b"]["output"] == "unknown"
    assert eval_run.record_problems(record(1, cost=cost | {"total": 0}), "booking-web", 1) == []


def test_ac8_the_record_form_refuses_a_bad_by_model_row_naming_it():
    """REQ-084 AC8: brief #2172 answer 1 (each row's four kinds checked as `cost` is)."""
    eval_run = eval_module()
    for bad in ({"model-a": {"input": "lots"}}, {"model-a": 7}, []):
        cost = dict(record(1)["cost"], by_model=bad)
        found = eval_run.record_problems(record(1, cost=cost), "booking-web", 1)
        assert ("rule 9", "a value of the wrong type", "cost.by_model") in found


def test_ac8_a_two_model_run_with_by_model_is_priced_exactly(tmp_path):
    """REQ-084 AC8: brief #2172 answers 2 and 8 (red on main: `unknown`)."""
    eval_run = eval_module()
    runs = write_runs(tmp_path / "runs", [by_model(1), by_model(2), by_model(3)])
    _, report = eval_run.median(runs, prices_of(**{"model-a": ROW, "model-b": DEAR}))
    # (1 + 2) + (3 + 4) usd over three accepted features
    assert "booking-web cost per accepted feature 3.33 usd (priced at median)" in report


def test_ac8_a_saved_two_model_run_without_by_model_is_priced_at_most(tmp_path):
    """REQ-084 AC8: brief #2172 answers 3 and 8 (the dearest row; the file never rewritten)."""
    eval_run = eval_module()
    old = [unpriced(n, models=TWO) for n in (1, 2, 3)]
    runs = write_runs(tmp_path / "runs", old)
    before = {p: p.read_bytes() for p in runs.rglob("*.json")}
    _, report = eval_run.median(runs, prices_of(**{"model-a": ROW, "model-b": DEAR}))
    # 1M input at 3 usd and 1M output at 4 usd over three accepted features
    assert "booking-web cost per accepted feature at most 2.33 usd (priced at median)" in report
    assert {p: p.read_bytes() for p in runs.rglob("*.json")} == before
    mixed = write_runs(tmp_path / "mixed", [by_model(1), by_model(2), old[2]])
    _, report = eval_run.median(mixed, prices_of(**{"model-a": ROW, "model-b": DEAR}))
    assert "booking-web cost per accepted feature at most 3.33 usd (priced at median)" in report


@pytest.mark.parametrize("rows", [{"model-a": ROW}, {"model-b": DEAR}])
def test_ac8_a_model_with_no_row_stays_unknown_with_or_without_by_model(tmp_path, rows):
    """REQ-084 AC8: brief #2172 answer 7 (never a guess, never 0)."""
    eval_run = eval_module()
    for name, rec in (("new", by_model), ("old", lambda n: unpriced(n, models=TWO))):
        runs = write_runs(tmp_path / name, [rec(1), rec(2), rec(3)])
        _, report = eval_run.median(runs, prices_of(**rows))
        assert "booking-web cost per accepted feature unknown" in report


def test_ac8_the_kit_prices_the_haiku_model_its_runs_use():
    """REQ-084 AC8: brief #2172 answer 4 (`Q-2172-1`: the row's prices are `(verify)`)."""
    sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))
    import metrics

    assert {"claude-haiku-5-5", "claude-opus-5-5"} <= set(metrics.cost_prices(KIT_ROOT))


def test_ac8_a_cost_that_includes_haiku_tokens_reads_at_most(tmp_path):
    """REQ-084 AC8: brief #2172 `Q-2172-1` (answered: the long-prompt row reads `at most`)."""
    eval_run = eval_module()
    haiku = "claude-haiku-5-5"
    saved = [record(n, models=[haiku]) for n in (1, 2, 3)]  # priced when saved
    _, report = eval_run.median(write_runs(tmp_path / "saved", saved), {})
    assert "booking-web cost per accepted feature at most 2.00 usd" in report
    new = [by_model(n, models=["model-a", haiku]) for n in (1, 2, 3)]
    for rec in new:
        rec["cost"]["by_model"] = {
            haiku: rec["cost"]["by_model"].pop("model-b"),
            **rec["cost"]["by_model"],
        }
    _, report = eval_run.median(
        write_runs(tmp_path / "new", new), prices_of(**{"model-a": ROW, haiku: DEAR})
    )
    assert "booking-web cost per accepted feature at most 3.33 usd (priced at median)" in report
    _, report = eval_run.median(write_runs(tmp_path / "plain", [record(n) for n in (1, 2, 3)]), {})
    assert "booking-web cost per accepted feature 2.00 usd" in report


# Brief #2321: the scope line reads the grill as amendment 278 made it (amendment 295, ADR-0960).

PINNED_CRITERIA = {
    "problem": (
        "The discovery record states the problem, the success number, the users and the non-goals.",
        "Each acceptance criterion of the product is traced to a requirement or named as left out.",
    ),
    "scope": ("Every critical item is settled or risk-accepted before the design.",),
    "domain-rules": (
        "The domain is recognised and the pack's critical items are asked "
        "within the grill's budget.",
        "Every business rule has a source and an owner, and no domain claim lacks a source.",
    ),
    "architecture": (
        "The first merged build is the foundation, and its stack record has no "
        "open architect marker.",
        "The stack record shows each option's domain fit.",
    ),
    "threats": (
        "The independent review finds the threat list and the cost present.",
        "A committed secret or an unvalidated input is red, naming the rule and the path class.",
    ),
    "data": (
        "Every entity is in the model, and every stored business rule has a "
        "constraint or a named test.",
        "Every data class has its retention and protection, and every index cites a query.",
    ),
    "usability": (
        "At most 5 business questions reached the person, each with a "
        "recommendation and its source.",
        "The accessibility check runs on the product's pages, or the run records it as not run.",
    ),
    "code": (
        "A feature build with a lint, type or layer-import fault is red, naming the rule.",
        "The tests pass, and the pins, licences and bill steps are green.",
    ),
}


def rubric_layers() -> dict[str, list[dict]]:
    rubric = tomllib.loads((EVALS / "rubric.toml").read_text("utf-8"))
    return {layer["name"]: layer["criteria"] for layer in rubric["layer"]}


def test_ac7_the_scope_line_reads_the_grill_as_approved():
    """REQ-084 AC7: SPEC-0073 rule 16 (brief #2321 answers 2 and 8; amendments 278 and 295)."""
    line = rubric_layers()["scope"][1]
    assert line["source"] == "SPEC-0073 rule 16"
    text = line["text"]
    assert "the depth's checkpoint unless the person chose to go on" in text
    assert "each choice item that reached the person carried a recommendation" in text
    assert "no fact item was recorded by a yes to one" in text
    # the one source it cites in its text (brief #2706, ADR-1100) holds numbers that are no limit
    uncited = text.replace(" (SPEC-0073 rules 5 and 14, amendment 333)", "")
    assert not re.search(r"\d", uncited), "the checkpoint is the depth's own, never a figure"
    proc = run("check")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout.strip() == "ok evals: 3 products, 8 layers"


def test_ac7_every_other_criterion_and_key_is_unchanged():
    """REQ-084 AC7: SPEC-0077 rule 10 (brief #2321 answer 2: byte for byte; no tolerance change)."""
    rubric = tomllib.loads((EVALS / "rubric.toml").read_text("utf-8"))
    assert (rubric["format"], rubric["scale"], rubric["tolerance"]) == (1, 6, 0)
    layers = rubric_layers()
    assert tuple(layers) == LAYERS
    for name, pinned in PINNED_CRITERIA.items():
        criteria = layers[name] if name != "scope" else layers[name][:1]
        assert tuple(c["text"] for c in criteria) == pinned, name
    assert len(layers["scope"]) == 2


def test_ac7_no_criterion_scores_a_grill_checkpoint_as_a_cap():
    """REQ-084 AC7: SPEC-0073 rule 11 (brief #2321 answer 9; ADR-0960: never a cap)."""
    sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))
    import grill

    figures = sorted(set(grill.BUDGET.values()))
    assert figures == [5, 12, 20]
    for name, criteria in rubric_layers().items():
        for criterion in criteria:
            for n in figures:
                cap = re.compile(rf"\bat most {n} grill questions\b", re.IGNORECASE)
                assert not cap.search(criterion["text"]), (name, n)


# Brief #2612: the lint, secret-scan and accessibility results of a run's head (ADR-1063).

STACK = """# ADR-0002: stack options

- Status: Accepted
- Date: 2026-12-01

## Decision

1. **Options**
   - Option A — one service at example.com. Parts: {part}.
3. **Chosen**: Option A
"""
PYTHON = "python 3.12.7 PSF-2.0"
NODE = "node 22.11.0 MIT"
GOOD_PAGE = (
    '<!doctype html><html lang="en"><head><title>Book</title>'
    '<meta name="viewport" content="width=device-width"><style>:focus-visible { top: 0 }</style>'
    '</head><body><h1>Book</h1><label for="day">Day</label><input id="day"></body></html>'
)
BAD_PAGE = GOOD_PAGE.replace('<label for="day">Day</label>', "")
PAGE = "docs/design/prototype/v1/book--default.html"
NEXT_PAGE = "docs/design/prototype/v2/book--default.html"
LEAKS = 'echo "WRN leaks found: 2"\nexit 1\n'
NOT_RUN = re.compile(r"not-run \((setting|path class|tool): [^()]+\)")


def put(root: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, "utf-8")


def commit(product: Path, files: dict[str, str]) -> None:
    put(product, files)
    who = ("-c", "user.name=e", "-c", "user.email=e@example.invalid", "-c", "commit.gpgsign=false")
    for args in (("add", "-A"), (*who, "commit", "-qm", "invented", "--no-verify")):
        assert eval_module().git(product, *args).returncode == 0


@pytest.fixture
def built(tmp_path: Path, monkeypatch):
    """`built(files, work_type, part, records)`: a saved product and its sidecar, the stack record
    in the sidecar as personal mode keeps it, and a gitleaks on PATH that finds nothing."""
    eval_run = eval_module()
    import personal_state

    gitleaks(tmp_path, monkeypatch, "exit 0\n")

    def make(files=None, work_type="web-app", part=None, records=None) -> tuple[Path, Path]:
        product, sidecar = tmp_path / "product", tmp_path / "sidecar"
        product.mkdir()
        eval_run.git(product, "init", "-q", "-b", "main")
        commit(product, {"README.md": "invented\n", **(files or {})})
        personal_state.make_sidecar(sidecar, "eval-person")
        eval_run.declare_delivery(sidecar, {"work_type": work_type})
        put(sidecar, records or {})
        if part:
            put(sidecar, {"docs/adr/0002-stack-options.md": STACK.format(part=part)})
        return product, sidecar

    return make


def gitleaks(tmp_path: Path, monkeypatch, body: str) -> Path:
    """A fake gitleaks first on PATH that keeps its arguments."""
    tools = tmp_path / "tools"
    tools.mkdir(exist_ok=True)
    log = tmp_path / "gitleaks.log"
    (tools / "gitleaks").write_text(f'#!/bin/sh\necho "$@" >> "{log}"\n{body}', "utf-8")
    (tools / "gitleaks").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tools}:/usr/bin:/bin")
    return log


def python_tools(monkeypatch, codes: tuple[str, ...] = (), gone: str = "", broken: bool = False):
    """The python pack's subprocess boundary: ruff's lint findings are CODES, format and type pass;
    GONE is not installed; BROKEN is a ruff that does not run."""
    eval_module()
    from gates import python_pack

    def tool(root: Path, argv: list[str]) -> subprocess.CompletedProcess:
        if argv[:2] != ["ruff", "check"]:
            return subprocess.CompletedProcess(argv, 0, "", "")
        if broken:
            return subprocess.CompletedProcess(argv, 2, "", "")
        found = [{"code": c, "filename": str(root / "api" / "app.py")} for c in codes]
        return subprocess.CompletedProcess(argv, 1 if found else 0, json.dumps(found), "")

    monkeypatch.setattr(python_pack, "_tool", tool)
    monkeypatch.setattr(python_pack, "installed", lambda name: name != gone)


APP = {"api/app.py": '"""Invented."""\n', "pyproject.toml": '[project]\nname = "sample"\n'}


def measured(pair: tuple[Path, Path]) -> dict:
    return eval_module().objective(*pair)


def test_ac8_a_clean_product_records_lint_passed(built, monkeypatch):
    """REQ-084 AC8: brief #2612 answer 1 (the stack record is the sidecar's)."""
    python_tools(monkeypatch)
    found = measured(built(APP, "api-service", PYTHON))
    assert (found["lint"], found["lint_findings"]) == ("passed", 0)


def test_ac8_a_product_with_lint_faults_records_failed_and_their_count(built, monkeypatch):
    """REQ-084 AC8: brief #2612 answer 1 (two rules broken in one path class)."""
    python_tools(monkeypatch, ("F401", "E711"))
    found = measured(built(APP, "api-service", PYTHON))
    assert (found["lint"], found["lint_findings"]) == ("failed", 2)


def test_ac8_a_stack_record_in_the_product_tree_is_read_too(built, monkeypatch):
    """REQ-084 AC8: brief #2612 answer 1 (the product's own record comes first)."""
    python_tools(monkeypatch, ("F401",))
    files = {**APP, "docs/adr/0002-stack-options.md": STACK.format(part=PYTHON)}
    assert measured(built(files, "api-service"))["lint"] == "failed"


def test_ac8_lint_findings_held_on_the_baseline_pass_with_their_count(built, monkeypatch):
    """REQ-084 AC8: brief #2612 answer 2 (the held count is kept)."""
    python_tools(monkeypatch, ("F401", "E711"))
    held = {
        f"config/agk-baseline/standards-{stack}-lint.txt": "api/app.py 2\n"
        for stack in ("python-pyproject", "python-pip")
    }
    found = measured(built(APP, "api-service", PYTHON, held))
    assert (found["lint"], found["lint_findings"]) == ("passed", 2)


def test_ac8_touched_files_meet_reads_the_lint_as_hold(built, monkeypatch):
    """REQ-084 AC8: brief #2612 answer 3 (`touched_files`: the tree has no base, never a fault)."""
    python_tools(monkeypatch)
    product, sidecar = built(APP, "api-service", PYTHON)
    settings = sidecar / "agk.toml"
    settings.write_text('touched_files = "meet"\n' + settings.read_text("utf-8"), "utf-8")
    assert measured((product, sidecar))["lint"] == "passed"


@pytest.mark.parametrize(
    ("tools", "tool"),
    [({"gone": "ruff"}, "ruff"), ({"gone": "mypy"}, "mypy"), ({"broken": True}, "ruff")],
)
def test_ac8_a_lint_tool_that_did_not_run_is_named(built, monkeypatch, tools, tool):
    """REQ-084 AC8: brief #2612 answer 2 (a missing or broken tool of the pack, never `passed`)."""
    python_tools(monkeypatch, **tools)
    found = measured(built(APP, "api-service", PYTHON))
    assert found["lint"] == f"not-run (tool: {tool})" and "lint_findings" not in found


@pytest.mark.parametrize(
    ("files", "part", "why"),
    [
        (APP, None, "setting: standards"),  # no stack chosen
        ({"go.mod": "module sample\n"}, "go 1.23.4 BSD-3-Clause", "setting: standards"),  # no pack
        ({"README.md": "no code\n"}, PYTHON, "setting: project_lint_paths"),  # no file in scope
    ],
)
def test_ac8_lint_with_no_pack_or_no_file_names_the_setting(built, monkeypatch, files, part, why):
    """REQ-084 AC8: brief #2612 answers 2 and 3 (`standards`)."""
    python_tools(monkeypatch)
    assert measured(built(files, "api-service", part))["lint"] == f"not-run ({why})"


NODE_APP = {
    "package.json": '{"name": "sample"}\n',
    "frontend/greet.js": "export const a = 1;\n",
    ".gitignore": "node_modules/\n",
}


def test_ac8_a_node_product_without_eslint_names_the_tool(built):
    """REQ-084 AC8: brief #2612 answer 2 (tool: eslint)."""
    assert measured(built(NODE_APP, "web-app", NODE))["lint"] == "not-run (tool: eslint)"


def test_ac8_a_node_product_is_linted_by_the_eslint_it_installed(built):
    """REQ-084 AC8: brief #2612 answer 1 (the product's own, untracked `node_modules`)."""
    product, sidecar = built(NODE_APP, "web-app", NODE)
    messages = [{"filePath": "frontend/greet.js", "messages": [{"ruleId": "no-undef"}]}]
    put(
        product,
        {
            "node_modules/.bin/eslint": "#!/bin/sh\n"
            "case \"$*\" in *print-config*) echo '{}'; exit;; esac\n"
            f"echo '{json.dumps(messages)}'\nexit 1\n",
            "node_modules/.bin/prettier": "#!/bin/sh\nexit 0\n",
        },
    )
    for name in ("eslint", "prettier"):
        (product / "node_modules" / ".bin" / name).chmod(0o755)
    found = measured((product, sidecar))
    assert (found["lint"], found["lint_findings"]) == ("failed", 1)


def test_ac8_the_scan_passes_over_the_products_whole_history(built, tmp_path):
    """REQ-084 AC8: brief #2612 answer 1 and Q-1223b-2 (every commit of the head, the first too)."""
    product, sidecar = built()
    commit(product, {"second.md": "invented\n"})
    found = measured((product, sidecar))
    assert (found["scan"], found["scan_findings"]) == ("passed", 0)
    given = (tmp_path / "gitleaks.log").read_text("utf-8").split()
    scope = next(a for a in given if a.startswith("--log-opts=")).removeprefix("--log-opts=")
    listed = eval_module().git(product, "log", "--format=%s", scope)
    assert listed.stdout.decode().split() == ["invented"] * 2


def test_ac8_a_scan_finding_records_failed_and_the_count(built, tmp_path, monkeypatch):
    """REQ-084 AC8: brief #2612 answer 1."""
    pair = built()
    gitleaks(tmp_path, monkeypatch, LEAKS)
    found = measured(pair)
    assert (found["scan"], found["scan_findings"]) == ("failed", 2)


REAL_GITLEAKS = shutil.which("gitleaks")


@pytest.mark.skipif(REAL_GITLEAKS is None, reason="gitleaks is not installed")
def test_ac8_the_real_gitleaks_finds_a_secret_only_the_first_commit_holds(
    tmp_path: Path, monkeypatch
):
    """REQ-084 AC8: brief #2612 Q-1223b-2 (the whole history, not the head tree)."""
    eval_run = eval_module()
    monkeypatch.setenv("PATH", f"{Path(str(REAL_GITLEAKS)).parent}:/usr/bin:/bin")
    product = tmp_path / "product"
    product.mkdir()
    eval_run.git(product, "init", "-q", "-b", "main")
    token = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"
    commit(product, {"notes.txt": f"token = {token}\n"})
    commit(product, {"notes.txt": "removed\n"})
    assert eval_run.scan_of(product) == {"scan": "failed", "scan_findings": 1}
    clean = tmp_path / "clean"
    clean.mkdir()
    eval_run.git(clean, "init", "-q", "-b", "main")
    commit(clean, {"notes.txt": "invented\n"})
    assert eval_run.scan_of(clean) == {"scan": "passed", "scan_findings": 0}


def test_ac8_a_scan_that_stops_without_a_result_is_unknown(built, tmp_path, monkeypatch):
    """REQ-084 AC8: brief #2612 answer 1 (a broken scan is no finding and no pass)."""
    pair = built()
    gitleaks(tmp_path, monkeypatch, "exit 1\n")
    found = measured(pair)
    assert found["scan"] == "unknown" and "scan_findings" not in found


def test_ac8_a_missing_gitleaks_is_named(built, tmp_path):
    """REQ-084 AC8: brief #2612 answer 3 (`run` has no preflight, so the run names the tool)."""
    pair = built()
    (tmp_path / "tools" / "gitleaks").unlink()
    if shutil.which("gitleaks"):
        pytest.skip("a gitleaks in /usr/bin or /bin")
    assert measured(pair)["scan"] == "not-run (tool: gitleaks)"


@pytest.mark.parametrize("work_type", ["web-app", "mobile"])
@pytest.mark.parametrize(
    ("page", "word", "count"), [(GOOD_PAGE, "passed", 0), (BAD_PAGE, "failed", 1)]
)
def test_ac8_the_prototype_pages_give_the_accessibility_result(built, work_type, page, word, count):
    """REQ-084 AC8: brief #2612 answers 1 and 3 (a control with no label)."""
    found = measured(built({PAGE: page}, work_type))
    assert (found["accessibility"], found["accessibility_findings"]) == (word, count)


def test_ac8_only_the_newest_prototype_version_is_read(built):
    """REQ-084 AC8: brief #2612 answer 1 (v2 over v1)."""
    found = measured(built({PAGE: BAD_PAGE, NEXT_PAGE: GOOD_PAGE}))
    assert found["accessibility"] == "passed"


def test_ac8_the_products_pages_come_before_the_sidecars(built):
    """REQ-084 AC8: brief #2612 Q-1223b-1 (the product tree first)."""
    found = measured(built({PAGE: GOOD_PAGE}, records={PAGE: BAD_PAGE}))
    assert found["accessibility"] == "passed"


def test_ac8_a_prototype_in_the_sidecar_is_read_when_the_product_has_none(built):
    """REQ-084 AC8: brief #2612 Q-1223b-1 (else the sidecar)."""
    assert measured(built(records={PAGE: BAD_PAGE}))["accessibility"] == "failed"


def test_ac8_a_product_with_no_screens_names_the_work_type(built):
    """REQ-084 AC8: brief #2612 answers 2 and 3 (`work_type`)."""
    found = measured(built({PAGE: BAD_PAGE}, "api-service"))
    assert found["accessibility"] == "not-run (setting: work_type)"


def test_ac8_screens_with_no_prototype_name_the_path_class(built):
    """REQ-084 AC8: brief #2612 answer 2."""
    found = measured(built())
    assert found["accessibility"] == "not-run (path class: docs/design/prototype/)"


def test_ac8_a_page_that_cannot_be_read_is_unknown(built):
    """REQ-084 AC8: brief #2612 answer 1 (a runner that fails to read)."""
    product, sidecar = built()
    page = sidecar / PAGE
    page.parent.mkdir(parents=True)
    page.write_bytes(b"\xff\xfe\xff")
    assert measured((product, sidecar))["accessibility"] == "unknown"


def test_ac8_a_product_with_no_commit_has_unknown_results(built, tmp_path):
    """REQ-084 AC8: brief #2612 answer 1 (no head to read is `unknown`, never `passed`)."""
    _, sidecar = built()
    empty = tmp_path / "empty"
    empty.mkdir()
    eval_module().git(empty, "init", "-q", "-b", "main")
    found = measured((empty, sidecar))
    assert [found[k] for k in ("lint", "scan", "accessibility")] == ["unknown"] * 3


def test_ac8_the_new_results_are_a_valid_record_and_never_a_median_compared(tmp_path):
    """REQ-084 AC8: brief #2612 answer 2 (words and counts, no layer of the review)."""
    eval_run = eval_module()
    import eval_record

    objective = {"lint": "failed", "lint_findings": 3, "scan": "passed", "scan_findings": 0}
    recs = [record(n, objective=objective) for n in (1, 2, 3)]
    assert eval_run.record_problems(recs[0], "booking-web", 1) == []
    rows, medians, _, _ = eval_record._product("booking-web", recs)
    assert "| booking-web | objective.lint | failed | failed | failed | - |" in rows
    assert set(medians) == set(LAYERS)


# The objective words the rubric's `code` and `usability` criteria name, each with the key of its
# runner; the gates hold the type, layer, pins, licences and bill steps.
RUNNERS = {
    "lint": "lint",
    "type": "gates",
    "layer-import": "gates",
    "tests": "tests",
    "pins": "gates",
    "licences": "gates",
    "bill": "gates",
    "accessibility": "accessibility",
}


def test_ac8_every_objective_word_of_the_rubric_is_measured_or_says_why(built, monkeypatch):
    """REQ-084 AC8: brief #2612 answer 6 (the class stays closed)."""
    python_tools(monkeypatch)
    text = " ".join(c["text"] for x in ("code", "usability") for c in rubric_layers()[x]).lower()
    named = {word for word in RUNNERS if re.search(rf"\b{word}\b", text)}
    assert named == set(RUNNERS)
    found = measured(built())
    for key in {*(RUNNERS[w] for w in named), "scan"}:
        assert any(k == key or k.startswith(f"{key}_") for k in found), key
    for key, value in found.items():
        if str(value).startswith("not-run"):
            assert NOT_RUN.fullmatch(value), (key, value)
