"""`/agk:ground`: the rule set grounded by the existing tools (brief #2094, ADR-0875; REQ-037).

The skill builds no measure and no cutter: it names `rules.py`, `core_audit.py`, `metrics.py`,
the drift audit and the steward's commands, sorts every rule into five classes and cuts only by a
plan the owner said yes to, applied by `rules.py consolidate --apply`. These tests hold its front
matter, the commands it names, the steward's guard on every form of them, its row of the steward's
table, a plan written as it says on an invented tree, the kit-finding split in a project and its
signal of use. Invented data only (example.com); no network, no model.
"""

from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "ground" / "SKILL.md"
sys.path.insert(0, str(ROOT / "scripts" / "agk"))
sys.path.insert(0, str(ROOT / ".claude" / "hooks"))

from test_guard_plugin_forms import CLEAN, allowed, decision, make_project  # noqa: E402
from test_metrics_signals import MIXED, Recorder  # noqa: E402
from test_metrics_signals import lines as signal_section  # noqa: E402
from test_metrics_signals import project as signals_project  # noqa: E402
from test_rules_consolidate import git, plan_hash, run, write  # noqa: E402
from test_rules_consolidate import project as rules_project  # noqa: E402

CALL = re.compile(r'^\s*python3 "\$\{CLAUDE_PLUGIN_ROOT\}/scripts/agk/(\w+\.py)"(.*)$', re.M)
KIT_CALL = re.compile(r"^\s*python3 scripts/agk/(\w+\.py)(.*)$", re.M)
CLASSES = ("checkable", "judgement", "duplicate", "unused", "contradicting")
NAMED = (
    '/rules.py" budget',
    '/rules.py" consolidate --plan',
    '/rules.py" dropped --since',
    '/rules.py" consolidate --plan --root',
    '/rules.py" consolidate --apply --hash',
    "python3 scripts/agk/core_audit.py --since",
    '/metrics.py" --signals',
    "agk-drift-audit",
    "`EXPECTED`",
    '/steward_owner.py" ask',
    '/steward_owner.py" park',
    '/steward_owner.py" file-brief',
    '/steward_evidence.py" triage',
    '/steward.py" record --kind Note',
    "config/rule-plan.txt",
    "kit/manifest.json",
)


def text() -> str:
    return SKILL.read_text(encoding="utf-8")


def calls() -> list[tuple[str, str]]:
    return [(m[1], m[2].strip()) for m in CALL.finditer(text())]


def test_req037_the_skill_has_its_front_matter_and_the_licence():
    head, _, body = text().partition("---\n")[2].partition("---\n")
    fields = dict(line.split(": ", 1) for line in head.strip().splitlines())
    assert fields["name"] == "ground"
    assert fields["description"] and "\n" not in fields["description"]
    assert fields["disable-model-invocation"] == "true"
    assert "SPDX-License-Identifier: LicenseRef-AGK-Proprietary" in body.split("-->")[0]
    assert "# /agk:ground" in body


def test_req037_the_skill_names_each_existing_command_and_the_five_classes():
    body = text()
    for named in NAMED:
        assert named in body, named
    for name in CLASSES:
        assert f"**{name}**" in body, name
    # core_audit.py is kit-only (config/kit-only.txt, Q-680-6): no plugin form reaches a project
    assert "${CLAUDE_PLUGIN_ROOT}/scripts/agk/core_audit.py" not in body
    assert "cannot-check (kit-only: core_audit)" in body
    filing = [args.split() for script, args in calls() if args.startswith("file-brief")]
    assert len(filing) == 1 and {"--said", "--at", "--name"} <= set(filing[0])  # above auto_file
    assert 'execution = "local"' in body and "unknown (setting: execution)" in body
    for script, _ in calls() + [(m[1], "") for m in KIT_CALL.finditer(body)]:
        assert (ROOT / "scripts" / "agk" / script).is_file(), script


@pytest.mark.parametrize("layout", ["installed", "plugin"])
def test_req037_the_steward_guard_allows_every_command_the_skill_names(tmp_path, layout):
    root = make_project(tmp_path, "" if layout == "installed" else CLEAN, layout == "installed")
    found = calls()
    assert len(found) >= 12
    for script, args in found:
        if layout == "installed":
            (root / "scripts" / "agk" / script).write_text("print('x')\n", encoding="utf-8")
            command = f"python3 scripts/agk/{script} {args}"
        else:
            command = f'python3 "{ROOT}/scripts/agk/{script}" {args}'
        assert allowed(decision("steward_guard.py", root, command)), (layout, command)


def test_req037_the_stewards_table_names_the_skill_for_the_step():
    from steward_evidence import skill_line

    assert skill_line(ROOT, "grounding the rules") == "skill: `ground`"


def test_req037_a_plan_written_as_the_skill_says_lowers_the_counts(tmp_path):
    """Steps 3 and 5: rows in the plan's own format; `--plan` twice gives one hash; `--apply`."""
    plan = "# grounding 2026-11-28\nconfig/session-rules.md 2 retire scripts/agk/check_x.py\n"
    root = rules_project(tmp_path, plan=plan)
    first, second = run(root, "--plan"), run(root, "--plan")
    assert first.returncode == 0, first.stdout + first.stderr
    assert plan_hash(first.stdout) == plan_hash(second.stdout)
    counts = {
        x.split(":")[0]: x for x in first.stdout.splitlines() if x[:7] in ("before:", "after: ")
    }
    words = {k: int(re.search(r"(\d+) words", v)[1]) for k, v in counts.items()}
    assert words["after"] < words["before"]
    applied = run(root, "--apply", "--hash", plan_hash(first.stdout))
    assert applied.returncode == 0, applied.stdout + applied.stderr
    assert "2. Retired: enforced by `scripts/agk/check_x.py`" in (
        root / "config" / "session-rules.md"
    ).read_text(encoding="utf-8")


def test_req037_a_moved_branch_changes_the_hash_and_apply_refuses_it(tmp_path):
    """Answer 5: the default branch moves between packet and apply."""
    plan = "config/session-rules.md 2 retire scripts/agk/check_x.py\n"
    root = rules_project(tmp_path, plan=plan)
    old = plan_hash(run(root, "--plan").stdout)
    write(root, "config/rule-plan.txt", plan + "config/session-rules.md 3 guide\n")
    git(root, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qam", "moved")
    assert plan_hash(run(root, "--plan").stdout) != old
    assert run(root, "--apply", "--hash", old).returncode != 0


def test_req037_in_a_project_a_row_on_a_kit_file_is_a_kit_finding(tmp_path):
    """Answer 4: the files the plugin's kit/manifest.json lists go to the kit by triage."""
    from steward_guard import kit_paths

    root = make_project(tmp_path, CLEAN)
    listed = kit_paths(str(root))[0]
    rows = ["config/session-rules.md 2 guide", "docs/rules/team.md 1 guide"]
    kit = [r for r in rows if r.split()[0] in listed]
    assert kit == ["config/session-rules.md 2 guide"]
    assert "agk-kit-defect" in text() and "verbatim" in text()


def test_req037_the_signal_of_use_is_a_comment_row_of_the_note(tmp_path):
    import metrics

    path = ROOT / "config" / "signals.d" / "0875.toml"  # brief #2646: one file per row
    row = tomllib.loads(path.read_text(encoding="utf-8"))["signal"][0]
    assert row["id"] == "ground-run"
    assert (row["feature"], row["kind"]) == ("ADR-0875", "comment")
    pattern = re.compile(row["pattern"])
    note = "Note: grounding 2026-11-28: 15691 to 15100 words, 194 to 180 rule lines"
    assert pattern.search(note) and not pattern.search("Note: a grounding wire")
    assert note.split(": ", 1)[1].startswith("grounding") and "Note: grounding <date>" in text()
    out = signal_section(signals_project(tmp_path), Recorder(MIXED))
    assert not out[0].startswith("signals: refused")
    assert metrics.SIGNAL_KINDS[1] == "comment"


def test_req037_no_kit_script_but_rules_py_writes_the_plan():
    """Answer 7: the class stays closed."""
    namers = sorted(
        p.relative_to(ROOT).as_posix()
        for folder in ("scripts", ".claude/hooks")
        for p in (ROOT / folder).rglob("*.py")
        if "rule-plan.txt" in p.read_text(encoding="utf-8")
    )
    assert namers == ["scripts/agk/rules.py"]


def test_req037_each_drift_case_becomes_a_test_in_the_cut(tmp_path):
    """Brief #2099 answer 6 (ADR-0874): the drift-case step names its two forms and its sources."""
    skill = text()
    head = "## 6. Drift cases become tests"
    assert head in skill and skill.index(head) < skill.index("## 7. Re-measure")
    step = skill.split(head, 1)[1].split("\n## ", 1)[0]
    for name in ("`dropped`", "`Lesson:`", "`EXPECTED`", "tests/kit/test_role_commands.py"):
        assert name in step, name
    assert "evals/rubric.toml" in step and 'source = "ADR-' in step
    assert "agk-kit-defect" in step and "SPEC-0077 rule 9" in step
    assert "the note of step 7" in skill


def test_req037_the_signal_of_the_cut_is_a_commit_row():
    """Brief #2099 (ADR-0874): `rule-diet-cut` counts the cut pull requests merged."""
    path = ROOT / "config" / "signals.d" / "0874.toml"  # brief #2646: one file per row
    row = tomllib.loads(path.read_text(encoding="utf-8"))["signal"][0]
    assert row["id"] == "rule-diet-cut"
    assert (row["feature"], row["kind"]) == ("ADR-0874", "commit")
    pattern = re.compile(row["pattern"])
    assert pattern.search("Rule diet cut: the conductor's page (#2200)")
    assert not pattern.search("A rule for the diet")


# --- brief #2130 (ADR-0882): the skill's own steward_owner.py lines run as written ---------------

FILL = {  # each placeholder of a steward_owner.py line and the invented value it takes
    "Q-<grounding issue>-<n>": "Q-7-1",
    "<grounding pull request>": "7",
    "ASK.md": "ASK.md",
    "PACKET.md": "PACKET.md",
    "BRIEF.md": "BRIEF.md",
    "SAID.txt": "SAID.txt",
    "YYYY-MM-DD": "2026-11-28",
    "YYYY-MM-DDTHH:MM:SSZ": "2026-11-28T03:02:42Z",
    "N": "7",
    "NAME": "grounding",
}
PLACEHOLDER = re.compile(
    r"Q-<[^>]+>-<[^>]+>|<[^>]+>|YYYY[-\dA-Z:]*|(?<![-\w])[A-Z][A-Z_]*(?:\.\w+)?(?![-\w])"
)


def filled(args: str) -> list[str]:
    """ARGS with each placeholder replaced by FILL; one FILL has not is a failure naming it."""

    def value(found: re.Match) -> str:
        assert found[0] in FILL, f"a placeholder the line test cannot fill: {found[0]}"
        return FILL[found[0]]

    return re.findall(r'"[^"]*"|\S+', PLACEHOLDER.sub(value, args))


def owner_lines() -> list[list[str]]:
    found = [args for script, args in calls() if script == "steward_owner.py"]
    return [[x.strip('"') for x in filled(args)] for args in found]


@pytest.fixture
def owner(tmp_path, monkeypatch):
    """`steward_owner.main` in a project at TMP_PATH with a recorded `gh` double (no network)."""
    import steward_owner
    from test_steward_owner_question import GitHub

    (tmp_path / "agk.toml").write_text('default_branch = "main"\n', encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(steward_owner, "repo_root", lambda: tmp_path)
    monkeypatch.setattr(steward_owner.session, "repo_name", lambda root: "acme/widgets")
    monkeypatch.setattr(
        steward_owner.steward, "record", lambda r, kind, text, gh: (0, ["recorded"])
    )
    gh = GitHub([])
    monkeypatch.setattr(steward_owner.session, "gh", gh)
    return steward_owner, gh


def test_req037_each_steward_owner_line_of_the_skill_parses(owner, monkeypatch, capsys):
    """Answer 2: every `steward_owner.py` line takes the script's arguments (no usage error)."""
    steward_owner, _ = owner
    lines = owner_lines()
    assert {x[0] for x in lines} >= {"ask", "park", "file-brief"}

    def outside():
        raise steward_owner.CheckError("not a project")

    monkeypatch.setattr(steward_owner, "repo_root", outside)
    for argv in lines:
        try:
            code = steward_owner.main(argv)  # parsed, then stopped before any read: exit 3
        except SystemExit:
            pytest.fail(f"usage error on the skill's line {argv}: {capsys.readouterr().err}")
        assert code == 3, argv


def test_req037_the_skills_owner_ask_runs_as_written(owner, capsys):
    """Answers 1 and 5: the ask passes the packet and a Q id the script takes, and posts."""
    from test_steward_owner_question import PACKET, SHORT

    steward_owner, gh = owner
    asks = [x for x in owner_lines() if x[0] == "ask"]
    assert len(asks) == 1, asks
    argv = asks[0]
    values = dict(zip(argv[1::2], argv[2::2], strict=False))
    Path(values["--file"]).write_text(SHORT + "\n", encoding="utf-8")
    Path(values.get("--packet", "PACKET.md")).write_text(PACKET + "\n", encoding="utf-8")
    code = steward_owner.main(argv)
    out = capsys.readouterr()
    assert code == 0 and "refused" not in out.out + out.err, (argv, out.out + out.err)
    assert gh.posted() and gh.posted()[0].startswith("Question: Q-7-1 for the maintainers: ")
