"""One reading of "this head has its record" in local mode (brief #2456, ADR-1013; REQ-039).

The router (`route.local_proof`), the review queue (`session.review_line`) and the builder's stop
hook (`.claude/hooks/stop_check.py`) all call `route.ready_record`: `ok` only for a trusted
`Evidence record: <head> <sha256>` comment whose fenced record has that digest and names exactly
the head (or the conductor's own record of it), `failed` for a failed step, else `none`. Prepush
records by default in local mode. Recorded pull request facts with invented heads; no network.
"""

from __future__ import annotations

import hashlib
import importlib.util
import inspect
import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))

import evidence  # noqa: E402
import prepush  # noqa: E402
import route  # noqa: E402
import session  # noqa: E402

HEAD = "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"
OLD = "0f1e2d3c4b5a69788796a5b4c3d2e1f001234567"
BASE = "1111111111111111111111111111111111111111"
REPO = "example/project"
GREEN = [
    {"id": 1, "name": "proof", "status": "completed", "conclusion": "success"},
    {"id": 2, "name": "governance", "status": "completed", "conclusion": "success"},
]


def said(cid: int, who: str, body: str, app: str | None = None) -> dict:
    found = {"id": cid, "user": {"login": who}, "body": body}
    found["created_at"] = f"2026-12-10T20:{cid:02d}:00Z"
    if app:
        found["performed_via_github_app"] = {"slug": app}
    return found


def ready(cid: int, head: str = HEAD, *extra: str, form: str = "ready for review") -> dict:
    lines = [f"Report: {head[:7]} {form}", "", *extra, "Usage: not shown"]
    return said(cid, "builder", "\n".join(lines))


def posted(cid: int, head: str = HEAD, who: str = "builder", digest: str | None = None, **kw):
    """The comment `evidence.py post` writes for HEAD (brief #2329), from a schema 1 record."""
    record = {"schema": 1, "head": head, "base": BASE, "tree_clean": True, "steps": []}
    record["result"] = "passed"
    data = (json.dumps(record, indent=2, sort_keys=True) + "\n").encode("utf-8")
    sha = digest or hashlib.sha256(data).hexdigest()
    return said(cid, who, evidence.comment_body(data, head, sha, "a builder"), **kw)


def facts(comments: list[dict], local: bool = True, checks: list | None = None) -> dict:
    return {
        "head": HEAD,
        "mergeable_state": "clean",
        "checks": GREEN if checks is None else checks,
        "statuses": [],
        "comments": comments,
        "reviews": [],
        "authors": ["boss"],
        "approvers": ["maintainer"],
        "required": ["proof", "governance"],
        "author": "builder",
        "agent_apps": ["helper-app"],
        "files": [],
        "commit": {},
        "body": "Brief: #77\n",
        "local": local,
    }


# --- answer 1: the one reading ------------------------------------------------------------------


def test_a_posted_record_of_the_head_is_ok():
    """REQ-039: answer 1: the record comment by the author, digest and head matching."""
    assert route.ready_record(facts([ready(1), posted(2)]), HEAD) == "ok"


def test_an_evidence_line_alone_is_a_pointer_not_the_record():
    """REQ-039: answer 1 (Q-2456-1): a report's `Evidence:` line without the posted record."""
    line = f"Evidence: prepush schema 1, head {HEAD[:12]}, 6 steps ok, record abcdefabcdef"
    assert route.ready_record(facts([ready(1, HEAD, line)]), HEAD) == "none"


def test_a_wrong_digest_or_an_older_head_is_none():
    """REQ-039: edge cases: a digest that does not match; a record of an older head."""
    assert route.ready_record(facts([ready(1), posted(2, digest="0" * 64)]), HEAD) == "none"
    assert route.ready_record(facts([ready(1), posted(2, OLD)]), HEAD) == "none"


def test_a_record_by_someone_else_counts_only_through_an_agent_app():
    """REQ-039: answer 7 (`agent_apps`): another login is not trusted; an app of the list is."""
    assert route.ready_record(facts([ready(1), posted(2, who="someone")]), HEAD) == "none"
    via = posted(2, who="someone", app="helper-app")
    assert route.ready_record(facts([ready(1), via]), HEAD) == "ok"


def test_a_failed_step_in_the_newest_report_is_failed():
    """REQ-039: answer 1: as `local_proof` read it."""
    failed = ready(3, HEAD, "prepush: stopped at tests; nothing after it ran")
    assert route.ready_record(facts([ready(1), posted(2), failed]), HEAD) == "failed"


def test_the_conductors_own_record_of_the_head_is_ok():
    """REQ-039: edge case: a head the conductor's light re-prove made carries its own record."""
    line = f"Local evidence: {HEAD} Evidence check: agrees, head {HEAD[:12]}, record ab"
    body = f"Report: {HEAD} merge of main (the conductor's light re-prove record)\n\n{line}"
    assert route.ready_record(facts([said(1, "boss", body)]), HEAD) == "ok"
    assert route.ready_record(facts([said(1, "someone", body)]), HEAD) == "none"


# --- the router: cases #2403 and #2406 ----------------------------------------------------------


def test_case_2403_a_ready_head_without_its_record_is_build_and_with_it_review():
    """REQ-039: #2403: green checks, a ready report and no record comment: `agk:build`."""
    assert route.decide(facts([ready(1)])) == "agk:build"
    assert route.decide(facts([ready(1), posted(2)])) == "agk:review"
    assert route.decide(facts([ready(1)], checks=[])) == "agk:build"  # checks never reported


def test_case_2406_an_owner_ask_still_shows_first():
    """REQ-039: answer 2 (ADR-0471): an open `Owner needed:` labels `agk:question` first."""
    ask = said(2, "boss", f"Owner needed: {HEAD[:7]} the record step\n\nWho: AGK conductor")
    assert route.decide(facts([ready(1), ask])) == "agk:question"


def test_hosted_mode_reads_no_record():
    """REQ-039: answer 7: hosted, hybrid, pool (no record issue): `agk:review` as today."""
    assert route.decide(facts([ready(1)], local=False)) == "agk:review"


# --- answer 3: the review queue -----------------------------------------------------------------


@pytest.fixture
def queue(monkeypatch, tmp_path):
    """`review_line` with recorded facts: GREEN checks, the comments given, local mode set."""
    held: dict = {"comments": [], "local": True}
    monkeypatch.setattr(session, "pages", lambda endpoint: held["comments"])
    monkeypatch.setattr(session, "check_state", lambda repo, root, head: ("green", []))
    monkeypatch.setattr(session, "agent_apps", lambda root: ["helper-app"])
    monkeypatch.setattr(route, "record_open", lambda repo, root=None: held["local"])

    def line(draft: bool = False):
        pr = {"number": 7, "head": {"sha": HEAD}, "user": {"login": "builder"}, "draft": draft}
        pr["labels"] = [{"name": "agk:build"}]
        verb, reasons, _ = session.review_line(REPO, tmp_path, pr, ["boss"])
        return verb, reasons

    held["line"] = line
    return held


def test_queue_skips_the_2403_and_2406_heads(queue):
    """REQ-039: answer 3: a ready head without its record is not listed for review."""
    queue["comments"] = [ready(1)]
    assert queue["line"]() == ("skip", [session.NO_RECORD])
    owner = said(2, "boss", f"Owner needed: {HEAD[:7]} the record step")
    queue["comments"] = [ready(1), owner]
    assert queue["line"]() == ("skip", [session.NO_RECORD])


def test_queue_lists_a_head_with_its_record(queue):
    """REQ-039: answer 3: with the record comment the head is reviewed."""
    queue["comments"] = [ready(1), posted(2)]
    assert queue["line"]()[0] == "review"


def test_queue_keeps_a_builder_question_listed_to_be_answered(queue):
    """REQ-039: answer 3 (Q-2456-2): a builder's question on the head stays listed."""
    queue["comments"] = [ready(1), said(2, "builder", "Question: Q-77-1 which record?")]
    assert queue["line"]() == ("review", [session.QUESTION_ONLY])


def test_queue_in_hosted_mode_is_as_today(queue):
    """REQ-039: answer 3: hosted mode lists the head as before."""
    queue["comments"], queue["local"] = [ready(1)], False
    verb, reasons = queue["line"]()
    assert verb == "review" and session.NO_RECORD not in reasons


def test_queue_never_skips_silently_on_unreadable_comments(queue):
    """REQ-039: edge case: an unreadable comments page in local mode is listed, with its reason."""
    queue["comments"] = None
    assert queue["line"]() == ("review", ["comments unreadable"])
    queue["local"] = False
    with pytest.raises(session.CheckError):
        queue["line"]()


# --- answer 4: prepush records by default in local mode -----------------------------------------


@pytest.mark.parametrize(
    ("toml", "given", "expected"),
    [
        ('execution = "local"\n', None, prepush.AUTO_RECORD),
        ('execution = "local"\n', "run.json", "run.json"),
        ('execution = "hosted"\n', None, None),
        ('execution = "hybrid"\n', None, None),
        ('execution = "pool"\n', None, None),
        ('execution = "local"\n[personal]\nforge = "files"\n', None, None),
    ],
)
def test_prepush_records_by_default_only_in_local_mode(tmp_path, toml, given, expected):
    """REQ-039: answer 4 and answer 7: local without `--record` is `--record auto`."""
    (tmp_path / "agk.toml").write_text(toml, encoding="utf-8")
    assert prepush.local_default(tmp_path, given) == expected


def test_prepush_main_applies_the_default_and_names_the_post_step():
    """REQ-039: answer 4: `main` reads the default; the run prints the post step."""
    assert 'local_default(root, options["record"])' in inspect.getsource(prepush.main)
    assert "evidence.py post --pr <n>" in prepush.POST_STEP
    assert "POST_STEP" in inspect.getsource(prepush.finish)


# --- answer 5: the stop hook --------------------------------------------------------------------


def hook_module():
    spec = importlib.util.spec_from_file_location(
        "stop_hook_2456", ROOT / ".claude/hooks/stop_check.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def hook(monkeypatch, tmp_path):
    module = hook_module()
    held: dict = {"comments": [ready(1)], "local": True}
    pull = {"number": 7, "user": {"login": "builder"}, "body": "Brief: #77\n"}
    monkeypatch.setattr(module, "open_pull", lambda root: (REPO, pull))
    monkeypatch.setattr(module, "git_out", lambda root, *a: HEAD)
    monkeypatch.setattr(module, "gh_get", lambda root, endpoint: held["comments"])
    monkeypatch.setattr(route, "record_open", lambda repo, root=None: held["local"])
    monkeypatch.setattr(module, "settings", lambda root: ("changed", "main", None))
    monkeypatch.setattr(module, "selection", lambda root, branch: ([("x.py",)], 1, 9))
    monkeypatch.setattr(module, "run_commands", lambda root, env, commands: (0, "", ""))
    monkeypatch.setattr(module, "body_file", lambda root: None)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    held["module"] = module
    return held


def stop(hook, monkeypatch, capsys, active: bool = False) -> str:
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"stop_hook_active": active})))
    assert hook["module"].main() == 0
    return capsys.readouterr().out


def test_the_stop_hook_asks_for_the_post_once(hook, monkeypatch, capsys):
    """REQ-039: answer 5: a ready report on HEAD with no record blocks; the second stop passes."""
    out = stop(hook, monkeypatch, capsys)
    reason = json.loads(out)["reason"]
    assert reason == (
        "stop check: post the evidence record of this head: python3 scripts/agk/evidence.py"
        f" post --pr 7 --head {HEAD} (session rule 30)"
    )
    assert stop(hook, monkeypatch, capsys, active=True) == ""


def test_the_stop_hook_allows_a_posted_record_hosted_mode_and_a_failed_read(
    hook, monkeypatch, capsys
):
    """REQ-039: answers 5 and 7: with the record, in hosted mode, or on a failed read: no block."""
    hook["comments"] = [ready(1), posted(2)]
    assert stop(hook, monkeypatch, capsys) == ""
    hook["comments"], hook["local"] = [ready(1)], False
    assert stop(hook, monkeypatch, capsys) == ""
    hook["comments"], hook["local"] = None, True
    assert stop(hook, monkeypatch, capsys) == ""


# --- answer 10: the class stays closed ----------------------------------------------------------


def test_every_reader_calls_ready_record():
    """REQ-039: answer 10: the router, the queue and the hook read readiness one way."""
    assert "ready_record(f, head)" in inspect.getsource(route.local_proof)
    assert "ready_record" in inspect.getsource(session.record_hold)
    assert "record_hold" in inspect.getsource(session.review_line)
    hook_text = (ROOT / ".claude/hooks/stop_check.py").read_text(encoding="utf-8")
    assert "route.ready_record(f, head)" in hook_text
    assert "EVIDENCE_LINE.match" not in inspect.getsource(route)
