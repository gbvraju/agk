"""Tests of scripts/agk/doctor.py (SPEC-0006). No network: `gh` is never called except by stubs."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest
from doctor import CHECKS, RULESET_IDS, targets_default

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "agk" / "doctor.py"
FIXTURES = Path(__file__).parent / "fixtures" / "doctor"
CASES = sorted(p.name for p in FIXTURES.iterdir() if p.is_dir())
IDS = list(CHECKS)
REMOTE = {
    "ruleset-missing",
    *RULESET_IDS,
    "repo-auto-merge",
    "repo-delete-branch",
    "drift-workflow-state",
    "issues-disabled",
    "default-branch-config",
    "brief-label",
    "brief-finished",
    "brief-broad-touches",
    "tier-use",
    "actions-minutes",
    "actions-setting",  # the repository variable AGK_ACTIONS (brief #2410)
}
KIT_REMOTE = {"kit-behind"}  # read from the kit's own repository (brief #320), not the target's
LOCAL = set(IDS) - REMOTE - KIT_REMOTE


def overlay(src: Path, dst: Path) -> None:
    if src.is_dir():
        shutil.copytree(src, dst, dirs_exist_ok=True)


def prepare(case: str, tmp_path: Path) -> dict[str, Path]:
    """root (a git work tree), api and kit directories for a case: `ok` with the case laid over."""
    root, api, kit = tmp_path / "root", tmp_path / "api", tmp_path / "kit"
    meta = json.loads((FIXTURES / case / "case.json").read_text(encoding="utf-8"))
    for name, target in (("tree", root), ("api", api), ("kit", kit)):
        overlay(FIXTURES / "ok" / name, target)
        overlay(FIXTURES / case / name, target)
    for rel in meta.get("delete", []):
        (root / rel).unlink()
    subprocess.run(["git", "init", "-q", str(root)], check=True)  # nosec B603 B607 - fixed argument list, no shell
    if meta.get("origin_head", True):
        subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
            [
                "git",
                "-C",
                str(root),
                "symbolic-ref",
                "refs/remotes/origin/HEAD",
                "refs/remotes/origin/main",
            ],
            check=True,
        )
    return {"root": root, "api": api, "kit": kit}


def stub_gh(directory: Path, body: str = "exit 1") -> Path:
    """A `gh` on PATH that records every call, then runs `body`."""
    directory.mkdir(parents=True, exist_ok=True)
    log = directory / "gh-calls"
    gh = directory / "gh"
    gh.write_text(f'#!/bin/sh\necho "$@" >> "{log}"\n{body}\n')
    gh.chmod(0o755)
    return log


def doctor(*args: str, path: str | None = None, cwd: Path | None = None):
    env = {k: v for k, v in os.environ.items() if k not in ("GITHUB_BASE_REF", "AGK_BASE", "CI")}
    if path is not None:
        env["PATH"] = path
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, env=env, cwd=cwd
    )


def run_case(case: str, tmp_path: Path, *extra: str, kit: bool = True):
    dirs = prepare(case, tmp_path)
    stub = tmp_path / "bin"
    log = stub_gh(stub)
    args = ["--api-dir", str(dirs["api"]), "--repo", "example-owner/example-repo", *extra]
    if kit:
        args += ["--kit-root", str(dirs["kit"])]
    proc = doctor(*args, str(dirs["root"]), path=f"{stub}{os.pathsep}{os.environ['PATH']}")
    return proc, log, dirs


def checks_of(stdout: str) -> dict[str, dict]:
    return {c["id"]: c for c in json.loads(stdout)["checks"]}


def expected_exit(report: dict[str, dict]) -> int:
    if any(c["status"] == "fail" and c["severity"] == "error" for c in report.values()):
        return 1
    return 4 if any(c["status"] != "ok" for c in report.values()) else 0


@pytest.mark.parametrize("case", CASES)
def test_ac1_each_case_reports_exactly_its_misconfiguration(case, tmp_path):
    """REQ-002 AC1: rules 5, 7, 12, 15 (the ids that fail and the ones that cannot be checked)."""
    meta = json.loads((FIXTURES / case / "case.json").read_text(encoding="utf-8"))
    proc, log, _ = run_case(case, tmp_path, "--json")
    report = checks_of(proc.stdout)
    assert list(report) == IDS
    assert sorted(i for i, c in report.items() if c["status"] == "fail") == meta["fail"]
    cannot = {i: c["reason"] for i, c in report.items() if c["status"] == "cannot-check"}
    assert cannot == meta["cannot"]
    assert proc.returncode == expected_exit(report)
    assert not log.exists(), "gh must never be called with --api-dir"


def test_ac1_the_ok_case_reports_none_and_exits_0(tmp_path):
    """REQ-002 AC1: rule 16."""
    proc, _, _ = run_case("ok", tmp_path)
    assert proc.returncode == 0, proc.stdout
    assert "FAIL" not in proc.stdout and "??" not in proc.stdout
    assert proc.stdout.splitlines()[0] == "agk doctor 9.9.9"
    assert proc.stdout.splitlines()[-1] == "summary: 63 ok, 0 fail, 0 cannot-check"


def test_ac1_stricter_than_the_minimum_is_ok(tmp_path):
    """REQ-002 AC1: rule 7 (1+ approvals, a team approver, an extra check, an extra rule)."""
    proc, _, dirs = run_case("stricter-ok", tmp_path)
    assert proc.returncode == 0, proc.stdout
    ruleset = json.loads((dirs["api"] / "ruleset-1.json").read_text(encoding="utf-8"))
    params = next(r for r in ruleset["rules"] if r["type"] == "pull_request")["parameters"]
    assert params["required_approving_review_count"] == 1 and params["required_reviewers"]
    assert "rebase" in params["allowed_merge_methods"]


def test_ac1_no_ruleset_makes_the_other_ruleset_checks_unknown_not_ok(tmp_path):
    """REQ-002 AC1: rules 3 and 5 (nothing is ok because nothing could be read)."""
    proc, _, _ = run_case("no-ruleset", tmp_path, "--json")
    report = checks_of(proc.stdout)
    assert report["ruleset-missing"]["status"] == "fail"
    assert all(report[i]["reason"] == "no-ruleset" for i in RULESET_IDS)
    assert proc.returncode == 1


def test_ac1_a_403_is_cannot_check_never_ruleset_missing(tmp_path):
    """REQ-002 AC1: rule 6."""
    proc, _, _ = run_case("no-admin", tmp_path, "--json")
    report = checks_of(proc.stdout)
    assert report["ruleset-missing"]["status"] == "cannot-check"
    assert report["ruleset-missing"]["reason"] == "no-admin"
    assert proc.returncode == 4  # cannot-check never exits 0, and it is not an error finding


def test_ac1_warn_findings_exit_4_and_error_findings_exit_1(tmp_path):
    """REQ-002 AC1: rule 12."""
    assert run_case("auto-merge-off", tmp_path / "a")[0].returncode == 4
    assert run_case("bypass-actor", tmp_path / "b")[0].returncode == 1


def test_ac1_text_and_json_carry_the_same_findings(tmp_path):
    """REQ-002 AC1: rule 11."""
    for case in ("version-mismatch", "no-admin", "vendored-edited"):
        text, _, _ = run_case(case, tmp_path / case / "t")
        data, _, _ = run_case(case, tmp_path / case / "j", "--json")
        report = checks_of(data.stdout)
        marks = {"ok": "ok", "fail": "FAIL", "cannot-check": "??"}
        # the gitleaks line of brief #632 (ADR-0306) is `secret_scan` in the JSON, the work-type
        # line of SPEC-0038 rule 5 is `work_type`, the licence grant of ADR-0596 is `licence`,
        # the absent knowledge tables of brief #2135 (ADR-0883) are `knowledge`
        skip = ("  ", "agk ", "summary", "secret scan: ", "work type: ", "warn licence-grant: ")
        skip += ("note: knowledge tables ",)
        lines = [ln for ln in text.stdout.splitlines() if not ln.startswith(skip)]
        found = json.loads(data.stdout)
        assert found["secret_scan"] in text.stdout.splitlines()
        assert found["work_type"] in text.stdout.splitlines()
        assert all(line in text.stdout.splitlines() for line in found["licence"])
        assert all(line in text.stdout.splitlines() for line in found["knowledge"])
        assert lines == [
            f"{marks[c['status']]} {c['id']} {c['severity']} {c['message']}"
            for c in report.values()
        ]
        assert text.returncode == data.returncode


def test_ac1_text_report_shape(tmp_path):
    """REQ-002 AC1: rule 10 (FAIL lines are followed by a fix, ?? lines by what is needed)."""
    proc, _, _ = run_case("version-mismatch", tmp_path)
    lines = proc.stdout.splitlines()
    i = lines.index(next(ln for ln in lines if ln.startswith("FAIL kit-version warn ")))
    assert lines[i + 1] == "  fix: run /agk:upgrade (SPEC-0008)"
    j = lines.index(next(ln for ln in lines if ln.startswith("?? vendored-missing error ")))
    assert lines[j + 1].startswith("  to check: ")
    assert lines[-1] == "summary: 59 ok, 2 fail, 2 cannot-check"


def test_ac1_json_has_sorted_keys_the_summary_and_no_timestamp(tmp_path):
    """REQ-002 AC1: rule 11."""
    proc, _, _ = run_case("vendored-edited", tmp_path, "--json")
    data = json.loads(proc.stdout)
    # `secret_scan`: the gitleaks line of brief #632 (ADR-0306); `work_type`: SPEC-0038 rule 5;
    # `licence`: the fixture names no grant (ADR-0596); `knowledge`: brief #2135 (ADR-0883)
    assert list(data) == sorted(data)
    keys = ["checks", "doctor", "knowledge", "licence", "secret_scan", "summary", "work_type"]
    assert list(data) == keys
    assert data["summary"] == {"cannot-check": 0, "fail": 1, "ok": 62}
    for check in data["checks"]:
        assert list(check) == sorted(check)
        assert (check["status"] == "cannot-check") == ("reason" in check)
    assert "T" not in proc.stdout.split('"doctor"')[1][:20]


@pytest.mark.parametrize("case", CASES)
def test_ac1_runs_are_byte_identical(case, tmp_path):
    """REQ-002 AC1: rules 10, 11 and 17."""
    for flag in ([], ["--json"]):
        one, _, _ = run_case(case, tmp_path / "1", *flag)
        two, _, _ = run_case(case, tmp_path / "2", *flag)
        assert one.stdout == two.stdout and one.returncode == two.returncode


def test_ac1_messages_name_settings_not_values(tmp_path):
    """REQ-002 AC1: rule 4 (no identifier or count of a found value appears in a message)."""
    proc, _, _ = run_case("bypass-actor", tmp_path, "--json")
    message = checks_of(proc.stdout)["ruleset-bypass"]["message"]
    assert "bypass_actors" in message
    for found in ("RepositoryRole", "always", "actor_id", "5"):
        assert found not in message.split()


def test_ac1_the_vendored_message_lists_paths(tmp_path):
    """REQ-002 AC1: rule 8."""
    proc, _, _ = run_case("vendored-missing", tmp_path, "--json")
    assert "scripts/agk/y.txt" in checks_of(proc.stdout)["vendored-missing"]["message"]


def test_ac1_without_kit_root_the_three_kit_checks_cannot_be_checked(tmp_path):
    """REQ-002 AC1: rule 8."""
    proc, _, _ = run_case("ok", tmp_path, "--json", kit=False)
    report = checks_of(proc.stdout)
    for check in ("kit-version", "vendored-missing", "vendored-differs"):
        assert (report[check]["status"], report[check]["reason"]) == ("cannot-check", "no-kit-root")
    assert json.loads(proc.stdout)["doctor"] == "unknown"
    assert proc.returncode == 4


def test_ac1_a_kit_without_a_manifest_is_bad_response(tmp_path):
    """REQ-002 AC1: rule 3."""
    dirs = prepare("ok", tmp_path)
    (dirs["kit"] / "kit" / "manifest.json").unlink()
    proc = doctor(
        "--api-dir", str(dirs["api"]), "--kit-root", str(dirs["kit"]), "--json", str(dirs["root"])
    )
    report = checks_of(proc.stdout)
    assert report["vendored-differs"]["reason"] == "bad-response"


# --- adopt targets: verbatim files, skips and marked blocks --------------------------------------


def adopt_target(tmp_path: Path, gitignore: str) -> dict[str, Path]:
    dirs = prepare("ok", tmp_path)
    kit, root = dirs["kit"], dirs["root"]
    manifest = {
        "kit_version": "9.9.9",
        "verbatim": ["Makefile", ".gitignore", "a.txt", ".github/CODEOWNERS"],
        "templates": {},
        "rendered": [".github/CODEOWNERS"],
        "adopt": {
            "skip": ["Makefile"],
            "blocks": {".gitignore": "hash", ".github/CODEOWNERS": "hash"},
            "templates": {},
        },
    }
    (kit / "kit" / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (kit / "Makefile").write_text("kit makefile\n", encoding="utf-8")
    (kit / ".gitignore").write_text("*.pyc\n", encoding="utf-8")
    (kit / "a.txt").write_text("a\n", encoding="utf-8")
    (kit / ".github").mkdir(exist_ok=True)
    (kit / ".github" / "CODEOWNERS").write_text("* @kit\n", encoding="utf-8")
    (root / "Makefile").write_text("the project's own makefile\n", encoding="utf-8")
    (root / ".gitignore").write_text(gitignore, encoding="utf-8")
    (root / "a.txt").write_text("a\n", encoding="utf-8")
    (root / "agk.toml").write_text('mode = "adopt"\nversion = "9.9.9"\n', encoding="utf-8")
    return dirs


def adopt_report(dirs: dict[str, Path]) -> dict[str, dict]:
    proc = doctor(
        "--api-dir", str(dirs["api"]), "--kit-root", str(dirs["kit"]), "--json", str(dirs["root"])
    )
    return checks_of(proc.stdout)


def test_ac1_adopt_compares_inside_the_markers_only(tmp_path):
    """REQ-002 AC1: rule 8 (text around the block, a skipped Makefile, CODEOWNERS not compared)."""
    mine = "build/\n# >>> agk\n*.pyc\n# <<< agk\nmy-own-line\n"
    report = adopt_report(adopt_target(tmp_path, mine))
    assert report["vendored-differs"]["status"] == "ok"
    assert report["vendored-missing"]["status"] == "ok"


def test_ac1_adopt_block_edited_inside_the_markers_differs(tmp_path):
    """REQ-002 AC1: rule 8."""
    report = adopt_report(adopt_target(tmp_path, "# >>> agk\n*.pyc\nsecret.txt\n# <<< agk\n"))
    assert report["vendored-differs"]["status"] == "fail"
    assert ".gitignore" in report["vendored-differs"]["message"]


def test_ac1_adopt_without_markers_and_broken_markers_differ(tmp_path):
    """REQ-002 AC1: rule 8 (a .gitignore with the content but no markers is not the block)."""
    for i, text in enumerate(
        ["*.pyc\n", "# >>> agk\n*.pyc\n", "# >>> agk\n*.pyc\n# <<< agk\n" * 2]
    ):
        report = adopt_report(adopt_target(tmp_path / str(i), text))
        assert report["vendored-differs"]["status"] == "fail", text


def test_ac1_adopt_edited_verbatim_file_differs_and_missing_one_is_missing(tmp_path):
    """REQ-002 AC1: rule 8."""
    dirs = adopt_target(tmp_path, "# >>> agk\n*.pyc\n# <<< agk\n")
    (dirs["root"] / "a.txt").write_text("changed\n", encoding="utf-8")
    assert adopt_report(dirs)["vendored-differs"]["status"] == "fail"
    (dirs["root"] / "a.txt").unlink()
    report = adopt_report(dirs)
    assert report["vendored-missing"]["status"] == "fail"


def test_ac1_an_unknown_mode_cannot_be_checked(tmp_path):
    """REQ-002 AC1: rule 8."""
    dirs = prepare("ok", tmp_path)
    (dirs["root"] / "agk.toml").write_text('mode = "other"\nversion = "9.9.9"\n', encoding="utf-8")
    report = adopt_report(dirs)
    assert report["vendored-differs"]["reason"] == "bad-response"


# --- live mode: `gh` stubs -----------------------------------------------------------------------


def live(tmp_path: Path, body: str | None, *extra: str):
    """Run without --api-dir. body None: no `gh` at all on PATH."""
    dirs = prepare("ok", tmp_path)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "git").symlink_to(shutil.which("git") or "git")
    log = None
    if body is not None:
        log = stub_gh(bin_dir, body)
    proc = doctor(
        "--repo", "example-owner/example-repo", "--kit-root", str(dirs["kit"]), "--json",
        *extra, str(dirs["root"]), path=str(bin_dir),
    )  # fmt: skip
    return proc, log, dirs


def test_ac1_no_gh_makes_every_remote_check_cannot_check(tmp_path):
    """REQ-002 AC1: rules 3 and 15 (`no-gh`); the local checks still run."""
    proc, _, _ = live(tmp_path, None)
    report = checks_of(proc.stdout)
    for check in REMOTE:
        assert (report[check]["status"], report[check]["reason"]) == ("cannot-check", "gh-missing")
    assert (report["kit-behind"]["status"], report["kit-behind"]["reason"]) == (
        "cannot-check",
        "gh-missing",
    )
    assert all(report[c]["status"] == "ok" for c in LOCAL)
    assert proc.returncode == 4


def test_ac1_gh_not_authenticated(tmp_path):
    """REQ-002 AC1: rule 3."""
    body = 'echo "To get started with GitHub CLI, please run:  gh auth login" >&2; exit 4'
    proc, log, _ = live(tmp_path, body)
    report = checks_of(proc.stdout)
    assert {report[c]["reason"] for c in REMOTE} == {"gh-unauthenticated"}
    assert log.exists()


def test_ac1_gh_403_and_offline_are_classified(tmp_path):
    """REQ-002 AC1: rule 3."""
    body = (
        'echo \'{"message":"Must have admin rights","status":"403"}\'; '
        'echo "gh: HTTP 403" >&2; exit 1'
    )
    proc, _, _ = live(tmp_path / "a", body)
    assert {checks_of(proc.stdout)[c]["reason"] for c in REMOTE} == {"no-admin"}
    proc, _, _ = live(
        tmp_path / "b", 'echo "dial tcp: lookup api.github.com: no such host" >&2; exit 1'
    )
    assert {checks_of(proc.stdout)[c]["reason"] for c in REMOTE} == {"offline"}
    proc, _, _ = live(tmp_path / "c", "echo 'not json'")
    assert {checks_of(proc.stdout)[c]["reason"] for c in REMOTE} == {"bad-response"}


def test_ac1_live_mode_makes_only_get_reads_on_the_seven_paths(tmp_path):
    """REQ-002 AC1: rules 2 and 6 (the endpoints are exactly those of the rule)."""
    api = FIXTURES / "ok" / "api"
    body = (
        'case "$*" in\n'
        f"  *releases/latest) /bin/cat '{api}/kit-release.json';;\n"
        f"  *rulesets/1) /bin/cat '{api}/ruleset-1.json';;\n"
        f"  *rulesets) /bin/cat '{api}/rulesets.json';;\n"
        f"  *workflows/drift-audit.yml) /bin/cat '{api}/workflow-drift-audit.json';;\n"
        f"  *variables/AGK_ACTIONS) /bin/cat '{api}/variable-agk-actions.json'; "
        'echo "gh: Not Found (HTTP 404)" >&2; exit 1;;\n'
        f"  *labels/agk-brief) /bin/cat '{api}/label-agk-brief.json';;\n"
        f"  */issues*) /bin/cat '{api}/briefs-open.json';;\n"
        f"  */pulls*) /bin/cat '{api}/pulls-all.json';;\n"
        f"  *billing/actions) /bin/cat '{api}/billing.json';;\n"
        f"  *) /bin/cat '{api}/repo.json';;\n"
        "esac"
    )
    proc, log, _ = live(tmp_path, body)
    assert proc.returncode == 0, proc.stdout
    calls = sorted(log.read_text(encoding="utf-8").splitlines())
    base = "api --method GET repos/example-owner/example-repo"
    assert calls == sorted(
        [
            base,
            f"{base}/rulesets",
            f"{base}/rulesets/1",
            f"{base}/actions/workflows/drift-audit.yml",
            f"{base}/actions/variables/AGK_ACTIONS",  # actions-setting (brief #2410)
            f"{base}/labels/agk-brief",
            f"{base}/issues?state=open&labels=agk-brief&per_page=100",
            f"{base}/pulls?state=all&per_page=100",
            "api --method GET repos/example-owner/example-kit/releases/latest",
            # the account's Actions billing, for actions-minutes (brief #370)
            "api --method GET /users/example-owner/settings/billing/actions",
        ]
    )


def test_ac1_an_installed_report_workflow_adds_the_eighth_read_to_the_one_check(tmp_path):
    """REQ-002 AC1: the state of the product-report workflow is read only where the file exists."""
    api = FIXTURES / "report-installed" / "api"
    ok = FIXTURES / "ok" / "api"
    dirs = prepare("report-installed", tmp_path)
    stub = tmp_path / "bin"
    body = (
        'case "$*" in\n'
        f"  *releases/latest) /bin/cat '{ok}/kit-release.json';;\n"
        f"  *rulesets/1) /bin/cat '{ok}/ruleset-1.json';;\n"
        f"  *rulesets) /bin/cat '{ok}/rulesets.json';;\n"
        f"  *workflows/drift-audit.yml) /bin/cat '{ok}/workflow-drift-audit.json';;\n"
        f"  *workflows/product-report.yml) /bin/cat '{api}/workflow-product-report.json';;\n"
        f"  *variables/AGK_ACTIONS) /bin/cat '{ok}/variable-agk-actions.json'; "
        'echo "gh: Not Found (HTTP 404)" >&2; exit 1;;\n'
        f"  *labels/agk-brief) /bin/cat '{ok}/label-agk-brief.json';;\n"
        f"  */issues*) /bin/cat '{ok}/briefs-open.json';;\n"
        f"  */pulls*) /bin/cat '{ok}/pulls-all.json';;\n"
        f"  *billing/actions) /bin/cat '{ok}/billing.json';;\n"
        f"  *) /bin/cat '{ok}/repo.json';;\n"
        "esac"
    )
    log = stub_gh(stub, body)
    proc = doctor(
        "--repo", "example-owner/example-repo", "--kit-root", str(dirs["kit"]), "--json",
        str(dirs["root"]), path=f"{stub}{os.pathsep}{os.environ['PATH']}",
    )  # fmt: skip
    assert proc.returncode == 0, proc.stdout
    calls = log.read_text(encoding="utf-8").splitlines()
    base = "api --method GET repos/example-owner/example-repo"
    assert f"{base}/actions/workflows/product-report.yml" in calls
    # the eighth read, the kit's release (brief #320), billing (#370) and AGK_ACTIONS (#2410)
    assert len(calls) == 11
    assert checks_of(proc.stdout)["drift-workflow-state"]["status"] == "ok"


def test_ac1_no_new_check_id_for_the_report_workflow():
    """REQ-002 AC1: the amendment extends drift-workflow-state and adds no id."""
    assert not [i for i in IDS if "report" in i]
    assert IDS.count("drift-workflow-state") == 1


def test_ac1_no_github_origin_is_not_github(tmp_path):
    """REQ-002 AC1: rule 3 (no --repo and no origin remote on github.com)."""
    dirs = prepare("ok", tmp_path)
    stub = tmp_path / "bin"
    log = stub_gh(stub)
    proc = doctor(
        "--kit-root", str(dirs["kit"]), "--json", str(dirs["root"]),
        path=f"{stub}{os.pathsep}{os.environ['PATH']}",
    )  # fmt: skip
    report = checks_of(proc.stdout)
    assert {report[c]["reason"] for c in REMOTE} == {"not-github"}
    calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    assert all("example-kit/releases/latest" in c for c in calls)  # only the kit's own repository


# --- refusals, usage, read-only ---------------------------------------------------------------


def test_ac1_missing_agk_toml_is_a_refusal_with_no_checks(tmp_path):
    """REQ-002 AC1: rule 13."""
    proc = doctor(str(tmp_path))
    assert proc.returncode == 1
    assert proc.stdout.startswith("refused: agk.toml missing")
    assert "ruleset" not in proc.stdout


def test_ac1_root_must_be_a_directory(tmp_path):
    """REQ-002 AC1: rule 13."""
    assert doctor(str(tmp_path / "nope")).returncode == 1


def test_ac1_an_api_file_that_is_not_json_is_an_io_error(tmp_path):
    """REQ-002 AC1: rule 13."""
    dirs = prepare("ok", tmp_path)
    (dirs["api"] / "repo.json").write_text("{not json", encoding="utf-8")
    proc = doctor("--api-dir", str(dirs["api"]), str(dirs["root"]))
    assert proc.returncode == 3
    assert "api-dir" in proc.stdout


def test_ac1_usage_errors_exit_2(tmp_path):
    """REQ-002 AC1: rule 1."""
    assert doctor("--bogus").returncode == 2
    assert doctor("--repo").returncode == 2
    assert doctor("a", "b").returncode == 2


def tree_hash(root: Path) -> dict[str, str]:
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and ".git" not in p.relative_to(root).parts:
            out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def test_ac1_the_doctor_writes_nothing(tmp_path):
    """REQ-002 AC1: rule 2 (the work tree, the api and the kit are unchanged)."""
    dirs = prepare("vendored-edited", tmp_path)
    before = {k: tree_hash(v) for k, v in dirs.items()}
    stub = tmp_path / "bin"
    stub_gh(stub)
    doctor(
        "--api-dir", str(dirs["api"]), "--kit-root", str(dirs["kit"]), str(dirs["root"]),
        path=f"{stub}{os.pathsep}{os.environ['PATH']}",
    )  # fmt: skip
    assert {k: tree_hash(v) for k, v in dirs.items()} == before
    assert sorted(p.name for p in dirs["root"].iterdir() if p.name != ".git") == sorted(
        p.name for p in (FIXTURES / "ok" / "tree").iterdir()
    )


def test_ac1_default_root_is_the_current_directory(tmp_path):
    """REQ-002 AC1: rule 1."""
    dirs = prepare("ok", tmp_path)
    proc = doctor(
        "--api-dir", str(dirs["api"]), "--kit-root", str(dirs["kit"]), "--json", cwd=dirs["root"]
    )
    assert proc.returncode == 0, proc.stdout


def test_ac1_every_id_has_a_severity_and_a_printed_fix():
    """REQ-002 AC1: rule 5."""
    # `capacity`, ADR-0409; `state-labels`, ADR-0385; `merge-queue-setting`, ADR-0417;
    # `launch-adapter`, ADR-0525; `misplaced-settings`, ADR-0527; `reviewer-slots`, ADR-0528;
    # `model-names`, ADR-0530; `autopilot-settings`, ADR-0587;
    # `local-mode-switch`, ADR-0626; `merger-variable`, ADR-0654;
    # `tier-use`, `review-ceiling`, `slot-use`, ADR-0686; `layout`, ADR-0695;
    # `quality-settings`, ADR-0801; `domain-settings`, ADR-0804; `packs-settings`, ADR-0838;
    # `parts-settings`, ADR-0858; `actions-setting`, ADR-0653 (brief #2410);
    # `data-settings`, ADR-1083
    assert len(IDS) == 63
    for severity, ok_text, fail_text, fix in CHECKS.values():
        assert severity in ("error", "warn") and ok_text and fail_text and fix
    assert CHECKS["ruleset-missing"][3].endswith("use a ruleset (ADR-0001 decision 3)")


def test_ac1_only_an_active_ruleset_protects(tmp_path):
    """REQ-002 AC1: rule 7 (a disabled ruleset holding every rule adds nothing to an active one)."""
    proc, _, _ = run_case("disabled-holds-every-rule", tmp_path, "--json")
    report = checks_of(proc.stdout)
    failing = sorted(i for i, c in report.items() if c["status"] == "fail")
    assert failing == [
        "required-check-governance",
        "ruleset-force-push",
        "ruleset-linear-history",
        "ruleset-pull-request",
    ]
    assert report["ruleset-enforcement"]["status"] == "ok"
    assert report["ruleset-deletion"]["status"] == "ok"  # the active ruleset has it
    assert proc.returncode == 1


def test_ac1_no_active_ruleset_fails_every_element_check(tmp_path):
    """REQ-002 AC1: rule 7 (with no active candidate the element checks fail, not pass)."""
    proc, _, _ = run_case("weak-enforcement", tmp_path, "--json")
    report = checks_of(proc.stdout)
    failing = {i for i, c in report.items() if c["status"] == "fail"}
    assert failing == {"ruleset-enforcement", *RULESET_IDS} - {"ruleset-target"}


def test_ac1_a_bypass_actor_on_a_disabled_ruleset_is_not_a_bypass(tmp_path):
    """REQ-002 AC1: rule 7."""
    proc, _, _ = run_case("bypass-on-disabled-ruleset", tmp_path, "--json")
    report = checks_of(proc.stdout)
    assert report["ruleset-bypass"]["status"] == "ok"
    assert proc.returncode == 0, proc.stdout


@pytest.mark.parametrize(
    ("include", "exclude", "expected"),
    [
        (["~DEFAULT_BRANCH"], [], True),
        (["~ALL"], [], True),
        (["refs/heads/main"], [], True),
        (["refs/heads/dev"], [], False),
        ([], [], False),
        (["~DEFAULT_BRANCH"], ["~DEFAULT_BRANCH"], False),
        (["~ALL"], ["~DEFAULT_BRANCH"], False),
        (["~ALL"], ["refs/heads/main"], False),
        (["~ALL"], ["refs/heads/dev"], True),
    ],
)
def test_ac1_targets_default_branch(include, exclude, expected):
    """REQ-002 AC1: rule 5 (`~ALL` includes the default branch; an exclude removes it)."""
    ruleset = {"conditions": {"ref_name": {"include": include, "exclude": exclude}}}
    assert targets_default(ruleset, "main") is expected


# --- issues-disabled (SPEC-0006 amendment): Issues off, an issue-writing workflow installed ---


def test_ac1_issues_off_with_an_issue_writing_workflow_fails_and_names_the_setting(tmp_path):
    """REQ-002 AC1: the check reads has_issues from the repository read it already makes."""
    proc, log, _ = run_case("issues-disabled", tmp_path, "--json")
    check = checks_of(proc.stdout)["issues-disabled"]
    assert check["status"] == "fail" and check["severity"] == "error"
    assert "has_issues" in check["message"] and "drift-audit.yml" in check["message"]
    assert "enable Issues" in check["fix"] and "metrics.yml" in check["fix"]
    assert proc.returncode == 1  # an error-severity failure: the weekly outputs are lost
    assert not log.exists()


def test_ac1_issues_off_with_no_issue_writing_workflow_is_ok(tmp_path):
    """REQ-002 AC1: nothing writes an issue, so nothing fails; no read of the setting is needed."""
    proc, _, _ = run_case("issues-disabled-no-workflows", tmp_path, "--json")
    assert checks_of(proc.stdout)["issues-disabled"]["status"] == "ok"


def test_ac1_issues_off_names_every_installed_issue_writer(tmp_path):
    """REQ-002 AC1: the three workflows that need `issues: write` are the ones listed."""
    dirs = prepare("issues-disabled", tmp_path)
    workflows = dirs["root"] / ".github" / "workflows"
    for name in ("metrics.yml", "product-report.yml"):
        (workflows / name).write_text("name: x\n", encoding="utf-8")
    stub = tmp_path / "bin"
    stub_gh(stub)
    proc = doctor(
        "--api-dir", str(dirs["api"]), "--repo", "example-owner/example-repo",
        "--kit-root", str(dirs["kit"]), "--json", str(dirs["root"]),
        path=f"{stub}{os.pathsep}{os.environ['PATH']}",
    )  # fmt: skip
    message = checks_of(proc.stdout)["issues-disabled"]["message"]
    assert "(metrics.yml, drift-audit.yml, product-report.yml)" in message


def test_ac1_a_repository_read_without_has_issues_cannot_be_checked(tmp_path):
    """REQ-002 AC1: an unknown setting is cannot-check, never ok."""
    proc, _, _ = run_case("issues-unknown", tmp_path, "--json")
    check = checks_of(proc.stdout)["issues-disabled"]
    assert (check["status"], check["reason"]) == ("cannot-check", "bad-response")


def test_ac7_the_doctor_reports_the_mode_and_refuses_an_unknown_one_without_the_value(tmp_path):
    """REQ-032 AC7: SPEC-0025 rule 6 (`pr-mode`; the message names the setting, never the value)."""
    proc, _, _ = run_case("pr-mode-flow", tmp_path / "flow", "--json")
    report = checks_of(proc.stdout)
    assert report["pr-mode"]["status"] == "ok" and "flow" in report["pr-mode"]["message"]
    proc, _, _ = run_case("ok", tmp_path / "default", "--json")
    assert "strict" in checks_of(proc.stdout)["pr-mode"]["message"]
    proc, _, _ = run_case("pr-mode-invalid", tmp_path / "bad", "--json")
    bad = checks_of(proc.stdout)["pr-mode"]
    assert bad["status"] == "fail" and "pr_mode" in bad["message"]
    assert "sideways" not in proc.stdout


# --- brief-label (SPEC-0034 rule 9): the agk-brief label exists --------------------------------


def test_rule9_a_missing_agk_brief_label_is_a_warn_finding_by_a_get(tmp_path):
    """REQ-041 AC3: the label is read like the other settings; the finding names the label."""
    proc, log, _ = run_case("brief-label-missing", tmp_path, "--json")
    check = checks_of(proc.stdout)["brief-label"]
    assert check["status"] == "fail" and check["severity"] == "warn"
    assert "agk-brief" in check["message"] and "agk-brief" in check["fix"]
    assert proc.returncode == 4 and not log.exists()


def test_rule9_the_label_present_is_ok_and_read_with_get_only(tmp_path):
    """REQ-041 AC3: without --api-dir the read is `gh api --method GET`."""
    dirs = prepare("ok", tmp_path)
    stub = tmp_path / "bin"
    log = stub_gh(stub, f'cat "{dirs["api"]}/label-agk-brief.json"')
    proc = doctor(
        "--repo", "example-owner/example-repo", "--kit-root", str(dirs["kit"]), "--json",
        str(dirs["root"]), path=f"{stub}{os.pathsep}{os.environ['PATH']}",
    )  # fmt: skip
    assert checks_of(proc.stdout)["brief-label"]["status"] == "ok"
    calls = log.read_text(encoding="utf-8").splitlines()
    assert any(
        c == "api --method GET repos/example-owner/example-repo/labels/agk-brief" for c in calls
    )
    assert all("--method GET" in c for c in calls)


# --- the skills a playbook names (SPEC-0048 rule 12, brief #691) --------------------------------

PLAYBOOK_NAME_ONE, PLAYBOOK_NAME_TWO = "front-end-design", "a11y-review"


def skills_target(tmp_path: Path, monkeypatch, skills: str | None) -> dict[str, Path]:
    """The `ok` fixture declaring web-app, with an empty home so no real user skill is seen."""
    from test_check_playbooks import FULL  # the full fixture playbook

    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
    dirs = prepare("ok", tmp_path)
    with (dirs["root"] / "agk.toml").open("a", encoding="utf-8") as handle:
        handle.write('\n[delivery]\nwork_type = "web-app"\n')
    head, rest = FULL.split("\n", 1)
    text = f"{head}\nskills = {skills}\n{rest}" if skills is not None else FULL
    path = dirs["root"] / "config" / "playbooks" / "web-app.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return dirs


def skill_file(folder: Path, name: str) -> None:
    path = folder / name / "SKILL.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# an invented skill\n", encoding="utf-8")


def run_skills(dirs: dict[str, Path], tmp_path: Path, *extra: str, kit: bool = True):
    stub = tmp_path / "bin"
    stub_gh(stub)
    args = ["--api-dir", str(dirs["api"]), "--repo", "example-owner/example-repo", *extra]
    if kit:
        args += ["--kit-root", str(dirs["kit"])]
    return doctor(*args, str(dirs["root"]), path=f"{stub}{os.pathsep}{os.environ['PATH']}")


def skill_lines(stdout: str) -> list[str]:
    return [line for line in stdout.splitlines() if line.startswith("skill:")]


TWO_NAMES = f'["{PLAYBOOK_NAME_ONE}", "{PLAYBOOK_NAME_TWO}"]'


def test_ac6_one_present_and_one_absent_exit_0(tmp_path, monkeypatch):
    """REQ-055 AC6: SPEC-0048 rule 12's test (a fixture plugin folder; one line each; exit 0)."""
    dirs = skills_target(tmp_path, monkeypatch, TWO_NAMES)
    skill_file(dirs["kit"] / "skills", PLAYBOOK_NAME_ONE)
    proc = run_skills(dirs, tmp_path)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert skill_lines(proc.stdout) == [
        f"skill: {PLAYBOOK_NAME_ONE} present",
        f"skill: {PLAYBOOK_NAME_TWO} absent",
    ]


def test_ac6_every_absent_skill_blocks_nothing(tmp_path, monkeypatch):
    """REQ-055 AC6: SPEC-0048 rule 12 (an absent skill fails no check and changes no exit code)."""
    dirs = skills_target(tmp_path, monkeypatch, TWO_NAMES)
    proc = run_skills(dirs, tmp_path)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert skill_lines(proc.stdout) == [
        f"skill: {PLAYBOOK_NAME_ONE} absent",
        f"skill: {PLAYBOOK_NAME_TWO} absent",
    ]
    assert "FAIL" not in proc.stdout


@pytest.mark.parametrize("place", ["project", "user"])
def test_ac6_the_lookup_is_the_one_of_the_engines(tmp_path, monkeypatch, place):
    """REQ-055 AC6: SPEC-0048 rule 12 (the project's and the user's skills, as `[engines]`)."""
    dirs = skills_target(tmp_path, monkeypatch, f'["{PLAYBOOK_NAME_ONE}"]')
    base = dirs["root"] if place == "project" else tmp_path / "home"
    skill_file(base / ".claude" / "skills", PLAYBOOK_NAME_ONE)
    proc = run_skills(dirs, tmp_path)
    assert skill_lines(proc.stdout) == [f"skill: {PLAYBOOK_NAME_ONE} present"]


def test_ac6_without_a_kit_root_only_the_plugin_folder_is_unread(tmp_path, monkeypatch):
    """REQ-055 AC6: SPEC-0048 rule 12 (still present or absent by name; Q-691-1)."""
    dirs = skills_target(tmp_path, monkeypatch, TWO_NAMES)
    skill_file(dirs["root"] / ".claude" / "skills", PLAYBOOK_NAME_ONE)
    skill_file(dirs["kit"] / "skills", PLAYBOOK_NAME_TWO)
    proc = run_skills(dirs, tmp_path, kit=False)
    assert skill_lines(proc.stdout) == [
        f"skill: {PLAYBOOK_NAME_ONE} present",
        f"skill: {PLAYBOOK_NAME_TWO} absent",
    ]


def test_ac6_the_json_report_carries_the_same_lines(tmp_path, monkeypatch):
    """REQ-055 AC6: SPEC-0048 rule 12 (text and JSON agree, as for the work-type line)."""
    dirs = skills_target(tmp_path, monkeypatch, TWO_NAMES)
    skill_file(dirs["kit"] / "skills", PLAYBOOK_NAME_ONE)
    text = run_skills(dirs, tmp_path)
    data = json.loads(run_skills(dirs, tmp_path, "--json").stdout)
    assert data["skills"] == skill_lines(text.stdout)


def test_ac6_a_playbook_without_the_key_adds_nothing(tmp_path, monkeypatch):
    """REQ-055 AC6: SPEC-0048 rule 12 (no named skill, no line and no JSON key)."""
    dirs = skills_target(tmp_path, monkeypatch, None)
    proc = run_skills(dirs, tmp_path)
    assert skill_lines(proc.stdout) == []
    assert "skills" not in json.loads(run_skills(dirs, tmp_path, "--json").stdout)


def test_ac6_no_declaration_reads_no_playbook_skill(tmp_path, monkeypatch):
    """REQ-055 AC6: SPEC-0048 rule 12 (only the declared work type's playbook is read)."""
    dirs = skills_target(tmp_path, monkeypatch, TWO_NAMES)
    config = dirs["root"] / "agk.toml"
    config.write_text(
        config.read_text(encoding="utf-8").replace('\n[delivery]\nwork_type = "web-app"\n', ""),
        encoding="utf-8",
    )
    assert skill_lines(run_skills(dirs, tmp_path).stdout) == []


def test_ac6_a_refused_name_is_never_printed(tmp_path, monkeypatch):
    """REQ-055 AC6: principle 8 (`check_playbooks.py` refuses it; doctor never shows the value)."""
    dirs = skills_target(tmp_path, monkeypatch, f'["Zz-Upper", "{PLAYBOOK_NAME_ONE}"]')
    proc = run_skills(dirs, tmp_path)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "Zz-Upper" not in proc.stdout
    assert skill_lines(proc.stdout) == [f"skill: {PLAYBOOK_NAME_ONE} absent"]


def test_ac6_the_doctor_installs_no_skill(tmp_path, monkeypatch):
    """REQ-055 AC6: SPEC-0048 rules 12 and 17 (the report writes nothing, so installs nothing)."""
    dirs = skills_target(tmp_path, monkeypatch, TWO_NAMES)
    before = tree_hash(dirs["root"])
    run_skills(dirs, tmp_path)
    assert tree_hash(dirs["root"]) == before
    assert not (dirs["root"] / ".claude" / "skills").exists()
    assert not (tmp_path / "home" / ".claude" / "skills").exists()


# --- SPEC-0044 build (d), second part: rules 9 and 10 (brief #997) ----------------------------

HEAD = "0123456789abcdef0123456789abcdef01234567"


def suite_record(path: Path, seconds: float | None, head: str | None = HEAD) -> Path:
    runs = [] if seconds is None else [{"name": "full", "set": "regression", "seconds": seconds}]
    data: dict = {"schema": 1, "steps": [{"name": "tests", "outcome": "ok", "runs": runs}]}
    if head is not None:
        data["head"] = head
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def timeout_root(tmp_path: Path, limit: int = 1800) -> Path:
    root = tmp_path / "project"
    root.mkdir()
    (root / "agk.toml").write_text(f"proof_timeout = {limit}\n", encoding="utf-8")
    return root


def timeout_text(limit: int, took: int, about: int) -> str:
    return (
        f"tests: proof_timeout {limit} s; the recorded full suite took {took} s "
        f"(record {HEAD[:12]}); a value of about {about} s leaves headroom (setting: proof_timeout)"
    )


@pytest.mark.parametrize(("seconds", "took", "about"), [(1700.2, 1700, 2580), (100.0, 100, 180)])
def test_rule9_the_record_suggests_proof_timeout(tmp_path, seconds, took, about):
    """REQ-051: SPEC-0044 rule 9 (the line for any recorded full run, under or over the limit)."""
    import doctor as module

    root = timeout_root(tmp_path)
    path = suite_record(tmp_path / "record.json", seconds)
    assert module.timeout_lines(root, path) == [timeout_text(1800, took, about)]


@pytest.mark.parametrize("seconds", [1700, 3000])
def test_rule9_the_value_equals_the_prepush_warning(seconds):
    """REQ-051: SPEC-0044 rule 9 (one formula in effect: doctor's value is prepush's, ADR-0258)."""
    import doctor as module
    import prepush

    warning = prepush.full_suite_warning(seconds, 1)
    assert warning is not None
    assert f"a value of about {module.headroom(seconds)} s leaves headroom" in warning


def test_rule9_no_full_run_or_no_head_gives_no_line(tmp_path):
    """REQ-051: SPEC-0044 rule 9 (a record without a full run or without a head says nothing)."""
    import doctor as module

    root = timeout_root(tmp_path)
    assert module.timeout_lines(root, suite_record(tmp_path / "a.json", None)) == []
    assert module.timeout_lines(root, suite_record(tmp_path / "b.json", 1700, None)) == []


def test_rule9_an_unreadable_record_gives_only_no_record(tmp_path):
    """REQ-051: SPEC-0044 rules 7 and 9 (one NO_RECORD line, never a second line)."""
    import doctor as module

    root = timeout_root(tmp_path)
    (tmp_path / "bad.json").write_text("{", encoding="utf-8")
    for path in (tmp_path / "missing.json", tmp_path / "bad.json"):
        assert module.record_lines(root, path) == [module.NO_RECORD]


def test_rule9_the_record_changes_no_exit_code_and_writes_nothing(tmp_path):
    """REQ-051: SPEC-0044 rule 9 (an information line; agk.toml is never written)."""
    path = suite_record(tmp_path / "record.json", 1700)
    without, _, _ = run_case("ok", tmp_path / "a")
    proc, _, dirs = run_case("ok", tmp_path / "b", "--record", str(path))
    before = (dirs["root"] / "agk.toml").read_bytes()
    assert proc.returncode == without.returncode, proc.stdout + proc.stderr
    lines = proc.stdout.splitlines()
    timeout = [line for line in lines if line.startswith("tests: proof_timeout ")]
    assert len(timeout) == 1 and "about 2580 s" in timeout[0]
    assert lines.index(timeout[0]) < len(lines) - 1 and lines[-1].startswith("summary: ")
    assert (dirs["root"] / "agk.toml").read_bytes() == before


def frontend_root(tmp_path: Path, files: list[str]) -> Path:
    root = tmp_path / "project"
    root.mkdir()
    (root / "agk.toml").write_text(
        'test_dirs = ["tests"]\ntest_patterns = ["test_*.py"]\n', encoding="utf-8"
    )
    for rel in files:
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text("// example.com\n", encoding="utf-8")
    return root


FRONTEND_LINE = (
    "tests: test_dirs and test_patterns match no test file; 1 files match the front-end test "
    "patterns (setting: test_dirs)"
)


@pytest.mark.parametrize(
    ("files", "lines"),
    [
        (["src/app/__tests__/cart.test.tsx"], [FRONTEND_LINE]),
        (["src/app/__tests__/cart.test.tsx", "tests/test_a.py"], []),
        (["node_modules/pkg/cart.test.tsx"], []),
        ([], []),
    ],
)
def test_rule10_unfound_front_end_tests_are_named(tmp_path, files, lines):
    """REQ-051: SPEC-0044 rule 10 (stamped folders find nothing while front-end tests exist)."""
    import doctor as module

    assert module.frontend_lines(frontend_root(tmp_path, files)) == lines


def test_rule10_both_walks_skip_the_same_folders(tmp_path, monkeypatch):
    """REQ-051: SPEC-0044 rule 10 (brief #997 answer 3): the front-end walk of `doctor.py` and
    `adopt.detect_tests` skip the same folders through one function, never a copy; since brief
    #1214 (ADR-0514) that function is `tree_walk.walked_dirs`, since a project has no `adopt.py`."""
    import adopt
    import doctor as module
    import tree_walk

    kept = "src/app/__tests__/cart.test.tsx"
    skipped = [
        ".hidden/cart.test.tsx",
        "node_modules/pkg/cart.test.tsx",
        "scripts/agk/cart.test.tsx",
        "tests/kit/cart.test.tsx",
    ]
    root = frontend_root(tmp_path, [kept, *skipped])
    assert adopt.detect_tests(root)[0] == ["src/app/__tests__"]
    assert module.frontend_count(root) == 1
    assert not hasattr(module, "kept_dirs")
    assert adopt.walked_dirs is tree_walk.walked_dirs is module.walked_dirs
    assert adopt.FRONTEND_PATTERNS is tree_walk.FRONTEND_PATTERNS is module.FRONTEND_PATTERNS
    for owner in (adopt, module):
        monkeypatch.setattr(owner, "walked_dirs", lambda _rel_here, dirnames: list(dirnames))
    assert adopt.detect_tests(root)[0] == [
        ".hidden",
        "node_modules/pkg",
        "scripts/agk",
        "src/app/__tests__",
        "tests/kit",
    ]
    assert module.frontend_count(root) == 1 + len(skipped)


# --- brief #1064: the imported design versions (SPEC-0037 rule 15, amendment 161 item 6) ------

REPO_ROOT = Path(__file__).resolve().parents[2]
IMPORT_PAGES = {
    "index.html": '<a href="plans.html">Plans</a><img src="logo.png" alt="">'
    '<a href="https://example.com/help">Help</a>',
    "plans.html": "<h1>Plans</h1>",
    "logo.png": "not really a png",
    "style.css": "body { color: #123456 }",
}


def imported_root(tmp_path: Path, versions: int = 1, mapped: bool = True) -> Path:
    """A project with `versions` imported versions of invented pages, each mapped `out:`."""
    import design_import

    root = tmp_path / "project"
    root.mkdir(parents=True, exist_ok=True)
    source = tmp_path / "customer"
    source.mkdir(parents=True, exist_ok=True)
    for name, text in IMPORT_PAGES.items():
        (source / name).write_text(text, encoding="utf-8")
    for _ in range(versions):
        version = design_import.import_folder(root, source)
        if mapped:
            rows = "".join(f"- `{p}` -> out: an invented reason\n" for p in IMPORT_PAGES if
                           p.endswith(".html"))  # fmt: skip
            (root / design_import.IMPORTED / version / "map.md").write_text(rows, encoding="utf-8")
    return root


def test_ac6_no_imported_version_prints_no_design_line(tmp_path):
    """REQ-044: amendment 161 item 6 (a project with no imported version reads as before)."""
    import doctor as module

    assert module.design_import_lines(tmp_path) == []


def test_ac6_each_imported_version_has_one_line_with_its_manifest_and_map_state(tmp_path):
    """REQ-044: amendment 161 item 6 (doctor reports each imported version's manifest and map)."""
    import doctor as module

    root = imported_root(tmp_path, versions=2)
    assert module.design_import_lines(root) == [
        "design import: i1 manifest matches the files; map complete (2 pages)",
        "design import: i2 manifest matches the files; map complete (2 pages)",
    ]


def test_ac6_a_changed_file_and_a_missing_map_are_reported_never_by_name(tmp_path):
    """REQ-044: amendment 161 item 6 (information: the state, never a file or a value)."""
    import doctor as module

    root = imported_root(tmp_path, versions=2)
    i1 = root / "docs" / "design" / "imported" / "i1"
    (i1 / "files" / "plans.html").write_text("<h1>Plans!</h1>", encoding="utf-8")
    (root / "docs" / "design" / "imported" / "i2" / "map.md").unlink()
    lines = module.design_import_lines(root)
    assert lines == [
        "design import: i1 manifest 2 problems; map complete (2 pages);"
        " check_design.py names each problem",
        "design import: i2 manifest matches the files; map absent (2 pages)",
    ]
    assert not any("plans" in line or "index" in line for line in lines)


def test_ac6_a_map_with_a_missing_row_and_an_unreadable_manifest(tmp_path):
    """REQ-044: amendment 161 item 6 (a map problem counted; an unreadable manifest is said)."""
    import doctor as module

    root = imported_root(tmp_path, versions=2)
    imported = root / "docs" / "design" / "imported"
    (imported / "i1" / "map.md").write_text("- `index.html` -> out: a reason\n", encoding="utf-8")
    (imported / "i2" / "manifest.json").write_text("{", encoding="utf-8")
    assert module.design_import_lines(root) == [
        "design import: i1 manifest matches the files; map 1 problem (2 pages);"
        " check_design.py names each problem",
        "design import: i2 manifest cannot be read; map not checked;"
        " check_design.py names each problem",
    ]


def test_ac6_the_design_lines_change_no_check_and_no_exit_code(tmp_path):
    """REQ-044: amendment 161 item 6 (information, never a failure: the `ok` case stays 44 ok)."""
    dirs = prepare("ok", tmp_path)
    imported_root(tmp_path / "src", versions=1)
    shutil.copytree(tmp_path / "src" / "project" / "docs", dirs["root"] / "docs",
                    dirs_exist_ok=True)  # fmt: skip
    (dirs["root"] / "docs" / "design" / "imported" / "i1" / "map.md").unlink()
    stub = tmp_path / "bin"
    stub_gh(stub)
    path = f"{stub}{os.pathsep}{os.environ['PATH']}"
    args = ["--api-dir", str(dirs["api"]), "--repo", "example-owner/example-repo", "--kit-root",
            str(dirs["kit"])]  # fmt: skip
    proc = doctor(*args, str(dirs["root"]), path=path)
    assert proc.returncode == 0, proc.stdout
    lines = proc.stdout.splitlines()
    assert "design import: i1 manifest matches the files; map absent (2 pages)" in lines
    assert lines[-1] == "summary: 63 ok, 0 fail, 0 cannot-check"
    data = json.loads(doctor(*args, "--json", str(dirs["root"]), path=path).stdout)
    assert data["design_import"] == [
        "design import: i1 manifest matches the files; map absent (2 pages)"
    ]
    assert list(checks_of(json.dumps(data))) == IDS


@pytest.mark.parametrize(
    "rel", ["docs/guides/product-owner.md", "docs/guides/getting-started.md",
            "skills/design/SKILL.md"],
)  # fmt: skip
def test_ac6_the_guides_and_the_skill_say_when_to_import_and_when_to_draw(rel):
    """REQ-044: amendment 161 items 6 and 7 (when to import, when to draw, the person's call)."""
    text = " ".join((REPO_ROOT / rel).read_text(encoding="utf-8").split())
    assert "/agk:design import" in text
    assert "the customer's prototype is the design" in text
    assert "no prototype yet" in text and "/agk:design prototype" in text
    assert "before the import" in text


# --- Brief #1835 (ADR-0764): the one whole-history secret scan's record ----------------------


def _adopted(root: Path, mode: str | None = "adopt") -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "agk.toml").write_text(f'mode = "{mode}"\n' if mode else "", encoding="utf-8")
    return root


def _record(root: Path, **data) -> None:
    path = root / "config" / "agk-baseline" / "history-scan.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def test_req063_doctor_reports_the_history_scan_record_in_each_state(tmp_path):
    """REQ-063: brief #1835 answer 5: the five lines; the record is read, gitleaks never run."""
    import doctor  # noqa: PLC0415

    root = _adopted(tmp_path / "svc")
    assert doctor.history_scan_lines(root) == [
        "warn history-scan: the whole history was never scanned for secrets; run "
        "history_scan.py run --write (path class: config/agk-baseline/)"
    ]
    base = {"scanned": "2026-11-23", "commits": 7, "reason": "", "findings": []}
    _record(root, **base, outcome="clean")
    assert doctor.history_scan_lines(root) == [
        "ok history-scan: scanned 2026-11-23, 7 commits, no finding"
    ]
    _record(root, **{**base, "reason": "not finished within 600 s"}, outcome="incomplete")
    assert doctor.history_scan_lines(root) == [
        "warn history-scan: incomplete (not finished within 600 s); run it again"
    ]
    found = [{"rule": "aws-access-token", "class": "config/", "count": 1}]
    _record(root, **{**base, "findings": found}, outcome="findings")
    assert doctor.history_scan_lines(root) == [
        "warn history-scan: 1 findings in history (aws-access-token; path classes config/); "
        "follow docs/runbooks/leaked-secret.md, revoke each at its provider; a revoked value "
        "in history is harmless"
    ]
    (root / "config" / "agk-baseline" / "history-scan.json").write_text("[", encoding="utf-8")
    assert doctor.history_scan_lines(root) == [
        "warn history-scan: the record cannot be read (path class: config/agk-baseline/)"
    ]


@pytest.mark.parametrize("mode", ["init", None])
def test_req063_doctor_prints_no_history_line_outside_an_adopted_project(tmp_path, mode):
    """REQ-063: brief #1835 answer 7: `mode` `init` or absent prints none."""
    import doctor  # noqa: PLC0415

    assert doctor.history_scan_lines(_adopted(tmp_path / "svc", mode)) == []


def test_req063_doctor_json_names_the_history_line_and_the_exit_code_is_unchanged():
    """REQ-063: brief #1835 answer 5: `history_scan` in `--json`; a warn line is no exit code."""
    import doctor  # noqa: PLC0415

    line = "warn history-scan: incomplete (x); run it again"
    data = json.loads(doctor.render_json([], "0", skills=["ok standards: x", line]))
    assert data["history_scan"] == [line] and line in data["skills"]
    assert "history_scan" not in json.loads(doctor.render_json([], "0", skills=["ok x: y"]))


LOCAL_NA = " (not applicable: execution is local; see local-mode-switch)"


def test_req039_a_switched_local_project_shows_no_hosted_failure(tmp_path):
    """REQ-039: brief #2214 answers 1, 2 and 6 (workflows off, no required check, record open)."""
    proc, _, _ = run_case("local-switched", tmp_path, "--json")
    report = checks_of(proc.stdout)
    for check in ("required-check-governance", "drift-workflow-state"):
        assert report[check]["status"] == "ok"
        assert report[check]["message"].endswith(LOCAL_NA)
    assert report["local-mode-switch"]["status"] == "ok"
    assert not [i for i, c in report.items() if c["status"] == "fail"]


@pytest.mark.parametrize("execution", ["hosted", "hybrid", "pool", None])
def test_req039_every_other_execution_keeps_the_hosted_reading(tmp_path, execution):
    """REQ-039: brief #2214 answers 3, 4 and 6 (the same repository fails both hosted checks)."""
    dirs = prepare("local-switched", tmp_path)
    toml = (FIXTURES / "ok" / "tree" / "agk.toml").read_text(encoding="utf-8")
    if execution:
        toml += f'execution = "{execution}"\n'
    (dirs["root"] / "agk.toml").write_text(toml, encoding="utf-8")
    proc = doctor(
        "--api-dir",
        str(dirs["api"]),
        "--repo",
        "example-owner/example-repo",
        "--kit-root",
        str(dirs["kit"]),
        "--json",
        str(dirs["root"]),
    )
    report = checks_of(proc.stdout)
    assert report["required-check-governance"]["status"] == "fail"
    assert report["drift-workflow-state"]["status"] == "fail"
    assert proc.returncode == 1


def test_req039_a_local_ruleset_still_requiring_governance_is_judged_once(tmp_path):
    """REQ-039: brief #2214 answer 4 (`local-mode-switch` warns; the hosted one: not applicable)."""
    dirs = prepare("local-switched", tmp_path)
    shutil.copy(FIXTURES / "ok" / "api" / "ruleset-1.json", dirs["api"] / "ruleset-1.json")
    proc = doctor(
        "--api-dir",
        str(dirs["api"]),
        "--repo",
        "example-owner/example-repo",
        "--kit-root",
        str(dirs["kit"]),
        "--json",
        str(dirs["root"]),
    )
    report = checks_of(proc.stdout)
    assert report["required-check-governance"]["message"].endswith(LOCAL_NA)
    assert report["local-mode-switch"]["status"] == "fail"
    assert "still requires 1 check" in report["local-mode-switch"]["message"]


# Doctor functions that read the ruleset or the workflows and judge the hosted setup alike in
# every mode (brief #2214 answer 5); a new one either reads `execution` or is named here.
MODE_NEUTRAL_READERS: frozenset[str] = frozenset()


def _reads_hosted_setup(node) -> bool:
    import ast  # noqa: PLC0415

    for sub in ast.walk(node):
        text = None
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            text = sub.value
        elif (
            isinstance(sub, ast.JoinedStr)
            and sub.values
            and isinstance(sub.values[0], ast.Constant)
        ):
            text = str(sub.values[0].value)
        if text and text.startswith(("/rulesets", "/actions/workflows")):
            return True
    return False


def test_req039_every_check_reading_the_ruleset_or_workflows_reads_the_mode():
    """REQ-039: brief #2214 answer 5 (no new hosted-only check fails a local project unseen)."""
    import ast  # noqa: PLC0415

    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    readers = {
        f.name: ast.get_source_segment(SCRIPT.read_text(encoding="utf-8"), f) or ""
        for f in ast.walk(tree)
        if isinstance(f, ast.FunctionDef) and _reads_hosted_setup(f)
    }
    assert {"ruleset_results", "workflow_state_result", "local_switch_result"} <= set(readers)
    blind = [
        n
        for n, src in readers.items()
        if '"execution"' not in src and n not in MODE_NEUTRAL_READERS
    ]
    assert not blind, f"reads the ruleset or the workflows without the mode: {blind}"


# --- brief #2413 answer 6: no supervisor under events or off (REQ-039 AC5) ---------------------

NO_SUPERVISOR = "nothing raises the red-branch issue or closes a brief after a person's merge"


def _actions_row(tmp_path: Path, text: str):
    import tomllib  # noqa: PLC0415

    import doctor as doctor_module  # noqa: PLC0415

    root = tmp_path / "root"
    root.mkdir(parents=True, exist_ok=True)
    (root / "agk.toml").write_text(text, encoding="utf-8")
    api = tmp_path / "api"
    api.mkdir(parents=True, exist_ok=True)
    value = tomllib.loads(text).get("actions", "full")
    kept = {"events": ("agk-route.yml", "merger.yml"), "off": ()}.get(value)
    flows = [
        {"name": n, "path": f".github/workflows/{n}", "state": "active"}
        for n in ("agk-route.yml", "merger.yml", "governance.yml", "proof.yml")
    ]
    if kept is not None:
        for w in flows:
            w["state"] = "active" if w["name"] in kept else "disabled_manually"
    data = {
        "repo": {"default_branch": "main", "permissions": {"admin": True}},
        "variable-agk-actions": {"name": "AGK_ACTIONS", "value": value},
        "organization-variables": {"total_count": 0, "variables": []},
        "workflows": {"workflows": flows},
        "actions-permissions": {"enabled": True},
        "rulesets": [],
    }
    for name, answer in data.items():
        (api / f"{name}.json").write_text(json.dumps(answer), encoding="utf-8")
    reads = doctor_module.Reads("example-owner/example-repo", api)
    return doctor_module.actions_setting_result(root, reads, tomllib.loads(text))


@pytest.mark.parametrize("value", ["events", "off"])
@pytest.mark.parametrize("table", ["", '[autopilot]\nmode = "off"\n'])
def test_req039_events_or_off_without_a_supervisor_warns(tmp_path, value, table):
    """REQ-039 AC5: brief #2413 answer 6 (names the settings and the person's command)."""
    res = _actions_row(tmp_path, f'execution = "local"\nactions = "{value}"\n{table}')
    assert res.status == "fail"
    assert NO_SUPERVISOR in res.message
    assert "failures.py run --on default" in res.message
    assert "setting: actions, autopilot" in res.message


@pytest.mark.parametrize("mode", ["assist", "on"])
def test_req039_events_with_a_supervisor_says_nothing_of_it(tmp_path, mode):
    """REQ-039 AC5: brief #2413 answer 6 (the pass runs: no warning)."""
    res = _actions_row(
        tmp_path, f'execution = "local"\nactions = "events"\n[autopilot]\nmode = "{mode}"\n'
    )
    assert NO_SUPERVISOR not in res.message


def test_req039_full_without_a_supervisor_says_nothing_of_it(tmp_path):
    """REQ-039 AC5: brief #2413 answer 6 (the router does it under full)."""
    res = _actions_row(tmp_path, 'execution = "local"\nactions = "full"\n')
    assert NO_SUPERVISOR not in res.message
