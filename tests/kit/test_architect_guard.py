"""Tests of .claude/hooks/architect_guard.py (SPEC-0013 rule 9): a table of commands and paths.

The hook is run as Claude Code runs it: JSON on stdin, a denial as JSON on stdout, an allow as
no output. No test uses the network.
"""

from __future__ import annotations

import json
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[2] / ".claude" / "hooks" / "architect_guard.py"
RULE9_MARK = "architect guard rule 9"


def run_hook(payload: object, project: Path):
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(HOOK)],
        input=payload if isinstance(payload, str) else json.dumps(payload),
        capture_output=True,
        text=True,
        env={"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": str(project)},
    )


def denied(out: str) -> dict | None:
    return json.loads(out)["hookSpecificOutput"] if out.strip() else None


@pytest.fixture
def project(tmp_path: Path) -> Path:
    (tmp_path / "docs").mkdir()
    (tmp_path / "constitution").mkdir()
    (tmp_path / "scripts").mkdir()
    set_origin(tmp_path, "https://github.com/o/r.git")
    return tmp_path


def set_origin(project: Path, *urls: str) -> None:
    git_dir = project / ".git"
    git_dir.mkdir(exist_ok=True)
    lines = ["[core]", "\trepositoryformatversion = 0"]
    if urls:
        lines.append('[remote "origin"]')
        lines += [f"\turl = {u}" for u in urls]
        lines.append("\tfetch = +refs/heads/*:refs/remotes/origin/*")
    (git_dir / "config").write_text("\n".join(lines) + "\n", encoding="utf-8")


WRITE_OK = [
    "docs/notes.md",
    "docs/runs/new/deep/file.md",
    "constitution/vision.md",
    "./docs/a.md",
]
WRITE_NO = [
    "scripts/agk/x.py",
    "constitution/principles.md",
    "CLAUDE.md",
    "docs/../scripts/x.py",
    "../outside.md",
    "/etc/passwd",
    "docsx/a.md",
    "constitution/vision.md.bak",
    "",
]


@pytest.mark.parametrize("tool", ["Edit", "Write", "MultiEdit"])
@pytest.mark.parametrize("path", WRITE_OK)
def test_ac1_writes_under_docs_and_the_vision_are_allowed(project, tool, path):
    """REQ-020 AC1: rule 9 (Edit and Write only under docs/ and constitution/vision.md)."""
    proc = run_hook({"tool_name": tool, "tool_input": {"file_path": path}}, project)
    assert proc.returncode == 0 and proc.stdout == ""


@pytest.mark.parametrize("tool", ["Edit", "Write", "MultiEdit"])
@pytest.mark.parametrize("path", WRITE_NO)
def test_ac1_writes_elsewhere_are_denied_without_naming_the_path(project, tool, path):
    """REQ-020 AC1: rule 9."""
    proc = run_hook({"tool_name": tool, "tool_input": {"file_path": path}}, project)
    verdict = denied(proc.stdout)
    assert proc.returncode == 0 and verdict["permissionDecision"] == "deny"
    assert (
        verdict["hookEventName"] == "PreToolUse"
        and RULE9_MARK in verdict["permissionDecisionReason"]
    )
    assert path not in verdict["permissionDecisionReason"] or path == ""


def test_ac1_an_absolute_path_inside_docs_is_allowed_and_a_symlink_out_is_not(project, tmp_path):
    """REQ-020 AC1: rule 9 (the real path decides)."""
    assert (
        run_hook(
            {"tool_name": "Write", "tool_input": {"file_path": str(project / "docs" / "a.md")}},
            project,
        ).stdout
        == ""
    )
    outside = tmp_path.parent / "outside-target"
    outside.mkdir(exist_ok=True)
    (project / "docs" / "link").symlink_to(outside)
    proc = run_hook({"tool_name": "Write", "tool_input": {"file_path": "docs/link/x.md"}}, project)
    assert denied(proc.stdout)["permissionDecision"] == "deny"


def test_ac1_a_notebook_edit_is_judged_by_its_notebook_path(project):
    """REQ-020 AC1: rule 9."""
    ok = {"tool_name": "NotebookEdit", "tool_input": {"notebook_path": "docs/n.ipynb"}}
    no = {"tool_name": "NotebookEdit", "tool_input": {"notebook_path": "src/n.ipynb"}}
    assert run_hook(ok, project).stdout == "" and denied(run_hook(no, project).stdout)


BASH_OK = [
    "git status",
    "git diff origin/main...HEAD",
    "git log --oneline -5",
    "git show HEAD:docs/requirements.md",
    "git branch --show-current",
    "git branch --list",
    "git rev-parse HEAD",
    "git grep -n marker docs",
    "git grep -i --count needle -- docs",
    "git log --oneline --stat --name-only -5",
    "git diff --stat --name-only origin/main...HEAD",
    "git show --format=%H -s HEAD",
    "gh api repos/o/r/pulls/7",
    "gh api --method GET repos/o/r/pulls/7/files",
    "gh api -X GET repos/o/r/issues/7/comments --jq .[].body",
    "gh api -XGET repos/o/r/pulls/7",
    "gh api -X=GET repos/o/r/pulls/7 --paginate",
    "gh api --method GET repos/o/r/actions/runs -f status=success",
    "gh api --method POST repos/o/r/issues/7/comments -f body='Verdict: cleared abc1234'",
    "date -u",
    "date -u +%F",
    "make governance",
    "make -f agk.mk agk-governance",
    "python3 scripts/agk/check_specs.py --base origin/main",
    "python3 scripts/agk/facts.py --today 2026-10-19 .",
]
BASH_NO = [
    "git push origin HEAD",
    "git commit -m x",
    "git checkout main",
    "git reset --hard",
    "git branch newname",
    "git branch -D x",
    "git diff --output=x.patch",
    "git grep -Opython3 marker docs/x.py",
    "git grep -O python3 marker docs/x.py",
    "git grep -nOpython3 marker docs/x.py",
    "git grep --open-files-in-pager=python3 marker docs/x.py",
    "git grep --open-files-in-pager python3 marker",
    "git grep --open-files marker",
    "git grep --open marker",
    "git diff --ext-diff",
    "git diff --ext HEAD",
    "git diff --textconv HEAD",
    "git show --textconv HEAD:docs/x.py",
    "git log --show-signature",
    "git log --paginate",
    "git cat-file --filters HEAD:docs/x.py",
    "git cat-file --textconv HEAD:docs/x.py",
    "git log --output=x",
    "git grep --exec-path",
    "git log --git-dir=/tmp/x",
    "git blame -O x docs/a.md",
    "gh api --method POST repos/rs/cors/issues/1/comments -f body=hi",
    "gh api --method POST repos/o/other/issues/1/comments -f body=hi",
    "gh api --method POST repos/other/r/issues/1/comments -f body=hi",
    "git -c core.pager=sh status",
    "git status; rm -rf docs",
    "git status && make test",
    "git status | sh",
    "git log > out.txt",
    "git log $(whoami)",
    "git log `whoami`",
    "gh pr merge 7",
    "gh pr view 7",
    "gh api graphql -f query=x",
    "gh api --method PUT repos/o/r/pulls/7/merge",
    "gh api --method DELETE repos/o/r/git/refs/heads/x",
    "gh api --method POST repos/o/r/pulls/7/merge",
    "gh api --method POST repos/o/r/issues/7/labels -f labels=x",
    "gh api repos/o/r/pulls/7 -f title=x",
    "gh api --method POST repos/o/r/issues/7/comments --input body.json",
    "gh api -XPUT repos/o/r/pulls/7/merge",
    "gh api -X=PUT repos/o/r/pulls/7/merge",
    "gh api -XDELETE repos/o/r/issues/comments/9",
    "gh api -X=DELETE repos/o/r/issues/comments/9",
    "gh api --unknown repos/o/r/pulls/7",
    "gh api --unknown=DELETE repos/o/r/pulls/7",
    "gh api -Z repos/o/r/pulls/7",
    "gh api user",
    "gh auth login",
    "make test",
    "make governance && rm x",
    "python3 scripts/agk/proof.py --base a --head b",
    "python3 scripts/agk/init.py .",
    "python3 scripts/agk/facts.py --write",
    "python3 -c 'print(1)'",
    "python3 scripts/agk/../../x.py",
    "rm -rf docs",
    "curl https://example.invalid",
    "echo hi",
    "ls",
    "cat docs/a.md",
    "",
    "date -s 2020-01-01",
]


@pytest.mark.parametrize("command", BASH_OK)
def test_ac1_the_listed_commands_are_allowed(project, command):
    """REQ-020 AC1: rule 9 (the architect's Bash list)."""
    proc = run_hook({"tool_name": "Bash", "tool_input": {"command": command}}, project)
    assert proc.returncode == 0 and proc.stdout == "", command


@pytest.mark.parametrize("command", BASH_NO)
def test_ac1_every_other_command_is_denied_without_echoing_it(project, command):
    """REQ-020 AC1: rule 9 (a merge, a push, a write, an operator, a substitution)."""
    proc = run_hook({"tool_name": "Bash", "tool_input": {"command": command}}, project)
    verdict = denied(proc.stdout)
    assert verdict and verdict["permissionDecision"] == "deny", command
    assert RULE9_MARK in verdict["permissionDecisionReason"]
    assert not command or command not in proc.stdout


def test_ac1_other_tools_and_a_broken_payload(project):
    """REQ-020 AC1: rule 9 (reads are not the guard's business; garbage is denied)."""
    for tool in ("Read", "Grep", "Glob"):
        assert (
            run_hook(
                {"tool_name": tool, "tool_input": {"file_path": "/etc/passwd"}}, project
            ).stdout
            == ""
        )
    for bad in ("not json", "[]", '"x"'):
        proc = run_hook(bad, project)
        assert proc.returncode == 0 and denied(proc.stdout)["permissionDecision"] == "deny"
    assert denied(run_hook({"tool_name": "Bash"}, project).stdout)
    assert denied(run_hook({"tool_name": "Write", "tool_input": {}}, project).stdout)


def test_ac1_the_hook_has_no_network_and_runs_no_command():
    """REQ-020 AC1: rule 9 (static reading)."""
    source = HOOK.read_text(encoding="utf-8")
    assert "subprocess" not in source and "socket" not in source and "urllib" not in source
    assert "os.system" not in source and "eval(" not in source and "exec(" not in source


COMMENT = "gh api --method POST repos/{}/issues/7/comments -f body=hi"


def allowed_comment(project: Path, repo: str) -> bool:
    payload = {"tool_name": "Bash", "tool_input": {"command": COMMENT.format(repo)}}
    return run_hook(payload, project).stdout == ""


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/o/r.git",
        "https://github.com/o/r",
        "git@github.com:o/r.git",
        "ssh://git@github.com/o/r.git",
        "http://local_proxy@127.0.0.1:1234/git/o/r",
    ],
)
def test_ac1_a_comment_post_names_the_repository_of_the_origin_remote(project, url):
    """REQ-020 AC1: rule 9 (a POST goes to this checkout's own repository)."""
    set_origin(project, url)
    assert allowed_comment(project, "o/r")
    assert allowed_comment(project, "O/R")  # GitHub names are not case sensitive
    for other in ("o/x", "x/r", "rs/cors", "o/r/extra"):
        assert not allowed_comment(project, other), (url, other)


def test_ac1_a_comment_post_is_denied_when_the_origin_cannot_be_read(project, tmp_path):
    """REQ-020 AC1: rule 9 (no origin, no .git, two different origins, an odd URL)."""
    set_origin(project)  # a config with no origin remote
    assert not allowed_comment(project, "o/r")
    (project / ".git" / "config").unlink()
    assert not allowed_comment(project, "o/r")
    set_origin(project, "https://github.com/o/r.git", "https://github.com/o/other.git")
    assert not allowed_comment(project, "o/r") and not allowed_comment(project, "o/other")
    set_origin(project, "https://github.com/o/r.git", "git@github.com:o/r.git")
    assert allowed_comment(project, "o/r")  # two urls of the same repository
    set_origin(project, "nonsense")
    assert not allowed_comment(project, "o/r")
    other = tmp_path.parent / "no-git-here"
    other.mkdir(exist_ok=True)
    assert not allowed_comment(other, "o/r")


def test_ac1_a_worktree_checkout_reads_the_common_git_config(project, tmp_path):
    """REQ-020 AC1: rule 9 (`.git` is a file in a worktree)."""
    main = tmp_path.parent / "main-checkout"
    (main / ".git" / "worktrees" / "w").mkdir(parents=True, exist_ok=True)
    set_origin(main, "https://github.com/o/r.git")
    (main / ".git" / "worktrees" / "w" / "commondir").write_text("../..\n", encoding="utf-8")
    work = tmp_path.parent / "worktree-checkout"
    work.mkdir(exist_ok=True)
    (work / ".git").write_text(f"gitdir: {main / '.git' / 'worktrees' / 'w'}\n", encoding="utf-8")
    assert allowed_comment(work, "o/r") and not allowed_comment(work, "x/r")


def test_ac1_reading_any_repository_stays_open(project):
    """REQ-020 AC1: rule 9 (GET is open to any `repos/` path)."""
    for command in (
        "gh api repos/rs/cors/pulls/1",
        "gh api --method GET repos/other/other/issues/3/comments",
    ):
        assert (
            run_hook({"tool_name": "Bash", "tool_input": {"command": command}}, project).stdout
            == ""
        )


# --- a `#` is read the way bash reads it (brief #351, ADR-0199) -----------------------------------

HASH_NO = [
    "git status#;id",
    "git status#;touch z",
    "gh api repos/x/y#;touch z",
    "git log #;id",
    "git status # a comment",
    "git log x#y",
    "git log x\\#y",
    "date -u#",
    "make governance#;id",
    "gh api --method POST repos/o/r/issues/7/comments -f body=see#12",
    "gh api --method POST repos/o/r/issues/7/comments -f body=x #;id",
]
HASH_OK = [
    "gh api --method POST repos/o/r/issues/7/comments -f 'body=Verdict: cleared #12'",
    'gh api --method POST repos/o/r/issues/7/comments -f "body=Verdict: cleared #12"',
    "gh api --method POST repos/o/r/issues/7/comments -f body='see #12;id'",
]


@pytest.mark.parametrize("command", HASH_NO)
def test_a_hash_outside_quotes_is_denied(project, command):
    """REQ-002: brief #351 answers 1 and 3 (bash would run a command the guard never saw)."""
    proc = run_hook({"tool_name": "Bash", "tool_input": {"command": command}}, project)
    verdict = denied(proc.stdout)
    assert verdict and verdict["permissionDecision"] == "deny", command
    assert RULE9_MARK in verdict["permissionDecisionReason"]
    assert command not in proc.stdout


@pytest.mark.parametrize("command", HASH_OK)
def test_a_hash_inside_quotes_stays_allowed(project, command):
    """REQ-002: brief #351 answer 3 (a quoted `#` is one word for bash and for the guard)."""
    proc = run_hook({"tool_name": "Bash", "tool_input": {"command": command}}, project)
    assert proc.returncode == 0 and proc.stdout == "", command


def test_tokens_of_reads_the_words_bash_passes():
    """REQ-002: brief #351 Measured line (before: ['git', 'status']; after: None)."""
    sys.path.insert(0, str(HOOK.parent))
    try:
        import architect_guard as guard
    finally:
        sys.path.remove(str(HOOK.parent))
    assert guard.tokens_of("git status#;id") is None
    assert guard.tokens_of("git status # x") is None
    assert guard.tokens_of("git log 'a #b'") == ["git", "log", "a #b"]
    assert guard.tokens_of('git log "a#b"') == ["git", "log", "a#b"]
    assert guard.tokens_of("git status") == ["git", "status"]


def test_the_method_reader_is_shared_by_the_conductor_guard():
    """REQ-046: brief #531 (fix list on 5ddd126: one reading of the method for both guards)."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / ".claude" / "hooks"))
    import architect_guard
    import conductor_guard

    assert conductor_guard.gh_api_methods is architect_guard.gh_api_methods
    for form, method in [
        (["--method", "post"], "POST"),
        (["--method=Post"], "POST"),
        (["-X", "POST"], "POST"),
        (["-XPOST"], "POST"),
        (["-X=post"], "POST"),
        (["-H", "-XPOST"], None),
        (["-f", "-XPOST"], None),
    ]:
        found = architect_guard.gh_api_methods(["gh", "api", *form, "repos/o/r/issues/7/comments"])
        assert found == ([method] if method else []), form


# --- brief #1758 (ADR-0736): the resolver's governance command ------------------------------------

from test_guard_plugin_forms import (  # noqa: E402
    CLEAN,
    FULL,
    ROOT,
    VARIABLE,
    decision,
    make_project,
)

KIT_ROOT = f"{ROOT}/scripts/agk/kit_root.py"
MODES = ([], ["--review"])


def guard_allows(root: Path, command: str, flags: list[str]) -> bool:
    return decision("architect_guard.py", root, command, *flags) is None


@pytest.mark.parametrize("flags", MODES)
@pytest.mark.parametrize(
    "command",
    [
        f'python3 "{KIT_ROOT}" governance',
        f"python3 {KIT_ROOT} governance",
        f'AGK_BASE=origin/main python3 "{KIT_ROOT}" governance',
        f'AGK_BASE={FULL} python3 "{KIT_ROOT}" governance',
        "make governance",
    ],
)
def test_req078_a_clean_project_runs_the_resolvers_governance(tmp_path, command, flags):
    """REQ-078: brief #1758 answer 1: both modes allow `python3 <plugin>/scripts/agk/kit_root.py
    governance`, the plugin's folder in full, quoted or not, with one optional AGK_BASE before it;
    `make governance` stays allowed."""
    assert guard_allows(make_project(tmp_path, CLEAN), command, flags), command


@pytest.mark.parametrize("flags", MODES)
@pytest.mark.parametrize(
    "command",
    [
        "python3 scripts/agk/kit_root.py governance",
        "AGK_BASE=origin/main python3 ./scripts/agk/kit_root.py governance",
        "make governance",
    ],
)
def test_req078_an_installed_project_runs_the_same_command(tmp_path, command, flags):
    """REQ-078: brief #1758 answer 3: one rule in both layouts; installed, `<kit>` is
    scripts/agk."""
    assert guard_allows(make_project(tmp_path, "", installed=True), command, flags), command


def other_copy(tmp_path: Path) -> str:
    copy = tmp_path / "copy" / "scripts" / "agk"
    copy.mkdir(parents=True)
    (copy / "kit_root.py").write_text("print('x')\n", encoding="utf-8")
    return str(copy / "kit_root.py")


@pytest.mark.parametrize("flags", MODES)
def test_req078_every_neighbour_of_the_governance_command_stays_denied(tmp_path, flags):
    """REQ-078: brief #1758 answer 6: a second segment, another folder, the variable, another
    argument, an option, another variable or a redirect is denied."""
    root = make_project(tmp_path, CLEAN)
    copy = other_copy(tmp_path)
    for command in (
        f'python3 "{KIT_ROOT}" governance; rm -rf x',
        f'python3 "{KIT_ROOT}" governance && rm -rf x',
        f'python3 "{KIT_ROOT}" governance > out.txt',
        f'python3 "{copy}" governance',
        f'python3 {VARIABLE}kit_root.py" governance',
        "python3 ${CLAUDE_PLUGIN_ROOT}/scripts/agk/kit_root.py governance",
        f'python3 "{KIT_ROOT}"',
        f'python3 "{KIT_ROOT}" governance --x',
        f'python3 "{KIT_ROOT}" governance governance',
        f'python3 -I "{KIT_ROOT}" governance',
        f'python3 "{KIT_ROOT}" --form governance',
        f'python3 "{ROOT}/scripts/agk/../agk/kit_root.py" governance',
        f'AGK_BASE=-x python3 "{KIT_ROOT}" governance',
        f'AGK_BASE= python3 "{KIT_ROOT}" governance',
        f'AGK_BASE=a AGK_BASE=b python3 "{KIT_ROOT}" governance',
        f'PYTHONPATH=x python3 "{KIT_ROOT}" governance',
        f'env AGK_BASE=a python3 "{KIT_ROOT}" governance',
        f'AGK_BASE=a python3 "{ROOT}/scripts/agk/traceability.py"',
    ):
        assert not guard_allows(root, command, flags), command


@pytest.mark.parametrize("flags", MODES)
def test_req078_an_installed_project_refuses_the_plugins_path(tmp_path, flags):
    """REQ-078: brief #1758 answer 3 with ADR-0631 decision 2: the plugin's form is read only in a
    clean project."""
    root = make_project(tmp_path, "", installed=True)
    assert not guard_allows(root, f'python3 "{KIT_ROOT}" governance', flags)


# --- brief #2581 (ADR-1050): no `.` or `..` segment in a `gh api` address -------------------------

DOT_RULE_MARK = "architect guard rule 9: a gh api address has a . or .. segment"
CONDUCTOR_HOOK = HOOK.parent / "conductor_guard.py"
DOT_ADDRESSES = [
    "gh api repos/o/r/commits/x/../../check-runs/1/annotations",
    "gh api repos/o/r/commits/x/%2e%2e/%2e%2e/check-runs/1/annotations",
    "gh api repos/o/r/commits/x/%2E%2E/%2E%2E/check-runs/1/annotations",
    "gh api repos/o/r/commits/x/.%2e/check-runs",
    "gh api repos/o/r/pulls/7/./files",
    "gh api repos/o/r/pulls/7/%2e/files",
    "gh api repos/o/r/issues/7/comments/..",
    "gh api /repos/o/r/commits/x/../../check-runs/1/annotations",
    "gh api --method GET repos/o/r/issues/7/../../pulls/7",
    "gh api 'repos/o/r/commits/x/../../check-runs?per_page=1'",
]
DOT_FREE = [
    "gh api repos/o/r/commits/x/check-runs",
    "gh api repos/o/r/pulls/7 --jq '.. | .sha? // empty'",
    "gh api repos/o/r/pulls/7 -q ..",
    "gh api 'repos/o/r/search?q=../x'",
    "gh api repos/o/r/contents/a..b",
    "gh api repos/o/r/branches/v1.2",
    "gh api repos/o/r/contents/.github/x.yml",
    "gh api /repos/o/r/pulls/7",
]


@pytest.mark.parametrize("command", DOT_ADDRESSES)
def test_req071_a_dot_segment_in_the_address_is_refused_with_its_own_line(project, command):
    """REQ-071: brief #2581 answers 1 and 5 (a `..` or `.` segment, plain or `%2e`, is refused)."""
    proc = run_hook({"tool_name": "Bash", "tool_input": {"command": command}}, project)
    verdict = denied(proc.stdout)
    assert verdict and verdict["permissionDecision"] == "deny", command
    assert verdict["permissionDecisionReason"] == DOT_RULE_MARK, command
    assert command not in proc.stdout


@pytest.mark.parametrize("command", DOT_FREE)
def test_req071_dots_that_are_not_a_whole_segment_pass(project, command):
    """REQ-071: brief #2581 answers 2 and 5 (a query, a `--jq` filter, a name with dots, a
    leading `/`)."""
    proc = run_hook({"tool_name": "Bash", "tool_input": {"command": command}}, project)
    assert proc.returncode == 0 and proc.stdout == "", command


def test_req071_a_dot_segment_post_is_refused_too(project):
    """REQ-071: brief #2581 answer 1 (the comment POST reads the same address)."""
    command = "gh api --method POST repos/o/r/issues/7/../../pulls/7/comments -f body=hi"
    proc = run_hook({"tool_name": "Bash", "tool_input": {"command": command}}, project)
    verdict = denied(proc.stdout)
    assert verdict and verdict["permissionDecisionReason"] == DOT_RULE_MARK


def test_req071_both_guards_refuse_the_same_dot_address(project):
    """REQ-071: brief #2581 answer 6 (the class stays closed: the conductor's guard refuses it
    through the shared judge, so a guard that stops using it fails here)."""
    sys.path.insert(0, str(HOOK.parent))
    import architect_guard
    import conductor_guard

    assert conductor_guard.gh_api_allowed is architect_guard.gh_api_allowed
    command = DOT_ADDRESSES[0]
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(project)}
    for hook in (HOOK, CONDUCTOR_HOOK):
        proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
            [sys.executable, str(hook)],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            env={"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": str(project)},
        )
        verdict = denied(proc.stdout)
        assert verdict and verdict["permissionDecision"] == "deny", hook.name
    allowed = DOT_FREE[0]
    proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(CONDUCTOR_HOOK)],
        input=json.dumps({**payload, "tool_input": {"command": allowed}}),
        capture_output=True,
        text=True,
        env={"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": str(project)},
    )
    assert proc.stdout == "", "the conductor still reads a plain address"
