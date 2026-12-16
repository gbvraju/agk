"""The weekly drift audit gets the record comments its release exemption needs (brief #2450).

SPEC-0004 rule 6 as amendment 324 changes it: `drift_audit.py --print-record-ids` names the Final
record comments that `check_release.valid_release` reads at the parent of each release commit of
the window, and the workflow reads each one with a GET and passes them as `--comments`. Rule 21
as amended lets the one step that reads them use `gh api --method GET` of `issues/comments/<id>`.
The workflow change is a proposal (ADR-0505) until the owner applies it, so the shape is read from
the proposal while it exists and from the workflow after. Invented data only; no network, no model.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest
from common import MERGED_BY  # the record's trailer, as the merger writes it

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts" / "agk"
PROPOSAL = ROOT / ".agk" / "workflow-proposals" / "drift-audit.yml"
WORKFLOW = PROPOSAL if PROPOSAL.is_file() else ROOT / ".github" / "workflows" / "drift-audit.yml"
TODAY = "2026-10-15"
ADR = "docs/adr/0001-x.md"
COMMENT_ID = 4242
RECORD = f"Example (#7)\n\nADR-0001 Accepted (Final {COMMENT_ID})\n{MERGED_BY}\n"
PROTECTED = "config/\nagk.toml\nkit/\n.claude-plugin/\nscripts/agk/\n"
RELEASE_CLASSES = [".claude-plugin/", "agk.toml", "kit/"]
FINDING = re.compile(r"^- D1 (\S+) \| [^|]+ \| protected class `([^`]+)`")
CHANGELOG_OLD = (
    "# Changelog\n\n## Unreleased\n\n- #5 the first change\n\n## 1.0.0 (2026-01-01)\n\n- #1 x\n"
)
CHANGELOG_NEW = (
    "# Changelog\n\n## Unreleased\n\n## 1.1.0 (2026-10-13)\n\n- #5 the first change\n\n"
    "## 1.0.0 (2026-01-01)\n\n- #1 x\n"
)


def put(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def env() -> dict[str, str]:
    drop = ("AGK_BASE", "GITHUB_BASE_REF", "CI", "AGK_RECORD_COMMENTS")
    return {k: v for k, v in os.environ.items() if k not in drop}


def git(root: Path, *args: str, day: str | None = None) -> str:
    extra = {
        "GIT_AUTHOR_DATE": f"{day}T12:00:00+0000",
        "GIT_COMMITTER_DATE": f"{day}T12:00:00+0000",
    }
    proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
        env={**env(), **(extra if day else {})},
    )
    return proc.stdout


def commit(root: Path, message: str, day: str) -> str:
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", message, day=day)
    return git(root, "rev-parse", "HEAD").strip()


def versions(root: Path, version: str) -> None:
    put(root, "agk.toml", f'version = "{version}"\npr_mode = "flow"\n')
    put(root, "kit/manifest.json", json.dumps({"kit_version": version}))
    put(root, ".claude-plugin/plugin.json", json.dumps({"name": "agk", "version": version}))


def adr(status: str) -> str:
    return f"# ADR-0001: x\n\n- Status: {status}\n- Date: 2026-09-01\n\n## Decision\n\nd\n"


@pytest.fixture
def kit(tmp_path: Path) -> Path:
    """A kit repository whose release commit (2026-10-13) has one record on its parent."""
    root = tmp_path / "kit"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "t@example.invalid")
    git(root, "config", "user.name", "t")
    git(root, "config", "commit.gpgsign", "false")
    versions(root, "1.0.0")
    put(root, "CHANGELOG.md", CHANGELOG_OLD)
    put(root, "kit/hashes.json", "{}\n")
    put(root, "config/protected-paths.txt", PROTECTED)
    put(root, "scripts/agk/check_release.py", "# this check exists on the base\n")
    commit(root, "base", "2026-09-01")
    put(root, "config/reviewers.yaml", "version: 1\nverdict_authors: [reviewer]\n")
    put(root, ADR, adr("Proposed"))
    commit(root, "reviewers", "2026-09-02")
    git(root, "commit", "-q", "--allow-empty", "-m", RECORD, day="2026-09-03")
    versions(root, "1.1.0")
    put(root, "CHANGELOG.md", CHANGELOG_NEW)
    put(root, "kit/hashes.json", '{"new": 1}\n')
    put(root, ADR, adr("Accepted"))
    commit(root, "release: the kit 1.1.0 (#9)", "2026-10-13")
    return root


def audit(root: Path, *args: str, scripts: Path = SCRIPTS) -> subprocess.CompletedProcess:
    proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(scripts / "drift_audit.py"), "--today", TODAY, *args],
        cwd=root,
        capture_output=True,
        text=True,
        env=env(),
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return proc


def d1(root: Path, *args: str) -> list[tuple[str, str]]:
    out = audit(root, *args).stdout
    return [m.groups() for line in out.splitlines() if (m := FINDING.match(line))]


def comments_file(root: Path) -> str:
    """The record's Final comment as `gh api repos/{repo}/issues/comments/<id>` gives it, one
    object a line as the workflow joins them."""
    item = {
        "id": COMMENT_ID,
        "issue_url": "https://api.example.com/repos/example-owner/example-repo/issues/7",
        "user": {"login": "reviewer"},
        "body": f"Verdict: fix list a1b2c3d\n\nreviewed.\n\nFinal: {ADR} Proposed -> Accepted\n",
    }
    path = root.parent / "record-comments.json"
    path.write_text(json.dumps(item) + "\n", encoding="utf-8")
    return str(path)


# --- answer 1: the ids --------------------------------------------------------------------------


def test_ac2_print_record_ids_names_the_final_comment_of_the_release_parents_record(kit):
    """REQ-011 AC2: brief #2450 answer 1: one id a line, git and files only."""
    assert audit(kit, "--print-record-ids").stdout.split() == [str(COMMENT_ID)]


def test_ac2_with_that_comment_the_release_is_exempt_and_without_it_d1_names_the_classes(kit):
    """REQ-011 AC2: rule 6 as amended: the comment the ids name gives the exemption; without
    it, today's fail-closed behaviour is kept."""
    sha = git(kit, "rev-parse", "HEAD").strip()[:12]
    assert d1(kit) == [(sha, c) for c in RELEASE_CLASSES]
    assert d1(kit, "--comments", comments_file(kit)) == []


def test_ac2_no_release_in_the_window_prints_nothing(kit):
    """REQ-011 AC2: answer 7: no release in the window, no id and so no GET."""
    assert audit(kit, "--print-record-ids", "--today", "2026-12-01").stdout == ""


def test_ac2_a_commit_that_raises_no_version_names_no_id(kit):
    """REQ-011 AC2: answer 1: only a commit that raises `version` in agk.toml is a release."""
    git(kit, "reset", "-q", "--hard", "HEAD~1")  # drop the release, keep the record
    put(kit, "kit/hashes.json", '{"other": 1}\n')
    commit(kit, "docs", "2026-10-14")
    assert audit(kit, "--print-record-ids").stdout == ""


def test_ac2_an_installed_copy_prints_nothing(kit, tmp_path):
    """REQ-011 AC2: answer 1: without check_release (kit-only) there is no exemption to feed."""
    copy = tmp_path / "installed"
    shutil.copytree(SCRIPTS, copy, ignore=shutil.ignore_patterns("check_release.py", "__pycache__"))
    assert audit(kit, "--print-record-ids", scripts=copy).stdout == ""


def test_ac2_print_record_ids_takes_no_other_mode():
    """REQ-011 AC2: one mode at a time, as --print-action and --print-title."""
    proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(SCRIPTS / "drift_audit.py"), "--print-record-ids", "--print-title"],
        capture_output=True,
        text=True,
        env=env(),
    )
    assert proc.returncode == 2


# --- answers 2 and 8: the workflow as it will be ------------------------------------------------


def steps() -> list[str]:
    report = re.search(
        r"^  report:\s*\n((?:    .*\n|\n)*)", WORKFLOW.read_text(encoding="utf-8"), re.M
    )
    assert report
    return re.split(r"\n      - ", report.group(1))


def test_ac2_the_audit_step_passes_the_comments_the_script_accepts():
    """REQ-011 AC2: answer 8, the class guard: an option the audit reads that its only caller
    never passes fails here."""
    assert "--comments" in (SCRIPTS / "drift_audit.py").read_text(encoding="utf-8")
    (audit_step,) = [s for s in steps() if "--previous" in s and "drift_audit.py" in s]
    assert '--comments "$RUNNER_TEMP/record-comments.json"' in audit_step


def test_ac2_the_ids_are_named_without_a_token_and_read_in_one_step_with_it():
    """REQ-011 AC2: answer 2 and rule 21 as amended: the token only in the reading step, which
    runs no script of the repository; each id read with one GET of issues/comments/<id>, at most
    8 at a time; a comment that cannot be read is left out. Every other `gh api` is a scorecard
    write of the file job on the repository's issues (amendment 128, brief #2419)."""
    (ids,) = [s for s in steps() if "--print-record-ids" in s]
    assert "GH_TOKEN" not in ids and "secrets." not in ids
    (fetch,) = [s for s in steps() if "gh api --method GET" in s]
    assert "GH_TOKEN" in fetch and "python" not in fetch
    assert "-P 8" in fetch and "rm -f" in fetch
    calls = re.findall(r"gh api [^\n]*", WORKFLOW.read_text(encoding="utf-8"))
    assert calls
    for call in calls:
        assert re.match(
            r'gh api --method (GET "repos/\$REPO/issues/comments/\$id"'
            r'|(POST|PATCH) "repos/\$GH_REPO/issues)',
            call,
        ), call


def test_the_proposal_is_the_whole_workflow_with_its_header():
    """REQ-011 AC2: answer 2 (ADR-0505): a whole file, not a fragment, while it is proposed."""
    if not PROPOSAL.is_file():
        pytest.skip("applied: the workflow is the file")
    text = PROPOSAL.read_text(encoding="utf-8")
    assert text.startswith("# SPDX-FileCopyrightText:")
    assert "\njobs:\n" in text and "\n  report:\n" in text and "\n  file:\n" in text


# --- answer 4: ADR-1017 -------------------------------------------------------------------------


def test_adr_1017_records_the_change_and_names_its_classes():
    """REQ-011 AC2: answer 4: Proposed or Accepted, REQ-011, the four classes."""
    (path,) = sorted((ROOT / "docs" / "adr").glob("1017-*.md"))
    text = path.read_text(encoding="utf-8")
    assert re.search(r"^- Status: (Proposed|Accepted)$", text, re.M)
    assert "REQ-011" in text
    for cls in ("scripts/agk/", "tests/kit/", "agk.toml", ".github/"):
        assert f"`{cls}`" in text, cls
