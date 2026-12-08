"""Tests of the declared modules (SPEC-0038 rule 5, amendment 301; REQ-045; brief #2360, ADR-0975).

A project adds shipped playbooks to its work type in one setting, `[delivery] modules`, so a mobile
app that records voice and summarises it is `mobile` plus `voice-agent` and `ai-feature`, with no
derived playbook. Their gates, evidence and grill items compose after the work type's own modules
and before the playbook, each once at its first place; every bad list is refused naming
`delivery.modules`, never a value. Fixtures in `tmp_path` only: invented data, no network.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import check_playbooks
import doctor
import grill
import playbook_format
import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
SHIPPED = KIT_ROOT / "config" / "playbooks"
BASE_TOML = 'mode = "init"\nversion = "9.9.9"\ninstalled = "2020-01-02"\ndefault_branch = "main"\n'
REFUSED = "the [delivery] table is refused (setting: delivery.modules)"


def project(root: Path, delivery: str) -> Path:
    """A project with every shipped playbook and one `[delivery]` table."""
    shutil.copytree(SHIPPED, root / "config" / "playbooks")
    (root / "agk.toml").write_text(BASE_TOML + "\n[delivery]\n" + delivery, encoding="utf-8")
    return root


def gate_ids(root: Path, name: str) -> list[str]:
    return [g["id"] for g in playbook_format.load(SHIPPED / f"{name}.toml")["gates"]]


def composed_ids(root: Path) -> list[str]:
    path = playbook_format.selected(root)
    assert path is not None
    gates, _, problems = check_playbooks.composed(path, root)
    assert problems == [], problems
    return [g["id"] for g in gates]


def test_declared_modules_compose_after_the_work_type_in_order(tmp_path):
    """Answers 2 and 8: `mobile` with `voice-agent` and `rag-app` takes all three gate lists."""
    root = project(tmp_path, 'work_type = "mobile"\nmodules = ["voice-agent", "rag-app"]\n')
    assert playbook_format.declaration(root) == ("mobile", [])
    assert playbook_format.declared_modules(root) == ["voice-agent", "rag-app"]
    ids = composed_ids(root)
    voice, rag, mobile = (gate_ids(root, n) for n in ("voice-agent", "rag-app", "mobile"))
    assert all(i in ids for i in voice + rag + mobile)
    assert len(ids) == len(set(ids))  # each gate once
    first = {i: ids.index(i) for i in ids}
    only_voice = [i for i in voice if i not in mobile]
    only_rag = [i for i in rag if i not in mobile + voice]
    assert max(first[i] for i in only_voice) < min(first[i] for i in only_rag)  # the list's order


def test_the_evidence_of_a_declared_module_is_taken(tmp_path):
    """Answer 2: the module's evidence items come with its gates."""
    root = project(tmp_path, 'work_type = "mobile"\nmodules = ["voice-agent"]\n')
    path = playbook_format.selected(root)
    _, evidence, _ = check_playbooks.composed(path, root)
    module = playbook_format.load(SHIPPED / "voice-agent.toml")["evidence"]
    assert all(e in evidence for e in module)


def test_without_modules_the_composition_is_as_before(tmp_path):
    """Answer 5: an empty list, or none, composes exactly what the work type composed before."""
    plain = project(tmp_path / "a", 'work_type = "mobile"\n')
    empty = project(tmp_path / "b", 'work_type = "mobile"\nmodules = []\n')
    assert playbook_format.declared_modules(plain) == []
    assert composed_ids(plain) == composed_ids(empty)
    assert "voice-agent" not in {g for g in composed_ids(plain)}


def test_another_playbook_checked_takes_no_declared_module(tmp_path):
    """Decision: the declared modules compose into the declared playbook only, so the check of every
    other shipped playbook reads as before."""
    root = project(tmp_path, 'work_type = "mobile"\nmodules = ["voice-agent"]\n')
    before = project(tmp_path / "b", 'work_type = "mobile"\n')
    path, other = root / playbook_format.FOLDER / "web-app.toml", before / playbook_format.FOLDER
    assert (
        check_playbooks.composed(path, root)[0]
        == check_playbooks.composed(other / "web-app.toml", before)[0]
    )


def test_a_module_the_playbook_names_is_taken_once_at_the_playbooks_place(tmp_path):
    """Answer 7: a module the playbook names and the project declares is one layer."""
    root = project(tmp_path, 'work_type = "mobile"\nmodules = ["voice-agent"]\n')
    mobile = root / playbook_format.FOLDER / "mobile.toml"
    mobile.write_text('modules = ["voice-agent"]\n' + mobile.read_text(encoding="utf-8"))
    layers, problems = check_playbooks._layers(mobile, root)
    assert problems == []
    titles = [layer.get("work_type") for layer in layers]
    assert titles.count("voice-agent") == 1


def test_the_grill_takes_a_declared_modules_items(tmp_path):
    """Answer 2: the declared module's grill items follow the work type's, each once."""
    root = project(tmp_path, 'work_type = "mobile"\nmodules = ["ai-feature"]\n')
    ids = [item[0] for item in grill.composed(root, None)]
    module = [i[0] for i in playbook_format.grill_items(SHIPPED / "ai-feature.toml")]
    assert module and all(i in ids for i in module)
    assert len(ids) == len(set(ids))
    assert ids.index("inspiration") < ids.index(module[0])
    plain = project(tmp_path / "b", 'work_type = "mobile"\n')
    assert not set(module) & {item[0] for item in grill.composed(plain, None)}


@pytest.mark.parametrize(
    "delivery",
    [
        'work_type = "mobile"\nmodules = ["zz-not-shipped"]\n',
        'work_type = "mobile"\nmodules = ["mobile"]\n',
        'work_type = "mobile"\nmodules = ["voice-agent", "voice-agent"]\n',
        'work_type = "mobile"\nmodules = "voice-agent"\n',
        'work_type = "mobile"\nmodules = ["voice-agent", 7]\n',
        'modules = ["voice-agent"]\n',
        'work_type = "mobile"\nmodules = ["default"]\n',
    ],
    ids=[
        "not-shipped",
        "the-work-type",
        "repeat",
        "not-a-list",
        "not-strings",
        "no-work-type",
        "base",
    ],
)
def test_a_bad_module_list_is_refused_naming_the_setting(tmp_path, delivery):
    """Answer 3: each refusal names `delivery.modules`, never the value."""
    root = project(tmp_path, delivery)
    work_type, found = playbook_format.declaration(root)
    assert work_type is None
    assert found == [f"rule 5: agk.toml: {REFUSED}"], found
    assert "zz-not-shipped" not in found[0] and "voice-agent" not in found[0]
    assert playbook_format.declared_modules(root) == []
    lines = check_playbooks.findings(root, [])
    assert f"rule 5: agk.toml: {REFUSED}" in lines


def test_a_module_that_names_modules_is_refused(tmp_path):
    """Answer 3: rule 23, a declared module may not name modules."""
    root = project(tmp_path, 'work_type = "mobile"\nmodules = ["rag-app"]\n')
    rag = root / playbook_format.FOLDER / "rag-app.toml"
    rag.write_text('modules = ["voice-agent"]\n' + rag.read_text(encoding="utf-8"))
    assert playbook_format.declaration(root) == (None, [f"rule 5: agk.toml: {REFUSED}"])


def test_another_key_of_delivery_is_still_refused(tmp_path):
    """Answer 1: `modules` is the one key added; any other is refused as before."""
    root = project(tmp_path, 'work_type = "mobile"\nzz_other = []\n')
    assert playbook_format.declaration(root)[1] == [
        "rule 5: agk.toml: `[delivery]` holds another key (setting: delivery)"
    ]


def test_doctor_prints_the_modules_line_or_nothing(tmp_path):
    """Answer 4: one `modules:` line under the work type line, none when the list is empty."""
    root = project(tmp_path, 'work_type = "mobile"\nmodules = ["voice-agent", "rag-app"]\n')
    assert doctor.modules_lines(root) == ["modules: voice-agent, rag-app"]
    plain = project(tmp_path / "b", 'work_type = "mobile"\nmodules = []\n')
    assert doctor.modules_lines(plain) == []
    bad = project(tmp_path / "c", 'work_type = "mobile"\nmodules = ["zz-not-shipped"]\n')
    assert doctor.modules_lines(bad) == []  # the work type line fails, naming the setting
    assert doctor.work_type_line(bad)[1] is True


def test_the_setting_is_listed_and_written_commented():
    """Answer 1: `config.TABLE_KEYS` lists the key; the template writes it commented."""
    import config

    assert "modules" in config.TABLE_KEYS["delivery"]
    template = (KIT_ROOT / "kit" / "templates" / "agk.toml").read_text(encoding="utf-8")
    assert "# modules = []" in template
