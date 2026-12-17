"""Every release tag makes and checks its evidence pack and its CycloneDX bill in the tag workflow
and keeps them as one artifact (brief #2431, amendments 314 and 315, ADR-1003).

REQ-059 AC1 and REQ-061. While the proposal waits at `.agk/workflow-proposals/agk-tag.yml` for the
owner's `/agk:workflow-apply` (ADR-0505), the tests read it; once applied, the installed
`.github/workflows/agk-tag.yml`. The workflow, after `Check the tag` and only on its success,
makes the pack and checks it, makes the bill and checks it, keeps the folder as the artifact
`agk-evidence-<tag>` for 90 days and writes the two digests in the run's summary, with read
permissions only beside the existing issue write. The commands themselves run here on a small kit
repository in `tmp_path` with saved responses: invented data, no network. Written first.
"""

from __future__ import annotations

import hashlib
import importlib.util
import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import tomllib
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location(
    "agk_tag_pack_fixtures", KIT / "tests" / "kit" / "test_release_pack.py"
)
assert _SPEC and _SPEC.loader
_FIX = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_FIX)  # the pack's own fixture repository and saved responses
TAG, env, saved, state = _FIX.TAG, _FIX.env, _FIX.saved, _FIX.state
billed = _FIX.billed
PROPOSAL = KIT / ".agk" / "workflow-proposals" / "agk-tag.yml"
INSTALLED = KIT / ".github" / "workflows" / "agk-tag.yml"
SCRIPTS = KIT / "scripts" / "agk"
UPLOAD = "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9"
NEW = (
    "Make the evidence pack",
    "Make the bill of materials",
    "Keep the evidence",
    "Record the digests",
)
GATE = "steps.check.outcome == 'success' && hashFiles('scripts/agk/release_pack.py') != ''"


def workflow() -> str:
    return (PROPOSAL if PROPOSAL.is_file() else INSTALLED).read_text(encoding="utf-8")


def steps() -> list[str]:
    """The step blocks of the one job, in order (each starts at its `- ` line)."""
    body = workflow().split("\n    steps:\n", 1)[1]
    return ["- " + block for block in re.split(r"(?m)^      - ", body)[1:]]


def step(name: str) -> str:
    found = [s for s in steps() if re.search(rf"(?m)^\s*(- )?name: {re.escape(name)}$", s)]
    assert len(found) == 1, f"one step named {name!r}"
    return found[0]


def names() -> list[str]:
    return [m.group(1) for s in steps() for m in [re.search(r"(?m)name: (.+)$", s)] if m]


def run_script(block: str) -> str:
    """The `run: |` script of a step, dedented."""
    lines = block.split("run: |\n", 1)[1].splitlines()
    return "\n".join(line[10:] for line in lines if line.startswith(" " * 10) or not line.strip())


def test_ac1_the_four_steps_follow_the_check_in_order():
    """REQ-059 AC1: answer 2, the steps after `Check the tag`."""
    order = names()
    at = order.index("Check the tag")
    assert [n for n in order if n in NEW] == list(NEW)
    assert all(order.index(n) > at for n in NEW)
    assert order[-1] == "Fail the job"


@pytest.mark.parametrize("name", NEW)
def test_ac1_each_step_runs_only_on_a_passed_check_of_the_kit(name):
    """REQ-059 AC1: answers 2 and 8 (a tag that is not a release makes no pack)."""
    assert f"if: ${{{{ {GATE} }}}}" in step(name)


def test_ac1_the_pack_is_made_then_checked_with_get_reads_only():
    """REQ-059 AC1: answer 2 (`make`, then `check`, the token for GET reads)."""
    block = step("Make the evidence pack")
    script = run_script(block)
    assert "GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}" in block
    pack = "python3 scripts/agk/release_pack.py"
    make = f'{pack} make --tag "$GITHUB_REF_NAME" --out "$RUNNER_TEMP/evidence"'
    check = f'{pack} check "$RUNNER_TEMP/evidence/$GITHUB_REF_NAME"'
    assert make in script and check in script and script.index(make) < script.index(check)


def test_req061_the_bill_is_made_then_checked_beside_the_pack():
    """REQ-061: answer 2 (the CycloneDX bill of the tag, checked against its commit)."""
    script = run_script(step("Make the bill of materials"))
    bill = '"$RUNNER_TEMP/evidence/bom.cdx.json"'
    make = f'python3 scripts/agk/sbom.py make --ref "$GITHUB_REF_NAME" --out {bill}'
    check = f'python3 scripts/agk/sbom.py check {bill} --ref "$GITHUB_REF_NAME"'
    assert make in script and check in script and script.index(make) < script.index(check)


def test_ac1_the_evidence_is_one_pinned_artifact_kept_90_days():
    """REQ-059 AC1: answer 2 and amendment 314 (the one upload, named by the tag)."""
    block = step("Keep the evidence")
    assert f"uses: {UPLOAD}" in block
    assert "name: agk-evidence-${{ github.ref_name }}" in block
    assert "path: ${{ runner.temp }}/evidence/" in block
    assert "retention-days: 90" in block and "if-no-files-found: error" in block
    assert workflow().count("actions/upload-artifact@") == 1


def test_ac1_the_digests_go_to_the_run_summary():
    """REQ-059 AC1: answer 2 (the copy of the digests kept outside the pack)."""
    script = run_script(step("Record the digests"))
    assert "$GITHUB_STEP_SUMMARY" in script
    assert "evidence/$GITHUB_REF_NAME/pack.json" in script and "evidence/bom.cdx.json" in script
    assert "sha256sum" in script


def test_ac1_the_permissions_are_reads_beside_the_one_issue_write():
    """REQ-059 AC1: answer 3 (no write is added)."""
    text = workflow()
    block = text.split("\npermissions:\n", 1)[1].split("\n\n", 1)[0]
    assert sorted(block.split("\n")) == sorted(
        ["  contents: read", "  issues: write", "  actions: read", "  checks: read"]
    )
    assert text.count("permissions:") == 1


def test_ac1_nothing_is_attached_committed_posted_or_moved():
    """REQ-059 AC1: answers 2 and 4 (the only writes stay the tag check's issue calls)."""
    text = workflow()
    for word in ("gh release", "git push", "git commit", "git tag", "contents: write", "DELETE"):
        assert word not in text, word
    for s in steps():
        if "Open or update the issue" not in s:
            assert "--method POST" not in s and "--method PATCH" not in s, s.splitlines()[0]


def test_ac1_the_header_names_the_upload_and_its_retention():
    """REQ-059 AC1: answer 5 (the header's "uploads nothing" becomes the one upload)."""
    text = workflow()
    assert "uploads nothing" not in text
    assert "agk-evidence-<tag>" in text and "90 days" in text
    assert "retention" in text.split("\njobs:", 1)[0]  # brief #283: a keep past 7 days says why


def test_ac1_the_proposal_is_the_whole_installed_file_changed():
    """REQ-059 AC1: answer 5 (ADR-0505: the whole file, which the tag check keeps)."""
    text = workflow()
    for kept in (
        "tags: ['v*']",
        "scripts/agk/check_tag.py",
        "Open or update the issue",
        "fetch-depth: 0",
    ):
        assert kept in text, kept
    assert "if: ${{ vars.AGK_ACTIONS != 'off' && vars.AGK_ACTIONS != 'events' }}" in text


def runner_env(runner: Path, summary: Path) -> dict[str, str]:
    return {
        **env(),
        "RUNNER_TEMP": str(runner),
        "GITHUB_REF_NAME": TAG,
        "GITHUB_STEP_SUMMARY": str(summary),
    }


def test_ac1_make_and_check_give_ok_pack_and_ok_bom_and_write_only_the_folder(billed, tmp_path):
    """REQ-059 AC1 and REQ-061: the steps' commands on a fixture tag with saved responses."""
    root, _ = billed
    runner = tmp_path / "runner"
    runner.mkdir()
    summary = runner / "summary.md"
    api = saved(root, tmp_path)
    before = state(root)
    out = runner / "evidence"
    # The pack step's commands, reading the saved responses in place of the live GET reads.
    pack = [sys.executable, str(SCRIPTS / "release_pack.py")]
    done = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [*pack, "make", "--tag", TAG, "--out", str(out), "--api-dir", str(api)],
        cwd=root, capture_output=True, text=True, env=env(),
    )  # fmt: skip
    assert done.returncode == 0, done.stdout
    done = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [*pack, "check", str(out / TAG)], cwd=root, capture_output=True, text=True, env=env()
    )
    assert done.returncode == 0 and done.stdout.splitlines()[-1] == "ok pack", done.stdout
    # The bill and digest steps' own scripts, as the runner starts them.
    for name in ("Make the bill of materials", "Record the digests"):
        script = run_script(step(name)).replace(
            "python3 scripts/agk/", f"{sys.executable} {SCRIPTS}/"
        )
        done = subprocess.run(  # nosec B603 B607 - the step's own script, fixture data only
            ["bash", "-euo", "pipefail", "-c", script],
            cwd=root, capture_output=True, text=True, env=runner_env(runner, summary),
        )  # fmt: skip
        assert done.returncode == 0, done.stdout + done.stderr
        if name == "Make the bill of materials":
            assert done.stdout.splitlines()[-1] == "ok bom", done.stdout
    assert sorted(p.name for p in out.iterdir()) == sorted([TAG, "bom.cdx.json"])
    assert state(root) == before
    text = summary.read_text(encoding="utf-8")
    for path in (out / TAG / "pack.json", out / "bom.cdx.json"):
        assert hashlib.sha256(path.read_bytes()).hexdigest() in text


def test_ac1_the_new_test_is_mapped_to_both_scripts():
    """The testing map (`agk.toml` and its `map_dir` files) lists this test for both scripts."""
    data = tomllib.loads((KIT / "agk.toml").read_text(encoding="utf-8"))
    entries = list(data["testing"]["map"])
    for path in sorted((KIT / data["testing"]["map_dir"]).glob("*.toml")):
        entries += tomllib.loads(path.read_text(encoding="utf-8")).get("map", [])
    for code in ("scripts/agk/release_pack.py", "scripts/agk/sbom.py"):
        tests = [t for e in entries if e["code"] == code for t in e["tests"]]
        assert "tests/kit_dev/test_tag_pack.py" in tests, code
