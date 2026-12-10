"""The `shallow_files` reader: recently changed files that fail the deletion test (SPEC-0047
rule 1 by amendment 239, SPEC-0073 rule 9, brief #2401, ADR-0992).

REQ-080 AC6. A throwaway repository in `tmp_path`, commits dated by `--date`, invented data only, no
network. The tests were written first (brief #2401 answer 10).
"""

from __future__ import annotations

import shutil
from datetime import date
from pathlib import Path

import pytest
import shallow

PLAYBOOKS = Path(__file__).resolve().parents[2] / "config" / "playbooks"

TODAY = date(2026, 12, 10)
RECENT = "2026-12-08T12:00:00Z"
OLD = "2026-10-01T12:00:00Z"
TOML = 'default_branch = "main"\ntest_dirs = ["tests"]\n'
HELPER = "def alpha(x):\n    return x + 1\n\n\ndef beta(x):\n    return x * 2\n\n\n_hidden = 3\n"
ONE_USE = "from helper import alpha, beta\n\n\ndef main():\n    return beta(alpha(1))\n"


def dated(repo, files: dict[str, str], day: str = RECENT) -> None:
    """One commit whose author and committer dates are DAY (`git log --since` reads the latter)."""
    for rel, text in files.items():
        repo.write(rel, text)
    repo.git("add", "-A")
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("GIT_COMMITTER_DATE", day)
        repo.git("commit", "-q", "-m", "change", "--date", day)


def base(repo, toml: str = TOML) -> None:
    dated(repo, {"agk.toml": toml, "README.md": "# example\n"}, OLD)


def test_a_one_caller_one_use_module_is_shallow(repo):
    """REQ-080 AC6: each public name used once, by one importer, fails the deletion test."""
    base(repo)
    dated(repo, {"src/helper.py": HELPER, "src/app.py": ONE_USE})
    value, found = shallow.survey(repo.root, TODAY, entries=[])
    assert value == "1"
    assert found == ["src/helper.py"]


def test_two_callers_or_two_uses_is_not_shallow(repo):
    """REQ-080 AC6: a second importer, or a second use of one name, keeps the module."""
    base(repo)
    twice = "from helper import alpha, beta\n\n\ndef main():\n    return alpha(beta(alpha(1)))\n"
    dated(repo, {"src/helper.py": HELPER, "src/app.py": twice})
    assert shallow.survey(repo.root, TODAY, entries=[]) == ("0", [])
    dated(repo, {"src/app.py": ONE_USE, "src/other.py": "import helper\n\nhelper.alpha(2)\n"})
    assert shallow.survey(repo.root, TODAY, entries=[]) == ("0", [])


def test_an_entry_point_a_test_and_an_old_change_are_not_candidates(repo):
    """REQ-080 AC6: zero importers is not one; tests and files outside the window are skipped."""
    base(repo)
    dated(repo, {"src/helper.py": HELPER, "src/app.py": ONE_USE}, OLD)
    dated(repo, {"src/cli.py": "def run():\n    return 1\n"})
    dated(repo, {"tests/test_app.py": "from helper import alpha\n\nalpha(1)\n"})
    assert shallow.survey(repo.root, TODAY, entries=[]) == ("0", [])


def test_a_reexport_module_and_a_deleted_file_are_skipped(repo):
    """REQ-080 AC6: an `__init__.py` or `index.ts` is skipped by name; a deleted file is gone."""
    base(repo)
    dated(
        repo,
        {
            "src/pkg/__init__.py": "def gamma():\n    return 1\n",
            "src/use.py": "from pkg import gamma\n\ngamma()\n",
            "web/index.ts": "export function one() {\n  return 1;\n}\n",
            "web/main.ts": "import { one } from './index';\none();\n",
            "src/gone.py": HELPER,
        },
    )
    (repo.root / "src/gone.py").unlink()
    dated(repo, {})
    assert shallow.survey(repo.root, TODAY, entries=[]) == ("0", [])


def test_a_typescript_export_used_once_by_one_caller_is_shallow(repo):
    """REQ-080 AC6 (`Q-H5-2`): JS and TS by name, from their `export` lines."""
    base(repo)
    dated(
        repo,
        {
            "web/util.ts": "export function one() {\n  return 1;\n}\n",
            "web/main.ts": "import { one } from './util';\nconsole.log(one());\n",
        },
    )
    assert shallow.survey(repo.root, TODAY, entries=[]) == ("1", ["web/util.ts"])


def test_survey_days_zero_reads_not_run_off(repo):
    """REQ-080 AC6: `[quality] survey_days = 0` gives `not run: off`, never a number."""
    base(repo, TOML + "\n[quality]\nsurvey_days = 0\n")
    dated(repo, {"src/helper.py": HELPER, "src/app.py": ONE_USE})
    assert shallow.survey(repo.root, TODAY, entries=[]) == ("not run: off", [])


def test_a_refused_survey_days_or_a_shallow_clone_reads_unknown(repo, tmp_path):
    """REQ-080 AC6: a value `quality_settings` refuses, and a shallow history, give `unknown`."""
    base(repo, TOML + "\n[quality]\nsurvey_days = 31\n")
    assert shallow.survey(repo.root, TODAY, entries=[]) == ("unknown", [])
    other = tmp_path / "other"
    base(repo)
    dated(repo, {"src/helper.py": HELPER, "src/app.py": ONE_USE})
    repo.git("clone", "-q", "--depth", "1", f"file://{repo.root}", str(other))
    assert shallow.survey(other, TODAY, entries=[]) == ("unknown", [])


def test_a_rejected_path_is_left_out(repo):
    """REQ-080 AC6: a `Decision:` entry `shallow rejected: <path>` is never offered again."""
    base(repo)
    dated(repo, {"src/helper.py": HELPER, "src/app.py": ONE_USE})
    entries = [{"id": 1, "body": "Decision: shallow rejected: `src/helper.py` (kept apart)\n"}]
    assert shallow.survey(repo.root, TODAY, entries=entries) == ("0", [])
    other = [{"id": 2, "body": "Lesson: shallow rejected: src/helper.py\n"}]
    assert shallow.survey(repo.root, TODAY, entries=other) == ("1", ["src/helper.py"])


def test_the_note_lists_five_with_the_triage_line_or_by_hand(repo):
    """REQ-080 AC6, answer 3: up to five paths, each with the steward's triage line; personal mode
    reviews by hand."""
    found = [f"src/m{n}.py" for n in range(7)]
    note = shallow.note(found, personal=False)
    lines = note.splitlines()
    assert lines[0] == "Shallow candidates: 7 (first 5; Go by file only)"
    assert len(lines) == 6
    assert lines[1] == (
        "- src/m0.py: python3 scripts/agk/steward_evidence.py triage --finding <finding file>"
    )
    assert shallow.note(found[:1], personal=True).splitlines()[1] == "- src/m0.py: review by hand"
    assert shallow.note([], personal=False) is None


def test_a_file_outside_every_layer_is_not_offered(repo):
    """REQ-080 AC6 (brief #2401 answers 1 and 6, fix list item 1): with no `project_lint_paths`,
    the composed playbook's layers decide what is source; a file outside every layer is not
    offered, one inside a layer is."""
    shutil.copytree(PLAYBOOKS, repo.root / "config" / "playbooks")
    base(repo, TOML + '\n[delivery]\nwork_type = "web-app"\n')
    tools = ONE_USE.replace("helper", "tool_helper")
    dated(
        repo,
        {
            "backend/helper.py": HELPER,
            "backend/app.py": ONE_USE,
            "tools/tool_helper.py": HELPER,
            "tools/run.py": tools,
        },
    )
    assert shallow.survey(repo.root, TODAY, entries=[]) == ("1", ["backend/helper.py"])
    dated(
        repo,
        {
            "agk.toml": TOML
            + 'project_lint_paths = ["tools/**"]\n[delivery]\nwork_type = "web-app"\n'
        },
    )
    assert shallow.survey(repo.root, TODAY, entries=[]) == ("1", ["tools/tool_helper.py"])
