# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""agk engines: the idea in the vision, the discovery questions and the stack ADR (SPEC-0029).

Usage:
    python3 engines.py questions [--work-type KIND] [--root DIR]
    python3 engines.py vision-write --idea-file F [--draft-file D] [--root DIR]
    python3 engines.py vision-check [--root DIR]
    python3 engines.py stack-ids [--ref REF] [--root DIR]
    python3 engines.py stack-write [--ref REF] [--date D] [--root DIR]
    python3 engines.py stack-check [--root DIR]
    python3 engines.py stack-accept --option X --reason TEXT [--root DIR]
    python3 engines.py stack-files [--root DIR]
    python3 engines.py stack-next-steps [--base REF] [--date D] [--brief N|none] [--issues FILE]
                                        [--root DIR]
    python3 engines.py design-next-steps --req REQ-nnn [--base REF] [--date D] [--brief N|none]
                                         [--issues FILE] [--root DIR]

Kit-only (never installed). An engine (a skill named in `[engines]` of `agk.toml`) only drafts
text; this script writes it through the kit's templates and checks it, and it decides nothing.
`vision-write` puts the idea, unchanged, as the first section of `constitution/vision.md`, between
two markers with the SHA-256 of the idea, so `vision-check` can tell an altered idea (and, brief
#2275, a day-zero answer the newest charter does not place with `Placed:`); the four
sections of `/agk:start` follow, from the draft or from the template with `TODO(owner)` marks.
`stack-write` writes the skeleton of the stack ADR; `stack-check` checks its shape (two or three
options, trade-offs, practices told apart as check or judgement, the lock). Messages name the rule
and never quote the idea or a name. No network and no model. `stack-next-steps` and
`design-next-steps` print the commit, the push and a pull request body that passed the
repository's body check (`pr_body.py`, brief #273): the stack options, or the accepting change,
and the design theme with its mockup (`Brief: none (design)`). Once an option is accepted,
`stack-next-steps` also offers the default local-profile requirement (brief #267): a `/agk:spec`
sentence from `kit/templates/local-profile.md`, filled in with the option's `External services:`,
that writes nothing; `stack-check` prints `local profile: not decided` until a requirement names it
or the stack ADR's Residual declines it with a reason and a date. With an accepted option it
also prints, before that line, whether `[testing]` in `agk.toml` matches the profile and the
`always_full` paths of the chosen option's part of the `test selection` practice (brief #450):
`matches`, `differs` naming the setting, or `not compared` with the reason; never a failure.

The declared work type (SPEC-0038 rule 6; brief #663, ADR-0316): with `[delivery] work_type` in
`agk.toml`, `stack-write` reads the shipped playbook through `playbook_format.py` and writes into
the skeleton one Practices bullet per gate, `- <id>: check (step: <step>)` or `- <id>: judgement`,
each marked `(playbook <work type>)`, and the playbook's `[testing]` profile, `always_full` and
`map` suggestions into the parenthesis of the `test selection` practice for each option. They are
proposals: the architect chooses as today, and nothing writes `agk.toml`. Without a declaration the
skeleton is the template as before. A declaration with a problem, or a declared playbook that fails
the playbook check, is refused before anything is written, naming the setting and never a value.

The composed practices (SPEC-0072 rule 4; REQ-079 AC3; brief #1587, ADR-0667): the gate bullets are
those of the composed playbook (`default.toml`, the modules, then the playbook), so the eight
enterprise gates are among them; without a declaration `default.toml` alone gives them when it is
present (`Q-S0072-17`). Each option's `Practices:` names every practice of the Practices item, so
no `TODO(architect)` is written there; the architect may still change a practice before acceptance.

The stack choice for a business person (SPEC-0029 rule 5 as amendment 199 proposes; brief #1591,
ADR-0671): in a Proposed record each option's `Trade-offs:` gives `Cost:`, `Build speed:`,
`Security:` and `Uptime:` in plain words, and one option is `(recommended)` with a `Why:`; an
Accepted record is checked as before. `stack-write` writes the row of `config/stack-defaults.toml`
for the declared work type (else `default`) as Option A, recommended, or, when the committed tree
already holds one other stack, that stack, kept. `stack-accept` makes the two ordinary commits of
the accepting change: Status and Chosen, then the option's `[testing]` copy into `agk.toml`.

The work type before the stack (brief #1757, ADR-0735, amendment 218): `stack-write` refuses,
naming `delivery.work_type`, when a discovery document under `docs/discovery/` names a work type
other than `pilot` and `agk.toml` declares none, so the stack is never drafted generic by omission.

Pinned parts (brief #1592, ADR-0672, amendment 200): in a Proposed record each option names its
`Parts:`, each `<name> <exact version> <licence id>` (SPDX form, `(verify)` until the build installs
them); a range, no version or no licence id is refused naming the option and the part's place.
`stack-files` (amendment 201) writes the chosen stack's build file from `kit/templates/stacks/`,
never over a project's own; `scripts/agk/gates/pins.py` checks it against the lock.

One licence reader (brief #1785, ADR-0748): a part's licence is read by the `licences` step's
`expression` (any SPDX id, any case). On a record that passes, `stack-check` prints a note for each
part whose licence is off the project's list and, for a Proposed record, each refusal `stack-accept`
would give (`accept_problems`, which the accept runs first); notes never fail the check.

The discovery questions (SPEC-0048 rule 4; brief #686): `questions` prints the ten common topics,
then the `[[discovery]]` questions of `config/playbooks/<kind>.toml`, each once: the kind is
`--work-type`, else the declared work type; with neither the output is the ten, as before. An
unknown kind, a missing or failing playbook, a playbook id that repeats a common topic and a
declaration with a problem are refused naming the rule and the setting, never a value.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess  # nosec B404 - a fixed argument list, no shell
import sys
import tomllib
from datetime import UTC, date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import check_protected_changes as protected
import packs
from check_adrs import validate as validate_adr
from check_playbooks import composed
from common import (
    REQ_ID,
    CheckError,
    changed_files,
    git,
    load_config,
    merge_base,
    next_free_ids,
    option_pairs,
    parse_requirements,
    resolve_base,
)
from gates import designs, licences
from gates.pins import STACKS, option_parts
from impact import KEYS as TESTING_KEYS
from impact import NO_TABLE, PROFILES, testing_table
from intake import Refusal, check_sentence, section
from parts_record import RECORD as PARTS_RECORD  # the record's one writer names its path
from playbook_format import (
    BASE,
    WORK_TYPES,
    declaration,
    default_playbook,
    discovered_work_types,
    discovery,
    selected,
)
from playbook_format import FOLDER as PLAYBOOKS
from playbook_format import path as playbook_path
from playbook_format import problems as playbook_problems
from pr_body import brief_option, prepare, print_body

KIT = Path(__file__).resolve().parents[2]
TEMPLATES = KIT / "kit" / "templates"
USAGE = (
    "usage: engines.py questions [--work-type KIND] | "
    "vision-write --idea-file F [--draft-file D] | vision-check | "
    "stack-ids [--ref REF] | stack-write [--ref REF] [--date D] | stack-check | "
    "stack-accept --option X --reason TEXT | stack-next-steps | "
    "design-next-steps --req REQ-nnn  [--root DIR]"
)
FLAGS = (
    "--root",
    "--idea-file",
    "--draft-file",
    "--ref",
    "--date",
    "--base",
    "--brief",
    "--issues",
    "--option",
    "--reason",
    "--req",
    "--work-type",
)
VISION = "constitution/vision.md"
DAY_ZERO = "docs/sources/day-zero.md"  # brief #2275 answer 4: the stated answers a charter places
DAY_ZERO_ID = re.compile(r"^## ([a-z0-9][a-z0-9-]*)$", re.M)
PLACED = re.compile(r"^\W*Placed: ([a-z0-9][a-z0-9-]*) (M[1-9]\d*|out)\b(.*)$", re.M)
OWNER_SAID = re.compile(r'Owner said \(\d{4}-\d{2}-\d{2}T[\d:]+Z\): ".+"')
MAX_IDEA = 1500
OPEN = "<!-- agk-idea sha256:"
CLOSE = "<!-- /agk-idea -->"
IDEA_HEADING = "## The idea"
HEADINGS = (
    "## What this is for",
    "## Who it serves",
    "## How success is measured",
    "## Out of scope",
)
QUESTIONS = (
    ("users", "Who are the users, and who pays for it?"),
    (
        "existing",
        "What already exists: repositories, hosting, identity, data, and which of it is private?",
    ),
    ("runs", "Where does it run, and must it be portable between places?"),
    ("data", "What data does it store, and for how long?"),
    ("scale", None),  # the needs question (amendment 203): `NEEDS`, in the app shape's words
    ("compliance", "Which rules, laws or contracts must it meet?"),
    (
        "devices",
        "Which devices and screen widths must it work on, from the narrowest to the widest?",
    ),
    ("accessibility", "Which accessibility needs must it meet, and to which standard?"),
    ("languages", "Which languages must it speak, and in which order of priority?"),
    (
        "brand",
        "What brand does it carry: name, colours, type, logo, and where each is written down?",
    ),
)
TOPICS = tuple(topic for topic, _ in QUESTIONS)
# Brief #1595 (amendment 203, ADR-0675): the `scale` topic keeps its id, so every answer given
# before still passes, and asks the one needs question with its recommended answer. The numbers
# are invented defaults that ADR-0675 states for the maintainers to accept or change.
NEEDS = (
    "Recommended: {usual}, at most one hour down a month, under 50 dollars a month, or tell me"
    " other numbers. How many {busy}, how long may it be down each month, and what may it cost"
    " each month?"
)
CALLS = ("calls per minute will it take at the busiest hour", "up to 600 calls per minute")
SHAPES = {
    "api-service": CALLS,
    "mcp-server": CALLS,
    "data-pipeline": (
        "runs per day will it make, how large is the largest input file (a missed run counts as"
        " down time)",
        "up to 24 runs per day and a largest file of 100 MB",
    ),
}
PEOPLE = ("people will use it at the busiest hour", "up to 200 at once")


def needs_question(kind: str | None) -> str:
    busy, usual = SHAPES.get(kind or "", PEOPLE)
    return NEEDS.format(busy=busy, usual=usual)


INSTALLED_PLACEHOLDER = "TODO(maintainers)"
PLACEHOLDER = re.compile(r"TODO\(owner\)")
STACK_NAME = re.compile(r"^docs/adr/(\d{4})-stack-options\.md$")
OPTION = re.compile(r"^\s*-\s+Option ([A-Z]) — (.+)$")
# SPEC-0074 rule 8 (brief #1955, ADR-0811): an indented line after an option bullet, never a bullet;
# brief #2264 (ADR-0934, amendment 273): ` because <reason>` after the ids, split at the first one
DOMAIN_FIT = re.compile(r"^\s+Domain fit: (?:meets|cannot meet: (\S.*?))(?: because (.*))?$")
REASON_CHARS = (20, 300)
FIT_SLOT = "     Domain fit: TODO(architect)"
FIT_NAMED = re.compile(r"^\s*(?:[-*]\s+)?Domain fit\b")  # any try at the line, well formed or not
UNCITED = "not of the form <pack>.<constraint>"
PRACTICE = re.compile(r"^\s*-\s+(.+?):\s+(check|judgement)(?:\s+\((.*)\))?\s*$")
STACK_PLACEHOLDER = re.compile(r"TODO\(architect\)")
# The lock of an Accepted stack ADR: one option, then at most a one-line reason (brief 274).
CHOSEN = re.compile(r"Option ([A-C])(?: — \S.*)?")
# Brief 267: the default local-profile requirement, offered once a stack option is accepted.
LOCAL_PROFILE = TEMPLATES / "local-profile.md"
SERVICES_KEY = "External services:"
NO_SERVICES = "none named by the stack yet"
DECLINE_MARK = "local profile: declined"
DECLINED = re.compile(r"^(?:[-*]\s+)?local profile: declined, (.+) \((\d{4}-\d{2}-\d{2})\)$")
MIN_REASON = 20
DECLINE_FORM = "local profile: declined, <reason of at least 20 characters> (YYYY-MM-DD)"
NOT_DECIDED = "local profile: not decided"
# Brief 450: the chosen option's part of the `test selection` practice, against `[testing]`.
SELECTION = re.compile(r"^\s*-\s+test selection:\s+(?:check|judgement)(?:\s+\((.*)\))?\s*$")
OPTION_MARK = re.compile(r"\bOption ([A-Z])\b")
PROFILE_WORD = re.compile(r"\b(" + "|".join(PROFILES) + r")\b")
BACKTICKED = re.compile(r"`([^`\n]+)`")
NOT_A_PATH = {*PROFILES, *TESTING_KEYS, "[testing]"}
# Brief #663 (ADR-0316): the playbook's practices in the skeleton. A map suggestion is one
# backticked `<code> -> <tests>` pair; the arrow tells it from an `always_full` path.
MAP_ARROW = " -> "
PRACTICES_HEAD = "2. **Practices**"  # brief #1587: the gate bullets open the item
PRACTICES_SLOT = "{{practices}}"  # each option's `Practices:`, the item's names (SPEC-0072 rule 4)
PRACTICE_NAME = re.compile(r"^   - ([^:\n]+): (?:check|judgement)\b")
DEFAULTS = "config/stack-defaults.toml"  # brief #1591; SPEC-0077 rule 5: read by `stack_defaults`
RECOMMENDED_SLOT = "{{recommended}}"
RECOMMENDED = "(recommended)"
EFFECTS = ("Cost", "Build speed", "Security", "Uptime")
EFFECT = re.compile(r"(Cost|Build speed|Security|Uptime):")
PARTS_KEY = "Parts:"  # brief #1592 (amendment 200): `<name> <exact version> <licence id>`, ...
ENDS = ("Why:", PARTS_KEY, SERVICES_KEY, "Practices:")
# An exact version: two or more numeric fields and at most a pre-release or build tag, no range.
EXACT = re.compile(r"\d+(?:\.\d+)+(?:[-+]?[A-Za-z][0-9A-Za-z.]*)?")
SELECTION_LINE = re.compile(r"^(\s*-\s+test selection:\s+(?:check|judgement))\s+\(.*\)\s*$")


def idea_of(text: str) -> tuple[str, str] | None:
    """(recorded digest, idea text) between the markers of the first section, else None."""
    start = text.find(OPEN)
    end = text.find(CLOSE)
    if start < 0 or end < start:
        return None
    head, _, rest = text[start + len(OPEN) :].partition(" -->\n\n")
    return head.strip(), rest[: end - start - len(OPEN) - len(head) - len(" -->\n\n")].rstrip("\n")


def has_idea(text: str) -> bool:
    return OPEN in text


def vision_problems(text: str) -> list[str]:
    """SPEC-0029 rule 4: the idea is the first section, and is what the owner gave."""
    if not has_idea(text):
        return []
    out: list[str] = []
    lines = text.splitlines()
    headings = [ln for ln in lines if ln.startswith("## ")]
    found = idea_of(text)
    if not headings or headings[0] != IDEA_HEADING or found is None:
        out.append("rule 4: the first section of the vision is not the idea between its markers")
    else:
        before = text[: text.find(IDEA_HEADING)].strip()
        if before != "# Vision":
            out.append("rule 4: something stands before the idea section of the vision")
        digest, idea = found
        if hashlib.sha256(idea.encode("utf-8")).hexdigest() != digest:
            out.append("rule 4: the idea section was changed after it was written")
    rest = text.split(CLOSE, 1)[-1]
    if PLACEHOLDER.search(rest):
        out.append("rule 4: the sections after the idea are not drafted yet")
    if OPEN in rest:
        out.append("rule 4: the idea marker appears twice")
    return out


def playbook_questions(root: Path, kind: str | None) -> list[tuple[str, str]]:
    """SPEC-0048 rule 4: the `[[discovery]]` questions of the playbook of `kind` (the flag), else of
    the declared work type; none with neither. Every refusal names the rule and the setting."""
    if kind is None:
        kind, found = declaration(root)
        if found:
            raise CheckError(found[0])
        if kind is None:
            return []
    elif kind not in WORK_TYPES:
        raise CheckError("rule 4: the work type is not one of the work types (setting: work-type)")
    path = playbook_path(root, kind)  # brief #1666: the project's, else the plugin's
    if not path.is_file():
        raise CheckError(
            f"rule 4: the work type has no playbook under {PLAYBOOKS}/ (setting: work-type)"
        )
    if playbook_problems(path, root):
        raise CheckError("rule 4: the playbook fails check_playbooks.py (setting: work-type)")
    pairs = discovery(path)
    if any(qid in TOPICS for qid, _ in pairs):
        raise CheckError(
            "rule 4: a playbook `[[discovery]]` id repeats a common topic (setting: work-type)"
        )
    return pairs


def cmd_questions(root: Path, opts: dict[str, str]) -> int:
    extra = playbook_questions(root, opts.get("work-type"))
    kind = opts.get("work-type") or declaration(root)[0]
    for topic, question in (*QUESTIONS, *extra):
        print(f"{topic}\t{question or needs_question(kind)}")
    return 0


def read(path: Path, what: str) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise CheckError(f"rule 4: {what} cannot be read") from None


def cmd_vision_write(root: Path, opts: dict[str, str]) -> int:
    if "idea-file" not in opts:
        raise CheckError("rule 4: --idea-file is required")
    idea = read(Path(opts["idea-file"]), "the idea file").strip("\n")
    if not idea.strip():
        raise CheckError("rule 4: the idea is empty")
    if len(idea) > MAX_IDEA:
        raise CheckError(f"rule 4: the idea is over {MAX_IDEA} characters")
    if CLOSE in idea or OPEN in idea:
        raise CheckError("rule 4: the idea holds a marker of the idea section")
    target = root / VISION
    current = target.read_text(encoding="utf-8") if target.is_file() else ""
    if has_idea(current):
        raise CheckError("rule 4: the vision already holds an idea; it is never overwritten")
    if current and INSTALLED_PLACEHOLDER not in current:
        raise CheckError(
            "rule 4: the vision is not the installed placeholder; a vision that holds "
            "content is never overwritten"
        )
    if "draft-file" in opts:
        draft = read(Path(opts["draft-file"]), "the draft file").strip("\n") + "\n"
        lines = draft.splitlines()
        positions = [lines.index(h) if h in lines else -1 for h in HEADINGS]
        if -1 in positions or positions != sorted(positions):
            raise CheckError(
                "rule 4: the draft lacks one of the four headings, or they are out of order"
            )
        if has_idea(draft) or IDEA_HEADING in lines or PLACEHOLDER.search(draft):
            raise CheckError("rule 4: the draft holds the idea section or a placeholder")
        body = draft
    else:
        body = (TEMPLATES / "vision-sections.md").read_text(encoding="utf-8")
    digest = hashlib.sha256(idea.encode("utf-8")).hexdigest()
    text = f"# Vision\n\n{IDEA_HEADING}\n\n{OPEN}{digest} -->\n\n{idea}\n\n{CLOSE}\n\n{body}"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    print(f"wrote {VISION}")
    return 0


def placement_problems(root: Path) -> list[str]:
    """Brief #2275 answer 4: each day-zero answer has one `Placed: <id> M<n>|out` line in the
    newest charter, and one placed later than M1 or left out carries `Owner said (<UTC>):
    "<words>"` on that line. No day-zero file or no charter checks nothing; names the file only."""
    source = root / DAY_ZERO
    charters = sorted((root / "docs" / "adr").glob("[0-9][0-9][0-9][0-9]-project-charter.md"))
    if not source.is_file() or not charters:
        return []
    rel = charters[-1].relative_to(root).as_posix()
    stated = DAY_ZERO_ID.findall(source.read_text(encoding="utf-8"))
    placed = {m[1]: m for m in PLACED.finditer(charters[-1].read_text(encoding="utf-8"))}
    out = []
    if any(i not in placed for i in stated):
        out.append(f"rule 4: a stated answer has no Placed: line (file: {rel})")
    moved = [placed[i] for i in stated if i in placed and placed[i][2] != "M1"]
    if any(not OWNER_SAID.search(m[3]) for m in moved):
        out.append(f"rule 4: a stated answer moved without the person's words (file: {rel})")
    return out


def cmd_vision_check(root: Path) -> int:
    path = root / VISION
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    idea = has_idea(text)
    problems = [*placement_problems(root), *(vision_problems(text) if idea else [])]
    for problem in problems:
        print(f"FAIL engines: {problem}")
    if not problems:
        print("ok engines-vision" if idea else "ok engines-vision (no idea section)")
    return 1 if problems else 0


def cmd_stack_ids(root: Path, opts: dict[str, str]) -> int:
    branch = load_config(root)["default_branch"]
    ids = next_free_ids(root, opts.get("ref") or f"origin/{branch}")
    print(json.dumps({"adr": ids["adr"], "slug": "stack-options", "branch": "stack/options"}))
    return 0


def cmd_stack_write(root: Path, opts: dict[str, str]) -> int:
    if any(STACK_NAME.match(p.relative_to(root).as_posix()) for p in root.glob("docs/adr/*.md")):
        raise CheckError("rule 5: a stack ADR already exists; it is never overwritten")
    declared, problems = declaration(root)
    if declared is None and not problems and discovered_work_types(root):  # brief #1757 answer 3
        raise CheckError(
            "rule 5: discovery names a work type that is not declared; the owner chooses it"
            " first (setting: delivery.work_type)"
        )
    branch = load_config(root)["default_branch"]
    adr = next_free_ids(root, opts.get("ref") or f"origin/{branch}")["adr"]
    today = opts.get("date") or datetime.now(UTC).date().isoformat()
    rel = f"docs/adr/{adr}-stack-options.md"
    classes = accept_classes(root, rel, opts.get("ref"))  # brief #1829 answer 1
    playbook = playbook_practices(root)
    text = (TEMPLATES / "stack-adr.md").read_text(encoding="utf-8")
    text = text.replace("{{adr}}", adr).replace("{{date}}", today)
    text = text.replace("{{classes}}", protected.backticked(classes))
    if playbook is not None:
        text = with_playbook(text, *playbook)
    text = with_names(text).replace(RECOMMENDED_SLOT, recommended_option(root))
    # brief #2264 answer 2: one slot after each option, with or without packs
    text = re.sub(r"(?m)^(   - Option [A-Z] — .*)$", lambda m: m.group(1) + "\n" + FIT_SLOT, text)
    line = screens_line(root)  # brief #1843 answer 1
    text = text.replace("\n" + SCREENS_SLOT, "\n" + line if line else "")
    path = root / rel
    path.write_text(text, encoding="utf-8")
    print(f"wrote {rel}")
    return 0


SCREENS_SLOT = "{{screens}}"


def screens_line(root: Path) -> str:
    """Brief #1843 answer 1: the inventory's screens, in file order, as `id` (pattern), and the
    newest signed-off version (`v<n>` before `i<n>`); '' with no inventory or no screen. Names
    ids and patterns only, never a page's text or an imported file (SPEC-0037 rule 13)."""
    import design_inventory  # noqa: PLC0415 - read only beside an inventory
    import design_signoff  # noqa: PLC0415

    path = root / design_inventory.INVENTORY
    if not path.is_file():
        return ""
    found = []
    for heading, lines in design_inventory._parts(path.read_text(encoding="utf-8")).get(
        "Screens", []
    ):
        fields = dict(
            (m.group(1).strip(), m.group(2).strip())
            for m in map(design_inventory.FIELD.match, reversed(lines))
            if m
        )
        pattern = fields.get("Pattern", "")
        found.append(f"`{heading}` ({pattern})" if pattern else f"`{heading}`")
    if not found:
        return ""
    try:
        rows = design_signoff.rows(root)
    except CheckError:
        rows = []
    versions = {r["version"] for r in rows if r["kind"] == "design"}
    signed = [v for v in versions if design_signoff.signed_off(root, v)]
    newest = max(signed, key=lambda v: (v[0] == "v", int(v[1:])), default=None)
    version = f"signed-off version {newest}" if newest else "no signed-off version yet"
    return (
        f"Screens to build ({design_inventory.INVENTORY}; {version}): {', '.join(found)}."
        " Each option says, in its Build speed phrase, how it builds these screens."
    )


CLASSES_LINE = re.compile(r"(?m)^(?:- )?Protected classes: (.*)$")
BASELINE_NEXT = (
    "next: run_gates.py --root . writes config/agk-baseline/ for the new gates;"
    " commit it in this pull request"
)


def accept_classes(root: Path, rel: str, ref: str | None = None) -> list[str]:
    """Brief #1829 answer 1: the classes of the project's list the accepting change meets
    (`agk.toml`, the record, in adopt mode the baselines the gates write); refused unreadable."""
    try:
        return protected.step_classes(root, ["agk.toml", rel], ref)
    except CheckError as exc:
        raise CheckError(f"rule 5: {exc}") from None


def with_classes(text: str, classes: list[str]) -> tuple[str, int]:
    """Answer 2: the record with its `Protected classes:` line naming every class, added after
    `- Requirements:` when missing; the count it names when it changed, else 0."""
    found = CLASSES_LINE.search(text)
    named = re.findall(r"`([^`]+)`", found.group(1)) if found else []
    if found and all(c in named for c in classes):
        return text, 0
    every = list(dict.fromkeys([*named, *classes]))
    line = f"Protected classes: {protected.backticked(every)}"
    if found:
        return text[: found.start()] + line + text[found.end() :], len(every)
    added = re.sub(r"(?m)^(- Requirements:.*)$", lambda m: f"{m.group(1)}\n\n{line}", text, count=1)
    return added, len(every)


def stack_defaults(root: Path) -> list[dict]:
    """The `[[default]]` rows of the stack defaults by `packs.files` (SPEC-0077 rule 5, brief
    #2032): the running kit's file, then each pack in use, then the project's, a later row of a
    `work_type` replacing the earlier one as a proposal (`Q-PB-1`). Raises `packs.Refused`, and
    the read errors that `recommended_option` names as the kit's file it cannot read."""
    layers = []
    for layer, path in packs.files(root, "stack-defaults", core=KIT / DEFAULTS):
        found = tomllib.loads(path.read_text("utf-8"))["default"]
        if not isinstance(found, list) or not all(isinstance(r, dict) for r in found):
            raise TypeError
        layers.append((layer, found))
    if not layers or layers[0][0] != packs.CORE:
        raise OSError  # the kit's own file is missing
    return packs.rows(layers, "work_type")


def recommended_option(root: Path) -> str:
    """Brief #1591 answers 2, 3 and 6: Option A from the kit's row for the declared work type,
    else the `default` row, so two runs for one shape recommend the same option; the stack the
    committed tree already holds, kept, when it is one other stack (SPEC-0057, never a rewrite)."""
    work_type, _ = declaration(root)
    try:
        rows = {r["work_type"]: r for r in stack_defaults(root)}
        row = rows.get(work_type or "default") or rows["default"]
        keys = ("stack", "description", "cost", "build_speed", "security", "uptime", "reason")
        if not all(isinstance(row[k], str) and row[k].strip() for k in keys):
            raise TypeError
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError, KeyError, TypeError):
        raise CheckError(
            "rule 5: the kit's stack defaults cannot be read (path class config/)"
        ) from None
    kept = kept_stack(root, row["stack"])
    if kept is not None:
        todo = "; ".join(f"{e}: TODO(architect)" for e in EFFECTS)
        return (
            f"keep the stack already in this repository, {kept} {RECOMMENDED}. Trade-offs: {todo}."
            " Why: the code already exists and is kept, never rewritten"
        )
    return (
        f"{row['description']} {RECOMMENDED}. Trade-offs: Cost: {row['cost']}; Build speed: "
        f"{row['build_speed']}; Security: {row['security']}; Uptime: {row['uptime']}. "
        f"Why: {row['reason']}"
    )


def kept_stack(root: Path, stack: str) -> str | None:
    """The one stack `front_door.py detect` finds in the committed tree, when it is not `stack`."""
    from front_door import Refusal as DoorRefusal  # noqa: PLC0415 - only stack-write needs it
    from front_door import detect_facts  # noqa: PLC0415

    try:
        rows = detect_facts(root, KIT)["stack"]["rows"]
    except (DoorRefusal, CheckError, OSError, ValueError):
        return None
    names = sorted({str(r["name"]) for r in rows})
    return names[0] if len(names) == 1 and names[0] != stack else None


def playbook_practices(root: Path) -> tuple[list[str], str] | None:
    """SPEC-0038 rule 6: the gate bullets and the `test selection` proposal of the declared
    playbook; None without a declaration. A declaration with a problem (rule 5), or a declared
    playbook that fails the playbook check, is refused naming the setting and never a value."""
    work_type, found = declaration(root)
    if found:
        raise CheckError(found[0])
    if work_type is None:  # SPEC-0072 rule 4 and `Q-S0072-17`: `default.toml`'s part alone
        base = default_playbook(root)  # brief #1666: the project's, else the plugin's
        return (gate_bullets(base, root, BASE), "") if base is not None else None
    path = selected(root)
    if path is None or playbook_problems(path, root):
        raise CheckError(
            "rule 6: the declared playbook fails check_playbooks.py (setting: work_type)"
        )
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    mark = f"(playbook {work_type})"
    bullets = gate_bullets(path, root, work_type)
    testing = data["testing"]
    always = ", ".join(f"`{p}`" for p in testing["always_full"]) or "none"
    entries = ", ".join(f"`{e['code']}{MAP_ARROW}{e['tests']}`" for e in testing["map"]) or "none"
    proposal = f"profile {testing['profile']}, always_full {always}, map {entries} {mark}"
    return bullets, proposal


def gate_bullets(path: Path, root: Path, name: str) -> list[str]:
    """SPEC-0072 rule 4 (brief #1587): one bullet per gate of the composed playbook (`default`,
    the modules, then the playbook), the enterprise gates included, marked with the playbook."""
    gates, _, found = composed(path, root)
    if found:
        raise CheckError(
            "rule 6: the declared playbook fails check_playbooks.py (setting: work_type)"
        )
    mark = f"(playbook {name})"
    bullets = []
    for gate in gates:
        if gate["kind"] == "check":
            bullets.append(f"   - {gate['id']}: check (step: {gate['step']}) {mark}\n")
        else:
            bullets.append(f"   - {gate['id']}: judgement {mark}\n")
    return bullets


def with_playbook(text: str, bullets: list[str], proposal: str) -> str:
    """The skeleton with the gate bullets first in the Practices item and the proposal, when there
    is one, in the `test selection` parenthesis, once per option; nothing else changes."""
    letters = [m.group(1) for m in map(OPTION.match, text.splitlines()) if m]
    inside = "; ".join(f"Option {x}: {proposal}" for x in letters) or proposal
    out: list[str] = []
    for line in text.splitlines(keepends=True):
        m = SELECTION_LINE.match(line)
        if m and proposal:
            line = f"{m.group(1)} ({inside})\n"
        out.append(line)
        if line.startswith(PRACTICES_HEAD):
            out += bullets
    return "".join(out)


def with_names(text: str) -> str:
    """SPEC-0072 rule 4 (brief #1587): each option's `Practices:` names every practice of the
    Practices item, so no `TODO(architect)` stays there; the architect may still change them."""
    item = text[text.index(PRACTICES_HEAD) :].split("\n3. ", 1)[0]
    names = [m.group(1) for m in map(PRACTICE_NAME.match, item.splitlines()) if m]
    return text.replace(PRACTICES_SLOT, ", ".join(names))


def practice_names(option_text: str) -> list[str]:
    _, _, tail = option_text.partition("Practices:")
    return [p.strip().rstrip(".") for p in tail.split(",") if p.strip().rstrip(".")]


def domain_cited(root: Path) -> dict[str, dict] | None:
    import check_domains  # noqa: PLC0415 - read only where a stack ADR is written or checked

    return check_domains.cited(root)


def domain_fit_problems(
    text: str, cited: dict[str, dict], warns: list[str] | None = None
) -> list[str]:
    """SPEC-0074 rule 8 (brief #1955): with packs set, each option bullet is followed by its
    `Domain fit:` line, each id a composed `hard` constraint; an option that cannot meet one is kept
    and may be chosen. An Accepted ADR with no such line was written before packs and is held.
    Brief #2264 answer 3: the line carries ` because <reason>` of 20 to 300 characters, with or
    without packs; on a Proposed ADR a bare `meets`, or a missing line without packs, goes to
    `warns`; without packs `cannot meet:` fails; an Accepted ADR is never warned."""
    import check_domains  # noqa: PLC0415

    lines = [ln for ln in section(text, "Decision") or [] if ln.strip()]
    accepted = re.search(r"(?m)^- Status: Accepted$", text)
    if accepted and (not cited or not any(FIT_NAMED.match(ln) for ln in lines)):
        return []
    warns = [] if warns is None or accepted else warns
    out: list[str] = []
    for at, line in enumerate(lines):
        m = OPTION.match(line)
        if not m:
            continue
        head = f"SPEC-0074 rule 8: option {m.group(1)}"
        fit = DOMAIN_FIT.match(lines[at + 1]) if at + 1 < len(lines) else None
        if not fit:
            (out if cited else warns).append(f"{head} has no Domain fit line")
            continue
        reason = fit.group(2)
        if reason is None:
            warns.append(f"{head} gives no reason")
        elif not REASON_CHARS[0] <= len(reason.strip()) <= REASON_CHARS[1]:
            out.append(f"{head} gives a reason outside 20 to 300 characters")
        if fit.group(1) is not None and not cited:
            out.append(f"{head} names a constraint with no domain pack set (setting: domain.packs)")
            continue
        for cid in (c.strip() for c in (fit.group(1) or "").split(",") if c.strip()):
            if cid not in cited:
                shown = cid if check_domains.CITATION.match(cid) else UNCITED
                out.append(f"{head} names an unknown domain constraint (id: {shown})")
            elif cited[cid].get("hard") is not True:
                out.append(f"{head} names a constraint that is not hard (id: {cid})")
    return out


def stack_problems(name: str, text: str) -> list[str]:
    """SPEC-0029 rule 5: two or three options, each with trade-offs and practices, then the lock."""
    if STACK_PLACEHOLDER.search(text):
        return ["rule 5: the stack ADR is not drafted yet"]
    out = [
        f"rule 5: the stack ADR fails the ADR format check ({p.split(': ', 1)[-1]})"
        for p in validate_adr(name, text, {name[:4]})
    ]
    lines = section(text, "Decision") or []
    items: dict[str, list[str]] = {}
    current: list[str] | None = None
    for line in lines:
        head = re.match(r"^\d+\.\s+\*\*([^*:]+)\*\*:?\s*(.*)$", line)
        if head:
            current = items.setdefault(head.group(1).strip(), [])
            if head.group(2):
                current.append(head.group(2))
        elif current is not None:
            current.append(line)
    for item in ("Options", "Practices", "Chosen"):
        if item not in items:
            out.append(f"rule 5: the Decision lacks the numbered item {item}")
    if out:
        return out
    options = [m for ln in items["Options"] if (m := OPTION.match(ln))]
    if len(options) not in (2, 3) or [m.group(1) for m in options] != list("ABC"[: len(options)]):
        out.append("rule 5: the Options item does not hold two or three options, A to C")
    named: set[str] = set()
    for m in options:
        body = m.group(2)
        if "Trade-offs:" not in body or not body.split("Trade-offs:", 1)[1].split("Practices:")[
            0
        ].strip(" ."):
            out.append(f"rule 5: option {m.group(1)} has no Trade-offs")
        names = practice_names(body)
        if "Practices:" not in body or not names:
            out.append(f"rule 5: option {m.group(1)} names no Practices")
        named |= set(names)
        out += services_problems(m.group(1), body)
    recorded: set[str] = set()
    for line in items["Practices"]:
        if not line.strip():
            continue
        m = PRACTICE.match(line)
        if not m:
            out.append("rule 5: a practice is neither check nor judgement")
            continue
        if m.group(2) == "check" and not (m.group(3) or "").startswith("step:"):
            out.append("rule 5: a practice marked check names no step of the adopting build")
        recorded.add(m.group(1))
    if named - recorded:
        out.append("rule 5: a practice named by an option is not in the Practices item")
    out += decline_problems(text)
    status = re.search(r"(?m)^- Status: (\w+)$", text)
    chosen_lines = [ln.strip() for ln in items["Chosen"] if ln.strip()]
    chosen = " ".join(chosen_lines)
    letters = {m.group(1) for m in options}
    if status and status.group(1) == "Proposed":
        out += choice_problems(options)
        out += parts_problems(options)
        if chosen != "none yet":
            out.append(
                "rule 5: the ADR is Proposed and Chosen is not `none yet`; an option is chosen by "
                "one ordinary commit that sets Chosen and Status: Accepted in the same commit"
            )
    elif status and status.group(1) == "Accepted":
        picked = CHOSEN.fullmatch(chosen)
        if len(chosen_lines) != 1 or not picked or picked.group(1) not in letters:
            out.append(
                "rule 5: the ADR is Accepted and Chosen is not one option with at most a "
                "one-line reason (`Option <X>` or `Option <X> — <reason>`)"
            )
    return out


def segment(body: str, key: str) -> str | None:
    """The text after `key` up to the next `Why:`, `External services:` or `Practices:`."""
    _, found, tail = body.partition(key)
    if not found:
        return None
    return tail[: min((tail.find(e) for e in ENDS if e != key and e in tail), default=len(tail))]


def choice_problems(options: list[re.Match]) -> list[str]:
    """Brief #1591 answer 1 (amendment 199): in a Proposed record each option gives the four
    effects in plain words, and exactly one option is recommended with a `Why:`."""
    out: list[str] = []
    marked = []
    for m in options:
        letter, body = m.group(1), m.group(2)
        if RECOMMENDED in body.split("Trade-offs:", 1)[0]:
            marked.append(m)
        parts = EFFECT.split(segment(body, "Trade-offs:") or "")
        phrases: dict[str, list[str]] = {}
        for label, text in option_pairs(parts[1:], strict=True):
            phrases.setdefault(label, []).append(text.strip(" .;"))
        for label in EFFECTS:
            got = phrases.get(label, [])
            if len(got) != 1 or not got[0]:
                out.append(f"rule 5: option {letter} lacks {label} in its Trade-offs")
    if not marked:
        out.append(f"rule 5: no option is marked {RECOMMENDED}")
    elif len(marked) > 1:
        out.append(f"rule 5: more than one option is marked {RECOMMENDED}")
    elif not (segment(marked[0].group(2), "Why:") or "").strip(" ."):
        out.append(f"rule 5: option {marked[0].group(1)} is recommended with no Why: naming a need")
    return out


def parts_problems(options: list[re.Match]) -> list[str]:
    """Brief #1592 answer 1 (amendment 200): in a Proposed record each option names its parts,
    each with an exact version and a licence id; the line names the option and the part's place."""
    out: list[str] = []
    for m in options:
        letter, parts = m.group(1), option_parts(m.group(2))
        if not parts:
            out.append(f"rule 5: option {letter} names no Parts")
            continue
        for n, (_, version, licence) in enumerate(parts, 1):
            if not EXACT.fullmatch(version):
                out.append(f"rule 5: option {letter} part {n} has a range or no exact version")
                if licences.expression(version):  # the licence in the version's place
                    continue
            if not licences.expression(licence):  # brief #1785: the gate's one reader
                out.append(f"rule 5: option {letter} part {n} has no licence id")
    return out


def services_problems(letter: str, body: str) -> list[str]:
    """Brief 267 answer 3: an option names its external services once, before its Practices."""
    if SERVICES_KEY not in body:
        return []
    services = option_services(body)
    if body.count(SERVICES_KEY) != 1 or services is None:
        return [
            f"rule 5: option {letter} names External services after its Practices or more than "
            "once; they are one list before Practices"
        ]
    if not services:
        return [f"rule 5: option {letter} has an External services segment that lists none"]
    if '"' in services:
        return [
            f"rule 5: option {letter} has a double quote in External services, which would break "
            "the quoted /agk:spec sentence of the local-profile offer"
        ]
    return []


def option_services(body: str) -> str | None:
    """The External services text of one option ('' when empty), None when misplaced or absent."""
    head, key, tail = body.partition(SERVICES_KEY)
    if not key or "Practices:" in head:
        return None
    if "Practices:" not in tail:
        return None
    return tail.split("Practices:", 1)[0].strip().rstrip(".").strip()


def residual_lines(text: str) -> list[str]:
    return [ln.strip() for ln in section(text, "Residual") or [] if ln.strip()]


def decline_problems(text: str) -> list[str]:
    """Brief 267 answer 2: a decline is one Residual line with a reason and a date."""
    out: list[str] = []
    for line in residual_lines(text):
        if DECLINE_MARK not in line:
            continue
        m = DECLINED.match(line)
        if not m or len(m.group(1).strip()) < MIN_REASON or not real_date(m.group(2)):
            out.append(f"rule 5: the local profile decline in the Residual is not `{DECLINE_FORM}`")
    return out


def real_date(text: str) -> bool:
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


def declined(line: str) -> bool:
    m = DECLINED.match(line)
    return bool(m and len(m.group(1).strip()) >= MIN_REASON and real_date(m.group(2)))


def accepted_stack(root: Path) -> tuple[str, str, str] | None:
    """(file name, text, chosen letter) of the one Accepted stack ADR that passes, else None."""
    files = sorted(
        p for p in root.glob("docs/adr/*.md") if STACK_NAME.match(p.relative_to(root).as_posix())
    )
    if len(files) != 1:
        return None
    text = files[0].read_text(encoding="utf-8")
    status = STATUS.search(text)
    chosen = CHOSEN_LINE.search(text)
    if not status or status.group(1) != "Accepted" or not chosen:
        return None
    if stack_problems(files[0].name, text):
        return None
    return files[0].name, text, chosen.group(1)


def local_profile_decided(root: Path, text: str) -> bool:
    """Brief 267 answer 2: declined in the stack ADR's Residual, or a requirement names it."""
    if any(declined(line) for line in residual_lines(text)):
        return True
    path = root / "docs" / "requirements.md"
    try:
        reqs = parse_requirements(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return False
    return any(
        "local profile" in f"{r['title'] or ''} {r['acceptance'] or ''}".lower() for r in reqs
    )


def local_profile_sentence(text: str, letter: str) -> str:
    """The template sentence, filled in with the chosen option's external services."""
    body = next(
        (m.group(2) for m in map(OPTION.match, text.splitlines()) if m and m.group(1) == letter),
        "",
    )
    services = option_services(body) or NO_SERVICES
    template = LOCAL_PROFILE.read_text(encoding="utf-8").strip()
    return template.replace("{{services}}", services)


def local_profile_offer(root: Path) -> list[str]:
    """Brief 267 answer 1: the extra step once a stack is accepted; [] when not due."""
    stack = accepted_stack(root)
    if stack is None:
        return []
    name, text, letter = stack
    if local_profile_decided(root, text):
        return []
    sentence = local_profile_sentence(text, letter)
    lines = [
        "One more step, once the accepted stack is on the default branch: the default local",
        "profile requirement, in which the whole product runs on one machine with a stand-in for",
        f"every external service that option {letter} names. It is an offer: nothing is written",
        "until a person runs it, from a fresh default branch:",
        "",
        f'    /agk:spec "{sentence}"',
        "",
    ]
    try:
        check_sentence(sentence)
    except Refusal as exc:
        lines += [
            f"/agk:spec refuses this sentence ({exc}); shorten or reword the list of",
            "services in the brackets before running it.",
            "",
        ]
    lines += [
        "A spec approver (`spec_approvers` in `config/reviewers.yaml`) accepts it with the",
        "`Approve:` line of the intake, as any requirement. A maintainer declines it instead with",
        f"one line in the Residual of ADR-{name[:4]}:",
        "",
        f"    {DECLINE_FORM}",
        "",
        f"Until one of the two is done, `engines.py stack-check` prints `{NOT_DECIDED}`.",
    ]
    return lines


def print_offer(root: Path) -> None:
    lines = local_profile_offer(root)
    if lines:
        print()
        print("\n".join(lines))


def selection_part(text: str, letter: str) -> str | None:
    """Brief 450 answer 1: the chosen option's part of the `test selection` parenthesis; the
    whole parenthesis when it names no option, '' when it names others only, None without the
    practice."""
    lines = section(text, "Decision") or []
    found = next((m for m in map(SELECTION.match, lines) if m), None)
    if found is None:
        return None
    inside = found.group(1) or ""
    marks = list(OPTION_MARK.finditer(inside))
    if not marks:
        return inside
    for n, mark in enumerate(marks):
        if mark.group(1) == letter:
            end = marks[n + 1].start() if n + 1 < len(marks) else len(inside)
            return inside[mark.end() : end]
    return ""


def testing_match(root: Path, text: str, letter: str) -> str:
    """Brief 450 answer 2: the rest of the one information line; names settings, never values."""
    part = selection_part(text, letter)
    if part is None:
        return "not compared: the stack ADR has no test selection practice"
    profiles = set(PROFILE_WORD.findall(part))
    if len(profiles) != 1:
        many = "more than one profile" if profiles else "no profile"
        return f"not compared: the test selection practice names {many} for option {letter}"
    paths = [p for p in BACKTICKED.findall(part) if p not in NOT_A_PATH and MAP_ARROW not in p]
    try:
        table = testing_table(root)
    except CheckError as exc:
        return f"not compared: {exc}"
    if table is None:
        return f"not compared: {NO_TABLE}"
    differs = []
    if table["profile"] not in profiles:
        differs.append("profile")
    if not set(paths) <= set(table["always_full"]):
        differs.append("always_full")
    if differs:
        return f"differs from option {letter}: {', '.join(differs)}"
    return f"matches option {letter}"


def runtime_notes(text: str) -> list[str]:
    """Brief #1778 answer 2: one note per option whose parts name no runtime the kit checks."""
    known = ", ".join(STACKS)
    return [
        f"note: option {m.group(1)} names no runtime the kit checks ({known}); "
        "its pins and standards pack will not run"
        for ln in text.splitlines()
        if (m := OPTION.match(ln))
        and not any(p[0] in STACKS for p in option_parts(m.group(2)) or [])
    ]


def licence_notes(root: Path, text: str) -> list[str]:
    """Brief #1785 answer 2: one note per part whose licence is off the project's list; the
    setting is named, never the id; a list not of its form is said once by the caller."""
    allowed = licences.allowed_list(root)
    if allowed is None:
        return []
    return [
        f"note: option {m.group(1)} part {n} licence is not on the allowed list (setting: "
        f"{licences.SETTING}); choosing it needs a project ADR that widens the list (principle 11)"
        for ln in text.splitlines()
        if (m := OPTION.match(ln))
        for n, (_, _, licence) in enumerate(option_parts(m.group(2)) or [], 1)
        if licences.expression(licence) and not licences.passes(licence, allowed)
    ]


def accept_problems(root: Path, text: str, letter: str, name: str) -> list[str]:
    """Brief #1785 answer 3: the refusals of `stack-accept` for option `letter` of the record
    `name` that depend on the record and `agk.toml`; the accept refuses with the first, the check
    prints each."""
    out = []
    if stack_problems(name, accepted_text(text, letter, "a reason")):
        out.append(ACCEPTED_FAILS)
    try:
        testing_copy(root, text, letter)
    except CheckError as exc:
        out.append(str(exc))
    return out


def accepted_text(text: str, letter: str, reason: str) -> str:
    """The record with Status Accepted and Chosen set to the option, as the accept writes it."""
    accepted = STATUS.sub("- Status: Accepted", text, count=1)
    return re.sub(
        r"(?m)^(\s*3\.\s+\*\*Chosen\*\*:) none yet$",
        lambda m: f"{m.group(1)} Option {letter} — {reason}",
        accepted,
        count=1,
    )


ACCEPTED_FAILS = "rule 5: the accepted stack ADR would fail stack-check"


def accept_notes(root: Path, text: str, name: str) -> list[str]:
    """Brief #1785 answer 3: for a Proposed record, each refusal the accept would give."""
    status = STATUS.search(text)
    if not status or status.group(1) != "Proposed":
        return []
    letters = [m.group(1) for m in map(OPTION.match, text.splitlines()) if m]
    return [
        f"note: option {x} cannot be accepted: {p}"
        for x in letters
        for p in accept_problems(root, text, x, name)
    ]


def cmd_stack_check(root: Path) -> int:
    files = sorted(
        p for p in root.glob("docs/adr/*.md") if STACK_NAME.match(p.relative_to(root).as_posix())
    )
    if not files:
        print("ok engines-stack (no stack ADR)")
        return 0
    problems: list[str] = []
    cited = domain_cited(root)
    if cited is None:
        print("not run engines-stack domain fit: [domain] is refused (setting: domain)")
    warns: list[str] = []
    for path in files:
        text = path.read_text(encoding="utf-8")
        problems += stack_problems(path.name, text) or (
            [] if cited is None else domain_fit_problems(text, cited, warns)
        )
    # brief #2399 (ADR-0990): the gate's reading of `## Designs compared`, before the PR
    if designs.refused(root):  # as the domain fit: governance's `designs` step fails on it
        print(f"not run engines-stack designs: {designs.refused(root)}")
    elif designs.skipped(root) is None:
        problems += [f"{p} (path class: {designs.CLASS})" for p in designs.problems(root)]
    for warn in warns:
        print(f"warn engines: {warn}")
    for problem in problems:
        print(f"FAIL engines: {problem}")
    if not problems:
        print("ok engines-stack")
        texts = {path.name: path.read_text(encoding="utf-8") for path in files}
        if declaration(root)[0] is not None:
            for text in texts.values():
                for note in runtime_notes(text):
                    print(note)
        if licences.allowed_list(root) is None:
            print(f"note: the allowed list is not of its form (setting: {licences.SETTING})")
        for name, text in texts.items():
            for note in licence_notes(root, text) + accept_notes(root, text, name):
                print(note)
        stack = accepted_stack(root)
        if stack is not None:
            print(f"info engines: [testing] {testing_match(root, stack[1], stack[2])}")
        if stack is not None and not local_profile_decided(root, stack[1]):
            print(f"info engines: {NOT_DECIDED}")
    return 1 if problems else 0


def cmd_stack_accept(root: Path, opts: dict[str, str]) -> int:
    """Brief #1591 answer 4: the accepting change of `skills/stack/SKILL.md` step 4 in its two
    ordinary commits, Status and Chosen, then the `[testing]` copy; a refusal writes nothing."""
    letter, reason = opts.get("option", ""), opts.get("reason", "").strip()
    if not re.fullmatch(r"[A-C]", letter):
        raise CheckError("rule 5: the option to accept is A, B or C (option --option)")
    if not reason or "\n" in reason:
        raise CheckError("rule 5: the reason is one line (option --reason)")
    work_branch(root, "stack")
    if git(root, "status", "--porcelain").strip():
        raise CheckError("rule 5: the work tree is not clean; stack-accept commits only its change")
    files = sorted(
        p for p in root.glob("docs/adr/*.md") if STACK_NAME.match(p.relative_to(root).as_posix())
    )
    if len(files) != 1:
        raise CheckError("rule 5: there is not exactly one stack ADR (path class docs/adr/)")
    path, text = files[0], files[0].read_text(encoding="utf-8")
    status = STATUS.search(text)
    if not status or status.group(1) != "Proposed" or stack_problems(path.name, text):
        raise CheckError("rule 5: the stack ADR is not a Proposed record that passes stack-check")
    if letter not in [m.group(1) for m in map(OPTION.match, text.splitlines()) if m]:
        raise CheckError(f"rule 5: option {letter} is not an option of the stack ADR")
    for problem in accept_problems(root, text, letter, path.name):  # brief #1785: as stack-check
        raise CheckError(problem)
    adr, rel = f"ADR-{path.name[:4]}", path.relative_to(root).as_posix()
    accepted, count = with_classes(accepted_text(text, letter, reason), accept_classes(root, rel))
    if stack_problems(path.name, accepted):
        raise CheckError(ACCEPTED_FAILS)
    toml = testing_copy(root, text, letter)
    path.write_text(accepted, encoding="utf-8")
    git(root, "commit", "-q", "-m", f"stack: accept option {letter} of {adr}", "--", rel)
    print(f"committed: {adr} Accepted, option {letter} chosen")
    if count:
        print(f"added: Protected classes names {count} classes (setting: {protected.LIST_PATH})")
    if toml is not None:
        (root / "agk.toml").write_text(toml, encoding="utf-8")
        message = f"stack: copy the [testing] values of option {letter} of {adr}"
        git(root, "commit", "-q", "-m", message, "--", "agk.toml")
        print(f"committed: the [testing] values of option {letter} in agk.toml")
    else:
        print(f"unchanged: [testing] already matches option {letter}")
    if load_config(root)["mode"] == "adopt":
        print(BASELINE_NEXT)
    return governance_line(root)


def governance_line(root: Path) -> int:
    """Answer 2: the project's protected-changes check on the change, against the default
    branch; its lines printed, a failure never committed over (rc 1)."""
    branch = load_config(root)["default_branch"]
    base = next((r for r in (f"origin/{branch}", branch) if git_ok(root, r)), branch)
    proc = subprocess.run(  # nosec B603 - a fixed argument list, no shell
        [sys.executable, "-I", str(Path(protected.__file__)), "--base", base],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    print((proc.stdout + proc.stderr).rstrip())
    return 0 if proc.returncode == 0 else 1


def git_ok(root: Path, ref: str) -> bool:
    return bool(git(root, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}", check=False).strip())


def cmd_stack_files(root: Path) -> int:
    """Brief #1592 answer 2 (amendment 201): the foundation writes the chosen stack's build file
    from `kit/templates/stacks/<folder>/`, over the untouched file `init` wrote of the same name
    only; any other (an adopted project's own) is kept, never rewritten. The lock is the stack's
    own tool's, made on the builder's machine. Brief #2072 (amendment 259, ADR-0862): with a
    confirmed parts record the dependencies are its rows, every refusal before any write."""
    from gates.pins import chosen  # noqa: PLC0415 - the step's own reading of the record
    from init import render, slug  # noqa: PLC0415 - the same rendering as init

    found = chosen(root)
    if found is None:
        print("stack-files: not run: no stack chosen")
        return 0
    (folder, name, lock, reader), _ = found
    try:
        rows = record_parts(root, next(k for k, v in STACKS.items() if v[1] == name), reader)
    except CheckError as exc:
        print(f"FAIL engines: {exc}")
        return 1
    listed = root / "config" / "licences.toml"  # brief #1596 answer 2: written once, never over
    wrote = [] if listed.exists() else [listed.relative_to(root).as_posix()]
    if wrote:
        listed.parent.mkdir(parents=True, exist_ok=True)
        listed.write_bytes((TEMPLATES / "licences.toml").read_bytes())
        print("wrote config/licences.toml")
    target, variables = root / name, {"project": slug(root.resolve().name)}
    if target.exists():
        mine = TEMPLATES / name
        untouched = mine.is_file() and target.read_text(encoding="utf-8") == render(
            mine.read_text(encoding="utf-8"), variables, name
        )
        if not untouched or b'mode = "adopt"' in (root / "agk.toml").read_bytes():
            print(f"kept {name}")
            return wrote_line(root, wrote)
    source = TEMPLATES / "stacks" / folder / name
    text = render(source.read_text(encoding="utf-8"), variables, name)
    if isinstance(rows, str):
        target.write_text(text, "utf-8")
        print(f"wrote {name}; make {lock} with the stack's own tool and commit both")
        if rows:
            print(rows)
        return wrote_line(root, [*wrote, name])
    target.write_text(filled(text, reader, rows), "utf-8")
    runtime, dev = (sum(k == kind for _, _, k in rows) for kind in PART_KINDS)
    print(
        f"wrote {name} from {PARTS_RECORD} ({runtime} runtime, {dev} dev parts); "
        f"make {lock} with the stack's own tool and commit both"
    )
    return wrote_line(root, [*wrote, name])


PART_KINDS = ("runtime", "dev")
PARTS_UNCONFIRMED = f"not written from {PARTS_RECORD}: not confirmed (setting: parts.record)"


def record_parts(root: Path, key: str, reader: str) -> list[tuple[str, str, str]] | str:
    """Brief #2072 answers 1, 2 and 4: (name, version, kind) of each non-`stdlib` row of the chosen
    runtime in a confirmed record, sorted by name; with none confirmed the line to print ('' with
    no record). Raises `CheckError` naming the rule and the class or setting, never a value."""
    from gates import parts  # noqa: PLC0415 - build (d)'s one reader of the record
    from gates.pins import EXACT_NPM, EXACT_PY, RUNTIME_NAMES, norm  # noqa: PLC0415

    found = parts.settings(root)
    if isinstance(found, str):
        raise CheckError(found)
    if not parts.confirmed(root):
        if found["record"] == "required":
            raise CheckError(
                "SPEC-0076 rule 3: the build file waits for a confirmed parts record "
                "(setting: parts.record)"
            )
        return PARTS_UNCONFIRMED if (root / PARTS_RECORD).is_file() else ""
    try:
        record = parts.sections((root / PARTS_RECORD).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        record = None
    if record is None:
        raise CheckError(
            f"SPEC-0076 rule 8: the parts record cannot be read (path class: {PARTS_RECORD})"
        )
    mine = [
        r
        for section, rows in record[0].items()
        if RUNTIME_NAMES.get(section.casefold(), key) == key  # another runtime's: not read
        for r in rows
        if r["Part"].casefold() != parts.STDLIB
    ]
    out = []
    for r in mine:
        kind, version = r["Kind"].strip().casefold(), r["Version"].strip()
        exact = EXACT_NPM.match(version) if reader == "npm" else EXACT_PY.match(f"=={version}")
        if kind not in PART_KINDS or not exact or "*" in version:
            raise CheckError(
                "SPEC-0076 rule 8: a record part cannot be written (component class: record part)"
            )
        out.append((r["Part"].strip(), version, kind))
    return sorted(out, key=lambda p: (norm(p[0]), p[0]))


def filled(text: str, reader: str, rows: list[tuple[str, str, str]]) -> str:
    """The rendered template with the record's parts as its dependencies (amendment 259):
    `package.json`'s two groups, or `pyproject.toml`'s one `dependencies = []` line and a
    `[project.optional-dependencies] dev` group when a dev part is named (`Q-PE-2`)."""
    runtime = [(n, v) for n, v, k in rows if k == PART_KINDS[0]]
    dev = [(n, v) for n, v, k in rows if k == PART_KINDS[1]]
    if reader == "npm":
        data = json.loads(text)
        data["dependencies"], data["devDependencies"] = dict(runtime), dict(dev)
        return json.dumps(data, indent=2) + "\n"
    line = f"dependencies = {json.dumps([f'{n}=={v}' for n, v in runtime])}\n"
    if dev:
        group = json.dumps([f"{n}=={v}" for n, v in dev])
        line += f"\n[project.optional-dependencies]\ndev = {group}\n"
    return text.replace("\ndependencies = []\n", f"\n{line}", 1)


def wrote_line(root: Path, wrote: list[str]) -> int:
    """Brief #1829 answer 4: after a write, the classes it met."""
    if wrote:
        print(protected.protected_line(root, wrote))
    return 0


def testing_copy(root: Path, text: str, letter: str) -> str | None:
    """The new `agk.toml` with the option's profile and its `always_full` paths added in the
    `[testing]` table, nothing else changed; None when it already matches."""
    part = selection_part(text, letter)
    profiles = set(PROFILE_WORD.findall(part or ""))
    if len(profiles) != 1:
        raise CheckError(
            f"rule 5: the test selection practice names no one profile for option {letter}"
        )
    if testing_match(root, text, letter) == f"matches option {letter}":
        return None
    profile = profiles.pop()
    paths = [
        p for p in BACKTICKED.findall(part or "") if p not in NOT_A_PATH and MAP_ARROW not in p
    ]
    try:
        source = (root / "agk.toml").read_text(encoding="utf-8")
        old = tomllib.loads(source).get("testing", {})
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        raise CheckError("rule 5: agk.toml cannot be read (setting: testing)") from None
    always = list(dict.fromkeys([*old.get("always_full", []), *paths]))
    new = [f'profile = "{profile}"\n', f"always_full = {json.dumps(always)}\n"]
    lines = source.splitlines(keepends=True)
    start = next((i for i, ln in enumerate(lines) if ln.strip() == "[testing]"), None)
    if start is None:
        out = source + ("" if source.endswith("\n") else "\n") + "\n[testing]\n" + "".join(new)
    else:
        kept, rest, depth = lines[: start + 1], lines[start + 1 :], 0
        for n, line in enumerate(rest):
            code = line.split("#", 1)[0]
            if depth:
                depth += code.count("[") - code.count("]")
                continue
            if line.lstrip().startswith("["):
                kept += new + rest[n:]
                new = []
                break
            if re.match(r"\s*(profile|always_full)\s*=", line):
                depth = code.count("[") - code.count("]")
                continue
            kept.append(line)
        out = "".join(kept + new)
    try:
        table = tomllib.loads(out)["testing"]
    except (tomllib.TOMLDecodeError, KeyError):
        table = {}
    if table.get("profile") != profile or table.get("always_full") != always:
        raise CheckError("rule 5: agk.toml cannot be changed in place (setting: testing)")
    return out


CHOSEN_LINE = re.compile(r"(?m)^\s*3\.\s+\*\*Chosen\*\*:\s+Option ([A-Z])(?: — (.+))?$")
STATUS = re.compile(r"(?m)^- Status: (\w+)\s*$")
DESIGN_CHECK = KIT / "scripts" / "agk" / "check_design.py"


def work_branch(root: Path, what: str) -> str:
    branch = git(root, "branch", "--show-current").strip()
    if not branch or branch == load_config(root)["default_branch"]:
        raise CheckError(f"the work is not on a {what} branch (detached or the default branch)")
    return branch


def base_and_changes(root: Path, base: str | None) -> tuple[str | None, dict[str, str] | None]:
    ref = resolve_base(root, base)
    if ref is None:
        return None, None
    mb = merge_base(root, ref)
    return mb, changed_files(root, mb)


def steps(root: Path, opts: dict[str, str], commit: str, branch: str, fields) -> int:
    mb, changed = base_and_changes(root, opts.get("base"))
    brief = brief_option(opts.get("brief"))
    path, body = prepare(
        root, fields, brief=brief, issues=opts.get("issues"), changed=changed, base=mb
    )
    print(f"Commit message:\n\n{commit}\n")
    print(f"Push command:\n\ngit push -u origin {branch}\n")
    print("Open the pull request from that branch into the default branch with this body.\n")
    print_body(path, body)
    return 0


def cmd_stack_next_steps(root: Path, opts: dict[str, str]) -> int:
    """Brief #273 answer 2: the body of the options pull request, or of the accepting one."""
    branch = work_branch(root, "stack")
    files = sorted(
        p for p in root.glob("docs/adr/*.md") if STACK_NAME.match(p.relative_to(root).as_posix())
    )
    if len(files) != 1:
        raise CheckError("rule 5: there is not exactly one stack ADR (path class docs/adr/)")
    text = files[0].read_text(encoding="utf-8")
    problems = stack_problems(files[0].name, text)
    if problems:
        for problem in problems:
            print(f"FAIL engines: {problem}")
        print("the stack ADR does not pass `stack-check`; no next steps are printed")
        return 1
    line = next((ln for ln in text.splitlines() if ln.startswith("- Requirements:")), "")
    reqs = ", ".join(dict.fromkeys(REQ_ID.findall(line)))
    if not reqs:
        raise CheckError("rule 5: the stack ADR names no requirement on its Requirements line")
    adr = f"ADR-{files[0].name[:4]}"
    today = opts.get("date") or datetime.now(UTC).date().isoformat()
    verified = ("Verified", "`engines.py stack-check` printed `ok engines-stack`")
    status = STATUS.search(text)
    chosen = CHOSEN_LINE.search(text)
    if status and status.group(1) == "Accepted" and chosen:
        letter, reason = chosen.group(1), (chosen.group(2) or "").strip()
        option = next(
            (
                m.group(2)
                for m in map(OPTION.match, text.splitlines())
                if m and m.group(1) == letter
            ),
            "",
        )
        name = option.split(". Trade-offs:", 1)[0].replace(f" {RECOMMENDED}", "").strip()
        name = name.rstrip(".")
        why = f" ({reason})" if reason else ""
        fields = [
            ("Advances", reqs),
            (
                "Build-state row",
                f"{today} {reqs} unchanged, the stack ADR {adr} accepts option {letter}",
            ),
            ("Summary", f"The project's stack is chosen: option {letter}, {name}."),
            (
                "Decisions taken",
                f"{adr} Accepted, option {letter} chosen by the person who owns the stack{why}",
            ),
            ("Questions", "none"),
            verified,
        ]
        code = steps(root, opts, f"stack: accept option {letter} of {adr}", branch, fields)
        print_offer(root)
        return code
    fields = [
        ("Advances", reqs),
        ("Build-state row", f"{today} {reqs} unchanged, the stack options {adr} proposed"),
        ("Summary", "Sets out the stack options for the project, for the architect to choose one."),
        ("Decisions taken", f"none; {adr} is Proposed with the options and Chosen is none yet"),
        ("Questions", "none"),
        verified,
    ]
    return steps(root, opts, f"stack: the options of {adr}", branch, fields)


def cmd_design_next_steps(root: Path, opts: dict[str, str]) -> int:
    """Brief #273 answer 1: the body of a design pull request (`Brief: none (design)`)."""
    req = opts.get("req", "")
    if not REQ_ID.fullmatch(req):
        raise CheckError("the requirement the design serves is not given (option --req)")
    branch = work_branch(root, "design")
    proc = subprocess.run(  # nosec B603 - a fixed argument list, no shell
        [sys.executable, "-I", str(DESIGN_CHECK), "--root", str(root.resolve())],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if proc.returncode != 0:
        print(proc.stdout, end="")
        print("the design does not pass `check_design.py`; no next steps are printed")
        return 1
    folders = sorted(p.name for p in (root / "docs" / "design" / "mockups").glob("*") if p.is_dir())
    mockup = folders[-1] if folders else "none"
    today = opts.get("date") or datetime.now(UTC).date().isoformat()
    fields = [
        ("Advances", req),
        (
            "Build-state row",
            f"{today} {req} unchanged, the design theme and the mockup {mockup} proposed",
        ),
        (
            "Summary",
            "Adds the design theme and a mockup of the first page, for the owner to approve.",
        ),
        ("Decisions taken", "none; the owner approves the mockup by its Approved line"),
        ("Questions", "none"),
        ("Verified", "`check_design.py` printed `ok design`"),
    ]
    return steps(root, opts, f"design: the theme and the mockup {mockup}", branch, fields)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    commands = (
        "questions",
        "vision-write",
        "vision-check",
        "stack-ids",
        "stack-write",
        "stack-check",
        "stack-accept",
        "stack-files",
        "stack-next-steps",
        "design-next-steps",
    )
    if not args or args[0] not in commands:
        print(USAGE, file=sys.stderr)
        return 2
    opts: dict[str, str] = {}
    it = iter(args[1:])
    for arg in it:
        value = next(it, None)
        if arg not in FLAGS or value is None:
            print(USAGE, file=sys.stderr)
            return 2
        opts[arg[2:]] = value
    root = Path(opts.get("root", "."))
    try:
        if args[0] == "questions":
            return cmd_questions(root, opts)
        if args[0] == "vision-write":
            return cmd_vision_write(root, opts)
        if args[0] == "vision-check":
            return cmd_vision_check(root)
        if args[0] == "stack-ids":
            return cmd_stack_ids(root, opts)
        if args[0] == "stack-write":
            return cmd_stack_write(root, opts)
        if args[0] == "stack-check":
            return cmd_stack_check(root)
        if args[0] == "stack-accept":
            return cmd_stack_accept(root, opts)
        if args[0] == "stack-files":
            return cmd_stack_files(root)
        if args[0] == "stack-next-steps":
            return cmd_stack_next_steps(root, opts)
        if args[0] == "design-next-steps":
            return cmd_design_next_steps(root, opts)
        print(USAGE, file=sys.stderr)
        return 2
    except CheckError as exc:
        print(f"FAIL engines: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
