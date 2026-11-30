# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""agk init: install the kit into an empty repository (SPEC-0001).

Usage: python3 scripts/agk/init.py TARGET [--dry-run] [--unreleased]
           [--login-from-env] [--solo] [--approvals chat|github] [--project-tests CMD]
           [--execution local|hosted]
           [--layout plugin [--rehearsal]]

`--layout plugin` (SPEC-0071 rule 2 as amendment 211 proposes, brief #1603, ADR-0683) starts the
project in the clean layout: only the files the migration of rule 8 keeps, the short CLAUDE.md and
`execution = "local"` with the `[kit]` table; no kit script, hook, agent, workflow or guide. It
refuses as `upgrade.py --clean-repo` does: in personal mode, with another `execution`, and until
the rehearsal's proof is held (rule 11) unless `--rehearsal` on the sample project.

The setup flags (SPEC-0062 rule 11, brief #1599, ADR-0679), passed by the steward: the login in
AGK_SETUP_LOGIN on both reviewer lines (never printed), `review_mode = "solo"` with its ADR line
(refused without one person), and `project_tests`.

Standard library only. No network, no git or gh calls, no writes outside TARGET. Reads only
kit/manifest.json (and what it lists) from the kit checkout this script lives in. Refuses
(exit 1) rather than overwrite; nothing is written when any file conflicts.

Install from a release (brief #263 item 8, ADR-0160): the kit files init would install must be
those of the release row of `kit_version` in kit/hashes.json (compared ignoring CRLF and LF), or
init refuses, so unreleased files are never stamped with a release's version. `--unreleased`
installs the checkout as it is, between releases, for the kit's own tests and development.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import tomllib
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from common import (
    LOCAL_RULES,
    PROJECT_AGENT,
    PROJECT_SETTINGS,
    ROUTER_WORKFLOW,
    CheckError,
    detect_default_branch,
    experimental_enabled,
    lf,
    load_config,
    local_rules,
    matches,
    read_list,
    router_names,
    router_wanted,
    with_agent,
    with_router_names,
)
from common import required_checks as configured_checks
from rehearsal import proof_held
from reviewers import parse, render_codeowners

KIT_ROOT = Path(__file__).resolve().parents[2]
MANIFEST = "kit/manifest.json"
TABLE = "kit/hashes.json"
UNRELEASED = "--unreleased"
PLUGINS = "the plugin's kit files"
REF_HINT = (
    "install the plugin at that release's tag: the `ref` of the agk marketplace entry, "
    "as printed below"
)
BRANCH_RULES = "kit/templates/branch-rules.txt"
# A clean project has no workflow, so no `governance` check reports; its ruleset requires the
# conductor's `agk/verdict` status instead (brief #1665, Q-A-1, ADR-0696).
CLEAN_BRANCH_RULES = "kit/templates/branch-rules-clean.txt"
# A project installed straight into local mode: no workflow reports, so no required status check;
# the `Local evidence:` lines do that job (brief #2216, ADR-0917).
LOCAL_BRANCH_RULES = "kit/templates/branch-rules-local.txt"
LOCAL_NEXT = (
    "next: python3 scripts/agk/local_mode.py enter --write (in your own terminal: it disables the "
    "workflows and opens the record issue, docs/guides/local-mode.md)"
)
EXECUTIONS = ("local", "hosted")  # what `--execution` takes; `hybrid` and `pool` stay hand edits
RULESET_LINE = (
    "or run `/agk:ruleset` to apply them (phase 1 now, phase 2 after the first `governance` run)"
)
SCANNER_EXCLUDES = "kit/templates/scanner-excludes.txt"
PLUGIN_SETTINGS = "kit/templates/plugin-settings.txt"
CI_WITHOUT_PLUGIN = " The repository's\nchecks and CI work without the plugin."  # installed only
PLACEHOLDER = "@REPLACE-ME"
MIN_PYTHON = (3, 11)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VAR_RE = re.compile(r"\{\{(\w+)\}\}")
# Front-end and end-to-end test folders that init writes into `test_dirs` beside `tests`, in this
# order, when the repository already holds them (brief #1154, ADR-0490).
FRONT_END_TEST_DIRS = (
    "e2e",
    "tests/e2e",
    "frontend/src/test",
    "frontend/tests",
    "src/__tests__",
    "cypress",
)
TEST_DIRS_LINE = 'test_dirs = ["tests"]'
PYTHON_TEST_NAMES = (
    "*_test.py",
    "test_*.py",
)  # adopt.TEST_PATTERNS; init keeps its default for them
# SPEC-0062 rules 2 and 11 (brief #1599, ADR-0679): what the steward's setup writes in the install.
LOGIN_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})")
LOGIN_ENV = "AGK_SETUP_LOGIN"  # set by the steward from `gh api user`; init runs no command
SETUP_FLAGS = ("--login-from-env", "--solo")
SETUP_USAGE = (
    "[--login-from-env] [--solo] [--approvals chat|github] [--project-tests CMD]"
    " [--execution local|hosted]"
)
SOLO_ADR = (
    "5. Review mode: `solo`, from the person's answer at setup that they run this alone\n"
    "   (SPEC-0062 rule 2 as amendment 208 proposes); the steward records it as a `Setup:`\n"
    "   entry and never changes it later.\n"
)

# SPEC-0071 rule 2 (brief #1603, ADR-0683): the clean layout from the first commit. The kit files
# a clean project keeps are upgrade.py's CLEAN_KEPT (a test keeps the two equal; init imports no
# module that runs a process); every file the kit renders for the project stays, as rule 8 keeps it.
LAYOUT_USAGE = "[--layout plugin [--rehearsal]]"
CLEAN_KEPT = (
    ".gitignore",
    "CLAUDE.md",
    "LICENSE-AGK",
    ".github/ISSUE_TEMPLATE/",
    ".github/PULL_REQUEST_TEMPLATE.md",
    "agk.toml",
)
CLEAN_TEMPLATE = "kit/templates/clean-claude.md"
LAYOUT_LINE = (
    'layout: plugin; the kit runs from the plugin at [kit] plugin_version, execution = "local" '
    "(SPEC-0071 rules 2, 5 and 6)"
)
EXECUTION_LINE = re.compile(r'(?m)^# execution = "hosted"$')


class Refusal(Exception):
    """Exit 1: nothing is written."""


def check_interpreter(version: tuple[int, ...]) -> str | None:
    if tuple(version[:2]) < MIN_PYTHON:
        return "Python 3.11 or newer is required (path class scripts/agk/: the checks use tomllib)"
    return None


def slug(name: str) -> str:
    out = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return out or "project"


def stamped(target: Path, today: str) -> tuple[str, str]:
    """(installed date, default branch): reused from an install, else today and detected."""
    date, branch = None, None
    for rel, getter in (
        ("agk.toml", lambda d: d),
        ("pyproject.toml", lambda d: d.get("tool", {}).get("agk", {})),
    ):
        path = target / rel
        if not path.is_file():
            continue
        try:
            section = getter(tomllib.loads(path.read_text(encoding="utf-8")))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
            continue
        value = section.get("installed")
        if date is None and isinstance(value, str) and DATE_RE.match(value):
            date = value
        value = section.get("default_branch")
        if branch is None and isinstance(value, str) and value:
            branch = value
    return date or today, branch or detect_default_branch(target) or "main"


def install_mode(target: Path) -> str | None:
    """ "init" or "adopt" when TARGET already carries an agk install, else None.

    Reads the stamp as text (agk.toml `mode`, or a `[tool.agk]` table of an earlier install).
    """
    path = target / "agk.toml"
    if path.is_file():
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None
        match = re.search(r'(?m)^mode\s*=\s*"(\w+)"', text)
        if match:
            return match.group(1)
    pyproject = target / "pyproject.toml"
    if pyproject.is_file():
        try:
            if re.search(r"(?m)^\[tool\.agk\]", pyproject.read_text(encoding="utf-8")):
                return "init"
        except (OSError, UnicodeDecodeError):
            return None
    return None


def render(text: str, variables: dict[str, str], source: str) -> str:
    def sub(match: re.Match) -> str:
        name = match.group(1)
        if name not in variables:
            raise Refusal(f"template {source} uses an unknown variable")
        return variables[name]

    return VAR_RE.sub(sub, text)


def found_test_dirs(target: Path) -> list[str]:
    """The folders of `FRONT_END_TEST_DIRS` that TARGET holds, in that order; none when TARGET
    already has an agk.toml, whose own list a re-run renders back (`existing_test_dirs`)."""
    if (target / "agk.toml").exists():
        return []
    return [d for d in FRONT_END_TEST_DIRS if (target / d).is_dir()]


def existing_test_dirs(target: Path) -> list[str] | None:
    """Brief #1899 (ADR-0787): the `test_dirs` list of TARGET's existing agk.toml, which a re-run
    renders back as `stamped` does `installed` (SPEC-0001 rule 14), read by `load_config` as one
    folder per entry (ADR-0769); None when there is no file, it is not TOML, or the value is not a
    list of strings. With an agk.toml present, `load_config` reads no pyproject.toml (Q-1898-1)."""
    if not (target / "agk.toml").is_file():
        return None
    try:
        value = load_config(target)["test_dirs"]
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    if isinstance(value, list) and all(isinstance(i, str) for i in value):
        return value
    return None


def test_dirs_line(rendered: str, dirs: list[str]) -> str:
    """The rendered agk.toml with DIRS on its `test_dirs` line, in the kit's form."""
    line = "test_dirs = " + json.dumps(dirs)
    return re.sub(rf"(?m)^{re.escape(TEST_DIRS_LINE)}$", lambda _m: line, rendered, count=1)


def with_test_dirs(rendered: str, added: list[str]) -> str:
    """The rendered agk.toml with ADDED after `tests` on its `test_dirs` line."""
    return test_dirs_line(rendered, ["tests", *added]) if added else rendered


def found_test_patterns(target: Path):
    """Brief #1891 answer 4 (ADR-0785): (patterns to write after `test_dirs`, or None to keep the
    template's bytes; the detection's scan). A re-run reuses a stamped `test_patterns` list, so it
    compares against the same rendered file; an empty tree, or one whose patterns are all Python
    names (`test_*.py`, `*_test.py`), keeps the template byte for byte."""
    from adopt import scan_tests  # adopt imports this module; kit-only, as this file is

    scan = scan_tests(target)
    path = target / "agk.toml"
    if path.exists():
        try:
            value = tomllib.loads(path.read_text(encoding="utf-8")).get("test_patterns")
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
            return None, scan
        if isinstance(value, list) and all(isinstance(i, str) for i in value):
            return value, scan
        return None, scan
    python_only = bool(scan.patterns) and all(p in PYTHON_TEST_NAMES for p in scan.patterns)
    if not (scan.found or scan.stacks) or python_only:
        return None, scan  # an empty or Python-only tree keeps the template (Q-AN-4)
    return scan.patterns, scan


def test_notes(scan, patterns: list[str] | None) -> list[str]:
    """Answer 6's line for init, against the patterns init writes (or the default it keeps)."""
    from adopt import unreached_lines

    return unreached_lines(scan, ["test_*.py"] if patterns is None else patterns)


def with_test_patterns(rendered: str, patterns: list[str] | None) -> str:
    """The rendered agk.toml with a `test_patterns` line after its `test_dirs` line."""
    if patterns is None:
        return rendered
    line = "test_patterns = " + json.dumps(patterns)
    return re.sub(r"(?m)^(test_dirs = .*)$", lambda m: f"{m[1]}\n{line}", rendered, count=1)


def setup_login() -> str | None:
    """The signed-in login the steward read with `gh api user` into AGK_SETUP_LOGIN, or None;
    never printed."""
    login = os.environ.get(LOGIN_ENV, "").strip()
    return login if LOGIN_RE.fullmatch(login) else None


def setup_args(args: list[str]) -> tuple[list[str], dict]:
    """The setup flags (`--login-from-env`, `--solo`, `--project-tests CMD`, `--execution WORD`)
    out of ARGS; an `--execution` word other than `local` or `hosted` is refused, naming the
    setting (brief #2216)."""
    setup: dict = {}
    rest = []
    words = iter(args)
    for word in words:
        if word in SETUP_FLAGS:
            setup[word.lstrip("-").replace("-from-env", "")] = True
        elif word == "--project-tests":
            setup["project_tests"] = next(words, "")
        elif word == "--execution":
            setup["execution"] = next(words, "")
            if setup["execution"] not in EXECUTIONS:
                raise Refusal("--execution takes local or hosted (setting: execution)")
        elif word == "--approvals":  # brief #2229 answer 2 (ADR-0920)
            setup["approvals"] = next(words, "")
            if setup["approvals"] not in ("chat", "github"):
                raise Refusal("--approvals takes chat or github (setting: steward.approvals)")
        else:
            rest.append(word)
    if setup.pop("login", False):
        login = setup_login()
        if login is None:
            raise Refusal(f"the signed-in login cannot be read (setting: {LOGIN_ENV})")
        setup["login"] = login
    return rest, setup


def layout_args(args: list[str]) -> tuple[list[str], bool, bool] | None:
    """(the rest, clean, rehearsal) out of ARGS, or None for a usage error: `--layout` takes only
    `plugin`, and `--rehearsal` only beside it."""
    rest, clean, rehearsal = [], False, False
    words = iter(args)
    for word in words:
        if word == "--layout":
            if next(words, None) != "plugin" or clean:
                return None
            clean = True
        elif word == "--rehearsal":
            rehearsal = True
        else:
            rest.append(word)
    if rehearsal and not clean:
        return None
    return rest, clean, rehearsal


def clean_refusal(target: Path, rehearsal: bool) -> None:
    """The refusals of rule 8 and rule 11 before any write, naming the setting or the proof, never
    a value: personal mode, an `execution` other than local in TARGET's agk.toml, and no proof."""
    data: dict = {}
    if (target / "agk.toml").exists():
        try:
            data = tomllib.loads((target / "agk.toml").read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
            raise Refusal("agk.toml is not readable TOML (path class agk.toml)") from None
    if "personal" in data:
        raise Refusal("personal mode keeps the kit out of the product already (setting: forge)")
    if data.get("execution", "local") != "local":
        raise Refusal("the clean layout runs only in local mode (setting: execution)")
    if not rehearsal and not proof_held(KIT_ROOT):
        raise Refusal(
            "the rehearsal's four figures are not written and accepted yet (the proof of SPEC-0071 "
            "rule 11, rehearsal.py check); only --rehearsal on a sample project runs"
        )


def clean_kept(rel: str) -> bool:
    return rel in CLEAN_KEPT or rel.startswith(tuple(r for r in CLEAN_KEPT if r.endswith("/")))


def clean_claude(variables: dict[str, str]) -> str:
    """The short project CLAUDE.md of rule 2, from the plugin's template."""
    short = {"project": variables["project"], "kit_version": variables["kit_version"]}
    return render((KIT_ROOT / CLEAN_TEMPLATE).read_text(encoding="utf-8"), short, CLEAN_TEMPLATE)


def clean_toml(text: str, version: str) -> str:
    """agk.toml in the clean layout: `execution = "local"` (rule 5) and the `[kit]` table last."""
    text, count = EXECUTION_LINE.subn('execution = "local"', text, count=1)
    if not count and not re.search(r'(?m)^execution = "local"$', text):  # `--execution local`
        raise Refusal("the agk.toml template has no execution line (path class kit/templates/)")
    sep = "" if text.endswith("\n") else "\n"
    return f'{text}{sep}\n[kit]\nlayout = "plugin"\nplugin_version = "{version}"\n'


def apply_clean(items: dict[str, bytes], kit_files: set[str], variables: dict[str, str]) -> None:
    """Drops every kit file but rule 2's, and writes the short CLAUDE.md and the clean agk.toml."""
    for rel in [r for r in items if r in kit_files and not clean_kept(r)]:
        del items[rel]
    if "CLAUDE.md" in items:
        items["CLAUDE.md"] = clean_claude(variables).encode("utf-8")
    toml = clean_toml(items["agk.toml"].decode("utf-8"), variables["kit_version"])
    items["agk.toml"] = toml.encode("utf-8")


def apply_setup(items: dict[str, bytes], setup: dict | None) -> None:
    """The steward's setup in the install (SPEC-0062 rule 11): the reviewers file, the settings
    and, for solo, the ADR's line. Refused, naming the setting, when solo has no one person."""
    if not setup:
        return
    text = {rel: items[rel].decode("utf-8") for rel in ("config/reviewers.yaml", "agk.toml")}
    adr = next(rel for rel in items if rel.startswith("docs/adr/0001-"))
    text[adr] = items[adr].decode("utf-8")
    if setup.get("login"):
        text["config/reviewers.yaml"] = text["config/reviewers.yaml"].replace(
            PLACEHOLDER, "@" + setup["login"]
        )
        text[adr] = "".join(
            line for line in text[adr].splitlines(True) if "placeholder handle" not in line
        )
    if setup.get("solo"):
        if PLACEHOLDER in text["config/reviewers.yaml"]:
            raise Refusal("solo needs one person in config/reviewers.yaml (setting: review_mode)")
        text["agk.toml"] = re.sub(
            r'(?m)^review_mode = "team"$', 'review_mode = "solo"', text["agk.toml"]
        )
        text[adr] = text[adr].replace("\n## Consequences", SOLO_ADR + "\n## Consequences", 1)
    if setup.get("execution") == "local":  # brief #2216: the top-level line, above every table
        text["agk.toml"], count = EXECUTION_LINE.subn('execution = "local"', text["agk.toml"], 1)
        if not count:
            raise Refusal("the agk.toml template has no execution line (path class kit/templates/)")
    if setup.get("approvals"):  # brief #2229 answer 2 (ADR-0920): the person's choice, kept
        if re.search(r"(?m)^\[steward\]", text["agk.toml"]):
            raise Refusal("agk.toml has a [steward] table already (setting: steward.approvals)")
        sep = "" if text["agk.toml"].endswith("\n") else "\n"
        text["agk.toml"] += f'{sep}\n[steward]\napprovals = "{setup["approvals"]}"\n'
    if "project_tests" in setup:
        line = "project_tests = " + json.dumps(setup["project_tests"])
        text["agk.toml"] = re.sub(r"(?m)^project_tests = .*$", lambda _: line, text["agk.toml"])
    items.update({rel: value.encode("utf-8") for rel, value in text.items()})


def path_class(rel: str, entries: list[str]) -> str:
    for entry in entries:
        if matches(rel, entry):
            return entry
    return rel.split("/", 1)[0] + "/" if "/" in rel else "(repository root)"


def build_items(
    target: Path, today: str, setup: dict | None = None, clean: bool = False
) -> tuple[list[tuple[str, bytes]], list[str], str]:
    """Every file init manages as (relative path, content), protected entries, default branch."""
    manifest = json.loads((KIT_ROOT / MANIFEST).read_text(encoding="utf-8"))
    date, branch = stamped(target, today)
    variables = {
        "project": slug(target.name),
        "date": date,
        "kit_version": manifest["kit_version"],
        "default_branch": branch,
    }
    items: dict[str, bytes] = {}
    extra = manifest.get("experimental", []) if experimental_enabled(target) else []
    for rel in [*manifest["verbatim"], *extra]:
        items[rel] = kit_bytes(KIT_ROOT / rel)
    for dest, src in manifest["templates"].items():
        text = (KIT_ROOT / src).read_text(encoding="utf-8")
        rendered = render(text, variables, src)
        if dest == "agk.toml":
            reused = existing_test_dirs(target)
            if reused is None:
                rendered = with_test_dirs(rendered, found_test_dirs(target))
            else:
                rendered = test_dirs_line(rendered, reused)
            rendered = with_test_patterns(rendered, found_test_patterns(target)[0])
        items[dest] = rendered.encode("utf-8")
    if ROUTER_WORKFLOW in items:
        items[ROUTER_WORKFLOW] = router_bytes(target, items[ROUTER_WORKFLOW], items["agk.toml"])
    name_agent(items)
    apply_setup(items, setup)
    if clean:
        apply_clean(items, {*manifest["verbatim"], *extra}, variables)
    codeowners = render_codeowners(parse(items["config/reviewers.yaml"].decode("utf-8")))
    items[".github/CODEOWNERS"] = codeowners.encode("utf-8")
    entries = read_list(items["config/protected-paths.txt"].decode("utf-8"))
    return sorted(items.items()), entries, branch


def name_agent(items: dict[str, bytes]) -> None:
    """The steward as the project's agent, after the copy step (SPEC-0066 rule 2, ADR-0663)."""
    if PROJECT_SETTINGS in items:
        items[PROJECT_SETTINGS] = with_agent(items[PROJECT_SETTINGS], PROJECT_AGENT)


def router_bytes(target: Path, kit: bytes, rendered_toml: bytes) -> bytes:
    """The router with its `workflow_run` list written (brief #285): the kit's names, then each
    workflow of TARGET that holds a check of `required_checks` (from the target's agk.toml when it
    has one, else from the rendered template). Unchanged when either cannot be read."""
    try:
        text = kit.decode("utf-8")
        if (target / "agk.toml").is_file():
            required = configured_checks(target)
        else:
            value = tomllib.loads(rendered_toml.decode("utf-8")).get("required_checks")
            required = value if isinstance(value, list) else ["proof", "governance"]
    except (CheckError, OSError, UnicodeDecodeError, ValueError):
        return kit
    base = router_names(text)
    if base is None:
        return kit
    names = router_wanted(target, [str(x) for x in required], base)
    return (with_router_names(text, names) or text).encode("utf-8")


def kit_bytes(path: Path) -> bytes:
    """A kit file as the kit ships it: LF line ends, whatever the plugin cache holds (brief #263
    item 7; the plugin cache on Windows is unpacked with CRLF)."""
    return lf(path.read_bytes())


# Created when absent, left as it is when it exists (never compared, so never a conflict).
CREATE_ONLY = ("docs/runs/residuals.md", "docs/runs/flakes.md", ".gitattributes")


def passes_symlink(target: Path, rel: str) -> bool:
    current = target
    for part in Path(rel).parts:
        current = current / part
        if current.is_symlink():
            return True
    return False


def classify(target: Path, items: list[tuple[str, bytes]], entries: list[str]):
    """Plan entries: (relative path, action, content, detail)."""
    plan: list[tuple[str, str, bytes, str]] = []
    for rel, content in items:
        path = target / rel
        cls = path_class(rel, entries)
        if passes_symlink(target, rel):
            plan.append((rel, "conflict", content, f" (path class {cls}: symlink)"))
        elif not path.exists():
            plan.append((rel, "create", content, ""))
        elif path.is_file() and lf(path.read_bytes()) == lf(content):
            plan.append((rel, "unchanged", content, ""))
        elif path.is_file() and rel in CREATE_ONLY:
            plan.append((rel, "unchanged", content, ""))
        else:
            plan.append((rel, "conflict", content, f" (path class {cls}: differs)"))
    return plan


ISSUES_NOTICE = (
    "notice: the workflows drift-audit.yml, metrics.yml and product-report.yml write GitHub "
    "issues with the workflow token (`issues: write`); delete a workflow file if the repository "
    "must not allow that."
)


ISSUES_WARNING = (
    "warning: those workflows need Issues enabled on the repository (Settings, General, "
    "Features); with Issues disabled they cannot write their issues and fail. "
    "`agk doctor` checks the setting (issues-disabled)."
)


def plugin_settings() -> str:
    """The print-only settings entries for the plugin, at this kit's version."""
    manifest = json.loads((KIT_ROOT / MANIFEST).read_text(encoding="utf-8"))
    text = (KIT_ROOT / PLUGIN_SETTINGS).read_text(encoding="utf-8").rstrip()
    return text.replace("{{kit_version}}", manifest["kit_version"])


def print_branch_rules(branch: str, tool: str = "init", layout: str = "installed") -> None:
    print(f"Apply by hand on GitHub to the default branch `{branch}` ({tool} configures nothing):")
    if layout == "plugin":  # no scripts, hooks or workflows to name (brief #1665)
        print((KIT_ROOT / CLEAN_BRANCH_RULES).read_text(encoding="utf-8").rstrip())
        print()
        print(plugin_settings().replace(CI_WITHOUT_PLUGIN, ""))
        return
    if layout == "local":  # brief #2216: no required check; ruleset.py applies the hosted rules
        print((KIT_ROOT / LOCAL_BRANCH_RULES).read_text(encoding="utf-8").rstrip())
        print(LOCAL_NEXT)
    else:
        print((KIT_ROOT / BRANCH_RULES).read_text(encoding="utf-8").rstrip())
        print(RULESET_LINE)
    print()
    print((KIT_ROOT / SCANNER_EXCLUDES).read_text(encoding="utf-8").rstrip())
    print()
    print(plugin_settings())
    print()
    print(ISSUES_NOTICE)
    print(ISSUES_WARNING)


def block_text(data: bytes) -> bytes:
    """The text of a marked block, as `kit_hashes.normalized` hashes it (init imports no module that
    runs a process, so it is repeated here; a test keeps the two equal)."""
    return data.rstrip(b"\n") + b"\n"


def release_problem(kit_root: Path) -> str | None:
    """None when every kit file init or adopt installs (every template it renders, every source of
    a marked block) is one the release row of `kit_version` lists, CRLF read as LF; otherwise the
    refusal, naming the release."""
    manifest = json.loads((kit_root / MANIFEST).read_text(encoding="utf-8"))
    version = str(manifest["kit_version"])
    problem = f"{PLUGINS} are not those of release {version} (path class {TABLE})"
    try:
        row = json.loads((kit_root / TABLE).read_text(encoding="utf-8"))["releases"][version]
    except (OSError, ValueError, KeyError, TypeError):
        return problem
    if not isinstance(row, dict):
        return problem

    adopt = manifest.get("adopt") or {}
    wanted = {
        "verbatim": [*manifest["verbatim"], *manifest.get("experimental", [])],
        "templates": sorted(
            {*manifest["templates"].values(), *(adopt.get("templates") or {}).values()}
        ),
    }  # the paths of kit_hashes.snapshot_of, whose digests are of the bytes as released
    for name, paths in wanted.items():
        listed = row.get(name) if isinstance(row.get(name), dict) else {}
        for rel in paths:
            path = kit_root / rel
            if path.is_file():
                digest = hashlib.sha256(lf(path.read_bytes())).hexdigest()
                if digest not in (listed.get(rel) or []):
                    return problem
    # the files written as marked blocks, hashed as kit_hashes.snapshot_of does (ADR-0200)
    blocks = row.get("blocks") if isinstance(row.get("blocks"), dict) else {}
    sources = adopt.get("block_sources") or {}
    for rel in sorted(set(adopt.get("blocks") or {}) - set(manifest.get("rendered") or [])):
        path = kit_root / sources.get(rel, rel)
        if path.is_file():
            digest = hashlib.sha256(block_text(lf(path.read_bytes()))).hexdigest()
            if digest not in (blocks.get(rel) or []):
                return problem
    return None


def write_local_rules(target: Path, entries: list[str]) -> bool | None:
    """The plugin's permission rules for this machine, uncommitted, as the migration writes them
    (ADR-0612 decision 4, brief #2218); a person's own file is kept. None when it cannot write."""
    local = target / LOCAL_RULES
    rules = local_rules(KIT_ROOT)
    if rules is None:
        print(f"notice: the plugin's settings cannot be read; {LOCAL_RULES} was not written")
        return False
    if local.exists():
        print(f"kept {LOCAL_RULES}: add the plugin's permission rules to it by hand")
        return False
    try:
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_bytes(rules)
    except OSError:
        print(f"error: cannot write {LOCAL_RULES} (path class {path_class(LOCAL_RULES, entries)})")
        return None
    print(f"write {LOCAL_RULES} (the plugin's permission rules for this machine; uncommitted)")
    return True


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    dry_run = "--dry-run" in args
    unreleased = UNRELEASED in args
    rest = [a for a in args if a not in ("--dry-run", UNRELEASED)]
    try:
        rest, setup = setup_args(rest)
    except Refusal as exc:
        print(f"refused: {exc}")
        return 1
    layout = layout_args(rest)
    if layout is None or len(layout[0]) != 1 or layout[0][0].startswith("-"):
        print(
            f"usage: init.py TARGET [--dry-run] [--unreleased] {SETUP_USAGE} {LAYOUT_USAGE}",
            file=sys.stderr,
        )
        return 2
    rest, clean, rehearsal = layout
    shown = "plugin" if clean else "local" if setup.get("execution") == "local" else "installed"
    try:
        problem = check_interpreter(tuple(sys.version_info[:3]))
        if problem:
            raise Refusal(problem)
        target = Path(rest[0])
        if not target.is_dir():
            raise Refusal("TARGET is not an existing directory (path class: the target root)")
        target = target.resolve()
        if target == KIT_ROOT or KIT_ROOT in target.parents:
            raise Refusal("TARGET is the kit checkout or inside it (path class kit/)")
        if install_mode(target) == "adopt":
            raise Refusal("TARGET was installed by adopt (path class agk.toml); init refuses")
        if clean:
            clean_refusal(target, rehearsal)
            if setup.get("execution") == "hosted":
                raise Refusal("the clean layout runs only in local mode (setting: execution)")
        not_released = release_problem(KIT_ROOT)
        if not_released and not unreleased:
            print(f"refused: {not_released}; {REF_HINT}; nothing was written")
            print(plugin_settings())
            return 1
        today = datetime.now(UTC).date().isoformat()
        items, entries, branch = build_items(target, today, setup, clean)
        plan = classify(target, items, entries)
    except Refusal as exc:
        print(f"refused: {exc}")
        return 1
    except (OSError, ValueError, KeyError) as exc:
        print(f"error: cannot read the kit sources ({type(exc).__name__})")
        return 3

    if not_released:
        print(f"notice: {UNRELEASED}: {not_released.replace(PLUGINS, 'the kit files', 1)}")
    for rel, action, _, detail in plan:
        print(f"{action} {rel}{detail}")
    if clean:
        print(LAYOUT_LINE)
    added = found_test_dirs(target)
    if added:
        print(f"test_dirs: added {', '.join(added)} (front-end and end-to-end test folders found)")
    patterns, scan = found_test_patterns(target)
    if patterns is not None and not (target / "agk.toml").exists():
        print(f"test_patterns: {json.dumps(patterns)} (test files or a stack manifest found)")
    for line in test_notes(scan, patterns):
        print(line)
    if any(action == "conflict" for _, action, _, _ in plan):
        print("refused: existing files differ; nothing was written (merging is `agk adopt`)")
        print_branch_rules(branch, "init", shown)
        return 1

    created = [(rel, content) for rel, action, content, _ in plan if action == "create"]
    if dry_run:
        print(f"dry run: {len(created)} files would be created; nothing was written")
    else:
        for rel, content in created:
            path = target / rel
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
            except OSError:
                print(f"error: cannot write {rel} (path class {path_class(rel, entries)})")
                return 3
        print(f"installed {len(created)} files" if created else "nothing to do")
        if clean and write_local_rules(target, entries) is None:
            return 3
    if not (target / ".git").exists():
        print("notice: TARGET is not a git work tree; the checks need git")
    if PLACEHOLDER in dict(items)["config/reviewers.yaml"].decode("utf-8"):
        print(f"notice: config/reviewers.yaml maps `maintainers` to the placeholder {PLACEHOLDER}")
    print_branch_rules(branch, "init", shown)
    return 0


if __name__ == "__main__":
    sys.exit(main())
