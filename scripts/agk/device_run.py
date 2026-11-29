# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The device level of a mobile project (SPEC-0055 rules 3, 4 and 10; REQ-062; brief #2179,
ADR-0903).

    python3 scripts/agk/device_run.py [--root DIR]

The command of `[proof.app.levels.device]`, which the mobile foundation writes (`basics.py write`).
It reads `docs/test/device-matrix.md` (ADR-0902). For each row whose kind (`emulator` for an
Android row, `simulator` for an iOS row, `device` for a real one) the machine names in
`AGK_TEST_ENV` (a comma-separated list; absent means none), it runs the flow tool's command of the
level's `flows` (default `DEFAULT_FLOWS`, Maestro, `Q-2179-1`), `{device}` the row's id and `{out}`
a report file in a temporary folder, as an argument list without a shell, and writes
`docs/test/device-results.md`: the head, the UTC time, the matrix's sha256 and one row per matrix
row, `pass`, `fail` or `not run (env <name>)`. It then prints one count line and
`evidence: docs/test/device-results.md sha256 <digest>`, the line a run's record carries.

It starts no emulator and installs nothing (SPEC-0055 rule 4): the person installs the emulator and
the flow tool, by the setup skill's plan with their yes (`Q-2179-2`, SPEC-0065). With the default
`flows` and no file under `.maestro/` the level fails `no flows (setting: [proof.app.levels.device]
flows)`. A refusal names the setting or the path class, never a value (principle 8).

Exit 0 with no `fail` and at least one `pass`, 1 on a `fail` or a refusal, 2 usage, and 3
(`NOT_RUN_EXIT`) when no row ran, so a machine without the environment never passes the level.
`gates/device_results.py` reads the file as the `device-matrix-results` evidence. No network.
"""

from __future__ import annotations

import hashlib
import os
import re
import shlex
import subprocess  # nosec B404 - argument lists only, no shell
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from common import CheckError, area_levels, proof_areas, utf8_output
from gates.device_matrix import COLUMNS, KINDS, MATRIX, rows

RESULTS = "docs/test/device-results.md"
AREA, LEVEL = "app", "device"
DEFAULT_FLOWS = "maestro test .maestro/ --device {device} --format junit --output {out}"
FLOWS_DIR = ".maestro"
TEST_ENV = "AGK_TEST_ENV"
NOT_RUN_EXIT = 3
USAGE = "usage: python3 scripts/agk/device_run.py [--root DIR]"
NO_FLOWS = "device run: no flows (setting: [proof.app.levels.device] flows)"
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


def flows_command(root: Path) -> str:
    """The `flows` of the device level, its default when absent; a bad one is refused by
    `common.proof_areas` naming the setting."""
    for area in proof_areas(root) or []:
        if area["name"] != AREA:
            continue
        for level in area_levels(area):
            if level["name"] == LEVEL:
                return level.get("flows") or DEFAULT_FLOWS
    return DEFAULT_FLOWS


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


def has_flows(root: Path, flows: str) -> bool:
    """False when the command reads the `.maestro/` folder and it holds no file."""
    if FLOWS_DIR not in flows:
        return True
    folder = Path(root) / FLOWS_DIR
    return folder.is_dir() and any(p.is_file() for p in folder.rglob("*"))


def run_row(root: Path, flows: str, device: str, out: Path) -> str:
    """`pass` or `fail` of one device: the flow command's exit, run without a shell."""
    argv = [
        part.replace("{device}", device).replace("{out}", str(out)) for part in shlex.split(flows)
    ]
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


def device_run(root: Path, env: str) -> tuple[int, list[str]]:
    """(the exit code, the lines to print) of one run over the matrix of ROOT."""
    root = Path(root)
    try:
        flows = flows_command(root)
    except CheckError as exc:
        return 1, [f"refused: {exc}"]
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
    if args not in ([],) and (len(args) != 2 or args[0] != "--root"):
        print(USAGE, file=sys.stderr)
        return 2
    root = Path(args[1]) if args else Path.cwd()
    code, lines = device_run(root, os.environ.get(TEST_ENV, ""))
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
