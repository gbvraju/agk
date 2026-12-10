"""Tests of the prototype's real theme (REQ-044; SPEC-0037 rules 1 and 2, amendment 287; #2280).

The kit ships one open-licence outline icon set (`kit/templates/design-icons.svg`, its licence
beside it), copied unchanged as `icons.svg` into a version folder of a `mobile` or `web-app` project
and used by `<use href="#icon-name">` of a symbol copied inline into the page (amendment 307); the
tab bar and the primary actions of the patterns carry an icon. With no brand colour the kit offers two or three accessible palettes, uses the
recommended one at risk until the person chooses, and writes the person's choice with its source
line. The inspiration record maps to one of three style presets (`ride`, `office`, `calm`) of the
theme's layout block, which set only the standard's shape tokens. `check_design.py` fails a changed
icon file by hash and a phone tab or primary action without an icon. Other work types keep today's
theme and pages. Invented data only, in `tmp_path`; files only, no network.
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import design_brand  # noqa: E402
import design_prototype_check  # noqa: E402
import design_standard  # noqa: E402
from common import CheckError  # noqa: E402
from test_design_mobile import V1, check, fails, project, prototype, put  # noqa: E402

ICONS = KIT_ROOT / "kit" / "templates" / "design-icons.svg"
ICONS_LICENCE = KIT_ROOT / "kit" / "templates" / "design-icons-LICENSE.txt"
STANDARD_CSS = KIT_ROOT / "kit" / "templates" / "design-standard.css"
NEEDED = (
    "home", "list", "plus", "money", "truck", "water", "person", "settings", "back", "close",
    "check", "alert", "offline", "sync", "calendar", "receipt", "chart", "phone", "message",
    "search",
)  # fmt: skip
USE = re.compile(r'<use href="#icon-([a-z][a-z0-9-]*)"></use>')
HEX = re.compile(r"#[0-9a-fA-F]{3,6}\b")
RIDE = """# Inspirations

## A ride app

- Source: A ride app — https://ride.example.com
- Liked: simple tabs at the bottom and big, clear buttons, like the ride apps
- Patterns: bottom-tab-bar, live-status
- Not taken: logos, artwork, text, brand names, markup
"""


def symbols() -> set[str]:
    return set(re.findall(r'<symbol id="([a-z][a-z0-9-]*)"', ICONS.read_text(encoding="utf-8")))


def theme_block(text: str) -> str:
    return re.search(r"## Theme\n\n```css\n(.*?)```", text, re.S).group(1)


def layout(text: str) -> dict[str, str]:
    part = text.split("## Layout", 1)[1].split("\n## ", 1)[0]
    return dict(re.findall(r"(?m)^- ([a-z]+): (\S+)$", part))


# --- answer 1: the icon set ----------------------------------------------------------------------


def test_req044_the_kit_ships_one_open_licence_icon_set_with_its_licence():
    """REQ-044: brief #2280 answer 1 (red on main: no icon file)."""
    found = symbols()
    assert len(found) >= 60
    assert set(NEEDED) <= found
    assert not any(re.fullmatch(r"[0-9a-f]{3,8}", n) for n in found)  # `#add` reads as a colour
    text = ICONS.read_text(encoding="utf-8")
    assert "<script" not in text and "<style" not in text and "href=" not in text.split("-->")[-1]
    assert 'stroke="currentColor"' in text  # icons take the text colour, so contrast follows
    licence = ICONS_LICENCE.read_text(encoding="utf-8")
    assert "ISC License" in licence and "Permission to use, copy, modify" in licence
    digest = hashlib.sha256(ICONS.read_bytes()).hexdigest()
    assert digest in design_prototype_check.ICON_HASHES


# --- answer 3: the palettes ----------------------------------------------------------------------


def test_req044_every_palette_passes_4_5_to_1_in_light_and_dark():
    """REQ-044: brief #2280 answers 3 and 6 (dark mode: every palette has passing dark shades)."""
    assert len(design_brand.PALETTES) >= 3
    for name, _words, light, dark in design_brand.PALETTES:
        assert design_brand.passes(light, "light"), name
        assert design_brand.passes(dark, "dark"), name


def test_req044_no_brand_colour_offers_two_or_three_palettes_the_first_recommended():
    """REQ-044: brief #2280 answer 3."""
    offered = design_brand.offered()
    assert 2 <= len(offered) <= 3
    ask = design_brand.palette_ask()
    assert ask.startswith("ask the person: ")
    assert f"{offered[0][1]} (recommended)" in ask
    assert all(words in ask for _, words, _, _ in offered)
    assert not HEX.search(ask)  # a plain choice, never a value


def test_req044_a_mobile_theme_with_no_brand_colour_uses_the_recommended_palette_at_risk(tmp_path):
    """REQ-044: brief #2280 answers 3 and 6 (no reply: the recommended palette, at risk)."""
    root = project(tmp_path)
    text, notes = design_brand.theme_text(root, f"{V1}/")
    name, _, light, dark = design_brand.offered()[0]
    block = theme_block(text)
    assert f"--color-accent: {light};" in block and f"--color-accent: {dark};" in block
    assert "- primary: [primary colour as a hex value]" in text  # still a placeholder: at risk
    assert design_brand.palette_ask() in notes
    assert design_standard.standard_theme_problems(text) == []


def test_req044_the_persons_choice_is_written_with_its_source_line(tmp_path):
    """REQ-044: brief #2280 answer 3 (the choice, with `source: the person's choice, <date>`)."""
    root = project(tmp_path)
    text, notes = design_brand.theme_text(root, f"{V1}/", palette="green", date="2026-12-01")
    _, _, light, dark = next(p for p in design_brand.PALETTES if p[0] == "green")
    assert (
        f"- primary: {light} — source: the person's choice, 2026-12-01 (palette green)" in text
    )
    block = theme_block(text)
    assert f"--color-accent: {light};" in block and f"--color-accent: {dark};" in block
    assert design_brand.palette_ask() not in notes
    assert design_standard.standard_theme_problems(text) == []


def test_req044_an_unknown_palette_is_refused_naming_the_setting(tmp_path):
    """REQ-044: brief #2280 answer 5 (a refusal names the setting, never the value)."""
    root = project(tmp_path)
    with pytest.raises(CheckError) as caught:
        design_brand.theme_text(root, f"{V1}/", palette="neon-plum")
    assert "--palette" in str(caught.value) and "neon-plum" not in str(caught.value)


def test_req044_every_work_type_with_screens_gets_the_theme(tmp_path):
    """REQ-044: brief #2280 answer 5, changed by brief #2296 answer 1 (ADR-0951): every product
    with screens gets the palette and the preset, whatever its work type."""
    root = project(tmp_path, work_type="data-pipeline", patterns=("detail",))
    put(root, "docs/design/inspirations.md", RIDE)
    text, notes = design_brand.theme_text(root, f"{V1}/")
    assert f"--color-accent: {design_brand.offered()[0][2]};" in theme_block(text)
    assert layout(text)["style"] == "ride"
    assert design_brand.palette_ask() in notes


# --- answer 4: the presets -----------------------------------------------------------------------


def test_req044_each_preset_sets_only_the_standards_shape_tokens():
    """REQ-044: brief #2280 answer 4 (rule 2's limits hold)."""
    assert tuple(design_standard.PRESETS) == ("ride", "office", "calm")
    css = STANDARD_CSS.read_text(encoding="utf-8")
    for name in design_standard.PRESETS:
        bodies = re.findall(rf'\[data-style="{name}"\][^{{]*\{{([^}}]*)\}}', css)
        assert bodies, name
        for body in bodies:
            declared = re.findall(r"(--?[\w-]+)\s*:", body)
            assert declared and set(declared) <= set(design_standard.PRESET_TOKENS), name
    assert design_standard.PRESETS["ride"] in design_standard.DENSITY


@pytest.mark.parametrize(
    ("liked", "patterns", "style"),
    [
        ("simple tabs at the bottom, like the ride apps", "bottom-tab-bar, live-status", "ride"),
        ("dense tables for the back office", "table, dashboard", "office"),
        ("a calm, spacious page", "detail", "calm"),
    ],
)
def test_req044_the_inspiration_maps_to_a_preset_in_the_layout_block(
    tmp_path, liked, patterns, style
):
    """REQ-044: brief #2280 answer 4 (the inspiration answer as a style preset)."""
    root = project(tmp_path)
    record = RIDE.replace(
        "simple tabs at the bottom and big, clear buttons, like the ride apps", liked
    ).replace("bottom-tab-bar, live-status", patterns)
    put(root, "docs/design/inspirations.md", record)
    text, _ = design_brand.theme_text(root, f"{V1}/")
    found = layout(text)
    assert found["style"] == style
    assert found["density"] == design_standard.PRESETS[style]
    assert design_standard.standard_theme_problems(text) == []


def test_req044_an_unknown_preset_is_refused_naming_the_layout_block():
    """REQ-044: brief #2280 answer 5 (named by the layout block, never the value)."""
    template = design_brand.TEMPLATE.read_text(encoding="utf-8").replace(
        "- alignment: start", "- alignment: start\n- style: neon"
    )
    problems = design_standard.standard_theme_problems(template)
    assert any("layout" in p and "style" in p for p in problems)
    assert not any("neon" in p for p in problems)


# --- answers 1, 2 and 7: the prototype and the check ---------------------------------------------


def test_req044_a_mobile_prototype_carries_the_icon_set_tabs_with_icons_and_its_style(tmp_path):
    """REQ-044: brief #2280 answers 1, 2 and 4 (red on main: no icons.svg, tabs of words)."""
    root = project(tmp_path)
    put(root, "docs/design/inspirations.md", RIDE)
    folder = prototype(root)
    assert (folder / "icons.svg").read_bytes() == ICONS.read_bytes()
    pages = sorted(folder.glob("*.html"))
    used = {name for p in pages for name in USE.findall(p.read_text(encoding="utf-8"))}
    assert used and used <= symbols()
    for page in pages:
        text = page.read_text(encoding="utf-8")
        assert "icons.svg#" not in text  # amendment 307: each icon by its inline symbol
        held = re.findall(r'<symbol id="icon-([a-z][a-z0-9-]*)"', text)
        assert sorted(held) == sorted(set(USE.findall(text)))  # one symbol per icon used
        assert "<path" not in re.sub(r"<symbol\b.*?</symbol>", "", text, flags=re.S)
        assert '<html data-style="ride" ' in text or 'data-style="ride"' in text.split(">", 2)[1]
        for tab in re.findall(r'<a class="tab"[^>]*>(.*?)</a>', text, re.S):
            assert USE.search(tab)
        primary_actions = r'class="button button-primary[^"]*"[^>]*>(.*?)</(?:a|button)>'
        for primary in re.findall(primary_actions, text, re.S):
            assert USE.search(primary)
    assert fails(check(root)) == []


def test_req044_a_changed_icon_file_fails_by_hash(tmp_path):
    """REQ-044: brief #2280 answers 7 and 8."""
    root = project(tmp_path)
    folder = prototype(root)
    icons = folder / "icons.svg"
    icons.write_text(icons.read_text(encoding="utf-8").replace('id="home"', 'id="house"'))
    found = fails(check(root))
    assert any("icons.svg" in f and "rule 1" in f for f in found), found


def test_req044_a_phone_tab_without_an_icon_fails_naming_the_screen(tmp_path):
    """REQ-044: brief #2280 answer 7."""
    root = project(tmp_path)
    folder = prototype(root)
    page = next(p for p in sorted(folder.glob("*.html")) if 'class="tab"' in p.read_text())
    text = page.read_text(encoding="utf-8")
    stripped = re.sub(r'<svg class="icon"[^>]*>.*?</svg>', "", text, flags=re.S)
    page.write_text(stripped, encoding="utf-8")
    found = fails(check(root))
    assert any(page.stem in f and "rule 1" in f and "icon" in f for f in found), found


def test_req044_every_work_type_with_screens_writes_icons(tmp_path):
    """REQ-044: brief #2280 answer 5, changed by brief #2296 answer 1 (ADR-0951)."""
    root = project(tmp_path, work_type="data-pipeline", patterns=("bottom tab bar", "detail"))
    folder = prototype(root)
    assert (folder / "icons.svg").is_file()
    assert any('class="icon"' in p.read_text(encoding="utf-8") for p in folder.glob("*.html"))
    assert fails(check(root)) == []


def test_req044_a_tab_naming_an_icon_the_file_lacks_fails_naming_the_screen(tmp_path):
    """REQ-044: brief #2280 answer 7 ("no icon from the version's icons.svg"; fix list item 1)."""
    root = project(tmp_path)
    folder = prototype(root)
    page = next(p for p in sorted(folder.glob("*.html")) if 'class="tab"' in p.read_text())
    text = page.read_text(encoding="utf-8")
    page.write_text(text.replace('#icon-home"', '#icon-no-such-icon"'), encoding="utf-8")
    found = fails(check(root))
    assert any(page.stem in f and "rule 1" in f and "icon" in f for f in found), found
