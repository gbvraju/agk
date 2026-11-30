"""In local mode a light re-prove keeps its clearing without gitleaks (brief #2201, ADR-0913).

REQ-057. When the conductor's session has no gitleaks, the head its light re-prove makes (SPEC-0050
rule 7a) still gets its record: `prepush.py --carry-scan <old head>` passes the `secret-scan` step
only when the old head's record in the shared evidence folder ran gitleaks and
`session_plan.light_merge` proves that the new head adds only the default branch's commits
(answer 1); `conductor.py reprove` passes the option (answer 2); `evidence.py check` accepts the
carried unit on the same proof (answer 3); and the merger still needs every required check green
on GitHub for a carried head (answer 4). Git repositories in `tmp_path` and stubbed REST answers;
invented data only (example.com), no network.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tomllib
from pathlib import Path

import pytest
from test_light_reprove import (
    BODY,
    BOTTOM,
    REPORT,
    SCRIPT,
    TOP,
    LocalStub,
    Runs,
    commit,
    git,
    local_stubbed,
    local_world,
    no_worktree,
    posted,
    reprove_world,
    update_branch,
    world,
)

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))

import conductor  # noqa: E402
import evidence  # noqa: E402
import merge_cleared  # noqa: E402
import prepush  # noqa: E402

CARRIED = "(secret scan carried)"
TODAY = "Local evidence: none (gitleaks is not installed (tool: gitleaks))"


def scan_step(root: Path, base: str, head: str) -> dict:
    """The `secret-scan` step of a record that ran gitleaks on HEAD (the argv prepush records)."""
    mb = git(root, "merge-base", base, head)
    return {
        "name": "secret-scan",
        "outcome": "ok",
        "not_run": False,
        "argv": ["<outside>/gitleaks", "git", "--no-banner", "--redact", "--exit-code", "1",
                 f"--log-opts={mb}..{head}", "."],
        "cwd": ".",
        "exit": 0,
        "seconds": 0.1,
        "output_sha256": hashlib.sha256(b"").hexdigest(),
        "output_bytes": 0,
    }  # fmt: skip


def write_record(root: Path, head: str, base: str, step: dict) -> str:
    """Write the schema-1 record of HEAD to the clone's shared folder; return its sha256."""
    record = {
        "schema": 1,
        "head": head,
        "base": git(root, "rev-parse", f"{base}^{{commit}}"),
        "started": "2026-11-29T18:00:00Z",
        "tree_clean": True,
        "versions": {"python3": "3.12.0"},
        "steps": [step],
        "notes": [],
        "not_run": [],
        "result": "passed",
    }
    path = Path(git(root, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    path = path / "agk-evidence" / f"{head}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(record, indent=2, sort_keys=True) + "\n").encode("utf-8")
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def carry_world(tmp_path: Path, extra: dict | None = None):
    """A repository whose `feature` (OLD, with a gitleaks record) is merged with `main` (NEW):
    (the checkout at NEW, OLD, NEW)."""
    root, old, main = world(tmp_path, {"agk.toml": TOP}, {"agk.toml": BOTTOM})
    new = update_branch(root, old, main, extra)
    write_record(root, old, "main", scan_step(root, "main", old))
    git(root, "checkout", "-q", "--detach", new)
    return root, old, new


def no_gitleaks(monkeypatch) -> None:
    monkeypatch.setattr(prepush.shutil, "which", lambda name: None)


def scanned(root: Path, carry: str | None, base: str = "main"):
    mb = git(root, "merge-base", base, "HEAD")
    return prepush.secret_scan(root, mb, None, carry, base)


# --- answer 1: the carried scan --------------------------------------------------------------


def test_a_light_merge_without_gitleaks_carries_the_scan(tmp_path, monkeypatch):
    root, old, _ = carry_world(tmp_path)
    no_gitleaks(monkeypatch)
    step = scanned(root, old)
    assert step.outcome == "ok"
    folder = Path(git(root, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    sha = hashlib.sha256((folder / "agk-evidence" / f"{old}.json").read_bytes()).hexdigest()
    assert step.ran is not None and step.ran.argv == ["carried", old, sha[:12]]
    assert step.text == (
        f"secret-scan: carried from record {sha[:12]} of {old[:12]} (light merge: only the "
        "default branch's commits, SPEC-0050 rule 7a)"
    )
    entry = prepush.step_record("secret-scan", step, 0.1, root)
    assert entry["argv"] == ["carried", old, sha[:12]] and entry["exit"] == 0


def test_without_the_option_a_missing_gitleaks_still_fails(tmp_path, monkeypatch):
    root, _, _ = carry_world(tmp_path)
    no_gitleaks(monkeypatch)
    step = scanned(root, None)
    assert step.outcome == "FAIL" and "tool: gitleaks" in step.text


def test_a_record_whose_old_scan_was_deferred_does_not_carry(tmp_path, monkeypatch):
    root, old, _ = carry_world(tmp_path)
    deferred = {**scan_step(root, "main", old), "argv": [], "exit": None}
    write_record(root, old, "main", deferred)
    no_gitleaks(monkeypatch)
    step = scanned(root, old)
    assert step.outcome == "FAIL" and "tool: gitleaks" in step.text


@pytest.mark.parametrize("case", ["missing", "failed", "dirty", "other head"])
def test_an_old_record_that_does_not_agree_does_not_carry(tmp_path, monkeypatch, case):
    root, old, _ = carry_world(tmp_path)
    step = scan_step(root, "main", old)
    folder = Path(git(root, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    path = folder / "agk-evidence" / f"{old}.json"
    if case == "missing":
        path.unlink()
    else:
        data = json.loads(path.read_text(encoding="utf-8"))
        if case == "failed":
            data["result"] = "failed"
        elif case == "dirty":
            data["tree_clean"] = False
        else:
            data["head"] = "b" * 40
        path.write_text(json.dumps(data), encoding="utf-8")
    assert step["exit"] == 0
    no_gitleaks(monkeypatch)
    assert scanned(root, old).outcome == "FAIL"


def test_a_head_that_is_not_the_light_merge_does_not_carry(tmp_path, monkeypatch):
    root, old, _ = carry_world(tmp_path, extra={"docs/added.md": "more\n"})
    no_gitleaks(monkeypatch)
    assert scanned(root, old).outcome == "FAIL"


def test_a_non_shared_overlap_does_not_carry(tmp_path, monkeypatch):
    root, old, main = world(tmp_path, {SCRIPT: TOP}, {SCRIPT: BOTTOM})
    new = update_branch(root, old, main)
    write_record(root, old, "main", scan_step(root, "main", old))
    git(root, "checkout", "-q", "--detach", new)
    no_gitleaks(monkeypatch)
    assert scanned(root, old).outcome == "FAIL"


def test_with_gitleaks_the_option_is_ignored_and_gitleaks_runs(tmp_path, monkeypatch):
    root, old, _ = carry_world(tmp_path)
    ran: list[list[str]] = []
    monkeypatch.setattr(prepush.shutil, "which", lambda name: "/opt/example/gitleaks")
    monkeypatch.setattr(
        prepush, "ran_step", lambda cmd, cwd, env=None: ran.append(cmd) or prepush.Step("ok")
    )
    assert scanned(root, old).outcome == "ok"
    assert ran and ran[0][0] == "/opt/example/gitleaks"


def chain_world(tmp_path: Path):
    """OLDER (gitleaks record), OLD = its light merge of main (carried record), NEW = OLD's light
    merge of a later main: (the checkout at NEW, OLDER, OLD, NEW)."""
    root, older, first = world(tmp_path, {"agk.toml": TOP}, {"agk.toml": BOTTOM})
    old = update_branch(root, older, first)
    later = commit(root, {"agk.toml": BOTTOM.replace("line 3", "later")}, "later main")
    new = update_branch(root, old, later)
    sha = write_record(root, older, first, scan_step(root, first, older))
    write_record(
        root, old, first, {**scan_step(root, first, old), "argv": ["carried", older, sha[:12]]}
    )
    git(root, "checkout", "-q", "--detach", new)
    return root, older, old, new


def test_a_second_light_merge_carries_when_the_chain_ends_in_gitleaks(tmp_path, monkeypatch):
    root, _, old, _ = chain_world(tmp_path)
    no_gitleaks(monkeypatch)
    assert scanned(root, old).outcome == "ok"


def test_a_chain_deeper_than_carry_depth_does_not_carry(tmp_path, monkeypatch):
    root, _, old, _ = chain_world(tmp_path)
    no_gitleaks(monkeypatch)
    monkeypatch.setattr(prepush, "CARRY_DEPTH", 1)
    assert scanned(root, old).outcome == "FAIL"


def test_a_chain_whose_record_digest_differs_does_not_carry(tmp_path, monkeypatch):
    root, older, old, _ = chain_world(tmp_path)
    write_record(
        root, old, "main", {**scan_step(root, "main", old), "argv": ["carried", older, "0" * 12]}
    )
    no_gitleaks(monkeypatch)
    assert scanned(root, old).outcome == "FAIL"


def test_carry_depth_is_the_mergers():
    assert prepush.CARRY_DEPTH == merge_cleared.CARRY_DEPTH == 8


@pytest.mark.parametrize("value", ["not-a-sha", "a" * 39, "A" * 40, ""])
def test_a_bad_carry_scan_value_is_refused_naming_the_option(value, capsys):
    args = ["--carry-scan", value] if value else ["--carry-scan"]
    assert prepush.main(args) == 2
    err = capsys.readouterr().err
    assert "the option is refused (option: --carry-scan)" in err
    assert not value or value not in err


# --- answer 3: the check reads it ------------------------------------------------------------


def carried_record(root: Path, old: str, new: str) -> dict:
    folder = Path(git(root, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    sha = hashlib.sha256((folder / "agk-evidence" / f"{old}.json").read_bytes()).hexdigest()
    step = {**scan_step(root, "main", new), "argv": ["carried", old, sha[:12]]}
    return {"head": new, "base": git(root, "rev-parse", "main"), "steps": [step]}


def test_the_evidence_check_agrees_on_a_carried_scan(tmp_path):
    root, old, new = carry_world(tmp_path)
    units, diffs, notes = evidence.rebuild(root, carried_record(root, old, new), {}, 60)
    assert diffs == [] and units == {}
    assert any("secret-scan (carried from" in n and old[:12] in n for n in notes), notes


@pytest.mark.parametrize("case", ["missing", "not light"])
def test_the_evidence_check_differs_naming_the_unit(tmp_path, case):
    extra = {"docs/added.md": "more\n"} if case == "not light" else None
    root, old, new = carry_world(tmp_path, extra)
    record = carried_record(root, old, new)
    if case == "missing":
        folder = Path(git(root, "rev-parse", "--path-format=absolute", "--git-common-dir"))
        (folder / "agk-evidence" / f"{old}.json").unlink()
    _, diffs, _ = evidence.rebuild(root, record, {}, 60)
    assert diffs == ["not what prepush runs: secret-scan (field: carry)"]


# --- answer 2 and 7: the record step uses it -------------------------------------------------


def old_record(clone: Path, head: str) -> None:
    write_record(clone, head, "origin/main", scan_step(clone, "origin/main", head))


def test_a_local_light_merge_without_gitleaks_posts_an_agreeing_record(
    tmp_path, monkeypatch, capsys
):
    clone, origin, head, new = local_world(tmp_path)
    old_record(clone, head)
    stub, runs = LocalStub(origin, head, new), Runs(clone, new)
    local_stubbed(monkeypatch, stub, runs, gitleaks=False)
    assert conductor.main(["reprove", "--pr", "7", "--apply"], clone) == 0
    [prepush_argv, check_argv] = runs.argv
    assert prepush_argv[-2:] == ["--carry-scan", head]
    assert check_argv[2:5] == ["check", "--head", new]
    [body] = posted(stub)
    assert body.startswith(f"body=Report: {new} {REPORT}\n\nEvidence: prepush schema 1, head")
    local = [x for x in body.splitlines() if x.startswith(f"Local evidence: {new} ")]
    assert local and "Evidence check: agrees" in local[0]
    assert local[0].endswith(f"(the conductor's light re-prove record) {CARRIED}")
    assert CARRIED in capsys.readouterr().out
    no_worktree(clone)


def test_without_an_old_record_the_light_merge_goes_back_to_a_builder(tmp_path, monkeypatch):
    clone, origin, head, new = local_world(tmp_path)
    stub, runs = LocalStub(origin, head, new), Runs(clone, new)
    local_stubbed(monkeypatch, stub, runs, gitleaks=False)
    assert conductor.main(["reprove", "--pr", "7", "--apply"], clone) == 3
    [body] = posted(stub)
    assert TODAY in body and runs.argv == []


def test_a_deferred_body_still_goes_back_to_a_builder(tmp_path, monkeypatch):
    clone, origin, head, new = local_world(tmp_path)
    old_record(clone, head)
    stub = LocalStub(origin, head, new, body=BODY + "Secret-scan: deferred to CI\n")
    runs = Runs(clone, new)
    local_stubbed(monkeypatch, stub, runs, gitleaks=False)
    assert conductor.main(["reprove", "--pr", "7", "--apply"], clone) == 3
    [body] = posted(stub)
    assert "Local evidence: none (Secret-scan" in body and runs.argv == []


def test_a_failed_carried_scan_is_todays_none(tmp_path, monkeypatch):
    clone, origin, head, new = local_world(tmp_path)
    old_record(clone, head)
    stub, runs = LocalStub(origin, head, new), Runs(clone, new, prepush=1)
    local_stubbed(monkeypatch, stub, runs, gitleaks=False)
    assert conductor.main(["reprove", "--pr", "7", "--apply"], clone) == 3
    [body] = posted(stub)
    assert "Local evidence: none (" in body and f"Local evidence: {new}" not in body
    no_worktree(clone)


def test_a_non_shared_overlap_still_returns_none_and_exit_3(tmp_path, monkeypatch, capsys):
    clone, head, _ = reprove_world(tmp_path, {SCRIPT: TOP}, {SCRIPT: BOTTOM})
    old_record(clone, head)
    stub = LocalStub(tmp_path / "origin.git", head, "c" * 40)
    runs = Runs(clone, "c" * 40)
    local_stubbed(monkeypatch, stub, runs, gitleaks=False)
    assert conductor.main(["reprove", "--pr", "7", "--apply"], clone) == 3
    assert "full re-prove" in capsys.readouterr().out
    assert posted(stub) == [] and runs.argv == []


@pytest.mark.parametrize("execution", ["hosted", "hybrid", "pool"])
def test_hosted_mode_is_unchanged(tmp_path, monkeypatch, execution):
    clone, origin, head, new = local_world(tmp_path, execution)
    old_record(clone, head)
    stub, runs = LocalStub(origin, head, new), Runs(clone, new)
    local_stubbed(monkeypatch, stub, runs, gitleaks=False)
    assert conductor.main(["reprove", "--pr", "7", "--apply"], clone) == 0
    assert posted(stub) == [f"body=Report: {new} {REPORT}\n\nWho: AGK conductor"]
    assert runs.argv == []


def test_the_evidence_only_record_is_unchanged():
    import inspect

    source = inspect.getsource(conductor.evidence_record)
    assert "reprove_record(root, number, head, " in source and "old=" not in source


# --- answer 4: the merge still needs GitHub --------------------------------------------------


def carried_head(tmp_path: Path) -> tuple[Path, str]:
    root, old, new = carry_world(tmp_path)
    record = carried_record(root, old, new)
    write_record(root, new, "main", record["steps"][0])
    return root, new


def test_the_merger_holds_a_carried_head_whose_checks_have_not_reported(tmp_path, monkeypatch):
    root, new = carried_head(tmp_path)
    monkeypatch.setattr(merge_cleared, "read_pages", lambda *args, **kw: [])
    with pytest.raises(merge_cleared.Held, match="a required check is missing"):
        merge_cleared.carried_checks(root, "example/agk", new, [], ["governance"])


def test_the_merger_reads_the_carried_line_when_the_record_is_elsewhere(tmp_path, monkeypatch):
    root, _, new = carry_world(tmp_path)
    said = {"body": f"Report: {new} {REPORT}\n\nLocal evidence: {new} x {CARRIED}\n"}
    monkeypatch.setattr(merge_cleared, "read_pages", lambda *args, **kw: [])
    with pytest.raises(merge_cleared.Held, match="a required check is missing"):
        merge_cleared.carried_checks(root, "example/agk", new, [said], ["governance"])


def test_the_merger_reads_no_check_for_a_head_whose_scan_ran(tmp_path, monkeypatch):
    root, old, _ = carry_world(tmp_path)

    def unread(*args, **kw):
        raise AssertionError("no check is read for a head that ran its own scan")

    monkeypatch.setattr(merge_cleared, "read_pages", unread)
    merge_cleared.carried_checks(root, "example/agk", old, [], ["governance"])


def test_holds_calls_the_carried_checks_in_local_mode():
    import inspect

    source = inspect.getsource(merge_cleared.holds)
    local = source.index("local_evidence(verdict, comments, sha")
    assert "carried_checks(root, repo, sha, comments, rules.required)" in source[local:]


# --- answer 5 and the class: settings, rule text, mapping -----------------------------------


def test_session_rule_31_names_the_carried_scan():
    rules = (SCRIPTS.parents[1] / "config" / "session-rules.md").read_text(encoding="utf-8")
    [rule] = [x for x in rules.splitlines() if x.startswith("31. ")]
    assert "--carry-scan" in rule and "light re-prove" in rule


def test_the_new_tests_are_mapped():
    data = tomllib.loads((SCRIPTS.parents[1] / "agk.toml").read_text(encoding="utf-8"))
    maps = {m["code"]: m["tests"] for m in data["testing"]["map"]}
    for code in ("prepush", "conductor", "evidence", "merge_cleared"):
        assert "tests/kit/test_reprove_carry_scan.py" in maps[f"scripts/agk/{code}.py"], code
