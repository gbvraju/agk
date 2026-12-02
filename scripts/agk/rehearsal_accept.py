# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The maintainers' acceptance of the rehearsal record of SPEC-0071 rule 11 (brief #2268 answer 2,
ADR-0936). Kit-only in use; run from the plugin.

    python3 rehearsal_accept.py <YYYY-MM-DD> --said FILE --at <UTC time> [--by LOGIN]
                                [--root KIT_ROOT]

Writes `Accepted: <date> by the maintainers` under the record only when `rehearsal.py check` fails
on nothing but the missing acceptance and the person's words (FILE) are a plain yes, read as
`eval_record.py accept` reads them (`steward_owner.yes_of`, `steward_voice.is_yes`; in team mode
only a `spec_approvers` login as `--by`), and records one `Setup` entry of the steward's memory. Any
other reply writes nothing. Kept apart from `rehearsal.py`, which `init.py` imports, so that file
stays on the standard library. Exit 0 accepted, 1 not accepted or refused, 2 a bad call.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

import rehearsal  # noqa: E402
import steward  # noqa: E402
import steward_owner  # noqa: E402
import steward_voice  # noqa: E402

USAGE = (
    "usage: rehearsal_accept.py <YYYY-MM-DD> --said FILE --at <UTC time> [--by LOGIN]"
    " [--root KIT_ROOT]"
)
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
AT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?Z")


def remember(root: Path, text: str) -> tuple[int, list[str]]:
    """One `Setup` entry of the steward's memory (SPEC-0062 rule 9)."""
    return steward.record(root, "Setup", text, steward.gh_api)


def accept(root: Path, day: str, said: Path, at: str, by: str | None) -> tuple[int, list[str]]:
    """Answer 2: `Accepted: DAY by the maintainers` only on a plain yes to a passing record."""
    path = Path(root) / rehearsal.SPEC
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return 1, [f"refused: {rehearsal.NO_RECORD}"]
    problems, accepted = rehearsal.read(text)
    if accepted:
        return 1, [rehearsal.ALREADY]
    if problems:
        return 1, [f"refused: {p}" for p in problems]
    code, refusal, words = steward_owner.yes_of(Path(root), Path(said), by)
    if refusal:
        return code, [refusal]
    if not words or not steward_voice.is_yes(words):
        return 1, ["clean-rehearsal: not accepted"]
    who = f" (by {by})" if by else ""
    code, out = remember(
        root,
        f'clean-rehearsal: accepted because the person said "{" ".join(words.split())}"'
        f" at {at}{who}",
    )
    if code:
        return code, out
    before, after = text.split(rehearsal.HEADING, 1)
    rest = re.search(r"^#", after, re.M)
    end = rest.start() if rest else len(after)
    line = f"Accepted: {day} by the maintainers\n"
    path.write_text(
        f"{before}{rehearsal.HEADING}{after[:end].rstrip()}\n\n{line}\n{after[end:]}", "utf-8"
    )
    return 0, [*out, f"accepted: {rehearsal.SPEC} rehearsal record"]


def main(argv: list[str]) -> int:
    root = Path(__file__).resolve().parents[2]
    opts = rehearsal.options(argv[1:], ("--said", "--at", "--by", "--root")) if argv else None
    if (
        opts is None
        or not DAY.fullmatch(argv[0])
        or not AT.fullmatch(opts.get("--at", ""))
        or not Path(opts.get("--said", "")).is_file()
    ):
        print(f"{USAGE} (option: the date, --said or --at)", file=sys.stderr)
        return 2
    code, lines = accept(
        Path(opts.get("--root", root)),
        argv[0],
        Path(opts["--said"]),
        opts["--at"],
        opts.get("--by"),
    )
    print("\n".join(lines), file=sys.stderr if code else sys.stdout)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
