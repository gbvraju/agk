"""Tests of the mobile voice-notes reference product and the product file's modules (REQ-084).

Brief #2364 (ADR-0979; SPEC-0077 rules 7, 9 and 10). `evals/voice-notes-mobile/product.toml` is an
invented mobile product with on-device summary; `eval_run.PRODUCT` gains an optional `modules`
list of the kit's playbook stems, checked as `work_type` is, and a run writes the product's
`[delivery] work_type` and `modules` into its session's `agk.toml`. Invented data only, no network.
"""

from __future__ import annotations

import subprocess
import tomllib
from pathlib import Path

import eval_run
import personal_state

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
    """REQ-084: answer 4: a value outside the kit's playbooks is refused naming the setting, never the value."""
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
    """REQ-084: answers 4 and 5: the run's sidecar `agk.toml` carries `[delivery] work_type` and `modules`."""
    sidecar = tmp_path / "sidecar"
    personal_state.make_sidecar(sidecar, "eval-person")
    eval_run.declare_delivery(sidecar, product())
    data = tomllib.loads((sidecar / "agk.toml").read_text("utf-8"))
    assert data["delivery"] == {"work_type": "mobile", "modules": ["ai-feature", "voice-agent"]}
    status = subprocess.run(
        ["git", "-C", str(sidecar), "status", "--porcelain"], capture_output=True, text=True
    )
    assert status.stdout == ""  # committed, so the session starts from a clean sidecar


def test_a_product_without_modules_writes_an_empty_list(tmp_path: Path):
    """REQ-084: answer 5: the web and API products declare their work type and no modules."""
    sidecar = tmp_path / "sidecar"
    personal_state.make_sidecar(sidecar, "eval-person")
    booking = tomllib.loads((KIT_ROOT / "evals" / "booking-web" / "product.toml").read_text("utf-8"))
    eval_run.declare_delivery(sidecar, booking)
    data = tomllib.loads((sidecar / "agk.toml").read_text("utf-8"))
    assert data["delivery"] == {"work_type": "web-app", "modules": []}


def test_the_evaluation_set_lists_three_products():
    """REQ-084: answer 8: every evaluation now runs a web, an API and a mobile gen AI product."""
    assert eval_run.products() == ["booking-web", "payments-api", "voice-notes-mobile"]
    lines, ok = eval_run.check(KIT_ROOT)
    assert lines == [] and ok == "ok evals: 3 products, 8 layers"
