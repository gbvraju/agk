"""A cloud builder posts its evidence record on the pull request, and the check reads it there
(brief #2329, ADR-0963).

`evidence.py post --pr N --head SHA` posts the shared record of SHA as one comment whose first line
is `Evidence record: <head> <sha256>` and whose rest is the record's bytes in one fenced `json`
block; `evidence.py check --head SHA --pr N` reads the newest such comment of the pull request's
author (or an `agent_apps` app) for that head, when the shared folder and the note have none.
`gh` is stubbed in process: invented data only, no network.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

import pytest
from test_conductor_guard import HEX, Evidence
from test_evidence import LINE, project, toml, write
from test_evidence_location import MISSING, shared
from test_prepush import LINT_OK, MK_OK, TOML

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))

import evidence  # noqa: E402
import prepush  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SLUG = "example-org/example-app"
AUTHOR = "member-example-1"
LOCAL = 'execution = "local"\n'
FIRST = re.compile(r"\AEvidence record: ([0-9a-f]{40}) ([0-9a-f]{64})\n")


@pytest.fixture
def outside(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("outside")


@pytest.fixture
def ev(tmp_path: Path) -> Evidence:
    return Evidence(tmp_path)


class FakeGh:
    """`gh api` in process: the pull request, its comment pages and the posted bodies."""

    def __init__(self, comments: list[dict] | None = None, author: str = AUTHOR) -> None:
        self.comments = comments or []
        self.author = author
        self.calls: list[list[str]] = []
        self.posted: list[bytes] = []

    def __call__(self, root: Path, args: list[str]) -> tuple[int, str]:
        self.calls.append(list(args))
        if "POST" in args:
            field = next(a for a in args if a.startswith("body=@"))
            self.posted.append(Path(field[len("body=@") :]).read_bytes())
            return 0, json.dumps({"id": 9001})
        endpoint = next(a for a in args if a.startswith("repos/"))
        if endpoint == f"repos/{SLUG}/pulls/7":
            return 0, json.dumps({"user": {"login": self.author}})
        page = int(re.search(r"&page=(\d+)", endpoint).group(1))
        return 0, json.dumps(self.comments[(page - 1) * 100 : page * 100])


def comment(cid: int, body: str, login: str = AUTHOR, app: str | None = None) -> dict:
    via = {"slug": app} if app else None
    return {"id": cid, "body": body, "user": {"login": login}, "performed_via_github_app": via}


def setup_local(repo, monkeypatch, tables: str = "", settings: str = LOCAL) -> str:
    repo.commit({"agk.toml": TOML + settings + tables, "src/a.txt": "a\n"}, "base")
    monkeypatch.chdir(repo.root)
    monkeypatch.setattr(evidence, "repo_slug", lambda root: SLUG)
    return repo.git("rev-parse", "HEAD").strip()


def shared_write(repo, at: str, **fields) -> bytes:
    folder = shared(repo)
    folder.mkdir(parents=True, exist_ok=True)
    return write(folder / f"{at}.json", repo, **fields).read_bytes()


def posted_of(data: bytes, head: str, who: str = "cb0") -> str:
    return evidence.comment_body(data, head, hashlib.sha256(data).hexdigest(), who)


# --- post ----------------------------------------------------------------------------------


def test_post_writes_one_comment_with_the_exact_first_line_and_the_bytes_unchanged(
    repo, monkeypatch, capsys
):
    """REQ-039: brief #2329 answer 1 (one comment: the first line, the block, `Who:`)."""
    head = setup_local(repo, monkeypatch)
    data = shared_write(repo, head)
    fake = FakeGh()
    monkeypatch.setattr(evidence, "gh", fake)
    code = evidence.main(["post", "--pr", "7", "--head", head, "--session", "cb0"])
    assert code == 0, capsys.readouterr()
    assert len(fake.posted) == 1 and len(fake.calls) == 1
    call = fake.calls[0]
    assert call[:3] == ["--method", "POST", f"repos/{SLUG}/issues/7/comments"]
    assert "-F" in call
    text = fake.posted[0].decode("utf-8")
    first = FIRST.match(text)
    assert first and first.group(1) == head
    assert first.group(2) == hashlib.sha256(data).hexdigest()
    assert evidence.block_of(text, first.group(2)) == data
    assert text.rstrip("\n").splitlines()[-1] == "Who: cb0"
    assert "evidence: record posted on the pull request (comment 9001)" in capsys.readouterr().out


@pytest.mark.parametrize(
    "fields, field",
    [({"head": "0" * 40}, "head"), ({"schema": 2}, "schema")],
)
def test_post_refuses_a_wrong_head_or_schema_naming_the_field(
    repo, monkeypatch, capsys, fields, field
):
    """REQ-039: brief #2329 answer 1 (a record whose head is not SHA or schema not 1: exit 2)."""
    head = setup_local(repo, monkeypatch)
    shared_write(repo, head, **fields)
    fake = FakeGh()
    monkeypatch.setattr(evidence, "gh", fake)
    assert evidence.main(["post", "--pr", "7", "--head", head]) == 2
    assert f"(field: {field})" in capsys.readouterr().err
    assert fake.calls == []


def test_post_refuses_an_oversize_record_naming_the_option(repo, monkeypatch, capsys):
    """REQ-039: brief #2329 answer 1 (a record over 60000 bytes names `--record`)."""
    head = setup_local(repo, monkeypatch)
    shared_write(repo, head, versions={"python3": "3.12.0", "pad": "x" * 60001})
    fake = FakeGh()
    monkeypatch.setattr(evidence, "gh", fake)
    assert evidence.main(["post", "--pr", "7", "--head", head]) == 2
    err = capsys.readouterr().err
    assert "(option: --record)" in err and fake.calls == []


def test_post_refuses_a_flagged_field_naming_the_field_never_the_value(repo, monkeypatch, capsys):
    """REQ-039: brief #2329 answer 6 (a record the secret patterns flag is never posted)."""
    head = setup_local(repo, monkeypatch)
    planted = "ghp_" + "a1B2c3D4e5" * 4
    shared_write(repo, head, versions={"python3": "3.12.0", "tool": planted})
    fake = FakeGh()
    monkeypatch.setattr(evidence, "gh", fake)
    assert evidence.main(["post", "--pr", "7", "--head", head]) == 2
    out = capsys.readouterr()
    assert "(field: versions)" in out.err
    assert planted not in out.err + out.out and fake.calls == []


def test_post_without_a_shared_record_exits_3(repo, monkeypatch, capsys):
    """REQ-039: brief #2329 answer 1 (it reads the record of SHA from the shared folder)."""
    head = setup_local(repo, monkeypatch)
    monkeypatch.setattr(evidence, "gh", FakeGh())
    assert evidence.main(["post", "--pr", "7", "--head", head]) == 3
    assert capsys.readouterr().err.strip() == evidence.NO_SHARED


def test_post_outside_local_mode_prints_the_setting_and_posts_nothing(repo, monkeypatch, capsys):
    """REQ-039: brief #2329 answer 4 (`execution` other than local)."""
    head = setup_local(repo, monkeypatch, settings="")
    fake = FakeGh()
    monkeypatch.setattr(evidence, "gh", fake)
    assert evidence.main(["post", "--pr", "7", "--head", head]) == 0
    assert capsys.readouterr().out.strip() == evidence.NOT_LOCAL
    assert "(setting: execution)" in evidence.NOT_LOCAL and fake.calls == []


def test_post_in_personal_mode_posts_nothing(repo, monkeypatch, capsys):
    """REQ-039: brief #2329 answers 4 and 5 (personal mode: nothing reaches a forge)."""
    head = setup_local(repo, monkeypatch, tables='\n[personal]\nforge = "files"\n')
    shared_write(repo, head)
    fake = FakeGh()
    monkeypatch.setattr(evidence, "gh", fake)
    assert evidence.main(["post", "--pr", "7", "--head", head]) == 0
    assert capsys.readouterr().out.strip() == evidence.PERSONAL_POST
    assert "(setting: personal.forge)" in evidence.PERSONAL_POST and fake.calls == []


@pytest.mark.parametrize(
    "args, option",
    [
        (["--pr", "7", "--head", "H", "--force", "x"], "--force"),
        (["--pr", "seven", "--head", "H"], "--pr"),
        (["--head", "H"], "--pr"),
        (["--pr", "7"], "--head"),
    ],
)
def test_post_usage_errors_name_the_option(repo, monkeypatch, capsys, args, option):
    """REQ-039: brief #2329 answer 4 (an unknown or missing option is a usage error naming it)."""
    head = setup_local(repo, monkeypatch)
    fake = FakeGh()
    monkeypatch.setattr(evidence, "gh", fake)
    args = [head if a == "H" else a for a in args]
    assert evidence.main(["post", *args]) == 2
    assert f"(option: {option})" in capsys.readouterr().err and fake.calls == []


def test_a_refused_note_names_the_post_step():
    """REQ-039: brief #2329 answer 1 (`NOTE_NOT_PUSHED` names the next step; the hand copy is the
    last fallback)."""
    line = prepush.NOTE_NOT_PUSHED
    assert "run: evidence.py post --pr <n> --head <sha>" in line
    assert line.index("evidence.py post") < line.index("by hand")


# --- check --pr ----------------------------------------------------------------------------


def checked(repo, outside, monkeypatch, comments, author=AUTHOR):
    """A project whose head has no folder record and no note; the record lives only in COMMENTS
    (each a function of the record's bytes and head)."""
    project(repo, outside)
    head = repo.git("rev-parse", "HEAD").strip()
    data = write(outside / "record.json", repo).read_bytes()
    temp = outside / "tmp"
    temp.mkdir(exist_ok=True)
    for name in ("TMPDIR", "TMP", "TEMP"):
        monkeypatch.setenv(name, str(temp))
    monkeypatch.chdir(repo.root)
    monkeypatch.setattr(evidence, "repo_slug", lambda root: SLUG)
    monkeypatch.setattr(evidence, "fetched_note", lambda root, head: None)
    fake = FakeGh([make(data, head) for make in comments], author)
    monkeypatch.setattr(evidence, "gh", fake)
    return head, data, fake


def good(cid: int, **kw):
    return lambda data, head: comment(cid, posted_of(data, head), **kw)


def test_check_with_pr_reads_the_newest_matching_comment_and_agrees(
    repo, outside, monkeypatch, capsys
):
    """REQ-039: brief #2329 answer 2 (the third source; the read line names the comment)."""
    old = lambda data, head: comment(11, posted_of(data, head).replace("cb0", "older"))  # noqa: E731
    head, data, fake = checked(repo, outside, monkeypatch, [old, good(12)])
    code = evidence.main(["check", "--head", head, "--pr", "7"])
    out = capsys.readouterr().out
    assert code == 0, out
    assert "evidence: record read from the pull request (comment 12)" in out
    found = LINE.search(out)
    assert found and found.group(1) == "agrees"
    assert found.group(3) == hashlib.sha256(data).hexdigest()[:12]
    assert all(call[:2] == ["--method", "GET"] for call in fake.calls)


@pytest.mark.parametrize("case", ["author", "digest", "head", "block"])
def test_check_with_pr_skips_a_comment_it_cannot_trust(repo, outside, monkeypatch, capsys, case):
    """REQ-039: brief #2329 answers 2 and 6 (another author, an edited block, an older head and a
    block that is not one record are skipped; none left is exit 3 naming `--pr`)."""

    def bad(data: bytes, head: str) -> dict:
        body = posted_of(data, head)
        if case == "author":
            return comment(5, body, login="member-example-2")
        if case == "digest":
            return comment(5, body.replace('"passed"', '"passed" '))
        if case == "head":
            return comment(5, body.replace(head, "1" * 40, 1))
        junk = b"[1, 2]\n"
        return comment(5, posted_of(junk, head))

    head, _, _ = checked(repo, outside, monkeypatch, [bad])
    assert evidence.main(["check", "--head", head, "--pr", "7"]) == 3
    err = capsys.readouterr().err.strip()
    assert err == evidence.NO_PR_RECORD and "(option: --pr)" in err


def test_check_with_pr_takes_an_agent_app_comment(repo, outside, monkeypatch, capsys):
    """REQ-039: brief #2329 answer 4 and Q-1 (a comment posted through an `agent_apps` app)."""
    head, _, _ = checked(repo, outside, monkeypatch, [good(21, login="someone-else", app="claude")])
    assert evidence.main(["check", "--head", head, "--pr", "7"]) == 0
    assert "(comment 21)" in capsys.readouterr().out


def test_check_without_pr_is_unchanged_and_reads_no_comment(repo, outside, monkeypatch, capsys):
    """REQ-039: brief #2329 answer 2 (without `--pr`, nothing changes)."""
    head, _, fake = checked(repo, outside, monkeypatch, [good(12)])
    assert evidence.main(["check", "--head", head]) == 3
    assert capsys.readouterr().err.strip() == MISSING and fake.calls == []


@pytest.mark.parametrize("value", ["0", "x", "-1"])
def test_check_pr_takes_only_a_positive_number(repo, outside, monkeypatch, capsys, value):
    """REQ-039: brief #2329 answer 4 (a bad option is a usage error)."""
    head, _, _ = checked(repo, outside, monkeypatch, [])
    assert evidence.main(["check", "--head", head, "--pr", value]) == 2


# --- the conductor's guard ---------------------------------------------------------------


@pytest.mark.parametrize(
    "tail, allowed",
    [
        ("--pr 7", True),
        ("--pr 2332 --body {body}", True),
        ("--pr 0", False),
        ("--pr x", False),
        ("--pr 7 --pr 8", False),
        ("--pr", False),
    ],
)
def test_the_conductor_guard_allows_check_with_one_pr_number(ev, tail, allowed):
    """REQ-039: brief #2329 answer 3 (the conductor runs `check --head <sha> --pr <n> --body`)."""
    body = ev.scratch / "pr-body.md"
    body.write_text("Advances: REQ-001\n", encoding="utf-8")
    command = f"python3 scripts/agk/evidence.py check --head {HEX} " + tail.format(body=body)
    assert (ev.decide(command) is None) is allowed, command


# --- the class stays closed ----------------------------------------------------------------


def pasted(sentence: str) -> bool:
    """A sentence that asks for a record copied by hand, or pasted byte for byte in a `Report:`,
    outside the named last fallback (brief #2329 answer 7, brief #2334 answer 2)."""
    low = sentence.lower()
    if "record" not in low or "last fallback" in low:
        return False
    copied = "copy" in low or "copied" in low or "paste" in low
    return ("by hand" in low and copied) or ("byte for byte" in low and "report:" in low)


def test_no_role_file_start_text_or_the_guide_tells_anyone_to_copy_a_record_by_hand():
    """REQ-039: brief #2329 answer 7, brief #2334 answer 2: the role files, the runtime start texts
    and the guide ask for no record copied or pasted by hand outside the named last fallback."""
    files = (
        sorted((ROOT / ".claude" / "agents").glob("*.md"))
        + sorted((ROOT / "kit" / "templates" / "runtime").glob("*.txt"))
        + [ROOT / "docs" / "guides" / "local-mode.md"]
    )
    hits = []
    for path in files:
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if any(pasted(sentence) for sentence in re.split(r"(?<=\.)\s+", line)):
                hits.append(f"{path.relative_to(ROOT)}:{n}")
    assert hits == []


@pytest.mark.parametrize(
    "sentence, hit",
    [
        ("Post the record byte for byte in one fenced `json` block of the same `Report:`.", True),
        ("Paste the record by hand into the conductor's folder.", True),
        ("The copy of the record by hand is the last fallback.", False),
        ("Name the record comment id in the `Report:`.", False),
    ],
)
def test_the_closed_class_reads_a_paste_in_either_form(sentence, hit):
    """REQ-039: brief #2334 answer 2 (the test of the class, on invented sentences)."""
    assert pasted(sentence) is hit


def builder_local_mode() -> str:
    text = (ROOT / "kit" / "templates" / "runtime" / "builder.txt").read_text(encoding="utf-8")
    found = [p for p in text.split("\n\n") if p.startswith("LOCAL MODE")]
    assert len(found) == 1, len(found)
    return found[0]


def test_the_builder_start_text_names_the_post_step_and_its_comment_id():
    """REQ-039: brief #2334 answers 1 and 5: after `evidence.py push`, a note that did not land is
    posted with `evidence.py post` and its comment id named in the `Report:`; no pasted block."""
    body = builder_local_mode()
    for words in (
        "evidence.py push --branch <branch>",
        "`NOTE_NOT_PUSHED`",
        "push the branch alone first",
        "python3 <kit>/evidence.py post --pr <n> --head <sha>",
        "`record comment <id>`",
        "`Local evidence:` line",
        "When the note landed, the `Report:` names the record id only",
        "last fallback",
    ):
        assert words in body, words
    gone = ("fenced `json` block", "byte for byte", "whether the note push passed or was refused")
    for words in gone:
        assert words not in body, words


def test_the_builder_start_text_names_the_settings_post_reads():
    """REQ-039: brief #2334 answer 3: `post` prints its not-local and personal lines, named by
    setting in one sentence; the lines are the script's own."""
    body = builder_local_mode()
    sentence = next(s for s in re.split(r"(?<=\.)\s+", body) if "personal.forge" in s)
    assert "(setting: execution)" in sentence and '[personal] forge = "files"' in sentence
    assert "posts nothing" in sentence
    assert evidence.NOT_LOCAL.endswith("(setting: execution)")
    assert evidence.PERSONAL_POST.endswith("(setting: personal.forge)")


# --- save (brief #2335, ADR-0966) ----------------------------------------------------------


def saving(repo, outside, monkeypatch, comments=(), note: bool = False, settings: str = LOCAL):
    """A local-mode project whose head has no folder record; the record lives only in COMMENTS
    (each a function of the record's bytes and head) or, with NOTE, in the fetched note:
    (the head, the record's bytes, the gh stub, the body file)."""
    files = {"agk.toml": toml(outside) + settings, "agk.mk": MK_OK, "Makefile": LINT_OK}
    repo.commit({**files, "src/a.txt": "a\n"}, "base")
    repo.branch("feature")
    repo.commit({"src/a.txt": "b\n", "tests/test_new.py": "# new\n"}, "change")
    head = repo.git("rev-parse", "HEAD").strip()
    data = write(outside / "record.json", repo).read_bytes()
    temp = outside / "tmp"
    temp.mkdir(exist_ok=True)
    for name in ("TMPDIR", "TMP", "TEMP"):
        monkeypatch.setenv(name, str(temp))
    monkeypatch.chdir(repo.root)
    monkeypatch.setattr(evidence, "repo_slug", lambda root: SLUG)
    monkeypatch.setattr(evidence, "fetched_note", lambda root, at: data if note else None)
    fake = FakeGh([make(data, head) for make in comments])
    monkeypatch.setattr(evidence, "gh", fake)
    body = outside / "pr-body.md"
    body.write_text("Brief: #70\nSummary: An example change.\n", encoding="utf-8")
    return head, data, fake, body


def save(head: str, body: Path, *extra: str) -> int:
    return evidence.main(["save", "--head", head, "--pr", "7", "--body", str(body), *extra])


def test_save_writes_the_exact_bytes_of_a_checked_comment_and_names_the_channel(
    repo, outside, monkeypatch, capsys
):
    """REQ-057: brief #2335 answer 1 (read as `check --pr`, checked, the same bytes saved, the
    channel and the digest printed, and the digest is the `Evidence check:` line's)."""
    head, data, fake, body = saving(repo, outside, monkeypatch, [good(12)])
    code = save(head, body)
    out = capsys.readouterr().out
    assert code == 0, out
    assert (shared(repo) / f"{head}.json").read_bytes() == data
    sha12 = hashlib.sha256(data).hexdigest()[:12]
    found = LINE.search(out)
    assert found and found.group(1) == "agrees" and found.group(3) == sha12
    assert f"evidence: record saved from the pull request (comment 12), record {sha12}" in out
    assert all(call[:2] == ["--method", "GET"] for call in fake.calls)


def test_save_reads_the_note_first_and_names_it(repo, outside, monkeypatch, capsys):
    """REQ-057: brief #2335 answers 1 and 5 (a note pushed from another machine is read before
    any comment, and no comment is read)."""
    head, data, fake, body = saving(repo, outside, monkeypatch, [good(12)], note=True)
    assert save(head, body) == 0
    sha12 = hashlib.sha256(data).hexdigest()[:12]
    out = capsys.readouterr().out
    assert f"evidence: record saved from the note of the head, record {sha12}" in out
    assert (shared(repo) / f"{head}.json").read_bytes() == data and fake.calls == []


def test_save_never_overwrites_a_folder_record(repo, outside, monkeypatch, capsys):
    """REQ-057: brief #2335 answers 1 and 6 (a file already in the folder is kept; the save
    refuses to overwrite and reads nothing)."""
    head, _, fake, body = saving(repo, outside, monkeypatch, [good(12)])
    folder = shared(repo)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{head}.json").write_bytes(b"kept\n")
    assert save(head, body) == 0
    out = capsys.readouterr().out
    assert evidence.SAVE_HELD in out and "record saved" not in out
    assert (folder / f"{head}.json").read_bytes() == b"kept\n" and fake.calls == []


def test_save_keeps_a_file_that_appears_before_the_write(repo, outside, monkeypatch, capsys):
    """REQ-057: brief #2335 edge 6 (a file that appeared between the look and the write is kept)."""
    head, _, _, body = saving(repo, outside, monkeypatch, [good(12)])
    folder = shared(repo)
    real = evidence.in_worktree

    def racing(*args, **kw):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{head}.json").write_bytes(b"raced\n")
        return real(*args, **kw)

    monkeypatch.setattr(evidence, "in_worktree", racing)
    assert save(head, body) == 0
    assert evidence.SAVE_HELD in capsys.readouterr().out
    assert (folder / f"{head}.json").read_bytes() == b"raced\n"


def test_save_of_a_record_that_differs_saves_nothing(repo, outside, monkeypatch, capsys):
    """REQ-057: brief #2335 answer 1 (a check that differs saves nothing, exit 1)."""

    def failed(data: bytes, head: str) -> dict:
        record = json.loads(data)
        record["result"] = "failed"
        return comment(12, posted_of((json.dumps(record) + "\n").encode(), head))

    head, _, _, body = saving(repo, outside, monkeypatch, [failed])
    assert save(head, body) == 1
    out = capsys.readouterr().out
    assert "Evidence check: differs" in out and "record saved" not in out
    assert not (shared(repo) / f"{head}.json").exists()


def test_save_with_no_record_anywhere_is_the_exit_3_naming_pr(repo, outside, monkeypatch, capsys):
    """REQ-057: brief #2335 answer 1 (no record anywhere is the exit 3 of `check` naming `--pr`)."""
    head, _, _, body = saving(repo, outside, monkeypatch, [])
    assert save(head, body) == 3
    assert capsys.readouterr().err.strip() == evidence.NO_PR_RECORD
    assert not (shared(repo) / f"{head}.json").exists()


def test_save_whose_folder_cannot_be_written_names_record(repo, outside, monkeypatch, capsys):
    """REQ-057: brief #2335 edge 6 (a folder that cannot be written: exit 3 naming `--record`)."""
    head, _, _, body = saving(repo, outside, monkeypatch, [good(12)])
    monkeypatch.setattr(evidence, "shared_record", lambda root, at: outside / "src" / "x.json")
    (outside / "src").write_text("a file, not a folder\n", encoding="utf-8")
    assert save(head, body) == 3
    err = capsys.readouterr().err.strip()
    assert err == evidence.NOT_SAVED and err.endswith("(option: --record)")


@pytest.mark.parametrize("value", ["hosted", "hybrid", "pool"])
def test_save_outside_local_mode_prints_the_setting_and_saves_nothing(
    repo, outside, monkeypatch, capsys, value
):
    """REQ-057: brief #2335 answer 4 (`execution` other than local saves nothing and names it)."""
    settings = f'execution = "{value}"\n'
    head, _, fake, body = saving(repo, outside, monkeypatch, [good(12)], settings=settings)
    assert save(head, body) == 0
    assert capsys.readouterr().out.strip() == evidence.NOT_LOCAL
    assert fake.calls == [] and not (shared(repo) / f"{head}.json").exists()


@pytest.mark.parametrize(
    "settings, setting",
    [('execution = "nowhere"\n', "execution"), (LOCAL + "agent_apps = [1]\n", "agent_apps")],
)
def test_save_refuses_a_malformed_setting_naming_it(
    repo, outside, monkeypatch, capsys, settings, setting
):
    """REQ-057: brief #2335 answer 4 (a malformed `execution` or `agent_apps` is refused naming
    the setting, never the value; exit 2)."""
    head, _, _, body = saving(repo, outside, monkeypatch, [good(12)], settings=settings)
    assert save(head, body) == 2
    err = capsys.readouterr().err
    assert f"(setting: {setting}" in err and "nowhere" not in err
    assert not (shared(repo) / f"{head}.json").exists()


@pytest.mark.parametrize("table", ['\n[personal]\nforge = "files"\n', 'forge = "files"\n'])
def test_save_in_personal_mode_reads_no_comment(repo, outside, monkeypatch, capsys, table):
    """REQ-057: brief #2335 answers 4 and 5 (personal mode: the folder and the note only; one line
    naming `personal.forge` where a comment would have been read)."""
    head, _, fake, body = saving(repo, outside, monkeypatch, [good(12)], settings=LOCAL + table)
    assert save(head, body) == 3
    captured = capsys.readouterr()
    assert evidence.PERSONAL_SAVE in captured.out and "(setting: personal.forge)" in captured.out
    assert fake.calls == [] and not (shared(repo) / f"{head}.json").exists()


def test_save_in_personal_mode_still_saves_from_the_note(repo, outside, monkeypatch, capsys):
    """REQ-057: brief #2335 answer 5 (personal mode: the note is still read)."""
    settings = LOCAL + '\n[personal]\nforge = "files"\n'
    head, data, fake, body = saving(repo, outside, monkeypatch, note=True, settings=settings)
    assert save(head, body) == 0
    assert (shared(repo) / f"{head}.json").read_bytes() == data and fake.calls == []


@pytest.mark.parametrize(
    "args, option",
    [
        (["--pr", "7", "--body", "b.md"], "--head"),
        (["--head", "HEAD", "--body", "b.md"], "--pr"),
        (["--head", "HEAD", "--pr", "7"], "--body"),
        (["--head", "HEAD", "--pr", "0", "--body", "b.md"], "--pr"),
        (["--head", "HEAD", "--pr", "7", "--body", "b.md", "--pr", "8"], "--pr"),
        (["--head", "HEAD", "--pr", "7", "--body", "b.md", "--x", "1"], "--x"),
    ],
)
def test_save_usage_errors_name_the_option(repo, outside, monkeypatch, capsys, args, option):
    """REQ-057: brief #2335 answer 1 (`save --head SHA --pr N --body FILE`)."""
    saving(repo, outside, monkeypatch, [good(12)])
    assert evidence.main(["save", *args]) == 2
    assert f"(option: {option})" in capsys.readouterr().err
