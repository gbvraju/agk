"""A role's words match its guard and its start prompt (brief #2053, ADR-0851; REQ-071).

Answer 1: every command a role's files tell it to run is judged by that role's own guard
(`decide` of the hook its agent file's front matter names), or, for a role with no hook, by the
`deny` and `ask` entries of `.claude/settings.json`. Answer 2: every start of a builder is a row of
`STARTS`, judged by what it sends through a stub adapter (brief #2616, ADR-1067): a supervised
start sends its kind's job line once, a person's none. Answer 3: no role's files both
ban and order one form. Answer 4: the known mismatches are strict expected failures by name, so the
pull request that fixes one removes its entry. Files only (and the fixture `git`); no network, no
model, no subprocess per form.
"""

from __future__ import annotations

import ast
import fnmatch
import importlib
import itertools
import json
import os
import re
import shutil
import sys
import tempfile
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parents[2]
HOOKS = KIT / ".claude" / "hooks"
AGENTS = KIT / ".claude" / "agents"
RUNTIME = KIT / "kit" / "templates" / "runtime"
SCRIPTS = KIT / "scripts" / "agk"
sys.path.insert(0, str(HOOKS))
sys.path.insert(0, str(SCRIPTS))
if not (KIT / "kit" / "manifest.json").is_file():  # an install, or a copy of the kit's tests
    pytest.skip("reads the kit's own files (kit/ is kit-only)", allow_module_level=True)

# The watchdog's world for the resume row of STARTS (brief #2616): a gh stub, a builder record.
from test_autopilot_build_jobs import fix_list  # noqa: E402
from test_conductor_watchdog import stub, world  # noqa: E402, F401
from test_watchdog_builders import builders, watchdog  # noqa: E402, F401

# The one guide paragraph addressed to a role, by its opening words (answer 1).
ROLE_PARAGRAPHS = {"conductor": [("docs/guides/getting-started.md", "3. **Start the conductor.**")]}
SHA = "0123456789abcdef0123456789abcdef01234567"
WHEN = "2026-11-27T10:00:00Z"
# Placeholder class -> its filled value; {file} and {dir} sit under a temp `agk-conductor-<name>`.
FILL = {
    "number": ("7", ("<n>", "<N>", "<number>", "<pr>", "<job id>", "<check run id>")),
    "sha": (SHA, ("<sha>", "<head>", "<that sha>", "<full head>")),
    "session": ("s1", ("<session>", "<session name>", "<id>", "<name>", "<a short name>")),
    "time": (WHEN, ("<last line read>", "<the time of your previous Report:>", "<time>")),
    "file": (
        "{file}",
        (
            "<file>",
            "<that file>",
            "<body file>",
            "<title file>",
            "<the scratch file>",
            "FILE",
            "<path>",
        ),
    ),
    "dir": ("{dir}", ("<scratch directory>", "<s>", "<scratch>")),
    "text": ("one line", ("<one line>", "<message>")),
    "cap": ("3", ("<used>", "<cap>")),
    "unit": ("hours", ("<unit>",)),
    "adapter": ("{adapter}", ("<launch_adapter>",)),
    "branch": ("claude/brief-7", ("<branch>",)),
    "kind": ("build", ("<kind>",)),
}
# The forms whose guard reads a path written plainly, so a temp folder with a space is refused at
# them: the bundle's `>` target (architect guard rule 9); a guard change, not a form (Q-2288-1).
PLAIN = [("architect-review", ".claude/agents/architect-review.md", "review_bundle.py")]
# The scratch folder each guard reads as its own, directly in the system temp folder.
SCRATCH = {"architect-review": "agk-review-r{pid}", "architect": "agk-review-r{pid}"}
SPAN = re.compile(r"`([^`]+)`")
FULL = re.compile(
    r'^python3?\s+(?:-I\s+)?(?:scripts/agk/|<kit>/|"<plugin>/scripts/agk/)(\w+\.py)"?'
)
SHORT = re.compile(r"^(\w+\.py)\s+[a-z-][^`]*$")
ITEM = re.compile(r"^\s*(?:[-*]|\d+\.)\s")
ELIDED = re.compile(r"\.\.\.|\u2026")
SHORT_AFTER = re.compile(r"\b(?:run|start|with|after)(?: exactly)?\s*$")
NOT_AFTER = re.compile(r"\b(?:never|not|no)\s+(?:run|start)\s*$", re.I)


@dataclass(frozen=True)
class Form:
    role: str
    where: str  # file:line, the place a failure names
    text: str  # as the role file writes it

    @property
    def file(self) -> str:
        return self.where.rsplit(":", 1)[0]


@dataclass
class Role:
    name: str
    guard: str | None  # module name, or None: judged by .claude/settings.json
    flag: str | None
    tools: list[str]
    sources: list[Path] = field(default_factory=list)


def front_matter(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    return text.split("---", 2)[1] if text.startswith("---") else ""


def roles() -> dict[str, Role]:
    """Every agent file's role, its guard from the `PreToolUse` hook and its sources."""
    found = {}
    for agent in sorted(AGENTS.glob("*.md")):
        head = front_matter(agent)
        hook = re.search(r"\.claude/hooks/(\w+)\.py(?:\s+(--[a-z]+))?", head)
        tools = re.search(r"^tools:\s*(.+)$", head, re.M)
        role = Role(
            agent.stem,
            hook.group(1) if hook else None,
            hook.group(2) if hook else None,
            [t.strip() for t in tools.group(1).split(",")] if tools else ["*"],
        )
        role.sources = [agent]
        if (RUNTIME / f"{agent.stem}.txt").is_file():
            role.sources.append(RUNTIME / f"{agent.stem}.txt")
        for skill in sorted(set(re.findall(r"skills/([\w-]+)/SKILL\.md", agent.read_text()))):
            role.sources.append(KIT / "skills" / skill / "SKILL.md")
        found[agent.stem] = role
    return found


def rel(path: Path) -> str:
    return path.relative_to(KIT).as_posix() if path.is_relative_to(KIT) else path.name


def runs_commands(role: Role) -> bool:
    """A role whose tools hold no shell runs no command, so its files name only inputs."""
    return "*" in role.tools or "Bash" in role.tools


def paragraphs(path: Path) -> list[tuple[int, str]]:
    """(first line, text) of each paragraph, lines joined, and each line of a fenced block alone."""
    out, start, lines, fenced = [], 0, [], False
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip().startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            out.append((number, f"`{line.strip()}`"))
        elif line.strip():
            if lines and ITEM.match(line):
                out.append((start, " ".join(lines)))
                start, lines = 0, []
            start = start or number
            lines.append(line.strip())
        elif lines:
            out.append((start, " ".join(lines)))
            start, lines = 0, []
    if lines:
        out.append((start, " ".join(lines)))
    return out


def guide_paragraphs(role: str) -> list[tuple[str, int, str]]:
    """The guide paragraph of ROLE_PARAGRAPHS: from its opening words to the next numbered item."""
    out = []
    for name, opening in ROLE_PARAGRAPHS.get(role, []):
        lines = (KIT / name).read_text(encoding="utf-8").splitlines()
        for number, line in enumerate(lines, 1):
            if line.strip().startswith(opening):
                body = itertools.takewhile(
                    lambda x: x.strip() and not re.match(r"\s*\d+\. \*\*", x), lines[number:]
                )
                out.append((name, number, " ".join([line.strip(), *(x.strip() for x in body)])))
    return out


def forms_in(role: str, name: str, items: list[tuple[int, str]]) -> list[Form]:
    out = []
    for number, text in items:
        for match in SPAN.finditer(text):
            span = match.group(1).strip()
            short = SHORT.match(span)
            if FULL.match(span):
                out.append(Form(role, f"{name}:{number}", span))
            elif short and (SCRIPTS / short.group(1)).is_file():
                before = text[: match.start()]
                if SHORT_AFTER.search(before) and not NOT_AFTER.search(before):
                    out.append(Form(role, f"{name}:{number}", f"python3 scripts/agk/{span}"))
    return out


def role_forms(role: Role) -> list[Form]:
    out = []
    for source in role.sources:
        out += forms_in(role.name, rel(source), paragraphs(source))
    for name, number, text in guide_paragraphs(role.name):
        out += forms_in(role.name, name, [(number, text)])
    return out


def alternatives(text: str) -> list[str]:
    """`a|b` alternatives of one word expanded (`python3|python`, `--json|--all`)."""
    words = [w.split("|") if "|" in w and "<" not in w else [w] for w in text.split(" ")]
    return [" ".join(choice) for choice in itertools.product(*words)]


def fill(text: str, scratch: dict[str, str]) -> str:
    """The form with every placeholder of FILL filled as a person types it: a path inside the
    form's own quotes, so a form that drops them splits it (brief #2288); `<kit>` and the plugin's
    folder written as the installed `scripts/agk/`. A placeholder left raises, naming its class."""
    text = text.replace("<kit>/", "scripts/agk/").replace('"<plugin>/scripts/agk/', "scripts/agk/")
    text = re.sub(r'(scripts/agk/\w+\.py)"', r"\1", text)
    for value, names in FILL.values():
        for name in names:
            text = text.replace(name, value.format(**scratch))
    left = re.search(r"<[^<>]+>", text)
    if left:
        raise LookupError(f"placeholder {left.group(0).split()[0].strip('<>')} has no FILL entry")
    return text


def make_scratch(base: Path) -> dict[str, dict[str, str]]:
    """Per role, the {file}, {dir} and {adapter} of FILL; `base` is the system temp folder."""
    found = tomllib.loads((KIT / "agk.toml").read_text(encoding="utf-8"))  # brief #2548:
    adapter = (found.get("autopilot") or {}).get("adapter")  # the `[autopilot] adapter` it reads
    out = {}
    for name in roles():
        pattern = SCRATCH.get(name, "agk-conductor-roles-{pid}")
        folder = base / pattern.format(pid=os.getpid())
        folder.mkdir(exist_ok=True)
        (folder / "plan.md").write_text("Brief: #7 on example.com\n", encoding="utf-8")
        out[name] = {
            "file": str(folder / "plan.md"),
            "dir": str(folder),
            "adapter": adapter or "start",  # the form quotes it (#2288)
        }
    return out


def kit_permissions() -> dict[str, list[str]]:
    """The `permissions` table of the kit's `.claude/settings.json`."""
    return json.loads((KIT / ".claude" / "settings.json").read_text())["permissions"]


def settings_rule(command: str, permissions: dict | None = None) -> str | None:
    """The `deny` or `ask` entry of `.claude/settings.json` (or of PERMISSIONS, the same table of
    another settings file) that holds this command, else None."""
    permissions = kit_permissions() if permissions is None else permissions
    for kind in ("deny", "ask"):
        for entry in permissions.get(kind, []):
            pattern = re.fullmatch(r"Bash\((.*)\)", entry)
            if pattern and fnmatch.fnmatchcase(command, pattern.group(1).replace(":*", "*")):
                return f"settings {kind}"
    return None


def judge(role: Role, command: str, root: Path = KIT) -> str | None:
    """The role's own decision on one command: None when allowed, else the guard's reason."""
    if role.guard is None:
        return settings_rule(command)
    guard = importlib.import_module(role.guard)
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(root)}
    if role.flag == "--shadow":
        return guard.decide(payload, shadow=True)
    if role.flag == "--review":
        return guard.decide(payload, review=True)
    return guard.decide(payload)


def rule_of(reason: str) -> str:
    """The guard rule a refusal names (`conductor guard rule 6`), never the command's value."""
    found = re.match(r"([a-z ]+ guard rule \d+[a-z]?|settings (?:deny|ask))", reason)
    return found.group(1) if found else reason.split(":")[0]


@dataclass(frozen=True)
class Expect:
    answer: (
        int  # 1: a form its guard refuses; 2: a start without its kind line; 3: an order beside its
    )
    # ban; 5: a form whose decision differs in the plugin layout
    id: str
    role: str
    file: str
    form: str  # a part of the form, the start call or the banned key at that file
    why: str  # a Q- id or a brief


# Answer 4: the known mismatches, each a strict expected failure until P2 or P3 removes it.
EXPECTED = [
    Expect(
        3,
        "conductor-watch",
        "conductor",
        ".claude/agents/conductor.md",
        "conductor.py watch",
        "brief #2053 case 3",
    ),
    Expect(
        3,
        "wake-timer",
        "conductor",
        ".claude/agents/conductor.md",
        "wake-up timer",
        "brief #2053 case 3",
    ),
    Expect(
        3,
        "wake-tool",
        "conductor",
        ".claude/agents/conductor.md",
        "ScheduleWakeup",
        "brief #2053 case 3",
    ),
]
# A form a role file names as another actor's, with that actor; never judged as the role's own.
OTHERS_RUN = {
    ("conductor", "conductor.py watchdog --pass"): "the machine's scheduler",
    ("conductor", "merge_cleared.py --pr <n> --owner"): "the owner",
    ("conductor", "session.py claim"): "each builder the conductor starts",
}
# Labels of one file that are two modes: a ban under one binds only its own lines.
MODE_SPLITS = {"kit/templates/runtime/builder.txt": [("SHORT JOBS", "INTERACTIVE")]}


@dataclass(frozen=True)
class Start:
    """Answer 2 (brief #2616, ADR-1067): one start of a builder, judged by what it sends."""

    id: str
    sites: tuple[tuple[str, str, str], ...]  # the (file, function, call) or (file, "step", n) it is
    who: str  # "supervised" (one short job) or "person" (a pasted prompt that keeps `watch`)
    line: str | None  # the job kind whose line it sends once (`launch.JOB_TEXTS`), or None
    rule: tuple[str, str] | None  # (file, words) that name it a short job, or None for a person


AUTOPILOT, LAUNCH = "scripts/agk/autopilot.py", "scripts/agk/launch.py"
LAUNCHER, RULES_FILE = "kit/templates/runtime/launcher.txt", "config/session-rules.md"
RULE_10 = (RULES_FILE, "`autopilot.py next`")
ADAPTER_RULE = (RULES_FILE, "`launch.py prompts --adapter`")
SHORT_JOBS = "kit/templates/runtime/builder.txt"
BY_MESSAGE = (SHORT_JOBS, "the message says `one short job`")
CLOUD_TASK = (SHORT_JOBS, "in a cloud scheduled task")
# Answer 2: every start of a builder the kit makes, code or launcher step, in one table. A cloud
# builder a conductor starts by a runtime tool is no row: it keeps LIFETIME (Q-2057-5, rule 10).
STARTS = [
    Start("autopilot-build", ((AUTOPILOT, "next_command", "prompt_for"),
          (AUTOPILOT, "next_command", "start_with")), "supervised", "build", RULE_10),
    Start("autopilot-fix", ((AUTOPILOT, "next_command", "resume_for"),), "supervised", "fix",
          RULE_10),
    Start("watchdog-resume", (("scripts/agk/conductor.py", "watch_builders", "resume_for"),),
          "supervised", "fix", (RULES_FILE, "`conductor.py watchdog --pass`")),
    Start("adapter-build", ((LAUNCH, "main", "start_with"), (LAUNCH, "start_with", "prompt_for")),
          "supervised", "build", ADAPTER_RULE),
    Start("adapter-resume-fix", ((LAUNCH, "resume_main", "start_with"),), "supervised", "fix",
          ADAPTER_RULE),
    Start("adapter-resume-build", ((LAUNCH, "resume_main", "start_with"),), "supervised", "build",
          ADAPTER_RULE),
    Start("person-build", ((LAUNCH, "main", "prompt_for"),), "person", None, None),
    Start("person-resume", ((LAUNCH, "resume_main", "resume_for"),), "person", None, None),
    Start("job-build", ((LAUNCH, "main", "prompt_for"),), "supervised", "build", BY_MESSAGE),
    Start("job-resume-fix", ((LAUNCH, "resume_main", "resume_for"),), "supervised", "fix",
          BY_MESSAGE),
    Start("job-resume-build", ((LAUNCH, "resume_main", "resume_for"),), "supervised", "build",
          BY_MESSAGE),
    Start("launcher-build", ((LAUNCHER, "step", "4"),), "supervised", "build", CLOUD_TASK),
    Start("launcher-fix", ((LAUNCHER, "step", "5"),), "supervised", "fix", CLOUD_TASK),
    Start("launcher-net", ((LAUNCHER, "step", "6"),), "supervised", "fix", CLOUD_TASK),
]  # fmt: skip
LAUNCHER_STEP = re.compile(r"^(\d+)\. (.*)$", re.M)
BUILDER_STEPS = re.compile(r"^\d+\. (`job: (?:build|fix) [^`]*`.*)$", re.M)
BAN = re.compile(r"\b(?:never run|run no|start no|schedule no)\s+(`[^`]+`|\w+)", re.I)
REFUSED = re.compile(r"((?:`[^`]+`[^`.;]*?)+)\bstays? refused", re.I)
WORDS = {
    "watch": ("conductor.py watch", "session.py watch"),
    "loop": ("conductor.py watch", "session.py watch"),
    "wake": ("ScheduleWakeup", "wake-up timer"),
}
LABEL = re.compile(r"^([A-Z][A-Z ]+[A-Z])(?: \([^)]*\))?:")


def expected(answer: int, role: str, file: str, text: str) -> Expect | None:
    wanted = (answer, role, file)
    return next(
        (e for e in EXPECTED if (e.answer, e.role, e.file) == wanted and e.form in text), None
    )


def plain(role: str, form: Form) -> bool:
    return any((role, form.file) == (r, f) and k in form.text for r, f, k in PLAIN)


def others(form: Form) -> str | None:
    return next(
        (who for (r, f), who in OTHERS_RUN.items() if r == form.role and f in form.text), None
    )


def key_of(text: str) -> str | None:
    """`conductor.py watch` of `python3 scripts/agk/conductor.py watch --since ...`."""
    found = re.search(r"(\w+\.py)(?:\"?\s+([a-z][\w-]*))?", text)
    return " ".join(x for x in found.groups() if x) if found else None


def refusals(role: Role, form: Form, scratch: dict[str, str], root: Path = KIT) -> list[str]:
    """Why the role's guard refuses the form (answer 1), naming file:line and the rule only."""
    out = []
    for choice in alternatives(form.text):
        try:
            command = fill(choice, scratch)
        except LookupError as exc:
            return [f"{role.name} {form.where}: {exc}"]
        reason = judge(role, command, root)
        if reason:
            out.append(f"{role.name} {form.where}: refused by {rule_of(reason)}")
    return out


def judged(role: Role) -> list[Form]:
    """The forms of a role its guard judges: not elided, not another actor's."""
    return [f for f in role_forms(role) if not ELIDED.search(f.text) and not others(f)]


def labelled(role: Role) -> list[tuple[str, int, str, str | None]]:
    """(file, line, text, label) of every paragraph of the role's sources."""
    out = []
    for source in role.sources:
        for number, text in paragraphs(source):
            found = LABEL.match(text)
            out.append((rel(source), number, text, found.group(1) if found else None))
    for name, number, text in guide_paragraphs(role.name):
        out.append((name, number, text, None))
    return out


def bans(role: Role) -> list[tuple[str, str, str | None]]:
    """(banned key, file:line, label) of every ban sentence (answer 3)."""
    out = []
    for name, number, text, label in labelled(role):
        found = [m.group(1).strip("`") for m in BAN.finditer(text)]
        found += [s for m in REFUSED.finditer(text) for s in SPAN.findall(m.group(1))]
        for word in found:
            keys = WORDS.get(word, (key_of(word),) if ".py" in word else ())
            out += [(key, f"{name}:{number}", label) for key in keys]
    return out


def binds(file: str, ban_label: str | None, order_label: str | None) -> bool:
    for pair in MODE_SPLITS.get(file, []):
        if ban_label in pair:
            return order_label == ban_label
    return True


def orders(role: Role) -> list[tuple[str, str, str | None]]:
    """(key, file:line, label) of every order: a judged form, a wake-up timer, a granted tool."""
    out = []
    head = role.sources[0].read_text(encoding="utf-8").splitlines() if role.sources else []
    for number, line in enumerate(head, 1):
        if line.startswith("tools:") and "ScheduleWakeup" in line:
            out.append(("ScheduleWakeup", f"{rel(role.sources[0])}:{number}", None))
    labels = {f"{name}:{number}": label for name, number, _, label in labelled(role)}
    for name, number, text, label in labelled(role):
        if "wake-up timer" in text and not BAN.search(text):
            out.append(("wake-up timer", f"{name}:{number}", label))
    for form in judged(role):
        out.append((key_of(form.text), form.where, labels.get(form.where)))
    return out


def conflicts(role: Role) -> dict[tuple[str, str], list[str]]:
    """(key, order file) -> the `order <file:line> beside ban <file:line>` pairs (answer 3)."""
    out: dict[tuple[str, str], list[str]] = {}
    for key, where, label in orders(role):
        file = where.rsplit(":", 1)[0]
        for banned, at, ban_label in bans(role):
            same_file = at.rsplit(":", 1)[0] == file
            if banned == key and (not same_file or binds(file, ban_label, label)):
                found = out.setdefault((key, file), [])
                if f"order {where} beside ban {at}" not in found:
                    found.append(f"order {where} beside ban {at}")
    return out


def calls() -> list[tuple[str, str, str, ast.Call, ast.FunctionDef, str]]:
    """Every call of `prompt_for`, `resume_for` and `start_with` in the kit's scripts."""
    out = []
    for path in sorted(SCRIPTS.glob("*.py")):
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        for function in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]:
            for node in ast.walk(function):
                name = getattr(node, "func", None)
                name = getattr(name, "attr", None) or getattr(name, "id", None)
                if isinstance(node, ast.Call) and name in (
                    "prompt_for",
                    "resume_for",
                    "start_with",
                ):
                    segment = ast.get_source_segment(source, node) or name
                    out.append((rel(path), function.name, name, node, function, segment))
    return out


def launcher_steps() -> dict[str, str]:
    """The numbered steps of the launcher text, by number."""
    text = (RUNTIME / "launcher.txt").read_text(encoding="utf-8")
    return dict(LAUNCHER_STEP.findall(text))


ROLES = roles()
COMMANDING = [r for r in ROLES.values() if runs_commands(r)]
JOB_LINE = __import__("launch").FIX_JOB.split(":")[0]  # "This is one short job (SPEC-0064 rule 4)"
JOB_WORDS = JOB_LINE.removeprefix("This is ").split(" (")[0]
assert __import__("launch").BUILD_JOB.startswith(JOB_LINE), "BUILD_JOB and FIX_JOB share JOB_LINE"


def case(values: tuple, id_: str, entry: Expect | None):
    marks = [pytest.mark.xfail(strict=True, reason=f"{entry.id} ({entry.why})")] if entry else []
    return pytest.param(*values, id=id_, marks=marks)


FORM_CASES = [
    case((r.name, f), f"{r.name}-{f.where}-{key_of(f.text)}", expected(1, r.name, f.file, f.text))
    for r in COMMANDING
    for f in judged(r)
]
START_CASES = [
    case((s,), s.id, expected(2, "builder", s.sites[0][0], s.id)) for s in STARTS
]  # fmt: skip
CONFLICT_CASES = [
    case((r.name, key, file, pairs), f"{r.name}-{key}-{file}", expected(3, r.name, file, key))
    for r in COMMANDING
    for (key, file), pairs in conflicts(r).items()
]


@pytest.fixture(scope="module")
def scratch():
    made = make_scratch(Path(tempfile.gettempdir()))
    yield made
    for folder in {v["dir"] for v in made.values()}:
        shutil.rmtree(folder, ignore_errors=True)


@pytest.fixture(autouse=True)
def kit_project(monkeypatch):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(KIT))
    monkeypatch.chdir(KIT)


# The forms a role runs in local mode only (answer 5, as in the execution setting test below):
# judged in a local-mode project, since the kit's own repository runs hosted (brief #2508,
# ADR-1028).
LOCAL_ONLY = ("route.py --all", "evidence.py check")


def mode_refusals(role: Role, form: Form, scratch: dict[str, str], tmp_path, monkeypatch):
    """`refusals` at KIT, or for a LOCAL_ONLY form in a local-mode project and for an `--adapter`
    form in one whose checkout and `origin/main` hold the same `[flow]` settings (ADR-1034: at KIT
    a pull request that changes `launch_adapter` differs from `main` until it merges), its
    settings undone after the form so that the next form is judged at KIT again."""
    if any(k in form.text for k in LOCAL_ONLY):
        toml = 'execution = "local"\n'
    elif "--adapter" in form.text:
        toml = flow({"conductor": scratch})
    else:
        return refusals(role, form, scratch)
    with monkeypatch.context() as local:
        root = make_project(tmp_path, toml)
        activate(root, local)
        return refusals(role, form, scratch, root)


@pytest.mark.parametrize(("name", "form"), FORM_CASES)
def test_every_role_form_is_allowed(name, form, scratch, tmp_path, monkeypatch):
    """REQ-071: answer 1, each command a role's files name passes that role's own guard."""
    found = mode_refusals(ROLES[name], form, scratch[name], tmp_path, monkeypatch)
    if " " in tempfile.gettempdir() and plain(name, form):  # known, by its rule only (Q-2288-1)
        assert found and all("guard rule" in x for x in found), "PLAIN: stale"
        return
    assert not found, "; ".join(found)


# Brief #2569 (ADR-1046): the forms a builder's rules order are in an `allow` entry, so a job
# nobody watches never stops on one. The section of the forms page that lists them, the rule 7
# form for opening a pull request and the test form of the builder's own files.
FORMS_PAGE = KIT / "docs" / "guides" / "session-forms.md"
FORMS_SECTION = "## Builder command forms"
COMMAND = re.compile(r"^(?:gh|git|python3)\s")
# `...` of the rule 7 form, as a builder types it (invented values). Brief #2610: the title is
# read from a file, as the body is, so no free text of the person's is on the line.
OPEN_REST = "-f head=<branch> -f base=main -F body=@<body file>"
TITLE_FIELD = "-F title=@<title file>"
# Brief #2610 answer 6: a free-text placeholder filled with the word a broad deny entry names
# (`Bash(gh api *merge*)`), as three of the kit's last 100 pull request titles hold it.
FREE_TEXTS = {"plain": "one line", "merge-word": "Merge the merge queue fix"}


def builder_section() -> str:
    """The text of the forms page's `Builder command forms` section, empty when it is missing."""
    text = FORMS_PAGE.read_text(encoding="utf-8")
    if FORMS_SECTION not in text:
        return ""
    return text.split(FORMS_SECTION, 1)[1].split("\n## ", 1)[0]


def builder_ordered_forms() -> list[tuple[str, str]]:
    """(where, form) of every command form a builder is ordered to run by name: each span of the
    section, the rule 7 form of `config/session-rules.md` and each test run of its own files."""
    out = [("session-forms.md", s) for s in SPAN.findall(builder_section()) if COMMAND.match(s)]
    rules = (KIT / "config" / "session-rules.md").read_text(encoding="utf-8")
    out += [
        ("session rule 7", s.replace("...", OPEN_REST))
        for s in SPAN.findall(rules)
        if s.startswith("gh api repos/{owner}/{repo}/pulls -f")
    ]
    for source in ROLES["builder"].sources:
        out += [
            (rel(source), s)
            for s in SPAN.findall(source.read_text(encoding="utf-8"))
            if s.startswith("python3 -m pytest")
        ]
    return out


def typed(form: str, scratch: dict[str, str], text: str = FREE_TEXTS["plain"]) -> str:
    """The form as a builder types it, every placeholder filled (FILL, and the names below);
    TEXT fills the free-text placeholders (`<one line>`, `<message>`)."""
    for name in FILL["text"][1]:
        form = form.replace(name, text)
    form = form.replace("{owner}/{repo}", "example/repo").replace("<default branch>", "main")
    # The installed forms page names the kit's test folder by placeholder (brief #2569: an
    # installed tree never mentions it, test_init and test_adopt).
    form = form.replace("<kit tests>", "tests/kit")
    return fill(form.replace("<files>", "tests/kit/test_example.py"), scratch)


def settings_allow(
    command: str, tool: str = "Bash", permissions: dict | None = None
) -> str | None:
    """The `allow` entry of `.claude/settings.json` (or of PERMISSIONS) that holds this command or
    path, else None. An `Edit(//<path>)` entry names an absolute path; `**` and `*` match any
    characters."""
    permissions = kit_permissions() if permissions is None else permissions
    for entry in permissions.get("allow", []):
        pattern = re.fullmatch(rf"{tool}\((.*)\)", entry)
        if not pattern:
            continue
        glob = pattern.group(1).replace(":*", "*")
        if tool == "Edit":
            glob = glob[1:] if glob.startswith("//") else glob
            glob = glob.replace("**", "*")
        if fnmatch.fnmatchcase(command, glob):
            return entry
    return None


def test_the_forms_page_has_a_builder_section():
    """REQ-071: brief #2569 answer 1, the forms page lists a builder's command forms."""
    section = builder_section()
    assert section, f"docs/guides/session-forms.md: no `{FORMS_SECTION.removeprefix('## ')}`"
    parts = ("git merge origin/<default branch>", "python3 -m pytest -c <kit tests>/pytest.ini")
    for part in parts:
        assert part in section, f"{FORMS_SECTION}: names no `{part}` form"
    assert "gh api repos/{owner}/{repo}/pulls/<n> --jq" in section, f"{FORMS_SECTION}: no read"


@pytest.mark.parametrize("free", list(FREE_TEXTS))
@pytest.mark.parametrize(
    ("where", "form"), builder_ordered_forms(), ids=lambda x: str(x).split(" -")[0][:60]
)
def test_every_builder_ordered_form_is_in_an_allow_entry(where, form, free, scratch):
    """REQ-071: brief #2569 answers 5 and 6, a form a builder's rules order is allowed by an
    `allow` entry of `.claude/settings.json` and held by no `deny` or `ask` entry, so an unattended
    builder never stops on it; brief #2610 answer 6, also with its free text holding `merge`."""
    command = typed(form, scratch["builder"], FREE_TEXTS[free])
    assert not settings_rule(command), f"{where} `{form}`: held by {settings_rule(command)}"
    assert settings_allow(command), f"{where} `{form}`: in no allow entry"


def open_forms() -> list[tuple[str, str]]:
    """(where, form) of the ordered forms that open a pull request (a POST to `pulls`)."""
    start = "gh api repos/{owner}/{repo}/pulls -f"
    return [(w, f) for w, f in builder_ordered_forms() if f.startswith(start)]


def test_the_open_forms_read_the_title_from_a_file():
    """REQ-071: brief #2610 answer 1, the forms page and session rule 7 open the draft with the
    title read from a file, as the body is, and no form puts the title on the line."""
    wheres = {w for w, _ in open_forms()}
    assert {"session-forms.md", "session rule 7"} <= wheres, wheres
    for where, form in open_forms():
        assert TITLE_FIELD in form, f"{where} `{form}`: names no `{TITLE_FIELD}`"
        assert "-f title=" not in form, f"{where} `{form}`: the title is on the line"


def test_a_title_holding_merge_opens_the_draft_unattended(scratch):
    """REQ-071: brief #2610 answers 1 and 5, the draft form typed for a title that holds `merge`,
    `Merge` or `merged` (written to the title file, never on the line) is in an allow entry and
    held by no deny entry; the same title on the line is held, which is why it leaves the line."""
    body_file = scratch["builder"]["file"]
    title_file = Path(body_file).with_name("title.txt")
    for title in ("Merge the queue", "the merge queue", "a merged fix"):
        title_file.write_text(title, encoding="utf-8")  # one line, no trailing newline
        for where, form in open_forms():
            filled = form.replace("<title file>", str(title_file))
            command = typed(filled, scratch["builder"], title)  # the title wherever the form says
            assert title not in command, f"{where}: the title is on the line"
            assert not settings_rule(command), f"{where} `{command}`: held"
            assert settings_allow(command), f"{where} `{command}`: in no allow entry"
        on_line = f"gh api repos/example/repo/pulls -f draft=true -f title={title}"
        if "merge" in title:  # the kit's model matches case-sensitively (verify, Q-1221cm-3)
            assert settings_rule(on_line), "a title on the line meets the deny entry"


@pytest.mark.parametrize(
    "command",
    [
        "gh api repos/example/repo/pulls/7/merge -f merge_method=squash",
        "gh api -X PUT repos/example/repo/pulls/7/merge",
        "gh api repos/example/repo/pulls/7/merge --method PUT -F title=@/tmp/agk-s1/title.txt",
        "gh api repos/example/repo/pulls -f draft=true -F title=@/tmp/agk-merge/title.txt",
        "gh api repos/example/repo/pulls -f draft=true -f head=merge/brief-7 -f base=main",
    ],
)
def test_a_line_naming_merge_outside_the_title_stays_denied(command):
    """REQ-071: brief #2610 answer 2, a merge address with any method, a title file under a folder
    whose name holds the word and a head that holds it stay denied (`gh api *merge*` unchanged)."""
    assert settings_rule(command) == "settings deny", command


def test_a_plugin_project_gives_the_open_form_the_same_verdicts(scratch):
    """REQ-071: brief #2610 answers 3 and 5, the rules `local_rules` copies into a plugin or clean
    project allow the open form with a title that holds `merge` and still deny a merge."""
    from common import local_rules

    copied = json.loads(local_rules(KIT))["permissions"]
    for where, form in open_forms():
        command = typed(form, scratch["builder"], FREE_TEXTS["merge-word"])
        assert not settings_rule(command, copied), f"{where}: held in a plugin project"
        assert settings_allow(command, permissions=copied), f"{where}: no allow in a plugin project"
    assert settings_rule("gh api repos/example/repo/pulls/7/merge -X PUT", copied)


def test_the_rule_7_form_is_a_builder_ordered_form():
    """REQ-071: brief #2569 answer 5, the open form of session rule 7 is among the judged forms."""
    assert any(w == "session rule 7" for w, _ in builder_ordered_forms())


def test_a_draft_under_a_kit_temp_folder_is_allowed_to_the_file_tool():
    """REQ-071: brief #2569 answer 1, a draft under `/tmp/agk-<name>/` is held by an `Edit(...)`
    allow entry (Claude Code matches no `Write(...)` path rule)."""
    draft = "/tmp/agk-builder-s1/body.md"  # nosec B108 - an invented path matched, never opened
    assert settings_allow(draft, tool="Edit")


def test_a_read_naming_a_merge_field_stays_denied():
    """REQ-071: brief #2569 answer 2, the deny entry for `gh api *merge*` stays."""
    assert settings_rule("gh api repos/example/repo/pulls/7 --jq .mergeable_state")


def test_an_unlisted_form_is_in_no_allow_entry():
    """REQ-071: brief #2569 answer 6, the allow check refuses a form no entry holds (invented)."""
    assert settings_allow("gh api -X DELETE repos/example/repo/git/refs/heads/x") is None
    assert settings_allow("python3 -m pytest -q -c tests/kit/pytest.ini tests/kit/x.py") is None


# Brief #2582 (ADR-1051): the reads and the bounded run the reviewer's role names are in an
# `allow` entry, so a reviewer pass nobody watches never stops on one. A form is a `gh api` or
# `git worktree` span of the conductor role's files; a span that is only the start of another
# form (`git worktree add` in a sentence) is a mention, and a write (a method other than GET, a
# field) is no read and is judged by answer 2 alone.
REVIEW_COMMAND = re.compile(r"^(?:gh api|git worktree)\s")
WRITE = re.compile(r"(?:^|\s)(?:-X|--method|-f|-F|--field|--raw-field|--input)(?:\s|=)")
READ_ONLY = re.compile(r"\s--method GET$")
# The known gaps, each a strict expected failure until its pull request removes it.
REVIEW_EXPECTED = {
    "skills/review-pass/SKILL.md:82": "Q-2582-1",  # the plain pull request read; skills/ is not
    # in brief #2582's Touches, so the skill keeps its form until a brief changes it
}


def reviewer_forms() -> list[tuple[str, str]]:
    """(file:line, form) of every read `gh api` and `git worktree` span of the reviewer's role
    (the conductor's sources), mentions and writes left out."""
    spans = []
    for source in ROLES["conductor"].sources:
        for number, text in paragraphs(source):
            spans += [
                (f"{rel(source)}:{number}", s.strip())
                for s in SPAN.findall(text)
                if REVIEW_COMMAND.match(s.strip())
            ]
    file = {}  # a mention is the start of another form of its own file
    for where, s in spans:
        file.setdefault(where.rsplit(":", 1)[0], set()).add(s)
    return [
        (where, s)
        for where, s in spans
        if not any(o.startswith(s + " ") for o in file[where.rsplit(":", 1)[0]])
        and not (WRITE.search(s) and not READ_ONLY.search(s))
    ]


def review_typed(form: str, scratch: dict[str, str], text: str = FREE_TEXTS["plain"]) -> str:
    """The form as a reviewer types it: `<owner>/<repo>` and `{owner}/{repo}` the base repo."""
    return typed(form.replace("<owner>/<repo>", "example/repo"), scratch, text)


REVIEW_CASES = [
    pytest.param(
        where,
        form,
        id=f"{where}-{form.split(' ')[2]}",
        marks=(
            [pytest.mark.xfail(strict=True, reason=REVIEW_EXPECTED[where])]
            if where in REVIEW_EXPECTED
            else []
        ),
    )
    for where, form in reviewer_forms()
]


def test_the_reviewer_role_names_each_read_and_the_bounded_run():
    """REQ-071: brief #2582 answer 1, the role names the pull request read, its check runs, a
    check run's annotations, a job's log and the two worktree commands, each once, unquoted."""
    forms = [f for w, f in reviewer_forms() if w.startswith(".claude/agents/conductor.md:")]
    for part in (
        "pulls/<n> --method GET",
        "commits/<sha>/check-runs --method GET",
        "check-runs/<check run id>/annotations --method GET",
        "actions/jobs/<job id> --method GET",
        "git worktree add <scratch> <sha>",
        "git worktree remove --force <scratch>",
    ):
        named = [f for f in forms if part in f]
        assert len(named) == 1, f"the reviewer's role names `{part}` {len(named)} times"
        assert '"' not in named[0].split(" ")[2], f"`{named[0]}`: the address is quoted"
    wheres = {w for w, _ in reviewer_forms()}
    assert set(REVIEW_EXPECTED) <= wheres, "REVIEW_EXPECTED: stale"


# A job's log and its record as GitHub serves them (invented). The log's lines carry colour
# escapes, and `gh api` refuses to print such a response (measured on #2594, fix list
# 7967830662: exit 1, "the response contains terminal escape sequences"); the job's record
# names each step with its conclusion, which `gh api` prints.
RECORDED_LOG = (
    "2026-12-22T21:00:00.0000000Z \x1b[36;1mpython3 -m pytest -q tests/kit\x1b[0m\n"
    "2026-12-22T21:00:09.0000000Z FAILED tests/kit/test_x.py::test_y\n"
)
RECORDED_JOB = {
    "id": 7,
    "steps": [
        {"name": "Set up job", "conclusion": "success"},
        {"name": "Tests of the checks", "conclusion": "failure"},
        {"name": "Complete job", "conclusion": "success"},
    ],
}
ESCAPE = re.compile("\x1b\\[")
STEP_FIELD = re.compile(r"name the step whose (\w+) is (\w+)")


def test_the_role_names_the_failing_step_from_a_read_gh_prints():
    """REQ-071: brief #2582 answer 1 (#2594 fix list item 1), the role's diagnosis read is one
    that `gh api` prints: no raw job log, whose escapes it refuses, and the job's record, whose
    field the role names gives the failing step of a recorded job."""
    assert ESCAPE.search(RECORDED_LOG), "the recorded log carries an escape sequence"
    forms = [f for w, f in reviewer_forms() if w.startswith(".claude/agents/conductor.md:")]
    raw = [
        f
        for f in forms
        if f.split(" ")[2].endswith("/logs") and "--allow-escape-sequences" not in f.split(" ")
    ]
    assert not raw, f"gh refuses a log with escape sequences: {raw}"
    assert [f for f in forms if f.endswith("/actions/jobs/<job id> --method GET")]
    step = next(
        line
        for line in (AGENTS / "conductor.md").read_text(encoding="utf-8").splitlines()
        if line.startswith("5. **Diagnose")
    )
    field = STEP_FIELD.search(step)
    assert field, "step 5 names no field of the job's steps"
    failed = [s["name"] for s in RECORDED_JOB["steps"] if s.get(field[1]) == field[2]]
    assert failed == ["Tests of the checks"]


@pytest.mark.parametrize("free", list(FREE_TEXTS))
@pytest.mark.parametrize(("where", "form"), REVIEW_CASES)
def test_every_reviewer_read_form_is_in_an_allow_entry(where, form, free, scratch):
    """REQ-071: brief #2582 answers 5 and 6, each read and bounded-run form of the reviewer's role
    is in an `allow` entry of `.claude/settings.json`, in no `deny` or `ask` entry, and passes the
    conductor's own guard, so an unattended pass never stops on one; brief #2610 answer 6, also
    with its free text holding `merge`."""
    command = review_typed(form, scratch["conductor"], FREE_TEXTS[free])
    assert not settings_rule(command), f"{where} `{form}`: held by {settings_rule(command)}"
    assert settings_allow(command), f"{where} `{form}`: in no allow entry"


@pytest.mark.parametrize(
    "command",
    [
        "gh api repos/example/repo/pulls/7 -X PATCH -f state=closed",
        "gh api repos/example/repo/pulls/7/reviews -f event=APPROVE",
        "gh api -X PATCH repos/example/repo/actions/jobs/7/logs",
        "gh api repos/example/repo/check-runs/7/annotations -X PATCH",
        "gh api repos/example/repo/commits/7/check-runs -f name=x",
        "gh api repos/example/repo/actions/jobs/7/logs --method POST",
        "gh api repos/example/repo/actions/jobs/7/rerun --method POST",
        "git worktree add /home/x/project 0123456",
        "git worktree remove --force /home/x/project",
    ],
)
def test_a_write_or_a_worktree_outside_the_scratch_is_in_no_allow_entry(command):
    """REQ-071: brief #2582 answer 2, the new entries hold no write and no worktree outside a
    kit scratch folder (invented commands)."""
    assert settings_allow(command) is None, command


def test_the_deny_entries_still_win_over_the_new_reads():
    """REQ-071: brief #2582 answer 2, a read naming `merge` or a PUT stays denied."""
    assert settings_rule("gh api repos/example/repo/pulls/7/merge --method GET")
    assert settings_rule("gh api repos/example/repo/pulls/7 -X PUT --method GET")


def test_the_reviewer_forms_pass_the_conductor_guard(scratch):
    """REQ-071: brief #2582 answer 2, the pull request, check-run, annotation and log reads pass
    the conductor's guard as written (the worktree forms need a fetched sha, judged at runtime)."""
    role = ROLES["conductor"]
    for where, form in reviewer_forms():
        if form.startswith("gh api") and where not in REVIEW_EXPECTED:
            assert judge(role, review_typed(form, scratch["conductor"])) is None, where


@pytest.mark.parametrize("where", ["prompt", "builder.txt"])
def test_the_builder_start_texts_point_at_the_forms_section(where):
    """REQ-071: brief #2569 answer 1, the start prompt and the cloud builder text name it."""
    import session

    text = (
        session.PROMPT_HEAD + session.PROMPT_TAIL
        if where == "prompt"
        else (RUNTIME / "builder.txt").read_text(encoding="utf-8")
    )
    assert "docs/guides/session-forms.md" in text and "Builder command forms" in text, where


# --- answer 2 (brief #2616, ADR-1067): each start is judged by what it sends ------------------

RECORDER = (
    "import json, os, sys\n"
    "with open(os.environ['AGK_SENT_LOG'], 'a', encoding='utf-8') as f:\n"
    "    f.write(json.dumps({k: os.environ.get('AGK_' + k.upper()) for k in\n"
    "        ('job_kind', 'item', 'build', 'fallback', 'model_fast')}\n"
    "        | {'prompt': sys.stdin.read()}) + '\\n')\n"
)
PLAN_START = {"start": [{"session": "cb7", "brief": 7}], "waits": [], "skipped": [],
              "capacity": {"slots": 3}}  # fmt: skip
PLAN_RUNNING = {
    "start": [],
    "running": [{"session": "cb5", "brief": 5, "pull_request": 41}, {"session": "cb6", "brief": 6}],
    "waits": [],
    "skipped": [],
}
JOB_HEAD = re.compile(r"^Job: (\w+) #(\d+) \(AGK_JOB_KIND \1, AGK_ITEM #\2\)$", re.M)
NOW = __import__("datetime").datetime(2026, 12, 25, 12, tzinfo=__import__("datetime").UTC)


@pytest.fixture
def sent(tmp_path, monkeypatch):
    """A stub adapter that records the stdin and the environment of each start; every call of
    `launch.start_with` runs the real code with it in place of the configured adapter."""
    import shlex

    launch = importlib.import_module("launch")
    script = tmp_path / "sent_adapter.py"
    script.write_text(RECORDER, encoding="utf-8")
    log = tmp_path / "sent.log"
    monkeypatch.setenv("AGK_SENT_LOG", str(log))
    command = f"{shlex.quote(sys.executable)} {shlex.quote(str(script))}"
    real = launch.start_with
    monkeypatch.setattr(launch, "start_with", lambda _adapter, *a, **k: real(command, *a, **k))
    for name in ("GITHUB_BASE_REF", "AGK_BASE", "CI", "AGK_JOB_KIND", "AGK_FALLBACK"):
        monkeypatch.delenv(name, raising=False)

    def read() -> list[dict]:
        text = log.read_text(encoding="utf-8") if log.exists() else ""
        return [json.loads(x) for x in text.splitlines()]

    return read


def autopilot_next(root: Path, monkeypatch, kind: str, table: str | None = None,
                   personal: bool = False) -> int:  # fmt: skip
    """`autopilot.py next` (`--brief 7` for a build, a picked fix job of #41 otherwise) in ROOT with
    the `[autopilot]` TABLE; the records are invented, GitHub is never read."""
    autopilot, session = importlib.import_module("autopilot"), importlib.import_module("session")
    text = table if table is not None else 'mode = "on"\nadapter = "stub"\n'
    (root / "agk.toml").write_text("[autopilot]\n" + text, encoding="utf-8")
    pulls = [{"number": 41, "body": "Brief: #7", "state": "open"}]
    jobs = [{"kind": "fix", "item": 41, "session": "cb7"}] if kind == "fix" else []
    records = lambda *a: (pulls, [], {}, {})  # noqa: E731
    table_of = lambda r: {"forge": "files"} if personal else None  # noqa: E731
    monkeypatch.setattr(autopilot, "personal_table", table_of)
    monkeypatch.setattr(autopilot, "github_records", records)
    monkeypatch.setattr(autopilot, "forge_records", records)
    monkeypatch.setattr(autopilot, "pick", lambda *a: (list(jobs), []))
    monkeypatch.setattr(session, "repo_name", lambda r: "example/repo")
    monkeypatch.setattr(autopilot.conductor, "verdict_authors", lambda r: ["boss"])
    monkeypatch.setattr(autopilot, "NEXT_POLLS", 0)
    return autopilot.next_command(root, 7 if kind == "build" else None, NOW)


def launch_prompts(root: Path, monkeypatch, capsys, plan: dict, *args: str) -> tuple[int, str]:
    """`launch.py prompts --plan <plan> ARGS` in ROOT, in this process; (exit code, stdout)."""
    path = root / "plan.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    monkeypatch.chdir(root)
    code = importlib.import_module("launch").main(["prompts", "--plan", str(path), *args])
    return code, capsys.readouterr().out


def printed(out: str) -> list[dict]:
    """Each printed prompt as a record: its kind and item from its `Job:` line, else None."""
    launch = importlib.import_module("launch")
    found = []
    for text in [p for p in out.split(launch.SEPARATOR + "\n") if p.strip()]:
        head = JOB_HEAD.match(text)
        found.append({"job_kind": head and head.group(1),
                      "item": head and f"#{head.group(2)}", "prompt": text})  # fmt: skip
    return found


def what_it_sends(start: Start, tmp_path, monkeypatch, capsys, request, sent) -> list[dict]:
    """The records of what START sends: the adapter's stdin and environment, the printed text,
    or the launcher step's fired words."""
    file, where, _ = start.sites[0]
    if file == LAUNCHER:
        return [{"job_kind": start.line, "prompt": launcher_steps()[start.sites[0][2]]}]
    if start.id.startswith("autopilot-"):
        autopilot_next(tmp_path, monkeypatch, start.line)
        return sent()
    if start.id == "watchdog-resume":
        builders = request.getfixturevalue("builders")
        builders["table"].clear()
        fix_list(builders)
        watchdog(builders, capsys)
        return sent()
    resume = where == "resume_main"
    plan = PLAN_RUNNING if resume else PLAN_START
    extra = (["--resume"] if resume else []) + (
        ["--adapter", "stub"] if start.id.startswith("adapter-") else []
    )
    extra += ["--job"] if start.id.startswith("job-") else []
    code, out = launch_prompts(tmp_path, monkeypatch, capsys, plan, *extra)
    assert code == 0, start.id
    got = sent() if start.id.startswith("adapter-") else printed(out)
    if start.id.endswith("-fix"):
        return [r for r in got if r["item"] == "#41"]
    if start.id.endswith("-resume-build"):
        return [r for r in got if r["item"] == "#6"]
    return got


@pytest.mark.parametrize("start", START_CASES)
def test_every_builder_start_is_judged_by_what_it_sends(start, tmp_path, monkeypatch, capsys,
                                                        request, sent):  # fmt: skip
    """REQ-071: brief #2616 answer 1 (a), a supervised start sends its kind's job line once with
    `AGK_JOB_KIND` of that kind; a person's pasted prompt sends none and keeps `watch`."""
    launch = importlib.import_module("launch")
    got = what_it_sends(start, tmp_path, monkeypatch, capsys, request, sent)
    assert got, f"{start.id}: sends nothing"
    if start.sites[0][0] == LAUNCHER:
        text = got[0]["prompt"]
        if start.sites[0][2] == "6":  # the safety net fires as step 5 does
            assert "as in step 5" in text, f"{start.id}: no reference to step 5"
            text = launcher_steps()["5"]
        assert JOB_WORDS in text.lower(), f"{start.id}: no `{JOB_WORDS}` in the fired text"
        return
    for record in got:
        if start.who == "person":
            assert record["job_kind"] is None and JOB_WORDS not in record["prompt"], start.id
            continue
        other = launch.JOB_TEXTS["fix" if start.line == "build" else "build"]
        assert record["job_kind"] == start.line, f"{start.id}: AGK_JOB_KIND {record['job_kind']}"
        assert record["prompt"].count(launch.JOB_TEXTS[start.line]) == 1, start.id
        assert other not in record["prompt"], start.id
    assert len(got) == 1 or start.who == "person", f"{start.id}: {len(got)} starts"


def test_every_start_and_launcher_builder_step_is_a_row_of_starts():
    """REQ-071: brief #2616 answer 6, every call of `prompt_for`, `resume_for` and `start_with`
    in scripts/agk/ and every builder step of the launcher is named by `STARTS`."""
    named = {site for s in STARTS for site in s.sites}
    missing = [f"{c[0]} {c[1]}:{c[3].lineno} {c[2]}" for c in calls() if c[:3] not in named]
    steps = {
        n for n, text in launcher_steps().items()
        if BUILDER_STEPS.match(f"{n}. {text}") or "fire it as in step" in text
    }  # fmt: skip
    missing += [f"{LAUNCHER} step {n}" for n in sorted(steps) if (LAUNCHER, "step", n) not in named]
    assert not missing, "a start of a builder that STARTS does not name: " + "; ".join(missing)
    assert steps == {"4", "5", "6"}, steps


def short_jobs_paragraph() -> str:
    text = (RUNTIME / "builder.txt").read_text(encoding="utf-8")
    return next(p for p in text.split("\n\n") if p.startswith("SHORT JOBS"))


def rule_10() -> str:
    text = (KIT / RULES_FILE).read_text(encoding="utf-8")
    return " ".join(next(x for x in text.splitlines() if x.startswith("10. ")).split())


@pytest.mark.parametrize("start", STARTS, ids=[s.id for s in STARTS])
def test_every_supervised_row_is_named_by_rule_10_or_short_jobs_and_a_person_s_by_neither(start):
    """REQ-071: brief #2616 answer 6, the rule, the template and the starts cannot drift apart."""
    ten = rule_10()
    if start.who == "person":
        assert start.rule is None and start.line is None, start.id
        assert "Any other session" in ten, "rule 10: a person's start keeps the wait"
        return
    assert start.who == "supervised" and start.line in ("build", "fix"), start.id
    file, words = start.rule
    source = ten if file == RULES_FILE else short_jobs_paragraph()
    assert file in (RULES_FILE, SHORT_JOBS) and words in source, f"{start.id}: {file} {words}"


# --- answer 3: the settings change who starts, never the line ----------------------------------


@pytest.mark.parametrize("mode", ["off", "assist", "on"])
def test_the_autopilot_mode_decides_only_whether_the_build_is_sent(mode, tmp_path, monkeypatch,
                                                                   capsys, sent):  # fmt: skip
    """REQ-071: brief #2616 answer 3, `off` sends nothing; `assist` (the owner's yes) and `on`
    send the same text."""
    launch = importlib.import_module("launch")
    code = autopilot_next(tmp_path, monkeypatch, "build", f'mode = "{mode}"\nadapter = "stub"\n')
    got, out = sent(), capsys.readouterr().out
    if mode == "off":
        assert code == 0 and got == [] and "next: nothing started" in out
        return
    assert [r["prompt"] for r in got] == [launch.with_job(launch.prompt_for("cb7", 7), "build")]


def test_a_bad_autopilot_mode_is_refused_naming_the_setting(tmp_path, monkeypatch, sent):
    """REQ-071: brief #2616 answer 3, unchanged: the refusal names `mode`, never the value."""
    with pytest.raises(Exception, match=r"\(setting: [\w.]*mode\)") as err:
        autopilot_next(tmp_path, monkeypatch, "build", 'mode = "sometimes"\nadapter = "stub"\n')
    assert "sometimes" not in str(err.value) and sent() == []


@pytest.mark.parametrize(
    "table, side",
    [
        ('adapter = "stub"\n', None),
        ('adapter_wsl = "stub"\nadapter_windows = "stub"\nprimary = "wsl"\n', "wsl"),
        ('adapter_wsl = "stub"\nadapter_windows = "stub"\nprimary = "wsl"\n', "windows"),
    ],
)
def test_each_adapter_key_gets_the_same_stdin(table, side, tmp_path, monkeypatch, sent):
    """REQ-071: brief #2616 answer 3, `[autopilot] adapter`, `adapter_windows`, `adapter_wsl` and
    `primary`: the line is added before the adapter runs, so every command gets the same bytes."""
    launch = importlib.import_module("launch")
    monkeypatch.setattr(launch, "supervisor_side", lambda *a, **k: side)
    monkeypatch.setattr(launch, "other_side_jobs", lambda *a, **k: [])
    autopilot_next(tmp_path, monkeypatch, "build", 'mode = "on"\n' + table)
    (got,) = sent()
    assert got["prompt"] == launch.with_job(launch.prompt_for("cb7", 7), "build")
    assert got["prompt"].isascii()


def test_an_unset_adapter_sends_nothing_and_names_the_setting(tmp_path, monkeypatch, capsys, sent):
    """REQ-071: brief #2616 answer 3, unchanged: `next: nothing started (setting: ...)`, exit 2."""
    code = autopilot_next(tmp_path, monkeypatch, "build", 'mode = "on"\n')
    out = capsys.readouterr().out
    assert code == 2 and "next: nothing started (setting: autopilot.adapter)" in out
    assert sent() == []


def test_in_personal_mode_the_note_follows_the_job_line_once(tmp_path, monkeypatch, sent):
    """REQ-071: brief #2616 answer 2, `[personal] forge = "files"`: `PERSONAL_NOTE` follows."""
    launch, autopilot = importlib.import_module("launch"), importlib.import_module("autopilot")
    autopilot_next(tmp_path, monkeypatch, "build", personal=True)
    (got,) = sent()
    text = got["prompt"]
    assert text.count(launch.BUILD_JOB) == 1 and text.count(autopilot.PERSONAL_NOTE) == 1
    assert text.index(launch.BUILD_JOB) < text.index(autopilot.PERSONAL_NOTE)


def test_a_build_letter_and_a_fallback_send_the_same_build_line(tmp_path, monkeypatch, capsys,
                                                                sent):  # fmt: skip
    """REQ-071: brief #2616 answer 2, `AGK_BUILD` and `AGK_FALLBACK=1` change no line."""
    launch = importlib.import_module("launch")
    plan = {**PLAN_START, "start": [{"session": "cb7b", "brief": 7, "build": "b"}]}
    launch_prompts(tmp_path, monkeypatch, capsys, plan, "--adapter", "stub")
    launch.start_with("stub", [("cb8", 8, None)], root=tmp_path, fallbacks=[True])
    lettered, fallback = sent()
    assert lettered["build"] == "b" and fallback["fallback"] == "1"
    for record in (lettered, fallback):
        assert record["job_kind"] == "build" and record["prompt"].count(launch.BUILD_JOB) == 1


@pytest.mark.parametrize("where", ["here", "the other side"])
def test_a_start_refused_as_still_running_sends_nothing(where, tmp_path, monkeypatch, sent):
    """REQ-071: brief #2616 answer 2, one session per name (brief #1355) and the other side of a
    laptop (brief #2492): no stdin."""
    launch = importlib.import_module("launch")
    if where == "here":
        monkeypatch.setattr(launch, "has_process", lambda worktree: True)
    else:
        there = [("windows", {"session": "cb7"})]
        monkeypatch.setattr(launch, "other_side_jobs", lambda *a, **k: there)
    assert launch.start_with("stub", [("cb7", 7, None)], root=tmp_path) == 1
    assert sent() == []


def test_a_start_beyond_max_builders_sends_nothing(tmp_path, monkeypatch, capsys, sent):
    """REQ-071: brief #2616 answer 3, `[flow] max_builders`: the start beyond it is printed as
    `not started:` and sends no stdin; a value under 1 is refused naming the setting."""
    (tmp_path / "agk.toml").write_text("[flow]\nmax_builders = 1\n", encoding="utf-8")
    plan = {**PLAN_START, "start": [{"session": "cb7", "brief": 7}, {"session": "cb8", "brief": 8}]}
    code, out = launch_prompts(tmp_path, monkeypatch, capsys, plan, "--adapter", "stub")
    assert code == 0 and [r["item"] for r in sent()] == ["#7"]
    assert "(max_builders is 1)" in out and "#8" in out
    (tmp_path / "agk.toml").write_text("[flow]\nmax_builders = 0\n", encoding="utf-8")
    path = tmp_path / "plan.json"
    launch = importlib.import_module("launch")
    code = launch.main(["prompts", "--plan", str(path), "--adapter", "x"])
    assert code == 2 and "max_builders" in capsys.readouterr().err and len(sent()) == 1


def test_two_model_names_send_the_same_stdin(tmp_path, monkeypatch, sent):
    """REQ-071: brief #2616 answer 3, `[models]` sets `AGK_MODEL_FAST`, never the text."""
    launch = importlib.import_module("launch")
    for name in ("model-a", "model-b"):
        text = f'[models.names]\nfast = "{name}"\n'
        (tmp_path / "agk.toml").write_text(text, encoding="utf-8")
        launch.start_with("stub", [("cb7", 7, None)], root=tmp_path)
    first, second = sent()
    assert (first["model_fast"], second["model_fast"]) == ("model-a", "model-b")
    assert first["prompt"] == second["prompt"]


@pytest.mark.parametrize("layout", ["installed", "plugin"])
def test_both_layouts_fill_step_4_with_the_short_job_words(layout):
    """REQ-071: brief #2616 answer 3, `[kit] layout`: `cloud.py plan` fills the same step 4."""
    cloud = importlib.import_module("cloud")
    ctx = {"repository": "example/repo", "default_branch": "main", "plan_issue": None,
           "kit": layout, "today": "2026-12-25", "templates_sha": "0123abcd"}  # fmt: skip
    text = cloud.fill(RUNTIME, "launcher.txt", "AGK launcher :11", "mid", ctx, None)
    step = next(x for x in text.splitlines() if x.startswith("4. `job: build"))
    assert "One short job: build it to tests green and ready for review" in step


@pytest.mark.parametrize(("name", "key", "file", "pairs"), CONFLICT_CASES)
def test_no_role_orders_what_it_bans(name, key, file, pairs):
    """REQ-071: answer 3, no role's files order a form they ban."""
    pytest.fail(f"{name} {key}: " + "; ".join(pairs))


def test_every_hook_guard_imports_and_decides():
    """REQ-071: answer 6, a guard that fails to import fails here, naming its hook."""
    for role in COMMANDING:
        if role.guard:
            assert callable(getattr(importlib.import_module(role.guard), "decide", None)), (
                role.guard
            )
    assert {r.guard for r in COMMANDING} >= {
        "conductor_guard",
        "steward_guard",
        "architect_guard",
        None,
    }


def test_the_hand_lists_are_live():
    """REQ-071: answers 4 and 8, every entry has a reason and still names a case at its file."""
    ids = [
        p.id
        for p in FORM_CASES + START_CASES + CONFLICT_CASES + PLUGIN_CASES
        if p.marks
    ]
    for entry in EXPECTED:
        assert re.search(r"Q-[A-Z0-9]+-\d+|brief #\d+", entry.why), f"{entry.id}: no Q- id or brief"
        assert entry.form in (KIT / entry.file).read_text(encoding="utf-8"), f"{entry.id}: stale"
    assert len(ids) == len(EXPECTED) == len({e.id for e in EXPECTED}), (
        "an entry matches no case or two"
    )
    for (name, form), who in OTHERS_RUN.items():
        text = " ".join(s.read_text(encoding="utf-8") for s in ROLES[name].sources)
        assert form in text and who, f"OTHERS_RUN {name} {form}: stale"
    for file, pairs in MODE_SPLITS.items():
        text = (KIT / file).read_text(encoding="utf-8")
        assert all(f"\n{label}" in text for pair in pairs for label in pair), (
            f"MODE_SPLITS {file}: stale"
        )
    assert all(guide_paragraphs(r) for r in ROLE_PARAGRAPHS), "ROLE_PARAGRAPHS: a paragraph is gone"
    called = {c[:3] for c in calls()} | {(LAUNCHER, "step", n) for n in launcher_steps()}
    named = {site for s in STARTS for site in s.sites}
    assert named <= called, f"STARTS: stale {sorted(named - called)}"


def top_keys_in_tables(data: dict) -> list[tuple[str, str]]:
    """(key, table) for each top-level kit setting (`config.TOP_KEYS`, `DEFAULT_CONFIG`) found
    inside a table whose `config.TABLE_KEYS` row does not name it (brief #2615 answer 6), as the
    doctor's `misplaced-settings` check names it; a table with no row (`[autopilot] mode`) is its
    own reader's."""
    import config

    found = config.misplaced_settings(data)
    return [(k, w) for k, w, homes in found if homes == (config.TOP_LEVEL,)]


def test_make_project_refuses_a_top_level_setting_inside_a_table(tmp_path):
    """REQ-071: brief #2615 answers 5 and 6, `execution` after `[kit]` is a `[kit]` key to TOML."""
    with pytest.raises(AssertionError, match=r"execution.*kit"):
        make_project(tmp_path, '[kit]\nlayout = "plugin"\nexecution = "local"\n', installed=False)
    with pytest.raises(AssertionError, match="execution"):
        make_project(tmp_path, 'execution = "local"\n', '[flow]\nexecution = "local"\n')
    assert make_project(tmp_path, 'execution = "local"\n[kit]\nlayout = "plugin"\n').is_dir()


def make_project(
    tmp_path: Path, toml: str, there: str | None = None, installed: bool = True
) -> Path:
    """A project whose checkout holds TOML and whose `origin/main` holds THERE (TOML when None).
    Brief #2615 answer 6: a top-level setting that TOML would read inside a table fails here, so no
    test project reads it as its default by table order."""
    from test_conductor_guard import git_in

    for text in (toml, there or ""):
        swallowed = top_keys_in_tables(tomllib.loads(text))
        assert not swallowed, f"a top-level setting is inside a table: {swallowed}"
    root = tmp_path / f"p{len(list(tmp_path.iterdir()))}" / "project"
    root.mkdir(parents=True)
    git_in(root, "init", "-q")
    git_in(root, "remote", "add", "origin", "https://github.com/example/project.git")
    for name, text in (("here", toml), ("there", toml if there is None else there)):
        text = f'default_branch = "main"\n{text}'
        if name == "here":
            (root / "agk.toml").write_text(text, encoding="utf-8")
            continue
        blob = git_in(root, "hash-object", "-w", "--stdin", text=text)
        tree = git_in(root, "mktree", text=f"100644 blob {blob}\tagk.toml\n")
        git_in(
            root,
            "update-ref",
            "refs/remotes/origin/main",
            git_in(root, "commit-tree", tree, "-m", "m", text=""),
        )
    if installed:
        (root / "scripts" / "agk").mkdir(parents=True)
        for script in SCRIPTS.glob("*.py"):
            (root / "scripts" / "agk" / script.name).write_text("print('x')\n", encoding="utf-8")
    return root


def activate(root: Path, monkeypatch) -> None:
    """Judge at ROOT as its hook would: the project folder, the plugin and no record issue read."""
    import route

    monkeypatch.setattr(route, "RECORD_OPEN", {})
    monkeypatch.setattr(route, "record_issues", lambda *_: [])  # the record issue: none, no network
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(root))
    monkeypatch.setenv("CLAUDE_PLUGIN_ROOT", str(KIT))
    monkeypatch.chdir(root)


def decisions(root: Path, monkeypatch, scratch, plugin: bool = False) -> dict[str, bool]:
    """Every judged form of the guarded roles at ROOT -> allowed, in the plugin form with PLUGIN."""
    activate(root, monkeypatch)
    out = {}
    for role in [r for r in COMMANDING if r.guard]:
        for form in judged(role):
            for choice in alternatives(form.text):
                command = fill(choice, scratch[role.name])
                if plugin:
                    command = re.sub(
                        r"scripts/agk/(\w+\.py)", rf'"{KIT}/scripts/agk/\1"', command, count=1
                    )
                out[f"{role.name} {form.where} {choice}"] = judge(role, command, root) is None
    return out


def flow(scratch, merge: str = "true", start: str = "true") -> str:
    adapter = scratch["conductor"]["adapter"]
    return (
        f'[flow]\nauto_merge = {merge}\nauto_merge_method = "squash"\nauto_start = {start}\n'
        f'launch_adapter = "{adapter}"\n'
    )


def test_local_mode_forms_follow_the_execution_setting(tmp_path, monkeypatch, scratch):
    """REQ-071: answer 5, `route.py --all` and `evidence.py check` pass in local mode only, and the
    refusal names the setting, never a value."""
    local = decisions(make_project(tmp_path, 'execution = "local"\n'), monkeypatch, scratch)
    ci = decisions(make_project(tmp_path, 'execution = "ci"\n'), monkeypatch, scratch)
    named = [k for k in local if "route.py --all" in k or "evidence.py check" in k]
    assert len(named) >= 2 and all(local[k] and not ci[k] for k in named), named
    root = make_project(tmp_path, 'execution = "ci"\n')
    activate(root, monkeypatch)
    form = next(f for f in judged(ROLES["conductor"]) if "route.py --all" in f.text)
    reason = judge(ROLES["conductor"], fill(form.text, scratch["conductor"]), root) or ""
    assert "setting: execution" in reason and '"ci"' not in reason


@pytest.mark.parametrize(
    ("merge", "start", "where"), [("false", "true", "here"), ("true", "false", "there")]
)
def test_merge_and_start_forms_need_their_settings_in_both_places(
    tmp_path, monkeypatch, scratch, merge, start, where
):
    """REQ-071: answer 5, the merge and adapter forms pass with `auto_merge`, `auto_start` and
    `launch_adapter` on in the checkout and at `origin/main`, and are refused with one off."""
    on = flow(scratch)
    off = flow(scratch, merge, start)
    both = decisions(make_project(tmp_path, on), monkeypatch, scratch)
    one = decisions(
        make_project(tmp_path, off if where == "here" else on, on if where == "here" else off),
        monkeypatch,
        scratch,
    )
    word = "merge_cleared.py --pr <n> --sha" if merge == "false" else "--adapter"
    named = [k for k in both if word in k]
    assert named and all(both[k] and not one[k] for k in named), named


def pilot(scratch, adapter: str | None = None) -> str:
    """`auto_start` in `[flow]` and the adapter in `[autopilot]`, as `/agk:wsl` leaves them."""
    own = scratch["conductor"]["adapter"] if adapter is None else adapter
    return f'[flow]\nauto_start = true\n[autopilot]\nadapter = "{own}"\n'


def test_the_adapter_forms_pass_with_the_autopilot_adapter_alone(tmp_path, monkeypatch, scratch):
    """REQ-071: brief #2548 answer 2, the adapter forms pass with `[autopilot] adapter` and no
    `[flow] launch_adapter` in the checkout and at `origin/main`."""
    found = decisions(make_project(tmp_path, pilot(scratch)), monkeypatch, scratch)
    named = [k for k in found if "--adapter" in k]
    assert named and all(found[k] for k in named), named


@pytest.mark.parametrize("where", ["here", "there"])
def test_the_adapter_forms_never_read_the_flow_adapter_beside_the_table(
    tmp_path, monkeypatch, scratch, where
):
    """REQ-071: brief #2548 answers 4 and 5, the old key beside `[autopilot]` is not read: the
    forms are refused when the table's adapter differs from them, here or at `origin/main`."""
    beside = flow(scratch) + '[autopilot]\nadapter = "another-start.sh"\n'
    on = flow(scratch)
    here, there = (beside, on) if where == "here" else (on, beside)
    found = decisions(make_project(tmp_path, here, there), monkeypatch, scratch)
    named = [k for k in found if "--adapter" in k]
    assert named and not any(found[k] for k in named), named


def layout_tomls(scratch) -> tuple[str, str]:
    """The installed and the clean project's agk.toml of `layouts`; the clean one with `[kit]`
    last, as `init.py` and `upgrade.py` write it (brief #2615 answer 1)."""
    toml = 'execution = "local"\n' + flow(scratch)
    return toml, toml + '[kit]\nlayout = "plugin"\n'


def test_the_clean_fixture_is_in_local_mode(tmp_path, monkeypatch, scratch):
    """REQ-071: brief #2615 answers 1 and 5, the clean project of `layouts` reads as local, so the
    plugin comparison runs the conductor's local-mode forms."""
    import conductor_guard

    root = make_project(tmp_path, layout_tomls(scratch)[1], installed=False)
    activate(root, monkeypatch)
    assert conductor_guard.local_mode_here() is True


@pytest.fixture(scope="module")
def layouts(tmp_path_factory, scratch) -> tuple[dict[str, bool], dict[str, bool]]:
    """The decisions in an installed project and, in the plugin's form, in a clean one."""
    toml, clean_toml = layout_tomls(scratch)
    with pytest.MonkeyPatch.context() as monkeypatch:
        installed = decisions(
            make_project(tmp_path_factory.mktemp("i"), toml), monkeypatch, scratch
        )
        clean = make_project(tmp_path_factory.mktemp("c"), clean_toml, installed=False)
        return installed, decisions(clean, monkeypatch, scratch, plugin=True)


PLUGIN_CASES = [
    case((r.name, f), f"{r.name}-{f.where}-{key_of(f.text)}", expected(5, r.name, f.file, f.text))
    for r in COMMANDING
    if r.guard
    for f in judged(r)
]


@pytest.mark.parametrize(("name", "form"), PLUGIN_CASES)
def test_the_plugin_layout_gives_the_same_decisions(layouts, name, form):
    """REQ-071: answer 5, `[kit] layout = "plugin"` judges each form in the plugin's form alike."""
    installed, plugin = layouts
    keys = [k for k in installed if k.startswith(f"{name} {form.where} ")]
    assert keys and all(plugin[k] == installed[k] for k in keys), (
        f"{name} {form.where}: differs in the plugin"
    )


@pytest.mark.parametrize("extra", ['review_mode = "team"\n', '[personal]\nforge = "files"\n'])
def test_review_mode_and_forge_change_no_decision(tmp_path, monkeypatch, scratch, extra):
    """REQ-071: answer 5, no form reads `review_mode` or `[personal] forge`."""
    toml = 'execution = "local"\nreview_mode = "solo"\n' + flow(scratch)
    same = decisions(make_project(tmp_path, toml), monkeypatch, scratch)
    rest = toml.replace('review_mode = "solo"\n', "")
    other = rest + extra if extra.startswith("[") else extra + rest  # brief #2615: a top key first
    assert (
        decisions(
            make_project(tmp_path, other),
            monkeypatch,
            scratch,
        )
        == same
    )


@pytest.mark.parametrize(
    "extra", ['[flow]\nbuilder_start = "assign"\n', '[autopilot]\nmode = "on"\n']
)
def test_builder_start_and_autopilot_mode_change_no_start_prompt(tmp_path, monkeypatch, extra):
    """REQ-071: answer 5, the start paths and their prompts are the same under each value."""
    launch = importlib.import_module("launch")
    before = (
        launch.prompt_for("s1", 7),
        launch.resume_for("s1", 7, None, 9, None),
        {c[:3] for c in calls()},
    )
    monkeypatch.chdir(make_project(tmp_path, extra))
    assert (
        launch.prompt_for("s1", 7),
        launch.resume_for("s1", 7, None, 9, None),
        {c[:3] for c in calls()},
    ) == before


def invented(tmp_path: Path, name: str, text: str) -> Role:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return Role("conductor", "conductor_guard", None, ["Bash"], [path])


def test_on_invented_files_an_order_its_guard_refuses_fails(tmp_path, monkeypatch, scratch):
    """REQ-071: answer 7, a refused order and a hedged order not in EXPECTED fail; another actor's
    form, an elided form and an allowed form pass; a placeholder left fails naming its class."""
    monkeypatch.setattr(sys.modules[__name__], "ROLE_PARAGRAPHS", {})
    role = invented(
        tmp_path,
        "role.md",
        (
            "Run `python3 scripts/agk/conductor.py reprove --pr <n> --force`.\n\n"
            "Run `python3 scripts/agk/checklist.py --days 3` once your guard allows it.\n\n"
            "The scheduler runs `python3 scripts/agk/conductor.py watchdog --pass`.\n\n"
            "Then run `python3 scripts/agk/conductor.py lease ... --show` and\n"
            "`python3 scripts/agk/conductor.py sweep`.\n\n"
            "Run `python3 scripts/agk/session.py inbox --session <who>`.\n"
        ),
    )
    forms = judged(role)
    found = [m for f in forms for m in refusals(role, f, scratch["conductor"])]
    assert [f.where for f in forms] == ["role.md:1", "role.md:3", "role.md:7", "role.md:10"]
    assert found[:2] == [
        "conductor role.md:1: refused by conductor guard rule 6",
        "conductor role.md:3: refused by conductor guard rule 6",
    ]
    assert found[2:] == ["conductor role.md:10: placeholder who has no FILL entry"]
    assert not any(expected(1, "conductor", "role.md", f.text) for f in forms)
    assert SHA not in " ".join(found) and scratch["conductor"]["dir"] not in " ".join(found)


def test_on_invented_files_a_ban_and_its_order_fail_unless_they_are_two_modes(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(sys.modules[__name__], "ROLE_PARAGRAPHS", {})
    """REQ-071: answer 7, a ban and its order in one role fail; in two labelled modes they pass."""
    text = (
        "SHORT: Never run `session.py watch`; start no loop.\n\n"
        "LONG: wait with `python3 scripts/agk/session.py watch --pr <n>`.\n"
    )
    role = invented(tmp_path, "modes.txt", text)
    assert list(conflicts(role)) == [("session.py watch", "modes.txt")]
    monkeypatch.setitem(MODE_SPLITS, "modes.txt", [("SHORT", "LONG")])
    assert conflicts(role) == {}
    assert conflicts(
        invented(
            tmp_path, "one.md", text.replace("LONG: ", "") + "Watch with `conductor.py watch`.\n"
        )
    )


# Brief #2617 answer 6 (ADR-1068): no order of a role stands without a guard rule admitting it.
HEDGE = re.compile(r"\b(?:once|when|until|after) (?:your|the|its) guard (?:allows|admits)\b", re.I)


def test_no_refused_order_is_parked_as_an_expected_failure():
    """REQ-071: brief #2617 answer 6, `EXPECTED` holds no form its role's guard refuses."""
    assert [e.id for e in EXPECTED if e.answer == 1] == []


@pytest.mark.parametrize("name", sorted(ROLES))
def test_no_role_file_hedges_an_order_on_its_guard(name):
    """REQ-071: brief #2617 answer 6, no role file says `once your guard allows`."""
    texts = [(rel(s), n, t) for s in ROLES[name].sources for n, t in paragraphs(s)]
    assert [f"{file}:{line}" for file, line, text in texts if HEDGE.search(text)] == []


def test_the_conductor_leaves_the_verdict_status_to_the_merger_job_and_the_sweep():
    """REQ-071: brief #2617 answer 1, the role file orders no status write and says who makes it."""
    text = (AGENTS / "conductor.md").read_text(encoding="utf-8")
    assert "merge_cleared.py --status" not in text
    assert "the merger job sets `agk/verdict` and the sweep refreshes it" in text


def test_an_expected_case_is_a_strict_expected_failure():
    """REQ-071: answer 4, the day a known case is fixed its entry turns the suite red."""
    marked = [
        p for p in FORM_CASES + START_CASES + CONFLICT_CASES + PLUGIN_CASES if p.marks
    ]
    assert marked and all(m.name == "xfail" and m.kwargs["strict"] for p in marked for m in p.marks)
