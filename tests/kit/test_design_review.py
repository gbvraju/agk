"""Tests of the phone-size review of a prototype (REQ-044; SPEC-0037 rules 7 and 8, amendment 289;
brief #2282, ADR-0947).

The latest version of a mobile project, before it is signed off, fails a screen outside the phone
frame, a screen whose main content is only a list of plain links, a bottom tab without an icon and a
placeholder name; the screenshots add the review sizes (390 x 844 for a phone, 1280 and 390 for a
web app) in light and dark, reading `not run` with no browser or with `[design] render = false`; and
a recorded review below the bar of 9 of 12 leads to a new version, at most three rounds. Invented
data only, in `tmp_path`; files only, no network, no browser.
"""

from __future__ import annotations

import json
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import design_prototype_check  # noqa: E402
import design_render  # noqa: E402
import design_review  # noqa: E402
import design_signoff  # noqa: E402
import design_standard as ds  # noqa: E402
from test_design_mobile import HEAD, V1, check, env, fails, insert, project, prototype  # noqa: E402

DESIGN = KIT_ROOT / "scripts" / "agk" / "design.py"
RUBRIC = KIT_ROOT / "kit" / "templates" / "design-review.md"
SKILL = KIT_ROOT / "skills" / "design" / "SKILL.md"
PAGE = "bottom-sheet--default.html"
LINKS = '<ul><li><a href="index.html">Rides</a></li><li><a href="index.html">Wallet</a></li></ul>'


def main_only(page: Path, markup: str) -> None:
    """Replace the content of PAGE's `main` with its h1 and MARKUP."""
    text = page.read_text(encoding="utf-8")
    start = text.index("<main")
    start = text.index(">", start) + 1
    end = text.index("</main>")
    page.write_text(text[:start] + "\n<h1>Home</h1>\n" + markup + "\n" + text[end:], "utf-8")


def design(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(  # nosec B603 - fixed argument list
        [sys.executable, str(DESIGN), *args, "--root", str(root)],
        capture_output=True,
        text=True,
        env=env(),
        check=False,
    )


# --- answer 1: the phone checks, still taste-free -----------------------------------------------


def test_req044_the_kits_own_mobile_version_passes_the_look_checks(tmp_path):
    """REQ-044: brief #2282 answer 1 (the writer's output passes; red on main: no check)."""
    prototype(project(tmp_path))
    assert design_prototype_check.look_problems(tmp_path, "v1") == []
    assert not fails(check(tmp_path))


def test_req044_a_screen_of_only_plain_links_fails_and_its_fix_passes(tmp_path):
    """REQ-044: brief #2282 answers 1 and 8 (named by rule and screen, through check_design)."""
    folder = prototype(project(tmp_path))
    main_only(folder / PAGE, LINKS)
    line = f"rule 7: {V1}/bottom-sheet--default: the screen's main content is only plain links"
    assert design_prototype_check.look_problems(tmp_path, "v1") == [line]
    assert any(line in f for f in fails(check(tmp_path)))
    main_only(folder / PAGE, LINKS + '<p class="muted">Two rides this week.</p>')
    assert design_prototype_check.look_problems(tmp_path, "v1") == []


def test_req044_a_bottom_tab_without_an_icon_fails(tmp_path):
    """REQ-044: brief #2282 answers 1 and 8 (a tab bar without icons)."""
    folder = prototype(project(tmp_path))
    bar = '<nav class="tab-bar" aria-label="Sections"><a class="tab" href="index.html">{}</a></nav>'
    insert(folder / PAGE, bar.format("Rides"))
    assert design_prototype_check.look_problems(tmp_path, "v1") == [
        f"rule 7: {V1}/bottom-sheet--default: a tab of the bottom tab bar has no icon"
    ]
    icon = '<svg class="icon" aria-hidden="true"><use href="icons.svg#home"></use></svg>Rides'
    main_only(folder / PAGE, bar.format(icon))
    assert design_prototype_check.look_problems(tmp_path, "v1") == []


def test_req044_a_placeholder_name_fails_without_naming_it(tmp_path):
    """REQ-044: brief #2282 answers 1 and 8 (a placeholder name left in a screen)."""
    folder = prototype(project(tmp_path))
    insert(folder / PAGE, "<p>Welcome to Your App Name</p>")
    problems = design_prototype_check.look_problems(tmp_path, "v1")
    assert problems == [f"rule 7: {V1}/bottom-sheet--default: the screen holds a placeholder name"]
    assert "Your App Name" not in problems[0]


def test_req044_a_screen_outside_the_phone_frame_fails(tmp_path):
    """REQ-044: brief #2282 answer 1 (an unframed screen of the latest mobile version)."""
    folder = prototype(project(tmp_path))
    (folder / "agk-prototype.js").write_bytes(b"x")  # an old runtime: frame_problems skips it
    page = folder / PAGE
    page.write_text(page.read_text(encoding="utf-8").replace("phone-frame", "box"), "utf-8")
    assert design_prototype_check.look_problems(tmp_path, "v1") == [
        f"rule 7: {V1}/bottom-sheet--default: the screen is not inside the phone frame"
    ]


def test_req044_an_older_or_signed_off_version_is_not_failed_by_the_look_checks(tmp_path):
    """REQ-044: brief #2282 answer 6 (amendment 173's latest-version rule; a frozen version)."""
    folder = prototype(project(tmp_path))
    main_only(folder / PAGE, LINKS)
    row = (
        f"| design | v1 | {design_signoff.version_digest(tmp_path, 'v1')} | {HEAD} | 2026-12-02 "
        "| https://example.com/review/2 |\n"
    )
    signoffs = tmp_path / "docs/design/signoffs.md"
    signoffs.write_text(signoffs.read_text(encoding="utf-8") + row, encoding="utf-8")
    assert design_prototype_check.look_problems(tmp_path, "v1") == []
    prototype(tmp_path)  # v2 is now the latest; v1 is older
    assert design_prototype_check.look_problems(tmp_path, "v1") == []


def test_req044_a_web_app_version_keeps_todays_checks(tmp_path):
    """REQ-044: brief #2282 answer 5 (others keep today's checks)."""
    folder = prototype(project(tmp_path, "web-app"))
    main_only(folder / PAGE, LINKS)
    assert design_prototype_check.look_problems(tmp_path, "v1") == []


# --- answers 2 and 5: the review sizes ---------------------------------------------------------


def test_req044_the_review_sizes_follow_the_work_type():
    """REQ-044: brief #2282 answers 2 and 5 (mobile 390 x 844; web-app 1280 and 390)."""
    assert ds.review_sizes("mobile") == ((390, 844),)
    assert ds.review_sizes("web-app") == ((1280, ds.WEB_HEIGHT), (390, 844))
    assert ds.review_sizes("library") == ()
    assert ds.review_sizes(None) == ()


def review_record(root: Path) -> dict:
    return json.loads((root / V1 / "screenshots" / "review.json").read_text(encoding="utf-8"))


def test_req044_without_a_browser_every_review_shot_reads_not_run(tmp_path, monkeypatch):
    """REQ-044: brief #2282 answer 2 (the phone size in light and dark; never passed)."""
    prototype(project(tmp_path))
    monkeypatch.setattr(design_render, "find_browser", lambda: None)
    assert design_render.reflow(tmp_path, "v1") == 0
    record = review_record(tmp_path)
    assert record["review"] == "not run"
    pages = {e["page"] for e in record["entries"]}
    assert "index.html" in pages and PAGE in pages
    assert {(e["width"], e["height"], e["mode"]) for e in record["entries"]} == {
        (390, 844, "light"),
        (390, 844, "dark"),
    }
    assert {e["result"] for e in record["entries"]} == {"not run"}


def test_req044_render_false_skips_the_screenshots_and_reads_not_run(tmp_path, monkeypatch):
    """REQ-044: brief #2282 answer 5 (`[design] render = false`)."""
    prototype(project(tmp_path))
    agk = tmp_path / "agk.toml"
    agk.write_text(agk.read_text(encoding="utf-8") + "\n[design]\nrender = false\n", "utf-8")

    def refuse(*_args, **_kwargs):
        raise AssertionError("no screenshot with render = false")

    monkeypatch.setattr(design_render, "find_browser", lambda: "/example/browser")
    monkeypatch.setattr(design_render, "shoot", refuse)
    monkeypatch.setattr(design_render, "measure_phone", refuse)
    assert design_render.reflow(tmp_path, "v1") == 0
    assert {e["result"] for e in review_record(tmp_path)["entries"]} == {"not run"}


def test_req044_an_api_service_version_writes_no_review_shots(tmp_path, monkeypatch):
    """REQ-044: brief #2282 answer 5 (other work types keep today's screenshots)."""
    prototype(project(tmp_path, "api-service"))
    monkeypatch.setattr(design_render, "find_browser", lambda: None)
    assert design_render.reflow(tmp_path, "v1") == 0
    assert not (tmp_path / V1 / "screenshots" / "review.json").exists()


# --- answers 3, 4 and 7: the review and the hand-over -------------------------------------------


def test_req044_the_rubric_has_nine_items_scored_zero_to_two():
    """REQ-044: brief #2282 answer 3 (kit/templates/design-review.md); brief #2296 answer 5 added
    three items: of 18, the bar 13."""
    text = RUBRIC.read_text(encoding="utf-8")
    items = [ln for ln in text.splitlines() if ln[:2] in {f"{n}." for n in range(1, 10)}]
    assert len(items) == 9
    assert "0 to 2" in text and "of 18" in text and "at most five findings" in text
    assert design_review.BAR == 13 and design_review.TOP == 18 and design_review.MAX_ROUNDS == 3


def test_req044_a_new_version_reads_reviewed_not_run(tmp_path):
    """REQ-044: brief #2282 answer 7 (the README carries the review line from the start)."""
    folder = prototype(project(tmp_path))
    assert "reviewed: not run" in (folder / "README.md").read_text(encoding="utf-8").splitlines()
    assert design_review.reviewed(folder) == "not run"


def test_req044_a_review_below_the_bar_leads_to_a_new_version_and_stops_at_three(tmp_path):
    """REQ-044: brief #2282 answers 3 and 8 (a new version per round, at most three)."""
    project(tmp_path)
    prototype(tmp_path)
    assert design(tmp_path, "review", "--version", "v1", "--score", "7").returncode == 0
    assert design_review.reviewed(tmp_path / V1) == 7
    assert design_review.next_step(tmp_path).startswith("revise: write v2")
    prototype(tmp_path)
    design(tmp_path, "review", "--version", "v2", "--score", "8")
    assert design_review.next_step(tmp_path).startswith("revise: write v3")
    prototype(tmp_path)
    design(tmp_path, "review", "--version", "v3", "--score", "6")
    assert design_review.next_step(tmp_path).startswith("show v2:")
    proc = design(tmp_path, "review")
    assert proc.returncode == 0 and proc.stdout.startswith("show v2:"), proc.stdout


def test_req044_a_review_at_the_bar_or_not_run_shows_the_person(tmp_path):
    """REQ-044: brief #2282 answers 3 and 6 (a reviewer that cannot run reads not run)."""
    project(tmp_path)
    prototype(tmp_path)
    assert design_review.next_step(tmp_path).startswith("show v1: the review did not run")
    design(tmp_path, "review", "--version", "v1", "--score", "13")
    assert design_review.reviewed(tmp_path / V1) == 13
    assert design_review.next_step(tmp_path).startswith("show v1: reviewed 13/18")
    readme = tmp_path / V1 / "README.md"  # a line of 12 written before brief #2296
    readme.write_text(readme.read_text(encoding="utf-8").replace("13/18", "9/12"), "utf-8")
    assert design_review.next_step(tmp_path).startswith("show v1: reviewed 14/18")


@pytest.mark.parametrize("score", ["19", "-1", "nine"])
def test_req044_a_score_outside_the_rubric_is_refused(tmp_path, score):
    """REQ-044: brief #2282 answer 3 (scores 0 to 18 or not-run; the refusal names the flag)."""
    project(tmp_path)
    prototype(tmp_path)
    proc = design(tmp_path, "review", "--version", "v1", "--score", score)
    assert proc.returncode == 1 and "--score" in proc.stdout and score not in proc.stdout


def test_req044_the_skill_hands_over_only_with_a_review_line():
    """REQ-044: brief #2282 answers 4 and 7 (the class stays closed)."""
    text = SKILL.read_text(encoding="utf-8")
    for needle in (
        "design-review.md",
        "reviewed: <score>/18",
        "reviewed: not run",
        "review --version <version> --score <score>",
        "three phone screenshots",
        "13 of 18",
        "advice",
    ):
        assert needle in text, needle
