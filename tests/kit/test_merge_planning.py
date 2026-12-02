"""The planning form of the guarded merge: in solo mode with `[steward] hands = "steward"`, before
the build stage, the steward merges a planning change on the person's recorded chat yes for its
head once every check is green (brief #2276, ADR-0942; SPEC-0039 rule 8 by amendment 280,
SPEC-0059 rule 11 by amendment 281; REQ-072).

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
SOLO = 'review_mode = "solo"\nexecution = "hosted"\nrequired_checks = ["governance", "proof"]\n'
ONE = f'version: 1\nverdict_authors: ["@{PERSON}"]\nspec_approvers: ["@{PERSON}"]\n'
VISION = "constitution/vision.md"
CHARTER = "docs/adr/0003-project-charter.md"
MERGED = "f" * 40
ASK = "https://example.com/example-org/demo/pull/7#issuecomment-101"


def git(root: Path, *args: str) -> str:
    done = subprocess.run(  # nosec B603 B607 - fixed argument list, the scratch repository
        ["git", "-C", str(root), *WHO, *args], capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


def world(
    tmp_path: Path, toml: str = SOLO, people: str = ONE, files: dict[str, str] | None = None
) -> tuple[Path, str]:
    """A scratch origin whose main holds the installed project and a planning branch as pull 7."""
    origin, clone = tmp_path / "origin.git", tmp_path / "demo"
    bare = ["git", "init", "-q", "--bare", "-b", "main", str(origin)]
    subprocess.run(bare, check=True)  # nosec B603 - fixed argument list, the scratch origin
    clone.mkdir()
    git(clone, "init", "-q", "-b", "main")
    git(clone, "remote", "add", "origin", str(origin))
    for rel, text in {"agk.toml": toml, "config/reviewers.yaml": people}.items():
        (clone / rel).parent.mkdir(parents=True, exist_ok=True)
        (clone / rel).write_text(text, encoding="utf-8")
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "Set up AGK")
    git(clone, "push", "-q", "origin", "main")
    git(clone, "checkout", "-q", "-b", "agk/vision")
    for rel, text in (files or {VISION: "# Vision\n", CHARTER: "# Charter\n"}).items():
        (clone / rel).parent.mkdir(parents=True, exist_ok=True)
        (clone / rel).write_text(text, encoding="utf-8")
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "The vision and charter")
    head = git(clone, "rev-parse", "HEAD")
    git(clone, "push", "-q", "origin", "HEAD:refs/pull/7/head")
    git(clone, "remote", "set-head", "origin", "main")
    return clone, head


def yes(sha: str, login: str = PERSON) -> dict:
    """The steward's post of the person's recorded chat yes (`steward_owner.py approve`)."""
    body = "\n".join([
        f"Owner lift: #7 {sha}",
        'Owner said (2026-12-02T06:10Z): "yes"',
        f'Asked (2026-12-02T06:09Z): "Shall I add it to your project now?" {ASK} {sha}',
        "Who: ProductOwner",
    ])  # fmt: skip
    return {"id": 9, "user": {"login": login}, "body": body, "performed_via_github_app": None}


def run_planning(
    monkeypatch: pytest.MonkeyPatch,
    clone: Path,
    head: str,
    comments: list[dict] | None = None,
    runs: list[dict] | None = None,
    files: list[str] | None = None,
    pull: dict | None = None,
    conductor: bool = False,
    evidence: bool = True,
) -> tuple[int, str, list[list[str]]]:
    made: list[list[str]] = []
    names = files if files is not None else [VISION, CHARTER]
    green = [
        {"name": n, "status": "completed", "conclusion": "success"} for n in ("governance", "proof")
    ]
    answers = {
        "repos/example-org/demo/pulls/7": {
            "head": {"sha": head, "ref": "agk/vision"},
            "state": "open",
            "draft": False,
            "mergeable_state": "clean",
            **(pull or {}),
        },
        "user": {"login": PERSON},
    }
    pages = {
        "files": [{"filename": n, "status": "added"} for n in names],
        "comments": [yes(head)] if comments is None else comments,
        "check-runs": green if runs is None else runs,
        "status": [],
        "issues": [{"number": 1, "title": "Conductor"}] if conductor else [],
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
            return 0, json.dumps({"merged": True, "sha": MERGED}), ""
        return 0, "{}", ""

    monkeypatch.setattr(merge_cleared.kit_root, "kit_file", lambda root, rel: ROOT / rel)
    monkeypatch.setattr(merge_cleared, "read_json", read_json)
    monkeypatch.setattr(merge_cleared, "read_pages", read_pages)
    monkeypatch.setattr(merge_cleared, "write_once", write_once)
    monkeypatch.setattr(merge_cleared, "repo_of", lambda root: "example-org/demo")
    monkeypatch.setattr(merge_cleared, "setup_evidence", lambda root, sha: evidence)
    line, code = merge_cleared.planning_guarded(clone, 7, head)
    return code, line, made


def held(code: int, line: str, made: list[list[str]], words: str) -> None:
    assert code == merge_cleared.EXIT_HELD, line
    assert " held: " in line and words in line, line
    assert not [c for c in made if "PUT" in c], made


def refused(code: int, line: str, made: list[list[str]], words: str) -> None:
    assert code == merge_cleared.EXIT_REFUSED and " refused: " in line and words in line, line
    assert not [c for c in made if "PUT" in c], made


def test_req072_the_planning_form_merges_a_charter_on_the_recorded_yes(tmp_path, monkeypatch):
    """REQ-072: answer 3: the vision and its charter ADR (a protected class with its ADR, lifted by
    the same recorded yes) merge once, squash, pinned to the head, with one `Merged:` comment."""
    clone, head = world(tmp_path)
    code, line, made = run_planning(monkeypatch, clone, head)
    assert code == 0, line
    assert line == f"merge-cleared #7 {head[:12]}: merged {MERGED[:12]} (planning)"
    put = [c for c in made if "PUT" in c]
    assert len(put) == 1 and f"sha={head}" in put[0] and "merge_method=squash" in put[0]
    posted = [c for c in made if "PUT" not in c]
    assert len(posted) == 1 and any(a.startswith("body=Merged: #7") for a in posted[0])


def test_req072_a_recorded_planning_run_needs_no_command_from_the_person(tmp_path, monkeypatch):
    """REQ-072: answer 8: the answers, a design inventory and the plan each merge on the yes alone:
    the only writes are the merges and their records, none typed by the person."""
    for n, rel in enumerate(["docs/discovery/answers.md", "docs/design/inventory.md",
                             "docs/plan/milestones.md", "docs/requirements.md"]):  # fmt: skip
        clone, head = world(tmp_path / str(n), files={rel: "# x\n"})
        code, line, made = run_planning(monkeypatch, clone, head, files=[rel])
        assert code == 0, line
        assert len([c for c in made if "PUT" in c]) == 1


def test_req072_team_mode_refuses_naming_review_mode(tmp_path, monkeypatch):
    """REQ-072: answer 6: `--planning` is solo only; the kit's own team repository refuses."""
    clone, head = world(tmp_path, toml=SOLO.replace('"solo"', '"team"'))
    refused(*run_planning(monkeypatch, clone, head), "setting: review_mode")


def test_req072_hands_person_holds_naming_the_setting(tmp_path, monkeypatch):
    """REQ-072: answer 6: `hands = "person"` keeps today's path: the person merges."""
    clone, head = world(tmp_path, toml=SOLO + '\n[steward]\nhands = "person"\n')
    held(*run_planning(monkeypatch, clone, head), "setting: steward.hands")


def test_req072_personal_mode_refuses_naming_the_personal_table(tmp_path, monkeypatch):
    """REQ-072: answer 1: personal mode has no pull request."""
    clone, head = world(tmp_path, toml=SOLO + '\n[personal]\nforge = "files"\n')
    refused(*run_planning(monkeypatch, clone, head), "setting: [personal]")


def test_req072_a_running_conductor_refuses_naming_the_stage(tmp_path, monkeypatch):
    """REQ-072: answers 3 and 7: from the build stage the conductor's path applies (Q-2276-3)."""
    clone, head = world(tmp_path)
    held(*run_planning(monkeypatch, clone, head, conductor=True), "the build stage")


def test_req072_two_people_listed_holds(tmp_path, monkeypatch):
    """REQ-072: answer 3: solo is exactly one person, the signed-in login."""
    two = f'version: 1\nverdict_authors: ["@{PERSON}", "@{OTHER}"]\nspec_approvers: ["@{PERSON}"]\n'
    clone, head = world(tmp_path, people=two)
    held(*run_planning(monkeypatch, clone, head), "setting: verdict_authors")


@pytest.mark.parametrize(
    ("name", "klass"),
    [("src/app.py", "src/"), ("agk.toml", "agk.toml"), (".github/workflows/ci.yml", ".github/"),
     ("scripts/agk/merge_cleared.py", "scripts/"), ("constitution/principles.md", "constitution/")],
)  # fmt: skip
def test_req072_a_file_outside_the_planning_paths_holds_naming_its_class(
    tmp_path, monkeypatch, name, klass
):
    """REQ-072: answers 3 and 7: code, a workflow, `agk.toml` or a kit file waits for building."""
    clone, head = world(tmp_path)
    held(*run_planning(monkeypatch, clone, head, files=[VISION, CHARTER, name]),
         f"a file outside the planning paths (path class: {klass})")  # fmt: skip


def test_req072_a_protected_class_without_its_adr_holds(tmp_path, monkeypatch):
    """REQ-072: answer 3, principle 1: the vision alone, with no ADR beside it, holds."""
    clone, head = world(tmp_path)
    held(*run_planning(monkeypatch, clone, head, files=[VISION]), "principle 1")


def test_req072_no_recorded_yes_holds(tmp_path, monkeypatch):
    """REQ-072: answer 7: the person said no, or nothing yet: nothing merges."""
    clone, head = world(tmp_path)
    held(*run_planning(monkeypatch, clone, head, comments=[]), "no recorded yes")


def test_req072_a_yes_for_another_head_holds_as_head_moved(tmp_path, monkeypatch):
    """REQ-072: answer 7: the head moved after the yes: the steward asks again."""
    clone, head = world(tmp_path)
    held(*run_planning(monkeypatch, clone, head, comments=[yes("a" * 40)]), "head moved")


def test_req072_a_yes_by_someone_else_holds(tmp_path, monkeypatch):
    """REQ-072: answer 3: only the one listed person's recorded yes counts."""
    clone, head = world(tmp_path)
    held(*run_planning(monkeypatch, clone, head, comments=[yes(head, OTHER)]), "no recorded yes")


def test_req072_a_moved_head_holds(tmp_path, monkeypatch):
    """REQ-072: answer 3: the pull request's head is not the sha the command names."""
    clone, head = world(tmp_path)
    moved = {"head": {"sha": "b" * 40, "ref": "agk/vision"}}
    held(*run_planning(monkeypatch, clone, head, pull=moved), "head moved")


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
    """REQ-072: answer 7: pending, red and missing checks each hold, naming what to do."""
    clone, head = world(tmp_path)
    held(*run_planning(monkeypatch, clone, head, runs=runs), words)


def test_req072_local_mode_needs_the_evidence_record(tmp_path, monkeypatch):
    """REQ-072: answer 6: `execution = "local"` also needs the head's evidence record."""
    clone, head = world(tmp_path, toml=SOLO.replace('"hosted"', '"local"'))
    held(*run_planning(monkeypatch, clone, head, evidence=False), "evidence")


def test_req072_a_failing_would_be_merge_holds(tmp_path, monkeypatch):
    """REQ-072: answer 7: the default branch moved and the would-be merge fails."""
    clone, head = world(tmp_path)
    git(clone, "checkout", "-q", "main")
    (clone / VISION).parent.mkdir(parents=True, exist_ok=True)
    (clone / VISION).write_text("someone else\n", encoding="utf-8")
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "Someone pushed")
    git(clone, "push", "-q", "origin", "main")
    held(*run_planning(monkeypatch, clone, head), "conflict")


def test_req072_approvals_github_needs_the_persons_own_line(tmp_path, monkeypatch):
    """REQ-072: answer 6: with `approvals = "github"` the steward merges only after the person's
    own typed line."""
    clone, head = world(tmp_path, toml=SOLO + '\n[steward]\napprovals = "github"\n')
    held(*run_planning(monkeypatch, clone, head), "no recorded yes")
    typed = {"id": 10, "user": {"login": PERSON}, "body": f"Owner lift: #7 {head}"}
    code, line, _ = run_planning(monkeypatch, clone, head, comments=[typed])
    assert code == 0, line


def test_req072_the_exact_planning_argument_form_only():
    """REQ-072: answer 3: `--planning --pr <n> <sha>` in that order, a number and a full sha."""
    assert merge_cleared.planning_args(["--planning", "--pr", "7", "a" * 40]) == (7, "a" * 40)
    for bad in (["--planning", "--pr", "7"], ["--pr", "7", "--planning", "a" * 40],
                ["--planning", "--pr", "x", "a" * 40], ["--planning", "--pr", "7", "A" * 40],
                ["--setup", "--pr", "7", "a" * 40]):  # fmt: skip
        assert merge_cleared.planning_args(bad) is None
