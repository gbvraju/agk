"""Tests of the foundation's basics (SPEC-0072 rule 4 as amendment 202 proposes; REQ-079;
brief #1594, ADR-0674).

On a sample web app, API service and report tool, `basics.py write` writes the ignore line, the
names-only example settings file, the startup check, the safe request log, the health address
(servers only), the README and `docs/deploy.md`; the environment file is ignored, a missing
setting stops the app naming the setting, an error with `ana@example.com` leaves the address out
of the log, the health address answers, the README's command runs, the report tool writes one run
line and exits non-zero on a failed run, an adopted project gets proposals and no file, and
`check_plan.py` refuses a first milestone with no slice brief. Invented data only (example.com);
fixtures in `tmp_path`; the only process started is the sample's own module; no network.
"""

from __future__ import annotations

import importlib.util
import io
import os
import re
import shutil
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
AGK = KIT_ROOT / "scripts" / "agk"
sys.path.insert(0, str(AGK))

import basics  # noqa: E402
import check_plan  # noqa: E402
from gates import bom, committed_secrets, environment_settings  # noqa: E402
from test_pins import record, with_lock  # noqa: E402

STACK = "docs/adr/0002-stack-options.md"
LOCAL = "APP_ENV=local\nDATABASE_PATH=local.db\nPORT=8000\n"
NAME_LINE = re.compile(r"^[A-Z][A-Z0-9_]*=(<[^<>]+>)?$")
PACKAGE = {"web-app": "backend", "api-service": "api", "data-pipeline": "job"}


def git(root: Path, *args: str) -> str:
    done = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *args], cwd=root, capture_output=True, text=True, check=False
    )
    return done.stdout


def project(tmp: Path, work_type: str | None = "web-app", mode: str = "init") -> Path:
    root = tmp / "sample"
    (root / "docs" / "adr").mkdir(parents=True)
    shutil.copytree(KIT_ROOT / "config" / "playbooks", root / "config" / "playbooks")
    shutil.copy(KIT_ROOT / "config" / "standards.toml", root / "config")  # brief #1975
    toml = f'default_branch = "main"\nmode = "{mode}"\n'
    if work_type:
        toml += f'\n[delivery]\nwork_type = "{work_type}"\n'
    (root / "agk.toml").write_text(toml, encoding="utf-8")
    (root / STACK).write_text(record(status="Accepted", chosen="Option A"), encoding="utf-8")
    shutil.copyfile(KIT_ROOT / "kit" / "templates" / "gitignore", root / ".gitignore")
    git(root, "init", "-q")
    return root


def written(tmp: Path, work_type: str) -> Path:
    root = project(tmp, work_type)
    assert basics.main(["write", "--root", str(root)]) == 0
    return root


def run_module(root: Path, *args: str, env: str = LOCAL) -> subprocess.CompletedProcess:
    (root / ".env").write_text(env, encoding="utf-8")
    clean = {k: v for k, v in os.environ.items() if k not in ("APP_ENV", "DATABASE_PATH", "PORT")}
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, "-m", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        env=clean,
        timeout=60,
    )


def readme_command(root: Path, label: str) -> list[str]:
    """The bash command of the README line that starts with LABEL, as an argument list."""
    text = (root / "README.md").read_text(encoding="utf-8")
    line = next(ln for ln in text.splitlines() if ln.startswith(label))
    command = re.search(r"`([^`]+)`", line).group(1).split()
    assert command[:2] == ["python3", "-m"], line
    return command[2:]


@pytest.mark.parametrize("work_type", sorted(PACKAGE))
def test_req079_the_environment_file_is_ignored_and_the_example_holds_names_only(
    tmp_path, work_type
):
    """REQ-079 AC3: answer 1 (a) and (b); the `secrets` and `environment-settings` steps pass."""
    root = written(tmp_path, work_type)
    (root / ".env").write_text(LOCAL, encoding="utf-8")
    assert git(root, "check-ignore", ".env").strip() == ".env"
    assert git(root, "check-ignore", ".env.example").strip() == ""
    lines = (root / ".env.example").read_text(encoding="utf-8").splitlines()
    names = [ln for ln in lines if ln.strip() and not ln.startswith("#")]
    assert names and all(NAME_LINE.match(ln) for ln in names), names
    assert b"\r\n" not in (root / ".env.example").read_bytes()
    git(root, "add", "-A")
    playbook = {}
    assert committed_secrets.check(root, playbook) == []
    assert environment_settings.check(root, playbook) == []


def test_req079_the_template_ignore_and_line_end_lines():
    """REQ-079 AC3: answer 1 (a) and answer 5 (LF line ends of the example file)."""
    templates = KIT_ROOT / "kit" / "templates"
    assert ".env" in (templates / "gitignore").read_text(encoding="utf-8").splitlines()
    attributes = (templates / "gitattributes").read_text(encoding="utf-8").splitlines()
    assert ".env.example text eol=lf" in attributes


@pytest.mark.parametrize("work_type", sorted(PACKAGE))
def test_req079_a_missing_setting_stops_the_app_naming_the_setting(tmp_path, work_type):
    """REQ-079 AC3: answer 1 (c) (the startup check names the setting, never a value)."""
    root = written(tmp_path, work_type)
    done = run_module(root, PACKAGE[work_type], "--check", env="APP_ENV=local\nPORT=8000\n")
    assert done.returncode != 0
    assert "DATABASE_PATH" in done.stderr or work_type == "data-pipeline"
    done = run_module(root, PACKAGE[work_type], "--check", env="DATABASE_PATH=local.db\n")
    assert done.returncode != 0 and "APP_ENV" in done.stderr
    assert "local.db" not in done.stderr


@pytest.mark.parametrize("work_type", ["web-app", "api-service"])
def test_req079_the_health_address_answers_and_the_readme_command_runs(tmp_path, work_type):
    """REQ-079 AC3: answer 1 (e) and (f); answer 3 (a web app and an API service)."""
    root = written(tmp_path, work_type)
    done = run_module(root, *readme_command(root, "Check it:"))
    assert done.returncode == 0, done.stderr
    assert '"status": "ok"' in done.stdout and '"database": "ok"' in done.stdout
    assert re.search(r"request_id=\w+ method=GET path=/health status=200", done.stderr)


def test_req079_a_request_id_is_never_read_as_personal_data():
    """REQ-079 AC3: answer 1 (d); brief #1655 (a random hex id was read as a phone number).

    The id stays random and 12 characters long, but is letters only, so the log's own guard
    (`scrub`) never changes it, and the log lines keep the id the user is shown.
    """
    source = KIT_ROOT / "config" / "forms" / "skeleton" / "python" / "common" / "logs.py"
    spec = importlib.util.spec_from_file_location("skeleton_logs_1655", source)
    assert spec and spec.loader
    logs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(logs)
    ids = [logs.new_id() for _ in range(20000)]
    assert all(re.fullmatch(r"[a-z]{12}", one) for one in ids)
    assert all(logs.scrub(one) == one for one in ids)
    assert len(set(ids)) == len(ids)
    assert logs.scrub("call +44 20 7946 0000") == "call <phone>"


@pytest.mark.parametrize("work_type", ["web-app", "api-service"])
def test_req079_an_error_leaves_the_address_out_of_the_log(tmp_path, work_type):
    """REQ-079 AC3: answer 1 (d) (a plain message to the user, the detail only in the log)."""
    root = written(tmp_path, work_type)
    sys.path.insert(0, str(root))
    try:
        app = __import__(f"{PACKAGE[work_type]}.app", fromlist=["make_app"])
        logs = __import__(f"{PACKAGE[work_type]}.logs", fromlist=["setup"])
    finally:
        sys.path.remove(str(root))
    stream = io.StringIO()
    logs.setup(stream)

    def broken(settings, environ):
        raise ValueError("no booking for ana@example.com")

    wsgi = app.make_app({"DATABASE_PATH": str(root / "local.db")}, {"/bookings": broken})
    seen: list[str] = []
    body = b"".join(
        wsgi(
            {
                "PATH_INFO": "/bookings",
                "REQUEST_METHOD": "GET",
                "QUERY_STRING": "who=ana@example.com",
            },
            lambda status, headers: seen.append(status),
        )
    ).decode("utf-8")
    log = stream.getvalue()
    for name in [n for n in sys.modules if n.split(".")[0] == PACKAGE[work_type]]:
        del sys.modules[name]
    assert seen == ["500 Internal Server Error"]
    assert "ana@example.com" not in body and "ValueError" not in body and "request id" in body
    assert "ana@example.com" not in log and "ValueError" in log
    assert re.search(r"request_id=\w+ method=GET path=/bookings status=500", log)


def test_req079_the_report_tool_writes_one_run_line_and_fails_non_zero(tmp_path):
    """REQ-079 AC3: answer 3 (a data or report tool: no health address, one run line, exit code)."""
    root = written(tmp_path, "data-pipeline")
    assert not (root / "job" / "app.py").exists()
    done = run_module(root, *readme_command(root, "Run it:"))
    assert done.returncode == 0, done.stderr
    run_lines = [ln for ln in done.stderr.splitlines() if "run_id=" in ln]
    assert len(run_lines) == 1 and "status=ok" in run_lines[0] and "rows=3" in run_lines[0]
    assert "ana@example.com" not in done.stderr + done.stdout
    done = run_module(root, "job", "samples/missing.csv")
    run_lines = [ln for ln in done.stderr.splitlines() if "run_id=" in ln]
    assert done.returncode == 1 and len(run_lines) == 1 and "status=failed" in run_lines[0]


@pytest.mark.parametrize("work_type", sorted(PACKAGE))
def test_req079_the_readme_and_the_deploy_step(tmp_path, work_type):
    """REQ-079 AC3: answer 1 (f) and (g), answer 2 (a deploy is the person's own act) and `Q-2`."""
    root = written(tmp_path, work_type)
    readme = (root / "README.md").read_text(encoding="utf-8")
    for label in ("Run it:", "Run it (PowerShell):", "Test it:", "Test it (PowerShell):"):
        assert any(ln.startswith(label) for ln in readme.splitlines()), label
    deploy = (root / "docs" / "deploy.md").read_text(encoding="utf-8")
    assert "Where it runs: local only" in deploy
    assert "{{" not in readme + deploy


def test_req079_nothing_is_written_over_an_existing_file(tmp_path):
    """REQ-079 AC3: answer 1 (the foundation never writes over a project's own file)."""
    root = project(tmp_path)
    (root / "README.md").write_text("# My own readme\n", encoding="utf-8")
    assert basics.main(["write", "--root", str(root)]) == 0
    assert (root / "README.md").read_text(encoding="utf-8") == "# My own readme\n"
    assert (root / "docs" / "deploy.md").is_file()


def test_req079_adopt_proposes_each_missing_part_and_writes_nothing(tmp_path, capsys):
    """REQ-079 AC3: answer 4 (`mode = "adopt"`: one plain betterment per missing part)."""
    root = project(tmp_path, mode="adopt")
    before = sorted(p.relative_to(root) for p in root.rglob("*") if ".git" not in p.parts)
    assert basics.main(["write", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    after = sorted(p.relative_to(root) for p in root.rglob("*") if ".git" not in p.parts)
    assert before == after
    assert "Your project has no health check. Shall I add one? Yes (recommended) · later" in out


def test_req079_a_tracked_environment_file_is_named_never_removed(tmp_path, capsys):
    """REQ-079 AC3: `Q-1` (a tracked environment file is named to the person, never removed)."""
    root = project(tmp_path)
    (root / ".env").write_text(LOCAL, encoding="utf-8")
    git(root, "add", "-f", ".env")
    assert basics.main(["write", "--root", str(root)]) == 0
    assert "a tracked environment file (path class: .env)" in capsys.readouterr().out
    assert git(root, "ls-files", ".env").strip() == ".env"


def test_req079_no_work_type_and_other_shapes_are_said_plainly(tmp_path, capsys):
    """REQ-079 AC3: answer 4 (`[delivery] work_type` picks the shape's parts)."""
    root = project(tmp_path, work_type=None)
    assert basics.main(["write", "--root", str(root)]) == 0
    assert capsys.readouterr().out.strip() == "basics: not run: no work type (setting: work_type)"
    assert not (root / "README.md").exists()
    other = project(tmp_path / "other", work_type="rag-app")
    assert basics.main(["write", "--root", str(other)]) == 0
    out = capsys.readouterr().out
    assert "not written: basics: no skeleton for this work type yet (setting: work_type)" in out
    assert "wrote .gitignore" not in out and not (other / "README.md").exists()


# --- check_plan: the first milestone ends with one working slice ----------------------------------


def brief_file(root: Path, key: str, milestone: str, *lines: str) -> None:
    body = "\n".join([f"# {key}", "", f"Milestone: {milestone}", *lines]) + "\n"
    (root / f"docs/plan/briefs/{milestone}").mkdir(parents=True, exist_ok=True)
    (root / f"docs/plan/briefs/{milestone}/{key}.md").write_text(body, encoding="utf-8")


def plan_root(tmp_path: Path, work_type: str | None = "web-app") -> Path:
    root = project(tmp_path, work_type)
    (root / "docs/plan").mkdir(parents=True, exist_ok=True)
    (root / "docs/plan/milestones.md").write_text(
        "# Milestones\n\n### M1 Foundation\n\n### M2 Orders\n", encoding="utf-8"
    )
    return root


def test_req079_check_plan_refuses_a_first_milestone_without_a_slice_brief(tmp_path):
    """REQ-079 AC3: answer 2 (`check_plan.py` refuses an `M1` with no slice brief)."""
    root = plan_root(tmp_path)
    brief_file(root, "B1", "M1", "Kind: foundation")
    brief_file(root, "B2", "M2", "Depends-on: B1")
    assert check_plan.slice_brief_problems(root) == [
        "SPEC-0072 rule 4: docs/plan/briefs: the first milestone has no Kind: slice brief"
        " after the foundation (setting: work_type)"
    ]


def test_req079_check_plan_accepts_a_slice_brief_after_the_foundation(tmp_path):
    """REQ-079 AC3: answer 2 (the foundation brief and one first-slice brief in `M1`)."""
    root = plan_root(tmp_path)
    brief_file(root, "B1", "M1", "Kind: foundation")
    brief_file(root, "B2", "M1", "Depends-on: B1", "Kind: slice")
    assert check_plan.slice_brief_problems(root) == []
    assert check_plan.foundation_problems(root) == []


def test_req079_check_plan_holds_nothing_without_a_work_type_or_a_foundation(tmp_path):
    """REQ-079 AC3: answer 2 (only a work-type plan with its foundation brief is read)."""
    root = plan_root(tmp_path, work_type=None)
    brief_file(root, "B2", "M1")
    assert check_plan.slice_brief_problems(root) == []
    assert check_plan.slice_brief_problems(plan_root(tmp_path / "empty")) == []


def test_req079_render_writes_the_kind_line_of_the_slice_brief():
    """REQ-079 AC3: answer 2 (`plan-intake` proposes the first slice; render writes it)."""
    import plan_intake
    from test_foundation_kind import foundation_plan

    data = foundation_plan()
    data["briefs"][1]["slice"] = True
    assert "\nKind: slice\n" in plan_intake.brief_text(data, data["briefs"][1])
    assert "Kind: slice" not in plan_intake.brief_text(data, data["briefs"][0])


def pack_entry() -> dict:
    """The `python-pyproject` entry (brief #1683), from the stack file since brief #1975."""
    import check_playbooks

    packs = check_playbooks.standards_file(KIT_ROOT)[0]
    return next(e for e in packs if e["stack"] == "python-pyproject")


@pytest.mark.parametrize("own", [False, True])
@pytest.mark.parametrize("crlf", [False, True])
@pytest.mark.parametrize("work_type", sorted(PACKAGE))
def test_req079_the_written_skeleton_passes_the_standards_pack(tmp_path, work_type, crlf, own):
    """REQ-079 AC4: brief #1683 answers 1, 3 and 4: each shape the foundation writes, with the
    stack's `pyproject.toml`, passes `python_pack.run` with no failure line; with
    `project_lint_paths` set or unset, and with Windows line ends."""
    from gates import python_pack

    root = written(tmp_path, work_type)
    stack = KIT_ROOT / "kit" / "templates" / "stacks" / "python-pyproject" / "pyproject.toml"
    text = stack.read_text(encoding="utf-8").replace("{{project}}", "sample")
    (root / "pyproject.toml").write_text(text, encoding="utf-8")
    if own:
        toml = (root / "agk.toml").read_text(encoding="utf-8")
        line = f'project_lint_paths = ["{PACKAGE[work_type]}/**"]\n'
        (root / "agk.toml").write_text(line + toml, encoding="utf-8")
    found = python_pack.files(root, python_pack.patterns(root))
    assert {rel.split("/")[0] for rel, _ in found} == {PACKAGE[work_type]}
    if crlf:
        for rel, _ in found:
            path = root / rel
            path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    steps = python_pack.run(root, pack_entry())
    assert [s for s, _ in steps] == ["floor", "lint", "format", "type"]
    assert [line for _, lines in steps for line in lines] == []


@pytest.fixture(autouse=True)
def _no_bill(monkeypatch: pytest.MonkeyPatch) -> None:
    """Brief #1776: the skeleton's new lock would start the `bom` step, which it never ran (it had
    no lock) and which needs an installed kit's files; the step has its own tests."""
    monkeypatch.setattr(bom, "applies", lambda _root: False)


def with_pack(tmp: Path, lines: str = "") -> Path:
    """An API service's written skeleton with the stack's `pyproject.toml`, committed, and LINES
    at the top of its `agk.toml`."""
    root = written(tmp, "api-service")
    stack = KIT_ROOT / "kit" / "templates" / "stacks" / "python-pyproject" / "pyproject.toml"
    text = stack.read_text(encoding="utf-8").replace("{{project}}", "sample")
    (root / "pyproject.toml").write_text(text, encoding="utf-8")
    with_lock(root)  # brief #1776: the pins step reads the lock
    toml = (root / "agk.toml").read_text(encoding="utf-8")
    (root / "agk.toml").write_text(lines + toml, encoding="utf-8")
    git(root, "add", "-A")
    git(root, "-c", "user.name=a", "-c", "user.email=a@example.com", "commit", "-qm", "skeleton")
    return root


@pytest.mark.parametrize(
    "lines",
    [
        'execution = "hosted"\n',
        'execution = "local"\n',
        'review_mode = "solo"\n',
        'review_mode = "team"\n',
        'pr_mode = "strict"\n',
        'pr_mode = "flow"\n',
    ],
)
def test_req079_the_skeleton_passes_the_pack_under_each_setting(tmp_path, capsys, lines):
    """REQ-079 AC4: brief #1683 answer 3: `execution`, `review_mode` and `pr_mode` give the same
    pack result, the gate runner's `ok standards python-pyproject`."""
    import run_gates

    root = with_pack(tmp_path, lines)
    code = run_gates.main(["--root", str(root)])
    out = capsys.readouterr()
    assert code == 0, out.out + out.err
    assert "ok standards python-pyproject" in out.out.splitlines()


def test_req079_the_personal_sidecar_runs_the_same_pack_over_the_skeleton(tmp_path, monkeypatch):
    """REQ-079 AC4: brief #1683 answer 3 (personal mode): the sidecar's floor runs the same pack
    on the head tree, and the skeleton passes it."""
    import personal
    from gates import python_pack

    runs: list[list] = []
    real = python_pack.run
    monkeypatch.setattr(python_pack, "run", lambda *a, **k: runs.append(real(*a, **k)) or runs[-1])
    root = with_pack(tmp_path)
    sidecar = tmp_path / "sidecar"
    sidecar.mkdir()
    head = git(root, "rev-parse", "HEAD").strip()
    ok, line = personal.gates_step(root, sidecar, head, head)
    assert ok, line
    assert line.startswith("floor: gates ok")
    assert len(runs) == 1 and [x for _, lines in runs[0] for x in lines] == []


# --- brief #1910 (ADR-0792): one first-milestone rule, validate holds render's brief refusals ----

FIRST_SLICE = (
    "rule 5: briefs: the first milestone has no slice brief after the foundation"
    " (setting: work_type)"
)


def _intake():
    import plan_intake
    import test_foundation_kind as kind
    import test_plan_intake as intake

    return plan_intake, kind, intake


def _intake_root(tmp: Path, work_type: str | None = "web-app") -> Path:
    plan_intake, kind, intake = _intake()
    root = tmp / "repo"
    intake.write(root, "scripts/agk/guard.py", "# the data guard (a placeholder of the fixture)\n")
    intake.write(root, ".claude/hooks/data_guard.py", "# the read hook (a placeholder)\n")
    intake.write(root, intake.SOW, intake.SOW_TEXT)
    intake.write(root, intake.PRD, intake.PRD_TEXT)
    template = (KIT_ROOT / "docs/specs/TEMPLATE.md").read_text("utf-8")
    intake.write(root, "docs/specs/TEMPLATE.md", template)
    if work_type:
        toml = f'default_branch = "main"\n\n[delivery]\nwork_type = "{work_type}"\n'
        intake.write(root, "agk.toml", toml)
        own = KIT_ROOT / "config" / "playbooks" / f"{work_type}.toml"
        intake.write(root, f"config/playbooks/{work_type}.toml", own.read_text("utf-8"))
    return root


def _plan(*briefs: tuple[str, str, dict]) -> dict:
    """A proposals file with milestones M1 and M2 and the briefs (key, milestone, extra fields)."""
    _, _, intake = _intake()
    data = intake.good()
    second = dict(data["milestones"][0], id="M2", target=None)
    data["milestones"] = [data["milestones"][0], second]
    data["briefs"] = [dict(intake.BRIEF, key=k, milestone=m) | extra for k, m, extra in briefs]
    return data


FOUNDATION_ONLY = (("B1", "M1", {"foundation": True}), ("B2", "M2", {"depends_on": ["B1"]}))
WITH_SLICE = (*FOUNDATION_ONLY, ("B3", "M1", {"depends_on": ["B1"], "slice": True}))
SLICE_IN_M2 = (FOUNDATION_ONLY[0], ("B2", "M2", {"depends_on": ["B1"], "slice": True}))


def test_req079_validate_refuses_a_first_milestone_with_only_the_foundation(tmp_path, capsys):
    """REQ-079 AC3: brief #1910 answers 1, 2 and 7 (validate holds check_plan's slice rule; render
    refuses the same plan with the same line before it writes anything)."""
    plan_intake, _, intake = _intake()
    root = _intake_root(tmp_path)
    intake.refused(root, _plan(*FOUNDATION_ONLY), capsys, FIRST_SLICE)
    path = root.parent / "proposals.json"
    assert plan_intake.main(["render", "--proposals", str(path), "--root", str(root)]) == 1
    assert FIRST_SLICE in capsys.readouterr().out
    assert not (root / "docs" / "plan").exists()


def test_req079_validate_accepts_a_slice_brief_after_the_foundation(tmp_path, capsys):
    """REQ-079 AC3: brief #1910 answer 7 (an `M1` brief `"slice": true` depending on the
    foundation passes, as before)."""
    _, _, intake = _intake()
    code, out = intake.validate(_intake_root(tmp_path), _plan(*WITH_SLICE), capsys)
    assert (code, out.strip()) == (0, "ok proposals"), out


def test_req079_validate_refuses_a_slice_brief_in_a_later_milestone_only(tmp_path, capsys):
    """REQ-079 AC3: brief #1910 answer 6 (the slice brief in `M2` only is refused)."""
    _, _, intake = _intake()
    intake.refused(_intake_root(tmp_path), _plan(*SLICE_IN_M2), capsys, FIRST_SLICE)


PARITY = {
    "no-work-type": (None, (("B1", "M1", {}), ("B2", "M2", {"depends_on": ["B1"]}))),
    "foundation-only": ("web-app", FOUNDATION_ONLY),
    "foundation-and-slice": ("web-app", WITH_SLICE),
    "slice-in-m2": ("web-app", SLICE_IN_M2),
    "no-foundation": ("web-app", (("B1", "M1", {}), ("B2", "M2", {"depends_on": ["B1"]}))),
    "two-foundations": (
        "web-app",
        (
            ("B1", "M1", {"foundation": True}),
            ("B2", "M1", {"foundation": True, "depends_on": ["B1"]}),
            ("B3", "M1", {"depends_on": ["B1"], "slice": True}),
            ("B4", "M2", {"depends_on": ["B1"]}),
        ),
    ),
}


@pytest.mark.parametrize("name", sorted(PARITY))
def test_req079_validate_and_check_plan_give_one_verdict_on_the_rendered_plan(
    tmp_path, capsys, monkeypatch, name
):
    """REQ-079 AC3: brief #1910 answers 7 and 8 (the parity test: validate's verdict on the
    first-milestone rules equals check_plan's on the files render writes, rendered with the rule
    switched off so both readers judge the same plan)."""
    plan_intake, _, _ = _intake()
    work_type, briefs = PARITY[name]
    root, data = _intake_root(tmp_path, work_type), _plan(*briefs)
    refused_by_validate = plan_intake.foundation_problems(root, data)
    path = root.parent / "proposals.json"
    path.write_text(__import__("json").dumps(data), encoding="utf-8")
    monkeypatch.setattr(plan_intake, "foundation_problems", lambda *_: [])
    code = plan_intake.main(["render", "--proposals", str(path), "--root", str(root)])
    assert code == 0, capsys.readouterr().out
    refused_by_check = check_plan.foundation_problems(root) + check_plan.slice_brief_problems(root)
    assert bool(refused_by_validate) == bool(refused_by_check), (
        refused_by_validate,
        refused_by_check,
    )
    assert bool(refused_by_validate) == (name not in ("no-work-type", "foundation-and-slice"))


@pytest.mark.parametrize("work_type", sorted(__import__("playbook_format").WORK_TYPES))
def test_req079_each_shipped_work_type_holds_the_same_first_milestone_rule(
    tmp_path, capsys, work_type
):
    """REQ-079 AC3: brief #1910 answer 5 (the value of `[delivery] work_type` is not read; each
    declarable work type, as `default.toml` is the fallback playbook and no `work_type` value)."""
    _, _, intake = _intake()
    root = _intake_root(tmp_path, work_type)
    intake.refused(root, _plan(*FOUNDATION_ONLY), capsys, FIRST_SLICE)
    code, out = intake.validate(root, _plan(*WITH_SLICE), capsys)
    assert (code, out.strip()) == (0, "ok proposals"), out


def test_req079_the_shared_rule_returns_each_code():
    """REQ-079 AC3: brief #1910 answer 1 (`first_milestone_problems`, called directly)."""
    rule = check_plan.first_milestone_problems
    found, sliced = {"foundation"}, {"slice"}
    base = [("B1", "M1", found, []), ("B2", "M1", sliced, ["B1"])]
    assert rule("web-app", "M1", base) == []
    assert rule(None, "M1", base) == [("no-work-type", "B1")]
    assert rule(None, "M1", base[1:]) == []
    assert rule("web-app", "M1", []) == []
    assert rule("web-app", "M1", base[1:]) == [("no-foundation", None)]
    assert rule("web-app", "M1", [base[0], ("B2", "M1", found | sliced, ["B1"])]) == [
        ("many-foundations", None)
    ]
    assert rule("web-app", "M2", base) == [("not-first", "B1")]
    assert rule("web-app", None, base) == []
    assert rule("web-app", "M1", [base[0], ("B2", "M1", sliced, [])]) == [
        ("before-foundation", "B2")
    ]
    assert rule("web-app", "M1", [base[0], ("B2", "M2", sliced, ["B1"])]) == [("no-slice", None)]


@pytest.mark.parametrize(
    "change, line",
    [
        (lambda b: b.update(advances=[]), "rule 7: briefs B2: advances is empty"),
        (lambda b: b.update(touches=[]), "rule 7: briefs B2: touches is empty"),
        (lambda b: b.update(key="B/2"), "rule 7: briefs B/2: the key is not a file name"),
        (
            lambda b: b.update(title="t" * 301),
            "rule 7: briefs B2: the title is over 300 characters",
        ),
    ],
    ids=["advances", "touches", "key", "title"],
)
def test_req079_validate_holds_renders_brief_refusals(tmp_path, capsys, change, line):
    """REQ-079 AC3: brief #1910 answer 3 (validate prints render's `rule 7:` brief lines, once)."""
    _, _, intake = _intake()
    data = _plan(*WITH_SLICE)
    change(data["briefs"][1])
    out = intake.refused(_intake_root(tmp_path), data, capsys, line)
    assert out.count(line) == 1


def test_req079_validate_still_accepts_a_requirement_with_no_milestone(tmp_path, capsys):
    """REQ-079 AC3: brief #1910 answer 3 and `Q-PS-2` (the openspec draft state stays render's)."""
    _, _, intake = _intake()
    data = _plan(*WITH_SLICE)
    data["requirements"][0]["milestone"] = None
    code, out = intake.validate(_intake_root(tmp_path), data, capsys)
    assert (code, out.strip()) == (0, "ok proposals"), out
