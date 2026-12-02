"""/agk:setup's mobile part: Java, the Android SDK, emulators from the device list and Maestro
(brief #2185, SPEC-0065 rule 2, SPEC-0055 rule 4, ADR-0907; REQ-072).

A fake machine read (`--machine FILE` with a `mobile` part), saved GitHub answers and a stub
runner; no network, no model, no install. Invented names of example.com only.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))
_spec = importlib.util.spec_from_file_location("agk_setup_mobile", SCRIPTS / "setup.py")
setup = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(setup)

SKILL = ROOT / "skills" / "setup" / "SKILL.md"
TOOLS = {"python": "3.12.1", "git": "2.43.0", "gh": "2.50.0", "claude": "2.1.0", "node": "20.11.0",
         "gitleaks": "8.30.1", "make": "4.3", "ruff": "0.17.4", "pytest": "9.2.0"}  # brief #2298
MOBILE_TOML = 'review_mode = "solo"\n\n[delivery]\nwork_type = "mobile"\n'
MATRIX = """# Device matrix

| id | platform | size | OS version | kind |
| --- | --- | --- | --- | --- |
| small | android | small phone | 14 | emulator |
| large | android | large phone | 15 | emulator |
| phone | ios | iPhone 15 | 17 | simulator |
| real | android | example tablet | 13 | device |
"""


@pytest.fixture(autouse=True)
def no_real_sdk(tmp_path, monkeypatch):
    """No Android SDK of the machine running the tests is found (a CI runner may have one)."""
    for name in ("ANDROID_HOME", "ANDROID_SDK_ROOT", "LOCALAPPDATA"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    which = setup.shutil.which
    monkeypatch.setattr(setup.shutil, "which",
                        lambda n, *a, **k: None if n in setup.SDK_TOOLS else which(n, *a, **k))


def bare() -> dict:
    """A machine with no mobile tool at all."""
    return {
        "java": None, "sdkmanager": False, "studio": False, "packages": [], "avds": [],
        "maestro": None, "kvm": True, "xcode": False, "ios_runtime": False, "test_env": [],
    }  # fmt: skip


def ready() -> dict:
    """A machine with every mobile tool, both AVDs and the test name already set."""
    return bare() | {
        "java": "17.0.9", "sdkmanager": True, "packages": list(setup.SDK_PACKAGES),
        "avds": ["agk-small", "agk-large"], "maestro": "1.39.0", "test_env": ["emulator"],
    }  # fmt: skip


def machine(mobile: dict | None = None, **over) -> dict:
    found = {
        "os": "Linux", "os_version": "6.1", "wsl": "absent", "memory_total_gb": 16,
        "memory_available_gb": 12, "cores": 8, "disk_free_gb": 100, "admin": False,
        "tools": dict(TOOLS, podman="4.9.3", docker=None), "winget": "absent",
        "proxy": "none", "remote": "example-org/example-project",
        "mobile": bare() if mobile is None else mobile,
    }  # fmt: skip
    return found | over


def project(tmp_path: Path, toml: str = MOBILE_TOML, matrix: str | None = MATRIX) -> Path:
    (tmp_path / "agk.toml").write_text(toml, encoding="utf-8")
    if matrix is not None:
        (tmp_path / "docs" / "test").mkdir(parents=True)
        (tmp_path / "docs" / "test" / "device-matrix.md").write_text(matrix, encoding="utf-8")
    return tmp_path


def run(tmp_path, capsys, monkeypatch, form="plan", fake=None, extra=(), code_of=None):
    calls: list[list[str]] = []

    def stub(args, cwd):
        calls.append(list(args))
        return code_of(args) if code_of else 0

    monkeypatch.setattr(setup, "run_cmd", stub)
    m, g = tmp_path.parent / "machine.json", tmp_path.parent / "github.json"
    m.write_text(json.dumps(fake or machine()), encoding="utf-8")
    g.write_text(json.dumps({"lease": "free", "running": 0}), encoding="utf-8")
    args = [form, "--machine", str(m), "--github", str(g), "--root", str(tmp_path), *extra]
    code = setup.main(args)
    return code, capsys.readouterr().out, calls


def steps(out: str) -> dict:
    return {s["step"]: s for s in json.loads(out)["steps"]}


def test_ac1_a_mobile_plan_lists_only_the_missing_tools(tmp_path, capsys, monkeypatch):
    """REQ-072 AC1: brief #2185 answers 1 and 2: each missing tool waits with its size."""
    root = project(tmp_path)
    have = bare() | {"java": "17.0.2", "maestro": "1.39.0"}
    code, out, calls = run(root, capsys, monkeypatch, fake=machine(have), extra=["--json"])
    found = steps(out)
    assert code == 0 and calls == []
    assert found["java"]["result"] == "skipped" and found["maestro"]["result"] == "skipped"
    for name in ("android_sdk", "platform-tools", "emulator", "system_image"):
        assert found[name]["result"] == "waiting", name
        assert re.search(r"\d+ (MB|GB)", found[name]["note"]), name
    assert {"java", "maestro"}.isdisjoint(json.loads(out)["pending"])
    code, text, _ = run(root, capsys, monkeypatch, fake=machine(have))
    plan = text.split("\n\n")[0].splitlines()
    assert len(plan) <= 9 and any("android_sdk" in ln for ln in plan)
    assert any("download about" in ln for ln in plan)


def test_ac1_a_machine_with_every_tool_lists_none(tmp_path, capsys, monkeypatch):
    """REQ-072 AC1: brief #2185 answer 2: a ready machine has no mobile row waiting."""
    root = project(tmp_path)
    code, out, _ = run(root, capsys, monkeypatch, fake=machine(ready()), extra=["--json"])
    table = json.loads(out)
    mobile = [s for s in table["steps"] if s["step"] in setup.MOBILE_STEPS or
              s["step"].startswith("avd ")]  # fmt: skip
    assert code == 0 and mobile and all(s["result"] == "skipped" for s in mobile)
    assert table["pending"] == []


def test_ac1_another_work_type_adds_no_mobile_row(tmp_path, capsys, monkeypatch):
    """REQ-072 AC1: brief #2185 answer 6: any work type but mobile adds nothing."""
    root = project(tmp_path, toml='review_mode = "solo"\n[delivery]\nwork_type = "web-app"\n')
    code, out, _ = run(root, capsys, monkeypatch, extra=["--json"])
    names = set(steps(out))
    assert code == 0 and not names & set(setup.MOBILE_STEPS)
    assert not [n for n in names if n.startswith("avd ")]


def test_ac1_the_avd_names_follow_the_device_list(tmp_path, capsys, monkeypatch):
    """REQ-072 AC1: brief #2185 answer 3: one AVD per Android emulator row, `agk-<id>`."""
    root = project(tmp_path)
    code, out, _ = run(root, capsys, monkeypatch, extra=["--json"])
    avds = [n for n in steps(out) if n.startswith("avd ")]
    assert avds == ["avd agk-small", "avd agk-large"]
    assert setup.matrix_avds(root) == [("agk-small", "small phone"), ("agk-large", "large phone")]


def test_ac1_no_device_list_is_said_and_no_avd_is_planned(tmp_path, capsys, monkeypatch):
    """REQ-072 AC1: brief #2185 answer 3: without the device list one row says so."""
    root = project(tmp_path, matrix=None)
    _, out, _ = run(root, capsys, monkeypatch, extra=["--json"])
    found = steps(out)
    assert found["device_list"]["result"] == "waiting"
    assert "docs/test/device-matrix.md" in found["device_list"]["note"]
    assert not [n for n in found if n.startswith("avd ")]


def test_ac1_no_virtualisation_gets_no_avd_and_the_reason(tmp_path, capsys, monkeypatch):
    """REQ-072 AC1: brief #2185 answers 6 and 7: Linux without KVM: the emulator cannot start."""
    root = project(tmp_path)
    _, out, _ = run(root, capsys, monkeypatch, fake=machine(bare() | {"kvm": False}),
                    extra=["--json"])  # fmt: skip
    found = steps(out)
    assert found["virtualisation"]["result"] == "waiting"
    assert "not run" in found["virtualisation"]["note"]
    assert all("virtualisation" in s["note"] for n, s in found.items() if n.startswith("avd "))


def test_ac1_too_little_disk_is_said_before_anything_installs(tmp_path, capsys, monkeypatch):
    """REQ-072 AC1: brief #2185 answer 7: not enough disk is said, and the mobile form stops."""
    root = project(tmp_path)
    fake = machine(disk_free_gb=3)
    _, out, _ = run(root, capsys, monkeypatch, fake=fake, extra=["--json"])
    assert steps(out)["disk"]["result"] == "waiting"
    code, text, calls = run(root, capsys, monkeypatch, form="mobile", fake=fake, extra=["--yes"])
    assert code == 1 and calls == [] and "disk" in text


def test_ac1_wsl_is_told_the_device_level_runs_from_windows(tmp_path, capsys, monkeypatch):
    """REQ-072 AC1: brief #2185 answer 6: inside WSL the emulator runs on the Windows host."""
    root = project(tmp_path)
    _, out, _ = run(root, capsys, monkeypatch, fake=machine(wsl="inside WSL 2"), extra=["--json"])
    found = steps(out)
    assert "Windows" in found["emulator_host"]["note"]
    assert not [n for n in found if n.startswith("avd ")] and "java" not in found


def test_ac1_windows_plans_say_the_emulator_runs_on_the_host(tmp_path, capsys, monkeypatch):
    """REQ-072 AC1: brief #2185 answer 6: on Windows the JDK comes by winget, on the host."""
    root = project(tmp_path)
    fake = machine(os="Windows", winget="allowed", admin=True)
    _, out, _ = run(root, capsys, monkeypatch, fake=fake, extra=["--json"])
    assert "Windows host" in steps(out)["java"]["note"]
    code, _, calls = run(root, capsys, monkeypatch, form="mobile", fake=fake, extra=["--yes"])
    assert ["winget", "install", "--id", setup.MOBILE_ROUTES["Windows"]["java"]] == calls[0][:4]


def test_ac1_macos_adds_xcode_and_the_ios_simulator_when_ios_is_built(
    tmp_path, capsys, monkeypatch
):
    """REQ-072 AC1: brief #2185 answer 6: macOS also checks Xcode and an iOS runtime."""
    root = project(tmp_path)
    fake = machine(os="Darwin")
    _, out, _ = run(root, capsys, monkeypatch, fake=fake, extra=["--json"])
    assert "xcode" in steps(out) and "ios_runtime" not in steps(out)
    (root / "ios").mkdir()
    _, out, _ = run(root, capsys, monkeypatch, fake=fake, extra=["--json"])
    assert steps(out)["ios_runtime"]["result"] == "waiting"


def test_ac1_the_mobile_form_installs_nothing_without_a_yes(tmp_path, capsys, monkeypatch):
    """REQ-072 AC1: SPEC-0065 rule 2: nothing runs without the person's yes."""
    root = project(tmp_path)
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    monkeypatch.setenv("HOME", str(home))
    code, text, calls = run(root, capsys, monkeypatch, form="mobile")
    assert code == 1 and calls == [] and "--yes" in text
    assert list(home.iterdir()) == []


def test_ac1_after_the_yes_it_installs_creates_the_avds_and_sets_the_name(
    tmp_path, capsys, monkeypatch
):
    """REQ-072 AC1: brief #2185 answers 3 and 4: the AVDs are made, none started; the profile
    line is written and recorded."""
    root = project(tmp_path)
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(setup.wsl, "git", lambda r, *a: str(root / ".git") if a else None)
    have = bare() | {"java": "17.0.9", "sdkmanager": True, "maestro": "1.39.0"}
    code, text, calls = run(root, capsys, monkeypatch, form="mobile", fake=machine(have),
                            extra=["--yes", "--json"])  # fmt: skip
    table = json.loads(text)
    assert code == 0, table
    assert ["sdkmanager", "--install", *setup.SDK_PACKAGES] in calls
    made = [c for c in calls if c[:3] == ["avdmanager", "create", "avd"]]
    assert [c[c.index("-n") + 1] for c in made] == ["agk-small", "agk-large"]
    assert not [c for c in calls if c and c[0] == "emulator"]  # none started
    profile = (home / ".profile").read_text(encoding="utf-8")
    assert setup.PROFILE_LINE in profile
    record = json.loads((root / ".git" / "agk" / "setup.json").read_text(encoding="utf-8"))
    assert record["avds"] == ["agk-small", "agk-large"]
    assert record["profile"] == [str(home / ".profile")]
    assert record["packages"] == list(setup.SDK_PACKAGES)


def test_ac8_back_removes_the_avds_and_the_profile_line_and_lists_the_packages(
    tmp_path, capsys, monkeypatch
):
    """REQ-072 AC8: brief #2185 answer 5: back deletes the AVDs and the profile line it made;
    SDK packages are listed for the person, never removed."""
    root = project(tmp_path)
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    profile = home / ".profile"
    profile.write_text(f"export EXAMPLE=1\n{setup.PROFILE_LINE}\n", encoding="utf-8")
    (root / ".git" / "agk").mkdir(parents=True)
    (root / ".git" / "agk" / "setup.json").write_text(json.dumps({
        "tasks": [], "settings": [], "avds": ["agk-small"], "profile": [str(profile)],
        "packages": list(setup.SDK_PACKAGES)}), encoding="utf-8")  # fmt: skip
    monkeypatch.setattr(setup.wsl, "git", lambda r, *a: str(root / ".git") if a else None)
    code, text, calls = run(root, capsys, monkeypatch, form="back", extra=["--yes"])
    assert code == 0, text
    assert ["avdmanager", "delete", "avd", "-n", "agk-small"] in calls
    assert not [c for c in calls if "--uninstall" in c]
    assert profile.read_text(encoding="utf-8") == "export EXAMPLE=1\n"
    assert all(p in text for p in setup.SDK_PACKAGES)
    record = json.loads((root / ".git" / "agk" / "setup.json").read_text(encoding="utf-8"))
    assert record["avds"] == [] and record["profile"] == []


ENV_LIST = re.compile(r"^\s*env\s*=\s*\[([^\]]*)\]", re.M)


def test_ac1_every_test_environment_a_level_names_has_a_setup_step():
    """REQ-072 AC1: brief #2185 answer 8: the class stays closed: each `env` name the kit's
    playbooks, templates or foundation give a level is one a setup step provides."""
    assert {"emulator", "simulator"} <= set(setup.ENV_STEPS)
    assert set(setup.ENV_STEPS.values()) <= set(setup.MOBILE_STEPS)
    names: set[str] = set()
    for path in [*(ROOT / "config" / "playbooks").glob("*.toml"),
                 *(ROOT / "kit" / "templates").rglob("*.toml"), SCRIPTS / "basics.py"]:  # fmt: skip
        text = path.read_text(encoding="utf-8")
        for found in ENV_LIST.findall(text):
            names |= set(re.findall(r'"([a-z][a-z0-9_-]*)"', found))
    for path in (ROOT / "config" / "playbooks").glob("*.toml"):
        tomllib.loads(path.read_text(encoding="utf-8"))  # each still reads
    assert names <= set(setup.ENV_STEPS), sorted(names - set(setup.ENV_STEPS))


def test_ac1_the_skill_names_the_mobile_form():
    """REQ-072 AC1: brief #2185: the setup skill shows the mobile step and its yes."""
    text = SKILL.read_text(encoding="utf-8")
    assert "setup.py\" mobile" in text and "mobile --yes" in text
    assert "AGK_TEST_ENV" in text


@pytest.mark.parametrize("text", ["17.0.9", 'openjdk version "17.0.9" 2023-10-17', "21",
                                  'Picked up JAVA_TOOL_OPTIONS: -Dexample=127.0.0.1\n'
                                  'openjdk version "21.0.2" 2024-01-16'])
def test_ac1_java_17_or_newer_is_met(text):
    """REQ-072 AC1: brief #2185 answer 1: a JDK of at least 17 is met."""
    assert setup.java_met(setup.java_of(text))


@pytest.mark.parametrize("text", ['java version "1.8.0_391"', "Picked up OPTIONS: -Dx=127.0.0.1"])
def test_ac1_an_old_or_unread_java_is_not_met(text):
    """REQ-072 AC1: brief #2185 answer 1: Java 8, or a notice with no version, is not met."""
    assert not setup.java_met(setup.java_of(text))


def test_ac8_back_deletes_the_avds_with_the_sdk_tool_it_found(tmp_path, capsys, monkeypatch):
    """REQ-072 AC8: brief #2185 answer 5: with avdmanager only under ANDROID_HOME (not on the
    PATH), back deletes the AVDs with that same tool."""
    root = project(tmp_path)
    sdk = tmp_path / "sdk"
    tool = sdk / "cmdline-tools" / "latest" / "bin" / "avdmanager"
    tool.parent.mkdir(parents=True)
    tool.write_text("example\n", encoding="utf-8")
    monkeypatch.setenv("ANDROID_HOME", str(sdk))
    monkeypatch.setattr(setup.shutil, "which", lambda *a, **k: None)
    (root / ".git" / "agk").mkdir(parents=True)
    (root / ".git" / "agk" / "setup.json").write_text(json.dumps({
        "tasks": [], "settings": [], "avds": ["agk-small"]}), encoding="utf-8")  # fmt: skip
    monkeypatch.setattr(setup.wsl, "git", lambda r, *a: str(root / ".git") if a else None)
    code, text, calls = run(root, capsys, monkeypatch, form="back", extra=["--yes"])
    assert code == 0, text
    assert [str(tool), "delete", "avd", "-n", "agk-small"] in calls
    record = json.loads((root / ".git" / "agk" / "setup.json").read_text(encoding="utf-8"))
    assert record["avds"] == []


@pytest.mark.parametrize("before", [["example"], []])
def test_ac8_back_on_windows_restores_the_names_the_person_had(
    tmp_path, capsys, monkeypatch, before
):
    """REQ-072 AC8: brief #2185 answer 5: setx appended emulator to the person's own names;
    back sets those names again, and deletes the variable only when there were none."""
    root = project(tmp_path)
    monkeypatch.setattr(setup.wsl, "git", lambda r, *a: str(root / ".git") if a else None)
    fake = machine(ready() | {"test_env": before}, os="Windows", winget="allowed", admin=True)
    code, text, calls = run(root, capsys, monkeypatch, form="mobile", fake=fake,
                            extra=["--yes"])  # fmt: skip
    assert code == 0, text
    assert ["setx", "AGK_TEST_ENV", ",".join([*before, "emulator"])] in calls
    record = json.loads((root / ".git" / "agk" / "setup.json").read_text(encoding="utf-8"))
    assert record["profile"] == [setup.WINDOWS_ENV]
    code, text, calls = run(root, capsys, monkeypatch, form="back", extra=["--yes"])
    assert code == 0, text
    delete = ["reg", "delete", r"HKCU\Environment", "/v", "AGK_TEST_ENV", "/f"]
    if before:
        assert ["setx", "AGK_TEST_ENV", "example"] in calls and delete not in calls
    else:
        assert delete in calls and not [c for c in calls if c[:1] == ["setx"]]
    record = json.loads((root / ".git" / "agk" / "setup.json").read_text(encoding="utf-8"))
    assert record["profile"] == [] and record.get("env_before", []) == []
