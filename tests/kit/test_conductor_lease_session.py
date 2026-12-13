"""The conductor lease names its session (brief #2439, ADR-1014).

REQ-071. A take writes a session token (16 hex characters, made on the checkout's first take and
kept in the lease mark beside the name) into the marker's first line; while the lease is valid a
take by another session is refused, the same name included, and an old marker without a token is
kept only by a checkout whose mark names it. Every conductor prompt and the role file make the take
the first step, and `launch.py role --role conductor` reads the holder before it starts anything.
A `gh` stub serves recorded comment lists with invented logins; no network.
"""

from __future__ import annotations

import ast
import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import conductor
import launch
import pytest
from test_conductor_commands import (  # noqa: F401 - the fixtures
    OFF,
    PLAN,
    ago,
    posts,
    proj,
    run,
    stub,
    until,
    with_plan,
)
from test_session import REPO, SCRIPTS, clean_env, comment

ROOT = Path(__file__).resolve().parents[2]
MINE = "ab" * 8  # invented session tokens, low entropy on purpose
THEIRS = "cd" * 8
SETTING = "(setting: plan_issue in the flow table of agk.toml)"
CLOSE = "close-tab: {name}: another conductor holds the lease; this session ends"
TAKE_FIRST = "first run `python3 scripts/agk/conductor.py lease --take {name}`"


def held(minutes: int, who: str = "c1", token: str | None = THEIRS) -> dict:
    """A marker written MINUTES ago, with TOKEN (None: the old form without one)."""
    stamp = ago(minutes)
    tail = f" token {token}" if token else ""
    return comment(5, "boss", f"Conductor: active {stamp} {who} since {stamp}{tail}", stamp)


def mark_of(proj) -> Path:  # noqa: F811
    return proj.root / ".git" / "agk" / "lease"


def marked(proj, text: str) -> None:  # noqa: F811
    mark = mark_of(proj)
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.write_text(f"{text}\n", encoding="utf-8")


def take(proj, stub, name: str = "c1", env: dict | None = None):  # noqa: F811
    run_env = clean_env()
    run_env.update(PATH=f"{stub.bin}:{run_env['PATH']}", GH_STUB_DIR=str(stub.dir), **(env or {}))
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(SCRIPTS / "conductor.py"), "lease", "--take", name],
        cwd=proj.root, capture_output=True, text=True, env=run_env, timeout=60,
    )  # fmt: skip


def written(stub) -> str:  # noqa: F811
    made = posts(stub)
    assert len(made) == 1, made
    return made[0][2][made[0][2].index("-f") + 1].splitlines()[0]  # the marker's first line


def test_a_second_session_under_the_held_name_is_refused(proj, stub):  # noqa: F811
    """REQ-071: answer 2: the same name in another checkout takes nothing."""
    marker = held(3)
    with_plan(proj, stub, [marker])
    for mark in (None, f"c1 {MINE}"):
        if mark:
            marked(proj, mark)
        out = take(proj, stub)
        assert out.returncode == 3, out.stdout + out.stderr
        assert (
            out.stdout.strip()
            == f"lease: held by c1 in another session until {until(marker)} {SETTING}"
        )
    assert posts(stub) == []


def test_the_holder_renews_with_its_own_token(proj, stub):  # noqa: F811
    """REQ-071: answer 2: the mark's token matches the marker's, so the take renews it."""
    marked(proj, f"c1 {THEIRS}")
    with_plan(proj, stub, [held(5)])
    stub.serve(f"repos/{REPO}/issues/comments/5", {}, method="PATCH")
    out = take(proj, stub)
    assert out.returncode == 0, out.stdout + out.stderr
    body = written(stub)
    assert body.startswith("body=Conductor: active ") and " c1 since " in body
    assert body.endswith(f" token {THEIRS}")
    assert mark_of(proj).read_text(encoding="utf-8").split() == ["c1", THEIRS]


def test_a_job_with_the_supervisors_token_renews_from_another_worktree(proj, stub):  # noqa: F811
    """REQ-071: answer 4: a job the pass starts carries the pass's token (AGK_LEASE_SESSION)."""
    with_plan(proj, stub, [held(5)])
    stub.serve(f"repos/{REPO}/issues/comments/5", {}, method="PATCH")
    out = take(proj, stub, env={"AGK_LEASE_SESSION": THEIRS})
    assert out.returncode == 0, out.stdout + out.stderr
    assert written(stub).endswith(f"token {THEIRS}")
    assert mark_of(proj).read_text(encoding="utf-8").split() == ["c1", THEIRS]


def test_an_old_marker_is_kept_by_its_marked_name_and_refused_to_another(proj, stub):  # noqa: F811
    """REQ-071: answer 2: the old form without a token counts as this checkout's only when the
    mark names NAME; the renew then writes a token, made once and kept in the mark."""
    marker = held(4, token=None)
    with_plan(proj, stub, [marker])
    out = take(proj, stub)
    assert out.returncode == 3
    assert "held by c1 in another session" in out.stdout
    marked(proj, "c1")
    stub.serve(f"repos/{REPO}/issues/comments/5", {}, method="PATCH")
    out = take(proj, stub)
    assert out.returncode == 0, out.stdout + out.stderr
    made = re.fullmatch(
        r"body=Conductor: active \S+ c1 since \S+ token ([0-9a-f]{16})", written(stub)
    )
    assert made, written(stub)
    assert mark_of(proj).read_text(encoding="utf-8").split() == ["c1", made.group(1)]


def test_a_lapsed_lease_of_another_session_is_taken(proj, stub):  # noqa: F811
    """REQ-071: answer 2: the 10-minute lapse is unchanged."""
    with_plan(proj, stub, [held(11)])
    stub.serve(f"repos/{REPO}/issues/comments/5", {}, method="PATCH")
    out = take(proj, stub)
    assert out.returncode == 0, out.stdout + out.stderr
    token = written(stub).rsplit(" token ", 1)[1]
    assert re.fullmatch(r"[0-9a-f]{16}", token) and token != THEIRS
    assert mark_of(proj).read_text(encoding="utf-8").split() == ["c1", token]


def test_a_first_take_posts_a_marker_with_a_token_and_keeps_it(proj, stub):  # noqa: F811
    """REQ-071: answer 1: a fresh take writes the token; a second fresh take reuses it."""
    with_plan(proj, stub, [])
    assert take(proj, stub, "c2").returncode == 0
    token = written(stub).rsplit(" token ", 1)[1]
    assert mark_of(proj).read_text(encoding="utf-8").split() == ["c2", token]
    assert PLAN in posts(stub)[0][1]


def test_the_lease_line_reads_both_forms():
    """REQ-071: answer 1: the old line still parses; the token is its own group."""
    old = conductor.LEASE_LINE.fullmatch(
        "Conductor: active 2026-12-10T05:13:00Z c1 since 2026-12-10T05:00:00Z"
    )
    new = conductor.LEASE_LINE.fullmatch(
        f"Conductor: active 2026-12-10T05:13:00Z c1 since 2026-12-10T05:00:00Z token {MINE}"
        "; tools: gitleaks missing"
    )
    assert old and old.group("token") is None
    assert new and new.group("token") == MINE and new.group("tools")


# --- every start path checks: launch.py role --role conductor -------------------------------


@pytest.fixture
def machine(monkeypatch, tmp_path):
    calls: list = []
    monkeypatch.setattr(launch, "memory_allows", lambda root: True)
    monkeypatch.setattr(launch, "has_process", lambda worktree: False)
    monkeypatch.setattr(launch, "live_conductors", lambda root: [])
    monkeypatch.setattr(launch, "conductor_refusal", lambda root: None)
    monkeypatch.setattr(launch, "show_jobs", lambda root: False)
    monkeypatch.setattr(conductor, "plan_issue", lambda root: 61)
    monkeypatch.setattr(conductor, "verdict_authors", lambda root: ["boss"])
    monkeypatch.setattr(conductor, "own_token", lambda root: MINE)
    monkeypatch.setattr(conductor, "own_name", lambda root: "conductor-long")

    def adapter(words, **kwargs):
        calls.append(words)
        return subprocess.CompletedProcess(words, 0, "", "")

    monkeypatch.setattr(launch.subprocess, "run", adapter)
    return calls


def start(monkeypatch, comments: list, session: str = "conductor-long") -> int:
    monkeypatch.setattr(conductor, "plan_comments", lambda repo, issue: comments)
    monkeypatch.setattr(conductor.session, "repo_name", lambda root: REPO)
    args = ["role", "--role", "conductor", "--session", session, "--adapter", "agk-start"]
    return launch.role_main(args, root=ROOT)


def lease_text(who: str, token: str | None, minutes: int = 2) -> dict:
    stamp = (datetime.now(UTC) - timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
    tail = f" token {token}" if token else ""
    return comment(5, "boss", f"Conductor: active {stamp} {who} since {stamp}{tail}", stamp)


@pytest.mark.parametrize("who", ["conductor-long", "conductor-other"])
def test_role_start_is_stuck_while_another_session_holds_the_lease(
    monkeypatch, machine, capsys, who
):
    """REQ-071: answer 4: any name, the same name included, starts nothing."""
    marker = lease_text(who, THEIRS)
    assert start(monkeypatch, [marker]) == 1
    end = until(marker)
    assert capsys.readouterr().out.strip() == (
        f"stuck: conductor conductor-long not started (lease held by {who} until {end})"
    )
    assert machine == []


@pytest.mark.parametrize(
    "comments", [[], [lease_text("conductor-long", MINE)], [lease_text("c9", THEIRS, 11)]]
)
def test_role_start_goes_on_when_the_lease_is_free_or_its_own(
    monkeypatch, machine, capsys, comments
):
    """REQ-071: answer 4: a free, lapsed or own lease starts the conductor as before."""
    assert start(monkeypatch, comments) == 0
    assert capsys.readouterr().out.strip() == "started conductor conductor-long"
    assert len(machine) == 1


def test_role_start_reads_no_lease_when_it_is_off(monkeypatch, machine, capsys):
    """REQ-071: answer 5: `plan_issue` unset: only this machine's check holds."""
    monkeypatch.setattr(conductor, "plan_issue", lambda root: None)
    monkeypatch.setattr(conductor, "plan_comments", lambda repo, issue: pytest.fail("read"))
    args = ["role", "--role", "conductor", "--session", "c1", "--adapter", "agk-start"]
    assert launch.role_main(args, root=ROOT) == 0
    assert len(machine) == 1


# --- every conductor takes it first: the prompts and the role file ---------------------------


@pytest.mark.parametrize(
    "prompt",
    [
        launch.CONDUCTOR_NOTE,
        conductor.WATCHDOG_PROMPT,
        conductor.JOB_PROMPT,
    ],
)
def test_each_conductor_prompt_takes_the_lease_first_and_ends_on_a_refusal(prompt):
    """REQ-071: answer 3."""
    text = prompt.format(name="c7", repo=REPO, why="the queue changed")
    assert TAKE_FIRST.format(name="c7") in text
    assert CLOSE.format(name="c7") in text
    assert "lease --show" not in text


def test_the_role_file_takes_the_lease_first():
    """REQ-071: answer 3: a conductor started outside the kit refuses too."""
    text = " ".join(
        (ROOT / ".claude" / "agents" / "conductor.md").read_text(encoding="utf-8").split()
    )
    assert TAKE_FIRST.format(name="<name>") in text
    assert CLOSE.format(name="<name>") in text


def functions(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    return {
        node.name: ast.get_source_segment(text, node) or ""
        for node in ast.walk(ast.parse(text))
        if isinstance(node, ast.FunctionDef)
    }


def test_each_launch_function_that_starts_a_conductor_reads_the_holder():
    """REQ-071: answer 8: the class stays closed: a start function of `launch.py` that gives the
    conductor note to an adapter reads the holder (`conductor_lease_held`, which reads
    `lease_holder`)."""
    found = functions(SCRIPTS / "launch.py")
    starters = [
        n for n, src in found.items() if "CONDUCTOR_NOTE" in src and "subprocess.run(" in src
    ]
    assert starters == ["role_main"]
    assert all("conductor_lease_held(" in found[n] for n in starters)
    assert "lease_holder(" in functions(SCRIPTS / "common.py")["conductor_lease_held"]


def test_role_start_goes_on_when_the_lease_cannot_be_read(monkeypatch, machine, capsys):
    """REQ-071: answer 4: an unreadable lease stops no start; the first step takes it."""

    def unreadable(repo, issue):
        raise conductor.CheckError("the comments of #61 cannot be read")

    monkeypatch.setattr(conductor, "plan_comments", unreadable)
    monkeypatch.setattr(conductor.session, "repo_name", lambda root: REPO)
    args = ["role", "--role", "conductor", "--session", "c1", "--adapter", "agk-start"]
    assert launch.role_main(args, root=ROOT) == 0
    assert len(machine) == 1


def test_the_pass_gives_its_token_to_the_job_it_starts(monkeypatch):
    """REQ-071: answer 4: the job runs in its own worktree, so the pass hands it the token."""
    seen: list = []

    def adapter(words, **kwargs):
        seen.append(kwargs["env"])
        return subprocess.CompletedProcess(words, 0, "", "")

    monkeypatch.setattr(conductor.subprocess, "run", adapter)
    monkeypatch.setattr(conductor, "own_token", lambda root: MINE)
    assert (
        conductor.start_job(ROOT, "agk-start", "c1", REPO, "the queue changed", ("mid", "medium"))
        == ""
    )
    assert seen[0]["AGK_LEASE_SESSION"] == MINE


# --- brief #2482 (ADR-1024): a start that never takes the lease is restarted ----------------------

NOON = datetime(2026, 12, 11, 9, 44, 6, tzinfo=UTC)  # the fake clock: the dead start of #661


def at(minutes: float) -> datetime:
    return NOON + timedelta(minutes=minutes)


def stamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def started(cid: int, minutes: float, text: str, login: str = "boss") -> dict:
    """A `Started:` comment created MINUTES after NOON, its first line TEXT."""
    return comment(cid, login, f"{text}\n\nWho: AGK launcher", stamp(at(minutes)))


def marker_at(cid: int, minutes: float, kind: str = "active", who: str = "cloud-conductor") -> dict:
    moment = stamp(at(minutes))
    return comment(cid, "boss", f"Conductor: {kind} {moment} {who} since {moment}", moment)


LAUNCHED = started(9, 0, "Started: conductor-long 2026-12-11T09:45Z by the launcher")


def restart(comments: list, minutes: float) -> str:
    return conductor.restart_line(comments, ["@boss"], at(minutes))


def test_the_dead_start_of_661_is_due_after_the_grace_and_waits_before_it():
    """REQ-041: brief #2482 answer 1 and Measured: the saved start of 09:44Z waits, then is due
    at 09:59Z, no later; the earlier of its stamp and its comment time is the start."""
    assert conductor.START_GRACE == conductor.LEASE_MINUTES + 5
    assert restart([LAUNCHED], 3) == (
        "restart: wait 12 min (start conductor-long 2026-12-11T09:44:06Z has not taken the lease)"
    )
    assert restart([LAUNCHED], 15) == (
        "restart: due (start conductor-long 2026-12-11T09:44:06Z took no lease in 15 min)"
    )
    assert restart([LAUNCHED], 27).startswith("restart: due (start conductor-long ")


def test_no_start_or_a_marker_since_the_start_is_due_at_once():
    """REQ-041: answer 1 and answer 7: no start; a take under another name since the start, then
    released or lapsed; a released marker after the start: due at once, not after the grace."""
    due = "restart: due (no live start)"
    assert restart([], 1) == due
    assert restart([LAUNCHED, marker_at(5, 2, who="cloud-conductor")], 30) == due
    assert restart([LAUNCHED, marker_at(5, 1, kind="released")], 2) == due
    assert restart([marker_at(5, -60), LAUNCHED], 2).startswith("restart: wait 13 min ")


def test_only_a_listed_conductor_start_counts_and_the_newest_decides():
    """REQ-041: answers 5 and 7: an unlisted author's start, a builder's and a steward's are
    ignored; of two starts the newest decides; an unreadable stamp takes the comment's time."""
    others = [
        started(1, 0, "Started: conductor-long 2026-12-11T09:45Z by the launcher", "stranger"),
        started(2, 0, "Started: cb2482 2026-12-11T09:44:06Z by the supervisor (build)"),
        started(3, 0, "Started: steward-1 2026-12-11T09:44:06Z"),
    ]
    assert restart(others, 1) == "restart: due (no live start)"
    assert conductor.restart_line([LAUNCHED], [], at(1)) == "restart: due (no live start)"
    assert conductor.restart_line([LAUNCHED], ["@REPLACE-ME"], at(1)) == (
        "restart: due (no live start)"
    )
    newer = started(10, 20, "Started: conductor-long 10:04Z by the launcher")
    assert restart([LAUNCHED, newer], 22) == (
        "restart: wait 13 min (start conductor-long 2026-12-11T10:04:06Z has not taken the lease)"
    )


def test_a_start_in_the_future_reads_as_age_zero():
    """REQ-041: answer 7: clock skew: a start after now waits the whole grace."""
    assert restart([started(9, 5, "Started: conductor-long by the launcher")], 0) == (
        "restart: wait 15 min (start conductor-long 2026-12-11T09:49:06Z has not taken the lease)"
    )


def show(proj, stub, comments: list, top: str = ""):  # noqa: F811
    with_plan(proj, stub, comments)
    if top:
        proj.write("agk.toml", f"{top}\n[flow]\nconductor_poll_seconds = 1\nplan_issue = 61\n")
    return run(proj, stub, "lease", "--show")


def test_show_keeps_its_first_line_and_adds_the_restart_line_only_when_free(proj, stub):  # noqa: F811
    """REQ-041: answers 1 and 8: a free lease always prints a `restart:` line, a held one none;
    the first line is unchanged, the exit 0 and every call a GET."""
    fresh = held(3)
    out = show(
        proj, stub, [started(9, 0, f"Started: conductor-long {ago(20)} by the launcher"), fresh]
    )
    assert out.returncode == 0, out.stderr
    assert out.stdout.splitlines() == [f"lease: held by c1 until {until(fresh)}"]
    out = show(proj, stub, [comment(1, "boss", f"Started: conductor-long {ago(20)} x", ago(20))])
    assert out.returncode == 0, out.stderr
    lines = out.stdout.splitlines()
    assert lines[0] == "lease: free" and len(lines) == 2
    assert re.fullmatch(
        r"restart: due \(start conductor-long \S+ took no lease in 20 min\)", lines[1]
    )
    assert all(c[0] == "GET" for c in stub.calls())


def test_show_says_none_while_paused_and_nothing_while_off(proj, stub):  # noqa: F811
    """REQ-041: answer 5: `paused = true` restarts nothing; an unset plan issue prints only the
    off line, as before."""
    out = show(proj, stub, [], top="paused = true")
    assert out.stdout.splitlines() == ["lease: free", "restart: none (agk paused)"]
    proj.write("agk.toml", "[flow]\nconductor_poll_seconds = 1\n")
    out = run(proj, stub, "lease", "--show")
    assert out.returncode == 0 and out.stdout.splitlines() == [OFF]


def test_the_role_file_takes_the_lease_before_it_reads_the_rules_in_every_mode():
    """REQ-041: answers 2 and 8: the role's first command, a long session's as a job's, is the
    take, named before the files it reads first, so no start stays invisible past the grace."""
    text = " ".join(
        (ROOT / ".claude" / "agents" / "conductor.md").read_text(encoding="utf-8").split()
    )
    first = (
        "In every mode your first command is `python3 scripts/agk/conductor.py lease --take <name>`"
    )
    assert first in text
    assert text.index(first) < text.index("read `CLAUDE.md`, `constitution/principles.md`")
    assert (
        "Read `CLAUDE.md`, `constitution/principles.md` and `config/session-rules.md` first"
        not in text
    )
