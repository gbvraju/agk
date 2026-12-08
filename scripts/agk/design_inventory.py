# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The inventory check (SPEC-0037 rule 3). Installed: `kit/manifest.json` lists it in `verbatim`,
and `check_design.py` imports it.

`inventory_problems(root)` reads `docs/design/inventory.md` and `docs/requirements.md` and returns
one `rule 3: docs/design/inventory.md: <screen or REQ id>: <what>` for each problem: an empty slot
(a `- <field>:` line with nothing after the colon), a requirement without a section or with neither
screens nor a `no screen:` reason, a section for no requirement, a screen named by a requirement
with no section, a screen id that is not a lower-case slug, a screen listed twice, a pattern that is
not one of the standard's, a link to an unknown screen (a screen that links nowhere reads `none`),
a screen without `default` or a required state, a state that is neither `yes` nor `n/a: <reason>`,
a missing part and a line that is not a field of the inventory. On the path from an idea an
`### M<n> — <milestone>` section (`design.py inventory`, amendment 217) is checked like a
requirement's, with `- Sources:` in place of `- Specs:`. An inventory with no screen fails, naming
SPEC-0037 rule 3 and the path class `docs/design/`, when a discovery document of `docs/discovery/`
says `- Screens: yes` or `open` outside its quoted blocks (brief #1756), read by `screens_line`,
the one reader of that line, past a quoted problem with its own `## ` lines (brief #1889).
A screen section may carry `- Sources:`, the page it was written from on the prototype path,
and `- Inspiration:`, the inspiration of `docs/design/inspirations.md` it follows (brief #2181),
and `all_out_problems(root)`, run by `check_design.py`, fails each imported version whose
`map.md` rows are all `out:` while the inventory lists no screen or is absent, naming SPEC-0037
rule 15 and the path class `docs/design/imported/` (amendment 219, brief #1779). While the
inventory's digest has its `inventory` sign-off row, a product requirement with no section waits
for an inventory pull request and is no problem (`waiting_requirements`, amendment 243, brief
#1930); a changed or unsigned inventory is checked in full. It names the
rule and the screen, never a value. With `[delivery] work_type = "mobile"` every screen needs a
`- State offline: yes`, never `n/a` (brief #2178, ADR-0902); `offline_problems(root)`, the one
reader of that line, is also the mobile `offline-states` gate's `design` step, and in
`mode = "adopt"` that gate's baseline holds it instead (SPEC-0072 rule 7). A screen may carry
`- Permission <name>: <purpose>` lines (brief #2361, ADR-0976); with `work_type = "mobile"` each
needs a purpose and the screen a `- State denied: yes`, read by `permission_problems(root)`, also
the `permission-states` gate's step, held the same way in `mode = "adopt"`. Files only: no
network, no model, nothing written.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import design_signoff
import design_standard
from common import PROJECT_FIRST_REQ, config_source, load_config, parse_requirements

INVENTORY = "docs/design/inventory.md"
REQUIREMENTS = "docs/requirements.md"
PARTS = ("Requirements", "Screens")
REQ_HEADING = re.compile(r"^(REQ-\d{3})(?:\s+—.*)?$")
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*$")
FIELD = re.compile(r"^- ([A-Za-z][\w -]*?):(.*)$")
NO_SCREEN = re.compile(r"^no screen:(.*)$")
NOT_APPLICABLE = re.compile(r"^n/a:(.*)$")
REQ_FIELDS = ("Specs", "Screens")
MILESTONE_HEADING = re.compile(r"^(M\d+) — \S")
MILESTONE_FIELDS = ("Sources", "Screens")
DISCOVERY = "docs/discovery"
DISCOVERY_SCREENS = re.compile(r"^- Screens: (yes|no|open)$")
QUOTE_START = re.compile(r"^<!-- agk:(problem|answer) sha256=[0-9a-f]{64} -->$")
QUOTE_END = ("<!-- agk:problem-end -->", "<!-- agk:answer-end -->")
SCREEN_FIELDS = ("Flow", "Pattern", "Links to")
OPTIONAL_SCREEN_FIELDS = ("Sources", "Inspiration")  # amendment 219; brief #2181, ADR-0904
# brief #2178 (ADR-0902): a required state of every screen of a mobile project, drawn (`yes`)
OFFLINE = "State offline"
MOBILE = "mobile"
PERMISSION = "Permission "  # brief #2361 (ADR-0976): `- Permission <name>: <purpose>`
DENIED = "State denied"


def _parts(text: str) -> dict[str, list[tuple[str, list[str]]]]:
    """{part: [(heading, its `- ` lines)]} of the `## ` parts; prose and the intro are skipped."""
    parts: dict[str, list[tuple[str, list[str]]]] = {}
    sections: list[tuple[str, list[str]]] | None = None
    current: list[str] | None = None
    for line in text.splitlines():
        if line.startswith("## "):
            sections = parts.setdefault(line[3:].strip(), [])
            current = None
        elif line.startswith("### ") and sections is not None:
            current = []
            sections.append((line[4:].strip(), current))
        elif line.startswith("- ") and current is not None:
            current.append(line.rstrip())
    return parts


def _fields(where: str, lines: list[str], out: list[str]) -> dict[str, str]:
    """{field: text} of a section's lines; an empty slot or a line of no field is a problem."""
    found: dict[str, str] = {}
    for line in lines:
        match = FIELD.match(line)
        if not match:
            out.append(f"{where}: a line is not a field of the inventory")
            continue
        name, value = match.group(1).strip(), match.group(2).strip()
        if not value:
            out.append(f"{where}: the slot {name} is empty")
        found.setdefault(name, value)
    return found


def _names(text: str) -> list[str]:
    return [n.strip() for n in text.split(",") if n.strip()]


def _requirement_problems(
    sections: list[tuple[str, list[str]]],
    known: list[str],
    screens: set[str],
    out: list[str],
    waiting: frozenset[str] = frozenset(),
) -> None:
    seen: set[str] = set()
    for heading, lines in sections:
        match = REQ_HEADING.match(heading) or MILESTONE_HEADING.match(heading)
        if not match:
            out.append("a requirement section is not headed by its id")
            continue
        req = match.group(1)
        if req in seen:
            out.append(f"{req}: the requirement has more than one section")
            continue
        seen.add(req)
        milestone = req.startswith("M")
        if not milestone and req not in known:
            out.append(f"{req}: the section names no requirement")
            continue
        found = _fields(req, lines, out)
        allowed = MILESTONE_FIELDS if milestone else REQ_FIELDS
        for name in found:
            if name not in allowed:
                out.append(f"{req}: a line is not a field of the inventory")
        if allowed[0] not in found:
            out.append(f"{req}: the field {allowed[0]} is missing")
        text = found.get("Screens", "")
        reason = NO_SCREEN.match(text)
        if reason:
            if not reason.group(1).strip():
                out.append(f"{req}: the requirement has neither a screen nor a no-screen reason")
        elif "Screens" not in found:
            out.append(f"{req}: the requirement has neither a screen nor a no-screen reason")
        elif any(name not in screens for name in _names(text)):
            out.append(f"{req}: a screen it names has no section")
    for req in known:
        if req not in seen and req not in waiting:
            out.append(f"{req}: the requirement has no section")


def _state_problems(screen: str, found: dict[str, str], out: list[str]) -> None:
    states = {name[len("State ") :].strip(): text for name, text in found.items()}
    standard = set(design_standard.STATES)
    for state in design_standard.STATES:
        if state not in states:
            out.append(f"{screen}: the state {state} is missing")
    for state, text in states.items():
        if not text:
            continue  # an empty slot, already named
        reason = NOT_APPLICABLE.match(text)
        if text == "yes" or (reason and reason.group(1).strip()):
            continue
        if state in standard:
            out.append(f"{screen}: the state {state} is not yes or n/a: <reason>")
        else:
            out.append(f"{screen}: a state is not yes or n/a: <reason>")


def _screen_problems(sections: list[tuple[str, list[str]]], out: list[str]) -> None:
    names = {heading for heading, _ in sections}
    seen: set[str] = set()
    for heading, lines in sections:
        if not SLUG.match(heading):
            out.append("a screen id is not a lower-case slug")
            continue
        if heading in seen:
            out.append(f"{heading}: the screen has more than one section")
            continue
        seen.add(heading)
        found = _fields(heading, lines, out)
        for name in found:
            allowed = name in SCREEN_FIELDS or name in OPTIONAL_SCREEN_FIELDS
            if not allowed and not name.startswith(("State ", PERMISSION)):
                out.append(f"{heading}: a line is not a field of the inventory")
        for name in SCREEN_FIELDS:
            if name not in found:
                out.append(f"{heading}: the field {name} is missing")
        pattern = found.get("Pattern", "")
        if pattern and pattern not in design_standard.PATTERNS:
            out.append(f"{heading}: the pattern is not one of the standard's")
        links = found.get("Links to", "")
        if links != "none" and any(link not in names for link in _names(links)):
            out.append(f"{heading}: a link names no screen of the inventory")
        _state_problems(heading, {n: v for n, v in found.items() if n.startswith("State ")}, out)


def sectioned_requirements(text: str) -> set[str] | None:
    """The REQ ids with a section in the Requirements part, or None when there is no such part.

    `design.py inventory` reads it to add only the missing sections (brief #1185, ADR-0504).
    """
    parts = _parts(text)
    if "Requirements" not in parts:
        return None
    return {m.group(1) for heading, _ in parts["Requirements"] if (m := REQ_HEADING.match(heading))}


def screens_line(lines: list[str]) -> str | None:
    """The `- Screens:` value of a discovery document's lines, or None (brief #1889, ADR-0783).

    Read outside its quoted blocks and before its first `## ` line outside them. A quote ends only
    at its own end marker, so a person's quoted words (a vision with `## ` headings, a quoted
    Screens line or answer marker) never end the walk and are never read.
    """
    closing = None
    for raw in lines:
        line = raw.removesuffix("\r")
        if closing is not None:
            if line == closing:
                closing = None
        elif match := QUOTE_START.match(line):
            closing = QUOTE_END[0] if match.group(1) == "problem" else QUOTE_END[1]
        elif line.startswith("## "):
            return None
        elif match := DISCOVERY_SCREENS.match(line):
            return match.group(1)
    return None


def discovery_screens(root: Path) -> list[tuple[str, str]]:
    """(path, `- Screens:` value) of each discovery document that has the line (`screens_line`),
    in file name order."""
    found: list[tuple[str, str]] = []
    folder = root / DISCOVERY
    for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        if (value := screens_line(lines)) is not None:
            found.append((f"{DISCOVERY}/{path.name}", value))
    return found


def _known(root: Path) -> list[str]:
    req_path = root / REQUIREMENTS
    reqs = req_path.read_text(encoding="utf-8") if req_path.is_file() else ""
    return [r["id"] for r in parse_requirements(reqs)]


def waiting_requirements(root: Path) -> list[str]:
    """Amendment 243 (brief #1930): the product requirements with no section while the inventory's
    digest has its `inventory` row in `docs/design/signoffs.md`; [] when it has none.

    A product requirement is REQ-101 up in a project (`mode` init or adopt) and every requirement
    in the kit's own tree. A malformed sign-off table is refused (`design_signoff.parse_rows`).
    """
    digest = design_signoff.inventory_digest(root)
    rows = design_signoff.rows(root)
    if not any(r["kind"] == "inventory" and r["digest"] == digest for r in rows):
        return []
    text = (root / INVENTORY).read_text(encoding="utf-8")
    sectioned = sectioned_requirements(text) or set()
    project = load_config(root)["mode"] in ("init", "adopt")
    return [
        req
        for req in _known(root)
        if req not in sectioned and (not project or int(req[4:]) >= PROJECT_FIRST_REQ)
    ]


def offline_required(root: Path) -> bool:
    """True when `[delivery] work_type` is `mobile` (brief #2178); an unreadable file is False,
    its own check names it."""
    try:
        delivery = config_source(root).get("delivery")
    except (OSError, ValueError):
        return False
    return isinstance(delivery, dict) and delivery.get("work_type") == MOBILE


def offline_problems(root: Path) -> list[str]:
    """Brief #2178: one `<screen>: ...` per screen of the inventory whose offline state is not
    drawn (missing, or anything but `yes`); [] with no inventory. It names the screen, never a
    value."""
    path = root / INVENTORY
    if not path.is_file():
        return []
    out = []
    for heading, lines in _parts(path.read_text(encoding="utf-8")).get("Screens", []):
        found = [m.group(2).strip() for m in map(FIELD.match, lines) if m and m.group(1) == OFFLINE]
        if not found:
            out.append(f"{heading}: the state offline is missing")
        elif found[0] != "yes":
            out.append(f"{heading}: the state offline is not yes (setting: work_type)")
    return out


def permission_problems(root: Path) -> list[str]:
    """Brief #2361 (ADR-0976, SPEC-0038 rule 10): one `<screen>: ...` per screen of the inventory
    that asks a phone permission (`- Permission <name>: <purpose>`) with no purpose (empty, or
    `n/a`), a name that is not a lower-case slug, or no drawn denied state (`- State denied: yes`,
    never `n/a`: the person can always deny); [] with no inventory or no permission. It names the
    screen, never a permission or a value."""
    path = root / INVENTORY
    if not path.is_file():
        return []
    out = []
    for heading, lines in _parts(path.read_text(encoding="utf-8")).get("Screens", []):
        fields = [(m.group(1).strip(), m.group(2).strip()) for m in map(FIELD.match, lines) if m]
        asked = [(n[len(PERMISSION) :].strip(), v) for n, v in fields if n.startswith(PERMISSION)]
        if not asked:
            continue
        if any(not SLUG.match(name) for name, _ in asked):
            out.append(f"{heading}: a permission name is not a lower-case slug")
        if any(not value or NOT_APPLICABLE.match(value) for _, value in asked):
            out.append(f"{heading}: a permission has no purpose")
        denied = [v for n, v in fields if n == DENIED]
        if not denied:
            out.append(f"{heading}: the state denied is missing")
        elif denied[0] != "yes":
            out.append(f"{heading}: the state denied is not yes (setting: work_type)")
    return out


def inventory_problems(root: Path) -> list[str]:
    """The rule 3 problems of `docs/design/inventory.md`; an empty list when it passes. A product
    requirement that waits for an inventory pull request (`waiting_requirements`) is none."""
    text = (root / INVENTORY).read_text(encoding="utf-8")
    known = _known(root)
    waiting = frozenset(waiting_requirements(root))
    parts = _parts(text)
    out: list[str] = []
    for part in PARTS:
        if part not in parts:
            out.append(f"the inventory has no {part} part")
    screens = parts.get("Screens", [])
    names = {h for h, _ in screens}
    _requirement_problems(parts.get("Requirements", []), known, names, out, waiting)
    _screen_problems(screens, out)
    if offline_required(root) and load_config(root)["mode"] != "adopt":
        out += [p for p in offline_problems(root) + permission_problems(root) if p not in out]
    found = [f"rule 3: {INVENTORY}: {problem}" for problem in out]
    if not screens and {"yes", "open"} & {value for _, value in discovery_screens(root)}:
        found.append(
            "SPEC-0037 rule 3: docs/design/: the inventory lists no screen while a discovery"
            " document says the work has screens (`Screens: yes` or `open`)"
        )
    return found


def all_out_problems(root: Path) -> list[str]:
    """Amendment 219 (brief #1779): one problem per imported version whose map rows are all `out:`
    while the inventory lists no screen or is absent; [] otherwise."""
    import design_import  # it imports this module: imported here, when it is needed

    path = root / INVENTORY
    if path.is_file() and _parts(path.read_text(encoding="utf-8")).get("Screens"):
        return []
    found = []
    for version in design_import.versions(root):
        rows = design_import._rows(root / design_import.IMPORTED / version)
        if rows and all(design_import.OUT.match(target) for _, target in rows):
            found.append(
                f"SPEC-0037 rule 15: docs/design/imported/: every page of {version} is mapped out"
                " while the inventory lists no screen"
            )
    return found
