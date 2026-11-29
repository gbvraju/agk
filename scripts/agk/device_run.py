# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The device level of a mobile project (SPEC-0055 rules 3, 4 and 10; REQ-062; brief #2179,
ADR-0903).

    python3 scripts/agk/device_run.py [--root DIR] [-- FLOW COMMAND...]

The command of `[proof.app.levels.device]`, which the mobile foundation writes (`basics.py write`)
with the flow tool's command after `--`: SPEC-0055 rule 3's level keys are kept as approved, so the
level's own `command` names the flow tool (`Q-2179-4` answered (b)). Without `--` it runs
`DEFAULT_FLOWS` (Maestro, `Q-2179-1`). The flow command must hold `{device}` and `{out}`; any other
form is refused naming the setting `proof.app.levels.device.command`, never the value.
It reads `docs/test/device-matrix.md` (ADR-0902). For each row whose kind (`emulator` for an
Android row, `simulator` for an iOS row, `device` for a real one) the machine names in
`AGK_TEST_ENV` (a comma-separated list; absent means none), it runs the flow command, `{device}`
the row's id and `{out}` a report file in a temporary folder, as an argument list without a
shell, and writes
`docs/test/device-results.md`: the head, the UTC time, the matrix's sha256 and one row per matrix
row, `pass`, `fail` or `not run (env <name>)`. It then prints one count line and
`evidence: docs/test/device-results.md sha256 <digest>`, the line a run's record carries.

It starts no emulator and installs nothing (SPEC-0055 rule 4): the person installs the emulator and
the flow tool, by the setup skill's plan with their yes (`Q-2179-2`, SPEC-0065). With a flow
command that reads `.maestro/` and no file there the level fails `no flows (setting:
[proof.app.levels.device] command)`. A refusal names the setting or the path class, never a
value (principle 8).

Exit 0 with no `fail` and at least one `pass`, 1 on a `fail` or a refusal, 2 usage, and 3
(`NOT_RUN_EXIT`) when no row ran, so a machine without the environment never passes the level.
`gates/device_results.py` reads the file as the `device-matrix-results` evidence. No network.
"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess  # nosec B404 - argument lists only, no shell
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from common import utf8_output
from gates.device_matrix import COLUMNS, KINDS, MATRIX, rows

RESULTS = "docs/test/device-results.md"
DEFAULT_FLOWS: tuple[str, ...] = tuple(
    "maestro test .maestro/ --device {device} --format junit --output {out}".split()
)
SETTING = "proof.app.levels.device.command"
FLOWS_DIR = ".maestro"
TEST_ENV = "AGK_TEST_ENV"
NOT_RUN_EXIT = 3
USAGE = "usage: python3 scripts/agk/device_run.py [--root DIR] [-- FLOW COMMAND...]"
NO_FLOWS = "device run: no flows (setting: [proof.app.levels.device] command)"
BAD_FLOWS = (
    f"refused: device run: the flow command needs {{device}} and {{out}} (setting: {SETTING})"
)
NO_MATRIX = "refused: device run: the device matrix cannot be read (path class: docs/test/)"
HEAD_LINE = re.compile(r"^- (Head|Time|Matrix): (\S+)\s*$")
SAFE = re.compile(r"[^A-Za-z0-9_.-]+")


def matrix_digest(root: Path) -> str:
    """The sha256 of the matrix file's bytes, its line ends normalised."""
    data = (Path(root) / MATRIX).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def read_results(text: str) -> tuple[dict[str, str], dict[str, str]]:
    """(the `Head`, `Time` and `Matrix` lines, the result of each device id) of a results file."""
    head = {m.group(1): m.group(2) for m in map(HEAD_LINE.match, text.splitlines()) if m}
    found: dict[str, str] = {}
    for row in rows(text):
        if len(row) == 2 and row[0]:
            found.setdefault(row[0], row[1])
    return head, found


def head_sha(root: Path) -> str:
    done = subprocess.run(  # nosec B603 B607 - fixed argument list, no shell
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    sha = done.stdout.strip()
    return sha if done.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", sha) else "unknown"


def has_flows(root: Path, flows: list[str]) -> bool:
    """False when the command reads the `.maestro/` folder and it holds no file."""
    if not any(FLOWS_DIR in part for part in flows):
        return True
    folder = Path(root) / FLOWS_DIR
    return folder.is_dir() and any(p.is_file() for p in folder.rglob("*"))


def run_row(root: Path, flows: list[str], device: str, out: Path) -> str:
    """`pass` or `fail` of one device: the flow command's exit, run without a shell."""
    argv = [part.replace("{device}", device).replace("{out}", str(out)) for part in flows]
    try:
        done = subprocess.run(argv, cwd=root, check=False)  # nosec B603 - no shell; the project's own
    except OSError:
        return "fail"
    return "pass" if done.returncode == 0 else "fail"


def results_text(head: str, when: str, digest: str, found: list[tuple[str, str]]) -> str:
    table = "".join(f"| {device} | {result} |\n" for device, result in found)
    return (
        "# Device results\n\n"
        "The results of the device and simulator matrix, one row per row of "
        f"`{MATRIX}` (brief #2179, ADR-0903). Written by `python3 scripts/agk/device_run.py`; "
        "never edited by hand.\n\n"
        f"- Head: {head}\n- Time: {when}\n- Matrix: {digest}\n\n"
        f"| Device | Result |\n|---|---|\n{table}"
    )


def device_run(root: Path, env: str, flows: list[str] | None = None) -> tuple[int, list[str]]:
    """(the exit code, the lines to print) of one run over the matrix of ROOT with the flow
    command FLOWS (`DEFAULT_FLOWS` when None)."""
    root = Path(root)
    flows = list(DEFAULT_FLOWS) if flows is None else flows
    joined = " ".join(flows)
    if not all(hole in joined for hole in ("{device}", "{out}")):
        return 1, [BAD_FLOWS]
    try:
        text = (root / MATRIX).read_text(encoding="utf-8")
        digest = matrix_digest(root)
    except (OSError, UnicodeDecodeError):
        return 1, [NO_MATRIX]
    have = {name.strip() for name in env.split(",") if name.strip()}
    matrix = [r for r in rows(text) if len(r) == COLUMNS and r[1].lower() in KINDS and r[0]]
    runs = [r for r in matrix if r[4].lower() in have]
    if runs and not has_flows(root, flows):
        return 1, [NO_FLOWS]
    found: list[tuple[str, str]] = []
    with tempfile.TemporaryDirectory(prefix="agk-device-") as folder:
        for row in matrix:
            device, kind = row[0], row[4].lower()
            if kind not in have:
                found.append((device, f"not run (env {kind})"))
                continue
            out = Path(folder) / f"{SAFE.sub('-', device)}.xml"
            found.append((device, run_row(root, flows, device, out)))
    when = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    body = results_text(head_sha(root), when, digest, found)
    path = root / RESULTS
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body.encode("utf-8"))
    passed = sum(1 for _, r in found if r == "pass")
    failed = sum(1 for _, r in found if r == "fail")
    lines = [
        f"device run: {passed} pass, {failed} fail, {len(found) - passed - failed} not run",
        f"evidence: {RESULTS} sha256 {hashlib.sha256(body.encode('utf-8')).hexdigest()}",
    ]
    if failed:
        return 1, lines
    if not passed:
        return NOT_RUN_EXIT, [*lines, f"device run: not run (setting: {TEST_ENV})"]
    return 0, lines


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = list(sys.argv[1:] if argv is None else argv)
    flows = args[args.index("--") + 1 :] if "--" in args else None
    args = args[: args.index("--")] if "--" in args else args
    if args and (len(args) != 2 or args[0] != "--root"):
        print(USAGE, file=sys.stderr)
        return 2
    root = Path(args[1]) if args else Path.cwd()
    code, lines = device_run(root, os.environ.get(TEST_ENV, ""), flows)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
