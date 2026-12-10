# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The prototype writer of `/agk:design prototype` (SPEC-0037 rules 4 to 6 and 12; brief #457).

Kit-only (never installed); `design.py prototype` calls `write(root)`. From the kit's design
standard, `docs/design/theme.md` and the agreed `docs/design/inventory.md`, and from nothing else,
it writes the next free version folder `docs/design/prototype/v<n>/` (`Q-S0037-4`): `index.html`
(the flows and the start of each demo path), one `<screen>--<state>.html` for each screen and each
state marked `yes` in the inventory, `standard.css` (the kit's standard unchanged), `theme.css` (the
theme block), `agk-prototype.js` (the kit's runtime unchanged), `demo.md` (one sentence for the
presenter per step of each flow) and `README.md`. With `[delivery] work_type = "mobile"` each page
and `index.html` carry `data-platform="mobile"` on `html`, the standard's phone rules (brief #2183,
ADR-0905). For `mobile` and `web-app` (`SCREEN_FORMS`; brief #2279, ADR-0944, amendment 286)
`index.html` is the page of the first screen of the first flow, and every page sits beside a
presenter panel (`data-presenter`: the state bar, the demo step and every flow folded) outside the
app's screen, which for `mobile` is drawn in the standard's phone frame. Since brief #2296
(ADR-0951) every work type whose inventory lists screens is written so, with `icons.svg`, each page
carrying inline a copy of each icon symbol it uses (`inline_icons`; brief #2415, ADR-0996); any
other work type than `mobile` is drawn in the browser frame, with the width switch (desktop 1280,
tablet 834, phone 390 px) in the panel; an inventory with no screens writes no version (rule 4).
`theme.css` loads the catalogue fonts its stacks name by `@font-face`, copied from the kit's
`design-fonts/`, and the chosen logo of the brand kit is copied as `logo.svg`. A page is the
pattern's block of `kit/templates/design-patterns.md` for its state (a state the standard does not
name uses the `default` block), its fixture slots filled from
`kit/templates/design-prototype/fixtures.json` alone, inside `page.html`, with a state bar of plain
relative links, plain relative links to the screens of its `- Links to:` line and, on a demo step,
plain links to the previous and next step.

It refuses, naming the rule and never a value: an inventory that does not exist or does not pass its
check; an inventory whose digest has no `inventory` row in `docs/design/signoffs.md` (rule 3); a
theme on the standard that does not pass the standard's theme check, or an old-format theme with a
token the standard has no role for (rule 2). With no theme it writes one from
`kit/templates/design-theme.md` with the evidence line set to the version, its brand record and
accent filled from the discovery brand answer by `design_brand.py` (brief #1840); an old-format
theme (SPEC-0029) is moved to the standard by its `Standard:` line, its five tokens mapped by
`design_standard.OLD_TOKENS` to their roles unchanged in value in light and dark, and its brand
record, source lines and evidence line carried over unchanged (rule 12). Nothing is written before
every refusal has been checked, and a folder is never overwritten. Files only: no network, no model,
no process.

`write(root, compose=True)` (`design.py prototype --compose`; brief #2281, ADR-0946, SPEC-0037
rules 4 and 6 by amendment 288) writes the newest version folder that holds only `screens/`: the
bodies the design session wrote, `<screen>--<state>.html`, from the pattern library's markup and
classes. Each body takes the place of the pattern's block inside the same shell, frame and panel,
with no list of links to other screens: its own tabs, back control, buttons and list rows link on.
A body with a `style` attribute, a class outside the standard, a script, a `style` or `link`
element, an event attribute or a reference outside the folder is refused naming the rule and the
screen; a state with no body keeps the pattern's page and is printed `not composed:
<screen>/<state>`. Only `[delivery] work_type` `mobile` and `web-app` compose. A version with its
pages (or signed off) is never recomposed. Fixture slots are filled from the kit's set extended by
the project's invented `docs/design/fixtures.json`, refused unless it passes the data guard
(`design_prototype_check.fixture_problems`); a state named by its `languages` list (`te`, `en`)
writes its page with that `lang`.
"""

from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from html.parser import HTMLParser

import design_brand
import design_inventory
import design_prototype_check
import design_signoff
import design_standard
import playbook_format
from common import CheckError

KIT = Path(__file__).resolve().parents[2]
TEMPLATES = KIT / "kit" / "templates"
PROTOTYPE_KIT = TEMPLATES / "design-prototype"
PROTOTYPE = "docs/design/prototype"
THEME = "docs/design/theme.md"
INVENTORY = design_inventory.INVENTORY
VERSION = re.compile(r"^v([1-9]\d*)$")
SLOT = re.compile(r"\{\{([a-z][a-z0-9_.-]*)\}\}")
FIELD = re.compile(r"^- ([A-Za-z][\w -]*?):(.*)$")
FENCE = re.compile(r"```css\n(.*?)```", re.S)
DECLARATION = re.compile(r"^\s*(--[\w-]+)\s*:\s*([^;]*?)\s*$")
TO_INDEX = ("link.home", "link.back")
COPIED = {
    "standard.css": TEMPLATES / "design-standard.css",
    "agk-prototype.js": PROTOTYPE_KIT / "agk-prototype.js",
}
SCREEN_FORMS = ("mobile", "web-app")  # the work types whose first view is a screen (brief #2279)
ICONS = ("icons.svg", TEMPLATES / "design-icons.svg")  # the kit's icon set (brief #2280, ADR-0945)
ICON_MARKUP = re.compile(  # both forms: the file's and the page's (brief #2415 answer 2)
    r'<svg class="icon" aria-hidden="true">'
    r'<use href="(?:icons\.svg#|#icon-)[a-z0-9-]+"></use></svg>'
)
ICON_REF = re.compile(r'(<use href=")(?:icons\.svg#|#icon-)([a-z][a-z0-9-]*)(")')
ICON_PREFIX = "icon-"  # an inline symbol's id: `filter`, `mail`, `message` are field ids too
OWN_ICON_ID = re.compile(r'\bid="icon-')
REFUSAL = "rule 3: the inventory has no inventory row in docs/design/signoffs.md for its digest"
SCREENS = design_prototype_check.SCREENS
BANNED_TAGS = frozenset("script style link iframe frame object embed base portal meta".split())
LOCAL_FILE = re.compile(  # a page, the icon set or the chosen logo (brief #2296), of the folder
    r"^(?:[a-z0-9][a-z0-9-]*--[a-z0-9-]+\.html|(?:icons|logo)\.svg)?(?:#[\w-]*)?$"
)


# --- reading -------------------------------------------------------------------------------------


def patterns() -> dict[str, dict[str, str]]:
    """{pattern: {state: html block}} of the kit's pattern library."""
    found: dict[str, dict[str, str]] = {}
    text = (TEMPLATES / "design-patterns.md").read_text(encoding="utf-8")
    pattern = state = None
    for part in re.split(r"(?m)^(##+ .*)$", text):
        if part.startswith("### ") and pattern is not None:
            state = part[4:].strip()
        elif part.startswith("## "):
            pattern, state = part[3:].strip(), None
            found[pattern] = {}
        elif pattern is not None and state is not None:
            blocks = re.findall(r"```html\n(.*?)```", part, re.S)
            if blocks:
                found[pattern][state] = blocks[0].rstrip("\n")
    return found


def screens(root: Path) -> list[dict]:
    """The screens of the inventory, in file order, with their pages (the states marked `yes`)."""
    parts = design_inventory._parts((root / INVENTORY).read_text(encoding="utf-8"))
    found = []
    for heading, lines in parts.get("Screens", []):
        fields: dict[str, str] = {}
        states: list[str] = []
        for line in lines:
            match = FIELD.match(line)
            if not match:
                continue
            name, value = match.group(1).strip(), match.group(2).strip()
            if name.startswith("State "):
                if value == "yes":
                    states.append(name[len("State ") :].strip())
            else:
                fields.setdefault(name, value)
        links = fields.get("Links to", "none")
        found.append(
            {
                "id": heading,
                "title": heading.replace("-", " ").capitalize(),
                "flow": fields.get("Flow", ""),
                "pattern": fields.get("Pattern", ""),
                "links": []
                if links == "none"
                else [n.strip() for n in links.split(",") if n.strip()],
                "states": states,
            }
        )
    return found


def fixtures(root: Path | None = None) -> dict[str, str]:
    """{`<group>.<key>`: value} of the kit's fixture set, extended by the project's invented
    `docs/design/fixtures.json` when it passes the data guard (brief #2281 answer 2)."""
    data = json.loads((PROTOTYPE_KIT / "fixtures.json").read_text(encoding="utf-8"))
    found = {
        f"{group}.{key}": str(value)
        for group, values in data.items()
        if isinstance(values, dict)
        for key, value in values.items()
    }
    if root is None or not (root / design_prototype_check.PROJECT_FIXTURES).is_file():
        return found
    problems = design_prototype_check.fixture_problems(root)
    if problems:
        raise CheckError(problems[0])
    project = json.loads((root / design_prototype_check.PROJECT_FIXTURES).read_text("utf-8"))
    for group, values in project.items():
        if isinstance(values, dict):
            found.update({f"{group}.{key}": str(value) for key, value in values.items()})
    return found


def languages(root: Path) -> tuple[str, ...]:
    """The `languages` list of the project's fixture file (brief #2281 answer 4), or ()."""
    path = root / design_prototype_check.PROJECT_FIXTURES
    if not path.is_file():
        return ()
    listed = json.loads(path.read_text(encoding="utf-8")).get("languages", [])
    return tuple(str(code) for code in listed if re.fullmatch(r"[a-z]{2,3}", str(code)))


def allowed_classes() -> frozenset[str]:
    """The standard's classes: those of the pattern library's markup and of the stylesheet."""
    text = (TEMPLATES / "design-patterns.md").read_text(encoding="utf-8")
    found = {
        name
        for block in re.findall(r"```html\n(.*?)```", text, re.S)
        for value in re.findall(r'class="([^"]*)"', block)
        for name in value.split()
    }
    css = (TEMPLATES / "design-standard.css").read_text(encoding="utf-8")
    found |= set(re.findall(r"\.([a-z][\w-]*)", re.sub(r"/\*.*?\*/", "", css, flags=re.S)))
    return frozenset(found)


class Body(HTMLParser):
    """Whether a composed body keeps to the library: the first thing outside it, or ''."""

    def __init__(self, classes: frozenset[str]) -> None:
        super().__init__(convert_charrefs=True)
        self.classes = classes
        self.problem = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.problem:
            return
        found = dict(attrs)
        if tag in BANNED_TAGS:
            self.problem = "a script, style, link or frame element"
        elif "style" in found:
            self.problem = "a style attribute"
        elif any(name.startswith("on") for name in found):
            self.problem = "an event attribute"
        elif set(str(found.get("class") or "").split()) - self.classes:
            self.problem = "a class outside the standard"
        elif any(
            name in ("href", "src", "srcset", "poster", "data", "action", "formaction")
            and not LOCAL_FILE.match(SLOT.sub("", str(value or "")) or "")
            for name, value in found.items()
        ):
            self.problem = "a reference outside the version folder"

    handle_startendtag = handle_starttag


def sections(text: str) -> list[tuple[str, list[str]]]:
    """[(heading, lines)] of a markdown text by its `## ` headings; the first heading is ''."""
    found: list[tuple[str, list[str]]] = [("", [])]
    for line in text.splitlines():
        if line.startswith("## "):
            found.append((line[3:].strip(), []))
        else:
            found[-1][1].append(line)
    return found


def joined(parts: list[tuple[str, list[str]]]) -> str:
    out: list[str] = []
    for heading, lines in parts:
        if heading:
            out.append(f"## {heading}")
        out.extend(lines)
    return "\n".join(out).rstrip("\n") + "\n"


def layout(text: str) -> tuple[str, str, str]:
    """(density, alignment, style) of the theme's layout block; style is "" when none is set."""
    values = {"density": "comfortable", "alignment": "start", "style": ""}
    for heading, lines in sections(text):
        if heading != "Layout":
            continue
        for line in lines:
            match = re.match(r"^-\s*(density|alignment|style)\s*:\s*(\S+)\s*$", line.strip())
            if match:
                values[match.group(1)] = match.group(2)
    return values["density"], values["alignment"], values["style"]


# --- the theme (rules 2 and 12) ------------------------------------------------------------------


def old_tokens(text: str) -> tuple[dict[str, str], dict[str, str]]:
    """(light, dark) of an old-format theme's one token block; a token with no role is refused."""
    body = "\n".join(
        lines for heading, part in sections(text) if heading == "Tokens" for lines in part
    )
    fences = FENCE.findall(body)
    if len(fences) != 1:
        raise CheckError(f"rule 2: {THEME}: the old theme does not hold one token block")
    rules, outside = design_standard.css_rules(fences[0])
    light: dict[str, str] = {}
    dark: dict[str, str] = {}
    unknown = bool(outside.strip())
    for prelude, rule in rules:
        if prelude == ":root":
            target, bodies = light, [rule]
        elif design_standard.DARK_QUERY.match(prelude):
            inner, rest = design_standard.css_rules(rule)
            unknown = unknown or bool(rest.strip()) or any(p != ":root" for p, _ in inner)
            target, bodies = dark, [b for p, b in inner if p == ":root"]
        else:
            unknown = True
            continue
        for part in (p for b in bodies for p in b.split(";") if p.strip()):
            match = DECLARATION.match(part)
            if not match or match.group(1) not in design_standard.OLD_TOKENS:
                unknown = True
            else:
                target[match.group(1)] = match.group(2)
    if unknown:
        raise CheckError(
            f"rule 2: {THEME}: the old theme sets a token or rule the standard has no role for; "
            "move it by hand"
        )
    return light, dark


REPLACED = {"Tokens", "Contrast", "Rules"}  # the old sections the standard's text replaces


def with_logo(brand: list[str], logo: str) -> list[str]:
    """The Brand section with the template's placeholder logo line when it has none."""
    if any(design_standard.LOGO_LINE.match(line) for line in brand):
        return brand
    items = [i for i, ln in enumerate(brand) if ln.startswith("- ")]
    if items:
        return [*brand[: items[-1] + 1], logo, *brand[items[-1] + 1 :]]
    filled = [i for i, ln in enumerate(brand) if ln.strip()]
    if not filled:
        return ["", logo, ""]
    last = filled[-1] + 1
    return [*brand[:last], "", logo, *brand[last:]]


def moved_theme(text: str, version: str) -> str:
    """The old-format theme moved onto the standard (SPEC-0037 rules 2 and 12).

    The owner's title, the text before the first section and every section but Tokens, Contrast
    and Rules stay unchanged and in place; Tokens becomes the theme and layout blocks, Rules the
    standard's rules, Contrast goes (the standard computes it).
    """
    light, dark = old_tokens(text)
    old = sections(text)
    names = [heading for heading, _ in old[1:]]
    if {"Theme", "Layout"} & set(names) or len(names) != len(set(names)):
        raise CheckError(
            f"rule 2: {THEME}: the old theme has a section the standard's would replace; "
            "move it by hand"
        )
    template = dict(sections(template_theme().replace("{{evidence}}", f"{PROTOTYPE}/{version}/")))

    def block(values: dict[str, str], indent: str) -> list[str]:
        return [
            f"{indent}  {design_standard.token(design_standard.OLD_TOKENS[name])}: {values[name]};"
            for name in design_standard.OLD_TOKENS
            if name in values
        ]

    css = [":root {", *block(light, ""), "}"]
    if dark:
        css += [
            "@media (prefers-color-scheme: dark) {",
            "  :root {",
            *block(dark, "  "),
            "  }",
            "}",
        ]
    standard = f"Standard: agk design standard {design_standard.STANDARD}"
    lead = list(old[0][1])
    at = 1 if lead and lead[0].startswith("# ") else 0
    lead[at:at] = ["", standard] if at else [standard, ""]
    logo = next(ln for ln in template["Brand"] if design_standard.LOGO_LINE.match(ln))
    out: list[tuple[str, list[str]]] = [("", lead)]
    for heading, lines in old[1:]:
        if heading == "Brand":
            out.append((heading, with_logo(list(lines), logo)))
        elif heading == "Tokens":
            out.append(("Theme", ["", "```css", *css, "```", ""]))
            out.append(("Layout", list(template["Layout"])))
        elif heading == "Rules":
            out.append((heading, list(template["Rules"])))
        elif heading not in REPLACED:
            out.append((heading, list(lines)))
    # a standard section the old theme lacks goes after the standard section before it
    order = [h for h, _ in sections(template_theme())[1:]]
    for i, heading in enumerate(order):
        present = [h for h, _ in out]
        if heading in present:
            continue
        before = [present.index(h) for h in order[:i] if h in present]
        at = max(before, default=0) + 1
        lines = list(template[heading])
        if lines and lines[-1].strip():
            lines.append("")
        out.insert(at, (heading, lines))
    return joined(out)


def template_theme() -> str:
    return (TEMPLATES / "design-theme.md").read_text(encoding="utf-8")


def theme_for(root: Path, version: str, palette: str | None = None) -> tuple[str, str | None, str]:
    """(the theme text the version uses, the text to write or None, what to print)."""
    path = root / THEME
    if not path.is_file():  # filled from the discovery brand answer (brief #1840)
        text, notes = design_brand.theme_text(root, f"{PROTOTYPE}/{version}/", palette=palette)
        return text, text, "\n".join([f"wrote {THEME}", *notes])
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise CheckError(f"rule 2: {THEME} cannot be read") from None
    if design_standard.theme_format(text) == "old":
        moved = moved_theme(text, version)
        return moved, moved, f"moved {THEME} to agk design standard {design_standard.STANDARD}"
    if design_standard.standard_theme_problems(text):
        raise CheckError(f"rule 2: {THEME}: the theme does not pass the standard's theme check")
    return text, None, ""


# --- the pages (rules 4 to 6) --------------------------------------------------------------------


def page_name(screen: str, state: str) -> str:
    return f"{screen}--{state}.html"


def entry(screen: dict) -> str:
    """The page a link to SCREEN opens: its `default` page, else its first page."""
    if "default" in screen["states"]:
        return page_name(screen["id"], "default")
    return page_name(screen["id"], screen["states"][0]) if screen["states"] else "index.html"


def fill(block: str, screen: dict, by_id: dict[str, dict], data: dict[str, str]) -> str:
    """BLOCK with its slots filled: links to pages of the folder, data from the fixtures only."""
    targets = [entry(by_id[n]) for n in screen["links"] if n in by_id] or [entry(screen)]
    links: dict[str, str] = {}

    def value(match: re.Match) -> str:
        key = match.group(1)
        if key in TO_INDEX:
            return "index.html"
        if key.startswith("link."):
            if key not in links:
                links[key] = targets[len(links) % len(targets)]
            return links[key]
        if key == "page.title":
            return html.escape(screen["title"])
        if key not in data:
            raise CheckError("rule 6: a pattern slot has no value in the fixture set")
        return html.escape(data[key])

    return SLOT.sub(value, block)


def sentence(screen: dict, by_id: dict[str, dict]) -> str:
    """The presenter's one sentence for SCREEN's step of its flow."""
    text = (
        f"Open the {screen['title'].lower()} screen ({screen['pattern']}) of the "
        f"{screen['flow']} flow"
    )
    named = [by_id[n]["title"].lower() for n in screen["links"] if n in by_id]
    if named:
        listed = named[0] if len(named) == 1 else ", ".join(named[:-1]) + " and " + named[-1]
        text += ", and show that it leads on to " + listed
    return text.replace(".", "") + "."


def flows(all_screens: list[dict]) -> dict[str, list[dict]]:
    """{flow: [its screens with a page]} in the inventory's order."""
    found: dict[str, list[dict]] = {}
    for screen in all_screens:
        if screen["states"]:
            found.setdefault(screen["flow"], []).append(screen)
    return found


def nav_list(label: str, items: list[str], extra: str = "") -> str:
    """A `nav` of plain links in a row that wraps (`.cluster`), at every breakpoint."""
    lines = [f'<nav class="cluster" aria-label="{html.escape(label)}"{extra}>', *items, "</nav>"]
    return "\n".join(lines)


def link(href: str, text: str, attrs: str = "") -> str:
    return f'<a class="nav-link" href="{href}"{attrs}>{html.escape(text)}</a>'


def page(
    screen: dict,
    state: str,
    by_id: dict[str, dict],
    library: dict[str, dict[str, str]],
    data: dict[str, str],
    demo: dict[str, tuple[str, str, str, str]],
    shell: str,
    panel: str | None = None,
    phone: bool = False,
    body: str | None = None,
    lang: str | None = None,
) -> str:
    blocks = library[screen["pattern"]]
    block = fill(
        blocks.get(state, blocks["default"]) if body is None else body, screen, by_id, data
    )
    bar = [
        link(
            page_name(screen["id"], s),
            s,
            ' aria-current="page"' if s == state else "",
        )
        for s in screen["states"]
    ]
    states = nav_list(f"States of {screen['title'].lower()}", bar, ' id="states"')
    parts = [] if panel is not None else [states]
    heading = "" if "<h1" in block else f"<h1>{html.escape(screen['title'])}</h1>\n"
    if "<main" in block:
        parts.append(heading + block)
    else:
        parts.append(f'<main id="main" class="stack">\n{heading}{block}\n</main>')
    linked = [by_id[n] for n in screen["links"] if n in by_id] if body is None else []
    if linked:
        parts.append(
            nav_list("Links to other screens", [link(entry(s), s["title"]) for s in linked])
        )
    name = page_name(screen["id"], state)
    side = [states]
    if name in demo:
        text, previous, following, where = demo[name]
        (parts if panel is None else side).append(
            nav_list(
                f"Demo: {where}",
                [
                    link(previous, "Previous step", ' rel="prev"'),
                    link(following, "Next step", ' rel="next"'),
                ],
                f' data-demo="{html.escape(text)}"',
            )
        )
    title = f"{screen['title']}, {state}"
    if panel is None:  # a work type with no screen form: today's page
        parts.append('<p><a href="index.html">All flows</a></p>')
        body = '<div class="page stack">\n' + "\n".join(parts) + "\n</div>"
    else:
        body = framed(f"{title}", side + [panel], "\n".join(parts), phone)
    if lang:  # a language state (brief #2281 answer 4)
        shell = re.sub(r'(<html\b[^>]*?) lang="en"', rf'\1 lang="{lang}"', shell, count=1)
    return shell.replace("{{title}}", html.escape(title)).replace("{{content}}", body)


STATUS = (  # the frame's status bar, drawn by standard.css: no image (brief #2279 answer 1)
    '<div class="phone-status" aria-hidden="true"><span>9:41</span><span class="phone-glyphs">'
    '<span class="phone-signal"><i></i><i></i><i></i><i></i></span>'
    '<span class="phone-battery"></span></span></div>'
)


BREAKPOINT_SWITCH = (  # the browser frame's widths, no script (brief #2296 answer 1)
    '<fieldset class="breakpoints stack"><legend>Width</legend>'
    + "".join(
        f'<label><input type="radio" name="width" value="{w}"{" checked" if i == 0 else ""}> '
        f"{n} {w}</label>"
        for i, (n, w) in enumerate(
            zip(("Desktop", "Tablet", "Phone"), design_brand.BREAKPOINTS, strict=True)
        )
    )
    + "</fieldset>"
)


def framed(title: str, side: list[str], content: str, phone: bool) -> str:
    """The presenter panel beside the app's screen; for a phone, the screen in the phone frame
    (SPEC-0037 rule 4 by amendment 286; brief #2279, ADR-0944); else in the browser frame with the
    width switch in the panel (brief #2296, ADR-0951)."""
    if not phone:
        side = [*side, BREAKPOINT_SWITCH]
    panel = "\n".join(
        [
            '<aside class="presenter stack" aria-label="Presenter panel" data-presenter>',
            f"<p><strong>{html.escape(title)}</strong></p>",
            *side,
            "<p>Keys: d demo, n next step, p previous step, h hide this panel.</p>",
            "</aside>",
        ]
    )
    screen = f'<div class="page stack">\n{content}\n</div>'
    if phone:
        screen = "\n".join(
            [
                '<div class="phone-frame">',
                STATUS,
                f'<div class="phone-screen" id="screen">\n{screen}\n</div>',
                '<div class="phone-home" aria-hidden="true"></div>',
                "</div>",
            ]
        )
    else:
        screen = "\n".join(
            [
                '<div class="browser-frame">',
                '<div class="browser-bar" aria-hidden="true"><span class="browser-dots"></span>'
                f'<span class="browser-address">{html.escape(title)}</span></div>',
                f'<div class="app-screen" id="screen">\n{screen}\n</div>',
                "</div>",
            ]
        )
    return f'<div class="prototype">\n{panel}\n{screen}\n</div>'


def flow_panel(paths: dict[str, list[dict]]) -> str:
    """Every flow, folded, with its demo start and every screen's states (brief #2279 Q-2)."""
    parts = []
    for flow, members in paths.items():
        items = []
        for screen in members:
            states = ", ".join(
                f'<a href="{page_name(screen["id"], s)}">{html.escape(s)}</a>'
                for s in screen["states"]
            )
            items.append(f'<li class="list-item">{html.escape(screen["title"])}: {states}</li>')
        parts += [
            f"<details><summary>{html.escape(flow)}</summary>",
            f'<p><a class="nav-link" href="{entry(members[0])}#demo">'
            f"Start the demo of {html.escape(flow)}</a></p>",
            '<ul class="list">',
            *items,
            "</ul>",
            "</details>",
        ]
    return nav_list("Flows", parts).replace('class="cluster" ', 'class="stack" ', 1)


def demo_steps(
    paths: dict[str, list[dict]], by_id: dict[str, dict]
) -> tuple[dict[str, tuple[str, str, str, str]], str]:
    """({step page: (sentence, previous, next, where)}, the text of `demo.md`)."""
    steps: dict[str, tuple[str, str, str, str]] = {}
    lines: list[str] = []
    for flow, members in paths.items():
        lines += ["", f"## {flow}", ""]
        names = [entry(s) for s in members]
        for number, screen in enumerate(members, 1):
            text = sentence(screen, by_id)
            previous = names[number - 2] if number > 1 else "index.html"
            following = names[number] if number < len(names) else "index.html"
            where = f"step {number} of {len(names)} of the {flow} flow"
            steps[names[number - 1]] = (text, previous, following, where)
            lines.append(f"{number}. `{names[number - 1]}`: {text}")
    return steps, "\n".join(lines)


def index(paths: dict[str, list[dict]], shell: str, version: str) -> str:
    parts = []
    for number, (flow, members) in enumerate(paths.items(), 1):
        start = entry(members[0])
        items = []
        for screen in members:
            states = ", ".join(
                f'<a href="{page_name(screen["id"], s)}">{html.escape(s)}</a>'
                for s in screen["states"]
            )
            items.append(f'<li class="list-item">{html.escape(screen["title"])}: {states}</li>')
        parts.append(
            "\n".join(
                [
                    f'<section class="stack" aria-labelledby="flow-{number}">',
                    f'<h2 id="flow-{number}">{html.escape(flow)}</h2>',
                    f'<p><a class="button button-primary" href="{start}#demo">'
                    f"Start the demo of {html.escape(flow)}</a></p>",
                    '<ul class="list">',
                    *items,
                    "</ul>",
                    "</section>",
                ]
            )
        )
    return shell.replace("{{title}}", f"Prototype {version}").replace("{{flows}}", "\n".join(parts))


# --- writing -------------------------------------------------------------------------------------


def next_version(root: Path) -> str:
    folder = root / PROTOTYPE
    numbers = [
        int(m.group(1))
        for p in (folder.iterdir() if folder.is_dir() else [])
        if (m := VERSION.match(p.name))  # a file named `v<n>` is counted too: never reused
    ]
    return f"v{max(numbers, default=0) + 1}"


def icon_symbols() -> dict[str, str]:
    """{name: the `<symbol>` element, as written} of the kit's icon set."""
    text = ICONS[1].read_text(encoding="utf-8")
    return {
        m.group(1): m.group(0)
        for m in re.finditer(r'<symbol id="([a-z][a-z0-9-]*)"[^>]*>.*?</symbol>', text, re.S)
    }


def inline_icons(text: str, name: str, symbols: dict[str, str] | None = None) -> str:
    """Brief #2415 answers 1, 2 and 8 (amendment 307): TEXT with each icon named `#icon-<name>`
    and, right after the opening of its body, one hidden block holding a copy of each symbol it
    uses, its id prefixed `icon-`; a page with no icon is unchanged. Refused, naming the screen
    NAME: an id of the page's own markup that starts `icon-`, an icon the set lacks."""
    symbols = icon_symbols() if symbols is None else symbols
    if OWN_ICON_ID.search(text):
        raise CheckError(f"rule 4: {name}: an id is also an icon's")
    used: list[str] = []

    def swap(match: re.Match[str]) -> str:
        icon = match.group(2)
        if icon not in symbols:
            raise CheckError(f"rule 4: {name}: an icon is not in the icon set")
        if icon not in used:
            used.append(icon)
        return f"{match.group(1)}#{ICON_PREFIX}{icon}{match.group(3)}"

    text = ICON_REF.sub(swap, text)
    if not used:
        return text
    copies = [
        symbols[i].replace(f'<symbol id="{i}"', f'<symbol id="{ICON_PREFIX}{i}"', 1) for i in used
    ]
    block = '<svg aria-hidden="true" hidden>\n' + "\n".join(copies) + "\n</svg>\n"
    return re.sub(r"(<body\b[^>]*>\n?)", lambda m: m.group(1) + block, text, count=1)


def agreed(root: Path) -> None:
    """Refuse an inventory that is missing, fails its check, or has no `inventory` row."""
    if not (root / INVENTORY).is_file():
        raise CheckError(f"rule 3: {INVENTORY} does not exist")
    if design_inventory.inventory_problems(root):
        raise CheckError("rule 3: the inventory does not pass its check; run check_design.py")
    digest = design_signoff.inventory_digest(root)
    rows = design_signoff.rows(root)
    if not any(r["kind"] == "inventory" and r["digest"] == digest for r in rows):
        raise CheckError(REFUSAL)


def build(
    root: Path, version: str, palette: str | None = None, bodies: dict[str, str] | None = None
) -> tuple[dict[str, str], str | None, str]:
    """({file name: text} of the version folder, the theme to write or None, what to print);
    BODIES ({page name: composed body}) take the place of the pattern blocks (brief #2281)."""
    theme, theme_out, note = theme_for(root, version, palette)
    density, alignment, style = layout(theme)
    all_screens = screens(root)
    by_id = {s["id"]: s for s in all_screens}
    library = patterns()
    data = fixtures(root)
    spoken = languages(root)
    for screen in all_screens:
        if screen["pattern"] not in library:
            raise CheckError(f"rule 3: {screen['id']}: the pattern is not one of the standard's")

    work = playbook_format.declaration(root)[0]
    phone = work == design_standard.MOBILE_WORK_TYPE
    declared = work is not None  # every declared work type with screens (brief #2296, ADR-0951)

    def shell(name: str) -> str:
        text = (PROTOTYPE_KIT / name).read_text(encoding="utf-8")
        if phone:  # a phone screen in the standard's mobile rules (brief #2183, ADR-0905)
            text = text.replace("<html ", f"<html {design_standard.PLATFORM_MARK} ", 1)
        if declared and style in design_standard.PRESETS:  # every work type (brief #2296)
            text = text.replace("<html ", f'<html data-style="{style}" ', 1)
        return text.replace("{{density}}", density).replace("{{alignment}}", alignment)

    if not declared:  # no `[delivery] work_type`: today's pages, with no icon markup
        library = {
            name: {state: ICON_MARKUP.sub("", block) for state, block in blocks.items()}
            for name, blocks in library.items()
        }

    paths = flows(all_screens)
    steps, demo_text = demo_steps(paths, by_id)
    out: dict[str, str] = {}
    page_shell = shell("page.html")
    panel = flow_panel(paths) if declared and paths else None  # every work type (brief #2296)
    symbols = icon_symbols()
    for screen in all_screens:
        for state in screen["states"]:
            name = page_name(screen["id"], state)
            out[name] = page(
                screen,
                state,
                by_id,
                library,
                data,
                steps,
                page_shell,
                panel,
                phone,
                (bodies or {}).get(name),
                state if state in spoken else None,
            )
            if declared:  # each icon inline, drawn from the files (brief #2415, ADR-0996)
                out[name] = inline_icons(out[name], name[:-5], symbols)
    if panel is None:
        out["index.html"] = index(paths, shell("index.html"), version)
    else:  # the first screen of the first flow (brief #2279 answer 2)
        out["index.html"] = out[entry(next(iter(paths.values()))[0])]
    block = FENCE.findall(joined([s for s in sections(theme) if s[0] == "Theme"]))[0]
    out["theme.css"] = (
        f"/* theme.css of {PROTOTYPE}/{version}/: the theme block of {THEME} "
        "(SPEC-0037 rule 2), loaded after standard.css. */\n"
        + design_brand.face_rules(design_brand.font_faces(block))  # brief #2296 answer 3
        + block
    )
    out["demo.md"] = (
        f"# Demo paths of {version}\n\nOne sentence for the presenter per step of each flow "
        "(SPEC-0037 rule 4). Start each path from `index.html`; in a page, d shows the sentence, "
        "n opens the next step and p the previous one.\n" + demo_text + "\n"
    )
    out["README.md"] = (
        (PROTOTYPE_KIT / "README.md").read_text(encoding="utf-8").replace("{{version}}", version)
    )
    return out, theme_out, note


def write(root: Path, palette: str | None = None, compose: bool = False) -> int:
    """Write the next version, or with COMPOSE the draft version from its bodies (brief #2281)."""
    if (root / INVENTORY).is_file() and not screens(root):  # brief #2296 answer 1
        print(
            "no prototype: the inventory lists no screens; a product with no screens is shown by "
            "its Demo: or Walkthrough: line (rule 4)"
        )
        return 0
    if compose:
        version, bodies = composed(root)
    else:
        agreed(root)
        version, bodies = next_version(root), None
    out, theme_out, note = build(root, version, palette, bodies)
    folder = root / PROTOTYPE / version
    for name in sorted(set(bodies or {}) - set(out)):
        raise CheckError(
            f"rule 4: {name[:-5]}: the body is for no screen and state of the inventory"
        )
    try:
        folder.mkdir(parents=True, exist_ok=compose)  # never overwritten
    except (FileExistsError, NotADirectoryError):
        raise CheckError(
            f"rule 4: {PROTOTYPE}/{version}/ cannot be made; nothing is overwritten"
        ) from None
    for name, text in out.items():
        (folder / name).write_text(text, encoding="utf-8")
    copied = dict(COPIED)
    if playbook_format.declaration(root)[0] is not None:  # every work type (brief #2296)
        copied[ICONS[0]] = ICONS[1]
    for name in design_brand.font_faces(out["theme.css"]):  # only the chosen families
        copied[name] = design_brand.FONT_DIR / name
    theme = theme_out if theme_out is not None else (root / THEME).read_text(encoding="utf-8")
    logo = re.search(r"(?m)^- logo: (docs/design/brand/[\w.-]+\.svg) — ", theme)
    if logo and (root / logo.group(1)).is_file():  # the chosen logo, as `logo.svg`
        copied["logo.svg"] = root / logo.group(1)
    for name, source in copied.items():
        (folder / name).write_bytes(source.read_bytes())  # byte-equal to the kit's file
    for name in sorted(n for n in out if "--" in n and bodies is not None and n not in bodies):
        screen, state = name[:-5].split("--", 1)
        print(f"not composed: {screen}/{state}")
    print(f"wrote {PROTOTYPE}/{version}/")
    if theme_out is not None:
        (root / THEME).write_text(theme_out, encoding="utf-8")
        print(note)
    return 0


def draft(root: Path) -> str:
    """The newest version folder that holds only `screens/`, the one to compose (rule 4)."""
    folder = root / PROTOTYPE
    found = sorted(
        (int(m.group(1)), p.name)
        for p in (folder.iterdir() if folder.is_dir() else [])
        if p.is_dir() and (m := VERSION.match(p.name))
    )
    if not found:
        raise CheckError(f"rule 4: no version folder of {PROTOTYPE}/ holds {SCREENS}/ to compose")
    version = found[-1][1]
    held = {p.name for p in (folder / version).iterdir()}
    if held != {SCREENS} or design_signoff.signed_off(root, version):
        raise CheckError(
            f"rule 4: {PROTOTYPE}/{version}/ is written or signed off; it is never recomposed"
        )
    return version


def composed(root: Path) -> tuple[str, dict[str, str]]:
    """Brief #2281 answer 1: the draft version and its bodies, each kept to the library."""
    work = playbook_format.declaration(root)[0]
    if work not in SCREEN_FORMS:
        raise CheckError("rule 4: composition is for [delivery] work_type mobile or web-app")
    agreed(root)
    version = draft(root)
    classes = allowed_classes()
    bodies: dict[str, str] = {}
    for path in sorted((root / PROTOTYPE / version / SCREENS).glob("*.html")):
        text = path.read_text(encoding="utf-8")
        check = Body(classes)
        check.feed(text)
        check.close()
        if check.problem:
            raise CheckError(f"rule 4: {path.stem}: the body holds {check.problem}")
        bodies[path.name] = text.strip("\n")
    return version, bodies
