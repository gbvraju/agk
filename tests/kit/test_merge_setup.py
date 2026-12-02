"""The setup form of the guarded merge: in solo mode with `[steward] run_setup` on, the steward
merges the first install's one setup pull request on the person's recorded chat yes once every
check is green (brief #2269, ADR-0937; SPEC-0039 rule 8 by amendment 275, SPEC-0059 rule 11 by
amendment 276; REQ-072).

Each test builds a scratch origin and clone in `tmp_path` (the head pushed as `refs/pull/7/head`,
as GitHub keeps it) and answers the GitHub reads from a dict; no network, no `gh`, invented logins.
"""

from __future__ import annotations

import json
import subprocess  # nosec B404 - the tests' own scratch repositories, fixed argument lists
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "agk"))
import merge_cleared  # noqa: E402

PERSON = "member-example-1"
OTHER = "member-example-2"
WHO = ("-c", f"user.email={PERSON}@example.com", "-c", f"user.name={PERSON}")
KIT_FILE = "scripts/agk/merge_cleared.py"  # a `verbatim` file of the kit's manifest
ADR = "docs/adr/0002-the-project-settings-chosen-in-setup.md"
SOLO = 'review_mode = "solo"\nexecution = "hosted"\nrequired_checks = ["governance", "proof"]\n'
ONE = f'version: 1\nverdict_authors: ["@{PERSON}"]\nspec_approvers: ["@{PERSON}"]\n'
MERGED = "f" * 40
ASK = "https://example.com/example-org/demo/pull/7#issuecomment-101"


def git(root: Path, *args: str) -> str:
    done = subprocess.run(  # nosec B603 B607 - fixed argument list, the scratch repository
        ["git", "-C", str(root), *WHO, *args], capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


def world(
    tmp_path: Path,
    toml: str = SOLO,
    people: str = ONE,
    extra: dict[str, str] | None = None,
    main_toml: bool = False,
) -> tuple[Path, str]:
    """A scratch origin with one commit on main and the install branch's head as pull request 7."""
    origin, clone = tmp_path / "origin.git", tmp_path / "demo"
    bare = ["git", "init", "-q", "--bare", "-b", "main", str(origin)]
    subprocess.run(bare, check=True)  # nosec B603 - fixed argument list, the scratch origin
    clone.mkdir()
    git(clone, "init", "-q", "-b", "main")
    git(clone, "remote", "add", "origin", str(origin))
    (clone / "README.md").write_text("# demo\n", encoding="utf-8")
    if main_toml:
        (clone / "agk.toml").write_text(SOLO, encoding="utf-8")
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "Start")
    git(clone, "push", "-q", "origin", "main")
    git(clone, "checkout", "-q", "-b", merge_cleared.SETUP_BRANCH)
    files = {"agk.toml": toml, "config/reviewers.yaml": people, KIT_FILE: "kit\n", ADR: "# x\n"}
    for rel, text in {**files, **(extra or {})}.items():
        (clone / rel).parent.mkdir(parents=True, exist_ok=True)
        (clone / rel).write_text(text, encoding="utf-8")
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "Set up AGK")
    head = git(clone, "rev-parse", "HEAD")
    git(clone, "push", "-q", "origin", "HEAD:refs/pull/7/head")
    git(clone, "remote", "set-head", "origin", "main")
    return clone, head


def yes(sha: str, login: str = PERSON) -> dict:
    """The steward's post of the person's recorded chat yes (`steward_owner.py approve`)."""
    body = "\n".join([
        f"Owner lift: #7 {sha}",
        'Owner said (2026-12-01T19:50Z): "yes"',
        f'Asked (2026-12-01T19:49Z): "Shall I add it to your project now?" {ASK} {sha}',
        "Who: ProductOwner",
    ])  # fmt: skip
    return {"id": 9, "user": {"login": login}, "body": body, "performed_via_github_app": None}


def run_setup(
    monkeypatch: pytest.MonkeyPatch,
    clone: Path,
    head: str,
    comments: list[dict] | None = None,
    runs: list[dict] | None = None,
    files: list[str] | None = None,
    rows: list[dict] | None = None,
    pull: dict | None = None,
    evidence: bool = True,
    merges: bool = True,
) -> tuple[int, str, list[list[str]]]:
    made: list[list[str]] = []
    names = files if files is not None else ["agk.toml", "config/reviewers.yaml", KIT_FILE, ADR]
    green = [
        {"name": n, "status": "completed", "conclusion": "success"} for n in ("governance", "proof")
    ]
    answers = {
        "repos/example-org/demo/pulls/7": {
            "head": {"sha": head, "ref": merge_cleared.SETUP_BRANCH},
            "state": "open",
            "draft": False,
            **(pull or {}),
        },
        "user": {"login": PERSON},
    }
    pages = {
        "files": [{"filename": n, "status": "added"} for n in names] + (rows or []),
        "comments": [yes(head)] if comments is None else comments,
        "check-runs": green if runs is None else runs,
        "status": [],
    }

    def read_json(endpoint: str, kind: type, what: str):
        value = answers.get(endpoint.split("?")[0])
        if not isinstance(value, kind):
            raise merge_cleared.Unreadable(what)
        return value

    def read_pages(endpoint: str, what: str, key: str | None = None):
        return pages[endpoint.split("?")[0].rsplit("/", 1)[-1]]

    def write_once(args: list[str], env=None):
        made.append(args)
        if "PUT" in args:
            return (0, json.dumps({"merged": True, "sha": MERGED}), "") if merges else (1, "", "")
        return 0, "{}", ""

    monkeypatch.setattr(merge_cleared.kit_root, "kit_file", lambda root, rel: ROOT / rel)
    monkeypatch.setattr(merge_cleared, "read_json", read_json)
    monkeypatch.setattr(merge_cleared, "read_pages", read_pages)
    monkeypatch.setattr(merge_cleared, "write_once", write_once)
    monkeypatch.setattr(merge_cleared, "repo_of", lambda root: "example-org/demo")
    monkeypatch.setattr(merge_cleared, "setup_evidence", lambda root, sha: evidence)
    line, code = merge_cleared.setup_guarded(clone, 7, head)
    return code, line, made


def held(code: int, line: str, made: list[list[str]], words: str) -> None:
    assert code == merge_cleared.EXIT_HELD, line
    assert " held: " in line and words in line, line
    assert not [c for c in made if "PUT" in c], made


def test_req072_the_setup_form_merges_the_first_install_on_the_recorded_yes(tmp_path, monkeypatch):
    """REQ-072: answer 2: every rule holds: one squash merge pinned to the head, one `Merged:`."""
    clone, head = world(tmp_path)
    code, line, made = run_setup(monkeypatch, clone, head)
    assert code == 0, line
    assert line == f"merge-cleared #7 {head[:12]}: merged {MERGED[:12]} (setup)"
    put = [c for c in made if "PUT" in c]
    assert len(put) == 1 and f"sha={head}" in put[0] and "merge_method=squash" in put[0]
    posted = [c for c in made if "PUT" not in c]
    assert len(posted) == 1 and any(a.startswith("body=Merged: #7") for a in posted[0])


def test_req072_a_default_branch_holding_agk_toml_is_never_a_setup(tmp_path, monkeypatch):
    """REQ-072: answer 6: after the install merged, `--setup` holds; the conductor's path
    applies."""
    clone, head = world(tmp_path, main_toml=True)
    held(*run_setup(monkeypatch, clone, head), "path class: agk.toml")


def test_req072_a_file_outside_the_install_holds(tmp_path, monkeypatch):
    """REQ-072: answer 2: only the manifest's files, agk.toml, the reviewers file and one ADR."""
    clone, head = world(tmp_path)
    names = ["agk.toml", "config/reviewers.yaml", "src/app.py"]
    held(*run_setup(monkeypatch, clone, head, files=names), "path class: kit/manifest.json")


def test_req072_two_people_listed_holds(tmp_path, monkeypatch):
    """REQ-072: answer 2: solo is exactly one person, the signed-in login."""
    two = f'version: 1\nverdict_authors: ["@{PERSON}", "@{OTHER}"]\nspec_approvers: ["@{PERSON}"]\n'
    clone, head = world(tmp_path, people=two)
    held(*run_setup(monkeypatch, clone, head), "setting: verdict_authors")


def test_req072_another_signed_in_login_holds(tmp_path, monkeypatch):
    """REQ-072: answer 2: the one listed person must be the signed-in login."""
    other = ONE.replace(PERSON, OTHER)
    clone, head = world(tmp_path, people=other)
    held(*run_setup(monkeypatch, clone, head), "setting: verdict_authors")


def test_req072_run_setup_off_holds_naming_the_setting(tmp_path, monkeypatch):
    """REQ-072: answer 5: `run_setup = false` keeps today's path; the person merges."""
    clone, head = world(tmp_path, toml=SOLO + "\n[steward]\nrun_setup = false\n")
    held(*run_setup(monkeypatch, clone, head), "setting: steward.run_setup")


@pytest.mark.parametrize(
    ("runs", "words"),
    [
        ([{"name": "governance", "status": "in_progress"}], "checks pending"),
        ([{"name": "governance", "status": "completed", "conclusion": "failure"},
          {"name": "proof", "status": "completed", "conclusion": "success"}], "governance failed"),
        ([], "checks missing (setting: Actions on the repository)"),
    ],
)  # fmt: skip
def test_req072_a_check_not_green_holds(tmp_path, monkeypatch, runs, words):
    """REQ-072: answer 6: pending, red and missing checks each hold, naming what to do."""
    clone, head = world(tmp_path)
    held(*run_setup(monkeypatch, clone, head, runs=runs), words)


def run(name: str, ident: int, conclusion: str) -> dict:
    return {"id": ident, "name": name, "status": "completed", "conclusion": conclusion}


@pytest.mark.parametrize(
    "runs",
    [
        [run("governance", 1, "cancelled"), run("governance", 2, "success"),
         run("proof", 3, "success")],
        [run("governance", 1, "success"), run("proof", 2, "success"),
         run("agk-route", 3, "skipped")],
        [run("governance", 1, "skipped"), run("governance", 2, "success"),
         run("proof", 3, "success")],
    ],
)  # fmt: skip
def test_req072_only_the_latest_run_of_a_name_counts_and_skipped_is_not_red(
    tmp_path, monkeypatch, runs
):
    """REQ-072: answer 6, the fix list of a90220ad item 1: runs are read as `ci_evidence` reads
    them (`route.latest_runs`): an older cancelled run beside a newer green one, or a name with
    only a skipped run, does not hold the setup."""
    clone, head = world(tmp_path)
    code, line, made = run_setup(monkeypatch, clone, head, runs=runs)
    assert code == 0, line
    assert len([c for c in made if "PUT" in c]) == 1, made


def test_req072_a_latest_cancelled_run_still_holds(tmp_path, monkeypatch):
    """REQ-072: answer 6: a cancelled run newer than the green one is the latest: it holds."""
    clone, head = world(tmp_path)
    runs = [run("governance", 1, "success"), run("governance", 2, "cancelled"),
            run("proof", 3, "success")]  # fmt: skip
    held(*run_setup(monkeypatch, clone, head, runs=runs), "governance failed")


@pytest.mark.parametrize(
    "row",
    [
        {"filename": KIT_FILE, "status": "removed"},
        {"filename": "agk.toml", "status": "renamed", "previous_filename": "src/app.py"},
        {"filename": KIT_FILE, "status": "renamed"},
    ],
)
def test_req072_a_removed_or_renamed_file_holds(tmp_path, monkeypatch, row):
    """REQ-072: answer 2, the fix list of a90220ad item 2: only additions and the install's own
    edits merge: a removed file, or a file renamed from outside the install, holds."""
    clone, head = world(tmp_path)
    names = ["agk.toml", "config/reviewers.yaml", ADR]
    held(*run_setup(monkeypatch, clone, head, files=names, rows=[row]),
         "path class: kit/manifest.json")  # fmt: skip


def test_req072_a_file_renamed_within_the_install_merges(tmp_path, monkeypatch):
    """REQ-072: answer 2: a rename whose old and new names are both install files is the
    install's own edit."""
    clone, head = world(tmp_path)
    names = ["agk.toml", "config/reviewers.yaml", ADR]
    row = {"filename": KIT_FILE, "status": "renamed", "previous_filename": "config/reviewers.yaml"}
    code, line, _ = run_setup(monkeypatch, clone, head, files=names, rows=[row])
    assert code == 0, line


def test_req072_no_recorded_yes_holds(tmp_path, monkeypatch):
    """REQ-072: answer 6: the person said no, or nothing yet: nothing merges."""
    clone, head = world(tmp_path)
    held(*run_setup(monkeypatch, clone, head, comments=[]), "no recorded yes")


def test_req072_a_yes_for_another_head_holds(tmp_path, monkeypatch):
    """REQ-072: answer 6: the head moved after the yes: the steward asks again."""
    clone, head = world(tmp_path)
    held(*run_setup(monkeypatch, clone, head, comments=[yes("a" * 40)]), "no recorded yes")


def test_req072_a_yes_typed_by_someone_else_holds(tmp_path, monkeypatch):
    """REQ-072: answer 2: only the one listed person's recorded yes counts."""
    clone, head = world(tmp_path)
    held(*run_setup(monkeypatch, clone, head, comments=[yes(head, OTHER)]), "no recorded yes")


def test_req072_a_moved_head_holds(tmp_path, monkeypatch):
    """REQ-072: answer 6: the pull request's head is not the sha the command names."""
    clone, head = world(tmp_path)
    moved = {"head": {"sha": "b" * 40, "ref": merge_cleared.SETUP_BRANCH}}
    held(*run_setup(monkeypatch, clone, head, pull=moved), "head moved")


def test_req072_another_branch_holds(tmp_path, monkeypatch):
    """REQ-072: answer 2: only the install branch of answer 1."""
    clone, head = world(tmp_path)
    other = {"head": {"sha": head, "ref": "feature/example"}}
    held(*run_setup(monkeypatch, clone, head, pull=other), "path class: the setup branch")


def test_req072_a_conflicting_would_be_merge_holds(tmp_path, monkeypatch):
    """REQ-072: answer 6: the default branch moved and the would-be merge fails."""
    clone, head = world(tmp_path)
    git(clone, "checkout", "-q", "main")
    (clone / KIT_FILE).parent.mkdir(parents=True, exist_ok=True)
    (clone / KIT_FILE).write_text("someone else\n", encoding="utf-8")
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "Someone pushed")
    git(clone, "push", "-q", "origin", "main")
    held(*run_setup(monkeypatch, clone, head), "conflict")


def test_req072_team_mode_refuses_naming_review_mode(tmp_path, monkeypatch):
    """REQ-072: answer 5: in team mode a spec approver merges by hand, as today."""
    clone, head = world(tmp_path, toml=SOLO.replace('"solo"', '"team"'))
    code, line, made = run_setup(monkeypatch, clone, head)
    assert code == merge_cleared.EXIT_REFUSED and "setting: review_mode" in line, line
    assert not [c for c in made if "PUT" in c]


def test_req072_personal_mode_refuses_naming_the_personal_table(tmp_path, monkeypatch):
    """REQ-072: answer 5: personal mode has no pull request."""
    clone, head = world(tmp_path, toml=SOLO + '\n[personal]\nforge = "files"\n')
    code, line, _ = run_setup(monkeypatch, clone, head)
    assert code == merge_cleared.EXIT_REFUSED and "setting: [personal]" in line, line


def test_req072_local_mode_needs_the_evidence_record(tmp_path, monkeypatch):
    """REQ-072: answer 5: `execution = "local"` also needs the head's evidence record."""
    clone, head = world(tmp_path, toml=SOLO.replace('"hosted"', '"local"'))
    held(*run_setup(monkeypatch, clone, head, evidence=False), "evidence")


def test_req072_approvals_github_needs_the_persons_own_line(tmp_path, monkeypatch):
    """REQ-072: answer 5: with `approvals = "github"` the steward's post counts for nothing; the
    person's own typed line does."""
    clone, head = world(tmp_path, toml=SOLO + '\n[steward]\napprovals = "github"\n')
    held(*run_setup(monkeypatch, clone, head), "no recorded yes")
    typed = {"id": 10, "user": {"login": PERSON}, "body": f"Owner lift: #7 {head}"}
    code, line, _ = run_setup(monkeypatch, clone, head, comments=[typed])
    assert code == 0, line


def test_req072_the_exact_argument_form_only(tmp_path):
    """REQ-072: answer 3: `--setup --pr <n> <sha>` in that order, a number and a full sha."""
    assert merge_cleared.setup_args(["--setup", "--pr", "7", "a" * 40]) == (7, "a" * 40)
    bad_forms = [
        ["--setup", "--pr", "7"],
        ["--pr", "7", "--setup", "a" * 40],
        ["--setup", "--pr", "x", "a" * 40],
        ["--setup", "--pr", "7", "A" * 40],
    ]
    for bad in bad_forms:
        assert merge_cleared.setup_args(bad) is None
