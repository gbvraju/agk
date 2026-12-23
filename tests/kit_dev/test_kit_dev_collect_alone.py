"""Each kit-only test file collects on its own (brief #2623, the red default branch of 454374a2).

A `kit-suite` shard runs one pytest call per folder (`AGK_SHARD`, ADR-1015), so a shard's
`tests/kit_dev` call may load no `tests/kit` file and none of its conftest. A file of this folder
that imports a module of `scripts/agk` at its top then failed at collection; the folder's own
conftest must put `scripts/agk` on the import path. Each file is collected in a pytest process of
its own, so no other file's import path can hide the failure. No network, no model.
"""

from __future__ import annotations

import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from conftest import KIT_ROOT

HERE = Path(__file__).resolve().parent
INI = KIT_ROOT / "tests" / "kit" / "pytest.ini"


def collect_alone(path: Path) -> tuple[str, int, str]:
    env = {**os.environ, "AGK_KIT_TESTS": "1"}
    env.pop("PYTEST_XDIST_WORKER", None)
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-c", str(INI), "-q", "-p", "no:cacheprovider",
         "--co", str(path)],
        cwd=KIT_ROOT,
        capture_output=True,
        text=True,
        env=env,
    )
    return path.name, proc.returncode, proc.stdout[-2000:] + proc.stderr[-1000:]


def test_every_kit_dev_test_file_collects_alone():
    """REQ-051 (ADR-1062), brief #2623: a lone collection of any `tests/kit_dev` test file
    finds every module it imports, as a `kit-suite` shard that collects no `tests/kit` file
    needs."""
    files = sorted(HERE.glob("test_*.py"))
    assert files
    with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 1)) as pool:
        results = list(pool.map(collect_alone, files))
    failed = {name: out for name, code, out in results if code != 0}
    assert not failed, "\n\n".join(f"{name}:\n{out}" for name, out in failed.items())
