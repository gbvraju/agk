"""Tests of the mobile prototype (REQ-080 AC5; SPEC-0037 rules 4, 6 and 8; brief #2183, ADR-0905).

With `[delivery] work_type = "mobile"` the prototype writer marks each page `data-platform="mobile"`
(the standard's phone rules: touch targets of 48 px, the safe areas, the bottom tab bar), the
renderer opens each page in a phone frame at the three phone sizes of `design_standard.PHONE_SIZES`
in light and dark, and `check_design.py` fails a control smaller than 44 x 44 CSS px at the iOS
size or 48 x 48 at the Android sizes, more than five bottom tabs, and content the renderer measured
under a safe area. Any other work type keeps today's prototype at the web breakpoints. Invented
data only, in `tmp_path`; files only, no network; the one browser test runs only where a headless
browser is found and opens files only, offline.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))

import design_prototype_check  # noqa: E402
import design_render  # noqa: E402
import design_signoff  # noqa: E402
import design_standard as ds  # noqa: E402

DESIGN = KIT_ROOT / "scripts" / "agk" / "design.py"
CHECK = KIT_ROOT / "scripts" / "agk" / "check_design.py"
SIGNOFFS_TEMPLATE = KIT_ROOT / "kit" / "templates" / "design-signoffs.md"
PATTERNS = KIT_ROOT / "kit" / "templates" / "design-patterns.md"
STANDARD_CSS = KIT_ROOT / "kit" / "templates" / "design-standard.css"
HEAD = "0123456789abcdef0123456789abcdef01234567"
V1 = "docs/design/prototype/v1"
MOBILE = (
    "bottom tab bar",
    "top app bar with back",
    "bottom sheet",
    "floating action",
    "pull to refresh",
    "list and detail",
    "offline banner",
)
TEN = (
    "status",
    "real-world",
    "control",
    "consistency",
    "error-prevention",
    "recognition",
    "flexibility",
    "minimal",
    "error-recovery",
    "help",
)
REQUIREMENTS = """# Requirements

### REQ-001 — A rider books a class from a phone

- Acceptance: AC1 a rider opens the timetable; AC2 a rider books a class
- Status: planned
"""


def screen_id(pattern: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", pattern).strip("-")


def inventory(patterns: tuple[str, ...]) -> str:
    ids = [screen_id(p) for p in patterns]
    states = "".join(f"- State {s}: yes\n" for s in (*ds.STATES, "offline"))
    blocks = []
    for number, (pattern, sid) in enumerate(zip(patterns, ids, strict=True)):
        following = ids[(number + 1) % len(ids)]
        blocks.append(
            f"### {sid}\n\n- Flow: Booking\n- Pattern: {pattern}\n- Links to: {following}\n{states}"
        )
    return (
        "# Design inventory\n\nThe screens and states of the product.\n\n## Requirements\n\n"
        "### REQ-001 — A rider books a class from a phone\n\n- Specs: SPEC-0001\n"
        f"- Screens: {', '.join(ids)}\n\n## Screens\n\n" + "\n".join(blocks)
    )


def put(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def env() -> dict[str, str]:
    keep = {k: v for k, v in os.environ.items() if not k.startswith(("AGK_", "GIT_"))}
    return {**keep, "PYTHONDONTWRITEBYTECODE": "1"}


def project(root: Path, work_type: str = "mobile", patterns: tuple[str, ...] = MOBILE) -> Path:
    put(root, "docs/requirements.md", REQUIREMENTS)
    put(root, "docs/design/inventory.md", inventory(patterns))
    put(root, "agk.toml", f'[delivery]\nwork_type = "{work_type}"\n')
    shipped = KIT_ROOT / "config" / "playbooks" / f"{work_type}.toml"
    put(root, f"config/playbooks/{work_type}.toml", shipped.read_text(encoding="utf-8"))
    row = (
        f"| inventory | - | {design_signoff.inventory_digest(root)} | {HEAD} | 2026-11-29 "
        "| https://example.com/review/1 |\n"
    )
    put(root, "docs/design/signoffs.md", SIGNOFFS_TEMPLATE.read_text(encoding="utf-8") + row)
    lines = "\n".join(f"- {h}: pass" for h in TEN)
    body = "\n\n".join(f"### {screen_id(p)}\n\n{lines}" for p in patterns)
    put(root, "docs/design/usability.md", f"# Usability\n\n## v1\n\n{body}\n")
    return root


def prototype(root: Path) -> Path:
    proc = subprocess.run(  # nosec B603 - fixed argument list
        [sys.executable, str(DESIGN), "prototype", "--root", str(root)],
        capture_output=True,
        text=True,
        env=env(),
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return root / V1


def check(root: Path) -> subprocess.CompletedProcess:
    return subprocess.run(  # nosec B603 - fixed argument list
        [sys.executable, str(CHECK), "--root", str(root)],
        capture_output=True,
        text=True,
        env=env(),
        check=False,
    )


def fails(proc: subprocess.CompletedProcess) -> list[str]:
    return [ln for ln in proc.stdout.splitlines() if ln.startswith("FAIL ")]


def insert(page: Path, markup: str) -> None:
    text = page.read_text(encoding="utf-8")
    page.write_text(text.replace("</main>", f"{markup}\n</main>", 1), encoding="utf-8")


def reflow_without_browser(root: Path, monkeypatch) -> list[dict]:
    monkeypatch.setattr(design_render, "find_browser", lambda: None)
    assert design_render.reflow(root, "v1") == 0
    data = json.loads((root / V1 / "screenshots" / "reflow.json").read_text(encoding="utf-8"))
    return data["entries"]


# --- answer 1: the phone sizes ------------------------------------------------------------------


def test_ac5_the_phone_sizes_are_three_in_light_and_dark_and_web_keeps_the_breakpoints():
    """REQ-080 AC5: brief #2183 answer 1 (360 x 800, 412 x 915 and 393 x 852; web unchanged)."""
    assert ds.PHONE_SIZES == ((360, 800, "android"), (412, 915, "android"), (393, 852, "ios"))
    assert ds.TOUCH_MIN == {"ios": 44, "android": 48}
    assert ds.MAX_BOTTOM_TABS == 5
    assert ds.sizes("mobile") == ds.PHONE_SIZES
    for work_type in ("web-app", None, "service"):
        assert [w for w, _, _ in ds.sizes(work_type)] == list(ds.BREAKPOINTS)


def test_ac5_a_mobile_prototype_writes_phone_pages_and_reflows_at_the_phone_sizes(
    tmp_path, monkeypatch
):
    """REQ-080 AC5: brief #2183 answers 1 and 8 (red on main: web widths only)."""
    folder = prototype(project(tmp_path))
    pages = design_render.pages(folder)
    assert pages
    for name in pages:
        assert 'data-platform="mobile"' in (folder / name).read_text(encoding="utf-8"), name
    entries = reflow_without_browser(tmp_path, monkeypatch)
    sizes = {(e["breakpoint"], e["height"], e["mode"]) for e in entries}
    assert sizes == {(w, h, m) for w, h, _ in ds.PHONE_SIZES for m in ("light", "dark")}
    assert {e["result"] for e in entries} == {"not run"}
    assert {e["touch"] for e in entries} == {"not run"}
    assert {e["safe-area"] for e in entries} == {"not run"}
    assert len(entries) == len(pages) * 6
    assert design_prototype_check.reflow_not_run(tmp_path, "v1")


def test_ac5_a_web_app_prototype_is_unchanged(tmp_path, monkeypatch):
    """REQ-080 AC5: brief #2183 answers 5 and 8 (any other work type: today's prototype)."""
    folder = prototype(project(tmp_path, "web-app", ("list with filter and sort", "detail")))
    for name in design_render.pages(folder):
        assert "data-platform" not in (folder / name).read_text(encoding="utf-8"), name
    entries = reflow_without_browser(tmp_path, monkeypatch)
    assert {e["breakpoint"] for e in entries} == set(ds.BREAKPOINTS)
    assert all(set(e) == {"page", "breakpoint", "mode", "result"} for e in entries)
    assert design_prototype_check.mobile_problems(tmp_path, "v1") == []


# --- answer 3: the mobile patterns --------------------------------------------------------------


def test_ac5_the_mobile_patterns_are_in_the_standard_and_its_library():
    """REQ-080 AC5: brief #2183 answer 3 (seven mobile patterns; a tab bar of at most five)."""
    assert set(MOBILE) <= set(ds.PATTERNS)
    assert ds.MOBILE_PATTERNS == MOBILE
    text = PATTERNS.read_text(encoding="utf-8")
    tab_bar = text.split("## bottom tab bar\n", 1)[1].split("\n## ", 1)[0]
    for block in re.findall(r"```html\n(.*?)```", tab_bar, re.S):
        bars = re.findall(r'<nav class="tab-bar"[^>]*>(.*?)</nav>', block, re.S)
        for bar in bars:
            assert 1 <= bar.count('class="tab"') <= ds.MAX_BOTTOM_TABS
    css = STANDARD_CSS.read_text(encoding="utf-8")
    assert '[data-platform="mobile"]' in css
    assert "min-height: 48px" in css and "min-width: 48px" in css


# --- answers 4 and 7: the checks, and the kit's own patterns pass -------------------------------


def test_ac5_the_kits_mobile_patterns_pass_the_mobile_checks(tmp_path):
    """REQ-080 AC5: brief #2183 answer 7 (every mobile pattern passes the touch and tab checks)."""
    prototype(project(tmp_path))
    assert design_prototype_check.mobile_problems(tmp_path, "v1") == []
    proc = check(tmp_path)
    assert fails(proc) == [], proc.stdout


@pytest.mark.parametrize(
    ("markup", "message"),
    [
        (
            '<button type="button" class="button" style="width: 30px; height: 30px; '
            'min-width: 30px; min-height: 30px">Go</button>',
            "a control is smaller than 44 x 44 CSS px at the iOS size",
        ),
        (
            '<button type="button" style="height: 46px; min-height: 46px">Go</button>',
            "a control is smaller than 48 x 48 CSS px at the Android sizes",
        ),
        (
            '<a class="nav-link" href="index.html" style="min-height: 1.5rem">Home</a>',
            "a control is smaller than 44 x 44 CSS px at the iOS size",
        ),
    ],
)
def test_ac5_a_small_control_fails_naming_the_screen(tmp_path, markup, message):
    """REQ-080 AC5: brief #2183 answers 4 and 8 (a 30 px button fails naming the screen)."""
    folder = prototype(project(tmp_path))
    insert(folder / "bottom-sheet--default.html", markup)
    proc = check(tmp_path)
    assert f"FAIL design: rule 7: {V1}/bottom-sheet--default: {message}" in proc.stdout
    assert proc.returncode == 1
    assert "30px" not in proc.stdout and "46" not in proc.stdout and "1.5rem" not in proc.stdout


def test_ac5_an_inline_text_link_is_not_a_touch_target(tmp_path):
    """REQ-080 AC5: brief #2183 answer 4 (WCAG 2.5.8's inline exception: a link in a sentence)."""
    folder = prototype(project(tmp_path))
    insert(folder / "bottom-sheet--default.html", '<p>See <a href="index.html">all flows</a>.</p>')
    assert design_prototype_check.mobile_problems(tmp_path, "v1") == []


def test_ac5_six_bottom_tabs_fail_and_five_pass(tmp_path):
    """REQ-080 AC5: brief #2183 answers 4 and 8 (more than five bottom tabs fail)."""
    folder = prototype(project(tmp_path))

    def bar(n: int) -> str:
        tabs = "".join(f'<a class="tab" href="index.html">Tab {i}</a>' for i in range(n))
        return f'<nav class="tab-bar" aria-label="Sections">{tabs}</nav>'

    insert(folder / "bottom-sheet--default.html", bar(5))
    assert design_prototype_check.mobile_problems(tmp_path, "v1") == []
    insert(folder / "bottom-sheet--empty.html", bar(6))
    assert design_prototype_check.mobile_problems(tmp_path, "v1") == [
        f"rule 7: {V1}/bottom-sheet--empty: the bottom tab bar has more than five tabs"
    ]


def test_ac5_a_page_with_no_bottom_tabs_passes(tmp_path):
    """REQ-080 AC5: brief #2183 answer 6 (a page with no bottom tabs passes)."""
    folder = prototype(project(tmp_path, patterns=("bottom sheet",)))
    assert "tab-bar" not in (folder / "bottom-sheet--default.html").read_text(encoding="utf-8")
    assert design_prototype_check.mobile_problems(tmp_path, "v1") == []


def test_ac5_a_page_without_the_phone_mark_in_a_mobile_version_fails(tmp_path):
    """REQ-080 AC5: brief #2183 answer 2 (every page of a mobile version is a phone page)."""
    folder = prototype(project(tmp_path))
    page = folder / "bottom-sheet--default.html"
    page.write_text(
        page.read_text(encoding="utf-8").replace(' data-platform="mobile"', ""), encoding="utf-8"
    )
    assert design_prototype_check.mobile_problems(tmp_path, "v1") == [
        f"rule 7: {V1}/bottom-sheet--default: the page is not a phone page of the mobile version"
    ]


def test_ac5_a_mobile_project_with_a_web_form_version_reads_information(tmp_path):
    """REQ-080 AC5: brief #2183 answer 5 (a version written before this change is not failed)."""
    project(tmp_path, "web-app", MOBILE)
    prototype(tmp_path)
    put(tmp_path, "agk.toml", '[delivery]\nwork_type = "mobile"\n')
    put(
        tmp_path,
        "config/playbooks/mobile.toml",
        (KIT_ROOT / "config" / "playbooks" / "mobile.toml").read_text(encoding="utf-8"),
    )
    proc = check(tmp_path)
    assert fails(proc) == [], proc.stdout
    assert "design: v1 predates the phone frame; write a new version for phone sizes" in proc.stdout


@pytest.mark.parametrize(
    ("key", "value", "message"),
    [
        ("touch", "small", "a control is smaller than the touch size at 393 x 852"),
        ("safe-area", "under", "content sits under a safe area at 393 x 852"),
    ],
)
def test_ac5_a_measured_small_target_or_safe_area_fails(tmp_path, monkeypatch, key, value, message):
    """REQ-080 AC5: brief #2183 answers 2 and 4 (the frame's measurement, read by the check)."""
    prototype(project(tmp_path))
    entries = reflow_without_browser(tmp_path, monkeypatch)
    for entry in entries:
        entry.update({"result": "ok", "touch": "ok", "safe-area": "ok"})
    ios = next(e for e in entries if e["breakpoint"] == 393)
    ios[key] = value
    record = tmp_path / V1 / "screenshots" / "reflow.json"
    record.write_text(json.dumps({"version": "v1", "entries": entries}), encoding="utf-8")
    page = ios["page"][:-5]
    proc = check(tmp_path)
    assert f"FAIL design: rule 8: v1/{page}: {message}" in proc.stdout
    assert proc.returncode == 1


@pytest.mark.skipif(design_render.find_browser() is None, reason="no headless browser")
def test_ac5_every_mobile_pattern_measures_ok_in_the_frame(tmp_path):
    """REQ-080 AC5: brief #2183 answer 7 (rendered in the frame at the three sizes: all ok)."""
    prototype(project(tmp_path, patterns=MOBILE))
    folder = tmp_path / V1
    # A wrapper adds `--no-sandbox`, as tests/kit_dev/test_design_offline_browser.py does: a root
    # or CI machine cannot start Chromium's sandbox, which changes no layout; the kit never adds it.
    browser_path = tmp_path / "browser"
    browser_path.write_text(
        f'#!/bin/sh\nexec "{design_render.find_browser()}" --no-sandbox "$@" 2>/dev/null\n',
        encoding="utf-8",
    )
    browser_path.chmod(0o755)
    browser = str(browser_path)
    for name in [f"{screen_id(p)}--default.html" for p in MOBILE]:
        for width, height, _platform in ds.PHONE_SIZES:
            found = design_render.measure_phone(browser, folder / name, width, height)
            assert found == {"result": "ok", "touch": "ok", "safe-area": "ok"}, (name, width)
    shot = tmp_path / "shot.png"
    design_render.shoot(browser, folder / "bottom-tab-bar--default.html", 393, "light", shot, 852)
    width, height, _, _ = design_render.decode_png(shot)
    assert width > 393 and height > 852  # the frame around the screen
    shutil.rmtree(folder / "screenshots", ignore_errors=True)
