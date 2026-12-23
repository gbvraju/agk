"""The read cache stays small enough that a save never stalls a merge (brief #2609, ADR-1060).

REQ-071. The read cache and the comment store are written by one bounded writer: each file within
`CACHE_BYTES` (the oldest entries dropped first) and `CACHE_KEPT` entries, no body over
`ENTRY_BYTES` kept, a save at most once each `CACHE_SAVE_GAP` while a run reads, a file over twice
the bound never parsed, and a save that took longer than `CACHE_SAVE_SECONDS` turns the cache off
for the rest of the run with one line naming `AGK_READ_CACHE`. The bounds are made small here;
invented data only, no network.
"""

from __future__ import annotations

import ast
import json
import os
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import session
from test_github_direct_transport import PLANTED, WRITER, Server, ok
from test_session import SCRIPTS, clean_env

ROOT = Path(__file__).resolve().parents[2]
REPO = "acme/widgets"
EP = f"repos/{REPO}/issues/"
DROPPED = "read cache: a file over its bound was dropped (AGK_READ_CACHE names the folder, or off)"
SLOW = "read cache: off for this run, a save took too long (AGK_READ_CACHE)"
UNUSABLE = "read cache: off (AGK_READ_CACHE: the folder cannot be used)"


class Clock:
    """A fake clock: `time` and `monotonic` move only when a test moves them."""

    def __init__(self) -> None:
        self.now = 1_000_000.0

    def time(self) -> float:
        return self.now

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def small(monkeypatch, tmp_path):
    """Small bounds, a fake clock, a fresh cache in TMP_PATH and the once-per-run lines unsaid."""
    clock = Clock()
    monkeypatch.setattr(session, "CACHE_BYTES", 4000)
    monkeypatch.setattr(session, "ENTRY_BYTES", 600)
    monkeypatch.setattr(session, "CACHE_KEPT", 4000)
    monkeypatch.setattr(session, "time", SimpleNamespace(
        time=clock.time, monotonic=clock.monotonic, sleep=clock.sleep))  # fmt: skip
    monkeypatch.setattr(session, "CACHE_SAID", set())
    monkeypatch.setenv(session.CACHE_ENV, str(tmp_path / "cache"))
    cache = session.ReadCache()
    monkeypatch.setattr(session, "CACHE", cache)
    monkeypatch.setattr(session, "MEMO", None)
    return SimpleNamespace(clock=clock, cache=cache, folder=tmp_path / "cache")


def body(i: int, width: int = 200) -> dict:
    return {"number": i, "text": "x" * width}


def kept(folder: Path) -> dict:
    return json.loads((folder / "acme__widgets.json").read_text(encoding="utf-8"))["entries"]


# --- answer 1 (a) and (b): a byte bound beside the count, and no oversized body ---------------


def test_forty_bodies_stay_within_the_byte_bound_with_the_newest_kept(small):
    """REQ-071: answer 1 (a); on main all forty are kept."""
    for i in range(40):
        small.clock.now += 1
        small.cache.keep(f"{EP}{i}", f'"e{i}"', body(i))
    small.cache.save()
    path = small.folder / "acme__widgets.json"
    assert path.stat().st_size <= session.CACHE_BYTES
    entries = kept(small.folder)
    assert 0 < len(entries) < 40 and f"{EP}39" in entries
    newest = sorted(entries, key=lambda k: entries[k]["at"])
    assert newest == [f"{EP}{i}" for i in range(40 - len(entries), 40)]


def test_a_body_over_the_entry_bound_is_never_kept(small):
    """REQ-071: answer 1 (b)."""
    small.cache.keep(f"{EP}1", '"e1"', body(1, width=2000))
    small.cache.keep(f"{EP}2", '"e2"', body(2))
    small.cache.save()
    assert small.cache.entry(f"{EP}1") is None
    assert list(kept(small.folder)) == [f"{EP}2"]


# --- answer 1 (c): a save at most once each gap ----------------------------------------------


def test_a_hundred_reads_replace_the_file_a_few_times_not_once_each(small, monkeypatch):
    """REQ-071: answer 1 (c); on main the file is replaced a hundred times."""
    replaced: list[str] = []
    real = os.replace

    def counted(src, dst):
        replaced.append(str(dst))
        real(src, dst)

    monkeypatch.setattr(session.os, "replace", counted)
    monkeypatch.setattr(session, "ENTRY_BYTES", 10_000)
    monkeypatch.setattr(session, "CACHE_BYTES", 1_000_000)
    for i in range(100):
        small.clock.now += 0.5  # fifty seconds in all: one save at the start, one past the gap
        small.cache.keep(f"{EP}{i}", f'"e{i}"', body(i, width=20))
    small.cache.save()  # the exit save writes the rest
    assert 1 <= len(replaced) <= 4, len(replaced)
    assert len(kept(small.folder)) == 100


def test_set_meta_saves_within_the_gap_too(small, monkeypatch):
    """REQ-071: answer 1 (c): the plan's stamp beside the entries follows the same gap."""
    replaced: list[str] = []
    real = os.replace
    monkeypatch.setattr(session.os, "replace", lambda s, d: (replaced.append(d), real(s, d)))
    small.cache.keep(f"{EP}1", '"e1"', body(1))
    for n in range(20):
        small.cache.set_meta(f"{EP}1", "stamp", n)
    assert len(replaced) == 1
    small.cache.save()
    data = json.loads((small.folder / "acme__widgets.json").read_text(encoding="utf-8"))
    assert data["stamp"] == 19


# --- answer 1 (d): a file over twice the bound is never parsed --------------------------------


def big_file(folder: Path, size: int) -> Path:
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / "acme__widgets.json"
    entries = {f"{EP}old{i}": {"etag": '"o"', "body": body(i), "at": 1.0} for i in range(size)}
    path.write_text(json.dumps({"entries": entries}), encoding="utf-8")
    return path


def test_a_file_over_twice_the_bound_is_replaced_without_being_parsed(small, monkeypatch, capsys):
    """REQ-071: answer 1 (d) and answer 2 (a file of an older kit); on main it is parsed."""
    path = big_file(small.folder, 60)
    assert path.stat().st_size > 2 * session.CACHE_BYTES
    parsed: list[int] = []
    real = json.loads
    monkeypatch.setattr(session.json, "loads", lambda text, **kw: (
        parsed.append(len(text)), real(text, **kw))[1])  # fmt: skip
    assert small.cache.entry(f"{EP}old1") is None
    small.cache.keep(f"{EP}1", '"e1"', body(1))
    small.cache.save()
    assert all(n <= 2 * session.CACHE_BYTES for n in parsed), parsed
    assert path.stat().st_size <= session.CACHE_BYTES
    assert list(kept(small.folder)) == [f"{EP}1"]
    err = capsys.readouterr().err
    assert err.count(DROPPED) == 1
    assert str(small.folder) not in err and "acme" not in err


def test_an_oversized_file_is_replaced_even_when_the_run_keeps_nothing(small, capsys):
    """REQ-071: answer 1 (d): the bounded set (here empty) replaces the dropped file."""
    path = big_file(small.folder, 60)
    assert small.cache.entry(f"{EP}old1") is None
    small.cache.save()
    assert path.stat().st_size <= session.CACHE_BYTES and kept(small.folder) == {}
    assert capsys.readouterr().err.count(DROPPED) == 1


def test_a_file_within_twice_the_bound_is_read_and_trimmed(small):
    """REQ-071: answer 1 (a) and (d): over the bound but under twice it is parsed, then trimmed."""
    path = big_file(small.folder, 22)
    assert session.CACHE_BYTES < path.stat().st_size <= 2 * session.CACHE_BYTES
    assert small.cache.entry(f"{EP}old1") is not None
    small.cache.keep(f"{EP}1", '"e1"', body(1))
    small.cache.save()
    assert path.stat().st_size <= session.CACHE_BYTES and f"{EP}1" in kept(small.folder)


# --- answer 1 (e): a save that ran long turns the cache off for the run -----------------------


def test_a_save_past_the_time_bound_turns_the_cache_off_with_one_line(small, monkeypatch, capsys):
    """REQ-071: answer 1 (e); on main the cache stays on."""
    real = os.replace

    def slow(src, dst):
        small.clock.now += session.CACHE_SAVE_SECONDS + 1
        real(src, dst)

    monkeypatch.setattr(session.os, "replace", slow)
    small.cache.keep(f"{EP}1", '"e1"', body(1))
    assert small.cache.folder() is None and small.cache.entry(f"{EP}1") is None
    small.clock.now += 100
    small.cache.keep(f"{EP}2", '"e2"', body(2))
    small.cache.save()
    err = capsys.readouterr().err
    assert err.count(SLOW) == 1 and str(small.folder) not in err
    assert list(kept(small.folder)) == [f"{EP}1"]  # what was saved stays; nothing after it


def test_a_quick_save_keeps_the_cache_on_and_says_nothing(small, capsys):
    """REQ-071: answer 1 (e): the line only for a slow save."""
    small.cache.keep(f"{EP}1", '"e1"', body(1))
    small.cache.save()
    assert small.cache.folder() == small.folder and capsys.readouterr().err == ""


def test_a_write_that_fails_is_skipped_with_no_line(small, monkeypatch, capsys):
    """REQ-071: answer 2: a full disk or a read-only folder; no line repeated per read."""

    def refused(src, dst):
        raise OSError("no space left")

    monkeypatch.setattr(session.os, "replace", refused)
    for i in range(5):
        small.clock.now += 40
        small.cache.keep(f"{EP}{i}", f'"e{i}"', body(i))
    small.cache.save()
    assert capsys.readouterr().err == ""
    assert small.cache.entry(f"{EP}4") is not None  # the run still reuses what it read


# --- answer 3: AGK_READ_CACHE -----------------------------------------------------------------


def fresh_folder(monkeypatch, value: str | None) -> Path | None:
    if value is None:
        monkeypatch.delenv(session.CACHE_ENV, raising=False)
    else:
        monkeypatch.setenv(session.CACHE_ENV, value)
    return session.ReadCache().folder()


def test_unset_is_the_temp_folders_cache(small, monkeypatch, tmp_path, capsys):
    """REQ-071: answer 3, AGK_READ_CACHE unset."""
    monkeypatch.setattr(session.tempfile, "gettempdir", lambda: str(tmp_path / "temp"))
    (tmp_path / "temp").mkdir()
    assert fresh_folder(monkeypatch, None) == tmp_path / "temp" / session.CACHE_DIR
    assert capsys.readouterr().err == ""


def test_a_folder_is_that_folder(small, monkeypatch, tmp_path, capsys):
    """REQ-071: answer 3, AGK_READ_CACHE a folder."""
    assert fresh_folder(monkeypatch, str(tmp_path / "mine")) == tmp_path / "mine"
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("value", ["off", "OFF", "Off"])
def test_off_in_any_case_is_no_cache_and_no_line(small, monkeypatch, capsys, value):
    """REQ-071: answer 3, AGK_READ_CACHE off."""
    assert fresh_folder(monkeypatch, value) is None
    assert capsys.readouterr().err == ""


def unusable(tmp_path: Path, kind: str) -> Path:
    if kind == "file":
        (tmp_path / "plain").write_text("", encoding="utf-8")
        return tmp_path / "plain"
    if kind == "link":
        (tmp_path / "real").mkdir(mode=0o700)
        (tmp_path / "link").symlink_to(tmp_path / "real")
        return tmp_path / "link"
    if kind == "open":
        (tmp_path / "open").mkdir()
        (tmp_path / "open").chmod(0o777)
        return tmp_path / "open"
    (tmp_path / "under").write_text("", encoding="utf-8")
    return tmp_path / "under" / "cache"  # cannot be made


@pytest.mark.skipif(not hasattr(os, "getuid"), reason="POSIX owner and mode")
@pytest.mark.parametrize("kind", ["file", "link", "open", "cannot-be-made"])
def test_a_folder_that_cannot_be_used_is_off_with_one_line_naming_the_setting(
    small, monkeypatch, tmp_path, capsys, kind
):
    """REQ-071: answer 3: today silently off; now one line, never the path."""
    path = unusable(tmp_path, kind)
    assert fresh_folder(monkeypatch, str(path)) is None
    assert fresh_folder(monkeypatch, str(path)) is None  # a second check in the run: no new line
    err = capsys.readouterr().err
    assert err.count(UNUSABLE) == 1 and str(tmp_path) not in err


# --- answer 3: both transports reach the bound through gh() -----------------------------------


class HeadedGh:
    """`gh api -i` answers: a 200 with an ETag and the body ENDPOINT's number names."""

    def __call__(self, argv):
        endpoint = next(a for a in argv if a.startswith("repos/"))
        number = int(endpoint.rsplit("/", 1)[1])
        text = json.dumps(body(number))
        out = f'HTTP/1.1 200 OK\r\nETag: "e{number}"\r\n\r\n{text}'
        return subprocess.CompletedProcess(argv, 0, out, "")


@pytest.mark.parametrize("transport", ["gh", "direct"])
def test_the_bound_holds_under_each_transport(small, monkeypatch, transport):
    """REQ-071: answer 3, `[flow] github_transport`."""
    monkeypatch.setattr(session, "rate_state", lambda limit=False: None)
    monkeypatch.setattr(session, "LAST_WRITE", None)
    fresh = session.Direct()
    monkeypatch.setattr(session, "DIRECT", fresh)
    if transport == "gh":
        fresh.mode = "gh"
        monkeypatch.setattr(session, "RUN", HeadedGh())
    else:
        server = Server(*[ok(body(i), etag=f'"e{i}"') for i in range(40)])
        monkeypatch.setattr(fresh, "connect", server.connect)
        monkeypatch.setattr(fresh, "read_token", lambda host: PLANTED)
        monkeypatch.setattr(session, "transport_setting", lambda start=None: "direct")
        monkeypatch.setattr(session, "RUN", lambda argv: pytest.fail("no gh call"))
        for name in session.PROXY_VARS:
            monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv("GH_HOST", raising=False)
    for i in range(40):
        small.clock.now += 1
        assert session.gh(f"{EP}{i}") == body(i)
    small.cache.save()
    assert (small.folder / "acme__widgets.json").stat().st_size <= session.CACHE_BYTES
    assert f"{EP}39" in kept(small.folder)


# --- answer 3: `[flow] github_reads` and the comment store ------------------------------------


def comments(number: int, count: int, start: int) -> list[dict]:
    issue = f"https://api.github.com/repos/{REPO}/issues/{number}"
    return [{"id": start + k, "issue_url": issue, "body": "y" * 100} for k in range(count)]


def test_the_comment_store_is_written_within_the_bound_newest_kept(small):
    """REQ-071: answer 1 (a) for the comment store; on main it is written whole."""
    store = session.CommentStore()
    store.repo, store.stamp = REPO, small.clock.now
    store.issues = {n: comments(n, 3, n * 10) for n in range(1, 41)}
    path = store.file(REPO)
    store.save(path)
    assert path.stat().st_size <= session.CACHE_BYTES
    issues = json.loads(path.read_text(encoding="utf-8"))["issues"]
    assert 0 < len(issues) < 40 and "40" in issues
    assert sorted(map(int, issues)) == list(range(41 - len(issues), 41))


def test_the_comment_store_over_twice_the_bound_is_never_parsed(small, monkeypatch, capsys):
    """REQ-071: answer 1 (d) for the comment store's load."""
    small.folder.mkdir(mode=0o700)
    path = small.folder / "acme__widgets.comments.json"
    issues = {str(n): comments(n, 3, n * 10) for n in range(1, 41)}
    path.write_text(json.dumps({"schema": 1, "stamp": 1.0, "issues": issues}), encoding="utf-8")
    root = small.folder.parent / "proj"
    root.mkdir()
    monkeypatch.setattr(session, "changed_comments", lambda repo, stamp: pytest.fail("no delta"))
    monkeypatch.setattr(session.atexit, "register", lambda *a, **k: None)
    store = session.CommentStore()
    store.begin(root, REPO)
    assert store.repo == REPO and store.issues == {}
    assert capsys.readouterr().err.count(DROPPED) == 1


def test_github_reads_full_leaves_no_store_file(small, tmp_path):
    """REQ-071: answer 3, `github_reads = "full"`."""
    (tmp_path / "agk.toml").write_text('[flow]\ngithub_reads = "full"\n', encoding="utf-8")
    store = session.CommentStore()
    store.begin(tmp_path, REPO)
    assert store.repo is None
    assert not small.folder.exists() or not list(small.folder.glob("*.comments.json"))


def test_another_github_reads_value_keeps_its_refusal(tmp_path):
    """REQ-071: answer 3: the refusal names the setting, never the value."""
    (tmp_path / "agk.toml").write_text('[flow]\ngithub_reads = "fast-x"\n', encoding="utf-8")
    with pytest.raises(session.CheckError) as found:
        session.github_reads(tmp_path)
    assert str(found.value) == "rule 1: github_reads of the [flow] table must be delta or full"


# --- answer 3: personal mode makes no forge call, so no cache file ----------------------------


def test_a_personal_mode_run_leaves_the_cache_folder_empty(small, monkeypatch, tmp_path):
    """REQ-071: answer 3, `[personal] forge = "files"`."""
    root = tmp_path / "sidecar"
    (root / "forge" / "pulls").mkdir(parents=True)
    (root / "agk.toml").write_text('[personal]\nforge = "files"\n', encoding="utf-8")
    (root / "forge" / "pulls" / "7.json").write_text('{"title": "example"}', encoding="utf-8")
    monkeypatch.setattr(session, "RUN", lambda argv: pytest.fail("no forge call"))
    monkeypatch.setattr(session.subprocess, "run", lambda *a, **k: pytest.fail("no process"))
    session.ask_lines(root, 7)
    small.cache.save()
    assert not small.folder.exists() or list(small.folder.iterdir()) == []


# --- answer 6: the class stays closed ---------------------------------------------------------

WRITES = {"dump", "dumps", "write_text", "replace", "read_text", "loads", "mkstemp"}


def test_the_cache_classes_write_and_read_their_files_only_through_the_bounded_pair():
    """REQ-071: answer 6: a new write or read in either class fails here."""
    tree = ast.parse((SCRIPTS / "session.py").read_text(encoding="utf-8"))
    classes = {n.name: n for n in tree.body if isinstance(n, ast.ClassDef)}
    for name in ("ReadCache", "CommentStore"):
        called = {
            n.func.attr
            for n in ast.walk(classes[name])
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
        }
        assert not called & WRITES, (name, sorted(called & WRITES))
    functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}

    def calls(name: str) -> set[str]:
        return {
            n.func.attr
            for n in ast.walk(functions[name])
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
        }

    assert {"replace", "mkstemp"} <= calls("cache_write") and "loads" in calls("cache_read")
    for name in ("ReadCache", "CommentStore"):
        used = {n.id for n in ast.walk(classes[name]) if isinstance(n, ast.Name)}
        assert "cache_write" in used and "cache_read" in used, name


def test_eight_writers_leave_every_file_within_the_bound(tmp_path):
    """REQ-071: answer 6 and answer 2 (two runs at once): the eight-writer script, bounded."""
    cache = tmp_path / "cache"
    script = tmp_path / "writer.py"
    script.write_text(WRITER, encoding="utf-8")
    env = {**clean_env(), session.CACHE_ENV: str(cache)}
    procs = [
        subprocess.Popen(  # nosec B603 - fixed argument list, no shell
            [sys.executable, str(script), str(SCRIPTS), str(n)], env=env
        )
        for n in range(8)
    ]
    assert all(p.wait(timeout=120) == 0 for p in procs)
    files = list(cache.iterdir())
    assert [f.name for f in files] == ["acme__widgets.json"]
    assert all(f.stat().st_size <= session.CACHE_BYTES for f in files)
    entries = json.loads(files[0].read_text(encoding="utf-8"))["entries"]
    assert entries and all(e["body"]["w"] == "x" * 500 for e in entries.values())
