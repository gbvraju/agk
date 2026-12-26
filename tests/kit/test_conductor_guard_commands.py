"""The conductor guard allows the routines of `conductor.py` (brief #643, builds (a) and (b)).

REQ-037. Exactly `python3 scripts/agk/conductor.py sweep` and `... watch [--since <ISO>] [--once]`,
the project's own regular file, so that the role's operating lessons name a command it can run;
every other form stays denied. Build (b), ADR-0329: `... merge-queue [--dry-run] [--max-batch N]`
too, the dry run always and a run that merges only with `auto_merge` on in the checkout and on the
default branch, as `merge_cleared.py` itself; builders are asked first. No test uses the network."""

from __future__ import annotations

import json

import pytest
from test_conductor_guard import (
    FLOW_OFF,
    FLOW_ON,
    MARK,
    REPO_ROOT,
    Work,
    allows_merge,
    env,
    merge_decision,
    merge_project,
)
from test_conductor_guard_queue import RULE, reason, run_hook

SCRIPT = "scripts/agk/conductor.py"
WHEN = "2026-11-06T10:00:00Z"


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "project"
    (root / "scripts" / "agk").mkdir(parents=True)
    (root / SCRIPT).write_text("print('the project script')\n", encoding="utf-8")
    (root / ".git").mkdir()
    return root


@pytest.mark.parametrize(
    "command",
    [
        f"python3 {SCRIPT} sweep",
        f"python3 {SCRIPT} watch",
        f"python3 {SCRIPT} watch --once",
        f"python3 {SCRIPT} watch --since {WHEN}",
        f"python3 {SCRIPT} watch --since {WHEN} --once",
    ],
)
def test_the_read_only_routines_are_allowed(project, command):
    result = run_hook(command, project)
    assert result.returncode == 0 and result.stdout == "", result.stdout


@pytest.mark.parametrize(
    "command",
    [
        f"python3 {SCRIPT}",
        f"python3 {SCRIPT} merge-queue",
        f"python3 {SCRIPT} sweep --all",
        f"python3 {SCRIPT} watch --since yesterday",
        f"python3 {SCRIPT} watch --once --since {WHEN}",
        f"python3 {SCRIPT} watch --since {WHEN} --once x",
        f"python3 {SCRIPT} sweep; gh pr merge 7",
        f"python3 -I {SCRIPT} sweep",
        "python3 /elsewhere/scripts/agk/conductor.py sweep",
    ],
)
def test_every_other_form_is_denied(project, command):
    assert reason(run_hook(command, project).stdout) is not None


def test_a_linked_script_is_denied(project, tmp_path):
    (project / SCRIPT).unlink()
    other = tmp_path / "other.py"
    other.write_text("print(1)\n", encoding="utf-8")
    (project / SCRIPT).symlink_to(other)
    assert reason(run_hook(f"python3 {SCRIPT} sweep", project).stdout) == RULE


# --- merge-queue (build (b), ADR-0329) --------------------------------------------------------

QUEUE = f"python3 {SCRIPT} merge-queue"
DRY = [f"{QUEUE} --dry-run", f"{QUEUE} --dry-run --max-batch 3"]
RUNS = [QUEUE, f"{QUEUE} --max-batch 3", f"{QUEUE} --max-batch 12"]


def queue_project(tmp_path, here: str, there: str | None):
    root = merge_project(tmp_path, here, there)
    (root / SCRIPT).write_text("print('the project script')\n", encoding="utf-8")
    return root


@pytest.mark.parametrize("command", DRY + RUNS)
def test_the_merge_queue_is_allowed_with_auto_merge_on_in_both_places(tmp_path, command):
    """The explicit allow lifts the builders' ask entry, as for `merge_cleared.py`."""
    root = queue_project(tmp_path, FLOW_ON, FLOW_ON)
    assert allows_merge(merge_decision(root, command)), command


OFF_SOMEWHERE = [(FLOW_OFF, FLOW_ON), (FLOW_ON, FLOW_OFF), (FLOW_ON, None)]


@pytest.mark.parametrize(("here", "there"), OFF_SOMEWHERE)
@pytest.mark.parametrize("command", RUNS)
def test_a_queue_that_merges_is_denied_with_auto_merge_off_in_either_place(
    tmp_path, here, there, command
):
    found = merge_decision(queue_project(tmp_path, here, there), command)
    assert found is not None and found["permissionDecision"] == "deny"


@pytest.mark.parametrize("command", DRY)
def test_the_dry_run_merges_nothing_and_is_allowed_with_auto_merge_off(tmp_path, command):
    root = queue_project(tmp_path, FLOW_OFF, FLOW_OFF)
    assert allows_merge(merge_decision(root, command)), command


@pytest.mark.parametrize(
    "command",
    [
        f"{QUEUE} --max-batch 0",
        f"{QUEUE} --max-batch",
        f"{QUEUE} --max-batch 3 --dry-run",
        f"{QUEUE} --dry-run --dry-run",
        f"{QUEUE} --force",
        f"{QUEUE} --max-batch 3; gh pr merge 7",
        f"python {SCRIPT} merge-queue",
        f"python3 -I {SCRIPT} merge-queue",
        "python3 /elsewhere/scripts/agk/conductor.py merge-queue",
    ],
)
def test_every_other_form_of_the_merge_queue_is_denied(tmp_path, command):
    found = merge_decision(queue_project(tmp_path, FLOW_ON, FLOW_ON), command)
    assert found is not None and found["permissionDecision"] == "deny", command


def test_the_shadow_reviewer_never_runs_the_merge_queue(tmp_path):
    root = queue_project(tmp_path, FLOW_ON, FLOW_ON)
    for command in DRY + RUNS:
        found = merge_decision(root, command, shadow=True)
        assert found is not None and found["permissionDecision"] == "deny", command


def test_builders_are_asked_before_the_merge_queue_and_no_deny_or_allow_is_added():
    """Q-S0039-15: the builders' settings ask, as for `merge_cleared.py`, never a deny."""
    data = json.loads((REPO_ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert "Bash(*conductor.py*merge-queue*)" in data["permissions"]["ask"]
    for kind in ("deny", "allow"):
        assert not any("merge-queue" in e for e in data["permissions"][kind])


# --- rerun, check-verdict and lease (brief #700, ADR-0330) -------------------------------------


@pytest.mark.parametrize(
    "command",
    [
        f"python3 {SCRIPT} rerun --pr 7",
        f"python3 {SCRIPT} rerun --pr 7 --apply",
        f"python3 {SCRIPT} check-verdict /tmp/scratch/verdict.md",
        f"python3 {SCRIPT} check-verdict verdict.md",
        f"python3 {SCRIPT} lease --show",
        f"python3 {SCRIPT} lease --take c1",
        f"python3 {SCRIPT} lease --release c1",
    ],
)
def test_the_routines_of_brief_700_are_allowed(project, command):
    result = run_hook(command, project)
    assert result.returncode == 0 and result.stdout == "", result.stdout


@pytest.mark.parametrize(
    "command",
    [
        f"python3 {SCRIPT} rerun",
        f"python3 {SCRIPT} rerun --pr x",
        f"python3 {SCRIPT} rerun --pr 7 --force",
        f"python3 {SCRIPT} rerun --apply --pr 7",
        f"python3 {SCRIPT} check-verdict",
        f"python3 {SCRIPT} check-verdict --all",
        f"python3 {SCRIPT} check-verdict a b",
        f"python3 {SCRIPT} lease",
        f"python3 {SCRIPT} lease --take",
        f"python3 {SCRIPT} lease --take c1 --show",
        f"python3 {SCRIPT} lease --hold c1",
        f"python3 {SCRIPT} lease --show; gh pr merge 7",
        f"python {SCRIPT} lease --show",
        "python3 /elsewhere/scripts/agk/conductor.py lease --show",
    ],
)
def test_every_other_form_of_the_new_routines_is_denied(project, command):
    assert reason(run_hook(command, project).stdout) is not None


def test_the_shadow_reviewer_runs_none_of_the_new_routines(project):
    for command in (f"python3 {SCRIPT} lease --show", f"python3 {SCRIPT} rerun --pr 7"):
        result = run_hook(command, project, shadow=True)
        assert reason(result.stdout) is not None, command


# --- brief #1264: the kit's own make file in a scratch run ---------------------------------------


@pytest.fixture
def work(tmp_path) -> Work:
    """A real checkout with a scratch directory, as test_conductor_guard.py builds it."""
    return Work(tmp_path)


def test_the_kit_make_file_forms_are_allowed_beside_the_old_ones(work):
    """REQ-039: brief #1264 answer 2 (a) and (c): `make -C <scratch> -f agk.mk agk-governance` and
    `... agk-project-test`, with or without AGK_BASE, and the old `test` and `governance` forms."""
    s, sha = work.scratch, work.feature
    for tail in (
        f"make -C {s} -f agk.mk agk-governance",
        f"make -C {s} -f agk.mk agk-project-test",
        f"make -C {s} governance",
        f"make -C {s} test",
    ):
        assert work.bash(f"{env(s)}{tail}") is None, tail
        assert work.bash(f"{env(s)}AGK_BASE={sha} {tail}") is None, tail


def test_another_make_file_target_or_argument_is_denied(work):
    """REQ-039: brief #1264 answer 2 (b): nothing else is allowed."""
    s, root = work.scratch, work.root
    for tail in (
        f"make -C {s} -f Makefile agk-governance",
        f"make -C {s} -f {s}/agk.mk agk-governance",
        f"make -C {s} -f ../agk.mk agk-governance",
        f"make -C {s} -f kit/agk-kit.mk agk-governance",
        f"make -C {s} -f agk.mk agk-test",
        f"make -C {s} -f agk.mk agk-lint",
        f"make -C {s} -f agk.mk governance",
        f"make -C {s} -f agk.mk",
        f"make -C {s} -f agk.mk agk-governance agk-project-test",
        f"make -C {s} -f agk.mk agk-governance X=1",
        f"make -C {s} -f agk.mk -f agk.mk agk-governance",
        f"make -C {s} --file=agk.mk agk-governance",
        f"make -C {s} -fagk.mk agk-governance",
        f"make -f agk.mk -C {s} agk-governance",
        "make -f agk.mk agk-governance",
        f"make -C {root} -f agk.mk agk-governance",
        f"make -C {s} -f agk.mk agk-governance; rm x",
    ):
        found = work.bash(f"{env(s)}{tail}")
        assert found is not None and MARK in found["permissionDecisionReason"], tail
    found = work.bash(f"make -C {s} -f agk.mk agk-governance")  # no clean environment
    assert found is not None and MARK in found["permissionDecisionReason"]


# --- brief #1355 answer 4 (ADR-0568): two read-only checks of a stuck builder ------------------

LOCK = "scripts/agk/lock.py"


@pytest.fixture
def locked(project):
    (project / LOCK).write_text("print('the project lock script')\n", encoding="utf-8")
    return project


@pytest.mark.parametrize(
    "command",
    [
        "gh api rate_limit",
        "gh api rate_limit --jq .resources.core",
        f"python3 {LOCK} status",
        f"python {LOCK} status",
        f"python3 {LOCK} status --name heavy",
    ],
)
def test_the_two_read_only_checks_are_allowed(locked, command):
    """REQ-050: brief #1355 answer 4."""
    result = run_hook(command, locked)
    assert result.returncode == 0 and result.stdout == "", result.stdout


@pytest.mark.parametrize(
    "command",
    [
        "gh api -X POST rate_limit",
        "gh api rate_limit -f x=1",
        "gh api rate_limit --jq",
        f"python3 {LOCK} release --name heavy",
        f"python3 {LOCK} run --name heavy -- make test",
        f"python3 {LOCK} status --name",
        f"python3 {LOCK} status --all",
        "python3 /elsewhere/scripts/agk/lock.py status",
    ],
)
def test_the_neighbours_of_the_two_checks_stay_denied(locked, command):
    """REQ-050: brief #1355 answer 4 (every other `lock.py` subcommand and `rate_limit` form)."""
    assert reason(run_hook(command, locked).stdout) is not None


@pytest.mark.parametrize(
    "command",
    [
        "python3 scripts/agk/merge_cleared.py --pr 7 --owner",
        "python scripts/agk/merge_cleared.py --pr 7 --owner",
        "python3 ./scripts/agk/merge_cleared.py --pr 1234 --owner",
    ],
)
def test_the_guard_denies_the_owners_merge(tmp_path, command):
    """REQ-050: the fix list on #1401 (brief #1358): `--owner` is the owner's alone; the conductor
    keeps only the `--sha` form, with auto-merge on in both places."""
    root = merge_project(tmp_path, FLOW_ON, FLOW_ON)
    found = merge_decision(root, command)
    assert found is not None and found["permissionDecision"] == "deny", command
    assert merge_decision(root, command, shadow=True)["permissionDecision"] == "deny"


# --- brief #1758 (ADR-0736): the resolver's governance command in a scratch folder ---------------

import subprocess  # noqa: E402  # nosec B404 - fixed argument lists only, no shell
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

from test_guard_plugin_forms import CLEAN, FULL, ROOT, VARIABLE, make_project  # noqa: E402

KIT_ROOT = f"{ROOT}/scripts/agk/kit_root.py"
HOOK = ROOT / ".claude" / "hooks" / "conductor_guard.py"
SHADOW_MODES = ([], ["--shadow"])


def scratch_of(root: Path, name: str = "agk-conductor-r1") -> str:
    folder = root.parent / "systmp" / name
    folder.mkdir(parents=True, exist_ok=True)
    return str(folder.resolve())


def conductor_allows(root: Path, command: str, cwd: str, flags: list[str]) -> bool:
    return conductor_says(root, command, cwd, flags) is None


def conductor_says(root: Path, command: str, cwd: str, flags: list[str]) -> str | None:
    """The guard's reason for refusing the command, None when it is allowed."""
    temp = root.parent / "systmp"
    temp.mkdir(exist_ok=True)
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd}
    proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(HOOK), *flags],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env={
            "PATH": "/usr/bin:/bin",
            "CLAUDE_PROJECT_DIR": str(root),
            "CLAUDE_PLUGIN_ROOT": str(ROOT),
            "TMPDIR": str(temp),
            "HOME": str(temp),
        },
        cwd=str(root),
    )
    assert proc.returncode == 0, proc.stderr
    return reason(proc.stdout)


def clean_env(s: str) -> str:
    return f'env -i PATH="$PATH" HOME={s} '


@pytest.mark.parametrize("flags", SHADOW_MODES)
def test_req078_the_conductor_runs_the_resolvers_governance_in_its_scratch(tmp_path, flags):
    """REQ-078: brief #1758 answer 2: in a clean project the conductor and the shadow run
    `python3 <plugin>/scripts/agk/kit_root.py governance` in the clean environment of a scratch
    folder, named as the hook's cwd or by `cd <scratch> && `, with or without `-I` or AGK_BASE."""
    root = make_project(tmp_path, CLEAN)
    s = scratch_of(root)
    for tail in (
        f'python3 "{KIT_ROOT}" governance',
        f"python3 {KIT_ROOT} governance",
        f'python3 -I "{KIT_ROOT}" governance',
        f'AGK_BASE={FULL} python3 "{KIT_ROOT}" governance',
    ):
        assert conductor_allows(root, clean_env(s) + tail, s, flags), tail
        assert conductor_allows(root, f"cd {s} && " + clean_env(s) + tail, str(root), flags), tail
    assert conductor_allows(root, clean_env(s) + f"make -C {s} -f agk.mk agk-governance", s, flags)


@pytest.mark.parametrize("flags", SHADOW_MODES)
def test_req078_an_installed_scratch_runs_its_own_resolver(tmp_path, flags):
    """REQ-078: brief #1758 answer 3: one rule in both layouts; in an installed project `<kit>` is
    the scratch's own scripts/agk, in the clean environment as every scratch run."""
    root = make_project(tmp_path, "", installed=True)
    s = scratch_of(root)
    tail = "python3 scripts/agk/kit_root.py governance"
    assert conductor_allows(root, clean_env(s) + tail, s, flags)
    assert conductor_allows(root, f"cd {s} && " + clean_env(s) + tail, str(root), flags)
    assert not conductor_allows(root, clean_env(s) + f'python3 "{KIT_ROOT}" governance', s, flags)


@pytest.mark.parametrize("flags", SHADOW_MODES)
def test_req078_every_neighbour_of_the_scratch_governance_stays_denied(tmp_path, flags):
    """REQ-078: brief #1758 answer 6: outside the scratch, without the clean environment, another
    scratch, a second segment, another folder, the variable or another argument is denied."""
    root = make_project(tmp_path, CLEAN)
    s, other = scratch_of(root), scratch_of(root, "agk-conductor-r2")
    copy = tmp_path / "copy" / "scripts" / "agk"
    copy.mkdir(parents=True)
    (copy / "kit_root.py").write_text("print('x')\n", encoding="utf-8")
    run = f'python3 "{KIT_ROOT}" governance'
    for command, cwd in (
        (clean_env(s) + run, str(root)),
        (clean_env(s) + run, other),
        (run, s),
        (f"cd {s} && {run}", str(root)),
        (f"cd {other} && " + clean_env(s) + run, str(root)),
        (f"cd {root} && " + clean_env(s) + run, str(root)),
        (f'cd "{s}" && ' + clean_env(s) + run, str(root)),
        (f"cd {s} && " + clean_env(s) + run + "; rm -rf x", str(root)),
        (f"cd {s} && " + clean_env(s) + run + " && rm -rf x", str(root)),
        (f"cd {s} && cd {s} && " + clean_env(s) + run, str(root)),
        (f"cd {s} && " + clean_env(s) + f"make -C {s} governance", str(root)),
        (f"cd {s}; " + clean_env(s) + run, str(root)),
        (clean_env(s) + run + "; rm -rf x", s),
        (clean_env(s) + f'python3 "{copy}/kit_root.py" governance', s),
        (clean_env(s) + f'python3 {VARIABLE}kit_root.py" governance', s),
        (clean_env(s) + f'python3 "{KIT_ROOT}" governance --x', s),
        (clean_env(s) + f'python3 "{KIT_ROOT}"', s),
        (clean_env(s) + f'python3 "{KIT_ROOT}" --form', s),
        (clean_env(s) + f"AGK_BASE=origin/main {run}", s),
        (clean_env(s) + f'python3 -I -I "{KIT_ROOT}" governance', s),
        (clean_env(s) + f'python3 "{ROOT}/scripts/agk/traceability.py"', s),
    ):
        assert not conductor_allows(root, command, cwd, flags), (command, cwd)


# --- the review lens commands (brief #2530, ADR-1032) ---------------------------------------
# REQ-037. The role file's size, imports and owner-ask lines are only what `rules.py size --pr <n>`,
# `rules.py imports <script>` and `session.py ask-lines --pr <n>` print, and the conductor reads
# its repository with `git remote get-url origin`; each is a read, allowed alone, and no other
# form of the two scripts or of `git remote` is. Invented data only, no network.

import re  # noqa: E402

RULES = "scripts/agk/rules.py"
SESSION = "scripts/agk/session.py"
LENS = [
    f"python3 {RULES} size --pr 7",
    f"python3 {RULES} size --pr 2527",
    f"python3 {RULES} imports scripts/agk/example_tool.py",
    f"python3 {SESSION} ask-lines --pr 7",
    f"python {RULES} size --pr 7",
    f"python {RULES} imports scripts/agk/example_tool.py",
    f"python {SESSION} ask-lines --pr 7",
    "git remote get-url origin",
]


@pytest.fixture
def lens(tmp_path):
    root = tmp_path / "project"
    (root / "scripts" / "agk").mkdir(parents=True)
    for name in ("rules.py", "session.py", "conductor.py"):
        (root / "scripts" / "agk" / name).write_text("print('x')\n", encoding="utf-8")
    (root / ".git").mkdir()
    return root


@pytest.mark.parametrize("command", LENS)
def test_req037_the_lens_commands_are_allowed_alone(lens, command):
    result = run_hook(command, lens)
    assert result.returncode == 0 and result.stdout == "", (command, result.stdout)


@pytest.mark.parametrize(
    "command",
    [
        f"python3 {RULES} size --pr 7 --repo o/r",
        f"python3 {RULES} size --pr 7 --api https://example.com",
        f"python3 {RULES} size --repo o/r --pr 7",
        f"python3 {RULES} size --pr x",
        f"python3 {RULES} size --pr 0",
        f"python3 {RULES} size --pr 12345678901",
        f"python3 {RULES} size --pr 7 --pr 8",
        f"python3 {RULES} size",
        f"python3 {RULES} size 7",
        f"python3 {RULES} budget",
        f"python3 {RULES} consolidate",
        f"python3 {RULES} dropped",
        f"python3 {RULES} imports",
        f"python3 {RULES} imports scripts/other/example_tool.py",
        f"python3 {RULES} imports /elsewhere/scripts/agk/example_tool.py",
        f"python3 {RULES} imports scripts/agk/../agk/example_tool.py",
        f"python3 {RULES} imports scripts/agk/Example.py",
        f"python3 {RULES} imports scripts/agk/example_tool.py --repo o/r",
        f"python3 {RULES} imports scripts/agk/a.py scripts/agk/b.py",
        f"python3 {SESSION} ask-lines --pr x",
        f"python3 {SESSION} ask-lines --pr 7 --pr 8",
        f"python3 {SESSION} ask-lines",
        f"python3 {SESSION} ask-lines --pr 7 --repo o/r",
        f"python3 {RULES} size --pr 7; gh pr merge 7",
        f"python3 {RULES} size --pr 7 && rm -rf x",
        f"python3 {RULES} size --pr 7 | tee out.txt",
        f"python3 {SESSION} ask-lines --pr 7 && date -u",
        f"python3 -I {RULES} size --pr 7",
        "python3 /elsewhere/scripts/agk/rules.py size --pr 7",
        "python3 /elsewhere/scripts/agk/session.py ask-lines --pr 7",
        "git remote get-url upstream",
        "git remote get-url --push origin",
        "git remote get-url origin extra",
        "git remote set-url origin https://example.com/o/r.git",
        "git remote add other https://example.com/o/r.git",
        "git remote remove origin",
        "git remote get-url origin; rm -rf x",
    ],
)
def test_req037_every_other_form_of_the_lens_commands_is_refused(lens, command):
    assert reason(run_hook(command, lens).stdout) == RULE, command


def test_req037_a_foreign_rules_script_of_the_same_name_is_refused(lens, tmp_path):
    other = tmp_path / "foreign" / "scripts" / "agk"
    other.mkdir(parents=True)
    (other / "rules.py").write_text("print(1)\n", encoding="utf-8")
    found = run_hook(f"python3 {RULES} size --pr 7", lens, cwd=other.parents[1])
    assert reason(found.stdout) == RULE
    (lens / RULES).unlink()
    (lens / RULES).symlink_to(other / "rules.py")
    assert reason(run_hook(f"python3 {RULES} size --pr 7", lens).stdout) == RULE


@pytest.mark.parametrize("command", LENS)
def test_req037_the_shadow_runs_none_of_the_lens_commands(lens, command):
    assert reason(run_hook(command, lens, shadow=True).stdout) is not None, command


@pytest.mark.parametrize(
    "args", ["size --pr 7", "imports scripts/agk/example_tool.py", "ask-lines --pr 7"]
)
def test_req037_the_lens_commands_pass_in_the_plugin_form(tmp_path, args):
    """`[kit] layout = "plugin"`: the plugin's own script, its folder written out (ADR-0631)."""
    root = make_project(tmp_path, CLEAN)
    script = "session.py" if args.startswith("ask-lines") else "rules.py"
    command = f'python3 "{ROOT}/scripts/agk/{script}" {args}'
    assert conductor_allows(root, command, str(root), []), command
    assert not conductor_allows(root, command, str(root), ["--shadow"]), command
    assert not conductor_allows(root, f"{command} --repo o/r", str(root), []), command


# --- the class stays closed (brief #2530 answer 7) --------------------------------------------
# Every backticked `python3 scripts/agk/<script>.py ...` form of the conductor's role file, its
# placeholders filled with invented values, passes the conductor's guard, except a form gated on a
# setting or run by someone else, each listed here with its gate. The three lens lines, which the
# role file names without `python3 scripts/agk/`, are pinned by name below them.

ROLE_FILE = ROOT / ".claude" / "agents" / "conductor.md"
ROLE_FORM = re.compile(r"`(python3 scripts/agk/([a-z_]+\.py)(?: [^`]*)?)`")
PLACEHOLDER = re.compile(r"<([^<>]+)>")
FILLED = {
    "n": "7",
    "sha": FULL,
    "head": FULL,
    "that sha": FULL,
    "name": "c1",
    "id": "s1",
    "one line": "an invented line",
    "used": "3",
    "cap": "5",
    "unit": "tokens",
}
GATED = (  # (script, words the form holds, "setting" or "actor", its name): never on the pass's say
    ("merge_cleared.py", "--sha", "setting", "flow.auto_merge"),
    ("merge_cleared.py", "--owner", "actor", "the owner"),
    ("route.py", "", "setting", "execution"),
    ("evidence.py", "", "setting", "execution"),
    ("launch.py", "--adapter", "setting", "flow.auto_start"),
    ("conductor.py", "watchdog --pass", "actor", "the machine's scheduler"),
)
NAMED_LENS = [
    "rules.py size --pr <n>",
    "rules.py imports <script>",
    "session.py ask-lines --pr <n>",
    "metrics.py --save-checklist",
]


def gate_of(script: str, form: str) -> str | None:
    for name, words, _, gate in GATED:
        if script == name and words in form:
            return gate
    return None


def test_req071_every_gate_is_a_setting_the_kit_reads_or_another_actor():
    """REQ-071: brief #2617 answer 6, a gate names a known setting or who runs the form instead, so
    an order its guard refuses can not wait in GATED as an open gap."""
    from common import DEFAULT_CONFIG

    from config import TABLE_KEYS, TOP_KEYS

    known = set(DEFAULT_CONFIG) | TOP_KEYS
    known |= {f"{table}.{key}" for table, keys in TABLE_KEYS.items() for key in keys}
    for script, words, kind, name in GATED:
        assert kind in ("setting", "actor"), f"{script} {words}: a gate of no known kind"
        assert kind == "actor" or name in known, f"{script} {words}: no setting of the kit"
        assert not re.search(r"guard|conductor|gap", name), f"{script} {words}: no other actor"


def role_forms() -> list[str]:
    text = ROLE_FILE.read_text(encoding="utf-8")
    forms = {m.group(1) for m in ROLE_FORM.finditer(text) if not gate_of(m.group(2), m.group(1))}
    found = sorted(forms)
    named = [f"python3 scripts/agk/{f}" for f in NAMED_LENS if f"`{f}`" in text]
    assert len(named) == len(NAMED_LENS), "the role file no longer names a lens command"
    return found + named


def filled(form: str, scratch: Path) -> str:
    def one(match: re.Match) -> str:
        key = match.group(1)
        if key == "that file":
            return f"{scratch}/brief.md"
        if key == "scratch directory":
            return str(scratch)
        if key == "script":
            return "scripts/agk/example_tool.py"
        assert key in FILLED, f"no invented value for <{key}>: add it to FILLED"
        return FILLED[key]

    return PLACEHOLDER.sub(one, form.replace('"FILE"', f'"{scratch}/brief.md"'))


@pytest.fixture
def every_script(tmp_path):
    root = tmp_path / "project"
    folder = root / "scripts" / "agk"
    folder.mkdir(parents=True)
    for name in set(ROLE_FORM.findall(ROLE_FILE.read_text(encoding="utf-8"))) | {
        ("", "rules.py"),
        ("", "session.py"),
        ("", "metrics.py"),
    }:
        (folder / name[1]).write_text("print('x')\n", encoding="utf-8")
    (root / ".git").mkdir()
    return root


def test_req037_every_command_the_role_file_names_passes_its_guard(every_script):
    forms = role_forms()
    assert len(forms) >= 12, forms
    root, scratch = every_script, Path(scratch_of(every_script))
    (scratch / "brief.md").write_text("Brief: #7\n", encoding="utf-8")
    refused = [f for f in forms if not conductor_allows(root, filled(f, scratch), str(root), [])]
    assert refused == [], f"the role file names commands its guard refuses: {refused}"


# --- the acceptance lists (brief #2430, ADR-1044) ----------------------------------------------
# REQ-058 AC4. The role file's acceptance rule runs `check_acceptance.py due` and `goals` on the
# pass; both only read files. Each is allowed alone or with one `--issues` file of a scratch
# directory, and no other form of the script is. Invented data only, no network.

ACCEPTANCE = "scripts/agk/check_acceptance.py"


@pytest.fixture
def acceptance(lens):
    """The project with the script, and a saved issue list in a scratch directory of the test's
    own temp folder, the one `conductor_allows` gives the hook."""
    (lens / ACCEPTANCE).write_text("print('x')\n", encoding="utf-8")
    scratch = Path(scratch_of(lens))
    (scratch / "issues.json").write_text("[]", encoding="utf-8")
    return lens, scratch


@pytest.mark.parametrize("python", ["python3", "python"])
@pytest.mark.parametrize("command", ["due", "goals"])
def test_req058_ac4_the_acceptance_lists_are_allowed(acceptance, python, command):
    root, scratch = acceptance
    for tail in ("", f" --issues {scratch}/issues.json", f' --issues "{scratch}/issues.json"'):
        form = f"{python} {ACCEPTANCE} {command}{tail}"
        assert conductor_allows(root, form, str(root), []), form
        assert not conductor_allows(root, form, str(root), ["--shadow"]), form


@pytest.mark.parametrize(
    "args",
    [
        "",
        " status",
        " draft example-signup",
        " --queue",
        " due --root .",
        " due goals",
        " due --issues",
        " due --issues {s}/issues.json --root .",
        " due --issues={s}/issues.json",
        " due --comments {s}/issues.json",
        " goals --issues {s}/absent.json",
        " goals --issues {s}",
        " goals --issues {s}/link.json",
        " goals --issues {s}/../issues.json",
        " goals --issues issues.json",
        " goals > {s}/out.txt",
        " goals; rm -rf x",
        " goals && date -u",
    ],
)
def test_req058_ac4_every_other_form_of_the_acceptance_script_is_refused(acceptance, args):
    root, scratch = acceptance
    (root / "issues.json").write_text("[]", encoding="utf-8")
    (scratch / "link.json").symlink_to(root / "issues.json")
    form = f"python3 {ACCEPTANCE}{args.format(s=scratch)}"
    assert not conductor_allows(root, form, str(root), []), form


def test_req058_ac4_another_acceptance_script_or_flag_is_refused(acceptance, tmp_path):
    root, _ = acceptance
    assert reason(run_hook(f"python3 -I {ACCEPTANCE} due", root).stdout) == RULE
    assert reason(run_hook(f"python3 /elsewhere/{ACCEPTANCE} due", root).stdout) == RULE
    foreign = tmp_path / "foreign.py"
    foreign.write_text("print(1)\n", encoding="utf-8")
    (root / ACCEPTANCE).unlink()
    (root / ACCEPTANCE).symlink_to(foreign)
    assert reason(run_hook(f"python3 {ACCEPTANCE} due", root).stdout) == RULE


@pytest.mark.parametrize("command", ["due", "goals"])
def test_req058_ac4_the_acceptance_lists_pass_in_the_plugin_form(tmp_path, command):
    """`[kit] layout = "plugin"`: the plugin's own script, its folder written out (ADR-0631)."""
    root = make_project(tmp_path, CLEAN)
    form = f'python3 "{ROOT}/{ACCEPTANCE}" {command}'
    assert conductor_allows(root, form, str(root), []), form
    assert not conductor_allows(root, form, str(root), ["--shadow"]), form
    assert not conductor_allows(root, f"{form} --root .", str(root), []), form


# --- the brief check, the checklist and its save (brief #2617, ADR-1068) ------------------------
# REQ-071. The role file orders `check_brief.py <file> --root .` before a filing and ends each
# hourly report with `checklist.py` after `metrics.py --save-checklist`. Exactly these three forms
# pass; every other option of the three scripts stays refused. Invented data only, no network.

CHECK_BRIEF = "scripts/agk/check_brief.py"
CHECKLIST = "scripts/agk/checklist.py"
METRICS = "scripts/agk/metrics.py"
REPORT_FORMS = [
    f"{CHECK_BRIEF} {{s}}/brief.md --root .",
    f'{CHECK_BRIEF} "{{s}}/brief.md" --root .',
    f"{CHECK_BRIEF} {{s}}/brief.md --root {{r}}",
    CHECKLIST,
    f"{METRICS} --save-checklist",
]
NOT_LAUNCHER = "launcher guard: the launcher runs only its own steps (setting: AGK_AGENT)"


def report_world(root: Path) -> tuple[Path, Path]:
    """ROOT with the three scripts, a brief in it, and a scratch directory that holds a brief, a
    link to the project's brief and nothing else; beside the project, a link to the project."""
    for script in (CHECK_BRIEF, CHECKLIST, METRICS):
        (root / script).parent.mkdir(parents=True, exist_ok=True)
        (root / script).write_text("print('x')\n", encoding="utf-8")
    scratch = Path(scratch_of(root))
    for folder in (root, scratch):
        (folder / "brief.md").write_text("Brief: #7\n", encoding="utf-8")
    (scratch / "link.md").symlink_to(root / "brief.md")
    (root.parent / "linked").symlink_to(root)
    return root, scratch


@pytest.fixture
def report(lens):
    return report_world(lens)


@pytest.mark.parametrize("python", ["python3", "python"])
@pytest.mark.parametrize("form", REPORT_FORMS)
def test_req071_the_three_report_forms_are_allowed(report, python, form):
    root, scratch = report
    command = f"{python} {form.format(s=scratch, r=root)}"
    assert conductor_says(root, command, str(root), []) is None


@pytest.mark.parametrize("form", REPORT_FORMS)
def test_req071_the_shadow_and_the_launcher_gain_none_of_the_report_forms(report, form):
    root, scratch = report
    command = f"python3 {form.format(s=scratch, r=root)}"
    assert conductor_says(root, command, str(root), ["--shadow"]) == RULE
    assert conductor_says(root, command, str(root), ["--launcher"]) == NOT_LAUNCHER


@pytest.mark.parametrize(
    "form",
    [
        CHECK_BRIEF,
        f"{CHECK_BRIEF} {{s}}/brief.md",
        f"{CHECK_BRIEF} {{s}}/brief.md --root",
        f"{CHECK_BRIEF} {{s}}/brief.md --root=.",
        f"{CHECK_BRIEF} --root . {{s}}/brief.md",
        f"{CHECK_BRIEF} {{s}}/brief.md --root {{s}}",
        f"{CHECK_BRIEF} {{s}}/brief.md --root ..",
        f"{CHECK_BRIEF} {{s}}/brief.md --root scripts",
        f"{CHECK_BRIEF} {{s}}/brief.md --root {{r}}/../linked",
        f"{CHECK_BRIEF} {{s}}/brief.md --root . --number 7",
        f"{CHECK_BRIEF} {{s}}/brief.md --root . --waves 1",
        f"{CHECK_BRIEF} {{s}}/brief.md --root . --open-briefs {{s}}/brief.md",
        f"{CHECK_BRIEF} --event {{s}}/brief.md --root .",
        f"{CHECK_BRIEF} --event {{s}}/brief.md",
        f"{CHECK_BRIEF} {{s}}/brief.md --waves 1",
        f"{CHECK_BRIEF} {{s}}/absent.md --root .",
        f"{CHECK_BRIEF} {{s}} --root .",
        f"{CHECK_BRIEF} {{s}}/link.md --root .",
        f"{CHECK_BRIEF} {{s}}/../brief.md --root .",
        f"{CHECK_BRIEF} brief.md --root .",
        f"{CHECK_BRIEF} {{r}}/brief.md --root .",
        f"{CHECK_BRIEF} {{s}}/brief.md --root . > {{s}}/out.txt",
        f"{CHECK_BRIEF} {{s}}/brief.md --root .; rm -rf x",
        f"{CHECKLIST} --root .",
        f"{CHECKLIST} --days 3",
        f"{CHECKLIST} --saved {{s}}/brief.md",
        f"{CHECKLIST} now",
        f"{CHECKLIST} && date -u",
        METRICS,
        f"{METRICS} --save-checklist --to {{s}}/saved.json",
        f"{METRICS} --to {{s}}/saved.json --save-checklist",
        f"{METRICS} --save-checklist --api {{s}}",
        f"{METRICS} --save-checklist --api-dir {{s}}",
        f"{METRICS} --save-checklist --repo o/r",
        f"{METRICS} --save-checklist --days 14",
        f"{METRICS} --save-checklist --save-checklist",
        f"{METRICS} --print-body",
        f"{METRICS} --cost --save",
        f"{METRICS} --signals",
        f"{METRICS} --save-checklist | tee x",
    ],
)
def test_req071_every_other_form_of_the_three_scripts_is_refused_by_rule(report, form):
    """The refusal is the rule's fixed text, so it holds no path and no value of the command."""
    root, scratch = report
    command = f"python3 {form.format(s=scratch, r=root)}"
    assert conductor_says(root, command, str(root), []) == RULE


@pytest.mark.parametrize("form", REPORT_FORMS)
def test_req071_another_copy_a_link_or_a_flag_of_the_three_scripts_is_refused(
    report, tmp_path, form
):
    root, scratch = report
    tail = form.format(s=scratch, r=root)
    assert conductor_says(root, f"python3 -I {tail}", str(root), []) == RULE
    assert conductor_says(root, f"python3 /elsewhere/{tail}", str(root), []) == RULE
    foreign = tmp_path / "foreign.py"
    foreign.write_text("print(1)\n", encoding="utf-8")
    script = root / tail.split(" ")[0]
    script.unlink()
    script.symlink_to(foreign)
    assert conductor_says(root, f"python3 {tail}", str(root), []) == RULE


def verdicts(root: Path, scratch: Path, prefix: str = "") -> list[str | None]:
    """The guard's word on each admitted form and on one refused neighbour of each script."""
    refused = [
        f"{CHECK_BRIEF} {{s}}/brief.md",
        f"{CHECKLIST} --days 3",
        f"{METRICS} --save-checklist --days 14",
    ]
    out = []
    for form in [*REPORT_FORMS, *refused]:
        script, _, tail = form.format(s=scratch, r=root).partition(" ")
        named = f'"{prefix}/{script}"' if prefix else script
        out.append(conductor_says(root, f"python3 {named} {tail}".strip(), str(root), []))
    return out


JUDGED = [None] * len(REPORT_FORMS) + [RULE] * 3


@pytest.mark.parametrize(
    "toml",
    [
        "",
        'review_mode = "solo"\n',
        'review_mode = "team"\n',
        'pr_mode = "strict"\n',
        'pr_mode = "flow"\n',
        'execution = "hosted"\n',
        'execution = "local"\n',
        '[flow]\nauto_merge = true\nauto_merge_method = "squash"\nauto_start = true\n',
        "[flow]\nauto_merge = false\nauto_start = false\n",
        '[personal]\nforge = "files"\n',
    ],
)
def test_req071_no_setting_changes_the_three_report_forms(tmp_path, toml):
    """REQ-071: brief #2617 answer 3, the forms read no setting."""
    root, scratch = report_world(make_project(tmp_path, toml, installed=True))
    assert verdicts(root, scratch) == JUDGED


def test_req071_a_second_conductor_account_changes_none_of_the_report_forms(tmp_path):
    """REQ-071: brief #2617 answer 3, `conductor_accounts` of `config/reviewers.yaml`."""
    root, scratch = report_world(make_project(tmp_path, "", installed=True))
    (root / "config").mkdir()
    (root / "config" / "reviewers.yaml").write_text(
        "conductor_accounts: [example-conductor]\n", encoding="utf-8"
    )
    assert verdicts(root, scratch) == JUDGED


def test_req071_the_report_forms_pass_in_the_plugin_form(tmp_path):
    """`[kit] layout = "plugin"`: the plugin's own scripts, the folder written out (ADR-0631)."""
    root = make_project(tmp_path, CLEAN)
    scratch = Path(scratch_of(root))
    (scratch / "brief.md").write_text("Brief: #7\n", encoding="utf-8")
    assert verdicts(root, scratch, prefix=str(ROOT)) == JUDGED
