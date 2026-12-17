"""A cleared pull request is held when the default branch moved during its check (brief #2535).

Found-bug #2529: #2522 merged 53 seconds after #2507 and 4 minutes after #2518, onto a default
branch its check before the merge had never seen, and main went red (#2524). The guarded merge
built the would-be merge on the default branch it fetched once, ran governance on it for minutes,
then merged with a `PUT` pinned only to the head. Now it reads the default branch's commit again
after a green check and before the merge call (and before the merge queue's `enqueue`), and when
the branch moved it merges nothing and holds; a read that fails holds too, never read as
unchanged. Every test runs on a checkout in `tmp_path` whose origin is a local bare repository, a
fake `gh` answering from saved responses and a fake `make`, or in process with the network
functions replaced; no network, invented logins, addresses at example.com.
"""

from __future__ import annotations

import ast
import contextlib
import json
import sys
from pathlib import Path

import pytest
from test_merge_cleared_owner import again, checkout
from test_merge_cleared_owner import run as owner_run
from test_merge_cleared_queue import enqueues, queued_run
from test_merge_cleared_verdict import (
    HEAD,
    MERGE,
    MERGE12,
    ON,
    REPO,
    SCRIPT,
    SCRIPTS,
    SHA12,
    calls,
    cleared,
    merge_call,
    merge_cleared_run,
    one_line,
    toml,
)

sys.path.insert(0, str(SCRIPTS))

import merge_cleared  # noqa: E402

MOVED_SHA = "0a1b2c3d4e" * 4  # a commit the default branch moved to during the check
PREFIX = f"merge-cleared #7 {SHA12}: "
MOVED_LINE = f"{PREFIX}held: default branch moved during the check (rule 6)"
UNREAD_LINE = f"{PREFIX}held: GitHub cannot be reached for the merge (rule 6)"
MERGED = f"{PREFIX}merged {MERGE12}"
REF_GET = f"repos/{REPO}/git/ref/heads/main"


def ref(sha: str) -> dict:
    """GitHub's answer to `GET repos/{owner}/{repo}/git/ref/heads/main`."""
    return {"ref": "refs/heads/main", "object": {"type": "commit", "sha": sha}}


def puts(made: list[list[str]]) -> list[list[str]]:
    return [c for c in made if "PUT" in c]


def ref_reads(made: list[list[str]]) -> list[list[str]]:
    return [c for c in made if REF_GET in c]


def conductor_run(tmp_path: Path, **saved):
    return merge_cleared_run(tmp_path, toml(ON), comments=[cleared()], **saved)


# --- answer 1: the re-read and the hold -----------------------------------------------------------


def test_a_branch_that_moved_during_the_check_is_held_and_nothing_is_merged(tmp_path):
    """REQ-046: brief #2535 answer 1 (the check passed on A, the branch is B: no `PUT`)."""
    proc, made = conductor_run(tmp_path, branch_ref=ref(MOVED_SHA))
    assert one_line(proc) == MOVED_LINE and proc.returncode == 3
    assert puts(made) == [], "nothing merged onto a branch the check never saw"
    assert len(ref_reads(made)) == 1, "one GET of the default branch"
    assert [c for c in made if "POST" in c] == [], "nothing recorded or posted"


def test_a_branch_that_did_not_move_merges_as_today(tmp_path):
    """REQ-046: brief #2535 answer 1 (the same commit: merged, as before)."""
    proc, made = conductor_run(tmp_path, branch_ref=ref(MERGE))
    assert one_line(proc) == MERGED and proc.returncode == 0
    assert puts(made) == [merge_call()]
    assert len(ref_reads(made)) == 1
    order = [i for i, c in enumerate(made) if REF_GET in c or "PUT" in c]
    assert "PUT" in made[order[-1]], "the re-read comes before the merge call"


@pytest.mark.parametrize(
    "answer",
    [
        {"http": 502},
        {"http": 404},
        ref("not-a-sha"),
        ref(MOVED_SHA[:39]),
        ref(MOVED_SHA.upper()),
        {"ref": "refs/heads/main"},
        {"object": "commit"},
    ],
    ids=["unreachable", "not-found", "word", "short", "upper", "no-object", "bad-object"],
)
def test_a_read_that_fails_holds_and_is_never_read_as_unchanged(tmp_path, answer):
    """REQ-046: brief #2535 answers 1 and 4 (a failed read, or an answer that is not 40 hex)."""
    proc, made = conductor_run(tmp_path, branch_ref=answer)
    assert one_line(proc) == UNREAD_LINE and proc.returncode == 3
    assert puts(made) == []


def test_a_failing_check_holds_as_before_and_reads_nothing_more(tmp_path):
    """REQ-046: brief #2535 answer 1 (the re-read follows a green check only)."""
    proc, made = conductor_run(tmp_path, branch_ref=ref(MOVED_SHA), premerge_exit=2)
    assert "held: the merge with the default branch fails governance" in one_line(proc)
    assert ref_reads(made) == [] and puts(made) == []


def test_base_moved_compares_the_current_commit_with_the_checked_one(monkeypatch):
    """REQ-046: brief #2535 answer 1 (`base_moved`: one GET, a bool, or a hold on a bad read)."""
    asked: list[str] = []

    def answer(sha):
        def get(endpoint):
            asked.append(endpoint)
            return sha

        return get

    monkeypatch.setattr(merge_cleared, "shared_get", answer(ref(MERGE)))
    assert merge_cleared.base_moved(REPO, "main", MERGE) is False
    assert merge_cleared.base_moved(REPO, "main", MOVED_SHA) is True
    assert asked == [REF_GET, REF_GET]
    for bad in (None, [], ref("x"), {"object": {"sha": 7}}):
        monkeypatch.setattr(merge_cleared, "shared_get", answer(bad))
        with pytest.raises(merge_cleared.Held, match="GitHub cannot be reached for the merge"):
            merge_cleared.base_moved(REPO, "main", MERGE)


# --- answer 3: the owner path and the queue path --------------------------------------------------


def test_the_owner_merge_holds_when_the_branch_moved(tmp_path):
    """REQ-046: brief #2535 answer 3 (`--owner`, a fresh check)."""
    root, bin_dir, log = checkout(tmp_path, branch_ref=ref(MOVED_SHA))
    proc = owner_run(root, bin_dir, "--pr", "7", "--owner")
    assert one_line(proc) == MOVED_LINE and proc.returncode == 3
    assert puts(calls(log)) == []


def test_the_owner_merge_on_a_kept_result_holds_when_the_branch_moved(tmp_path):
    """REQ-046: brief #2535 answer 3 (`--owner` on the result `merge_check_once` kept: the re-read
    is against the commit that result was judged on)."""
    root, bin_dir, log = checkout(tmp_path)
    first = owner_run(root, bin_dir, "--pr", "7", "--sha", HEAD)
    assert "would-be merge: pass" in one_line(first), "the owner hold keeps a passing result"
    saved = tmp_path / "saved.json"
    data = json.loads(saved.read_text(encoding="utf-8"))
    saved.write_text(json.dumps({**data, "branch_ref": ref(MOVED_SHA)}), encoding="utf-8")
    again(root)
    proc = owner_run(root, bin_dir, "--pr", "7", "--owner")
    assert one_line(proc) == MOVED_LINE and proc.returncode == 3
    assert puts(calls(log)) == []


def test_the_owner_merge_merges_when_the_branch_did_not_move(tmp_path):
    """REQ-046: brief #2535 answer 3 (`--owner`, unchanged)."""
    root, bin_dir, log = checkout(tmp_path)
    proc = owner_run(root, bin_dir, "--pr", "7", "--owner")
    assert one_line(proc) == MERGED and proc.returncode == 0
    assert puts(calls(log)) == [merge_call()]


def test_the_queue_is_not_joined_when_the_branch_moved(tmp_path):
    """REQ-046: brief #2535 answer 3 (`[flow] merge_queue = true`: the re-read before `enqueue`)."""
    proc, made = queued_run(tmp_path, branch_ref=ref(MOVED_SHA))
    assert one_line(proc) == MOVED_LINE and proc.returncode == 3
    assert enqueues(made) == [] and puts(made) == []


def test_the_queue_is_joined_when_the_branch_did_not_move(tmp_path):
    """REQ-046: brief #2535 answer 3 (the queue, unchanged)."""
    proc, made = queued_run(tmp_path)
    assert one_line(proc) == f"{PREFIX}queued" and proc.returncode == 0
    assert len(enqueues(made)) == 1


# --- answer 7: the class stays closed -------------------------------------------------------------

CHECKED = "1f2e3d4c5b" * 4  # the default branch's commit the stubbed check ran on
PATHS = [
    ("conductor", {}, False),
    ("owner", {"owner": True}, False),
    ("lapse", {"lapse": True}, False),
    ("queue", {}, True),
]


def stub_world(monkeypatch, queue: bool, current: str) -> list[str]:
    """`outcome` with every read, lock and check replaced: the check passes on CHECKED and the
    default branch now reads CURRENT; the merge and the queue calls are logged, never made."""
    made: list[str] = []
    rules = merge_cleared.Rules({"default_branch": "main"}, {}, [], [], [], queue=queue)
    pull = {"body": "Brief: #500\n", "title": "Example"}

    def check(*args, seen=None, **kwargs):
        if seen is not None:
            seen.append(CHECKED)
        return None

    def get(endpoint):
        assert endpoint == REF_GET, endpoint
        return ref(current)

    def merge(*args, **kwargs):
        made.append("merge")
        return MERGE

    for name, value in {
        "ruled": lambda root, owner=False: rules,
        "repo_of": lambda root: REPO,
        "signed_in": lambda rules: None,
        "merge_lock": lambda root: contextlib.nullcontext(),
        "lapse_recheck": lambda *a: None,
        "authors_of": lambda people: [],
        "holds": lambda *a, **k: (pull, {"id": 1}, [], 41, None, None),
        "queue_mode": lambda repo, rules: queue,
        "read_comments": lambda repo, number: [],
        "removed_since": lambda comments, verdict: False,
        "queue_state": lambda repo, number, sha: ("PR_kwExampleNode7", False),
        "merge_check": check,
        "merge_check_once": check,
        "shared_get": get,
        "merge_pull": merge,
        "enqueue": lambda node, sha: made.append("enqueue"),
        "after_merge": lambda *a, **k: (True, True),
    }.items():
        monkeypatch.setattr(merge_cleared, name, value)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv(merge_cleared.MERGE_ENV, "example-merge-token")  # nosec B105 - invented
    return made


@pytest.mark.parametrize(("name", "options", "queue"), PATHS, ids=[p[0] for p in PATHS])
def test_no_merge_path_merges_or_queues_onto_a_moved_branch(monkeypatch, name, options, queue):
    """REQ-046: brief #2535 answer 7 (the conductor, the owner, the lapse merge and the queue)."""
    made = stub_world(monkeypatch, queue, MOVED_SHA)
    line, code = merge_cleared.guarded(Path("."), 7, HEAD, **options)
    assert (line, code) == (MOVED_LINE, 3), name
    assert made == [], f"{name} made the merge call onto a moved branch"


@pytest.mark.parametrize(("name", "options", "queue"), PATHS, ids=[p[0] for p in PATHS])
def test_every_merge_path_still_merges_when_the_branch_did_not_move(
    monkeypatch, name, options, queue
):
    """REQ-046: brief #2535 answer 7 (the same paths, unchanged on an unmoved branch)."""
    made = stub_world(monkeypatch, queue, CHECKED)
    _, code = merge_cleared.guarded(Path("."), 7, HEAD, **options)
    assert code == 0 and made == ["enqueue" if queue else "merge"], name


CHECKS = {"merge_check", "merge_check_once", "in_worktree"}  # a governance run on a would-be merge
WRITES = {"merge_pull", "enqueue"}


def called(node: ast.AST) -> list[tuple[int, str]]:
    found = []
    for item in ast.walk(node):
        if isinstance(item, ast.Call):
            name = getattr(item.func, "id", None) or getattr(item.func, "attr", None)
            if isinstance(name, str):
                found.append((item.lineno, name))
    return found


def test_every_function_that_merges_after_a_check_re_reads_the_branch_first():
    """REQ-046: brief #2535 answer 7 (a later merge path that runs governance on a would-be merge
    and then merges or queues without `base_moved` in between fails here). `outcome` names the
    check through a variable, so a function that names a check anywhere counts as checking."""
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    seen = []
    for func in (n for n in tree.body if isinstance(n, ast.FunctionDef)):
        calls_in = called(func)
        names = {n for _, n in calls_in}
        words = {n.id for n in ast.walk(func) if isinstance(n, ast.Name)}
        if not (names & WRITES) or not ((names | words) & CHECKS):
            continue
        seen.append(func.name)
        first_write = min(line for line, n in calls_in if n in WRITES)
        rereads = [line for line, n in calls_in if n in ("base_moved", "moved_hold")]
        assert rereads and min(rereads) < first_write, f"{func.name} merges without the re-read"
    assert seen == ["outcome"], seen
