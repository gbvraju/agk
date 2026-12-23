"""Tests of scripts/agk/local_mode.py (brief #371, ADR-0213): one command enters and leaves local
mode, and `leave` lists the merges made on local evidence and the state of the catch-up run.
Saved API responses (`--api-dir`), no network, no `gh`. REQ-039"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

REPO = "octo/project"
SINCE = "2026-10-28T09:00:00Z"
START = "2026-10-28T00:00:00Z"  # midnight UTC of the day the record issue names
SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "agk"
RECORD = {
    "number": 77,
    "title": "Local mode since 2026-10-28",
    "created_at": "2026-10-28T09:20:00Z",
}
OTHER_ISSUES = [
    {"number": 70, "title": "Local mode since 2026-10-28", "pull_request": {}, "created_at": SINCE},
    {"number": 71, "title": "an unrelated issue", "created_at": "2026-10-01T00:00:00Z"},
]


def workflow(wid: int, path: str, state: str, updated: str = SINCE) -> dict:
    return {
        "id": wid,
        "name": path.rsplit("/", 1)[-1].removesuffix(".yml"),
        "path": f".github/workflows/{path}",
        "state": state,
        "updated_at": updated,
    }


def pull(n: int, merged: str | None, sha: str, base: str = "main", title: str = "a change") -> dict:
    return {
        "number": n,
        "title": title,
        "merged_at": merged,
        "updated_at": merged or "2026-10-29T00:00:00Z",
        "merge_commit_sha": sha,
        "base": {"ref": base},
    }


def check(name: str, conclusion: str | None, sha: str, started: str, rid: int = 1) -> dict:
    return {
        "id": rid,
        "name": name,
        "head_sha": sha,
        "status": "completed" if conclusion else "in_progress",
        "conclusion": conclusion,
        "started_at": started,
    }


HEAD = "c" * 40


def api(
    tmp_path: Path, workflows: list[dict], pulls=(), checks=(), head: str = HEAD, issues=None
) -> Path:
    """A folder of saved responses: one `<name>.json` per read."""
    folder = tmp_path / "api"
    folder.mkdir(exist_ok=True)
    data = {
        "workflows": {"total_count": len(workflows), "workflows": workflows},
        "pulls": list(pulls),
        "commit": {"sha": head},
        "check-runs": {"total_count": len(checks), "check_runs": list(checks)},
        "issues": [*OTHER_ISSUES, RECORD] if issues is None else list(issues),
    }
    for name, value in data.items():
        (folder / f"{name}.json").write_text(json.dumps(value), encoding="utf-8")
    return folder


def refuse(folder: Path, name: str, status: int = 403) -> None:
    (folder / f"{name}.json").unlink(missing_ok=True)
    (folder / f"{name}.status").write_text(f"{status}\n", encoding="utf-8")


def calls(folder: Path) -> list[str]:
    """The workflow and issue calls; the variable's calls (brief #2412) are tested apart."""
    log = folder / "calls.log"
    lines = log.read_text(encoding="utf-8").splitlines() if log.is_file() else []
    return [line for line in lines if "/actions/variables" not in line]


def local_mode(repo, folder: Path, *args: str, session: str = ""):
    """Run the command as a person would: outside an agent session unless `session` is set."""
    if not (repo.root / "agk.toml").exists():
        repo.write(
            "agk.toml", 'default_branch = "main"\nrequired_checks = ["proof", "governance"]\n'
        )
    # leave reads `actions` on the default branch (brief #2412 answer 5): commit and fetch it
    repo.git("add", "-A")
    repo.git("commit", "-q", "--allow-empty", "-m", "setting")
    repo.git("update-ref", "refs/remotes/origin/main", "HEAD")
    return repo.run(
        "local_mode.py", *args, "--repo", REPO, "--api-dir", str(folder), CLAUDECODE=session
    )


ACTIVE = [
    workflow(101, "agk-route.yml", "active"),
    workflow(102, "governance.yml", "active"),
    workflow(103, "project-build.yml", "active"),
    workflow(104, "old.yml", "disabled_manually"),
]


# --- enter ----------------------------------------------------------------------------------------


def test_enter_dry_run_lists_every_active_workflow_and_its_call_and_writes_nothing(repo, tmp_path):
    """REQ-039: brief #371 answers 1 and 4 (the dry run writes nothing)."""
    folder = api(tmp_path, ACTIVE)
    proc = local_mode(repo, folder, "enter")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    out = proc.stdout
    assert "dry run" in out
    for wid, name in ((101, "agk-route.yml"), (102, "governance.yml"), (103, "project-build.yml")):
        line = f"gh api --method PUT repos/{REPO}/actions/workflows/{wid}/disable"
        assert line in out, line
        assert name in out, name
    assert "workflows/104/" not in out, "a workflow that is already disabled is not listed"
    assert calls(folder) == []
    assert not any(p.name.startswith("put-") for p in folder.iterdir())


def test_enter_write_makes_one_call_per_workflow_and_prints_one_line_each(repo, tmp_path):
    """REQ-039: brief #371 answers 1 and 4 (`--write` makes one call per workflow)."""
    folder = api(tmp_path, ACTIVE)
    proc = local_mode(repo, folder, "enter", "--write")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert calls(folder) == [
        f"PUT /repos/{REPO}/actions/workflows/101/disable",
        f"PUT /repos/{REPO}/actions/workflows/102/disable",
        f"PUT /repos/{REPO}/actions/workflows/103/disable",
    ]
    done = [ln for ln in proc.stdout.splitlines() if ln.startswith("disabled ")]
    assert len(done) == 3, proc.stdout
    assert "dry run" not in proc.stdout


def test_a_refused_call_is_reported_and_the_rest_are_still_made(repo, tmp_path):
    """REQ-039: brief #371 answer 4 (a refused call (403) is reported and the rest still listed)."""
    folder = api(tmp_path, ACTIVE)
    refuse(folder, "put-102-disable", 403)
    proc = local_mode(repo, folder, "enter", "--write")
    assert proc.returncode == 3, proc.stdout + proc.stderr
    assert len(calls(folder)) == 3
    out = proc.stdout
    assert "refused governance.yml (id 102): HTTP 403" in out
    assert f"gh api --method PUT repos/{REPO}/actions/workflows/102/disable" in out
    assert "disabled agk-route.yml (id 101)" in out
    assert "disabled project-build.yml (id 103)" in out


def test_enter_with_nothing_active_says_so(repo, tmp_path):
    """REQ-039: brief #371 answer 1 (nothing to disable)."""
    folder = api(tmp_path, [workflow(104, "old.yml", "disabled_manually")])
    proc = local_mode(repo, folder, "enter", "--write")
    assert proc.returncode == 0, proc.stdout
    assert "active workflows: 0" in proc.stdout
    assert calls(folder) == []


def test_workflows_that_cannot_be_read_are_refused_by_class(repo, tmp_path):
    """REQ-039: brief #371 answer 1 (a refusal names the class, never a value)."""
    folder = api(tmp_path, ACTIVE)
    refuse(folder, "workflows", 404)
    proc = local_mode(repo, folder, "enter")
    assert proc.returncode == 1, proc.stdout
    assert "the workflows cannot be read (missing" in proc.stdout
    assert REPO not in proc.stdout


# --- leave ----------------------------------------------------------------------------------------

DISABLED = [
    workflow(101, "agk-route.yml", "disabled_manually", "2026-10-28T09:05:00Z"),
    workflow(102, "governance.yml", "disabled_manually", SINCE),
    workflow(103, "project-build.yml", "disabled_manually", "2026-10-28T09:10:00Z"),
    workflow(105, "nightly.yml", "disabled_inactivity", "2026-08-01T00:00:00Z"),
    workflow(106, "proof.yml", "active", "2026-01-01T00:00:00Z"),
]
MERGES = [
    pull(41, "2026-10-29T10:00:00Z", "a" * 40, title="first local merge"),
    pull(42, "2026-10-30T11:00:00Z", HEAD, title="second local merge"),
    pull(40, "2026-10-27T10:00:00Z", "9" * 40, title="before local mode"),
    pull(43, None, "8" * 40, title="closed unmerged"),
    pull(44, "2026-10-29T12:00:00Z", "7" * 40, base="release", title="another base"),
]


def test_leave_dry_run_lists_each_disabled_workflow_and_its_enable_call(repo, tmp_path):
    """REQ-039: brief #371 answers 1 and 4 (`leave` lists the disabled workflows; dry run)."""
    folder = api(tmp_path, DISABLED, MERGES)
    proc = local_mode(repo, folder, "leave")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    out = proc.stdout
    for wid in (101, 102, 103):
        assert f"gh api --method PUT repos/{REPO}/actions/workflows/{wid}/enable" in out, wid
    assert "workflows/105/enable" not in out, "a workflow GitHub disabled for inactivity stays"
    assert "nightly.yml (id 105, disabled_inactivity)" in out
    assert "workflows/106/" not in out
    assert calls(folder) == []


def test_leave_lists_the_merges_since_the_oldest_disabled_workflow_and_no_catch_up(repo, tmp_path):
    """REQ-039: brief #371 answers 2 and 4 (`leave` with merges and no catch-up)."""
    folder = api(tmp_path, DISABLED, MERGES)
    out = local_mode(repo, folder, "leave").stdout
    assert f"local mode since: {START} (the record issue #77)" in out
    assert "merged on local evidence: 2" in out
    first = out.index("#41 2026-10-29T10:00:00Z aaaaaaa first local merge")
    second = out.index("#42 2026-10-30T11:00:00Z ccccccc second local merge")
    assert first < second
    for absent in ("#40 ", "#43 ", "#44 "):
        assert absent not in out, absent
    assert "catch-up: not run yet" in out


def test_leave_with_a_green_catch_up_names_each_required_check(repo, tmp_path):
    """REQ-039: brief #371 answers 2 and 4 (`leave` with a green catch-up)."""
    checks = [
        check("governance", "success", HEAD, "2026-10-30T12:00:00Z", 7),
        check("proof", "success", HEAD, "2026-10-30T12:01:00Z", 8),
        check("governance", "failure", HEAD, "2026-10-27T20:00:00Z", 3),
    ]
    folder = api(tmp_path, DISABLED, MERGES, checks)
    proc = local_mode(repo, folder, "leave")
    assert proc.returncode == 0, proc.stdout
    out = proc.stdout
    assert "catch-up proof: success on ccccccc" in out
    assert "catch-up governance: success on ccccccc" in out
    assert "catch-up: green" in out
    assert "priority-0" not in out


def test_leave_with_a_red_catch_up_says_to_file_a_priority_0_brief(repo, tmp_path):
    """REQ-039: brief #371 answers 2 and 4 (`leave` with a red catch-up)."""
    checks = [
        check("governance", "failure", HEAD, "2026-10-30T12:00:00Z", 7),
        check("proof", "success", HEAD, "2026-10-30T12:01:00Z", 8),
    ]
    folder = api(tmp_path, DISABLED, MERGES, checks)
    proc = local_mode(repo, folder, "leave")
    assert proc.returncode == 3, proc.stdout
    out = proc.stdout
    assert "catch-up governance: failure on ccccccc" in out
    assert "catch-up: red" in out and "file a priority-0 brief" in out


def test_a_run_before_local_mode_is_no_catch_up(repo, tmp_path):
    """REQ-039: brief #371 answer 2 (only a run after local mode began counts; a run refused by a
    billing block before the workflows were disabled is not the catch-up)."""
    checks = [check("governance", "failure", HEAD, "2026-10-27T20:00:00Z", 3)]
    folder = api(tmp_path, DISABLED, MERGES, checks)
    proc = local_mode(repo, folder, "leave")
    assert proc.returncode == 0, proc.stdout
    assert "catch-up: not run yet" in proc.stdout
    assert "failure" not in proc.stdout


def test_a_catch_up_still_running_is_named_and_not_green(repo, tmp_path):
    """REQ-039: brief #371 answer 2 (a run in progress)."""
    checks = [
        check("governance", None, HEAD, "2026-10-30T12:00:00Z", 7),
        check("proof", "success", HEAD, "2026-10-30T12:01:00Z", 8),
    ]
    folder = api(tmp_path, DISABLED, MERGES, checks)
    out = local_mode(repo, folder, "leave").stdout
    assert "catch-up governance: running on ccccccc" in out
    assert "catch-up: green" not in out


def test_a_required_check_without_a_run_is_not_run_yet(repo, tmp_path):
    """REQ-039: brief #371 answer 2 (one required check ran, the other did not)."""
    checks = [check("governance", "success", HEAD, "2026-10-30T12:00:00Z", 7)]
    folder = api(tmp_path, DISABLED, MERGES, checks)
    out = local_mode(repo, folder, "leave").stdout
    assert "catch-up governance: success on ccccccc" in out
    assert "catch-up proof: not run yet" in out
    assert "catch-up: green" not in out


def test_leave_write_enables_each_disabled_workflow_after_listing_the_merges(repo, tmp_path):
    """REQ-039: brief #371 answers 1, 2 and 4 (`--write` makes one call per workflow)."""
    folder = api(tmp_path, DISABLED, MERGES)
    proc = local_mode(repo, folder, "leave", "--write")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert calls(folder) == [
        f"PUT /repos/{REPO}/actions/workflows/101/enable",
        f"PUT /repos/{REPO}/actions/workflows/102/enable",
        f"PUT /repos/{REPO}/actions/workflows/103/enable",
    ]
    out = proc.stdout
    assert "enabled governance.yml (id 102)" in out
    assert "merged on local evidence: 2" in out


def test_leave_write_reports_a_refused_enable_and_makes_the_rest(repo, tmp_path):
    """REQ-039: brief #371 answer 4 (a refused call on leave)."""
    folder = api(tmp_path, DISABLED, MERGES)
    refuse(folder, "put-101-enable", 403)
    proc = local_mode(repo, folder, "leave", "--write")
    assert proc.returncode == 3, proc.stdout
    assert len(calls(folder)) == 3
    assert "refused agk-route.yml (id 101): HTTP 403" in proc.stdout
    assert "enabled project-build.yml (id 103)" in proc.stdout


def test_leave_without_a_record_issue_takes_the_start_from_since(repo, tmp_path):
    """REQ-039: brief #371 answer 2 (with no open record issue, `--since` gives the start; without
    either the start is unknown, nothing is enabled and the exit is 4: verdict on 7c0028a, items 3
    and 4)."""
    folder = api(tmp_path, DISABLED, MERGES, issues=OTHER_ISSUES)
    proc = local_mode(repo, folder, "leave", "--write")
    assert proc.returncode == 4, proc.stdout
    out = proc.stdout
    assert "local mode since: unknown (no open local-mode record issue; give --since" in out
    assert "merged on local evidence: unknown" in out
    assert "catch-up: unknown (the start is unknown)" in out
    assert "governance.yml (id 102, the start of local mode is unknown)" in out
    assert calls(folder) == []
    out = local_mode(repo, folder, "leave", "--since", "2026-10-28").stdout
    assert "local mode since: 2026-10-28T00:00:00Z (--since)" in out
    assert "merged on local evidence: 2" in out


def test_pull_requests_that_cannot_be_read_are_unknown_not_zero(repo, tmp_path):
    """REQ-039: brief #371 answer 2 (an unreadable list is never 0)."""
    folder = api(tmp_path, DISABLED, MERGES)
    refuse(folder, "pulls", 403)
    proc = local_mode(repo, folder, "leave")
    assert proc.returncode == 4, proc.stdout
    out = proc.stdout
    assert "merged on local evidence: unknown (the pull requests cannot be read: refused)" in out


def test_check_runs_that_cannot_be_read_are_unknown(repo, tmp_path):
    """REQ-039: brief #371 answer 2 (an unreadable catch-up is never green)."""
    folder = api(tmp_path, DISABLED, MERGES)
    refuse(folder, "check-runs", 403)
    proc = local_mode(repo, folder, "leave")
    assert proc.returncode == 4, proc.stdout
    out = proc.stdout
    assert "catch-up: unknown (the check runs cannot be read: refused)" in out


def test_the_required_checks_are_read_from_the_setting(repo, tmp_path):
    """REQ-039: brief #371 answer 2 (each required check: `required_checks` in agk.toml)."""
    repo.write("agk.toml", 'default_branch = "main"\nrequired_checks = ["build"]\n')
    checks = [check("build", "success", HEAD, "2026-10-30T12:00:00Z", 7)]
    folder = api(tmp_path, DISABLED, MERGES, checks)
    out = local_mode(repo, folder, "leave").stdout
    assert "catch-up build: success on ccccccc" in out
    assert "catch-up: green" in out
    assert "governance" not in out.split("catch-up", 1)[1]


MATRIX_TOML = 'default_branch = "main"\nrequired_checks = ["governance", "kit-suite"]\n'


def test_2597_a_listed_matrix_job_is_caught_up_by_its_runs(repo, tmp_path):
    """REQ-071: brief #2597 (a listed `kit-suite` runs on main as `kit-suite (1)` to `(4)`)."""
    repo.write("agk.toml", MATRIX_TOML)
    checks = [check("governance", "success", HEAD, "2026-10-30T12:00:00Z", 7)]
    checks += [
        check(f"kit-suite ({i})", "success", HEAD, "2026-10-30T12:01:00Z", 10 + i)
        for i in range(1, 5)
    ]
    checks.append(check("kit-suite-extra", "failure", HEAD, "2026-10-30T12:02:00Z", 20))
    out = local_mode(repo, api(tmp_path, DISABLED, MERGES, checks), "leave").stdout
    assert "catch-up kit-suite: success on ccccccc" in out
    assert "catch-up: green" in out


def test_2597_one_red_shard_makes_the_catch_up_red(repo, tmp_path):
    """REQ-071: brief #2597 (a red `kit-suite (3)` is a red `kit-suite`)."""
    repo.write("agk.toml", MATRIX_TOML)
    checks = [check("governance", "success", HEAD, "2026-10-30T12:00:00Z", 7)]
    checks += [
        check(f"kit-suite ({i})", "failure" if i == 3 else "success", HEAD,
              "2026-10-30T12:01:00Z", 10 + i)
        for i in range(1, 5)
    ]  # fmt: skip
    proc = local_mode(repo, api(tmp_path, DISABLED, MERGES, checks), "leave")
    assert proc.returncode == 3, proc.stdout
    assert "catch-up kit-suite: failure on ccccccc" in proc.stdout
    assert "catch-up: red on ccccccc (kit-suite)" in proc.stdout


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["start"],
        ["enter", "--since", "2026-10-28"],
        ["leave", "--since", "yesterday"],
        ["enter", "--bogus"],
    ],
)
def test_usage(repo, tmp_path, args):
    """REQ-039: brief #371 answer 1 (usage)."""
    repo.write("agk.toml", 'default_branch = "main"\n')
    proc = repo.run("local_mode.py", *args)
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "usage: local_mode.py" in proc.stderr


def test_the_script_makes_no_network_call_of_its_own():
    """REQ-039: brief #371 answer 1 (`gh` holds the credential; the script holds none)."""
    text = (SCRIPTS / "local_mode.py").read_text(encoding="utf-8")
    for word in ("urllib", "http.client", "requests", "socket", "token"):
        assert f"import {word}" not in text and f"from {word}" not in text, word
    assert "shell=True" not in text


def test_an_unreadable_head_commit_is_unknown_and_exits_4(repo, tmp_path):
    """REQ-039: verdict on 7c0028a, item 4 (a 404 on the head commit)."""
    folder = api(tmp_path, DISABLED, MERGES)
    refuse(folder, "commit", 404)
    proc = local_mode(repo, folder, "leave")
    assert proc.returncode == 4, proc.stdout
    assert "catch-up: unknown (the default branch cannot be read: missing)" in proc.stdout


def test_an_unreadable_record_issue_list_is_unknown_and_enables_nothing(repo, tmp_path):
    """REQ-039: verdict on 7c0028a, items 3 and 4 (the open issues cannot be read: 502)."""
    folder = api(tmp_path, DISABLED, MERGES)
    refuse(folder, "issues", 502)
    proc = local_mode(repo, folder, "leave", "--write")
    assert proc.returncode == 4, proc.stdout
    assert "local mode since: unknown (the open issues cannot be read: unreadable" in proc.stdout
    assert calls(folder) == []


def test_a_workflow_disabled_before_local_mode_is_left_as_it_is_and_sets_no_start(repo, tmp_path):
    """REQ-039: verdict on 7c0028a, item 3 (a workflow a person turned off in 2025 is not enabled,
    is named, and does not move the start back)."""
    old = workflow(107, "deploy.yml", "disabled_manually", "2025-01-01T00:00:00Z")
    folder = api(tmp_path, [*DISABLED, old], MERGES)
    proc = local_mode(repo, folder, "leave", "--write")
    assert proc.returncode == 0, proc.stdout
    out = proc.stdout
    assert "left as is: deploy.yml (id 107, disabled before local mode)" in out
    assert f"local mode since: {START} (the record issue #77)" in out
    assert "2025" not in out.replace("deploy.yml (id 107, disabled before local mode)", "")
    assert not any("/107/" in line for line in calls(folder)), calls(folder)
    assert len(calls(folder)) == 3
    assert "workflows disabled for local mode: 3" in out


def test_the_start_is_the_day_of_the_record_issue_when_its_title_names_no_day(repo, tmp_path):
    """REQ-039: verdict on 7c0028a, item 3 (the opening of the record issue)."""
    record = {"number": 78, "title": "Local mode since today", "created_at": SINCE}
    folder = api(tmp_path, DISABLED, MERGES, issues=[record])
    out = local_mode(repo, folder, "leave").stdout
    assert f"local mode since: {START} (the record issue #78)" in out


@pytest.mark.parametrize("command", ["enter", "leave"])
def test_write_is_refused_inside_an_agent_session(repo, tmp_path, command):
    """REQ-039: verdict on 7c0028a, item 1 (`--write` refuses while the session setting is set,
    naming the setting, never its value, and makes no call)."""
    folder = api(tmp_path, ACTIVE if command == "enter" else DISABLED, MERGES)
    proc = local_mode(repo, folder, command, "--write", session="agent-value-xyz")
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "--write is refused inside an agent session" in proc.stdout
    assert "environment setting: CLAUDECODE" in proc.stdout
    assert "agent-value-xyz" not in proc.stdout + proc.stderr
    assert calls(folder) == []


def test_the_dry_run_still_works_inside_an_agent_session(repo, tmp_path):
    """REQ-039: verdict on 7c0028a, item 1 (a session may read; only `--write` is refused)."""
    folder = api(tmp_path, ACTIVE)
    proc = local_mode(repo, folder, "enter", session="1")
    assert proc.returncode == 0, proc.stdout
    assert calls(folder) == []


def test_the_settings_deny_write_to_a_session():
    """REQ-039: verdict on 7c0028a, item 1 (`.claude/settings.json` denies `local_mode.py` with
    `--write`, in each spelling a session would type)."""
    settings = json.loads(
        (SCRIPTS.parents[1] / ".claude" / "settings.json").read_text(encoding="utf-8")
    )
    deny = settings["permissions"]["deny"]
    for entry in (
        "Bash(python3 scripts/agk/local_mode.py *--write*)",
        "Bash(python scripts/agk/local_mode.py *--write*)",
        "Bash(*local_mode.py*--write*)",
    ):
        assert entry in deny, entry


# --- brief #982 answer 3: `enter` when every workflow is already off by hand ---------------------

ALL_OFF = [
    workflow(101, "agk-route.yml", "disabled_manually", "2026-11-02T08:05:00Z"),
    workflow(102, "governance.yml", "disabled_manually", "2026-11-01T22:40:00Z"),
    workflow(103, "project-build.yml", "disabled_manually", "2026-11-02T08:07:00Z"),
]
ALL_OFF_DAY = "2026-11-01"  # the day of the earliest of them, the one `leave --since` takes
TITLE = f"Local mode since {ALL_OFF_DAY}"
LEAVE = f"leave: python3 scripts/agk/local_mode.py leave --since {ALL_OFF_DAY}"


def test_enter_with_every_workflow_off_prints_the_record_call_and_the_leave_command(repo, tmp_path):
    """REQ-013: brief #982 answer 3 (the dry run names the record it would open; writes nothing)."""
    folder = api(tmp_path, ALL_OFF, issues=OTHER_ISSUES)
    proc = local_mode(repo, folder, "enter")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    out = proc.stdout.splitlines()
    assert "active workflows: 0" in out
    assert f"already off: 3 workflows disabled by hand, the earliest on {ALL_OFF_DAY}" in out
    assert any(
        ln.startswith(f'record: gh api --method POST repos/{REPO}/issues -f title="{TITLE}"')
        for ln in out
    ), out
    assert out[-1] == LEAVE
    assert calls(folder) == []


def test_enter_write_with_every_workflow_off_opens_the_record_in_the_form_leave_reads(
    repo, tmp_path
):
    """REQ-013: brief #982 answer 3 (one POST; `leave` then reads that start without --since)."""
    folder = api(tmp_path, ALL_OFF, issues=OTHER_ISSUES)
    proc = local_mode(repo, folder, "enter", "--write")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert calls(folder) == [f"POST /repos/{REPO}/issues title={TITLE}"]
    assert f"recorded: {TITLE}" in proc.stdout.splitlines()
    assert proc.stdout.splitlines()[-1] == LEAVE
    # The issue as GitHub would list it: `leave` takes the start from it, and enables all three.
    record = {"number": 90, "title": TITLE, "created_at": "2026-11-02T08:09:00Z"}
    folder = api(tmp_path, ALL_OFF, issues=[*OTHER_ISSUES, record])
    proc = local_mode(repo, folder, "leave")
    assert f"local mode since: {ALL_OFF_DAY}T00:00:00Z (the record issue #90)" in proc.stdout
    assert "workflows disabled for local mode: 3" in proc.stdout


def test_the_printed_leave_command_enables_every_workflow_that_was_off(repo, tmp_path):
    """REQ-013: brief #982 answer 3 (the exact command works without a record issue)."""
    folder = api(tmp_path, ALL_OFF, issues=OTHER_ISSUES)
    proc = local_mode(repo, folder, "leave", "--since", ALL_OFF_DAY, "--write")
    assert "workflows disabled for local mode: 3" in proc.stdout, proc.stdout
    assert len([c for c in calls(folder) if c.endswith("/enable")]) == 3


def test_enter_with_a_record_issue_already_open_opens_no_second_one(repo, tmp_path):
    """REQ-013: brief #982 answer 3 (keep exactly one record issue open)."""
    folder = api(tmp_path, ALL_OFF)
    proc = local_mode(repo, folder, "enter", "--write")
    assert proc.returncode == 0, proc.stdout
    assert calls(folder) == []
    assert "record: the record issue #77 is open" in proc.stdout
    assert proc.stdout.splitlines()[-1] == LEAVE


def test_enter_with_unreadable_issues_opens_nothing_and_is_unknown(repo, tmp_path):
    """REQ-013: brief #982 answer 3 (an unreadable list never opens a second record)."""
    folder = api(tmp_path, ALL_OFF)
    refuse(folder, "issues", 403)
    proc = local_mode(repo, folder, "enter", "--write")
    assert proc.returncode == 4, proc.stdout
    assert calls(folder) == []
    assert "record: unknown (the open issues cannot be read" in proc.stdout
    assert proc.stdout.splitlines()[-1] == LEAVE


def test_a_refused_record_call_is_reported(repo, tmp_path):
    """REQ-013: brief #982 answer 3"""
    folder = api(tmp_path, ALL_OFF, issues=OTHER_ISSUES)
    refuse(folder, "post-issues", 403)
    proc = local_mode(repo, folder, "enter", "--write")
    assert proc.returncode == 3, proc.stdout
    assert any(ln.startswith("refused record: HTTP 403") for ln in proc.stdout.splitlines())


def test_enter_with_some_workflows_still_active_records_nothing(repo, tmp_path):
    """REQ-013: brief #982 answer 3 (only when every workflow is off by hand)."""
    folder = api(tmp_path, [*ALL_OFF, workflow(104, "x.yml", "active")], issues=OTHER_ISSUES)
    out = local_mode(repo, folder, "enter").stdout
    assert "already off" not in out and "leave:" not in out
    # brief #2216 answer 2 (ADR-0917): the dry run of the switch names the record call it would make
    assert f'record: gh api --method POST repos/{REPO}/issues -f title="Local mode since ' in out
    assert calls(folder) == []


# --- the switch opens its own record (brief #2216, ADR-0917) -------------------------------------


def today() -> str:
    from datetime import UTC, datetime

    return datetime.now(UTC).strftime("%Y-%m-%d")


def test_req069_enter_write_with_active_workflows_opens_one_record_issue(repo, tmp_path):
    """REQ-069: brief #2216 answer 2 (disables, then opens `Local mode since <today>`)."""
    folder = api(tmp_path, ACTIVE, issues=OTHER_ISSUES)
    proc = local_mode(repo, folder, "enter", "--write")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    title = f"Local mode since {today()}"
    log = calls(folder)
    assert log[:3] == [f"PUT /repos/{REPO}/actions/workflows/{w}/disable" for w in (101, 102, 103)]
    assert log[3:] == [f"POST /repos/{REPO}/issues title={title}"]
    assert f"recorded: {title}" in proc.stdout.splitlines()
    assert "next: open the record issue" not in proc.stdout


def test_req069_enter_write_with_a_record_open_opens_none(repo, tmp_path):
    """REQ-069: brief #2216 answer 2 (none when one is open)."""
    folder = api(tmp_path, ACTIVE)
    proc = local_mode(repo, folder, "enter", "--write")
    assert proc.returncode == 0, proc.stdout
    assert not any(c.startswith("POST ") for c in calls(folder))
    assert "record: the record issue #77 is open; no second one is opened" in proc.stdout


def test_req069_a_refused_record_after_the_disables_exits_3(repo, tmp_path):
    """REQ-069: brief #2216 answer 2 (a refused post prints `refused record: HTTP <code>`)."""
    folder = api(tmp_path, ACTIVE, issues=OTHER_ISSUES)
    refuse(folder, "post-issues", 403)
    proc = local_mode(repo, folder, "enter", "--write")
    assert proc.returncode == 3, proc.stdout
    assert "refused record: HTTP 403" in proc.stdout.splitlines()


def test_req069_a_refused_disable_opens_no_record(repo, tmp_path):
    """REQ-069: brief #2216 answer 2, the conservative reading: a workflow still on records none."""
    folder = api(tmp_path, ACTIVE, issues=OTHER_ISSUES)
    refuse(folder, "put-102-disable", 403)
    proc = local_mode(repo, folder, "enter", "--write")
    assert proc.returncode == 3, proc.stdout
    assert not any(c.startswith("POST ") for c in calls(folder))
    assert "record: not opened (a workflow is still active)" in proc.stdout


GUIDE_CLAIMS = {  # what a step of the guide says the command does -> the line its output prints
    "disables the workflows": "disabled ",
    "opens the record issue": "recorded: Local mode since ",
}


def test_req069_each_guide_step_naming_enter_write_is_what_the_command_does(repo, tmp_path):
    """REQ-069: brief #2216 answer 6 (a guide step and its command cannot drift apart again)."""
    guide = (Path(__file__).resolve().parents[2] / "docs/guides/local-mode.md").read_text("utf-8")
    section = guide.split("## Enter local mode", 1)[1].split("\n## ", 1)[0]
    steps = [s for s in re.split(r"\n(?=\d+\. )", section) if "local_mode.py enter --write" in s]
    assert steps, "the guide names the switch"
    folder = api(tmp_path, ACTIVE, issues=OTHER_ISSUES)
    out = local_mode(repo, folder, "enter", "--write").stdout
    said = [c for c in GUIDE_CLAIMS if any(c in " ".join(s.split()) for s in steps)]
    assert set(said) == set(GUIDE_CLAIMS), said
    for claim in said:
        assert any(ln.startswith(GUIDE_CLAIMS[claim]) for ln in out.splitlines()), claim
