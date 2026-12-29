# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The playbook check (SPEC-0038 rules 1 to 4; REQ-045 AC1 and AC4). Installed: `kit/manifest.json`
lists it in `verbatim`, with the module it imports, `playbook_format.py`.

Checks every `config/playbooks/*.toml` of the repository with `playbook_format.problems` and
prints `ok playbooks (<n> playbooks)`, `ok playbooks (none)` when there is no playbook, or one
`FAIL playbooks:` line per problem, naming the rule and the file and never a value, and exits 1.
It checks the declaration of rule 5 as well (`playbook_format.declaration`, brief #650, ADR-0312):
an unknown `work_type`, or one whose playbook is missing, is one more `FAIL playbooks:` line naming
the setting; with no declaration, or a sound one, the output is unchanged. A step of
`agk-governance` after `check_design.py`. Files only: no network, nothing written.

The composed gates (SPEC-0048 rules 21 and 23; REQ-055 AC8; brief #693): `composed(path, root)`
gives a playbook's gates and evidence, `default`, then each module it names, then its own, each id
or item once at its first place, and the problems of the composition. A gate restated with the
same or a stronger kind and `owner_only` replaces the one held; a restatement as `judgement` of a
`check`, or one that turns `owner_only` from `true` to `false`, keeps the gate held and is one
`FAIL playbooks:` line naming the rule and the key, never a value, as is a module that names
modules of its own.

The composed standard part (SPEC-0072 rule 2; REQ-079 AC1; brief #1585, ADR-0665):
`standard(path, root)` gives the composed `[architecture]` (the last one declared), the composed
`[[standards]]` and the problems. A weaker restatement of one of the eight enterprise gates names
its fixed id; an `allow` entry that a project's own (derived) playbook adds without an `adr` whose
file is under `docs/adr/` is refused naming the key `allow`; a pack restated for the same stack that
drops a held rule code is refused naming the key `standards.rules`. A stack of
`config/stack-signals.toml` with no `[[standards]]` entry in any playbook is one `warn playbooks:`
line on stderr, never a failure.

The stack-keyed standards file (SPEC-0072 rules 2 and 6; REQ-079; brief #1974, ADR-0817):
`config/standards.toml`, read by `kit_root.kit_file` (the project's copy, or the plugin's in a clean
project), holds `[[standards]]` entries with one more key, `runtime`. `standard` composes first the
entries of the runtime `pins.chosen` names, for every work type, then the playbook layers, so a
playbook entry for the same stack replaces one and is held by the `standards.rules` refusal; with no
runtime chosen it composes none of them. `standards_file` checks the file's form, each refusal
`SPEC-0072 rule 2: config/standards.toml: <what> (key: standards.<key>)`, never a value; a missing
file is no entries; `cmd_check` counts its stacks as packed in the warning.

The gate runner (SPEC-0072 rule 3; REQ-079 AC2; brief #1586, ADR-0666): once the playbooks pass,
the check runs `run_gates.py` in the same process, so every check gate's step runs in the step
`check_playbooks` of the `governance` job and in `make governance` with no workflow change
(Q-1586-3), and its exit code is the runner's; with no check gate it adds no line.

The domain packs (SPEC-0074 rule 2; REQ-081 AC1; brief #1935, ADR-0804): `findings` of every
playbook adds `check_domains.findings`, so a pack's problem is one more `FAIL playbooks:` line and
`ok playbooks` is unchanged when there is none; a stale `as_of` is a `warn domains:` line on stderr.

The one composition (SPEC-0074 rule 4; REQ-081 AC2; brief #1936, ADR-0805): `composed` judges the
layers that `check_domains.compose` gives, the playbook's and then each pack of `[domain] packs`,
so a pack gate restated weaker is the same `rule 21:` line naming the pack's file and the key; the
order of `default`, the modules and the playbook is unchanged (Q-D74B-3).

The depth floor (SPEC-0072 rule 2 by amendment 303; REQ-079; brief #2365, ADR-0980): a playbook's
role is its own `role` key, else its row of `config/playbook-roles.toml`; with the table present a
shipped playbook with no role fails. A `shape` starts `[split] brief_order` with `foundation`, has
three or more phases, two or more layers and an `allow` direction, each layer path a `[testing] map`
code, a registry step for every check gate and no `judgement` gate whose id `config/check-gates.txt`
lists; a `capability` has a registry step for every check gate and three or more `[[discovery]]`
items; a `base` is exempt. The floor is on the files, never composed. Each playbook below its floor
is held at its count on `config/agk-baseline/playbook-floor.txt` (written when missing in
`mode = "adopt"`) and fails only when the count rises; `--floor` lists each with its count.
"""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import kit_root
import packs
import playbook_format
from common import repo_root, run, utf8_output
from gates import baseline, pins

NAME = "playbooks"
CHECK, JUDGEMENT = playbook_format.GATE_KINDS
STANDARDS = "config/standards.toml"  # brief #1974 (ADR-0817): the stack-keyed entries
FILE_KEYS = {**playbook_format.STANDARD_KEYS, "runtime": playbook_format.STR}
ROLES = "config/playbook-roles.toml"  # brief #2365 (ADR-0980): the role of every shipped playbook
CHECK_GATES = "config/check-gates.txt"  # the gate ids the specs mark `check`
FLOOR = "playbook-floor"  # its baseline: config/agk-baseline/playbook-floor.txt
MIN_PHASES, MIN_LAYERS, MIN_DISCOVERY = 3, 2, 3  # Q-1208i-2: web-app's shape at its minimum


def _load(path: Path) -> dict[str, Any]:
    """The playbook at `path`, or an empty table when it cannot be read: `problems` reports it."""
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError):
        return {}


def _gates(data: dict[str, Any]) -> list[dict[str, Any]]:
    """The gates of a playbook with a string id; `problems` reports any other."""
    found = data.get("gates")
    if not isinstance(found, list):
        return []
    return [g for g in found if isinstance(g, dict) and isinstance(g.get("id"), str)]


def _evidence(data: dict[str, Any]) -> list[str]:
    found = data.get("evidence")
    return [e for e in found if isinstance(e, str)] if isinstance(found, list) else []


def _weakened(new: dict[str, Any], held: dict[str, Any]) -> list[str]:
    """The keys in which `new` is weaker than `held` (SPEC-0048 rule 21): a check's `step` is kept
    too, so a restatement never moves a gate to another step (fix list on 0ed1a719 item 1)."""
    keys = []
    if new.get("kind") == JUDGEMENT and held.get("kind") == CHECK:
        keys.append("kind")
    elif held.get("kind") == CHECK and "step" in held and new.get("step") != held["step"]:
        keys.append("step")
    if new.get("owner_only") is False and held.get("owner_only") is True:
        keys.append("owner_only")
    return keys


def _layers(path: Path, root: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """`default`, then each module, then each declared module not taken, then the playbook; and
    the problem of a module with modules."""
    base = playbook_format.default_playbook(root)  # brief #1666: the project's, else the plugin's
    layers = [_load(base)] if path.stem != playbook_format.BASE and base is not None else []
    names = playbook_format.modules(path, root)
    names += [n for n in _declared_modules(path, root) if n not in names]
    named = [_load(playbook_format.path(root, n)) for n in names]
    problems = []
    if any(module.get("modules") for module in named):
        rel = f"{playbook_format.FOLDER}/{path.name}"
        problems.append(f"rule 23: {rel}: a playbook in `modules` names modules (key: modules)")
    beneath = [_load(p) for _, p in _beneath(path, root)]
    return [*layers, *named, *beneath, _load(path)], problems


def _declared_modules(path: Path, root: Path) -> list[str]:
    """Amendment 301 (brief #2360, `Q-1208d-1`): the `[delivery] modules` names, for the declared
    playbook only, so every other playbook checked composes as before."""
    selected = playbook_format.selected(root)
    if selected is None or Path(selected).resolve() != Path(path).resolve():
        return []
    return playbook_format.declared_modules(root)


def _beneath(path: Path, root: Path) -> list[tuple[str, Path]]:
    """SPEC-0077 rule 5 (brief #2032, `Q-2032-3`): for a pack's playbook, the same-named files
    of the layers before it (`agk-core`, earlier packs), which it restates and never weakens; none
    for the kit's or the project's playbook, which compose as before."""
    found = [(layer, p) for layer, p in packs.files(root, "playbooks") if p.name == path.name]
    at = [i for i, (layer, p) in enumerate(found) if p == path and layer not in _OWN]
    return found[: at[0]] if at else []


_OWN = (packs.CORE, packs.PROJECT)


def composed(path: Path, root: Path) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """SPEC-0048 rules 21 and 23: the composed gates and evidence of the playbook at `path`, and the
    problems of the composition, each naming the rule, the file and the key, never a value."""
    import check_domains  # here: config imports it lazily as well

    path, root = Path(path), Path(root)
    layers, problems = _layers(path, root)
    pairs, refused = check_domains.compose(root, layers)  # brief #1936: the packs come last
    problems += refused
    beneath = _beneath(path, root)  # SPEC-0077 rule 5: each pack layer names its pack
    if beneath:
        mine = next(layer for layer, p in packs.files(root, "playbooks") if p == path)
        own = f"{playbook_format.FOLDER}/{path.name}"
        marks = [packs.label(layer, own) for layer, _ in [*beneath, (mine, path)]]
        start = len(layers) - len(marks)
        pairs[start : len(layers)] = [(m, pairs[start + i][1]) for i, m in enumerate(marks)]
    rel = f"{playbook_format.FOLDER}/{path.name}"
    gates: dict[str, dict[str, Any]] = {}
    evidence: dict[str, None] = {}
    weak: set[tuple[str, str]] = set()
    for where, layer in pairs:
        evidence.update(dict.fromkeys(_evidence(layer)))
        for gate in _gates(layer):
            held = gates.get(gate["id"])
            keys = _weakened(gate, held) if held else []
            # SPEC-0072 rule 2: the eight enterprise ids are the kit's own names, never a value
            named = gate["id"] in playbook_format.ENTERPRISE
            prefix = f"gate: {gate['id']}, " if named else ""
            weak.update((where or rel, f"{prefix}key: {key}") for key in keys)
            if not keys:
                gates[gate["id"]] = gate
    problems += [
        f"rule 21: {file}: a gate is restated weaker ({key})" for file, key in sorted(weak)
    ]
    return list(gates.values()), list(evidence), problems


def _added_without_adr(layer: dict[str, Any], held: set[tuple[Any, Any]], root: Path) -> bool:
    """A project's own playbook adds an `allow` entry that names no ADR file of the project."""
    name = layer.get("work_type")
    if not isinstance(name, str) or not playbook_format.is_derived(name, root):
        return False
    allow = layer["architecture"].get("allow", [])
    for entry in allow if isinstance(allow, list) else []:
        if not isinstance(entry, dict) or (entry.get("from"), entry.get("to")) in held:
            continue
        adr = entry.get("adr")
        number = adr[4:] if isinstance(adr, str) and playbook_format.ADR_ID.match(adr) else None
        if number is None or not list((root / "docs" / "adr").glob(f"{number}-*.md")):
            return True
    return False


def _codes(entry: dict[str, Any]) -> set[str]:
    rules = entry.get("rules")
    codes = rules.get("codes") if isinstance(rules, dict) else None
    extra = set(playbook_format.work_type_codes(rules) or [])  # brief #2184: a work type's too
    return {c for c in codes if isinstance(c, str)} | extra if isinstance(codes, list) else extra


def _carried(held: dict[str, Any] | None, entry: dict[str, Any]) -> dict[str, Any]:
    """Brief #2184 (ADR-0906): an entry whose `rules` has no `work_types` keeps the held entry's,
    so a project's own older copy of a playbook keeps a work type's codes instead of dropping
    them."""
    old = held.get("rules") if isinstance(held, dict) else None
    rules = entry.get("rules")
    if not isinstance(old, dict) or "work_types" not in old or not isinstance(rules, dict):
        return entry
    if "work_types" in rules:
        return entry
    return {**entry, "rules": {**rules, "work_types": old["work_types"]}}


def _pack(runtime: str) -> Any:
    """The pack module of `run_gates.PACKS` that serves the runtime's stack class, else None."""
    import importlib

    import run_gates  # here: the runner imports this module

    stack = pins.STACKS[runtime][0]
    modules = [importlib.import_module(f"gates.{name}") for name in run_gates.PACKS]
    return next((m for m in modules if stack in m.STACKS), None)


def _served(runtime: str) -> tuple[str, ...]:
    """The stacks of the pack module that serves the runtime's stack class, else none."""
    module = _pack(runtime)
    return tuple(module.STACKS) if module is not None else ()


def _entry_problems(entry: dict[str, Any], known: list[str] | None) -> list[str]:
    out = []
    for key in entry:
        if key not in FILE_KEYS:
            out.append(f"an entry has a key outside the format (key: standards.{key})")
    for key, kind in FILE_KEYS.items():
        if key not in entry:
            out.append(f"an entry is missing the key `{key}` (key: standards.{key})")
        elif not playbook_format._is(entry[key], kind):
            out.append(f"an entry's key `{key}` has the wrong type (key: standards.{key})")
    rules = entry.get("rules")
    if isinstance(rules, dict):
        required = playbook_format.RULES_KEYS
        optional = playbook_format.RULES_OPTIONAL
        found = playbook_format._table_keys(STANDARDS, "rules", rules, required, optional)
        found += [] if playbook_format.work_type_codes(rules) is not None else ["work_types"]
        out += ["a `rules` table is not in the format (key: standards.rules)"] if found else []
    config = entry.get("config")
    if isinstance(config, str) and not playbook_format._inside(config):
        out.append("a `config` is not inside the project (key: standards.config)")
    runtime, stack = entry.get("runtime"), entry.get("stack")
    if isinstance(runtime, str) and runtime not in pins.STACKS:
        out.append("a `runtime` is not a key of the stack table (key: standards.runtime)")
    if not isinstance(stack, str) or not isinstance(runtime, str) or runtime not in pins.STACKS:
        return out
    if known is not None and stack not in known:
        out.append(f"a `stack` is not a stack of {playbook_format.STACKS} (key: standards.stack)")
    elif stack not in _served(runtime):
        out.append("a `stack` is not one the runtime's pack serves (key: standards.stack)")
    return out


def standards_file(root: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Brief #1974 answer 4: the entries of `config/standards.toml` and the problems of its form,
    each naming the key or the path class, never a value; a missing file is no entries. The file
    of each layer of `packs.files` (SPEC-0077 rule 5, brief #2032) in order: a later layer's
    entry for a stack replaces the held one only when its `rules` drops no code, else it is
    refused naming the layer's path class. Raises `kit_root.Refused` as `kit_file` does (a clean
    project with no plugin) and `packs.Refused`, each naming the setting."""
    root = Path(root)
    held: list[dict[str, Any]] = []
    lines: dict[str, None] = {}
    known = playbook_format.stacks(root)
    for layer, path in packs.files(root, "standards"):
        name = packs.label(layer, STANDARDS)
        where = f"{playbook_format.SPEC72}: {name}:"
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError):
            lines[f"{where} the file is not TOML (path class: {name})"] = None
            continue
        found = data.get("standards", [])
        if not isinstance(found, list) or not all(isinstance(e, dict) for e in found):
            lines[f"{where} `standards` is not a list of tables (key: standards)"] = None
            continue
        found = [packs.plain(e, layer) for e in found]
        out: dict[str, None] = {}
        for entry in found:
            out.update(dict.fromkeys(_entry_problems(entry, known)))
        names = [e["stack"] for e in found if isinstance(e.get("stack"), str)]
        if len(set(names)) != len(names):
            out["a `stack` appears twice (key: standards.stack)"] = None
        for entry in found if held else ():
            at = [i for i, e in enumerate(held) if e.get("stack") == entry.get("stack")]
            if not at:
                held.append(entry)
            elif _codes(held[at[0]]) <= _codes(entry):
                held[at[0]] = entry
            else:
                out["a pack's `rules` drops a rule code (key: standards.rules)"] = None
        held = held or found  # the first layer's entries as they are (brief #1974)
        lines.update(dict.fromkeys(f"{where} {line}" for line in out))
    return held, list(lines)


def stack_entries(root: Path) -> list[dict[str, Any]]:
    """Brief #1974 answer 2: the file's entries of each runtime whose pack module is `on`, the one
    the one Accepted stack record chose (the pack's own reading of `pins.chosen`), or none (no
    work type, no record, a Proposed record, two records or two runtimes, a Node record with no
    `package.json`)."""
    root = Path(root)
    on: dict[str, bool] = {}
    for key in pins.STACKS:
        module = _pack(key)
        on[key] = module is not None and bool(module.on(root))
    if not any(on.values()):
        return []
    return [e for e in standards_file(root)[0] if on.get(str(e.get("runtime")), False)]


def standard(path: Path, root: Path) -> tuple[dict[str, Any], list[dict[str, Any]], list[str]]:
    """SPEC-0072 rule 2: the composed `[architecture]` and `[[standards]]` of the playbook at
    `path`, and the problems of their composition, naming the rule, the file and the key; the
    chosen runtime's entries of `config/standards.toml` come first (brief #1974, ADR-0817)."""
    path, root = Path(path), Path(root)
    layers, _ = _layers(path, root)
    rel = f"{playbook_format.FOLDER}/{path.name}"
    architecture: dict[str, Any] = {}
    packs: dict[str, dict[str, Any]] = {}
    keys: set[str] = set()
    layers = [{"standards": stack_entries(root)}, *layers]
    for layer in layers:
        own = layer.get("architecture")
        if isinstance(own, dict):
            held = {(e.get("from"), e.get("to")) for e in architecture.get("allow", [])}
            if _added_without_adr(layer, held, root):
                keys.add("an `allow` entry is added without an ADR in the project (key: allow)")
            architecture = own
        found = layer.get("standards")
        for entry in found if isinstance(found, list) else []:
            stack = entry.get("stack") if isinstance(entry, dict) else None
            if not isinstance(stack, str):
                continue
            entry = _carried(packs.get(stack), entry)
            if stack in packs and not _codes(packs[stack]) <= _codes(entry):
                keys.add("a pack's `rules` drops a rule code (key: standards.rules)")
            packs[stack] = entry
    problems = [f"{playbook_format.SPEC72}: {rel}: {key}" for key in sorted(keys)]
    return architecture, list(packs.values()), problems


def _check_ids(root: Path) -> set[str]:
    try:
        lines = kit_root.kit_file(Path(root), CHECK_GATES).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError, kit_root.Refused):
        return set()  # a missing list is an empty one; the declaration names a refused layout
    return {line.strip() for line in lines if line.strip() and not line.startswith("#")}


def _has_step(step: object) -> bool:
    """A step in the runner's registry form whose module file is present (brief #2365 answer 7)."""
    import run_gates  # here: the runner imports this module

    if not isinstance(step, str) or not run_gates.STEP.match(step):
        return False
    return (run_gates.REGISTRY / f"{step.replace('-', '_')}.py").is_file()


def _tables(value: object) -> list[dict[str, Any]]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def floor(path: Path, root: Path, role: str) -> list[str]:
    """Amendment 303: the floor items of `role` the playbook at `path` misses, one line each,
    naming the rule, the file and the key (a gate by its id, a kit name), never a value."""
    if role not in ("shape", "capability"):
        return []
    data = _load(Path(path))
    out = []
    if role == "shape":
        split = data.get("split")
        order = split.get("brief_order") if isinstance(split, dict) else None
        if not isinstance(order, list) or order[:1] != [playbook_format.FOUNDATION]:
            out.append("`brief_order` does not start with `foundation` (key: split.brief_order)")
        if len(_tables(data.get("phases"))) < MIN_PHASES:
            out.append("fewer than three phases (key: phases)")
        arch = data.get("architecture")
        arch = arch if isinstance(arch, dict) else {}
        layers = _tables(arch.get("layers"))
        if len(layers) < MIN_LAYERS:
            out.append("fewer than two layers (key: architecture.layers)")
        if not _tables(arch.get("allow")):
            out.append("no allowed direction between layers (key: architecture.allow)")
        testing = data.get("testing")
        testing = testing if isinstance(testing, dict) else {}
        codes = {m.get("code") for m in _tables(testing.get("map"))}
        paths = [p for layer in layers for p in layer.get("paths") or []]
        if any(p not in codes for p in paths):
            out.append("a layer path is not a `[testing] map` code (key: testing.map)")
    check_ids = _check_ids(root) if role == "shape" else set()
    for gate in _gates(data):
        if gate.get("kind") == CHECK and not _has_step(gate.get("step")):
            out.append(f"the gate {gate['id']} names no registry step (key: gates.step)")
        elif gate.get("kind") == JUDGEMENT and gate["id"] in check_ids:
            out.append(
                f"the gate {gate['id']} is a check item shipped as a judgement (key: gates.kind)"
            )
    if role == "capability" and len(_tables(data.get("discovery"))) < MIN_DISCOVERY:
        out.append("fewer than three `[[discovery]]` items (key: discovery)")
    rel = f"{playbook_format.FOLDER}/{Path(path).name}"
    return [f"{playbook_format.SPEC72}: {rel}: {line}" for line in out]


def _roles(root: Path) -> tuple[dict[str, Any] | None, list[str]]:
    """The roles table, or None when the project has none; and its refusals, never a value."""
    try:
        file = kit_root.kit_file(Path(root), ROLES)
    except kit_root.Refused:
        return None, []  # the declaration names the setting (`layout`, the plugin root)
    if not file.is_file():
        return None, []
    try:
        table = tomllib.loads(file.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError):
        return {}, [f"rule 1: {ROLES}: the file is not TOML (path class: config/)"]
    bad = any(v not in playbook_format.ROLES for v in table.values())
    return table, [f"rule 1: {ROLES}: the role is refused (key: role)"] if bad else []


def _assigned(root: Path, files: list[Path]) -> tuple[list[tuple[Path, str]], list[str]]:
    """Each playbook with a sound role, and the problems of the roles (brief #2365 answers 1, 5, 6).
    The table gives the role in the kit (it has `kit/manifest.json`) and of a pack's playbook; a
    project's verbatim copy of a shipped playbook is the kit's, held by the kit's own governance."""
    table, problems = _roles(root)
    kit = (Path(root) / "kit" / "manifest.json").is_file()
    out = []
    for path in files:
        rel = f"{playbook_format.FOLDER}/{path.name}"
        own = _load(path).get("role")
        by_table = kit or playbook_format._pack_layer(path, root) is not None
        role = own if own is not None else (table or {}).get(path.stem) if by_table else None
        shipped = path.stem in playbook_format.WORK_TYPES or path.stem == playbook_format.BASE
        if role is None and table is not None and by_table and shipped:
            problems.append(f"rule 1: {rel}: a shipped playbook has no role (key: role)")
        elif own is not None and own not in playbook_format.ROLES:
            problems.append(f"rule 1: {rel}: the role is refused (key: role)")
        elif role in playbook_format.ROLES:
            out.append((path, role))
    return out, problems


def floor_findings(root: Path, files: list[Path] | None = None) -> tuple[dict[str, int], list[str]]:
    """Amendment 303: the count of each playbook below its floor, and the problems: the roles' and
    the floor lines of each playbook whose count rose above its baseline line (SPEC-0072 rule 7)."""
    root = Path(root)
    files = playbook_format.playbooks(root) if files is None else files
    assigned, problems = _assigned(root, files)
    rows: dict[str, int] = {}
    lines: dict[str, list[str]] = {}
    for path, role in assigned:
        found = floor(path, root, role)
        if found:
            rel = f"{playbook_format.FOLDER}/{path.name}"
            rows[rel], lines[rel] = len(found), found
    held = baseline.read(root, FLOOR)
    if held is None and rows and baseline.adopted(root):
        baseline.write(root, FLOOR, rows)  # answer 5: an adopted project's first run holds them
        held = baseline.read(root, FLOOR)
    held = held or {}
    for rel, found in lines.items():
        problems += found if rows[rel] > held.get(rel, 0) else []
    return rows, list(dict.fromkeys(problems))


def cmd_floor(root: Path) -> int:
    """`--floor`: each playbook below its floor with its count, then the problems or `ok floor`."""
    files = playbook_format.playbooks(root)
    rows, problems = floor_findings(root, files)
    held = baseline.read(root, FLOOR) or {}
    for rel in sorted(rows):
        mark = " (held)" if rows[rel] <= held.get(rel, 0) else ""
        print(f"floor {rel} {rows[rel]}{mark}")
    for line in problems:
        print(f"FAIL {NAME}: {line}")
    if problems:
        return 1
    n = len(_assigned(root, files)[0])
    print(f"ok floor ({n} playbooks, {len(rows)} below the floor, held)")
    return 0


def findings(root: Path, files: list[Path] | None = None, domains: bool | None = None) -> list[str]:
    """The problems of the check: the given playbooks, or all of them, and the declaration; with
    all of them, or `domains`, the domain packs' too (SPEC-0074 rule 2, brief #1935, ADR-0804)."""
    paths = playbook_format.playbooks(root) if files is None else files
    found = [
        line
        for path in paths
        for line in playbook_format.problems(path, root)
        + composed(path, root)[2]
        + standard(path, root)[2]
    ]
    found = list(dict.fromkeys(found))  # a pack's line is the same for every playbook
    found += playbook_format.declaration(root)[1]
    try:
        found += standards_file(root)[1]  # brief #1974 answer 4
    except kit_root.Refused:
        pass  # the declaration above names the setting (`layout`, the plugin root)
    if files is None and domains is None or domains:
        import check_domains  # here: a named playbook alone (a derive, a gate run) reads no pack

        found += check_domains.findings(root)
        import solution  # amendment 304 (brief #2366): the solution record, beside the domain check

        found += solution.findings(root)
        import check_packs  # SPEC-0077 rule 3 (brief #2031, ADR-0838): one more line of the step

        found += check_packs.findings(root)
        found += parts_catalogue(root)
        found += data_patterns(root)
    return found


def data_patterns(root: Path) -> list[str]:
    """SPEC-0075 rules 3 and 10 (brief #2667, ADR-1083): a refused `[data]` table, then the data
    pattern catalogue of every layer, kit first, and the kit's engine profiles and engine table
    (rule 4, brief #2673, ADR-1085). A refused `[packs]` table or plugin root adds nothing, as in
    `parts_catalogue`."""
    import check_data_patterns
    import packs

    import config

    out = []
    try:
        config.data_settings(root)
    except config.DataSettingError as exc:
        out.append(f"rule 10: {exc}")
    try:
        files = packs.files(root, "data-patterns")
        engines = kit_root.kit_file(root, check_data_patterns.ENGINE_FOLDER)
    except (packs.Refused, kit_root.Refused):
        return out
    return out + check_data_patterns.findings(root, files, engines)


def parts_catalogue(root: Path) -> list[str]:
    """SPEC-0076 rules 4 and 5 (brief #2068, ADR-0858): the needs and stack catalogues of every
    layer, kit first, in the step. A refused `[packs]` table or plugin root adds nothing: the
    pack check and the declaration above already name that setting."""
    import check_parts_catalogue
    import packs

    try:
        files = packs.files(root, "parts")
        stacks = playbook_format.stacks(root) or []  # no table: no stack name is known
    except (packs.Refused, kit_root.Refused):
        return []
    return check_parts_catalogue.findings(root, files, stacks)


def cmd_check(root: Path) -> int:
    files = playbook_format.playbooks(root)
    chosen = playbook_format.selected(root)  # brief #1666: a clean project selects the plugin's
    if chosen is not None and chosen not in files:
        files.append(chosen)
    found = findings(root, files, domains=True)
    below, floor_problems = floor_findings(root, files)  # amendment 303 (brief #2365)
    found = list(dict.fromkeys(found + floor_problems))
    for line in found:
        print(f"FAIL {NAME}: {line}")
    if found:
        return 1
    known = playbook_format.stacks(root) or []
    packed = {e.get("stack") for path in files for e in standard(path, root)[1]}
    packed |= {e.get("stack") for e in standards_file(root)[0]}  # brief #1974 answer 3
    missing = [name for name in known if name not in packed]
    if missing:
        print(
            f"warn {NAME}: {len(missing)} stacks have no [[standards]] entry in any playbook: "
            "no pack for them yet (SPEC-0072 rule 2)",
            file=sys.stderr,
        )
    if below:
        print(
            f"warn {NAME}: {len(below)} playbooks below the depth floor, held on "
            f"{baseline.FOLDER}/{FLOOR}.txt (SPEC-0072 rule 2)",
            file=sys.stderr,
        )
    import check_domains

    for line in check_domains.stale(root) + check_domains.warnings(root):
        print(line, file=sys.stderr)
    print(f"ok {NAME} ({len(files)} playbooks)" if files else f"ok {NAME} (none)")
    import run_gates  # here: the runner imports this module

    return run_gates.cmd_check(root, quiet=True)


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = list(sys.argv[1:] if argv is None else argv)
    floor_only = "--floor" in args
    args = [a for a in args if a != "--floor"]
    root = Path(args[1]) if args[:1] == ["--root"] and len(args) == 2 else None
    if root is None and args:
        print("usage: check_playbooks.py [--root DIR] [--floor]", file=sys.stderr)
        return 2
    command = cmd_floor if floor_only else cmd_check
    return run(NAME, lambda: command(root or repo_root()))


if __name__ == "__main__":
    sys.exit(main())
