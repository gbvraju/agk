"""The supervisor's local dependency scan (SPEC-0054 rule 6, amendment 206 item 4; brief #2449).

REQ-061.

Git fixtures in tmp_path, a fake scanner script that prints a saved invented result, recorded REST
answers and invented data only (example.com); no network, no real scanner.
"""

from __future__ import annotations

import json
import re
import shutil
import socket
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import conductor
import drift_audit
import pytest
import sbom

ROOT = Path(__file__).resolve().parents[2]
GIT_DIR = str(Path(shutil.which("git") or "/usr/bin/git").parent)  # git stays; no real scanner
NOW = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
FILES = {
    "agk.toml": 'version = "1.2.0"\n',
    "pyproject.toml": (
        '[project]\nname = "demo"\nversion = "0.0.0"\ndependencies = ["alpha==1.2.3"]\n'
    ),
    "config/ci-tools.txt": "ruff==0.17.4\n",
    ".gitignore": "out/\n",
    "requirements.lock": "alpha==1.2.3\n",
}
RESULT = {"results": [{"packages": [{
    "package": {"name": "alpha", "version": "1.2.3", "ecosystem": "PyPI"},
    "vulnerabilities": [{"id": "GHSA-aaaa-bbbb-cccc"}],
    "groups": [{"ids": ["GHSA-aaaa-bbbb-cccc"], "max_severity": "7.5"}],
}]}]}  # fmt: skip


@pytest.fixture
def repo(repo, monkeypatch: pytest.MonkeyPatch):
    repo.commit(dict(FILES))
    monkeypatch.chdir(repo.root)
    return repo


def fake_scanner(tmp_path: Path, monkeypatch, version: str = sbom.SCANNER_VERSION) -> Path:
    """A scanner on PATH: prints VERSION for `--version`, else copies the saved result to the
    path after `--output-file` and exits 1 (findings), as the pinned release does (verify)."""
    saved = tmp_path / "saved.json"
    saved.write_text(json.dumps(RESULT), encoding="utf-8")
    folder = tmp_path / "bin"
    folder.mkdir(exist_ok=True)
    script = folder / sbom.SCANNER
    script.write_text(
        f"#!{sys.executable}\nimport shutil, sys\na = sys.argv[1:]\n"
        f"if a == ['--version']:\n    print('osv-scanner version: {version}')\n    sys.exit(0)\n"
        f"shutil.copy({str(saved)!r}, a[a.index('--output-file') + 1])\nsys.exit(1)\n",
        encoding="utf-8",
    )
    script.chmod(0o755)
    monkeypatch.setenv("PATH", f"{folder}:{GIT_DIR}")
    return folder


def no_socket(monkeypatch) -> None:
    def refuse(*_a: object, **_k: object) -> None:
        raise AssertionError("socket opened")

    monkeypatch.setattr(socket, "socket", refuse)


def test_the_pin_and_the_install_line_agree() -> None:
    """REQ-061 AC6: the install line names the pinned version and every digest the kit holds."""
    assert re.fullmatch(r"\d+\.\d+\.\d+", sbom.SCANNER_VERSION)
    assert sbom.SCANNER_VERSION in sbom.SCANNER_INSTALL
    assert sbom.SCANNER_SHA256 and all(
        re.fullmatch(r"[0-9a-f]{64}", d) for d in sbom.SCANNER_SHA256.values()
    )
    assert all(f"{k} {d}" in sbom.SCANNER_INSTALL for k, d in sbom.SCANNER_SHA256.items())
    workflow = ROOT / ".github" / "workflows" / "dependency-scan.yml"
    if workflow.is_file():  # the kit's own hosted step pins the same release
        text = workflow.read_text(encoding="utf-8")
        assert f"OSV_SCANNER_VERSION: {sbom.SCANNER_VERSION}" in text
        assert f"OSV_SCANNER_SHA256: {sbom.SCANNER_SHA256['linux_amd64']}" in text


@pytest.mark.parametrize("version", [None, "1.0.0"])
def test_no_scanner_or_another_version_is_not_run(
    repo, tmp_path, monkeypatch, capsys, version
) -> None:
    """REQ-061 AC7: no scanner or another version is `not run`, exit 3, never a clean report."""
    if version:
        fake_scanner(tmp_path, monkeypatch, version)
    else:
        monkeypatch.setenv("PATH", GIT_DIR)
    out = tmp_path / "out" / "result.json"
    assert sbom.main(["scan", "--out", str(out)]) == sbom.NOT_RUN
    said = capsys.readouterr().out
    assert said.startswith("not run: ") and "(setting: the scanner pin)" in said
    assert not out.exists()


def test_the_scan_writes_the_scanners_result(repo, tmp_path, monkeypatch, capsys) -> None:
    """REQ-061 AC4: the pinned scanner's result is saved and `findings` reads it with the bill."""
    fake_scanner(tmp_path, monkeypatch)
    no_socket(monkeypatch)
    out, bom = tmp_path / "out" / "result.json", tmp_path / "out" / "bom.json"
    out.parent.mkdir()
    assert sbom.main(["scan", "--out", str(out), "--bom", str(bom)]) == 0
    assert json.loads(out.read_text(encoding="utf-8")) == RESULT
    code, body = sbom.findings(str(out), str(bom))
    assert code == 0 and "GHSA-aaaa-bbbb-cccc" in body and body.startswith("critical 0, high 1")


def test_a_result_inside_the_repository_is_refused(repo, tmp_path, monkeypatch, capsys) -> None:
    """REQ-061 AC6: a scan result is generated and never written where git would track it."""
    fake_scanner(tmp_path, monkeypatch)
    assert sbom.main(["scan", "--out", str(repo.root / "result.json")]) == 1
    assert not (repo.root / "result.json").exists()


def test_the_scan_is_due_weekly_and_on_a_lock_change(repo) -> None:
    """REQ-061 AC6: seven days, or a new lock digest; a lock changed and changed back is not due."""
    digest = sbom.lock_digest(repo.root)
    kept = {"at": conductor.stamp_of(NOW), "locks": digest}
    assert sbom.scan_due({}, NOW, digest)
    assert not sbom.scan_due(kept, NOW + timedelta(days=6), digest)
    assert sbom.scan_due(kept, NOW + timedelta(days=7), digest)
    repo.commit({"requirements.lock": "alpha==1.2.4\n"})
    assert sbom.scan_due(kept, NOW, sbom.lock_digest(repo.root))
    repo.commit({"requirements.lock": FILES["requirements.lock"]})
    assert sbom.lock_digest(repo.root) == digest


def test_a_long_body_is_cut_at_a_findings_boundary() -> None:
    """REQ-061 AC4: above 60000 characters, whole finding lines are kept and the rest counted."""
    lines = [f"- python pkg{i} 1.0 high: GHSA-aaaa-bbbb-{i:04d}" for i in range(3000)]
    body = "critical 0, high 3000, medium 0, low 0, unknown 0\n\n" + "\n".join(lines)
    cut = sbom.cut_body(body)
    assert len(cut) <= sbom.BODY_LIMIT and cut.splitlines()[-2] in lines
    kept = sum(1 for x in cut.splitlines() if x.startswith("- "))
    assert cut.endswith(f"and {3000 - kept} more findings (counted)")
    assert sbom.cut_body("short") == "short"


class Rest:
    """Recorded REST answers: the open issues of the label, every write the pass makes and the
    text of its body file, read at the call as `gh` reads it."""

    def __init__(self, monkeypatch, issues: list[dict]) -> None:
        self.writes: list[list[str]] = []
        self.bodies: list[str] = []
        monkeypatch.setattr(conductor.session, "gh", lambda endpoint, *a, **k: issues)
        monkeypatch.setattr(conductor.merge_cleared, "write_once", self.write)

    def write(self, args: list[str], env=None) -> tuple[int, str, str]:
        self.writes.append(args)
        (at,) = [i for i, x in enumerate(args) if x.startswith("body=")]
        assert args[at - 1] == "-F" and args[at].startswith("body=@")
        self.bodies.append(Path(args[at].removeprefix("body=@")).read_bytes().decode("utf-8"))
        return 0, "{}", ""


def scanned(monkeypatch, result: dict | None) -> list[str]:
    """The heavy-lock run of `sbom.py scan` replaced by its outcome: RESULT saved, or not run.
    The list returned gains one entry per run started."""
    runs: list[str] = []

    def run(root, name, folder: Path) -> tuple[int, str]:
        runs.append(name)
        if result is None:
            return 1, sbom.SCAN_FAILED.removeprefix("not run: ")
        assert sbom.main(["make", "--out", str(folder / "bom.json")]) == 0
        (folder / "result.json").write_text(json.dumps(result), encoding="utf-8")
        return 0, "scanned"

    monkeypatch.setattr(conductor, "run_scan", run)
    return runs


def setting(repo, text: str) -> None:
    (repo.root / "agk.toml").write_text(FILES["agk.toml"] + text, encoding="utf-8")


@pytest.mark.parametrize(
    ("issues", "method", "endpoint"),
    [
        ([], "POST", "repos/o/r/issues"),
        ([{"number": 7, "title": conductor.SCAN_TITLE}], "PATCH", "repos/o/r/issues/7"),
    ],
)
def test_findings_open_or_edit_the_one_issue(
    repo, monkeypatch, capsys, issues, method, endpoint
) -> None:
    """REQ-061 AC5: local execution opens rule 8's issue, or edits the open one in place."""
    setting(repo, 'execution = "local"\n')
    rest = Rest(monkeypatch, issues)
    scanned(monkeypatch, RESULT)
    state: dict = {}
    conductor.pass_scan(repo.root, "o/r", "cb", state, NOW)
    (write,) = rest.writes
    assert write[:2] == ["--method", method] and write[2] == endpoint
    assert rest.bodies[0].startswith("critical 0, high 1")
    assert "GHSA-aaaa-bbbb-cccc" in rest.bodies[0]
    assert not any("GHSA" in x or "critical" in x for x in write)  # no body text in the arguments
    assert state["scan"]["at"] == conductor.stamp_of(NOW)
    conductor.pass_scan(repo.root, "o/r", "cb", state, NOW + timedelta(days=1))
    assert len(rest.writes) == 1  # not due again


def test_no_finding_edits_the_open_issue_and_opens_none(repo, monkeypatch) -> None:
    """REQ-061 AC5: with no finding an open issue says so; none is opened and none is closed."""
    setting(repo, 'execution = "local"\n')
    clean = {"results": [{"packages": [
        {"package": {"name": n, "version": v, "ecosystem": e}, "vulnerabilities": [], "groups": []}
        for n, v, e in (("alpha", "1.2.3", "PyPI"), ("ruff", "0.17.4", "PyPI"))
    ]}]}  # fmt: skip
    rest = Rest(monkeypatch, [])
    scanned(monkeypatch, clean)
    conductor.pass_scan(repo.root, "o/r", "cb", {}, NOW)
    assert rest.writes == []
    rest = Rest(monkeypatch, [{"number": 7, "title": conductor.SCAN_TITLE}])
    conductor.pass_scan(repo.root, "o/r", "cb", {}, NOW)
    (write,) = rest.writes
    assert write[1] == "PATCH" and rest.bodies[0].startswith("no known weakness at ")
    assert not any("state=closed" in x for x in write)


@pytest.mark.parametrize("issues", [[], [{"number": 7, "title": conductor.SCAN_TITLE}]])
def test_an_unreadable_result_is_never_said_clean(repo, monkeypatch, capsys, issues) -> None:
    """REQ-061 AC4: a result that cannot be read opens no issue, says so, and stays due."""
    setting(repo, 'execution = "local"\n')
    rest = Rest(monkeypatch, issues)
    scanned(monkeypatch, {"results": "not a list"})
    state: dict = {}
    conductor.pass_scan(repo.root, "o/r", "cb", state, NOW)
    said = capsys.readouterr().out.splitlines()[-1]
    assert "no known weakness" not in said and "scan" not in state
    if issues:
        assert said == "scan: the result cannot be read; issue #7 edited"
        assert rest.bodies == [sbom.RESULT_UNREADABLE]
    else:
        assert said == "scan: the result cannot be read; nothing posted"
        assert rest.writes == []


def test_a_finding_whose_issue_read_failed_is_posted_an_hour_later(
    repo, monkeypatch, capsys
) -> None:
    """REQ-061 AC5: an issue that cannot be read keeps the scan due; the finding is not lost."""
    setting(repo, 'execution = "local"\n')
    rest = Rest(monkeypatch, [])
    monkeypatch.setattr(conductor.session, "gh", lambda endpoint, *a, **k: None)  # a failed read
    runs = scanned(monkeypatch, RESULT)
    state: dict = {}
    conductor.pass_scan(repo.root, "o/r", "cb", state, NOW)
    assert "scan: the issue cannot be read; nothing posted" in capsys.readouterr().out
    assert rest.writes == [] and "scan" not in state
    conductor.pass_scan(repo.root, "o/r", "cb", state, NOW + timedelta(minutes=59))
    assert len(runs) == 1
    rest = Rest(monkeypatch, [])  # GitHub answers again
    later = NOW + timedelta(minutes=61)
    conductor.pass_scan(repo.root, "o/r", "cb", state, later)
    assert len(runs) == 2 and len(rest.bodies) == 1 and "GHSA-aaaa-bbbb-cccc" in rest.bodies[0]
    assert state["scan"]["at"] == conductor.stamp_of(later)


def test_a_finding_whose_issue_write_failed_is_posted_an_hour_later(
    repo, monkeypatch, capsys
) -> None:
    """REQ-061 AC5: an issue that cannot be written keeps the scan due; the finding is not lost."""
    setting(repo, 'execution = "local"\n')
    Rest(monkeypatch, [])
    monkeypatch.setattr(conductor.merge_cleared, "write_once", lambda *a, **k: (1, "", "HTTP 502"))
    runs = scanned(monkeypatch, RESULT)
    state: dict = {}
    conductor.pass_scan(repo.root, "o/r", "cb", state, NOW)
    assert "scan: the issue cannot be written" in capsys.readouterr().out
    assert "scan" not in state
    conductor.pass_scan(repo.root, "o/r", "cb", state, NOW + timedelta(minutes=59))
    assert len(runs) == 1
    rest = Rest(monkeypatch, [])  # GitHub answers again
    later = NOW + timedelta(minutes=61)
    conductor.pass_scan(repo.root, "o/r", "cb", state, later)
    assert len(runs) == 2 and len(rest.bodies) == 1 and "GHSA-aaaa-bbbb-cccc" in rest.bodies[0]
    assert state["scan"]["at"] == conductor.stamp_of(later)


def test_an_unreadable_result_waits_an_hour(repo, monkeypatch) -> None:
    """REQ-061 AC7: a result that stays unreadable starts the scanner once an hour, not each pass."""
    setting(repo, 'execution = "local"\n')
    Rest(monkeypatch, [])
    runs = scanned(monkeypatch, {"results": "not a list"})
    state: dict = {}
    for minutes, started in ((0, 1), (59, 1), (61, 2), (119, 2)):
        conductor.pass_scan(repo.root, "o/r", "cb", state, NOW + timedelta(minutes=minutes))
        assert len(runs) == started and "scan" not in state


def test_personal_mode_keeps_the_body_in_the_sidecar(repo, monkeypatch) -> None:
    """REQ-061 AC5: `forge = "files"` writes the sidecar's file and posts nothing."""
    setting(repo, '[personal]\nforge = "files"\n')
    rest = Rest(monkeypatch, [])
    scanned(monkeypatch, RESULT)
    conductor.pass_scan(repo.root, "o/r", "cb", {}, NOW)
    assert rest.writes == []
    assert "GHSA-aaaa-bbbb-cccc" in (repo.root / conductor.SIDECAR_SCAN).read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "text", ["", 'execution = "hosted"\n', 'execution = "hybrid"\n', 'execution = "pool"\n']
)
def test_where_a_workflow_runs_the_pass_runs_no_scan(repo, monkeypatch, text) -> None:
    """REQ-061 AC6: hosted execution leaves the scan to the workflow step; nothing runs here."""
    setting(repo, text)
    rest = Rest(monkeypatch, [])
    monkeypatch.setattr(conductor, "run_scan", lambda *a: pytest.fail("scanned"))
    state: dict = {}
    conductor.pass_scan(repo.root, "o/r", "cb", state, NOW)
    assert rest.writes == [] and "scan" not in state


def test_a_failed_scan_keeps_it_due(repo, monkeypatch, capsys) -> None:
    """REQ-061 AC7: a scan not run posts nothing, says `scan: not run` and stays due."""
    setting(repo, '[kit]\nlayout = "plugin"\n')
    rest = Rest(monkeypatch, [])
    scanned(monkeypatch, None)
    state: dict = {}
    conductor.pass_scan(repo.root, "o/r", "cb", state, NOW)
    assert rest.writes == [] and "scan" not in state
    assert "scan: not run: the scanner failed" in capsys.readouterr().out


def counted_scanner(tmp_path: Path, monkeypatch, version: str = sbom.SCANNER_VERSION) -> Path:
    """A scanner on PATH that exits 2; the file returned holds one line per scan started. The
    heavy lock of the real `lock.py` is taken in a temp folder of the test's own."""
    folder = fake_scanner(tmp_path, monkeypatch, version)
    starts = tmp_path / "starts"
    starts.write_text("", encoding="utf-8")
    (folder / sbom.SCANNER).write_text(
        f"#!{sys.executable}\nimport sys\nif sys.argv[1:] == ['--version']:\n"
        f"    print('osv-scanner version: {version}')\n    sys.exit(0)\n"
        f"open({str(starts)!r}, 'a').write('scan\\n')\nsys.exit(2)\n",
        encoding="utf-8",
    )
    locks = tmp_path / "locks"
    locks.mkdir()
    monkeypatch.setenv("TMPDIR", str(locks))
    for name in ("AGK_LOCK_TOKEN", "AGK_LOCK_NAME"):
        monkeypatch.delenv(name, raising=False)
    return starts


def test_a_failed_scanner_waits_an_hour(repo, tmp_path, monkeypatch, capsys) -> None:
    """REQ-061 AC7: after a failed run the scan stays due but starts again only an hour later."""
    setting(repo, 'execution = "local"\n')
    rest = Rest(monkeypatch, [])
    starts = counted_scanner(tmp_path, monkeypatch)
    state: dict = {}

    def passed(minutes: int) -> int:
        conductor.pass_scan(repo.root, "o/r", "cb", state, NOW + timedelta(minutes=minutes))
        return len(starts.read_text(encoding="utf-8").splitlines())

    assert passed(0) == 1
    assert "scan: not run: the scanner failed" in capsys.readouterr().out
    assert passed(59) == 1
    assert passed(61) == 2
    assert passed(119) == 2  # the second failure starts its own hour
    assert rest.writes == [] and "scan" not in state
    scanned(monkeypatch, RESULT)
    passed(122)
    assert len(rest.writes) == 1 and "scan_failed" not in state


def test_a_scanner_of_another_version_is_tried_on_each_pass(
    repo, tmp_path, monkeypatch, capsys
) -> None:
    """REQ-061 AC7: a missing or other scanner returns at once, so no hour is waited."""
    setting(repo, 'execution = "local"\n')
    Rest(monkeypatch, [])
    starts = counted_scanner(tmp_path, monkeypatch, "1.0.0")
    state: dict = {}
    for minutes in (0, 5):
        conductor.pass_scan(repo.root, "o/r", "cb", state, NOW + timedelta(minutes=minutes))
        assert "(setting: the scanner pin)" in capsys.readouterr().out
    assert starts.read_text(encoding="utf-8") == "" and state == {}


def test_the_spec_sentence_and_the_closed_residual_stand_together() -> None:
    """REQ-061 AC6: amendment 206 item 4 is in rule 6, and the register closes ADR-0676's bullet."""
    spec = next((ROOT / "docs" / "specs").glob("0054-*.md")).read_text(encoding="utf-8")
    words = (
        'Where no workflow runs (`execution = "local"`, the clean layout), '
        "the same pinned scanner runs weekly"
    )
    assert words in " ".join(spec.split())
    adr = next((ROOT / "docs" / "adr").glob("0676-*.md"))
    rel = adr.relative_to(ROOT).as_posix()
    bullet = next(
        b for b in drift_audit.residual_bullets(adr.read_text(encoding="utf-8")) if "Q-1596-2" in b
    )
    register = (ROOT / "docs" / "runs" / "residuals.md").read_text(encoding="utf-8")
    assert drift_audit.is_closed(drift_audit.closed_pairs(register), rel, bullet)
