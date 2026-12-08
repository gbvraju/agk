"""The light re-prove hands the brief's comments to the sandboxed prepush (brief #2353, ADR-0973).

REQ-057. The conductor's light re-prove runs the head's `prepush.py --quick --record` under
`env -i` with a scratch `HOME`, so no GitHub sign-in reaches it, and the pr-body step's brief
correction read (brief #2173, ADR-0899) failed there for every body with `Brief: #N` (#2350,
2026-12-08). Now `conductor.py` reads the brief's comments itself, outside the sandbox, and passes
them as a file with `--brief-comments FILE`; `prepush.py` reads that file instead of calling `gh`,
and refuses a file that is missing, not regular or not a JSON list, naming the option. The
judgement (`unapplied_correction`, `verdict_authors`) is unchanged. Git repositories in
`tmp_path`, a stand-in `gh` that fails as an unsigned one does, saved comments; invented data only
(example.com), no network.
"""

from __future__ import annotations

import json
import os
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest
from test_light_reprove import (
    BODY,
    REPORT,
    LocalStub,
    Runs,
    local_stubbed,
    local_world,
    no_worktree,
    posted,
)

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))

import conductor  # noqa: E402
import prepush  # noqa: E402

AUTHORS = ["@maintainer-example"]
GOOD = (
    "Advances: REQ-057\n\nBuild-state row: 2026-12-08 | example | REQ-057\n"
    "Summary: A change that a person can read.\nBrief: #9000\nFinishes: #9000\n"
)


def said(cid: int, who: str, text: str) -> dict:
    return {"id": cid, "user": {"login": who}, "body": text}


# The shape of #2350's brief thread: a launcher's start and a builder's take, no correction.
THREAD = [
    said(200, "maintainer-example", "Started: cb9000 2026-12-08 01:00 UTC by the launcher"),
    said(210, "builder-example", "taken: cb9000 2026-12-08"),
]
CORRECTED = [*THREAD, said(300, "maintainer-example", "Correction: #9000 answer 2 is narrower")]
UNAPPLIED = "prepush: a brief correction 300 is not named in Corrections applied:"
REFUSED = "prepush: the option is refused (option: --brief-comments)"
GIT_ENV = {
    "GIT_AUTHOR_NAME": "Example",
    "GIT_AUTHOR_EMAIL": "example@example.com",
    "GIT_COMMITTER_NAME": "Example",
    "GIT_COMMITTER_EMAIL": "example@example.com",
}
# The head's prepush with every step after pr-body passing at once: only pr-body is under test.
DRIVER = (
    "import sys\n"
    "sys.path.insert(0, sys.argv[1])\n"
    "import prepush\n"
    "prepush.verdict_authors = lambda _root: {authors!r}\n"
    "for name in ('lint', 'governance', 'secret_scan', 'tests'):\n"
    "    setattr(prepush, name, lambda *a, **k: prepush.Step('ok', ''))\n"
    "sys.exit(prepush.main(sys.argv[2:]))\n"
).format(authors=AUTHORS)


def git(root: Path, *args: str) -> None:
    subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *args], cwd=root, capture_output=True, check=True, env={**os.environ, **GIT_ENV}
    )  # fmt: skip


def checkout(tmp_path: Path) -> Path:
    """A checkout whose origin is on GitHub, as a conductor's clone is, with one commit."""
    root = tmp_path / "work"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    (root / "README.md").write_text("example\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "base")
    git(root, "remote", "add", "origin", "https://github.com/example/agk.git")
    return root


def sandboxed(tmp_path: Path, root: Path, *args: str) -> subprocess.CompletedProcess:
    """The record run's sandbox: `env -i` with only PATH and an empty scratch HOME, and a `gh`
    that fails as one without a sign-in does (exit 4), never reaching the network."""
    bin_dir, home = tmp_path / "bin", tmp_path / "home"
    bin_dir.mkdir(exist_ok=True)
    home.mkdir(exist_ok=True)
    gh = bin_dir / "gh"
    gh.write_text("#!/bin/sh\necho 'gh: not signed in' >&2\nexit 4\n", encoding="utf-8")
    gh.chmod(0o755)
    body = tmp_path / "body.md"
    body.write_text(GOOD, encoding="utf-8")
    sandbox = ["env", "-i", f"PATH={bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"]
    run = [sys.executable, "-I", "-c", DRIVER, str(SCRIPTS), "--base", "main", "--body", str(body)]
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        [*sandbox, f"HOME={home}", *run, *args], cwd=root, capture_output=True, text=True
    )  # fmt: skip


def saved(tmp_path: Path, comments: object, name: str = "comments.json") -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(comments), encoding="utf-8")
    return path


# (a) prepush.py --brief-comments FILE (answers 2 and 3)


def test_the_sandboxed_pr_body_step_passes_with_the_comments_file(tmp_path):
    root = checkout(tmp_path)
    done = sandboxed(tmp_path, root, "--brief-comments", str(saved(tmp_path, THREAD)))
    assert "prepush: pr-body ok" in done.stdout, done.stdout + done.stderr
    assert done.returncode == 0 and "prepush: all steps passed" in done.stdout


def test_an_unapplied_correction_in_the_file_still_fails_naming_it(tmp_path):
    root = checkout(tmp_path)
    done = sandboxed(tmp_path, root, "--brief-comments", str(saved(tmp_path, CORRECTED)))
    assert done.returncode == 1 and "prepush: pr-body FAIL" in done.stdout
    assert UNAPPLIED in done.stdout and "stopped at pr-body" in done.stdout


def test_without_the_option_and_without_a_sign_in_it_fails_as_today(tmp_path):
    root = checkout(tmp_path)
    done = sandboxed(tmp_path, root)
    assert done.returncode == 1 and "prepush: pr-body FAIL" in done.stdout
    assert prepush.CORRECTION_UNREAD in done.stdout


def test_an_empty_list_is_no_correction_and_passes(tmp_path):
    root = checkout(tmp_path)
    done = sandboxed(tmp_path, root, "--brief-comments", str(saved(tmp_path, [])))
    assert done.returncode == 0 and "prepush: pr-body ok" in done.stdout


@pytest.mark.parametrize("case", ["missing", "folder", "not-json", "object", "link"])
def test_a_bad_comments_file_is_refused_naming_the_option(tmp_path, case):
    root = checkout(tmp_path)
    path = tmp_path / "comments.json"
    if case == "folder":
        path.mkdir()
    elif case == "not-json":
        path.write_text("Correction: example\n", encoding="utf-8")
    elif case == "object":
        path.write_text(json.dumps({"id": 300}), encoding="utf-8")
    elif case == "link":
        path.symlink_to(saved(tmp_path, THREAD, "real.json"))
    done = sandboxed(tmp_path, root, "--brief-comments", str(path))
    assert done.returncode == 2 and REFUSED in done.stdout + done.stderr
    assert "prepush: pr-body" not in done.stdout and "Correction: example" not in done.stdout


def test_the_option_without_a_file_is_a_usage_error(tmp_path):
    with pytest.raises(prepush.Usage):
        prepush.parse_args(["--brief-comments"])
    assert "--brief-comments FILE" in prepush.USAGE


def test_the_given_comments_replace_only_the_github_read(tmp_path, monkeypatch):
    """Answer 3: the same judgement; answer 4: personal mode still reads the sidecar."""
    monkeypatch.setattr(prepush, "verdict_authors", lambda _root: AUTHORS)
    monkeypatch.setattr(prepush, "github_comments", pytest.fail)
    monkeypatch.setattr(prepush, "personal_table", lambda _root: None)
    assert prepush.brief_correction(tmp_path, GOOD, CORRECTED) == UNAPPLIED
    assert prepush.brief_correction(tmp_path, GOOD + "Corrections applied: 300\n", CORRECTED) is None
    assert prepush.brief_correction(tmp_path, "Summary: no brief line\n", None) is None
    (tmp_path / "forge").mkdir()
    (tmp_path / "forge" / "comments-9000.json").write_text(json.dumps(THREAD), encoding="utf-8")
    monkeypatch.setattr(prepush, "personal_table", lambda _root: {"forge": "files"})
    assert prepush.brief_correction(tmp_path, GOOD, CORRECTED) is None  # the sidecar's thread


def test_a_queued_run_keeps_the_option(tmp_path, monkeypatch):
    seen: list = []
    monkeypatch.setattr(prepush.heavy_lock, "queue_self", lambda *a: seen.append(a[3]) or 0)
    path = saved(tmp_path, THREAD)
    options = prepush.parse_args(["--record", "--queue", "--brief-comments", str(path)])
    assert prepush.queued(options) == 0
    assert seen == [["--record", "auto", "--brief-comments", os.path.abspath(path)]]


# (b) conductor.py record_in (answer 1)


class CommentRuns(Runs):
    """The stubbed runs, also keeping the comments file the head's prepush was given."""

    def __init__(self, clone: Path, new: str) -> None:
        super().__init__(clone, new)
        self.given: list = []

    def __call__(self, argv: list[str], cwd: Path) -> tuple[int, str]:
        if "prepush.py" in " ".join(argv) and "--brief-comments" in argv:
            path = Path(argv[argv.index("--brief-comments") + 1])
            assert path.is_absolute() and path.is_file() and not path.is_symlink()
            assert path.parent == self.clone / ".git" / "agk"  # the run's scratch folder
            self.given.append(json.loads(path.read_text(encoding="utf-8")))
        return super().__call__(argv, cwd)


def test_record_in_reads_the_brief_and_passes_its_comments(tmp_path, monkeypatch):
    clone, origin, head, new = local_world(tmp_path)
    stub, runs = LocalStub(origin, head, new), CommentRuns(clone, new)
    local_stubbed(monkeypatch, stub, runs)
    read: list = []
    monkeypatch.setattr(prepush, "github_comments", lambda root, n: read.append(n) or THREAD)
    assert conductor.main(["reprove", "--pr", "7", "--apply"], clone) == 0
    assert read == [70] and runs.given == [THREAD]  # BODY's `Brief: #70`
    assert f"Local evidence: {new} " in posted(stub)[0]
    no_worktree(clone)
    assert not (clone / ".git" / "agk" / "reprove-7.comments.json").exists()


def test_a_failed_read_ends_none_and_runs_nothing(tmp_path, monkeypatch, capsys):
    clone, origin, head, new = local_world(tmp_path)
    stub, runs = LocalStub(origin, head, new), CommentRuns(clone, new)
    local_stubbed(monkeypatch, stub, runs)
    monkeypatch.setattr(prepush, "github_comments", lambda root, n: None)
    assert conductor.main(["reprove", "--pr", "7", "--apply"], clone) == 3
    [text] = posted(stub)
    assert text.startswith(f"body=Report: {new} {REPORT}\n")
    assert "Local evidence: none (the brief's comments cannot be read)" in text
    assert runs.argv == [] and "```json" not in text
    no_worktree(clone)


def test_a_body_without_a_brief_line_reads_nothing_and_passes_no_option(tmp_path, monkeypatch):
    clone, origin, head, new = local_world(tmp_path)
    body = BODY.replace("Brief: #70", "Brief: #70 none")
    stub, runs = LocalStub(origin, head, new, body=body), CommentRuns(clone, new)
    local_stubbed(monkeypatch, stub, runs)
    monkeypatch.setattr(prepush, "github_comments", pytest.fail)
    assert conductor.main(["reprove", "--pr", "7", "--apply"], clone) == 0
    assert [Path(a[5 if a[0] == "env" else 1]).name for a in runs.argv] == [
        "prepush.py",
        "evidence.py",
    ]
    assert "--brief-comments" not in runs.argv[0] and runs.given == []


def test_the_new_test_file_is_mapped_to_both_scripts():
    import tomllib

    data = tomllib.loads((SCRIPTS.parents[1] / "agk.toml").read_text(encoding="utf-8"))
    mapped = {
        entry["code"]
        for entry in data["testing"]["map"]
        if "tests/kit/test_light_reprove_brief_comments.py" in entry.get("tests", [])
    }
    assert {"scripts/agk/conductor.py", "scripts/agk/prepush.py"} <= mapped
