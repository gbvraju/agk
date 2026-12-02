"""Tests of the brand step, the font catalogue, the principles guide and the browser frame (REQ-044;
SPEC-0037 rule 2 by amendment 290, SPEC-0029 rule 6 by amendment 291; brief #2296, ADR-0951).

Before the first prototype the person picks a logo (three original concepts made from the product's
name and the kit's shapes, or their own file), a theme pairing (an accessible palette and a typeface
of the kit's catalogue of open-licence fonts, shipped as files) and a tone (the voice of the words
and the look). Every product with screens gets a framed prototype: `mobile` the phone frame, any
other work type the browser frame with three breakpoints. `check_design.py` fails a font file that
is not a catalogue file by hash, a logo SVG that embeds an image, a font or a script, a placeholder
logo or font after the person chose, and a browser-framed version whose page carries no frame.
Invented data only, in `tmp_path`; files only, no network.
"""

from __future__ import annotations

import hashlib
import re
import subprocess  # nosec B404 - the tests run the kit's own scripts with fixed argument lists
import sys
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import design_brand  # noqa: E402
import design_prototype_check  # noqa: E402
import design_review  # noqa: E402
import design_standard  # noqa: E402
from test_design_mobile import DESIGN, V1, check, env, fails, project, prototype, put  # noqa: E402

FONTS = KIT_ROOT / "kit" / "templates" / "design-fonts"
PRINCIPLES = KIT_ROOT / "kit" / "templates" / "design-principles.md"
REVIEW = KIT_ROOT / "kit" / "templates" / "design-review.md"
SKILL = KIT_ROOT / "skills" / "design" / "SKILL.md"
BRAND = "docs/design/brand.md"
WEB = (
    "app shell and navigation",
    "list with filter and sort",
    "form with validation",
)  # patterns of the standard a web page uses
DISCOVERY = """# Discovery

- brand: (given: the first discovery call)
<!-- agk:answer sha256={sha} -->
name: Lakeside Rides
<!-- agk:answer-end -->
"""


def design(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(  # nosec B603 - fixed argument list
        [sys.executable, str(DESIGN), *args, "--root", str(root)],
        capture_output=True,
        text=True,
        env=env(),
        check=False,
    )


def named(root: Path) -> Path:
    put(root, "docs/discovery/first.md", DISCOVERY.format(sha="0" * 64))
    return root


def chosen(root: Path, **extra: str) -> subprocess.CompletedProcess:
    args = {"logo": "wordmark", "pairing": "2", "voice": "friendly", "look": "calm"}
    args.update(extra)
    flags = [x for k, v in args.items() for x in (f"--{k}", v)]
    return design(root, "brand", "--choose", *flags, "--said", "the second one, friendly and calm")


# --- answer 2: the brand kit ---------------------------------------------------------------------


def test_req044_a_project_with_no_brand_gets_three_logos_pairings_and_tones(tmp_path):
    """REQ-044: brief #2296 answers 2 and 9 (red on main: no brand step)."""
    root = named(project(tmp_path))
    proc = design(root, "brand")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    logos = sorted((root / "docs/design/brand").glob("logo-*.svg"))
    assert [p.stem for p in logos] == ["logo-icon", "logo-monogram", "logo-wordmark"]
    for path in logos:
        data = path.read_bytes()
        assert len(data) <= 2048, path.name
        text = data.decode("utf-8")
        assert "Lakeside Rides" in text or ">LR<" in text or ">L<" in text
        assert not re.search(r"(?i)<image|<script|@font-face|<font|data:|href=", text)
    pairings = design_brand.pairings(root)
    assert 2 <= len(pairings) <= 3
    for palette, heading, body in pairings:
        assert design_brand.passes(palette[2], "light") and design_brand.passes(palette[3], "dark")
        assert heading in design_brand.FONTS and body in design_brand.FONTS
    assert sorted((root / "docs/design/brand").glob("pairing-*.svg"))
    record = (root / BRAND).read_text(encoding="utf-8")
    for word in ("friendly", "professional", "simple and local", "calm", "bold", "playful"):
        assert word in record
    assert proc.stdout.count("ask the person:") == 1


def test_req044_the_persons_choices_are_written_with_their_source_lines(tmp_path):
    """REQ-044: brief #2296 answer 2 (the choices with `source: the person's choice, <date>`)."""
    root = named(project(tmp_path))
    assert design(root, "brand").returncode == 0
    proc = chosen(root)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    record = (root / BRAND).read_text(encoding="utf-8")
    day = r"\d{4}-\d{2}-\d{2}"
    for line in ("logo: docs/design/brand/logo-wordmark.svg", "pairing: 2", "voice: friendly"):
        assert re.search(rf"(?m)^- {line} — source: the person's choice, {day} ", record), line
    assert '"the second one, friendly and calm"' in record
    theme = prototype(root).parent.parent / "theme.md"
    text = theme.read_text(encoding="utf-8")
    _, heading, body = design_brand.pairings(root)[1]
    family = design_brand.FONTS[body][0]
    assert re.search(rf"(?m)^- font: {family} — source: the person's choice, {day}", text)
    assert re.search(r"(?m)^- logo: docs/design/brand/logo-wordmark\.svg — source: the per", text)
    assert re.search(r"(?m)^- voice: friendly — source: the person's choice", text)
    assert re.search(r"(?m)^- style: calm$", text)
    assert design_standard.standard_theme_problems(text) == []


def test_req044_an_own_logo_is_copied_unchanged_and_no_concepts_are_drawn(tmp_path):
    """REQ-044: brief #2296 answers 2 and 7 (the person has a logo)."""
    root = named(project(tmp_path))
    own = tmp_path / "own-logo.svg"
    own.write_bytes(b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"><rect/></svg>\n')
    proc = design(root, "brand", "--logo-file", str(own))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    folder = root / "docs/design/brand"
    assert (folder / "logo.svg").read_bytes() == own.read_bytes()
    assert not list(folder.glob("logo-*.svg"))


def test_req044_brand_step_false_keeps_todays_record_and_a_bad_value_names_the_setting(tmp_path):
    """REQ-044: brief #2296 answer 6 (`[design] brand_step`)."""
    root = named(project(tmp_path))
    toml = (root / "agk.toml").read_text(encoding="utf-8")
    put(root, "agk.toml", toml + "\n[design]\nbrand_step = false\n")
    proc = design(root, "brand")
    assert proc.returncode == 0 and "brand_step" in proc.stdout
    assert not (root / BRAND).exists()
    text = (prototype(root).parent.parent / "theme.md").read_text(encoding="utf-8")
    assert "- font: system-ui — source: the kit's default" in text
    assert "- logo: [logo file]" in text
    put(root, "agk.toml", toml + '\n[design]\nbrand_step = "sometimes"\n')
    proc = design(root, "brand")
    assert proc.returncode == 1
    assert "design.brand_step" in proc.stdout and "sometimes" not in proc.stdout


def test_req044_a_telugu_project_is_offered_only_the_family_with_telugu_coverage(tmp_path):
    """REQ-044: brief #2296 answer 7 (a Telugu milestone)."""
    root = project(tmp_path)
    put(root, "docs/design/fixtures.json", '{"languages": ["te", "en"]}\n')
    bodies = {body for _, _, body in design_brand.pairings(root)}
    assert bodies == {"noto-sans-telugu"}
    assert "te" in design_brand.FONTS["noto-sans-telugu"][3]


# --- answer 3: the fonts -------------------------------------------------------------------------


SHIPPED = (
    "kit/templates/design-fonts/inter.woff2",
    "kit/templates/design-fonts/inter-LICENSE.txt",
    "kit/templates/design-fonts/source-sans-3.woff2",
    "kit/templates/design-fonts/source-sans-3-LICENSE.txt",
    "kit/templates/design-fonts/source-serif-4.woff2",
    "kit/templates/design-fonts/source-serif-4-LICENSE.txt",
    "kit/templates/design-fonts/noto-sans-telugu.woff2",
    "kit/templates/design-fonts/noto-sans-telugu-LICENSE.txt",
)


def test_req044_the_catalogue_ships_four_open_licence_families_with_their_licences():
    """REQ-044: brief #2296 answer 3 (fonts shipped, never fetched)."""
    assert sorted(p.relative_to(KIT_ROOT).as_posix() for p in FONTS.iterdir()) == sorted(SHIPPED)
    assert len(design_brand.FONTS) == 4
    for font_id, (family, _words, file_name, scripts) in design_brand.FONTS.items():
        data = (FONTS / file_name).read_bytes()
        assert data[:4] == b"wOF2", font_id
        assert hashlib.sha256(data).hexdigest() in design_prototype_check.FONT_HASHES
        licence = (FONTS / f"{font_id}-LICENSE.txt").read_text(encoding="utf-8")
        assert "SIL Open Font License, Version 1.1" in licence and family
        assert scripts
    assert any("te" in v[3] for v in design_brand.FONTS.values())


def test_req044_the_chosen_family_is_copied_and_loaded_only_from_the_folder(tmp_path):
    """REQ-044: brief #2296 answer 3 (a version folder copies only the chosen family)."""
    root = named(project(tmp_path))
    assert design(root, "brand").returncode == 0
    assert chosen(root, pairing="1").returncode == 0
    folder = prototype(root)
    _, heading, body = design_brand.pairings(root)[0]
    wanted = {design_brand.FONTS[f][2] for f in (heading, body)}
    assert {p.name for p in folder.glob("*.woff2")} == wanted
    theme = (folder / "theme.css").read_text(encoding="utf-8")
    assert "@font-face" in theme and "http" not in theme
    for name in wanted:
        assert f'url("{name}")' in theme
    assert fails(check(root)) == []


def test_req044_a_font_not_in_the_catalogue_fails_by_hash(tmp_path):
    """REQ-044: brief #2296 answer 8."""
    root = named(project(tmp_path))
    assert design(root, "brand").returncode == 0
    assert chosen(root, pairing="1").returncode == 0
    folder = prototype(root)
    font = next(folder.glob("*.woff2"))
    font.write_bytes(font.read_bytes() + b"\0")
    found = fails(check(root))
    assert any(f"{font.name}: the font is not a catalogue file" in ln for ln in found), found


def test_req044_a_logo_svg_with_an_image_or_script_fails(tmp_path):
    """REQ-044: brief #2296 answer 8 (a logo embeds an image, a font or a script)."""
    root = named(project(tmp_path))
    assert design(root, "brand").returncode == 0
    path = root / "docs/design/brand/logo-icon.svg"
    path.write_text(path.read_text(encoding="utf-8").replace("</svg>", "<script/></svg>"), "utf-8")
    found = fails(check(root))
    assert any("logo-icon.svg: the logo embeds an image, a font or a script" in ln for ln in found)


def test_req044_a_placeholder_logo_after_the_persons_choice_fails(tmp_path):
    """REQ-044: brief #2296 answer 8 (a placeholder logo or font after a brand step)."""
    root = named(project(tmp_path))
    assert design(root, "brand").returncode == 0
    prototype(root)  # the theme is written before the choice: placeholders, at risk
    assert fails(check(root)) == []
    assert chosen(root).returncode == 0  # fills the theme's placeholders
    assert fails(check(root)) == []
    theme = root / "docs/design/theme.md"
    text = theme.read_text(encoding="utf-8")
    theme.write_text(
        re.sub(r"(?m)^- logo: .*$", "- logo: [logo file] — source: [x]", text), "utf-8"
    )
    found = fails(check(root))
    assert any("placeholder logo or font after the person chose" in ln for ln in found), found


# --- answer 1: every product with screens --------------------------------------------------------


@pytest.mark.parametrize("work_type", ["web-app", "data-pipeline"])
def test_req044_a_product_with_screens_opens_in_the_browser_frame(tmp_path, work_type):
    """REQ-044: brief #2296 answers 1 and 6 (web-app and a data pipeline with screens)."""
    root = project(tmp_path, work_type, WEB)
    folder = prototype(root)
    index = (folder / "index.html").read_text(encoding="utf-8")
    assert 'class="browser-frame"' in index and "phone-frame" not in index
    for width in design_brand.BREAKPOINTS:
        assert f'value="{width}"' in index
    assert "data-presenter" in index
    assert fails(check(root)) == []
    standard = (folder / "standard.css").read_text(encoding="utf-8")
    assert ".browser-frame" in standard


def test_req044_a_browser_framed_page_without_its_frame_fails(tmp_path):
    """REQ-044: brief #2296 answer 8 (a version that lists screens but whose page has no frame)."""
    root = project(tmp_path, "web-app", WEB)
    folder = prototype(root)
    page = next(p for p in sorted(folder.glob("*--*.html")))
    page.write_text(
        page.read_text(encoding="utf-8").replace('class="browser-frame"', 'class="plain"'), "utf-8"
    )
    found = fails(check(root))
    assert any(f"{page.stem}: the page carries no frame" in ln for ln in found), found


def test_req044_a_version_without_the_switch_or_any_frame_fails(tmp_path):
    """REQ-044: brief #2296 answer 8 (keyed on the inventory and work type, not on the switch)."""
    root = project(tmp_path, "web-app", WEB)
    folder = prototype(root)
    for page in folder.glob("*.html"):
        text = page.read_text(encoding="utf-8")
        text = re.sub(r'<fieldset class="breakpoints.*?</fieldset>', "", text, flags=re.S)
        page.write_text(text.replace('class="browser-frame"', 'class="plain"'), "utf-8")
    found = fails(check(root))
    for page in folder.glob("*.html"):
        assert any(f"{page.stem}: the page carries no frame" in ln for ln in found), page.name


def test_req044_a_product_with_no_screens_gets_no_prototype(tmp_path):
    """REQ-044: brief #2296 answer 1 (no screens: SPEC-0048's demo, no prototype)."""
    root = project(tmp_path, "data-pipeline", ())
    proc = design(root, "prototype")
    assert proc.returncode == 0
    assert proc.stdout.startswith("no prototype: the inventory lists no screens")
    assert not (root / V1).exists()


# --- answers 4 and 5: the principles and the review ----------------------------------------------


def test_req044_the_principles_guide_names_a_source_and_how_each_is_held():
    """REQ-044: brief #2296 answer 4 (at most 60 numbered principles)."""
    text = PRINCIPLES.read_text(encoding="utf-8")
    items = re.findall(r"(?m)^(\d+)\. (.+)$", text)
    assert 30 <= len(items) <= 60
    assert [int(n) for n, _ in items] == list(range(1, len(items) + 1))
    for number, line in items:
        assert "Source:" in line, number
        assert re.search(r"Held by: (?:check \(.+\)(?:; judgement)?|judgement)\.$", line), number
    skill = SKILL.read_text(encoding="utf-8")
    assert "design-principles.md" in skill and 'design.py" brand' in skill


def test_req044_the_review_scores_brand_spacing_and_main_action_of_18_with_a_bar_of_13():
    """REQ-044: brief #2296 answer 5."""
    text = REVIEW.read_text(encoding="utf-8")
    assert len(re.findall(r"(?m)^\d+\. ", text)) == 9
    assert "of 18" in text and "13 of 18" in text
    assert design_review.TOP == 18 and design_review.BAR == 13
