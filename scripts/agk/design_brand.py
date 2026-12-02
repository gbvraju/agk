# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""A new theme filled from the discovery brand answer (SPEC-0037 rules 2, 7 and 12; brief #1840).

Kit-only (never installed); `design_prototype.theme_for` and `design.py theme` call
`theme_text(root, evidence)`. It reads the given `brand` answers of `docs/discovery/*.md` (the words
between `<!-- agk:answer sha256=... -->` and `<!-- agk:answer-end -->`) and fills `name`, `primary`
and `font` of `kit/templates/design-theme.md` only where it reads them without guessing: labelled
parts (`name: ...`, `primary: #rrggbb` or `#rgb`, `font: ...`, split at `;` or a line break), or,
with no label, the one hex colour of the answer and its first part as the name. A value it cannot
read keeps its bracketed placeholder; the logo line is always the template's; documents with
different brand answers fill nothing and print a note. A brand colour that fails a contrast pair of
the standard's roles in a mode is written as the first one-per-cent shade toward black (light) or
white (dark) that passes, with a proposal comment and an `ask the person:` line naming no value
(ADR-0770). The theme is read by the data guard before it is returned. Nothing of
`docs/design/imported/` is read (rule 13). Files only: no network, no model, nothing written.

For `[delivery] work_type` `mobile` and `web-app` (brief #2280, ADR-0945, amendment 287): with no
brand colour the theme block takes the recommended palette of `PALETTES` (each passes every accent
pair in light and dark), the primary line stays a placeholder (at risk) and `palette_ask()` offers
`offered()` to the person; `palette=<name>` writes that palette with the primary line's source
`the person's choice, <date>`, and an unknown name is refused naming the setting `--palette`. The
layout block gains `- style: <preset>` and its density from `docs/design/inspirations.md`
(`style_of`). Any other work type gets today's theme.
"""

from __future__ import annotations

import re
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import design_inspiration
import design_standard
import guard
import playbook_format
from check_design import contrast
from common import CheckError

KIT = Path(__file__).resolve().parents[2]
TEMPLATE = KIT / "kit" / "templates" / "design-theme.md"
THEME = design_standard.THEME
DISCOVERY = "docs/discovery"
GIVEN = re.compile(r"^- brand: \(given: (.+)\)$")
START = re.compile(r"^<!-- agk:answer sha256=[0-9a-f]{64} -->$")
END = "<!-- agk:answer-end -->"
HEX = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![0-9A-Za-z])")
FONT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 -]{0,59}$")
LABELS = ("name", "primary", "font")
PROPOSAL = (
    "/* a shade of the brand primary for 4.5:1 (proposed; the person's sign-off confirms it) */"
)
DIFFERING = (
    "note: discovery documents give different brand answers; the brand record keeps its "
    "placeholders"
)
ASK = (
    "ask the person: The brand colour is {word} to read as text on the page; the theme uses a "
    "shade of it that reads at 4.5:1. Keep that shade? Yes or not yet; I recommend yes."
)
NO_SHADE = (
    "ask the person: The brand colour reads below 4.5:1 on the page in {modes} and no shade of it "
    "passes (rule 7); which colour should the theme use?"
)


# The accessible accent palettes (brief #2280 answer 3): (name, words, light shade, dark shade).
PALETTES = (
    ("blue", "Blue like the ride apps", "#1a56db", "#8ab4ff"),
    ("green", "green", "#1e7b34", "#6dd58c"),
    ("deep-orange", "deep orange", "#b4410b", "#ffab70"),
    ("purple", "purple", "#6b3fc4", "#c4a7ff"),
    ("teal", "teal", "#0b6e6e", "#5fd4d0"),
)
OFFERED = 3
STYLED = ("mobile", "web-app")  # the work types with the palettes, presets and icons
CALM_WORDS = re.compile(r"(?i)\b(calm|quiet|spacious|space|airy|minimal)\b")
RIDE_WORDS = re.compile(r"(?i)\bride\b")
RIDE_PATTERNS = set(design_standard.MOBILE_PATTERNS) | {
    "map with bottom sheet",
    "live status",
    "booking steps",
    "chat",
    "feed",
    "checkout and payment",
}
PALETTE_REFUSAL = "rule 2: the setting --palette is not one of the kit's palettes"


def offered() -> tuple[tuple[str, str, str, str], ...]:
    """The palettes offered when no brand colour was given; the first is recommended."""
    return PALETTES[:OFFERED]


def palette_ask() -> str:
    words = [w for _, w, _, _ in offered()]
    choices = f"{words[0]} (recommended), " + ", ".join(words[1:-1])
    choices = (choices + " or " if len(words) > 2 else choices.rstrip(", ") + " or ") + words[-1]
    return (
        "ask the person: No brand colour was given. Which colours should the app use: "
        f"{choices}? Until you choose, the prototype uses the recommended one."
    )


def style_of(root: Path) -> str | None:
    """The preset the first inspiration maps to (brief #2280 answer 4); None with no record."""
    path = root / design_inspiration.RECORD
    if not path.is_file() or design_inspiration.problems(root):
        return None
    text = path.read_text(encoding="utf-8")
    liked = " ".join(re.findall(r"(?m)^- Liked:(.*)$", text))
    if CALM_WORDS.search(liked):
        return "calm"
    patterns = [p for p, _ in design_inspiration.proposed(root)]
    if RIDE_WORDS.search(liked) or (patterns and patterns[0] in RIDE_PATTERNS):
        return "ride"
    return "office"


def answers(root: Path) -> list[tuple[str, str, str]]:
    """(document, where it was given, words) of each given brand answer, in file order."""
    found = []
    for path in sorted((root / DISCOVERY).glob("*.md")):
        try:
            lines = path.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
        except (OSError, UnicodeDecodeError):
            continue
        for i, line in enumerate(lines[:-1]):
            given = GIVEN.match(line)
            if given and START.match(lines[i + 1]) and END in lines[i + 2 :]:
                end = lines.index(END, i + 2)
                rel = f"{DISCOVERY}/{path.name}"
                found.append((rel, given.group(1), "\n".join(lines[i + 2 : end]).strip()))
                break
    return found


def name_ok(value: str) -> bool:
    return 0 < len(value) <= 60 and not re.search(r"[—\[\]]", value)


def expand(colour: str) -> str:
    digits = colour[1:]
    return "#" + ("".join(c * 2 for c in digits) if len(digits) == 3 else digits)


def parse(words: str) -> dict[str, str]:
    """The brand values an answer gives without guessing (brief #1840 answers 1 and 8)."""
    parts = [p.strip() for p in re.split(r"[;\n]", words) if p.strip()]
    labelled: dict[str, str] = {}
    for part in parts:
        label, colon, value = part.partition(":")
        if colon and label.strip().lower() in LABELS:
            labelled.setdefault(label.strip().lower(), value.strip())
    out: dict[str, str] = {}
    if labelled:
        if name_ok(labelled.get("name", "")):
            out["name"] = labelled["name"]
        if HEX.fullmatch(labelled.get("primary", "")):
            out["primary"] = expand(labelled["primary"])
        if FONT.match(labelled.get("font", "")):
            out["font"] = labelled["font"]
        return out
    colours = HEX.findall(words)
    if len(colours) == 1:
        out["primary"] = expand(colours[0])
    first = parts[0] if parts else ""
    if not HEX.search(first) and ":" not in first and name_ok(first):
        out["name"] = first
    return out


def brand(root: Path) -> tuple[dict[str, tuple[str, str]], list[str]]:
    """({value name: (value, source)}, notes) from the given brand answers of discovery."""
    given = answers(root)
    if not given:
        return {}, []
    if len({words for _, _, words in given}) > 1:
        return {}, [DIFFERING]
    rel, where, words = given[0]
    source = f"{rel} (brand, given: {where})"
    return {k: (v, source) for k, v in parse(words).items()}, []


def on_accent(colour: str, mode: str) -> str:
    roles = design_standard.LIGHT if mode == "light" else design_standard.DARK
    candidates = ("#ffffff", roles["text"], roles["on-accent"])
    return max(candidates, key=lambda c: contrast(colour, c))


def passes(colour: str, mode: str) -> bool:
    """Every `CONTRAST_PAIRS` row the accent meets, on the standard's roles of MODE."""
    roles = {**(design_standard.LIGHT if mode == "light" else design_standard.DARK)}
    roles.update({"accent": colour, "on-accent": on_accent(colour, mode)})
    return all(
        contrast(roles[a], roles[b]) >= minimum
        for a, b, minimum in design_standard.CONTRAST_PAIRS
        if "accent" in (a, b)
    )


def mix(colour: str, mode: str, percent: int) -> str:
    """COLOUR mixed PERCENT per cent toward black (light) or white (dark)."""
    target = 0 if mode == "light" else 255
    channels = [int(colour[i : i + 2], 16) for i in (1, 3, 5)]
    mixed = [int(c + (target - c) * percent / 100 + 0.5) for c in channels]
    return "#" + "".join(f"{c:02x}" for c in mixed)


def shade(colour: str, mode: str) -> str | None:
    """COLOUR when it passes in MODE, else the first shade that does, else None."""
    for percent in range(0, 101):
        candidate = colour if percent == 0 else mix(colour, mode, percent)
        if passes(candidate, mode):
            return candidate
    return None


def theme_block(
    template: str,
    primary: str | None,
    font: str | None,
    palette: tuple[str, str, str, str] | None = None,
    heading: str | None = None,
) -> tuple[str, list[str]]:
    """The template's theme block with the brand's accent and font, and the lines to print; with
    PALETTE and no PRIMARY, the palette's light and dark accents."""
    found = design_standard._theme_block(template)
    light, dark = (dict(found[0]), dict(found[1])) if found else ({}, {})
    proposed, failed = [], []
    if palette and not primary:
        for mode, values, colour in (("light", light, palette[2]), ("dark", dark, palette[3])):
            values["--color-accent"] = colour
            values["--color-on-accent"] = on_accent(colour, mode)
    if primary:
        for mode, values in (("light", light), ("dark", dark)):
            chosen = shade(primary, mode)
            if chosen is None:
                failed.append(mode)
                chosen = primary
            elif chosen != primary:
                proposed.append(mode)
            values["--color-accent"] = chosen
            values["--color-on-accent"] = on_accent(chosen, mode)
    if font:

        def stack(family: str) -> str:
            name = f'"{family}"' if " " in family else family
            return f"{name}, system-ui, sans-serif"

        light.update({"--font-body": stack(font), "--font-heading": stack(heading or font)})

    def rule(values: dict[str, str], mode: str, indent: str) -> list[str]:
        note = [f"{indent}{PROPOSAL}"] if mode in proposed else []
        return note + [f"{indent}{k}: {v};" for k, v in values.items()]

    lines = [":root {", *rule(light, "light", "  "), "}", "@media (prefers-color-scheme: dark) {"]
    lines += ["  :root {", *rule(dark, "dark", "    "), "  }", "}"]
    notes = []
    if proposed:
        words = {"light": "too light", "dark": "too dark"}
        both = "too light in light mode and too dark in dark mode"
        word = words[proposed[0]] if len(proposed) == 1 else both
        notes.append(ASK.format(word=word))
    if failed:
        notes.append(NO_SHADE.format(modes=" and ".join(failed)))
    return "\n".join(lines) + "\n", notes


def theme_text(
    root: Path, evidence: str, palette: str | None = None, date: str | None = None
) -> tuple[str, list[str]]:
    """(the new theme for EVIDENCE, the lines to print); refuses a theme the data guard flags and
    an unknown PALETTE, naming the setting."""
    chosen = None
    if palette is not None:
        chosen = next((p for p in PALETTES if p[0] == palette), None)
        if chosen is None:
            raise CheckError(PALETTE_REFUSAL)
    text = TEMPLATE.read_text(encoding="utf-8").replace("{{evidence}}", evidence)
    values, notes = brand(root)
    # every declared work type (brief #2296 answer 1; was STYLED, brief #2280)
    styled = playbook_format.declaration(root)[0] is not None
    use = None
    if styled and "primary" not in values:  # brief #2280 answer 3: a palette, chosen or not
        use = chosen or offered()[0]
        if chosen:
            day = date or datetime.now(UTC).strftime("%Y-%m-%d")
            source = f"the person's choice, {day} (palette {chosen[0]})"
            values["primary"] = (chosen[2], source)
        else:
            notes = notes + [palette_ask()]
    if values:
        for key, (value, source) in values.items():
            line = f"- {key}: {value} — source: {source}"
            text = re.sub(rf"(?m)^- {key}: .*$", line.replace("\\", "\\\\"), text)
    primary, font = (values[k][0] if k in values else "" for k in ("primary", "font"))
    if chosen and values.get("primary", ("", ""))[0] == chosen[2]:
        primary = ""  # the palette's own shades, light and dark
    style = style_of(root) if styled else None
    if style:  # brief #2280 answer 4: the preset and its density in the layout block
        density = design_standard.PRESETS[style]
        text = re.sub(r"(?m)^- density: .*$", f"- density: {density}", text, count=1)
        text = re.sub(r"(?m)^(- alignment: .*)$", rf"\1\n- style: {style}", text, count=1)
    if primary or font or use:
        block, more = theme_block(text, primary, font, use)
        fence = r"(?s)(## Theme\n\n```css\n).*?(```)"
        text = re.sub(fence, lambda m: m.group(1) + block + m.group(2), text)
        notes += more
    text, more = fill(root, text)  # brief #2296: the brand kit's choice, or its pairing at risk
    notes += more
    if guard.scan_text(text):
        raise CheckError(
            f"rule 14: {THEME}: the theme holds text the data guard flags; nothing is written"
        )
    return text, notes


# --- the brand kit (brief #2296, ADR-0951, SPEC-0037 rule 2 by amendment 290) --------------------

BRAND = "docs/design/brand.md"
BRAND_DIR = "docs/design/brand"
FONT_DIR = KIT / "kit" / "templates" / "design-fonts"
# The kit's catalogue of open-licence fonts (OFL-1.1), shipped as files, never fetched (answer 3):
# id: (family, words, file, scripts).
FONTS = {
    "inter": ("Inter", "a clear modern sans", "inter.woff2", ("latin",)),
    "source-sans-3": ("Source Sans 3", "a humanist sans", "source-sans-3.woff2", ("latin",)),
    "source-serif-4": ("Source Serif 4", "a calm serif", "source-serif-4.woff2", ("latin",)),
    "noto-sans-telugu": ("Noto Sans Telugu", "a sans with Telugu letters", "noto-sans-telugu.woff2",
                         ("te",)),
}  # fmt: skip
TELUGU = "noto-sans-telugu"
PAIRINGS = (
    ("blue", "inter", "inter"),
    ("green", "source-serif-4", "source-sans-3"),
    ("deep-orange", "source-sans-3", "source-sans-3"),
)  # (palette, heading, body) fmt: skip
VOICES = ("friendly", "professional", "simple and local")
LOOKS = {"calm": "calm", "bold": "office", "playful": "ride"}  # the look and its preset
LOGO_KINDS = ("wordmark", "monogram", "icon")
BREAKPOINTS = (1280, 834, 390)  # the browser frame's widths: desktop, tablet and phone (answer 1)
BRAND_STEP_REFUSAL = "the [design] table is refused (setting: design.brand_step)"
STEP_OFF = "brand step: off (setting: design.brand_step); the theme keeps today's brand record"
KEPT = "rule 2: docs/design/brand.md holds the person's choice; it is never overwritten"
AT_RISK = "[the person's choice] (recommended until chosen)"
CHOSEN = re.compile(r"(?m)^- (logo|pairing|voice|look): (.+?) — source: (the person's choice, .+)$")
FILLABLE = re.compile(r"\[|— source: the kit's default")


def brand_step(root: Path) -> bool:
    """`[design] brand_step` (answer 6): true unless false; any other value is refused."""
    from common import config_source

    try:
        table = config_source(root).get("design", {})
    except (OSError, ValueError):
        raise CheckError(BRAND_STEP_REFUSAL) from None
    value = table.get("brand_step", True) if isinstance(table, dict) else None
    if not isinstance(value, bool):
        raise CheckError(BRAND_STEP_REFUSAL)
    return value


def spoken(root: Path) -> tuple[str, ...]:
    """The `languages` of the project's fixture file (brief #2281), or ()."""
    import json

    path = root / "docs/design/fixtures.json"
    try:
        listed = json.loads(path.read_text(encoding="utf-8")).get("languages", [])
    except (OSError, ValueError, AttributeError):
        return ()
    return tuple(str(code) for code in listed if isinstance(code, str))


def pairings(root: Path) -> list[tuple[tuple[str, str, str, str], str, str]]:
    """[(palette, heading font id, body font id)], the first recommended; a Telugu project is
    offered only the family with Telugu coverage for its words (answer 7)."""
    telugu = "te" in spoken(root)
    by_name = {p[0]: p for p in PALETTES}
    return [(by_name[p], h, TELUGU if telugu else b) for p, h, b in PAIRINGS]


def logo_concepts(name: str) -> dict[str, str]:
    """Three original concepts made only from NAME and the kit's shapes: SVG, no image, font file
    or script (answer 2)."""
    import html

    words = html.escape(name)
    initials = html.escape("".join(w[0] for w in name.split()[:2]).upper())
    accent, ink = PALETTES[0][2], design_standard.LIGHT["text"]
    head = '<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="' + words + '" '
    font = 'font-family="system-ui, sans-serif" font-weight="700"'
    return {
        "wordmark": f'{head}viewBox="0 0 360 64"><rect x="0" y="16" width="32" height="32" '
        f'rx="8" fill="{accent}"/><text x="44" y="43" {font} font-size="26" fill="{ink}">'
        f"{words}</text></svg>\n",
        "monogram": f'{head}viewBox="0 0 64 64"><circle cx="32" cy="32" r="30" fill="{accent}"/>'
        f'<text x="32" y="41" text-anchor="middle" {font} font-size="24" fill="#ffffff">'
        f"{initials}</text></svg>\n",
        "icon": f'{head}viewBox="0 0 200 120"><rect x="76" y="8" width="48" height="48" rx="14" '
        f'fill="{accent}"/><path d="M88 44 L100 20 L112 44 Z" fill="#ffffff"/><text x="100" '
        f'y="96" text-anchor="middle" {font} font-size="20" fill="{ink}">{words}</text></svg>\n',
    }


def pairing_card(palette: tuple[str, str, str, str], heading: str, body: str) -> str:
    """A swatch card of a pairing in light and dark."""
    light, dark = design_standard.LIGHT, design_standard.DARK
    label = f"{FONTS[heading][0]} and {FONTS[body][0]}"
    halves = []
    for x, roles, accent in ((0, light, palette[2]), (160, dark, palette[3])):
        halves.append(
            f'<rect x="{x}" width="160" height="96" fill="{roles["background"]}"/>'
            f'<rect x="{x + 16}" y="16" width="48" height="32" rx="6" fill="{accent}"/>'
            f'<text x="{x + 16}" y="76" font-family="system-ui, sans-serif" font-size="12" '
            f'fill="{roles["text"]}">{label}</text>'
        )
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 96">{"".join(halves)}</svg>\n'


def write_kit(root: Path, logo_file: Path | None = None) -> list[str]:
    """`design.py brand`: the brand kit's proposals in BRAND and BRAND_DIR (answer 2)."""
    if not brand_step(root):
        return [STEP_OFF]
    record = root / BRAND
    if record.is_file() and choice(root):
        raise CheckError(KEPT)
    folder = root / BRAND_DIR
    folder.mkdir(parents=True, exist_ok=True)
    logos: list[str] = []
    notes: list[str] = []
    if logo_file is not None:  # the person's own logo, copied unchanged (answer 7)
        if logo_file.suffix.lower() not in (".svg", ".png") or not logo_file.is_file():
            raise CheckError("rule 2: the setting --logo-file is not an SVG or PNG file")
        target = folder / f"logo{logo_file.suffix.lower()}"
        target.write_bytes(logo_file.read_bytes())
        logos.append(f"- own: {BRAND_DIR}/{target.name}")
    else:
        name = brand(root)[0].get("name", ("", ""))[0]
        if not name:
            notes.append("ask the person: What is the product's name? The logos are made from it.")
        for kind, svg in logo_concepts(name).items() if name else []:
            (folder / f"logo-{kind}.svg").write_text(svg, encoding="utf-8")
            logos.append(f"- {kind}: {BRAND_DIR}/logo-{kind}.svg")
    rows = []
    for number, (palette, heading, body) in enumerate(pairings(root), 1):
        (folder / f"pairing-{number}.svg").write_text(
            pairing_card(palette, heading, body), encoding="utf-8"
        )
        mark = " (recommended)" if number == 1 else ""
        rows.append(
            f"{number}. {palette[1]} with {FONTS[heading][0]} headings and {FONTS[body][0]} text"
            f"{mark}: light {palette[2]}, dark {palette[3]}; {BRAND_DIR}/pairing-{number}.svg"
        )
    looks = ", ".join(f"{k} ({v})" for k, v in LOOKS.items())
    record.write_text(
        "\n".join(
            [
                "# Brand kit",
                "",
                "The person's choice of a logo, a theme pairing and a tone before the first",
                "prototype (SPEC-0037 rule 2 by amendment 290). Each logo concept is original,",
                "made only from the product's name and the kit's shapes; the kit runs no",
                "trademark search, and the person's choice is the approval.",
                "",
                "## Logo",
                "",
                *logos,
                "",
                "## Theme pairings",
                "",
                *rows,
                "",
                "## Tone",
                "",
                f"- voice: {', '.join(VOICES)}",
                f"- look: {looks}",
                "",
                "## Chosen",
                "",
                "None yet: the recommended pairing is used and reported as at risk until chosen.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    ask = (
        "ask the person: Which logo, which colours and typeface, and which tone (voice: "
        f"{', '.join(VOICES)}; look: {', '.join(LOOKS)})? I recommend pairing 1."
    )
    return [f"wrote {BRAND}", *notes, ask]


def choice(root: Path) -> dict[str, tuple[str, str]]:
    """{logo|pairing|voice|look: (value, source)} of the record's Chosen section, all four or {}."""
    try:
        text = (root / BRAND).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {}
    found = {k: (v, s) for k, v, s in CHOSEN.findall(text.split("## Chosen", 1)[-1])}
    return found if len(found) == 4 else {}


def choose(root: Path, opts: dict[str, str], date: str | None = None) -> list[str]:
    """`design.py brand --choose`: the person's choices with their source lines (answer 2)."""
    if not brand_step(root):
        return [STEP_OFF]
    record = root / BRAND
    if not record.is_file():
        raise CheckError(f"rule 2: {BRAND} does not exist; run design.py brand first")
    text = record.read_text(encoding="utf-8")
    logo = opts.get("logo", "")
    own = sorted((root / BRAND_DIR).glob("logo.*"))
    path = f"{BRAND_DIR}/{own[0].name}" if logo == "own" and own else f"{BRAND_DIR}/logo-{logo}.svg"
    if (logo == "own" and not own) or (logo != "own" and not (root / path).is_file()):
        raise CheckError("rule 2: the setting --logo is not a logo of the brand kit")
    pairing = opts.get("pairing", "")
    if not (pairing.isdigit() and 1 <= int(pairing) <= len(PAIRINGS)):
        raise CheckError("rule 2: the setting --pairing is not a pairing of the brand kit")
    for flag, allowed in (("voice", VOICES), ("look", tuple(LOOKS))):
        if opts.get(flag) not in allowed:
            raise CheckError(f"rule 2: the setting --{flag} is not one of the kit's tones")
    said = opts.get("said", "").strip()
    if not said or "\n" in said or '"' in said or guard.scan_text(said):
        raise CheckError("rule 2: the setting --said is not one line of the person's words")
    day = date or datetime.now(UTC).strftime("%Y-%m-%d")
    source = f'the person\'s choice, {day} ("{said}")'
    values = {"logo": path, "pairing": pairing, "voice": opts["voice"], "look": opts["look"]}
    lines = [f"- {k}: {v} — source: {source}" for k, v in values.items()]
    record.write_text(text.split("## Chosen", 1)[0] + "## Chosen\n\n" + "\n".join(lines) + "\n",
                      encoding="utf-8")  # fmt: skip
    out = [f"wrote {BRAND}"]
    theme = root / THEME
    if theme.is_file() and design_standard.theme_format(theme.read_text(encoding="utf-8")) != "old":
        filled, _ = fill(root, theme.read_text(encoding="utf-8"))
        if filled != theme.read_text(encoding="utf-8"):
            theme.write_text(filled, encoding="utf-8")
            out.append(f"filled the brand record of {THEME}")
    return out


def fill(root: Path, text: str) -> tuple[str, list[str]]:
    """TEXT with the brand kit's choice, or its recommended pairing at risk, in the brand lines
    that are still placeholders or the kit's default, their theme block and the preset."""
    if not brand_step(root) or not (root / BRAND).is_file():
        return text, []
    chosen = choice(root)
    number = int(chosen["pairing"][0]) if chosen else 1
    palette, heading, body = pairings(root)[number - 1]
    source = chosen["pairing"][1] if chosen else AT_RISK

    def line(key: str) -> str:
        found = re.search(rf"(?m)^- {key}: .*$", text)
        return found.group(0) if found else ""

    sets: dict[str, str] = {"font": FONTS[body][0]}
    if chosen:
        sets.update(logo=chosen["logo"][0], voice=chosen["voice"][0], primary=palette[2])
    colour = not line("primary") or bool(FILLABLE.search(line("primary")))
    done = []
    for key, value in sets.items():
        old = line(key)
        if old and not FILLABLE.search(old):
            continue  # the person's own value stays
        new = f"- {key}: {value} — source: {source}"
        new += f" (palette {palette[0]})" if key == "primary" else ""
        if old:
            text = text.replace(old, new, 1)
        else:  # the voice line (amendment 291), after the logo line
            logo = re.search(r"(?m)^- logo: .*$", text)
            if logo:
                text = text[: logo.end()] + "\n" + new + text[logo.end() :]
        done.append(key)
    font = FONTS[body][0] if "font" in done else None
    block, _ = theme_block(text, None, font, palette if colour else None, heading=FONTS[heading][0])
    fence = r"(?s)(## Theme\n\n```css\n).*?(```)"
    text = re.sub(fence, lambda m: m.group(1) + block + m.group(2), text, count=1)
    if chosen:
        style = LOOKS[chosen["look"][0]]
        text = re.sub(r"(?m)^- density: .*$", f"- density: {design_standard.PRESETS[style]}", text)
        if re.search(r"(?m)^- style: ", text):
            text = re.sub(r"(?m)^- style: .*$", f"- style: {style}", text)
        else:
            text = re.sub(r"(?m)^(- alignment: .*)$", rf"\1\n- style: {style}", text, count=1)
    notes = [] if chosen else ["ask the person: the brand kit has no choice yet (design.py brand)"]
    return text, notes


def font_faces(theme_css: str) -> list[str]:
    """The catalogue files the font stacks of THEME_CSS name, in catalogue order."""
    named = set(re.findall(r'--font-(?:body|heading):\s*"?([^",;]+)"?\s*,', theme_css))
    return [f[2] for f in FONTS.values() if f[0] in named]


def face_rules(files: list[str]) -> str:
    by_file = {f[2]: f[0] for f in FONTS.values()}
    return "".join(
        f'@font-face {{ font-family: "{by_file[n]}"; src: url("{n}") format("woff2"); '
        "font-display: swap; }\n"
        for n in files
    )
