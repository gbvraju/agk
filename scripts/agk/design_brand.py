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
        name = f'"{font}"' if " " in font else font
        stack = f"{name}, system-ui, sans-serif"
        light.update({"--font-body": stack, "--font-heading": stack})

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
    styled = playbook_format.declaration(root)[0] in STYLED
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
    if guard.scan_text(text):
        raise CheckError(
            f"rule 14: {THEME}: the theme holds text the data guard flags; nothing is written"
        )
    return text, notes
