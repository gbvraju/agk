"""Tests of the framed prototype (REQ-044; SPEC-0037 rule 4 by amendment 286; brief #2279, ADR-0944).

A mobile project's version opens on the first screen of its first flow inside one phone frame of the
standard (a neutral outline, a status bar and the home indicator), with a presenter panel outside
the app's screen holding the flows, the state switch and the demo step. A web-app project opens on
the same first screen with the panel and no frame; any other work type keeps today's pages. The
runtime gains the panel's show-hide and its new hash is released beside the old one. Invented data
only, in `tmp_path`; files only, no network.
"""

from __future__ import annotations

import hashlib
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import design_prototype_check  # noqa: E402
from test_design_mobile import V1, check, fails, project, prototype  # noqa: E402

RUNTIME = KIT_ROOT / "kit" / "templates" / "design-prototype" / "agk-prototype.js"
STANDARD_CSS = KIT_ROOT / "kit" / "templates" / "design-standard.css"
OLD_RUNTIME = "00f6853d42f9f12c0deb6cbebcd881cba79a00479ab96c12b7cec0a72d20318b"
WEB = ("list with filter and sort", "detail")


class Tree(HTMLParser):
    """For each element of interest: its classes and ids, and the classes of its ancestors."""

    VOID = {"meta", "link", "br", "img", "input", "hr", "source"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[set[str]] = []
        self.found: list[tuple[str, set[str], set[str]]] = []  # (tag, own marks, ancestors' marks)

    def handle_starttag(self, tag, attrs):
        found = dict(attrs)
        marks = set(str(found.get("class") or "").split())
        if found.get("id"):
            marks.add("#" + str(found["id"]))
        if "data-presenter" in found:
            marks.add("[presenter]")
        above = set().union(*self.stack) if self.stack else set()
        self.found.append((tag, marks, above))
        if tag not in self.VOID:
            self.stack.append(marks)

    def handle_endtag(self, tag):
        if tag not in self.VOID and self.stack:
            self.stack.pop()


def tree(path: Path) -> list[tuple[str, set[str], set[str]]]:
    parsed = Tree()
    parsed.feed(path.read_text(encoding="utf-8"))
    return parsed.found


def marks(path: Path) -> set[str]:
    return {m for _, own, _ in tree(path) for m in own}


def within(path: Path, mark: str, ancestor: str) -> bool:
    return any(mark in own and ancestor in above for _, own, above in tree(path))


def test_req044_a_mobile_index_is_the_first_screen_inside_the_phone_frame(tmp_path):
    """REQ-044: brief #2279 answers 1, 2 and 8 (red on main: a list of links)."""
    folder = prototype(project(tmp_path))
    index = folder / "index.html"
    found = marks(index)
    assert {"phone-frame", "phone-status", "phone-screen", "phone-home"} <= found
    assert within(index, "phone-status", "phone-frame")
    assert within(index, "#main", "phone-screen")
    first = (folder / "bottom-tab-bar--default.html").read_text(encoding="utf-8")
    title = re.search(r"<h1[^>]*>(.*?)</h1>", first, re.S)
    assert title and title.group(0) in index.read_text(encoding="utf-8")
    assert "9:41" in index.read_text(encoding="utf-8")
    assert "Start the demo of" not in index.read_text(encoding="utf-8").split("phone-frame")[1]


def test_req044_every_mobile_page_is_framed_with_the_panel_outside_the_screen(tmp_path):
    """REQ-044: brief #2279 answers 1 and 3: the state switch is in the panel, not the app."""
    folder = prototype(project(tmp_path))
    for page in sorted(folder.glob("*.html")):
        assert within(page, "phone-screen", "phone-frame"), page.name
        assert within(page, "#states", "[presenter]"), page.name
        assert not within(page, "#states", "phone-screen"), page.name
        assert not within(page, "[presenter]", "phone-frame"), page.name


def test_req044_the_panel_holds_every_flow_and_the_screens_states(tmp_path):
    """REQ-044: brief #2279 answer 3 and Q-2 (the full list in the panel, folded by flow)."""
    folder = prototype(project(tmp_path))
    text = (folder / "index.html").read_text(encoding="utf-8")
    panel = text.split("data-presenter", 1)[1].split("</aside>", 1)[0]
    assert "<details" in panel
    assert 'href="bottom-tab-bar--default.html#demo"' in panel
    for page in sorted(folder.glob("*--*.html")):
        assert f'href="{page.name}"' in panel, page.name
    states = panel.split('id="states"', 1)[1].split("</nav>", 1)[0]
    assert states.count("<a ") == len(list(folder.glob("bottom-tab-bar--*.html")))


def test_req044_a_web_app_index_is_the_first_screen_with_the_panel_and_no_frame(tmp_path):
    """REQ-044: brief #2279 answers 1 and 5 (web-app: the screen at its breakpoints, no frame)."""
    folder = prototype(project(tmp_path, "web-app", WEB))
    for page in sorted(folder.glob("*.html")):
        found = marks(page)
        assert "phone-frame" not in found and "phone-status" not in found, page.name
        assert within(page, "#states", "[presenter]"), page.name
        assert within(page, "#main", "app-screen"), page.name
    assert not fails(check(tmp_path))


def test_req044_a_framed_mobile_version_passes_the_design_check(tmp_path):
    """REQ-044: brief #2279 answers 6 and 7 (the kit's own output passes, the frame in tokens)."""
    project(tmp_path)
    prototype(tmp_path)
    proc = check(tmp_path)
    assert not fails(proc), proc.stdout


def test_req044_a_link_list_index_in_a_framed_mobile_version_fails(tmp_path):
    """REQ-044: brief #2279 answer 7: the class stays closed, naming the rule and the screen."""
    folder = prototype(project(tmp_path))
    index = folder / "index.html"
    text = index.read_text(encoding="utf-8")
    index.write_text(text.replace("phone-frame", "list"), encoding="utf-8")
    problems = design_prototype_check.frame_problems(tmp_path, "v1")
    assert any(p.startswith(f"rule 4: {V1}/index: ") for p in problems), problems
    assert all("9:41" not in p for p in problems)


def test_req044_a_state_switch_inside_the_app_screen_fails(tmp_path):
    """REQ-044: brief #2279 answer 7: the app screen never holds the state switch."""
    folder = prototype(project(tmp_path))
    page = folder / "bottom-tab-bar--error.html"
    text = page.read_text(encoding="utf-8")
    moved = text.replace('id="states"', 'id="moved"').replace(
        "</main>", '<nav id="states"><a href="index.html">x</a></nav>\n</main>', 1
    )
    page.write_text(moved, encoding="utf-8")
    problems = design_prototype_check.frame_problems(tmp_path, "v1")
    assert any("bottom-tab-bar--error" in p and "state switch" in p for p in problems), problems


def test_req044_a_version_with_the_old_runtime_keeps_its_pages_and_checks(tmp_path):
    """REQ-044: brief #2279 answer 6 (a pre-build version passes; amendment 173)."""
    folder = prototype(project(tmp_path))
    old = (folder / "bottom-tab-bar--default.html").read_text(encoding="utf-8")
    old = old.split("<body>", 1)[0] + '<body>\n<div class="page stack">\n<main id="main">'
    old += "<h1>Home</h1><ul class=\"list\"></ul></main>\n</div>\n"
    old += '<script src="agk-prototype.js"></script>\n</body>\n</html>\n'
    (folder / "index.html").write_text(old, encoding="utf-8")
    runtime = folder / "agk-prototype.js"
    runtime.write_bytes(b"x")  # not the new runtime: a pre-build version is not framed-checked
    assert design_prototype_check.frame_problems(tmp_path, "v1") == []


def test_req044_the_runtime_new_hash_is_released_and_the_old_one_still_passes():
    """REQ-044: brief #2279 answer 4 (no request, no storage; the panel's show-hide)."""
    data = RUNTIME.read_bytes()
    new = hashlib.sha256(data).hexdigest()
    assert design_prototype_check.RUNTIME_HASHES[0] == OLD_RUNTIME
    assert design_prototype_check.RUNTIME_HASHES[-1] == new != OLD_RUNTIME
    text = data.decode("utf-8")
    assert "data-presenter" in text
    for banned in ("fetch(", "XMLHttpRequest", "localStorage", "sessionStorage", "cookie"):
        assert banned not in text, banned


def test_req044_the_frame_is_a_neutral_outline_in_tokens_and_drops_on_a_phone():
    """REQ-044: brief #2279 answer 1 and Q-1 (390 x 844, no brand; below 600 px no frame)."""
    css = STANDARD_CSS.read_text(encoding="utf-8")
    block = css.split("/* The phone frame", 1)[1]
    assert "390px" in block and "844px" in block
    assert "@media (min-width: 600px)" in block
    assert "@media (prefers-color-scheme: dark)" not in block  # the dark tokens draw it
    rules = re.sub(r"/\*.*?\*/", "", block, flags=re.S)
    assert not re.search(r":[^;{}]*(#[0-9a-fA-F]{3,8}\b|rgb\(|url\()", rules)
