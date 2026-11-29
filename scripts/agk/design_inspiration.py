# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""A person's inspirations as the design intent (brief #2181, ADR-0904; REQ-080). Installed:
`kit/manifest.json` lists it in `verbatim`; `check_design.py` and `design.py` import it.

`docs/design/inspirations.md` holds one `## ` section per app or site whose feel the person likes,
written by the steward from the grill's `inspiration` answer and played back for the person's yes.
Each section has the four fields, once each and in any order, a value running on over indented
lines: `- Source:` (the name and, when given, ` — <https link>`), `- Liked:` (the qualities, in the
person's words), `- Patterns:` (pattern names of the design standard, or their slugs with `-` for
each space, comma separated; or `ask: <words>` when none fits, so the closest pattern is asked and
never guessed) and `- Not taken:` (what is never copied: logos, artwork, text, brand names,
markup). An answer of none writes no record.

`problems(root)` refuses a malformed section, naming the rule, `inspiration <n>` and the field,
never a value. `proposed(root)` gives each pattern of the record once, in order, with the
inspiration it follows, for `design.py inventory`. `copy_problems(root)` fails a design version,
kit (`docs/design/prototype/v<n>/`) or imported (`docs/design/imported/i<n>/`), that holds an image
or font file named in a section, a page holding a section's `Source:` name, or an `external.txt`
link to the host of its `Source:` link. `notes(root)` names each section whose pattern is to be
asked. Files only: no network, no model, nothing written.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import design_standard  # noqa: E402

RECORD = "docs/design/inspirations.md"
FIELDS = ("Source", "Liked", "Patterns", "Not taken")
ASK = "ask:"
SLUGS = {name.replace(" ", "-"): name for name in design_standard.PATTERNS}
FIELD = re.compile(r"^- ([A-Z][A-Za-z ]*?):[ \t]*(.*?)\s*$")
LINK = re.compile(r"^https://[^\s/]+\S*$")
FILE_NAME = re.compile(
    r"[\w.-]+\.(?:png|jpe?g|gif|svg|webp|avif|bmp|ico|woff2?|ttf|otf|eot)\b", re.I
)
VERSIONS = (
    ("docs/design/prototype", re.compile(r"^v[1-9]\d*$"), 5),
    ("docs/design/imported", re.compile(r"^i[1-9]\d*$"), 15),
)
PAGES = (".html", ".htm")
EXTERNAL = "external.txt"
URL = re.compile(r"https?://[^\s\"'<>]+", re.I)


def _sections(text: str) -> list[list[str]]:
    found: list[list[str]] = []
    for line in text.splitlines():
        if line.startswith("## "):
            found.append([])
        elif found:
            found[-1].append(line)
    return found


def _fields(lines: list[str], where: str, out: list[str]) -> dict[str, str]:
    """{field: value} of one section; a value runs on over indented lines."""
    found: dict[str, str] = {}
    current = None
    for line in lines:
        match = FIELD.match(line)
        if match and match.group(1) in FIELDS:
            current = match.group(1)
            if current in found:
                out.append(f"{where}: the field {current} is given twice")
            found[current] = match.group(2)
        elif line[:1] in (" ", "\t") and line.strip() and current is not None:
            found[current] = f"{found[current]} {line.strip()}".strip()
        elif line.strip():
            current = None
            out.append(f"{where}: a line is not a field of the record")
    return found


def _read(root: Path) -> tuple[list[dict[str, str]], list[str]]:
    """(the sections' fields, the problems) of the record; none when there is no record."""
    path = Path(root) / RECORD
    if not path.is_file():
        return [], []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return [], [f"rule 3: {RECORD}: the record cannot be read"]
    sections = _sections(text)
    out: list[str] = []
    if not sections:
        out.append(f"rule 3: {RECORD}: the record holds no inspiration")
    read = []
    for number, lines in enumerate(sections, 1):
        where = f"rule 3: {RECORD}: inspiration {number}"
        found = _fields(lines, where, out)
        for name in FIELDS:
            if name not in found:
                out.append(f"{where}: the field {name} is missing")
            elif not found[name]:
                out.append(f"{where}: the field {name} is empty")
        _, _, link = found.get("Source", "").partition(" — ")
        if link and not LINK.match(link.strip()):
            out.append(f"{where}: the field Source has a link that is not https")
        value = found.get("Patterns", "")
        if value and not value.startswith(ASK) and any(p is None for p in _patterns(value)):
            out.append(f"{where}: the field Patterns names a pattern that is not the standard's")
        if value.startswith(ASK) and not value[len(ASK) :].strip():
            out.append(f"{where}: the field Patterns asks with no words")
        read.append(found)
    return read, out


def _patterns(value: str) -> list[str | None]:
    names = [part.strip() for part in value.split(",") if part.strip()]
    return [n if n in design_standard.PATTERNS else SLUGS.get(n) for n in names] or [None]


def problems(root: Path) -> list[str]:
    """The problems of the record, each naming the rule, the section and the field."""
    return _read(root)[1]


def proposed(root: Path) -> list[tuple[str, str]]:
    """[(pattern, `inspiration <n>`)]: each pattern of a sound record once, in order."""
    sections, found = _read(root)
    if found:
        return []
    out: dict[str, str] = {}
    for number, fields in enumerate(sections, 1):
        if fields["Patterns"].startswith(ASK):
            continue
        for pattern in _patterns(fields["Patterns"]):
            out.setdefault(str(pattern), f"inspiration {number}")
    return list(out.items())


def notes(root: Path) -> list[str]:
    """The information lines: each section whose closest pattern is to be asked."""
    sections, found = _read(root)
    return [
        f"design: inspiration {n}: ask the person for the closest pattern"
        for n, fields in enumerate(sections, 1)
        if not found and fields["Patterns"].startswith(ASK)
    ]


def _host(link: str) -> str:
    try:
        return (urlsplit(link).hostname or "").lower()
    except ValueError:
        return ""


def _version_problems(
    rel: str, folder: Path, sections: list[dict[str, str]], rule: int
) -> list[str]:
    out: list[str] = []
    files = [p for p in sorted(folder.rglob("*")) if p.is_file()]
    for number, fields in enumerate(sections, 1):
        named = {m.lower() for value in fields.values() for m in FILE_NAME.findall(value)}
        name, _, link = fields["Source"].partition(" — ")
        name, host = name.strip(), _host(link.strip())
        word = re.compile(rf"(?<!\w){re.escape(name)}(?!\w)", re.I) if len(name) >= 3 else None
        for path in files:
            if path.name.lower() in named:
                out.append(f"rule {rule}: {rel}: a file is named in inspiration {number}")
                break
        for path in files:
            if word and path.suffix.lower() in PAGES:
                text = path.read_text(encoding="utf-8", errors="replace")
                if word.search(text):
                    out.append(f"rule {rule}: {rel}: a page holds the name of inspiration {number}")
                    break
        external = folder / EXTERNAL
        if host and external.is_file():
            text = external.read_text(encoding="utf-8", errors="replace")
            hosts = {_host(u) for u in URL.findall(text)}
            if any(h == host or h.endswith(f".{host}") for h in hosts):
                out.append(
                    f"rule {rule}: {rel}: {EXTERNAL} links to the site of inspiration {number}"
                )
    return out


def copy_problems(root: Path) -> list[str]:
    """Answer 5: nothing of an inspiration is copied into a design version."""
    sections, found = _read(root)
    if found or not sections:
        return []
    out: list[str] = []
    for base, version, rule in VERSIONS:
        parent = Path(root) / base
        if not parent.is_dir():
            continue
        for folder in sorted(parent.iterdir(), key=lambda p: (len(p.name), p.name)):
            if folder.is_dir() and version.match(folder.name):
                out += _version_problems(f"{base}/{folder.name}", folder, sections, rule)
    return out
