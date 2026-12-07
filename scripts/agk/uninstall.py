# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""agk uninstall (brief #348 build (b), ADR-0203): pause the kit, or remove it in one branch.

Kit-only (never installed): run it from the kit checkout or the plugin root, as upgrade.py, since
the removal deletes the target's own copy of the kit's scripts. Standard library only; no network,
no `gh`. A dry run is the default and writes nothing; `--write` makes one new branch in the target
(`git switch -c`), writes the change there and commits nothing, so the person reviews it, commits
it and opens one pull request, which git can revert.

    python3 scripts/agk/uninstall.py TARGET [--write] [--remove-docs] [--handover]
    python3 scripts/agk/uninstall.py TARGET --pause [--write]

Removal (answer 2): every kit file whose bytes (CRLF read as LF) equal a copy that some release
row of `kit/hashes.json` lists for its path is deleted, whatever version the target was installed
at; a kit file the project changed is listed, never deleted. A marked agk block is taken out of a
file that holds the project's own lines too, and only when the block is one a release shipped; the
line `include agk.mk` leaves the project's Makefile when `agk.mk` goes. `agk.toml` goes when it
holds only the kit's settings (`config.KIT_SETTINGS`, and in a table with a key set only its keys;
brief #1892, ADR-0786), and `config/reviewers.yaml` when it is a released template with its one
maintainers handle filled in; `config/agk-baseline/` is named, never deleted. The project's own
work (answer 3: requirements, ADRs, specs, briefs, the vision, the design documents, the records
under docs/runs/, the tests other than the kit's own tests/kit/) is never deleted or edited;
`--remove-docs` lists it for the person to delete by hand.
A legacy install (kits 0.1.0 and 0.2.0, stamped `[tool.agk]` in pyproject.toml) loses that table.
The GitHub side (answer 4) is printed, never done, in order (brief #1124, ADR-0481). `--pause`
(answer 1) adds the top-level line `paused = true` to agk.toml.
The report then lists, read only, the lines of the project's files kept that still name a removed
kit path: settings to tidy by hand, then records to keep as written (brief #1443, ADR-0604).
In a clean project (`[kit] layout = "plugin"`, SPEC-0071 rule 9, brief #1457, ADR-0615) it also
removes `LICENSE-AGK`, the short `CLAUDE.md` and each record named with `--agreed PATH`, keeps the
specs and decisions unless named, and prints, never runs, the history clean-up with its checklist.
Brief #2039 (ADR-0843, `uninstall_handover.py`): a kept `project.mk` stays loadable, pytest entries
that name a removed path go, and the report adds the groups of GROUPS, in order; `--handover`
prints the fresh-history hand-over instead of the ADR skeleton.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import tempfile
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import uninstall_handover as handover
from adopt import MARKERS
from common import (
    PERSONAL_KEYS,
    PERSONAL_TABLE,
    CheckError,
    config_source,
    lf,
    matches,
    paused,
    read_list,
    without_agent,
)
from init import KIT_ROOT as KIT_ROOT  # noqa: PLC0414 - tests point it at a fixture kit
from init import MANIFEST, TABLE, Refusal, check_interpreter, passes_symlink, path_class
from reviewers import ReviewerError, parse, render_codeowners

from config import KIT_SETTINGS, TABLE_KEYS

USAGE = (
    "usage: uninstall.py TARGET [--write] [--remove-docs] [--agreed PATH ...] [--handover] | "
    "uninstall.py TARGET --pause [--write]"
)
BRANCH = "agk-uninstall"
PAUSE_BRANCH = "agk-pause"
PAUSE_LINE = "paused = true"
CODEOWNERS = ".github/CODEOWNERS"
RULESET = "kit/templates/ruleset.json"
# Brief #1124 (ADR-0481): GitHub items named by name or pattern, never read from GitHub.
STOP_SESSIONS = "stop the scheduled tasks or loops that start AGK sessions for this project"
MERGE_ENVIRONMENT, MERGE_SECRET = "merge", "AGK_MERGE_TOKEN"
BUILDER_BRANCHES = "claude/*"
ORDER = (
    "order: stop the sessions, pause (`uninstall.py TARGET --pause --write`, merged), relax the "
    "ruleset, merge the removal branch, then the rest"
)
INCLUDE = re.compile(r"^-?include\s+agk\.mk\s*$")
# The kit's labels: the router's states and the old `agk:ready` (ADR-0385), then the labels of the
# issues the kit reads or opens.
LABELS = (
    "agk:build",
    "agk:ci-running",
    "agk:ci-red",
    "agk:conflict",
    "agk:review",
    "agk:fix",
    "agk:question",
    "agk:approve",
    "agk:owner-merge",
    "agk:merge-ready",
    "agk:handover",
    "agk:reprove",
    "agk:ready",
    "agk:parked",
    "agk-brief",
    "agk-conductor",
    "agk-shadow",
    "agk-drift-audit",
    "agk-metrics",
    "agk-product-report",
)
RED_TITLE = "The default branch is red"  # session.RED_TITLE; a test keeps the two equal
ISSUE_LABELS = ("agk-drift-audit", "agk-metrics", "agk-product-report")
# Brief #2039 answer 11: the report's groups, one ordered tuple that `report` walks; a test keeps
# every printed group in it and in this order.
GROUPS = ("breaks", "notes", "keep", "names", "check", "hand-over")
PLUGIN_COMMANDS = ("claude plugin uninstall agk@agk", "claude plugin marketplace remove agk")
# The project's own work (answer 3), never deleted or edited; a kit TEMPLATE.md is not in it.
OWN_FILES = ("docs/requirements.md", "docs/build-state.md", "constitution/vision.md")
OWN_DIRS = ("docs/adr/", "docs/specs/", "docs/briefs/", "docs/runs/", "docs/design/", "tests/")
REVIEWERS = "config/reviewers.yaml"
PLACEHOLDER = "@REPLACE-ME"
HANDLE = re.compile(r"@[A-Za-z0-9][A-Za-z0-9._-]*")
# Brief #1892 answer 5 (ADR-0786): kit-written, but the project's own records; named, never deleted.
BASELINE = "config/agk-baseline/"
BASELINE_DETAIL = (
    f" (path class {BASELINE}: the gates' and the history scan's records of your project; delete "
    "by hand if no longer wanted)"
)
# Brief #2031 (ADR-0838): the project's packs, kept when `[packs]` goes; named, never deleted.
PACKS = "config/packs/"
PACKS_DETAIL = (
    f" (path class {PACKS}: the packs your project pinned; delete by hand if no longer wanted)"
)
# The tables whose keys are known one by one (answer 2); every other table is judged by name.
KEYED_TABLES: dict[str, frozenset[str]] = {**TABLE_KEYS, PERSONAL_TABLE: frozenset(PERSONAL_KEYS)}


@dataclass
class Item:
    rel: str
    action: str  # delete, edit, changed, kept
    detail: str = ""
    content: bytes | None = None


@dataclass
class Plan:
    items: list[Item] = field(default_factory=list)
    entries: list[str] = field(default_factory=list)
    own: list[str] = field(default_factory=list)
    left: list[tuple[str, int, str]] = field(default_factory=list)
    skipped: int = 0
    clean: bool = False
    history: list[str] = field(default_factory=list)
    shared: list[str] = field(default_factory=list)
    breaks: list[tuple[str, int, str]] = field(default_factory=list)  # brief #2039
    reads: dict[str, str] = field(default_factory=dict)
    names: list[str] = field(default_factory=list)
    settings: dict = field(default_factory=dict)
    project_mk: str = ""
    name: str = ""
    origin: bool = True

    def of(self, action: str) -> list[Item]:
        return [i for i in self.items if i.action == action]


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalized(data: bytes) -> bytes:
    return data.rstrip(b"\n") + b"\n"


def own_work(rel: str) -> bool:
    """The project's own work (answer 3); a kit `TEMPLATE.md` under docs/ and the kit's own tests
    under `tests/kit/` (installed by releases up to 0.27.0) are the kit's."""
    if rel.startswith("tests/kit/"):
        return False
    if rel.endswith("/TEMPLATE.md") and rel.startswith(
        ("docs/adr/", "docs/specs/", "docs/briefs/")
    ):
        return False
    return rel in OWN_FILES or rel.startswith(OWN_DIRS)


def load_table(kit_root: Path) -> dict:
    try:
        table = json.loads((kit_root / TABLE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Refusal(f"{TABLE} is missing or not JSON (path class {TABLE})") from None
    if not isinstance(table, dict) or not isinstance(table.get("releases"), dict):
        raise Refusal(f"{TABLE} has no release rows (path class {TABLE})")
    return table


def released(table: dict, name: str) -> dict[str, set[str]]:
    """Path -> every digest that any release row lists for it in the map NAME (answer 6: a target
    installed at an older release is read by that release's row as by the newest)."""
    seen: dict[str, set[str]] = {}
    for row in table["releases"].values():
        for rel, hashes in (row.get(name) or {}).items():
            seen.setdefault(rel, set()).update(hashes)
    return seen


def block_styles(manifest: dict) -> dict[str, str]:
    styles = {".gitignore": "hash", ".gitattributes": "hash"}
    styles.update((manifest.get("adopt") or {}).get("blocks") or {})
    styles.update(manifest.get("extendable") or {})
    return styles


def template_sources(manifest: dict) -> dict[str, set[str]]:
    """Destination -> the kit templates that init or adopt render to it."""
    out: dict[str, set[str]] = {}
    for spec in (manifest.get("templates") or {}, (manifest.get("adopt") or {}).get("templates")):
        for dest, src in (spec or {}).items():
            out.setdefault(dest, set()).add(src)
    return out


def kit_settings() -> frozenset[str]:
    """Every top-level key and table name the kit reads in agk.toml: `config.KIT_SETTINGS`, the one
    list a test keeps whole against every reader (brief #1892 answer 1, ADR-0786); a template's
    text no longer decides."""
    return KIT_SETTINGS


def foreign_settings(data: dict, known: frozenset[str] = KIT_SETTINGS) -> list[str]:
    """The names in DATA (a parsed agk.toml) the kit does not read, sorted, never a value: a
    top-level name outside KNOWN (a table's key standing at the top level among them, ADR-0527),
    and `<table>.<key>` for a key outside the key set of a table that has one (answer 2)."""
    found = [name for name in data if name not in known]
    for table, keys in KEYED_TABLES.items():
        value = data.get(table)
        if isinstance(value, dict):
            found += [f"{table}.{key}" for key in value if key not in keys]
    return sorted(found)


def packs_item(target: Path, plan: Plan) -> None:
    """Brief #2031 answer 4: `config/packs/`, when it holds a file, is named as kept."""
    packs = target / PACKS
    if not passes_symlink(target, PACKS.rstrip("/")) and packs.is_dir():
        if any(p.is_file() for p in packs.rglob("*")):
            plan.items.append(Item(PACKS, "kept", PACKS_DETAIL))


def placeholder_text(text: str) -> str | None:
    """TEXT of config/reviewers.yaml with its one maintainers handle put back to the template's
    placeholder (answer 4), or None when the file does not parse or names no one plain handle."""
    try:
        team = parse(text)["teams"]["maintainers"]["github_team"]
    except (ReviewerError, KeyError, TypeError, AttributeError):
        return None
    if not isinstance(team, str) or not HANDLE.fullmatch(team) or team == PLACEHOLDER:
        return None
    return text.replace(team, PLACEHOLDER)


def locate(text: str, style: str) -> tuple[str, int, int, list[str]]:
    begin, end = MARKERS[style]
    lines = text.splitlines(keepends=True)
    begins = [i for i, ln in enumerate(lines) if ln.rstrip("\r\n") == begin]
    ends = [i for i, ln in enumerate(lines) if ln.rstrip("\r\n") == end]
    if not begins and not ends:
        return "none", -1, -1, lines
    if len(begins) != 1 or len(ends) != 1 or ends[0] < begins[0]:
        return "broken", -1, -1, lines
    return "ok", begins[0], ends[0], lines


def codeowners_of_text(text: str) -> str:
    """The CODEOWNERS that `reviewers.py --codeowners` writes from the text of reviewers.yaml."""
    return render_codeowners(parse(text))


def codeowners_of(target: Path) -> str | None:
    """The CODEOWNERS the kit generates from the target's config/reviewers.yaml, if it reads."""
    path = target / "config" / "reviewers.yaml"
    try:
        return codeowners_of_text(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ReviewerError, KeyError, TypeError, AttributeError):
        return None


class Reader:
    """What the kit once shipped, read from the table and the manifest of the kit run."""

    def __init__(self, target: Path, kit_root: Path) -> None:
        self.manifest = json.loads((kit_root / MANIFEST).read_text(encoding="utf-8"))
        table = load_table(kit_root)
        self.verbatim = released(table, "verbatim")
        self.blocks = released(table, "blocks")
        self.templates = released(table, "templates")
        self.sources = template_sources(self.manifest)
        self.styles = block_styles(self.manifest)
        self.settings = kit_settings()
        self.codeowners = codeowners_of(target)

    def paths(self) -> list[str]:
        found = set(self.verbatim) | set(self.blocks) | set(self.sources)
        found |= set(self.manifest.get("rendered") or []) | {"agk.toml"}
        return sorted(found)

    def is_kit_copy(self, rel: str, data: bytes) -> bool:
        data = without_agent(rel, data)  # the project's agent line (SPEC-0066 rule 2, ADR-0663)
        mark = digest(data)
        if mark in self.verbatim.get(rel, set()):
            return True
        if any(mark in self.templates.get(src, set()) for src in self.sources.get(rel, set())):
            return True
        if digest(normalized(data)) in self.blocks.get(rel, set()):
            return True  # a file that adopt wrote whole, as its block's text
        if rel == REVIEWERS and self.is_rendered_template(rel, data):
            return True
        return (
            rel == CODEOWNERS
            and self.codeowners is not None
            and data == lf(self.codeowners.encode("utf-8"))
        )

    def is_rendered_template(self, rel: str, data: bytes) -> bool:
        """A released template of REL with its one maintainers handle filled in, as init and
        adopt write it (`init.apply_setup`; brief #1892 answer 4)."""
        try:
            back = placeholder_text(data.decode("utf-8"))
        except UnicodeDecodeError:
            return False
        if back is None:
            return False
        mark = digest(back.encode("utf-8"))
        return any(mark in self.templates.get(src, set()) for src in self.sources.get(rel, set()))

    def is_kit_block(self, rel: str, inner: str) -> bool:
        data = inner.encode("utf-8")
        if digest(normalized(data)) in self.blocks.get(rel, set()):
            return True
        if digest(data) in self.verbatim.get(rel, set()):
            return True
        return (
            rel == CODEOWNERS
            and self.codeowners is not None
            and (normalized(data) == normalized(self.codeowners.encode("utf-8")))
        )


def changed(rel: str, entries: list[str], why: str) -> Item:
    cls = path_class(rel, entries)
    return Item(rel, "changed", f" (path class {cls}: {why}; kept for you to decide)")


def agk_toml_item(target: Path, reader: Reader, entries: list[str]) -> Item:
    try:
        data = tomllib.loads((target / "agk.toml").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return changed("agk.toml", entries, "not readable TOML")
    unknown = foreign_settings(data, reader.settings)
    if unknown:
        return changed("agk.toml", entries, f"settings the kit does not read: {', '.join(unknown)}")
    return Item("agk.toml", "delete", " (the kit's settings only)")


def like(raw: bytes, content: str) -> bytes:
    """CONTENT (LF) with the line ends of RAW: a CRLF project file stays CRLF."""
    data = content.encode("utf-8")
    return data.replace(b"\n", b"\r\n") if b"\r\n" in raw else data


def block_item(
    rel: str, text: str, style: str, reader: Reader, entries: list[str], raw: bytes = b""
) -> Item:
    state, begin, end, lines = locate(text, style)
    if state == "broken":
        return changed(rel, entries, "broken or duplicated agk block")
    if state == "none":
        return changed(rel, entries, "differs from every released copy")
    if not reader.is_kit_block(rel, "".join(lines[begin + 1 : end])):
        return changed(rel, entries, "the agk block differs from every released copy")
    rest = [*lines[:begin], *lines[end + 1 :]]
    if not "".join(rest).strip():
        return Item(rel, "delete", " (the kit's block only)")
    kept = sum(1 for ln in rest if ln.strip())
    content = like(raw, "".join(rest))
    return Item(rel, "edit", f" (agk block removed; project lines kept: {kept})", content=content)


def classify(target: Path, rel: str, reader: Reader, entries: list[str]) -> Item | None:
    path = target / rel
    if not path.exists() and not path.is_symlink():
        return None
    if passes_symlink(target, rel) or not path.is_file():
        return changed(rel, entries, "not a regular file")
    if rel == "agk.toml":
        return agk_toml_item(target, reader, entries)
    raw = path.read_bytes()
    data = lf(raw)
    if reader.is_kit_copy(rel, data):
        return Item(rel, "delete", " (unchanged kit file)")
    style = reader.styles.get(rel)
    if style in MARKERS:
        try:
            return block_item(rel, data.decode("utf-8"), style, reader, entries, raw)
        except UnicodeDecodeError:
            return changed(rel, entries, "not readable as text")
    return changed(rel, entries, "differs from every released copy")


def makefile_item(target: Path, plan: Plan) -> None:
    """When agk.mk goes and the project keeps its Makefile, the kit's line `include agk.mk` goes."""
    if not any(i.rel == "agk.mk" and i.action == "delete" for i in plan.items):
        return
    path = target / "Makefile"
    if passes_symlink(target, "Makefile") or not path.is_file():
        return
    current = next((i for i in plan.items if i.rel == "Makefile"), None)
    if current is not None and current.action == "delete":
        return
    try:
        raw = path.read_bytes()
        lines = lf(raw).decode("utf-8").splitlines(keepends=True)
    except (OSError, UnicodeDecodeError):
        return
    rest = [ln for ln in lines if not INCLUDE.match(ln.rstrip("\r\n"))]
    if len(rest) == len(lines):
        return
    detail = " (the kit's line `include agk.mk` removed"
    if current is not None:
        detail += "; the rest differs from every released copy, kept for you to decide"
        plan.items.remove(current)
    detail += "; targets that call agk-* are yours to change)"
    plan.items.append(Item("Makefile", "edit", detail, content=like(raw, "".join(rest))))


def text_of(target: Path, rel: str) -> str | None:
    path = target / rel
    if passes_symlink(target, rel) or not path.is_file():
        return None
    try:
        return lf(path.read_bytes()).decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def project_mk_items(target: Path, plan: Plan) -> None:
    """Brief #2039 answers 1 and 9: when agk.mk goes, a kept project.mk stays loadable."""
    agk_mk, project = text_of(target, "agk.mk"), text_of(target, "project.mk")
    if project is None or agk_mk is None or "agk.mk" not in {i.rel for i in plan.of("delete")}:
        return
    rest = [ln for ln in project.splitlines(keepends=True) if not INCLUDE.match(ln.rstrip("\n"))]
    if "".join(rest) != project:
        raw = (target / "project.mk").read_bytes()
        project = "".join(rest)
        detail = " (the kit's line `include agk.mk` removed)"
        plan.items.append(Item("project.mk", "edit", detail, content=like(raw, project)))
    now = next((i for i in plan.items if i.rel == "Makefile"), None)
    kept = None if now is not None and now.action == "delete" else text_of(target, "Makefile")
    if now is not None and now.action == "edit":
        kept = lf(now.content or b"").decode("utf-8")
    elif kept is None and (now is None or now.action != "delete"):
        if os.path.lexists(target / "Makefile"):
            return  # a symlink or a file not read as UTF-8: kept for the person, as main keeps it
    new, names = handover.make_carry(agk_mk, project, kept)
    if new is None:
        return
    detail = f" (keeps project.mk loadable: {len(names)} settings carried: {', '.join(names)})"
    if now is not None:
        plan.items.remove(now)
        detail = detail[:-1] + "; " + now.detail.lstrip(" (") if now.action == "edit" else detail
    plan.items.append(Item("Makefile", "edit", detail, content=new.encode("utf-8")))


def pyproject_item(target: Path, plan: Plan, removed) -> None:
    """Brief #2039 answer 2: pytest's pythonpath and testpaths lose each removed entry."""
    at = next((n for n, i in enumerate(plan.items) if i.rel == "pyproject.toml"), None)
    if at is None or plan.items[at].action not in ("kept", "edit"):
        return
    item = plan.items[at]
    if item.action == "kept" and text_of(target, "pyproject.toml") is None:
        return  # a symlink or an unreadable file stays as it is
    raw = item.content if item.action == "edit" else (target / "pyproject.toml").read_bytes()
    try:
        new, keys = handover.pytest_paths(lf(raw or b"").decode("utf-8"), removed)
    except (ValueError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        why = "its pytest settings may name removed paths and cannot be edited"
        plan.items[at] = changed("pyproject.toml", plan.entries, why)
        return
    if keys:
        note = f"pytest settings that name removed paths taken out: {', '.join(keys)}"
        old = item.detail.strip(" ()") if item.action == "edit" else "the rest kept"
        plan.items[at] = Item("pyproject.toml", "edit", f" ({note}; {old})", like(raw or b"", new))


def own_files(target: Path) -> list[str]:
    found: list[str] = []
    for rel in OWN_FILES:
        if (target / rel).is_file():
            found.append(rel)
    for top in OWN_DIRS:
        if top == "tests/":
            continue  # the tests are kept and are not documents to list
        base = target / top
        if base.is_dir():
            for path in sorted(base.rglob("*")):
                rel = path.relative_to(target).as_posix()
                if path.is_file() and own_work(rel):
                    found.append(rel)
    return sorted(found)


TOOL_AGK = re.compile(r"^\s*\[\s*tool\s*\.\s*agk\s*(\]|\.)")
TABLE_HEAD = re.compile(r"^\s*\[")


def legacy_stamp(target: Path) -> bool:
    """True for a legacy install (kits 0.1.0 and 0.2.0): no agk.toml, and a `[tool.agk]` table
    with a version in pyproject.toml, as `upgrade.py` reads it."""
    path = target / "pyproject.toml"
    if (target / "agk.toml").exists() or not path.is_file():
        return False
    try:
        table = tomllib.loads(path.read_text(encoding="utf-8")).get("tool", {}).get("agk")
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return False
    return isinstance(table, dict) and isinstance(table.get("version"), str)


def without_stamp(target: Path, entries: list[str]) -> Item:
    """pyproject.toml without the kit's `[tool.agk]` table (and its sub-tables); every other line
    stays, checked with tomllib; anything else is listed and kept."""
    path = target / "pyproject.toml"
    raw = path.read_bytes()
    text = lf(raw).decode("utf-8")
    lines = text.splitlines(keepends=True)
    kept, inside = [], False
    for line in lines:
        if TABLE_HEAD.match(line):
            inside = bool(TOOL_AGK.match(line))
        if not inside:
            kept.append(line)
    while len(kept) > 1 and not kept[-1].strip() and not kept[-2].strip():
        kept.pop()
    new = "".join(kept)
    try:
        before, after = tomllib.loads(text), tomllib.loads(new)
    except tomllib.TOMLDecodeError:
        return changed("pyproject.toml", entries, "the [tool.agk] stamp cannot be taken out")
    before.get("tool", {}).pop("agk", None)
    if not before.get("tool", True):
        before.pop("tool")
    if after != before:
        return changed("pyproject.toml", entries, "the [tool.agk] stamp cannot be taken out")
    if not new.strip():
        return Item("pyproject.toml", "delete", " (the kit's [tool.agk] stamp only)")
    detail = " (the kit's legacy [tool.agk] stamp removed; the rest kept)"
    return Item("pyproject.toml", "edit", detail, content=like(raw, new))


def build_plan(target: Path, kit_root: Path, agreed: tuple[str, ...] = ()) -> Plan:
    legacy = legacy_stamp(target)
    if not (target / "agk.toml").is_file() and not legacy:
        raise Refusal("agk.toml is missing (path class agk.toml): no kit installed")
    listed = target / "config" / "protected-paths.txt"
    entries = read_list(listed.read_text(encoding="utf-8")) if listed.is_file() else []
    reader = Reader(target, kit_root)
    plan = Plan(entries=entries, name=target.name)
    try:  # read before the plan deletes agk.toml (brief #2039 answers 4, 6 and 8)
        plan.settings = config_source(target)
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        plan.settings = {handover.UNREAD: True}  # unknown is never a default
    for rel in reader.paths():
        if own_work(rel):
            continue
        if rel == "pyproject.toml":
            continue  # after the loop: the stamp of a legacy install, or kept
            plan.items.append(
                Item(
                    rel,
                    "kept",
                    " (rendered from the kit's template; it may hold the project's "
                    "own settings: edit it by hand)",
                )  # fmt: skip
            )
            continue
        item = classify(target, rel, reader, entries)
        if item is not None:
            plan.items.append(item)
    pyproject = target / "pyproject.toml"
    if legacy and not passes_symlink(target, "pyproject.toml"):
        plan.items.append(without_stamp(target, entries))
    elif pyproject.is_file():
        plan.items.append(
            Item(
                "pyproject.toml",
                "kept",
                " (rendered from the kit's template; it may hold the project's "
                "own settings: edit it by hand)",
            )
        )
    makefile_item(target, plan)
    project_mk_items(target, plan)
    baseline = target / BASELINE
    if not passes_symlink(target, BASELINE.rstrip("/")) and baseline.is_dir():
        if any(p.is_file() for p in baseline.rglob("*")):
            plan.items.append(Item(BASELINE, "kept", BASELINE_DETAIL))
    packs_item(target, plan)
    if clean_layout(target):
        clean_items(target, kit_root, reader, plan, agreed)
    elif agreed:
        raise Refusal("--agreed applies only in the clean layout (setting: layout)")
    gone = {i.rel for i in plan.of("delete")}
    empty, held = emptied(target, gone) if gone else (set(), set())
    pyproject_item(target, plan, lambda word: names_removed(word, gone, empty, held))
    plan.items.sort(key=lambda i: i.rel)
    plan.own = own_files(target)
    plan.left, plan.skipped = leftovers(target, plan)
    guards(target, plan)
    return plan


def guards(target: Path, plan: Plan) -> None:
    """Brief #2039 answers 2 to 5: read only; the kept code outside docs/ and the kit's items."""
    gone = {i.rel for i in plan.of("delete")}
    mine = tuple(i.rel for i in plan.items) + ("docs/",)
    code = [(r, t) for r, t in kept_texts(target, plan) if t is not None and not r.startswith(mine)]
    kept_py = {Path(r).stem for r, _ in code if r.endswith(".py")}
    kept_py |= {Path(r).parent.name for r, _ in code if r.endswith("/__init__.py")}
    stems = {Path(r).stem for r in gone if r.endswith(".py")} - kept_py
    plan.breaks, plan.left = handover.breaks(plan.left, code, stems)
    plan.reads = handover.readers(plan.own, code)
    plan.names = handover.names_lines(code, {Path(r).name for r in gone})
    plan.project_mk = text_of(target, "project.mk") or ""


# --- the clean layout (SPEC-0071 rule 9, brief #1457, ADR-0615) -------------------------------

LICENCE = "LICENSE-AGK"
CLEAN_TEMPLATE = "kit/templates/clean-claude.md"
HISTORY_FILE = "agk-history-paths.txt"
KEPT_RECORDS = ("docs/specs/", "docs/adr/")  # Q-S0071-1: kept unless named with --agreed


def clean_layout(target: Path) -> bool:
    try:
        data = tomllib.loads((target / "agk.toml").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return False
    kit = data.get("kit")
    return isinstance(kit, dict) and kit.get("layout") == "plugin"


def agreed_files(target: Path, agreed: tuple[str, ...]) -> list[str]:
    """Every file of the project's records that a `--agreed` path names; anything else refused."""
    found: list[str] = []
    for raw in agreed:
        rel = raw.replace("\\", "/").strip("/")
        path = target / rel
        bad = not rel or rel.startswith("/") or ".." in rel.split("/")
        if bad or passes_symlink(target, rel) or not own_work(rel + ("/" if path.is_dir() else "")):
            raise Refusal("--agreed names a path that is not a project record (setting: --agreed)")
        files = [path] if path.is_file() else sorted(path.rglob("*")) if path.is_dir() else []
        files = [p for p in files if p.is_file() and not p.is_symlink()]
        if not files:
            raise Refusal("--agreed names a record that does not exist (setting: --agreed)")
        found += [p.relative_to(target).as_posix() for p in files]
    return sorted({rel for rel in found if own_work(rel)})


def short_claude(target: Path, kit_root: Path) -> Item | None:
    """The short CLAUDE.md the migration wrote: deleted, or edited to the project's own lines."""
    from init import render, slug  # noqa: PLC0415 - only the clean layout

    try:
        data = tomllib.loads((target / "agk.toml").read_text(encoding="utf-8"))
        version = str(data["kit"].get("plugin_version", ""))
        text = (kit_root / CLEAN_TEMPLATE).read_text(encoding="utf-8")
        short = render(text, {"project": slug(target.name), "kit_version": version}, CLEAN_TEMPLATE)
        raw = (target / "CLAUDE.md").read_bytes()
        now = lf(raw).decode("utf-8")
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError, Refusal):
        return None
    if not now.startswith(short):
        return None
    rest = now[len(short) :].lstrip("\n")
    if not rest.strip():
        return Item("CLAUDE.md", "delete", " (the short CLAUDE.md of the clean layout)")
    return Item(
        "CLAUDE.md", "edit", " (the short CLAUDE.md removed; project lines kept)", like(raw, rest)
    )


def history_paths(target: Path, kit_root: Path) -> list[str]:
    """Every path of every release row of the table that `git log --all` finds (rule 9)."""
    rows = load_table(kit_root)["releases"].values()
    kit = {
        rel
        for row in rows
        for name in ("verbatim", "blocks", "templates")
        for rel in row.get(name) or {}
    }
    out = git(
        target,
        "-c",
        "core.quotepath=off",
        "log",
        "--all",
        "-m",
        "--no-renames",
        "--name-only",
        "--format=",
    )
    if out.returncode != 0:
        raise Refusal("git cannot read the history (path class .git/)")
    seen = {ln for ln in out.stdout.splitlines() if ln}
    return sorted(rel for rel in kit & seen if not own_work(rel))


def clean_items(
    target: Path, kit_root: Path, reader: Reader, plan: Plan, agreed: tuple[str, ...]
) -> None:
    plan.clean = True
    put = {i.rel: i for i in plan.items}
    if (target / LICENCE).is_file() and not passes_symlink(target, LICENCE):
        put[LICENCE] = Item(LICENCE, "delete", " (the licence; the clean layout removes it)")
    if (target / "CLAUDE.md").is_file() and put.get(
        "CLAUDE.md", Item("", "changed")
    ).action == "changed":
        short = short_claude(target, kit_root)
        if short is not None:
            put["CLAUDE.md"] = short
    for rel in agreed_files(target, agreed):
        put[rel] = Item(rel, "delete", " (an agreed record)")
    plan.items = list(put.values())
    plan.history = history_paths(target, kit_root)
    blocks = set(reader.styles) | set(reader.blocks)
    plan.shared = [rel for rel in plan.history if rel in blocks]


def history_lines(plan: Plan) -> list[str]:
    """Rule 9 and the brief's answer 2: printed, never run; the repository owner's act."""
    if not plan.history:
        return ["History clean-up: no kit path in the history; nothing to clean"]
    lines = [
        "History clean-up (printed, never run; the repository owner's act):",
        f"save the history paths below, one per line, to {HISTORY_FILE} outside the repository, "
        "then in a fresh clone run: git filter-repo --invert-paths --paths-from-file "
        f"{HISTORY_FILE} (verify: the git filter-repo options for a path list)",
    ]
    lines += [f"history path: {rel}" for rel in plan.history]
    if plan.shared:
        lines.append(
            f"shared with the project's own lines: {', '.join(plan.shared)} (their own lines leave "
            "the history too; drop a path from the list to keep it)"
        )
    return [
        *lines,
        "checklist:",
        "- the customer's choice: clean the history where its audit and retention policy allows; "
        "else keep it and record the decision in the project",
        "- the customer's written agreement, before any rewrite",
        "- branch protections paused and restored by the repository's administrator",
        "- every clone made again after the rewrite",
        "- the kit never runs this, never force-pushes and changes no GitHub setting",
    ]


# --- the lines left in the project's own files (brief #1443, ADR-0604) --------------------------

LEFT_MAX, LEFT_BYTES = 40, 1024 * 1024
RECORDS = ("docs/adr/", "docs/runs/", "CHANGELOG.md")
SETTINGS = ("config/", ".github/", "agk.toml")


TOKEN = re.compile(r"[\w./-]+")


def emptied(target: Path, gone: set[str]) -> tuple[set[str], set[str]]:
    """The directories the removal empties, and those of them that held a removed file."""
    held = {rel.rsplit("/", 1)[0] for rel in gone if "/" in rel}
    tops = {"/".join(d.split("/")[:n]) for d in held for n in range(1, d.count("/") + 2)}
    empty = set()
    for top in tops:
        rest = (
            p.relative_to(target).as_posix()
            for p in (target / top).rglob("*")
            if (p.is_file() or p.is_symlink()) and "__pycache__" not in p.parts
        )
        if all(r in gone for r in rest):
            empty.add(top)
    return empty, held & empty


def names_removed(word: str, gone: set[str], empty: set[str], held: set[str]) -> bool:
    """WORD names a removed path as whole segments: a removed file, an emptied directory, or a
    path inside a directory that held a removed file (`scripts/agkx/` is none of them)."""
    while word.startswith("./"):
        word = word[2:]
    word = word.rstrip(".,:;").rstrip("/")
    if word in gone or word in empty:
        return True
    parts = word.split("/")
    return any("/".join(parts[:n]) in held for n in range(1, len(parts)))


def kept_texts(target: Path, plan: Plan):
    """(rel, text) of each file kept, as the plan leaves it; text None for a binary, large or
    unreadable file. The removed files and `.git/` are never read."""
    gone = {i.rel for i in plan.of("delete")}
    edited = {i.rel: i.content or b"" for i in plan.of("edit")}
    for root, dirs, files in os.walk(target):
        dirs[:] = sorted(d for d in dirs if d not in (".git", "__pycache__"))
        for name in sorted(files):
            path = Path(root) / name
            rel = path.relative_to(target).as_posix()
            if rel in gone or path.is_symlink():
                continue
            if rel not in edited and not path.is_file():
                continue  # a named pipe or a device file is never opened
            try:
                data = edited[rel] if rel in edited else path.read_bytes()
                if len(data) > LEFT_BYTES or b"\0" in data[:8192]:
                    raise UnicodeError
                yield rel, data.decode("utf-8")
            except (UnicodeError, OSError):  # binary, large, or unreadable: counted only
                yield rel, None
    for rel, data in edited.items():
        if not (target / rel).exists():  # a file the plan writes new (brief #2039 answer 1)
            yield rel, data.decode("utf-8", "replace")


def leftovers(target: Path, plan: Plan) -> tuple[list[tuple[str, int, str]], int]:
    """The lines of files kept that name a path the plan removes; read only (answer 3); binary,
    large or unreadable files are only counted."""
    gone = {i.rel for i in plan.of("delete")}
    if not gone:
        return [], 0
    empty, held = emptied(target, gone)
    found: list[tuple[str, int, str]] = []
    skipped = 0
    for rel, text in kept_texts(target, plan):
        if text is None:
            skipped += 1
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if any(names_removed(w, gone, empty, held) for w in TOKEN.findall(line)):
                found.append((rel, n, line.strip()))
    found.sort(key=lambda f: (f[0].startswith(RECORDS), not f[0].startswith(SETTINGS), f[0], f[1]))
    return found, skipped


def left_lines(plan: Plan) -> list[str]:
    """`Left in your files:` (answers 1, 2 and 5): settings and other files first, then records."""
    lines = [f"Left in your files: {len(plan.left)} lines name removed kit paths"]
    if not plan.left:
        lines = ["Left in your files: none"]
    group = None
    for rel, n, text in plan.left[:LEFT_MAX]:
        now = "records, keep as written:" if rel.startswith(RECORDS) else "tidy by hand:"
        if now != group:
            lines.append(group := now)
        lines.append(f"{rel}:{n}: {text}")
    if len(plan.left) > LEFT_MAX:
        lines.append(f"and {len(plan.left) - LEFT_MAX} more")
    if plan.skipped:
        lines.append(f"skipped: {plan.skipped} binary, large or unreadable files")
    return lines


def protected_classes(paths: list[str], entries: list[str]) -> list[str]:
    found: list[str] = []
    for rel in paths:
        for entry in entries:
            if matches(rel, entry):
                if entry not in found:
                    found.append(entry)
                break
    return found


def adr_skeleton(title: str, classes: list[str]) -> list[str]:
    if not classes:
        return []
    names = ", ".join(f"`{c}`" for c in classes)
    return [
        f"Protected classes: {names}",
        "The project's check needs an ADR in the same pull request that names each class. "
        "Skeleton (write the ADR yourself; the tool writes none):",
        f"# ADR-NNNN: {title}",
        "- Status: Proposed",
        "- Date: YYYY-MM-DD",
        "- Deciders: maintainers",
        "- Related: none",
        "- Requirements: REQ-nnn",
        f"Protected classes: {names}",
        "## Context",
        "## Decision",
    ]


def ruleset_name(kit_root: Path) -> str:
    try:
        data = json.loads((kit_root / RULESET).read_text(encoding="utf-8"))
        name = data["ruleset"]["name"]
    except (OSError, ValueError, KeyError, TypeError):
        return "the ruleset of the default branch"
    return f'"{name}"' if isinstance(name, str) else "the ruleset of the default branch"


def github_lines(kit_root: Path) -> list[str]:
    """Answer 4: printed, never done; each is a person's act with admin rights."""
    return [
        "GitHub (print only; each is a person's act with admin rights; this tool does none):",
        f"- sessions: {STOP_SESSIONS}",
        f"- ruleset: delete or relax the ruleset {ruleset_name(kit_root)} of the default branch "
        "(Settings, Rules, Rulesets); its required checks name workflows this removal deletes; "
        "local mode has no ruleset: skip this line",
        f"- environment: delete the `{MERGE_ENVIRONMENT}` environment and its secret "
        f"{MERGE_SECRET} (Settings, Environments), which the merger workflow used",
        f"- branches: delete the branches named {BUILDER_BRANCHES} that builders left, once their "
        "pull requests are merged or closed",
        f"- labels: delete {', '.join(LABELS)}",
        f'- issues: close the issue "{RED_TITLE}" (label agk-brief) and the open issues labelled '
        f"{', '.join(ISSUE_LABELS[:-1])} and {ISSUE_LABELS[-1]}",
        "- plugin: on each machine, "
        + " and then ".join(f"`{c}`" for c in PLUGIN_COMMANDS)
        + " (verify)",
        ORDER,
    ]


def report(
    plan: Plan, kit_root: Path, write: bool, docs: bool, handing: bool = False
) -> list[str]:
    """The plan's lines, then the groups of GROUPS in order, each with the lines that follow it."""
    body: dict[str, list[str]] = {name: [] for name in GROUPS}
    tail: dict[str, list[str]] = {name: [] for name in GROUPS}
    body["breaks"] = handover.breaks_lines(plan.breaks)
    body["notes"] = ["notes: the lines below name a removed path and run nothing"]
    body["notes"] += left_lines(plan)
    lines = tail["keep"]
    if docs:
        body["keep"] = handover.keep_lines(plan.reads)
        lines += [f"remove by hand: {rel}" for rel in plan.own if rel not in plan.reads]
        lines.append(
            "the tool never deletes the project's own documents: delete those you no longer want "
            "in your own change"
        )
    elif plan.clean:
        named = {i.rel for i in plan.of("delete")}
        stay = [d for d in KEPT_RECORDS if not any(r.startswith(d) for r in named)]
        if stay:
            lines.append(
                f"kept: the specs and decisions ({', '.join(stay)}) by default (Q-S0071-1)"
            )
        lines.append("kept: every other record not named with --agreed, the code and the tests")
    else:
        lines.append(
            "kept: the project's own work (requirements, ADRs, specs, briefs, the vision, design "
            "documents, docs/runs/, tests); --remove-docs lists it"
        )
    body["names"] = plan.names
    lines = tail["names"]
    gone, edited, kept = len(plan.of("delete")), len(plan.of("edit")), len(plan.of("changed"))
    if not gone and not edited:
        lines.append(f"nothing to remove; {kept} changed kit files listed")
    elif write:
        lines.append(
            f"branch {BRANCH}: deleted {gone} files, edited {edited}; {kept} changed kit files "
            "listed and kept; nothing was committed"
        )
    else:
        lines.append(
            f"dry run: {gone} files would be deleted, {edited} edited; {kept} changed kit files "
            "listed; nothing was written"
        )
    command = str(plan.settings.get("project_tests") or "")
    unread = handover.UNREAD in plan.settings
    body["check"] = handover.check_lines(command, plan.project_mk, unread)
    lines = tail["check"]
    touched = [i.rel for i in plan.items if i.action in ("delete", "edit")]
    if not handing:  # the history the ADR would sit in is replaced (Q-UH-1)
        classes = protected_classes(touched, plan.entries)
        lines += adr_skeleton("Remove agk from the project", classes)
    lines += github_lines(kit_root)
    if plan.clean:
        lines += history_lines(plan)
    if handing:
        gh = {"stop": STOP_SESSIONS, "labels": LABELS, "issues": ISSUE_LABELS, "red": RED_TITLE}
        gh["env"] = MERGE_ENVIRONMENT
        body["hand-over"] = handover.lines(
            plan.settings, ruleset_name(kit_root), plan.name, plan.origin, gh
        )
    lines = [f"{i.action} {i.rel}{i.detail}" for i in plan.items]
    for name in GROUPS:
        lines += body[name] + tail[name]
    if write and (gone or edited) and handing:
        lines.append(
            f"next: review the change on the branch {BRANCH}, then follow the hand-over lines "
            "above: the fresh commit replaces the history, so no pull request is opened"
        )
    elif write and (gone or edited):
        lines.append(
            f"next: review the change on the branch {BRANCH}, commit it, push it and open one "
            "pull request; git reverts it if you change your mind"
        )
    elif gone or edited:
        lines.append("next: run again with --write to build the branch")
    return lines


# --- git: one new branch, nothing committed -----------------------------------------------------


def git(target: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", *args], cwd=target, capture_output=True, text=True, encoding="utf-8"
    )


def new_branch(target: Path, name: str) -> None:
    """Refuse a work tree with changes or an existing branch NAME, then switch to a new NAME."""
    status = git(target, "status", "--porcelain")
    if status.returncode != 0:
        raise Refusal("git cannot read the work tree (path class .git/)")
    if status.stdout.strip():
        raise Refusal("the work tree has changes; commit or stash them first (path class .git/)")
    if git(target, "rev-parse", "--verify", "--quiet", f"refs/heads/{name}").returncode == 0:
        raise Refusal(f"the branch {name} exists already (path class .git/)")
    if git(target, "switch", "-q", "-c", name).returncode != 0:
        raise Refusal(f"git cannot make the branch {name} (path class .git/)")


def remove(target: Path, rel: str) -> None:
    """Delete one file (and, for a script, its bytecode in `__pycache__/`, which the kit's
    .gitignore hid), then each directory below TARGET that the deletion emptied."""
    path = target / rel
    path.unlink()
    cache = path.parent / "__pycache__"
    if path.suffix == ".py" and cache.is_dir() and not cache.is_symlink():
        for pyc in cache.glob(f"{path.stem}.*.pyc"):
            pyc.unlink()
        try:
            cache.rmdir()
        except OSError:
            pass
    parent = path.parent
    while parent != target and target in parent.parents:
        try:
            parent.rmdir()
        except OSError:
            break
        parent = parent.parent


def apply(target: Path, plan: Plan) -> None:
    for item in plan.of("edit"):
        dest = target / item.rel
        # a new file of a random name, created exclusively: a symlink planted beside is not followed
        handle, name = tempfile.mkstemp(prefix=f".{dest.name}.", suffix=".agk", dir=dest.parent)
        try:
            with os.fdopen(handle, "wb") as out:
                out.write(item.content or b"")
            os.replace(name, dest)
        finally:
            if os.path.lexists(name):
                os.unlink(name)
    for item in plan.of("delete"):
        remove(target, item.rel)


# --- pause (answer 1) ---------------------------------------------------------------------------


def paused_text(text: str) -> str:
    """agk.toml with the top-level line `paused = true`: a top-level `paused = false` is replaced,
    otherwise the line goes before the first line that is neither blank nor a comment, so it is
    never inside a table or a value that spans lines."""
    lines = text.splitlines(keepends=True)
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("["):
            break
        if re.match(r"^paused\s*=\s*false\s*(#.*)?$", stripped):
            lines[i] = PAUSE_LINE + "\n"
            return "".join(lines)
    for i, line in enumerate(lines):
        if line.strip() and not line.lstrip().startswith("#"):
            lines.insert(i, PAUSE_LINE + "\n")
            return "".join(lines)
    sep = "" if not text or text.endswith("\n") else "\n"
    return text + sep + PAUSE_LINE + "\n"


def pause(target: Path, write: bool) -> int:
    path = target / "agk.toml"
    if legacy_stamp(target):
        raise Refusal(
            "legacy install (stamp [tool.agk] in pyproject.toml): that kit cannot be paused; "
            "upgrade first with /agk:upgrade (path class pyproject.toml)"
        )
    if not path.is_file() or passes_symlink(target, "agk.toml"):
        raise Refusal("agk.toml is missing (path class agk.toml): no kit installed")
    try:
        if paused(target):
            print("nothing to do: agk paused already (setting: paused in agk.toml)")
            return 0
    except CheckError as exc:
        raise Refusal(str(exc)) from None
    new = paused_text(path.read_text(encoding="utf-8"))
    try:
        if tomllib.loads(new).get("paused") is not True:
            raise ValueError
    except (tomllib.TOMLDecodeError, ValueError):
        raise Refusal(
            "the line cannot be added at the top level (setting: paused in agk.toml)"
        ) from None
    listed = target / "config" / "protected-paths.txt"
    entries = read_list(listed.read_text(encoding="utf-8")) if listed.is_file() else []
    if write:
        new_branch(target, PAUSE_BRANCH)
        path.write_text(new, encoding="utf-8")
    print(f"edit agk.toml (adds the top-level line `{PAUSE_LINE}`)")
    if write:
        print(f"branch {PAUSE_BRANCH}: agk.toml edited; nothing was committed")
    else:
        print("dry run: 1 file would be edited; nothing was written")
    for line in adr_skeleton("Pause agk", protected_classes(["agk.toml"], entries)):
        print(line)
    print(
        "while paused, governance and proof report success with the one line `agk paused`, the "
        "router writes no label and no session acts; removing the line resumes, nothing is deleted"
    )
    if write:
        print(
            f"next: write the ADR on the branch {PAUSE_BRANCH}, commit, push and open one pull "
            "request"
        )
    else:
        print("next: run again with --write to build the branch")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    agreed: list[str] = []
    while "--agreed" in args:
        at = args.index("--agreed")
        if at + 1 >= len(args) or args[at + 1].startswith("-"):
            print(USAGE, file=sys.stderr)
            return 2
        agreed.append(args.pop(at + 1))
        args.pop(at)
    flags = {"--write", "--remove-docs", "--pause", "--handover"}
    rest = [a for a in args if a not in flags]
    if len(rest) != 1 or rest[0].startswith("-") or len(set(args) & flags) != len(args) - 1:
        print(USAGE, file=sys.stderr)
        return 2
    write, docs, pausing = "--write" in args, "--remove-docs" in args, "--pause" in args
    handing = "--handover" in args
    if pausing and (docs or agreed):
        print(USAGE, file=sys.stderr)
        return 2
    if pausing and handing:
        print("refused: --handover does not go with --pause (setting: --handover)")
        return 1
    try:
        problem = check_interpreter(tuple(sys.version_info[:3]))
        if problem:
            raise Refusal(problem)
        target = Path(rest[0])
        if not target.is_dir():
            raise Refusal("TARGET is not an existing directory (path class: the target root)")
        target = target.resolve()
        kit_root = Path(KIT_ROOT)
        if target == kit_root or kit_root in target.parents:
            raise Refusal("TARGET is the kit checkout or inside it (path class kit/)")
        if not (target / ".git").exists():
            raise Refusal("TARGET is not a git work tree (path class .git/)")
        if pausing:
            return pause(target, write)
        plan = build_plan(target, kit_root, tuple(agreed))
        if handing:
            problem = handover.refusal(plan.settings)
            if problem:
                raise Refusal(problem)
            plan.origin = "origin" in git(target, "remote").stdout.split()
        if write and (plan.of("delete") or plan.of("edit")):
            new_branch(target, BRANCH)
            apply(target, plan)
    except Refusal as exc:
        print(f"refused: {exc}")
        return 1
    except (OSError, ValueError, KeyError):
        print(
            "error: cannot read or write the target or the kit sources "
            "(path class: the target root)"
        )
        return 3
    for line in report(plan, kit_root, write, docs, handing):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
