# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The design check (SPEC-0029 rule 7; SPEC-0037 rules 2, 3). Installed: `kit/manifest.json` lists
it in `verbatim`, with the modules it imports, `design_standard.py`, `design_inventory.py`,
`design_prototype_check.py`, `design_signoff.py`, `design_import.py`, `design_usability.py`,
`design_inspiration.py` and `front_door.py`.

First, while `[quality] grill_hold` is true, a design `docs/design/architecture/<slug>.md` whose
`docs/discovery/<slug>.md` has a `## Readiness` line with a critical item open and no accepted risk
is held, naming SPEC-0073 rule 6, the file and the setting (`front_door.design_holds`, brief #1938,
ADR-0803); a refused `[quality]` table fails naming the setting, never read as held or clear.

Reads `docs/design/theme.md` and the folders of `docs/design/mockups/` and fails, naming the rule
and the path and never a value, on: a script or an event handler in a mockup, an external request
or a loaded resource, a colour that is not a token, a token block that is not one with a light and
a dark set, a contrast under 4.5:1 (computed from the tokens, in both modes), a brand value with no
source, an evidence line that points to no mockup, prototype or imported folder (an imported
version `docs/design/imported/i<n>/` is evidence as a kit version is, ADR-0770). When
`docs/design/inventory.md` exists, `design_inventory.py` checks it (SPEC-0037 rule 3): an empty
slot, a requirement or a screen left out, a pattern that is not the standard's, a link to no screen
or a missing state fails naming the rule and the screen. Each prototype version folder
`docs/design/prototype/v<n>/` is checked by `design_prototype_check.py` (SPEC-0037 rules 5, 7 and
8): its pages against the inventory, its links, the kit's hashed runtime as its one script, its two
stylesheets, its colours and contrast, placeholders, fixture data, the accessibility and layout
basics (a composed version's flow links and the project's fixture file too, brief #2281), and the
reflow record, which reads `design: reflow not run (<version>)` when it is absent
or incomplete, information and never `ok`. Only the latest kit version must cover the inventory
(brief #1208, ADR-0512); an older version that lacks a state reads
`design: v<n> predates the inventory; v<m> is the version checked for coverage`, information only.
A theme with the line
`Standard: agk design standard <n>` is on the kit's standard (SPEC-0037 rule 2): it may set only its
theme block and its layout block, and its contrast is computed on the standard's colour roles after
its overrides, in light and dark; a theme without the line is checked as before. A version
with a `design` row in `docs/design/signoffs.md` is frozen (SPEC-0037 rule 9, `design_signoff.py`):
a change in its folder outside `screenshots/` fails naming the version. Two things are information
and not failures: a theme whose evidence folder has no approval line, or whose prototype or imported
version has no `design` row of its digest (rule 12), reads "not approved yet", and a placeholder
brand is reported as at risk.
Each imported version `docs/design/imported/i<n>/` is checked by `design_import.py` (SPEC-0037
rule 15 as amendment 161 items 2 and 3 propose): its files against `manifest.json` and
`external.txt`, its `map.md` against the manifest and the inventory, and every `yes` state of the
inventory must be covered by a row of an imported version or a page of a kit version. Rules 5 to 7
do not apply to an imported version, whose pages are read as text and never opened.
A map whose rows are all `out:` while the inventory lists no screen fails, naming rule 15 and
`docs/design/imported/` (`design_inventory.all_out_problems`, amendment 219, brief #1779).
With an inventory and a declared `web-app` or `mobile` work type, `design_usability.py` checks
`docs/design/usability.md` (SPEC-0038 rule 10 by amendment 237, brief #1953, ADR-0809): each screen
lists the ten usability heuristics for the newest version; any other work type reads
`design: usability not applicable (work type)`.
`docs/design/inspirations.md`, the person's inspirations (brief #2181, ADR-0904), is checked by
`design_inspiration.py`: a malformed section fails naming its field, and a design version holding
an image or font file a section names, a section's `Source:` name in a page, or an `external.txt`
link to its site fails naming the version and the section's number, never a value; a section
whose closest pattern is to be asked reads `design: inspiration <n>: ask the person ...`.
With a declared `mobile` work type, a phone version (its pages marked `data-platform="mobile"`,
brief #2183, ADR-0905) also fails a page without the mark, a control under 44 x 44 CSS px at the iOS
size or 48 x 48 at the Android sizes, a bottom tab bar of more than five tabs, and a `small` touch
or `under` safe-area entry of its reflow record, naming the size; the latest version of a mobile
project written before the phone form reads `design: <v> predates the phone frame; ...`,
information only. A framed mobile version (its runtime the panel's, brief #2279, ADR-0944) also
fails a page that is not a screen inside the phone frame and an app screen that holds the state
switch, as rule 4, naming the screen.
Files only: no network, no model, nothing written.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import design_import
import design_inspiration
import design_inventory
import design_prototype_check
import design_signoff
import design_standard
import design_usability
import front_door
from common import repo_root, run, utf8_output

NAME = "design"
THEME = "docs/design/theme.md"
INVENTORY = design_inventory.INVENTORY
MOCKUPS = "docs/design/mockups"
MIN_CONTRAST = 4.5
FOLDER = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9][a-z0-9-]*$")
EVIDENCE = re.compile(
    r"^Evidence:\s*docs/design/"
    r"(?:mockups/([^/\s]+)|prototype/(v[1-9]\d*)|imported/(i[1-9]\d*))/?\s*$",
    re.M,
)
PROTOTYPE = "docs/design/prototype"
APPROVAL = re.compile(r"(?m)^Approved by \S.* on \d{4}-\d{2}-\d{2}\s*$")
BRAND = re.compile(r"^- ([^:]+):\s+(.+?)\s+—\s+source:\s+(\S.*)$")
PAIR = re.compile(r"^-\s+(--[\w-]+)\s+on\s+(--[\w-]+)\s*$")
HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
DARK_MEDIA = re.compile(r"@media\s*\(\s*prefers-color-scheme\s*:\s*dark\s*\)\s*\{")
ROOT_RULE = re.compile(r":root\s*\{([^}]*)\}")
DECLARATION = re.compile(r"([a-zA-Z-]+)\s*:\s*([^;{}]+)")
COLOUR_LITERAL = re.compile(
    r"#[0-9a-fA-F]{3,8}\b|\b(?:rgb|rgba|hsl|hsla|hwb|lab|lch|oklab|oklch|color)\(", re.I
)
COLOUR_PROPERTY = re.compile(r"color|^background|^border|^outline|shadow|^fill|^stroke", re.I)
NAMED = frozenset(
    "black white red green blue yellow orange purple pink gray grey silver gold navy teal maroon "
    "lime aqua fuchsia olive brown cyan magenta indigo violet beige ivory khaki coral salmon "
    "crimson tomato turquoise lavender tan plum orchid azure".split()
)
XMLNS = re.compile(r"\sxmlns(?::[\w-]+)?\s*=\s*(?:\"[^\"]*\"|'[^']*')", re.I)
SCRIPT_MARKS = (r"<\s*script\b", r"\son[a-z]+\s*=", r"javascript\s*:")
EXTERNAL_MARKS = (
    r"://",
    r"(?:src|href|action|poster|srcset|data)\s*=\s*[\"']?\s*//",
    r"url\(\s*[\"']?\s*//",
    r"@import",
    r"<\s*(?:link|iframe|object|embed|base)\b",
)
DEFAULT_PAIRS = [("--fg", "--bg"), ("--muted", "--bg")]


def luminance(colour: str) -> float:
    digits = colour.lstrip("#")
    if len(digits) == 3:
        digits = "".join(c * 2 for c in digits)
    channels = []
    for i in (0, 2, 4):
        value = int(digits[i : i + 2], 16) / 255
        channels.append(value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast(first: str, second: str) -> float:
    """The WCAG 2 contrast ratio of two hex colours."""
    a, b = sorted((luminance(first), luminance(second)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def split_tokens(css: str) -> tuple[dict[str, str], dict[str, str], str, tuple[int, int]]:
    """(light tokens, dark tokens, css without the token rules, (light, dark) :root rule counts)."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    dark_text = ""
    match = DARK_MEDIA.search(css)
    if match:
        depth, i = 1, match.end()
        while i < len(css) and depth:
            depth += {"{": 1, "}": -1}.get(css[i], 0)
            i += 1
        dark_text = css[match.end() : i - 1]
        css = css[: match.start()] + css[i:]
    light_rules = ROOT_RULE.findall(css)
    dark_rules = ROOT_RULE.findall(dark_text)

    def declared(rules: list[str]) -> dict[str, str]:
        found: dict[str, str] = {}
        for body in rules:
            for name, value in DECLARATION.findall(body):
                if name.startswith("--"):
                    found[name] = value.strip()
        return found

    rest = ROOT_RULE.sub("", css) + ROOT_RULE.sub("", dark_text)
    return declared(light_rules), declared(dark_rules), rest, (len(light_rules), len(dark_rules))


def token_problems(where: str, css: str, pairs: list[tuple[str, str]]) -> tuple[list[str], str]:
    """Problems of one token block (rule 7) and the css left once the token rules are taken out."""
    light, dark, rest, (light_rules, dark_rules) = split_tokens(css)
    out: list[str] = []
    if not light or not dark:
        out.append(f"rule 7: {where}: the tokens lack a light and dark set")
    if light_rules != 1 or dark_rules > 1:
        out.append(f"rule 7: {where}: the tokens are not one token block")
    for mode, tokens in (("light", light), ("dark", dark)):
        if not tokens:
            continue
        for first, second in pairs:
            if first not in tokens or second not in tokens:
                out.append(f"rule 7: {where}: a contrast pair names a token the {mode} set lacks")
            elif not (HEX.match(tokens[first]) and HEX.match(tokens[second])):
                out.append(f"rule 7: {where}: a token in a contrast pair is not a hex colour")
            elif contrast(tokens[first], tokens[second]) < MIN_CONTRAST:
                out.append(
                    f"rule 7: {where}: contrast under 4.5:1 for {first} on {second} ({mode})"
                )
    return out, rest


def colour_problems(where: str, css: str, inline: list[str]) -> list[str]:
    """Colours written in declarations: the bodies between braces and the `style` attributes.

    Selectors are never read, so an id such as `#feed` is not a colour.
    """
    for body in [*re.findall(r"\{([^{}]*)\}", css), *inline]:
        for prop, value in DECLARATION.findall(body):
            named = COLOUR_PROPERTY.search(prop) and NAMED & set(
                re.findall(r"[a-z]+", value.lower())
            )
            if COLOUR_LITERAL.search(value) or named:
                return [f"rule 7: {where}: a colour is written outside the token block"]
    return []


def mockup_problems(root: Path, folder: Path, pairs: list[tuple[str, str]]) -> list[str]:
    rel = folder.relative_to(root).as_posix()
    out: list[str] = []
    if not FOLDER.match(folder.name):
        out.append(f"rule 7: {rel}: the folder name is not <date>-<name>")
    for name in ("index.html", "README.md"):
        if not (folder / name).is_file():
            out.append(f"rule 7: {rel}: {name} is missing")
    page = folder / "index.html"
    if not page.is_file():
        return out
    html = page.read_text(encoding="utf-8")
    where = f"{rel}/index.html"
    html = XMLNS.sub("", html)  # a namespace name is an identifier, not a request
    if any(re.search(mark, html, re.I) for mark in SCRIPT_MARKS):
        out.append(f"rule 7: {where}: the page holds a script or an event handler")
    if any(re.search(mark, html, re.I) for mark in EXTERNAL_MARKS):
        out.append(f"rule 7: {where}: the page makes an external request or loads a resource")
    blocks = re.findall(r"<style\b[^>]*>(.*?)</style>", html, re.S | re.I)
    if len(blocks) != 1:
        out.append(f"rule 7: {where}: the tokens are not one token block in one style element")
        return out
    problems, rest = token_problems(where, blocks[0], pairs)
    out += problems
    inline = re.findall(r"\sstyle\s*=\s*[\"']([^\"']*)[\"']", html, re.I)
    out += colour_problems(where, rest, inline)
    return out


def theme_parts(text: str) -> tuple[dict[str, list[str]], list[str]]:
    sections: dict[str, list[str]] = {}
    current: list[str] | None = None
    for line in text.splitlines():
        if line.startswith("## "):
            current = sections.setdefault(line[3:].strip(), [])
        elif current is not None:
            current.append(line)
    return sections, [ln for ln in sections.get("Contrast", []) if ln.strip()]


def standard_problems(text: str) -> list[str]:
    """SPEC-0037 rule 2, and the contrast of rule 7 on the standard's roles after the overrides."""
    out = design_standard.standard_theme_problems(text)
    if any("hex colour" in p or "one theme block" in p for p in out):
        return out
    light, dark = design_standard.theme_colours(text)
    for mode, values in (("light", light), ("dark", dark)):
        for first, second, minimum in design_standard.CONTRAST_PAIRS:
            if contrast(values[first], values[second]) < minimum:
                ratio = f"{minimum:g}:1 in {mode}"
                out.append(f"rule 7: {THEME}: contrast below {ratio} for {first} on {second}")
    return out


def theme_problems(root: Path, text: str) -> tuple[list[str], list[tuple[str, str]], bool, bool]:
    """(problems, contrast pairs of the mockups, placeholder brand, approved) of the theme."""
    sections, pair_lines = theme_parts(text)
    out: list[str] = []
    standard = design_standard.theme_format(text) == "standard"
    pairs = [m.groups() for ln in pair_lines if (m := PAIR.match(ln.strip()))] or DEFAULT_PAIRS
    if standard:
        pairs = DEFAULT_PAIRS  # the old tokens of an existing mockup folder
    placeholder = False
    if "Brand" not in sections:
        out.append(f"rule 7: {THEME}: the theme has no Brand section")
    for line in sections.get("Brand", []):
        if not line.startswith("- "):
            continue
        match = BRAND.match(line)
        if not match:
            out.append(f"rule 7: {THEME}: a brand value has no source line")
        elif re.search(r"\[[^\]]*\]", match.group(2)):
            placeholder = True
    if standard:
        out += standard_problems(text)
    else:
        body = "\n".join(sections.get("Tokens", []))
        fences = re.findall(r"```css\n(.*?)```", body, re.S)
        if len(fences) != 1:
            out.append(f"rule 7: {THEME}: the theme does not hold one token block")
        else:
            out += token_problems(THEME, fences[0], pairs)[0]
    approved = False
    evidence = EVIDENCE.search("\n".join(sections.get("Evidence", [])))
    if evidence is None:
        folder = None
    elif evidence.group(1):
        folder = root / MOCKUPS / evidence.group(1)
    else:  # a kit version v<n> or an imported version i<n> (brief #1840, ADR-0770)
        version = evidence.group(2) or evidence.group(3)
        folder = root / design_signoff.folder_of(version)
    if "Evidence" not in sections:
        out.append(f"rule 7: {THEME}: the theme has no Evidence section")
    elif folder is None or not folder.is_dir():
        out.append(
            f"rule 7: {THEME}: the evidence line points to no mockup, prototype or imported folder"
        )
    elif evidence is not None and evidence.group(1):
        readme = folder / "README.md"
        approved = readme.is_file() and bool(APPROVAL.search(readme.read_text(encoding="utf-8")))
    elif evidence is not None:
        approved = design_signoff.signed_off(root, version)  # rule 12
    return out, pairs, placeholder, approved


def cmd_check(root: Path) -> int:
    theme = root / THEME
    folders = sorted(p for p in (root / MOCKUPS).glob("*") if p.is_dir())
    inventory = (root / INVENTORY).is_file()
    versions = design_prototype_check.versions(root)
    signoffs = (root / design_signoff.SIGNOFFS).is_file()
    imported = design_import.versions(root)
    held = front_door.design_holds(root)  # SPEC-0073 rule 6, before the no-record return
    liked = (root / design_inspiration.RECORD).is_file()  # brief #2181, ADR-0904
    liked = liked or (root / design_prototype_check.PROJECT_FIXTURES).is_file()  # brief #2281
    records = (theme.is_file(), folders, inventory, versions, signoffs, imported, held, liked)
    if not any(records):
        print("ok design (no design record)")
        return 0
    problems: list[str] = list(held)
    pairs = DEFAULT_PAIRS
    notes: list[str] = []
    if theme.is_file():
        found, pairs, placeholder, approved = theme_problems(
            root, theme.read_text(encoding="utf-8")
        )
        problems += found
        if not found and not approved:
            notes.append("design: the theme is not approved yet")
        if placeholder:
            notes.append("at risk design: placeholder brand")
    for folder in folders:
        problems += mockup_problems(root, folder, pairs)
    if inventory:
        problems += design_inventory.inventory_problems(root)
        for req in design_inventory.waiting_requirements(root):  # amendment 243
            print(f"design: rule 3: {req} waits for an inventory pull request")
        problems += design_usability.problems(root)  # SPEC-0038 rule 10, amendment 237
        if usability := design_usability.note(root):
            print(usability)
    for version in versions:
        problems += design_prototype_check.version_problems(root, version)
        problems += design_prototype_check.mobile_problems(root, version)  # brief #2183
        problems += design_prototype_check.frame_problems(root, version)  # brief #2279
        problems += design_prototype_check.icon_problems(root, version)  # brief #2280
        problems += design_prototype_check.look_problems(root, version)  # brief #2282
        problems += design_prototype_check.compose_problems(root, version)  # brief #2281
        problems += design_prototype_check.kit_problems(root, version)  # brief #2296
        if design_prototype_check.predates_phone(root, version):
            print(
                f"design: {version} predates the phone frame; write a new version for phone sizes"
            )
        if design_prototype_check.reflow_not_run(root, version):
            print(f"design: reflow not run ({version})")
        if design_prototype_check.predates(root, version):
            print(
                f"design: {version} predates the inventory; "
                f"{versions[-1]} is the version checked for coverage"
            )
    problems += design_prototype_check.fixture_problems(root)  # brief #2281: the data guard
    problems += design_prototype_check.brand_problems(root)  # brief #2296: the brand kit
    problems += design_import.imported_problems(root)  # rule 15: rules 5 to 7 do not apply
    problems += design_inventory.all_out_problems(root)  # rule 15: amendment 219
    problems += design_signoff.frozen_problems(root)  # rule 9: a signed-off version is frozen
    problems += design_inspiration.problems(root)  # brief #2181: the record, by its field
    problems += design_inspiration.copy_problems(root)  # brief #2181: nothing copied
    for line in design_inspiration.notes(root):  # information, beside any failure
        print(line)
    for line in notes if not problems else []:
        print(line)
    for problem in problems:
        print(f"FAIL {NAME}: {problem}")
    if not problems:
        print("ok design")
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = list(sys.argv[1:] if argv is None else argv)
    root = Path(args[1]) if args[:1] == ["--root"] and len(args) == 2 else None
    if root is None and args:
        print("usage: check_design.py [--root DIR]", file=sys.stderr)
        return 2
    return run(NAME, lambda: cmd_check(root or repo_root()))


if __name__ == "__main__":
    sys.exit(main())
