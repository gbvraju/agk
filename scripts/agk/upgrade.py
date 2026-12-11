# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""agk upgrade (SPEC-0008): bring an init or adopt target from kit version X to this kit.

Kit-only (never installed): run it from the kit checkout or the plugin root, as init.py and
adopt.py. Standard library only; no network, no `git`, no commit. The target keeps no lock file: the
installed version is `version` in `agk.toml`, and `kit/hashes.json` says what each file was at that
version, so a locally edited file is told from an outdated one. An edited file stops the whole run;
nothing is written. Files the user owns are never rewritten; only the `version = "..."` line of
`agk.toml` is set, as the last write.

    python3 scripts/agk/upgrade.py TARGET [--dry-run] [--write-adr [--date D]]
    python3 scripts/agk/upgrade.py TARGET --next-steps [--brief N|none] [--issues FILE] [--date D]

`--write-adr` (brief #1222, ADR-0521), after a written upgrade that changed anything, writes the
upgrade's ADR `docs/adr/<next>-upgrade-agk-to-<version>.md`: every field and section that
`check_adrs.py` requires, the protected classes the upgrade changed, Status Proposed, the
`Requirements:` line `REQ-001` (protected paths change only with an ADR). An ADR already titled for
this upgrade's version is kept; an upgrade with no change writes none; with `--dry-run` it names
the file and writes nothing.

`--next-steps` (brief #273), once the upgrade is written and the person wrote its ADR (titled
`Upgrade agk from X to Y`, with a `Requirements:` line), prints the commit message and a pull
request body that passed the target's body check (`pr_body.py`); it writes only that body, in the
target's git directory.

`--clean-repo [--rehearsal] [--write]` (SPEC-0071 rule 8, brief #1456, ADR-0614) moves an installed
local-mode project to the clean layout: see `clean_main`. The kept files the kit wrote and the
person left unchanged are rewritten to the clean form (brief #1684, ADR-0701). It refuses, naming
the setting, outside `execution = "local"`, in personal mode, until the rehearsal's proof is
written (rule 11) unless `--rehearsal` (`rehearsal.py check`, brief #1459, ADR-0617), and when the
project's version has no row of the table or is not this kit's. A dry run is the default;
`--write` makes one new branch with `git switch -c` and commits nothing.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import tomllib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from adopt import ABSENT_AS_BLOCK, MARKERS, block_of
from check_release import opt_ins
from common import (
    LOCAL_RULES,
    PROJECT_AGENT,
    PROJECT_SETTINGS,
    REQ_ID,
    ROUTER_WORKFLOW,
    CheckError,
    block_source,
    experimental_enabled,
    installed_version,
    lf,
    local_rules,
    matches,
    option_pairs,
    project_agent,
    read_list,
    required_checks,
    router_names,
    router_wanted,
    starts_unnamed,
    with_agent,
    with_router_names,
    without_agent,
)
from init import (
    CREATE_ONLY,
    DATE_RE,
    MANIFEST,
    Refusal,
    check_interpreter,
    passes_symlink,
    path_class,
    render,
    slug,
)
from init import KIT_ROOT as KIT_ROOT  # noqa: PLC0414 - tests point it at an older kit fixture

USAGE = (
    "usage: upgrade.py TARGET [--dry-run] [--write-adr [--date D]] | "
    "TARGET --next-steps [--brief N|none] [--issues FILE] [--date D] | "
    "TARGET --clean-repo [--rehearsal] [--write]"
)
NEXT_FLAGS = ("--brief", "--issues", "--date")
UPGRADE_TITLE = re.compile(r"^# ADR-(\d{4}): Upgrade agk from (\S+) to (\S+)\s*$")
ADR_FILE = re.compile(r"^(\d{4})-[a-z0-9][a-z0-9-]*\.md$")  # check_adrs.py's file name
ADR_REQUIREMENT = "REQ-001"  # protected paths change only with an ADR (every install's list)
TABLE = "kit/hashes.json"
CHANGELOG = "CHANGELOG.md"  # the kit's own, read for the opt-in features of the newer releases
KIT_ONLY = ("kit/", "tests/kit_dev/")
KIT_ONLY_FILES = ("scripts/agk/init.py", "scripts/agk/adopt.py")
LINE_TEMPLATES = ("config/protected-paths.txt", "config/neutrality.txt")
GENERATOR = "scripts/agk/reviewers.py"
CODEOWNERS_COMMAND = "python3 scripts/agk/reviewers.py --codeowners --write"
# Brief 236: the root pyproject.toml installs as nothing, so a host that runs `pip install .` at the
# root succeeds. The same two tables are in kit/templates/pyproject.toml (a test compares them).
INSTALLS_AS_NOTHING = (
    '[build-system]\nrequires = ["setuptools>=61"]\nbuild-backend = "setuptools.build_meta"\n'
    "\n[tool.setuptools]\npackages = []\n"
)
PYPROJECT_DETAIL = (
    " (adds [build-system] and [tool.setuptools] packages = []; no other line changes)"
)
LEGACY_NOTE = (
    "legacy-stamp pyproject.toml [tool.agk]: obsolete after this upgrade; "
    "remove it in your own change"
)
FIX = (
    "fix: restore the kit's copy of each edited file by hand, or move the edit out of the vendored "
    "file, then run again"
)
# Brief #390: an init project's own make targets go to project.mk, which the kit's Makefile
# includes and the kit never installs, lists, hashes or writes. Brief #1155 (ADR-0491): the moved
# targets stay protected where Makefile is.
PROJECT_MK_FIX = (
    "fix: move the project's own make targets from Makefile to project.mk, which the kit's "
    "Makefile includes and an upgrade never writes, and, where Makefile is protected, add "
    "project.mk to config/protected-paths.txt and config/reviewers.yaml in the same pull "
    "request, then run again"
)


@dataclass
class Item:
    rel: str
    action: str
    detail: str = ""
    content: bytes | None = None
    delete: bool = False  # an unmodified kit file the new kit no longer ships (ADR-0031)


@dataclass
class Plan:
    version: str
    kit_version: str
    mode: str
    items: list[Item] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    entries: list[str] = field(default_factory=list)
    legacy: bool = False  # the stamp is [tool.agk] in pyproject.toml; agk.toml is created, last

    @property
    def writes(self) -> list[Item]:
        return [i for i in self.items if i.action in ("create", "replace")]

    @property
    def deletions(self) -> list[Item]:
        return [i for i in self.items if i.delete]

    @property
    def stamp(self) -> bool:
        """True when the version line of an existing agk.toml is to be set."""
        return not self.legacy and self.version != self.kit_version

    @property
    def conflicts(self) -> list[Item]:
        return [i for i in self.items if i.action == "conflict"]


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def version_key(text: str) -> tuple[int, ...]:
    parts = text.split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        raise ValueError(text)
    return tuple(int(p) for p in parts)


def legacy_stamp(target: Path) -> dict | None:
    """The `[tool.agk]` table of pyproject.toml when it carries a version (kits 0.1.0 and 0.2.0)."""
    path = target / "pyproject.toml"
    if not path.is_file():
        return None
    try:
        table = tomllib.loads(path.read_text(encoding="utf-8")).get("tool", {}).get("agk")
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    return table if isinstance(table, dict) and isinstance(table.get("version"), str) else None


def read_stamp(target: Path) -> tuple[str, str, dict | None]:
    """(version, mode, legacy stamp). Without agk.toml a `[tool.agk]` version means mode init."""
    path = target / "agk.toml"
    version = installed_version(target)
    if not path.is_file():
        stamp = legacy_stamp(target)
        if version is None or stamp is None:
            raise Refusal(
                "agk.toml is missing and pyproject.toml has no [tool.agk] version "
                "(path class agk.toml)"
            )
        return version, "init", stamp
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        raise Refusal("agk.toml is not readable TOML (path class agk.toml)") from None
    mode = data.get("mode")
    if version is None:
        raise Refusal("agk.toml has no version (path class agk.toml)")
    if mode not in ("init", "adopt"):
        raise Refusal("mode in agk.toml is not init or adopt (path class agk.toml)")
    return version, mode, None


def legacy_agk_toml(target: Path, kit_root: Path, manifest: dict, stamp: dict) -> bytes:
    """agk.toml from the kit's template: the stamp's installed and default_branch, kit version."""
    installed = stamp.get("installed")
    if not (isinstance(installed, str) and DATE_RE.match(installed)):
        installed = datetime.now(UTC).date().isoformat()
    branch = stamp.get("default_branch")
    variables = {
        "project": slug(target.name),
        "date": installed,
        "kit_version": str(manifest["kit_version"]),
        "default_branch": branch if isinstance(branch, str) and branch else "main",
    }
    src = manifest["templates"]["agk.toml"]
    return render((kit_root / src).read_text(encoding="utf-8"), variables, src).encode("utf-8")


def locate(text: str, style: str) -> tuple[str, int, int, list[str]]:
    """("none"|"broken"|"ok", begin line, end line, lines) for the agk markers of a file."""
    begin, end = MARKERS[style]
    lines = text.splitlines(keepends=True)
    begins = [i for i, ln in enumerate(lines) if ln.rstrip("\r\n") == begin]
    ends = [i for i, ln in enumerate(lines) if ln.rstrip("\r\n") == end]
    if not begins and not ends:
        return "none", -1, -1, lines
    if len(begins) != 1 or len(ends) != 1 or ends[0] < begins[0]:
        return "broken", -1, -1, lines
    return "ok", begins[0], ends[0], lines


def installed_set(
    manifest: dict, mode: str, experimental: bool = False
) -> tuple[list[str], dict[str, str]]:
    """(whole-file paths the installer for `mode` writes, marked blocks: those of an adopt install,
    and the extendable files of an init install)."""
    listed = [*manifest["verbatim"], *(manifest.get("experimental", []) if experimental else [])]
    verbatim = [p for p in listed if not p.startswith(KIT_ONLY) and p not in KIT_ONLY_FILES]
    if mode == "init":
        # an extendable file (brief #269) is compared and replaced only inside its block
        ext = {p: s for p, s in (manifest.get("extendable") or {}).items() if p in verbatim}
        return sorted(set(verbatim) - set(ext)), dict(sorted(ext.items()))
    spec = manifest["adopt"]
    rendered = set(manifest.get("rendered") or [])
    blocks = {p: s for p, s in spec["blocks"].items() if p not in rendered}
    whole = set(verbatim) - set(spec["skip"]) - set(spec["blocks"])
    return sorted(whole), dict(sorted(blocks.items()))


def whole_file(target: Path, rel: str, new: bytes, old: set[str], entries: list[str]) -> Item:
    path = target / rel
    cls = path_class(rel, entries)
    if not path.exists() and not path.is_symlink():
        return Item(rel, "deleted-locally") if old else Item(rel, "create", content=new)
    if not path.is_file():
        return Item(rel, "conflict", f" (path class {cls}: not a file)")
    data = lf(path.read_bytes())  # a Windows checkout is CRLF; the release rows are LF
    if data == new:
        return Item(rel, "unchanged")
    if digest(data) in old:
        return Item(rel, "replace", content=new)
    return Item(rel, "conflict", f" (path class {cls}: differs from every released copy)")


ADAPTERS = ("scripts/start-session-local.sh", "scripts/start-session-windows.ps1")
AGENT_REFUSED = (
    "agent not written to .claude/settings.json: a launch adapter starts claude without --agent "
    "(setting: [flow] launch_adapter; SPEC-0066 rule 11)"
)


def settings_file(target: Path, new: bytes, old: set[str], entries: list[str]) -> Item:
    """The project's settings (SPEC-0066 rule 2, ADR-0663): compared without its agent line, then
    written as the kit's with the project's agent, or the steward when it names none."""
    rel = PROJECT_SETTINGS
    path = target / rel
    if not path.is_file() or path.is_symlink():
        item = whole_file(target, rel, new, old, entries)
        if item.action == "create":
            item.content = with_agent(new, PROJECT_AGENT)
        return item
    data = lf(path.read_bytes())
    base, agent = without_agent(rel, data), project_agent(data)
    if base != new and digest(base) not in old:
        cls = path_class(rel, entries)
        return Item(rel, "conflict", f" (path class {cls}: differs from every released copy)")
    content = with_agent(new, agent or PROJECT_AGENT)
    kept = f" (agent kept: {agent}; setting: agent)" if agent not in (None, PROJECT_AGENT) else ""
    return Item(rel, "unchanged" if content == data else "replace", kept, content=content)


def agent_refusal(target: Path, plan: Plan) -> None:
    """SPEC-0066 rule 11: while an adapter the project keeps, or one `[flow] launch_adapter` names,
    starts claude without `--agent`, the settings get no agent line they did not hold."""
    found = {i.rel: i for i in plan.items}
    item = found.get(PROJECT_SETTINGS)
    if item is None or item.content is None:
        return
    try:
        flow = tomllib.loads((target / "agk.toml").read_text(encoding="utf-8")).get("flow")
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        flow = None
    adapter = flow.get("launch_adapter") if isinstance(flow, dict) else None
    words = adapter.split() if isinstance(adapter, str) else []
    named = [w for w in words if "/" in w or "\\" in w]
    texts = []
    for rel in sorted({*ADAPTERS, *named}):
        mine = found.get(rel)
        if mine is not None and mine.action in ("create", "replace") and mine.content:
            texts.append(mine.content.decode("utf-8", "replace"))
        elif (target / rel).is_file():
            texts.append((target / rel).read_text(encoding="utf-8", errors="replace"))
    if not any(starts_unnamed(t) for t in texts):
        return
    path = target / PROJECT_SETTINGS
    data = lf(path.read_bytes()) if path.is_file() and not path.is_symlink() else b""
    if project_agent(data) is None:
        item.content = without_agent(PROJECT_SETTINGS, item.content)
        item.action = "unchanged" if item.content == data else item.action
        plan.notes.append(AGENT_REFUSED)


# Brief #1814, ADR-0755: a retired `[testing]` key the project still sets is named before its pull
# request; the upgrade never writes a project's `[testing]` keys (Q-F10-4).
RETIRED_KEY_NOTE = (
    "retired-key agk.toml testing.every_script_tests (ADR-0755): list its files in "
    "testing.whole_tests before this upgrade merges"
)
ROUTER_NOTE = (
    "router-workflows none added (setting: required_checks in agk.toml is not a list of names)"
)


def target_required(target: Path) -> list[str] | None:
    """`required_checks` of the target, or None when the setting is not a list of names."""
    try:
        return required_checks(target)
    except (CheckError, OSError, UnicodeDecodeError, ValueError):
        return None


def router_file(
    target: Path, new: bytes, old: set[str], entries: list[str], required: list[str] | None
) -> Item:
    """The router (brief #285): a whole file whose `workflow_run` list is the project's.

    The target's file is compared, as `whole_file` does, with its list read as the kit's; the
    file written is the kit's with the list of `router_wanted`: the kit's names, the names the
    target already lists, then each workflow of the target that holds a check of REQUIRED.
    """
    rel = ROUTER_WORKFLOW
    path = target / rel
    try:
        kit_text = new.decode("utf-8")
    except UnicodeDecodeError:
        return whole_file(target, rel, new, old, entries)
    base = router_names(kit_text)
    if base is None:
        return whole_file(target, rel, new, old, entries)
    if not path.is_file() or path.is_symlink():
        item = whole_file(target, rel, new, old, entries)
        if item.action == "create":
            names = router_wanted(target, required or [], base)
            item.content = (with_router_names(kit_text, names) or kit_text).encode("utf-8")
        return item
    data = lf(path.read_bytes())
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return whole_file(target, rel, new, old, entries)
    present = router_names(text)
    if present is None:
        return whole_file(target, rel, new, old, entries)
    normal = (with_router_names(text, base) or "").encode("utf-8")
    if normal != new and digest(normal) not in old and digest(data) not in old:
        cls = path_class(rel, entries)
        return Item(rel, "conflict", f" (path class {cls}: differs from every released copy)")
    names = router_wanted(target, required or [], [*base, *(n for n in present if n not in base)])
    content = (with_router_names(kit_text, names) or kit_text).encode("utf-8")
    added = len(names) - len(base)
    detail = f" (router workflows added: {added})" if added else ""
    if content == data:
        return Item(rel, "unchanged", detail)
    return Item(rel, "replace", detail, content=content)


def kept_detail(count: int) -> str:
    """The one report of a file's project lines (brief #269 answer 2)."""
    return f" (project lines kept: {count})" if count else ""


def migrate(rel: str, style: str, body: str, text: str, released: set[str], cls: str) -> Item:
    """An extendable file without markers (brief #269 answer 3).

    When the file begins with the kit's lines of the installed release (a prefix whose digest is in
    RELEASED) and only the project's lines follow, the block is written around the kit's present
    lines and the project's lines are kept after it, byte for byte. Anything else is a conflict.
    """
    lines = text.splitlines(keepends=True)
    for count in range(len(lines), 0, -1):
        head = "".join(lines[:count]).encode("utf-8")
        if digest(head) in released or digest(head.rstrip(b"\n") + b"\n") in released:
            rest = lines[count:]
            more = f"; project lines kept: {len(rest)}" if rest else ""
            content = (block_of(style, body) + "".join(rest)).encode("utf-8")
            return Item(rel, "replace", f" (agk block added{more})", content=content)
    return Item(rel, "conflict", f" (path class {cls}: differs from every released copy)")


def block_file(
    target: Path,
    rel: str,
    style: str,
    body: str,
    old: set[str],
    entries: list[str],
    released: set[str] | None = None,
) -> Item:
    """A marked block. RELEASED is given for an extendable file (brief #269): the digests of the
    installed release's kit lines, as a whole file or a block, used to migrate a file without
    markers; the lines outside its block are the project's and are counted in the report."""
    path = target / rel
    cls = path_class(rel, entries)
    whole = body.rstrip("\n") + "\n"
    if not path.exists() and not path.is_symlink():
        if old:
            return Item(rel, "deleted-locally")
        content = block_of(style, body) if rel in ABSENT_AS_BLOCK else whole
        return Item(rel, "create", content=content.encode("utf-8"))
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return Item(rel, "conflict", f" (path class {cls}: not readable as text)")
    state, begin, end, lines = locate(text, style)
    if state == "broken":
        return Item(rel, "conflict", f" (path class {cls}: broken or duplicated agk block)")
    if state == "none":
        if released:
            return migrate(rel, style, body, text, released, cls)
        # adopt writes a whole file, without markers, when the file did not exist
        if rel in ABSENT_AS_BLOCK:
            if not old:  # a block no release has shipped yet: add it, as adopt does
                sep = "" if text == "" or text.endswith("\n") else "\n"
                return Item(
                    rel,
                    "replace",
                    " (agk block added)",
                    content=(text + sep + block_of(style, body)).encode("utf-8"),
                )
            return Item(rel, "conflict", f" (path class {cls}: marked block, no agk markers)")
        if text == whole:
            return Item(rel, "unchanged")
        if digest(text.rstrip("\n").encode() + b"\n") in old:
            return Item(rel, "replace", content=whole.encode("utf-8"))
        return Item(rel, "conflict", f" (path class {cls}: marked block, no agk markers)")
    inner = "".join(lines[begin + 1 : end])
    kept = kept_detail(len(lines) - (end - begin + 1)) if released is not None else ""
    if inner == whole:
        return Item(rel, "unchanged", kept)
    if digest(inner.encode("utf-8")) in old:
        fresh = "".join([*lines[: begin + 1], whole, *lines[end:]])
        return Item(rel, "replace", kept, content=fresh.encode("utf-8"))
    return Item(rel, "conflict", f" (path class {cls}: marked block, agk block differs)")


def history(table: dict) -> dict[str, set[str]]:
    """Path -> every hash the table lists for it in any release (every copy the kit shipped)."""
    seen: dict[str, set[str]] = {}
    for row in table.get("releases", {}).values():
        for rel, hashes in row.get("verbatim", {}).items():
            seen.setdefault(rel, set()).update(hashes)
    return seen


def removed_item(
    target: Path, rel: str, seen: dict[str, set[str]], optional: set[str], kept: set[str]
) -> Item:
    """A path the row of the installed version lists and the present manifest does not.

    Deleted only when it is a regular file whose bytes equal a copy the kit once shipped at that
    path; a modified file, a file the project owns, a symlink and an optional file are kept.
    """
    path = target / rel
    if rel in optional:
        return Item(rel, "removed-in-kit", " (optional file, kept)")
    if rel in kept:
        return Item(rel, "removed-in-kit", " (kept: left to the project in adopt mode)")
    if path.is_symlink() or not path.is_file() or passes_symlink(target, rel):
        return Item(rel, "removed-in-kit", " (not a regular file, kept)")
    try:
        data = lf(path.read_bytes())
    except OSError:
        return Item(rel, "removed-in-kit", " (not readable, kept)")
    if digest(data) in seen.get(rel, set()):
        return Item(rel, "removed-in-kit", " (unmodified, deleted)", delete=True)
    return Item(rel, "removed-in-kit", " (modified, kept)")


def template_notes(target: Path, kit_root: Path, templates: dict[str, str], row: dict) -> list[str]:
    notes = []
    for dest, src in sorted(templates.items()):
        source = lf((kit_root / src).read_bytes())
        if digest(source) in row["templates"].get(src, []):
            continue
        notes.append(f"template-changed {dest} ({src})")
        text = source.decode("utf-8")
        have = target / dest
        if dest in LINE_TEMPLATES:
            mine = read_list(have.read_text(encoding="utf-8")) if have.is_file() else []
            for line in read_list(text):
                if "{{" not in line and line not in mine:
                    notes.append(f"template-line {dest} {line}")
        if dest == "agk.toml" and have.is_file():
            keys = set(tomllib.loads(have.read_text(encoding="utf-8")))
            for line in text.split("\n[", 1)[0].splitlines():
                match = re.match(r"^([A-Za-z_][\w-]*)\s*=\s*(.*)$", line)
                if match and match.group(1) not in keys:
                    notes.append(f"template-key {dest} {match.group(1)} = {match.group(2)}")
    return notes


def absent_templates(
    target: Path, kit_root: Path, manifest: dict, templates: dict[str, str]
) -> list[Item]:
    """Every create-only template that is absent from the target (rule of init and adopt).

    Created only when absent, never compared and never overwritten: a file that exists, with any
    content, is left alone and not listed. A symlink or a non-file at the path stops the run.
    """
    items: list[Item] = []
    variables: dict[str, str] | None = None
    for rel in CREATE_ONLY:
        src = templates.get(rel)
        path = target / rel
        if src is None:
            continue
        if path.is_symlink():
            items.append(Item(rel, "conflict", " (not a regular file: symlink)"))
        elif path.exists():
            if not path.is_file():
                items.append(Item(rel, "conflict", " (not a regular file)"))
        else:
            if variables is None:
                variables = template_variables(target, manifest)
            text = render((kit_root / src).read_text(encoding="utf-8"), variables, src)
            items.append(Item(rel, "create", " (absent)", content=text.encode("utf-8")))
    return items


def template_project(table: object) -> bool:
    """True when the `[project]` table is still the one the template rendered: the keys `name`,
    `version`, `requires-python` and `dependencies` and no others, `version = "0.0.0"` and
    `dependencies = []`. Any other table may build a real package, which `packages = []` would
    empty without an error."""
    return (
        isinstance(table, dict)
        and set(table) == {"name", "version", "requires-python", "dependencies"}
        and table["version"] == "0.0.0"
        and table["dependencies"] == []
    )


def pyproject_fix(target: Path, mode: str) -> tuple[Item | None, str | None]:
    """The root pyproject.toml of an init install, made installable as nothing (brief 236).

    After init the file belongs to the project, so it is never rewritten: the two tables are
    appended when the file has a `[project]` table that is still the template's (`template_project`)
    and neither a `[build-system]` table nor a `[tool.setuptools]` table, and every existing byte
    stays; a `[project]` table of the project's own is left alone with a note (it may build a real
    package). A file with one of the tables is left
    alone and a note says so when it has only one of them; a file that is not valid TOML, a symlink,
    the pyproject.toml of an adopted project (the project's own) and the one that still holds the
    legacy `[tool.agk]` stamp (never written, Q-K3-71; the project removes it in its own change)
    are left alone."""
    path = target / "pyproject.toml"
    if mode != "init" or path.is_symlink() or not path.is_file():
        return None, None
    try:
        raw = path.read_bytes()
        data = tomllib.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None, None
    if "project" not in data or "agk" in (data.get("tool") or {}):
        return None, None  # no [project]; or the legacy [tool.agk] stamp is still there (Q-K3-71)
    has_build = "build-system" in data
    has_setuptools = "setuptools" in (data.get("tool") or {})
    if has_build and has_setuptools:
        return None, None
    if has_build or has_setuptools:
        have = "[build-system]" if has_build else "[tool.setuptools]"
        return None, f"pyproject-unchanged pyproject.toml has {have} already; left as it is"
    if not template_project(data["project"]):
        return None, (
            "pyproject-unchanged pyproject.toml the [project] table is the project's own; add "
            "[build-system] and [tool.setuptools] packages = [] only if it builds no package"
        )
    newline = "\r\n" if b"\r\n" in raw else "\n"
    tables = INSTALLS_AS_NOTHING.replace("\n", newline)
    gap = b"" if not raw or raw.endswith(newline.encode()) else newline.encode()
    separator = newline.encode() if raw else b""
    content = raw + gap + separator + tables.encode("utf-8")
    return Item("pyproject.toml", "replace", PYPROJECT_DETAIL, content=content), None


def template_variables(target: Path, manifest: dict) -> dict[str, str]:
    """The variables of the templates: the stamp's date and default branch, else today and main."""
    data: dict = {}
    try:
        data = tomllib.loads((target / "agk.toml").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        pass
    installed, branch = data.get("installed"), data.get("default_branch")
    return {
        "project": slug(target.name),
        "date": installed
        if isinstance(installed, str) and DATE_RE.match(installed)
        else datetime.now(UTC).date().isoformat(),
        "kit_version": str(manifest["kit_version"]),
        "default_branch": branch if isinstance(branch, str) and branch else "main",
    }


def build_plan(target: Path, kit_root: Path) -> Plan:
    version, mode, legacy = read_stamp(target)
    manifest = json.loads((kit_root / MANIFEST).read_text(encoding="utf-8"))
    try:
        table = json.loads((kit_root / TABLE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Refusal(f"{TABLE} is missing or not JSON (path class {TABLE})") from None
    kit_version = str(manifest["kit_version"])
    if version_key(version) > version_key(kit_version):
        raise Refusal("version in agk.toml is newer than this kit (path class agk.toml)")
    row = table.get("releases", {}).get(version)
    if row is None:
        raise Refusal(f"version in agk.toml is not in the table (path class {TABLE})")
    listed = target / "config" / "protected-paths.txt"
    entries = read_list(listed.read_text(encoding="utf-8")) if listed.is_file() else []
    plan = Plan(version, kit_version, mode, entries=entries, legacy=legacy is not None)

    enabled = experimental_enabled(target)
    optional = set(manifest.get("experimental", []))
    whole, blocks = installed_set(manifest, mode, enabled)
    required = target_required(target)
    for rel in whole:
        new = lf((kit_root / rel).read_bytes())  # a CRLF plugin cache is written as LF
        old = set(row["verbatim"].get(rel, []))
        if rel in optional and not (target / rel).exists():
            old = set()  # opting in creates the file; it was never installed, so it is not deleted
        if rel == ROUTER_WORKFLOW:
            plan.items.append(router_file(target, new, old, entries, required))
        elif rel == PROJECT_SETTINGS:
            plan.items.append(settings_file(target, new, old, entries))
        else:
            plan.items.append(whole_file(target, rel, new, old, entries))
    extendable = set(manifest.get("extendable") or {})
    for rel, style in blocks.items():
        body = (kit_root / block_source(manifest, rel)).read_text(encoding="utf-8")
        old = set(row["blocks"].get(rel, []))
        released = old | set(row["verbatim"].get(rel, [])) if rel in extendable else None
        plan.items.append(block_file(target, rel, style, body, old, entries, released))
    current = set(manifest["verbatim"]) | (optional if enabled else set())
    seen = history(table)
    kept = (
        set(manifest["adopt"]["skip"]) | set(manifest["adopt"]["blocks"])
        if mode == "adopt"
        else set()
    )
    for rel in sorted(set(row["verbatim"]) - current):
        if (target / rel).exists() or (target / rel).is_symlink():
            plan.items.append(removed_item(target, rel, seen, optional, kept))
    plan.items.sort(key=lambda i: i.rel)

    templates = manifest["templates"] if mode == "init" else manifest["adopt"]["templates"]
    plan.items += absent_templates(target, kit_root, manifest, templates)
    fix, fix_note = pyproject_fix(target, mode) if legacy is None else (None, None)
    if fix is not None:
        plan.items.append(fix)
    plan.items.sort(key=lambda i: i.rel)
    plan.notes = [
        n
        for n in template_notes(target, kit_root, templates, row)
        if not any(n.startswith(f"template-changed {rel} ") for rel in CREATE_ONLY)
    ]
    if fix_note is not None:
        plan.notes.append(fix_note)
    if required is None and ROUTER_WORKFLOW in whole:
        plan.notes.append(ROUTER_NOTE)
    if retired_key_set(target):
        plan.notes.append(RETIRED_KEY_NOTE)
    if legacy is not None:
        plan.notes = [n for n in plan.notes if not n.startswith("template-changed agk.toml ")]
        plan.notes.insert(0, LEGACY_NOTE)
        content = legacy_agk_toml(target, kit_root, manifest, legacy)
        plan.items.append(Item("agk.toml", "create", content=content))
        plan.items.sort(key=lambda i: i.rel)
    agent_refusal(target, plan)
    for item in plan.writes:
        if passes_symlink(target, item.rel):
            raise Refusal(f"{item.rel} passes through a symlink (path class symlink)")
    return plan


def retired_key_set(target: Path) -> bool:
    """Whether the target's `agk.toml` sets `[testing] every_script_tests`, any value (brief #1814
    answer 3); an unreadable file is read_stamp's refusal, so it reads as not set here."""
    try:
        data = tomllib.loads((target / "agk.toml").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return False
    table = data.get("testing")
    return isinstance(table, dict) and "every_script_tests" in table


def protected_classes(plan: Plan) -> list[str]:
    paths = [i.rel for i in plan.writes + plan.deletions] + (["agk.toml"] if plan.stamp else [])
    found: list[str] = []
    for rel in paths:
        for entry in plan.entries:
            if matches(rel, entry):
                if entry not in found:
                    found.append(entry)
                break
    return found


def report(plan: Plan, dry_run: bool) -> list[str]:
    lines = [f"{i.action} {i.rel}{i.detail}" for i in plan.items]
    lines += plan.notes
    if plan.conflicts:
        lines.append(
            "refused: edited vendored files differ from every released copy; nothing was written"
        )
        lines.append(FIX)
        if any(i.rel == "Makefile" for i in plan.conflicts):
            lines.append(PROJECT_MK_FIX)
        return lines
    count = len(plan.writes)
    gone = len(plan.deletions)
    stamp = plan.stamp
    where = f"the version line of agk.toml is set to {plan.kit_version}"
    if plan.legacy:
        where = f"agk.toml is created with version {plan.kit_version}"
    elif not stamp:
        where = "the version line is unchanged"
    if dry_run:
        tail = f"; {where.replace('is ', 'would be ', 1)}" if stamp else ""
        if plan.legacy:
            tail = f"; {where.replace('is ', 'would be ', 1)}"
        more = f", {gone} would be deleted" if gone else ""
        lines.append(f"dry run: {count} files would change{more}{tail}; nothing was written")
    elif count == 0 and not stamp and not gone:
        lines.append("nothing to do")
    else:
        more = f" and deleted {gone}" if gone else ""
        lines.append(f"upgraded {count} files{more}; {where}")
    classes = protected_classes(plan)
    if classes:
        lines += [
            f"Protected classes: {', '.join(f'`{c}`' for c in classes)}",
            "The target's check needs an ADR in the same pull request that names each class. "
            "`--write-adr` writes it; skeleton:",
            f"# ADR-NNNN: Upgrade agk from {plan.version} to {plan.kit_version}",
            "- Status: Proposed",
            "- Date: YYYY-MM-DD",
            "- Deciders: maintainers",
            "- Related: none",
            "- Requirements: REQ-nnn",
            f"Protected classes: {', '.join(f'`{c}`' for c in classes)}",
            "## Context",
            "## Decision",
            "## Consequences",
            "## Residual",
        ]
    touched = {i.rel for i in plan.writes}
    changes = bool(count or stamp or gone)  # never after `nothing to do` (brief #254, Q-254-3)
    if GENERATOR in touched or (
        changes and any(n.startswith("template-changed config/reviewers.yaml") for n in plan.notes)
    ):
        lines.append(f"run: {CODEOWNERS_COMMAND}")
    return lines


def write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.agk-upgrade")
    try:
        temp.write_bytes(data)
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()


def remove_file(target: Path, rel: str) -> None:
    """Delete one file, then the directories that deletion emptied.

    Never the target itself and never a directory directly under it: a project whose only
    `tests/` content was the kit's own tests keeps its `tests/` for its own tests to come.
    """
    path = target / rel
    path.unlink()
    parent = path.parent
    while parent.parent != target and target in parent.parents:
        try:
            parent.rmdir()
        except OSError:
            break
        parent = parent.parent


def apply(target: Path, plan: Plan) -> tuple[bool, list[str]]:
    """Write in sorted path order, delete unmodified removed files, then agk.toml last.

    (ok, files already written or deleted)."""
    done: list[str] = []
    last = [i for i in plan.writes if plan.legacy and i.rel == "agk.toml"]
    for item in [i for i in plan.writes if i not in last]:
        try:
            write_atomic(target / item.rel, item.content or b"")
        except OSError:
            print(
                f"error: cannot write {item.rel} (path class {path_class(item.rel, plan.entries)})"
            )
            return False, done
        done.append(item.rel)
    for item in plan.deletions:
        try:
            remove_file(target, item.rel)
        except OSError:
            print(
                f"error: cannot delete {item.rel} (path class {path_class(item.rel, plan.entries)})"
            )
            return False, done
        done.append(item.rel)
    path = target / "agk.toml"
    try:
        if last:
            write_atomic(path, last[0].content or b"")
        elif plan.stamp:
            pattern = rb'(?m)^(version\s*=\s*)"[^"]*"'
            replacement = rb'\1"' + plan.kit_version.encode() + b'"'
            write_atomic(path, re.sub(pattern, replacement, path.read_bytes(), count=1))
    except OSError:
        print("error: cannot write agk.toml (path class agk.toml)")
        return False, done
    return True, done


def opt_in_lines(kit_root: Path, old: str, new: str) -> list[str]:
    """Brief #320 answer 3: after a written upgrade, one line `opt-in: <setting>: <summary>` per
    setting of each entry of the kit's changelog between OLD (excluded) and NEW (included) that
    carries an opt-in marker, an entry that speaks for an earlier release counting as that
    release's (brief #340); none when there is none. It reads the changelog only and writes
    nothing."""
    if old == new:
        return []
    try:
        text = (kit_root / CHANGELOG).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return [f"opt-in: the new features cannot be listed (path class {CHANGELOG})"]
    return [f"opt-in: {setting}: {summary}" for setting, summary in opt_ins(text, old, new)]


def upgrade_adr(target: Path, kit_version: str) -> tuple[str, str, str]:
    """(ADR-nnnn, the version upgraded from, the requirements) of the upgrade's ADR."""
    for path in sorted((target / "docs" / "adr").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title = UPGRADE_TITLE.match(text.splitlines()[0] if text else "")
        if not title or title.group(3) != kit_version:
            continue
        line = next((ln for ln in text.splitlines() if ln.startswith("- Requirements:")), "")
        reqs = ", ".join(dict.fromkeys(REQ_ID.findall(line)))
        if not reqs:
            raise Refusal("the upgrade ADR names no requirement on its Requirements line")
        return f"ADR-{title.group(1)}", title.group(2), reqs
    raise Refusal(
        "write the upgrade ADR first: run the upgrade with --write-adr, or title it from the "
        "skeleton the upgrade printed (path class docs/adr/)"
    )


def written_upgrade_adr(target: Path, kit_version: str) -> Path | None:
    """The ADR already titled `Upgrade agk from X to KIT_VERSION`, if any."""
    for path in sorted((target / "docs" / "adr").glob("*.md")):
        try:
            first = path.read_text(encoding="utf-8").partition("\n")[0]
        except (OSError, UnicodeDecodeError):
            continue
        title = UPGRADE_TITLE.match(first)
        if title and title.group(3) == kit_version:
            return path
    return None


def next_adr_path(target: Path, kit_version: str) -> tuple[int, Path]:
    """(number, path) of the upgrade's ADR: one past the highest numbered ADR file."""
    folder = target / "docs" / "adr"
    numbers = [int(m.group(1)) for p in folder.glob("*.md") if (m := ADR_FILE.match(p.name))]
    number = max(numbers, default=0) + 1
    if number > 9999:
        raise Refusal("no ADR number is left (path class docs/adr/)")
    version = re.sub(r"[^a-z0-9]+", "-", kit_version.lower()).strip("-") or "unknown"
    return number, folder / f"{number:04d}-upgrade-agk-to-{version}.md"


def adr_text(number: int, plan: Plan, classes: list[str], today: str) -> str:
    """Brief #1222 answer 1: the upgrade's ADR, with every field and section check_adrs.py needs."""
    named = ", ".join(f"`{c}`" for c in classes) if classes else "none"
    old, new = plan.version, plan.kit_version
    writes, gone = len(plan.writes), len(plan.deletions)
    if plan.legacy:
        stamp = f"creates `agk.toml` with version {new}"
    elif plan.stamp:
        stamp = f"sets the `version` line of `agk.toml` to {new}"
    else:
        stamp = "leaves the `version` line of `agk.toml` unchanged"
    held = (
        "- The pull request raises `version` in `agk.toml`, so it is held for the owner's merge."
        if plan.stamp
        else "- The pull request is merged by the owner after review."
    )
    return "\n".join(
        [
            f"# ADR-{number:04d}: Upgrade agk from {old} to {new}",
            "",
            "- Status: Proposed",
            f"- Date: {today}",
            "- Deciders: maintainers",
            "- Related: none",
            f"- Requirements: {ADR_REQUIREMENT}",
            "",
            f"Protected classes: {named}",
            "",
            "## Context",
            "",
            f"`agk upgrade` brings this project's kit from {old} to {new}. It writes {writes} "
            f"files, deletes {gone} and {stamp}. The changed paths lie in protected classes, "
            "so the project's `check_protected_changes` needs an ADR in the same pull request "
            "that names each class.",
            "",
            "## Decision",
            "",
            f"Take agk {new} as released: the kit's files of {new} replace those of {old} "
            f"unchanged. The protected classes the upgrade changes are {named}. Files the "
            "project owns are not rewritten.",
            "",
            "## Consequences",
            "",
            f"- The project's checks, hooks and kit scripts are those of agk {new}.",
            held,
            "",
            "## Residual",
            "",
            f"- {today}: none; the maintainers review the upgrade's changes before the merge.",
            "",
        ]
    )


def adr_step(target: Path, plan: Plan, today: str, dry_run: bool) -> str:
    """Brief #1222: write (or, in a dry run, name) the upgrade's ADR; the line that says so."""
    kept = written_upgrade_adr(target, plan.kit_version)
    if kept is not None:
        return f"adr: kept {kept.relative_to(target).as_posix()} (ADR-{kept.name[:4]})"
    number, path = next_adr_path(target, plan.kit_version)
    rel = path.relative_to(target).as_posix()
    if dry_run:
        return f"adr: would write {rel} (ADR-{number:04d}, Proposed)"
    text = adr_text(number, plan, protected_classes(plan), today)
    try:
        write_atomic(path, text.encode("utf-8"))
    except OSError:
        return f"error: cannot write {rel} (path class docs/adr/)"
    return f"adr: wrote {rel} (ADR-{number:04d}, Proposed)"


def next_steps(target: Path, kit_root: Path, opts: dict[str, str]) -> int:
    """Brief #273 answer 1: the body of the upgrade pull request, checked before it is printed."""
    from pr_body import brief_option, prepare, print_body  # noqa: PLC0415 - only this command

    plan = build_plan(target, kit_root)
    if plan.conflicts or plan.writes or plan.deletions or plan.stamp:
        raise Refusal("the upgrade is not written yet; run it first (path class: the target root)")
    adr, old, reqs = upgrade_adr(target, plan.kit_version)
    today = opts.get("date") or datetime.now(UTC).date().isoformat()
    if not DATE_RE.match(today):
        raise Refusal("the date is not YYYY-MM-DD (option --date)")
    new = plan.kit_version
    fields = [
        ("Advances", reqs),
        ("Build-state row", f"{today} {reqs} unchanged, agk upgraded from {old} to {new}"),
        ("Summary", f"Brings the project's agk kit up to version {new}."),
        ("Decisions taken", f"{adr} (Proposed) names the protected classes the upgrade changes"),
        ("Questions", "none"),
        ("Verified", "`upgrade.py . --dry-run` printed `nothing to do` after the upgrade"),
    ]
    try:
        brief = brief_option(opts.get("brief"))
        path, body = prepare(
            target, fields, brief=brief, issues=opts.get("issues"), changed=None, base=None
        )
    except CheckError as exc:
        raise Refusal(str(exc)) from None
    print(f"Commit message:\n\nupgrade: agk {old} to {new}\n")
    print("Open the pull request from the upgrade branch into the default branch with this body.\n")
    print_body(path, body)
    return 0


# --- the clean layout (SPEC-0071 rule 8, brief #1456, ADR-0614) ---------------------------------

CLEAN_BRANCH = "agk-clean-repo"
CLEAN_TEMPLATE = "kit/templates/clean-claude.md"
CLEAN_FLAGS = ("--clean-repo", "--rehearsal", "--write")
# Rule 2 (Q-S0071-5, brief #1419): the one list of the files a clean project keeps, for other
# scripts to import; CLAUDE.md is kept rewritten short, so the plan skips only the rest.
CLEAN_KEPT = (
    ".gitignore",
    "CLAUDE.md",
    "LICENSE-AGK",
    ".github/ISSUE_TEMPLATE/",
    ".github/PULL_REQUEST_TEMPLATE.md",
    "agk.toml",
)
CLEAN_KEEPS = tuple(rel for rel in CLEAN_KEPT if rel != "CLAUDE.md")
PLUGIN_PATH = re.compile(r'"?\$\{CLAUDE_PLUGIN_ROOT\}"?/[\w./*<>-]*')
WORD = re.compile(r"[\w./-]+")
CLEAN_SHOWN = 40  # the lines of the proof shown, as uninstall.py shows its leftovers
# Brief #1684 (Q-1684-3, ADR-0701): the kept files the kit wrote are rewritten to the clean form
# when the person has not changed them; these records and the protected list keep their text and
# are excepted from the proof, and in these files a line naming a removed path is an entry, dropped.
CLEAN_RECORDS = ("LICENSE-AGK", "config/protected-paths.txt", "docs/adr/0001-adopt-agk.md")
ENTRY_FILES = (".gitattributes", ".github/CODEOWNERS")
PROSE_FILES = ("docs/runs/flakes.md",)
LIST_VALUE = re.compile(r"\[[^\[\]\n]*\]")
EMPTY_KEY = re.compile(r"\s*[\w.-]+\s*=\s*\[\]\s*")
PLUGIN = "${CLAUDE_PLUGIN_ROOT}/"


ACTIONS_UNSET = (
    "actions is unset (every kit job runs); `python3 scripts/agk/doctor.py` shows this "
    "repository's proposal"
)
ACTIONS_LINE = re.compile(r"^actions\s*=")


def actions_lines(target: Path, kit_root: Path) -> list[str]:
    """Brief #2414 answer 4 (`Q-1555e-1`, ADR-0995): one offline line, no read and no write: with
    `execution = "local"` and no `actions`, that it is unset and the doctor shows the proposal (a
    clean-layout project reads it as off, so it gets none); with `actions` set, the switch, printed
    and never run, from the project's `local_mode.py`, else the plugin's."""
    try:
        data = tomllib.loads((target / "agk.toml").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return []
    kit = data.get("kit")
    clean = isinstance(kit, dict) and kit.get("layout") == "plugin"
    value = data.get("actions")
    if "personal" in data:
        return []
    if value in ("full", "events", "off"):
        own = target / "scripts" / "agk" / "local_mode.py"
        script = (
            "scripts/agk/local_mode.py"
            if own.is_file()
            else (f'"{(kit_root / "scripts" / "agk" / "local_mode.py").as_posix()}"')
        )
        return [f"the switch: `python3 {script} actions {value}`"]
    if value is None and data.get("execution") == "local" and not clean:
        return [ACTIONS_UNSET]
    return []


def top_level_off(text: str) -> str:
    """Brief #2414 answer 6: TEXT with `actions = "off"` as a top-level line before the first
    table (above the comment lines that open it), replacing a top-level `actions` line."""
    lines = text.splitlines(keepends=True)
    first = next((i for i, ln in enumerate(lines) if re.match(r"\s*\[", ln)), len(lines))
    head = [ln for ln in lines[:first] if not ACTIONS_LINE.match(ln)]
    at = len(head)
    while at > 0 and head[at - 1].lstrip().startswith("#"):
        at -= 1
    if at and not head[at - 1].endswith("\n"):
        head[at - 1] += "\n"
    return "".join(head[:at] + ['actions = "off"\n'] + head[at:] + lines[first:])


def clean_refusal(
    data: dict, version: str, kit_version: str, table: dict, rehearsal: bool, kit_root: Path
) -> None:
    """Each refusal of rule 8 and rule 11, naming the setting or the path class, never a value.
    Rule 11 (brief #1459, ADR-0617): the proof is held when `rehearsal.py check` passes on the
    plugin's SPEC-0071 and the maintainers' acceptance line is dated."""
    import rehearsal as proof  # noqa: PLC0415 - only this command

    if "personal" in data:
        raise Refusal("personal mode keeps the kit out of the product already (setting: forge)")
    if data.get("execution", "hosted") != "local":
        raise Refusal("the clean layout runs only in local mode (setting: execution)")
    if not rehearsal and not proof.proof_held(kit_root):
        raise Refusal(
            "the rehearsal's four figures are not written and accepted yet (the proof of SPEC-0071 "
            "rule 11, rehearsal.py check); "
            "only --rehearsal on a sample project runs"
        )
    if version not in table.get("releases", {}):
        raise Refusal(f"version in agk.toml is not in the table (path class {TABLE})")
    if version != kit_version:
        raise Refusal(
            "the project is not at this plugin's version; run /agk:upgrade first (setting: version)"
        )
    if "kit" in data:
        raise Refusal("agk.toml has a [kit] table already (setting: layout)")


def clean_plan(target: Path, kit_root: Path, rehearsal: bool):
    """(uninstall plan with CLAUDE.md and agk.toml as edits, version): the released kit files are
    deleted, a changed one is listed as `changed` and kept (Q-S0071-8), rule 2's files stay."""
    import uninstall  # noqa: PLC0415 - only this command

    try:
        text = (target / "agk.toml").read_text(encoding="utf-8")
        data = tomllib.loads(text)
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        raise Refusal("agk.toml is missing or not readable TOML (path class agk.toml)") from None
    version = installed_version(target) or ""
    manifest = json.loads((kit_root / MANIFEST).read_text(encoding="utf-8"))
    table = uninstall.load_table(kit_root)
    clean_refusal(data, version, str(manifest["kit_version"]), table, rehearsal, kit_root)
    listed = target / "config" / "protected-paths.txt"
    plan = uninstall.Plan(entries=read_list(listed.read_text("utf-8")) if listed.is_file() else [])
    reader = uninstall.Reader(target, kit_root)
    for rel in sorted(set(reader.verbatim) | set(manifest["verbatim"])):
        if rel.startswith((*KIT_ONLY, *CLEAN_KEEPS)) or rel in KIT_ONLY_FILES:
            continue
        if not uninstall.own_work(rel) and (
            item := uninstall.classify(target, rel, reader, plan.entries)
        ):
            plan.items.append(item)
    uninstall.makefile_item(target, plan)
    old = next((i for i in plan.items if i.rel == "CLAUDE.md"), None)
    if old is None or old.action != "changed":  # a changed CLAUDE.md is listed and kept
        variables = {"project": slug(target.name), "kit_version": version}
        short = render((kit_root / CLEAN_TEMPLATE).read_text("utf-8"), variables, CLEAN_TEMPLATE)
        rest = (old.content or b"").decode("utf-8") if old and old.action == "edit" else ""
        content = (short + ("\n" + rest if rest.strip() else "")).encode("utf-8")
        plan.items = [i for i in plan.items if i is not old]
        plan.items.append(uninstall.Item("CLAUDE.md", "edit", " (the short CLAUDE.md)", content))
    mode = "adopt" if data.get("mode") == "adopt" else "init"
    names = removed_names(target, plan)
    planned = {i.rel for i in plan.items}
    plan.items += [
        i for i in clean_rewrites(target, kit_root, manifest, mode, names) if i.rel not in planned
    ]
    # agk.toml: only the kit's own lines are rewritten; a line the person set is kept (Q-1684-1)
    src = (manifest["adopt"]["templates"] if mode == "adopt" else manifest["templates"]).get(
        "agk.toml"
    )
    ours = set((kit_root / src).read_text(encoding="utf-8").splitlines()) if src else set()
    clean = clean_text(lf(text.encode("utf-8")).decode("utf-8"), "agk.toml", names, ours)
    dropped = [
        m.group(1)
        for line in set(text.splitlines()) - set(clean.splitlines())
        if (m := re.match(r"^([A-Za-z_][\w-]*)\s*=", line))
    ]
    text = top_level_off(clean)  # brief #2414 answer 6: before the first table, `[kit]` last
    sep = "" if text.endswith("\n") else "\n"
    table_text = f'{text}{sep}\n[kit]\nlayout = "plugin"\nplugin_version = "{version}"\n'
    detail = (
        ' (actions = "off" written at the top level; [kit] layout and plugin_version added last'
        + (f"; kit-path keys dropped: {', '.join(sorted(dropped))})" if dropped else ")")
    )
    plan.items.append(uninstall.Item("agk.toml", "edit", detail, table_text.encode("utf-8")))
    plan.items.sort(key=lambda i: i.rel)
    return plan, version


def bare(word: str) -> str:
    """WORD as a path: only a leading `./` or `/` goes, so `.claude/hooks` stays itself (#1695)."""
    return word.removeprefix("./").removeprefix("/").rstrip(".,:;/")


def removed_names(target: Path, plan) -> set[str]:
    """The removed files and the folders the removal empties, but the project's record folders
    and the folder of the machine's uncommitted `LOCAL_RULES`, which the move writes (brief #2242:
    `.claude/` stays, so a start script may name it)."""
    import uninstall  # noqa: PLC0415 - only this command

    gone = {i.rel for i in plan.of("delete")}
    empty, _held = uninstall.emptied(target, gone)
    own = (*uninstall.OWN_DIRS, LOCAL_RULES)  # the project's records (rule 2), the machine's file
    return gone | {
        d for d in empty if not any(f"{d}/".startswith(o) or o.startswith(f"{d}/") for o in own)
    }


def names_removed(text: str, names: set[str]) -> bool:
    return any(bare(w) in names for w in WORD.findall(PLUGIN_PATH.sub(" ", text)))


def clean_line(line: str, rel: str, names: set[str]) -> str | None:
    """LINE in the clean form, or None to drop it (Q-1684-3): in prose each removed path takes the
    plugin's root; an entry line of ENTRY_FILES is dropped; a removed item leaves a list value,
    and a `key = []` left empty goes. Any other line is kept, and the proof names it."""
    if not names_removed(line, names):
        return line
    if rel in PROSE_FILES or line.lstrip().startswith("#"):
        parts = re.split(f"({PLUGIN_PATH.pattern})", line)
        return "".join(
            part
            if i % 2
            else WORD.sub(
                lambda m: (
                    PLUGIN + m.group(0).removeprefix("./").removeprefix("/")
                    if bare(m.group(0)) in names
                    else m.group(0)
                ),
                part,
            )
            for i, part in enumerate(parts)
        )
    if rel in ENTRY_FILES:
        return None

    def kept(match: re.Match) -> str:
        items = [i.strip() for i in match.group(0)[1:-1].split(",") if i.strip()]
        return "[" + ", ".join(i for i in items if bare(i.strip("'\"")) not in names) + "]"

    new = LIST_VALUE.sub(kept, line)
    return None if EMPTY_KEY.fullmatch(new) else new


def clean_text(text: str, rel: str, names: set[str], only: set[str] | None = None) -> str:
    """TEXT with each line in the clean form; with ONLY, the lines it holds (the kit's) alone."""
    out = []
    for line in text.splitlines(keepends=True):
        body = line.rstrip("\n")
        new = clean_line(body, rel, names) if only is None or body in only else body
        if new is not None:
            out.append(new + line[len(body) :])
    return "".join(out)


def clean_rewrites(target: Path, kit_root: Path, manifest: dict, mode: str, names: set[str]):
    """The edits of brief #1684 answer 1: each kept file the kit wrote, equal (line ends aside) to
    what this plugin renders for the project, in the clean form; a changed or deleted one is left
    alone. A file with adopt's agk markers is compared and rewritten inside its block only."""
    import reviewers  # noqa: PLC0415 - only this command
    import uninstall  # noqa: PLC0415 - only this command

    variables = template_variables(target, manifest)
    templates = manifest["templates"] if mode == "init" else manifest["adopt"]["templates"]
    kit = {}
    for dest, src in templates.items():
        if dest not in ("agk.toml", "CLAUDE.md", *CLEAN_RECORDS):
            try:
                kit[dest] = render((kit_root / src).read_text(encoding="utf-8"), variables, src)
            except Refusal:
                continue  # a template of another variable cannot be compared: the proof reads it
    blocks = manifest["adopt"]["blocks"] if mode == "adopt" else {}
    if ".gitattributes" in blocks:
        source = block_source(manifest, ".gitattributes")
        kit[".gitattributes"] = (kit_root / source).read_text(encoding="utf-8")
    try:
        listed = (target / "config" / "reviewers.yaml").read_text(encoding="utf-8")
        kit[".github/CODEOWNERS"] = reviewers.render_codeowners(reviewers.parse(listed))
    except (OSError, UnicodeDecodeError, ValueError, KeyError, TypeError):
        pass  # no readable reviewers file: CODEOWNERS is the person's, and the proof reads it
    items = []
    for rel, body in sorted(kit.items()):
        path = target / rel
        if path.is_symlink() or not path.is_file() or passes_symlink(target, rel):
            continue  # a file the person deleted is not recreated (answer 5)
        try:
            text = lf(path.read_bytes()).decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        whole = body.rstrip("\n") + "\n"
        state, begin, end, lines = (
            locate(text, blocks[rel]) if rel in blocks else ("none", 0, 0, [])
        )
        if state == "ok":  # adopt's marked block, the person's lines around it kept (answer 4)
            if "".join(lines[begin + 1 : end]) != whole:
                continue
            inner = clean_text("".join(lines[begin + 1 : end]), rel, names)
            new = "".join([*lines[: begin + 1], inner, *lines[end:]])
        elif text.rstrip("\n") + "\n" == whole:
            new = clean_text(text, rel, names)
        elif rel == ".gitattributes":  # independent patterns: the kit's lines alone (Q-1684-4)
            new = clean_text(text, rel, names, set(body.splitlines()))
        else:
            continue
        if new != text:
            items.append(uninstall.Item(rel, "edit", " (the clean layout's form)", new.encode()))
    return items


def tracked(target: Path) -> list[str]:
    out = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "ls-files", "-z"], cwd=target, capture_output=True, check=False
    )
    if out.returncode != 0:
        raise Refusal("git cannot list the tracked files (path class .git/)")
    return sorted(p for p in out.stdout.decode("utf-8", "replace").split("\0") if p)


def dangling(target: Path, plan) -> list[tuple[str, int]]:
    """Rule 8's proof: each line of a tracked text file that remains (with its planned content)
    naming a removed file or a folder the removal empties; the plugin's paths and CLEAN_RECORDS
    are excepted."""
    gone = {i.rel for i in plan.of("delete")}
    names = removed_names(target, plan)
    edited = {i.rel: i.content or b"" for i in plan.of("edit")}
    found: list[tuple[str, int]] = []
    for rel in tracked(target):
        path = target / rel
        if rel in gone or rel in CLEAN_RECORDS:  # records keep their text (Q-1684-3)
            continue
        if rel not in edited and (path.is_symlink() or not path.is_file()):
            continue
        try:
            data = edited[rel] if rel in edited else path.read_bytes()
            if b"\0" in data[:8192]:
                continue  # a binary file names no path
            text = data.decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if names_removed(line, names):
                found.append((rel, n))
    return found


def clean_adr(target: Path, plan, version: str, today: str) -> tuple[Path, str]:
    folder = target / "docs" / "adr"
    numbers = [int(m.group(1)) for p in folder.glob("*.md") if (m := ADR_FILE.match(p.name))]
    number = max(numbers, default=0) + 1
    import uninstall  # noqa: PLC0415 - only this command

    touched = [i.rel for i in plan.items if i.action in ("delete", "edit")]
    classes = uninstall.protected_classes(touched, plan.entries)
    named = ", ".join(f"`{c}`" for c in classes) if classes else "none"
    kept = ", ".join(f"`{i.rel}`" for i in plan.of("changed")) or "none"
    rewritten = ", ".join(
        f"`{i.rel}`" for i in plan.of("edit") if i.detail.startswith(" (the clean")
    )
    records = ", ".join(f"`{rel}`" for rel in CLEAN_RECORDS if (target / rel).is_file()) or "none"
    text = "\n".join(
        [
            f"# ADR-{number:04d}: Move agk {version} to the clean layout",
            "",
            "- Status: Proposed",
            f"- Date: {today}",
            "- Deciders: maintainers",
            "- Related: none",
            f"- Requirements: {ADR_REQUIREMENT}",
            "",
            f"Protected classes: {named}",
            "",
            "## Context",
            "",
            f"`upgrade.py --clean-repo` moves this project to the clean layout: agk {version} "
            f"runs from the plugin. It deletes {len(plan.of('delete'))} kit files and edits "
            f"{len(plan.of('edit'))}, in protected classes that need an ADR in the same pull "
            "request.",
            "",
            "## Decision",
            "",
            f'Set `[kit] layout = "plugin"` and `plugin_version = "{version}"` in `agk.toml`, '
            "keep the project's own files, and keep these changed kit files for the person to "
            f"decide: {kept}. Rewrite the unchanged files the kit wrote to the clean form "
            f"({rewritten}), and keep these records as they are: {records}.",
            "",
            "## Consequences",
            "",
            "- Every machine needs the pinned plugin; reverting this one commit restores the "
            "install.",
            "",
            "## Residual",
            "",
            f"- {today}: none; the maintainers review the move before the merge.",
            "",
        ]
    )
    return folder / f"{number:04d}-move-agk-to-the-clean-layout.md", text


def clean_main(args: list[str], kit_root: Path) -> int:
    """`TARGET --clean-repo [--rehearsal] [--write]`: the report, then with --write the branch."""
    import uninstall  # noqa: PLC0415 - only this command

    rest = [a for a in args if a not in CLEAN_FLAGS]
    if len(rest) != 1 or rest[0].startswith("-") or len(set(args)) != len(args):
        print(USAGE, file=sys.stderr)
        return 2
    write = "--write" in args
    try:
        target = Path(rest[0])
        if not (target.is_dir() and (target / ".git").exists()):
            raise Refusal("TARGET is not a git work tree (path class .git/)")
        target = target.resolve()
        if target == kit_root.resolve() or kit_root.resolve() in target.parents:
            raise Refusal("TARGET is the kit checkout or inside it (path class kit/)")
        plan, version = clean_plan(target, kit_root, "--rehearsal" in args)
        found = dangling(target, plan)
    except Refusal as exc:
        print(f"refused: {exc}")
        return 1
    except (OSError, ValueError, KeyError):
        print("error: cannot read the target or the kit sources (path class: the target root)")
        return 3
    for item in plan.items:
        print(f"{item.action} {item.rel}{item.detail}")
    for rel, n in found[:CLEAN_SHOWN]:
        print(f"names a removed kit path: {rel}:{n} (path class {path_class(rel, plan.entries)})")
    if len(found) > CLEAN_SHOWN:
        print(f"and {len(found) - CLEAN_SHOWN} more lines")
    if found:
        classes = ", ".join(dict.fromkeys(path_class(r, plan.entries) for r, _ in found))
        print(
            f"refused: {len({r for r, _ in found})} tracked files name a removed kit path "
            f"(path class {classes}); tidy them, then run again; nothing was written"
        )
        return 1
    print("proof: no tracked file names a removed kit path")
    kept = [i.rel for i in plan.of("changed")]
    if kept:
        print(f"name each kept file in the pull request body: {', '.join(kept)}")
    adr, text = clean_adr(target, plan, version, datetime.now(UTC).date().isoformat())
    rules = local_rules(kit_root)
    if not write:
        print(f"adr: would write {adr.relative_to(target).as_posix()} (Proposed)")
        print("dry run: nothing was written; next: run again with --write to build the branch")
        return 0
    try:
        uninstall.new_branch(target, CLEAN_BRANCH)
        uninstall.apply(target, plan)
        write_atomic(adr, text.encode("utf-8"))
        local = target / LOCAL_RULES
        if rules is not None and not local.exists():
            write_atomic(local, rules)
            print(
                f"write {LOCAL_RULES} (the plugin's permission rules for this machine; uncommitted)"
            )
        elif rules is not None:
            print(f"kept {LOCAL_RULES}: add the plugin's permission rules to it by hand")
    except Refusal as exc:
        print(f"refused: {exc}")
        return 1
    except OSError:
        print("error: cannot write the target (path class: the target root)")
        return 3
    print(f"adr: wrote {adr.relative_to(target).as_posix()} (Proposed)")
    print(
        f"next: review the branch {CLEAN_BRANCH}, commit it as one commit, push it and open one "
        "pull request; reverting that commit undoes the move"
    )
    return 0


def parse_next(args: list[str]) -> tuple[str, dict[str, str]] | None:
    """`TARGET --next-steps [flags]` as (target, options), or None for a usage error."""
    rest = [a for a in args if a != "--next-steps"]
    if not rest or rest[0].startswith("-") or len(rest) % 2 != 1:
        return None
    opts = dict(option_pairs(rest[1:], strict=True))
    if any(key not in NEXT_FLAGS for key in opts):
        return None
    return rest[0], {key[2:]: value for key, value in opts.items()}


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--clean-repo" in args:
        return clean_main(args, Path(KIT_ROOT))
    if "--next-steps" in args:
        parsed = parse_next(args)
        if parsed is None or "--dry-run" in args:
            print(USAGE, file=sys.stderr)
            return 2
        try:
            target = Path(parsed[0])
            if not (target / ".git").exists():
                raise Refusal("TARGET is not a git work tree (path class .git/)")
            return next_steps(target.resolve(), Path(KIT_ROOT), parsed[1])
        except Refusal as exc:
            print(f"refused: {exc}")
            return 1
        except (OSError, ValueError, KeyError):
            print("error: cannot read the target or the kit sources (path class: the target root)")
            return 3
    dry_run = "--dry-run" in args
    write_adr = "--write-adr" in args
    rest = [a for a in args if a not in ("--dry-run", "--write-adr")]
    given: str | None = None
    if "--date" in rest:
        at = rest.index("--date")
        if not write_adr or at + 1 >= len(rest):
            print(USAGE, file=sys.stderr)
            return 2
        given = rest.pop(at + 1)
        rest.pop(at)
    if len(rest) != 1 or rest[0].startswith("-"):
        print(USAGE, file=sys.stderr)
        return 2
    try:
        problem = check_interpreter(tuple(sys.version_info[:3]))
        if problem:
            raise Refusal(problem)
        today = given or datetime.now(UTC).date().isoformat()
        if write_adr and not DATE_RE.match(today):
            raise Refusal("the date is not YYYY-MM-DD (option --date)")
        target = Path(rest[0])
        if not target.is_dir():
            raise Refusal("TARGET is not an existing directory (path class: the target root)")
        target = target.resolve()
        kit_root = Path(KIT_ROOT)
        if target == kit_root or kit_root in target.parents:
            raise Refusal("TARGET is the kit checkout or inside it (path class kit/)")
        if not (target / ".git").exists():
            raise Refusal("TARGET is not a git work tree (path class .git/)")
        plan = build_plan(target, kit_root)
    except Refusal as exc:
        print(f"refused: {exc}")
        return 1
    except (OSError, ValueError, KeyError):
        print("error: cannot read the target or the kit sources (path class: the target root)")
        return 3

    for line in report(plan, dry_run):
        print(line)
    if plan.conflicts:
        return 1
    for line in actions_lines(target, kit_root):  # brief #2414 answer 4: offline, writes nothing
        print(line)
    if not plan.writes and not plan.deletions and not plan.stamp:
        return 0  # an upgrade with no change writes no ADR (brief #1222 answer 3)
    if dry_run:
        if write_adr:
            print(adr_step(target, plan, today, dry_run=True))
        return 0
    ok, done = apply(target, plan)
    if not ok:
        print(f"already written: {', '.join(done) if done else 'none'}")
        return 3
    for line in opt_in_lines(kit_root, plan.version, plan.kit_version):
        print(line)
    if write_adr:
        line = adr_step(target, plan, today, dry_run=False)
        print(line)
        if line.startswith("error:"):
            return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
