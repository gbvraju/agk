"""A role's path forms pass its guard when the temp folder's path has a space (brief #2288,
ADR-0950; REQ-046).

Answer 1: every path placeholder of a form a guard judges is written inside double quotes. Answer 2:
`fill` writes the path as a person types it, inside the form's own quotes, so a form that drops them
splits. Answer 3: under a temp folder with a space (and a non-ASCII letter) each quoted form passes,
the plugin layout decides alike, and an unquoted path form is refused naming the guard rule. Files
and the fixture `git` only; no network.
"""

from __future__ import annotations

import re
import shlex
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
rc = pytest.importorskip("test_role_commands")

PATHS = [n for key in ("file", "dir", "adapter") for n in rc.FILL[key][1]]
PLAIN = rc.PLAIN  # the bundle's plain `>` target: a guard change, not a form (Q-2288-1, Q-2)
plain = rc.plain


@pytest.fixture
def spaced(tmp_path, monkeypatch):
    """The system temp folder moved to a folder whose name has a space and a non-ASCII letter."""
    folder = tmp_path / "Temp folder é"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(folder))
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(rc.KIT))
    monkeypatch.chdir(rc.KIT)
    made = rc.make_scratch(folder)
    yield made
    for path in {v["dir"] for v in made.values()}:
        shutil.rmtree(path, ignore_errors=True)


def unquoted(form: str) -> list[str]:
    """The path placeholders of FORM written outside double quotes."""
    out = []
    for name in PATHS:
        for found in re.finditer(re.escape(name), form):
            if form[: found.start()].count('"') % 2 == 0:
                out.append(name)
    return out


def test_every_path_form_is_quoted():
    """REQ-046: answers 1 and 7, a judged form shows each path placeholder in double quotes."""
    found = [
        f"{f.where} {name}"
        for role in rc.COMMANDING
        if role.guard  # settings patterns never split a path into words
        for f in rc.judged(role)
        if not plain(role.name, f)
        for name in unquoted(f.text)
    ]
    assert not found, "; ".join(found)


def test_fill_writes_the_path_inside_the_forms_quotes(spaced):
    """REQ-046: answer 2, a quoted form fills to one word, an unquoted one to two."""
    path = spaced["conductor"]["file"]
    assert " " in path
    form = 'python3 scripts/agk/launch.py prompts --plan "<that file>"'
    quoted = rc.fill(form, spaced["conductor"])
    assert shlex.split(quoted)[-1] == path
    bare = rc.fill("python3 scripts/agk/launch.py prompts --plan <that file>", spaced["conductor"])
    assert shlex.split(bare)[-1] != path


def test_every_role_form_passes_under_a_spaced_temp_folder(spaced, tmp_path, monkeypatch):
    """REQ-046: answer 3, each judged form not already a known mismatch passes its own guard."""
    found, held = [], []
    for role in rc.COMMANDING:
        for form in rc.judged(role):
            if not rc.expected(1, role.name, form.file, form.text):
                # a local-only form in a local-mode project (brief #2508, ADR-1028)
                out = rc.mode_refusals(role, form, spaced[role.name], tmp_path, monkeypatch)
                (held if plain(role.name, form) else found).extend(out)
    assert not found, "; ".join(found)
    assert len(held) == len(PLAIN), "PLAIN: stale, the form now passes or is gone; remove it"


def test_an_unquoted_path_form_is_refused_naming_the_rule(spaced, tmp_path, monkeypatch):
    """REQ-046: answers 3 and 6, the guard allows the quoted path and refuses it unquoted, naming
    the rule and never the path."""
    monkeypatch.setattr(rc, "ROLE_PARAGRAPHS", {})
    role = rc.invented(
        tmp_path,
        "role.md",
        "Run `python3 scripts/agk/launch.py prompts --plan \"<that file>\"`.\n\n"
        "Run `python3 scripts/agk/launch.py prompts --plan <that file>`.\n",
    )
    found = [m for f in rc.judged(role) for m in rc.refusals(role, f, spaced["conductor"])]
    assert found == ["conductor role.md:3: refused by conductor guard rule 6"]
    assert spaced["conductor"]["dir"] not in " ".join(found)


def test_local_mode_and_plugin_decisions_under_a_spaced_temp_folder(spaced, tmp_path, monkeypatch):
    """REQ-046: answers 3 and 4, in local mode the evidence check passes with a spaced path, and
    `[kit] layout = "plugin"` decides every form as the installed layout does."""
    toml = 'execution = "local"\n' + rc.flow(spaced)
    installed = rc.decisions(rc.make_project(tmp_path, toml), monkeypatch, spaced)
    clean = rc.make_project(tmp_path, toml + '[kit]\nlayout = "plugin"\n', installed=False)
    plugin = rc.decisions(clean, monkeypatch, spaced, plugin=True)
    named = [k for k in installed if "evidence.py check" in k]
    assert named and all(installed[k] for k in named), named
    assert plugin == installed
