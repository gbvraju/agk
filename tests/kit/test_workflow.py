"""Tests of .github/workflows/governance.yml shape."""

from __future__ import annotations

import json
import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import tomllib
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "governance.yml"
# A pull request that proposes the workflow (ADR-0505) is checked on its proposal (brief #2427).
PROPOSAL = WORKFLOW.parents[2] / ".agk" / "workflow-proposals" / "governance.yml"
# The front door's checks: one step each, named by subcommand (brief #2427, ADR-0997).
FRONT_DOOR = {
    "check-discovery": "front_door_discovery",
    "check-research": "front_door_research",
    "check-design": "front_door_design",
}
CHECK_STEPS = ("check_", "reviewers", "front_door_")


def governance_text() -> str:
    return (PROPOSAL if PROPOSAL.is_file() else WORKFLOW).read_text(encoding="utf-8")


def test_ac2_pr_workflow_reruns_on_body_edit():
    """REQ-008 AC2: pull_request types include edited so a PR body fix re-runs the check."""
    text = WORKFLOW.read_text(encoding="utf-8")
    match = re.search(r"pull_request:\s*\n\s*types:\s*\[([^\]]*)\]", text)
    assert match, "pull_request must list types"
    types = {t.strip() for t in match.group(1).split(",")}
    assert {"opened", "synchronize", "reopened", "edited"} <= types


def test_ac2_pr_body_step_reads_event_body_via_env_not_inline():
    """REQ-008 AC2: the PR body reaches the check through an env var."""
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "PR_BODY: ${{ github.event.pull_request.body }}" in text
    assert "printf '%s\\n' \"$PR_BODY\"" in text


def test_ac2_every_action_is_pinned_to_a_full_commit_sha():
    """REQ-009 AC2: each `uses:` line is pinned to a 40-character SHA with the tag in a comment."""
    text = WORKFLOW.read_text(encoding="utf-8")
    uses = re.findall(r"^\s*-?\s*uses:\s*(.+)$", text, flags=re.M)
    assert uses, "the workflow uses at least one action"
    for line in uses:
        assert re.fullmatch(r"\S+@[0-9a-f]{40}\s+# v\d+(\.\d+){1,2}", line.strip()), line


def test_ac2_workflow_has_no_branch_name_and_gates_on_the_default_branch():
    """REQ-010 AC1 (SPEC-0002 rule 8): push runs everywhere; the job gates on the default branch."""
    text = WORKFLOW.read_text(encoding="utf-8")
    on_block = text.split("permissions:")[0]
    assert "branches:" not in on_block
    assert re.search(r"^\s*push:\s*$", on_block, flags=re.M)
    assert (
        "github.event_name == 'pull_request' || "
        "github.ref_name == github.event.repository.default_branch"
    ) in text
    assert re.search(r"^\s*if:\s*\$\{\{", text, flags=re.M)


def governance_job() -> str:
    """The job `governance` alone, up to the next job: the job `kit-suite` runs on a push only and
    has its own tests (brief #2437 Q-2437-5, ADR-1015 decision 7)."""
    text = WORKFLOW.read_text(encoding="utf-8").split("\njobs:\n  governance:\n", 1)[1]
    return re.split(r"\n  (?=\S)", text, maxsplit=1)[0]


def step_blocks(text: str) -> dict[str, str]:
    """Step name -> its block of lines."""
    parts = re.split(r"^      - ", text, flags=re.M)[1:]
    out = {}
    for part in parts:
        match = re.match(r"name:\s*(.+)", part)
        if match:
            out[match.group(1).strip()] = part
    return out


def test_ac2_governance_is_one_step_per_check_named_by_its_check_id():
    """REQ-012 AC1 (SPEC-0007 rule 13): the steps equal the commands of agk-governance, in order."""
    text = governance_text()
    mk = (WORKFLOW.parents[2] / "agk.mk").read_text(encoding="utf-8")
    recipe = mk.split("agk-governance:\n", 1)[1].split("\n\n", 1)[0]
    commands = [
        ln.strip().removeprefix("$(PY) ").replace("$$(date -u +%F)", '"$(date -u +%F)"')
        for ln in recipe.splitlines()
    ]
    blocks = step_blocks(text)
    names = list(blocks)
    for command in commands:
        script, _, flag = command.removeprefix("scripts/agk/").partition(".py")
        if script == "front_door":
            check_id = FRONT_DOOR[flag.split()[0]]
        else:
            check_id = script if script.startswith("check_") else f"reviewers{flag}"
        assert check_id in blocks, check_id
        block = blocks[check_id]
        # brief #1166 (ADR-0496): a `run: |` step may choose the command's options by event; each
        # of its `python` lines still runs this command
        runs = [ln.strip() for ln in block.split("run: |\n", 1)[-1].splitlines()]
        branches = [ln for ln in runs if ln.startswith("python ")] if "run: |\n" in block else []
        assert f"run: python {command}" in block or (
            branches and all(ln.startswith(f"python {command}") for ln in branches)
        ), check_id
    ids = [n for n in names if n.startswith(CHECK_STEPS)]
    # check_licence_notice: brief #1419, ADR-0596; the three front-door steps: brief #2427
    assert len(ids) == len(commands) == 21
    assert names.index(ids[0]) < names.index("PR body shape")
    assert "Governance checks" not in names


def test_ac2_every_check_step_runs_unless_cancelled():
    """REQ-012 AC1 (SPEC-0007 rule 13): each failure shows on its own step; the job still fails."""
    text = governance_text()
    checks = {n: b for n, b in step_blocks(text).items() if n.startswith(CHECK_STEPS)}
    assert len(checks) == 21  # the three front-door steps: brief #2427
    for name, block in checks.items():
        # brief #216: on an edited description only the steps that read the body run
        assert re.search(
            r"        if: \$\{\{ !cancelled\(\)( && github\.event_name != 'merge_group')?"
            r"( && github\.event\.action != 'edited')?"  # merge_group: brief #972, ADR-0417
            r"( && steps\.status\.outputs\.skip != 'true')?"
            r" && steps\.paused\.outputs\.paused != 'true' \}\}\n",  # brief #348
            block,
        ), name
    # the job is not marked to continue on error, so one failing step fails the job
    assert "continue-on-error" not in text


def test_ac2_the_job_is_still_named_governance():
    """REQ-012 AC1 (SPEC-0007 rule 13): the required status check does not change."""
    text = WORKFLOW.read_text(encoding="utf-8")
    assert re.search(r"^jobs:\n  governance:\n", text, flags=re.M)
    assert re.search(r"^name: governance$", text, flags=re.M)


def test_ac2_pull_request_base_reaches_the_checks_through_the_step_that_sets_it():
    """REQ-012 AC1: AGK_BASE is set for every later step, so each check sees the base (ADR-0111).

    One step sets it (the first parent of the merge ref, else the event's base sha); the job's
    `env:` does not, so only one place decides.
    """
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "      AGK_BASE:" not in text
    assert text.count('echo "AGK_BASE=$base" >> "$GITHUB_ENV"') == 1
    assert "EVENT_BASE: ${{ github.event.pull_request.base.sha }}" in text


def test_ac2_workflow_calls_the_agk_mk_form_for_lint_and_tests():
    """REQ-010 AC1 (SPEC-0002 rule 5): lint and tests are called through agk.mk."""
    text = WORKFLOW.read_text(encoding="utf-8")
    for target in ("agk-lint", "agk-test"):
        assert f"run: make -f agk.mk {target}" in text
    assert not re.search(r"run: make (governance|lint|test)\b", text)


def test_ac2_project_tests_step_follows_the_tests_of_the_checks():
    """REQ-010 AC1 (SPEC-0002 rule 5): CI runs the project's own tests after the kit tests."""
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "run: make -f agk.mk agk-project-test" in text
    assert text.index("name: Tests of the checks") < text.index("name: Project tests")
    assert text.index("agk-test") < text.index("agk-project-test")


CONDITION = "        if: ${{ hashFiles('kit/agk-kit.mk') == '' }}\n"


def test_ac2_project_tests_run_only_where_the_kits_own_suite_is_not_installed():
    """Issue #147: the kit repository runs its suite once, a project runs both steps as now."""
    blocks = step_blocks(WORKFLOW.read_text(encoding="utf-8"))
    project, checks = blocks["Project tests"], blocks["Tests of the checks"]
    assert project == (
        "name: Project tests\n"
        + "        if: ${{ !cancelled() && hashFiles('kit/agk-kit.mk') == ''"
        + " && github.event.action != 'edited' && steps.status.outputs.skip != 'true'"
        + " && steps.paused.outputs.paused != 'true' }}\n"  # brief #348
        + "        env:\n"  # brief #453: the event decides under `pr_tests = selected`
        + '          # With `[testing] pr_tests = "selected"` a pull request runs only the'
        + " selected tests; a push and a release pull\n"
        + "          # request run the full suite (brief #453, ADR-0242). Without the setting the"
        + " step runs the full suite as before.\n"
        + "          EVENT: ${{ github.event_name }}\n"
        + "        run: make -f agk.mk agk-project-test\n"
    )
    assert (
        "run: make -f agk.mk agk-test\n" in checks
    )  # brief #216: the edited-description condition; brief #234: and the status-only skip
    assert checks.count("if:") == 1 and "github.event.action != 'edited'" in checks


def test_ac2_the_condition_reads_the_tree_not_the_name_of_the_repository():
    """Issue #147: the kit repository has `kit/agk-kit.mk` and an installed project has not."""
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "github.repository" not in text.split("name: Project tests", 1)[1].split("- name:")[0]
    assert (WORKFLOW.parents[2] / "kit" / "agk-kit.mk").is_file()
    manifest = json.loads((WORKFLOW.parents[2] / "kit" / "manifest.json").read_text())
    assert not any(p.startswith("kit/agk-kit") for p in manifest["verbatim"])


def test_ac2_the_proof_workflow_still_runs_the_projects_tests():
    """Issue #147: the proof job is not changed; it runs `proof.py`, which runs `project_tests`."""
    proof = (WORKFLOW.parent / "proof.yml").read_text(encoding="utf-8")
    assert "scripts/agk/proof.py" in proof and "hashFiles" not in proof
    config = tomllib.loads((WORKFLOW.parents[2] / "agk.toml").read_text(encoding="utf-8"))
    assert "tests/kit_dev" in config["project_tests"]


# --- the proof workflow (SPEC-0010 rules 16 and 17) --------------------------------------------

PROOF = WORKFLOW.parent / "proof.yml"
OUTCOMES = ("proven", "not-proven", "skipped", "unknown")


def proof_steps() -> dict[str, str]:
    return {n.strip('"'): b for n, b in step_blocks(PROOF.read_text(encoding="utf-8")).items()}


def test_ac1_proof_job_is_named_proof_and_is_not_the_governance_job():
    """REQ-016 AC1: rule 16 (a separate job; the governance job and its name do not change)."""
    text = PROOF.read_text(encoding="utf-8")
    assert re.search(r"^name: proof$", text, flags=re.M)
    assert re.search(r"^jobs:\n  proof:\n", text, flags=re.M)
    assert "governance" not in text.replace("`governance`", "")


def test_ac1_proof_runs_on_pull_request_events_with_read_only_contents_and_no_secret():
    """REQ-016 AC1: rule 16."""
    text = PROOF.read_text(encoding="utf-8")
    match = re.search(r"pull_request:\s*\n\s*types:\s*\[([^\]]*)\]", text)
    assert match
    assert {t.strip() for t in match.group(1).split(",")} == {
        "opened",
        "synchronize",
        "reopened",
        "ready_for_review",
    }  # brief #216: an edited description cannot change a test; brief #283: a draft made ready
    assert re.search(r"^permissions:\n  contents: read\n  checks: read\n", text, flags=re.M)
    assert text.count("permissions:") == 1
    assert "pull_request_target" not in text.replace("never pull_request_target", "")
    assert "secrets." not in text and "GITHUB_TOKEN" not in text
    assert "fetch-depth: 0" in text


def test_ac1_proof_actions_are_pinned_and_it_is_not_a_required_check_in_the_ruleset_text():
    """REQ-016 AC1: rule 16 (SHA-pinned like governance)."""
    uses = re.findall(r"^\s*-?\s*uses:\s*(.+)$", PROOF.read_text(encoding="utf-8"), flags=re.M)
    assert uses
    for line in uses:
        assert re.fullmatch(r"\S+@[0-9a-f]{40}\s+# v\d+(\.\d+){1,2}", line.strip()), line


def test_ac1_proof_has_one_run_step_and_four_outcome_steps_guarded_by_its_output():
    """REQ-016 AC1: rule 17."""
    steps = proof_steps()
    assert "Red-then-green" in steps and "id: proof" in steps["Red-then-green"]
    assert "--json" in steps["Red-then-green"] and "--body -" in steps["Red-then-green"]
    assert '--head "$HEAD_SHA"' in steps["Red-then-green"]  # the pull request head, not the merge
    reasoned = {"not-proven", "unknown"}  # the reason of proof.py is in the name of these two
    expected = {
        w: f"outcome: {w} (${{{{ steps.proof.outputs.reason }}}})"
        if w in reasoned
        else f"outcome: {w}"
        for w in OUTCOMES
    }
    for word in OUTCOMES:
        block = steps[expected[word]]
        assert f"steps.proof.outputs.outcome == '{word}'" in block.split("run:", 1)[0]
    assert [n for n in steps if n.startswith("outcome: ")] == [expected[w] for w in OUTCOMES]
    assert "continue-on-error" not in PROOF.read_text(encoding="utf-8")


def run_block() -> str:
    block = proof_steps()["Red-then-green"].split("run: |\n", 1)[1]
    return "\n".join(line[10:] for line in block.splitlines())


def call(args: list[str], cwd, env):
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        args, cwd=cwd, env=env, capture_output=True, text=True
    )


def run_step(tmp_path, body: str, command: str | None, extra: str = ""):
    """Run the shell of the `Red-then-green` step in a throwaway repository."""
    import os
    import sys

    scripts = Path(__file__).resolve().parents[2] / "scripts"
    work = tmp_path / "work"
    (work / "tests").mkdir(parents=True)
    (work / "scripts").symlink_to(scripts)
    toml = 'default_branch = "main"\ntest_dirs = ["tests"]\n' + extra
    toml += f"project_tests = '{command}'\n" if command else ""
    (work / "agk.toml").write_text(toml, encoding="utf-8")
    (tmp_path / "tmp").mkdir()
    shim = tmp_path / "bin"
    shim.mkdir()
    (shim / "python").symlink_to(sys.executable)
    env = {
        **os.environ,
        "PR_BODY": body,
        "RUNNER_TEMP": str(tmp_path / "tmp"),
        "GITHUB_OUTPUT": str(tmp_path / "output"),
        "HEAD_SHA": "",
        "PATH": f"{shim}:{os.environ['PATH']}",
    }
    ident = ["-c", "user.name=t", "-c", "user.email=t@e.invalid"]
    call(["git", "init", "-q", "-b", "main"], work, env)
    call(["git", "add", "-A"], work, env)
    call(["git", *ident, "commit", "-qm", "base"], work, env)
    (work / "tests" / "test_n.py").write_text("# n\n", encoding="utf-8")
    call(["git", "add", "-A"], work, env)
    call(["git", *ident, "commit", "-qm", "test"], work, env)
    env["AGK_BASE"] = call(["git", "rev-parse", "HEAD~1"], work, env).stdout.strip()
    env["HEAD_SHA"] = call(["git", "rev-parse", "HEAD"], work, env).stdout.strip()
    proc = call(["bash", "-e", "-c", run_block()], work, env)
    out = Path(env["GITHUB_OUTPUT"])
    return proc, out.read_text(encoding="utf-8") if out.is_file() else ""


def test_ac1_the_run_step_writes_the_outcome_and_exits_zero_for_every_outcome(tmp_path):
    """REQ-016 AC1: rule 17 (the step never fails on an outcome)."""
    cases = {
        "unknown": ("", None),  # no project_tests
        "skipped": ("Behaviour: unchanged\n", "true"),
        "not-proven": ("", "true"),  # the test passes on the base: green-on-base
    }
    for index, (word, (body, command)) in enumerate(cases.items()):
        proc, output = run_step(tmp_path / str(index), body, command)
        assert proc.returncode == 0, (word, proc.stdout, proc.stderr)
        reason = {"unknown": "no-project-tests", "skipped": "", "not-proven": "green-on-base"}[word]
        assert output.splitlines() == [f"outcome={word}", f"reason={reason}"], (word, output)


def test_ac1_the_run_step_fails_when_proof_itself_fails(tmp_path):
    """REQ-016 AC1: rule 17 (the job fails only when proof.py failed: a refused setting here)."""
    proc, output = run_step(tmp_path, "", "true", "proof_timeout = 0\n")
    assert proc.returncode == 2 and output == ""


def test_ac1_check_specs_reads_the_pull_request_body_from_a_file_written_first():
    """REQ-020 AC1 (SPEC-0013 rule 23): the body reaches rule a."""
    text = WORKFLOW.read_text(encoding="utf-8")
    blocks = step_blocks(text)
    names = list(blocks)
    assert names.index("PR body file") < names.index("check_specs")
    assert "github.event.pull_request.body" in blocks["PR body file"]
    assert 'check_specs.py --body "$RUNNER_TEMP/pr-body.md"' in blocks["check_specs"]
    assert (
        "if: ${{ !cancelled() && github.event_name != 'merge_group' && "
        "steps.paused.outputs.paused != 'true' }}" in blocks["check_specs"]
    )  # brief #348; skipped on the merge queue's commit (brief #972, ADR-0417)


def test_rule9_the_pr_body_step_is_given_a_saved_copy_of_the_briefs():
    """REQ-041 AC3 (SPEC-0034 rule 9): one read of the open briefs, passed with --issues."""
    blocks = step_blocks(WORKFLOW.read_text(encoding="utf-8"))
    save = blocks["Open briefs"]
    # One GET through the fetch helper (brief #2436), which reads with `gh api --method GET`.
    assert "scripts/agk/gh_get.py" in save and "labels=agk-brief&state=open" in save
    assert "github.event_name == 'pull_request'" in save
    assert '--issues "$RUNNER_TEMP/briefs.json"' in blocks["PR body shape"]
    names = list(blocks)
    assert names.index("Open briefs") < names.index("PR body shape")


# --- the secret scan (brief #258, ADR-0158) -----------------------------------------------------


def test_the_secret_scan_runs_the_pinned_gitleaks_binary_and_verifies_its_digest():
    """Brief #258 answers 1 and 3: one pinned version, its SHA-256 written and checked."""
    block = step_blocks(WORKFLOW.read_text(encoding="utf-8"))["Secret scan"]
    assert "uses:" not in block
    assert re.search(r"^          GITLEAKS_VERSION: \d+\.\d+\.\d+$", block, flags=re.M)
    assert re.search(r"^          GITLEAKS_SHA256: [0-9a-f]{64}$", block, flags=re.M)
    assert (
        "https://github.com/gitleaks/gitleaks/releases/download/"
        "v${GITLEAKS_VERSION}/gitleaks_${GITLEAKS_VERSION}_linux_x64.tar.gz"
    ) in block
    assert 'echo "$GITLEAKS_SHA256  $RUNNER_TEMP/$archive" | sha256sum --check --strict' in block
    assert block.index("sha256sum --check") < block.index("tar -xzf")
    assert '"$RUNNER_TEMP/gitleaks" git' in block and "--exit-code 1" in block
    assert "--redact" in block


def test_the_secret_scan_needs_no_licence_key_no_secret_and_no_new_permission():
    """Brief #258 answers 1 and 3: no action, no licence key, no secret, permissions unchanged."""
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "gitleaks-action" not in text
    assert "GITLEAKS_LICENSE" not in text
    assert "secrets." not in text
    assert re.search(
        r"^permissions:\n  contents: read\n  pull-requests: read\n  issues: read\n"
        r"  actions: read\n\n",
        text,
        flags=re.M,
    )
    assert text.count("permissions:") == 1


def test_the_secret_scan_keeps_its_name_its_place_and_its_condition():
    """Brief #258 answer 2: the step `Secret scan` is still last, after the project tests."""
    blocks = step_blocks(governance_job())
    names = list(blocks)
    assert names[-1] == "Secret scan" and names[-2] == "Project tests"
    # brief #261: `!cancelled()`, so that a failed body step no longer hides the scan
    assert (
        "        if: ${{ !cancelled() && github.event.action != 'edited'"
        " && steps.paused.outputs.paused != 'true' }}\n" in blocks["Secret scan"]  # brief #348
    )


def test_the_secret_scanner_is_restored_from_a_cache_keyed_on_its_version_and_digest():
    """Brief #275 answers 1 and 3 (ADR-0171): one pinned `actions/cache` step before the scan, keyed
    `gitleaks-<version>-<sha256>` of the scan's own pins, on the directory the scan fills only after
    the digest check. The action saves that directory after a job that succeeded; the scan keeps its
    name and its last place."""
    text = WORKFLOW.read_text(encoding="utf-8")
    blocks = step_blocks(text)
    names = list(blocks)
    assert "Restore the secret scanner" in names
    assert names.index("Restore the secret scanner") < names.index("Project tests")
    cache = blocks["Restore the secret scanner"]
    pin = r"^        uses: actions/cache@[0-9a-f]{40}\s+# v\d+(\.\d+){1,2}$"
    assert re.search(pin, cache, re.M)
    edited = "!cancelled() && github.event.action != 'edited'"
    edited += " && steps.paused.outputs.paused != 'true'"  # brief #348
    assert f"\n        if: ${{{{ {edited} }}}}\n" in cache
    scan = blocks["Secret scan"]
    version = re.search(r"^          GITLEAKS_VERSION: (\S+)$", scan, re.M).group(1)
    digest = re.search(r"^          GITLEAKS_SHA256: (\S+)$", scan, re.M).group(1)
    # the key is built from the step's own pins, which equal the scan's; a literal key would be a
    # high-entropy value after `key:`, which the scan's default rules flag as a leak
    assert f"\n          GITLEAKS_VERSION: {version}\n" in cache
    assert f"\n          GITLEAKS_SHA256: {digest}\n" in cache
    key = "gitleaks-${{ env.GITLEAKS_VERSION }}-${{ env.GITLEAKS_SHA256 }}"
    assert f"\n          key: {key}\n" in cache
    assert "\n          path: ${{ runner.temp }}/gitleaks-cache\n" in cache
    assert 'cache="$RUNNER_TEMP/gitleaks-cache"' in scan
    # the scan copies the archive into the cached directory only after the digest check
    keep = 'cp -f "$RUNNER_TEMP/$archive" "$cache/$archive"'
    assert scan.index("sha256sum --check --strict\n") < scan.index(keep)
    assert text.count("actions/cache") == 1 and "save-always" not in text


# --- the pinned releases of the Python setup and cache actions (brief #2652, ADR-1078) ----------

ACTION_MAJORS = {"actions/setup-python": "v7", "actions/cache": "v5"}


def workflows_as_proposed() -> dict[str, str]:
    """Each workflow by file name; a proposal on the branch stands for its workflow (ADR-0505)."""
    paths = {p.name: p for p in WORKFLOW.parent.glob("*.yml")}
    paths.update({p.name: p for p in PROPOSAL.parent.glob("*.yml")})
    return {name: path.read_text(encoding="utf-8") for name, path in sorted(paths.items())}


def test_the_python_setup_and_cache_actions_have_one_pin_each_of_the_current_major():
    """REQ-054: brief #2652 answer 5 (one SHA and one release per action, of the major above)."""
    pins: dict[str, set[tuple[str, str]]] = {action: set() for action in ACTION_MAJORS}
    for name, text in workflows_as_proposed().items():
        for line in re.findall(r"^\s*-?\s*uses:\s*(.+)$", text, flags=re.M):
            action = line.split("@", 1)[0]
            if action not in ACTION_MAJORS:
                continue
            match = re.fullmatch(r"\S+@([0-9a-f]{40})\s+# (v\d+)((?:\.\d+){1,2})", line.strip())
            assert match, (name, line)
            assert match.group(2) == ACTION_MAJORS[action], (name, line)
            pins[action].add((match.group(1), match.group(2) + match.group(3)))
    assert {action: len(found) for action, found in pins.items()} == dict.fromkeys(ACTION_MAJORS, 1)


# --- a body failure hides no later step (brief #261, ADR-0159) ----------------------------------


def test_every_step_after_the_first_body_step_runs_unless_cancelled():
    """Brief #261 answer 3 (REQ-039): a failed body step no longer skips Lint, the tests or the
    secret scan, so a full run reports every check in one pass and an edit can cure only a run
    whose other steps ran. The steps keep their order: the secret scan stays last."""
    blocks = step_blocks(governance_job())
    names = list(blocks)
    after = names[names.index("PR body file") + 1 :]
    assert {"Lint", "Tests of the checks", "Project tests", "Secret scan", "Open briefs"} <= set(
        after
    )
    for name in after:
        head = blocks[name].split("\n        run:", 1)[0]
        assert re.search(r"(?m)^        if: \$\{\{ !cancelled\(\)", head), name
    assert names[-1] == "Secret scan"


# --- an edited run waits for the full run in a group of its own (brief #1371, ADR-0576) ---------


def concurrency_block() -> str:
    text = WORKFLOW.read_text(encoding="utf-8")
    return text.split("\nconcurrency:\n", 1)[1].split("\njobs:", 1)[0]


def test_an_edited_run_has_a_group_of_its_own():
    """Brief #1371 answer 1 (REQ-050, found bug #1253; it replaces brief #1122 answer 1): a
    description edit runs in `governance-<n>-edited`, so a pending edited run can never replace a
    pending full run of the head; `cancel-in-progress` is true for every pull request run, so a
    new push cancels a superseded full run and a new edit a superseded edited run. The semantic
    check of the groups is `test_workflow_concurrency.py`."""
    block = concurrency_block()
    group = re.search(r"(?m)^  group: (.+)$", block).group(1)
    pull = group.split("||", 1)[1]
    assert (
        "github.event.action == 'edited'"
        " && format('governance-{0}-edited', github.event.pull_request.number)"
    ) in pull
    assert "format('governance-{0}-code', github.event.pull_request.number || github.sha)" in pull
    cancel = re.search(r"(?m)^  cancel-in-progress: (.+)$", block).group(1)
    assert cancel == "${{ github.event_name == 'pull_request' }}"


def test_the_latest_full_run_step_stays_the_fallback_and_fails_closed():
    """Brief #1122 answer 1 and brief #1371 answer 1: the step that reads the full run is kept for
    an edited run, it orders the edited run after the full run, and a full run that never finished
    still fails it."""
    block = step_blocks(WORKFLOW.read_text(encoding="utf-8"))["Latest full run"]
    assert "github.event.action == 'edited'" in block.split("\n", 2)[1]
    assert "scripts/agk/full_run.py" in block
    assert (
        'echo "rule 2: the full governance run of the head did not finish in 45 minutes"' in block
    )
    assert block.rstrip().endswith("exit 1")


def record_script() -> str:
    block = step_blocks(WORKFLOW.read_text(encoding="utf-8"))["Record comments"]
    body = block.split("run: |\n", 1)[1]
    return "\n".join(line[10:] for line in body.splitlines()).replace(
        "${{ github.repository }}", "acme/widgets"
    )


def test_the_record_step_reads_at_most_eight_comments_at_a_time():
    """Brief #1122 answer 2: the ids are read in parallel, at most 8 at a time, with GETs only."""
    script = record_script()
    assert re.search(r"xargs\b[^\n]*-P 8\b", script)
    assert "gh api --method GET" in script
    assert "--record-ids" in script


GH_SHIM = """#!/bin/sh
# An invented `gh`: comment 10 is read only once comment 20 has started (so the reads overlap),
# comment 30 cannot be read, every other comment answers with its own id.
id="${4##*/}"
log="$SHIM_DIR/calls"
echo "$id" >> "$log"
case "$id" in
  10) n=0
      while [ ! -f "$SHIM_DIR/started-20" ] && [ "$n" -lt 100 ]; do sleep 0.05; n=$((n+1)); done
      [ -f "$SHIM_DIR/started-20" ] || { echo '{"message": "never overlapped"}'; exit 1; } ;;
  20) : > "$SHIM_DIR/started-20"; sleep 0.2 ;;
  30) echo '{"message": "Not Found"}'; exit 1 ;;
esac
printf '{"id": %s, "body": "Final: comment %s"}\\n' "$id" "$id"
"""

PY_SHIM = """#!/bin/sh
# An invented `python`: the record ids, printed in id order as `--record-ids` prints them.
printf '10\\n20\\n30\\n40\\n50\\n60\\n70\\n80\\n90\\n'
"""


def record_world(tmp_path):
    import os

    work = tmp_path / "work"
    (work / "kit").mkdir(parents=True)
    (work / "kit" / "agk-kit.mk").write_text("# kit\n", encoding="utf-8")
    shim = tmp_path / "bin"
    shim.mkdir()
    for name, text in (("gh", GH_SHIM), ("python", PY_SHIM)):
        (shim / name).write_text(text, encoding="utf-8")
        (shim / name).chmod(0o755)
    (tmp_path / "tmp").mkdir()
    env = {
        **os.environ,
        "RUNNER_TEMP": str(tmp_path / "tmp"),
        "SHIM_DIR": str(tmp_path),
        "PATH": f"{shim}:{os.environ['PATH']}",
    }
    return work, env


def test_the_record_step_reads_in_parallel_and_writes_the_comments_in_id_order(tmp_path):
    """Brief #1122 answer 2 (REQ-039): comment 10 is answered only while comment 20 is being
    read, so the reads overlap; the file holds the readable comments in id order, whatever order
    they were answered in, and leaves out the one that cannot be read, naming it (fail closed)."""
    work, env = record_world(tmp_path)
    proc = call(
        ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", record_script()], work, env
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    saved = (tmp_path / "tmp" / "record-comments.json").read_text(encoding="utf-8")
    ids = [json.loads(line)["id"] for line in saved.splitlines()]
    assert ids == [10, 20, 40, 50, 60, 70, 80, 90]
    assert "Not Found" not in saved and "never overlapped" not in saved
    assert "Record comments: comment 30 could not be read" in proc.stdout
    calls = (tmp_path / "calls").read_text(encoding="utf-8").split()
    assert sorted(calls, key=int) == [str(n) for n in range(10, 100, 10)]  # each read once


def test_the_record_step_reads_nothing_without_the_kit(tmp_path):
    """Brief #1122 answer 2: in a project (no `kit/agk-kit.mk`) the file stays empty, as before."""
    work, env = record_world(tmp_path)
    (work / "kit" / "agk-kit.mk").unlink()
    proc = call(
        ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", record_script()], work, env
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert (tmp_path / "tmp" / "record-comments.json").read_text(encoding="utf-8") == ""
    assert not (tmp_path / "calls").exists()
