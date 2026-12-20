"""Prepush reads only the record comments a check reads, and retries a read that did not connect.

Brief #2555 (found-bug #2549, ADR-1041). `prepush.fetch_record_comments` takes the body and reads
the ids of `check_adrs.needed_ids`, as the workflow's `Record comments` step does (ADR-0501); each
GET is tried at most three times, only when `gh` could not connect or ran past its time limit. A
comment that cannot be read still fails closed. Invented data, a fake `gh` that counts its calls,
no network.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_prepush import path_with

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))

import common  # noqa: E402
import prepush  # noqa: E402
import session  # noqa: E402

ORIGIN = "https://github.com/example-owner/example-repo.git"
COMMENTS = "repos/example-owner/example-repo/issues/comments/"
COVERED = "Advances: REQ-039\nCovered-by: ADR-0009\n"
NO_CONNECT = 'Get "https://api.example.com/": dial tcp 192.0.2.1:443: i/o timeout'
# Answers the call's number with the mode of that place in PLAN, and `ok` past its end.
FAKE_GH = """#!{python}
import json, sys, time
with open({log!r}, 'a+', encoding='utf-8') as fh:
    fh.seek(0)
    at = len(fh.readlines())
    fh.write(json.dumps(sys.argv[1:]) + '\\n')
plan = {plan!r}
mode = plan[at] if at < len(plan) else 'ok'
if mode == 'hang':
    time.sleep(60)
if mode == 'list':
    print('[]'); sys.exit(0)
if mode != 'ok':
    sys.stderr.write(mode + '\\n'); sys.exit(1)
print(json.dumps({{'id': int(sys.argv[-1].rsplit('/', 1)[-1])}}))
"""


class World:
    """A project with records of ADR-0009 (Final 42) and ADR-0010 (Final 77) on its base."""

    def __init__(self, repo, outside: Path, monkeypatch) -> None:
        self.repo, self.outside, self.monkeypatch = repo, outside, monkeypatch
        self.log = outside / "gh-calls.jsonl"
        self.waits: list[float] = []
        # prepush's own waits only: subprocess sleeps through the shared `time` while a program runs
        own = SimpleNamespace(**{**vars(prepush.time), "sleep": self.waits.append})
        monkeypatch.setattr(prepush, "time", own)

    def build(self, base: str = "main", toml: str = "", release: bool = False, origin=True):
        files = {
            "agk.toml": f'version = "1.0.0"\n{toml}',
            "scripts/agk/check_release.py": "# the check exists on the base\n",
        }
        self.repo.commit(files, "base")
        if base != "main":
            self.repo.git("branch", "-m", base)
        for number, pr, cid in (("0009", 7, 42), ("0010", 8, 77)):
            self.record(number, pr, cid)
        if origin:
            self.repo.git("remote", "add", "origin", ORIGIN)
        self.repo.branch()
        changed = {"agk.toml": f'version = "1.1.0"\n{toml}'} if release else {"x.txt": "y\n"}
        self.repo.commit(changed)
        return self

    def record(self, number: str, pr: int, cid: int) -> None:
        message = f"Example (#{pr})\n\nADR-{number} Accepted (Final {cid})\n{common.MERGED_BY}\n"
        self.repo.commit({"README.md": f"{cid}\n"}, message)

    def gh(self, *plan: str):
        tools = self.outside / "tools"
        tools.mkdir()
        (tools / "gh").write_text(
            FAKE_GH.format(python=sys.executable, log=str(self.log), plan=plan), encoding="utf-8"
        )
        (tools / "gh").chmod(0o755)
        self.monkeypatch.setenv("PATH", path_with(tools))
        return self

    def fetch(self, body: str = COVERED, base: str = "main") -> Path | None:
        self.folder = self.outside / "comments"
        self.folder.mkdir()
        return prepush.fetch_record_comments(self.repo.root, base, self.folder, body)

    def read(self) -> list[int]:
        """The comment id of each call, in order; every call a GET of one comment."""
        lines = self.log.read_text(encoding="utf-8").splitlines() if self.log.exists() else []
        calls = [json.loads(line) for line in lines]
        assert all(c[:3] == ["api", "--method", "GET"] for c in calls), calls
        assert all(c[3].startswith(COMMENTS) for c in calls), calls
        return [int(c[3].removeprefix(COMMENTS)) for c in calls]


@pytest.fixture
def world(repo, tmp_path_factory, monkeypatch) -> World:
    return World(repo, tmp_path_factory.mktemp("outside"), monkeypatch)


def ids_in(path: Path | None) -> list[int]:
    assert path is not None and path.is_file(), path
    return [c["id"] for c in json.loads(path.read_text(encoding="utf-8"))]


# --- 1. only the comments a check reads ---------------------------------------------------------


def test_req039_a_covered_by_body_reads_the_named_record_only(world):
    """REQ-039: brief #2555 answer 1 (two records on the base, one GET)."""
    world.build().gh()
    assert ids_in(world.fetch()) == [42]
    assert world.read() == [42]


def test_req039_an_adr_without_a_record_makes_no_call(world):
    """REQ-039: brief #2555 answer 1 (no id needed: the folder, as with no record)."""
    world.build().gh()
    assert world.fetch(COVERED.replace("0009", "0011")) == world.folder
    assert world.read() == []


def test_req039_two_covered_by_lines_read_both_in_id_order(world):
    """REQ-039: brief #2555 answer 7."""
    world.build().gh()
    assert ids_in(world.fetch("Covered-by: ADR-0010\n" + COVERED)) == [42, 77]


def test_req039_a_record_newer_on_the_base_than_the_merge_base_adds_its_id(world):
    """REQ-039: brief #2555 answer 7 (the same ADR recorded on both sides: both ids)."""
    world.build().gh()
    world.repo.git("checkout", "-q", "main")
    world.record("0009", 9, 99)
    world.repo.git("checkout", "-q", "feature")
    assert ids_in(world.fetch()) == [42, 99]


def test_req039_the_base_may_have_another_name(world):
    """REQ-039: brief #2555 answer 5 (`default_branch`, read only through the base)."""
    world.build(base="trunk", toml='default_branch = "trunk"\n').gh()
    assert ids_in(world.fetch(base="trunk")) == [42]


@pytest.mark.parametrize("case", ["no merge base", "no such base"])
def test_req039_a_base_that_does_not_resolve_narrows_nothing(world, case):
    """REQ-039: brief #2555 answer 1 (ADR-0501 decision 2: every id)."""
    world.build().gh()
    if case == "no merge base":
        world.repo.git("checkout", "-q", "--orphan", "apart")
        world.repo.commit({"x.txt": "z\n"}, "apart")
    assert ids_in(world.fetch(base="main" if case == "no merge base" else "missing")) == [42, 77]


@pytest.mark.parametrize(
    ("mode", "release", "expected"),
    [("flow", True, [42, 77]), ("strict", True, [42]), ("flow", False, [42])],
)
def test_req039_only_a_flow_release_reads_every_record(world, mode, release, expected):
    """REQ-039: brief #2555 answer 5 (`pr_mode`)."""
    world.build(toml=f'pr_mode = "{mode}"\n', release=release).gh()
    assert ids_in(world.fetch()) == expected


def test_req039_a_project_without_the_release_check_reads_the_named_ids(world):
    """REQ-039: brief #2555 answer 2 (`check_release.py` is kit-only, never an ImportError)."""
    world.build(toml='pr_mode = "flow"\n', release=True).gh()
    world.monkeypatch.setitem(sys.modules, "check_release", None)  # its import now fails
    assert ids_in(world.fetch()) == [42]


def test_req039_the_plugin_layout_reads_the_projects_records(world):
    """REQ-039: brief #2555 answer 5 (`[kit] layout = "plugin"`: no release check there)."""
    world.build(toml='\n[kit]\nlayout = "plugin"\n').gh()
    world.monkeypatch.setitem(sys.modules, "check_release", None)
    assert ids_in(world.fetch()) == [42]


def test_req039_the_files_forge_makes_no_call(world):
    """REQ-039: brief #2555 answer 5 (`[personal] forge = "files"`: no record, no origin)."""
    world.repo.commit({"agk.toml": '[personal]\nforge = "files"\n'}, "base")
    world.repo.branch()
    world.gh()
    assert world.fetch() == world.folder
    assert world.read() == []


# --- 2. a read that did not connect is tried again ------------------------------------------------


@pytest.mark.parametrize(
    ("plan", "waits"), [((NO_CONNECT,), [1]), ((NO_CONNECT, "error connecting to host"), [1, 2])]
)
def test_req039_a_read_that_did_not_connect_is_tried_again(world, plan, waits):
    """REQ-039: brief #2555 answer 3 (its comment is in the file once)."""
    world.build().gh(*plan)
    assert ids_in(world.fetch()) == [42]
    assert world.read() == [42] * (len(plan) + 1) and world.waits == waits


def test_req039_three_failed_connections_fail_closed(world):
    """REQ-039: brief #2555 answer 3 (never a partial file)."""
    world.build(toml='pr_mode = "flow"\n', release=True).gh("ok", *[NO_CONNECT] * 3)
    assert world.fetch() is None
    assert world.read() == [42, 77, 77, 77] and world.waits == [1, 2]
    assert list(world.folder.iterdir()) == []


def test_req039_a_read_past_its_time_limit_counts_as_not_connected(world):
    """REQ-039: brief #2555 answers 3 and 7 (it ends after the third try, never hangs)."""
    world.build().gh(*["hang"] * 3)
    assert prepush.RECORD_TIMEOUT == 60
    world.monkeypatch.setattr(prepush, "RECORD_TIMEOUT", 0.2)
    assert world.fetch() is None
    assert world.waits == [1, 2]


@pytest.mark.parametrize(
    "answer",
    ["gh: Forbidden (HTTP 403)", "gh: Not Found (HTTP 404)", "API rate limit exceeded", "list"],
)
def test_req039_an_answer_is_never_asked_for_again(world, answer):
    """REQ-039: brief #2555 answer 3 (GitHub answered: one call, and it fails closed)."""
    world.build().gh(answer)
    assert world.fetch() is None
    assert world.read() == [42] and world.waits == []


def test_req039_the_could_not_connect_pattern_is_one(world):
    """REQ-039: brief #2555 answer 3 (moved to common.py, shared and not copied)."""
    assert session.UNREACHABLE is common.UNREACHABLE is prepush.UNREACHABLE


# --- 3. the governance step ----------------------------------------------------------------------


def governance(world: World, **env: str):
    world.repo.write("agk.mk", "agk-governance:\n\t@cat $$AGK_RECORD_COMMENTS\n")
    for name, value in env.items():
        world.monkeypatch.setenv(name, value)
    body = world.outside / "pr-body.md"
    body.write_text(COVERED, encoding="utf-8")
    return prepush.governance(world.repo.root, "main", body)


def test_req039_the_callers_own_file_is_replaced(world):
    """REQ-039: brief #2555 answer 5 (`AGK_RECORD_COMMENTS` is set for the governance run only)."""
    stale = world.outside / "stale.json"
    stale.write_text('[{"id": 1}]', encoding="utf-8")
    world.build().gh(NO_CONNECT)
    step = governance(world, AGK_RECORD_COMMENTS=str(stale))
    assert step.outcome == "ok" and '[{"id": 42}]' in step.text, step
    assert os.environ["AGK_RECORD_COMMENTS"] == str(stale)


def test_req039_the_refusal_names_the_option_never_an_id_or_an_answer(world):
    """REQ-039: brief #2555 answer 5 (the one failure line is unchanged)."""
    world.build().gh(*[NO_CONNECT] * 3)
    step = governance(world)
    assert (step.outcome, step.text) == ("FAIL", prepush.NO_RECORD_COMMENTS)
    assert "42" not in step.text and "dial tcp" not in step.text
