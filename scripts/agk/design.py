# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""agk design: the writer of `/agk:design`, its screenshots and the inventory skeleton.

Usage:
    python3 design.py prototype [--palette NAME] [--compose] [--root DIR]
    python3 design.py screenshots --folder FOLDER [--root DIR]
    python3 design.py screenshots --version v<n> [--root DIR]
    python3 design.py inventory [--root DIR]
    python3 design.py import <folder> [--root DIR]
    python3 design.py theme [--palette NAME] [--root DIR]
    python3 design.py palettes [--root DIR]
    python3 design.py write ...   (refused: SPEC-0037 rule 12)

Kit-only (never installed). `prototype` writes the next version folder
`docs/design/prototype/v<n>/` from the standard, the theme and the agreed inventory
(`design_prototype.py`, SPEC-0037 rules 4 to 6 and 12); it refuses an inventory whose digest has no
`inventory` row in `docs/design/signoffs.md`. `prototype --compose` (brief #2281, ADR-0946) writes
the newest version folder that holds only `screens/`, wrapping each screen body the design session
composed from the pattern library into the kit's page shell, for `mobile` and `web-app` only.
`write` no longer writes a mockup folder: it refuses,
`rule 12: a new mockup folder is not written; use /agk:design prototype`, and writes nothing; the
existing folders of `docs/design/mockups/` are only read and checked. `screenshots` takes four
pictures (360 and 1280 px wide, light and dark) of an existing mockup folder with a headless
browser found on PATH and runs nothing else; with none it says so and succeeds (SPEC-0029 rule 6).
`screenshots --version v<n>` (SPEC-0037 rule 8, `design_render.py`) opens each page of a prototype
version, offline, at each breakpoint of the standard in light and dark, and writes one screenshot
of each and `screenshots/reflow.json` (`ok` or `sideways`); with no browser it says
`design: no headless browser found; reflow not run`, writes every entry as `not run` and succeeds.
`import <folder>` (SPEC-0037 rule 15 as amendment 161 item 1 proposes, `design_import.py`) copies a
customer's prototype byte for byte into the next imported version `docs/design/imported/i<n>/files/`
with its `manifest.json` and `external.txt`, and refuses a symbolic link, a source inside
`docs/design/` and an empty folder, copying nothing; it reads files only and opens no page. When the
new version has exactly one HTML page and that page holds a `<script` element, it prints one line
`notice: i<n> has one page drawn by script; ...` pointing at the planning guide's step 0, and still
succeeds (brief #1204, ADR-0511).
`theme` (brief #1840, ADR-0770) writes `docs/design/theme.md` from the template, its brand record
and accent filled from the discovery brand answer by `design_brand.py`, its Evidence line naming the
newest kit version, else the newest imported version; it needs no `inventory` row, so the import
path holds a theme before any inventory. It refuses an existing theme (rule 2) and a project with no
version (rule 7), writing nothing, and prints each `ask the person:` line for the person.
`inventory` writes the skeleton of `docs/design/inventory.md` from
`kit/templates/design-inventory.md` (SPEC-0037 rule 3): one section for each requirement of
`docs/requirements.md`, its `- Specs:` filled from the `Requirements:` lines of `docs/specs/*.md`
(`none` when no spec names it), every other slot empty, and an empty `## Screens` part; a kit
requirement (REQ-001 to REQ-099) reads `- Screens: no screen: a rule of the kit` instead of an empty
slot. On an existing inventory it keeps every line and only appends, at the end of the Requirements
part and in number order, a section for each requirement that has none, printing `added REQ-<n>`
for each; it never removes or rewrites a section, refuses a file with no Requirements part and
never fills a project requirement's slot (brief #1185, ADR-0504). On the path from an idea (no
product requirement, REQ-101 up, and an Accepted `docs/adr/<n>-project-charter.md`) a new skeleton
also holds one `### M<n> — <milestone>` section for each milestone of the newest Accepted charter,
its `- Sources:` naming the charter and each discovery document whose `Screens` is `yes` or `open`
and its Screens slot empty; a charter with no Milestones item is refused naming `docs/adr/`
(amendment 217, brief #1756). On the path from a customer's prototype (no product requirement and
an imported version) a new skeleton also holds, in its Screens part, one `### <page slug>` section
per page of the newest imported version's `manifest.json`, its `- Sources:` naming the page's file
and every other slot empty (amendment 219, brief #1779). With `docs/design/inspirations.md` a new
skeleton also holds one screen per pattern of that record, its `- Pattern:` filled and its
`- Inspiration: inspiration <n>` naming the section it follows, every other slot empty; a malformed
record is refused naming its field, writing nothing (brief #2181, ADR-0904). Messages name the
rule, never a value. No network and no model; `check_design.py` checks what `prototype` and
`inventory` made. A version's `screenshots/` folder is
written only by `design.py screenshots`, never by hand.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess  # nosec B404 - a fixed argument list, no shell
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import design_brand
import design_import
import design_inspiration
import design_inventory
import design_prototype
import design_prototype_check
import design_signoff
import design_standard
from common import PROJECT_FIRST_REQ, CheckError, parse_requirements
from intake import section
from playbook import charter_items

KIT = Path(__file__).resolve().parents[2]
TEMPLATES = KIT / "kit" / "templates"
USAGE = (
    "usage: design.py prototype [--compose] | screenshots --folder FOLDER"
    " | screenshots --version v<n> | inventory | import <folder> | theme | palettes"
    " | brand [--logo-file FILE] | brand --choose --logo L --pairing N --voice V --look K --said S"
    " | review [--version v<n> --score N|not-run]"
    "  [--root DIR] [--palette NAME]"
)
COMMANDS = (
    "prototype",
    "write",
    "screenshots",
    "inventory",
    "import",
    "theme",
    "palettes",
    "review",
    "brand",
)
WRITE_REFUSAL = "rule 12: a new mockup folder is not written; use /agk:design prototype"
FLAGS = (
    "--root",
    "--name",
    "--date",
    "--theme-file",
    "--folder",
    "--version",
    "--palette",
    "--score",
    "--logo-file",
    "--logo",
    "--pairing",
    "--voice",
    "--look",
    "--said",
)
FOLDER = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9][a-z0-9-]*$")
MOCKUPS = "docs/design/mockups"
THEME = "docs/design/theme.md"
INVENTORY = "docs/design/inventory.md"
REQUIREMENTS = "docs/requirements.md"
KIT_NO_SCREEN = "no screen: a rule of the kit"
SPEC_FILE = re.compile(r"^(\d{4})-[^/]*\.md$")
SPEC_REQS = re.compile(r"(?m)^- Requirements:\s*(.*?)\s*$")
REQ = re.compile(r"\bREQ-\d{3}\b")
CHARTER = re.compile(r"^(\d{4})-project-charter\.md$")
MILESTONE = re.compile(r"^[-*]\s+(?:M(\d+):\s*)?(.*)$")
BROWSERS = ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "chrome")
SHOTS = (("360", 800), ("1280", 800))
# In Blink 0 is dark and 1 is light (measured on Chromium); both are passed so a shot never
# depends on the machine's own setting.
# The offline flags of every browser call that opens a `file:` page (brief #1828, ADR-0762): no
# host resolved and no proxy used, so no request leaves the machine, whatever proxy the machine has.
OFFLINE = (
    "--headless",
    "--disable-gpu",
    "--host-resolver-rules=MAP * ~NOTFOUND",
    "--no-proxy-server",
)
SCHEME = {
    "dark": "--blink-settings=preferredColorScheme=0",
    "light": "--blink-settings=preferredColorScheme=1",
}
# Why a found browser failed, from a closed list matched on its stderr (brief #1876, ADR-0779);
# the clause never holds the browser's text. The kit never adds `--no-sandbox`.
BROWSER_TIMEOUT = 120
BROWSER_LOG = "AGK_DESIGN_BROWSER_LOG"
GUIDE = 'see "Design screenshots and comparison" in docs/guides/reference.md'
SANDBOX = ("No usable sandbox", "Failed to move to new namespace", "SUID sandbox helper binary")
CAUSES = (
    (SANDBOX, f"the browser could not start its sandbox ({GUIDE})"),
    (
        ("Running as root without --no-sandbox",),
        f"the browser does not start its sandbox as root ({GUIDE})",
    ),
)


class BrowserFailed(subprocess.CompletedProcess):
    """A browser call that timed out or could not start: FAILED is its clause."""

    def __init__(self, command: list[str], failed: str) -> None:
        super().__init__(command, -1, "", "")
        self.failed = failed


class BrowserRefusal(CheckError):
    """A refused browser call; LOG is its stderr tail for `AGK_DESIGN_BROWSER_LOG=1`."""

    def __init__(self, message: str, log: list[str]) -> None:
        super().__init__(message)
        self.log = log


def browser_run(command: list[str]) -> subprocess.CompletedProcess:
    """Run a browser COMMAND; a timeout or a browser that cannot start is a result marked so."""
    try:
        return subprocess.run(  # nosec B603 - a fixed argument list, no shell
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=BROWSER_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        failed = f"the browser did not finish within {BROWSER_TIMEOUT} seconds"
    except OSError:
        failed = "the browser could not be started"
    return BrowserFailed(command, failed)


def browser_cause(result: subprocess.CompletedProcess) -> str:
    """The one fixed clause that names why RESULT's browser failed."""
    if isinstance(result, BrowserFailed):
        return result.failed
    for texts, clause in CAUSES:
        if any(text in (result.stderr or "") for text in texts):
            return clause
    return f"the browser failed (its own message: {BROWSER_LOG}=1)"


def browser_refusal(message: str, result: subprocess.CompletedProcess) -> BrowserRefusal:
    """MESSAGE and the cause clause; the browser's stderr tail is printed by the command's main,
    after the refusal line, only with `AGK_DESIGN_BROWSER_LOG=1`."""
    home, text = str(Path.home()), result.stderr or ""
    tail = (text.replace(home, "~") if home != "/" else text).splitlines()[-20:]
    return BrowserRefusal(f"{message}; {browser_cause(result)}", [f"browser: {t}" for t in tail])


def print_browser_log(error: CheckError) -> None:
    if os.environ.get(BROWSER_LOG) == "1":
        for line in error.log if isinstance(error, BrowserRefusal) else ():
            print(line, file=sys.stderr)


class UsageError(Exception):
    """A command given an option it does not take: the usage text, exit 2 (never a ValueError,
    so a decode or JSON error is not shown as usage)."""


def template(name: str) -> str:
    return (TEMPLATES / name).read_text(encoding="utf-8")


def cmd_write(root: Path, opts: dict[str, str]) -> int:
    """SPEC-0037 rule 12 (`Q-S0037-10`): a new mockup folder is never written; nothing is."""
    raise CheckError(WRITE_REFUSAL)


def cmd_prototype(root: Path, opts: dict[str, str]) -> int:
    if set(opts) - {"root", "palette", "compose"}:
        raise UsageError("prototype takes only --root, --palette and --compose")
    if "compose" in opts:  # brief #2281: the session's composed screen bodies
        return design_prototype.write(root, opts.get("palette"), compose=True)
    return design_prototype.write(root, opts.get("palette"))


def cmd_palettes(root: Path, opts: dict[str, str]) -> int:
    """Brief #2280 answer 3: the palettes offered when no brand colour was given, for swatches."""
    if set(opts) - {"root"}:
        raise UsageError("palettes takes only --root")
    for i, (name, words, light, dark) in enumerate(design_brand.offered()):
        mark = " (recommended)" if i == 0 else ""
        print(f"{name}: {words}{mark}; light {light}, dark {dark}")
    print(design_brand.palette_ask())
    return 0


def cmd_brand(root: Path, opts: dict[str, str]) -> int:
    """Brief #2296 answer 2 (ADR-0951): the brand kit's proposals, or the person's choices."""
    choosing = {"logo", "pairing", "voice", "look", "said"}
    if "choose" in opts:
        if set(opts) - choosing - {"root", "choose"}:
            raise UsageError("brand --choose takes --logo, --pairing, --voice, --look and --said")
        lines = design_brand.choose(root, opts)
    else:
        if set(opts) - {"root", "logo-file"}:
            raise UsageError("brand takes only --root and --logo-file")
        own = opts.get("logo-file")
        lines = design_brand.write_kit(root, Path(own) if own else None)
    for line in lines:
        print(line)
    return 0


def cmd_theme(root: Path, opts: dict[str, str]) -> int:
    """SPEC-0037 rules 2 and 12 (brief #1840): a new theme, never over an existing one."""
    if set(opts) - {"root", "palette"}:
        raise UsageError("theme takes only --root and --palette")
    if (root / THEME).exists():
        raise CheckError(f"rule 2: {THEME} exists; it is never overwritten")
    kit, imported = design_prototype_check.versions(root), design_import.versions(root)
    if not (kit or imported):
        raise CheckError(
            "rule 7: no prototype or imported version for the evidence line "
            "(path class docs/design/)"
        )
    version = kit[-1] if kit else imported[-1]
    evidence = f"{design_signoff.folder_of(version)}/"
    text, notes = design_brand.theme_text(root, evidence, palette=opts.get("palette"))
    (root / THEME).write_text(text, encoding="utf-8")
    print(f"wrote {THEME}")
    for note in notes:
        print(note)
    return 0


def find_browser() -> str | None:
    for candidate in BROWSERS:
        found = shutil.which(candidate)
        if found:
            return found
    return None


def cmd_screenshots(root: Path, opts: dict[str, str]) -> int:
    if "version" in opts:
        if "folder" in opts:
            raise UsageError("screenshots takes --folder or --version, not both")
        import design_render  # it imports this module: imported here, when it is needed

        return design_render.reflow(root, opts["version"])
    name = opts.get("folder", "")
    folder = root / MOCKUPS / name
    if not FOLDER.match(name) or not (folder / "index.html").is_file():
        raise CheckError("rule 6: the folder is not a mockup folder with an index.html")
    browser = find_browser()
    if browser is None:
        print("design: no headless browser found; screenshots skipped")
        return 0
    out = folder / "screenshots"
    out.mkdir(exist_ok=True)
    for width, height in SHOTS:
        for mode in ("light", "dark"):
            target = out / f"{width}-{mode}.png"
            command = [
                browser,
                *OFFLINE,
                f"--screenshot={target}",
                f"--window-size={width},{height}",
                SCHEME[mode],
                f"file://{folder / 'index.html'}",
            ]
            proc = browser_run(command)
            if proc.returncode != 0 or not target.is_file():
                raise browser_refusal(
                    "rule 6: the headless browser did not make a screenshot", proc
                )
    print(f"wrote 4 screenshots in {MOCKUPS}/{name}/screenshots/")
    return 0


def spec_index(root: Path) -> dict[str, list[str]]:
    """{REQ id: [SPEC ids]} from the `Requirements:` line of each numbered `docs/specs/*.md`."""
    index: dict[str, list[str]] = {}
    for path in sorted((root / "docs" / "specs").glob("*.md")):
        match = SPEC_FILE.match(path.name)
        if not match:
            continue  # the template and any other unnumbered file name no spec
        line = SPEC_REQS.search(path.read_text(encoding="utf-8"))
        for req in REQ.findall(line.group(1) if line else ""):
            spec = f"SPEC-{match.group(1)}"
            if spec not in index.setdefault(req, []):
                index[req].append(spec)
    return index


def requirement_section(req: dict, specs: dict[str, list[str]]) -> str:
    """One `### REQ-<n> \u2014 <title>` section: its specs, and an empty Screens slot or, for a kit
    requirement (REQ-001 to REQ-099), the kit's no-screen reason (brief #1185, ADR-0504)."""
    heading = f"### {req['id']} \u2014 {req['title']}" if req["title"] else f"### {req['id']}"
    named = ", ".join(specs.get(req["id"], [])) or "none"
    screens = f" {KIT_NO_SCREEN}" if int(req["id"][4:]) < PROJECT_FIRST_REQ else ""
    return f"{heading}\n\n- Specs: {named}\n- Screens:{screens}\n\n"


def update_inventory(target: Path, reqs: list[dict], specs: dict[str, list[str]]) -> int:
    """Append a section for each requirement that has none, before the part after Requirements;
    every other byte of the file is kept, and nothing is removed or rewritten."""
    try:
        text = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise CheckError(f"rule 3: {INVENTORY} cannot be read") from None
    have = design_inventory.sectioned_requirements(text)
    if have is None:
        raise CheckError(f"rule 3: {INVENTORY} has no Requirements part; it is never rewritten")
    missing = sorted((r for r in reqs if r["id"] not in have), key=lambda r: int(r["id"][4:]))
    if not missing:
        return 0
    lines = text.splitlines(keepends=True)
    start = next(
        i
        for i, line in enumerate(lines)
        if line.startswith("## ") and line[3:].strip() == "Requirements"
    )
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    before = "".join(lines[:end])
    if before and not before.endswith("\n"):
        before += "\n"
    if before and not before.endswith("\n\n"):
        before += "\n"
    added = "".join(requirement_section(r, specs) for r in missing)
    if end == len(lines):
        added = added.rstrip("\n") + "\n"
    target.write_text(before + added + "".join(lines[end:]), encoding="utf-8")
    for req in missing:
        print(f"added {req['id']}")
    return 0


def milestone_sections(root: Path, reqs: list[dict]) -> str:
    """The idea path's sections (amendment 217): one per milestone of the newest Accepted charter
    when no product requirement is present; empty otherwise."""
    if any(int(r["id"][4:]) >= PROJECT_FIRST_REQ for r in reqs):
        return ""
    folder = root / "docs" / "adr"
    charters = sorted(p for p in folder.glob("*.md") if CHARTER.match(p.name))
    for path in reversed(charters):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if re.search(r"(?m)^- Status: Accepted\s*$", text):
            break
    else:
        return ""
    milestones = charter_items(section(text, "Decision") or []).get("Milestones", [])
    if not milestones:
        raise CheckError("rule 3: the Accepted charter has no Milestones item (docs/adr/)")
    named = [f"docs/adr/{path.name}"] + [
        rel for rel, value in design_inventory.discovery_screens(root) if value in ("yes", "open")
    ]
    out = []
    for n, line in enumerate(milestones, 1):
        match = MILESTONE.match(line)
        number, words = (match.group(1) or str(n), match.group(2).strip()) if match else (n, line)
        out.append(f"### M{number} \u2014 {words}\n\n- Sources: {', '.join(named)}\n- Screens:\n\n")
    return "".join(out)


def page_slug(page: str, taken: set[str]) -> str:
    """The screen id of an imported page (amendment 219): its file name without the extension (a
    PDF page adds `-page-<n>`), lower case, each run of other characters one `-`, made unique."""
    name, _, number = page.rpartition("/")[2].partition("#page=")
    stem = name.rsplit(".", 1)[0] if "." in name else name
    words = f"{stem}-page-{number}" if number else stem
    base = re.sub(r"[^a-z0-9]+", "-", words.lower()).strip("-") or "page"
    slug, n = base, 1
    while slug in taken:
        n += 1
        slug = f"{base}-{n}"
    taken.add(slug)
    return slug


def page_sections(root: Path, reqs: list[dict], taken: set[str] | None = None) -> str:
    """The prototype path's screen sections (amendment 219): one per page of the newest imported
    version when no product requirement is present; empty otherwise."""
    found = design_import.versions(root)
    if not found or any(int(r["id"][4:]) >= PROJECT_FIRST_REQ for r in reqs):
        return ""
    rel = f"{design_import.IMPORTED}/{found[-1]}"
    try:
        record = json.loads((root / rel / design_import.MANIFEST).read_text(encoding="utf-8"))
        listed = [str(p) for p in record["pages"]]
    except (OSError, UnicodeDecodeError, ValueError, KeyError, TypeError):
        raise CheckError(
            "rule 15: the newest manifest cannot be read (docs/design/imported/)"
        ) from None
    slots = ["Flow", "Pattern", "Links to"] + [f"State {s}" for s in design_standard.STATES]
    taken = set() if taken is None else taken
    out = []
    for page in listed:
        lines = "".join(f"- {slot}:\n" for slot in slots)
        source = f"- Sources: {rel}/{design_import.FILES}/{page}\n"
        out.append(f"### {page_slug(page, taken)}\n\n{source}{lines}\n")
    return "".join(out)


def inspiration_sections(root: Path, taken: set[str]) -> str:
    """The screens an inspiration proposes (brief #2181, ADR-0904): one per pattern of
    `docs/design/inspirations.md`, its Pattern filled and `- Inspiration:` naming the section it
    follows, every other slot empty; a malformed record is refused, writing nothing."""
    found = design_inspiration.problems(root)
    if found:
        raise CheckError(found[0])
    slots = ["Flow", "Links to"] + [f"State {s}" for s in design_standard.STATES]
    out = []
    for pattern, inspiration in design_inspiration.proposed(root):
        lines = "".join(f"- {slot}:\n" for slot in slots)
        head = f"- Inspiration: {inspiration}\n- Pattern: {pattern}\n"
        out.append(f"### {page_slug(pattern, taken)}\n\n{head}{lines}\n")
    return "".join(out)


def cmd_inventory(root: Path, opts: dict[str, str]) -> int:
    if set(opts) - {"root"}:
        raise UsageError("inventory takes only --root")
    target = root / INVENTORY
    try:
        reqs = parse_requirements((root / REQUIREMENTS).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        raise CheckError(f"rule 3: {REQUIREMENTS} cannot be read") from None
    specs = spec_index(root)
    if target.exists():
        return update_inventory(target, reqs, specs)
    sections = [requirement_section(req, specs) for req in reqs] + [milestone_sections(root, reqs)]
    text = template("design-inventory.md").replace("{{requirements}}\n", "".join(sections))
    taken: set[str] = set()
    pages = page_sections(root, reqs, taken)
    pages += inspiration_sections(root, taken)
    if pages:
        text = text.rstrip("\n") + "\n\n" + pages.rstrip("\n") + "\n"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    print(f"wrote {INVENTORY}")
    return 0


def cmd_import(root: Path, source: str, opts: dict[str, str]) -> int:
    if set(opts) - {"root"}:
        raise UsageError("import takes a folder and only --root")
    version = design_import.import_folder(root, Path(source))
    notice = scripted_one_page(root, version)
    if notice:
        print(notice)
    return 0


def scripted_one_page(root: Path, version: str) -> str | None:
    """Brief #1204: the notice for a version of exactly one HTML page that holds a `<script`
    element, read as bytes only (nothing is run, no network), else None."""
    files = root / design_import.IMPORTED / version / design_import.FILES
    html = sorted(
        p for p in files.rglob("*") if p.is_file() and p.name.lower().endswith(design_import.PAGES)
    )
    if len(html) != 1 or b"<script" not in html[0].read_bytes().lower():
        return None
    return (
        f"notice: {version} has one page drawn by script; capture each screen and state as its"
        " own page and import that folder instead"
        ' (docs/guides/planning.md "From a prototype")'
    )


def cmd_review(root: Path, opts: dict[str, str]) -> int:
    """`design.py review`: write a version's `reviewed:` line; print the next step (brief #2282)."""
    import design_review

    if "version" in opts or "score" in opts:
        if "version" not in opts or "score" not in opts:
            raise UsageError("review takes --version and --score together")
        print(design_review.set_review(root, opts["version"], opts["score"]))
    print(design_review.next_step(root))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] not in COMMANDS:
        print(USAGE, file=sys.stderr)
        return 2
    source = None
    rest = args[1:]
    if args[0] == "import":
        if not rest or rest[0].startswith("--"):
            print(USAGE, file=sys.stderr)
            return 2
        source, rest = rest[0], rest[1:]
    opts: dict[str, str] = {}
    if args[0] == "prototype" and "--compose" in rest:  # a flag without a value (brief #2281)
        rest = [a for a in rest if a != "--compose"]
        opts["compose"] = "yes"
    if args[0] == "brand" and "--choose" in rest:  # a flag without a value (brief #2296)
        rest = [a for a in rest if a != "--choose"]
        opts["choose"] = "yes"
    it = iter(rest)
    for arg in it:
        value = next(it, None)
        if arg not in FLAGS or value is None:
            print(USAGE, file=sys.stderr)
            return 2
        opts[arg[2:]] = value
    root = Path(opts.get("root", "."))
    try:
        if args[0] == "write":
            return cmd_write(root, opts)
        if args[0] == "prototype":
            return cmd_prototype(root, opts)
        if args[0] == "inventory":
            return cmd_inventory(root, opts)
        if args[0] == "theme":
            return cmd_theme(root, opts)
        if args[0] == "palettes":
            return cmd_palettes(root, opts)
        if args[0] == "brand":
            return cmd_brand(root, opts)
        if args[0] == "review":
            return cmd_review(root, opts)
        if source is not None:
            return cmd_import(root, source, opts)
        return cmd_screenshots(root, opts)
    except UsageError:
        print(USAGE, file=sys.stderr)
        return 2
    except CheckError as exc:
        print(f"FAIL design: {exc}", flush=True)
        print_browser_log(exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
