# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The `layers` step and the architecture record (brief #1588, ADR-0668; SPEC-0072 rule 5; REQ-079).

    python3 scripts/agk/gates/layers.py [--root DIR] [--write-record | --draft]

Reads each `.py` file of a layer of the composed `[architecture]` (`default.toml`, the modules,
then the playbook of `[delivery] work_type`; a file belongs to the first layer whose glob matches
it, paths by forward slash), resolves its `import` and `from` lines, relative ones included, and
fails on one that lands in another layer with no `allow` entry from the first to the second. Each
failure names the rule, both layers and the layer's glob, never a file, a module or a value
(principle 8). `default.toml`'s one `src` layer constrains nothing. With an Accepted stack record
whose runtime is `node` it reads each TypeScript and JavaScript file of a layer instead (brief
#2362, ADR-0977): the literal specifier of `import ... from`, `import "x"`, `export ... from`,
`require("x")` and `import("x")`, comments and template strings dropped, resolved relative to the
file or through a `compilerOptions.paths` alias of the root `tsconfig.json`; a package is in no
layer; a non-literal `require()` or `import()`, or an alias that names no file, is an unread
import, never a pass. Any other runtime is not run (`no reader for <stack>`, brief #1588 `Q-1`).
`--write-record` writes `docs/architecture.md` from `config/forms/architecture.md` once, and
never over a record. Brief #1842 (ADR-0767): with `mode = "adopt"` a set of two or more layers
that holds no source file fails (`no source file is in any layer`), held by no baseline, and
`--write-record` refuses it; with any other mode it is `not run`. `--draft` prints the layers of
an adopted tree, its import directions (Python or Node) and a `[testing] map`, for the person's
yes; it writes nothing. Files only: no network. Installed; it imports only installed
modules. The runner's interface (`RULE`, `check`, `skipped`, `applies`) is that of
`scripts/agk/gates/`; `run_gates.py` runs it after the gates, as a step of `[architecture]`.
"""

from __future__ import annotations

import ast
import os
import posixpath
import re
import sys
from pathlib import Path, PurePosixPath
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # isolated mode (-I) leaves it off

import check_playbooks  # noqa: E402
import playbook_format  # noqa: E402
from common import load_config, utf8_output  # noqa: E402
from impact import matches  # noqa: E402

from gates import pins  # noqa: E402

RULE = "SPEC-0072 rule 5: an import crosses layers in a direction `allow` does not list"
UNREAD = "SPEC-0072 rule 5: a source file of a layer cannot be read"
RECORD = "docs/architecture.md"
TEMPLATE_REL = "config/forms/architecture.md"
TEMPLATE = Path(__file__).resolve().parents[3] / TEMPLATE_REL  # beside this script: the fallback
SKIP_DIRS = {"node_modules", "__pycache__", "venv"}
USAGE = "usage: python3 scripts/agk/gates/layers.py [--root DIR] [--write-record | --draft]"
EMPTY = "SPEC-0072 rule 5: no source file is in any layer"
KEY = "key: architecture.layers"
NO_FILE = "no source file in any layer yet"
DRAFT = "draft layers"
LEFT_OUT = ("docs", "config")  # with the `test_dirs` and the kit's `lint_paths`
READERS = ("python", "node")
UNREAD_IMPORT = (
    "SPEC-0072 rule 5: an unread import: its path is not one literal string or names no file"
)
# brief #2362 (ADR-0977): strings kept, template strings and comments dropped before the patterns
SCRUB = re.compile(
    r"""("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')"""  # a string, kept
    r"""|`(?:\\.|[^`\\])*`|//[^\n]*|/\*.*?\*/""",  # a template string or a comment
    re.S,
)
LEAD = r"(?:^|(?<=[;}]))[ \t]*"
FROM = re.compile(LEAD + r"""(?:import|export)\b[^;'"()=`]*?\bfrom\s*(["'])([^"'\n]+)\1""", re.M)
BARE = re.compile(LEAD + r"""import\s*(["'])([^"'\n]+)\1""", re.M)
CALL = re.compile(r"""(?<![\w$.])(?:require|import)\s*\(\s*(?:(["'])([^"'\n]*)\1\s*[,)])?""")


def architecture(root: Path) -> tuple[list[tuple[str, list[str]]], set[tuple[str, str]]]:
    """The composed layers as (name, globs) and the allowed (from, to) pairs."""
    import run_gates  # brief #1666: the one resolver of the gates' playbook

    path = run_gates.playbook(root)
    if path is None or not path.is_file():
        return [], set()
    arch, _, _ = check_playbooks.standard(path, root)
    layers = [
        (str(x.get("name")), [p for p in x.get("paths", []) if isinstance(p, str)])
        for x in arch.get("layers", [])
        if isinstance(x, dict)
    ]
    allow = {
        (str(e.get("from")), str(e.get("to"))) for e in arch.get("allow", []) if isinstance(e, dict)
    }
    return layers, allow


def layer_of(path: str, layers: list[tuple[str, list[str]]]) -> tuple[str, str] | None:
    """(name, glob) of the first layer whose glob matches the forward-slash path."""
    for name, globs in layers:
        for glob in globs:
            if matches(path, glob):
                return name, glob
    return None


def targets(rel: str, tree: ast.AST) -> list[str]:
    """The module paths (`a/b`) a file imports; relative imports from its own package."""
    package = list(PurePosixPath(rel).parent.parts)
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out += [a.name.replace(".", "/") for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = package[: len(package) - node.level + 1] if node.level else []
            if node.level > len(package) + 1:
                continue
            mod = base + (node.module.split(".") if node.module else [])
            out += ["/".join(mod)] if mod else [a.name for a in node.names]
    return out


def module_layer(module: str, layers: list[tuple[str, list[str]]]) -> tuple[str, str] | None:
    for candidate in (f"{module}.py", f"{module}/__init__.py"):
        found = layer_of(candidate, layers)
        if found:
            return found
    return None


def suffixes(runtime: str) -> tuple[set[str], set[str]]:
    """The file suffixes the runtime's reader reads and the folders it skips."""
    if runtime != "node":
        return {".py"}, SKIP_DIRS
    from gates import node_pack  # noqa: PLC0415 - only a Node tree needs its suffixes

    return set(node_pack.SUFFIXES), SKIP_DIRS | node_pack.SKIP


def sources(root: Path) -> list[str]:
    kinds, skip = suffixes(runtime_of(root))
    out = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in skip)
        rel = Path(folder).relative_to(root).as_posix()
        out += [f if rel == "." else f"{rel}/{f}" for f in sorted(files) if Path(f).suffix in kinds]
    return out


def specifiers(text: str) -> tuple[list[str], bool]:
    """Answer 1: the literal specifiers a TypeScript or JavaScript text imports, and whether a
    `require()` or `import()` takes a path that is not one literal string."""
    text = SCRUB.sub(lambda m: m.group(1) or ("0" if m.group(0)[0] == "`" else " "), text)
    out = [m.group(2) for pattern in (FROM, BARE) for m in pattern.finditer(text)]
    calls = list(CALL.finditer(text))
    return out + [m.group(2) for m in calls if m.group(2)], any(not m.group(2) for m in calls)


Alias = tuple[str, list[tuple[str, str | None, list[str]]]]


def aliases(root: Path) -> Alias:
    """The root `tsconfig.json`'s `baseUrl` and its `paths` as (head, tail, targets), the
    longest head first (Q-1208g-1: the root config only)."""
    from gates import node_pack  # noqa: PLC0415 - the one reader of `tsconfig.json`

    opts = node_pack.options(root, root / node_pack.TSCONFIG) or {}
    base = opts.get("baseUrl")
    paths = opts.get("paths")
    out: list[tuple[str, str | None, list[str]]] = []
    for pattern, targets in (paths if isinstance(paths, dict) else {}).items():
        head, star, tail = str(pattern).partition("*")
        names = [t for t in targets if isinstance(t, str)] if isinstance(targets, list) else []
        out.append((head, tail if star else None, names))
    out.sort(key=lambda x: -len(x[0]))
    return posixpath.normpath(base if isinstance(base, str) else "."), out


def candidates(path: str) -> list[str]:
    kinds = sorted(suffixes("node")[0])
    return [path, *(path + k for k in kinds), *(f"{path}/index{k}" for k in kinds)]


def resolve(root: Path, rel: str, spec: str, alias: Alias) -> str | None | bool:
    """Answer 2: the root-relative path a specifier names; None for a package or a path outside
    the product; False for an alias whose targets name no file."""
    if spec in (".", "..") or spec.startswith(("./", "../")):
        joined = posixpath.normpath(posixpath.join(posixpath.dirname(rel), spec))
        return None if joined == ".." or joined.startswith("../") else joined
    base, table = alias
    for head, tail, targets in table:
        if tail is None and spec != head:
            continue
        if tail is not None and not (
            spec.startswith(head) and spec.endswith(tail) and len(spec) >= len(head) + len(tail)
        ):
            continue
        middle = spec[len(head) : len(spec) - len(tail)] if tail is not None else ""
        for target in targets:
            path = posixpath.normpath(posixpath.join(base, target.replace("*", middle, 1)))
            if not path.startswith("../") and any((root / c).is_file() for c in candidates(path)):
                return path
        return False
    return None


def edges(root: Path, rel: str, layers: list, runtime: str, alias: Alias | None) -> tuple:
    """([(layer, glob)] each import of REL lands in, the unread rule or None)."""
    if runtime == "python":
        try:
            tree = ast.parse((root / rel).read_bytes())
        except (OSError, SyntaxError, ValueError):
            return [], UNREAD
        return [x for m in targets(rel, tree) if (x := module_layer(m, layers))], None
    try:
        specs, unread = specifiers((root / rel).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return [], UNREAD
    out = []
    for spec in specs:
        path = resolve(root, rel, spec, alias or ("", []))
        unread = unread or path is False
        hits = (
            (layer_of(c, layers) for c in candidates(path)) if isinstance(path, str) else iter(())
        )
        out += [x for x in [next((h for h in hits if h), None)] if x]
    return out, UNREAD_IMPORT if unread else None


def findings(root: Path) -> list[tuple[str, str, str]]:
    """(file, rule, path class) of each failure: one per disallowed import, one per unread file."""
    layers, allow = architecture(root)
    if len(layers) < 2:
        return []  # one layer constrains nothing (`default.toml`'s `src`)
    found: list[tuple[str, str, str]] = []
    runtime = runtime_of(root)
    alias = aliases(root) if runtime == "node" else None
    for rel in sources(root):
        own = layer_of(rel, layers)
        if own is None:
            continue
        others, unread = edges(root, rel, layers, runtime, alias)
        if unread:
            found.append((rel, unread, own[1]))
        for other in others:
            if other[0] != own[0] and (own[0], other[0]) not in allow:
                found.append((rel, RULE, f"{own[1]}; layers: {own[0]} to {other[0]}"))
    return found


def problems(root: Path) -> list[tuple[str, str]]:
    """(rule, path class) of each failure, sorted and once each."""
    return sorted({(rule, cls) for _, rule, cls in findings(root)})


def counts(root: Path, playbook: dict[str, Any]) -> dict[str, int]:
    """The runner's baseline interface (brief #1600, ADR-0680): findings per file."""
    out: dict[str, int] = {}
    for rel, _, _ in findings(root):
        out[rel] = out.get(rel, 0) + 1
    return out


def adopted(root: Path) -> bool:
    """Only `mode = "adopt"` reads as adopt; init, none or another value does not."""
    return load_config(root).get("mode") == "adopt"


def empty(root: Path) -> bool:
    """Brief #1842 answer 3: two or more layers and no source file in any of them."""
    found, _ = architecture(root)
    return len(found) >= 2 and not any(layer_of(rel, found) for rel in sources(root))


def unheld(root: Path) -> bool:
    """The runner's hook: a failure no baseline holds or is written from (it counts no file)."""
    return adopted(root) and empty(root)


def applies(root: Path) -> bool:
    """The runner runs the step only where the architecture has two or more layers."""
    return len(architecture(root)[0]) >= 2


def skipped(root: Path) -> str | None:
    """Brief #1588 `Q-1`: the reason the step is not run, or None when it reads the project;
    brief #1842: outside adopt, a layer set that holds no file is not run, never `ok`."""
    runtime = runtime_of(root)
    if runtime not in READERS:
        return f"no reader for {runtime}"
    return NO_FILE if empty(root) and not adopted(root) else None


def runtime_of(root: Path) -> str:
    """The Accepted stack record's runtime; `python` with none chosen."""
    picked = pins.chosen(root)
    if picked is None:
        return "python"
    return next((p[0] for p in picked[1] if p[0] in pins.STACKS), "python")


def check(root: Path, playbook: dict[str, Any]) -> list[tuple[str, str]]:
    """The runner's interface: (rule, path class) of each failure; each names both layers."""
    if unheld(root):
        return [(EMPTY, KEY)]
    return problems(root)


def stack_adr(root: Path) -> str:
    files = [
        p for p in root.glob("docs/adr/*.md") if pins.RECORD.match(p.relative_to(root).as_posix())
    ]
    return f"ADR-{files[0].name[:4]}" if len(files) == 1 else "none chosen yet"


def front_door_services(root: Path) -> list[str]:
    import front_door  # noqa: PLC0415 - only the record writer needs it

    return front_door.chosen_services(root)


def services(root: Path) -> str:
    """Brief #1595 (amendment 204): the chosen option's `External services:` as bullets; the
    diagram draws each, so the written record passes the `architecture-record` step."""
    names = front_door_services(root)
    return "\n".join(f"- {n}: TODO(architect)" for n in names) or "None named by the chosen option."


def template(root: Path) -> Path:
    """The form by `kit_root.kit_file` (brief #2142, ADR-0886): the project's copy in the installed
    layout, the plugin's in a clean one; the copy beside this script when that one is absent. A
    layout `kit_root` refuses reads the copy beside this script too."""
    import kit_root  # noqa: PLC0415 - the one resolver

    try:
        path = kit_root.kit_file(Path(root), TEMPLATE_REL)
    except kit_root.Refused:
        return TEMPLATE
    return path if path.is_file() else TEMPLATE


def write_record(root: Path) -> int:
    """Rule 5: the foundation writes the record once; it changes only by the project's ADR."""
    work_type = playbook_format.declaration(root)[0]
    if work_type is None:
        print("FAIL layers: SPEC-0072 rule 5: the record needs a work type (setting: work_type)")
        return 1
    if adopted(root) and empty(root):
        print(
            "FAIL layers: SPEC-0072 rule 5: the record needs layers that hold the code"
            f" ({KEY}); next: layers.py --draft"
        )
        return 1
    target = root / RECORD
    if target.exists():
        print(f"FAIL layers: SPEC-0072 rule 5: the record exists (path class: {RECORD})")
        return 1
    form = template(root)
    if not form.is_file():
        print("FAIL layers: SPEC-0072 rule 5: the template is missing (path class: config/forms/)")
        return 1
    text = form.read_text(encoding="utf-8")
    import front_door  # noqa: PLC0415 - brief #1952: the one tuple the check reads

    if any(f"\n## {name}\n" not in text for name in front_door.QUALITY_SECTIONS):
        print(
            "FAIL layers: SPEC-0072 rule 5: the template lacks a section"
            " (path class: config/forms/)"
        )
        return 1
    layers, allow = architecture(root)
    rows = "\n".join(f"| `{n}` | {', '.join(f'`{g}`' for g in gs)} |" for n, gs in layers)
    ends = "\n".join(f"- `{a}` may import `{b}`" for a, b in sorted(allow)) or "- none"
    for key, value in {
        "work_type": work_type,
        "layers": rows,
        "allow": ends,
        "stack_adr": stack_adr(root),
        "services": services(root),
        "drawn": "\n".join(f"app -> {n}" for n in front_door_services(root)),
    }.items():
        text = text.replace("{{" + key + "}}", value)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    print(f"ok layers: wrote {RECORD}")
    import check_protected_changes  # brief #1829 answer 4: the classes the record meets

    print(check_protected_changes.protected_line(root, [RECORD]))
    return 0


# --- brief #1842 (ADR-0767): the layers drafted from an adopted tree ------------------------------


def slug(word: str) -> str:
    out = "-".join(
        x for x in "".join(c if c.isalnum() else "-" for c in word.lower()).split("-") if x
    )
    out = "".join(c for c in out if c.isascii())
    return out if playbook_format.SLUG.match(out) else f"layer-{out}".rstrip("-")


def product_files(root: Path, suffixes: set[str]) -> list[str]:
    """The product's source files: hidden folders, `SKIP_DIRS`, the `test_dirs`, the kit's
    `lint_paths`, `docs/` and `config/` left out; paths by forward slash."""
    cfg = load_config(root)
    tests = [str(d).replace("\\", "/").strip("/") for d in cfg["test_dirs"] if isinstance(d, str)]
    kit = [str(d).strip("/") for d in cfg["lint_paths"] if isinstance(d, str)]
    out = []
    for folder, dirs, files in os.walk(root):
        rel = Path(folder).relative_to(root).as_posix()
        keep = []
        for d in sorted(dirs):
            sub = d if rel == "." else f"{rel}/{d}"
            if d.startswith(".") or d in SKIP_DIRS or sub in (*LEFT_OUT, *tests, *kit):
                continue
            keep.append(d)
        dirs[:] = keep
        out += [
            f if rel == "." else f"{rel}/{f}" for f in sorted(files) if Path(f).suffix in suffixes
        ]
    return out


def split(files: list[str], root: Path) -> tuple[str, list[tuple[str, list[str]]]] | None:
    """The shallowest folder level that splits the files into two or more groups: a level with
    one folder and no loose file is descended. (folder, [(name, paths)]), or None."""
    base = ""
    while True:
        inner = [f[len(base) :] for f in files if f.startswith(base)]
        loose = sorted(f"{base}{f}" for f in inner if "/" not in f)
        folders = sorted({f.split("/", 1)[0] for f in inner if "/" in f})
        if len(folders) + bool(loose) >= 2:
            break
        if loose or not folders:
            return None
        base += f"{folders[0]}/"
    groups = [(base.rstrip("/").rsplit("/", 1)[-1] or root.resolve().name, loose)] if loose else []
    groups += [(name, [f"{base}{name}/**"]) for name in folders]
    out: list[tuple[str, list[str]]] = []
    for name, paths in groups:
        named = slug(name) or "layer"
        taken = {n for n, _ in out}
        n, k = named, 2
        while n in taken:
            n, k = f"{named}-{k}", k + 1
        out.append((n, paths))
    return base, out


def directions(root: Path, files: list[str], drafted: list[tuple[str, list[str]]]) -> list:
    """Each (from, to) a Python or Node import takes today between two drafted layers."""
    runtime = runtime_of(root)
    alias = aliases(root) if runtime == "node" else None
    ends = set()
    for rel in files:
        own = layer_of(rel, drafted)
        if own is None:
            continue
        for other in edges(root, rel, drafted, runtime, alias)[0]:
            if other[0] != own[0]:
                ends.add((own[0], other[0]))
    return sorted(ends)


def toml_text(drafted: list, allow: list, tests: str) -> list[str]:
    """The `[architecture]` and `[testing] map` tables, one map code per layer path; an `allow`
    entry (from, to[, adr]) names its ADR when it has one."""
    q = '"{}"'.format
    lines = ["[architecture]", "layers = ["]
    lines += [
        f"  {{ name = {q(n)}, paths = [{', '.join(q(p) for p in ps)}] }}," for n, ps in drafted
    ]
    lines += ["]", "allow = ["]
    for a, b, *adr in allow:
        tail = f", adr = {q(adr[0])}" if adr and adr[0] else ""
        lines.append(f"  {{ from = {q(a)}, to = {q(b)}{tail} }},")
    lines += ["]", "", "[testing]", "map = ["]
    lines += [f"  {{ code = {q(p)}, tests = {q(tests)} }}," for _, ps in drafted for p in ps]
    return [*lines, "]"]


def draft(root: Path) -> tuple[list[str], tuple[list, list, str] | None]:
    """Answer 1: the lines `--draft` prints and the (layers, allow, test glob) they propose."""
    if load_config(root).get("mode") == "init":
        return [f"{DRAFT}: a new project takes the playbook's layers"], None
    runtime = runtime_of(root)
    files = product_files(root, suffixes(runtime)[0])
    found = split(files, root)
    if found is None:
        return [f"{DRAFT}: one part only; the playbook's layers are kept"], None
    drafted = found[1]
    allow = directions(root, files, drafted) if runtime in READERS else []
    dirs = [str(d).replace("\\", "/").strip("/") for d in load_config(root)["test_dirs"]]
    tests = f"{dirs[0]}/**" if dirs and isinstance(dirs[0], str) and dirs[0] else "tests/**"
    head = [f"{DRAFT}: proposal only; a person confirms it"]
    if runtime not in READERS:
        head.append(f"{DRAFT}: no reader for {runtime}")
    return [*head, *toml_text(drafted, allow, tests)], (drafted, allow, tests)


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = list(sys.argv[1:] if argv is None else argv)
    write = "--write-record" in args
    drafting = "--draft" in args
    rest = [a for a in args if a not in ("--write-record", "--draft")]
    bad = write and drafting or len(args) - len(rest) > 1
    if bad or rest and not (len(rest) == 2 and rest[0] == "--root" and rest[1]):
        print(USAGE, file=sys.stderr)
        return 2
    root = Path(rest[1]) if rest else Path.cwd()
    if write:
        return write_record(root)
    if drafting:
        print("\n".join(draft(root)[0]))
        return 0
    import run_gates  # brief #1666: no playbook found is `not run`, never `ok`

    reason = run_gates.missing(root) or skipped(root)
    if reason:
        print(f"layers: not run: {reason}")
        return 0
    found = check(root, {})
    for rule, cls in found:
        print(f"FAIL layers: {rule} {run_gates.where(cls)}")
    if not found:
        print("ok layers")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
