"""Tests of a person's inspirations becoming the design intent (brief #2181, ADR-0904; REQ-080).

The grill asks once, for a work type with screens, which app or site's feel the person likes
(`inspiration`, in `config/playbooks/web-app.toml` and `mobile.toml`), and not once a design is
signed off. The steward writes the answer to `docs/design/inspirations.md`, one `## ` section per
inspiration with `- Source:`, `- Liked:`, `- Patterns:` and `- Not taken:`
(`design_inspiration.py`, installed, imported by `check_design.py`). `design.py inventory` proposes
one screen per pattern of the record, its `- Inspiration:` naming the section, and `design.py
prototype` draws it from the standard's pattern library, which gains seven mobile patterns.
`check_design.py` refuses a malformed record naming its field, and a design version holding an
image or font file the record names, the `Source:` name in its pages, or an `external.txt` link to
the inspiration's own site. Invented data only (an invented ride app on example.com): no network,
no model.
"""

from __future__ import annotations

import re
import shutil
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = KIT_ROOT / "scripts" / "agk"
sys.path.insert(0, str(SCRIPTS))

import design_standard  # noqa: E402

GRILL = SCRIPTS / "grill.py"
DESIGN = SCRIPTS / "design.py"
CHECK = SCRIPTS / "check_design.py"
PLAYBOOKS = KIT_ROOT / "config" / "playbooks"
SIGNOFFS_TEMPLATE = KIT_ROOT / "kit" / "templates" / "design-signoffs.md"
RECORD = "docs/design/inspirations.md"
HEAD = "0123456789abcdef0123456789abcdef01234567"
BRAND = "Zipride"  # an invented ride app
SITE = "https://zipride.example.com"
NA = "n/a: the invented product has no such state"

REQUIREMENTS = """# Requirements

### REQ-101 — A rider books a ride and follows it

- Acceptance: AC1 a rider sees the car on a map and its arrival time
- Status: planned
"""

RIDE = f"""# Design inspirations

## {BRAND}

- Source: {BRAND} — {SITE}
- Liked: the map fills the screen and the trip sits in a sheet at the bottom; the car's arrival time
  is always in view
- Patterns: map-with-bottom-sheet, live-status
- Not taken: logos, artwork, text, brand names, markup, {BRAND.lower()}-logo.png
"""

NEW_PATTERNS = (
    "map with bottom sheet",
    "live status",
    "list and detail",
    "booking steps",
    "chat",
    "feed",
    "checkout and payment",
)


def put(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def call(script: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def grill_ids(root: Path, kind: str) -> list[str]:
    proc = call(GRILL, "questions", "--root", str(root), "--depth", "light", "--playbook", kind)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return [
        ln.split()[0] for ln in proc.stdout.splitlines() if re.match(r"^\S+ (\(critical\)|-) ", ln)
    ]


def playbooks(root: Path) -> Path:
    folder = root / "config" / "playbooks"
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("default", "web-app", "mobile", "api-service"):
        shutil.copyfile(PLAYBOOKS / f"{name}.toml", folder / f"{name}.toml")
    put(root, "docs/runs/2026-11-01-example.md", "# a run record\n")
    return root


def signoff(root: Path, row: str) -> None:
    path = root / "docs/design/signoffs.md"
    if not path.is_file():
        put(root, "docs/design/signoffs.md", SIGNOFFS_TEMPLATE.read_text(encoding="utf-8"))
    path.write_text(path.read_text(encoding="utf-8") + row, encoding="utf-8")


def inventory(root: Path) -> str:
    put(root, "docs/requirements.md", REQUIREMENTS)
    proc = call(DESIGN, "inventory", "--root", str(root))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return (root / "docs/design/inventory.md").read_text(encoding="utf-8")


def screen_sections(text: str) -> dict[str, dict[str, str]]:
    part = text.split("\n## Screens\n", 1)[1]
    found: dict[str, dict[str, str]] = {}
    current = None
    for line in part.splitlines():
        if line.startswith("### "):
            current = found.setdefault(line[4:].strip(), {})
        elif current is not None and (m := re.match(r"^- ([^:]+):\s*(.*)$", line)):
            current[m.group(1)] = m.group(2)
    return found


def filled(text: str) -> str:
    """The skeleton with every slot filled as a person would, from invented answers."""
    text = text.replace("- Screens:\n", "- Screens: map-with-bottom-sheet, live-status\n")
    text = text.replace("- Flow:\n", "- Flow: Riding\n").replace(
        "- Links to:\n", "- Links to: none\n"
    )
    text = text.replace("- State default:\n", "- State default: yes\n")
    return re.sub(r"(?m)^- State ([a-z-]+):$", f"- State \\1: {NA}", text)


def check(root: Path) -> subprocess.CompletedProcess[str]:
    return call(CHECK, "--root", str(root))


def prototype(root: Path) -> Path:
    """The ride app from the record to a written prototype version, its inventory signed off."""
    put(root, RECORD, RIDE)
    put(root, "docs/design/inventory.md", filled(inventory(root)))
    import design_signoff

    digest = design_signoff.inventory_digest(root)
    signoff(root, f"| inventory | - | {digest} | {HEAD} | 2026-11-02 | https://example.com/r/1 |\n")
    proc = call(DESIGN, "prototype", "--root", str(root))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return root / "docs/design/prototype/v1"


# --- the question (answer 1, answer 6) ----------------------------------------------------------


@pytest.mark.parametrize("kind", ["web-app", "mobile"])
def test_ac1_a_work_type_with_screens_asks_for_an_inspiration_once(tmp_path, kind):
    """REQ-080 AC1: brief #2181 answers 1 and 6 (`web-app` and `mobile` ask, once)."""
    ids = grill_ids(playbooks(tmp_path), kind)
    assert ids.count("inspiration") == 1 and ids[-1] == "success"
    text = (PLAYBOOKS / f"{kind}.toml").read_text(encoding="utf-8")
    assert (
        "Is there an app or site whose feel you like, and what do you like about it?" in text
    )


def test_ac1_a_work_type_without_screens_skips_the_question(tmp_path):
    """REQ-080 AC1: brief #2181 answer 6 (a work type with no screens never asks)."""
    assert "inspiration" not in grill_ids(playbooks(tmp_path), "api-service")


def test_ac1_a_project_with_a_signed_off_design_skips_the_question(tmp_path):
    """REQ-080 AC1: brief #2181 answer 6 (an adopted project asks only with no design signed)."""
    root = playbooks(tmp_path)
    signoff(root, f"| design | v1 | {'a' * 64} | {HEAD} | 2026-11-02 | https://example.com/r/2 |\n")
    assert "inspiration" not in grill_ids(root, "mobile")


def test_ac1_a_none_answer_writes_no_record_and_proposes_no_screen(tmp_path):
    """REQ-080 AC1: brief #2181 answer 1 (an answer of none is kept as none)."""
    root = playbooks(tmp_path)
    answers = put(root, "docs/discovery/answers.json", '{"answers": [], "grill": []}\n')
    words = put(root, "words.txt", "none\n")
    proc = call(
        GRILL,
        "record",
        "--root",
        str(root),
        "--answers",
        str(answers),
        "--id",
        "inspiration",
        "--stated",
        str(words),
        "--playbook",
        "mobile",
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert '"claim": "none"' in answers.read_text(encoding="utf-8")
    assert not (root / RECORD).exists()
    assert screen_sections(inventory(root)) == {}


# --- the record and the inventory (answers 2 and 3) ---------------------------------------------


def test_ac5_a_ride_app_inspiration_proposes_its_patterns_as_screens(tmp_path):
    """REQ-080 AC5: brief #2181 answer 3 (red on main: no record is read)."""
    put(tmp_path, RECORD, RIDE)
    found = screen_sections(inventory(tmp_path))
    assert list(found) == ["map-with-bottom-sheet", "live-status"]
    assert found["map-with-bottom-sheet"]["Pattern"] == "map with bottom sheet"
    assert found["live-status"]["Pattern"] == "live status"
    assert {s["Inspiration"] for s in found.values()} == {"inspiration 1"}
    assert found["live-status"]["Flow"] == "" and found["live-status"]["State default"] == ""


@pytest.mark.parametrize(
    ("old", "new", "field"),
    [
        ("- Liked: the map", "- Kind: the map", "Liked"),
        ("- Source: ", "- Source:\n- Origin: ", "Source"),
        ("map-with-bottom-sheet, live-status", "zz-floating-orbs", "Patterns"),
        ("- Not taken: logos", "- Not taken:\n- Other: logos", "Not taken"),
    ],
)
def test_ac5_a_malformed_record_section_is_refused_naming_its_field(tmp_path, old, new, field):
    """REQ-080 AC5: brief #2181 answer 9 (named by its field, never its value)."""
    put(tmp_path, RECORD, RIDE.replace(old, new, 1))
    proc = check(tmp_path)
    out = proc.stdout + proc.stderr
    assert proc.returncode == 1, out
    assert f"FAIL design: rule 3: {RECORD}: inspiration 1: " in out and field in out, out
    assert BRAND not in out and "zz-floating-orbs" not in out


def test_ac5_a_pattern_to_ask_is_kept_in_words_and_proposes_no_screen(tmp_path):
    """REQ-080 AC5: brief #2181 answer 4 (no known pattern: the closest is asked, never guessed)."""
    text = RIDE.replace(
        "map-with-bottom-sheet, live-status", "ask: the closest pattern to its swiping cards"
    )
    put(tmp_path, RECORD, text)
    assert screen_sections(inventory(tmp_path)) == {}
    proc = check(tmp_path)
    assert "design: inspiration 1: ask the person for the closest pattern" in proc.stdout


# --- the standard's mobile patterns (answer 4) --------------------------------------------------


def test_ac5_the_standard_names_the_mobile_patterns_with_their_seven_states():
    """REQ-080 AC5: brief #2181 answer 4 (seven named mobile patterns in the library)."""
    assert design_standard.PATTERNS[-len(NEW_PATTERNS) :] == NEW_PATTERNS
    import design_prototype

    library = design_prototype.patterns()
    for name in NEW_PATTERNS:
        assert tuple(library[name]) == design_standard.STATES, name


# --- nothing copied (answer 5) ------------------------------------------------------------------


def test_ac5_the_ride_app_reaches_the_prototype_and_nothing_of_it_is_copied(tmp_path):
    """REQ-080 AC5: brief #2181 answer 8 (vision to prototype: its patterns, none of its names)."""
    folder = prototype(tmp_path)
    pages = sorted(p.name for p in folder.glob("*.html"))
    assert "map-with-bottom-sheet--default.html" in pages and "live-status--default.html" in pages
    text = (folder / "map-with-bottom-sheet--default.html").read_text(encoding="utf-8")
    assert 'class="map-sheet' in text
    for path in folder.rglob("*"):
        if path.is_file():
            body = path.read_bytes().decode("utf-8", "replace")
            assert BRAND.lower() not in body.lower(), path.name
            assert "zipride.example.com" not in body, path.name
    proc = check(tmp_path)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_ac5_a_brand_name_from_source_in_a_page_fails(tmp_path):
    """REQ-080 AC5: brief #2181 answer 5 (the `Source:` name in screen text)."""
    folder = prototype(tmp_path)
    page = folder / "live-status--default.html"
    page.write_text(page.read_text(encoding="utf-8").replace("</h1>", f" {BRAND}</h1>", 1))
    proc = check(tmp_path)
    out = proc.stdout + proc.stderr
    assert proc.returncode == 1
    assert "docs/design/prototype/v1: a page holds the name of inspiration 1" in out, out
    assert BRAND not in out


def test_ac5_a_file_the_record_names_in_a_version_fails(tmp_path):
    """REQ-080 AC5: brief #2181 answer 5 (an image or font file named in an inspiration)."""
    folder = prototype(tmp_path)
    (folder / f"{BRAND.lower()}-logo.png").write_bytes(b"\x89PNG\r\n")
    out = check(tmp_path).stdout
    assert "docs/design/prototype/v1: a file is named in inspiration 1" in out, out
    assert BRAND.lower() not in out


def test_ac5_an_external_link_to_the_inspiration_s_site_fails(tmp_path):
    """REQ-080 AC5: brief #2181 answer 5 (an `external.txt` link to its own site)."""
    put(tmp_path, RECORD, RIDE)
    put(tmp_path, "docs/design/imported/i1/external.txt", f"{SITE}/fonts/brand.woff2\n")
    import design_inspiration

    found = design_inspiration.copy_problems(tmp_path)
    assert found == [
        "rule 15: docs/design/imported/i1: external.txt links to the site of inspiration 1"
    ]
