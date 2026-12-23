# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""Shared helpers for the agk checks. Standard library only; no network."""

from __future__ import annotations

import json
import os
import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import tempfile
import tomllib
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # brief #1449: imports reviewers

REQ_ID = re.compile(r"REQ-\d{3}")
REQ_HEADER = re.compile(r"^###\s+(REQ-\d{3})\b")
STATUS_LINE = re.compile(r"^- Status:\s*(.*?)\s*$")
TITLE_TEXT = re.compile(r"^###\s+REQ-\d{3}\s+\u2014\s*(.*?)\s*$")
ACCEPTANCE_LINE = re.compile(r"^- Acceptance:\s*(.*?)\s*$")
AC_MARKER = re.compile(r"(?:^|(?<=; ))AC(\d+)\b")
MARKER_RUN = re.compile(r"(REQ-\d{3}(?:[ ,/]+REQ-\d{3})*)(?: AC(\d+)\b)?")
MARKER_SKIP_PARTS = frozenset({".git", "node_modules", "vendor", "target", "__pycache__", ".venv"})
ALLOWED_STATUS = ("planned", "in-progress", "done", "retired")
AC_COVERAGE = ("warn", "block")
PR_MODES = ("strict", "flow")
BEHAVIOUR_UNCHANGED = "Behaviour: unchanged"
FENCE = re.compile(r"^\s*(```|~~~)")
# The gitleaks version that `.github/workflows/governance.yml` pins with its SHA-256 (ADR-0158); a
# test keeps the two equal. Named when gitleaks is missing (brief #632, ADR-0306).
GITLEAKS_PIN = "8.30.1"
GITLEAKS_INSTALL = (
    f"install gitleaks {GITLEAKS_PIN} (the version the governance workflow pins) from the gitleaks "
    "releases on GitHub and put it on PATH"
)
# What `gh` says when it could not connect, so GitHub gave no answer (session.py, prepush.py).
UNREACHABLE = re.compile(
    r"error connecting|dial tcp|no such host|could not resolve|connection (?:refused|reset)"
    r"|network is unreachable|i/o timeout|tls handshake|timed out|temporary failure in name",
    re.IGNORECASE,
)


# `[kit]`, `kit = { ... }` or `kit.layout = ...`: only then is agk.toml parsed (ADR-0613 decision 2)
KIT_TABLE = re.compile(r"^\s*(\[\s*kit\s*\]|kit\s*[.=])", re.MULTILINE)


def _run_by_hook() -> bool:
    parts = Path(sys.argv[0] if sys.argv and sys.argv[0] else "").parts  # the program run
    return any(parts[i : i + 2] == (".claude", "hooks") for i in range(len(parts) - 1))


def pin_gate(cwd: Path | None = None) -> None:
    """The start check of SPEC-0071 rule 6 (brief #1455, ADR-0613), run on import so that every kit
    script that imports this module stops before any work: in a clean project (the git top level
    of the working directory, found without running git) whose `[kit] plugin_version` is not the
    version of the plugin this file runs from, it prints `kit_root.pin_refusal`'s one line and
    exits 1. Anywhere else it does nothing, and so does a partial copy of the scripts that holds
    no `kit_root.py` (a test's stub project; a plugin carries the whole manifest). A hook (a main
    program under `.claude/hooks/`) is never stopped here: a hook that exits 1 does not block its
    tool call `(verify)`, so a guard must keep guarding; the hooks' own check is build (b)'s."""
    if _run_by_hook():
        return
    try:
        import kit_root  # standalone, so no cycle
    except ImportError:
        return

    try:
        here = (Path.cwd() if cwd is None else cwd).resolve()
    except OSError:
        return
    root = next((d for d in (here, *here.parents) if (d / ".git").exists()), None)
    if root is None:  # outside every repository: the project `repo_root` falls back to (ADR-1035)
        named = os.environ.get("AGK_PROJECT") or ""
        if not named:
            return
        root = Path(named)
    try:
        text = (root / "agk.toml").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return
    if not KIT_TABLE.search(text):  # no `[kit]` table: nothing to parse (an installed project)
        return
    line = kit_root.pin_refusal(root, Path(__file__).resolve().parents[2])
    if line:
        print(line, file=sys.stderr)
        raise SystemExit(1)


pin_gate()


def option_pairs(args: Sequence[str], *, strict: bool) -> list[tuple[str, str]]:
    """A command line's items two by two: (`args[0]`, `args[1]`), (`args[2]`, `args[3]`), ...
    With `strict` an odd count raises `ValueError`, as `zip(..., strict=True)` does; without it
    the last item is dropped (brief #1886, ADR-0780: no stepped slice, which the data guard reads
    as an address)."""
    if strict and len(args) % 2:
        raise ValueError("an odd number of items cannot be read as pairs")
    items = iter(args)
    return list(zip(items, items, strict=False))


def utf8_output() -> None:
    """Reconfigure stdout and stderr to UTF-8 (`errors="replace"`) when they are text streams in
    another encoding (brief #1233, ADR-0524). A Windows console writes in its code page (cp1252),
    so the first non-ASCII character a check printed stopped it with `UnicodeEncodeError`. Every
    installed script that prints calls this first; a stream already UTF-8, or one without
    `reconfigure`, is left as it is."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        encoding = str(getattr(stream, "encoding", "") or "").lower().replace("_", "-")
        if reconfigure is None or encoding in ("utf-8", "utf8"):
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            continue


class CheckError(Exception):
    """A check failed; the message names a setting or path class, never a value."""


EXPERIMENTAL_KEY = "experimental_reviewer"


def block_source(manifest: dict, rel: str) -> str:
    """The kit file whose text is the marked block of `rel` in an adopt install.

    Normally the kit's own file of the same path; `adopt.block_sources` names another file for a
    block the kit repository must not carry itself (`.gitattributes`).
    """
    return ((manifest.get("adopt") or {}).get("block_sources") or {}).get(rel, rel)


def lf(data: bytes) -> bytes:
    """DATA with CRLF line ends turned into LF (brief #263 item 7). Git for Windows checks text
    out with CRLF and the plugin cache on Windows is unpacked with CRLF; the kit's files and its
    release rows are LF, so every comparison and every write of a kit file goes through this. A
    file with a NUL byte is binary and is returned as it is."""
    return data if b"\0" in data else data.replace(b"\r\n", b"\n")


def experimental_enabled(target: Path) -> bool:
    """True only when TARGET's agk.toml sets `experimental_reviewer = true` (a boolean)."""
    try:
        data = tomllib.loads((target / "agk.toml").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return False
    return data.get(EXPERIMENTAL_KEY) is True


def installed_version(root: Path) -> str | None:
    """The kit version a repository records: the `version` of agk.toml or, when agk.toml is absent,
    the `version` of the legacy `[tool.agk]` table of pyproject.toml (kits 0.1.0 and 0.2.0).

    None when a file is missing or unreadable, the key is missing or its value is not a string.
    There is no fallback to another file, to the kit's manifest or to a constant (SPEC-0014)."""
    agk_toml = root / "agk.toml"
    try:
        if agk_toml.exists():
            value = tomllib.loads(agk_toml.read_text(encoding="utf-8")).get("version")
        else:
            table = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
            value = table.get("tool", {}).get("agk", {}).get("version")
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError, AttributeError):
        return None
    return value if isinstance(value, str) else None


# --- the machine's available memory (brief #409 answer 2) ---------------------------------------

MEMINFO = Path("/proc/meminfo")
SYSCTL = ["sysctl", "-n", "hw.pagesize", "vm.page_free_count"]  # (verify) macOS sysctl names


def meminfo_available(text: str) -> int | None:
    """The bytes of the `MemAvailable:` line of `/proc/meminfo` text (in kB), else None."""
    for line in text.splitlines():
        name, _, rest = line.partition(":")
        if name.strip() == "MemAvailable":
            parts = rest.split()
            return int(parts[0]) * 1024 if parts and parts[0].isdigit() else None
    return None


def sysctl_available(text: str) -> int | None:
    """The free bytes from `sysctl -n hw.pagesize vm.page_free_count`: two whole numbers, one a
    line, the page size and the free pages; else None. Free pages leave out the memory macOS can
    reclaim, so the figure errs low, the safe side for a limit."""
    parts = text.split()
    if len(parts) != 2 or not all(p.isdigit() for p in parts):
        return None
    return int(parts[0]) * int(parts[1])


def windows_available() -> int | None:
    """`ullAvailPhys` of `GlobalMemoryStatusEx` through ctypes (Windows only), else None."""
    import ctypes

    class MemoryStatusEx(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    status = MemoryStatusEx()
    status.dwLength = ctypes.sizeof(MemoryStatusEx)
    kernel32 = vars(ctypes)["windll"].kernel32  # windll exists on Windows only
    if not kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return None
    return int(status.ullAvailPhys)


TEMP_VARS = ("TEMP", "TMP", "TMPDIR")


def on_windows() -> bool:
    return os.name == "nt"


def long_path_name(path: str) -> str | None:
    """`GetLongPathNameW` of `path` through ctypes (Windows only); None when the call fails."""
    import ctypes

    kernel32 = vars(ctypes)["windll"].kernel32  # windll exists on Windows only
    size = kernel32.GetLongPathNameW(path, None, 0)
    if not size:
        return None
    buffer = ctypes.create_unicode_buffer(size)
    got = kernel32.GetLongPathNameW(path, buffer, size)
    if not got or got >= size:
        return None
    return buffer.value or None


def long_temp_name() -> str:
    """The temporary folder as text: on Windows its long form (brief #508, ADR-0257), so that an
    8.3 short name such as `EXAMPL~1.USR` never reaches a test command; the value unchanged when
    the expansion fails, and on any other system."""
    temp = tempfile.gettempdir()
    if not on_windows():
        return temp
    try:
        return long_path_name(temp) or temp
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        return temp


def long_form(path: str) -> str:
    """On Windows the long form of PATH (`GetLongPathNameW`, brief #1540 answer 4), so that an 8.3
    short name never reaches a test command; PATH unchanged when the expansion fails, and on any
    other system."""
    if not on_windows():
        return path
    try:
        return long_path_name(path) or path
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        return path


def long_temp_dir() -> Path:
    """`long_temp_name()` as a path, where proof and evidence make their temporary folders."""
    return Path(long_temp_name())


def temp_env(base: Mapping[str, str] | None = None) -> dict[str, str]:
    """A copy of `base` (the process environment by default) with `TEMP`, `TMP` and `TMPDIR` set
    to `long_temp_dir()` on Windows; an unchanged copy elsewhere."""
    env = dict(os.environ if base is None else base)
    if on_windows():
        folder = long_temp_name()
        env.update(dict.fromkeys(TEMP_VARS, folder))
    return env


def available_memory() -> int | None:
    """The machine's available memory in bytes, read with no new dependency: `/proc/meminfo` on
    Linux, `sysctl` on macOS, `GlobalMemoryStatusEx` on Windows. None when it cannot be read, on
    any other platform and on any failure: the caller then says `memory: unknown`."""
    try:
        if sys.platform.startswith("linux"):
            return meminfo_available(MEMINFO.read_text(encoding="utf-8"))
        if sys.platform == "darwin":
            proc = subprocess.run(  # nosec B603 - fixed argument list, no shell
                SYSCTL, capture_output=True, text=True, encoding="utf-8", timeout=10
            )
            return sysctl_available(proc.stdout) if proc.returncode == 0 else None
        if sys.platform == "win32":
            return windows_available()
    except (OSError, ValueError, AttributeError, KeyError, subprocess.SubprocessError):
        return None
    return None


def git(root: Path, *args: str, check: bool = True) -> str:
    proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8"
    )
    if check and proc.returncode != 0:
        raise CheckError(f"git {args[0]} failed")
    return proc.stdout


def root_hint(where: Path) -> str:
    """Brief #1452 (ADR-0610): the personal-mode tail of a refusal line, or "". The sidecar
    reader is kit-only, so an install without it adds nothing."""
    try:
        import personal_state  # noqa: PLC0415 - kit-only, guarded: an install has no sidecar
    except ImportError:
        return ""
    return personal_state.root_hint(Path(where))


PROJECT_VARIABLE = "AGK_PROJECT"


def project_clone() -> Path | None:
    """The project `AGK_PROJECT` names for a script run from outside every repository (brief #2545,
    ADR-1035), or None when it is unset or the working folder is inside a repository, even one git
    cannot read. The folder is a git clone holding `agk.toml` (the test of the plugin hook's
    `agk_clone`), named in full and no link; anything else is refused naming the setting."""
    named = os.environ.get(PROJECT_VARIABLE) or ""
    here = Path.cwd()
    if not named or any((folder / ".git").exists() for folder in (here, *here.parents)):
        return None
    path = Path(named)
    if (
        not path.is_absolute()
        or path.is_symlink()
        or not (path / ".git").exists()
        or not (path / "agk.toml").is_file()
    ):
        raise CheckError(f"not a git clone holding agk.toml (setting: {PROJECT_VARIABLE})")
    return path


def repo_root() -> Path:
    """The git top level of the working folder; outside every repository, where a cloud session
    starts, the clone `AGK_PROJECT` names (brief #2545, ADR-1035)."""
    proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, encoding="utf-8"
    )
    if proc.returncode == 0:
        return Path(proc.stdout.strip())
    if (project := project_clone()) is not None:
        return project
    raise CheckError("not inside a git repository")


def work_root() -> Path:
    """The root of a script that reads the working folder itself (`doctor.py`, `autopilot.py`):
    that folder as it is, or outside every repository the clone `AGK_PROJECT` names."""
    return project_clone() or Path.cwd()


# SPEC-0066 rule 8 (brief #1583, ADR-0663): a steward script outside a git repository prints this
# one line, exit 3, and writes nothing; the role file reads it as the first run.
OUTSIDE_PROJECT = "outside: no project here"

# The line ends of every temporary checkout the kit makes (brief #1540, ADR-0648; moved from
# evidence.py, brief #1291, ADR-0550): the committed bytes, whatever the person's git configuration
# says. Put before the git command (`git *CHECKOUT worktree add ...`); a project's own `eol`
# attributes still win, in the check as in CI.
CHECKOUT = ("-c", "core.autocrlf=false", "-c", "core.eol=lf")


def committed_bytes(root: Path, files: Mapping[str, bytes]) -> dict[str, bytes]:
    """FILES ({path from ROOT with `/`: the bytes on disk}) with each file whose bytes on disk hold
    a CRLF replaced by its index blob, when that blob equals those bytes with every CRLF turned to
    LF: the file is committed as it is and only the checkout changed its line ends
    (`core.autocrlf=true`; brief #1291, ADR-0550). Every other file keeps its bytes on disk: one
    with no CRLF (so an LF checkout reads as before and runs no git), one that is not tracked, one
    whose change goes beyond the line ends, one committed with CRLF, and every file when git cannot
    be read here. Read only: `git ls-files -s` and `git cat-file --batch` in ROOT, nothing written,
    no network."""
    out = dict(files)
    wanted = {name: data for name, data in files.items() if b"\r\n" in data}
    if not wanted:
        return out
    try:
        listed = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
            ["git", "--literal-pathspecs", "ls-files", "-s", "-z", "--", *sorted(wanted)],
            cwd=root,
            capture_output=True,
            check=False,
        )
        if listed.returncode != 0:
            return out
        blobs: dict[str, str] = {}
        for entry in listed.stdout.split(b"\0"):
            head, _, raw = entry.partition(b"\t")
            parts = head.split()
            if len(parts) == 3 and parts[2] == b"0":
                blobs[raw.decode("utf-8", errors="surrogateescape")] = parts[1].decode("ascii")
        names = [name for name in sorted(wanted) if name in blobs]
        if not names:
            return out
        batch = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
            ["git", "cat-file", "--batch"],
            cwd=root,
            input="".join(f"{blobs[name]}\n" for name in names).encode("ascii"),
            capture_output=True,
            check=False,
        )
    except (OSError, ValueError):
        return out
    if batch.returncode != 0:
        return out
    data = batch.stdout
    at = 0
    for name in names:
        end = data.find(b"\n", at)
        fields = data[at:end].split() if end >= 0 else []
        if len(fields) != 3 or fields[1] != b"blob" or not fields[2].isdigit():
            return out
        size = int(fields[2])
        blob = data[end + 1 : end + 1 + size]
        at = end + 1 + size + 1
        if blob == wanted[name].replace(b"\r\n", b"\n"):
            out[name] = blob
    return out


def _verify(root: Path, ref: str) -> str | None:
    proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "rev-parse", "--verify", "-q", f"{ref}^{{commit}}"],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return proc.stdout.strip() if proc.returncode == 0 else None


def resolve_base(root: Path, cli_base: str | None = None) -> str | None:
    """Base commit: --base, AGK_BASE, GITHUB_BASE_REF, then the default branch (agk.toml or main).

    Returns None only outside CI when nothing resolves (the check is then skipped).
    """
    explicit = cli_base or os.environ.get("AGK_BASE")
    if explicit:
        sha = _verify(root, explicit)
        if not sha:
            raise CheckError("the given base ref does not resolve")
        return sha
    ref = os.environ.get("GITHUB_BASE_REF")
    if ref:
        for candidate in (f"origin/{ref}", ref):
            sha = _verify(root, candidate)
            if sha:
                return sha
        raise CheckError("GITHUB_BASE_REF does not resolve")
    branch = load_config(root)["default_branch"]
    for candidate in (f"origin/{branch}", branch):
        sha = _verify(root, candidate)
        if sha:
            return sha
    if os.environ.get("CI"):
        raise CheckError("no base ref resolves in CI")
    return None


def merge_base(root: Path, base: str) -> str:
    out = git(root, "merge-base", base, "HEAD", check=False).strip()
    if not out:
        raise CheckError("no merge base with the base ref (shallow clone?)")
    return out


def changed_files(root: Path, mb: str) -> dict[str, str]:
    """Path -> status letter (A, M, D, ...) from merge base to the working tree."""
    result: dict[str, str] = {}
    tokens = git(root, "diff", "-z", "--name-status", "--no-renames", mb).split("\0")
    i = 0
    while i + 1 < len(tokens):
        result[tokens[i + 1]] = tokens[i][:1]
        i += 2
    untracked = git(root, "ls-files", "-z", "--others", "--exclude-standard")
    for path in filter(None, untracked.split("\0")):
        result[path] = "A"
    return result


def changed_lines(root: Path, mb: str, path: str) -> list[str]:
    """Added/removed lines of one file (with +/- prefix), hunk bodies only."""
    out = git(root, "diff", "-U0", "--no-renames", mb, "--", path)
    lines: list[str] = []
    in_hunk = False
    for line in out.splitlines():
        if line.startswith("@@"):
            in_hunk = True
        elif in_hunk and line[:1] in "+-":
            lines.append(line)
    return lines


def status_flip_only(old: str, new: str) -> bool:
    """Whether a spec text NEW is the approved text OLD, or OLD with its first `- Status:` line
    `- Status: Draft` as `- Status: Approved` and nothing else changed (amendment 124 of SPEC-0039
    rule 5 and SPEC-0032 rule 5, brief 628). Line endings count."""
    if old == new:
        return True
    before, after = old.splitlines(keepends=True), new.splitlines(keepends=True)
    if len(before) != len(after):
        return False
    differ = [i for i, (a, b) in enumerate(zip(before, after, strict=True)) if a != b]
    first = next((i for i, a in enumerate(before) if STATUS_LINE.match(a.rstrip("\r\n"))), None)
    if first is None or differ != [first]:
        return False
    a, b = before[first], after[first]
    a_text, b_text = a.rstrip("\r\n"), b.rstrip("\r\n")
    same_end = a[len(a_text) :] == b[len(b_text) :]
    return same_end and (a_text, b_text) == ("- Status: Draft", "- Status: Approved")


def show(root: Path, rev: str, path: str) -> str | None:
    proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "show", f"{rev}:{path}"], cwd=root, capture_output=True, text=True, encoding="utf-8"
    )
    return proc.stdout if proc.returncode == 0 else None


# an optional ` (conductor fallback)` ending is the same verdict (ADR-0431 decision 3)
FIX_LIST = re.compile(r"Verdict: fix list ([0-9a-f]{4,40})(?: \(conductor fallback\))?")
# brief #2001 (ADR-0827): a verdict with nothing to fix carries its ADR acceptance on the full head
CLEARED_FULL = re.compile(r"Verdict: cleared ([0-9a-f]{40})(?: \(conductor fallback\))?")
FINAL_LINE = re.compile(r"Final: (\S+) (?:(REQ-\d+) )?(\S+) -> (\S+)")
REQUIREMENTS = "docs/requirements.md"


def covered_fix_list(body: str) -> tuple[str, list[tuple[str, str | None, str, str]]] | None:
    """SPEC-0021 rules 1 and 2: (reviewed sha, [(path, requirement id, old, new)]) or None. A
    `Verdict: cleared <full head>` whose every `Final:` line accepts an ADR reads the same (rule 3a,
    brief #2001); a cleared verdict with any other `Final:` line is None."""
    lines = body.splitlines()
    head = (FIX_LIST.fullmatch(lines[0]) or CLEARED_FULL.fullmatch(lines[0])) if lines else None
    if head is None or any(re.match(r"\s*\d+\.", line) for line in lines):
        return None
    edits = []
    for line in lines:
        if line.startswith("Final:"):
            match = FINAL_LINE.fullmatch(line)
            if match is None or (match.group(1) == REQUIREMENTS) != bool(match.group(2)):
                return None
            edits.append((match.group(1), match.group(2), match.group(3), match.group(4)))
    if head.re is CLEARED_FULL and final_accepts(edits) is None:
        return None
    return (head.group(1), edits) if edits else None


FIX_ITEM = re.compile(r"\d+\.\s")


def cleared_items(body: str) -> bool:
    """Whether BODY is a `Verdict: cleared` with a numbered item (a line that starts, after spaces,
    with digits and a dot, as `covered_fix_list` reads one), which no cleared verdict carries
    (SPEC-0021 rule 9, brief #2001; the fix lists on 12129d1 and d5a6e2b)."""
    lines = body.strip().splitlines()
    if not lines or not lines[0].strip().startswith("Verdict: cleared"):
        return False
    return any(re.match(r"\s*\d+\.", line) for line in lines[1:])


# brief #2006 answer 3 (ADR-0830): one line per `not what prepush runs:` difference of evidence.py
DIFFERS = re.compile(r"Differs: (\S(?:.*\S)?) \(field: (\w+)\)")
EVIDENCE_CHECK = re.compile(r"Evidence check: (agrees|differs), head [0-9a-f]{12}(?![0-9A-Za-z])")
DIFFERS_MISSING = (
    "SPEC-0039 rule 4: an `Evidence check: differs` verdict carries one line "
    "'Differs: <name> (field: <field>)' per difference evidence.py printed"
)
DIFFERS_ALONE = (
    "SPEC-0039 rule 4: a 'Differs:' line stands only beside an `Evidence check: differs`"
)
DIFFERS_SHAPE = "SPEC-0039 rule 4: a Differs: line reads 'Differs: <name> (field: <field>)'"


def differs_lines(body: str) -> frozenset[str]:
    """The `Differs:` lines of a verdict BODY, as a set (brief #2006 answer 2c)."""
    return frozenset(ln.strip() for ln in body.splitlines() if ln.strip().startswith("Differs:"))


def differs_problem(body: str) -> str | None:
    """Brief #2006 answer 3, before a post: a `differs` check without its `Differs:` lines, the
    lines beside no `differs` check, or a line of another shape; a message that names the rule."""
    lines = differs_lines(body)
    if any(DIFFERS.fullmatch(ln) is None for ln in lines):
        return DIFFERS_SHAPE
    checks = {m.group(1) for m in EVIDENCE_CHECK.finditer(body)}
    if "differs" in checks and not lines:
        return DIFFERS_MISSING
    return DIFFERS_ALONE if lines and "differs" not in checks else None


RULE_TAG = re.compile(r"\(rule: (none|\S+ \d+[a-z]?)\)\.?")
RULE_TAGS_FROM = "rule_tags_from"


def fix_items(body: str) -> list[str]:
    """The numbered items of a `Verdict: fix list <sha>` comment (brief 647): each line that
    starts `<n>. ` at the left margin, joined with the indented lines right after it; an empty
    list for any other comment. The reviewer's `Checklist:` section, from its line to the first
    blank line, holds numbered answers, never items (brief 2580, ADR-1049)."""
    lines = body.splitlines()
    if not lines or FIX_LIST.fullmatch(lines[0].strip()) is None:
        return []
    items: list[list[str]] = []
    open_item = in_checklist = False
    for line in lines[1:]:
        if line.startswith("Checklist:"):
            in_checklist, open_item = True, False
        elif in_checklist:
            in_checklist = bool(line.strip())  # the first blank line ends the checklist
        elif FIX_ITEM.match(line):
            items.append([line.strip()])
            open_item = True
        elif open_item and line[:1].isspace() and line.strip():
            items[-1].append(line.strip())  # an indented line continues the item
        else:
            open_item = False  # a blank or unindented line ends it
    return [" ".join(item) for item in items]


def item_tag(item: str) -> str | None:
    """`none`, `<file> <n>` or None: the `(rule: ...)` tag that ends a fix-list item (brief 647)."""
    tags = list(RULE_TAG.finditer(item))
    if not tags or item.rstrip()[tags[-1].end() :]:
        return None
    return tags[-1].group(1)


def rule_tags_from(root: Path) -> date | None:
    """The date from which an untagged fix-list item fails `check_final_clearance.py` (brief 647,
    ADR-0310), or None (warn only) when `rule_tags_from` is not set; refusals name the setting."""
    value = config_source(root).get(RULE_TAGS_FROM)
    if value is None:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    try:
        if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            return date.fromisoformat(value)
    except ValueError:
        pass
    raise CheckError(f"{RULE_TAGS_FROM} must be a YYYY-MM-DD date (setting: {RULE_TAGS_FROM})")


ADR_PATH = re.compile(r"docs/adr/\d{4}-[a-z0-9][a-z0-9-]*\.md")
STACK_ADR_PATH = re.compile(r"docs/adr/\d{4}-stack-options\.md")
FINAL_ACCEPT = re.compile(r"ADR-(\d{4}) Accepted \(Final (\d+)\)")
SPEC_RECORD = re.compile(r"SPEC-(\d{4}) Approved \(Approve (\d+)\)")  # brief #1520
MERGED_BY = "Merged-by: merge_cleared.py"  # the squash message line of merge_cleared.py (rule 3a)


def final_accepts(edits: list[tuple[str, str | None, str, str]]) -> list[str] | None:
    """SPEC-0021 rule 3a (brief 557): the ADR paths when every `Final:` line of a covered fix list
    is `docs/adr/<file> Proposed -> Accepted`, else None (today's path of rule 3 applies). A
    stack-options ADR never counts: its Chosen line and its acceptance go in one commit (rule 3)."""
    if not edits or any(
        req is not None
        or old != "Proposed"
        or new != "Accepted"
        or not ADR_PATH.fullmatch(path)
        or STACK_ADR_PATH.fullmatch(path)
        for path, req, old, new in edits
    ):
        return None
    return list(dict.fromkeys(path for path, *_ in edits))


SQUASH_SUBJECT = re.compile(r".* \(#(\d+)\)")


def final_records(root: Path, ref: str) -> dict[str, tuple[int, int]]:
    """ADR number -> (pull request, Final comment id) of each `ADR-nnnn Accepted (Final <id>)` line
    in REF's history, read only from a squash commit that merge_cleared.py made: on REF's
    first-parent line, with one parent, a subject that ends `(#n)` and the line `MERGED_BY`."""
    return merger_records(root, ref, "Accepted (Final ", FINAL_ACCEPT)


def approval_records(root: Path, ref: str) -> dict[str, tuple[int, int]]:
    """Spec number -> (pull request, Approve comment id) of each `SPEC-nnnn Approved (Approve
    <id>)` line in REF's history, by the squash-commit rule of `final_records` (brief #1520)."""
    return merger_records(root, ref, "Approved (Approve ", SPEC_RECORD)


def approved_specs(root: Path, ref: str) -> set[str]:
    """`SPEC-nnnn` of each spec whose file at REF says Approved or that a record names."""
    found = {f"SPEC-{n}" for n in approval_records(root, ref)}
    names = git(root, "ls-tree", "-z", "--name-only", f"{ref}:docs/specs", check=False)
    for name in (n for n in names.split("\0") if n[:4].isdigit()):
        lines = (show(root, ref, f"docs/specs/{name}") or "").splitlines()
        if next((m.group(1) for ln in lines if (m := STATUS_LINE.match(ln))), None) == "Approved":
            found.add(f"SPEC-{name[:4]}")
    return found


def merger_records(root: Path, ref: str, grep: str, line: re.Pattern) -> dict[str, tuple[int, int]]:
    out = git(
        root,
        "log",
        "--first-parent",
        "--format=%x1e%P%x1f%B",
        "--fixed-strings",
        "--grep",
        grep,
        ref,
        check=False,
    )
    found: dict[str, tuple[int, int]] = {}
    for record in out.split("\x1e")[1:]:
        parents, _, message = record.partition("\x1f")
        lines = [ln.strip() for ln in message.strip().splitlines()]
        subject = SQUASH_SUBJECT.fullmatch(lines[0]) if lines else None
        if len(parents.split()) != 1 or subject is None or MERGED_BY not in lines:
            continue
        for ln in lines:
            if m := line.fullmatch(ln):
                found.setdefault(m.group(1), (int(subject.group(1)), int(m.group(2))))
    return found


def accepted_by_final(root: Path, ref: str) -> set[str]:
    """The ADR numbers that `final_records` reads in REF's history."""
    return set(final_records(root, ref))


NOT_FIX_LIST = (
    "SPEC-0021 rule 1: a Final: line is read only under 'Verdict: fix list <sha>', or under "
    "'Verdict: cleared <full head>' when every Final: line accepts an ADR; "
    "write that first line, or leave the Final: line out"
)
FINAL_WITH_ITEMS = (
    "SPEC-0021 rule 1: a Final: line is read only in a fix list with no numbered items; "
    "post the Final: line in its own verdict once the items are met"
)
FINAL_SHAPE = (
    "SPEC-0021 rule 2: a Final: line reads 'Final: <path> <old> -> <new>', "
    "with the old and the new status as one word each"
)
FINAL_REQUIREMENT = (
    "SPEC-0021 rule 2: a Final: line for docs/requirements.md reads "
    "'Final: docs/requirements.md REQ-nnn <old> -> <new>', and no other path names a requirement"
)


def verdict_problem(body: str) -> str | None:
    """Why the router cannot read the `Final:` lines of a `Verdict:` comment, or None (brief 238).

    The reading `covered_fix_list` applies, as a message that names the rule and shows the shape
    and never the body: a `Final:` line under a verdict that is not `fix list`, a `Final:` line that
    does not match `Final: <path> [REQ-n] <old> -> <new>`, a line for `docs/requirements.md`
    without its requirement id or the reverse, and a `Final:` line in a fix list that also has
    numbered items (`covered_fix_list` reads no such list; the verdict on 90e5749). A comment
    that is no verdict and a verdict with no `Final:` line have no problem."""
    lines = body.splitlines()
    if not lines or not lines[0].startswith("Verdict:"):
        return None
    finals = [line for line in lines if line.startswith("Final:")]
    if not finals:
        return None
    if FIX_LIST.fullmatch(lines[0]) is None:
        if CLEARED_FULL.fullmatch(lines[0]) is None or covered_fix_list(body) is None:
            return NOT_FIX_LIST  # brief #2001: only an ADR acceptance on the full head is cleared
        return None
    if any(re.match(r"\s*\d+\.", line) for line in lines):  # `covered_fix_list` reads no such list
        return FINAL_WITH_ITEMS
    for line in finals:
        match = FINAL_LINE.fullmatch(line)
        if match is None:
            return FINAL_SHAPE
        if (match.group(1) == REQUIREMENTS) != bool(match.group(2)):
            return FINAL_REQUIREMENT
    return None


def status_edit(text: str, old: str, new: str, req: str | None = None) -> str | None:
    """`text` with the one `- Status: old` line (of the section `### req`, if given) set to new."""
    lines = text.splitlines(keepends=True)
    if req is not None:
        start = next((i for i, ln in enumerate(lines) if ln.startswith(f"### {req} ")), None)
        if start is None:
            return None
        end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("### ")), None)
        span = range(start, len(lines) if end is None else end)
    else:
        span = range(len(lines))
    hits = [i for i in span if lines[i].rstrip("\n") == f"- Status: {old}"]
    if len(hits) != 1:
        return None
    lines[hits[0]] = f"- Status: {new}" + lines[hits[0]][len(lines[hits[0]].rstrip("\n")) :]
    return "".join(lines)


def final_commit_problems(
    root: Path, first: str, second: str, edits: list[tuple[str, str | None, str, str]]
) -> tuple[bool, list[str]]:
    """SPEC-0021 rule 3: (the files changed are exactly the named ones, the paths whose text is
    not exactly the named status edits applied to `first`)."""
    tokens = git(root, "diff", "-z", "--name-status", "--no-renames", first, second).split("\0")
    changed = {tokens[i + 1]: tokens[i][:1] for i in range(0, len(tokens) - 1, 2)}
    paths = {path for path, *_ in edits}
    files_ok = set(changed) == paths and set(changed.values()) <= {"M"}
    bad = []
    for path in sorted(paths):
        text = show(root, first, path)
        for edit_path, req, old, new in edits:
            if edit_path == path and text is not None:
                text = status_edit(text, old, new, req)
        if text is None or text != show(root, second, path):
            bad.append(path)
    return files_ok, bad


def read_list(text: str) -> list[str]:
    """Non-blank, non-comment lines."""
    return [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")]


def matches(path: str, entry: str) -> bool:
    return path.startswith(entry) if entry.endswith("/") else path == entry


def parse_requirements(text: str) -> list[dict]:
    """Each: {id, status (str|None), status_count, line, title, acceptance (both str|None)}."""
    reqs: list[dict] = []
    for n, line in enumerate(text.splitlines(), 1):
        header = REQ_HEADER.match(line)
        if header:
            title = TITLE_TEXT.match(line)
            reqs.append(
                {
                    "id": header.group(1),
                    "status": None,
                    "status_count": 0,
                    "line": n,
                    "title": title.group(1) if title else None,
                    "acceptance": None,
                }
            )
            continue
        if not reqs:
            continue
        status = STATUS_LINE.match(line)
        if status:
            reqs[-1]["status"] = status.group(1)
            reqs[-1]["status_count"] += 1
            continue
        accept = ACCEPTANCE_LINE.match(line)
        if accept and reqs[-1]["acceptance"] is None:
            reqs[-1]["acceptance"] = accept.group(1)
    return reqs


def parse_acceptance(text: str) -> list[tuple[str, str]]:
    """The criteria of an `- Acceptance:` line as (`ACn`, text).

    Split at each `AC<digits>` that starts the text or follows `; `; a text runs to the next
    marker, with trailing `;` and spaces removed.
    """
    marks = list(AC_MARKER.finditer(text))
    found = []
    for i, mark in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        found.append((f"AC{mark.group(1)}", text[mark.end() : end].strip().rstrip("; ").strip()))
    return found


QUESTION = re.compile(r"Q-[A-Z0-9]+-[0-9]+")
DECISIONS_LOG = "docs/runs/decisions-log.md"
NUM_FILE = re.compile(r"^(\d{4})-[a-z0-9][a-z0-9-]*\.md$")


def read_text(root: Path, rel: str) -> str | None:
    """The text of a file under ROOT, or None when it is absent or unreadable."""
    path = root / rel
    try:
        return path.read_text(encoding="utf-8") if path.is_file() else None
    except (OSError, UnicodeDecodeError):
        return None


def whole_id(question: str) -> re.Pattern[str]:
    return re.compile(r"(?<![A-Za-z0-9-])" + re.escape(question) + r"(?![A-Za-z0-9-])")


def ruled_in(lines: list[str] | None, question: str) -> bool | str:
    """True when a decisions-log row has `<id> ruled`; "unknown" when there is no log."""
    if lines is None:
        return "unknown"
    return any(re.search(whole_id(question).pattern + r" ruled", ln) for ln in lines)


def open_section_ids(text: str, heading: str = "Open") -> set[str]:
    """The `Q-` ids named under `## <heading>` of a Markdown text."""
    found: set[str] = set()
    inside = False
    for line in text.splitlines():
        if line.startswith("## "):
            inside = line.strip() == f"## {heading}"
        elif inside:
            found.update(QUESTION.findall(line))
    return found


DECISIONS_DIR = "docs/runs/decisions"
DECISION_FILE = re.compile(r"\d{4}-\d{2}-\d{2}-[a-z0-9][a-z0-9-]*\.md")
# A proposed amendment of an Approved spec, one file per number (check_numbers.py, intake.py C2).
AMENDMENT = re.compile(r"docs/runs/proposed-spec-amendments-(\d+)\.md")
TABLE_ROW = re.compile(r"\|.*\|")


def decision_files(root: Path) -> list[Path]:
    """The `.md` files of the decisions folder, sorted by name (SPEC-0009 rule 13, brief 557)."""
    folder = root / DECISIONS_DIR
    return sorted(folder.glob("*.md")) if folder.is_dir() else []


def log_lines(root: Path) -> list[str] | None:
    """The decisions log: the old file, then one file per row of the folder in sorted order;
    None when neither exists."""
    texts = [read_text(root, DECISIONS_LOG)]
    texts += [read_text(root, f"{DECISIONS_DIR}/{p.name}") for p in decision_files(root)]
    found = [t for t in texts if t is not None]
    if texts[0] is None and not decision_files(root):
        return None
    return [ln for text in found for ln in text.splitlines()]


LOG_FROZEN = (
    "SPEC-0009 rule 13: docs/runs/decisions-log.md is frozen at its length; "
    "a new row goes to docs/runs/decisions/<YYYY-MM-DD>-<id>.md, one file each"
)


def frozen_log_problems(changed: dict[str, str]) -> list[str]:
    """The old log only reads: a change or a deletion fails; creating it (init, adopt) does not."""
    return [LOG_FROZEN] if changed.get(DECISIONS_LOG) in ("M", "D") else []


def decision_file_problems(root: Path) -> list[str]:
    """Each file of the folder must be `<YYYY-MM-DD>-<id>.md` and hold exactly one table row."""
    problems = []
    for p in decision_files(root):
        rel = f"{DECISIONS_DIR}/{p.name}"
        if not DECISION_FILE.fullmatch(p.name):
            problems.append(f"{rel}: a decision file is named <YYYY-MM-DD>-<id>.md")
            continue
        rows = [ln for ln in (read_text(root, rel) or "").splitlines() if TABLE_ROW.match(ln)]
        if len(rows) != 1:
            problems.append(f"{rel}: a decision file holds exactly one table row")
    return problems


def question_index(root: Path) -> dict[str, set[str]]:
    """Each `Q-` id found in a `.md` file under docs/, with the files that name it."""
    index: dict[str, set[str]] = {}
    base = root / "docs"
    for path in sorted(base.rglob("*.md")) if base.is_dir() else []:
        rel = path.relative_to(root).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for question in QUESTION.findall(text):
            index.setdefault(question, set()).add(rel)
    return index


def find_questions(root: Path) -> list[dict] | None:
    """Question ids and their state (SPEC-0009 rule 13): id, files, ruled, named_in_log.

    None when the decisions log is absent. `facts.py` adds `open_in` to these records;
    `check_specs.py` reads `ruled` and `files`: both parse questions here.
    """
    lines = log_lines(root)
    if lines is None:
        return None
    return [
        {
            "id": question,
            "files": sorted(files),
            "ruled": ruled_in(lines, question),
            "named_in_log": any(whole_id(question).search(ln) for ln in lines),
        }
        for question, files in sorted(question_index(root).items())
    ]


PROJECT_FIRST_REQ = (
    101  # REQ-001..REQ-099 are the kit's own (SPEC-0001 rule 11); REQ-100 is left free
)


def next_req_number(root: Path, highest: int) -> int:
    """The next requirement number: highest + 1, and in a project never below REQ-101.

    A project is a repository whose agk.toml `mode` is `init` or `adopt`; the kit's own repository
    has no `mode` and keeps the highest + 1 (SPEC-0012 rule 2, amendment 29).
    """
    number = highest + 1
    if load_config(root)["mode"] in ("init", "adopt"):
        number = max(number, PROJECT_FIRST_REQ)
    return number


def next_free_ids(root: Path, ref: str) -> dict[str, str]:
    """The next free requirement, spec and ADR numbers in the tree of REF, never the work tree."""
    text = show(root, ref, "docs/requirements.md")
    if text is None:
        if (
            ref.startswith("origin/")
            and not git(root, "rev-parse", "--verify", "--quiet", ref, check=False).strip()
        ):
            raise CheckError(f"{ref} cannot be read; steps 6 and 7 need the repository's remote")
        raise CheckError("the base has no requirements file (path class docs/)")
    reqs = [int(r["id"][4:]) for r in parse_requirements(text)]
    out = {"req": f"REQ-{next_req_number(root, max(reqs, default=0)):03d}"}
    for kind, key in (("specs", "spec"), ("adr", "adr")):
        names = git(root, "ls-tree", "--name-only", ref, f"docs/{kind}/").splitlines()
        nums = [int(m.group(1)) for n in names if (m := NUM_FILE.match(Path(n).name))]
        out[key] = f"{max(nums, default=0) + 1:04d}"
    return out


DEFAULT_CONFIG = {
    "default_branch": "main",
    "test_dirs": ["tests"],
    "lint_paths": ["scripts/agk", ".claude/hooks"],
    "project_tests": "",
    "unused_code": "",
    "coverage": "",
    "mutation": "",
    "test_patterns": ["test_*.py"],
    "mode": "",
    "inbox_hours": 48,
    "ac_coverage": "warn",
    "proof_timeout": 900,
    "pr_mode": "strict",
    "required_checks": ["proof", "governance"],
    "agent_apps": ["claude"],
    "review_mode": "team",
    "minutes_warn": 80,
}


def utc_day() -> str:
    """Today's UTC date as `YYYY-MM-DD`: the clock a check's caller passes on as `today` (brief
    #1815, ADR-0757), so the check itself never reads it."""
    return datetime.now(UTC).date().isoformat()


def settings_file(root: Path) -> dict:
    """The settings file as written: agk.toml first, then [tool.agk] in pyproject.toml."""
    agk_toml = root / "agk.toml"
    pyproject = root / "pyproject.toml"
    if agk_toml.is_file():
        return tomllib.loads(agk_toml.read_text(encoding="utf-8"))
    if pyproject.is_file():
        return tomllib.loads(pyproject.read_text(encoding="utf-8")).get("tool", {}).get("agk", {})
    return {}


# Brief #2452 (amendment 320, ADR-1012): `[testing] map_dir`, one small map file per brief.
MAP_DIR = "testing.map_dir"
MAP_DIR_BAD = f"map_dir must be a folder path inside the repository (setting: {MAP_DIR})"
MAP_DIR_PERSONAL = f"personal mode writes no map file (setting: {MAP_DIR}, personal.forge)"
MAP_FILE_UNREAD = "a map file of the folder cannot be read: {} (setting: " + MAP_DIR + ")"
MAP_FILE_SHAPE = (
    "a map file holds only [[map]] tables of code and tests: {} (setting: " + MAP_DIR + ")"
)


class MapDirError(ValueError):
    """A refusal of `[testing] map_dir` or of one of its files, naming the setting."""


def map_dir_of(data: dict) -> str | None:
    """The `[testing] map_dir` folder of the settings DATA, None when it is not set."""
    testing = data.get("testing")
    if not isinstance(testing, dict) or "map_dir" not in testing:
        return None
    value = testing["map_dir"]
    if not isinstance(value, str) or not value.strip() or value.startswith("/"):
        raise MapDirError(MAP_DIR_BAD)
    parts = value.rstrip("/").split("/")
    if any(c in value for c in "\\:*?[") or any(p in ("", ".", "..") for p in parts):
        raise MapDirError(MAP_DIR_BAD)
    personal = data.get("personal")
    if isinstance(personal, dict) and personal.get("forge") == "files":  # session rule 37
        raise MapDirError(MAP_DIR_PERSONAL)
    return "/".join(parts)


def map_file_entries(root: Path, data: dict) -> list:
    """The `[[map]]` entries of each `*.toml` file directly in the `map_dir` folder, in file-name
    order (sorted here, never the file system's); none when the key or the folder is absent."""
    folder = map_dir_of(data)
    where = root / folder if folder else None
    if where is None or not where.is_dir():
        return []
    out: list = []
    for path in sorted((p for p in where.glob("*.toml") if p.is_file()), key=lambda p: p.name):
        try:
            found = tomllib.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeDecodeError, ValueError):
            raise MapDirError(MAP_FILE_UNREAD.format(path.name)) from None
        entries = found.get("map", [])
        if set(found) - {"map"} or not isinstance(entries, list):
            raise MapDirError(MAP_FILE_SHAPE.format(path.name))
        if not all(isinstance(e, dict) and not set(e) - {"code", "tests"} for e in entries):
            raise MapDirError(MAP_FILE_SHAPE.format(path.name))
        out.extend(entries)
    return out


def config_source(root: Path) -> dict:
    """The settings as written (`settings_file`), with the entries of the `[testing] map_dir`
    files after the inline `[testing] map` (brief #2452), so every reader sees one map."""
    data = settings_file(root)
    extra = map_file_entries(root, data)
    if not extra:
        return data
    testing = data["testing"]
    inline = testing.get("map", [])
    joined = [*inline, *extra] if isinstance(inline, list) else inline
    return {**data, "testing": {**testing, "map": joined}}


# Personal mode (SPEC-0041 rule 1): a sidecar is a root whose agk.toml has a `[personal]` table.
PERSONAL_TABLE = "personal"
TEST_MAP_FILE = "test-map.toml"
TEST_MAP_KEY = re.compile(r"(REQ-\d{3}) (AC\d+)")
FORGE_SETTING = "forge"
FORGE_FILES = "files"
PERSONAL_KEYS = (
    "forge",
    "level",
    "ai_disclosure",
    "survey_budget",
    "quote_lines",
    "sync_remote",
    "test_command",
    "sign",
    "team_refs",
    "schema",
    "plugin_version",
)
# SPEC-0041 rule 26: the sidecar's copies of the kit's law, checked by `doctor.py` against
# `kit/hashes.json` for the recorded `plugin_version`.
PERSONAL_PINNED = (
    "constitution/principles.md",
    "config/core-rules.md",
    "config/session-rules.md",
    "config/review-checklist.md",
)
PERSONAL_CHOICES = {
    "level": ("light", "tests-first", "spec", "review", "evidence"),
    "ai_disclosure": ("commit-trailer", "pr-note", "both"),
}
PERSONAL_DEFAULTS = {"level": "light", "ai_disclosure": "both"}
PERSONAL_RANGES = {"survey_budget": (1, 1000), "quote_lines": (0, 20), "schema": (1, None)}
PERSONAL_TEXTS = ("sync_remote", "test_command", "plugin_version")
PERSONAL_FLAGS = ("sign", "team_refs")


def _personal_value_ok(key: str, value: object) -> bool:
    """SPEC-0041 rule 18: each key by its type and range; a boolean is never a whole number."""
    if key in PERSONAL_CHOICES:
        return isinstance(value, str) and value in PERSONAL_CHOICES[key]
    if key in PERSONAL_RANGES:
        low, high = PERSONAL_RANGES[key]
        if not isinstance(value, int) or isinstance(value, bool):
            return False
        return low <= value and (high is None or value <= high)
    if key in PERSONAL_FLAGS:
        return isinstance(value, bool)
    if key == "test_command":  # only spaces would skip the no-regression step
        return isinstance(value, str) and bool(value.strip())
    return isinstance(value, str) and bool(value)


def personal_table(root: Path) -> dict | None:
    """The `[personal]` table of a sidecar's settings, defaults filled; None in team mode.

    Only `forge = "files"` is accepted (rule 1); each other key of rule 18 is checked by its type
    and range. Refusals name the key, never the value (principle 8)."""
    source = config_source(root)
    if PERSONAL_TABLE not in source:
        return None
    table = source[PERSONAL_TABLE]
    if not isinstance(table, dict):
        raise CheckError(f"[{PERSONAL_TABLE}] must be a table (setting: {PERSONAL_TABLE})")
    for key in sorted(table):
        if key not in PERSONAL_KEYS:
            raise CheckError(f"unknown key in [{PERSONAL_TABLE}] (setting: {key})")
    if table.get(FORGE_SETTING) != FORGE_FILES:
        raise CheckError(
            f"a sidecar accepts only the files forge (setting: {PERSONAL_TABLE}.{FORGE_SETTING})"
        )
    out = {**PERSONAL_DEFAULTS, **table}
    for key in sorted(out):
        if key != FORGE_SETTING and not _personal_value_ok(key, out[key]):
            raise CheckError(f"not an accepted value (setting: {PERSONAL_TABLE}.{key})")
    return out


# Team mode (SPEC-0041 rule 31, ADR-0639): the `[governance]` table holds one key, `level`.
GOVERNANCE_TABLE = "governance"
GOVERNANCE_LEVELS = PERSONAL_CHOICES["level"]
# What each level leaves out of the team-mode checks. Empty until a person rules on Q-562-1:
# no level leaves a check out, and the floor (the secret scan, no regression) never is.
GOVERNANCE_SKIPS: dict[str, tuple[str, ...]] = {level: () for level in GOVERNANCE_LEVELS}


def governance_level(root: Path) -> str | None:
    """The team-mode `[governance] level`, or None with no table, no key or a sidecar.

    Any other key, a wrong type or an unknown value is refused naming the setting, never the
    value, so no setting lowers the floor (principle 11)."""
    try:
        source = config_source(root)
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        raise CheckError(f"agk.toml cannot be read (setting: {GOVERNANCE_TABLE})") from None
    if PERSONAL_TABLE in source or GOVERNANCE_TABLE not in source:
        return None
    table = source[GOVERNANCE_TABLE]
    if not isinstance(table, dict):
        raise CheckError(f"[{GOVERNANCE_TABLE}] must be a table (setting: {GOVERNANCE_TABLE})")
    for key in sorted(table):
        if key != "level":
            raise CheckError(
                f"unknown key in [{GOVERNANCE_TABLE}] (setting: {GOVERNANCE_TABLE}.{key})"
            )
    if "level" not in table:
        return None
    level = table["level"]
    if not isinstance(level, str) or level not in GOVERNANCE_LEVELS:
        raise CheckError(f"not an accepted value (setting: {GOVERNANCE_TABLE}.level)")
    return level


def test_folder(value: object) -> object:
    """A `test_dirs` entry as one folder (brief #1839, ADR-0769): `\\` read as `/`, leading `./`
    parts and a trailing `/` dropped, `.` or an empty entry kept as `.`; a non-string as written."""
    if not isinstance(value, str):
        return value
    rel = value.replace("\\", "/")
    while rel.startswith("./"):
        rel = rel[2:].lstrip("/")
    rel = rel.rstrip("/") if rel.strip("/") else rel
    return rel if rel not in ("", ".") else "."


def load_config(root: Path) -> dict:
    """agk.toml first, then [tool.agk] in pyproject.toml (earlier installs); defaults fill gaps.
    Each string entry of a `test_dirs` list is read as one folder (`test_folder`)."""
    cfg = {k: list(v) if isinstance(v, list) else v for k, v in DEFAULT_CONFIG.items()}
    source = config_source(root)
    for key in DEFAULT_CONFIG:
        if key in source:
            cfg[key] = source[key]
    if isinstance(cfg["test_dirs"], list):
        cfg["test_dirs"] = [test_folder(d) for d in cfg["test_dirs"]]
    return cfg


def detect_default_branch(target: Path) -> str | None:
    """Default branch from .git files, without calling git; None when it cannot be told."""
    git = target / ".git"
    if not git.is_dir():
        return None
    head = git / "refs" / "remotes" / "origin" / "HEAD"
    prefix = "ref: refs/remotes/origin/"
    if head.is_file():
        line = head.read_text(encoding="utf-8").strip()
        return line[len(prefix) :] if line.startswith(prefix) and line[len(prefix) :] else None
    config = git / "config"
    has_origin = (git / "refs" / "remotes" / "origin").exists() or (
        config.is_file() and '[remote "origin"]' in config.read_text(encoding="utf-8")
    )
    if has_origin:
        return None
    line = (git / "HEAD").read_text(encoding="utf-8").strip() if (git / "HEAD").is_file() else ""
    prefix = "ref: refs/heads/"
    return line[len(prefix) :] if line.startswith(prefix) and line[len(prefix) :] else None


def test_dirs(root: Path, cli_dirs: Sequence[str] | None = None) -> list[str]:
    if cli_dirs:
        return [str(test_folder(d)) for d in cli_dirs]
    return list(load_config(root)["test_dirs"])


def _marker_files(
    root: Path,
    dirs: Sequence[str],
    patterns: Sequence[str],
    exclude: Sequence[str],
    skip_parts: Sequence[str],
) -> list[tuple[str, str]]:
    """(relative path, text) of the readable files matching patterns under dirs, in sorted order.

    Files under an excluded directory are skipped unless a listed dir is inside that directory.
    """
    skip = tuple(
        e.strip("/") + "/"
        for e in exclude
        if not any(d.strip("/").startswith(e.strip("/")) for d in dirs)
    )
    found: list[tuple[str, str]] = []
    for d in dirs:
        base = root / d
        if not base.is_dir():
            continue
        paths = {p for pattern in patterns for p in base.rglob(pattern)}
        for path in sorted(paths):
            rel = path.relative_to(root).as_posix()
            if not path.is_file() or set(skip_parts) & set(Path(rel).parts) or rel.startswith(skip):
                continue
            try:
                found.append((rel, path.read_text(encoding="utf-8")))
            except (UnicodeDecodeError, OSError):
                continue
    return found


def _test_map_refusal(problem: str) -> CheckError:
    return CheckError(f"{TEST_MAP_FILE}: {problem} (SPEC-0041 rule 16)")


def read_test_map(root: Path) -> set[tuple[str, str, str]] | None:
    """A sidecar's map as (REQ id, `ACm`, test file) entries; None for a root that is no sidecar.

    `"REQ-nnn ACm" = ["path::name", ...]`; the file is the part of an id before its first `::`.
    A sidecar with no map file has no entry. Refusals name the file and the rule, never a value.
    """
    if personal_table(root) is None:
        return None
    path = root / TEST_MAP_FILE
    if not path.is_file():
        return set()
    try:
        table = tomllib.loads(path.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError, OSError):
        raise _test_map_refusal("cannot be read as TOML, or repeats a key") from None
    entries: set[tuple[str, str, str]] = set()
    for key, ids in table.items():
        match = TEST_MAP_KEY.fullmatch(key)
        if match is None:
            raise _test_map_refusal("a key is not `REQ-nnn ACm`")
        if not isinstance(ids, list) or not ids:
            raise _test_map_refusal("an entry is not a list of one or more test ids")
        for test_id in ids:
            file, _, name = test_id.partition("::") if isinstance(test_id, str) else ("", "", "")
            if not file or not name:
                raise _test_map_refusal("a test id is not `path::name`")
            entries.add((match.group(1), match.group(2), file))
    return entries


def find_markers(
    root: Path,
    dirs: Sequence[str],
    patterns: Sequence[str] = ("test_*.py",),
    exclude: Sequence[str] = (),
) -> dict[str, list[str]]:
    """REQ id -> sorted files (relative) matching patterns under dirs that contain the marker.

    Files under an excluded directory are skipped unless a listed dir is inside that directory.
    In a sidecar the private test map answers instead and no file is scanned (SPEC-0041 rule 16).
    """
    found: dict[str, set[str]] = {}
    entries = read_test_map(root)
    if entries is not None:
        for req, _, file in sorted(entries):
            found.setdefault(req, set()).add(file)
        return {k: sorted(v) for k, v in found.items()}
    for rel, text in _marker_files(root, dirs, patterns, exclude, ("__pycache__",)):
        for req in set(REQ_ID.findall(text)):
            found.setdefault(req, set()).add(rel)
    return {k: sorted(v) for k, v in found.items()}


def find_ac_markers(
    root: Path,
    dirs: Sequence[str],
    patterns: Sequence[str] = ("test_*.py",),
    exclude: Sequence[str] = (),
) -> list[dict]:
    """Every marker as {req, ac (`ACn` or None), file, line}, sorted by file, line, req, ac.

    A marker is a run of `REQ-nnn` tokens separated by spaces, commas or `/` followed by a space and
    `AC<digits>` (the `ACn` attaches to every REQ of the run), or a `REQ-nnn` token alone.
    In a sidecar the private test map answers instead, with `line` 0 (SPEC-0041 rule 16).
    """
    entries = read_test_map(root)
    found: set[tuple[str, int, str, str | None]] = {
        (file, 0, req, ac) for req, ac, file in entries or ()
    }
    skip = sorted(MARKER_SKIP_PARTS)
    for rel, text in _marker_files(root, dirs, patterns, exclude, skip) if entries is None else []:
        for number, line in enumerate(text.splitlines(), 1):
            for run_ in MARKER_RUN.finditer(line):
                ac = f"AC{run_.group(2)}" if run_.group(2) else None
                for req in REQ_ID.findall(run_.group(1)):
                    found.add((rel, number, req, ac))
    return [
        {"req": req, "ac": ac, "file": rel, "line": number}
        for rel, number, req, ac in sorted(found, key=lambda m: (m[0], m[1], m[2], m[3] or ""))
    ]


def untagged_test_files(root: Path, cli_dirs: Sequence[str] | None = None) -> list[str]:
    """The test files (the configured directories and patterns) with no `REQ-nnn` token, sorted.

    A file that names any requirement id counts as tagged, even one the requirements file lacks.
    Brief 244: the weekly audit lists these, `traceability.py` shows them, nothing blocks."""
    cfg = load_config(root)
    files = _marker_files(
        root, test_dirs(root, cli_dirs), cfg["test_patterns"], [], ("__pycache__",)
    )
    return sorted({rel for rel, text in files if not REQ_ID.search(text)})


def markers_for(root: Path, cli_dirs: Sequence[str] | None = None) -> dict[str, list[str]]:
    """Markers from the configured directories and patterns (agk.toml)."""
    cfg = load_config(root)
    return find_markers(root, test_dirs(root, cli_dirs), cfg["test_patterns"], [])


def ac_markers_for(root: Path, cli_dirs: Sequence[str] | None = None) -> list[dict]:
    """The `REQ-nnn ACn` markers from the configured directories and patterns (as markers_for)."""
    cfg = load_config(root)
    return find_ac_markers(root, test_dirs(root, cli_dirs), cfg["test_patterns"], [])


def ac_coverage_mode(root: Path) -> str:
    """`warn` or `block` from agk.toml; any other value is a refusal that names the setting."""
    value = load_config(root)["ac_coverage"]
    if value not in AC_COVERAGE:
        raise CheckError("ac_coverage must be 'warn' or 'block' (setting: ac_coverage in agk.toml)")
    return value


def pr_mode(root: Path) -> str:
    """`strict` or `flow` from agk.toml (SPEC-0025 rule 6); any other value names the setting."""
    value = load_config(root)["pr_mode"]
    if value not in PR_MODES:
        raise CheckError("pr_mode must be 'strict' or 'flow' (setting: pr_mode in agk.toml)")
    return value


REVIEW_MODES = ("team", "solo")


def review_mode(root: Path) -> str:
    """`team` (the default) or `solo` from agk.toml (brief 277, ADR-0179): in solo mode one
    confirmation comment by the one listed person counts as the verdict and the approval; any
    other value is a refusal that names the setting. Not `mode`, the install stamp (Q-277-1)."""
    value = load_config(root)["review_mode"]
    if value not in REVIEW_MODES:
        raise CheckError("review_mode must be 'team' or 'solo' (setting: review_mode in agk.toml)")
    return value


def required_checks(root: Path) -> list[str]:
    """The checks the router judges (brief 231): names from agk.toml; refusals name the setting."""
    value = load_config(root)["required_checks"]
    if (
        not isinstance(value, list)
        or not value
        or not all(isinstance(x, str) and x.strip() for x in value)
    ):
        raise CheckError(
            "required_checks must be a list of check names (setting: required_checks in agk.toml)"
        )
    return [x.strip() for x in value]


def agent_apps(root: Path) -> list[str]:
    """The slugs of the GitHub Apps an agent posts through (brief 242): a list of names from
    agk.toml, empty allowed; an invalid value is refused naming the setting."""
    value = load_config(root)["agent_apps"]
    if not isinstance(value, list) or not all(isinstance(x, str) and x.strip() for x in value):
        raise CheckError("agent_apps must be a list of app slugs (setting: agent_apps in agk.toml)")
    return [x.strip().lower() for x in value]


def minutes_warn(root: Path) -> int:
    """The percent of a plan's included Actions minutes past which `minutes.py` warns (brief 324,
    ADR-0184): a whole number from 1 to 100, 80 by default; refusals name the setting."""
    value = load_config(root)["minutes_warn"]
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 100:
        raise CheckError(
            "minutes_warn must be a whole number from 1 to 100 (setting: minutes_warn in agk.toml)"
        )
    return value


def lock_slots(root: Path) -> int:
    """How many heavy runs may hold one heavy-step lock at once (brief 426, ADR-0231): a positive
    whole number, 1 by default; refusals name the setting, never the value."""
    value = config_source(root).get("lock_slots", 1)
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise CheckError("lock_slots must be a positive whole number (setting: lock_slots)")
    return value


def lock_cleanup(root: Path) -> str:
    """The project's cleanup command after a dead run's lock is cleared (brief 426, ADR-0231): a
    shell command line, empty (none) by default; refusals name the setting, never the value."""
    value = config_source(root).get("lock_cleanup", "")
    if not isinstance(value, str):
        raise CheckError("lock_cleanup must be a command line (setting: lock_cleanup)")
    return value.strip()


QUEUE_DEFAULTS = {
    "queue": False,
    "queue_autostart": False,
    "queue_idle_minutes": 10,
    "queue_order": "priority",  # amendment 117 to SPEC-0040 rule 5 (brief #552, ADR-0274)
    "queue_max_wait": 120,
}
QUEUE_ORDERS = ("fifo", "priority")


def queue_settings(root: Path) -> dict:
    """The heavy-run queue's settings, the `[locks]` table of agk.toml (SPEC-0040 rule 1, brief
    529, ADR-0264): off, priority (amendment 117, ADR-0274), 10 idle minutes and 120 minutes of
    maximum wait by default, also when the table is absent. A value of another type, a key the
    table does not hold, or a `locks` value that is not a table is a refusal that names the
    setting, never the value."""
    table = config_source(root).get("locks")
    found = dict(QUEUE_DEFAULTS)
    if table is None:
        return found
    if not isinstance(table, dict):
        raise CheckError("locks must be a table of the queue's settings (setting: [locks])")
    for key, value in table.items():
        if key not in QUEUE_DEFAULTS:
            raise CheckError(f"[locks] holds only the queue's settings (setting: [locks] {key})")
        if key in ("queue", "queue_autostart"):
            ok, want = isinstance(value, bool), "true or false"
        elif key == "queue_order":
            ok, want = isinstance(value, str) and value in QUEUE_ORDERS, '"fifo" or "priority"'
        else:
            ok = isinstance(value, int) and not isinstance(value, bool) and value >= 1
            want = "a positive whole number of minutes"
        if not ok:
            raise CheckError(f"{key} must be {want} (setting: [locks] {key})")
        found[key] = value
    return found


EXECUTIONS = ("hosted", "hybrid", "pool", "local")


def execution(root: Path) -> str:
    """Where a project's heavy checks run (brief 441, ADR-0237): `hosted` (the default, also when
    absent), `hybrid`, `pool` or `local`, read straight from `agk.toml`; any other value is a
    refusal that names the setting, never the value."""
    value = config_source(root).get("execution", "hosted")
    if not isinstance(value, str) or value not in EXECUTIONS:
        raise CheckError(
            "execution must be one of hosted, hybrid, pool or local (setting: execution)"
        )
    return value


PAUSED_LINE = "agk paused"


def paused(root: Path, ref: str | None = None) -> bool:
    """True when agk.toml sets the top-level `paused = true` (brief 348, ADR-0196); with REF, as
    agk.toml stands at that commit. No agk.toml (or none at REF) is not paused; a value that is not
    a boolean, a file that is not TOML or a REF git cannot read is a refusal naming the setting."""
    if ref is None:
        path = root / "agk.toml"
        try:
            text = path.read_text(encoding="utf-8") if path.is_file() else None
        except (OSError, UnicodeDecodeError):
            raise CheckError("agk.toml cannot be read (path class agk.toml)") from None
    else:
        if _verify(root, ref) is None:
            raise CheckError("the commit to read agk.toml at cannot be read (path class agk.toml)")
        text = show(root, ref, "agk.toml")
    if text is None:
        return False
    try:
        value = tomllib.loads(text).get("paused", False)
    except tomllib.TOMLDecodeError:
        raise CheckError("agk.toml is not readable TOML (path class agk.toml)") from None
    if not isinstance(value, bool):
        raise CheckError("paused must be true or false (setting: paused in agk.toml)")
    return value


# --- the shared main folder (brief #1301, ADR-0551) ----------------------------------------------

MAIN_FOLDER_TEXT = (
    "this is the main folder that other sessions read; start in your own worktree "
    "(git worktree add ../agk-<session> origin/<default branch>)"
)
REMOTE_RUNTIME = "CLAUDE_CODE_REMOTE"  # set to "true" in Claude Code on the web (verify)


def _git_text(root: Path, *args: str) -> str | None:
    """The stripped output of a read-only git command in ROOT, or None when it fails."""
    try:
        proc = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
            ["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8"
        )
    except OSError:
        return None
    return proc.stdout.strip() if proc.returncode == 0 else None


def worktree_paths(root: Path) -> list[Path]:
    """The clone's worktrees, the main folder first; empty outside git."""
    text = _git_text(root, "worktree", "list", "--porcelain")
    if text is None:
        return []
    return [Path(x[len("worktree ") :]) for x in text.splitlines() if x.startswith("worktree ")]


def is_main_worktree(root: Path) -> bool:
    """True when ROOT is the clone's main folder: its git directory is the common directory."""
    found = _git_text(root, "rev-parse", "--path-format=absolute", "--git-dir", "--git-common-dir")
    parts = (found or "").splitlines()
    return len(parts) == 2 and Path(parts[0]).resolve() == Path(parts[1]).resolve()


def clone_shared_by(root: Path) -> str | None:
    """What makes ROOT's clone one that several sessions share, named as a setting, or None:
    `execution = "local"` or a `[flow] launch_adapter`, each except in a cloud session, whose
    clone is its own (Q-1301-1, brief #1482, Q-1471-1); another worktree whose folder is `agk-*`."""
    try:
        settings = config_source(root)
    except (OSError, ValueError, tomllib.TOMLDecodeError):
        settings = {}
    cloud = os.environ.get(REMOTE_RUNTIME) == "true"
    if settings.get("execution") == "local" and not cloud:
        return "setting: execution"
    import launch  # brief #2548: the adapter read where the supervisor reads it

    try:
        adapter, setting = launch.adapter_of(settings)
    except CheckError:
        adapter, setting = None, ""
    if adapter and not cloud:
        table, _, key = setting.partition(".")
        return f"setting: [{table}] {key}"
    if any(p.name.startswith("agk-") for p in worktree_paths(root)[1:]):
        return "found: another agk-* worktree"
    return None


def shared_main(root: Path) -> bool:
    """True when ROOT is the main folder of a clone that several sessions share (brief #1301)."""
    return is_main_worktree(root) and clone_shared_by(root) is not None


def _default_branch_of(root: Path) -> str:
    try:
        return str(load_config(root).get("default_branch") or "main")
    except (CheckError, OSError, ValueError, tomllib.TOMLDecodeError):
        return "main"


def main_folder_refusal(root: Path, push: bool = False) -> tuple[str, bool] | None:
    """None when a session may build here; else (line, refused). From the shared main folder
    `claim` and `next --take` are refused, and a push (PUSH) unless the folder is on the default
    branch; in personal mode (a `[personal]` table) the line is a warning and nothing is refused.
    The line names what made the clone shared, never a value."""
    if not is_main_worktree(root):
        return None
    by = clone_shared_by(root)
    if by is None:
        return None
    if push and _git_text(root, "symbolic-ref", "--short", "-q", "HEAD") == _default_branch_of(
        root
    ):
        return None
    try:
        personal = isinstance(config_source(root).get(PERSONAL_TABLE), dict)
    except (OSError, ValueError, tomllib.TOMLDecodeError):
        personal = False
    if personal:
        return f"warning: {MAIN_FOLDER_TEXT} ({by})", False
    return f"refused: {MAIN_FOLDER_TEXT} ({by})", True


def main_folder_state(root: Path) -> tuple[str, int, str] | None:
    """(branch, untracked files, default branch) of the main folder of ROOT's clone when that
    clone is shared and the folder is off the default branch or holds untracked files outside
    the ignored paths; None otherwise, also outside git."""
    trees = worktree_paths(root)
    if not trees or clone_shared_by(root) is None:
        return None
    main = trees[0]
    default = _default_branch_of(root)
    branch = _git_text(main, "symbolic-ref", "--short", "-q", "HEAD") or "a detached head"
    others = _git_text(main, "ls-files", "--others", "--exclude-standard", "-z")
    untracked = len([x for x in (others or "").split("\0") if x])
    if branch == default and not untracked:
        return None
    return branch, untracked, default


def main_folder_line(root: Path) -> str | None:
    """`on <branch>, <n> untracked` for `main_folder_state`, or None."""
    state = main_folder_state(root)
    return None if state is None else f"on {state[0]}, {state[1]} untracked"


# SPEC-0066 rule 3 (brief #1583, ADR-0663): where the steward was opened. Its own worktree,
# detached at `origin/<default branch>`, counts as the default branch.
STEWARD_TREE = "agk-steward"


def _many(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def branch_check(root: Path, fetch: bool = True) -> str | None:
    """None when ROOT may go on: on the default branch and not behind `origin`, the steward's own
    worktree, outside git or with no `origin`. Else one `branch:` line with the fix, which this
    function never runs: it changes nothing but, with FETCH, the remote-tracking branch."""
    if _git_text(root, "rev-parse", "--git-dir") is None:
        return None
    if not is_main_worktree(root):
        name = Path(_git_text(root, "rev-parse", "--show-toplevel") or root).name
        if name == STEWARD_TREE:
            return None
        owner = "another session"
        if name.startswith("agk-") and len(name) > len("agk-"):
            owner = name[len("agk-") :]
        return (
            f"branch: this folder is the worktree of {owner};"
            " open the project's main folder instead"
        )
    if _git_text(root, "remote", "get-url", "origin") is None:
        return None
    default = _default_branch_of(root)
    if fetch:
        _git_text(root, "fetch", "-q", "origin", default)
    fix = f"git switch {default} && git pull --ff-only"
    branch = _git_text(root, "symbolic-ref", "--short", "-q", "HEAD")
    behind = _git_text(root, "rev-list", "--count", f"HEAD..origin/{default}")
    if branch == default and behind in (None, "0"):
        return None
    where = (
        f"on {branch or 'a detached head'}, not {default}"
        if branch != default
        else f"{default} is {_many(int(behind or 0), 'commit')} behind origin"
    )
    status = _git_text(root, "status", "--porcelain") or ""
    changes = len([x for x in status.splitlines() if x.strip()])
    if changes:
        return (
            f"branch: {where}, with {_many(changes, 'uncommitted change')};"
            f" keep them or set them aside first, then: {fix}"
        )
    return f"branch: {where}; fix: {fix}"


def clean_update(root: Path, fetch: bool = True) -> str | None:
    """SPEC-0066 rule 3 by amendment 292 (brief #2297 answer 1, ADR-0952): the main folder on the
    default branch, behind `origin`, with no uncommitted change and a fast-forward, is updated
    with `git merge --ff-only` and one `updated:` line is returned. None in every other case, with
    nothing changed; git itself refuses to overwrite an untracked file, and `branch_check` then
    prints today's line."""
    if _git_text(root, "rev-parse", "--git-dir") is None or not is_main_worktree(root):
        return None
    if _git_text(root, "remote", "get-url", "origin") is None:
        return None
    default = _default_branch_of(root)
    if fetch:
        _git_text(root, "fetch", "-q", "origin", default)
    behind = _git_text(root, "rev-list", "--count", f"HEAD..origin/{default}")
    if _git_text(root, "symbolic-ref", "--short", "-q", "HEAD") != default or behind in (None, "0"):
        return None
    if _git_text(root, "status", "--porcelain", "--untracked-files=no") != "":
        return None
    if _git_text(root, "merge-base", "--is-ancestor", "HEAD", f"origin/{default}") is None:
        return None
    if _git_text(root, "merge", "--ff-only", "-q", f"origin/{default}") is None:
        return None
    return f"updated: {_many(int(behind or 0), 'commit')} from GitHub (your latest merge)"


def json_records(path: Path, label: str) -> list[dict]:
    """The objects in a file written by `gh api`: an array, arrays, pages or one object a line."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise CheckError(f"the {label} file cannot be read") from exc
    found: list[dict] = []
    decoder, at = json.JSONDecoder(), 0
    try:
        while at < len(text):
            if text[at].isspace():
                at += 1
                continue
            value, at = decoder.raw_decode(text, at)
            pending = [value]
            while pending:
                item = pending.pop(0)
                if isinstance(item, list):
                    pending = item + pending
                elif isinstance(item, dict):
                    found.append(item)
    except ValueError as exc:
        raise CheckError(f"the {label} file is not JSON") from exc
    return found


UNREAD_CLASSES = ("rate-limited", "refused", "failed")  # gh_get.py's classes (ADR-1011)
RESETS = re.compile(r"\d\d:\d\d UTC")


def unread_cause(record: object) -> str | None:
    """The cause a check names for an `unread` record of `gh_get.py`, or None (brief #2436)."""
    if not isinstance(record, dict) or "unread" not in record:
        return None
    found = record.get("unread")
    cause = found if found in UNREAD_CLASSES else "failed"
    resets = record.get("resets")
    if cause == "rate-limited" and isinstance(resets, str) and RESETS.fullmatch(resets):
        return f"{cause}, resets {resets}"
    return cause


def ac_shortfalls(reqs: list[dict], markers: list[dict]) -> list[tuple[str, str]]:
    """(requirement id, message) for each `done` requirement criterion with no `REQ-nnn ACn` marker.

    Also an acceptance line with no `ACn` token, and one that repeats a number. The message names
    the requirement and the criterion id, never the criterion's text.
    """
    covered = {(m["req"], m["ac"]) for m in markers if m["ac"]}
    found: list[tuple[str, str]] = []
    for req in reqs:
        if req["status"] != "done":
            continue
        rid = req["id"]
        ids = [ac for ac, _ in parse_acceptance(req["acceptance"] or "")]
        if not ids:
            found.append((rid, f"{rid}: done requires an acceptance line with AC1, AC2, ..."))
            continue
        for ac in sorted({a for a in ids if ids.count(a) > 1}):
            found.append((rid, f"{rid}: acceptance repeats {ac}"))
        found += [
            (rid, f"{rid}: done requires a test marker for {ac}")
            for ac in dict.fromkeys(ids)
            if (rid, ac) not in covered
        ]
    return found


def stray_markers(reqs: list[dict], markers: list[dict]) -> list[dict]:
    """The `REQ-nnn ACn` markers whose requirement does not exist or has no such criterion."""
    criteria = {r["id"]: {ac for ac, _ in parse_acceptance(r["acceptance"] or "")} for r in reqs}
    return [m for m in markers if m["ac"] and m["ac"] not in criteria.get(m["req"], set())]


def behaviour_lines(body: str) -> list[str]:
    """The lines of a pull request body that start with `Behaviour:`, outside fenced code."""
    found, fenced = [], False
    for line in body.splitlines():
        if FENCE.match(line):
            fenced = not fenced
        elif not fenced and line.startswith("Behaviour:"):
            found.append(line)
    return found


def declares_unchanged(body: str) -> bool:
    """True when a line of the body, outside fenced code, is exactly `Behaviour: unchanged`."""
    return BEHAVIOUR_UNCHANGED in behaviour_lines(body)


# --- the line that finishes a brief (brief #302, ADR-0178) ------------------------------------
FINISHES = "Finishes:"
FINISHES_RULE = "brief #302: "
BRIEF_NUMBER = re.compile(r"#(\d+)")


def finishes_problem(body: str | None) -> str | None:
    """What is wrong with the `Finishes:` line of a body, or None (also when there is none).

    A body may carry one line `Finishes: #n`, and only beside a line `Brief: #n` that names the
    same number (the first `Brief:` line, as `check_pr_body.py` reads it). The message names the
    rule and the line, never a number."""
    lines = str(body or "").splitlines()
    values = [x[len(FINISHES) :].strip() for x in lines if x.startswith(FINISHES)]
    if not values:
        return None
    if len(values) > 1:
        return FINISHES_RULE + f"there are {len(values)} 'Finishes:' lines; at most one is allowed"
    finished = BRIEF_NUMBER.fullmatch(values[0])
    if finished is None:
        return FINISHES_RULE + "the 'Finishes:' line is not 'Finishes: #n'"
    brief = next((x[len("Brief:") :].strip() for x in lines if x.startswith("Brief:")), None)
    named = BRIEF_NUMBER.fullmatch(brief or "")
    if named is None or int(named.group(1)) != int(finished.group(1)):
        return FINISHES_RULE + "'Finishes: #n' needs a line 'Brief: #n' naming the same brief"
    return None


def finished_brief(body: str | None) -> int | None:
    """The `n` of a valid line `Finishes: #n` of a body, else None."""
    if finishes_problem(body) is not None:
        return None
    for line in str(body or "").splitlines():
        if line.startswith(FINISHES):
            return int(line[len(FINISHES) :].strip()[1:])
    return None


ESTIMATE_LINES = {
    "Size": re.compile(r"[SML]"),
    "Expected": re.compile(r"(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?) hours"),
}


def parse_estimate(body: object) -> tuple[str, str]:
    """(size, hours) from the `Size:` and `Expected:` lines of a pull request body (SPEC-0018).

    `Size: S|M|L` and `Expected: <low>-<high> hours` (two non-negative numbers, `low` not above
    `high`), each once, with an optional `- ` list marker. A missing, repeated or malformed line
    makes both `unknown`; nothing is guessed.
    """
    unknown = ("unknown", "unknown")
    if not isinstance(body, str):
        return unknown
    body = body.replace("\r\n", "\n")
    found: dict[str, re.Match[str]] = {}
    for name, grammar in ESTIMATE_LINES.items():
        lines = re.findall(rf"^(?:[-*] )?{name}:[ \t]*(.*?)[ \t]*$", body, re.MULTILINE)
        match = grammar.fullmatch(lines[0]) if len(lines) == 1 else None
        if match is None:
            return unknown
        found[name] = match
    low, high = found["Expected"].group(1, 2)
    if float(low) > float(high):
        return unknown
    return found["Size"].group(0), f"{low}-{high}"


def estimate_parts(body: object) -> tuple[str, str]:
    """(size, expected) of a brief issue, each line read apart (amendment 115 item 1): the
    `Size:` and `Expected:` grammars of SPEC-0018 rule 2, each once; a missing, repeated or
    malformed line, or a low above its high, makes that one `unknown`."""
    text = body.replace("\r\n", "\n") if isinstance(body, str) else ""
    found = []
    for name, grammar in ESTIMATE_LINES.items():
        lines = re.findall(rf"^(?:[-*] )?{name}:[ \t]*(.*?)[ \t]*$", text, re.MULTILINE)
        match = grammar.fullmatch(lines[0]) if len(lines) == 1 else None
        if match and name == "Expected" and float(match.group(1)) > float(match.group(2)):
            match = None
        found.append(match.group(0) if match else "unknown")
    return found[0], found[1]


PLAN_TABLE = "plan"
PLAN_DEFAULTS: dict = {"iteration_days": 10, "calibration_min": 10, "default_hours": {}}
PLAN_RANGE = re.compile(r"(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)(?: hours)?")


BOARD_TEMPLATE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?/[1-9]\d*")


def plan_settings(root: Path) -> dict:
    """The `[plan]` table of agk.toml (SPEC-0043 rules 12, 14, 23 and 25, ADR-0465): only
    `iteration_days` (1 to 30, 10 by default), `calibration_min` (a positive whole number, 10)
    and `default_hours` (a table of `S`, `M` and `L` to `"<low>-<high>"`, empty), and `board` (the
    plan's Project number, a positive whole number, absent by default; ADR-0506),
    `board_template` (`<owner>/<number>`, the owner's template board, absent by default; ADR-0507)
    and `max_questions` (a positive whole number, absent by default, when `plan_intake.py validate`
    uses 60; ADR-0520), `active_milestones` (a list of milestone titles, absent by default;
    ADR-0523) and `stage_pulls` (`stage` or `step`, absent by default; ADR-0836).
    Any other key or value is a refusal that names the setting, never the value."""
    table = config_source(root).get(PLAN_TABLE)
    found = {**PLAN_DEFAULTS, "default_hours": {}}
    if table is None:
        return found
    if not isinstance(table, dict):
        raise CheckError("plan must be a table of the plan's settings (setting: [plan])")
    for key, value in table.items():
        if key == "board_template":
            if not isinstance(value, str) or not BOARD_TEMPLATE.fullmatch(value):
                raise CheckError(
                    "board_template must be <owner>/<number> of a template board"
                    " (setting: [plan] board_template)"
                )
            found[key] = value
            continue
        if key in ("board", "max_questions"):  # max_questions: brief #1221 (ADR-0520)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise CheckError(f"{key} must be a positive whole number (setting: [plan] {key})")
            found[key] = value
            continue
        if key == "stage_pulls":  # brief #2021, ADR-0836: config.stage_pulls reads it
            if value not in ("stage", "step"):
                raise CheckError("the setting is refused (setting: plan.stage_pulls)")
            found[key] = value
            continue
        if key == "active_milestones":  # brief #1232, ADR-0523: the milestones builders start
            if not isinstance(value, list) or not all(isinstance(v, str) and v for v in value):
                raise CheckError(
                    "active_milestones must be a list of milestone titles"
                    " (setting: [plan] active_milestones)"
                )
            found[key] = list(value)
            continue
        if key not in PLAN_DEFAULTS:
            raise CheckError(f"[plan] holds only the plan's settings (setting: [plan] {key})")
        whole = isinstance(value, int) and not isinstance(value, bool)
        if key == "iteration_days":
            ok, want = whole and 1 <= value <= 30, "a whole number from 1 to 30"
        elif key == "calibration_min":
            ok, want = whole and value >= 1, "a positive whole number"
        else:
            ok = isinstance(value, dict) and all(
                size in ("S", "M", "L")
                and isinstance(text, str)
                and (m := PLAN_RANGE.fullmatch(text)) is not None
                and float(m.group(1)) <= float(m.group(2))
                for size, text in value.items()
            )
            want = 'a table of S, M and L to "<low>-<high>" hours'
        if not ok:
            raise CheckError(f"{key} must be {want} (setting: [plan] {key})")
        found[key] = dict(value) if "default_hours" == key else value
    return found


def proof_timeout(root: Path) -> int:
    """`proof_timeout` (seconds) from agk.toml; anything but a positive integer is a refusal."""
    value = load_config(root)["proof_timeout"]
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise CheckError("proof_timeout must be a positive integer (setting: proof_timeout)")
    return value


# --- proof per test area (brief #305, ADR-0172) ------------------------------------------------
# An optional `[proof]` table of agk.toml: each key is an area with `dirs`, `patterns`, `command`
# (a template with `{files}`) and an optional `cwd`, the folder the command runs in and `{files}`
# are relative to.

AREA_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")
AREA_KEYS = {"dirs", "patterns", "command", "cwd", "levels"}
# A level of an area (SPEC-0055 rule 3): `[proof.<area>.levels.<level>]`.
LEVEL_KEYS = {"command", "when", "env", "dirs", "patterns", "cwd", "junit", "rerun"}
EVENTS = ("pr", "main", "nightly", "release")


def _texts(value: object) -> bool:
    return (
        isinstance(value, list)
        and bool(value)
        and all(isinstance(v, str) and v.strip() for v in value)
    )


def _inside(value: object) -> bool:
    """A relative path that stays inside the repository."""
    parts = value.replace("\\", "/").split("/") if isinstance(value, str) else []
    return (
        isinstance(value, str)
        and bool(value.strip())
        and not value.startswith(("/", "\\"))
        and ":" not in value
        and ".." not in parts
    )


def _level(name: str, spec: object, area: dict, setting: str) -> dict:
    """One level of an area, its `dirs`, `patterns` and `cwd` defaulting to the area's (a refusal
    names the setting, never the value)."""
    if not AREA_NAME.fullmatch(name):
        raise CheckError(
            f"a level is named with letters, digits, - and _ only (setting: {setting})"
        )
    where = f"{setting}.{name}"
    if not isinstance(spec, dict) or set(spec) - LEVEL_KEYS:
        raise CheckError(
            "a level is a table of command, when, env, dirs, patterns, cwd, junit and rerun "
            f"(setting: {where})"
        )
    command = spec.get("command")
    if not isinstance(command, str) or not command.strip():
        raise CheckError(f"the command of a level must be a text (setting: {where}.command)")
    when = spec.get("when", [])
    if not _texts(when) or set(when) - set(EVENTS):
        raise CheckError(f"when is a list of pr, main, nightly and release (setting: {where}.when)")
    if set(when) == {"pr"}:  # it would never have a full run (Q-S0055-2)
        raise CheckError(f"a level cannot run only on pr (setting: {where}.when)")
    env = spec.get("env", [])
    if not isinstance(env, list) or not all(
        isinstance(n, str) and AREA_NAME.fullmatch(n) for n in env
    ):
        raise CheckError(f"env is a list of names (setting: {where}.env)")
    for key in ("dirs", "patterns"):
        if key in spec and not _texts(spec[key]):
            raise CheckError(f"the {key} of a level must be a list (setting: {where}.{key})")
    cwd = spec.get("cwd", area["cwd"])
    if not _inside(cwd):
        raise CheckError(f"the cwd of a level must be inside the repository (setting: {where}.cwd)")
    if "junit" in spec and not _inside(spec["junit"]):
        raise CheckError(f"junit must be a path relative to the level (setting: {where}.junit)")
    rerun = spec.get("rerun")
    if rerun is not None and (not isinstance(rerun, str) or "{id}" not in rerun):
        raise CheckError(f"rerun must be a command with {{id}} (setting: {where}.rerun)")
    return {
        "name": name,
        "command": command,
        "when": list(when),
        "env": list(env),
        "dirs": list(spec.get("dirs", area["dirs"])),
        "patterns": list(spec.get("patterns", area["patterns"])),
        "cwd": cwd.strip("/") or ".",
        "junit": spec.get("junit"),
        "rerun": rerun,
    }


def area_levels(area: dict) -> list[dict]:
    """The levels of an area in table order; an area without levels is one `unit` level whose
    `when` is every event (SPEC-0055 rule 3)."""
    if area.get("levels"):
        return area["levels"]
    keys = {k: area[k] for k in ("command", "dirs", "patterns", "cwd")}
    return [{"name": "unit", "when": list(EVENTS), "env": [], "junit": None, "rerun": None, **keys}]


def proof_areas(root: Path) -> list[dict] | None:
    """The areas of `[proof]` in table order, or None without the table; a bad one is refused."""
    table = config_source(root).get("proof")
    if table is None:
        return None
    if not isinstance(table, dict) or not table:
        raise CheckError("[proof] must be a table of one or more test areas (setting: proof)")
    areas = []
    for name, spec in table.items():
        if not AREA_NAME.fullmatch(name):
            raise CheckError(
                "a proof area is named with letters, digits, - and _ only (setting: proof)"
            )
        setting = f"proof.{name}"
        if not isinstance(spec, dict) or set(spec) - AREA_KEYS:
            raise CheckError(
                f"a proof area is a table of dirs, patterns, command, cwd and levels "
                f"(setting: {setting})"
            )
        for key, what in (("dirs", "folders"), ("patterns", "file name patterns")):
            if not _texts(spec.get(key)):
                raise CheckError(
                    f"the {key} of a proof area must be a list of {what} (setting: {setting}.{key})"
                )
        command = spec.get("command")
        if not isinstance(command, str) or not command.strip():
            raise CheckError(
                f"the command of a proof area must be a text with {{files}} "
                f"(setting: {setting}.command)"
            )
        if "{files}" not in command:
            raise CheckError(
                f"the command of a proof area has no {{files}} (setting: {setting}.command)"
            )
        cwd = spec.get("cwd", ".")
        if not _inside(cwd):
            raise CheckError(
                f"the cwd of a proof area must be a folder inside the repository "
                f"(setting: {setting}.cwd)"
            )
        area = {
            "name": name,
            "dirs": list(spec["dirs"]),
            "patterns": list(spec["patterns"]),
            "command": command,
            "cwd": cwd.strip("/") or ".",
        }
        if "levels" in spec:
            levels = spec["levels"]
            if not isinstance(levels, dict) or not levels:
                raise CheckError(f"levels is a table of levels (setting: {setting}.levels)")
            area["levels"] = [_level(n, s, area, f"{setting}.levels") for n, s in levels.items()]
        areas.append(area)
    return areas


# --- only a verdict author's machine starts a conductor (brief #1449, ADR-0607) -------------

NOT_A_VERDICT_AUTHOR = (
    "this login is {who}; conductor not started, builders only "
    "(setting: verdict_authors in config/reviewers.yaml)"
)
GH_LOGIN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,38}")
SIGNED_IN: dict[str, str | None] = {}  # the signed-in login, one `gh api user` per run and root


def signed_in_login(root: Path) -> str | None:
    """The signed-in GitHub login in lower case, read once per run for ROOT with one
    `gh api user`; None when it cannot be read."""
    key = str(Path(root).resolve())
    if key not in SIGNED_IN:
        try:
            done = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
                ["gh", "api", "--method", "GET", "user"],
                capture_output=True, text=True, encoding="utf-8", check=False, timeout=60,
            )  # fmt: skip
            user = json.loads(done.stdout) if done.returncode == 0 else None
        except (OSError, subprocess.TimeoutExpired, ValueError):
            user = None
        name = user.get("login") if isinstance(user, dict) else None
        good = name.lower() if isinstance(name, str) and GH_LOGIN.fullmatch(name) else None
        SIGNED_IN[key] = good
    return SIGNED_IN[key]


def conductor_refusal(root: Path) -> str | None:
    """None when this machine's login is a listed verdict author (the list, else the `maintainers`
    handle); otherwise the line that says why no conductor starts. It names the setting and never
    the login. It governs only the starts the kit makes, never a person's own conductor."""
    import reviewers  # here, not at the top: reviewers imports this module

    login = signed_in_login(root)
    if login is None:
        return NOT_A_VERDICT_AUTHOR.format(who="unknown")
    if login in reviewers.verdict_authors(Path(root)):
        return None
    return NOT_A_VERDICT_AUTHOR.format(who="not a verdict author")


def conductor_lease_held(root: Path, session: str) -> str | None:
    """Brief #2439 answer 4 (ADR-1014): `lease held by <holder> until <time>` while a valid lease
    of another session is on the plan issue, the same name included; None when it is free, this
    session's own or off (`[flow] plan_issue` unset). A lease that cannot be read stops no start:
    the started conductor's first step takes it, and a refusal ends that conductor."""
    import conductor  # here, not at the top: conductor imports this module

    try:
        issue = conductor.plan_issue(root)
        if issue is None:
            return None
        comments = conductor.plan_comments(conductor.session.repo_name(root), issue)
        authors = conductor.verdict_authors(root)
    except CheckError:
        return None
    holder = conductor.lease_holder(comments, authors, datetime.now(UTC))
    if holder is None or conductor.owns(conductor.lease_comment(comments, authors), session, root):
        return None
    return f"lease held by {holder[0]} until {conductor.stamp_of(holder[1])}"


def run(name: str, fn: Callable[[], int]) -> int:
    try:
        return fn()
    except CheckError as exc:
        print(f"FAIL {name}: {exc}")
        return 1


def base_context(root: Path, name: str, cli_base: str | None) -> str | None:
    """Merge base for diff checks, or None (with a notice) when no base is available."""
    base = resolve_base(root, cli_base)
    if base is None:
        print(f"{name}: no base ref available outside CI; skipped")
        return None
    return merge_base(root, base)


def base_arg(argv: Sequence[str] | None) -> str | None:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--base" in args:
        i = args.index("--base")
        if i + 1 >= len(args):
            raise CheckError("--base needs a value")
        return args[i + 1]
    return None


# --- the protected classes a chat yes never lifts (brief #2611, ADR-1063) ----------------------
# Read by the steward's ask (`steward_owner.lift_place`) and by the merge (`merge_cleared.py`'s
# holds), so the two never judge one pull request apart. GitHub refuses the merger's token a merge
# that changes a workflow without the workflow permission (verify): the owner merges it by hand.

CHAT_UNLIFTED = (".github/workflows/",)


def chat_unlifted(files: Sequence[dict]) -> str | None:
    """The first class of `CHAT_UNLIFTED` that FILES (GitHub's listing of a pull request) change,
    a file's old name read too, or None."""
    names = [str(f.get(key) or "") for f in files for key in ("filename", "previous_filename")]
    return next((k for k in CHAT_UNLIFTED if any(n.startswith(k) for n in names)), None)


# --- the router's workflow_run list (brief #285, ADR-0165) ------------------------------------
# `workflow_run` takes workflow names, not patterns, so the router names every workflow that holds
# a check of `required_checks`. The list is the one line `    workflows: [...]` under
# `  workflow_run:` of agk-route.yml; upgrade.py and init.py write it, and a project may add names.

ROUTER_WORKFLOW = ".github/workflows/agk-route.yml"

# SPEC-0066 rule 2 (brief #1583, ADR-0663): the project's own `agent` of `.claude/settings.json`,
# one line right after the opening brace, is read as the kit's (`project_keys` of the manifest).
PROJECT_SETTINGS = ".claude/settings.json"
PROJECT_AGENT = "steward"
AGENT_LINE = re.compile(rb'  "agent": ("(?:[^"\\\n]|\\.)*"),\n')


def project_agent(data: bytes) -> str | None:
    """The project's agent named on the line after DATA's opening brace, or None."""
    found = AGENT_LINE.match(data, 2) if data.startswith(b"{\n") else None
    return json.loads(found.group(1)) if found else None


# SPEC-0066 rule 3 (ADR-0663): the start hook that comes with the agent line, the first entry of
# `hooks`; like the agent line it is the project's, never in the kit's own copy.
HOOKS_OPEN = b'\n  "hooks": {\n'
START_HOOK = b"""    "SessionStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 \\"$CLAUDE_PROJECT_DIR\\"/.claude/hooks/branch_check.py",
            "timeout": 10
          }
        ]
      }
    ],
"""


def without_agent(rel: str, data: bytes) -> bytes:
    """DATA without the project's agent line and start hook when REL is the project's settings."""
    if rel != PROJECT_SETTINGS or not data.startswith(b"{\n"):
        return data
    found = AGENT_LINE.match(data, 2)
    data = data[:2] + data[found.end() :] if found else data
    at = data.find(HOOKS_OPEN) + len(HOOKS_OPEN)
    if at >= len(HOOKS_OPEN) and data.startswith(START_HOOK, at):
        data = data[:at] + data[at + len(START_HOOK) :]
    return data


def with_agent(data: bytes, name: str) -> bytes:
    """The settings DATA with NAME as its one agent line, right after the opening brace, and the
    start hook as the first entry of `hooks`."""
    base = without_agent(PROJECT_SETTINGS, data)
    base = base[:2] + f'  "agent": {json.dumps(name)},\n'.encode() + base[2:]
    at = base.find(HOOKS_OPEN) + len(HOOKS_OPEN)
    return base[:at] + START_HOOK + base[at:] if at >= len(HOOKS_OPEN) else base


def starts_unnamed(text: str) -> bool:
    """True when the script TEXT starts `claude` and never passes `--agent` (ADR-0662)."""
    return re.search(r"(?<![\w./-])claude[ \t]", text) is not None and "--agent" not in text


TRIGGER = re.compile(r"^  workflow_run:[ \t]*(#.*)?$")
LIST_LINE = re.compile(r"^(    workflows:[ \t]*)\[(.*)\]([ \t]*(#.*)?)$")
PLAIN = re.compile(r"^[A-Za-z0-9_./()-]+(?: +[A-Za-z0-9_./()-]+)*$")


def list_line(lines: list[str]) -> int | None:
    """The index of the `workflows:` line of `workflow_run`, or None."""
    for i, line in enumerate(lines):
        if TRIGGER.match(line):
            for j in range(i + 1, len(lines)):
                text = lines[j]
                if text.strip() == "" or text.lstrip().startswith("#"):
                    continue
                if not text.startswith("    "):
                    return None
                if LIST_LINE.match(text):
                    return j
            return None
    return None


def parse_flow(inner: str) -> list[str] | None:
    """The names of a one-line YAML flow list's inside; None when it is not one this reads."""
    names: list[str] = []
    rest = inner.strip()
    while rest:
        if rest[0] in "\"'":
            quote = rest[0]
            end = rest.find(quote, 1)
            if end < 0:
                return None
            names.append(rest[1:end])
            rest = rest[end + 1 :].lstrip()
        else:
            cut = rest.find(",")
            value = (rest if cut < 0 else rest[:cut]).strip()
            if not value or any(c in value for c in "[]{}\"'#"):
                return None
            names.append(value)
            rest = "" if cut < 0 else rest[cut:]
        if rest.startswith(","):
            rest = rest[1:].lstrip()
            if not rest:
                return None
        elif rest:
            return None
    return names


def flow_list(names: list[str]) -> str:
    """A one-line YAML flow list; a name YAML would misread is double-quoted."""
    shown = [n if PLAIN.match(n) else json.dumps(n) for n in names]
    return f"[{', '.join(shown)}]"


def router_names(text: str) -> list[str] | None:
    """The names of the router's `workflow_run` list, or None when the file has none."""
    lines = text.splitlines()
    index = list_line(lines)
    if index is None:
        return None
    match = LIST_LINE.match(lines[index])
    return parse_flow(match.group(2)) if match else None


def with_router_names(text: str, names: list[str]) -> str | None:
    """TEXT with its `workflow_run` list set to NAMES (only that line changes), or None."""
    if router_names(text) is None:
        return None
    lines = text.splitlines(keepends=True)
    index = list_line([ln.rstrip("\r\n") for ln in lines])
    if index is None:
        return None
    line = lines[index]
    body = line.rstrip("\r\n")
    match = LIST_LINE.match(body)
    if match is None:
        return None
    lines[index] = f"{match.group(1)}{flow_list(names)}{match.group(3)}{line[len(body) :]}"
    return "".join(lines)


def scalar(value: str) -> str:
    """A YAML scalar of one line: quotes removed, a trailing comment cut."""
    value = value.strip()
    if value[:1] in "\"'":
        end = value.find(value[0], 1)
        return value[1:end] if end > 0 else value[1:]
    return re.split(r"\s+#", value, maxsplit=1)[0].strip()


def jobs_of(lines: list[str]) -> set[str]:
    """The check names of a workflow's jobs: each job's `name:`, else its id. A name with an
    expression (`${{ }}`) is never a fixed check name and is left out."""
    names: set[str] = set()
    start = next((i for i, ln in enumerate(lines) if re.match(r"^jobs:\s*(#.*)?$", ln)), None)
    if start is None:
        return names
    job_indent: int | None = None
    current: str | None = None
    child_indent: int | None = None
    named = False

    def close() -> None:
        if current is not None and not named:
            names.add(current)

    for line in lines[start + 1 :]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        if indent == 0:
            break
        if job_indent is None:
            job_indent = indent
        if indent == job_indent:
            close()
            match = re.match(r"^\s*([A-Za-z_][\w-]*):\s*(#.*)?$", line)
            current, child_indent, named = (match.group(1) if match else None), None, False
            continue
        if current is None or indent < job_indent:
            continue
        if child_indent is None:
            child_indent = indent
        if indent == child_indent:
            match = re.match(r"^\s*name:\s*(.+)$", line)
            if match:
                value = scalar(match.group(1))
                named = True
                if value and "${{" not in value:
                    names.add(value)
    close()
    return names


def workflow_checks(root: Path) -> dict[str, set[str]]:
    """Workflow name -> the check names of its jobs, for each file of .github/workflows but the
    router's own. A workflow without a top-level `name:` is named by its path (verify)."""
    folder = root / ".github" / "workflows"
    out: dict[str, set[str]] = {}
    if not folder.is_dir():
        return out
    for path in sorted([*folder.glob("*.yml"), *folder.glob("*.yaml")]):
        rel = f".github/workflows/{path.name}"
        if rel == ROUTER_WORKFLOW or not path.is_file():
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        name = next(
            (scalar(m.group(1)) for ln in lines if (m := re.match(r"^name:\s*(.+)$", ln))), ""
        )
        out.setdefault(name or rel, set()).update(jobs_of(lines))
    return out


def router_wanted(root: Path, required: list[str], present: list[str]) -> list[str]:
    """PRESENT (the kit's names first, then any a project added), then each other workflow that
    holds a check of REQUIRED, sorted."""
    wanted = set(required)
    extra = sorted(
        name
        for name, checks in workflow_checks(root).items()
        if checks & wanted and name not in present
    )
    return [*dict.fromkeys(present), *extra]


# --- the `Who:` line of AGK's comments (brief #1289, ADR-0546) ---------------------------------
# A marker, not a rule: the owner and every AGK session post as one login, so each comment the
# kit posts ends with one last line `Who: AGK` (or `Who: AGK <role>`), and a relayed owner
# decision with `Who: ProductOwner`. No check, guard, router or merge step requires or reads it;
# a first line is never changed, so every parser of a first line reads a body as before.
WHO_LINE = re.compile(r"Who: \S[^\n]*")
COMMENT_ENDPOINT = re.compile(r"(?:^|/)issues/(?:[1-9]\d*/comments|comments/[1-9]\d*)$")
FIELD_FLAGS = ("-f", "-F", "--field", "--raw-field")
FILE_FIELD_FLAGS = ("-F", "--field")  # the flags whose `@` value gh reads from a file
WHO_FOOTER = re.compile(r"\n+---\n_Generated by \[Claude Code\]\([^)\n]*\)_\s*$")


def with_who(body: str, who: str = "AGK", role: str | None = None) -> str:
    """BODY with one last line `Who: <who>[ <role>]`, unless it already ends with a `Who:` line
    (before the runtime's `Generated by` footer, when one is there)."""
    lines = [x for x in WHO_FOOTER.sub("", body).splitlines() if x.strip()]
    if lines and WHO_LINE.fullmatch(lines[-1].strip()):
        return body
    mark = f"Who: {who} {role}" if role else f"Who: {who}"
    text = body.rstrip()
    return f"{text}\n\n{mark}" if text else mark


def without_who(body: str) -> str:
    """BODY without its last `Who:` line and the blank lines before it; else BODY unchanged."""
    lines = body.rstrip().splitlines()
    if lines and WHO_LINE.fullmatch(lines[-1].strip()):
        return "\n".join(lines[:-1]).rstrip()
    return body


def who_fields(endpoint: str, method: str, fields, role: str | None = None) -> list[str]:
    """The `gh api` FIELDS with the `body=` of a comment write (a POST to `issues/<n>/comments`
    or a PATCH of `issues/comments/<id>`) passed through `with_who`; any other call unchanged:
    labels, issue bodies, statuses and merges are not marked. A `body=@...` after `-F` or `--field`
    is read from a file by `gh` and is left unchanged (ADR-0574)."""
    out = list(fields)
    if method.upper() not in ("POST", "PATCH") or not COMMENT_ENDPOINT.search(endpoint):
        return out
    for i in range(1, len(out)):
        if out[i - 1] in FIELD_FLAGS and out[i].startswith("body="):
            if out[i - 1] in FILE_FIELD_FLAGS and out[i].startswith("body=@"):
                continue  # gh reads the body from a file; its Who line is the poster's (ADR-0574)
            out[i] = "body=" + with_who(out[i][len("body=") :], role=role)
    return out


def who_argv(argv, role: str | None = None) -> list[str]:
    """`who_fields` for one `gh api` argument list of the form `[--method M] <endpoint> fields...`;
    a call without `--method` that sends fields is a POST, as `gh api` makes it."""
    args = list(argv)
    method = args[args.index("--method") + 1] if "--method" in args[:-1] else "POST"
    for i, arg in enumerate(args):
        if COMMENT_ENDPOINT.search(arg) and not arg.startswith("body="):
            return [*args[: i + 1], *who_fields(arg, method, args[i + 1 :], role)]
    return args


LOCAL_RULES = ".claude/settings.local.json"  # ADR-0612 decision 4: uncommitted, this machine's


def local_rules(kit_root: Path) -> bytes | None:
    """The plugin's permission rules naming this machine's plugin folder (ADR-0612 decision 4),
    written by `upgrade.py --clean-repo` and by `init.py --layout plugin` (brief #2218)."""
    try:
        data = json.loads((kit_root / ".claude" / "settings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    folder = (kit_root / "scripts" / "agk").as_posix() + "/"
    rules = {
        kind: [r.replace("scripts/agk/", folder) if r.startswith("Bash(") else r for r in rows]
        for kind, rows in (data.get("permissions") or {}).items()
        if isinstance(rows, list)
    }
    return (json.dumps({"permissions": rules}, indent=2) + "\n").encode("utf-8")


SETTINGS_FILES = (".claude/settings.json", LOCAL_RULES)


def claude_path(path: str) -> str:
    """An absolute path in the form of a Claude Code permission rule, `//` then the path with
    forward slashes; a Windows drive as `//c/...` (verify: the absolute form on Windows)."""
    text = path.replace("\\", "/")
    if re.match(r"[A-Za-z]:/", text):
        return f"//{text[0].lower()}{text[2:]}"
    return "/" + text if text.startswith("/") else "//" + text


def scratch_rules() -> list[str]:
    """The `Edit` and `Write` allow rules of this machine's scratch folders (`agk-*` in the temp
    folder, read by `realpath` as the conductor's guard reads it; brief #2525 answer 2)."""
    temp = claude_path(os.path.realpath(tempfile.gettempdir())).rstrip("/")
    return [f"Edit({temp}/agk-*/**)", f"Write({temp}/agk-*/**)"]


def read_settings(root: Path, name: str) -> tuple[dict | None, str | None]:
    """(the settings file's data, else None; a `warn:` line naming the file, else None). An absent
    or empty file is `{}`; a link, a folder, bad bytes or JSON that does not load is named by its
    setting, never its value (brief #2525 answers 3 and 5)."""
    path = root / name
    if path.is_symlink() or (path.exists() and not path.is_file()):
        return None, f"warn: {name} is not a regular file (setting: {name})"
    try:
        text = path.read_bytes().decode("utf-8-sig") if path.exists() else ""
    except (OSError, UnicodeDecodeError):
        return None, f"warn: {name} cannot be read as UTF-8 (setting: {name})"
    try:
        data = json.loads(text) if text.strip() else {}
    except json.JSONDecodeError as exc:
        where = f"line {exc.lineno} column {exc.colno}"
        return None, f"warn: {name} does not load: {where} (setting: {name})"
    if not isinstance(data, dict):
        return None, f"warn: {name} does not hold an object (setting: {name})"
    return data, None


def settings_problems(root: Path) -> list[str]:
    """One `warn:` line for each settings file of the checkout that Claude Code would not load."""
    return [line for name in SETTINGS_FILES if (line := read_settings(root, name)[1])]


def merge_scratch_rules(root: Path) -> str:
    """Add the missing scratch rules to the checkout's `.claude/settings.local.json`, keeping every
    other key and rule; a file that does not load is named and never written (Q-2525-2)."""
    data, problem = read_settings(root, LOCAL_RULES)
    if problem or data is None:
        return problem or ""
    rules = data.setdefault("permissions", {})
    allow = rules.setdefault("allow", []) if isinstance(rules, dict) else None
    if not isinstance(allow, list):
        return f"warn: {LOCAL_RULES} permissions are not a list (setting: {LOCAL_RULES})"
    missing = [rule for rule in scratch_rules() if rule not in allow]
    if not missing:
        return "local rules: present"
    allow.extend(missing)
    path = root / LOCAL_RULES
    spare = path.with_name(f"{path.name}.{os.getpid()}.tmp")  # two starts at once: replace
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        spare.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(spare, path)
    except OSError:  # a failed write never stops the start (ADR-1030 decision 3)
        spare.unlink(missing_ok=True)
        return f"warn: {LOCAL_RULES} cannot be written (setting: {LOCAL_RULES})"
    return f"local rules: added {len(missing)} (scratch folder)"
