"""Tests of the device run and the results gate (SPEC-0055 rules 3, 4 and 10; REQ-062; brief #2179,
ADR-0903).

`device_run.py` reads `docs/test/device-matrix.md`; for each row whose kind this machine has
(`AGK_TEST_ENV`) it runs the flow command that
(`Q-2179-4` (b)) `[proof.app.levels.device] command` names after `--`, and writes
`docs/test/device-results.md`: one row per matrix row, `pass`, `fail` or `not run (env <name>)`,
with the head, the UTC time and the matrix digest. It starts no emulator and installs nothing. The
`device-results` step fails a results file older than the matrix, a matrix row with no result and
a `fail`; a `not run` row is listed, and fails only on a release run. Invented data only
(example.com); fixtures in `tmp_path`; the flow command is a fake script; no network.
"""

from __future__ import annotations

import shlex
import shutil
import socket
import sys
import tomllib
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))

import device_run  # noqa: E402
import doctor  # noqa: E402
import run_gates  # noqa: E402
from gates import device_results  # noqa: E402

HEADER = "| id | platform | size | os | kind |\n|---|---|---|---|---|\n"
ROWS = (
    "| small-android | android | 360x640 | 14 | emulator |\n"
    "| large-android | android | 800x1280 | 15 | emulator |\n"
    "| phone-ios | ios | 390x844 | 18 | simulator |\n"
)
# A fake flow tool: it fails for the device named in FAIL_ON, else passes, and writes its report.
FAKE = """import sys
from pathlib import Path
device, out = sys.argv[1], sys.argv[2]
Path(out).write_text("<testsuite/>", encoding="utf-8")
sys.exit(1 if device == Path(sys.argv[0]).with_name("fail_on.txt").read_text().strip() else 0)
"""
FLOWS = "python3 fake_flow.py {device} {out}"


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("a check opened a network connection")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def project(tmp: Path, flows: str | None = FLOWS, fail_on: str = "", rows: str = ROWS) -> Path:
    root = tmp / "app"
    (root / "docs" / "test").mkdir(parents=True)
    (root / device_run.MATRIX).write_text("# Device matrix\n\n" + HEADER + rows, encoding="utf-8")
    after = "" if flows is None else f" -- {flows}"
    (root / "agk.toml").write_text(
        'default_branch = "main"\nmode = "init"\n\n[delivery]\nwork_type = "mobile"\n\n'
        '[proof.app]\ndirs = ["src"]\npatterns = ["*.test.tsx"]\ncommand = "npx jest {files}"\n\n'
        '[proof.app.levels.unit]\ncommand = "npx jest {files}"\n'
        'when = ["pr", "main", "nightly", "release"]\n\n'
        f'[proof.app.levels.device]\ncommand = "python3 scripts/agk/device_run.py{after}"\n'
        'env = ["emulator"]\nwhen = ["main", "nightly", "release"]\n',
        encoding="utf-8",
    )
    (root / "fake_flow.py").write_text(FAKE, encoding="utf-8")
    (root / "fail_on.txt").write_text(fail_on, encoding="utf-8")
    return root


def run(root: Path, capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
    """The level's own command as the level runner gives it: the words from `--` on."""
    data = tomllib.loads((root / "agk.toml").read_text(encoding="utf-8"))
    words = shlex.split(data["proof"]["app"]["levels"]["device"]["command"])
    tail = words[words.index("--") :] if "--" in words else []
    code = device_run.main(["--root", str(root), *tail])
    return code, capsys.readouterr().out


def results(root: Path) -> dict[str, str]:
    return device_run.read_results((root / device_run.RESULTS).read_text(encoding="utf-8"))[1]


def test_with_an_emulator_each_android_row_passes_and_ios_is_not_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-062: brief #2179 answer 2 and answer 8 (a fake flow command)."""
    monkeypatch.setenv("AGK_TEST_ENV", "emulator")
    root = project(tmp_path)
    code, out = run(root, capsys)
    assert code == 0, out
    assert results(root) == {
        "small-android": "pass",
        "large-android": "pass",
        "phone-ios": "not run (env simulator)",
    }
    text = (root / device_run.RESULTS).read_text(encoding="utf-8")
    assert "- Head: " in text and "- Time: " in text and text.count("Z\n") >= 1
    assert f"- Matrix: {device_run.matrix_digest(root)}" in text
    assert "device run: 2 pass, 0 fail, 1 not run" in out
    assert f"evidence: {device_run.RESULTS} sha256 " in out


def test_without_the_environment_every_row_is_not_run_and_the_level_is_not_passed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-062: brief #2179 answer 5 (absent `AGK_TEST_ENV`: not run, never passed)."""
    monkeypatch.delenv("AGK_TEST_ENV", raising=False)
    root = project(tmp_path)
    code, out = run(root, capsys)
    assert code == device_run.NOT_RUN_EXIT and code != 0
    assert set(results(root).values()) == {"not run (env emulator)", "not run (env simulator)"}
    assert "device run: not run (setting: AGK_TEST_ENV)" in out


def test_a_failed_flow_is_a_fail_row_and_fails_the_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-062: brief #2179 answer 2."""
    monkeypatch.setenv("AGK_TEST_ENV", "emulator")
    root = project(tmp_path, fail_on="large-android")
    code, out = run(root, capsys)
    assert code == 1, out
    assert results(root)["large-android"] == "fail"
    assert results(root)["small-android"] == "pass"


@pytest.mark.parametrize(
    "flows",
    [
        "maestro test .maestro/ --device {device}",  # no {out}
        "maestro test .maestro/ --output {out}",  # no {device}
        "maestro test .maestro/",  # neither
    ],
)
def test_a_bad_flows_is_refused_naming_the_setting(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, flows: str
) -> None:
    """REQ-062: brief #2179 answer 5 (refused naming the setting, never the value)."""
    monkeypatch.setenv("AGK_TEST_ENV", "emulator")
    root = project(tmp_path, flows=flows)
    code, out = run(root, capsys)
    assert code == 1
    assert "setting: proof.app.levels.device.command" in out
    assert "maestro" not in out
    assert not (root / device_run.RESULTS).exists()


def test_the_default_flows_without_a_maestro_folder_fails_naming_the_setting(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-062: brief #2179 answer 6 (an app with no `.maestro/` flows)."""
    monkeypatch.setenv("AGK_TEST_ENV", "emulator")
    root = project(tmp_path, flows=None)
    code, out = run(root, capsys)
    assert code == 1
    assert "device run: no flows (setting: [proof.app.levels.device] command)" in out
    assert " ".join(device_run.DEFAULT_FLOWS).startswith("maestro test .maestro/ --device {device}")


def test_a_missing_matrix_is_refused_naming_the_path_class(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-062: brief #2179 answer 2."""
    monkeypatch.setenv("AGK_TEST_ENV", "emulator")
    root = project(tmp_path)
    (root / device_run.MATRIX).unlink()
    code, out = run(root, capsys)
    assert code == 1 and "path class: docs/test/" in out


# --- the evidence gate (answer 4) --------------------------------------------------------------


def fresh(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, **kw: str
) -> Path:
    monkeypatch.setenv("AGK_TEST_ENV", "emulator,simulator")
    root = project(tmp_path, **kw)
    run(root, capsys)
    return root


def test_fresh_passing_results_pass_the_gate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-062: brief #2179 answer 4."""
    root = fresh(tmp_path, capsys, monkeypatch)
    assert device_results.check(root, {}) == []
    assert device_results.notes(root, {}) == []


def test_a_results_file_older_than_the_matrix_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-062: brief #2179 answer 4 and answer 8 (a stale file)."""
    root = fresh(tmp_path, capsys, monkeypatch)
    with (root / device_run.MATRIX).open("a", encoding="utf-8") as out:
        out.write("| tablet-android | android | 1280x800 | 15 | emulator |\n")
    rules = [rule for rule, _ in device_results.check(root, {})]
    assert device_results.STALE in rules


def test_a_fail_row_and_a_row_with_no_result_fail(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-062: brief #2179 answer 4 and answer 8 (a `fail` row)."""
    root = fresh(tmp_path, capsys, monkeypatch, fail_on="small-android")
    assert [r for r, _ in device_results.check(root, {})] == [device_results.FAILED]
    path = root / device_run.RESULTS
    text = path.read_text(encoding="utf-8").replace("| small-android | fail |\n", "")
    path.write_text(text, encoding="utf-8")
    assert [r for r, _ in device_results.check(root, {})] == [device_results.NO_RESULT]
    path.unlink()
    assert [r for r, _ in device_results.check(root, {})] == [device_results.NO_RESULT]


def test_a_not_run_row_is_listed_and_fails_only_on_a_release_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-062: brief #2179 answers 4 and 6 (iOS rows wait for the release run on macOS)."""
    monkeypatch.setenv("AGK_TEST_ENV", "emulator")
    root = project(tmp_path)
    run(root, capsys)
    monkeypatch.setattr(device_results, "release_run", lambda _root: False)
    assert device_results.check(root, {}) == []
    assert device_results.notes(root, {}) == ["1 matrix row not run (path class: docs/test/)"]
    monkeypatch.setattr(device_results, "release_run", lambda _root: True)
    assert [r for r, _ in device_results.check(root, {})] == [device_results.NOT_RUN_RELEASE]


def test_no_matrix_leaves_the_results_gate_to_the_matrix_gate(tmp_path: Path) -> None:
    """REQ-062: brief #2179 answer 4 (the `device-matrix` step names a missing matrix)."""
    root = tmp_path / "app"
    root.mkdir()
    assert device_results.check(root, {}) == []


def test_the_mobile_playbook_runs_the_results_gate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-062: brief #2179 answer 4 (`device-matrix-results` is a check of `device-results`)."""
    root = fresh(tmp_path, capsys, monkeypatch, fail_on="phone-ios")
    shutil.copytree(KIT_ROOT / "config" / "playbooks", root / "config" / "playbooks")
    code = run_gates.main(["--root", str(root)])
    out = capsys.readouterr().out
    assert code == 1
    line = next(
        ln for ln in out.splitlines() if ln.startswith("FAIL gates: device-matrix-results:")
    )
    assert device_results.FAILED in line and f"(path class: {device_run.RESULTS})" in line
    assert "phone-ios" not in out


def test_doctor_names_a_device_level_not_run_once_and_never_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-062: brief #2179 answer 3 (one line, never failing)."""
    root = project(tmp_path)
    monkeypatch.delenv("AGK_TEST_ENV", raising=False)
    assert doctor.device_level_lines(root) == [doctor.DEVICE_NOT_RUN]
    assert "AGK_TEST_ENV=emulator" in doctor.DEVICE_NOT_RUN
    monkeypatch.setenv("AGK_TEST_ENV", "emulator")
    assert doctor.device_level_lines(root) == []
    (root / "agk.toml").write_text('mode = "init"\n', encoding="utf-8")
    monkeypatch.delenv("AGK_TEST_ENV", raising=False)
    assert doctor.device_level_lines(root) == []
