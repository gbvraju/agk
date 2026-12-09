"""A `refactor:` commit changes no test file (SPEC-0073 rule 8, brief #2398, ADR-0989).

`proof.refactor_problems(root, base, head)` reads the commits of base..head, takes each one whose
subject starts `refactor:` or `refactor(<scope>):`, and fails when it changes a test file by
`proof.is_test_file`. The message names the rule and the path class, never a file or a sha.
`proof.py` turns a failure into `not-proven (refactor-test)` before any run, and `prepush.py`
fails its tests step before the selected run (tests/kit/test_prepush.py).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))

import proof  # noqa: E402

MESSAGE = "SPEC-0073 rule 8: a refactor commit changes a test file (path class: tests)"
TOML = (
    'default_branch = "main"\ntest_dirs = ["tests"]\ntest_patterns = ["test_*.py"]\n'
    "project_tests = 'exit 1'\n"
)


def base_repo(repo) -> str:
    """`main` holds code and one test; `feature` starts from it. Returns the base sha."""
    repo.commit(
        {"agk.toml": TOML, "src/shop.py": "TOTAL = 2\n", "tests/test_shop.py": "# old\n"}, "base"
    )
    repo.branch("feature")
    return repo.git("rev-parse", "HEAD").strip()


def head(repo) -> str:
    return repo.git("rev-parse", "HEAD").strip()


def test_req_080_a_refactor_commit_that_changes_only_code_passes(repo):
    """REQ-080: brief #2398 answer 8 (a refactor of code alone is not refused)."""
    base = base_repo(repo)
    repo.commit({"src/shop.py": "TOTAL = 1 + 1\n"}, "refactor: name the total once")
    assert proof.refactor_problems(repo.root, base, head(repo)) == []


def test_req_080_a_refactor_commit_that_changes_a_test_fails_naming_the_class(repo):
    """REQ-080: brief #2398 answer 1 (the rule and the path class, never the file or the sha)."""
    base = base_repo(repo)
    repo.commit({"tests/test_shop.py": "# rewritten\n"}, "refactor: tidy the shop")
    found = proof.refactor_problems(repo.root, base, head(repo))
    assert found == [MESSAGE]
    assert "test_shop" not in found[0] and head(repo)[:7] not in found[0]


def test_req_080_a_scoped_refactor_counts_and_a_capitalised_one_does_not(repo):
    """REQ-080: brief #2398 answer 6 and Q-H2-1 (`refactor(<scope>):` counts, `Refactor:` not)."""
    base = base_repo(repo)
    repo.commit({"tests/test_shop.py": "# a\n"}, "Refactor: an ordinary commit")
    assert proof.refactor_problems(repo.root, base, head(repo)) == []
    repo.commit({"tests/test_shop.py": "# b\n"}, "  refactor(core): tidy")
    assert proof.refactor_problems(repo.root, base, head(repo)) == [MESSAGE]


def test_req_080_an_ordinary_commit_may_change_tests(repo):
    """REQ-080: brief #2398 answer 3 (only a refactor commit is read; a feature commit is not)."""
    base = base_repo(repo)
    repo.commit({"tests/test_shop.py": "# new\n", "src/shop.py": "TOTAL = 3\n"}, "count all")
    repo.commit({"src/shop.py": "TOTAL = 1 + 2\n"}, "refactor: name the total")
    assert proof.refactor_problems(repo.root, base, head(repo)) == []


def test_req_080_renaming_a_test_in_a_refactor_fails(repo):
    """REQ-080: brief #2398 answer 6 (a rename touches a test)."""
    base = base_repo(repo)
    repo.git("mv", "tests/test_shop.py", "tests/test_cart.py")
    repo.git("commit", "-q", "-m", "refactor: rename the test")
    assert proof.refactor_problems(repo.root, base, head(repo)) == [MESSAGE]


def test_req_080_a_merge_commit_is_skipped(repo):
    """REQ-080: brief #2398 answer 6 (a merge from the default branch is not a refactor)."""
    base = base_repo(repo)
    repo.git("checkout", "-q", "main")
    repo.commit({"tests/test_shop.py": "# main moved\n"}, "main moves")
    repo.git("checkout", "-q", "feature")
    repo.git("merge", "-q", "--no-ff", "-m", "refactor: merge main", "main")
    assert proof.refactor_problems(repo.root, base, head(repo)) == []


def test_req_080_no_base_prints_not_run_and_passes(repo, capsys):
    """REQ-080: brief #2398 answer 4 (a shallow clone without the base: `not run: no base`)."""
    base_repo(repo)
    repo.commit({"tests/test_shop.py": "# x\n"}, "refactor: tidy")
    missing = "0" * 40
    assert proof.refactor_problems(repo.root, missing, head(repo)) == []
    assert "refactor: not run: no base" in capsys.readouterr().out


def test_req_080_proof_is_not_proven_by_a_refactor_that_changes_a_test(repo):
    """REQ-080: brief #2398 answer 2 (the proof step refuses it, before `Behaviour: unchanged`)."""
    base = base_repo(repo)
    repo.commit({"tests/test_shop.py": "# rewritten\n"}, "refactor: tidy the shop")
    body = repo.root.parent / f"{repo.root.name}.body.md"
    body.write_text("Behaviour: unchanged\n", encoding="utf-8")
    done = repo.run("proof.py", "--base", base, "--body", str(body), "--json")
    assert done.returncode == 1, done.stdout + done.stderr
    data = json.loads(done.stdout)
    assert (data["outcome"], data["reason"]) == ("not-proven", "refactor-test")
    assert MESSAGE in done.stderr
