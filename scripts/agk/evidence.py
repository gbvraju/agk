# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""Check a local evidence record against the head and re-run a sample of it (brief #434, ADR-0233).

    python3 scripts/agk/evidence.py check RECORD [--head SHA] [--sample N] [--body FILE] [--json]
    python3 scripts/agk/evidence.py check --head SHA [--sample N] [--body FILE] [--json]
    python3 scripts/agk/evidence.py push --branch BRANCH [--remote REMOTE]
    python3 scripts/agk/evidence.py post --pr N --head SHA [--session ID]
    python3 scripts/agk/evidence.py save --head SHA --pr N --body FILE

RECORD is the file that `prepush.py --record` wrote (schema 1, brief #374, ADR-0208). A record of
another schema, or one whose fields are not those of schema 1, is refused (exit 2, naming the field,
never its value). The check reports, in this order:

- `stale` when the record's `head` is not SHA (by default the current `HEAD`);
- `dirty` when its `tree_clean` is false;
- `failed` when a recorded step did not exit 0 or has the outcome `FAIL`, a run of the tests step
  did not exit 0, or the record's `result` is not `passed`.

Any of these is a difference and nothing is re-run. Otherwise it adds a detached worktree of the
head in a new temporary folder, with `-c core.autocrlf=false -c core.eol=lf` so that it holds the
committed bytes whatever the person's git configuration says, runs `make -f agk.mk agk-governance`
there with the conductor's environment (`PATH`, a scratch `HOME` and `AGK_BASE` set to the record's
`base`; brief #1291, ADR-0550), so that a correct record agrees with the conductor's own run, and
rebuilds from the head what prepush runs: each step it knows (`pr-body`,
`lint`, `governance`, `secret-scan`, `tests`) as prepush builds it, and the test runs from
`test_plan.py --json` in the worktree (and the regression set of a `[testing]` table), matched to
the recorded runs by name. A step or run whose name prepush does not know, or whose recorded argv,
command or folder is not the rebuilt one, is a difference (`not what prepush runs: <name> (field:
<f>)`). Nothing of the record is ever executed. Then it re-runs N rebuilt units (default 1), chosen
from the head sha (a sha256 of the sha and the unit's name orders them), so the same head always
gives the same sample. A body file outside the repository, or a gitleaks that is not installed here,
cannot be repeated: the unit is listed, not sampled. It compares exit codes with the record's; a
different output digest is a note, never a failure, since outputs carry timings. A run's optional
`timing` object (SPEC-0044 rule 3) is accepted in its one form and never re-run or compared.
The full run's command is rebuilt with `[testing] workers` as prepush builds it (SPEC-0044 rule
4, `prepush.full_command`) and each selected run with `prepush.selected_workers` (brief #980,
ADR-0422), so a record made with workers agrees on the same machine. Brief #2005 (ADR-0829): the
recorded and the planned command are compared through `prepush.without_workers`, which reads a
filled `parallel_command` (and the single `project_tests` it replaces) as its template and takes
out a trailing ` -n <n>` of a pytest command; such a run is replayed
with the planned command and noted `workers: <name> recorded <r>, replayed <p>`. Anything else
(another file, option or interpreter, `-n auto`, `-n` not at the end) still differs by `command`,
and a single run matches a planned run in workers and the reverse.
Governance and the re-runs hold the heavy-step lock (`lock.py`, name `heavy`), unless the caller
already holds it. Each command runs in its own process group, and on a timeout, a signal or an
error its whole tree is killed before the lock is released and the worktree is removed, also on a
failure or an interrupt.

One line per finding (`evidence: ...`), then one line for the conductor to quote in the verdict:
`Evidence check: agrees|differs, head <sha12>, record <sha12 of the file>, governance <outcome>,
<tests>, sample <k> of <m> same exit`. `--json` prints one JSON object instead.

Brief #2217 (ADR-0918): `<tests>` says what the record's tests step did: `tests ran`, `tests whole
only` (a quick record whose selection did not run), `docs only` (a skipped step where `impact` reads
the head's change as documentation only, in the worktree) or `tests skipped (<class>)`, the class
the record's `skipped` field names (`nothing to run`, `no tests step`, `no reason recorded`); a held
carried scan (brief #2201) gives the old head's field to a step that ran no test, and `tests not
checked` stands where nothing was re-run. In local mode the guarded merge holds every `tests
skipped` and, unless whole tests are all the project has, `tests whole only`.

Brief #1269 (ADR-0536): RECORD is optional when `--head` is given. Without it the check reads
`<git common dir>/agk-evidence/<40-hex head>.json`, the clone's shared evidence folder that
`prepush.py --record` with no FILE writes, shared by every worktree of the clone. When that file is
missing it exits 3 with `evidence: no record for this head in the shared evidence folder (option:
--record)`, naming the option, never a path. Without RECORD and without `--head` it is a usage
error.

Brief #1447 (ADR-0605): when that folder has no record of the head, the check runs one `git fetch
origin +refs/notes/agk-evidence:refs/notes/agk-evidence-origin` and reads the note of the head from
that ref, which `prepush.py --record` writes in local mode and `push` sends; it prints `evidence:
record read from the note of the head (ref: refs/notes/agk-evidence)` and checks the note exactly as
a record file, its printed digest being that of the note's bytes. No note, no remote or a refused
fetch is the exit 3 above. `push --branch B [--remote R]` (default `origin`) merges the remote's
notes into the clone's with the `ours` strategy (two machines that recorded the same head: this
clone's note is kept) and pushes the branch and that ref; a branch or remote that is not a plain
name (a leading `-` or `+`, a `:`, or one `git check-ref-format --branch` refuses) is a usage
error, and a merge that fails pushes nothing (exit 1). When only the notes ref is refused it prints
one line: run it again (exit 1) when the remote's notes moved since the fetch, else the line naming
that setting and the fallback (the record copied by hand, exit 0); any other failure keeps git's
exit code. A fetch or push never prompts.

Brief #1566 (ADR-0656): `--body FILE` gives governance the pull request body, as prepush gives it
(`AGK_PR_BODY`, read by `check_protected_changes.py` for a `Covered-by:` line). The file is read as
UTF-8 text of at most 65536 characters (GitHub's limit) and its bytes copied into the check's
temporary folder; `AGK_PR_BODY` names that copy, never the given path, and the copy is removed with
the folder. Only governance gets it: the sampled re-runs and the record's `pr-body` unit are as
before. A body that cannot be read is a finding, `evidence: the pull request body cannot be read
(option: --body)`, so the check differs and re-runs nothing. The `Evidence check:` line ends
`, body <sha12 of the file>`, or `, body not given` without the option.

Brief #1650 (ADR-0693): when that body has a `Covered-by:` line, governance also gets the Final
comment of each SPEC-0021 rule 3a record that a check reads for that body, fetched as prepush
fetches them (the same function, one `gh api` GET each, ADR-1041) into a file of the temporary
folder that `AGK_RECORD_COMMENTS` names, removed with the folder; the caller's own variable never
reaches governance. Comments that cannot be read fail governance with prepush's line naming the
option, so the check differs.

Brief #2329 (ADR-0963): a cloud session may push only its branch, so its notes ref is refused every
time. `post --pr N --head SHA [--session ID]`, run after a `push` that printed the refused-note
line, reads the shared record of SHA (exit 3 naming `--record` when there is none), refuses a record
that is not schema 1, whose `head` is not SHA, of more than 60000 bytes (`--record`) or with a field
the secret guard flags (each exit 2, naming the field or option, never a value), and posts one
comment on pull request N: the first line `Evidence record: <40-hex head> <sha256 of the record
bytes>`, the record's bytes unchanged in one fenced `json` block, then `Who: <session>`
(`--session`, else `AGK_SESSION`). Outside `execution = "local"` it prints one line naming that
setting, and in personal mode one naming `personal.forge`, and posts nothing (exit 0). `check --head
SHA --pr N` reads, when the shared folder and the note have no record of the head, the pull
request's comments (GET pages of 100) and takes the newest whose first line is `Evidence record:
<head> <sha>` for exactly this head, whose author is the pull request's author or posted through an
`agent_apps` app, whose block's sha256 is `<sha>` and which holds one schema 1 record; it prints
`evidence: record read from the pull request (comment <id>)` and checks those bytes exactly as a
record file. With none left it exits 3 naming `--pr`. Without `--pr` nothing changes.

Brief #2335 (ADR-0966): `save --head SHA --pr N --body FILE`, which the conductor's light re-prove
runs without gitleaks when the shared folder lacks the old head's record, reads that record as
`check --pr` does (the note, then the comment; in personal mode, `forge = "files"`, the note only,
printing one line naming `personal.forge` where it would read a comment), checks those bytes as
`check` does (governance with the body, a sample) and, only when the check agrees, writes the same
bytes to the shared folder, never over a file already there (`... already holds this head's record;
nothing saved (option: --head)`, exit 0). It prints `evidence: record saved from <the note of the
head|the pull request (comment <id>)>, record <sha12>` (exit 0); a check that differs saves nothing
(exit 1); no record anywhere is the exit 3 above; a folder that cannot be written names `--record`
(exit 3). Outside `execution = "local"` it prints the not-local line and saves nothing (exit 0).

Exit 0 when the record agrees, 1 when it differs, 2 on a usage error or a bad record, 3 on an I/O
error (a record that cannot be read, a worktree that cannot be made, make not installed). It posts
nothing, needs no network but the notes fetch and the record comments above and changes nothing
in the repository but the worktree it removes (and the fetched notes ref, and the one record file
`save` writes to the shared folder).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import signal
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import tempfile
import threading
import tomllib
from pathlib import Path, PurePosixPath, PureWindowsPath

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import kit_root
import lock as heavy_lock
from common import (
    CHECKOUT,
    PERSONAL_TABLE,
    CheckError,
    agent_apps,
    config_source,
    execution,
    long_temp_dir,
    option_pairs,
    proof_areas,
    proof_timeout,
    temp_env,
    utf8_output,
)
from guard import scan_text
from impact import impact, quick_selection
from prepush import (
    LOCK,
    NO_RECORD_COMMENTS,
    NOTE_NOT_PUSHED,
    NOTES_REF,
    ORIGIN,
    RECORD_COMMENTS,
    carried_of,
    carries,
    covers,
    default_shared,
    digest,
    fetch_record_comments,
    quick_selected_sets,
    quick_sets,
    regression_sets,
    safe_command,
    safe_cwd,
    selected_workers,
    shared_record,
    stop_signals,
    take_lock,
    without_workers,
    worker_count,
)
from proof import WINDOWS, kill_tree, popen_options

HERE = Path(__file__).resolve().parent
QUICK_NOTE = (
    "quick record: its tests step ran the whole tests only (prepush --quick); proof's runs and "
    "the regression set were not run"
)
QUICK_SELECTION_NOTE = (  # brief #2200 answer 2, in place of QUICK_NOTE
    "quick record: whole tests and the selection ran; proof's runs were not run"
)
USAGE = (
    "usage: evidence.py check RECORD [--head SHA] [--sample N] [--body FILE] [--json]"
    " | check --head SHA [--pr N] ..."
    " | push --branch BRANCH [--remote REMOTE]"
    " | post --pr N --head SHA [--session ID]"
    " | save --head SHA --pr N --body FILE"
)
NO_SHARED = "evidence: no record for this head in the shared evidence folder (option: --record)"
FETCHED_REF = NOTES_REF + "-origin"  # the remote's notes, kept apart from the clone's own
NOTE_READ = f"evidence: record read from the note of the head (ref: {NOTES_REF})"
PUSH_USAGE = "usage: evidence.py push --branch BRANCH [--remote REMOTE]"
BAD_NAME = "evidence: not a plain branch or remote name (option: --branch, --remote)"
NOTE_MERGE_FAILED = (
    f"evidence: the remote's notes cannot be merged into this clone's (setting: {NOTES_REF});"
    " nothing was pushed"
)
NOTE_RACE = (
    f"evidence: the branch is pushed but another machine pushed notes meanwhile (setting:"
    f" {NOTES_REF}); run the same command again"
)
POST_USAGE = "usage: evidence.py post --pr N --head SHA [--session ID]"
NOT_LOCAL = "evidence: not local mode (setting: execution)"
PERSONAL_POST = "evidence: personal mode posts nothing (setting: personal.forge)"
NO_PR_RECORD = (
    "evidence: no record for this head in the shared evidence folder, the note or the pull request"
    " (option: --pr)"
)
NO_PR_READ = "evidence: the pull request or its comments cannot be read (option: --pr)"
NO_ORIGIN = "evidence: origin is not a GitHub repository (setting: remote.origin.url)"
NOT_POSTED = "evidence: the comment cannot be posted (option: --pr)"
TOO_LARGE = "evidence: the record is too large to post on a pull request (option: --record)"
SAVE_USAGE = "usage: evidence.py save --head SHA --pr N --body FILE"
SAVE_HELD = (
    "evidence: the shared evidence folder already holds this head's record; nothing saved"
    " (option: --head)"
)
NOT_SAVED = "evidence: the record cannot be saved in the shared evidence folder (option: --record)"
PERSONAL_SAVE = "evidence: personal mode reads no pull request comment (setting: personal.forge)"
POST_LIMIT = 60000  # bytes: the comment stays under GitHub's 65536 characters (brief #2329)
RECORD_FIRST = re.compile(r"Evidence record: ([0-9a-f]{40}) ([0-9a-f]{64})")
BLOCK_OPEN = "```json\n"
BLOCK_CLOSE = "\n```"
MAX_PAGES = 50
SCHEMA = 1
DEFAULT_SAMPLE = 1
SHA = re.compile(r"[0-9a-f]{40}")
OUTSIDE = "<outside>/"
OUTCOMES = ("ok", "FAIL", "skipped")
RESULTS = ("passed", "failed")
TIMING_SOURCES = ("durations", "junit", "unknown")
GOVERNANCE = ["make", "-f", "agk.mk", "agk-governance"]
BODY_LIMIT = 65536  # GitHub's limit for a pull request body, in characters (brief #1566)
BODY_COPY = "pr-body.md"  # the copy of the body inside the temporary folder (ADR-0656)
RECORDS_DIR = "records"  # the records' Final comments beside it (brief #1650, ADR-0693)
NO_BODY = "the pull request body cannot be read (option: --body)"


class Usage(Exception):
    """A usage error or a bad record (exit 2)."""


class Unreadable(Exception):
    """An I/O error (exit 3)."""


def parse_args(args: list[str]) -> dict:
    if not args or args[0] != "check":
        raise Usage(USAGE)
    options: dict = {
        "record": None,
        "head": None,
        "sample": DEFAULT_SAMPLE,
        "json": False,
        "body": None,
        "pr": None,
    }
    i = 1
    while i < len(args):
        arg = args[i]
        if arg in ("--head", "--sample", "--body", "--pr") and i + 1 < len(args):
            value = args[i + 1]
            if arg == "--pr":
                if options["pr"] is not None or not value.isdigit() or int(value) < 1:
                    raise Usage(USAGE)
                options["pr"] = int(value)
            elif arg == "--body":
                if options["body"] is not None:
                    raise Usage(USAGE)
                options["body"] = value
            elif arg == "--sample":
                if not value.isdigit() or int(value) < 1:
                    raise Usage(USAGE)
                options["sample"] = int(value)
            else:
                options["head"] = value
            i += 2
        elif arg == "--json":
            options["json"] = True
            i += 1
        elif not arg.startswith("-") and options["record"] is None:
            options["record"] = arg
            i += 1
        else:
            raise Usage(USAGE)
    if options["record"] is None and options["head"] is None:
        raise Usage(USAGE)
    return options


def read_body(path: str) -> bytes | None:
    """The bytes of the body file: UTF-8 text of at most `BODY_LIMIT` characters, else None."""
    try:
        data = Path(path).read_bytes()
        text = data.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    return data if len(text) <= BODY_LIMIT else None


def report_body(sha: str | None) -> str:
    """The end of the `Evidence check:` line: the body's sha12, or that none was given."""
    return "body not given" if sha is None else f"body {sha[:12]}"


def git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8"
    )


def bad(field: str) -> Usage:
    return Usage(f"evidence: the record is not a schema {SCHEMA} record (field: {field})")


def is_exit(value) -> bool:
    return value is None or (isinstance(value, int) and not isinstance(value, bool))


def valid_step(item) -> bool:
    if not isinstance(item, dict):
        return False
    if not isinstance(item.get("name"), str) or not isinstance(item.get("cwd"), str):
        return False
    argv = item.get("argv")
    if not isinstance(argv, list) or not all(isinstance(a, str) for a in argv):
        return False
    if "exit" not in item or not is_exit(item["exit"]):
        return False
    if not isinstance(item.get("output_sha256"), str):
        return False
    if item.get("outcome") not in OUTCOMES:
        return False
    if "quick" in item and item["quick"] is not True:  # brief #1971: only ever `true`
        return False
    if "quick_selection" in item and (item["quick_selection"] is not True or "quick" not in item):
        return False  # brief #2200: only ever `true`, and only in a quick step
    if "skipped" in item and (not isinstance(item["skipped"], str) or item["outcome"] != "skipped"):
        return False  # brief #2217: a class, only on a skipped step
    runs = item.get("runs")
    if runs is None:
        return True
    return isinstance(runs, list) and all(valid_run(r) for r in runs)


def valid_run(item) -> bool:
    return (
        isinstance(item, dict)
        and isinstance(item.get("name"), str)
        and isinstance(item.get("command"), str)
        and isinstance(item.get("cwd"), str)
        and "exit" in item
        and is_exit(item["exit"])
        and ("timing" not in item or valid_timing(item["timing"]))
    )


def is_seconds(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0


def valid_timing(item) -> bool:
    """The one optional field of a run (SPEC-0044 rule 3): accepted in this form, never re-run
    or compared."""
    if not isinstance(item, dict) or item.get("source") not in TIMING_SOURCES:
        return False
    total, files = item.get("total_seconds"), item.get("files")
    if not (total is None or is_seconds(total)) or not isinstance(files, list):
        return False
    return all(
        isinstance(f, dict) and isinstance(f.get("path"), str) and is_seconds(f.get("seconds"))
        for f in files
    )


def load(path: Path) -> tuple[dict, str]:
    """The record and the sha256 of its bytes. Unreadable on an I/O error, Usage on a bad record."""
    try:
        data = path.read_bytes()
    except OSError:
        raise Unreadable("evidence: the record cannot be read (option: RECORD)") from None
    return parse(data)


def parse(data: bytes) -> tuple[dict, str]:
    """A record's bytes, from a file or a note, as `load` reads them (brief #1447 answer 3)."""
    try:
        record = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise bad("schema") from None
    if not isinstance(record, dict):
        raise bad("schema")
    schema = record.get("schema")
    if isinstance(schema, bool) or schema != SCHEMA:
        raise bad("schema")
    for field in ("head", "base"):
        if not isinstance(record.get(field), str) or not SHA.fullmatch(record[field]):
            raise bad(field)
    if not isinstance(record.get("tree_clean"), bool):
        raise bad("tree_clean")
    steps = record.get("steps")
    if not isinstance(steps, list) or not all(valid_step(s) for s in steps):
        raise bad("steps")
    if record.get("result") not in RESULTS:
        raise bad("result")
    return record, hashlib.sha256(data).hexdigest()


def load_shared(
    root: Path, head: str, as_json: bool = False, pr: int | None = None
) -> tuple[dict, str]:
    """The record of HEAD in the clone's shared evidence folder (brief #1269), as `load` reads it;
    Unreadable naming the option when it is missing. With PR, the pull request's comment is the
    third source (brief #2329 answer 2)."""
    path = shared_record(root, head)
    if path is not None and path.is_file():
        return load(path)
    data = fetched_note(root, head)  # brief #1447: the folder first, then the pushed note
    if data is not None:
        print(NOTE_READ, file=sys.stderr if as_json else sys.stdout)
        return parse(data)
    if pr is None:
        raise Unreadable(NO_SHARED)
    return parse(pr_record(root, head, pr, as_json))


def gh(root: Path, args: list[str]) -> tuple[int, str]:
    """`gh api ARGS`: its exit code and standard output; 127 when gh cannot start."""
    if shutil.which("gh") is None:
        return 127, ""
    try:
        proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
            ["gh", "api", *args],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError:
        return 127, ""
    return proc.returncode, proc.stdout


def repo_slug(root: Path) -> str | None:
    """`owner/name` of origin on GitHub, or None."""
    proc = git(root, "remote", "get-url", "origin")
    match = ORIGIN.search(proc.stdout.strip()) if proc.returncode == 0 else None
    return match.group(1) if match else None


def gh_json(root: Path, args: list[str]):
    code, out = gh(root, args)
    try:
        return json.loads(out) if code == 0 else None
    except ValueError:
        return None


def comment_body(data: bytes, head: str, sha: str, who: str) -> str:
    """The `Evidence record:` comment (brief #2329 answer 1): the first line, the record's bytes
    unchanged in one fenced `json` block, then `Who:`."""
    text = data.decode("utf-8")
    end = "" if text.endswith("\n") else "\n"
    return f"Evidence record: {head} {sha}\n\n{BLOCK_OPEN}{text}{end}```\n\nWho: {who}\n"


def block_of(body: str, sha: str) -> bytes | None:
    """The bytes of the comment's one `json` block whose sha256 is SHA, or None."""
    start, stop = body.find(BLOCK_OPEN), body.rfind(BLOCK_CLOSE)
    if start < 0 or stop + 1 < start + len(BLOCK_OPEN):
        return None
    inner = body[start + len(BLOCK_OPEN) : stop + 1]
    for candidate in (inner, inner[:-1]):  # a record that ended without a line end got one
        data = candidate.encode("utf-8")
        if hashlib.sha256(data).hexdigest() == sha:
            return data
    return None


def trusted(item: dict, author: str, apps: set[str]) -> bool:
    """The comment's author is the pull request's, or it was posted through an `agent_apps` app
    (GitHub sets `performed_via_github_app`; brief #2329 Q-1)."""
    user = item.get("user")
    login = user.get("login") if isinstance(user, dict) else None
    if isinstance(login, str) and login.lower() == author:
        return True
    app = item.get("performed_via_github_app")
    slug = app.get("slug") if isinstance(app, dict) else None
    return isinstance(slug, str) and slug.lower() in apps


def pr_record(root: Path, head: str, pr: int, as_json: bool = False) -> bytes:
    """The bytes of the newest trusted `Evidence record:` comment of HEAD on pull request PR whose
    block holds one schema 1 record with the digest of its first line (brief #2329 answer 2)."""
    return pr_comment(root, head, pr, as_json)[0]


def pr_comment(root: Path, head: str, pr: int, as_json: bool = False) -> tuple[bytes, object]:
    """`pr_record`'s bytes and the id of the comment that held them (brief #2335 answer 1)."""
    slug = repo_slug(root)
    if slug is None:
        raise Unreadable(NO_ORIGIN)
    try:
        apps = set(agent_apps(root))
    except CheckError as exc:
        raise Usage(f"evidence: {exc}") from None
    pull = gh_json(root, ["--method", "GET", f"repos/{slug}/pulls/{pr}"])
    user = pull.get("user") if isinstance(pull, dict) else None
    author = user.get("login") if isinstance(user, dict) else None
    if not isinstance(author, str):
        raise Unreadable(NO_PR_READ)
    comments: list = []
    for page in range(1, MAX_PAGES + 1):
        endpoint = f"repos/{slug}/issues/{pr}/comments?per_page=100&page={page}"
        items = gh_json(root, ["--method", "GET", endpoint])
        if not isinstance(items, list):
            raise Unreadable(NO_PR_READ)
        comments.extend(items)
        if len(items) < 100:
            break
    for item in reversed(comments):  # newest first
        body = item.get("body") if isinstance(item, dict) else None
        if not isinstance(body, str):
            continue
        first = RECORD_FIRST.fullmatch(body.split("\n", 1)[0])
        if first is None or first.group(1) != head or not trusted(item, author.lower(), apps):
            continue
        data = block_of(body, first.group(2))
        if data is None:
            continue
        try:
            parse(data)
        except Usage:
            continue
        line = f"evidence: record read from the pull request (comment {item.get('id')})"
        print(line, file=sys.stderr if as_json else sys.stdout)
        return data, item.get("id")
    raise Unreadable(NO_PR_RECORD)


def post_options(args: list[str]) -> dict[str, str]:
    """`--pr N --head SHA [--session ID]`; any other, repeated or missing option is a usage error
    naming it."""
    options: dict[str, str] = {}
    i = 0
    while i < len(args):
        name = args[i]
        if name not in ("--pr", "--head", "--session") or name in options or i + 1 >= len(args):
            raise Usage(f"{POST_USAGE} (option: {name})")
        options[name] = args[i + 1]
        i += 2
    pr = options.get("--pr", "")
    if not pr.isdigit() or int(pr) < 1:
        raise Usage(f"{POST_USAGE} (option: --pr)")
    if "--head" not in options:
        raise Usage(f"{POST_USAGE} (option: --head)")
    return options


def post(root: Path, args: list[str]) -> int:
    """`post --pr N --head SHA [--session ID]` (brief #2329 answers 1, 4 and 6)."""
    options = post_options(args)
    try:
        if isinstance(config_source(root).get(PERSONAL_TABLE), dict):
            print(PERSONAL_POST)
            return 0
        if execution(root) != "local":
            print(NOT_LOCAL)
            return 0
    except (CheckError, OSError, ValueError):
        raise Usage("evidence: the settings cannot be read (setting: execution)") from None
    head = resolve(root, options["--head"], True)
    path = shared_record(root, head)
    if path is None or not path.is_file():
        raise Unreadable(NO_SHARED)
    record, sha = load(path)
    data = path.read_bytes()
    if record["head"] != head:
        raise bad("head")
    if len(data) > POST_LIMIT:
        raise Usage(TOO_LARGE)
    for field in sorted(record):
        if scan_text(json.dumps(record[field])):
            raise Usage(
                f"evidence: the secret guard flags the record; nothing was posted (field: {field})"
            )
    slug = repo_slug(root)
    if slug is None:
        raise Unreadable(NO_ORIGIN)
    who = options.get("--session") or os.environ.get("AGK_SESSION") or "a builder"
    folder = Path(tempfile.mkdtemp(prefix="agk-evidence-post-"))
    try:
        body = folder / "comment.md"
        body.write_bytes(comment_body(data, head, sha, who).encode("utf-8"))
        made = gh_json(
            root,
            [
                "--method",
                "POST",
                f"repos/{slug}/issues/{options['--pr']}/comments",
                "-F",
                f"body=@{body}",
            ],
        )
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    if not isinstance(made, dict) or "id" not in made:
        raise Unreadable(NOT_POSTED)
    print(f"evidence: record posted on the pull request (comment {made['id']})")
    return 0


def save_options(args: list[str]) -> dict[str, str]:
    """`--head SHA --pr N --body FILE`, each once; any other, repeated or missing option is a usage
    error naming it (brief #2335 answer 1)."""
    options: dict[str, str] = {}
    i = 0
    while i < len(args):
        name = args[i]
        if name not in ("--head", "--pr", "--body") or name in options or i + 1 >= len(args):
            raise Usage(f"{SAVE_USAGE} (option: {name})")
        options[name] = args[i + 1]
        i += 2
    for name in ("--head", "--pr", "--body"):
        if name not in options:
            raise Usage(f"{SAVE_USAGE} (option: {name})")
    if not options["--pr"].isdigit() or int(options["--pr"]) < 1:
        raise Usage(f"{SAVE_USAGE} (option: --pr)")
    return options


def personal_files(root: Path) -> bool:
    """`forge = "files"` at the top level or in `[personal]` of agk.toml (SPEC-0041), read as
    `conductor.personal_forge` reads it: no forge is read. An agk.toml that cannot be read is not
    personal mode here; `execution` refuses it next, naming the setting."""
    try:
        data = tomllib.loads((root / "agk.toml").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return False
    table = data.get(PERSONAL_TABLE)
    return data.get("forge") == "files" or (
        isinstance(table, dict) and table.get("forge") == "files"
    )


def save(root: Path, args: list[str]) -> int:
    """`save --head SHA --pr N --body FILE` (brief #2335, ADR-0966): when the shared folder has no
    record of SHA, read it as `check --pr` reads it (the note, then the newest trusted `Evidence
    record:` comment of exactly that head; in personal mode the note only), check those bytes as
    `check` does and, only when the check agrees, write the same bytes to the folder, never over a
    file already there. Exit 0 saved (or a file already there, `SAVE_HELD`, or not local mode),
    1 when the check differs, 2 on a usage error or a malformed setting, 3 with no record."""
    options = save_options(args)
    try:
        files = personal_files(root)
        local = execution(root) == "local"
    except (CheckError, OSError, ValueError):
        raise Usage("evidence: the settings cannot be read (setting: execution)") from None
    if not local:
        print(NOT_LOCAL)
        return 0
    head = resolve(root, options["--head"], True)
    path = shared_record(root, head)
    if path is None:
        raise Unreadable(NOT_SAVED)
    if path.exists():
        print(SAVE_HELD)
        return 0
    data, channel = fetched_note(root, head), "the note of the head"
    if data is not None:
        print(NOTE_READ)
    elif files:
        print(PERSONAL_SAVE)
        raise Unreadable(NO_SHARED)
    else:
        data, cid = pr_comment(root, head, int(options["--pr"]))
        channel = f"the pull request (comment {cid})"
    record, sha = parse(data)
    found = problems(record, head)
    body = read_body(options["--body"])
    body_sha = None if body is None else hashlib.sha256(body).hexdigest()
    if body is None:
        found.append(NO_BODY)
    ran = None if found else in_worktree(root, record, head, DEFAULT_SAMPLE, body)
    if report(head, sha, found, ran, False, body_sha) != 0:
        return 1
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError:
        raise Unreadable(NOT_SAVED) from None
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    try:
        handle = os.open(path, flags, 0o644)  # never over a file that appeared meanwhile (edge 6)
    except FileExistsError:
        print(SAVE_HELD)
        return 0
    except OSError:
        raise Unreadable(NOT_SAVED) from None
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(data)
    except OSError:
        path.unlink(missing_ok=True)  # only the file this save made
        raise Unreadable(NOT_SAVED) from None
    print(f"evidence: record saved from {channel}, record {sha[:12]}")
    return 0


def quiet_git(root: Path, *args: str) -> subprocess.CompletedProcess:
    """git with bytes out and no prompt for credentials: a fetch or push never waits on a person."""
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    return subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *args], cwd=root, capture_output=True, env=env
    )


def fetch_notes(root: Path, remote: str) -> bool:
    """The remote's notes ref into `FETCHED_REF`; False when it has none or cannot be read."""
    return quiet_git(root, "fetch", "-q", remote, f"+{NOTES_REF}:{FETCHED_REF}").returncode == 0


def fetched_note(root: Path, head: str) -> bytes | None:
    """The bytes of HEAD's note on `origin`, after one fetch of its notes ref, or None."""
    if not fetch_notes(root, "origin"):
        return None
    listed = quiet_git(root, "notes", "--ref", FETCHED_REF, "list", head)
    blob = listed.stdout.decode("ascii", errors="replace").split()
    if listed.returncode != 0 or not blob:
        return None
    shown = quiet_git(root, "cat-file", "blob", blob[0])
    return shown.stdout if shown.returncode == 0 else None


def safe_name(root: Path, branch: str, remote: str) -> bool:
    """True when BRANCH is a plain branch name git accepts and REMOTE no option: never a refspec
    (`+`, `:`) or an option (`-`), so `push` pushes only the branch the person named."""
    for value in (branch, remote):
        if not value or value[0] in "-+" or ":" in value:
            return False
    return quiet_git(root, "check-ref-format", "--branch", branch).returncode == 0


def remote_notes(root: Path, remote: str) -> str:
    """The sha the remote's notes ref names now, or "" when it has none."""
    found = quiet_git(root, "ls-remote", "--", remote, NOTES_REF).stdout.split()
    return found[0].decode("ascii", errors="replace") if found else ""


def push(root: Path, args: list[str]) -> int:
    """`push --branch B [--remote R]` (brief #1447 answers 1 and 6): merge the remote's notes into
    the clone's (`ours`: when two machines recorded the same head, this clone's note is kept), then
    push the branch and the notes ref. When the branch landed and only the notes ref was refused,
    print `NOTE_RACE` (exit 1) when the remote's notes moved since the fetch, else
    `NOTE_NOT_PUSHED` (exit 0); a merge that fails pushes nothing (exit 1)."""
    names = [name for name, _ in option_pairs(args, strict=False)]
    if len(args) % 2 or any(a not in ("--branch", "--remote") for a in names):
        raise Usage(PUSH_USAGE)
    options = dict(option_pairs(args, strict=True))
    branch, remote = options.get("--branch", ""), options.get("--remote", "origin")
    if not safe_name(root, branch, remote):
        raise Usage(BAD_NAME)
    has_notes = quiet_git(root, "rev-parse", "-q", "--verify", NOTES_REF).returncode == 0
    seen = ""
    if fetch_notes(root, remote):
        seen = quiet_git(root, "rev-parse", FETCHED_REF).stdout.decode().strip()
        if has_notes:
            merged = quiet_git(
                root, "notes", "--ref", NOTES_REF, "merge", "-q", "-s", "ours", FETCHED_REF
            )
            if merged.returncode != 0:
                print(NOTE_MERGE_FAILED)
                return 1
        else:
            has_notes = quiet_git(root, "update-ref", NOTES_REF, FETCHED_REF).returncode == 0
    refs = [f"refs/heads/{branch}:refs/heads/{branch}"]
    if has_notes:
        refs.append(f"{NOTES_REF}:{NOTES_REF}")
    pushed = quiet_git(root, "push", "-q", "--", remote, *refs)
    sys.stdout.write((pushed.stdout + pushed.stderr).decode("utf-8", errors="replace"))
    if pushed.returncode == 0:
        return 0
    there = quiet_git(root, "ls-remote", "--", remote, f"refs/heads/{branch}").stdout.split()
    here = quiet_git(root, "rev-parse", "-q", "--verify", f"refs/heads/{branch}").stdout.strip()
    if not (has_notes and there and there[0] == here):
        return pushed.returncode
    said = pushed.stderr.decode("utf-8", errors="replace")
    if remote_notes(root, remote) != seen or "non-fast-forward" in said or "fetch first" in said:
        print(NOTE_RACE)
        return 1
    print(NOTE_NOT_PUSHED)
    return 0


def resolve(root: Path, ref: str | None, given: bool) -> str:
    proc = git(root, "rev-parse", "--verify", "-q", f"{ref or 'HEAD'}^{{commit}}")
    if proc.returncode != 0:
        raise Usage("evidence: the head does not resolve (option: --head)" if given else USAGE)
    return proc.stdout.strip()


def problems(record: dict, head: str) -> list[str]:
    """`stale`, `dirty` and `failed`, each as one line, in that order (answer 1). A step fails on a
    non-zero exit or a `FAIL` outcome (prepush records some FAIL steps with no exit, or with the
    exit 0 of a command a refusal followed: verdict on 57c122a, item 2), a test run on any exit but
    0, and the record on any result but `passed`."""
    found = []
    if record["head"] != head:
        found.append(f"stale: the record is of head {record['head'][:12]}, not {head[:12]}")
    if not record["tree_clean"]:
        found.append("dirty: the record's work tree was not clean (field: tree_clean)")
    for item in record["steps"]:
        if item["exit"] is not None and item["exit"] != 0:
            found.append(f"failed: step {item['name']} exited {item['exit']}")
        elif item["outcome"] == "FAIL":
            found.append(f"failed: step {item['name']} FAIL")
        for run in item.get("runs") or []:
            if run["exit"] != 0:
                code = "none" if run["exit"] is None else run["exit"]
                found.append(f"failed: run {item['name']}/{run['name']} exited {code}")
    if record["result"] != "passed":
        found.append(f"failed: the record's result is {record['result']} (field: result)")
    return found


def sample(head: str, names: list[str], count: int) -> list[str]:
    """`count` of `names`, chosen from the head sha alone: the same head, the same steps (answer 2).

    Each name is ranked by the sha256 of `<head>:<name>`; the order of the record does not matter
    and no random generator is involved, so no Python version changes the pick."""

    def rank(name: str) -> str:
        return hashlib.sha256(f"{head}:{name}".encode()).hexdigest()

    return sorted(dict.fromkeys(names), key=rank)[:count]


class Unit:
    """One thing the check may re-run: a command rebuilt from the head, never from the record.

    `argv` runs without a shell, `command` through `sh -c` (a test run, as proof runs it); `exit`
    and `digest` are what the record says it gave."""

    def __init__(
        self,
        name: str,
        cwd: Path,
        exit: int | None,
        digest: str | None,
        argv: list[str] | None = None,
        command: str | None = None,
    ) -> None:
        self.name = name
        self.cwd = cwd
        self.exit = exit
        self.digest = digest
        self.argv = argv
        self.command = command


def tool_name(argv0: str) -> str:
    """The executable's base name, lower-cased, with one trailing `.exe` removed (brief #504).

    A value that holds a backslash is read as a Windows path on any operating system, so that a
    record written on Windows (`C:\\...\\gitleaks.EXE`) names the same tool as `gitleaks`."""
    path = PureWindowsPath(argv0) if "\\" in argv0 else PurePosixPath(argv0)
    name = path.name.lower()
    return name[: -len(".exe")] if name.endswith(".exe") else name


def kit_script(tree: Path, name: str) -> str:
    """A kit script of the head's worktree, or of this kit when the head has none."""
    path = tree / "scripts" / "agk" / name
    return str(path if path.is_file() else HERE / name)


def rebuild(
    tree: Path, record: dict, env: dict, limit: int
) -> tuple[dict[str, Unit], list[str], list[str]]:
    """The units prepush runs on the head, matched to the record's steps and runs by name.

    Returns the repeatable units, the differences (a name prepush does not know, or a recorded argv,
    command or folder that is not the rebuilt one: `not what prepush runs: <name> (field: <f>)`)
    and the notes (a unit that cannot be repeated here). Nothing of the record is ever executed
    (verdict on 57c122a, item 1)."""
    units: dict[str, Unit] = {}
    diffs: list[str] = []
    notes: list[str] = []
    head = record["head"]
    mb = git(tree, "merge-base", record["base"], "HEAD").stdout.strip()

    def differ(name: str, field: str) -> None:
        diffs.append(f"not what prepush runs: {name} (field: {field})")

    for item in record["steps"]:
        name = item["name"]
        recorded = item["argv"]
        if not recorded and item["exit"] is None and item["outcome"] == "skipped":
            continue  # a skipped step ran nothing
        if item["cwd"] != ".":
            differ(name, "cwd")
            continue
        if name == "governance":
            if not known_gate(recorded, tree):
                differ(name, "argv")
            continue  # always re-run on its own
        if name == "pr-body":
            want = ["python3", "scripts/agk/check_pr_body.py", "--draft", "false"]
            if recorded[:-1] != want or len(recorded) != len(want) + 1:
                differ(name, "argv")
            elif OUTSIDE in recorded[-1]:
                notes.append(f"not repeatable: {name} (a path outside the repository)")
            else:
                argv = [sys.executable, kit_script(tree, "check_pr_body.py"), *want[2:]]
                units[name] = Unit(
                    name, tree, item["exit"], item["output_sha256"], [*argv, recorded[-1]]
                )
            continue
        if name == "lint":
            if recorded != ["make", "lint"]:
                differ(name, "argv")
            else:
                units[name] = Unit(
                    name, tree, item["exit"], item["output_sha256"], ["make", "lint"]
                )
            continue
        if name == "secret-scan" and (carried := carried_of(item)) is not None:
            if carried_holds(tree, record, carried):  # brief #2201 answer 3
                notes.append(
                    f"not repeatable: {name} (carried from {carried[0][:12]}, record "
                    f"{carried[1]}: a light merge of the default branch)"
                )
            else:
                differ(name, "carry")
            continue
        if name == "secret-scan":
            tail = [
                "git",
                "--no-banner",
                "--redact",
                "--exit-code",
                "1",
                f"--log-opts={mb}..{head}",
                ".",
            ]
            if not recorded or tool_name(recorded[0]) != "gitleaks" or recorded[1:] != tail:
                differ(name, "argv")
            elif shutil.which("gitleaks") is None:
                notes.append(f"not repeatable: {name} (gitleaks is not installed here)")
            else:
                argv = [str(shutil.which("gitleaks")), *tail]
                units[name] = Unit(name, tree, item["exit"], item["output_sha256"], argv)
            continue
        if name == "tests":
            want = ["python3", "scripts/agk/test_plan.py", "--json", "--base", mb, "--head", "HEAD"]
            if recorded != want:
                differ(name, "argv")
                continue
            argv = [sys.executable, kit_script(tree, "test_plan.py"), *want[2:]]
            units[name] = Unit(name, tree, item["exit"], item["output_sha256"], argv)
            planned = planned_runs(tree, argv, env, mb, limit)
            quick = item.get("quick") is True
            selection = quick and item.get("quick_selection") is True
            if quick:  # brief #1971 fix list item 1: said, never read as a full run
                notes.append(QUICK_SELECTION_NOTE if selection else QUICK_NOTE)
            for run in item.get("runs") or []:
                key = (run.get("set") or "proof", run["name"])
                wrong = (key[0] in ("whole", "selected")) != quick  # only in a quick record
                if wrong or (key[0] == "selected" and not selection):  # selected: with its mark
                    differ(f"tests/{key[0]}/{run['name']}", "set")
                    continue
                label = (
                    f"tests/{run['name']}" if key[0] == "proof" else f"tests/{key[0]}/{run['name']}"
                )
                if key not in planned:
                    differ(label, "name")
                    continue
                command, folder = planned[key]
                wanted = safe_command(command, tree)
                if without_workers(run["command"], tree) != without_workers(wanted, tree):
                    differ(label, "command")
                elif run["cwd"] != safe_cwd(folder, tree):
                    differ(label, "cwd")
                else:
                    r, p = worker_count(run["command"], tree), worker_count(wanted, tree)
                    if r != p:  # brief #2005 answer 2: replayed with the plan's own count
                        notes.append(f"workers: {label} recorded {r}, replayed {p}")
                    units[label] = Unit(
                        label, folder, run["exit"], run.get("output_sha256"), command=command
                    )
            continue
        differ(name, "name")
    return units, diffs, notes


def carried_holds(tree: Path, record: dict, carried: tuple[str, str]) -> bool:
    """Brief #2201 answer 3: a carried scan agrees only when the named old record is in the shared
    folder, agrees, is the one the step names and ends its chain in a gitleaks scan, and the head
    is the light merge of the old head and the record's base (`prepush.carries`)."""
    try:
        shared = default_shared(tree, record["base"])
        return carries(tree, carried[0], record["head"], record["base"], shared) == carried[1]
    except CheckError:
        return False


def tests_field(record: dict, docs_only: bool, old: dict | None = None) -> str:
    """What the tests step of RECORD did (brief #2217 answers 1 and 5, ADR-0918): `tests ran`,
    `tests whole only`, `docs only` (only where `impact` read the change so: DOCS_ONLY true) or
    `tests skipped (<class>)`; OLD, the record a held carried scan names, stands in when the step
    ran no test (a light re-prove, brief #2201)."""
    item: dict = next((s for s in record["steps"] if s["name"] == "tests"), {})
    runs = (item.get("runs") or []) if item.get("outcome") == "ok" else []
    if runs:
        if item.get("quick") is not True:
            return "tests ran"
        chosen = item.get("quick_selection") is True and any(
            r.get("set") == "selected" for r in runs
        )
        return "tests ran" if chosen else "tests whole only"
    if old is not None:
        return tests_field(old, docs_only)
    if docs_only:
        return "docs only"
    if not item:
        return "tests skipped (no tests step)"
    if item["outcome"] == "ok":
        return "tests skipped (nothing to run)"
    return f"tests skipped ({item.get('skipped') or 'no reason recorded'})"


def tests_in(tree: Path, record: dict, mb: str) -> str:
    """`tests_field` of RECORD in the worktree TREE of its head: the change read by `impact`, and
    the old head's record when the scan is carried and holds (`carried_holds`)."""
    try:
        docs = impact(tree, mb, "HEAD").docs_only
    except CheckError:
        docs = False
    old = None
    for item in record["steps"]:
        carried = carried_of(item) if item["name"] == "secret-scan" else None
        if carried and carried_holds(tree, record, carried):
            path = shared_record(tree, carried[0])
            try:
                old = json.loads(path.read_bytes()) if path is not None else None
            except (OSError, ValueError):
                old = None
            old = old if isinstance(old, dict) and isinstance(old.get("steps"), list) else None
    return tests_field(record, docs, old)


def planned_runs(
    tree: Path, argv: list[str], env: dict, mb: str, limit: int
) -> dict[tuple[str, str], tuple[str, Path]]:
    """(set, name) -> (command, folder) of the test runs prepush makes on the head: the plan of
    `test_plan.py`, then the regression set where the head has a `[testing]` table, and the runs
    of `--quick` (the set `whole`, from `prepush.quick_sets`; brief #1971, ADR-0825, and the set
    `selected`, from `prepush.quick_selected_sets`; brief #2200, ADR-0910)."""
    code, out = spawn(argv, tree, env, limit)
    if code != 0:
        return {}
    try:
        shown = json.loads(out)
    except ValueError:
        return {}
    planned = {("proof", r["name"]): (r["command"], tree / r["cwd"]) for r in shown.get("runs", [])}
    if (shown.get("regression") or {}).get("table"):
        try:
            found, areas = impact(tree, mb, "HEAD"), proof_areas(tree)
            sets, _ = regression_sets(tree, found, areas)
        except CheckError:
            return planned
        sets, _ = selected_workers(tree, sets)  # as prepush.gate runs them (brief #980)
        for name, command, cwd, _reason in sets:
            planned[("regression", name)] = (command, tree / cwd)
        whole, _ = selected_workers(tree, quick_sets(tree, found, areas)[0])
        for name, command, cwd, _reason in whole:
            planned[("whole", name)] = (command, tree / cwd)
        try:  # brief #2200: the selection, only where the head sets `quick_selection = "selected"`
            chosen = quick_selection(tree) == "selected"
            more = quick_selected_sets(tree, found, areas)[0] if chosen else []
        except CheckError:
            return planned
        more, _ = selected_workers(tree, more)
        for name, command, cwd, _reason in more:
            planned[("selected", name)] = (command, tree / cwd)
    return planned


def hold_signals() -> tuple[dict, list[int]]:
    """Defer the stop signals: each one that arrives is noted, not handled. Only the main thread
    can set a handler; elsewhere nothing is held. Returns (the handlers to put back, the noted)."""
    noted: list[int] = []
    if threading.current_thread() is not threading.main_thread():
        return {}, noted
    previous = {
        sig: signal.signal(sig, lambda signum, _frame: noted.append(signum))
        for sig in stop_signals()
        if signal.getsignal(sig) is not None  # set outside Python: it could not be put back
    }
    return previous, noted


def release_signals(held: tuple[dict, list[int]]) -> None:
    """Put the handlers back, then deliver the first noted signal to them."""
    previous, noted = held
    for sig, handler in previous.items():
        signal.signal(sig, handler)
    if noted:
        signal.raise_signal(noted[0])


def spawn(cmd: list[str], cwd: Path, env: dict, limit: int | None = None) -> tuple[int | None, str]:
    """Run `cmd` in its own process group; on a timeout, a signal or any other exception the whole
    tree is killed before this returns or re-raises (verdict on 57c122a, item 3). None on a
    timeout, 127 when it cannot start. A stop signal that lands while the child starts, before
    there is a handle to kill, is held and delivered once the handle is held (brief #1543)."""
    held = hold_signals()
    try:
        proc = subprocess.Popen(  # nosec B603 - a command rebuilt from the head, never the record
            cmd,
            cwd=cwd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            **popen_options(WINDOWS),
        )
    except OSError:
        release_signals(held)
        return 127, ""
    except BaseException:
        release_signals(held)
        raise
    try:
        release_signals(held)
        out, _ = proc.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        kill_tree(proc)
        return None, ""
    except BaseException:
        kill_tree(proc)
        raise
    return proc.returncode, (out or "").rstrip("\n")


def rerun(unit: Unit, env: dict, limit: int) -> tuple[int | None, str]:
    if unit.command is not None:
        return spawn(["sh", "-c", unit.command], unit.cwd, env, limit)
    return spawn(unit.argv or [], unit.cwd, env)


def known_gate(argv: list, tree: Path) -> bool:
    """The recorded gate is the one `kit_root.gate` gives this tree: today's make form, or in a
    clean project the resolver from the plugin (ADR-0611, verdict item 2)."""
    try:
        clean = (kit_root.gate(tree) or GOVERNANCE) != GOVERNANCE
    except kit_root.Refused:
        return False
    if not clean:
        return argv == GOVERNANCE
    shape = len(argv) == 3 and argv[0] == "python3" and argv[2] == "governance"
    return shape and str(argv[1]).endswith("/kit_root.py")


def governance(tree: Path, env: dict) -> tuple[int, str]:
    try:
        gate = kit_root.gate(tree) or GOVERNANCE
    except kit_root.Refused as exc:
        raise Unreadable(f"evidence: {exc}") from exc
    if gate[0] == "make" and shutil.which("make") is None:
        raise Unreadable("evidence: make is not installed; governance cannot run (tool: make)")
    code, out = spawn(gate, tree, env)
    return (127 if code is None else code), out


def remove(root: Path, temp: Path, tree: Path) -> None:
    """Remove the worktree and its temporary folder; prune git's note of it (answer 2)."""
    git(root, "worktree", "remove", "--force", str(tree))
    shutil.rmtree(temp, ignore_errors=True)
    git(root, "worktree", "prune")


def run_env(base: str) -> dict:
    """The environment of governance and every re-run: this process's, with `AGK_BASE`, and on
    Windows the long temporary folder in `TEMP`, `TMP` and `TMPDIR` (brief #508, ADR-0257)."""
    return temp_env({**os.environ, "AGK_BASE": base})


# What governance keeps of this process's environment besides PATH (brief #1291, ADR-0550): on
# Windows only, what Python and the shell need to start; never a token, never HOME or git settings.
WINDOWS_KEEP = ("SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT")
# The line ends of the worktree: `common.CHECKOUT`, the committed bytes (brief #1540, ADR-0648).


def governance_env(base: str, home: Path, body: Path | None = None) -> dict:
    """The environment of the governance run, the conductor's (`env -i PATH="$PATH" HOME=<scratch>
    AGK_BASE=<base>`, the local-mode guide): `PATH`, a scratch `HOME` inside the temporary folder
    and `AGK_BASE`; on Windows also `WINDOWS_KEEP`, `USERPROFILE` as that `HOME`, and the long
    temporary folder in `TEMP`, `TMP` and `TMPDIR` (brief #508). The person's own `HOME`, git
    configuration and tokens never reach it (brief #1291, ADR-0550). With BODY, the copy of the
    pull request body in the temporary folder, also `AGK_PR_BODY` (brief #1566, ADR-0656)."""
    env = {"PATH": os.environ.get("PATH", ""), "HOME": str(home), "AGK_BASE": base}
    if body is not None:
        env["AGK_PR_BODY"] = str(body)
    if WINDOWS:
        env.update({k: os.environ[k] for k in WINDOWS_KEEP if k in os.environ})
        env["USERPROFILE"] = str(home)
    return temp_env(env)


def governed(tree: Path, base: str, env: dict) -> tuple[int, str]:
    """Governance of TREE, the worktree of the head, with ENV; when its body has a `Covered-by:`
    line, also the records' Final comments that a check reads for that body and head
    (`prepush.fetch_record_comments`, one GET each), in a file of the body's
    temporary folder that `AGK_RECORD_COMMENTS` names, removed with it; comments that cannot be
    read fail governance with prepush's line, never a silent pass (brief #1650)."""
    body = env.get("AGK_PR_BODY")
    if body and covers(Path(body)):
        folder = Path(body).parent / RECORDS_DIR
        folder.mkdir()
        path = fetch_record_comments(tree, base, folder, Path(body).read_text(encoding="utf-8"))
        if path is None:
            return 1, NO_RECORD_COMMENTS
        if path != folder:
            env = {**env, RECORD_COMMENTS: str(path)}
    return governance(tree, env)


def in_worktree(root: Path, record: dict, head: str, count: int, body: bytes | None = None) -> dict:
    """Governance and the sample, in a detached worktree of `head`, under the heavy-step lock;
    governance reads BODY from a copy in the temporary folder (brief #1566)."""
    try:
        temp = Path(tempfile.mkdtemp(prefix="agk-evidence-", dir=long_temp_dir()))
    except OSError:
        raise Unreadable(
            "evidence: the temporary folder cannot be made (setting: TMPDIR)"
        ) from None
    tree = temp / "head"
    taken = None
    previous = {sig: signal.signal(sig, heavy_lock.on_signal) for sig in stop_signals()}
    try:
        made = git(root, *CHECKOUT, "worktree", "add", "--detach", "-q", str(tree), head)
        if made.returncode != 0:
            raise Unreadable(
                "evidence: the worktree of the head cannot be made (path class: TMPDIR)"
            )
        try:
            taken = take_lock(root)
        except heavy_lock.Usage as exc:
            raise Usage(f"evidence: {exc}") from None
        except OSError:
            raise Unreadable(
                f"evidence: lock {LOCK}: the lock folder cannot be written (setting: lock_dir)"
            ) from None
        home = temp / "home"
        home.mkdir()
        copy = None
        if body is not None:
            copy = temp / BODY_COPY
            copy.write_bytes(body)
        code, out = governed(tree, record["base"], governance_env(record["base"], home, copy))
        env = run_env(record["base"])
        try:
            limit = proof_timeout(tree)
        except CheckError as exc:
            raise Usage(f"evidence: {exc}") from None
        found, diffs, notes = rebuild(tree, record, env, limit)
        picked = sample(head, list(found), count)
        results = []
        for name in picked:
            unit = found[name]
            got, output = rerun(unit, env, limit)
            same_output = digest(output)["output_sha256"] == unit.digest
            results.append(
                {
                    "name": name,
                    "recorded_exit": unit.exit,
                    "exit": got,
                    "same_exit": got == unit.exit,
                    "same_output": same_output,
                }
            )
        mb = git(tree, "merge-base", record["base"], "HEAD").stdout.strip() or record["base"]
        return {
            "governance": {"exit": code, "output": out},
            "tests": tests_in(tree, record, mb),
            "differences": diffs,
            "sample": results,
            "notes": notes,
            "candidates": len(found),
        }
    except heavy_lock.Stopped as exc:
        raise SystemExit(exc.code) from None
    finally:
        if taken is not None:
            heavy_lock.clear_if_same(*taken)
        for sig, handler in previous.items():
            signal.signal(sig, handler)
        remove(root, temp, tree)


def report(
    head: str,
    sha: str,
    found: list[str],
    ran: dict | None,
    as_json: bool,
    body_sha: str | None = None,
) -> int:
    differs = bool(found)
    gov = "not run"
    tests = ran["tests"] if ran is not None else "tests not checked"  # brief #2217 answer 1
    same = 0
    total = 0
    lines = [f"evidence: {p}" for p in found]
    if ran is not None:
        ok = ran["governance"]["exit"] == 0
        gov = "ok" if ok else "FAIL"
        differs = differs or not ok
        lines.append(f"evidence: governance {gov} in a clean worktree of {head[:12]}")
        if not ok and not as_json and ran["governance"]["output"]:
            lines.append(ran["governance"]["output"])
        lines.extend(f"evidence: {d}" for d in ran["differences"])
        differs = differs or bool(ran["differences"])
        lines.extend(f"evidence: {n}" for n in ran["notes"])
        total = len(ran["sample"])
        for item in ran["sample"]:
            code = "none" if item["exit"] is None else item["exit"]
            was = "none" if item["recorded_exit"] is None else item["recorded_exit"]
            verdict = "same" if item["same_exit"] else "DIFFERS"
            note = "" if item["same_output"] else "; output digest differs (a note)"
            lines.append(
                f"evidence: re-ran {item['name']}: exit {code} (recorded {was}) {verdict}{note}"
            )
            same += item["same_exit"]
            differs = differs or not item["same_exit"]
        if total == 0:
            lines.append("evidence: no repeatable step to re-run")
    result = "differs" if differs else "agrees"
    if as_json:
        data = {
            "result": result,
            "head": head,
            "record_sha256": sha,
            "problems": found + (ran["differences"] if ran else []),
            "governance": {"exit": ran["governance"]["exit"]} if ran else None,
            "tests": tests,
            "sample": ran["sample"] if ran else [],
            "notes": ran["notes"] if ran else [],
            "body_sha256": body_sha,
        }
        print(json.dumps(data, indent=2, sort_keys=True))
    else:
        for line in lines:
            print(line)
        print(
            f"Evidence check: {result}, head {head[:12]}, record {sha[:12]}, governance {gov}, "
            f"{tests}, sample {same} of {total} same exit, {report_body(body_sha)}"
        )
    return 1 if differs else 0


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        command = args[0] if args[:1] in (["push"], ["post"], ["save"]) else "check"
        options = parse_args(args) if command == "check" else {}
        top = git(Path.cwd(), "rev-parse", "--show-toplevel")
        if top.returncode != 0:
            raise Usage("evidence: not inside a git work tree (path class: root)")
        root = Path(top.stdout.strip())
        if command == "push":
            return push(root, args[1:])
        if command == "post":
            return post(root, args[1:])
        if command == "save":
            return save(root, args[1:])
        head = resolve(root, options["head"], options["head"] is not None)
        if options["record"] is not None:
            record, sha = load(Path(options["record"]))
        else:
            record, sha = load_shared(root, head, options["json"], options["pr"])
        found = problems(record, head)
        body = body_sha = None
        if options["body"] is not None:
            body = read_body(options["body"])
            if body is None:
                found.append(NO_BODY)
            else:
                body_sha = hashlib.sha256(body).hexdigest()
        ran = None if found else in_worktree(root, record, head, options["sample"], body)
        return report(head, sha, found, ran, options["json"], body_sha)
    except Usage as exc:
        print(exc, file=sys.stderr)
        return 2
    except Unreadable as exc:
        print(exc, file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
