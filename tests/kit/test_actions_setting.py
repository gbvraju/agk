"""Brief #2410 (REQ-039 AC1, ADR-0653, amendment 190 build (a)): which kit GitHub jobs run.

One top-level setting of agk.toml, `actions = "full" | "events" | "off"`, read and refused by
name by one reader (`config.actions_mode`), shown in the template, compared with the repository
variable `AGK_ACTIONS` and the kit's workflows by the doctor's `actions-setting` line, read by
`local-mode-switch`, and written into SPEC-0032 by amendment 190 word for word. Saved GitHub
answers only (example names), no network, no model. REQ-039 AC1
"""

from __future__ import annotations

import json
import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import tomllib
from pathlib import Path

import check_specs
import doctor
import pytest
from common import CheckError

import config

KIT_ROOT = Path(__file__).resolve().parents[2]
SPEC = (
    KIT_ROOT
    / "docs"
    / "specs"
    / "0032-github-events-label-each-pr-people-approve-specs-a-red-branch-stops-work.md"
)
AMENDMENT = KIT_ROOT / "docs" / "runs" / "proposed-spec-amendments-190.md"
TEMPLATE = KIT_ROOT / "kit" / "templates" / "agk.toml"
VALUES = ("full", "events", "off")


def project(tmp_path: Path, text: str) -> Path:
    root = tmp_path / "root"
    root.mkdir(parents=True, exist_ok=True)
    (root / "agk.toml").write_text(text, encoding="utf-8")
    return root


def refusal(root: Path, ref: str | None = None) -> str:
    with pytest.raises(CheckError) as caught:
        config.actions_mode(root, ref)
    return str(caught.value)


# --- answer 1: the reader -----------------------------------------------------------------------


def test_absent_reads_full(tmp_path):
    """REQ-039 AC1: brief #2410 answer 1 (absent reads as full; no change anywhere)."""
    assert config.actions_mode(project(tmp_path, 'execution = "hosted"\n')) == "full"
    assert config.actions_mode(project(tmp_path, "")) == "full"


@pytest.mark.parametrize("value", VALUES)
def test_local_execution_takes_each_value(tmp_path, value):
    """REQ-039 AC1: brief #2410 answer 7 (`execution = "local"`: any value)."""
    root = project(tmp_path, f'execution = "local"\nactions = "{value}"\n')
    assert config.actions_mode(root) == value


@pytest.mark.parametrize("execution", ["hosted", "hybrid", "pool", None])
def test_full_is_the_only_value_outside_local(tmp_path, execution):
    """REQ-039 AC1: brief #2410 answer 7 (hosted, hybrid, pool: only full)."""
    line = f'execution = "{execution}"\n' if execution else ""
    assert config.actions_mode(project(tmp_path, line + 'actions = "full"\n')) == "full"
    for value in ("events", "off"):
        message = refusal(project(tmp_path, f'{line}actions = "{value}"\n'))
        assert "setting: actions" in message and "execution" in message
        assert value not in message.replace("setting", "")


@pytest.mark.parametrize("value", ["on", "Full", 1, True, ""])
def test_another_value_is_refused_by_name(tmp_path, value):
    """REQ-039 AC1: brief #2410 answer 1 (a value other than the three; never the value)."""
    root = project(tmp_path, f'execution = "local"\nactions = {json.dumps(value)}\n')
    message = refusal(root)
    assert "setting: actions" in message
    assert f'"{value}"' not in message and "Full" not in message


def test_the_clean_layout_takes_off_only(tmp_path):
    """REQ-039 AC1: brief #2410 answers 1 and 7 (`[kit] layout = "plugin"`: off only)."""
    head = 'execution = "local"\n'
    kit = '[kit]\nlayout = "plugin"\n'
    root = project(tmp_path, head + 'actions = "off"\n' + kit)
    assert config.actions_mode(root) == "off"
    for value in ("full", "events"):
        message = refusal(project(tmp_path, f'{head}actions = "{value}"\n{kit}'))
        assert "setting: actions" in message and "layout" in message


def test_the_clean_layout_without_the_key_reads_off(tmp_path):
    """REQ-039 AC1: brief #2410 Q-1555a-1 (absent in a clean-layout project reads off, refused
    nowhere, so no existing clean project starts failing)."""
    root = project(tmp_path, '[kit]\nlayout = "plugin"\n')
    assert config.actions_mode(root) == "off"


@pytest.mark.parametrize("value", VALUES)
def test_personal_mode_refuses_any_value(tmp_path, value):
    """REQ-039 AC1: brief #2410 answers 1 and 8 (personal mode installs no workflow)."""
    text = f'execution = "local"\nactions = "{value}"\n[personal]\nforge = "files"\n'
    message = refusal(project(tmp_path, text))
    assert "setting: actions" in message and "forge" in message


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)  # nosec B603 B607 - fixed git call


def test_the_value_at_a_ref_is_read_as_last_fetched(tmp_path):
    """REQ-039 AC1: brief #2410 answer 1 (at REF, as `common.paused` reads it)."""
    root = project(tmp_path, 'execution = "local"\nactions = "events"\n')
    git(root, "init", "-q")
    git(root, "-c", "user.email=a@example.com", "-c", "user.name=a", "add", "agk.toml")
    git(root, "-c", "user.email=a@example.com", "-c", "user.name=a", "commit", "-qm", "x")
    (root / "agk.toml").write_text('execution = "local"\nactions = "off"\n', encoding="utf-8")
    assert config.actions_mode(root, "HEAD") == "events"
    assert config.actions_mode(root) == "off"
    assert "path class agk.toml" in refusal(root, "no-such-ref")


def test_the_key_is_a_top_level_setting_of_the_kit():
    """REQ-039 AC1: brief #2410 answer 1 (`TOP_KEYS`, so `KIT_SETTINGS`, ADR-0786)."""
    assert "actions" in config.TOP_KEYS and "actions" in config.KIT_SETTINGS


# --- answer 2: the template ---------------------------------------------------------------------


def test_the_template_shows_the_commented_key_beside_execution():
    """REQ-039 AC1: brief #2410 answer 2."""
    text = TEMPLATE.read_text(encoding="utf-8")
    assert "actions" not in tomllib.loads(text.replace("{{", "").replace("}}", ""))
    lines = text.splitlines()
    at = lines.index('# actions = "full"')
    assert abs(at - lines.index('# execution = "hosted"')) < 12
    block = " ".join(lines[at - 7 : at])
    for words in (
        '"events"',
        '"off"',
        "local_mode.py actions",
        "needs an ADR",
        'execution = "local"',
    ):
        assert words in block, words


# --- answers 3 and 4: the doctor ----------------------------------------------------------------

KIT_FLOWS = [
    {"name": n, "path": f".github/workflows/{n}", "state": "active"}
    for n in ("agk-route.yml", "merger.yml", "governance.yml", "proof.yml")
]
RULESET = {
    "id": 7,
    "target": "branch",
    "enforcement": "active",
    "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
    "rules": [
        {
            "type": "required_status_checks",
            "parameters": {"required_status_checks": [{"context": "governance"}]},
        }
    ],
}
UNSET = {"message": "Not Found", "status": "404"}


def flows(**states: str) -> dict:
    """The kit workflows, each active unless STATES names it (file name without `.yml`)."""
    return {
        "workflows": [
            {**w, "state": states.get(w["name"].removesuffix(".yml").replace("-", "_"), "active")}
            for w in KIT_FLOWS
        ]
    }


EVENTS_FLOWS = flows(governance="disabled_manually", proof="disabled_manually")


def answers(tmp_path: Path, **over) -> doctor.Reads:
    api = tmp_path / "api"
    api.mkdir(parents=True)
    data = {
        "repo": {"default_branch": "main", "permissions": {"admin": True}},
        "variable-agk-actions": {"name": "AGK_ACTIONS", "value": "events"},
        "organization-variables": {"total_count": 0, "variables": []},
        "workflows": EVENTS_FLOWS,
        "actions-permissions": {"enabled": True},
        "rulesets": [],
        "issues-open": [{"number": 41, "title": "Local mode since 2026-11-20"}],
        **over,
    }
    for name, value in data.items():
        if value is not None:
            (api / f"{name}.json").write_text(json.dumps(value), encoding="utf-8")
    return doctor.Reads("example-owner/example-repo", api)


EVENTS = 'execution = "local"\nactions = "events"\n'


SUPERVISED = '[autopilot]\nmode = "assist"\n'  # brief #2413 answer 6: a supervisor runs


def row(tmp_path: Path, text: str, **over) -> doctor.Result:
    text = text if "[autopilot]" in text else text + SUPERVISED
    root = project(tmp_path, text)
    return doctor.actions_setting_result(root, answers(tmp_path, **over), tomllib.loads(text))


def test_setting_variable_and_workflows_in_step_is_ok(tmp_path):
    """REQ-039 AC1: brief #2410 answer 3."""
    assert row(tmp_path, EVENTS).status == "ok"


def test_without_the_key_and_the_variable_only_the_variable_is_read(tmp_path):
    """REQ-039 AC1: brief #2410 answer 3 (unset: nothing reported; one GET)."""
    root = project(tmp_path, 'execution = "local"\n')
    reads = answers(tmp_path, **{"variable-agk-actions": UNSET})
    assert doctor.actions_setting_result(root, reads, {"execution": "local"}).status == "ok"
    assert [k[0] for k in reads.seen] == ["variable-agk-actions"]


@pytest.mark.parametrize("value", ["events", "off"])
def test_without_the_key_a_variable_other_than_full_differs(tmp_path, value):
    """REQ-039 AC1: brief #2410 answer 3 (absent reads full; naming both, never a value)."""
    root = project(tmp_path, 'execution = "local"\n')
    variable = {"name": "AGK_ACTIONS", "value": value}
    reads = answers(tmp_path, **{"variable-agk-actions": variable})
    res = doctor.actions_setting_result(root, reads, {"execution": "local"})
    assert res.status == "fail"
    assert "setting actions" in res.message and "variable AGK_ACTIONS" in res.message
    assert value not in res.message


def test_without_the_key_a_variable_outside_the_three_is_named(tmp_path):
    """REQ-039 AC1: brief #2410 answer 9 (a typo reads as full, which the absent key also is)."""
    root = project(tmp_path, 'execution = "local"\n')
    reads = answers(tmp_path, **{"variable-agk-actions": {"name": "AGK_ACTIONS", "value": "evnts"}})
    res = doctor.actions_setting_result(root, reads, {"execution": "local"})
    assert res.status == "fail" and "not one of full, events or off" in res.message
    assert "evnts" not in res.message and "differs" not in res.message


@pytest.mark.parametrize(("value", "status"), [("off", "ok"), ("full", "fail"), ("events", "fail")])
def test_without_the_key_a_clean_layout_compares_with_off(tmp_path, value, status):
    """REQ-039 AC1: brief #2410 Q-1555a-1 (absent reads off in a clean-layout project)."""
    text = 'execution = "local"\n[kit]\nlayout = "plugin"\n' + SUPERVISED
    root = project(tmp_path, text)
    reads = answers(tmp_path, **{"variable-agk-actions": {"name": "AGK_ACTIONS", "value": value}})
    res = doctor.actions_setting_result(root, reads, tomllib.loads(text))
    assert res.status == status
    if status == "fail":
        assert "setting actions" in res.message and "variable AGK_ACTIONS" in res.message
        assert value not in res.message


def test_without_the_key_the_variable_full_agrees(tmp_path):
    """REQ-039 AC1: brief #2410 answer 9 (the variable full and the key absent agree)."""
    root = project(tmp_path, 'execution = "local"\n')
    reads = answers(tmp_path, **{"variable-agk-actions": {"name": "AGK_ACTIONS", "value": "full"}})
    assert doctor.actions_setting_result(root, reads, {"execution": "local"}).status == "ok"


def test_without_the_key_an_unreadable_variable_is_cannot_check(tmp_path):
    """REQ-039 AC1: brief #2410 answer 9 (never ok on an unread answer)."""
    root = project(tmp_path, 'execution = "local"\n')
    reads = answers(tmp_path, **{"variable-agk-actions": None})
    res = doctor.actions_setting_result(root, reads, {"execution": "local"})
    assert res.status == "cannot-check" and res.reason == "bad-response"


def test_the_setting_and_the_variable_differ(tmp_path):
    """REQ-039 AC1: brief #2410 answers 3 and 9 (naming both, never a value)."""
    res = row(
        tmp_path, EVENTS, **{"variable-agk-actions": {"name": "AGK_ACTIONS", "value": "full"}}
    )
    assert res.status == "fail"
    assert "setting actions" in res.message and "variable AGK_ACTIONS" in res.message
    assert "full" not in res.message and "events" not in res.message


def test_the_key_set_and_the_variable_unset_differ(tmp_path):
    """REQ-039 AC1: brief #2410 answer 9 (unset reads as full)."""
    res = row(tmp_path, EVENTS, **{"variable-agk-actions": UNSET})
    assert res.status == "fail" and "differ" in res.message


def test_a_variable_outside_the_three_is_named(tmp_path):
    """REQ-039 AC1: brief #2410 answer 9 (a typo: the jobs read it as full)."""
    text = 'execution = "local"\nactions = "full"\n'
    over = {"variable-agk-actions": {"name": "AGK_ACTIONS", "value": "evnts"}, "workflows": flows()}
    res = row(tmp_path, text, **over)
    assert res.status == "fail" and "not one of full, events or off" in res.message
    assert "evnts" not in res.message and "differ" not in res.message


def test_an_organisation_variable_that_applies_is_named(tmp_path):
    """REQ-039 AC1: brief #2410 answer 6 (repository unset: the organisation's applies, verify)."""
    org = {"total_count": 1, "variables": [{"name": "AGK_ACTIONS", "value": "events"}]}
    res = row(tmp_path, EVENTS, **{"variable-agk-actions": UNSET, "organization-variables": org})
    assert res.status == "ok" and "organisation variable AGK_ACTIONS applies" in res.message


def test_an_unreadable_variable_is_cannot_check(tmp_path):
    """REQ-039 AC1: brief #2410 answer 9 (the reason class, never ok)."""
    res = row(tmp_path, EVENTS, **{"variable-agk-actions": None})
    assert res.status == "cannot-check" and res.reason == "bad-response"


@pytest.mark.parametrize(
    ("states", "words"),
    [
        ({}, "2 kit workflows active that the setting turns off"),
        ({"governance": "disabled_manually"}, "1 kit workflow active that the setting turns off"),
        (
            {"governance": "disabled_manually", "proof": "disabled_manually", "merger": "x"},
            "1 kit workflow disabled that the setting keeps",
        ),
    ],
)
def test_a_workflow_out_of_step_is_counted(tmp_path, states, words):
    """REQ-039 AC1: brief #2410 answer 3 (counted, never named)."""
    res = row(tmp_path, EVENTS, workflows=flows(**states))
    assert res.status == "fail" and words in res.message
    assert "governance" not in res.message and "merger" not in res.message


def test_auto_merge_with_a_ruleset_requiring_a_check_is_held(tmp_path):
    """REQ-039 AC1: brief #2410 answer 3 (ADR-0653 decision 3)."""
    text = EVENTS + 'required_checks = ["governance"]\n[flow]\nauto_merge = true\n'
    over = {"rulesets": [{"id": 7, "target": "branch"}], "ruleset-7": RULESET}
    res = row(tmp_path, text, **over)
    assert res.status == "fail" and "held by the ruleset until the owner changes it" in res.message
    plain = row(tmp_path / "b", EVENTS + 'required_checks = ["governance"]\n', **over)
    assert plain.status == "ok"


def test_actions_disabled_for_the_repository_is_said(tmp_path):
    """REQ-039 AC1: brief #2410 answer 3 (no value runs a job)."""
    res = row(tmp_path, EVENTS, **{"actions-permissions": {"enabled": False}})
    assert res.status == "fail" and "no value runs a job" in res.message


def test_a_refused_setting_fails_the_line_by_name(tmp_path):
    """REQ-039 AC1: brief #2410 answer 1 (the reader's refusal, never a value)."""
    res = row(tmp_path, 'execution = "hosted"\nactions = "off"\n')
    assert res.status == "fail" and "setting: actions" in res.message


def test_the_line_is_in_the_report_and_its_fix_names_the_switch():
    """REQ-039 AC1: brief #2410 answer 3 (warn; a session never runs the switch)."""
    severity, _, _, fix = doctor.CHECKS["actions-setting"]
    assert severity == "warn"
    assert "local_mode.py actions" in fix and "session rule 30" in fix


def test_the_kit_workflows_are_the_manifests():
    """REQ-039 AC1: brief #2410 answer 3 (the 8 installed and the kit's own tag check)."""
    manifest = (KIT_ROOT / "kit" / "manifest.json").read_text(encoding="utf-8")
    installed = set(re.findall(r'"\.github/workflows/([^"/]+\.yml)"', manifest))
    assert len(installed) == 8
    assert set(config.KIT_WORKFLOWS) == installed | {"agk-tag.yml"}
    assert set(config.actions_kept("events")) == {"agk-route.yml", "merger.yml"}
    assert config.actions_kept("off") == () and set(config.actions_kept("full")) == installed | {
        "agk-tag.yml"
    }


def test_local_switch_under_events_expects_the_router_and_the_merger(tmp_path):
    """REQ-039 AC1: brief #2410 answer 4 (only what the value turns off is still active)."""
    cfg = {"execution": "local", "actions": "events"}
    reads = answers(tmp_path, workflows=EVENTS_FLOWS)
    assert doctor.local_switch_result(reads, cfg).status == "ok"
    reads = answers(tmp_path / "b", workflows=flows())
    res = doctor.local_switch_result(reads, cfg)
    assert res.status == "fail" and "2 workflows still active" in res.message


def test_local_switch_without_the_key_counts_every_workflow(tmp_path):
    """REQ-039 AC1: brief #2410 answer 7 (absent: no change anywhere)."""
    res = doctor.local_switch_result(answers(tmp_path), {"execution": "local"})
    assert res.status == "fail" and "2 workflows still active" in res.message


# --- answers 5 and 10: the spec, amendment 190 word for word ------------------------------------


def flat(text: str) -> str:
    return " ".join(text.split())


def item(number: int) -> str:
    """The quoted text of amendment 190 item NUMBER, as one line."""
    text = AMENDMENT.read_text(encoding="utf-8").split("## Items", 1)[1]
    block = re.split(rf"(?m)^{number}\. \*\*", text, maxsplit=1)[1]
    block = re.split(r"(?m)^\d+\. \*\*", block, maxsplit=1)[0]
    quoted = flat(block)
    return quoted[quoted.index('"') + 1 : quoted.rindex('"')]


def spec_line(start: str) -> str:
    return next(x for x in SPEC.read_text(encoding="utf-8").splitlines() if x.startswith(start))


def test_rule_15_is_the_approved_text_after_rule_14():
    """REQ-039 AC1: brief #2410 answers 5 and 10 (amendment 190 item 1)."""
    lines = SPEC.read_text(encoding="utf-8").splitlines()
    fifteen = spec_line("15. **Which jobs run.**")
    assert fifteen == item(1)
    assert lines[lines.index(fifteen) - 1].startswith("14. **The tests.**")


@pytest.mark.parametrize(
    ("number", "rule"),
    [
        (2, "7. **A red default branch.**"),
        (3, "8. **What it does not do.**"),
        (4, "1. **The router.**"),
    ],
)
def test_each_sentence_ends_its_rule(number, rule):
    """REQ-039 AC1: brief #2410 answer 5 (amendment 190 items 2, 3 and 4)."""
    assert spec_line(rule).endswith(" " + item(number))


def test_the_tests_line_and_the_contexts():
    """REQ-039 AC1: brief #2410 answer 5 (amendment 190 items 5 and 6; check_specs passes)."""
    text = SPEC.read_text(encoding="utf-8")
    assert item(6) in check_specs.section_lines(text, "Tests")
    blocks = re.findall(r"```\n\s*(- .*?)\n\s*```", AMENDMENT.read_text(encoding="utf-8"))
    lines = check_specs.section_lines(text, "Contexts")
    assert blocks and all(b in lines for b in blocks)
    listed = "; ".join(x.strip().removeprefix("- ") for x in lines if x.strip())
    assert check_specs.contexts_problems(listed) == []


def test_the_kit_maps_the_new_test_to_the_reader_and_the_doctor():
    """REQ-039 AC1: brief #2410 answer 11 (the kit's own agk.toml; the key itself not set)."""
    data = tomllib.loads((KIT_ROOT / "agk.toml").read_text(encoding="utf-8"))
    assert "actions" not in data
    mapped = {
        m["code"]
        for m in data["testing"]["map"]
        if "tests/kit/test_actions_setting.py" in m.get("tests", [])
    }
    assert {"scripts/agk/config.py", "scripts/agk/doctor.py"} <= mapped
