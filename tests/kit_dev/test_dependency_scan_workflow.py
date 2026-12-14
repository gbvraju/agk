"""The kit's dependency scan workflow (SPEC-0054 build (d), rules 6 to 9; brief #2434, ADR-1008).

`.github/workflows/dependency-scan.yml` makes the kit's bill of materials at the pushed commit,
scans it with OSV-Scanner pinned by version and SHA-256, and keeps the one `agk-supply-chain`
issue. Its form is pinned here, and its two `run:` steps are run with stand-ins: a `curl` that
writes an invented binary, a scanner that writes an invented result and a `gh` that records its
calls. No test opens a socket.
"""

from __future__ import annotations

import hashlib
import os
import re
import stat
import subprocess  # nosec B404 - fixed argument lists only
import sys
import tomllib
from pathlib import Path

import pytest
from conftest import KIT_ROOT

WORKFLOWS = KIT_ROOT / ".github" / "workflows"
# A builder proposes a workflow (ADR-0505); the owner's `/agk:workflow-apply` moves it into place
# before the merge, so the form is read from the proposal while it exists, from the workflow after.
PROPOSAL = KIT_ROOT / ".agk" / "workflow-proposals" / "dependency-scan.yml"
WORKFLOW = PROPOSAL if PROPOSAL.is_file() else WORKFLOWS / "dependency-scan.yml"
TITLE = "Known weaknesses in pinned components"
UNREADABLE = "unknown: the scan result cannot be read"
ADVISORY = "GHSA-zzzz-2434-zzzz"  # invented


def text() -> str:
    return WORKFLOW.read_text(encoding="utf-8")


def step(name: str) -> str:
    return text().split(f"      - name: {name}\n", 1)[1].split("\n      - ", 1)[0]


def script(name: str) -> str:
    body = step(name).split("run: |\n", 1)[1]
    return "\n".join(line[10:] for line in body.splitlines())


def pins() -> dict[str, str]:
    return dict(re.findall(r"(?m)^ +(OSV_SCANNER_(?:VERSION|SHA256)): ([^\s#]+)", text()))


def executable(path: Path, body: str) -> Path:
    path.write_text(body, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def run(name: str, tmp_path: Path, **env: str) -> subprocess.CompletedProcess:
    full = {**os.environ, "RUNNER_TEMP": str(tmp_path / "runner"), **pins(), **env}
    full["PATH"] = f"{tmp_path / 'bin'}{os.pathsep}{full['PATH']}"
    return subprocess.run(  # nosec B603 B607 - fixed argument list
        ["bash", "-e", "-o", "pipefail", "-c", script(name)],
        cwd=KIT_ROOT,
        env=full,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture
def stage(tmp_path: Path) -> Path:
    (tmp_path / "bin").mkdir()
    (tmp_path / "runner").mkdir()
    return tmp_path


# --- the form (rule 6) ------------------------------------------------------------------------


def test_the_workflow_runs_on_a_push_to_main_weekly_and_by_hand():
    """REQ-061 AC5: on each push to the default branch and once a week, never on a pull request."""
    head = text().split("\npermissions:", 1)[0]
    assert re.search(r"(?m)^  push:\n    branches: \[main\]$", head)
    assert re.search(r"(?m)^  schedule:\n    - cron: \"[0-9 *]+\"$", head)
    assert "  workflow_dispatch:" in head
    assert "pull_request" not in head and "merge_group" not in head
    # The job `if:` may carry the AGK_ACTIONS gate first (brief #2411, ADR-0994); the default-branch
    # condition stays word for word.
    condition = r"github\.ref_name == github\.event\.repository\.default_branch"
    assert re.search(rf"(?m)^    if: \$\{{\{{ (.+ && \()?{condition}\)? \}}\}}$", text())


def test_the_workflow_reads_contents_and_writes_issues_only():
    """REQ-061 AC5: the least permission that keeps the one issue."""
    granted = text().split("\npermissions:\n", 1)[1].split("\n\n", 1)[0]
    assert sorted(line.strip() for line in granted.splitlines()) == [
        "contents: read",
        "issues: write",
    ]
    assert text().count("permissions:") == 1
    assert (
        "concurrency:\n  group: dependency-scan-${{ github.ref }}\n  cancel-in-progress: true"
        in text()
    )


def test_every_action_is_pinned_by_a_full_sha():
    """REQ-061 AC5: SPEC-0054 rule 1."""
    uses = re.findall(r"uses: (\S+)", text())
    assert uses and all(re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", u) for u in uses)


def test_the_scanner_is_pinned_once_by_version_and_digest():
    """REQ-061 AC5: one OSV_SCANNER_VERSION and one OSV_SCANNER_SHA256, a scanner of the bill."""
    assert len(re.findall(r"(?m)^ +OSV_SCANNER_VERSION:", text())) == 1
    assert len(re.findall(r"(?m)^ +OSV_SCANNER_SHA256:", text())) == 1
    assert re.fullmatch(r"\d+\.\d+\.\d+", pins()["OSV_SCANNER_VERSION"])
    assert re.fullmatch(r"[0-9a-f]{64}", pins()["OSV_SCANNER_SHA256"])
    sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))
    from sbom import scanner_components  # noqa: PLC0415 - the kit's own reader of the pin

    names = {(c["name"], c["version"]) for c in scanner_components(text())}
    assert ("osv-scanner", pins()["OSV_SCANNER_VERSION"]) in names


def test_the_digest_is_checked_before_the_binary_runs():
    """REQ-061 AC5: ADR-0171's form: a strict digest check, then the first run of the binary."""
    body = script("Fetch the dependency scanner")
    check = body.index("sha256sum --check --strict\n")
    assert check < body.index("chmod +x")
    assert check < body.index('"$bin" --version')
    cache = step("Restore the dependency scanner")
    assert "key: osv-scanner-${{ env.OSV_SCANNER_VERSION }}-${{ env.OSV_SCANNER_SHA256 }}" in cache


def test_the_scan_makes_the_bill_and_prints_only_the_findings_body():
    """REQ-061 AC5: sbom.py make at the pushed commit, then the scanner, then sbom.py findings."""
    body = script("Scan and keep the one issue")
    make = body.index('python3 scripts/agk/sbom.py make --ref "$GITHUB_SHA" --out "$bom"')
    scan = body.index('"$RUNNER_TEMP/osv-scanner" scan source')
    found = body.index('python3 scripts/agk/sbom.py findings "$result" --bom "$bom"')
    assert make < scan < found
    assert "--label agk-supply-chain --state open" in body and f'title="{TITLE}"' in body


def test_the_scan_is_never_required_and_never_in_governance():
    """REQ-061 AC6: rule 6: never the required `governance` job, never a required check."""
    for name in ("governance.yml", "proof.yml"):
        flow = (WORKFLOWS / name).read_text(encoding="utf-8")
        assert "osv" not in flow.lower(), name
    config = tomllib.loads((KIT_ROOT / "agk.toml").read_text(encoding="utf-8"))
    assert "dependency-scan" not in config["required_checks"]
    assert "dependency-scan" not in (KIT_ROOT / "kit" / "templates" / "ruleset.json").read_text(
        "utf-8"
    )


def test_nothing_uploads_or_commits_the_bill_or_the_result():
    """REQ-061 AC6: rule 9: the issue body is the one thing posted."""
    for word in (
        "upload-artifact",
        "git push",
        "git commit",
        "gh issue comment",
        "gh pr",
        "gh api",
    ):
        assert word not in text(), word


def test_the_workflow_is_the_kit_repositorys_own():
    """REQ-061 AC6: kit-only: not installed by the manifest."""
    from test_kit_manifest import REPO_ONLY  # noqa: PLC0415

    assert ".github/workflows/dependency-scan.yml" in REPO_ONLY
    installed = (KIT_ROOT / "kit" / "manifest.json").read_text(encoding="utf-8")
    assert "dependency-scan.yml" not in installed


# --- the fetch, run with stand-ins ------------------------------------------------------------


def fake_curl(stage: Path, payload: bytes) -> None:
    (stage / "payload").write_bytes(payload)
    executable(
        stage / "bin" / "curl",
        f"""#!/bin/sh
while [ $# -gt 0 ]; do [ "$1" = -o ] && out="$2"; shift; done
cp "{stage / "payload"}" "$out"
printf 200
""",
    )


def test_a_matching_digest_runs_the_scanner(stage: Path):
    """REQ-061 AC5: the downloaded binary runs once its digest matches."""
    payload = f"#!/bin/sh\necho ran > {stage / 'mark'}\n".encode()
    fake_curl(stage, payload)
    proc = run(
        "Fetch the dependency scanner",
        stage,
        OSV_SCANNER_SHA256=hashlib.sha256(payload).hexdigest(),
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert (stage / "mark").is_file()
    assert (stage / "runner" / "osv-scanner-cache" / "osv-scanner_linux_amd64").is_file()


def test_a_digest_mismatch_fails_before_the_scanner_runs(stage: Path):
    """REQ-061 AC5: a binary of another digest never runs and is never cached."""
    fake_curl(stage, f"#!/bin/sh\necho ran > {stage / 'mark'}\n".encode())
    proc = run("Fetch the dependency scanner", stage, OSV_SCANNER_SHA256="0" * 64)
    assert proc.returncode != 0
    assert not (stage / "mark").exists()
    assert not (stage / "runner" / "osv-scanner-cache" / "osv-scanner_linux_amd64").exists()


def test_a_failed_download_fails_with_one_plain_line(stage: Path):
    """REQ-061 AC5: no binary, no scan, a red run."""
    executable(stage / "bin" / "curl", "#!/bin/sh\nprintf 404\n")
    proc = run("Fetch the dependency scanner", stage)
    assert proc.returncode == 1
    assert "could not download the dependency scanner from GitHub (HTTP 404)" in proc.stdout


# --- the scan and the one issue, run with stand-ins ----------------------------------------------

SCANNER = (
    """#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
bom, out = args[args.index("-L") + 1], args[args.index("--output-file") + 1]
mode = os.environ["STUB_MODE"]
if mode == "unreadable":
    open(out, "w").write("not a result")
    sys.exit(0)
if mode == "broken":
    sys.exit(127)
pinned = [c for c in json.load(open(bom))["components"] if c.get("version")]
packages = [
    {"package": {"name": c["name"], "version": c["version"]}, "vulnerabilities": []} for c in pinned
]
if mode == "findings":
    found = {"id": "ADVISORY", "database_specific": {"severity": "HIGH"}}
    packages[0]["vulnerabilities"] = [found]
json.dump({"results": [{"packages": packages}]}, open(out, "w"))
sys.exit(1 if mode == "findings" else 0)
"""
).replace("ADVISORY", ADVISORY)

GH = """#!/bin/sh
echo "$@" >> "{log}"
case "$1 $2" in
  "issue list") printf '%s' "$STUB_OPEN" ;;
  "issue edit"|"issue create")
    while [ $# -gt 0 ]; do [ "$1" = --body-file ] && cp "$2" "{body}"; shift; done ;;
esac
"""


def scan(
    stage: Path, mode: str, open_issue: str = ""
) -> tuple[subprocess.CompletedProcess, list[str], str]:
    executable(stage / "runner" / "osv-scanner", SCANNER)
    log, body = stage / "gh.log", stage / "posted.md"
    log.unlink(missing_ok=True)
    body.unlink(missing_ok=True)
    executable(stage / "bin" / "gh", GH.format(log=log, body=body))
    proc = run(
        "Scan and keep the one issue",
        stage,
        GITHUB_SHA="HEAD",
        STUB_MODE=mode,
        STUB_OPEN=open_issue,
    )
    calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    posted = body.read_text(encoding="utf-8") if body.exists() else ""
    return proc, calls, posted


def test_findings_create_the_one_issue_when_none_is_open(stage: Path):
    """REQ-061 AC6: rule 8: the label is made if missing and the issue opened with rule 7's body."""
    proc, calls, posted = scan(stage, "findings")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert any(c.startswith("label create agk-supply-chain") for c in calls)
    assert any(
        c.startswith(f"issue create --title {TITLE} --label agk-supply-chain") for c in calls
    )
    assert posted.splitlines()[0] == "critical 0, high 1, medium 0, low 0, unknown 0"
    assert ADVISORY in posted


def test_findings_edit_the_open_issue(stage: Path):
    """REQ-061 AC6: rule 8: the open issue's body is edited in place; nothing new is opened."""
    proc, calls, posted = scan(stage, "findings", open_issue="7")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert any(c.startswith("issue edit 7 --body-file") for c in calls)
    assert not any(c.startswith("issue create") for c in calls) and ADVISORY in posted


def test_no_finding_says_so_on_an_open_issue_and_opens_none(stage: Path):
    """REQ-061 AC6: rule 8: `no known weakness at <short SHA>`, with rule 7's unknowns kept."""
    proc, calls, posted = scan(stage, "clean", open_issue="7")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    short = subprocess.run(  # nosec B603 B607 - fixed argument list
        ["git", "rev-parse", "--short", "HEAD"],
        cwd=KIT_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert posted.splitlines()[0] == f"no known weakness at {short}"
    assert "critical 0, high 0, medium 0, low 0, unknown 0" in posted
    proc, calls, posted = scan(stage, "clean")
    assert proc.returncode == 0 and not any(
        c.startswith(("issue create", "issue edit")) for c in calls
    )


def test_an_unreadable_result_fails_red_and_is_never_clean(stage: Path):
    """REQ-061 AC7: rule 7: the open issue's body becomes the one line, and the run fails."""
    proc, calls, posted = scan(stage, "unreadable", open_issue="7")
    assert proc.returncode == 1
    assert posted.strip() == UNREADABLE
    assert not any(c.startswith("issue create") for c in calls)


def test_a_failed_scanner_leaves_the_issue_unchanged(stage: Path):
    """REQ-061 AC7: the database cannot be reached: red, and no clean report is posted."""
    proc, calls, posted = scan(stage, "broken", open_issue="7")
    assert proc.returncode == 1
    assert "the scanner failed (exit 127)" in proc.stdout
    assert not any(c.startswith(("issue edit", "issue create")) for c in calls) and posted == ""
