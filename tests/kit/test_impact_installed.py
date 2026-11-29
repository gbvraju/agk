"""Tests of `[testing] install_helpers` in scripts/agk/impact.py (brief #2161 answers 1 to 5, 7).

ADR-0894.

A change of an installed file (listed in `kit/manifest.json`, or under `kit/templates/` or
`config/forms/`) selects every test file that imports one of the helpers or takes one as a
fixture, found by a static read (`ast`): a test that reads the installed set through a helper never
names the path, so the name rule cannot see it. Saved files in a temporary git repository (invented
data, example.com); no network.
"""

from __future__ import annotations

import json

import impact
import pytest
from common import CheckError

BASE = 'default_branch = "main"\ntest_dirs = ["tests"]\ntest_patterns = ["test_*.py"]\n'
HELPERS = 'install_helpers = ["manifest", "installed"]\n'
MAP = (
    'always_full = ["tests/conftest.py"]\n'
    'map = [ { code = "kit/**", tests = ["tests/test_kit.py"] },\n'
    '  { code = "src/app.py", tests = ["tests/test_app.py"] },\n'
    '  { code = "scripts/tool.py", tests = ["tests/test_tool.py"] } ]\n'
)
MANIFEST = {"verbatim": ["scripts/tool.py"], "templates": {"agk.toml": "kit/templates/agk.toml"}}
FILES = {
    "kit/manifest.json": json.dumps(MANIFEST),
    "kit/templates/agk.toml": '# home = "https://example.com"\n',
    "config/forms/parts.md": "# Parts\n",
    "scripts/tool.py": "ONE = 1\n",
    "src/app.py": "TWO = 2\n",
    "tests/conftest.py": "def manifest():\n    return {}\n",
    "tests/test_kit.py": "# kit\n",
    "tests/test_app.py": "# app\n",
    "tests/test_tool.py": "# tool\n",
    "tests/test_fixture.py": "def test_install(installed):\n    assert installed\n",
    "tests/test_importer.py": "from conftest import manifest\n\n\ndef test_m():\n    manifest()\n",
    "tests/test_words.py": '# installed\nWORD = "manifest"\n\n\ndef test_w():\n    pass\n',
    "tests/test_both.py": "# kit/templates/agk.toml\ndef test_b(installed):\n    pass\n",
}
READERS = ["tests/test_both.py", "tests/test_fixture.py", "tests/test_importer.py"]
REFUSED = (
    "testing.install_helpers must be a non-empty list of names (setting: testing.install_helpers)"
)


def start(repo, helpers: str = HELPERS, profile: str = "balanced") -> None:
    toml = BASE + f'[testing]\nprofile = "{profile}"\n' + helpers + MAP
    repo.commit({"agk.toml": toml, **FILES}, "base")
    repo.branch("feature")


def change(repo, files: dict[str, str | None]) -> impact.Impact:
    repo.commit(files, "change")
    base = repo.git("rev-parse", "main").strip()
    return impact.impact(repo.root, base, repo.git("rev-parse", "HEAD").strip())


def names(found: impact.Impact) -> list[str]:
    return [s.test for s in found.selected]


def test_a_template_change_selects_a_fixture_reader_that_never_names_the_path(repo):
    """REQ-016: brief #2161 answers 1 to 3 (a template change runs the helper readers)."""
    start(repo)
    found = change(repo, {"kit/templates/agk.toml": "# changed\n"})
    assert found.full is False
    assert "tests/test_fixture.py" in names(found)
    assert "installed: kit/templates/agk.toml -> 3 readers" in impact.text(found)


def test_a_manifest_importer_is_selected_and_a_word_in_a_string_or_comment_is_not(repo):
    """REQ-016: brief #2161 answers 2 and 5 (an import is a use; a string or a comment is not)."""
    start(repo)
    selected = names(change(repo, {"scripts/tool.py": "ONE = 2\n"}))
    assert "tests/test_importer.py" in selected
    assert "tests/test_words.py" not in selected


def test_a_form_change_and_a_deleted_installed_file_select_the_readers(repo):
    """REQ-016: brief #2161 answers 1 and 5 (`config/forms/`, a deletion; each reader once)."""
    start(repo)
    form = change(repo, {"config/forms/parts.md": "# Parts, changed\n"})
    assert form.docs_only is False and set(READERS) <= set(names(form))
    selected = names(change(repo, {"kit/templates/agk.toml": None}))
    assert [t for t in selected if t in READERS] == READERS
    assert len(selected) == len(set(selected))


def test_a_change_with_no_installed_file_selects_as_today(repo):
    """REQ-016: brief #2161 answer 3 (no installed file: no reader, no installed line)."""
    start(repo)
    found = change(repo, {"src/app.py": "TWO = 3\n"})
    assert names(found) == ["tests/test_app.py"]
    assert not [line for line in impact.text(found) if line.startswith("installed:")]


def test_without_the_key_an_installed_change_selects_as_today(repo):
    """REQ-016: brief #2161 answer 4 (the key absent: today's selection)."""
    start(repo, helpers="")
    assert names(change(repo, {"kit/templates/agk.toml": "# changed\n"})) == [
        "tests/test_both.py",
        "tests/test_kit.py",
    ]


def test_the_fast_profile_selects_the_readers_too(repo):
    """REQ-016: brief #2161 answer 4 (`fast`: an installed change is never only listed)."""
    start(repo, profile="fast")
    found = change(repo, {"kit/templates/agk.toml": "# changed\n"})
    assert found.full is False
    assert set(READERS) <= set(names(found))


@pytest.mark.parametrize(
    "value",
    ["[]", '"manifest"', '["9lives"]', '["a-b"]', "[1]", '["ok", ""]'],
)
def test_a_bad_install_helpers_is_refused_naming_the_setting_never_the_value(repo, value):
    """REQ-016: brief #2161 answer 4 (a bad value is refused naming the setting)."""
    start(repo, helpers=f"install_helpers = {value}\n")
    with pytest.raises(CheckError) as caught:
        impact.testing_table(repo.root)
    assert str(caught.value) == REFUSED
    assert value not in str(caught.value)
