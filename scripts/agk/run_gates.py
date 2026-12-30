# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The gate runner (SPEC-0072 rule 3; REQ-079 AC2; brief #1586, ADR-0666). Installed: a verbatim
entry of `kit/manifest.json`, with its step registry `scripts/agk/gates/`; `check_playbooks.py`
runs it once the playbooks pass, so it runs in the `governance` job and `make governance` with no
workflow change (Q-1586-3).

    python3 scripts/agk/run_gates.py [--baseline] [--root DIR]

Composes the playbook of `[delivery] work_type` (or `default.toml` alone when none is declared)
with `check_playbooks.composed` and runs the `step` of each `kind = "check"` gate from its module
under `scripts/agk/gates/`, the step's name with `-` as `_`. Prints one `ok <gate id>` line per
gate that passes and one `FAIL gates: <gate id>: <rule> (path class: <class>)` line per failure,
never a value; a step with no module is one such line naming the gate id. Ends with
`ok gates (<n> check gates)`, or `ok gates (no check gate)`, or exits 1. The steps of the composed
`[architecture]` (`ARCHITECTURE_STEPS`: `layers`; `architecture-record`, brief #1595) run after the
gates under their own name where they apply (two or more layers; the record exists), so the kit's
own output is unchanged. A step module may hold
`skipped(root)`: a reason it prints as `not run <gate id>: <reason>`, never `ok`, and names in the
last line (`; not run: <ids>`; brief #1588, ADR-0668), and `BY_GATE = True`: its `check` and
`counts` then take the gate id as `gate=` (one step serving several gates; brief #2363). Files
only: no network, no hosted scanner, nothing written. From `check_playbooks.py` it prints
nothing when no gate is a check, so that check's output is unchanged there (the kit's own
repository's case).
`required_checks` is unchanged: it runs inside `governance`.

The product steps (`PRODUCT_STEPS`): `pins` (SPEC-0072 rule 4; brief #1776, ADR-0742) where a
work type is declared, not run without a chosen stack, then `parts` (SPEC-0076 rule 8; brief
#2071, ADR-0867) where a parts record is read, then `bom` and `licences` where a lock is read. A
step module may hold `notes(root, playbook)`: each line prints `warn <id>: <line>`, and with notes
and no failure the step prints `<id>: <n> warnings (<its NOTED>)`, never `ok <id>`; notes never
change the exit code.

The mobile check gates (brief #2178, ADR-0902) run as every gate's step: `device-matrix` reads
`docs/test/device-matrix.md`, and `offline-states` runs `design`, the inventory's offline reader;
both count per file, so an adopted project's first run holds them on its baseline. Since brief
#2179 (ADR-0903) `device-matrix-results` runs `device-results`, which reads
`docs/test/device-results.md` (written by `device_run.py`) and notes each matrix row not run.

The `architecture-quality` step (SPEC-0073 rule 8, amendment 236; brief #1952, ADR-0808) follows
`architecture-record`: a record with none of its quality sections prints `not run`, never `ok`.
The `data-model` step (SPEC-0075 rule 7; brief #2681, ADR-1088) runs last of them where a work type
is declared: `docs/data-model.md` against its form, `docs/domain/` and the person's yes.

The quality step (`QUALITY_STEPS`: `glossary`; SPEC-0073 rule 8, brief #1951, ADR-0812) runs after
them only where `docs/glossary.md` exists: one table, one row per term, no term twice, at most
`[quality] glossary_terms` rows. The `designs` step (brief #2399, ADR-0990) follows where a work
type is declared or a stack record exists: a chosen and a rejected design per layer under the
newest stack record's `## Designs compared`; `not run designs: no stack options yet` without one.

The standards packs (SPEC-0072 rule 6; brief #1589, ADR-0669): after the gates, each composed
`[[standards]]` entry whose stack a pack module of `PACKS` serves is run once per module, only when
that module is `on` (its stack chosen in the Accepted stack record). Its steps print `ok standards
<stack>` or `FAIL gates: standards <stack> <step>: <rule> (path class or setting)`; a `lint`,
`format` or `type` step name the module does not hold is refused naming the stack. A chosen runtime
that no pack module serves prints `not run standards: no pack for <stack>` (the stack class of
`config/stack-signals.toml`, `unknown` outside it, never a version) and names `standards` in the
last line; the exit code is unchanged (brief #1685, ADR-0702).
A pack module that is on while no composed entry is a stack it serves prints `not run standards
<stack>: no standards entry composed (path class: config/standards.toml)`, the exit code again
unchanged (brief #1974, ADR-0817): the entries of that file compose for every work type.

The baseline (SPEC-0072 rule 7; brief #1600, ADR-0680): a step that reports per-file counts (a
module's `counts(root, playbook)`, or a pack's tally) is held to `config/agk-baseline/<gate id>.txt`
when that file exists: it passes while no file's count exceeds its line (`ok <id> (baseline)`),
prints `baseline <id>: a count fell in <n> file(s)` when one falls, and otherwise adds one
`SPEC-0072 rule 7` line to its own. In `mode = "adopt"` a missing file is written from today's
tree and the step passes; in `mode = "init"` nothing is written. A step module with `HELD = True`
(`secrets` and `licences`, brief #1777, ADR-0743) whose baseline holds findings prints
`<id> (baseline): <n> held (path class: <class>)`, the count of today's findings, never `ok <id>`.
`--baseline` writes the missing files and lowers lines, never raising one (the owner's yes on an
upgrade, `Q-S0072-5`, and the next build's lowering commit). Output names counts and path
classes, never a file.

The floors (SPEC-0072 rule 8; brief #1837, ADR-0766): a pack's `floor` and `type-floor` are
tallied too, so an adopted first run holds the project's own configuration and prints
`standards <stack> floor (baseline): <n> held (setting: standards.config)`, never `ok`. A failure
that counts no file (`the <step> tool did not run`) is never held and writes no baseline. A pack
step of `NEEDS_CONFIG` is `not run` while that floor holds an unreadable configuration, and a pack
with no product file in scope is `not run standards <stack>: no product file in scope`; a pack
with a held or not-run step prints no `ok standards <stack>`.

Touched files (brief #1844, ADR-0773, proposed amendment 221): with `touched_files = "meet"` the
pack's `lint`, `format` and `type` read a baseline line of a file the change touches (from the merge
base of `common.resolve_base` to the working tree, less deletions) as 0, so a finding left in it
fails `standards <stack> <step>: SPEC-0072 rule 7: a file this change touches must meet the pack
(setting: touched_files)`. With no base, or no `.git`, `not run standards touched: no base
(setting: touched_files)` and no-rise holds. `hold`, the default, is rule 7 as before.
"""

from __future__ import annotations

import importlib
import re
import sys
from pathlib import Path
from types import ModuleType

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import check_playbooks
import playbook_format
from common import CheckError, changed_files, merge_base, repo_root, resolve_base, run, utf8_output
from gates import baseline, pins, python_pack

from config import PROJECT_LINT, TOUCHED_SETTING, project_lint_paths, touched_files

NAME = "gates"
REGISTRY = Path(__file__).resolve().parent / "gates"
STEP = re.compile(r"^[a-z][a-z0-9-]*$")
# SPEC-0072 rule 5 (brief #1588, ADR-0668): steps of the composed `[architecture]`, not of a gate;
# each runs, under its own name, only where its `applies(root)` is true.
ARCHITECTURE_STEPS = (
    "layers",
    "architecture-record",
    "architecture-quality",
    "domain-scenarios",  # brief #1955 (ADR-0811): SPEC-0074 rule 8
    "domain-threats",
    "data-model",  # brief #2681 (ADR-1088): SPEC-0075 rule 7
)  # ADR-0675, ADR-0808
# brief #1596 (ADR-0676, amendment 206): the product's bill and licence steps, run the same way
# only where a stack is chosen and its lock is read; a project without one (the kit's) is unchanged.
# brief #1776 (ADR-0742): `pins` first, where a work type is declared; no stack chosen is not run.
# brief #2071 (ADR-0867): `parts` after `pins`, SPEC-0076 rule 8, only where a parts record is read.
PRODUCT_STEPS = ("pins", "parts", "bom", "licences")
# brief #1951 (ADR-0812): SPEC-0073 rule 8 glossary form check, only where docs/glossary.md exists;
# brief #2399 (ADR-0990): `designs`, a design compared per layer in the stack record
QUALITY_STEPS = ("glossary", "designs")
PACKS = ("python_pack", "node_pack")  # pack modules of the registry, imported by name
STEP_KEYS = ("lint", "format", "type")
NO_PACK_STEP = "SPEC-0072 rule 6: a pack step has no implementation (key: standards)"
# brief #1908 (ADR-0790): a declared playbook that fails its check runs no gate (Q-DP-4)
DECLARED_FAILS = (
    "SPEC-0038 rule 5: the declared playbook fails check_playbooks.py (setting: work_type)"
)
UNFOUND = "REQ-078: no playbook is found in the project or the plugin"  # brief #1666
MISSING = "SPEC-0072 rule 3: the step has no implementation (path class: scripts/agk/gates/)"
UNCOUNTED = "tool did not run"  # brief #1837: a failure that counts no file is never held
FLOORS = {"floor": "setting: standards.config", "type-floor": "path class: tsconfig.json"}
NO_FILE = "no product file in scope"
# brief #1974 (ADR-0817): a pack that is on while no composed entry is a stack it serves
NONE_COMPOSED = f"no standards entry composed (path class: {check_playbooks.STANDARDS})"
TOUCHED = (
    f"SPEC-0072 rule 7: a file this change touches must meet the pack (setting: {TOUCHED_SETTING})"
)
NO_BASE = f"no base (setting: {TOUCHED_SETTING})"


def step_module(step: object) -> ModuleType | None:
    """The registry module of a step name, or None when the registry holds none."""
    if not isinstance(step, str) or not STEP.match(step):
        return None
    name = step.replace("-", "_")
    if not (REGISTRY / f"{name}.py").is_file():
        return None
    return importlib.import_module(f"gates.{name}")


def playbook(root: Path) -> Path | None:
    """The declared playbook, or `default.toml` when none is declared (the kit's own case), each
    by the resolver (brief #1666); None when it is found in neither the project nor the plugin."""
    work_type, found = playbook_format.declaration(root)
    if work_type is not None or found:
        return playbook_format.selected(root)
    return playbook_format.default_playbook(root)


def missing(root: Path) -> str | None:
    """Brief #1666 (ADR-0697): why no playbook is found, naming `layout`, `work_type` or the path
    class; None when one is found, or for an installed project that declares nothing and carries
    no playbook (unchanged)."""
    try:
        found = playbook(root)
    except playbook_format.Refused:
        found = None
    if found is not None and found.is_file():
        return None
    declared = bool(playbook_format.declaration(root)[1])
    if not declared and not playbook_format.clean(root):
        return None
    if playbook_format.layout_problem(root):
        where = "setting: layout"
    elif declared:
        where = f"setting: {playbook_format.WORK_TYPE}"
    else:
        where = "path class: config/playbooks/"
    return f"{UNFOUND} ({where})"


def unfound(root: Path) -> list[Row]:
    """No playbook to run is one failure naming the setting, never a silent pass."""
    why = missing(root)
    return [(False, f"playbook: {why}")] if why else []


Row = tuple[bool | None | str, str]  # passed (True, False, None: not run) or NOTE, and the line
NOTE = "note"
HELD = "held"  # brief #1777: a step passing on its baseline that holds findings; never `ok`


def ratchet(
    root: Path,
    gate_id: str,
    found: dict[str, int],
    failed: list,
    write: bool,
    held: str = "",
    touched: frozenset[str] = frozenset(),
) -> list:
    """The rows of a step with per-file counts against its baseline (rule 7); with no baseline
    file, and none written, its own FAILED rows. HELD, where FAILED points (`path class: ...` or
    `setting: ...`), makes a pass on findings one `held` row with today's count (brief #1777). A
    FAILED line that counts no file fails as it is and writes nothing (brief #1837)."""
    if any(UNCOUNTED in str(line) for _, line in failed):
        return failed
    where = f"(path class: {baseline.CLASS})"
    notes: list[Row] = []
    had = baseline.read(root, gate_id)
    if (had is None and baseline.adopted(root)) or write:
        if baseline.write(root, gate_id, found):
            done = "written" if had is None else "lowered"
            notes.append((NOTE, f"baseline {gate_id}: {done} {where}"))
    base = baseline.read(root, gate_id)
    if base is None:
        return failed
    over, under = baseline.compare(base, found)
    if over:
        return [*failed, (False, f"{gate_id}: {baseline.RULE} {where}"), *notes]
    kept = {p: n for p, n in base.items() if p not in touched}
    if had is not None and touched and baseline.compare(kept, found)[0]:  # brief #1844
        return [*failed, (False, f"{gate_id}: {TOUCHED}"), *notes]
    if under:
        files = "file" if under == 1 else "files"
        notes.append((NOTE, f"baseline {gate_id}: a count fell in {under} {files} {where}"))
    if failed and held:
        n = sum(found.values())
        return [(HELD, f"{gate_id} (baseline): {n} held ({held})"), *notes]
    return [(True, f"{gate_id} (baseline)" if failed else gate_id), *notes]


def where(cls: str) -> str:
    """A failure's class: a path class, or a playbook key (`key: ...`, brief #1842)."""
    return f"({cls})" if cls.startswith(("key: ", "setting: ")) else f"(path class: {cls})"


def results(root: Path, write: bool = False) -> list[Row]:
    """(passed, line) for each check gate of the composed playbook, in the composed order; passed
    is None for a step that is not run (`skipped`), and the line gives its reason."""
    try:
        path = playbook(root)
    except playbook_format.Refused:
        path = None
    if path is None or not path.is_file():
        return unfound(root)
    if playbook_format.declaration(root)[0] and check_playbooks.findings(root, [path]):
        return [(False, f"playbook: {DECLARED_FAILS}")]
    gates, _, _ = check_playbooks.composed(path, root)
    data = playbook_format.load(path)
    out: list[Row] = []
    checks = [g for g in gates if g.get("kind") == check_playbooks.CHECK]
    for step in ARCHITECTURE_STEPS + PRODUCT_STEPS + QUALITY_STEPS:
        module = step_module(step)
        if module is not None and module.applies(root):
            checks.append({"id": step, "step": step})
    for gate in checks:
        module = step_module(gate.get("step"))
        if module is None:
            out.append((False, f"{gate['id']}: {MISSING}"))
            continue
        why = module.skipped(root) if hasattr(module, "skipped") else None
        if why:  # brief #1588 (ADR-0668): a step that cannot read the project is never `ok`
            out.append((None, f"{gate['id']}: {why}"))
            continue
        by = {"gate": gate["id"]} if getattr(module, "BY_GATE", False) else {}  # brief #2363
        failed = [
            x if isinstance(x, tuple) else (module.RULE, x) for x in module.check(root, data, **by)
        ]
        rows: list[Row] = [(False, f"{gate['id']}: {r} {where(c)}") for r, c in failed]
        if getattr(module, "unheld", None) and module.unheld(root):
            out += rows  # brief #1842: a failure that counts no file; no baseline holds it
            continue
        if hasattr(module, "counts"):
            classes = ", ".join(dict.fromkeys(c for _, c in failed))
            held = f"path class: {classes}" if getattr(module, "HELD", 0) else ""
            rows = ratchet(root, gate["id"], module.counts(root, data, **by), rows, write, held)
        noted = module.notes(root, data) if hasattr(module, "notes") else []
        kept = [r for r in rows if r[0] is not True]  # brief #2074: a baseline's pass keeps them
        if noted and all(r[0] == NOTE for r in kept):  # brief #2071 (ADR-0867): never `ok`
            words = "warning" if len(noted) == 1 else "warnings"
            rows = [(HELD, f"{gate['id']}: {len(noted)} {words} ({module.NOTED})"), *kept]
        out += [(NOTE, f"warn {gate['id']}: {n}") for n in noted] + (rows or [(True, gate["id"])])
    return out + pack_results(path, root, write) + no_pack_rows(root, path)


def no_pack(root: Path) -> str | None:
    """Brief #1685: the stack class of a chosen runtime that no module of `PACKS` serves, else
    None (no stack chosen, or a pack is on)."""
    picked = pins.chosen(Path(root))
    if picked is None:
        return None
    if any(importlib.import_module(f"gates.{name}").on(root) for name in PACKS):
        return None
    known = playbook_format.stacks(Path(__file__).resolve().parents[2]) or []
    return picked[0][0] if picked[0][0] in known else "unknown"


def no_pack_rows(root: Path, path: Path | None = None) -> list[Row]:
    """Brief #1685's no-pack line; else, with the playbook at `path`, brief #1974's line for a pack
    module that is on while no composed entry is a stack it serves (ADR-0817)."""
    stack = no_pack(root)
    if stack:
        return [(None, f"standards: no pack for {stack}")]
    picked = pins.chosen(Path(root)) if path is not None else None
    if picked is None or path is None:
        return []
    composed = {e.get("stack") for e in check_playbooks.standard(path, root)[1]}
    for name in PACKS:
        module = importlib.import_module(f"gates.{name}")
        if module.on(root) and not composed & set(module.STACKS):
            return [(None, f"standards {picked[0][0]}: {NONE_COMPOSED}")]
    return []


def touched(root: Path) -> frozenset[str] | None:
    """Brief #1844: the paths the change touches, less deletions; None with no `.git` or no base
    (the personal floor's tree is a repository of one commit whose only branch is no default
    branch; ADR-1092). In CI with no base, `resolve_base` raises its own line."""
    if not (Path(root) / ".git").exists():
        return None
    base = resolve_base(root)
    if base is None:
        return None
    paths = changed_files(root, merge_base(root, base))
    return frozenset(p.replace("\\", "/") for p, s in paths.items() if s != "D")


def pack_results(path: Path, root: Path, write: bool = False) -> list[Row]:
    """(passed, line) for each standards pack that is on, once per pack module (rule 6)."""
    out: list[Row] = []  # main's row type; a pack row is never None
    done: set[str] = set()
    meet = touched_files(root) == "meet"
    changed: frozenset[str] = frozenset()
    for entry in check_playbooks.standard(path, root)[1]:
        stack = entry.get("stack")
        modules = [importlib.import_module(f"gates.{name}") for name in PACKS]
        module = next((m for m in modules if stack in m.STACKS), None)
        if module is None or module.__name__ in done or not module.on(root):
            continue
        if meet and not done:  # brief #1844: read once, for the first pack that is on
            row: Row | None = None
            try:
                found = touched(root)
            except CheckError as exc:
                found, row = frozenset(), (False, f"standards touched: {exc}")
            if found is None:
                row = (None, f"standards touched: {NO_BASE}")
            changed = found or frozenset()
            out += [row] if row else []
        done.add(module.__name__)
        if tuple(entry.get(k) for k in STEP_KEYS) != module.STEP_NAMES:
            out.append((False, f"standards {stack}: {NO_PACK_STEP}"))
            continue
        tally: dict[str, dict[str, int]] = {}
        rows: list[Row] = []
        unread = False  # brief #1837: the floor holds an unreadable configuration
        for step, lines in module.run(root, entry, tally):
            if step == "note":  # brief #1766: information from the pack, never a failure
                rows += [(NOTE, f"standards {stack}: {ln}") for ln in lines]
                continue
            if step == python_pack.NO_FILE:
                rows.append((None, f"standards {stack}: {NO_FILE} ({scope(root)})"))
                continue
            gid = f"standards {stack} {step}"
            if unread and step in getattr(module, "NEEDS_CONFIG", ()):
                rows.append((None, f"{gid}: {module.CONFIG_HELD}"))
                continue
            failed: list[Row] = [(False, f"{gid}: {ln}") for ln in lines]
            held = FLOORS.get(step, "")
            mine = changed if step in STEP_KEYS else frozenset()
            got = (
                ratchet(root, gid, tally[step], failed, write, held, mine)
                if step in tally
                else failed
            )
            mark = getattr(module, "UNREADABLE", None)
            if step == "floor" and mark and got[:1] and got[0][0] == HELD:
                unread = any(mark in ln for ln in lines)
            rows += got
        out += [r for r in rows if r[0] is not True]
        if all(r[0] in (True, NOTE) for r in rows):
            out.append((True, f"standards {stack}"))
    return out


def scope(root: Path) -> str:
    """Where a pack's product files come from: `project_lint_paths`, else the layers' paths."""
    own = project_lint_paths(root) is not None
    return f"setting: {PROJECT_LINT}" if own else "key: architecture.layers"


def idle_packs(root: Path) -> list[str]:
    """Brief #1837: the stack of each pack that is on and reads no product file, for `doctor.py`;
    no tool runs."""
    try:
        path = playbook(root)
    except playbook_format.Refused:
        return []
    if path is None or not path.is_file():
        return []
    out: list[str] = []
    for entry in check_playbooks.standard(path, root)[1]:
        modules = [importlib.import_module(f"gates.{name}") for name in PACKS]
        module = next((m for m in modules if entry.get("stack") in m.STACKS), None)
        if module is None or not module.on(root) or any(s in out for s in module.STACKS):
            continue
        try:
            found = module.files(root, python_pack.patterns(root))
        except CheckError:
            continue
        if not found:
            out.append(str(entry.get("stack")))
    return out


def cmd_check(root: Path, quiet: bool = False, write: bool = False) -> int:
    """Print the lines and give the exit code; `quiet` prints nothing when no gate is a check."""
    found = results(root, write)
    if quiet and not found:
        return 0
    words: dict[bool | None | str, str] = {True: "ok ", None: "not run ", NOTE: "", HELD: ""}
    for passed, line in found:
        print(f"{words.get(passed, f'FAIL {NAME}: ')}{line}")
    found = [row for row in found if row[0] != NOTE]
    if any(passed is False for passed, _ in found):
        return 1
    count = len(found)
    idle = [line.split(":", 1)[0] for passed, line in found if passed is None]
    tail = f"; not run: {', '.join(idle)}" if idle else ""
    print(f"ok {NAME} ({count} check gates{tail})" if count else f"ok {NAME} (no check gate)")
    return 0


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = list(sys.argv[1:] if argv is None else argv)
    write = "--baseline" in args
    args = [a for a in args if a != "--baseline"]
    root = Path(args[1]) if args[:1] == ["--root"] and len(args) == 2 else None
    if root is None and args:
        print("usage: run_gates.py [--baseline] [--root DIR]", file=sys.stderr)
        return 2
    return run(NAME, lambda: cmd_check(root or repo_root(), write=write))


if __name__ == "__main__":
    sys.exit(main())
