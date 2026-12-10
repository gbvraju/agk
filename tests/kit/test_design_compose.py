"""Tests of the composed prototype (REQ-044; SPEC-0037 rules 4 and 6 by amendment 288; brief #2281,
ADR-0946).

For a `mobile` or `web-app` project the design session writes each screen's body from the pattern
library's markup and classes only into `docs/design/prototype/v<n>/screens/<screen>--<state>.html`,
and `design.py prototype --compose` wraps each body in the kit's page shell and frame. A body with a
`style` attribute, a script, an event attribute, a class outside the standard or an outside link is
refused; the project's invented fixture file `docs/design/fixtures.json` passes the data guard at
write and in `check_design.py`; every flow walks from its first screen through the app's own links.
Invented data only, in `tmp_path`; files only, no network.
"""

from __future__ import annotations

import json
import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import design_signoff  # noqa: E402
from test_design_mobile import (  # noqa: E402
    DESIGN,
    HEAD,
    SIGNOFFS_TEMPLATE,
    V1,
    check,
    env,
    fails,
    project,
    put,
    screen_id,
)

WEB = ("list with filter and sort", "detail")
FIXTURES = {
    "tanker": {"name": "Blue Ridge Tanker 7", "litres": "12,000 litres", "price": "1,450 INR"},
    "person": {"email": "asha.k@example.net", "phone": "+1 (202) 555-0167"},
    "text": {"te_title": "ఈరోజు ఆర్డర్లు"},
    "languages": ["en", "te"],
}


def body(next_page: str, marker: str = "Blue Ridge") -> str:
    """A screen body of the library's markup and classes, its controls opening NEXT_PAGE."""
    return (
        '<section class="stack" aria-labelledby="orders-title">\n'
        f'  <h2 id="orders-title">{marker} orders</h2>\n'
        '  <ul class="list">\n'
        f'    <li class="list-item"><a href="{next_page}">{{{{tanker.name}}}}</a> '
        '<span class="muted">{{tanker.litres}}</span></li>\n'
        "  </ul>\n"
        f'  <a class="button button-primary" href="{next_page}"><svg class="icon" '
        'aria-hidden="true"><use href="icons.svg#plus"></use></svg>Order {{tanker.price}}</a>\n'
        "</section>"
    )


def ids(root: Path) -> list[str]:
    text = (root / "docs/design/inventory.md").read_text(encoding="utf-8")
    return re.findall(r"(?m)^### ([a-z0-9-]+)$", text.split("## Screens", 1)[1])


def bodies(root: Path, version: str = "v1", skip: tuple[str, ...] = ()) -> Path:
    """Write a default body for each screen, each opening the next screen of the flow."""
    names = ids(root)
    folder = root / "docs/design/prototype" / version / "screens"
    folder.mkdir(parents=True, exist_ok=True)
    for number, sid in enumerate(names):
        if sid in skip:
            continue
        following = names[(number + 1) % len(names)]
        (folder / f"{sid}--default.html").write_text(
            body(f"{following}--default.html"), encoding="utf-8"
        )
    return folder


def fixtures(root: Path, data: dict | None = None) -> None:
    put(root, "docs/design/fixtures.json", json.dumps(FIXTURES if data is None else data))


def compose(root: Path) -> subprocess.CompletedProcess:
    return subprocess.run(  # nosec B603 - fixed argument list
        [sys.executable, str(DESIGN), "prototype", "--compose", "--root", str(root)],
        capture_output=True,
        text=True,
        env=env(),
        check=False,
    )


def composed(root: Path) -> Path:
    proc = compose(root)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return root / V1


def resign(root: Path) -> None:
    """Record the inventory row again after the test changed the inventory."""
    row = (
        f"| inventory | - | {design_signoff.inventory_digest(root)} | {HEAD} | 2026-12-02 "
        "| https://example.com/review/2 |\n"
    )
    put(root, "docs/design/signoffs.md", SIGNOFFS_TEMPLATE.read_text(encoding="utf-8") + row)


def screen_part(text: str) -> str:
    """The app's screen of a page: what is outside the presenter panel."""
    return re.sub(r"<aside\b.*?</aside>", "", text, flags=re.S)


# --- answer 1: composition from the patterns ---------------------------------------------------


def test_req044_composed_pages_carry_the_shell_the_frame_and_the_bodies(tmp_path):
    """REQ-044: brief #2281 answers 1 and 8 (red on main: no `--compose`)."""
    root = project(tmp_path)
    fixtures(root)
    bodies(root)
    folder = composed(root)
    first = screen_id("bottom tab bar")
    text = (folder / f"{first}--default.html").read_text(encoding="utf-8")
    assert text.startswith("<!doctype html>")
    assert '<link rel="stylesheet" href="standard.css">' in text
    assert '<script src="agk-prototype.js"></script>' in text
    assert "phone-frame" in text and "data-presenter" in text
    assert "Blue Ridge orders" in screen_part(text)
    assert "Links to other screens" not in text
    assert (folder / "index.html").is_file() and (folder / "screens").is_dir()


@pytest.mark.parametrize(
    "markup",
    [
        '<p class="muted" style="color: red">Late</p>',
        "<script>void 0</script>",
        '<button class="button" onclick="go()">Go</button>',
        '<a class="nav-link" href="https://example.com/x">Out</a>',
        '<p class="glow">Shiny</p>',
        '<img alt="Tanker" src="//example.com/t.png">',
    ],
    ids=["style", "script", "event", "outside-link", "class", "outside-src"],
)
def test_req044_a_body_outside_the_library_is_refused_naming_the_screen(tmp_path, markup):
    """REQ-044: brief #2281 answer 1: refused naming the rule and the screen, nothing written."""
    root = project(tmp_path)
    folder = bodies(root)
    first = screen_id("bottom tab bar")
    page = folder / f"{first}--default.html"
    page.write_text(page.read_text(encoding="utf-8") + "\n" + markup, encoding="utf-8")
    proc = compose(root)
    assert proc.returncode != 0
    out = proc.stdout + proc.stderr
    assert "rule 4" in out and f"{first}--default" in out
    assert "example.com" not in out and "red" not in out
    assert not (root / V1 / "index.html").exists()


@pytest.mark.parametrize("form", ["icons.svg#plus", "#icon-plus"], ids=["file", "inline"])
def test_req044_a_body_may_name_an_icon_in_either_form(tmp_path, form):
    """REQ-044: brief #2415 answer 2: both forms are composed, into the page form."""
    root = project(tmp_path)
    fixtures(root)
    folder = bodies(root)
    for page in folder.glob("*.html"):
        text = page.read_text(encoding="utf-8")
        page.write_text(text.replace("icons.svg#plus", form), encoding="utf-8")
    out = composed(root)
    text = (out / f"{screen_id('bottom tab bar')}--default.html").read_text(encoding="utf-8")
    assert '<use href="#icon-plus">' in text and "icons.svg#" not in text
    assert fails(check(root)) == []


# --- answer 2: product content, still invented --------------------------------------------------


def test_req044_the_project_fixtures_fill_the_bodies_and_the_version_passes(tmp_path):
    """REQ-044: brief #2281 answer 2: the product's nouns and amounts, every check passing."""
    root = project(tmp_path)
    fixtures(root)
    bodies(root)
    folder = composed(root)
    text = (folder / f"{screen_id('top app bar with back')}--default.html").read_text("utf-8")
    assert "Blue Ridge Tanker 7" in text and "12,000 litres" in text and "1,450 INR" in text
    assert "{{" not in text
    assert not fails(check(root)), check(root).stdout


@pytest.mark.parametrize(
    "group",
    [
        {"phone": "+91 98480 22338"},
        {"email": "owner@tankers.example.in"},
        {"site": "https://tankers.in/book"},
    ],
    ids=["phone", "email", "host"],
)
def test_req044_a_real_looking_fixture_value_is_refused_at_write_and_in_the_check(tmp_path, group):
    """REQ-044: brief #2281 answers 2 and 5: refused naming the path class, never the value."""
    root = project(tmp_path)
    data = dict(FIXTURES)
    data["contact"] = group
    fixtures(root, data)
    bodies(root)
    proc = compose(root)
    out = proc.stdout + proc.stderr
    assert proc.returncode != 0 and "rule 6" in out and "docs/design/" in out
    assert next(iter(group.values())) not in out
    assert not (root / V1 / "index.html").exists()
    found = fails(check(root))
    assert any("rule 6" in line and "docs/design/" in line for line in found), found


def test_req044_a_fixture_value_from_private_is_refused(tmp_path):
    """REQ-044: brief #2281 answer 2 and Q-2: no value from `private/` or `reference/`."""
    root = project(tmp_path)
    put(root, "private/customers.txt", "Blue Ridge Tanker 7, a customer record\n")
    fixtures(root)
    bodies(root)
    proc = compose(root)
    assert proc.returncode != 0
    assert "rule 6" in proc.stdout + proc.stderr
    assert "Blue Ridge" not in proc.stdout + proc.stderr


# --- answer 3 and 7: click-through like the app -------------------------------------------------


def test_req044_each_flow_walks_from_its_first_screen_through_the_apps_own_links(tmp_path):
    """REQ-044: brief #2281 answers 3 and 8: the next screen opens from the screen itself."""
    root = project(tmp_path)
    fixtures(root)
    bodies(root)
    folder = composed(root)
    names = ids(root)
    seen, page = [], f"{names[0]}--default.html"
    while page not in seen:
        seen.append(page)
        links = re.findall(
            r'href="([a-z0-9-]+--[a-z-]+\.html)"',
            screen_part((folder / page).read_text(encoding="utf-8")),
        )
        page = next(link for link in links if link.split("--")[0] != page.split("--")[0])
    assert [p.split("--")[0] for p in seen] == names


def test_req044_a_next_screen_reachable_only_from_the_panel_fails(tmp_path):
    """REQ-044: brief #2281 answer 7: named by the rule and the screen."""
    root = project(tmp_path)
    fixtures(root)
    folder = bodies(root)
    names = ids(root)
    stuck = folder / f"{names[2]}--default.html"
    stuck.write_text(body(f"{names[2]}--empty.html"), encoding="utf-8")
    composed(root)
    found = fails(check(root))
    assert any("rule 7" in line and names[2] in line and "flow" in line for line in found), found


def test_req044_a_composed_web_app_screen_of_plain_links_fails(tmp_path):
    """REQ-044: brief #2281 answer 7: a list of plain links with no pattern, on a web app."""
    root = project(tmp_path, "web-app", WEB)
    fixtures(root)
    folder = bodies(root)
    names = ids(root)
    (folder / f"{names[0]}--default.html").write_text(
        f'<ul>\n<li><a href="{names[1]}--default.html">Next</a></li>\n</ul>', encoding="utf-8"
    )
    composed(root)
    found = fails(check(root))
    assert any("rule 7" in line and names[0] in line for line in found), found


# --- answer 4: languages ------------------------------------------------------------------------


def test_req044_a_language_state_page_carries_its_lang(tmp_path):
    """REQ-044: brief #2281 answer 4: a second language is a state, switched from the panel."""
    root = project(tmp_path)
    path = root / "docs/design/inventory.md"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "- State offline: yes", "- State offline: yes\n- State te: yes"
        ),
        encoding="utf-8",
    )
    resign(root)
    fixtures(root)
    folder = bodies(root)
    first = screen_id("bottom tab bar")
    (folder / f"{first}--te.html").write_text(
        body(f"{ids(root)[1]}--default.html").replace("Blue Ridge orders", "{{text.te_title}}"),
        encoding="utf-8",
    )
    out = composed(root)
    text = (out / f"{first}--te.html").read_text(encoding="utf-8")
    assert re.search(r'<html\b[^>]* lang="te"', text) and "ఈరోజు ఆర్డర్లు" in text
    panel = text.split("data-presenter", 1)[1].split("</aside>", 1)[0]
    assert f'href="{first}--te.html"' in panel
    assert re.search(r'<html\b[^>]* lang="en"', (out / f"{first}--default.html").read_text("utf-8"))


# --- answers 5 and 6: settings and edge cases ---------------------------------------------------


def test_req044_another_work_type_is_refused_naming_the_setting(tmp_path):
    """REQ-044: brief #2281 answer 5: only `mobile` and `web-app` compose."""
    root = project(tmp_path, "api-service", WEB)
    bodies(root)
    proc = compose(root)
    assert proc.returncode != 0
    assert "[delivery] work_type" in proc.stdout + proc.stderr
    assert "api-service" not in proc.stdout + proc.stderr


def test_req044_a_missing_body_reads_not_composed_and_keeps_the_shell_page(tmp_path):
    """REQ-044: brief #2281 answer 6: reported `not composed`, never passed."""
    root = project(tmp_path)
    fixtures(root)
    names = ids(root)
    bodies(root, skip=(names[3],))
    proc = compose(root)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert f"not composed: {names[3]}/default" in proc.stdout
    text = (root / V1 / f"{names[3]}--default.html").read_text(encoding="utf-8")
    assert "Blue Ridge orders" not in text and "phone-frame" in text


def test_req044_a_written_version_is_never_recomposed(tmp_path):
    """REQ-044: brief #2281 answer 6: a version with its pages (or signed off) is frozen."""
    root = project(tmp_path)
    fixtures(root)
    bodies(root)
    folder = composed(root)
    before = (folder / "index.html").read_bytes()
    proc = compose(root)
    assert proc.returncode != 0 and "rule 4" in proc.stdout + proc.stderr
    assert (folder / "index.html").read_bytes() == before


def test_req044_the_plain_prototype_command_is_unchanged_by_a_fixture_file(tmp_path):
    """REQ-044: brief #2281 answer 5: without `--compose` the version is written as before."""
    root = project(tmp_path)
    fixtures(root)
    proc = subprocess.run(  # nosec B603 - fixed argument list
        [sys.executable, str(DESIGN), "prototype", "--root", str(root)],
        capture_output=True,
        text=True,
        env=env(),
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert not (root / V1 / "screens").exists()
    assert not fails(check(root)), check(root).stdout
