"""Tests of the data pattern catalogue check (SPEC-0075 rule 3; REQ-082 AC1; brief #2667, ADR-1083).

`check_data_patterns.findings(root, files)` checks each topic, `config/data-patterns/<topic>.toml`,
of the layers it is given, the kit's first, then each pack's in use, then the project's own. Each
problem is one line, `rule 3: <path class>: <what> (key: <key>)`, never a value;
`check_playbooks.findings` adds the lines, so the `playbooks` step prints them as `FAIL playbooks:`.
Fixtures in `tmp_path` only: invented data (`example.com`), no network, no model.
"""

from __future__ import annotations

import ast
import subprocess  # nosec B404 - the check run alone, fixed argument lists
import sys
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))

import check_data_patterns as cdp  # noqa: E402
import check_playbooks  # noqa: E402
import packs  # noqa: E402
import playbook_format  # noqa: E402

RULE3 = "rule 3: config/data-patterns/zz-topic.toml"
TOPICS = {
    "tenancy",
    "identity-keys",
    "audit-history",
    "deletion-anonymising",
    "optimistic-versioning",
    "money",
    "time-zones",
    "idempotency-keys",
    "outbox",
    "personal-data",
    "read-models-caches",
    "partitioning-archiving",
}
PROFILES = {"relational", "document", "key-value", "on-device", "vector", "contract"}
HEAD = 'format = 1\ntopic = "zz-topic"\n'
ROW = """
[[patterns]]
id = "zz-one"
text = "Keep one thing in one place"
when = "a small product"
trade_offs = "one more read"
engines = ["relational", "document"]
source = "https://example.com/zz-one (accessed 2026-11-20)"
"""
GOOD = HEAD + ROW


def row(**change: str | None) -> str:
    """ROW with each key of CHANGE set to its (TOML) text, added, or removed when None."""
    lines = []
    for line in ROW.strip().splitlines():
        key = line.split(" = ")[0]
        if key not in change:
            lines.append(line)
        elif (value := change.pop(key)) is not None:
            lines.append(f"{key} = {value}")
    lines += [f"{k} = {v}" for k, v in change.items() if v is not None]
    return "\n" + "\n".join(lines) + "\n"


def write(root: Path, text: str = GOOD, name: str = "zz-topic") -> Path:
    path = root / "config" / "data-patterns" / f"{name}.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def check(root: Path, text: str, name: str = "zz-topic") -> list[str]:
    return cdp.findings(root, [(packs.CORE, write(root, text, name))])


# --- the shipped topics --------------------------------------------------------------------------


def test_ac1_the_kit_ships_the_first_topics_and_each_passes():
    """REQ-082 AC1: SPEC-0075 rule 3 (the first topics, each sourced and dated)."""
    files = packs.files(KIT_ROOT, "data-patterns")
    assert {path.stem for _, path in files} == TOPICS
    assert cdp.findings(KIT_ROOT, files) == []


def test_ac1_the_kit_tree_passes_the_playbooks_step():
    """REQ-082 AC1: SPEC-0075 rule 3 (the kit's own catalogue passes inside the step)."""
    assert not [line for line in check_playbooks.findings(KIT_ROOT) if "data-patterns" in line]


def test_ac1_the_engine_names_are_the_six_profiles():
    """REQ-082 AC1: SPEC-0075 rule 4 (the closed list of profile names)."""
    assert set(cdp.ENGINES) == PROFILES


# --- one topic file ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        GOOD,
        HEAD + row(engines='["vector"]'),
        HEAD + row(source='"Example Standard 1234 (accessed 2026-11-20)"'),
    ],
)
def test_ac1_a_pattern_in_form_has_no_finding(tmp_path, text):
    """REQ-082 AC1: SPEC-0075 rule 3 (a public page, or a standard by title and number, dated)."""
    assert check(tmp_path, text) == []


@pytest.mark.parametrize(
    ("text", "line"),
    [
        ("format = [", "the file is not TOML (key: file)"),
        ('format = 2\ntopic = "zz-topic"\n' + ROW, "format is not 1 (key: format)"),
        ('format = true\ntopic = "zz-topic"\n' + ROW, "format is not 1 (key: format)"),
        ('topic = "zz-topic"\n' + ROW, "a key is missing (key: format)"),
        ("format = 1\n" + ROW, "a key is missing (key: topic)"),
        ('format = 1\ntopic = "zz-wrong"\n' + ROW, "the topic is not the file's name (key: topic)"),
        ("format = 1\ntopic = 7\n" + ROW, "a value has the wrong type (key: topic)"),
        (HEAD + "zz_extra = 1\n" + ROW, "a key is unknown (key: zz_extra)"),
        (HEAD, "a key is missing (key: patterns)"),
        (HEAD + 'patterns = "zz-wrong"\n', "a value has the wrong type (key: patterns)"),
        (HEAD + 'patterns = ["zz-wrong"]\n', "a value has the wrong type (key: patterns)"),
    ],
)
def test_ac1_a_topic_file_out_of_form_fails_naming_the_key(tmp_path, text, line):
    """REQ-082 AC1: SPEC-0075 rule 3 (each problem names the rule, the file and the key)."""
    found = check(tmp_path, text)
    assert f"{RULE3}: {line}" in found
    assert all("zz-wrong" not in f for f in found)


@pytest.mark.parametrize("key", ["id", "text", "when", "trade_offs", "engines", "source"])
def test_ac1_a_pattern_with_a_missing_key_fails_naming_it(tmp_path, key):
    """REQ-082 AC1: SPEC-0075 rule 3 (every key of a pattern is required, its source too)."""
    found = check(tmp_path, HEAD + row(**{key: None}))
    assert found == [f"{RULE3}: a key is missing (key: patterns.{key})"]


@pytest.mark.parametrize("key", ["id", "text", "when", "trade_offs", "source"])
@pytest.mark.parametrize("value", ["true", "7", '["zz-wrong"]', '" "'])
def test_ac1_a_text_key_of_another_type_fails_naming_it(tmp_path, key, value):
    """REQ-082 AC1: SPEC-0075 rule 3 (a `bool`, a number, a list or an empty text is no text)."""
    found = check(tmp_path, HEAD + row(**{key: value}))
    assert found == [f"{RULE3}: a value has the wrong type (key: patterns.{key})"]


@pytest.mark.parametrize(
    ("change", "line"),
    [
        ({"zz_extra": '"zz-wrong"'}, "a key is unknown (key: patterns.zz_extra)"),
        ({"engine": '"zz-wrong"'}, "a key is unknown (key: patterns.engine)"),
        ({"id": '"Zz Wrong"'}, "a value is out of form (key: patterns.id)"),
        ({"text": '"zz\\nzz-wrong"'}, "a value is out of form (key: patterns.text)"),
        ({"engines": '"relational"'}, "a value has the wrong type (key: patterns.engines)"),
        ({"engines": "[]"}, "a value has the wrong type (key: patterns.engines)"),
        ({"engines": "[true]"}, "a value has the wrong type (key: patterns.engines)"),
        (
            {"engines": '["relational", "zz-wrong"]'},
            "an engine names no profile (key: patterns.engines)",
        ),
        (
            {"source": '"https://example.com/zz-wrong"'},
            "a source has no access date or is out of form (key: patterns.source)",
        ),
        (
            {"source": '"https://example.com/zz-wrong (accessed 2026-13-40)"'},
            "a source has no access date or is out of form (key: patterns.source)",
        ),
        (
            {"source": '"zz-wrong said so (accessed 2026-11-20)"'},
            "a source has no access date or is out of form (key: patterns.source)",
        ),
    ],
)
def test_ac1_a_pattern_out_of_form_fails_naming_the_key_never_the_value(tmp_path, change, line):
    """REQ-082 AC1: SPEC-0075 rule 3 (each problem names the rule, the file and the key)."""
    assert check(tmp_path, HEAD + row(**change)) == [f"{RULE3}: {line}"]


def test_ac1_a_line_the_data_guard_flags_fails_without_its_text(tmp_path):
    """REQ-082 AC1: SPEC-0075 rule 3 (a line the data guard flags, never its value)."""
    person = "zz.person" + "@" + "shop-customer.net"
    found = check(tmp_path, HEAD + row(when=f'"ask {person} first"'))
    assert found == [f"{RULE3}: a line holds what the data guard flags EMAIL (key: line)"]


def test_ac1_an_id_used_twice_in_one_file_fails(tmp_path):
    """REQ-082 AC1: SPEC-0075 rule 3 (an id is used once)."""
    found = check(tmp_path, GOOD + ROW)
    assert found == [f"{RULE3}: a pattern id is used twice (key: patterns.id)"]


# --- the layers and the playbooks step -----------------------------------------------------------


def clean(root: Path) -> Path:
    """A clean-layout project, its plugin the kit itself."""
    root.mkdir(parents=True, exist_ok=True)
    (root / "agk.toml").write_text('[kit]\nlayout = "plugin"\n', encoding="utf-8")
    return root


def test_ac1_a_projects_pattern_joins_the_kits(tmp_path):
    """REQ-082 AC1: SPEC-0075 rule 3 (a project adds its own; `Q-DA-1`: the kit's, then its own)."""
    root = clean(tmp_path)
    own = write(root)
    files = packs.files(root, "data-patterns")
    assert {path.stem for _, path in files[:-1]} == TOPICS
    assert files[-1] == (packs.PROJECT, own)
    assert cdp.findings(root, files) == []


def test_ac1_a_project_id_the_kit_already_uses_fails_and_is_never_replaced(tmp_path):
    """REQ-082 AC1: SPEC-0075 rule 3 (an id used twice across the catalogue; `Q-DA-1`)."""
    root = clean(tmp_path)
    write(root, HEAD + row(id='"money-exact-decimal"'))
    line = f"{RULE3}: a pattern id is used twice (key: patterns.id)"
    assert [x for x in check_playbooks.findings(root) if "data-patterns" in x] == [line]


def test_ac1_a_packs_pattern_is_named_by_its_pack_and_may_carry_its_basis(tmp_path):
    """REQ-082 AC1: SPEC-0075 rule 3 with SPEC-0077 rule 3 (a pack's entry has a `basis`)."""
    based = write(tmp_path, HEAD + row(basis='"measured"'))
    assert cdp.findings(tmp_path, [("zz-shop", based)]) == []
    assert cdp.findings(tmp_path, [(packs.PROJECT, based)]) == [
        f"{RULE3}: a key is unknown (key: patterns.basis)"
    ]
    twice = cdp.findings(tmp_path, [(packs.CORE, write(tmp_path)), ("zz-shop", based)])
    assert twice == [
        "rule 3: config/packs/zz-shop: a pattern id is used twice (key: patterns.id)"
    ]


def test_ac1_no_folder_and_a_file_that_is_not_toml_give_no_finding(tmp_path):
    """REQ-082 AC1: brief #2667 answer 5 (a file with another ending is not read)."""
    assert packs.files(tmp_path, "data-patterns") == []
    write(tmp_path).with_name("notes.md").write_text("zz\n", encoding="utf-8")
    assert [path.name for _, path in packs.files(tmp_path, "data-patterns")] == ["zz-topic.toml"]


def test_ac1_the_playbooks_step_fails_on_a_malformed_pattern(tmp_path):
    """REQ-082 AC1: SPEC-0075 rule 3 (`check_playbooks.py` runs the check; the class is closed)."""
    write(tmp_path, HEAD + row(engines='["zz-wrong"]'))
    line = f"{RULE3}: an engine names no profile (key: patterns.engines)"
    proc = subprocess.run(  # nosec B603 - fixed argument list
        [sys.executable, str(KIT_ROOT / "scripts/agk/check_playbooks.py"), "--root", str(tmp_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 1
    assert f"FAIL playbooks: {line}" in proc.stdout and "zz-wrong" not in proc.stdout


def test_ac1_run_alone_the_check_counts_topics_and_patterns(tmp_path):
    """REQ-082 AC1: SPEC-0075 rule 3 (`--root DIR` reads `DIR/config/data-patterns/` only)."""
    script = str(KIT_ROOT / "scripts/agk/check_data_patterns.py")

    def run(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(  # nosec B603 - fixed argument list
            [sys.executable, script, *args], capture_output=True, text=True, check=False
        )

    write(tmp_path)
    proc = run("--root", str(tmp_path))
    assert (proc.returncode, proc.stdout) == (0, "ok data-patterns (1 topics, 1 patterns)\n")
    write(tmp_path, HEAD + row(when=None))
    proc = run("--root", str(tmp_path))
    line = f"FAIL data-patterns: {RULE3}: a key is missing (key: patterns.when)\n"
    assert (proc.returncode, proc.stdout) == (1, line)
    assert run("--zz").returncode == 2


def test_ac1_the_source_pattern_is_the_gates_one():
    """REQ-082 AC1: brief #2667 answer 1 (a URL and date, as `playbook_format.GATE_SOURCE`)."""
    assert cdp.SOURCE.pattern == playbook_format.GATE_SOURCE.pattern


def test_ac1_the_script_imports_only_the_standard_library_common_and_the_guard():
    """REQ-082 AC1: SPEC-0075 rule 3 (no network module; the guard is the rule's own line scan)."""
    text = (KIT_ROOT / "scripts" / "agk" / "check_data_patterns.py").read_text(encoding="utf-8")
    names = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add((node.module or "").split(".")[0])
    assert names - set(sys.stdlib_module_names) == {"common", "guard"}
    assert not names & {"socket", "urllib", "http", "subprocess"}
