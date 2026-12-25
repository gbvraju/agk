"""The round-the-clock task texts ship as templates (brief #1117, ADR-0477; REQ-039).

`kit/templates/runtime/` holds the texts of the conductor, launcher and builder tasks a project
sets up in its own runtime, and one README; `docs/guides/getting-started.md` names each of them.
The kit installs and starts none of them (answer 3). Reads tracked files only; no network."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = "kit/templates/runtime"
TEXTS = ("conductor.txt", "launcher.txt", "builder.txt")
FILES = (*TEXTS, "README.md")
PATHS = (
    "kit/templates/runtime/conductor.txt",
    "kit/templates/runtime/launcher.txt",
    "kit/templates/runtime/builder.txt",
    "kit/templates/runtime/README.md",
)
GUIDE = ROOT / "docs" / "guides" / "getting-started.md"

# Answer 1: no repository name, no person's name, no date, no scheduled-task id.
NOT_GENERIC = [
    r"gbvraju",
    r"github\.com/(?!<owner>/<repo>)\S",
    r"\b(?!scripts/)[\w.-]+/agk(?![\w/-])",
    r"\b20\d\d-\d\d-\d\d\b",
    r"\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*\b",
    r"\b\d{1,2}:\d\d ?(?:IST|UTC|Z)\b",
    r"\btrig_\w+",
    r"(?<![\w`])@[A-Za-z][\w-]+",
    r"\bco-owner\b",
]


def text(name: str) -> str:
    return (ROOT / RUNTIME / name).read_text(encoding="utf-8")


def test_a_the_four_templates_exist_and_the_readme_lists_the_three_texts():
    """REQ-039: answer 4 (a): the four files, listed by the folder's README."""
    for name in FILES:
        assert (ROOT / RUNTIME / name).is_file(), name
    readme = text("README.md")
    for name in TEXTS:
        assert f"`{name}`" in readme, name


def test_a_the_kit_installs_none_of_them():
    """REQ-039: answer 3: nothing is installed or started by the kit; the texts stay kit-side."""
    manifest = json.loads((ROOT / "kit" / "manifest.json").read_text(encoding="utf-8"))
    listed = [
        *manifest["verbatim"],
        *manifest["experimental"],
        *manifest["templates"],
        *manifest["templates"].values(),
        *manifest["adopt"]["templates"].values(),
    ]
    assert not [p for p in listed if p.startswith(RUNTIME)]


def test_b_no_template_names_a_repository_a_person_or_a_date():
    """REQ-039: answer 4 (b): every text is generic, with `<owner>/<repo>` placeholders."""
    for name in FILES:
        body = text(name)
        for pattern in NOT_GENERIC:
            assert not re.search(pattern, body), (name, pattern)
    for name in TEXTS:
        assert "<owner>/<repo>" in text(name), name


def test_b_the_check_catches_a_named_repository_a_date_and_a_handle():
    """REQ-039: answer 4 (b): the patterns of the check refuse invented specific text."""
    for bad in (
        "Repository: example-org/agk.",
        "clone https://github.com/example-org/demo",
        "(owner, 2030-01-02 09:00)",
        "as on 3 Nov",
        "ping @example-person",
        "fire trig_0123abc",
    ):
        assert any(re.search(p, bad) for p in NOT_GENERIC), bad
    assert not any(re.search(p, "Repository: <owner>/<repo>.") for p in NOT_GENERIC)


def test_c_the_builder_text_carries_every_rule_by_its_first_words():
    """REQ-039: answer 4 (c): LIFETIME, hand-over, final lines, maintainers, the tiers."""
    body = text("builder.txt")
    for words in (
        "LIFETIME",
        "HANDING OVER",
        "Report: <head> handing over:",
        "FINAL LINES",
        "Merged-by: ",
        "for the maintainers",
        "TOKEN RULE",
        "Secret-scan: deferred to CI",
        "ESCALATION",
        "LEAN READING",
        "LOCAL MODE",  # brief #1713 (ADR-0713)
    ):
        assert words in body, words
    tier = [ln for ln in body.splitlines() if ln.startswith("Tier:")]
    assert len(tier) == 1 and "strongest" in tier[0] and "mid" in tier[0], tier
    for kind in ("design", "build", "small", "mechanical"):
        assert kind in tier[0], kind


def test_c_the_launcher_and_conductor_texts_keep_their_rules():
    """REQ-039: answer 1: the launcher's steps and the conductor's placeholder for its long run."""
    launcher = text("launcher.txt")
    for words in ("kind --brief N", "Capacity:", "Started: cb", "agk:handover"):
        assert words in launcher, words
    assert "REST only" in launcher
    conductor = text("conductor.txt")
    assert ".claude/agents/conductor.md" in conductor


def test_d_the_guide_names_every_template_and_both_ways_to_wait():
    """REQ-039: answer 4 (d) and answer 2: the section, each template, foreground and background."""
    guide = GUIDE.read_text(encoding="utf-8")
    assert "Running around the clock" in guide
    section = guide.split("Running around the clock", 1)[1].split("\n8. ", 1)[0]
    assert PATHS == tuple(f"{RUNTIME}/{name}" for name in FILES)
    for path in PATHS:
        assert path in section, path
    for words in ("foreground", "background", "for the maintainers", "/agk:launch"):
        assert words in section, words
    assert "30 minutes" in section and "12 hours" in section


# Brief #1202 (ADR-0510): the texts match the running autopilot.


def last_paragraph(name: str) -> str:
    return [p for p in text(name).strip().split("\n\n") if p.strip()][-1]


def test_1202_a_the_conductor_text_holds_no_long_run_placeholder():
    """REQ-039: brief #1202 answer 4 (a): the `<long-run rules>` line is replaced by the rules."""
    conductor = text("conductor.txt")
    assert "<long-run rules>" not in conductor
    assert not [ln for ln in conductor.splitlines() if ln.strip() == "<long-run rules>"]
    readme = text("README.md")
    assert "<long-run rules>" not in readme


def test_1202_b_the_conductor_starts_builders_within_the_limits():
    """REQ-039: brief #1202 answer 4 (b), as brief #1391 (ADR-0589) moved the starts: the
    launcher, the supervisor in CI mode, starts every builder by kind within the capacity; the
    conductor is one review job and keeps its owner asks and the merger."""
    launcher = text("launcher.txt")
    for words in (
        "<mid builder task>",
        "<strongest builder task>",
        "kind: small",
        "Session name: cb<brief>[<build letter>]. Item: brief #<brief>[ build (<x>)].",
        "Capacity:",
        "cb<brief>r",
        "agk:handover",
        "45 minutes",
    ):
        assert words in launcher, words
    conductor = text("conductor.txt")
    for words in ("Owner needed:", "<plan issue>", "merger.yml", "one pass, then end"):
        assert words in conductor, words


def test_1202_c_the_conductor_may_fire_only_the_builder_tasks():
    """REQ-039: brief #1202 answer 4 (c), narrowed by brief #1391 (ADR-0589): the conductor's
    review job fires no scheduled task at all."""
    last = last_paragraph("conductor.txt")
    assert "never create, change or delete a scheduled task; fire no scheduled task" in last, last
    assert "conductor task" not in last


def test_1202_d_the_launcher_is_the_backup_at_45_minutes():
    """REQ-039: brief #1202 answer 4 (d) and answer 2: 45 minutes of silence, not 90; the
    launcher is still the backup for a builder that ended without a line (ADR-0589)."""
    launcher = text("launcher.txt")
    assert "45 minutes" in launcher
    assert "90 minutes" not in launcher
    assert "backup" in launcher
    for words in ("<mid builder task>", "<strongest builder task>", "<conductor task>"):
        assert words in launcher, words


def test_2616_the_launcher_s_build_and_fix_steps_say_one_short_job():
    """REQ-071: brief #2616 answer 1 (b), step 4's fired build ends with the short-job words, as
    step 5 says them for a fix (ADR-1067)."""
    lines = text("launcher.txt").splitlines()
    steps = {x.split(".", 1)[0]: x for x in lines if x[:2] in ("4.", "5.")}
    assert steps["4"].startswith("4. `job: build") and steps["5"].startswith("5. `job: fix")
    words = "One short job: build it to tests green and ready for review, push, post Report and end"
    assert words + "." in steps["4"]
    assert "one short job" in steps["5"]


def test_1202_e_the_builder_text_carries_the_running_rules():
    """REQ-039: brief #1202 answer 4 (e) and answer 2: hand-over, CI red, Finishes, testing map."""
    body = text("builder.txt")
    for words in (
        "Before you start work on an open pull request",
        "On a red `governance` or `proof` on your head",
        "Finishes: #<N>",
        "[[testing.map]]",
        "On an `Answer:`, `Correction:` or `Maintainer answer:`",
        "a merge of main without a conflict, a status or body fix",
    ):
        assert words in body, words
    kit_only = "Kit repository only (where kit/agk-kit.mk exists):"
    assert body.count(kit_only) == 1, kit_only
    tail = body.split(kit_only, 1)[1]
    release = "changelog_fragments.py accept --comments <file>"  # brief #1706 (ADR-0710)
    for words in ("ALWAYS ALSO", release, "kit_hashes.py", "changelog.d"):
        assert words in tail, words
        assert words not in body.split(kit_only, 1)[0], words
    assert "RELEASE EXCEPTION" not in body  # brief #1706: no session edits a Status line by hand
    assert "you never edit a Status line" in tail


def test_1202_f_the_readme_and_guide_say_the_launcher_is_the_backup():
    """REQ-039: brief #1202 answer 3, as brief #1391 (ADR-0589) changed it: the launcher is the
    supervisor in CI mode and the backup for a silent builder."""
    readme = text("README.md")
    assert "supervisor" in readme and "backup" in readme  # brief #1391 (ADR-0589)
    guide = GUIDE.read_text(encoding="utf-8")
    section = guide.split("Running around the clock", 1)[1].split("\n8. ", 1)[0]
    assert "is the supervisor in CI mode" in section and "backup" in section


# Brief #1713 (ADR-0713): in local mode the ready report carries its own evidence record.

HOSTED_GATE = "CI's governance and proof on the head are the gate."
LOCAL_REPORTS = (
    "`Report: <head> ready for review`",
    "`Report: <head> fix list applied`",
    "`Report: <head> merge of main`",
    "`Report: <head> CI fix`",
)


def local_paragraph() -> str:
    paragraphs = [p for p in text("builder.txt").split("\n\n") if p.startswith("LOCAL MODE")]
    assert len(paragraphs) == 1, len(paragraphs)
    return paragraphs[0]


def test_1713_a_the_local_paragraph_names_the_record_and_the_evidence_lines():
    """REQ-039: brief #1713 answer 1: when local mode applies, and what each report carries."""
    body = local_paragraph()
    for words in (
        "`execution: local`",
        "`Local mode since`",
        "--record --body <body file>",
        "evidence.py push --branch <branch>",
        "`Evidence:`",
        "`Local evidence: <head> ...`",
        "evidence.py post --pr <n> --head <sha>",
        "`record comment <id>`",
        "--name heavy --session <session name>",
        *LOCAL_REPORTS,
    ):
        assert words in body, words
    assert "--record <" not in body  # no FILE: the record goes to the shared folder and the note


def test_1713_b_the_hosted_gate_is_unchanged_and_local_mode_has_its_own():
    """REQ-039: brief #1713 answer 2: hosted text word for word; the local gate in the paragraph."""
    body = text("builder.txt")
    assert body.count(HOSTED_GATE) == 1, HOSTED_GATE
    small = [p for p in body.split("\n\n") if p.startswith("TESTS ON A SMALL MACHINE")]
    assert len(small) == 1 and small[0].rstrip().endswith(HOSTED_GATE), small
    local = local_paragraph()
    assert "the record and the conductor's evidence check are the gate (session rule 30)" in local
    assert HOSTED_GATE not in local


def test_1713_c_every_command_resolves_through_the_kit_and_no_setting_lowers_it():
    """REQ-039: brief #1713 answer 3: `[kit] layout` resolves each command; `pr_mode`,
    `review_mode` and `[governance] level` leave the step unchanged, so none is named."""
    body = local_paragraph()
    commands = re.findall(r"`(python3 [^`]+)`", body)
    assert len(commands) >= 3, commands
    for command in commands:
        for part in command.split(" -- "):
            if part.startswith("python3 "):
                assert part.startswith("python3 <kit>/"), command
    for setting in ("pr_mode", "review_mode", "governance", "level", "flow", "auto_merge"):
        assert not re.search(rf"\b{setting}\b", body.replace("governance and proof", "")), setting


def test_1713_d_the_edge_cases_each_have_their_line():
    """REQ-039: brief #1713 answers 3 and 4: a refused setting, gitleaks missing (Q-1713-2),
    a dirty tree, a later push, a failed step and a `Final:`-only fix list."""
    body = local_paragraph()
    for words in (
        "(setting: execution)",
        "`gitleaks version` fails",
        "for the maintainers",
        "never a record of a dirty tree",
        "any push after the report needs a new record",
        "never post a failed record as ready",
        "only content is a `Final:` line",
    ):
        assert words in body, words


def test_1879_a_final_only_fix_list_is_no_event_in_the_builder_and_conductor_texts():
    """REQ-046: brief #1879 answers 3 and 4 (no job for a Final-only fix list on the head; a
    job started on one anyway pushes nothing and ends at its no-op Report; the conductor merges
    in the same act as posting it). Brief #2001 (ADR-0827): the acceptance is posted as
    `Verdict: cleared <head>`, which is no work; the older fix-list form is still no event."""
    body = text("builder.txt")
    final = body.split("FINAL LINES:", 1)[1].split("\n", 1)[0]
    assert "A `Verdict: cleared` on your head is no work" in final
    assert "A fix list in the older form, only such lines, is no event either" in final
    assert "push nothing and post `Report: <head> fix list applied: nothing to change`" in final
    role = (ROOT / ".claude" / "agents" / "conductor.md").read_text(encoding="utf-8")
    merge = next(ln for ln in role.splitlines() if ln.startswith("The guarded merge"))
    assert "`Verdict: cleared <sha>` with the full 40-character head (with its ADR" in merge
    assert "SPEC-0021 rule 3a" in merge


# Brief #2490 (ADR-1025; REQ-073): every role job proves its guard with one canary call.
# Brief #2521 answer 3 (ADR-1029): the launcher's canary names its own role.
CANARY_ROLES = {"conductor.txt": "conductor", "launcher.txt": "launcher", "builder.txt": "builder"}
# Brief #2552 (ADR-1039): the setup script made the clone; each text names it before the canary.
CLONES = {
    "conductor.txt": "1. The project's clone at `<AGK_PROJECT>`",
    "launcher.txt": "1. The project's clone at `<AGK_PROJECT>`",
    "builder.txt": "its clone is at `<AGK_PROJECT>`",
}


def test_2490_a_each_template_runs_the_canary_right_after_the_clone():
    """REQ-073: brief #2490 answers 4 and 9 (the canary comes before every other step but the
    clone, so no template starts a role job that is not proven guarded)."""
    for name, role in CANARY_ROLES.items():
        body = text(name)
        canary = body.find("`agk-guard-canary`")
        clone_at = body.find(CLONES[name])
        assert canary > clone_at >= 0, name
        after = [body.find(w, clone_at) for w in ("python3 ", "/agk:", "gh api")]
        first_command = min(i for i in after if i >= 0)
        assert canary < first_command, name
        assert f"`guard active: {role}, project <path>`" in body, name
        assert "command not found" in body, name


def test_2490_b_a_job_with_no_guard_posts_nothing_and_ends():
    """REQ-073: brief #2490 answer 4 (the conductor's step 4 is the canary; a laptop keeps the
    by-hand check of the guide)."""
    conductor = text("conductor.txt")
    step4 = next(ln for ln in conductor.splitlines() if ln.startswith("4. "))
    assert "agk-guard-canary" in step4 and "post nothing and end" in step4
    assert "getting-started.md" in step4 and "laptop" in step4
    for name in TEXTS:
        paras = [p for p in text(name).split("\n") if "agk-guard-canary" in p]
        assert any("nothing" in p and "end" in p for p in paras), name


# Brief #2552 (ADR-1039) replaces the job's own clone and update of briefs #2490 and #2521: the
# setup script refreshes the one clone at `AGK_PROJECT` before the job starts.
CLONE_STEP = re.compile(
    r"\bgit\b[^`\n]*\b(?:clone|fetch|checkout|pull)\b|\bgh repo clone\b"
    r"|\bclone it\b|\bclone or update\b|<folder>|^FOLDER:",
    re.IGNORECASE | re.MULTILINE,
)
MISSING = "`<AGK_PROJECT>/.git` is missing"


def second_clone(body: str) -> list[str]:
    """Each way BODY could tell a cloud job to make or update a clone of its own."""
    return [m.group(0) for m in CLONE_STEP.finditer(body)]


def cloud_texts() -> list[str]:
    """Every cloud text of the folder, so a new template is judged with no edit here."""
    names = sorted(p.name for p in (ROOT / RUNTIME).glob("*.txt"))
    assert set(TEXTS) <= set(names)
    return names


def test_2552_a_no_cloud_template_makes_or_updates_a_clone():
    """REQ-073: brief #2552 answers 2, 7 and 8 (one clone, the setup script's)."""
    for name in cloud_texts():
        assert second_clone(text(name)) == [], name
        assert "<AGK_PROJECT>" in text(name), name


def test_2552_b_the_check_catches_a_second_clone():
    """REQ-073: brief #2552 answer 8: the check refuses the faults it is there for."""
    good = text("conductor.txt")
    for bad in (
        "`git clone -q https://github.com/<owner>/<repo> /srv/r`",
        "`git -C /srv/r fetch -q origin`",
        "`git -C /srv/r checkout -q --detach origin/<default branch>`",
        "`gh repo clone <owner>/<repo>`",
        "Clone or update a clean checkout of the default branch.",
        "Repository: <owner>/<repo> (clone it if it is not present).",
        "FOLDER: `/tmp/<repo>`",
    ):
        assert len(second_clone(f"{good}\n{bad}\n")) > len(second_clone(good)), bad


def test_2552_c_a_missing_clone_ends_the_job_naming_the_setting():
    """REQ-073: brief #2552 answer 2: no `<AGK_PROJECT>/.git` ends the job with one line naming the
    setting, since the setup script did not run; the conductor reviews from that clone."""
    for name in cloud_texts():
        line = next((ln for ln in text(name).splitlines() if MISSING in ln), "")
        assert "end with one line naming the setting `AGK_PROJECT`" in line, name
    step = next(ln for ln in text("conductor.txt").splitlines() if ln.startswith("1. "))
    assert "read and review from `<AGK_PROJECT>`" in step


def test_2521_a_no_template_runs_a_cd():
    """REQ-073: brief #2521 answers 2 and 6 (a cloud shell keeps no `cd`, so no text runs one)."""
    for name in ("conductor.txt", "launcher.txt"):
        spans = text(name).split("`")[1::2]
        assert not any(s.startswith("cd ") for s in spans), name


def test_2521_b_the_launcher_is_its_own_role():
    """REQ-073: brief #2521 answer 1 (the launcher is its own role, in its own environment)."""
    launcher = text("launcher.txt")
    first = launcher.splitlines()[0]
    assert first.startswith("Agent: launcher ") and "AGK_AGENT=launcher" in first
    assert "AGK launcher" in launcher


# Brief #2545 (ADR-1035): a cloud job starts outside its project and keeps no `cd`, so each kit
# script is named by the project's full folder. The builder's text is brief #2545's Q-C2-2.
PROJECT_KIT = (
    "KIT: `<kit>` is `<AGK_PROJECT>/scripts/agk`, or "
    '`"${CLAUDE_PLUGIN_ROOT}/scripts/agk"` where agk.toml has `[kit] layout = "plugin"`'
)
NOT_YET = {"builder.txt"}  # Q-C2-2: a follow-up brief moves the builder's worktrees too
SCRIPT_RUN = re.compile(r"python3? (?:-I )?(\S*?)(\w+\.py)\b")


def outside_project(body: str) -> list[str]:
    """Each way BODY could run a kit script outside `AGK_PROJECT` and the plugin's form."""
    found = [] if body.count(PROJECT_KIT) == 1 else ["KIT line"]
    return found + [m.group(0) for m in SCRIPT_RUN.finditer(body) if m.group(1) != "<kit>/"]


def test_2545_a_every_cloud_template_runs_the_kit_of_its_project():
    """REQ-073: brief #2545 answers 3 and 8: every text of the folder is read, so a new cloud
    template is judged with no edit here; only the builder's waits (Q-C2-2)."""
    names = {p.name for p in (ROOT / RUNTIME).glob("*.txt")}
    assert set(TEXTS) <= names and NOT_YET <= names
    for name in sorted(names - NOT_YET):
        assert outside_project(text(name)) == [], name


def test_2545_b_the_check_catches_a_script_outside_the_project():
    """REQ-073: brief #2545 answer 8: the check refuses the faults it is there for."""
    good = text("conductor.txt")
    for bad in ("scripts/agk/session.py", "<folder>/scripts/agk/session.py", "/srv/r/session.py"):
        assert outside_project(f"{good}\nRun `python3 {bad} plan`.\n"), bad
    assert outside_project(good.replace("<AGK_PROJECT>/scripts/agk", "scripts/agk")) == ["KIT line"]
