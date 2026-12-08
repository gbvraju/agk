# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The foundation's basics (SPEC-0072 rule 4 as amendment 202 proposes; REQ-079; brief #1594,
ADR-0674).

    python3 scripts/agk/basics.py write [--root DIR]

The foundation build runs `write` once. By `[delivery] work_type` it picks the shape (a web app
and an API service are servers, a data pipeline is a report job) and, for a chosen Python stack,
writes from `config/forms/` (read by `kit_root.kit_file`, brief #2142, ADR-0886): the `.env`
ignore line, `.env.example` (names and placeholders only), the startup settings check, the safe
log, the health address (servers only), `README.md` and `docs/deploy.md` ("local only" until a
hosting option is chosen). It never writes over an existing file. With `mode = "adopt"` it writes
nothing and proposes each missing part as one plain question. A tracked environment file is named
and never removed. Other work types and stacks are said plainly and get theirs with their pack.

A mobile project on the `node` stack (brief #2184, ADR-0906) gets an Expo-managed React Native app
in strict TypeScript from `config/forms/skeleton/react-native/`: `App.tsx` with a bottom tab per
screen of the signed inventory (one Home screen without one), each screen a stub that renders its
drawn states with an offline banner, `app.json` (the project's name only), a strict
`tsconfig.json`, an ESLint config with the node floor and the React rules, `.prettierrc`,
`jest.config.js` and one test per screen. Its packages are rows of `docs/parts.md`, which
`engines.py stack-files` writes into `package.json`; `write` names the ones the record lacks. A
personal sidecar (`[personal]`) is proposed to, as `adopt` is, and never written into. A Flutter
tree gets no skeleton. `NO_SKELETON` says each other work type plainly.

The same mobile write (brief #2179, ADR-0903) appends `DEVICE_LEVELS["mobile"]` to `agk.toml`, only
when no `[proof.app]` exists: the `[proof.app]` area of the skeleton's Jest tests, its `unit` level
on every event and its `device` level (`device_run.py` with the flow tool's command after `--`,
`env = ["emulator"]`, on `main`, `nightly` and `release`). An existing `[proof.app]` is never
rewritten: without
a device level the levels are proposed as one plain question, as in adopt and personal mode.
"""

from __future__ import annotations

import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import design_inventory
import design_signoff
import design_standard
import kit_root
from common import CheckError, load_config, personal_table, utf8_output
from gates.pins import chosen
from parts_record import RECORD as PARTS_RECORD  # the one writer's name for the record
from playbook_format import declaration

FORMS_REL = "config/forms"
FORMS = Path(__file__).resolve().parents[2] / FORMS_REL  # beside this script: the fallback
SKELETON = "skeleton/python"
UNKNOWN = "(path class: config/forms/)"
VARIABLE = re.compile(r"\{\{(\w+)\}\}")
USAGE = "usage: python3 scripts/agk/basics.py write [--root DIR]"
IGNORE = (
    "# A product's own environment file, never committed; `.env.example` holds its names "
    "(brief #1594, ADR-0674).\n.env\n"
)
ASK = "Your project has no {}. Shall I add one? Yes (recommended) · later"
SETTING = {
    "APP_ENV": ("Where the product runs: local or production.", "local or production"),
    "DATABASE_PATH": ("The database file, for example local.db on this machine.", "file path"),
    "PORT": ("The port the server listens on, for example 8000.", "port number"),
}
LOCAL = {"APP_ENV": "local", "DATABASE_PATH": "local.db", "PORT": "8000"}
# work type -> (shape, package folder, what it is); `[architecture] layers` name the folders.
SHAPES = {
    "web-app": ("server", "backend", "A web app"),
    "api-service": ("server", "api", "An API service"),
    "data-pipeline": ("job", "job", "A data and report tool"),
    "mobile": ("app", "src", "A phone app"),  # brief #2184, ADR-0906
}
# Brief #2184 answer 6: each other work type of `playbook_format.WORK_TYPES`, said plainly.
NO_SKELETON = (
    "cloud-migration",
    "rag-app",
    "mcp-server",
    "multi-agent",
    "voice-agent",
    "pilot",
    "ai-feature",  # brief #2359: a capability module, its product's work type writes the skeleton
)
# Brief #2179 (ADR-0903): the test levels each work type's foundation writes into `agk.toml`, so
# every work type with a device gate has a device level (answer 7).
FLOW_TOOL = "maestro test .maestro/ --device {device} --format junit --output {out}"  # Q-2179-1
DEVICE_LEVELS = {
    "mobile": f"""
# The app's test levels (brief #2179, ADR-0903; SPEC-0055 rules 3 and 4): the unit level runs on
# every change; the device level runs the app's flows on each row of docs/test/device-matrix.md
# whose kind AGK_TEST_ENV names (emulator, simulator), and is `not run` without it.
[proof.app]
dirs = ["src"]
patterns = ["*.test.tsx", "*.test.ts"]
command = "npx jest {{files}}"

[proof.app.levels.unit]
command = "npx jest {{files}}"
when = ["pr", "main", "nightly", "release"]
junit = "reports/junit.xml"

[proof.app.levels.device]
# The flow tool after `--`, with {{device}} and {{out}}; Detox or the project's own runner may
# replace it (brief #2179, Q-2179-4: the level's own command names it).
command = "python3 scripts/agk/device_run.py -- {FLOW_TOOL}"
env = ["emulator"]
when = ["main", "nightly", "release"]
""",
}
PROTECTED_LINE = "protected: `agk.toml` (name them in this change's ADR)"
LEVELS_ASK = (
    "Your app has no unit and device test level. Shall I add them? Yes (recommended) · later"
)
STACK_OF = {"server": "python-pyproject", "job": "python-pyproject", "app": "node"}
APP = "skeleton/react-native"
# (source under config/forms/skeleton/react-native/, target, the part's name in the adopt question)
APP_PARTS = [
    ("app.json", "app.json", "app settings file"),
    ("tsconfig.json", "tsconfig.json", "strict TypeScript settings"),
    ("eslint.config.mjs", "eslint.config.mjs", "lint settings with the React rules"),
    ("prettierrc.json", ".prettierrc", "format settings"),
    ("jest.config.js", "jest.config.js", "test settings"),
    ("src/OfflineBanner.tsx", "src/OfflineBanner.tsx", "offline banner"),
]
# Brief #2184 answer 2: the packages the skeleton imports, (name, kind) as `docs/parts.md` rows.
MOBILE_PARTS = (
    ("expo", "runtime"),
    ("react", "runtime"),
    ("react-native", "runtime"),
    ("@react-navigation/native", "runtime"),
    ("@react-navigation/bottom-tabs", "runtime"),
    ("react-native-screens", "runtime"),
    ("react-native-safe-area-context", "runtime"),
    ("typescript", "dev"),
    ("@types/react", "dev"),
    ("jest", "dev"),
    ("jest-expo", "dev"),
    ("@types/jest", "dev"),
    ("@testing-library/react-native", "dev"),
    ("test-renderer", "dev"),
    ("eslint", "dev"),
    ("@eslint/js", "dev"),
    ("typescript-eslint", "dev"),
    ("eslint-plugin-react-hooks", "dev"),
    ("eslint-plugin-react-native", "dev"),
    ("prettier", "dev"),
)
STATE_TEXT = {
    "default": "Ready.",
    "empty": "Nothing here yet.",
    "loading": "Loading.",
    "error": "Something went wrong. Try again.",
    "no-permission": "You do not have access to this.",
    "long-content": "A long list of items.",
    "success": "Done.",
    "offline": "You are offline.",
}
HOME = ("home", (*design_standard.STATES, "offline"))
SERVER = ("APP_ENV", "DATABASE_PATH", "PORT")
# (part, source under config/forms/skeleton/python/, target with {pkg}, the part's name in the
# adopt question)
PARTS = [
    ("all", "common/settings.py", "{pkg}/settings.py", "startup settings check"),
    ("all", "common/logs.py", "{pkg}/logs.py", "safe request log"),
    ("server", "server/__init__.py", "{pkg}/__init__.py", ""),
    ("server", "server/app.py", "{pkg}/app.py", "health check"),
    ("server", "server/__main__.py", "{pkg}/__main__.py", ""),
    ("job", "job/__init__.py", "{pkg}/__init__.py", ""),
    ("job", "job/__main__.py", "{pkg}/__main__.py", "run log"),
    ("job", "job/samples/example.csv", "samples/example.csv", "sample input file"),
]


def form(root: Path, rel: str) -> str:
    """A form's text by `kit_root.kit_file` (ADR-0886): the project's copy in the installed layout,
    the plugin's in a clean one; the copy beside this script when that one is absent (the same file
    in a real install). A refused layout names its setting."""
    path = kit_root.kit_file(Path(root), f"{FORMS_REL}/{rel}")
    return (path if path.is_file() else FORMS / rel).read_text(encoding="utf-8")


def slug(name: str) -> str:
    """`init.slug`, kept here: `init.py` is kit-only and an installed project runs this script."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "project"


def render(text: str, variables: dict[str, str]) -> str:
    """`init.render` over a form: each `{{name}}` from VARIABLES; an unknown one is refused."""

    def sub(match: re.Match) -> str:
        if match.group(1) not in variables:
            raise kit_root.Refused(
                "basics: a form uses an unknown variable (path class: config/forms/)"
            )
        return variables[match.group(1)]

    return VARIABLE.sub(sub, text)


def rendered(root: Path, shape: str, pkg: str, what: str) -> dict[str, tuple[str, str]]:
    """Each file the shape writes: target -> (its text, the adopt question's part name)."""
    names = SERVER if shape == "server" else ("APP_ENV",)
    run = f"-m {pkg}" + ("" if shape == "server" else " samples/example.csv")
    check = f"Check it: `python3 -m {pkg} --check` (asks the health address once)\n"
    variables = {
        "project": slug(root.resolve().name),
        "plugin": kit_root.PLUGIN_ROOT,  # the resolver alone names the variable (ADR-0630)
        "settings": "\n".join(f"# {SETTING[n][0]}\n{n}=<{SETTING[n][1]}>" for n in names),
        "what": f"{what}. The foundation wrote its settings check, its safe log"
        + (" and its health address." if shape == "server" else " and its run line."),
        "local": ", ".join(f"`{n}={LOCAL[n]}`" for n in names),
        "run": f"python3 {run}",
        "run_windows": f"py {run}",
        "check": check if shape == "server" else "",
        "hosting": "local only",
        "health": ", then check that `/health` answers ok" if shape == "server" else "",
    }
    out: dict[str, tuple[str, str]] = {}
    for name, target, part in (
        ("project-settings-example.txt", ".env.example", "example settings file"),
        ("project-readme.md", "README.md", "README"),
        ("deploy.md", "docs/deploy.md", "written deploy step"),
    ):
        out[target] = (render(form(root, name), variables), part)
    for kind, source, target, part in PARTS:
        if kind in ("all", shape):
            out[target.format(pkg=pkg)] = (form(root, f"{SKELETON}/{source}"), part)
    return out


def screens(root: Path) -> list[tuple[str, tuple[str, ...]]]:
    """(screen id, its drawn states) of each screen of the signed inventory (its digest has an
    `inventory` row, SPEC-0037 rule 9), `offline` always among them (ADR-0902); one Home screen
    when the inventory is missing, unsigned or has none."""
    try:
        now = design_signoff.inventory_digest(root)
        rows = design_signoff.rows(root)
    except CheckError:
        return [HOME]
    if not any(r["kind"] == "inventory" and r["digest"] == now for r in rows):
        return [HOME]
    text = (root / design_inventory.INVENTORY).read_text(encoding="utf-8")
    out: list[tuple[str, tuple[str, ...]]] = []
    for heading, lines in design_inventory._parts(text).get("Screens", []):
        if not design_inventory.SLUG.match(heading) or heading in dict(out):
            continue  # the inventory check names it
        drawn = [
            m.group(1)[len("State ") :].strip()
            for m in map(design_inventory.FIELD.match, lines)
            if m and m.group(1).startswith("State ") and m.group(2).strip() == "yes"
        ]
        out.append((heading, tuple(dict.fromkeys([*drawn, "offline"]))))
    return out or [HOME]


def component(screen: str) -> tuple[str, str]:
    """(the component's name, the tab's title) of a screen id: `my-bookings` is `MyBookingsScreen`
    and `My bookings`."""
    pascal = "".join(word.capitalize() for word in screen.split("-"))
    words = screen.replace("-", " ")
    return ("Screen" if pascal[0].isdigit() else "") + pascal + "Screen", words.capitalize()


def app_rendered(root: Path) -> dict[str, tuple[str, str]]:
    """Brief #2184 answer 1: each file of the app skeleton, target -> (its text, its part name)."""
    project = slug(root.resolve().name)
    out: dict[str, tuple[str, str]] = {}
    found = [(component(screen), states) for screen, states in screens(root)]
    imports = "\n".join(
        f'import {{ {name} }} from "./src/screens/{name}";' for (name, _), _ in found
    )
    tabs = "\n".join(
        f'          <Tab.Screen name="{title}" component={{{name}}} />'
        for (name, title), _ in found
    )
    out["App.tsx"] = (
        render(form(root, f"{APP}/App.tsx"), {"imports": imports, "tabs": tabs}),
        "app entry with its tabs",
    )
    for source, target, part in APP_PARTS:
        out[target] = (render(form(root, f"{APP}/{source}"), {"project": project}), part)
    screen_form = form(root, f"{APP}/src/screens/Screen.tsx")
    test_form = form(root, f"{APP}/src/screens/Screen.test.tsx")
    for (name, title), states in found:
        variables = {
            "name": name,
            "title": title,
            "first": "default" if "default" in states else states[0],
            "states": ", ".join(f'"{s}"' for s in states),
            "texts": "\n".join(
                f'  {key(s)}: "{STATE_TEXT.get(s, f"The {s} state.")}",' for s in states
            ),
        }
        out[f"src/screens/{name}.tsx"] = (render(screen_form, variables), "screen stub")
        out[f"src/screens/__tests__/{name}.test.tsx"] = (
            render(test_form, variables),
            "screen test",
        )
    return out


def key(state: str) -> str:
    """A state as an object key the way Prettier writes it: quoted only when it must be."""
    return state if re.match(r"^[A-Za-z_$][\w$]*$", state) else f'"{state}"'


def missing_parts(root: Path) -> list[str]:
    """Brief #2184 answer 2: the skeleton's packages that `docs/parts.md` names in no row."""
    path = root / PARTS_RECORD
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    return [name for name, _ in MOBILE_PARTS if f"| {name} |" not in text]


def personal(root: Path) -> bool:
    """A personal sidecar (`[personal]`, SPEC-0041): the skeleton is proposed, never written; an
    unreadable table is read as one, so nothing is written."""
    try:
        return personal_table(root) is not None
    except (CheckError, OSError, ValueError):
        return True


def tracked_env(root: Path) -> bool:
    done = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "ls-files", "--", ".env"],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    return bool(done.stdout.strip())


def write(root: Path) -> list[str]:
    """The lines `write` prints; each names a path or a setting, never a value."""
    work_type = declaration(root)[0]
    if work_type is None:
        return ["basics: not run: no work type (setting: work_type)"]
    adopt = load_config(root)["mode"] == "adopt" or personal(root)
    out = ["warning: a tracked environment file (path class: .env); remove it from git yourself"]
    out = out if tracked_env(root) else []
    ignore = root / ".gitignore"
    lines = ignore.read_text(encoding="utf-8").splitlines() if ignore.is_file() else []
    if ".env" not in lines:
        if adopt:
            out.append(f"proposed: .gitignore: {ASK.format('ignore line for its .env file')}")
        else:
            old = ignore.read_text(encoding="utf-8") if ignore.is_file() else ""
            ignore.write_text(
                old + ("\n" if old and not old.endswith("\n") else "") + IGNORE, "utf-8"
            )
            out.append("wrote .gitignore: the .env line")
    if work_type not in SHAPES:
        return [
            *out,
            "not written: basics: no skeleton for this work type yet (setting: work_type)",
        ]
    stack, shape = chosen(root), SHAPES[work_type]
    if stack is None or stack[0][0] != STACK_OF[shape[0]]:
        other = stack is not None or (root / "pubspec.yaml").is_file()  # a Flutter tree's own
        why = "no skeleton for this stack yet" if other else "no stack chosen"
        return [*out, f"not written: basics: {why} (setting: stack record)"]
    asked: set[str] = set()
    files = app_rendered(root) if shape[0] == "app" else rendered(root, *shape)
    for target, (text, part) in files.items():
        path = root / target
        if path.exists():
            out.append(f"kept {target}")
        elif adopt:
            if part and part not in asked:
                asked.add(part)
                out.append(f"proposed: {target}: {ASK.format(part)}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))
            out.append(f"wrote {target}")
    if work_type in DEVICE_LEVELS:
        out.extend(levels_lines(root, work_type, adopt))
    lacking = missing_parts(root) if shape[0] == "app" else []
    if lacking:
        out.append(
            f"next: record the skeleton's parts in {PARTS_RECORD} ({', '.join(lacking)}), "
            "then run `engines.py stack-files` and `npm install`"
        )
    return out


def levels_lines(root: Path, work_type: str, adopt: bool) -> list[str]:
    """Brief #2179 answers 1 and 6: append the levels to `agk.toml` when it has no `[proof.app]`,
    keep an area that has a device level, and otherwise propose them; the lines that say which.
    A write names its protected class, so the foundation's change carries an ADR naming it."""
    path = root / "agk.toml"
    try:
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        proof = tomllib.loads(text).get("proof", {})
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return ["not written: agk.toml cannot be read (setting: proof)"]
    app = proof.get("app") if isinstance(proof, dict) else None
    if isinstance(app, dict) and "device" in (app.get("levels") or {}):
        return ["kept agk.toml: [proof.app]"]
    if adopt or app is not None:
        return [f"proposed: agk.toml: {LEVELS_ASK}"]
    gap = "\n" if text and not text.endswith("\n") else ""
    path.write_bytes((text + gap + DEVICE_LEVELS[work_type]).encode("utf-8"))
    return ["wrote agk.toml: the app's unit and device test levels", PROTECTED_LINE]


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] != ["write"] or len(args) not in (1, 3) or (len(args) == 3 and args[1] != "--root"):
        print(USAGE, file=sys.stderr)
        return 2
    root = Path(args[2]) if len(args) == 3 else Path.cwd()
    try:
        print("\n".join(write(root)))
    except kit_root.Refused as exc:
        print(f"refused: {exc}")
        return 1
    except OSError:
        print("refused: basics: a form cannot be read (path class: config/forms/)")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
