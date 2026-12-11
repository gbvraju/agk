# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The `source` and `components` writers of the imported and kit prototype versions, moved
unchanged out of `design_import.py` (brief #2457, ADR-0448). Installed: `kit/manifest.json` lists
it in `verbatim` beside `design_import.py`, whose command line runs it.

`python3 design_import.py source --version i<n> --slug <slug> [--root DIR]` (SPEC-0043 rule 2a as
amendment 163 item 2 proposes, with the owner's ruling on Q-1073-2; brief #1077, ADR-0458) writes
once, as a new file only, `docs/sources/<slug>-prototype-i<n>.md`: rule 1's header
(`Source: imported prototype i<n>`, `Kind: design`, `Version: i<n> <digest>`, `Date:` from the
clock in UTC) and one blank line, then for each row of the version's `map.md` that is not `out:`,
in the map's order, one `## <screen>/<state>` heading and under it the page's visible text: every
text outside `script`, `style` and `template` elements, in document order, with the names and
placeholders of fields and the value of an input button, one per line, white space collapsed,
empty ones left out; `picture: <file>` for a picture page. A text line that Markdown would read as
a heading or a fence gets a leading backslash. It refuses with exit 1, naming the rule and the
version and writing nothing, a version that is not there and one for which `imported_problems`
names a problem of that version or of the coverage; an existing target file, naming the file; and
a missing or malformed `--slug` or `--version` with exit 2. `source_text(root, version)` returns
the text and writes nothing. Pages are parsed as text by the standard library: nothing is run,
opened or fetched.

`source` also takes a kit version `--version v<n>` (SPEC-0043 rule 2a as amendment 174 item 1
proposes; brief #1216, ADR-0515): it writes once `docs/sources/<slug>-prototype-v<n>.md`, header
`Source: kit prototype v<n>`, `Kind: design`, `Version: v<n> <the version's sign-off digest>`,
`Date:`, then one `## <screen>/<state>` heading per page `<screen>--<state>.html` of
`docs/design/prototype/v<n>/`, in file-name order, with the page's visible text as above. It refuses
with exit 1, writing nothing, a version that is not there, one that `design_signoff.signed_off`
does not find signed off with the digest its folder has now, and one with no such page.

`python3 design_import.py components --version i<n> --slug <slug> [--root DIR]` (SPEC-0037 rule 16
as amendment 164 item 3 proposes, with its Q-1089-5 reading; brief #1091, ADR-0463) writes once,
as a new file only, `docs/sources/<slug>-components-i<n>.md`: rule 1's header
(`Source: shared components of imported prototype i<n>`, `Kind: design`, `Version:`, `Date:`)
and one blank line, then one `## <name>` heading per element structure (the tag, the class names
as written, the child tags in order; never a text) of the elements below `body` that two or more
different mapped pages share (rows not `out:`, pages, not picture pages), the element having a
child element or a class and not inside a listed structure on exactly the same pages, in the order
of first appearance. The name is the first class name, else the tag path from `body` joined with
`>`, with `-2`, `-3` added to a name used; under it one `structure:` line and one
`- <screen>/<state>` line per row it appears on, in the map's order; else one `none:` line. It
refuses as `source` does, naming `rule 16`. `components_text(root, version)` writes nothing.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import design_signoff
from common import CheckError
from design_import import (
    FILES,
    IMPORTED,
    KIT_VERSION,
    MANIFEST,
    OUT,
    PAGES,
    PROTOTYPE,
    VERSION,
    _rows,
    _text,
    imported_problems,
    versions,
)

# --- the prototype source (SPEC-0043 rule 2a) -----------------------------------------------------

SOURCES = "docs/sources"
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*$")
SKIPPED = frozenset({"script", "style", "template"})
# Phrasing elements whose text runs on with the text around it; every other tag ends a line.
INLINE = frozenset(
    "abbr b bdi bdo cite code data dfn em i kbd mark q s samp small span strong sub sup time u"
    " var wbr".split()
)
FIELDS = frozenset({"input", "select", "textarea"})
INPUT_BUTTONS = frozenset({"submit", "button", "reset"})
MARKDOWN_LEAD = re.compile(r"^(#|```|~~~)")
SOURCE_USAGE = "usage: design_import.py source --version i<n>|v<n> --slug <slug> [--root DIR]"


class _VisibleText(HTMLParser):
    """The visible text of a page (the Q-1073-2 ruling): every text outside `script`, `style` and
    `template`, in document order, with the names and placeholders of fields."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lines: list[str] = []
        self._run: list[str] = []
        self._skip: list[str] = []

    def _flush(self) -> None:
        text = " ".join("".join(self._run).split())
        self._run = []
        if text:
            self.lines.append(text)

    def _add(self, value: str | None) -> None:
        text = " ".join((value or "").split())
        if text:
            self.lines.append(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self._skip:
            if tag == "template":
                self._skip.append(tag)
            return
        if tag in SKIPPED:
            self._flush()
            self._skip.append(tag)
            return
        if tag in INLINE:
            return
        self._flush()
        if tag in FIELDS:
            values = dict(attrs)
            kind = (values.get("type") or "").lower()
            if tag == "input" and kind == "hidden":
                return
            if tag == "input" and kind in INPUT_BUTTONS:
                self._add(values.get("value"))
                return
            self._add(values.get("name"))
            self._add(values.get("placeholder"))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if self._skip:
            if tag == self._skip[-1]:
                self._skip.pop()
            return
        if tag not in INLINE:
            self._flush()

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self._run.append(data)

    def close(self) -> None:
        super().close()
        self._flush()


def visible_text(html: str) -> list[str]:
    """The visible text lines of a page read as text; nothing is run, opened or fetched."""
    parser = _VisibleText()
    parser.feed(html)
    parser.close()
    return ["\\" + line if MARKDOWN_LEAD.match(line) else line for line in parser.lines]


def _version_problems(root: Path, version: str) -> list[str]:
    """The `imported_problems` that name VERSION's folder or the coverage (no other version)."""
    own = f"{IMPORTED}/{version}/"
    other = re.compile(rf"{re.escape(IMPORTED)}/i\d+/")
    return [p for p in imported_problems(root) if own in p or not other.search(p)]


def kit_source_text(root: Path, version: str, today: str | None = None) -> str:
    """The source of a signed-off kit version `v<n>` (rule 2a, amendment 174 item 1)."""
    folder = root / PROTOTYPE / version
    if not KIT_VERSION.match(version) or not folder.is_dir():
        raise CheckError(f"rule 2a: {version}: no such kit version; nothing is written")
    if not design_signoff.signed_off(root, version):
        raise CheckError(
            f"rule 2a: {version}: the kit version is not signed off with the digest its folder has"
            f" now ({design_signoff.SIGNOFFS}); nothing is written"
        )
    found = sorted(p for p in folder.glob("*--*.html") if p.is_file())
    if not found:
        raise CheckError(
            f"rule 2a: {version}: the kit version has no page <screen>--<state>.html;"
            " nothing is written"
        )
    date = today or datetime.now(UTC).date().isoformat()
    out = [
        f"Source: kit prototype {version}",
        "Kind: design",
        f"Version: {version} {design_signoff.version_digest(root, version)}",
        f"Date: {date}",
        "",
    ]
    for page in found:
        screen, _, state = page.stem.partition("--")
        out += [f"## {screen}/{state}", ""]
        out += visible_text(_text(page.read_bytes()))
        out.append("")
    return "\n".join(out).rstrip("\n") + "\n"


def source_text(root: Path, version: str, today: str | None = None) -> str:
    """The prototype source of VERSION (rule 2a); refuses a missing or failing version."""
    if KIT_VERSION.match(version):
        return kit_source_text(root, version, today)
    folder = root / IMPORTED / version
    if not VERSION.match(version) or version not in versions(root):
        raise CheckError(f"rule 2a: {version}: no such imported version; nothing is written")
    problems = _version_problems(root, version)
    if problems:
        for problem in problems:
            print(f"FAIL design: {problem}")
        raise CheckError(f"rule 2a: {version}: the import or map check fails; nothing is written")
    record = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    date = today or datetime.now(UTC).date().isoformat()
    out = [
        f"Source: imported prototype {version}",
        "Kind: design",
        f"Version: {version} {record['digest']}",
        f"Date: {date}",
        "",
    ]
    for name, target in _rows(folder):
        if OUT.match(target):
            continue
        out += [f"## {target}", ""]
        if name.lower().endswith(PAGES):
            data = (folder / FILES / name).read_bytes()
            out += visible_text(_text(data))
        else:
            out.append(f"picture: {name}")
        out.append("")
    return "\n".join(out).rstrip("\n") + "\n"


def write_source(root: Path, version: str, slug: str) -> Path:
    """Write the prototype source once as `docs/sources/<slug>-prototype-<version>.md`."""
    rel = f"{SOURCES}/{slug}-prototype-{version}.md"
    path = root / rel
    if path.exists():
        raise CheckError(f"rule 2a: {rel}: the file exists; nothing is written")
    text = source_text(root, version)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:  # never over an existing file
        handle.write(text)
    print(f"wrote {rel} ({text.count(chr(10) + '## ')} headings)")
    return path


# --- the shared components (SPEC-0037 rule 16) ----------------------------------------------------

VOID = frozenset("area base br col embed hr img input link meta param source track wbr".split())
OUTSIDE = frozenset({"html", "head", "body"})
NONE_LINE = "none: no element structure appears on two or more mapped pages"
USAGE = "usage: design_import.py source|components --version i<n> --slug <slug> [--root DIR]"


class _Structures(HTMLParser):
    """The elements below `body` of a page as (structure, path, ancestors), in document order: the
    structure is (tag, the class names as written, the child tags in order)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.elements: list[dict] = []
        self._open: list[dict] = []  # the open elements, `html`/`head`/`body` included
        self._head = 0

    def _start(self, tag: str, attrs: list[tuple[str, str | None]], void: bool) -> None:
        if self._head or tag == "head":
            if tag == "head" and not void:
                self._head += 1
            return
        parent = next((e for e in reversed(self._open) if e["read"]), None)
        if parent is not None:
            parent["children"].append(tag)
        read = tag not in OUTSIDE
        element = {"tag": tag, "read": read, "children": [], "index": None}
        classes = " ".join(v or "" for k, v in attrs if k == "class").split()
        element["classes"] = tuple(classes)
        if read:
            ancestors = [e for e in self._open if e["read"]]
            element["path"] = ">".join([*(e["tag"] for e in ancestors), tag])
            element["ancestors"] = [e["index"] for e in ancestors]
            element["index"] = len(self.elements)
            self.elements.append(element)
        if not void and tag not in VOID:
            self._open.append(element)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._start(tag, attrs, False)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._start(tag, attrs, True)

    def handle_endtag(self, tag: str) -> None:
        if self._head:
            if tag == "head":
                self._head -= 1
            return
        for depth in range(len(self._open) - 1, -1, -1):
            if self._open[depth]["tag"] == tag:  # an unclosed element ends with its parent
                del self._open[depth:]
                return


def page_structures(html: str) -> list[tuple[tuple, str, list[int]]]:
    """[(structure, tag path from `body`, the indexes of its ancestors)] of a page read as text."""
    parser = _Structures()
    parser.feed(html)
    parser.close()
    return [
        ((e["tag"], e["classes"], tuple(e["children"])), e["path"], e["ancestors"])
        for e in parser.elements
    ]


def _listed(pages: list[list[tuple[tuple, str, list[int]]]]) -> list[tuple[tuple, str, list[int]]]:
    """[(structure, path of its first appearance, the page numbers it appears on)] of rule 16, in
    the order of first appearance; Q-1089-5: one inside a listed structure on the same pages is not
    listed when every occurrence of it is inside an occurrence of that structure."""
    first: dict[tuple, tuple[int, str]] = {}
    where: dict[tuple, set[int]] = {}
    for number, elements in enumerate(pages):
        for structure, path, _ in elements:
            first.setdefault(structure, (len(first), path))
            where.setdefault(structure, set()).add(number)
    candidates = {s for s, found in where.items() if len(found) >= 2 and (s[1] or s[2])}
    within: dict[tuple, set[tuple] | None] = {}  # the structures around every occurrence
    for elements in pages:
        for structure, _, ancestors in elements:
            if structure in candidates:
                around = {elements[i][0] for i in ancestors} & candidates
                known = within.get(structure)
                within[structure] = around if known is None else known & around
    decided: dict[tuple, bool] = {}

    def listed(structure: tuple) -> bool:
        if structure not in decided:
            decided[structure] = True  # an outer structure is decided first, so no loop
            for outer in within.get(structure) or ():
                if outer != structure and where[outer] == where[structure] and listed(outer):
                    decided[structure] = False
                    break
        return decided[structure]

    order = sorted(candidates, key=lambda s: first[s][0])
    return [(s, first[s][1], sorted(where[s])) for s in order if listed(s)]


def components_text(root: Path, version: str, today: str | None = None) -> str:
    """The shared components source of VERSION (rule 16); refuses a missing or failing version."""
    folder = root / IMPORTED / version
    if not VERSION.match(version) or version not in versions(root):
        raise CheckError(f"rule 16: {version}: no such imported version; nothing is written")
    problems = _version_problems(root, version)
    if problems:
        for problem in problems:
            print(f"FAIL design: {problem}")
        raise CheckError(f"rule 16: {version}: the import or map check fails; nothing is written")
    record = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    rows = [
        (name, target)
        for name, target in _rows(folder)
        if not OUT.match(target) and name.lower().endswith(PAGES)
    ]
    pages = [page_structures(_text((folder / FILES / name).read_bytes())) for name, _ in rows]
    date = today or datetime.now(UTC).date().isoformat()
    out = [
        f"Source: shared components of imported prototype {version}",
        "Kind: design",
        f"Version: {version} {record['digest']}",
        f"Date: {date}",
        "",
    ]
    found = _listed(pages)
    if not found:
        out.append(NONE_LINE)
    used: set[str] = set()
    for (tag, classes, children), path, numbers in found:
        name = classes[0] if classes and "/" not in classes[0] else path
        base, count = name, 1
        while name in used:
            count += 1
            name = f"{base}-{count}"
        used.add(name)
        shape = "".join([tag, *(f".{c}" for c in classes)])
        out += [f"## {name}", "", f"structure: {shape}:{''.join(' ' + c for c in children)}"]
        out += [f"- {rows[n][1]}" for n in numbers]
        out.append("")
    return "\n".join(out).rstrip("\n") + "\n"


def write_components(root: Path, version: str, slug: str) -> Path:
    """Write the shared components once as `docs/sources/<slug>-components-<version>.md`."""
    rel = f"{SOURCES}/{slug}-components-{version}.md"
    path = root / rel
    if path.exists():
        raise CheckError(f"rule 16: {rel}: the file exists; nothing is written")
    text = components_text(root, version)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:  # never over an existing file
        handle.write(text)
    print(f"wrote {rel} ({text.count(chr(10) + '## ')} structures)")
    return path
