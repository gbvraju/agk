"""merge_cleared.py build (a): the auto-merge setting and the verdict reader (SPEC-0039 rules 1, 3).

Brief #528, ADR-0263, REQ-046. `merge_cleared.py --pr N --sha SHA` reads `[flow] auto_merge` and
`auto_merge_method` from agk.toml as committed on the default branch of the remote, as last fetched,
judges the latest `Verdict:` comment of the pull request and prints one line. Since build (b) (brief
#531, ADR-0265) a cleared pull request whose other re-checks pass is merged by the one pinned call,
so the saved world here is one the command may merge; since build (c) (brief #551, ADR-0273) it
also holds one open `agk-auto-merge` record issue, a fake `make` for the governance run after the
merge and a local bare remote whose path ends `github.com/<owner>/<repo>.git` holding a fixed
merge commit, so that nothing reaches the network. Every test runs on a git repository in
`tmp_path` and a fake `gh` that answers from saved responses and records its argument lists. No
network; invented logins, addresses at example.com.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest
from test_doctor import doctor, prepare, stub_gh

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "agk"
SCRIPT = SCRIPTS / "merge_cleared.py"
sys.path.insert(0, str(SCRIPTS))

import doctor as doctor_module  # noqa: E402
import merge_cleared  # noqa: E402
import reviewers  # noqa: E402
from common import CheckError  # noqa: E402


def object_sha(kind: str, text: bytes) -> str:
    return hashlib.sha1(f"{kind} {len(text)}\0".encode() + text, usedforsecurity=False).hexdigest()


EMPTY_TREE = object_sha("tree", b"")
STAMP = "Example <example@example.com> 1793000000 +0000"
BASE_TEXT = f"tree {EMPTY_TREE}\nauthor {STAMP}\ncommitter {STAMP}\n\nbase\n".encode()
BASE = object_sha("commit", BASE_TEXT)  # the parent of the merge commit
# the pull request's head: a real commit of the bare remote at `refs/pull/7/head`, so that the
# check before the merge (brief #610) can build the would-be merge with no network
HEAD_TEXT = f"tree {EMPTY_TREE}\nparent {BASE}\nauthor {STAMP}\ncommitter {STAMP}\n\nhead\n"
HEAD_TEXT = HEAD_TEXT.encode()
HEAD = object_sha("commit", HEAD_TEXT)
OLD = "0f9e8d7c6b" * 4
SHA12 = HEAD[:12]
REPO = "example-owner/example-repo"
ON = 'auto_merge = true\nauto_merge_method = "squash"\n'
HIDDEN = "not-for-output"  # a value no output line may ever show
CONDUCTOR = "conductor-two"
BUILDER = "builder-one"
OWNER = "owner-three"
GIT_ENV = {
    "GIT_AUTHOR_NAME": "Example",
    "GIT_AUTHOR_EMAIL": "example@example.com",
    "GIT_COMMITTER_NAME": "Example",
    "GIT_COMMITTER_EMAIL": "example@example.com",
}


# --- fixtures -----------------------------------------------------------------------------------


def git(root: Path, *args: str) -> str:
    env = {**os.environ, **GIT_ENV}
    return subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *args], cwd=root, capture_output=True, text=True, check=True, env=env
    ).stdout


def toml(flow: str, mode: str = "strict", local: bool = False) -> str:
    top = f'default_branch = "main"\npr_mode = "{mode}"\n'
    if local:
        top += 'execution = "local"\n'
    return top + ("[flow]\n" + flow if flow else "")


def remote(tmp_path: Path) -> str:
    """A bare repository standing for GitHub (brief #551): its path ends with
    `github.com/<owner>/<repo>.git`, so the command reads the repository name from it, and its
    `main` is the fixed merge commit MERGE, so a fetch after the merge finds it with no network."""
    bare = tmp_path / "remote" / "github.com" / f"{REPO}.git"
    bare.mkdir(parents=True)
    git(bare, "init", "-q", "--bare", "-b", "main")
    tree = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "hash-object", "-w", "-t", "tree", "--stdin"],
        cwd=bare, input=b"", capture_output=True, check=True,
    ).stdout.decode().strip()  # fmt: skip
    assert tree == EMPTY_TREE
    for text, sha in ((BASE_TEXT, BASE), (MERGE_TEXT, MERGE), (HEAD_TEXT, HEAD)):
        made = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
            ["git", "hash-object", "-w", "-t", "commit", "--stdin"],
            cwd=bare, input=text, capture_output=True, check=True,
        ).stdout.decode().strip()  # fmt: skip
        assert made == sha
    git(bare, "update-ref", "refs/heads/main", MERGE)
    git(bare, "update-ref", "refs/pull/7/head", HEAD)  # GitHub's ref of a pull request's head
    return bare.as_uri()


LOCAL_REMOTE = "local bare remote"  # repo(): use remote() for origin
LISTED = f'version: 1\nverdict_authors: ["@{OWNER}"]\n'  # brief #1709: OWNER's verdict counts


def repo(
    tmp_path: Path,
    main: str,
    head: str | None = None,
    reviewers_yaml: str | None = LISTED,
    origin: str = LOCAL_REMOTE,
) -> Path:
    """A checkout whose `origin/main` holds MAIN; with HEAD, the checkout is a pull request's head
    branch whose agk.toml (committed and in the work tree) says HEAD instead."""
    if origin == LOCAL_REMOTE:
        origin = remote(tmp_path)
    root = tmp_path / "repo"
    root.mkdir(parents=True)
    git(root, "init", "-q", "-b", "main")
    (root / "agk.toml").write_text(main, encoding="utf-8")
    if reviewers_yaml is not None:
        (root / "config").mkdir()
        (root / "config" / "reviewers.yaml").write_text(reviewers_yaml, encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "main")
    git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    if origin:
        git(root, "remote", "add", "origin", origin)
    if head is not None:
        git(root, "checkout", "-q", "-b", "feature")
        (root / "agk.toml").write_text(head, encoding="utf-8")
        git(root, "commit", "-q", "-am", "head")
    return root


def comment(body: str, login: str = OWNER, at: int = 0, cid: int | None = None) -> dict:
    return {
        "id": cid if cid is not None else 1000 + at,
        "body": body,
        "created_at": f"2026-11-04T10:{at:02d}:00Z",
        "user": {"login": login},
    }


def evidence(sha: str = HEAD, check: str = "agrees") -> str:
    """The evidence lines of a verdict in local mode (docs/guides/local-mode.md)."""
    return (
        f"Local evidence: {sha} Evidence check: {check}, head {sha[:12]}, record {sha[:12]}, "
        "governance ok, sample 3 of 3 same exit (conductor's run); proof ok, tests 9 passed\n"
    )


def cleared(sha: str = HEAD, login: str = OWNER, at: int = 5, extra: str | None = None) -> dict:
    body = f"Verdict: cleared {sha}\n\nReviewed against the brief.\n"
    return comment(body + (evidence(sha) if extra is None else extra), login, at)


MERGE_TEXT = f"tree {EMPTY_TREE}\nparent {BASE}\nauthor {STAMP}\ncommitter {STAMP}\n\nmerge\n"
MERGE_TEXT = MERGE_TEXT.encode()
MERGE = object_sha("commit", MERGE_TEXT)  # the merge commit GitHub answers with
MERGE12 = MERGE[:12]
AUTO_ISSUE = {  # the one open `agk-auto-merge` issue of SPEC-0039 rule 7
    "number": 41,
    "title": "Auto merge record",
    "body": "One line per merge.",
    "labels": [{"name": "agk-auto-merge"}],
}
GREEN_RUNS = [
    {"id": 11, "name": "proof", "status": "completed", "conclusion": "success"},
    {"id": 12, "name": "governance", "status": "completed", "conclusion": "success"},
]


def world(**saved: object) -> dict:
    """The saved GitHub answers of a pull request that the command may merge; SAVED replaces any
    of them: `pull`, `comments`, `issues` (the open ones), `runs` (the check runs of the head),
    `files`, `items` (issue or pull number -> its JSON, for `Depends-on`), `merge` (the answer
    of the merge call: a JSON object, or {"http": <code>} for a failure) and `branch_ref` (the
    answer of the default branch's ref, read again before the merge, brief #2535; without it the
    fake answers the bare remote's own branch, as GitHub would)."""
    base = {
        "pull": {
            "number": 7,
            "head": {"sha": HEAD, "repo": {"full_name": REPO}},
            "user": {"login": BUILDER},
            "state": "open",
            "draft": False,
            "labels": [],
            "mergeable_state": "clean",
            "body": "Brief: #500\nAdvances: REQ-046\n",
        },
        "comments": [],
        "issues": [AUTO_ISSUE],
        "runs": GREEN_RUNS,
        "files": [{"filename": "scripts/agk/example.py", "status": "modified", "patch": "+x"}],
        "items": {},
        "commits": [{"sha": HEAD, "commit": {"message": "Example change\n\nA body.\n"}}],
        "merge": {"sha": MERGE, "merged": True, "message": "Pull Request successfully merged"},
    }
    base.update({k: v for k, v in saved.items() if v is not None})
    return base


FAKE_GH = """
import json, os, sys
args = sys.argv[1:]
with open(LOG, 'a', encoding='utf-8') as fh:
    fh.write(json.dumps(args) + '\\n')
with open(LOG + '.token', 'a', encoding='utf-8') as fh:  # which GH_TOKEN each call ran with (#765)
    verb = args[args.index('--method') + 1] if '--method' in args else 'GET'
    target = next((a for a in args if a.startswith('repos/')), '')
    fh.write(json.dumps([verb, target, os.environ.get('GH_TOKEN')]) + '\\n')
if FAIL:
    sys.stderr.write('HTTP 502: Bad Gateway\\n'); sys.exit(1)
data = json.load(open(SAVED, encoding='utf-8'))
method = args[args.index('--method') + 1] if '--method' in args else 'GET'
path = next(a for a in args if a.startswith('repos/'))
route, _, query = path.partition('?')
page = int(query.split('page=')[-1]) if 'page=' in query else 1
parts = route.split('/')[3:]

def paged(items):
    return items[(page - 1) * 100 : page * 100]

def fail(code):
    sys.stderr.write('gh: Example failure (HTTP %d)\\n' % code); sys.exit(1)

if method == 'PUT' and parts[0] == 'pulls' and parts[2:] == ['merge']:
    answer = data['merge']
    if 'http' in answer:
        if answer.get('message'):  # GitHub's own words, as gh prints them (brief #765)
            sys.stderr.write('gh: %s (HTTP %d)\\n' % (answer['message'], answer['http']))
            sys.exit(1)
        fail(answer['http'])
    out = answer
elif method == 'POST' and parts[0] == 'issues' and parts[2:] == ['comments']:
    if data.get('comment_fails'):
        fail(422)
    out = {'id': 5001, 'body': 'posted'}
elif method == 'POST' and parts == ['issues']:
    if data.get('issue_fails'):
        fail(422)
    out = {'number': 95}
elif method == 'PATCH' and parts[0] == 'issues' and len(parts) == 2:
    out = {'number': int(parts[1])}
elif method == 'POST' and parts == ['labels']:
    out = {'name': 'agk-brief'}
elif method == 'GET' and parts == ['labels']:
    out = paged(data.get('labels', []))
elif method == 'POST' and parts[0] == 'statuses':  # the verdict status (brief #853)
    if data.get('status_fails'):
        fail(403)
    out = {'id': 77}
elif method != 'GET':
    fail(405)
elif parts[0] == 'commits' and parts[2:] == ['statuses']:  # the verdict status (brief #853)
    out = paged(data.get('commit_statuses', []))
elif parts[0] == 'commits' and parts[2:] == ['pulls']:  # the head of a status event (brief #853)
    out = data.get('head_pulls', [])
elif parts[0] == 'collaborators' and parts[2:] == ['permission']:  # the author (brief #1709)
    answer = data.get('permission', {'permission': 'write'})
    if 'http' in answer:
        fail(answer['http'])
    out = answer
elif parts[0] == 'pulls' and len(parts) == 2 and parts[1] == '7':
    out = data['pull']
elif parts == ['pulls']:  # the open pull requests, as the merge queue lists them (brief #643)
    out = [data['pull']] if page == 1 else []
elif parts[:2] == ['actions', 'workflows'] and parts[3:] == ['runs']:  # the default branch's runs
    out = {'workflow_runs': data.get('branch_runs', [])}
elif parts[0] == 'pulls' and parts[2:] == ['files']:
    out = paged(data['files'][:3000])  # GitHub lists at most 3,000 files
elif parts[0] == 'pulls' and parts[2:] == ['commits']:
    out = paged(data['commits'][:250])  # GitHub lists at most 250 commits
elif parts[0] == 'issues' and parts[2:] == ['comments']:
    out = paged(data['comments'])
elif parts == ['issues']:
    out = paged(data['issues'])
elif parts[0] == 'commits' and parts[2:] == ['check-runs']:
    runs = paged(data['runs'])
    out = {'total_count': len(data['runs']), 'check_runs': runs}
elif parts[0] == 'commits' and parts[2:] == ['status']:  # the combined status (brief #569)
    statuses = data.get('statuses', [])
    state = data.get('status_state') or ('success' if statuses else 'pending')
    out = {'state': state, 'total_count': len(statuses), 'statuses': paged(statuses)}
elif parts[:2] == ['issues', 'comments'] and len(parts) == 3:  # a record's Final (brief #601)
    if parts[2] not in data.get('record_comments', {}):
        fail(404)
    out = data['record_comments'][parts[2]]
elif parts[0] in ('issues', 'pulls') and len(parts) == 2 and parts[1] in data['items']:
    item = data['items'][parts[1]]
    if parts[0] == 'pulls' and 'pull' in item:
        out = item['pull']
    else:
        out = {k: v for k, v in item.items() if k != 'pull'}
elif parts[:3] == ['git', 'ref', 'heads']:  # the default branch read again (brief #2535)
    if 'branch_ref' in data:
        answer = data['branch_ref']
        if 'http' in answer:
            fail(answer['http'])
        out = answer
    else:  # as GitHub answers: the branch's commit on the bare remote standing for it (remote())
        import pathlib, subprocess
        name = route.split('/', 1)[1].split('/git/')[0] + '.git'
        bare = pathlib.Path(SAVED).parent / 'remote' / 'github.com' / name
        branch = 'refs/heads/' + '/'.join(parts[3:])
        found = subprocess.run(
            ['git', 'rev-parse', '-q', '--verify', branch], cwd=bare, capture_output=True, text=True
        ) if bare.is_dir() else None
        if found is None or found.returncode != 0:
            fail(404)
        out = {'ref': branch, 'object': {'type': 'commit', 'sha': found.stdout.strip()}}
elif parts[0] == 'contents' and '/'.join(parts[1:]) in data.get('contents', {}):
    out = data['contents']['/'.join(parts[1:])]
else:
    fail(404)
print(json.dumps(out))
"""


FAKE_MAKE = """
import json, os, sys
with open(LOG, 'a', encoding='utf-8') as fh:
    seen = {'args': sys.argv[1:], 'env': dict(os.environ), 'cwd': os.getcwd()}
    fh.write(json.dumps(seen) + '\\n')
sys.exit(EXIT if 'AGK_BASE=' + BASE in sys.argv else PRE)  # PRE: the run before the merge
"""


def fake_gh(
    tmp_path: Path,
    pull: object = None,
    comments: object = None,
    fail: bool = False,
    changed: bool = True,
    make_exit: int = 0,
    premerge_exit: int = 0,
    **saved: object,
):
    """A `gh` on PATH that answers from saved JSON (`world`) and logs each argument list; with
    CHANGED, a pull request without `changed_files` is given the number of its saved files."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(parents=True)
    path = tmp_path / "saved.json"
    log = tmp_path / "gh-calls.jsonl"
    if pull is None:
        pull = world()["pull"]
    data = world(pull=pull, comments=comments, **saved)
    if changed and isinstance(data["pull"], dict) and "changed_files" not in data["pull"]:
        data["pull"] = {**data["pull"], "changed_files": len(data["files"])}
    if changed and isinstance(data["pull"], dict) and "commits" not in data["pull"]:
        data["pull"] = {**data["pull"], "commits": len(data["commits"])}
    if isinstance(data["pull"], dict) and "user" not in data["pull"]:  # brief #1709: an author
        data["pull"] = {**data["pull"], "user": {"login": BUILDER}}
    head = data["pull"].get("head") if isinstance(data["pull"], dict) else None
    if isinstance(head, dict) and "repo" not in head:  # brief #1709: a branch of the base repo
        data["pull"] = {**data["pull"], "head": {**head, "repo": {"full_name": REPO}}}
    path.write_text(json.dumps(data), encoding="utf-8")
    script = bin_dir / "gh"
    script.write_text(
        f"#!{sys.executable}\nLOG, SAVED, FAIL = {str(log)!r}, {str(path)!r}, {fail!r}\n" + FAKE_GH,
        encoding="utf-8",
    )
    script.chmod(0o755)
    make = bin_dir / "make"  # the governance runs before (brief #610) and after the merge (#551)
    make.write_text(
        f"#!{sys.executable}\nLOG, EXIT = {str(tmp_path / 'make-calls.jsonl')!r}, {make_exit!r}\n"
        f"PRE, BASE = {premerge_exit!r}, {BASE!r}\n" + FAKE_MAKE,
        encoding="utf-8",
    )
    make.chmod(0o755)
    return bin_dir, log


def merge_call(
    number: int = 7, sha: str = HEAD, message: str = "Merged-by: merge_cleared.py"
) -> list[str]:
    """The one merge call of SPEC-0039 rule 6, pinned to the head, with merge_cleared.py's own
    squash message (brief #557: never GitHub's default, which copies the commit bodies)."""
    return [
        "api",
        "--method",
        "PUT",
        f"repos/{REPO}/pulls/{number}/merge",
        "-f",
        f"sha={sha}",
        "-f",
        "merge_method=squash",
        "-f",
        f"commit_message={message}",
    ]


def calls(log: Path) -> list[list[str]]:
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


def run(root: Path, bin_dir: Path, *args: str):
    # GITHUB_ACTIONS: a CI runner sets it, and the merge queue path reads it (brief #972)
    drop = ("GITHUB_BASE_REF", "AGK_BASE", "CI", "GITHUB_ACTIONS")
    env = {k: v for k, v in os.environ.items() if k not in drop}
    env["PATH"] = f"{bin_dir}{os.pathsep}{env['PATH']}"
    temp = bin_dir.parent / "temp"  # the merge-cleared lock of this test alone
    temp.mkdir(exist_ok=True)
    env["TMPDIR"] = env["TEMP"] = env["TMP"] = str(temp)
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(SCRIPT), *args], cwd=root, capture_output=True, text=True, env=env
    )


def merge_cleared_run(
    tmp_path,
    main,
    comments=None,
    head_toml=None,
    pull=None,
    reviewers_yaml=LISTED,
    origin=LOCAL_REMOTE,
    **saved,
):
    root = repo(tmp_path, main, head_toml, reviewers_yaml, origin)
    bin_dir, log = fake_gh(tmp_path, pull, comments, **saved)
    proc = run(root, bin_dir, "--pr", "7", "--sha", HEAD)
    return proc, calls(log)


def one_line(proc) -> str:
    lines = proc.stdout.splitlines()
    assert len(lines) == 1, proc.stdout + proc.stderr
    return lines[0]


# --- rule 1: the setting ------------------------------------------------------------------------

MODES = [("strict", False), ("flow", False), ("strict", True), ("flow", True)]
OFF_CASES = [
    ("", "auto_merge"),  # no [flow] table
    ('assign = "next"\n', "auto_merge"),  # the table without the key
    ('auto_merge = false\nauto_merge_method = "squash"\n', "auto_merge"),
    ("auto_merge = false\n", "auto_merge"),
    (f'auto_merge = "{HIDDEN}"\nauto_merge_method = "squash"\n', "auto_merge"),
    ('auto_merge = 1\nauto_merge_method = "squash"\n', "auto_merge"),
    ('auto_merge = "true"\nauto_merge_method = "squash"\n', "auto_merge"),
    ('auto_merge = true\nauto_merge_method = "merge"\n', "auto_merge_method"),
    (f'auto_merge = true\nauto_merge_method = "{HIDDEN}"\n', "auto_merge_method"),
    ('auto_merge = true\nauto_merge_method = "Squash"\n', "auto_merge_method"),
    ("auto_merge = true\nauto_merge_method = 1\n", "auto_merge_method"),
    ("auto_merge = true\n", "auto_merge_method"),
]


@pytest.mark.parametrize(("mode", "local"), MODES)
@pytest.mark.parametrize(("flow", "setting"), OFF_CASES)
def test_every_setting_but_true_with_squash_merges_nothing_and_names_the_setting(
    tmp_path, mode, local, flow, setting
):
    """REQ-046 AC1: SPEC-0039 rule 1, in strict and flow and with execution local."""
    proc, made = merge_cleared_run(tmp_path, toml(flow, mode, local), [cleared()])
    line = one_line(proc)
    assert line.startswith(f"merge-cleared #7 {SHA12}: refused: "), line
    assert setting in line
    assert HIDDEN not in line and "Squash" not in line
    assert proc.returncode == 1
    assert made == [], "with the setting off nothing reads GitHub"


@pytest.mark.parametrize(("mode", "local"), MODES)
def test_a_well_formed_true_with_squash_lets_a_cleared_verdict_through(tmp_path, mode, local):
    """REQ-046 AC1: SPEC-0039 rule 1 (the one case that may merge)."""
    proc, made = merge_cleared_run(tmp_path, toml(ON, mode, local), [cleared()])
    assert one_line(proc) == f"merge-cleared #7 {SHA12}: merged {MERGE12}"
    assert proc.returncode == 0
    assert [c for c in made if "PUT" in c] == [merge_call()]


def test_a_head_that_turns_the_setting_on_while_the_default_branch_does_not_merges_nothing(
    tmp_path,
):
    """REQ-046 AC1: SPEC-0039 rule 1 (read from the default branch, never a pull request's head)."""
    proc, made = merge_cleared_run(
        tmp_path, toml("auto_merge = false\n", "flow"), [cleared()], head_toml=toml(ON, "flow")
    )
    line = one_line(proc)
    assert line.startswith(f"merge-cleared #7 {SHA12}: refused: ") and "auto_merge" in line
    assert proc.returncode == 1 and made == []


def test_the_work_tree_is_never_read(tmp_path):
    """REQ-046 AC1: brief #528 answer 1 (an uncommitted change turns nothing on)."""
    root = repo(tmp_path, toml("auto_merge = false\n"))
    (root / "agk.toml").write_text(toml(ON), encoding="utf-8")
    bin_dir, log = fake_gh(tmp_path, comments=[cleared()])
    proc = run(root, bin_dir, "--pr", "7", "--sha", HEAD)
    assert "refused" in one_line(proc) and proc.returncode == 1 and calls(log) == []


def test_the_default_branch_turning_it_on_counts_whatever_the_checkout_says(tmp_path):
    """REQ-046 AC1: SPEC-0039 rule 1 (only the default branch decides)."""
    proc, _ = merge_cleared_run(
        tmp_path, toml(ON), [cleared()], head_toml=toml("auto_merge = false\n")
    )
    assert f"merged {MERGE12}" in one_line(proc) and proc.returncode == 0


def test_a_default_branch_not_fetched_or_without_agk_toml_is_refused(tmp_path):
    """REQ-046 AC1: brief #528 answer 1 (a failed read is never a pass)."""
    root = repo(tmp_path, toml(ON))
    git(root, "update-ref", "-d", "refs/remotes/origin/main")
    bin_dir, log = fake_gh(tmp_path, comments=[cleared()])
    proc = run(root, bin_dir, "--pr", "7", "--sha", HEAD)
    assert "refused" in one_line(proc) and proc.returncode == 1 and calls(log) == []


def test_unreadable_toml_on_the_default_branch_names_the_path_class(tmp_path):
    """REQ-046 AC1: SPEC-0039 rule 1 (malformed)."""
    proc, made = merge_cleared_run(tmp_path, f'[flow\nauto_merge = "{HIDDEN}"\n', [cleared()])
    line = one_line(proc)
    assert "refused" in line and "agk.toml" in line and HIDDEN not in line
    assert proc.returncode == 1 and made == []


def test_a_flow_key_that_is_not_a_table_is_refused(tmp_path):
    """REQ-046 AC1: SPEC-0039 rule 1 (malformed)."""
    proc, _ = merge_cleared_run(tmp_path, f'flow = "{HIDDEN}"\n', [cleared()])
    line = one_line(proc)
    assert "refused" in line and "flow" in line and HIDDEN not in line and proc.returncode == 1


def test_the_setting_reader_returns_off_or_on_and_refuses_naming_the_setting():
    """REQ-046 AC1: SPEC-0039 rule 1 (the one reading, shared with doctor.py)."""
    assert merge_cleared.auto_merge_setting({}) == "off"
    assert merge_cleared.auto_merge_setting({"flow": {"assign": "next"}}) == "off"
    assert merge_cleared.auto_merge_setting({"flow": {"auto_merge": False}}) == "off"
    on = {"flow": {"auto_merge": True, "auto_merge_method": "squash"}}
    assert merge_cleared.auto_merge_setting(on) == "on"
    for flow, name in (
        ({"auto_merge": HIDDEN}, "auto_merge"),
        ({"auto_merge": False, "auto_merge_method": "rebase"}, "auto_merge_method"),
        ({"auto_merge": True}, "auto_merge_method"),
    ):
        with pytest.raises(CheckError) as err:
            merge_cleared.auto_merge_setting({"flow": flow})
        assert name in str(err.value) and HIDDEN not in str(err.value)


# --- rule 1: the doctor line --------------------------------------------------------------------


def test_doctor_prints_auto_merge_off_or_on_with_the_method():
    """REQ-046 AC1: SPEC-0039 rule 1 and brief #528 answer 3 (the doctor line)."""
    off = doctor_module.auto_merge_result({"flow": {"auto_merge": False}})
    assert off.status == "ok" and off.message == "off"
    on = doctor_module.auto_merge_result(
        {"flow": {"auto_merge": True, "auto_merge_method": "squash"}}
    )
    assert on.status == "ok" and on.message == "on, method squash"
    assert doctor_module.auto_merge_result({}).message == "off"
    bad = doctor_module.auto_merge_result({"flow": {"auto_merge": HIDDEN}})
    assert bad.status == "fail" and "auto_merge" in bad.message and HIDDEN not in bad.message
    severity, ok_text, fail_text, _fix = doctor_module.CHECKS["auto-merge-setting"]
    assert severity == "error" and ok_text == "auto-merge: "


@pytest.mark.parametrize(
    ("flow", "expected", "code"),
    [
        ("", "ok auto-merge-setting error auto-merge: off", 0),
        (ON, "ok auto-merge-setting error auto-merge: on, method squash", 0),
        (f'auto_merge = "{HIDDEN}"\n', "FAIL auto-merge-setting error", 1),
    ],
)
def test_doctor_reports_the_line_in_a_full_run(tmp_path, flow, expected, code):
    """REQ-046 AC1: brief #528 answer 3 (a malformed value fails, naming the setting)."""
    dirs = prepare("ok", tmp_path)
    toml_path = dirs["root"] / "agk.toml"
    text = toml_path.read_text(encoding="utf-8")
    toml_path.write_text(text + ("\n[flow]\n" + flow if flow else ""), encoding="utf-8")
    stub = tmp_path / "bin"
    stub_gh(stub)
    proc = doctor(
        "--api-dir",
        str(dirs["api"]),
        "--repo",
        REPO,
        "--kit-root",
        str(dirs["kit"]),
        str(dirs["root"]),
        path=f"{stub}{os.pathsep}{os.environ['PATH']}",
    )
    line = next(x for x in proc.stdout.splitlines() if "auto-merge-setting" in x)
    assert line.startswith(expected), proc.stdout
    assert HIDDEN not in proc.stdout
    if code:
        assert proc.returncode == 1


# --- rule 3: the verdict ------------------------------------------------------------------------

FIX_LIST = comment(f"Verdict: fix list {HEAD}\n\n1. Fix the test.\nVerdict: cleared {HEAD}\n", at=6)
REJECTED = comment(f"Verdict: rejected {HEAD}", at=6)
VERDICT_CASES = [
    ("the previous head", [cleared(OLD)], "held"),
    ("a 12-character sha", [comment(f"Verdict: cleared {SHA12}", at=5)], "held"),
    ("text after the sha", [comment(f"Verdict: cleared {HEAD}, after the fix", at=5)], "held"),
    ("a space after the sha", [comment(f"Verdict: cleared {HEAD} ", at=5)], "held"),
    ("text before the verdict", [comment(f"Note. Verdict: cleared {HEAD}", at=5)], "held"),
    ("upper case", [comment(f"Verdict: cleared {HEAD.upper()}", at=5)], "held"),
    ("a multi-line fix list", [FIX_LIST], "held"),
    ("hidden by a newer verdict", [cleared(at=5), REJECTED], "held"),
    # brief #1709 answer 1: an unlisted builder's `Verdict:` is not a verdict, so it no longer
    # hides a listed one (test_the_merge_run_ignores_a_strangers_verdict)
    ("only a builder's verdict", [comment(f"Verdict: cleared {HEAD}", BUILDER, 7)], "held"),
    ("no verdict at all", [comment("Report: ready", BUILDER, 3)], "held"),
    ("no comment at all", [], "held"),
]


@pytest.mark.parametrize(("name", "comments", "outcome"), VERDICT_CASES)
def test_only_an_exact_cleared_verdict_for_the_head_clears(tmp_path, name, comments, outcome):
    """REQ-046 AC2: SPEC-0039 rule 3 (every case that does not count)."""
    proc, _ = merge_cleared_run(tmp_path, toml(ON), comments)
    line = one_line(proc)
    assert line.startswith(f"merge-cleared #7 {SHA12}: {outcome}: "), (name, line)
    assert "rule 3" in line
    assert HEAD not in line and OLD[:12] not in line
    assert proc.returncode == 3


def test_a_cleared_verdict_after_other_comments_clears(tmp_path):
    """REQ-046 AC2: SPEC-0039 rule 3 (the latest `Verdict:` decides; other comments do not hide)."""
    comments = [
        comment(f"Verdict: fix list {OLD}", at=1),
        comment(f"Report: {HEAD[:7]} ready for review", BUILDER, 2),
        cleared(at=3),
        comment("Progress: done 6/6", BUILDER, 4),
    ]
    proc, _ = merge_cleared_run(tmp_path, toml(ON), comments)
    assert one_line(proc).endswith(f": merged {MERGE12}") and proc.returncode == 0


def test_a_crlf_body_still_reads_its_first_line(tmp_path):
    """REQ-046 AC2: SPEC-0039 rule 3 (a body written on Windows)."""
    body = f"Verdict: cleared {HEAD}\r\n\r\nReviewed.\r\n"
    proc, _ = merge_cleared_run(tmp_path, toml(ON), [comment(body, at=5)])
    assert one_line(proc).endswith(f": merged {MERGE12}")


def test_the_newest_verdict_is_found_by_time_not_by_list_order(tmp_path):
    """REQ-046 AC2: SPEC-0039 rule 3 (the latest comment)."""
    comments = [comment(f"Verdict: fix list {HEAD}", at=9), cleared(at=5)]
    proc, _ = merge_cleared_run(tmp_path, toml(ON), comments)
    assert ": held: " in one_line(proc) and proc.returncode == 3


def test_a_cleared_verdict_on_the_second_page_counts(tmp_path):
    """REQ-046 AC2: brief #528 answer 1 (the comments are read page by page)."""
    comments = [comment(f"Report: {i}", BUILDER, 0, cid=i) for i in range(150)]
    comments.append(cleared(at=30))
    proc, made = merge_cleared_run(tmp_path, toml(ON), comments)
    assert one_line(proc).endswith(f": merged {MERGE12}")
    pages = [c for c in made if c[2] == "GET" and any("/issues/7/comments" in a for a in c)]
    assert len(pages) == 2  # the brief's thread (#500, brief #2173) is read beside it


def test_a_sha_that_is_not_the_head_is_refused(tmp_path):
    """REQ-046 AC2: SPEC-0039 rule 3 (a `--sha` that differs from the head)."""
    pull = {"number": 7, "head": {"sha": OLD}, "state": "open"}
    proc, _ = merge_cleared_run(tmp_path, toml(ON), [cleared()], pull=pull)
    line = one_line(proc)
    assert line.startswith(f"merge-cleared #7 {SHA12}: refused: head moved")
    assert OLD[:12] not in line and proc.returncode == 3


@pytest.mark.parametrize(
    "args",
    [
        ["--pr", "7", "--sha", SHA12],
        ["--pr", "7", "--sha", HEAD.upper()],
        ["--pr", "7", "--sha", HEAD + "0"],
        ["--pr", "x7", "--sha", HEAD],
        ["--pr", "0", "--sha", HEAD],
        ["--sha", HEAD, "--pr", "7"],
        ["--pr", "7"],
        ["--pr", "7", "--sha", HEAD, "--force"],
        [],
    ],
)
def test_anything_but_the_two_options_in_order_is_refused_before_any_read(tmp_path, args):
    """REQ-046 AC2: SPEC-0039 rule 2 (two options in that order, a number and a full sha)."""
    root = repo(tmp_path, toml(ON))
    bin_dir, log = fake_gh(tmp_path, comments=[cleared()])
    proc = run(root, bin_dir, *args)
    line = one_line(proc)
    assert line.startswith("merge-cleared #? ?: refused: ") and "usage" in line
    assert proc.returncode == 1 and calls(log) == []


# --- rule 3: conductor_accounts -----------------------------------------------------------------


def yaml(*extra: str) -> str:
    return "version: 1\n" + f'spec_approvers: ["@{OWNER}"]\n' + "".join(e + "\n" for e in extra)


def listed_yaml(*extra: str) -> str:
    """`yaml` with OWNER as the one listed verdict author (brief #1709)."""
    return yaml(f'verdict_authors: ["@{OWNER}"]', *extra)


def test_without_conductor_accounts_only_a_listed_verdict_author_clears(tmp_path):
    """REQ-046 AC2: brief #1709 answer 1 (one listed account is the default; a stranger's
    verdict clears nothing)."""
    proc, _ = merge_cleared_run(
        tmp_path / "a", toml(ON), [cleared(login=OWNER)], reviewers_yaml=listed_yaml()
    )
    assert one_line(proc).endswith(f": merged {MERGE12}")
    proc, made = merge_cleared_run(
        tmp_path / "b", toml(ON), [cleared(login=BUILDER)], reviewers_yaml=listed_yaml()
    )
    line = one_line(proc)
    assert ": held: " in line and BUILDER not in line and proc.returncode == 3
    assert not any("merge" in a for a in made if "--method" in a)


def test_no_listed_verdict_author_holds_every_head_naming_the_setting(tmp_path):
    """REQ-046 AC2: brief #1709 answer 1 (an empty list is never "anyone")."""
    for sub, people in (("a", yaml()), ("b", yaml("conductor_accounts: []")), ("c", None)):
        proc, _ = merge_cleared_run(
            tmp_path / sub, toml(ON), [cleared(login=OWNER)], reviewers_yaml=people
        )
        line = one_line(proc)
        assert ": held: no listed verdict author" in line and "verdict_authors" in line
        assert OWNER not in line and proc.returncode == 3


def test_an_empty_conductor_accounts_list_is_the_listed_authors_default(tmp_path):
    """REQ-046 AC2: brief #528 answer 2 (absent or empty), brief #1709 answer 1."""
    proc, _ = merge_cleared_run(
        tmp_path, toml(ON), [cleared(login=OWNER)],
        reviewers_yaml=listed_yaml("conductor_accounts: []"),
    )  # fmt: skip
    assert one_line(proc).endswith(f": merged {MERGE12}")


def test_with_conductor_accounts_only_a_listed_author_clears(tmp_path):
    """REQ-046 AC2: SPEC-0039 rule 3 (the second-account option)."""
    listed = yaml(f'conductor_accounts: ["@{CONDUCTOR}"]')
    proc, _ = merge_cleared_run(
        tmp_path / "a", toml(ON), [cleared(login=CONDUCTOR.upper())], reviewers_yaml=listed
    )
    assert one_line(proc).endswith(f": merged {MERGE12}")
    proc, _ = merge_cleared_run(
        tmp_path / "b", toml(ON), [cleared(login=BUILDER)], reviewers_yaml=listed
    )
    line = one_line(proc)  # brief #1709: an unlisted author's verdict is not a verdict
    assert ": held: no verdict (rule 3)" in line and BUILDER not in line
    assert proc.returncode == 3


@pytest.mark.parametrize(
    "entry",
    [
        'conductor_accounts: ["@REPLACE-ME"]',
        f'conductor_accounts: ["@{CONDUCTOR}", "@replace-me"]',
        f'conductor_accounts: ["@{OWNER}"]',
        f'conductor_accounts: ["@{CONDUCTOR}", "{OWNER.upper()}"]',
        'conductor_accounts: ["@org/secretvalue-team"]',
        "conductor_accounts: secretvalue",
    ],
)
def test_a_placeholder_a_spec_approver_or_a_bad_list_is_refused_naming_the_setting(tmp_path, entry):
    """REQ-046 AC2: SPEC-0039 rule 3 (`@REPLACE-ME` or a spec approver is refused)."""
    proc, made = merge_cleared_run(
        tmp_path, toml(ON), [cleared(login=CONDUCTOR)], reviewers_yaml=yaml(entry)
    )
    line = one_line(proc)
    assert line.startswith(f"merge-cleared #7 {SHA12}: refused: ")
    assert "conductor_accounts" in line
    assert HIDDEN not in line and OWNER not in line
    assert proc.returncode == 1 and made == []


def test_conductor_accounts_are_read_from_the_default_branch(tmp_path):
    """REQ-046 AC2: Q-528-3 (the list is read where the setting is, never from the work tree)."""
    root = repo(tmp_path, toml(ON), reviewers_yaml=yaml(f'conductor_accounts: ["@{CONDUCTOR}"]'))
    (root / "config" / "reviewers.yaml").write_text(yaml(), encoding="utf-8")
    bin_dir, _ = fake_gh(tmp_path, comments=[cleared(login=BUILDER)])
    proc = run(root, bin_dir, "--pr", "7", "--sha", HEAD)
    assert ": held: " in one_line(proc) and proc.returncode == 3


def test_reviewers_reads_the_optional_conductor_accounts():
    """REQ-046 AC2: brief #528 answer 2 (`reviewers.py` reads the key; absent or empty is none)."""
    assert reviewers.conductors_of({}) == []
    assert reviewers.conductors_of({"conductor_accounts": []}) == []
    data = {"conductor_accounts": [f"@{CONDUCTOR}", "Other-Login"], "spec_approvers": [f"@{OWNER}"]}
    assert reviewers.conductors_of(data) == [CONDUCTOR, "other-login"]
    for bad in (
        {"conductor_accounts": ["@REPLACE-ME"]},
        {"conductor_accounts": [f"@{OWNER}"], "spec_approvers": [f"@{OWNER}"]},
        {"conductor_accounts": HIDDEN},
        {"conductor_accounts": [f"@org/{HIDDEN}"]},
    ):
        with pytest.raises(CheckError) as err:
            reviewers.conductors_of(bad)
        assert "conductor_accounts" in str(err.value) and HIDDEN not in str(err.value)
        assert OWNER not in str(err.value)
    assert "conductor_accounts" in reviewers.TOP_KEYS


def test_the_repository_reviewers_file_is_unchanged_and_lists_no_conductor():
    """REQ-046 AC2: brief #528 answer 2 (`config/reviewers.yaml` is not changed)."""
    root = SCRIPTS.parents[1]
    data = reviewers.parse((root / "config" / "reviewers.yaml").read_text(encoding="utf-8"))
    assert "conductor_accounts" not in data


# --- reads: REST only, no shell, no --jq, the same on Windows, five failures ----------------------


def test_the_reads_are_rest_gets_as_argument_lists_with_no_jq(tmp_path):
    """REQ-046 AC2: brief #528 answer 1 (`gh api`, REST, argument lists, no `--jq`)."""
    proc, made = merge_cleared_run(tmp_path, toml(ON), [cleared()])
    assert proc.returncode == 0
    assert made == [  # brief #1336: `-i`, the shared reader's headers (ADR-0566)
        ["api", "--method", "GET", f"repos/{REPO}/pulls/7", "-i"],
        ["api", "--method", "GET", f"repos/{REPO}/issues/7/comments?per_page=100&page=1", "-i"],
        ["api", "--method", "GET", f"repos/{REPO}/issues?state=open&per_page=100&page=1", "-i"],
        [
            "api",
            "--method",
            "GET",
            f"repos/{REPO}/commits/{HEAD}/check-runs?per_page=100&page=1",
            "-i",
        ],
        ["api", "--method", "GET", f"repos/{REPO}/commits/{HEAD}/status?per_page=100&page=1", "-i"],
        ["api", "--method", "GET", f"repos/{REPO}/pulls/7/files?per_page=100&page=1", "-i"],
        ["api", "--method", "GET", f"repos/{REPO}/pulls/7/commits?per_page=100&page=1", "-i"],
        # brief #1709 answer 2: the author's permission, one GET
        ["api", "--method", "GET", f"repos/{REPO}/collaborators/{BUILDER}/permission", "-i"],
        # brief #2173 answer 2: the brief's comments, page by page
        ["api", "--method", "GET", f"repos/{REPO}/issues/500/comments?per_page=100&page=1", "-i"],
        # brief #2535 answer 1: the default branch read again after the check, before the merge
        ["api", "--method", "GET", f"repos/{REPO}/git/ref/heads/main", "-i"],
        merge_call(),
        made[-2],
        ["api", "--method", "GET", f"repos/{REPO}/issues/500", "-i"],
    ]
    assert made[-2][:4] == ["api", "--method", "POST", f"repos/{REPO}/issues/41/comments"]
    flat = [a for c in made for a in c]
    assert "--jq" not in flat and "graphql" not in flat


def recorded_runs(monkeypatch, platform: str) -> list[tuple[list[str], dict]]:
    seen: list[tuple[list[str], dict]] = []
    answers = {
        "pulls/7": {"head": {"sha": HEAD}},
        "comments": [cleared()],
    }

    def fake_run(argv, **kwargs):
        seen.append((list(argv), kwargs))
        out = answers["comments"] if "comments" in argv[4] else answers["pulls/7"]
        return subprocess.CompletedProcess(argv, 0, json.dumps(out), "")

    monkeypatch.setattr(sys, "platform", platform)
    monkeypatch.setattr(merge_cleared.subprocess, "run", fake_run)
    monkeypatch.setattr(merge_cleared.shutil, "which", lambda name: f"/fake/{name}")
    pull = merge_cleared.read_json(f"repos/{REPO}/pulls/7", dict, "the pull request")
    found = merge_cleared.read_comments(REPO, 7)
    assert pull["head"]["sha"] == HEAD and len(found) == 1
    return seen


def test_the_same_argument_lists_on_a_fake_windows_platform(monkeypatch):
    """REQ-046 AC2: brief #528 answer 5 (the same lists on Windows, no shell)."""
    posix = recorded_runs(monkeypatch, "linux")
    windows = recorded_runs(monkeypatch, "win32")
    assert [argv for argv, _ in posix] == [argv for argv, _ in windows]
    for argv, kwargs in posix + windows:
        assert argv[0] == "gh" and "--jq" not in argv
        assert not kwargs.get("shell")


def test_five_failed_reads_in_a_row_exit_4_and_never_read_as_empty(tmp_path):
    """REQ-046 AC2: SPEC-0039 rule 2 (exit 4; a failed read is never an empty list or a pass)."""
    root = repo(tmp_path, toml(ON))
    bin_dir, log = fake_gh(tmp_path, comments=[cleared()], fail=True)
    proc = run(root, bin_dir, "--pr", "7", "--sha", HEAD)
    line = one_line(proc)
    assert line.startswith(f"merge-cleared #7 {SHA12}: refused: ") and "GitHub" in line
    assert proc.returncode == 4
    assert len(calls(log)) == 5


def test_a_read_that_answers_the_wrong_shape_is_a_failed_read(monkeypatch):
    """REQ-046 AC2: brief #528 answer 1 (a failed read is never taken as an empty list)."""
    count = []

    def fake_run(argv, **kwargs):
        count.append(argv)
        return subprocess.CompletedProcess(argv, 0, '{"message": "Not Found"}', "")

    monkeypatch.setattr(merge_cleared.subprocess, "run", fake_run)
    monkeypatch.setattr(merge_cleared.shutil, "which", lambda name: f"/fake/{name}")
    monkeypatch.setattr(merge_cleared, "PAUSE", 0)
    with pytest.raises(merge_cleared.Unreadable):
        merge_cleared.read_comments(REPO, 7)
    assert len(count) == 5


def test_one_failed_read_is_retried(monkeypatch):
    """REQ-046 AC2: SPEC-0039 rule 2 (five reads in a row, as session rule 21 counts)."""
    answers = iter(
        [
            subprocess.CompletedProcess([], 1, "", "HTTP 502"),
            subprocess.CompletedProcess([], 0, json.dumps({"head": {"sha": HEAD}}), ""),
        ]
    )
    monkeypatch.setattr(merge_cleared.subprocess, "run", lambda argv, **kw: next(answers))
    monkeypatch.setattr(merge_cleared.shutil, "which", lambda name: f"/fake/{name}")
    monkeypatch.setattr(merge_cleared, "PAUSE", 0)
    assert merge_cleared.read_json("repos/x/y/pulls/7", dict, "the pull request")["head"]


def test_a_remote_that_is_not_github_or_no_gh_is_refused(tmp_path):
    """REQ-046 AC2: brief #528 answer 1 (refusals name the setting or the tool, never a value)."""
    proc, made = merge_cleared_run(
        tmp_path, toml(ON), [cleared()], origin="https://example.com/secretvalue.git"
    )
    line = one_line(proc)
    assert "refused" in line and "origin" in line and HIDDEN not in line
    assert proc.returncode == 1 and made == []


# --- this build merges nothing ------------------------------------------------------------------


def test_the_script_writes_no_file_and_makes_no_other_write():
    """REQ-046 AC5: SPEC-0039 rule 8 (build (b) adds the one merge call and nothing else; build
    (c) adds the one record line, a POST of a comment, SPEC-0039 rule 7; brief #576 adds the one
    body file, written only in the governance run's temporary home; brief #601 adds the one record
    comments file there, amendment 122; brief #610 adds the close of the red-branch issue, one
    comment and one PATCH, in `close_red` alone; brief #765 adds the merger job's report, one
    comment in `post_once`; brief #853, ADR-0387, adds the commit status, one POST in
    `set_status`; brief #959, ADR-0411, adds the close of a finished brief, one comment and one
    PATCH, in `close_brief` alone, and the note on an issue left open, one comment, in
    `close_after_merge` alone; brief #972, ADR-0417, adds the one GraphQL call of the merge
    queue, in `queue_call` alone, made only inside GitHub Actions; brief #1358, ADR-0570, adds
    the kept would-be merge results, one file in the checkout's git folder, in `checked_write`
    alone)."""
    text = SCRIPT.read_text(encoding="utf-8")
    brief = text.split("\ndef close_brief(", 1)[1].split("\ndef ", 1)[0]
    assert brief.count('"POST"') == 1 and brief.count('"PATCH"') == 1
    assert '["--method", "POST", f"{endpoint}/comments", "-f", f"body={line}"]' in brief
    assert 'line = f"All builds merged; last #{number} {merged[:12]}"' in brief
    assert '"PATCH", endpoint, "-f", "state=closed", "-f", "state_reason=completed"]' in brief
    text = text.replace(brief, "")
    after = text.split("\ndef close_after_merge(", 1)[1].split("\ndef ", 1)[0]
    assert after.count('"POST"') == 1 and after.count('"PATCH"') == 0
    flat = " ".join(after.split()).replace("[ ", "[").replace(" ]", "]")
    assert (
        '["--method", "POST", f"repos/{repo}/issues/{issue}/comments", "-f", f"body={line}"]'
        in flat
    )
    note = 'f"Not closed by merge {merged[:12]} of #{number}; close it if the work is done"'
    assert f"line = {note}" in after
    text = text.replace(after, "")
    status = text.split("\ndef set_status(", 1)[1].split("\ndef ", 1)[0]
    assert status.count('"POST"') == 1 and 'f"repos/{repo}/statuses/{sha}"' in status
    text = text.replace(status, "")
    post = text.split("\ndef post_once(", 1)[1].split("\ndef ", 1)[0]
    assert post.count('"POST"') == 1
    assert '"POST", endpoint, "-f", f"body={body}"' in post
    text = text.replace(post, "")
    close = text.split("\ndef close_red(", 1)[1].split("\ndef ", 1)[0]
    assert text.count('"POST"') == 2 and close.count('"POST"') == 1
    assert '"POST", f"repos/{repo}/issues/{issue}/comments"' in text
    assert '"POST", f"{endpoint}/comments"' in close
    assert text.count('"PATCH"') == 1
    assert '"PATCH", endpoint, "-f", "state=closed", "-f", "state_reason=completed"' in close
    text = text.replace(close, "")
    kept = text.split("\ndef checked_write(", 1)[1].split("\ndef ", 1)[0]  # brief #1358, ADR-0570
    assert kept.count(".write_text(") == 1 and "path = checked_path(root)" in kept
    assert 'part.write_text(json.dumps(kept), encoding="utf-8")' in kept
    assert "os.replace(part, path)" in kept and '"POST"' not in kept
    assert "CHECKED_FILE" in text.split("\ndef checked_path(", 1)[1].split("\ndef ", 1)[0]
    assert '"--git-common-dir"' in text, "the kept results live in the git folder, not the tree"
    text = text.replace(kept, "")
    assert text.count(".write_text(") == 2
    run_body = text.split("\ndef in_worktree(", 1)[1].split("\ndef ", 1)[0]
    assert 'body = home / "pr-body.md"' in run_body and "body.write_text(text" in run_body
    assert "(home / RECORD_COMMENTS).write_text(" in run_body
    text = text.replace("body.write_text(text", "body.(text")
    text = text.replace("(home / RECORD_COMMENTS).write_text(", "(home / RECORD_COMMENTS).(")
    queue = text.split("\ndef queue_call(", 1)[1].split("\ndef ", 1)[0]  # brief #972, ADR-0417
    assert queue.count('gh_api(["graphql", *fields], merge_env())') == 1
    assert text.count("queue_call([") == 2 and '"--method"' not in queue
    text = text.replace(queue, "")
    words = ('"PATCH"', '"DELETE"', ".write_text(", "open(", '"push"', "--jq")
    words += ("shell=True", "graphql", '"tag"', "/reviews")
    for word in words:  # `subprocess.Popen(` of the governance run is not a file open (#556)
        assert word not in text.replace("subprocess.Popen(", "subprocess.Popen ("), word


def test_the_script_is_installed_and_the_templates_carry_the_commented_keys():
    """REQ-046 AC1: brief #528 answers 1 and 4 (installed; the template's keys commented, off).

    This repository's own agk.toml turns it on by the owner's choice (brief #534, ADR-0266).
    """
    root = SCRIPTS.parents[1]
    manifest = json.loads((root / "kit" / "manifest.json").read_text(encoding="utf-8"))
    assert "scripts/agk/merge_cleared.py" in manifest["verbatim"]
    assert manifest["verbatim"] == sorted(manifest["verbatim"])
    lines = (root / "kit/templates/agk.toml").read_text(encoding="utf-8").splitlines()
    assert "# auto_merge = false" in lines
    assert '# auto_merge_method = "squash"' in lines
    assert not any(x.startswith("auto_merge") for x in lines)
    import tomllib

    template = tomllib.loads((root / "kit/templates/agk.toml").read_text(encoding="utf-8"))
    assert merge_cleared.auto_merge_setting(template) == "off"
    lines = (root / "agk.toml").read_text(encoding="utf-8").splitlines()
    assert "auto_merge = true" in lines
    assert 'auto_merge_method = "squash"' in lines
    data = tomllib.loads((root / "agk.toml").read_text(encoding="utf-8"))
    assert merge_cleared.auto_merge_setting(data) == "on"


def test_a_conductor_fallback_cleared_verdict_clears_like_today():
    """REQ-046: brief #1013 answer 4 (ADR-0431): the merger reads the fallback as gating."""
    sha = "c" * 40
    when = "2026-11-10T10:00:00Z"
    said = [{"id": 1, "user": {"login": "boss"}, "created_at": when,
             "body": f"Verdict: cleared {sha} (conductor fallback)\n"}]  # fmt: skip
    assert merge_cleared.judge(said, sha, ["boss"]) == ("cleared", "")
    said[0]["body"] = f"Verdict: cleared {sha} (someone else)\n"
    assert merge_cleared.judge(said, sha, ["boss"])[0] == "held"


# --- brief #1709: only a listed author's verdict counts; an outside pull request waits ----------

STRANGER = "stranger-four"


def test_a_strangers_verdict_neither_clears_nor_hides_a_listed_one():
    """REQ-046 AC2: brief #1709 answer 1 (an unlisted `Verdict:` is not a verdict)."""
    sha = "d" * 40
    theirs = comment(f"Verdict: cleared {sha}\n", STRANGER, at=1)
    assert merge_cleared.judge([theirs], sha, [OWNER]) == ("held", "no verdict (rule 3)")
    ours = comment(f"Verdict: cleared {sha}\n", OWNER, at=2)
    hiding = comment(f"Verdict: rejected {sha}\n", STRANGER, at=3)
    assert merge_cleared.judge([ours, hiding], sha, [OWNER]) == ("cleared", "")
    assert merge_cleared.judge([ours, hiding], sha, ["@" + OWNER.upper()]) == ("cleared", "")
    assert merge_cleared.latest_verdict(merge_cleared.trusted([ours, hiding], [OWNER])) == ours


def test_a_strangers_covered_fix_list_clears_nothing():
    """REQ-046 AC2: brief #1709 answer 1 (a covered fix list counts only by a listed author)."""
    sha = "e" * 40
    body = f"Verdict: fix list {sha}\n\nFinal: docs/adr/0999-example.md Proposed -> Accepted\n"
    assert merge_cleared.accepted_adrs(comment(body), sha) == ["docs/adr/0999-example.md"]
    assert merge_cleared.judge([comment(body, STRANGER)], sha, [OWNER])[0] == "held"
    assert merge_cleared.judge([comment(body, OWNER)], sha, [OWNER]) == ("cleared", "")


def test_an_empty_trusted_list_holds_naming_verdict_authors():
    """REQ-046 AC2: brief #1709 answer 1 (never "anyone")."""
    sha = "f" * 40
    state, reason = merge_cleared.judge([comment(f"Verdict: cleared {sha}\n")], sha, [])
    assert state == "held" and reason == merge_cleared.NO_AUTHOR
    assert "setting: verdict_authors in config/reviewers.yaml" in reason


def test_the_merge_run_ignores_a_strangers_verdict(tmp_path):
    """REQ-046 AC2: brief #1709 answer 1 (the guarded command, the default listed author)."""
    proc, _ = merge_cleared_run(tmp_path / "a", toml(ON), [cleared(login=STRANGER)])
    assert ": held: no verdict (rule 3)" in one_line(proc) and proc.returncode == 3
    later = comment(f"Verdict: rejected {HEAD}\n", STRANGER, at=9)
    proc, _ = merge_cleared_run(tmp_path / "b", toml(ON), [cleared(), later])
    assert one_line(proc).endswith(f": merged {MERGE12}")


def test_a_pull_request_that_adds_its_author_to_the_list_does_not_count(tmp_path):
    """REQ-046 AC2: brief #1709 answer 4 `default_branch` (the list of the default branch)."""
    root = repo(tmp_path, toml(ON), head=toml(ON) + "# the head\n")
    (root / "config" / "reviewers.yaml").write_text(
        f'version: 1\nverdict_authors: ["@{OWNER}", "@{STRANGER}"]\n', encoding="utf-8"
    )
    bin_dir, _ = fake_gh(tmp_path, comments=[cleared(login=STRANGER)])
    proc = run(root, bin_dir, "--pr", "7", "--sha", HEAD)
    assert ": held: no verdict (rule 3)" in one_line(proc) and proc.returncode == 3


@pytest.mark.parametrize(
    "people, author, expected",
    [
        (f'verdict_authors: ["@{OWNER}"]', OWNER, [OWNER]),  # solo: the one login counts
        (f'verdict_authors: ["@{OWNER}", "@{CONDUCTOR}"]', OWNER, [CONDUCTOR]),  # team
        (f'verdict_authors: ["@{OWNER}", "@{CONDUCTOR}"]', "", [OWNER, CONDUCTOR]),
        (f'teams:\n  maintainers: {{github_team: "@{OWNER}"}}', BUILDER, [OWNER]),
        ('teams:\n  maintainers: {github_team: "@example-org/maintainers"}', OWNER, []),
        ('verdict_authors: ["@REPLACE-ME"]', OWNER, []),
        ("verdict_authors: []", OWNER, []),
        ("", OWNER, []),
        (f'conductor_accounts: ["@{CONDUCTOR}"]\nverdict_authors: ["@{BUILDER}"]', BUILDER,
         [CONDUCTOR]),
    ],
)  # fmt: skip
def test_the_trusted_verdict_authors_for_each_setting(people, author, expected):
    """REQ-046 AC2: brief #1709 answers 1 and 4 (`review_mode`, `verdict_authors`,
    `conductor_accounts`, the `maintainers` handle)."""
    data = reviewers.parse("version: 1\n" + (people + "\n" if people else ""))
    assert reviewers.trusted_verdict_authors(data, author) == expected


def test_a_bad_conductor_accounts_is_still_refused_by_the_trusted_list():
    """REQ-046 AC2: brief #1709 answer 4 `conductor_accounts` (refused as today)."""
    data = reviewers.parse('version: 1\nconductor_accounts: ["@REPLACE-ME"]\n')
    with pytest.raises(CheckError, match="conductor_accounts"):
        reviewers.trusted_verdict_authors(data, OWNER)


@pytest.mark.parametrize(
    "pull_change, permission",
    [
        ({"head": {"sha": HEAD, "repo": {"full_name": "someone-else/example-repo"}}}, None),
        ({"head": {"sha": HEAD, "repo": None}}, None),  # a deleted fork
        ({}, {"permission": "read"}),
        ({}, {"permission": "triage"}),
        ({}, {"http": 404}),  # the author left the repository
        ({"user": None}, None),
    ],
)
def test_an_outside_pull_request_is_held_for_the_owner(tmp_path, pull_change, permission):
    """REQ-046: brief #1709 answer 2 (a fork, a deleted fork, a non-collaborator or an unreadable
    permission waits for the owner's `--owner` merge)."""
    pull = {**world()["pull"], **pull_change}
    saved = {} if permission is None else {"permission": permission}
    proc, made = merge_cleared_run(tmp_path, toml(ON), [cleared()], pull=pull, **saved)
    line = one_line(proc)
    assert ": held: outside author (rule 5)" in line and proc.returncode == 3
    assert STRANGER not in line and "someone-else" not in line
    assert merge_cleared.owner_only("outside author (rule 5)")


@pytest.mark.parametrize("level", ["write", "maintain", "admin"])
def test_a_collaborator_with_write_access_merges(tmp_path, level):
    """REQ-046: brief #1709 answer 2 (write, maintain or admin; one GET)."""
    proc, made = merge_cleared_run(
        tmp_path, toml(ON), [cleared()], permission={"permission": level}
    )
    assert one_line(proc).endswith(f": merged {MERGE12}")
    asked = [a for a in made if any("/collaborators/" in x for x in a)]
    assert len(asked) == 1
    assert any(x.endswith(f"/collaborators/{BUILDER}/permission") for x in asked[0])


@pytest.mark.parametrize("value", ["Local", "github", 3])
def test_a_malformed_execution_is_refused_and_never_read_as_github_mode(tmp_path, value):
    """REQ-046: brief #1709 answer 4 `execution` (never moves merging to the workflow)."""
    main = toml(ON).replace("[flow]\n", f"execution = {json.dumps(value)}\n[flow]\n")
    proc, made = merge_cleared_run(tmp_path, main, [cleared()])
    line = one_line(proc)
    assert ": refused: " in line and "setting: execution" in line and "Local" not in line
    assert made == []
    with pytest.raises(merge_cleared.Nothing, match="execution"):
        merge_cleared.github_mode(
            {"flow": {"auto_merge": True, "auto_merge_method": "squash"}, "execution": value}
        )


@pytest.mark.parametrize("value", ["hosted", "hybrid", "pool"])
def test_a_known_execution_keeps_github_mode(value):
    """REQ-046: brief #1709 answer 4 `execution` (hosted, hybrid and pool unchanged)."""
    data = {"flow": {"auto_merge": True, "auto_merge_method": "squash"}, "execution": value}
    assert merge_cleared.github_mode(data) is None


@pytest.mark.parametrize(
    "main",
    [
        toml(ON, "strict"),
        toml(ON, "flow"),
        toml(ON, local=True),
        toml(ON).replace("[flow]\n", 'review_mode = "solo"\n[flow]\n'),
        toml(ON).replace("[flow]\n", 'review_mode = "team"\nexecution = "hybrid"\n[flow]\n'),
        toml(ON + "merge_queue = true\n"),
        toml(ON + "plan_issue = 661\nconductor_lapse_minutes = 30\n", local=True),
    ],
    ids=["strict", "flow", "local", "solo", "team-hybrid", "merge-queue", "lapse"],
)
def test_a_strangers_verdict_holds_the_same_under_every_mode(tmp_path, main):
    """REQ-046: brief #1709 answer 4 (`pr_mode`, `review_mode`, `execution`, `merge_queue` and
    `conductor_lapse_minutes` do not change who counts)."""
    proc, made = merge_cleared_run(tmp_path, main, [cleared(login=STRANGER)])
    assert one_line(proc).endswith(": held: no verdict (rule 3)") and proc.returncode == 3
    assert not any(c[c.index("--method") + 1] != "GET" for c in made if "--method" in c)


# --- brief #2336: the merger keeps the body's `Covered-by:` line (ADR-0967) -----------------------

COVERED_BODY = "Brief: #500\nAdvances: REQ-046\nCovered-by: ADR-0271\n"


def test_the_squash_message_holds_the_bodys_covered_by_line_before_merged_by(tmp_path):
    """REQ-046: brief #2336 answer 1 (the normal merge keeps the line, unchanged)."""
    pull = {**world()["pull"], "body": COVERED_BODY}
    proc, made = merge_cleared_run(tmp_path, toml(ON), [cleared()], pull=pull)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    message = "Covered-by: ADR-0271\nMerged-by: merge_cleared.py"
    assert [c for c in made if "PUT" in c] == [merge_call(message=message)]


@pytest.mark.parametrize(
    "body",
    [
        "Brief: #500\nAdvances: REQ-046\n",
        "Brief: #500\nCovered-by: ADR-0271\nCovered-by: ADR-0271\n",
        "Brief: #500\nCovered-by: ADR-271\n",
        "Brief: #500\nCovered-by: ADR-0271 and more\n",
    ],
    ids=["none", "two-lines", "short-number", "trailing-text"],
)
def test_a_body_without_one_well_formed_line_adds_nothing(tmp_path, body):
    """REQ-046: brief #2336 answer 1 (no line, or a malformed one, adds nothing)."""
    pull = {**world()["pull"], "body": body}
    proc, made = merge_cleared_run(tmp_path, toml(ON), [cleared()], pull=pull)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert [c for c in made if "PUT" in c] == [merge_call()]


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        (None, ["Covered-by: ADR-0271", "Merged-by: merge_cleared.py"]),
        (
            ["ADR-0001 Accepted (Final 5)", "Merged-by: merge_cleared.py"],
            ["ADR-0001 Accepted (Final 5)", "Covered-by: ADR-0271", "Merged-by: merge_cleared.py"],
        ),
        (
            ["Merged-by: merge_cleared.py (setup, the person's yes)"],
            ["Covered-by: ADR-0271", "Merged-by: merge_cleared.py (setup, the person's yes)"],
        ),
        (
            ["Merged-by: merge_cleared.py (planning, the person's yes)"],
            ["Covered-by: ADR-0271", "Merged-by: merge_cleared.py (planning, the person's yes)"],
        ),
    ],
    ids=["normal", "acceptance-lines", "setup", "planning"],
)
def test_the_squash_message_keeps_the_line_on_every_merge_path(message, expected):
    """REQ-046: brief #2336 answer 1 (the normal merge, `--owner`, `--setup` and `--planning`)."""
    assert merge_cleared.squash_message(message, COVERED_BODY) == expected


def test_every_merge_call_passes_the_pull_request_body():
    """REQ-046: brief #2336 answer 1 (no merge path drops the body's line)."""
    import ast  # noqa: PLC0415 - this test alone reads the script's syntax

    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    built = {
        t.id
        for n in ast.walk(tree)
        if isinstance(n, ast.Assign)
        and isinstance(n.value, ast.Call)
        and isinstance(n.value.func, ast.Name)
        and n.value.func.id == "squash_message"
        for t in n.targets
        if isinstance(t, ast.Name)
    }
    sites = [
        n
        for n in ast.walk(tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "merge_pull"
    ]
    assert len(sites) == 3
    for call in sites:
        arg = call.args[3]
        direct = isinstance(arg, ast.Call) and getattr(arg.func, "id", "") == "squash_message"
        assert direct or (isinstance(arg, ast.Name) and arg.id in built), ast.unparse(call)
