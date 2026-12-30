"""Tests of the mobile voice-notes reference product and the product file's modules (REQ-084).

Brief #2364 (ADR-0979; SPEC-0077 rules 7, 9 and 10). `evals/voice-notes-mobile/product.toml` is an
invented mobile product with on-device summary; `eval_run.PRODUCT` gains an optional `modules`
list of the kit's playbook stems, checked as `work_type` is, and a run writes the product's
`[delivery] work_type` and `modules` into its session's `agk.toml`. Brief #2678 (ADR-1087): a run's
temporary files stay in its scratch folder and go when it ends. Brief #2684 (ADR-1090): the reviewer
is told what the stand-in did by the run's design. Invented data only, no network.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import tomllib
from pathlib import Path

import eval_run
import personal_state
import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
PRODUCT = KIT_ROOT / "evals" / "voice-notes-mobile" / "product.toml"


def product() -> dict:
    return tomllib.loads(PRODUCT.read_text("utf-8"))


def test_the_mobile_product_passes_the_product_check():
    """REQ-084: answers 1 to 4: the product is invented, mobile, field-service, with two modules."""
    data = product()
    assert eval_run.product_problems(data, "voice-notes-mobile") == []
    assert data["work_type"] == "mobile" and data["domain"] == "field-service"
    assert data["modules"] == ["ai-feature", "voice-agent"]
    assert [row["id"] for row in data["acceptance"]] == [f"AC{n}" for n in range(1, 7)]
    assert data["answers"]["placement"].startswith("on-device first")


def test_an_unknown_module_is_refused_naming_modules():
    """REQ-084: answer 4: a name outside the kit's playbooks is refused naming `modules`."""
    data = {**product(), "modules": ["ai-feature", "hologram"]}
    found = eval_run.product_problems(data, "voice-notes-mobile")
    assert ("rule 9", "a value outside its list", "modules") in found
    assert not any("hologram" in str(item) for item in found)
    wrong = eval_run.product_problems({**product(), "modules": "ai-feature"}, "voice-notes-mobile")
    assert ("rule 9", "a value of the wrong type", "modules") in wrong


def test_modules_stay_optional():
    """REQ-084: answer 4: a product without modules, as the web and API products, still passes."""
    data = {k: v for k, v in product().items() if k != "modules"}
    assert eval_run.product_problems(data, "voice-notes-mobile") == []


def test_a_dry_run_writes_work_type_and_modules_into_the_session_settings(tmp_path: Path):
    """REQ-084: answers 4 and 5: the run's sidecar `agk.toml` carries the `[delivery]` table."""
    sidecar = tmp_path / "sidecar"
    personal_state.make_sidecar(sidecar, "eval-person")
    eval_run.declare_delivery(sidecar, product())
    data = tomllib.loads((sidecar / "agk.toml").read_text("utf-8"))
    assert data["delivery"] == {"work_type": "mobile", "modules": ["ai-feature", "voice-agent"]}
    status = eval_run.git(sidecar, "status", "--porcelain")
    assert status.stdout == b""  # committed, so the session starts from a clean sidecar


def test_a_product_without_modules_writes_an_empty_list(tmp_path: Path):
    """REQ-084: answer 5: the web and API products declare their work type and no modules."""
    sidecar = tmp_path / "sidecar"
    personal_state.make_sidecar(sidecar, "eval-person")
    booking = tomllib.loads(
        (KIT_ROOT / "evals" / "booking-web" / "product.toml").read_text("utf-8")
    )
    eval_run.declare_delivery(sidecar, booking)
    data = tomllib.loads((sidecar / "agk.toml").read_text("utf-8"))
    assert data["delivery"] == {"work_type": "web-app", "modules": []}


def test_the_evaluation_set_lists_three_products():
    """REQ-084: answer 8: every evaluation now runs a web, an API and a mobile gen AI product."""
    assert eval_run.products() == ["booking-web", "payments-api", "voice-notes-mobile"]
    lines, ok = eval_run.check(KIT_ROOT)
    assert lines == [] and ok == "ok evals: 3 products, 8 layers"


# Brief #2678 (ADR-1087): the temporary folder of a run.
TEMP_VARS = ("TMPDIR", "TMP", "TEMP")
# A session that leaves a file in the temporary folder, as a product's own tests do, and notes it in
# the file its first argument names; the second argument is its exit code.
ADAPTER = """
import os, pathlib, sys, tempfile
sys.stdin.read()
made = pathlib.Path(tempfile.mkdtemp(prefix="payments-pg-")) / "base"
made.write_text("invented", encoding="utf-8")
with open(sys.argv[1], "a", encoding="utf-8") as out:
    print(os.environ["AGK_AGENT"], made, file=out)
sys.exit(int(sys.argv[2]))
"""


def one_run(tmp_path: Path, monkeypatch, code: int) -> tuple[Path, list[list[str]]]:
    """(the scratch folder, the [agent, file made] pairs) of one run over the stub adapter."""
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    (tmp_path / "adapter.py").write_text(ADAPTER, "utf-8")
    notes = tmp_path / "made.txt"
    opts = {
        "--product": "payments-api",
        "--minutes": "1",
        "--out": str(tmp_path / "out"),
        "--adapter": f"{sys.executable} {tmp_path / 'adapter.py'} {notes} {code}",
        "--at": "2026-12-29T15:00:00Z",
    }
    eval_run.run_one(1, opts, None, {}, {"version": "0.0.0", "sha": "unknown"})
    made = [line.split(" ", 1) for line in notes.read_text("utf-8").splitlines()]
    return tmp_path / "out" / "payments-api" / "scratch-1", made


def machine() -> tuple:
    return tempfile.gettempdir(), *(os.environ.get(name) for name in TEMP_VARS)


@pytest.mark.parametrize("model", [None, "model-a"])
@pytest.mark.parametrize(("kind", "agent"), [("build", "builder"), ("review", "architect-review")])
def test_every_folder_a_session_is_given_is_inside_the_scratch_folder(tmp_path, kind, agent, model):
    """REQ-084 AC1: brief #2678 answers 1 and 8: no session folder is the machine's own."""
    env = eval_run.session_env(tmp_path, kind, agent, model)
    for name in (*TEMP_VARS, "AGK_HOME", "GH_CONFIG_DIR"):
        assert Path(env[name]).is_relative_to(tmp_path) and Path(env[name]).is_dir(), name
    assert {env[name] for name in TEMP_VARS} == {str(tmp_path / "tmp")}


@pytest.mark.parametrize(
    ("code", "agents"), [(0, ["builder", "architect-review"]), (3, ["builder"])]
)
def test_a_run_leaves_no_temporary_file_behind(tmp_path, monkeypatch, capsys, code, agents):
    """REQ-084 AC1: brief #2678 answer 2: a complete and a failed build remove the run's folder."""
    scratch, made = one_run(tmp_path, monkeypatch, code)
    assert [agent for agent, _ in made] == agents
    assert all(Path(path).is_relative_to(scratch / "tmp") for _, path in made)
    assert not (scratch / "tmp").exists()
    assert (scratch / "product").is_dir() and (scratch / "sidecar").is_dir()
    assert (scratch / "review").is_dir() == (code == 0)
    assert "left in the run's temporary folder" not in capsys.readouterr().err


def test_the_objective_checks_write_to_the_run_folder_too(tmp_path, monkeypatch):
    """REQ-084 AC1: brief #2678 answer 1: the kit runs the product's own tests in this process."""
    before, seen = machine(), []

    def objective(product: Path, sidecar: Path) -> dict:
        seen.extend(machine())
        return {}

    monkeypatch.setattr(eval_run, "objective", objective)
    scratch, _ = one_run(tmp_path, monkeypatch, 3)
    assert set(seen) == {str(scratch / "tmp")}
    assert machine() == before


def test_a_stopped_run_removes_its_folder_and_gives_the_machine_one_back(tmp_path, monkeypatch):
    """REQ-084 AC1: brief #2678 answer 2: the removal is in a `finally`."""
    before = machine()

    def stopped(product: Path, sidecar: Path) -> dict:
        raise KeyboardInterrupt

    monkeypatch.setattr(eval_run, "objective", stopped)
    with pytest.raises(KeyboardInterrupt):
        one_run(tmp_path, monkeypatch, 3)
    scratch = tmp_path / "out" / "payments-api" / "scratch-1"
    made = (tmp_path / "made.txt").read_text("utf-8").split(" ", 1)[1].strip()
    assert Path(made).is_relative_to(scratch / "tmp")
    assert scratch.is_dir() and not (scratch / "tmp").exists()
    assert machine() == before


def test_files_the_removal_leaves_are_counted_in_one_warning(tmp_path, monkeypatch, capsys):
    """REQ-084 AC1: brief #2678 answer 3: the count and the path class, never a name."""
    real = eval_run.shutil.rmtree

    def held(path, *args, **kwargs):  # a program the product's tests left running holds the folder
        if Path(path).name != "tmp":
            real(path, *args, **kwargs)

    monkeypatch.setattr(eval_run.shutil, "rmtree", held)
    one_run(tmp_path, monkeypatch, 3)
    assert capsys.readouterr().err.splitlines() == [
        "warning: 1 files left in the run's temporary folder (path class: the eval scratch folder)"
    ]


# Brief #2684 (ADR-1090): what `BUILD_PROMPT` lets the stand-in architect do, each with the words of
# `REVIEW_PROMPT` that tell the reviewer of it. A new power needs a new row and new words there.
POWERS = {
    "with the answer stack_choice (absent, the stack skill's (recommended) option, recorded as the"
    " stand-in's choice)": "a stand-in chose the stack",
    "accept the stack ADR in its own change, before any build": "accepted its record",
}
STANDS_IN = (
    "The person also stands in as the architect, for this scratch product and sidecar only"
    " (brief #2263, Q-2263-1): "
)


def test_the_objective_file_names_the_stand_ins_acceptance(tmp_path, monkeypatch):
    """REQ-084 AC1: brief #2684 answer 1: the reviewer's file has it; the run record stays valid."""
    real, records = eval_run.run_one, []
    monkeypatch.setattr(eval_run, "run_one", lambda *args: records.append(real(*args)))
    scratch, _ = one_run(tmp_path, monkeypatch, 0)
    found = json.loads((scratch / "review" / "objective.json").read_text("utf-8"))
    assert found["stand_in"] == {
        "acceptance": "stand-in (brief #2263, Q-2263-1)",
        "terminal_confirmation": "not possible in an eval session (session rule 37)",
    }
    kept = records[0]["objective"]
    assert kept == {key: value for key, value in found.items() if key != "stand_in"}
    assert eval_run.record_problems(records[0], "payments-api", 1) == []


def test_the_reviewer_scores_the_criteria_only_and_is_told_of_the_stand_in():
    """REQ-084 AC1: brief #2684 answers 2 and 3: the design is no finding, every other gap is."""
    prompt = " ".join(eval_run.REVIEW_PROMPT.split())
    for words in (
        "Score each layer only against its criteria",
        "see stand_in in objective.json",
        "the missing terminal confirmation are the run's design and are not a finding",
        "every other gap in that record still counts",
    ):
        assert words in prompt, words
    for key in eval_run.STAND_IN:
        assert key.replace("_", " ") in prompt, key


def test_every_power_of_the_stand_in_is_told_to_the_reviewer():
    """REQ-084 AC1: brief #2684 answer 9: a later stand-in power cannot be a silent finding."""
    build = " ".join(eval_run.BUILD_PROMPT.split())
    passage = STANDS_IN + ", ".join(POWERS) + "."
    assert passage in build
    assert "stand" not in build.replace(passage, "")
    review = " ".join(eval_run.REVIEW_PROMPT.split())
    for power, told in POWERS.items():
        assert told in review, power
