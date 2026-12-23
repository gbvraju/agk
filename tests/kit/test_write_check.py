"""Tests of the write hook (brief #2584, ADR-1052). REQ-007.

`.claude/hooks/write_check.py` runs on `PostToolUse` for a file a session writes: the one-file
modes of `check_neutrality.py` and `check_licence_notice.py` (`--file PATH`), the finding fed back
to the session, never a value; `[flow] write_check` is `"on"` (the default) or `"off"`. Every
repository here is a temporary one with invented data; no test reaches a network.
"""

from __future__ import annotations

import json
import os
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / ".claude" / "hooks" / "write_check.py"
sys.path.insert(0, str(ROOT / "scripts" / "agk"))

import governance_map  # noqa: E402

import config  # noqa: E402

LISTED = "Zorblaxcorp"  # an invented word of the neutrality list
HEADER = (
    "# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula\n"
    "# SPDX-License-Identifier: LicenseRef-AGK-Proprietary\n"
    "# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the "
    "owner's\n"
    "# written grant; no use in any other repository without the owner's permission. See "
    "LICENSE-AGK.\n"
)


def git(cwd: Path, *args: str) -> None:
    subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
    )


def make_project(tmp_path: Path, toml: str = "") -> Path:
    """A project (no kit manifest) with a neutrality list of one invented token."""
    proj = tmp_path / "proj"
    (proj / "config").mkdir(parents=True)
    (proj / "config" / "neutrality.txt").write_text(f"# tokens\n{LISTED}\n")
    (proj / "agk.toml").write_text(f'default_branch = "main"\n{toml}')
    (proj / "LICENSE-AGK").write_text("the licence\n")
    git(proj, "init", "-q", "-b", "main")
    git(proj, "add", ".")
    git(proj, "commit", "-q", "-m", "base")
    return proj


def write(proj: Path, rel: str, text: str | bytes) -> Path:
    path = proj / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_text(text, encoding="utf-8")
    return path


def run_hook(proj: Path, file_path: str, tool: str = "Write", key: str = "file_path"):
    payload = {
        "hook_event_name": "PostToolUse",
        "tool_name": tool,
        "tool_input": {key: file_path},
        "cwd": str(proj),
    }
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
    env["CLAUDE_PROJECT_DIR"] = str(proj)
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(HOOK)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        cwd=proj,
        env=env,
        timeout=30,
    )


def feedback(proc) -> str:
    """The text the hook gives back to the session, empty when it gives none."""
    if not proc.stdout.strip():
        return ""
    data = json.loads(proc.stdout)
    return data["hookSpecificOutput"]["additionalContext"]


# --- the feedback ----------------------------------------------------------------------------


def test_a_write_with_a_neutrality_token_gets_the_feedback_without_the_token(tmp_path):
    """REQ-007: a token written into a file is named at the write, by check and path class."""
    proj = make_project(tmp_path)
    path = write(proj, "docs/note.md", f"we like {LISTED.lower()}\n")
    proc = run_hook(proj, str(path))
    assert proc.returncode == 0
    text = feedback(proc)
    assert "neutrality" in text
    assert "docs/note.md" in text
    assert "path class docs/" in text
    assert LISTED.lower() not in text.lower()


def test_a_write_of_a_kit_script_without_the_header_gets_the_feedback(tmp_path):
    """REQ-007: a script under scripts/agk/ with no licence header is named at the write."""
    proj = make_project(tmp_path)
    path = write(proj, "scripts/agk/tool.py", "x = 1\n")
    proc = run_hook(proj, str(path))
    assert proc.returncode == 0
    text = feedback(proc)
    assert "licence-notice" in text
    assert "scripts/agk/tool.py" in text
    assert "path class scripts/" in text


def test_a_clean_write_gets_no_feedback(tmp_path):
    """REQ-007: a clean file gives no output at all."""
    proj = make_project(tmp_path)
    path = write(proj, "scripts/agk/tool.py", HEADER + "x = 1\n")
    proc = run_hook(proj, str(path), tool="Edit")
    assert proc.returncode == 0
    assert proc.stdout == ""


def test_a_notebook_write_is_read_from_its_own_field(tmp_path):
    """REQ-007: NotebookEdit names its file in `notebook_path`."""
    proj = make_project(tmp_path)
    path = write(proj, "nb/a.ipynb", f'{{"cells": ["{LISTED}"]}}\n')
    proc = run_hook(proj, str(path), tool="NotebookEdit", key="notebook_path")
    assert "neutrality" in feedback(proc)


def test_two_writes_to_one_file_run_twice(tmp_path):
    """REQ-007: no cache: a second write of a now clean file gives no feedback."""
    proj = make_project(tmp_path)
    path = write(proj, "docs/note.md", f"{LISTED}\n")
    assert "neutrality" in feedback(run_hook(proj, str(path)))
    write(proj, "docs/note.md", "clean now\n")
    assert run_hook(proj, str(path)).stdout == ""


# --- the setting -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("toml", "expected"),
    [
        ("", "on"),
        ('[flow]\nwrite_check = "on"\n', "on"),
        ('[flow]\nwrite_check = "off"\n', "off"),
        ('review_mode = "solo"\n[flow]\nwrite_check = "on"\n', "on"),
    ],
)
def test_each_write_check_value_is_read(tmp_path, toml, expected):
    """REQ-007: `on` is the default; `on` and `off` are read as written."""
    proj = make_project(tmp_path, toml)
    assert config.write_check_mode(proj) == expected


@pytest.mark.parametrize(
    "toml",
    [
        '[flow]\nwrite_check = "sometimes-qq"\n',
        "[flow]\nwrite_check = true\n",
        'review_mode = "solo"\n[flow]\nwrite_check = "off"\n',
    ],
)
def test_a_refused_write_check_names_the_setting_never_the_value(tmp_path, toml):
    """REQ-007, principle 8: another value, or `off` in solo review mode, is refused."""
    proj = make_project(tmp_path, toml)
    with pytest.raises(config.CheckError) as err:
        config.write_check_mode(proj)
    assert "setting: flow.write_check" in str(err.value)
    assert "sometimes-qq" not in str(err.value)
    assert "off" not in str(err.value).replace("flow.", "")


def test_off_runs_nothing(tmp_path):
    """REQ-007: with `off` a dirty write gives no feedback."""
    proj = make_project(tmp_path, '[flow]\nwrite_check = "off"\n')
    path = write(proj, "docs/note.md", f"{LISTED}\n")
    proc = run_hook(proj, str(path))
    assert proc.returncode == 0
    assert proc.stdout == ""


def test_a_refused_value_works_as_on(tmp_path):
    """REQ-007: a refused setting is named on standard error and the checks still run."""
    proj = make_project(tmp_path, '[flow]\nwrite_check = "sometimes-qq"\n')
    path = write(proj, "docs/note.md", f"{LISTED}\n")
    proc = run_hook(proj, str(path))
    assert "neutrality" in feedback(proc)
    assert "setting: flow.write_check" in proc.stderr
    assert "sometimes-qq" not in proc.stderr + proc.stdout


def test_off_in_solo_mode_works_as_on(tmp_path):
    """REQ-007: `off` is refused in solo review mode, as `stop_check = "off"` is."""
    proj = make_project(tmp_path, 'review_mode = "solo"\n[flow]\nwrite_check = "off"\n')
    path = write(proj, "docs/note.md", f"{LISTED}\n")
    assert "neutrality" in feedback(run_hook(proj, str(path)))


# --- the edge cases --------------------------------------------------------------------------


def test_a_path_outside_the_checkout_is_skipped(tmp_path):
    """REQ-007: a file outside the checkout gives no output."""
    proj = make_project(tmp_path)
    outside = write(tmp_path, "elsewhere/note.md", f"{LISTED}\n")
    proc = run_hook(proj, str(outside))
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


def test_a_deleted_file_is_skipped(tmp_path):
    """REQ-007: a path that no longer exists gives no output."""
    proj = make_project(tmp_path)
    proc = run_hook(proj, str(proj / "docs" / "gone.md"))
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


def test_a_binary_file_is_skipped(tmp_path):
    """REQ-007: a file that is not text gives no output."""
    proj = make_project(tmp_path)
    path = write(proj, "scripts/agk/blob.py", b"\xff\xfe" + LISTED.encode() + b"\x00")
    proc = run_hook(proj, str(path))
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


def test_a_file_under_the_exempt_prefix_is_skipped(tmp_path):
    """REQ-007: a decision record may name a token; no output."""
    proj = make_project(tmp_path)
    path = write(proj, "docs/adr/0001-x.md", f"{LISTED}\n")
    proc = run_hook(proj, str(path))
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


def test_the_neutrality_list_itself_is_skipped(tmp_path):
    """REQ-007: writing the list of tokens gives no output."""
    proj = make_project(tmp_path)
    path = write(proj, "config/neutrality.txt", f"{LISTED}\nOther\n")
    proc = run_hook(proj, str(path))
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


@pytest.mark.parametrize("stdin", ["", "not json", "[]", '{"tool_input": "x"}'])
def test_a_broken_hook_input_never_blocks(tmp_path, stdin):
    """REQ-007: the hook never blocks a tool call, whatever it reads."""
    proj = make_project(tmp_path)
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(proj)}
    proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(HOOK)], input=stdin, capture_output=True, text=True, env=env
    )
    assert (proc.returncode, proc.stdout) == (0, "")


def test_the_hook_runs_each_check_within_its_timeout():
    """REQ-007: the two checks share the hook's 10-second budget."""
    hook = load_hook()
    assert hook.CHECK_TIMEOUT_SECONDS * len(hook.ONE_FILE) < 10


# --- the wiring (answer 4) -------------------------------------------------------------------


@pytest.mark.xfail(
    strict=True,
    reason="Q-2584-1: sessions may not edit .claude/settings.json (ADR-1037 decision 4); "
    "the owner adds the PostToolUse entry on this branch",
)
def test_the_settings_file_runs_the_hook_after_each_write():
    """REQ-007: the installed settings file runs the write hook on PostToolUse for every write
    tool, within 10 seconds."""
    data = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    entries = data["hooks"]["PostToolUse"]
    runs = [
        (entry["matcher"], hook)
        for entry in entries
        for hook in entry["hooks"]
        if hook["command"].endswith("/.claude/hooks/write_check.py")
    ]
    assert len(runs) == 1
    matcher, hook = runs[0]
    assert set(matcher.split("|")) == {"Edit", "Write", "MultiEdit", "NotebookEdit"}
    assert hook["timeout"] == 10
    assert "onFailure" not in hook


def test_the_kit_installs_the_hook():
    """REQ-007: a project's install carries the hook file."""
    manifest = json.loads((ROOT / "kit" / "manifest.json").read_text(encoding="utf-8"))
    assert ".claude/hooks/write_check.py" in manifest["verbatim"]


# --- the class stays closed (answer 6) -------------------------------------------------------


def load_hook():
    import importlib.util

    spec = importlib.util.spec_from_file_location("write_check", HOOK)
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    return hook


def test_every_check_run_for_any_change_is_one_file_or_named_as_whole_tree():
    """REQ-007: a new check in `ALWAYS` fails here until the hook runs its one-file mode or names
    why it reads more than one file."""
    hook = load_hook()
    assert set(hook.ONE_FILE).isdisjoint(hook.WHOLE_TREE)
    assert set(hook.ONE_FILE) | set(hook.WHOLE_TREE) == set(governance_map.ALWAYS)
    scripts = dict(governance_map.CHECKS)
    for name, argv in hook.ONE_FILE.items():
        assert scripts[name] == (argv[0],)


@pytest.mark.parametrize("name", ["neutrality", "licence-notice"])
def test_each_one_file_check_takes_one_file(tmp_path, name):
    """REQ-007: the one-file mode of each check the hook runs is accepted and reads that file."""
    hook = load_hook()
    proj = make_project(tmp_path)
    write(proj, "scripts/agk/tool.py", HEADER + "x = 1\n")
    script = ROOT / hook.ONE_FILE[name][0]
    proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(script), "--file", "scripts/agk/tool.py"],
        cwd=proj,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
