# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""One GitHub read of a workflow fetch step (brief #2436, ADR-1011).

    python3 gh_get.py ENDPOINT --out FILE [--paginate] [--jq EXPR] [--fallback TEXT] [--fail-unread]

Runs `gh api --method GET ENDPOINT` and writes what it prints to FILE. A rate limit whose reset is
at most MAX_WAIT away is slept to (plus one second) and the read retried, at most RATE_WAITS times,
as `session.py` does (session rule 21); a secondary limit (the core limit not spent, or unread)
waits 60 s doubled per try within the same bound. Past that, or on another failure, FILE holds
`{"unread": "<class>"}`, the class `rate-limited` (with `resets`), `refused` (an HTTP 4xx) or
`failed`, never a partial list, and one line `unread: <class> <endpoint kind>` is printed. It exits
0 so the check that reads FILE decides (1 with `--fail-unread`); `--fallback TEXT` writes TEXT in
place of the record for a step whose empty value is read as unknown by design. A fetch step, never
a check: no check, `make governance` or `prepush.py` calls it (CLAUDE.md item 5).
"""

from __future__ import annotations

import json
import re
import subprocess  # nosec B404 - fixed argument lists only, no shell
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from common import utf8_output

MAX_WAIT = 600.0  # the longest wait for one limit, in seconds (Q-B27-1: 10 minutes)
RATE_WAITS = 5  # limits waited out for one read before it is unread (as session.py)
RESET_SLACK = 1.0  # seconds after the reset time that GitHub reports
SECONDARY_WAIT = 60.0  # a secondary limit: 60 s, doubled per try (as session.py, ADR-0565)
RATE_LIMIT = re.compile(r"rate limit|HTTP 429", re.IGNORECASE)
REFUSED = re.compile(r"HTTP 4\d\d")
USAGE = (
    "usage: gh_get.py ENDPOINT --out FILE [--paginate] [--jq EXPR] [--fallback TEXT]"
    " [--fail-unread]"
)
sleep = time.sleep
clock = time.time


def run_gh(argv: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(  # nosec B603 - fixed argument list, no shell
        argv, capture_output=True, text=True, encoding="utf-8", check=False
    )


def core_limit() -> tuple[float, float] | None:
    """(remaining, reset) of the core limit (`GET rate_limit` is free), or None."""
    try:
        proc = run_gh(["gh", "api", "--method", "GET", "rate_limit"])
        core = json.loads(proc.stdout)["resources"]["core"]
        return float(core["remaining"]), float(core["reset"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def kind(endpoint: str) -> str:
    """The endpoint without its repository, query or numbers: `issues/n`, `pulls/n/reviews`."""
    path = re.sub(r"^/?repos/[^/]+/[^/]+/", "", endpoint.split("?", 1)[0])
    return re.sub(r"(?<=/)\d+|^\d+", "n", path)


def fetch(endpoint: str, extra: list[str]) -> tuple[str | None, dict | None]:
    """(what `gh` printed, None) on a good read, else (None, the `unread` record)."""
    argv = ["gh", "api", "--method", "GET", endpoint, *extra]
    waits = tries = 0
    while True:
        try:
            proc = run_gh(argv)
        except OSError:  # no `gh` on the runner
            return None, {"unread": "failed"}
        if proc.returncode == 0:
            return proc.stdout, None
        if not RATE_LIMIT.search(proc.stderr or ""):
            return None, {"unread": "refused" if REFUSED.search(proc.stderr or "") else "failed"}
        now = clock()
        state = core_limit()
        reset = None
        if state is not None and state[0] <= 0:
            reset = state[1]
            wait = reset + RESET_SLACK - now
        else:
            wait = SECONDARY_WAIT * 2**tries
            tries += 1
        if waits >= RATE_WAITS or wait > MAX_WAIT:
            record = {"unread": "rate-limited"}
            if reset is not None:
                record["resets"] = time.strftime("%H:%M UTC", time.gmtime(reset))
            return None, record
        print(f"gh_get: rate-limited, waiting {max(wait, 0):.0f} s ({kind(endpoint)})")
        sleep(max(wait, 0.0))
        waits += 1


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = list(sys.argv[1:] if argv is None else argv)
    flags = {"--paginate", "--fail-unread"}
    if not args or args[0].startswith("-"):
        print(USAGE)
        return 2
    endpoint, rest, opts, extra = args[0], args[1:], {}, []
    while rest:
        name = rest.pop(0)
        if name in flags:
            opts[name] = ""
            extra += [name] if name == "--paginate" else []
        elif name in {"--out", "--jq", "--fallback"} and rest:
            opts[name] = rest.pop(0)
            extra += [name, opts[name]] if name == "--jq" else []
        else:
            print(USAGE)
            return 2
    if "--out" not in opts:
        print(USAGE)
        return 2
    text, record = fetch(endpoint, extra)
    out = Path(opts["--out"])
    if record is None:
        out.write_text(text or "", encoding="utf-8")
        return 0
    if "--fallback" in opts:
        fallback = opts["--fallback"]
        out.write_text(fallback + "\n" if fallback else "", encoding="utf-8")
    else:
        out.write_text(json.dumps(record) + "\n", encoding="utf-8")
    resets = f" (resets {record['resets']})" if "resets" in record else ""
    print(f"unread: {record['unread']} {kind(endpoint)}{resets}")
    return 1 if "--fail-unread" in opts else 0


if __name__ == "__main__":
    sys.exit(main())
