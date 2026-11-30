"""A fixed found-bug issue closes on its own tests passing alone (SPEC-0046 rule 8, amendment 267).

REQ-053, brief #2247 (ADR-0928). `failures.py close [--issue N]` closes an open `found-bug` issue
only when a merged pull request names it with `Fixes-failure: #N` and its record, that merge commit
is on the fetched default branch head, and each test the issue names, run alone there, passed in
the run's own JUnit report. A tiny pytest project runs for real; GitHub is a `gh` stub on `PATH`
serving saved responses by endpoint and page. No network (origin is a local bare repository),
invented data (`example.com`). The tests were written first (answer 7)."""

from __future__ import annotations

import json
import os
import re
import stat
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import failures
import pytest

REPO = "acme/widgets"
ROOT = Path(__file__).resolve().parents[2]
CART = "tests/test_shop.py::test_cart"
STUB = '''#!/usr/bin/env python3
"""A gh stub: serves GET fixtures by endpoint and page (query otherwise ignored), logs calls."""
import json, os, re, sys
args = sys.argv[1:]
root = os.environ["GH_STUB_DIR"]
method = args[args.index("--method") + 1] if "--method" in args else "GET"
endpoint = next(a for a in args[1:] if a.startswith("repos/"))
data = json.load(sys.stdin) if "--input" in args else None
with open(os.path.join(root, "calls.log"), "a") as log:
    log.write(json.dumps([method, endpoint, data]) + "\\n")
if method != "GET":
    print("{}")
    sys.exit(0)
fixtures = json.load(open(os.path.join(root, "fixtures.json")))
path = endpoint.split("?")[0]
page = re.search(r"[?&]page=(\\d+)", endpoint)
key = path if not page or page.group(1) == "1" else path + "@" + page.group(1)
value = fixtures.get(key, [] if key != path else None)
if value is None:
    sys.stderr.write("gh: Not Found (HTTP 404)\\n")
    sys.exit(1)
print(json.dumps(value))
'''
SHOP = """import subprocess, pytest

def test_cart():
    assert 1 + 1 == 2

def test_total():
    assert True

@pytest.mark.skip(reason="needs a tool")
def test_skipped():
    pass

def test_broken():
    assert 3 == 4

def tagged():
    return subprocess.run(["git", "tag", "-l", "v1.0.0"], capture_output=True, text=True).stdout

def test_released():
    if not tagged().strip():
        pytest.skip("the release tag is not fetched")
"""
SETTINGS = (
    'default_branch = "main"\nproject_tests = "python3 -m pytest -q tests"\n'
    "[failures]\nissues = true\n"
)
RECORD = (
    "Symptom: the cart total is off\nCause: discount applied twice\n"
    "Reproduce: run the cart test\nFixed-by: apply the discount once"
)


def git(root: Path, *args: str) -> str:
    proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    )
    return proc.stdout.strip()


def commit(root: Path, message: str = "x") -> str:
    git(root, "add", "-A")
    git(root, "-c", "user.name=a", "-c", "user.email=a@example.com", "commit", "-qm", message)
    return git(root, "rev-parse", "HEAD")


def settle(root: Path) -> None:
    """Make HEAD the default branch's head as last fetched."""
    git(root, "push", "-q", "origin", "HEAD:main")
    git(root, "fetch", "-q", "origin", "main")


class Gh:
    def __init__(self, stub: Path, root: Path) -> None:
        self.dir, self.root = stub, root
        self.fix = ""
        self.fixtures: dict = {}

    def serve(self, issues: list, pulls: list | None = None, **more) -> None:
        self.fixtures = {f"repos/{REPO}/issues": issues, f"repos/{REPO}/pulls": pulls or []}
        for item in issues:
            self.fixtures[f"repos/{REPO}/issues/{item['number']}"] = item
            self.fixtures[f"repos/{REPO}/issues/{item['number']}/comments"] = []
        self.fixtures.update(more)
        (self.dir / "fixtures.json").write_text(json.dumps(self.fixtures), encoding="utf-8")

    def calls(self) -> list[list]:
        log = self.dir / "calls.log"
        return [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []

    def writes(self) -> list[list]:
        return [c for c in self.calls() if c[0] != "GET"]


def issue(body: str, number: int = 7) -> dict:
    return {
        "number": number,
        "state": "open",
        "title": "Failure: the cart",
        "labels": [{"name": "found-bug"}],
        "body": body,
    }


def legacy(*ids: str) -> dict:
    """#2241's shape: a conductor's issue with its ids under a `Test ids:` list."""
    listed = "\n".join(f"- {i}" for i in ids)
    return issue(f"What happens: the cart is off.\n\nTest ids:\n{listed}\n\nWho: AGK conductor")


def fixing(sha: str, number: int = 12, fixes: int = 7, merged: str = "2026-11-01T10:00:00Z"):
    return {
        "number": number,
        "state": "closed",
        "merged_at": merged,
        "merge_commit_sha": sha,
        "body": f"Summary: fixes the cart\nFixes-failure: #{fixes}\n{RECORD}",
    }


@pytest.fixture
def gh(tmp_path: Path, monkeypatch) -> Gh:
    stub, bin_dir, root, bare = (tmp_path / n for n in ("stub", "bin", "proj", "origin.git"))
    for folder in (stub, bin_dir, root):
        folder.mkdir()
    exe = bin_dir / "gh"
    exe.write_text(STUB, encoding="utf-8")
    exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)  # nosec B603 B607 - fixed list
    git(root, "init", "-q", "-b", "main")
    git(root, "remote", "add", "origin", str(bare))
    (root / "agk.toml").write_text(SETTINGS, encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests" / "test_shop.py").write_text(SHOP, encoding="utf-8")
    (root / ".gitignore").write_text(".agk-failures/\n__pycache__/\n", "utf-8")
    commit(root, "start")
    (root / "fix.txt").write_text("fixed\n", "utf-8")
    sha = commit(root, "the fix")
    settle(root)
    monkeypatch.chdir(root)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("GH_STUB_DIR", str(stub))
    monkeypatch.setenv("GITHUB_REPOSITORY", REPO)
    monkeypatch.setenv("CLAUDECODE", "1")  # answer 3: allowed inside an agent session
    made = Gh(stub, root)
    made.fix = sha
    return made


def close(*args: str) -> int:
    return failures.main(["close", *args])


def closed_with_record(gh: Gh) -> bool:
    patches = [c for c in gh.writes() if c[0] == "PATCH"]
    return (
        len(patches) == 1
        and patches[0][1] == f"repos/{REPO}/issues/7"
        and patches[0][2]["state"] == "closed"
        and patches[0][2]["state_reason"] == "completed"
        and "Fixed-by: apply the discount once" in patches[0][2]["body"]
    )


def stays_open(gh: Gh, capsys, why: str) -> None:
    assert close() == 0
    out = capsys.readouterr().out
    assert f"failures: #7 stays open: {why}" in out, out
    assert gh.writes() == []


# --- answers 1, 2 and 6: closed on proof ---------------------------------------------------------


def test_req053_a_conductor_filed_issue_closes_when_its_fix_merged_and_tests_pass(gh, capsys):
    """REQ-053: #2241's shape (a `Test ids:` list) closes with the fix record (answer 6)."""
    gh.serve([legacy(CART, "tests/test_shop.py::test_total")], [fixing(gh.fix)])
    assert close() == 0
    assert "failures: #7 closed" in capsys.readouterr().out
    assert closed_with_record(gh)


def test_req053_test_lines_are_read_and_one_issue_closes_by_number(gh, capsys):
    """REQ-053: the `Test: <id>` form of session rule 34, through `--issue N` (answers 1, 2)."""
    gh.serve([issue(f"Test: {CART}\nReproduce: python3 -m pytest {CART}")], [fixing(gh.fix)])
    assert close("--issue", "7") == 0
    assert "failures: #7 closed" in capsys.readouterr().out
    assert closed_with_record(gh)
    assert [c[1] for c in gh.calls() if c[0] == "GET"][0] == f"repos/{REPO}/issues/7"


def test_req053_the_release_tag_is_fetched_before_the_tests_run(gh, capsys):
    """REQ-053: a test gated on a tag runs, since `close` fetches tags first (answer 1)."""
    git(gh.root, "tag", "v1.0.0")
    git(gh.root, "push", "-q", "origin", "v1.0.0")
    git(gh.root, "tag", "-d", "v1.0.0")
    gh.serve([issue("Test: tests/test_shop.py::test_released")], [fixing(gh.fix)])
    assert close() == 0
    assert closed_with_record(gh)


def test_req053_the_second_page_of_pull_requests_is_read(gh, capsys):
    """REQ-053: a fix past the first 100 closed pull requests is found (answer 5)."""
    others = [{"number": n, "state": "closed", "merged_at": None, "body": ""} for n in range(100)]
    gh.serve([legacy(CART)], others, **{f"repos/{REPO}/pulls@2": [fixing(gh.fix, number=300)]})
    assert close() == 0
    assert closed_with_record(gh)


# --- answer 5: the issue stays open --------------------------------------------------------------


def test_req053_a_skipped_test_keeps_the_issue_open(gh, capsys):
    """REQ-053: skipped is never passed (#2241's tests were skipped for days)."""
    gh.serve([legacy(CART, "tests/test_shop.py::test_skipped")], [fixing(gh.fix)])
    stays_open(gh, capsys, "tests/test_shop.py::test_skipped skipped")


def test_req053_one_failed_test_of_several_keeps_it_open_naming_it(gh, capsys):
    gh.serve([legacy(CART, "tests/test_shop.py::test_broken")], [fixing(gh.fix)])
    stays_open(gh, capsys, "tests/test_shop.py::test_broken failed")


def test_req053_a_test_absent_from_the_report_keeps_it_open(gh, capsys):
    gh.serve([legacy("tests/test_shop.py::test_gone")], [fixing(gh.fix)])
    stays_open(gh, capsys, "tests/test_shop.py::test_gone not found")


def test_req053_no_merged_fix_keeps_it_open(gh, capsys):
    unmerged = {**fixing(gh.fix), "merged_at": None}
    gh.serve([legacy(CART)], [unmerged])
    stays_open(gh, capsys, "no merged fix")


def test_req053_a_fix_not_on_the_default_branch_keeps_it_open(gh, capsys):
    git(gh.root, "checkout", "-q", "-b", "side")
    (gh.root / "side.txt").write_text("x", "utf-8")
    side = commit(gh.root, "side")
    git(gh.root, "checkout", "-q", "main")
    gh.serve([legacy(CART)], [fixing(side)])
    stays_open(gh, capsys, "fix not on the default branch")


def test_req053_a_reverted_fix_keeps_it_open(gh, capsys):
    git(
        gh.root,
        "-c",
        "user.name=a",
        "-c",
        "user.email=a@example.com",
        "revert",
        "--no-edit",
        gh.fix,
    )
    settle(gh.root)
    gh.serve([legacy(CART)], [fixing(gh.fix)])
    stays_open(gh, capsys, "fix reverted")


def test_req053_an_issue_with_no_test_id_stays_open(gh, capsys):
    gh.serve([issue("What happens: the cart is off.")], [fixing(gh.fix)])
    stays_open(gh, capsys, "no test id")


def test_req053_a_step_issue_is_never_closed_by_close(gh, capsys):
    gh.serve([issue("Failure-signature: 0123456789ab\nTest: step:Project tests")], [fixing(gh.fix)])
    stays_open(gh, capsys, "step:Project tests closes only by the full run")


# --- answer 4: settings and refusals -------------------------------------------------------------


def test_req053_issues_off_posts_nothing(gh, capsys):
    (gh.root / "agk.toml").write_text(SETTINGS.replace("true", "false"), "utf-8")
    commit(gh.root)
    settle(gh.root)
    gh.serve([legacy(CART)], [fixing(gh.fix)])
    assert close() == 0
    assert "failures: close is off (setting: failures.issues)" in capsys.readouterr().out
    assert gh.calls() == []


def test_req053_personal_mode_is_refused(gh, capsys):
    (gh.root / "agk.toml").write_text(SETTINGS + '[personal]\nforge = "files"\n', "utf-8")
    commit(gh.root)
    settle(gh.root)
    assert close() == 2
    assert "personal.forge" in capsys.readouterr().out
    assert gh.calls() == []


def test_req053_a_dirty_tree_or_another_head_is_refused(gh, capsys):
    (gh.root / "stray.txt").write_text("x", "utf-8")
    assert close() == 2
    assert "rule 12" in capsys.readouterr().out
    (gh.root / "stray.txt").unlink()
    git(
        gh.root,
        "-c",
        "user.name=a",
        "-c",
        "user.email=a@example.com",
        "commit",
        "-q",
        "--allow-empty",
        "-m",
        "local",
    )
    assert close() == 2
    assert "rule 12" in capsys.readouterr().out
    assert gh.calls() == []


# --- answer 6: every found-bug form a session is told to write carries `Test:` --------------------


@pytest.mark.parametrize("path", [".claude/agents/conductor.md", "config/session-rules.md"])
def test_req053_every_found_bug_filing_form_names_a_test_line(path):
    """REQ-053: a filing path writing another form fails on its own pull request (answer 6)."""
    text = (ROOT / path).read_text(encoding="utf-8")
    told = [p for p in re.split(r"\n\s*\n|\n(?=\d+\. )", text) if "`found-bug`" in p]
    assert told, path
    assert any("`Test: <id>`" in p for p in told), path


# --- answer 3: the conductor's guard lets it run the command, in that form only ------------------

HOOK = ROOT / ".claude" / "hooks" / "conductor_guard.py"


def guard(tmp_path: Path, command: str) -> dict | None:
    project = tmp_path / "guarded"
    (project / "scripts" / "agk").mkdir(parents=True)
    (project / "scripts" / "agk" / "failures.py").write_text("# the project's own copy\n", "utf-8")
    subprocess.run(["git", "init", "-q", str(project)], check=True)  # nosec B603 B607 - fixed list
    env = {"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": str(project), "TMPDIR": str(tmp_path)}
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(project)}
    out = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(HOOK)], input=json.dumps(payload), capture_output=True, text=True,
        env=env, cwd=project,
    )  # fmt: skip
    return json.loads(out.stdout)["hookSpecificOutput"] if out.stdout.strip() else None


@pytest.mark.parametrize("tail", ["close", "close --issue 2241"])
def test_req053_the_conductor_may_run_close(tmp_path, tail):
    assert guard(tmp_path, f"python3 scripts/agk/failures.py {tail}") is None


@pytest.mark.parametrize(
    "tail", ["close --issue x", "close --all", "run --on default", "close --issue 5 --issue 6"]
)
def test_req053_every_other_form_of_failures_stays_refused_to_the_conductor(tmp_path, tail):
    found = guard(tmp_path, f"python3 scripts/agk/failures.py {tail}")
    assert found is not None and found["permissionDecision"] == "deny"
