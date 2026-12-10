# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The checks of a prototype version folder (SPEC-0037 rules 5, 7 and 8; brief #458).

Installed: `kit/manifest.json` lists it in `verbatim`, and `check_design.py` calls
`version_problems(root, version)` for each `docs/design/prototype/v<n>/`. It reads the folder and
`docs/design/inventory.md` and returns one
`rule <n>: docs/design/prototype/<version>/<screen>--<state>: <what>` for each problem (a folder
file such as `theme.css` stands where the screen is):

- rule 7: a screen and state marked `yes` in the inventory with no page, or a page for none (an
  `n/a:` state needs no page). Only the latest kit version, the highest-numbered, must cover the
  inventory (brief #1208, ADR-0512): an older version is not failed for a state with no page, and a
  page of it for no screen fails only while it is not signed off (a signed-off version is frozen,
  SPEC-0037 rule 9); `predates(root, version)` is true for an older version that lacks a page;
- rule 7: a link or a loaded file (`href`, `src`, `srcset`, `poster`, `data`, `action`) that does
  not resolve to a file of the same folder;
- rule 5: an inline script, an event handler attribute, a `javascript:` link, a script element
  other than one `<script src="agk-prototype.js"></script>` at the end of the page, another script
  file, or a runtime file whose SHA-256 is not in `RUNTIME_HASHES` (`Q-S0037-5`);
- rule 5: a `link` element other than the folder's `standard.css` and `theme.css`, `@import`, a
  `url()` of anything outside the folder, or a frame, object, embed or base element;
- rule 7: a colour outside the tokens; a contrast below 4.5:1 for text or 3:1 for large text and UI
  parts, in light or dark, computed from `standard.css` and `theme.css`; a placeholder; an email
  address, link host or phone number not in the fixture set (`FIXTURE_EMAILS`, `FIXTURE_HOSTS`,
  `FIXTURE_PHONES`, the values of the kit's `fixtures.json`: the installed check never reads the
  kit); a form control without a label, an image without `alt`, not exactly one `h1`, a skipped
  heading level, no `lang`, a positive `tabindex`, no `:focus-visible` style, no viewport line, or
  a fixed width over 360 px outside a media query;
- rule 8: a `sideways` entry of `screenshots/reflow.json`, naming the breakpoint, and a record that
  cannot be read; in a phone version, a `small` touch or an `under` safe-area entry, naming the
  size. `reflow_not_run(root, version)` is true when the record is absent, lacks an entry
  or has a `not run` one: information, never `ok` for reflow.

A phone version (brief #2183, ADR-0905) is one whose pages carry `data-platform="mobile"`, as the
writer marks them for `[delivery] work_type = "mobile"`. `version_sizes` is the phone sizes for it
and the web breakpoints for any other, and `mobile_problems(root, version)` (called by
`check_design.py` for a mobile project) fails, as rule 7: a page of a phone version without the
mark; a control (a `button`, `select`, `textarea`, an `input` other than a hidden one, or an element
of class `button`, `nav-link` or `tab`, or of role `button` or `tab`; a plain link in text is not
one, WCAG 2.5.8's inline exception) whose size, read from its inline style and from the rules of the
two stylesheets outside a media query whose selector is a tag, classes or a role (with or without
the `[data-platform="mobile"]` ancestor), is under 44 by 44 CSS px (the iOS size) or 48 by 48 (the
Android sizes); and a bottom tab bar (`nav` of class `tab-bar`) of more than five tabs.
`predates_phone(root, version)` is true for the latest version of a mobile project that is not a
phone version: information, never failed.

A framed version (brief #2279, ADR-0944; SPEC-0037 rule 4 by amendment 286) is a phone version of a
mobile project whose runtime is `RUNTIME_HASHES[FRAMED_FROM:]`; a version with an older runtime
keeps its pages and checks. `frame_problems(root, version)` fails, as rule 4, naming the screen: a
page (`index.html` too) that is not one screen inside the phone frame (`.phone-frame` holding
`.phone-status` and `.phone-screen`), and an app screen that holds the state switch (`#states`
inside `.phone-screen`).

A composed version (brief #2281, ADR-0946; SPEC-0037 rules 4 and 6 by amendment 288) is one whose
folder holds `screens/`, the bodies the design session wrote and `design.py prototype --compose`
wrapped. `compose_problems(root, version)` fails, as rule 7 naming the screen: a composed page whose
app screen is only plain links, and a flow whose next screen the previous screen's entry page opens
only from the presenter panel. `fixture_problems(root)` is the data guard of the project's invented
fixture file `docs/design/fixtures.json` (rule 6): an email address or link host off `example.com`,
`example.org` or `example.net`, a phone number outside the invented ranges (`INVENTED_PHONE`), or a
value found in a file under `private/` or `reference/`, naming the path class `docs/design/`. A
value of a file that passes is allowed on a page beside the kit's set.

It never names the value it found. Files only: no network, no model, nothing written.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import design_inventory
import design_signoff
import design_standard
import playbook_format
from common import committed_bytes

PROTOTYPE = "docs/design/prototype"
VERSION = re.compile(r"^v[1-9]\d*$")
RUNTIME = "agk-prototype.js"
STYLESHEETS = ("standard.css", "theme.css")
REFLOW = "screenshots/reflow.json"
MODES = ("light", "dark")
REFLOW_RESULTS = ("ok", "sideways", "not run")
# The SHA-256 of each released runtime of the kit (`agk-prototype.js`), oldest first.
RUNTIME_HASHES = (
    "00f6853d42f9f12c0deb6cbebcd881cba79a00479ab96c12b7cec0a72d20318b",
    "560493e6f981968c872fe78a37ef4b4758d6005b3f52c407acede4600dfc8dcb",  # the panel (brief #2279)
)
FRAMED_FROM = 1  # the first runtime of the framed prototype; an older one keeps its pages
ICON_FILE = "icons.svg"  # the kit's icon set, copied unchanged (brief #2280, ADR-0945)
# The SHA-256 of each released icon set of the kit (`design-icons.svg`), oldest first.
ICON_HASHES = ("cf193c88367cec08be30b29dfef1f442279715cec3ca744e432fa78891b76def",)
ICON_USE = re.compile(r"^icons\.svg#([a-z][a-z0-9-]*)$")  # the file's form, passing (Q-2284-2)
ICON_INLINE = re.compile(r"^#icon-([a-z][a-z0-9-]*)$")  # the page's form (brief #2415)
ICON_ELEMENT = re.compile(r'<symbol id="(icon-)?([a-z][a-z0-9-]*)"[^>]*>.*?</symbol>', re.S)
ICON_SYMBOL = re.compile(r'<symbol id="([a-z][a-z0-9-]*)"')
# The values of the kit's fixture set, `fixtures.json` (a kit test keeps them equal).
FIXTURE_EMAILS = ("ada.fenwick@example.com", "tomas.okafor@example.org")
FIXTURE_HOSTS = ("www.example.org",)
FIXTURE_PHONES = ("+1 (202) 555-0143", "+44 (20) 7946 0958")
PROJECT_FIXTURES = "docs/design/fixtures.json"  # the project's invented set (brief #2281)
SCREENS = "screens"  # the composed bodies of a version (brief #2281, ADR-0946)
EXAMPLE_HOST = re.compile(r"(?i)^(?:[\w-]+\.)*example\.(?:com|org|net)$")
# Invented phone ranges: North America's 555-0100 to 555-0199 and the UK's drama ranges.
INVENTED_PHONE = re.compile(r"(?:55501\d\d|7700900\d{3}|79460\d{3})$")
GUARDED = ("private", "reference")
MIN_GUARDED = 6  # a shorter value (a number, a unit) is not compared with the guarded files

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
HOST = re.compile(r"(?i)\b[a-z][a-z0-9+.-]*://([^/\s\"'<>:?#]+)")
PHONE = re.compile(r"\+\d[\d ()-]{6,}\d|\(\d{2,5}\)\s?\d[\d -]{4,}\d|\b\d{3}[ .-]\d{3}[ .-]\d{4}\b")
PLACEHOLDER = re.compile(r"\[[^\]\n]*\]|\{\{[^}\n]*\}\}|(?i:lorem ipsum)|\bTODO\b|\bTBD\b")
FOCUS_VISIBLE = re.compile(r":focus-visible[^{}]*\{")
URL = re.compile(r"url\(\s*(['\"]?)(.*?)\1\s*\)", re.I | re.S)
WIDE_PROPERTIES = ("width", "min-width", "inline-size", "min-inline-size")
LENGTH = re.compile(r"(\d+(?:\.\d+)?)\s*(px|rem|em)\b", re.I)
MAX_FIXED = 360
LOADING = ("src", "srcset", "poster", "data", "action")
EXTERNAL_ELEMENTS = ("iframe", "frame", "object", "embed", "base", "portal")
CONTROLS = ("input", "select", "textarea")
UNLABELLED_INPUTS = ("hidden", "submit", "button", "reset", "image")
END_SCRIPT = re.compile(r'<script src="agk-prototype\.js"></script>\s*</body>\s*</html>\s*$', re.I)


def versions(root: Path) -> list[str]:
    """The version folders `v<n>` of `docs/design/prototype/` that hold a file, in number order.

    An empty folder is not a version: the writer never leaves one, and it has nothing to show.
    """
    folder = root / PROTOTYPE
    if not folder.is_dir():
        return []
    found = [
        p.name
        for p in folder.iterdir()
        if p.is_dir()
        and VERSION.match(p.name)
        and any(p.iterdir())  # an empty folder is no version
    ]
    return sorted(found, key=lambda name: int(name[1:]))


def is_latest(root: Path, version: str) -> bool:
    """Whether VERSION is the highest-numbered kit version, the one checked for coverage."""
    found = versions(root)
    return not found or found[-1] == version


def predates(root: Path, version: str) -> bool:
    """True for an older kit version that lacks a page of a `yes` state (information only)."""
    expected = expected_pages(root)
    if expected is None or is_latest(root, version):
        return False
    folder = root / PROTOTYPE / version
    return bool(expected - {p.stem for p in folder.glob("*.html") if p.is_file()})


def expected_pages(root: Path) -> set[str] | None:
    """{`<screen>--<state>`} of every state marked `yes`, or None without an inventory."""
    path = root / design_inventory.INVENTORY
    if not path.is_file():
        return None
    parts = design_inventory._parts(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for screen, lines in parts.get("Screens", []):
        for line in lines:
            match = design_inventory.FIELD.match(line)
            if match and match.group(1).strip().startswith("State "):
                if match.group(2).strip() == "yes":
                    found.add(f"{screen}--{match.group(1).strip()[len('State ') :].strip()}")
    return found


# --- reading a page ------------------------------------------------------------------------------


class Page(HTMLParser):
    """What the checks read of one page: its elements, attributes, text and style."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.scripts: list[tuple[dict[str, str | None], str]] = []
        self.styles: list[str] = []
        self.headings: list[int] = []
        self.label_for: set[str] = set()
        self.controls: list[tuple[dict[str, str | None], bool]] = []
        self.text: list[str] = []
        self._labels = 0
        self._in: str | None = None
        self._body: list[str] = []
        self._attrs: dict[str, str | None] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        found = dict(attrs)
        self.tags.append((tag, found))
        if tag in ("script", "style"):
            self._in, self._body, self._attrs = tag, [], found
        elif tag == "label":
            self._labels += 1
            if found.get("for"):
                self.label_for.add(str(found["for"]))
        elif tag in CONTROLS:
            kind = str(found.get("type") or "").lower()
            if tag != "input" or kind not in UNLABELLED_INPUTS:
                self.controls.append((found, self._labels > 0))
        if re.fullmatch(r"h[1-6]", tag):
            self.headings.append(int(tag[1]))

    def handle_endtag(self, tag: str) -> None:
        if tag == self._in:
            body = "".join(self._body)
            if tag == "script":
                self.scripts.append((self._attrs, body))
            else:
                self.styles.append(body)
            self._in = None
        elif tag == "label" and self._labels:
            self._labels -= 1

    def handle_data(self, data: str) -> None:
        if self._in:
            self._body.append(data)
        else:
            self.text.append(data)


def parse(text: str) -> Page:
    page = Page()
    page.feed(text)
    page.close()
    if page._in == "script":  # an unclosed script element is still a script
        page.scripts.append((page._attrs, "".join(page._body)))
    return page


def in_folder(folder: Path, target: str) -> bool:
    """Whether TARGET (a link or a loaded file) is a file of FOLDER itself."""
    path = target.split("#", 1)[0]
    if not path:
        return True  # a fragment of the same page
    if ":" in path or "/" in path or "\\" in path or path in (".", ".."):
        return False
    return (folder / path).is_file()


# --- css -----------------------------------------------------------------------------------------


def css_without_tokens(css: str) -> str:
    """CSS with its `:root` token rules (light and the dark media) taken out."""
    rules, outside = design_standard.css_rules(css)
    kept: list[str] = [outside]
    for prelude, body in rules:
        if prelude == ":root":
            continue
        if design_standard.DARK_QUERY.match(prelude):
            inner, rest = design_standard.css_rules(body)
            body = rest + "".join(f"{p} {{{b}}}" for p, b in inner if p != ":root")
        kept.append(f"{prelude} {{{body}}}")
    return "\n".join(kept)


def declarations(body: str) -> list[tuple[str, str]]:
    out = []
    for part in body.split(";"):
        name, colon, value = part.partition(":")
        if colon:
            out.append((name.strip().lower(), value.strip()))
    return out


def is_wide(name: str, value: str) -> bool:
    if name not in WIDE_PROPERTIES:
        return False
    for number, unit in LENGTH.findall(value):
        size = float(number) * (1 if unit.lower() == "px" else 16)
        if size > MAX_FIXED:
            return True
    return False


def wide_css(css: str) -> bool:
    """Whether CSS sets a fixed width over 360 px outside a media query."""
    rules, _ = design_standard.css_rules(css)
    for prelude, body in rules:
        if prelude.lower().startswith("@media"):
            continue
        if prelude.startswith("@"):
            if wide_css(body):
                return True
            continue
        if any(is_wide(n, v) for n, v in declarations(body)):
            return True
    return False


def css_problems(folder: Path, where: str, css: str) -> list[str]:
    """`@import` and `url()` of anything outside the folder (rule 5)."""
    out: list[str] = []
    clean = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    if re.search(r"@import\b", clean, re.I):
        out.append(f"rule 5: {where}: the stylesheet uses @import")
    if any(not in_folder(folder, target.strip()) for _, target in URL.findall(clean)):
        out.append(f"rule 5: {where}: url() names a file outside the folder")
    return out


def role_colours(css: str) -> tuple[dict[str, str], dict[str, str]]:
    """(light, dark) of the `--color-<role>` tokens of CSS."""
    rules, _ = design_standard.css_rules(css)
    light: dict[str, str] = {}
    dark: dict[str, str] = {}

    def take(body: str, into: dict[str, str]) -> None:
        for name, value in declarations(body):
            if name.startswith("--color-"):
                into[name[len("--color-") :]] = value

    for prelude, body in rules:
        if prelude == ":root":
            take(body, light)
        elif design_standard.DARK_QUERY.match(prelude):
            for inner, inner_body in design_standard.css_rules(body)[0]:
                if inner == ":root":
                    take(inner_body, dark)
    return light, dark


def contrast_problems(where: str, standard: str, theme: str) -> list[str]:
    """The contrast of rule 7, after the theme's overrides (the cascade), in light and dark."""
    import check_design

    std_light, std_dark = role_colours(standard)
    th_light, th_dark = role_colours(theme)
    modes = (
        ("light", {**std_light, **th_light}),
        ("dark", {**std_light, **std_dark, **th_light, **th_dark}),
    )
    out: list[str] = []
    for mode, values in modes:
        for first, second, minimum in design_standard.CONTRAST_PAIRS:
            a, b = values.get(first, ""), values.get(second, "")
            if not (check_design.HEX.match(a) and check_design.HEX.match(b)):
                out.append(f"rule 7: {where}: a colour role of a contrast pair is not a hex colour")
                return out
            if check_design.contrast(a, b) < minimum:
                ratio = f"{minimum:g}:1 in {mode}"
                out.append(f"rule 7: {where}: contrast below {ratio} for {first} on {second}")
    return out


# --- one page ------------------------------------------------------------------------------------


def script_problems(where: str, text: str, page: Page) -> list[str]:
    out: list[str] = []
    if any("src" not in attrs or body.strip() for attrs, body in page.scripts):
        out.append(f"rule 5: {where}: the page holds an inline script")
    if any(name.startswith("on") for _, attrs in page.tags for name in attrs):
        out.append(f"rule 5: {where}: the page holds an event handler attribute")
    values = [str(v) for _, attrs in page.tags for v in attrs.values() if v]
    if any(re.search(r"javascript\s*:", re.sub(r"\s", "", v), re.I) for v in values):
        out.append(f"rule 5: {where}: the page holds a javascript: link")
    external = [attrs for attrs, _ in page.scripts if "src" in attrs]
    if any(attrs != {"src": RUNTIME} for attrs in external):
        out.append(f"rule 5: {where}: the page loads a script other than the kit's runtime")
    elif page.scripts and (len(page.scripts) != 1 or not END_SCRIPT.search(text)):
        out.append(f"rule 5: {where}: the runtime is not one script element at the end of the page")
    return out


def link_problems(folder: Path, where: str, page: Page) -> list[str]:
    out: list[str] = []
    sheets = [attrs for tag, attrs in page.tags if tag == "link"]
    allowed: list[dict[str, str | None]] = [
        {"rel": "stylesheet", "href": name} for name in STYLESHEETS
    ]
    if any(attrs not in allowed for attrs in sheets) or any(sheets.count(a) > 1 for a in allowed):
        out.append(f"rule 5: {where}: a link element other than the folder's two stylesheets")
    if any(tag in EXTERNAL_ELEMENTS for tag, _ in page.tags):
        out.append(f"rule 5: {where}: the page makes an external request or loads a resource")
    broken = False
    for tag, attrs in page.tags:
        targets = []
        if tag in ("a", "area", "link", "use") and attrs.get("href") is not None:
            targets.append(str(attrs["href"]).strip())
        if tag != "script":
            for name in LOADING:
                value = attrs.get(name)
                if value is None:
                    continue
                if name == "srcset":
                    targets += [part.split()[0] for part in str(value).split(",") if part.split()]
                else:
                    targets.append(str(value).strip())
        if any(not in_folder(folder, t) for t in targets):
            broken = True
    if broken:
        out.append(f"rule 7: {where}: a link does not resolve to a file of the folder")
    return out


def data_problems(where: str, text: str, extra: tuple[str, ...] = ()) -> list[str]:
    """Email addresses, link hosts and phone numbers outside the fixture set (rule 6); EXTRA is the
    values of the project's fixture file when it passes its guard (brief #2281)."""
    more = " ".join(extra)
    emails = {e.lower() for e in (*FIXTURE_EMAILS, *EMAIL.findall(more))}
    hosts = {h.lower() for h in (*FIXTURE_HOSTS, *HOST.findall(more))}
    phones = {re.sub(r"\D", "", p) for p in (*FIXTURE_PHONES, *PHONE.findall(more))}
    if (
        any(e.lower() not in emails for e in EMAIL.findall(text))
        or any(h.lower() not in hosts for h in HOST.findall(text))
        or any(re.sub(r"\D", "", p) not in phones for p in PHONE.findall(text))
    ):
        return [f"rule 7: {where}: the page holds data that is not in the fixture set"]
    return []


def access_problems(where: str, page: Page, sheets: str) -> list[str]:
    out: list[str] = []
    labelled = [
        inside
        or bool(str(attrs.get("aria-label") or "").strip())
        or bool(str(attrs.get("aria-labelledby") or "").strip())
        or (attrs.get("id") is not None and str(attrs.get("id")) in page.label_for)
        for attrs, inside in page.controls
    ]
    if not all(labelled):
        out.append(f"rule 7: {where}: a form control has no label")
    if any(tag == "img" and "alt" not in attrs for tag, attrs in page.tags):
        out.append(f"rule 7: {where}: an image has no alt text")
    if page.headings.count(1) != 1:
        out.append(f"rule 7: {where}: the page does not have exactly one h1")
    if any(b > a + 1 for a, b in zip(page.headings, page.headings[1:], strict=False)):
        out.append(f"rule 7: {where}: a heading level is skipped")
    html_tags = [attrs for tag, attrs in page.tags if tag == "html"]
    if not html_tags or not str(html_tags[0].get("lang") or "").strip():
        out.append(f"rule 7: {where}: the page has no lang")

    def positive(value: str | None) -> bool:
        try:
            return int(str(value).strip()) > 0
        except ValueError:
            return False

    if any(positive(attrs.get("tabindex")) for _, attrs in page.tags if "tabindex" in attrs):
        out.append(f"rule 7: {where}: an element has a positive tabindex")
    if not FOCUS_VISIBLE.search(re.sub(r"/\*.*?\*/", "", sheets, flags=re.S)):
        out.append(f"rule 7: {where}: the page has no :focus-visible style")
    viewport = [
        attrs
        for tag, attrs in page.tags
        if tag == "meta" and str(attrs.get("name") or "").lower() == "viewport"
    ]
    if not any(
        "width=device-width" in str(a.get("content") or "").replace(" ", "") for a in viewport
    ):
        out.append(f"rule 7: {where}: the page has no viewport line")
    return out


def page_problems(
    folder: Path, where: str, text: str, sheets: dict[str, str], extra: tuple[str, ...] = ()
) -> list[str]:
    import check_design

    page = parse(text)
    out = script_problems(where, text, page)
    out += link_problems(folder, where, page)
    style = "\n".join(page.styles)
    inline = [str(a["style"]) for _, a in page.tags if a.get("style")]
    out += css_problems(folder, where, style + "\n" + "\n".join(inline))
    out += check_design.colour_problems(where, style, inline)
    readable = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    readable = re.sub(r"<(script|style)\b.*?</\1\s*>", "", readable, flags=re.S | re.I)
    if PLACEHOLDER.search(readable):
        out.append(f"rule 7: {where}: the page holds a placeholder")
    out += data_problems(where, readable, extra)
    linked = [
        str(attrs.get("href"))
        for tag, attrs in page.tags
        if tag == "link" and attrs.get("href") in sheets
    ]
    out += access_problems(where, page, style + "\n" + "\n".join(sheets[n] for n in linked))
    if wide_css(style) or any(is_wide(n, v) for body in inline for n, v in declarations(body)):
        out.append(f"rule 7: {where}: a fixed width over 360 px outside a media query")
    return out


# --- the folder ----------------------------------------------------------------------------------


def folder_problems(folder: Path, rel: str, sheets: dict[str, str]) -> list[str]:
    """The runtime, the other script files and the two stylesheets of the folder."""
    import check_design

    out: list[str] = []
    runtime = folder / RUNTIME
    if runtime.is_file():
        # Read as committed (brief #1540 Q-4, ADR-0648): a tracked runtime whose checkout changed
        # only its line ends hashes as its blob; an untracked one keeps its bytes on disk.
        data = committed_bytes(folder, {RUNTIME: runtime.read_bytes()})[RUNTIME]
        if hashlib.sha256(data).hexdigest() not in RUNTIME_HASHES:
            out.append(
                f"rule 5: {rel}/{RUNTIME}: the runtime's hash is not a released runtime hash"
            )
    for path in sorted(folder.iterdir()):
        if path.is_file() and path.suffix.lower() in (".js", ".mjs") and path.name != RUNTIME:
            out.append(f"rule 5: {rel}/{path.name}: a script file other than the kit's runtime")
    for name, css in sheets.items():
        where = f"{rel}/{name}"
        out += css_problems(folder, where, css)
        out += check_design.colour_problems(where, css_without_tokens(css), [])
        if wide_css(css):
            out.append(f"rule 7: {where}: a fixed width over 360 px outside a media query")
    out += contrast_problems(
        f"{rel}/theme.css", sheets.get("standard.css", ""), sheets.get("theme.css", "")
    )
    return out


def reflow_entries(folder: Path) -> list[tuple[str, int, str, str]] | None:
    """[(page, breakpoint, mode, result)] of `screenshots/reflow.json`, None when absent.

    Raises ValueError when the record cannot be read as the list of entries.
    """
    path = folder / REFLOW
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    items = data.get("entries") if isinstance(data, dict) else data
    if not isinstance(items, list):
        raise ValueError("not a list of entries")
    out = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("an entry is not an object")
        page, width, mode = item.get("page"), item.get("breakpoint"), item.get("mode")
        result = item.get("result")
        if (
            not isinstance(page, str)
            or isinstance(width, bool)
            or not isinstance(width, int)
            or mode not in MODES
            or result not in REFLOW_RESULTS
        ):
            raise ValueError("an entry is not page, breakpoint, mode and result")
        out.append((page.removesuffix(".html"), width, mode, result))
    return out


def reflow_problems(root: Path, version: str) -> list[str]:
    folder = root / PROTOTYPE / version
    try:
        entries = reflow_entries(folder)
    except (OSError, UnicodeDecodeError, ValueError):
        return [f"rule 8: {version}/{REFLOW}: the reflow record cannot be read"]
    out: list[str] = []
    for page, width, _mode, result in entries or []:
        line = f"rule 8: {version}/{page}: the page scrolls sideways at {width} px"
        if result == "sideways" and line not in out:
            out.append(line)
    heights = {w: h for w, h, _ in design_standard.PHONE_SIZES}
    for (page, width, _mode), measured in (
        phone_measures(folder).items() if phone_version(folder) else []
    ):
        size = f"{width} x {heights.get(width, '?')}"
        for key, bad, what in (
            ("touch", "small", "a control is smaller than the touch size"),
            ("safe-area", "under", "content sits under a safe area"),
        ):
            line = f"rule 8: {version}/{page}: {what} at {size}"
            if measured[key] == bad and line not in out:
                out.append(line)
    return out


def reflow_not_run(root: Path, version: str) -> bool:
    """True when the reflow test of VERSION has not run for every page, breakpoint and mode."""
    folder = root / PROTOTYPE / version
    try:
        entries = reflow_entries(folder)
    except (OSError, UnicodeDecodeError, ValueError):
        return True
    if entries is None or any(result == "not run" for *_, result in entries):
        return True
    pages = expected_pages(root) or set()
    pages &= {p.stem for p in folder.glob("*.html")}
    seen = {(page, width, mode) for page, width, mode, _ in entries}
    if phone_version(folder) and any(
        not set(measured.values()) <= {"ok", "small", "under"}
        for measured in phone_measures(folder).values()
    ):
        return True
    return any(
        (page, width, mode) not in seen
        for page in pages
        for width, _, _ in version_sizes(folder)
        for mode in MODES
    )


# --- a phone version (brief #2183, ADR-0905) -----------------------------------------------------

PHONE_KEYS = ("touch", "safe-area")
CONTROL_TAGS = ("button", "select", "textarea")
CONTROL_CLASSES = ("button", "nav-link", "tab")
CONTROL_ROLES = ("button", "tab")
SIZE_PROPERTIES = {
    "width": ("w", "fixed"),
    "inline-size": ("w", "fixed"),
    "min-width": ("w", "min"),
    "min-inline-size": ("w", "min"),
    "max-width": ("w", "max"),
    "max-inline-size": ("w", "max"),
    "height": ("h", "fixed"),
    "block-size": ("h", "fixed"),
    "min-height": ("h", "min"),
    "min-block-size": ("h", "min"),
    "max-height": ("h", "max"),
    "max-block-size": ("h", "max"),
}
SIMPLE = re.compile(r'^([a-z][a-z0-9]*)?((?:\.[a-z][\w-]*)*)(?:\[role="([a-z]+)"\])?$')
MOBILE_PREFIX = re.compile(r'^(?:html)?\[data-platform="mobile"\]\s+')
SIZE = re.compile(r"^(\d+(?:\.\d+)?)(px|rem|em)?$")


def mobile_project(root: Path) -> bool:
    return playbook_format.declaration(root)[0] == design_standard.MOBILE_WORK_TYPE


def phone_version(folder: Path) -> bool:
    """Whether any page of FOLDER carries the phone mark on its `html` element."""
    for path in sorted(folder.glob("*.html")):
        try:
            head = path.read_text(encoding="utf-8").split(">", 2)[:2]
        except (OSError, UnicodeDecodeError):
            continue
        if any(
            part.lstrip().startswith("<html") and design_standard.PLATFORM_MARK in part
            for part in head
        ):
            return True
    return False


def version_sizes(folder: Path) -> tuple[tuple[int, int, str], ...]:
    """The sizes a version is rendered at: the phone sizes for a phone version, else the web."""
    work = design_standard.MOBILE_WORK_TYPE if phone_version(folder) else None
    return design_standard.sizes(work)


def phone_measures(folder: Path) -> dict[tuple[str, int, str], dict[str, str]]:
    """{(page, width, mode): {touch, safe-area}} of a phone version's reflow record; a missing
    key reads `not run`."""
    path = folder / REFLOW
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return {}
    items = data.get("entries") if isinstance(data, dict) else data
    out: dict[tuple[str, int, str], dict[str, str]] = {}
    for item in items if isinstance(items, list) else []:
        width = item.get("breakpoint") if isinstance(item, dict) else None
        if isinstance(item, dict) and isinstance(width, int):
            key = (str(item.get("page", "")).removesuffix(".html"), width, str(item.get("mode")))
            out[key] = {k: str(item.get(k, "not run")) for k in PHONE_KEYS}
    return out


def predates_phone(root: Path, version: str) -> bool:
    """True for the latest version of a mobile project written before the phone form."""
    folder = root / PROTOTYPE / version
    return mobile_project(root) and is_latest(root, version) and not phone_version(folder)


def _px(value: str) -> float | None:
    match = SIZE.match(value.strip().lower())
    if not match or (match.group(2) is None and float(match.group(1)) != 0):
        return None
    return float(match.group(1)) * (16 if match.group(2) in ("rem", "em") else 1)


def _size_rules(
    sheets: list[str],
) -> list[tuple[list[tuple[str | None, set[str], str | None]], list[tuple[str, str]]]]:
    """[(simple selectors, size declarations)] of the top-level rules of SHEETS, in order."""
    out = []
    for css in sheets:
        rules, _ = design_standard.css_rules(css)
        for prelude, body in rules:
            if prelude.startswith("@"):
                continue  # a media query or another at-rule is not read
            found = [(k.lower(), v) for k, v in declarations(body) if k.lower() in SIZE_PROPERTIES]
            if not found:
                continue
            selectors = []
            for part in prelude.split(","):
                match = SIMPLE.match(MOBILE_PREFIX.sub("", part.strip()))
                if match and any(match.groups()):
                    classes = {c for c in match.group(2).split(".") if c}
                    selectors.append((match.group(1), classes, match.group(3)))
            if selectors:
                out.append((selectors, found))
    return out


class Controls(HTMLParser):
    """The controls of a page, with their inline size declarations, and its bottom tab counts."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.controls: list[tuple[str, set[str], str | None, str]] = []
        self.bars: list[int] = []
        self._depth: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        found = dict(attrs)
        classes = set(str(found.get("class") or "").split())
        role = found.get("role")
        kind = str(found.get("type") or "").lower()
        if tag == "nav" and "tab-bar" in classes:
            self.bars.append(0)
            self._depth.append("bar")
        elif tag == "nav":
            self._depth.append("nav")
        if self.bars and "bar" in self._depth and "tab" in classes:
            self.bars[-1] += 1
        control = (
            tag in CONTROL_TAGS
            or (tag == "input" and kind != "hidden")
            or classes & set(CONTROL_CLASSES)
            or role in CONTROL_ROLES
        )
        if control:
            self.controls.append((tag, classes, role, str(found.get("style") or "")))

    def handle_endtag(self, tag: str) -> None:
        if tag == "nav" and self._depth:
            self._depth.pop()


def control_size(control: tuple[str, set[str], str | None, str], rules) -> tuple[float, float]:
    """The (width, height) floor of a control in CSS px: the used min, width and max."""
    tag, classes, role, style = control
    values: dict[tuple[str, str], float] = {}
    matched = [
        found
        for selectors, found in rules
        if any(
            (t is None or t == tag) and cls <= classes and (r is None or r == role)
            for t, cls, r in selectors
        )
    ]
    for name, value in [d for found in matched for d in found] + [
        (k.lower(), v) for k, v in declarations(style) if k.lower() in SIZE_PROPERTIES
    ]:
        px = _px(value)
        if px is not None:
            values[SIZE_PROPERTIES[name]] = px
    out = []
    for axis in ("w", "h"):
        low = values.get((axis, "min"), 0.0)
        fixed = values.get((axis, "fixed"))
        top = values.get((axis, "max"))
        # CSS: the min wins over the max; an auto size is at least the min
        out.append(low if fixed is None else max(low, fixed if top is None else min(fixed, top)))
    return out[0], out[1]


def mobile_problems(root: Path, version: str) -> list[str]:
    """The rule 7 problems of a phone version of a mobile project; [] for any other."""
    folder = root / PROTOTYPE / version
    if not mobile_project(root) or not phone_version(folder):
        return []
    rel = f"{PROTOTYPE}/{version}"
    sheets = []
    for name in STYLESHEETS:
        path = folder / name
        if path.is_file():
            sheets.append(path.read_text(encoding="utf-8", errors="replace"))
    ios = design_standard.TOUCH_MIN["ios"]
    android = design_standard.TOUCH_MIN["android"]
    out: list[str] = []
    for path in sorted(folder.glob("*.html")):
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue  # version_problems names it
        where = f"rule 7: {rel}/{path.stem}"
        head = re.search(r"<html\b[^>]*>", text, re.I)
        if not head or design_standard.PLATFORM_MARK not in head.group(0):
            out.append(f"{where}: the page is not a phone page of the mobile version")
            continue
        page = Controls()
        page.feed(text)
        page.close()
        rules = _size_rules([*sheets, *re.findall(r"<style\b[^>]*>(.*?)</style>", text, re.S)])
        smallest = min((min(control_size(c, rules)) for c in page.controls), default=android)
        if smallest < ios:
            out.append(f"{where}: a control is smaller than {ios} x {ios} CSS px at the iOS size")
        elif smallest < android:
            out.append(
                f"{where}: a control is smaller than {android} x {android} CSS px "
                "at the Android sizes"
            )
        if any(count > design_standard.MAX_BOTTOM_TABS for count in page.bars):
            out.append(f"{where}: the bottom tab bar has more than five tabs")
    return out


class Frame(HTMLParser):
    """Whether a page has the phone frame, and whether its app screen holds the state switch."""

    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[set[str]] = []
        self.seen: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        found = dict(attrs)
        marks = set(str(found.get("class") or "").split()) | {f"#{found.get('id')}"}
        above = set().union(*self.stack) if self.stack else set()
        if "phone-frame" in above:
            self.seen |= {f"framed {m}" for m in marks}
        if "#states" in marks and "phone-screen" in above:
            self.seen.add("switch in screen")
        if tag not in self.VOID:
            self.stack.append(marks)

    def handle_endtag(self, tag: str) -> None:
        if tag not in self.VOID and self.stack:
            self.stack.pop()


def framed_version(root: Path, version: str) -> bool:
    folder = root / PROTOTYPE / version
    runtime = folder / RUNTIME
    if not (mobile_project(root) and phone_version(folder) and runtime.is_file()):
        return False
    data = committed_bytes(folder, {RUNTIME: runtime.read_bytes()})[RUNTIME]
    return hashlib.sha256(data).hexdigest() in RUNTIME_HASHES[FRAMED_FROM:]


def frame_problems(root: Path, version: str) -> list[str]:
    """The rule 4 problems of a framed version (brief #2279); [] for any other version."""
    if not framed_version(root, version):
        return []
    folder = root / PROTOTYPE / version
    out: list[str] = []
    for path in sorted(folder.glob("*.html")):
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue  # version_problems names it
        page = Frame()
        page.feed(text)
        page.close()
        where = f"rule 4: {PROTOTYPE}/{version}/{path.stem}"
        if not {"framed phone-status", "framed phone-screen"} <= page.seen:
            out.append(f"{where}: the page is not a screen inside the phone frame")
        if "switch in screen" in page.seen:
            out.append(f"{where}: the app's screen holds the state switch")
    return out


class Icons(HTMLParser):
    """Each tab and primary action of a page, and whether it holds an icon that names a symbol of
    the version's icon file (SYMBOLS)."""

    VOID = Frame.VOID

    def __init__(self, symbols: set[str]) -> None:
        super().__init__(convert_charrefs=True)
        self.symbols = symbols
        self.open: list[list] = []  # [tag, needs an icon, has one] per open element
        self.missing = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        found = dict(attrs)
        classes = set(str(found.get("class") or "").split())
        href = str(found.get("href") or "")
        named = ICON_USE.match(href) or ICON_INLINE.match(href)
        if tag == "use" and named and named.group(1) in self.symbols:
            for item in self.open:
                item[2] = True
        if tag in self.VOID:
            return
        self.open.append([tag, bool({"tab", "button-primary"} & classes), False])

    def handle_endtag(self, tag: str) -> None:
        if tag in self.VOID:
            return
        if self.open:
            _, needs, has = self.open.pop()
            if needs and not has:
                self.missing += 1


def symbol_elements(text: str, inline: bool) -> dict[str, list[str]]:
    """{name: [each `<symbol>` of that name, its id unprefixed, line ends normalised]} of TEXT:
    with INLINE the page's `icon-` symbols, else the icon set's own."""
    found: dict[str, list[str]] = {}
    for m in ICON_ELEMENT.finditer(text.replace("\r\n", "\n")):
        if bool(m.group(1)) == inline:
            plain = m.group(0).replace(f'id="icon-{m.group(2)}"', f'id="{m.group(2)}"', 1)
            found.setdefault(m.group(2), []).append(plain)
    return found


def inline_problems(where: str, text: str, kit: dict[str, list[str]]) -> list[str]:
    """Brief #2415 answer 4 (amendment 307): each `#icon-<name>` of a page needs one inline symbol
    `icon-<name>` equal, but for its id, to the symbol `<name>` of the version's `icons.svg`."""
    used = set(re.findall(r'<use\b[^>]*\bhref="#icon-([a-z][a-z0-9-]*)"', text))
    held = symbol_elements(text, inline=True)
    out: list[str] = []
    if any(name not in held for name in used):
        out.append(f"rule 1: {where}: an icon has no symbol in the page")
    if any(
        len(copies) != 1 or copies[0] not in kit.get(name, []) for name, copies in held.items()
    ):
        out.append(f"rule 1: {where}: an icon is not the version's icon set")
    return out


def icon_problems(root: Path, version: str) -> list[str]:
    """Brief #2280 (ADR-0945, SPEC-0037 rule 1 by amendment 287): a version's `icons.svg` that is
    not a released icon set, and in a phone version holding it, a tab or primary action without an
    icon whose name is a symbol of it, naming the screen. Brief #2415 (ADR-0996, amendment 307):
    in any version holding it, an inline icon with no symbol in its page or one that differs from
    the icon set (`inline_problems`). [] for a version with no `icons.svg`."""
    folder = root / PROTOTYPE / version
    icons = folder / ICON_FILE
    if not icons.is_file():
        return []
    rel = f"{PROTOTYPE}/{version}"
    out: list[str] = []
    data = committed_bytes(folder, {ICON_FILE: icons.read_bytes()})[ICON_FILE]
    if hashlib.sha256(data).hexdigest() not in ICON_HASHES:
        out.append(f"rule 1: {rel}/{ICON_FILE}: the icon file is not the kit's icon set")
    kit = symbol_elements(data.decode("utf-8", errors="replace"), inline=False)
    phone = phone_version(folder)
    symbols = set(ICON_SYMBOL.findall(data.decode("utf-8", errors="replace")))
    for path in sorted(folder.glob("*.html")):
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue  # version_problems names it
        out += inline_problems(f"{rel}/{path.stem}", text, kit)
        if not phone:
            continue
        page = Icons(symbols)
        page.feed(text)
        page.close()
        if page.missing:
            out.append(f"rule 1: {rel}/{path.stem}: a tab or primary action has no icon")
    return out


# --- the look of the latest phone version (brief #2282, ADR-0947) --------------------------------

PLACEHOLDER_NAME = re.compile(
    r"(?i)\b(?:john doe|jane doe|acme|your (?:app|brand|company|product) name|app name|"
    r"company name|brand name|placeholder|sample text)\b"
)
CONTENT_TAGS = frozenset("a ul ol li div p span section nav h1 h2 h3 h4 h5 h6".split())


class Look(HTMLParser):
    """Of a page: whether its main content is only plain links, its tabs without an icon, its
    visible text and whether it holds the phone frame."""

    VOID = Frame.VOID

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, set[str]]] = []
        self.links = 0
        self.other = False  # main holds content beyond plain links and headings
        self.bare_tabs = 0
        self.framed = False
        self.text: list[str] = []
        self._tab: list[bool] = []  # per open tab: has it an icon

    def _inside(self, mark: str) -> bool:
        return any(mark in marks for _, marks in self.stack)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        found = dict(attrs)
        classes = set(str(found.get("class") or "").split())
        if "phone-frame" in classes:
            self.framed = True
        if self._inside("main"):
            if tag == "a" and not classes:
                self.links += 1
            elif tag not in CONTENT_TAGS or (tag == "a" and classes):
                self.other = True
        if tag == "svg" and self._tab:
            self._tab[-1] = True
        if tag in self.VOID:
            return
        marks = classes | ({"main"} if tag == "main" else set())
        if "tab" in classes and self._inside("tab-bar"):
            marks.add("open-tab")
            self._tab.append(False)
        self.stack.append((tag, marks))

    def handle_endtag(self, tag: str) -> None:
        if tag in self.VOID or not self.stack:
            return
        _, marks = self.stack.pop()
        if "open-tab" in marks and self._tab and not self._tab.pop():
            self.bare_tabs += 1

    def handle_data(self, data: str) -> None:
        if self.stack and self.stack[-1][0] in ("script", "style"):
            return
        self.text.append(data)
        inside = [t for t, _ in self.stack]
        if "main" in {m for _, ms in self.stack for m in ms} and data.strip():
            if "a" not in inside and not any(re.fullmatch(r"h[1-6]", t) for t in inside):
                self.other = True


def look_problems(root: Path, version: str) -> list[str]:
    """Brief #2282 (SPEC-0037 rule 7 by amendment 289): of the latest phone version of a mobile
    project that is not signed off, a screen outside the phone frame (when the version is not a
    framed one, which `frame_problems` checks), a screen whose main content is only plain links, a
    bottom tab without an icon and a placeholder name, naming the screen. [] for any other."""
    folder = root / PROTOTYPE / version
    if (
        not mobile_project(root)
        or not phone_version(folder)
        or not is_latest(root, version)
        or design_signoff.signed_off(root, version)
    ):
        return []
    framed = framed_version(root, version)
    out: list[str] = []
    for path in sorted(folder.glob("*.html")):
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue  # version_problems names it
        page = Look()
        page.feed(text)
        page.close()
        where = f"rule 7: {PROTOTYPE}/{version}/{path.stem}"
        if not framed and not page.framed:
            out.append(f"{where}: the screen is not inside the phone frame")
        if page.links and not page.other:
            out.append(f"{where}: the screen's main content is only plain links")
        if page.bare_tabs:
            out.append(f"{where}: a tab of the bottom tab bar has no icon")
        if PLACEHOLDER_NAME.search(" ".join(page.text)):
            out.append(f"{where}: the screen holds a placeholder name")
    return out


# --- the composed version and the project's fixtures (brief #2281, ADR-0946) --------------------


def fixture_values(root: Path) -> tuple[str, ...]:
    """Every string value of `docs/design/fixtures.json`, or () when it is absent or unreadable."""
    path = root / PROJECT_FIXTURES
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except (OSError, UnicodeDecodeError, ValueError):
        return ()
    if not isinstance(data, dict):
        return ()
    found: list[str] = []
    for group in data.values():
        if isinstance(group, dict):
            found += [str(v) for v in group.values() if isinstance(v, (str, int, float))]
    return tuple(found)


def guarded_text(root: Path) -> str:
    """The text of every file under `private/` and `reference/`: compared, never printed."""
    parts: list[str] = []
    for name in GUARDED:
        folder = root / name
        if not folder.is_dir():
            continue
        for path in sorted(folder.rglob("*")):
            if path.is_file() and not path.is_symlink():
                try:
                    parts.append(path.read_text(encoding="utf-8", errors="ignore"))
                except OSError:
                    continue
    return "\n".join(parts)


def fixture_problems(root: Path) -> list[str]:
    """The data guard of the project's fixture file (SPEC-0037 rule 6 by amendment 288)."""
    path = root / PROJECT_FIXTURES
    if not path.is_file():
        return []
    where = "rule 6: docs/design/: the project fixture file"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return [f"{where} cannot be read as JSON"]
    if not isinstance(data, dict):
        return [f"{where} is not one object of groups"]
    values = fixture_values(root)
    text = " ".join(values)
    out: list[str] = []
    if any(not EXAMPLE_HOST.match(e.rsplit("@", 1)[1]) for e in EMAIL.findall(text)):
        out.append(f"{where} holds an email address off the example domains")
    if any(not EXAMPLE_HOST.match(h) for h in HOST.findall(text)):
        out.append(f"{where} holds a link host off the example domains")
    if any(not INVENTED_PHONE.search(re.sub(r"\D", "", p)) for p in PHONE.findall(text)):
        out.append(f"{where} holds a phone number outside the invented ranges")
    guarded = guarded_text(root).lower()
    if guarded and any(len(v) >= MIN_GUARDED and v.lower() in guarded for v in values):
        out.append(f"{where} holds a value found under private/ or reference/")
    return out


def composed_version(root: Path, version: str) -> bool:
    return (root / PROTOTYPE / version / SCREENS).is_dir()


def flow_entries(root: Path) -> dict[str, list[tuple[str, str]]]:
    """{flow: [(screen, its entry page stem)]} of the inventory, in its order."""
    path = root / design_inventory.INVENTORY
    if not path.is_file():
        return {}
    found: dict[str, list[tuple[str, str]]] = {}
    for screen, lines in design_inventory._parts(path.read_text(encoding="utf-8")).get(
        "Screens", []
    ):
        flow, states = "", []
        for line in lines:
            match = design_inventory.FIELD.match(line)
            if not match:
                continue
            name, value = match.group(1).strip(), match.group(2).strip()
            if name == "Flow":
                flow = value
            elif name.startswith("State ") and value == "yes":
                states.append(name[len("State ") :].strip())
        if states:
            state = "default" if "default" in states else states[0]
            found.setdefault(flow, []).append((screen, f"{screen}--{state}"))
    return found


class Screen(HTMLParser):
    """The links of a page outside its presenter panel (`aside` with `data-presenter`)."""

    VOID = Frame.VOID

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[bool] = []
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        found = dict(attrs)
        panel = any(self.stack) or "data-presenter" in found
        if tag == "a" and not panel and found.get("href"):
            self.links.append(str(found["href"]).split("#", 1)[0])
        if tag not in self.VOID:
            self.stack.append(panel)

    def handle_endtag(self, tag: str) -> None:
        if tag not in self.VOID and self.stack:
            self.stack.pop()


def compose_problems(root: Path, version: str) -> list[str]:
    """Brief #2281 answer 7: of a composed version, a screen of only plain links and a flow's next
    screen that its previous screen opens only from the panel, naming the screen. [] otherwise."""
    if not composed_version(root, version):
        return []
    folder = root / PROTOTYPE / version
    rel = f"{PROTOTYPE}/{version}"
    out: list[str] = []
    for path in sorted((folder / SCREENS).glob("*--*.html")):
        page_path = folder / path.name
        if not page_path.is_file():
            continue
        look = Look()
        look.feed(page_path.read_text(encoding="utf-8", errors="replace"))
        look.close()
        if look.links and not look.other:
            out.append(f"rule 7: {rel}/{path.stem}: the screen is a list of plain links")
    for members in flow_entries(root).values():
        for (_, stem), (following, _) in zip(members, members[1:], strict=False):
            path = folder / f"{stem}.html"
            if not path.is_file():
                continue
            screen = Screen()
            screen.feed(path.read_text(encoding="utf-8", errors="replace"))
            screen.close()
            if not any(link.startswith(f"{following}--") for link in screen.links):
                out.append(
                    f"rule 7: {rel}/{stem}: the flow's next screen opens only from the panel"
                )
    return out


def version_problems(root: Path, version: str) -> list[str]:
    """The problems of `docs/design/prototype/<version>/`; an empty list when it passes."""
    folder = root / PROTOTYPE / version
    rel = f"{PROTOTYPE}/{version}"
    out: list[str] = []
    expected = expected_pages(root)
    pages = {p.stem: p for p in sorted(folder.glob("*.html")) if p.is_file()}
    if expected is None:
        out.append(f"rule 7: {rel}: there is no inventory to check the pages against")
    else:
        latest = is_latest(root, version)  # only the latest version covers the inventory
        for name in sorted(expected - set(pages)) if latest else []:
            out.append(f"rule 7: {rel}/{name}: the state has no page")
        stray = sorted(set(pages) - expected - {"index"})
        if not latest and design_signoff.signed_off(root, version):
            stray = []  # a frozen older version keeps a screen the inventory removed later
        for name in stray:
            out.append(
                f"rule 7: {rel}/{name}: the page is for no screen and state of the inventory"
            )
    sheets: dict[str, str] = {}
    for name in STYLESHEETS:
        path = folder / name
        if path.is_file():
            sheets[name] = path.read_text(encoding="utf-8", errors="replace")
    out += folder_problems(folder, rel, sheets)
    extra = () if fixture_problems(root) else fixture_values(root)
    for name, path in pages.items():
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            out.append(f"rule 7: {rel}/{name}: the page cannot be read as UTF-8 text")
            continue
        out += page_problems(folder, f"{rel}/{name}", text, sheets, extra)
    out += reflow_problems(root, version)
    return out


# --- the brand kit, the fonts and the browser frame (brief #2296, ADR-0951) ----------------------

# The SHA-256 of each font file of the kit's font catalogue (`design-fonts/*.woff2`).
FONT_HASHES = (
    "8909904ab6c872eb994093482a88a28eca2cd95912d7b6fecd72103b0dc07edc",  # inter
    "0f73f35e08cde0a2f10c109c6e01d71459d97e4099ecd9a50f1b6c0209e4de2b",  # source-sans-3
    "02194deb92d3975dd30e11a3824a1f1db32b48c93654e60560cb81ce8e7b5f95",  # source-serif-4
    "98b86e85da4f346bad6585b1e8b695696e38d002ed0e874da26c762f488f3d57",  # noto-sans-telugu
)
BRAND_DIR = "docs/design/brand"
BRAND_RECORD = "docs/design/brand.md"
THEME_FILE = "docs/design/theme.md"
EMBEDS = re.compile(
    r"(?i)<(?:image|script|font|foreignobject|style|iframe)\b|@font-face|data:|\bon[a-z]+\s*="
    r"|href\s*=\s*[\"'](?!#)"
)
BROWSER_FRAME = re.compile(r'class="[^"]*\bbrowser-frame\b')
PLACEHOLDER_LINE = re.compile(r"\[|— source: the kit's default")


def logo_problems(path: Path, rel: str) -> list[str]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return [f"rule 5: {rel}: the logo cannot be read as SVG text"]
    if EMBEDS.search(text):
        return [f"rule 5: {rel}: the logo embeds an image, a font or a script"]
    return []


def brand_problems(root: Path) -> list[str]:
    """Brief #2296 answer 8: a logo SVG of the brand kit that embeds an image, a font or a script,
    and a theme whose brand record keeps a placeholder logo or font after the person chose."""
    out: list[str] = []
    folder = root / BRAND_DIR
    for path in sorted(folder.glob("*.svg")) if folder.is_dir() else []:
        out += logo_problems(path, f"{BRAND_DIR}/{path.name}")
    try:
        record = (root / BRAND_RECORD).read_text(encoding="utf-8")
        theme = (root / THEME_FILE).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return out
    chosen = record.split("## Chosen", 1)[-1] if "## Chosen" in record else ""
    if not re.search(r"(?m)^- logo: .+ — source: the person's choice, ", chosen):
        return out
    lines = re.findall(r"(?m)^- (?:logo|font): .*$", theme)
    if any(PLACEHOLDER_LINE.search(line) for line in lines):
        out.append(
            f"rule 2: {THEME_FILE}: the brand record keeps a placeholder logo or font after the "
            "person chose"
        )
    return out


def kit_problems(root: Path, version: str) -> list[str]:
    """Brief #2296 answer 8 for one version: a font file that is not a catalogue file by hash, a
    logo SVG that embeds an image, a font or a script, and, in the latest kit version of a project
    whose `[delivery] work_type` is declared and not `mobile` and whose inventory lists screens, a
    page with no browser frame (versions before the latest stay as they are)."""
    folder = root / PROTOTYPE / version
    rel = f"{PROTOTYPE}/{version}"
    out: list[str] = []
    for path in sorted(folder.glob("*.woff2")):
        if hashlib.sha256(path.read_bytes()).hexdigest() not in FONT_HASHES:
            out.append(f"rule 5: {rel}/{path.name}: the font is not a catalogue file")
    for path in sorted(folder.glob("*.svg")):
        if path.name != ICON_FILE:
            out += logo_problems(path, f"{rel}/{path.name}")
    work = playbook_format.declaration(root)[0]
    framed = work not in (None, design_standard.MOBILE_WORK_TYPE) and is_latest(root, version)
    if not framed or not expected_pages(root):
        return out
    for path in sorted(folder.glob("*.html")):
        text = path.read_text(encoding="utf-8", errors="replace")
        if not BROWSER_FRAME.search(text):
            out.append(f"rule 4: {rel}/{path.stem}: the page carries no frame")
    return out
