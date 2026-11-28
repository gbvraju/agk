"""Kit-only tests of `uninstall.py --handover` (brief #2039 answers 6 to 8; ADR-0843; REQ-009): the
end of a project whose history is replaced. Printed, never run: the tool starts no `git push`, no
`gh` and no network call. The fixture kit and targets of test_uninstall.py; invented data only
(example.com); a `gh` stub on PATH records any call.
"""

from __future__ import annotations

import socket
import subprocess

import pytest
import test_uninstall
import uninstall
from test_uninstall import AGK_TOML, KIT_ROOT, git, init_target, run

kit = test_uninstall.kit
gh_log = test_uninstall.gh_log
pytestmark = pytest.mark.usefixtures("kit")
TOML = AGK_TOML.format(mode="init", version="2.0.0")


def handover(out: list[str]) -> list[str]:
    start = next(i for i, ln in enumerate(out) if ln.startswith("hand-over:"))
    end = next((i for i, ln in enumerate(out) if ln.startswith("next:")), len(out))
    return out[start:end]


def steps(out: list[str]) -> list[str]:
    """The numbered steps' heads, in the order printed."""
    return [ln.split(":", 1)[0] for ln in handover(out) if ln[:1].isdigit()]


ORDER = ["1. sessions", "2. backup", "3. ruleset", "4. fresh commit", "5. check", "6. cleanup"]


def test_the_hand_over_is_printed_in_order_and_no_adr_skeleton(tmp_path, capsys, gh_log):
    """REQ-009: answer 6 (the order, the default branch, the closing facts; Q-UH-1)."""
    target = init_target(tmp_path)
    git(target, "remote", "add", "origin", "https://example.com/demo.git")
    code, out = run(capsys, target, "--handover")
    assert code == 0, out
    assert steps(out) == ORDER
    text = "\n".join(handover(out))
    assert 'git clone --mirror "$(git remote get-url origin)" \'../target-history.git\'' in text
    review = text.index("git status --short --ignored")
    assert review < text.index("git add -A") and ".env" in text[review : text.index("git add -A")]
    assert 'delete or relax the ruleset "agk default branch"' in text
    assert "the `merge` environment" in text and "or push to a new repository instead" in text
    for piece in (
        "git checkout --orphan agk-handover",
        "git add -A",
        "git branch -M main",
        "git push --force origin main",
        "git log --oneline origin/main shows one commit",
        "behind closed pull requests until its support purges them",
        "every clone is made again",
        "the backup is the one copy of the old history",
    ):
        assert piece in text, piece
    assert not any(ln.startswith("Protected classes:") for ln in out)
    assert "no remote named origin" not in text
    assert not gh_log.exists()


def test_the_cleanup_script_comes_in_bash_and_powershell(tmp_path, capsys):
    """REQ-009: answer 6 (branches but the default and tags in groups of 20, runs, caches,
    labels, issues; each form whole)."""
    code, out = run(capsys, init_target(tmp_path), "--handover")
    assert code == 0, out
    lines = handover(out)
    bash = lines[lines.index("bash:") + 1 : lines.index("PowerShell:")]
    pwsh = lines[lines.index("PowerShell:") + 1 :]
    for form in (bash, pwsh):
        body = "\n".join(form)
        assert "refs/heads/main" in body and "20" in body
        assert "git ls-remote --tags --refs origin" in body
        assert "repos/{owner}/{repo}/actions/runs" in body and "-X DELETE" in body
        assert "gh cache delete --all" in body
        assert "agk:build" in body and "agk-product-report" in body and "gh label delete" in body
        assert "The default branch is red" in body and "gh issue close" in body
        assert body.index("gh issue close") < body.index("gh label delete")
    assert any("xargs -r -n 20 git push origin --delete" in ln for ln in bash)
    assert any("$i += 20" in ln for ln in pwsh)


def test_a_default_branch_of_its_own_is_used_everywhere(tmp_path, capsys):
    """REQ-009: answers 8 and 9 (`default_branch`, read before the plan deletes agk.toml)."""
    toml = TOML.replace('default_branch = "main"', 'default_branch = "trunk"')
    target = init_target(tmp_path, **{"agk.toml": toml})
    code, out = run(capsys, target, "--handover", "--write")
    assert code == 0, out
    assert not (target / "agk.toml").exists()
    text = "\n".join(handover(out))
    assert "git push --force origin trunk" in text and "origin/trunk shows one commit" in text
    assert "refs/heads/trunk" in text and "refs/heads/main" not in text
    assert "no remote named origin was found" in text


@pytest.mark.parametrize(
    ("over", "args", "setting"),
    [
        (TOML.replace('"main"', '"-x"'), (), "default_branch"),
        (TOML + "\n[personal]\nforge = \"files\"\n", (), "personal"),
        (TOML, ("--pause",), "--handover"),
        (TOML, ("--agreed", "docs/specs"), "layout"),
    ],
)
def test_refusals_name_the_setting(tmp_path, capsys, over, args, setting):
    """REQ-009: answers 6 and 8 (refused by the setting's name, never a value)."""
    target = init_target(tmp_path, **{"agk.toml": over})
    code, out = run(capsys, target, "--handover", *args)
    assert code != 0
    joined = "\n".join(out) + capsys.readouterr().err
    assert setting in joined and "-x" not in joined.replace("--", "")


def test_local_execution_skips_the_ruleset_and_drops_runs_and_caches(tmp_path, capsys):
    """REQ-009: answer 8 (`execution = "local"`: skip lines; no run and cache steps)."""
    target = init_target(tmp_path, **{"agk.toml": 'execution = "local"\n' + TOML})
    code, out = run(capsys, target, "--handover")
    assert code == 0, out
    lines = handover(out)
    assert steps(out) == ORDER
    assert any(ln.startswith("3. ruleset: skip") for ln in lines)
    body = "\n".join(lines)
    assert "actions/runs" not in body and "gh cache" not in body
    assert "gh label delete" in body and "git ls-remote --tags" in body


def test_the_clean_layout_prints_it_beside_the_history_clean_up(tmp_path, capsys):
    """REQ-009: answer 8 (`[kit] layout = "plugin"`: history_lines stays, the hand-over follows)."""
    toml = TOML + '\n[kit]\nlayout = "plugin"\nplugin_version = "2.0.0"\n'
    code, out = run(capsys, init_target(tmp_path, **{"agk.toml": toml}), "--handover")
    assert code == 0, out
    history = next(i for i, ln in enumerate(out) if ln.startswith("History clean-up"))
    assert history < out.index(handover(out)[0])


def test_without_handover_the_skeleton_prints_as_today(tmp_path, capsys):
    """REQ-009: Q-UH-1 (no `--handover`: no hand-over, the ADR skeleton as before)."""
    code, out = run(capsys, init_target(tmp_path))
    assert code == 0, out
    assert any(ln.startswith("Protected classes:") for ln in out)
    assert not any(ln.startswith("hand-over:") for ln in out)


def test_the_tool_starts_no_push_no_gh_and_no_network(tmp_path, capsys, monkeypatch):
    """REQ-009: answer 10 and SPEC-0001 rule 3 (`subprocess` arguments recorded)."""
    target = init_target(tmp_path)
    calls: list[list[str]] = []
    real = subprocess.run

    def record(args, *a, **k):
        calls.append(list(args))
        return real(args, *a, **k)

    def no_socket(*a, **k):
        raise AssertionError("network")

    monkeypatch.setattr(uninstall.subprocess, "run", record)
    monkeypatch.setattr(socket, "socket", no_socket)
    code, out = run(capsys, target, "--handover", "--write")
    assert code == 0, out
    assert calls and all(c[0] == "git" for c in calls)
    assert not any("push" in c or "fetch" in c or "ls-remote" in c for c in calls)


def test_the_skill_names_the_plugins_copy_and_the_hand_over():
    """REQ-009: answer 7 (any kit version, never upgrade first; the checklist shown whole)."""
    text = (KIT_ROOT / "skills" / "uninstall" / "SKILL.md").read_text(encoding="utf-8")
    assert "never upgrade the project first" in text
    assert "`--handover`" in text and "show it whole" in text


@pytest.mark.parametrize("form", ["legacy", "paused"])
def test_a_legacy_install_and_a_paused_kit_get_the_same_hand_over(tmp_path, capsys, form):
    """REQ-009: answer 8 (`[tool.agk]` in pyproject.toml: main; `paused = true`: no change)."""
    if form == "legacy":
        target = test_uninstall.legacy_target(tmp_path)
    else:
        target = init_target(tmp_path, **{"agk.toml": "paused = true\n" + TOML})
    code, out = run(capsys, target, "--handover")
    assert code == 0, out
    assert steps(out) == ORDER
    assert "git push --force origin main" in "\n".join(handover(out))


def test_a_folder_name_cannot_break_the_backup_line_and_the_run_loops_end():
    """REQ-009: fix list items 3 and 4 (a quoted, plain path; a pass deleting nothing ends)."""
    gh = {"stop": "stop", "labels": ("agk:build",), "issues": ("agk-metrics",), "red": "red"}
    gh["env"] = "merge"
    lines = uninstall.handover.lines({}, '"r"', "my $(rm x) repo", True, gh)
    backup = next(ln for ln in lines if ln.startswith("2. backup"))
    assert "'../my---rm-x--repo-history.git'" in backup and "$(rm" not in backup
    body = "\n".join(lines)
    assert '[ "$n" -gt 0 ] || break' in body and "-and $n -gt 0" in body


def test_an_unreadable_agk_toml_is_said_never_a_default(tmp_path, capsys):
    """REQ-009: fix list item 5 (unknown is never a default; `--write` names the hand-over)."""
    target = init_target(tmp_path, **{"agk.toml": TOML + "[broken\n"})
    code, out = run(capsys, target, "--handover")
    assert code == 0, out
    text = "\n".join(handover(out))
    assert "default_branch could not be read" in text and "origin main" not in text
    assert "git push --force origin <default branch>" in text
    assert any("project_tests could not be read" in ln for ln in out), out
    code, out = run(capsys, init_target(tmp_path / "b"), "--handover", "--write")
    assert code == 0, out
    nxt = next(ln for ln in out if ln.startswith("next:"))
    assert "hand-over" in nxt and "open one pull request" not in nxt
