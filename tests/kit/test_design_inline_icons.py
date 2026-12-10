"""Tests of the inline icons of a prototype page (REQ-044; SPEC-0037 rules 1 and 7 by amendment 307;
brief #2415, ADR-0996).

Chromium draws nothing for an external `<use href="icons.svg#name">` of a page opened from its
folder (`Q-2280-3`), so each page carries inline, right after the opening of its body, one
`<svg aria-hidden="true" hidden>` block with a copy of each symbol it uses, its id prefixed
`icon-`, and refers to it as `#icon-<name>`. `icons.svg` is still copied unchanged as the source
each copy is checked against: `check_design.py` fails a `#icon-<name>` with no inline symbol, and
one that differs from the version's icon set, naming the screen, never a value. A version written
in the old form keeps passing (`Q-2284-2`). Invented data only, in `tmp_path`; files only, no
network.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import design_prototype  # noqa: E402
from test_design_compose import bodies, compose, composed, fixtures  # noqa: E402
from test_design_mobile import check, fails, project, prototype, screen_id  # noqa: E402

ICONS = KIT_ROOT / "kit" / "templates" / "design-icons.svg"
PATTERNS = KIT_ROOT / "kit" / "templates" / "design-patterns.md"
STANDARD_CSS = KIT_ROOT / "kit" / "templates" / "design-standard.css"
WEB = ("bottom tab bar", "list with filter and sort", "detail", "form with validation")
INLINE = re.compile(r'<use href="#icon-([a-z][a-z0-9-]*)"></use>')
BLOCK = re.compile(r'<body>\n<svg aria-hidden="true" hidden>\n(.*?)\n</svg>\n', re.S)


def kit_symbols() -> dict[str, str]:
    """{name: the symbol's line} of the kit's icon set."""
    text = ICONS.read_text(encoding="utf-8")
    found = re.finditer(r'<symbol id="([a-z0-9-]+)".*?</symbol>', text)
    return {m.group(1): m.group(0) for m in found}


def inline(text: str) -> dict[str, list[str]]:
    """{name: [each inline symbol of that name]} of a page."""
    found: dict[str, list[str]] = {}
    for m in re.finditer(r'<symbol id="icon-([a-z0-9-]+)".*?</symbol>', text, re.S):
        found.setdefault(m.group(1), []).append(m.group(0))
    return found


def pages(folder: Path) -> list[Path]:
    return sorted(folder.glob("*.html"))


def with_icon(folder: Path) -> Path:
    return next(p for p in pages(folder) if INLINE.search(p.read_text(encoding="utf-8")))


# --- answers 1 and 2: the page form, written --------------------------------------------------


@pytest.mark.parametrize("work_type", ["mobile", "web-app"])
def test_req044_a_written_version_carries_each_icon_inline(tmp_path, work_type):
    """REQ-044: brief #2415 answers 1 and 2 (red on main: pages use `icons.svg#name`)."""
    root = project(tmp_path, work_type=work_type, patterns=WEB)
    folder = prototype(root)
    assert (folder / "icons.svg").read_bytes() == ICONS.read_bytes()
    kit = kit_symbols()
    used_any = False
    for page in pages(folder):
        text = page.read_text(encoding="utf-8")
        assert "icons.svg#" not in text, page.name
        used = set(INLINE.findall(text))
        held = inline(text)
        assert set(held) == used, page.name
        for name in used:
            used_any = True
            assert len(held[name]) == 1, (page.name, name)
            assert held[name][0].replace(f'id="icon-{name}"', f'id="{name}"', 1) == kit[name]
        if used:
            assert BLOCK.search(text), page.name
    assert used_any
    assert fails(check(root)) == []


def test_req044_the_filter_field_and_its_icon_stay_apart(tmp_path):
    """REQ-044: brief #2415 answers 1 and 8: the field ids `filter`, `mail` and `message` never
    meet an icon id."""
    root = project(tmp_path, work_type="web-app", patterns=WEB)
    folder = prototype(root)
    sid = screen_id("list with filter and sort")
    text = (folder / f"{sid}--default.html").read_text(encoding="utf-8")
    ids = re.findall(r'\bid="([^"]+)"', text)
    assert "filter" in ids
    assert len(ids) == len(set(ids)), [i for i in ids if ids.count(i) > 1]


def test_req044_a_page_with_no_icon_has_no_block(tmp_path):
    """REQ-044: brief #2415 answer 2 ("a page with no icon gets no block")."""
    root = project(tmp_path, work_type="web-app", patterns=WEB)
    folder = prototype(root)
    page = with_icon(folder)
    plain = design_prototype.inline_icons(
        re.sub(
            r'<svg class="icon".*?</svg>',
            "",
            BLOCK.sub("<body>\n", page.read_text(encoding="utf-8"), count=1),
            flags=re.S,
        ),
        "plain--default",
    )
    assert "<symbol" not in plain and "hidden>" not in plain


def test_req044_an_undeclared_work_type_keeps_pages_with_no_icon_markup():
    """REQ-044: brief #2415 answer 2: `ICON_MARKUP` matches both forms."""
    old = '<svg class="icon" aria-hidden="true"><use href="icons.svg#plus"></use></svg>'
    new = '<svg class="icon" aria-hidden="true"><use href="#icon-plus"></use></svg>'
    assert design_prototype.ICON_MARKUP.sub("", f"a{old}b{new}c") == "abc"


# --- answer 3: the templates -------------------------------------------------------------------


def test_req044_the_templates_name_the_page_form():
    """REQ-044: brief #2415 answer 3; the icon set itself is unchanged (its hash is pinned)."""
    patterns = PATTERNS.read_text(encoding="utf-8")
    assert "icons.svg#" not in patterns
    assert len(INLINE.findall(patterns)) >= 60
    assert '<use href="#icon-name">' in STANDARD_CSS.read_text(encoding="utf-8")


# --- answer 4: the check -----------------------------------------------------------------------


def test_req044_a_changed_inline_symbol_fails_naming_the_screen(tmp_path):
    """REQ-044: brief #2415 answer 4."""
    root = project(tmp_path)
    folder = prototype(root)
    page = with_icon(folder)
    text = page.read_text(encoding="utf-8")
    name = INLINE.search(text).group(1)
    changed = re.sub(
        rf'(<symbol id="icon-{name}"[^>]*?)stroke-width="2"', r'\1stroke-width="3"', text, count=1
    )
    assert changed != text
    page.write_text(changed, encoding="utf-8")
    found = fails(check(root))
    assert any(
        page.stem in f and "rule 1" in f and "an icon is not the version's icon set" in f
        for f in found
    ), found


def test_req044_a_missing_inline_symbol_fails_naming_the_screen(tmp_path):
    """REQ-044: brief #2415 answers 4 and 8 (a page edited to remove the block)."""
    root = project(tmp_path)
    folder = prototype(root)
    page = with_icon(folder)
    text = page.read_text(encoding="utf-8")
    page.write_text(BLOCK.sub("<body>\n", text, count=1), encoding="utf-8")
    found = fails(check(root))
    assert any(
        page.stem in f and "rule 1" in f and "an icon has no symbol in the page" in f
        for f in found
    ), found


def test_req044_a_version_in_the_old_form_still_passes(tmp_path):
    """REQ-044: brief #2415 answer 4 and `Q-2284-2`: `icons.svg#name` passes as before."""
    root = project(tmp_path)
    folder = prototype(root)
    for page in pages(folder):
        text = BLOCK.sub("<body>\n", page.read_text(encoding="utf-8"), count=1)
        page.write_text(text.replace('href="#icon-', 'href="icons.svg#'), encoding="utf-8")
    assert "icons.svg#" in all_text(folder)
    assert fails(check(root)) == []


def all_text(folder: Path) -> str:
    return "".join(p.read_text(encoding="utf-8") for p in pages(folder))


# --- answers 2 and 8: composed bodies and refusals ---------------------------------------------


def test_req044_a_composed_body_in_the_old_form_is_written_in_the_page_form(tmp_path):
    """REQ-044: brief #2415 answer 2 (bodies of brief #2281 may hold either form)."""
    root = project(tmp_path)
    fixtures(root)
    bodies(root)
    folder = composed(root)
    for page in pages(folder):
        text = page.read_text(encoding="utf-8")
        assert "icons.svg#" not in text, page.name
    text = (folder / f"{screen_id('bottom tab bar')}--default.html").read_text(encoding="utf-8")
    assert '<use href="#icon-plus">' in text and '<symbol id="icon-plus"' in text
    assert fails(check(root)) == []


def test_req044_a_page_id_that_is_also_an_icons_is_refused_naming_the_screen(tmp_path):
    """REQ-044: brief #2415 answer 8: nothing is written."""
    root = project(tmp_path)
    fixtures(root)
    folder = bodies(root)
    first = folder / f"{screen_id('bottom tab bar')}--default.html"
    first.write_text(
        first.read_text(encoding="utf-8").replace('id="orders-title"', 'id="icon-plus"')
        .replace('aria-labelledby="orders-title"', 'aria-labelledby="icon-plus"'),
        encoding="utf-8",
    )
    proc = compose(root)
    assert proc.returncode != 0
    assert f"rule 4: {first.stem}: an id is also an icon's" in proc.stdout + proc.stderr
    assert not (folder.parent / "index.html").exists()


def test_req044_an_icon_the_set_lacks_is_refused_naming_the_screen(tmp_path):
    """REQ-044: brief #2415 answer 8."""
    root = project(tmp_path)
    fixtures(root)
    folder = bodies(root)
    first = folder / f"{screen_id('bottom tab bar')}--default.html"
    first.write_text(
        first.read_text(encoding="utf-8").replace("icons.svg#plus", "icons.svg#no-such-icon"),
        encoding="utf-8",
    )
    proc = compose(root)
    assert proc.returncode != 0
    assert f"rule 4: {first.stem}: an icon is not in the icon set" in proc.stdout + proc.stderr
    assert not (folder.parent / "index.html").exists()
