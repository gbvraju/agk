# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""ADR format; Accepted ADRs change only their Status line relative to the base. The one
exception (brief #2692, ADR-1094): a line of an Accepted stack record
(`docs/adr/<n>-stack-options.md`) may lose a `(verify)` mark, and nothing else of it may change.

An ADR that a squash message line `ADR-nnnn Accepted (Final <comment id>)` in the base's history
records is Accepted too (SPEC-0021 rule 3a, brief 557), whatever its file says until the release
pull request flips it. `check_adrs.py --pending --comments FILE` prints, one path a line, each such
ADR, recorded in HEAD's history or in that of the merge base with the base (brief #1370), whose
file still says `Proposed` and whose record its Final comment in FILE verifies (the comments as
`gh api repos/{repo}/issues/comments/<id>` answers): the flips the release pull request makes.
A record that FILE does not verify is not counted; without FILE, while a record exists, it fails
closed. `check_adrs.py --record-ids` prints the Final comment id of each record read in
HEAD's history, one a line, so that the governance workflow can fetch those comments; with
`--body FILE` only those a check will read: all for a release pull request, those of the ADRs a
`Covered-by:` line names, else none (brief #1181, ADR-0501).

A pull request merged by hand (brief #1738, ADR-0724) carries no record: `hand_merges` lists each
first-parent squash commit `(#n)` with one parent and no `MERGED_BY` line that adds or changes an
ADR the ref reads `Proposed`, and `lost_final` reads, from that pull request's comments, the Final
of its latest verdict by a record author that no record accepts (doctor's `lost-record` line).
`--pending --pulls FILE` (FILE holds the merged pull requests as `GET pulls/<n>` returns them) also
lists such an ADR, only when its Final comment in `--comments FILE` verifies, is the latest verdict
there, and the payload says `merged: true`, names that squash commit as `merge_commit_sha` and the
verdict's head as `head.sha`. Without `--pulls` nothing changes; a FILE that is not such a list is
refused naming the option. The release body names each hand merge it accepts in one line
`Hand-merged: #<n> Final <id>` (Q-1738-2): `--record-ids --body FILE` also prints those ids, and
`--hand-merged --body FILE` prints each `<n>`, offline, for the workflow's `GET pulls/<n>`.

In a sidecar only (SPEC-0041 rule 8, brief #1502), `check_adrs.py --comments FILE` also fails an ADR
whose status line moves to `Accepted` without the `Accept: <C> ADR-nnnn` line of the person's
terminal confirmation at a `<C>` where the ADR equals its text apart from its status line; without
`--comments`, or without a base, such a move fails rather than being skipped (Q-1502-1 answer (a)).

Brief #2096 (ADR-0871): an ADR that replaces another names it in `- Supersedes:` (or `- Withdraws:`)
and that one says `- Status: Superseded by ADR-<new>` in the same pull request; one that changes
part of another says `- Amends: ADR-nnnn (decision k)`. The tree is checked in every mode; against
the base, an added ADR whose `## Decision` changes another unmarked fails, and an added standing
ruling needs `- Ends:` and `- Root cause:`. `check_adrs.py --index [--area REQ-nnn]` prints the
decisions in force by requirement, and prints only.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from common import (
    MERGED_BY,
    SQUASH_SUBJECT,
    STATUS_LINE,
    CheckError,
    accepted_by_final,
    agent_apps,
    base_arg,
    changed_files,
    changed_lines,
    covered_fix_list,
    final_accepts,
    final_records,
    git,
    merge_base,
    parse_requirements,
    personal_table,
    repo_root,
    resolve_base,
    run,
    show,
    utf8_output,
)

NAME = "adrs"
STATUSES = ("Proposed", "Accepted", "Superseded", "Rejected")
FIELDS = ("Status", "Date", "Deciders", "Related", "Requirements")
SECTIONS = ("Context", "Decision", "Consequences", "Residual")
FILE_RE = re.compile(r"^(\d{4})-[a-z0-9][a-z0-9-]*\.md$")
TITLE_RE = re.compile(r"^# ADR-(\d{4}): \S")
FIELD_RE = re.compile(r"^- ([A-Za-z]+):\s*(.*?)\s*$")
FIELD_WORDS_RE = re.compile(r"^- ([A-Za-z]+(?: [a-z]+)?):\s*(.*?)\s*$")  # `- Root cause:` too
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
AMENDS_RE = re.compile(r"^ADR-(\d{4})$")
# Brief #2096 (ADR-0871): the mark of a whole replacement and the fields that declare a change.
SUPERSEDED_BY = re.compile(r"^Superseded by ADR-(\d{4})$")
PART_RE = re.compile(r"^ADR-(\d{4})(?: \(decision (\d+)\))?$")
ISSUE_RE = re.compile(r"^#\d+$")
CHANGE_RE = re.compile(
    r"(\b\w+\s+)?\b(amend|supersed|replac|chang|withdr[ae]w|narrow|widen|overrid)[a-z]*\b"
    r"([^.\n]{0,40}?(?:\n[^.\n]{0,40}?)?)\bADR-(\d{4})",  # one hard wrap allowed
    re.IGNORECASE,
)
NEGATION = re.compile(r"\b(?:no|not|nothing)\b", re.IGNORECASE)
STANDING_RE = re.compile(r"\bstanding(?: \w+)? rulings?\b", re.IGNORECASE)
MARK = "ADR-0871 decision 1"
VERIFY_MARK = re.compile(r" ?\(verify\)")  # brief #2692 (ADR-1094)


def status_of(text: str) -> str | None:
    for line in text.splitlines():
        m = STATUS_LINE.match(line)
        if m:
            return "Superseded" if SUPERSEDED_BY.match(m.group(1)) else m.group(1)
    return None


def fields_of(text: str) -> dict[str, str]:
    """The first value of each `- Field:` line after the title."""
    fields: dict[str, str] = {}
    for line in text.splitlines()[1:]:
        m = FIELD_WORDS_RE.match(line)
        if m:
            fields.setdefault(m.group(1), m.group(2))
    return fields


def id_list(value: str | None) -> list[str]:
    """The comma-separated items of a field, stripped; [] when absent."""
    return [v.strip() for v in (value or "").split(",") if v.strip()]


def record_of(name: str, text: str) -> dict | None:
    """One ADR read for the marks, the index and the daily lines (brief #2096); None for a file
    name that is not `NNNN-slug.md`. Raw status, and the ids each change field names."""
    fm = FILE_RE.match(name)
    if not fm:
        return None
    lines = text.splitlines()
    tm = TITLE_RE.match(lines[0]) if lines else None
    fields = fields_of(text)
    raw = next((m.group(1) for ln in lines if (m := STATUS_LINE.match(ln))), "")
    by = SUPERSEDED_BY.match(raw)
    classes: list[str] = []
    for line in lines:
        if line.startswith("Protected classes:"):
            classes = re.findall(r"`([^`]+)`", line)
            break
    amends = [m.groups() for v in id_list(fields.get("Amends")) if (m := PART_RE.match(v))]
    return {
        "number": fm.group(1),
        "id": f"ADR-{fm.group(1)}",
        "name": name,
        "title": lines[0].split(": ", 1)[1].strip() if tm else "",
        "status": status_of(text) or "",
        "superseded_by": by.group(1) if by else None,
        "date": fields.get("Date", ""),
        "deciders": fields.get("Deciders", ""),
        "requirements": re.findall(r"REQ-\d{3}", fields.get("Requirements", "")),
        "supersedes": [
            m.group(1)
            for f in ("Supersedes", "Withdraws")
            for v in id_list(fields.get(f))
            if (m := AMENDS_RE.match(v))
        ],
        "amends": amends,
        "ends": fields.get("Ends"),
        "root_cause": fields.get("Root cause"),
        "classes": classes,
        "text": text,
    }


def records(root: Path) -> list[dict]:
    """Every ADR of ROOT's docs/adr/ as `record_of` reads it, in file order."""
    out = []
    for p in adr_files(root):
        try:
            rec = record_of(p.name, p.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            continue
        if rec is not None:
            out.append(rec)
    return out


def mark_problems(recs: list[dict]) -> list[str]:
    """ADR-0871 decision 1 (a) and (b), and the edge cases, read from the tree only: each
    `Supersedes`/`Withdraws` target says `Superseded by` the ADR naming it, each `Superseded by
    ADR-n` is named by ADR-n, and an `Amends` written after a supersession names a live ADR."""
    by_num = {r["number"]: r for r in recs}
    problems: list[str] = []
    for r in recs:
        for t in r["supersedes"]:
            target = by_num.get(t)
            if t == r["number"] or target is None:
                continue  # `validate` refuses these, naming the field
            if target["superseded_by"] == r["number"]:
                continue
            if target["superseded_by"] is not None:
                problems.append(
                    f"{r['id']}: Supersedes: ADR-{t} is already superseded by "
                    f"ADR-{target['superseded_by']} (`Superseded by` holds one id; {MARK})"
                )
            else:
                problems.append(
                    f"{r['id']}: Supersedes: ADR-{t} does not say `Superseded by {r['id']}` "
                    f"(mark it in the same pull request; {MARK} (a))"
                )
        if r["superseded_by"] is not None:
            named = by_num.get(r["superseded_by"])
            if named is None or r["number"] not in named["supersedes"]:
                problems.append(
                    f"{r['id']}: Superseded by ADR-{r['superseded_by']}: that ADR does not name "
                    f"{r['id']} in Supersedes or Withdraws ({MARK} (b))"
                )
        for t, _ in r["amends"]:
            dead = (by_num.get(t) or {}).get("superseded_by")
            if dead is not None and int(r["number"]) > int(dead):
                problems.append(
                    f"{r['id']}: Amends: ADR-{t} is superseded by ADR-{dead} "
                    f"and no longer in force ({MARK})"
                )
    return problems


def decision_text(text: str) -> str:
    """The body of the `## Decision` section, or ""."""
    part = text.split("\n## Decision\n", 1)
    return part[1].split("\n## ", 1)[0] if len(part) == 2 else ""


def unmarked_changes(rec: dict) -> list[str]:
    """ADR-0871 decision 1 (c): each other ADR that REC's `## Decision` names after a change verb,
    not negated in the phrase, and that no `Supersedes`, `Amends` or `Withdraws` names."""
    declared = set(rec["supersedes"]) | {t for t, _ in rec["amends"]}
    found: list[str] = []
    for m in CHANGE_RE.finditer(decision_text(rec["text"])):
        number = m.group(4)
        if number == rec["number"] or number in declared or number in found:
            continue
        if NEGATION.search(f"{m.group(1) or ''} {m.group(3)}"):
            continue
        found.append(number)
    return [
        f"{rec['id']}: its Decision changes ADR-{n} with no Supersedes, Amends or Withdraws naming "
        f"it ({MARK} (c))"
        for n in found
    ]


def ruling_problems(rec: dict) -> list[str]:
    """ADR-0871 decision 4: an added standing ruling carries `Ends:` and `Root cause:`."""
    if not STANDING_RE.search(f"{rec['title']} {rec['deciders']}"):
        return []
    return [
        f"{rec['id']}: a standing ruling needs the field '{f}' (ADR-0871 decision 4)"
        for f, v in (("Ends", rec["ends"]), ("Root cause", rec["root_cause"]))
        if not v
    ]


def final_record_verified(
    path: str, record: tuple[int, int], comment: dict | None, authors: list[str] | None
) -> bool:
    """Whether COMMENT (`repos/{repo}/issues/comments/<id>`) is the record's Final: the same id, on
    the record's pull request, by a listed verdict author, a covered fix list whose `Final:` lines
    accept PATH (rule 3a). A copied squash message cannot pass it."""
    if not isinstance(comment, dict) or comment.get("id") != record[1]:
        return False
    user = comment.get("user")
    login = user.get("login") if isinstance(user, dict) else None
    if not authors or login not in authors:
        return False
    if not str(comment.get("issue_url") or "").endswith(f"/issues/{record[0]}"):
        return False
    covered = covered_fix_list(str(comment.get("body") or ""))
    return covered is not None and path in (final_accepts(covered[1]) or [])


NO_COMMENTS = (
    "rule 3a: a Final record is counted only once its comment verifies it; "
    "give the Final comments with --comments"
)


def record_authors(root: Path) -> list[str]:
    """The accounts whose Final may accept an ADR: `conductor_accounts` when listed (the accounts
    merge_cleared.py takes a verdict from, SPEC-0039 rule 3), else the verdict authors."""
    from reviewers import CONFIG, conductors_of, parse, verdict_authors

    try:
        listed = conductors_of(parse((root / CONFIG).read_text(encoding="utf-8")))
    except (OSError, UnicodeDecodeError, CheckError):
        listed = []
    return listed or verdict_authors(root)


def verified_records(root: Path, ref: str, comments: list[dict] | None) -> set[str]:
    """The ADR numbers that a record in REF's history accepts and that its Final comment, among
    COMMENTS, verifies (`final_record_verified`); a CheckError without COMMENTS while a record
    exists (fail closed: a copied squash message cannot accept an ADR)."""
    records = final_records(root, ref)
    if not records:
        return set()
    if comments is None:
        raise CheckError(NO_COMMENTS)
    by_id = {c.get("id"): c for c in comments}
    authors = record_authors(root)
    names = git_names(root, ref)
    return {
        number
        for number, record in records.items()
        if any(
            final_record_verified(f"docs/adr/{name}", record, by_id.get(record[1]), authors)
            for name in names
            if name.startswith(f"{number}-")
        )
    }


def git_names(root: Path, ref: str) -> list[str]:
    """The file names of docs/adr/ in REF."""
    out = git(root, "ls-tree", "-z", "--name-only", f"{ref}:docs/adr", check=False)
    return [name for name in out.split("\0") if FILE_RE.match(name)]


def read_comments(path: str | None) -> list[dict] | None:
    """The comments of FILE (any shape `check_final_clearance.comments_of` reads), or None."""
    if path is None:
        return None
    from check_final_clearance import comments_of

    return comments_of(Path(path))


# --- a decision cleared on a pull request merged by hand (brief #1738, ADR-0724) --------------

PULLS = "--pulls"
BAD_PULLS = (
    "--pulls must name a JSON list of pull requests as GET pulls/<n> returns them (option --pulls)"
)
SHA = re.compile(r"[0-9a-f]{40}")


def adr_paths(names: list[str]) -> list[str]:
    return [n for n in names if n.startswith("docs/adr/") and FILE_RE.match(n[len("docs/adr/") :])]


def hand_merges(root: Path, ref: str) -> list[tuple[int, str]]:
    """(pull request, commit) of each squash commit on REF's first-parent line, newest first, that
    merge_cleared.py did not make: one parent, a subject that ends `(#n)`, no `MERGED_BY` line, and
    a change to (or the addition of) an ADR that REF reads `Proposed`. Local git only."""
    out = git(
        root,
        "log",
        "--first-parent",
        "--name-only",
        "--format=%x1e%H%x1f%P%x1f%B%x1f",
        ref,
        "--",
        "docs/adr/",
        check=False,
    )
    found: list[tuple[int, str]] = []
    status: dict[str, str | None] = {}
    for record in out.split("\x1e")[1:]:
        parts = record.split("\x1f")
        if len(parts) < 4:
            continue
        sha, parents, message, names = parts[0], parts[1], parts[2], parts[3]
        lines = [ln.strip() for ln in message.strip().splitlines()]
        subject = SQUASH_SUBJECT.fullmatch(lines[0]) if lines else None
        if len(parents.split()) != 1 or subject is None or MERGED_BY in lines:
            continue
        for path in adr_paths(names.split()):
            if path not in status:
                status[path] = status_of(show(root, ref, path) or "")
            if status[path] == "Proposed":
                found.append((int(subject.group(1)), sha))
                break
    return found


def login_of(comment: dict) -> str | None:
    user = comment.get("user")
    return user.get("login") if isinstance(user, dict) else None


def latest_verdict(comments: list[dict], authors: list[str] | None) -> dict | None:
    """The latest comment (by time, then id) whose first line starts `Verdict:`, by an author of
    AUTHORS; None when there is none or AUTHORS is empty."""
    if not authors:
        return None
    verdicts = [
        c
        for c in comments
        if isinstance(c, dict)
        and str(c.get("body") or "").startswith("Verdict:")
        and login_of(c) in authors
    ]

    def order(c: dict) -> tuple[str, int]:
        cid = c.get("id")
        return str(c.get("created_at") or ""), cid if isinstance(cid, int) else -1

    return max(verdicts, key=order) if verdicts else None


def lost_final(
    root: Path, ref: str, comments: list[dict], authors: list[str] | None
) -> tuple[dict, str, list[str]] | None:
    """(verdict, head it names, ADR paths) when the latest verdict among COMMENTS by AUTHORS is a
    covered fix list whose `Final:` lines accept ADRs that REF reads `Proposed` and no record of
    REF accepts; else None (a numbered fix list, `rejected` or a cleared verdict among them)."""
    verdict = latest_verdict(comments, authors)
    covered = covered_fix_list(str(verdict.get("body") or "")) if verdict else None
    paths = final_accepts(covered[1]) if covered else None
    if verdict is None or covered is None or not paths:
        return None
    recorded = set(final_records(root, ref))
    left = [
        path
        for path in paths
        if (m := FILE_RE.match(path.removeprefix("docs/adr/")))
        and m.group(1) not in recorded
        and status_of(show(root, ref, path) or "") == "Proposed"
    ]
    return (verdict, covered[0], left) if left else None


def read_pulls(path: str | None) -> list[dict] | None:
    """The pull requests of `--pulls FILE`: a JSON list, or payloads one after another, each an
    object with an integer `number`; a CheckError naming the option for anything else."""
    if path is None:
        return None
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise CheckError(BAD_PULLS) from None
    decoder, items, at = json.JSONDecoder(), [], 0
    try:
        while (at := len(text) - len(text[at:].lstrip())) < len(text):
            value, at = decoder.raw_decode(text, at)
            items.extend(value if isinstance(value, list) else [value])
    except ValueError:
        raise CheckError(BAD_PULLS) from None
    if not items or not all(
        isinstance(i, dict)
        and isinstance(i.get("number"), int)
        and not isinstance(i["number"], bool)
        for i in items
    ):
        raise CheckError(BAD_PULLS)
    return items


def hand_merged_records(
    root: Path, ref: str, comments: list[dict] | None, pulls: list[dict]
) -> set[str]:
    """The ADR numbers of REF's hand merges (`hand_merges`) that the release may accept: the latest
    verdict by a record author among the pull request's COMMENTS verifies as a record would
    (`final_record_verified`), and its payload in PULLS says `merged: true`, names that squash
    commit as `merge_commit_sha` and the verdict's head as `head.sha` (Q-1738-1)."""
    merges = hand_merges(root, ref)
    if not merges or not comments:
        return set()
    authors = record_authors(root)
    by_number = {p["number"]: p for p in pulls}
    found: set[str] = set()
    for number, sha in merges:
        pull = by_number.get(number)
        head = pull.get("head") if isinstance(pull, dict) else None
        if (
            not isinstance(pull, dict)
            or pull.get("merged") is not True
            or pull.get("merge_commit_sha") != sha
            or not isinstance(head, dict)
        ):
            continue
        own = [
            c
            for c in comments
            if isinstance(c, dict) and str(c.get("issue_url") or "").endswith(f"/issues/{number}")
        ]
        lost = lost_final(root, ref, own, authors)
        if lost is None or not SHA.fullmatch(lost[1]) or head.get("sha") != lost[1]:
            continue
        verdict, cid = lost[0], lost[0].get("id")
        for path in lost[2]:
            if isinstance(cid, int) and final_record_verified(
                path, (number, cid), verdict, authors
            ):
                found.add(path.removeprefix("docs/adr/")[:4])
    return found


HAND_MERGED = "Hand-merged:"
HAND_LINE = re.compile(r"Hand-merged: #(\d+) Final (\d+)")


def hand_lines(body: str) -> list[tuple[int, int]]:
    """(pull request, Final comment id) of each `Hand-merged: #<n> Final <id>` line of a release
    pull request BODY (brief #1738, Q-1738-2), in order; a line of another form is not read."""
    return [
        (int(m.group(1)), int(m.group(2)))
        for line in body.splitlines()
        if (m := HAND_LINE.fullmatch(line.strip()))
    ]


def is_hand_merge(root: Path, ref: str, sha: str, number: int) -> bool:
    """Whether SHA is on REF's first-parent line with one parent, a subject that ends `(#NUMBER)`
    and no `MERGED_BY` line: a squash commit of pull request NUMBER that the merger did not make."""
    if not SHA.fullmatch(sha or ""):
        return False
    line = git(root, "rev-list", "--first-parent", ref, check=False).split()
    if sha not in line:
        return False
    out = git(root, "log", "-1", "--format=%P%x1f%B", sha, check=False)
    parents, _, message = out.partition("\x1f")
    lines = [ln.strip() for ln in message.strip().splitlines()]
    subject = SQUASH_SUBJECT.fullmatch(lines[0]) if lines else None
    return (
        len(parents.split()) == 1
        and subject is not None
        and int(subject.group(1)) == number
        and MERGED_BY not in lines
    )


def hand_merged_numbers(argv: list[str]) -> int:
    """`--hand-merged --body FILE`: print the `<n>` of each `Hand-merged:` line of FILE, one a
    line, offline, so that the workflow reads `GET pulls/<n>` for `--pulls` (Q-1738-2)."""
    at = argv.index("--body") + 1 if "--body" in argv else None
    if at is None or at >= len(argv):
        print(f"FAIL {NAME}: --hand-merged needs --body FILE (option --body)")
        return 1
    try:
        text = Path(argv[at]).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        print(f"FAIL {NAME}: the body cannot be read (option --body)")
        return 1
    for number in dict.fromkeys(n for n, _ in hand_lines(text)):
        print(number)
    return 0


def record_ids(root: Path, argv: list[str]) -> int:
    """Print, one a line, the Final comment id of each record that `final_records` reads in HEAD's
    history: the governance workflow fetches each one for `--comments`. With `--body FILE` (the pull
    request body), only the ids a check will read (brief #1181, ADR-0501): every record's (in HEAD's
    history or the merge base's) for a release pull request (`check_release.reads_records`), else
    those of each ADR that a `Covered-by:` line of FILE names, else none. A body that cannot be
    read or a base that does not resolve narrows nothing: every id, as without the option. A body
    that was read also adds the Final id of each `Hand-merged:` line (brief #1738)."""
    records = final_records(root, "HEAD")
    wanted = {record[1] for record in records.values()}
    at = argv.index("--body") + 1 if "--body" in argv else None
    text = None
    try:
        if at is not None:
            if at >= len(argv):
                raise CheckError("--body needs a value")
            text = Path(argv[at]).read_text(encoding="utf-8")
            base = resolve_base(root, base_arg(argv))
            mb = merge_base(root, base) if base else "HEAD"
            wanted = needed_ids(root, mb, text, records)
    except (OSError, UnicodeDecodeError, CheckError):
        pass  # fail closed: every id
    if text is not None:  # each `Hand-merged:` line's Final (brief #1738, Q-1738-2)
        wanted |= {cid for _, cid in hand_lines(text)}
    for cid in sorted(wanted):
        print(cid)
    return 0


def needed_ids(root: Path, mb: str, body: str, records: dict[str, tuple[int, int]]) -> set[int]:
    """The Final comment ids that `check_release` and `check_protected_changes` read for BODY on
    merge base MB, given RECORDS of HEAD's history (`record_ids`) or of the base
    (`prepush.fetch_record_comments`). `check_release` is kit-only: a project, which does not have
    it, has no release pull request (as `check_protected_changes.release_pull_request`)."""
    from check_protected_changes import COVERED_BY, COVERED_FORM  # noqa: PLC0415

    try:
        from check_release import reads_records  # noqa: PLC0415 - kit-only, imports this module
    except ImportError:
        release = False
    else:
        release = reads_records(root, mb)
    sources = (records, final_records(root, mb))
    if release:
        return {record[1] for source in sources for record in source.values()}
    named = {
        m.group(1)
        for line in body.splitlines()
        if line.startswith(COVERED_BY) and (m := COVERED_FORM.search(line))
    }
    return {source[n][1] for source in sources for n in named if n in source}


def pending(
    root: Path,
    files: list[Path],
    comments: list[dict] | None = None,
    base: str | None = None,
    pulls: list[dict] | None = None,
) -> int:
    """Print, once each, every ADR accepted by a verified Final record of HEAD's history or of the
    merge base with BASE (the records a merge of main brought in sit on the merge's second parent,
    brief #1370, ADR-0575) whose file still says Proposed; HEAD alone when no base resolves."""
    try:
        listed = pending_paths(root, files, comments, base, pulls)
    except CheckError as err:
        print(f"FAIL {NAME}: {err}")
        return 1
    for p in listed:
        print(p.relative_to(root).as_posix())
    return 0


def pending_paths(
    root: Path,
    files: list[Path],
    comments: list[dict] | None = None,
    base: str | None = None,
    pulls: list[dict] | None = None,
) -> list[Path]:
    """The FILES that `pending` prints, in order; a CheckError as `verified_records` raises one.
    The release script flips exactly these (`changelog_fragments.py accept`, brief #1706). With
    PULLS, also the ADRs of a hand merge that `hand_merged_records` verifies (brief #1738)."""
    recorded = verified_records(root, "HEAD", comments)
    resolved = resolve_base(root, base)
    refs = ["HEAD"] + ([merge_base(root, resolved)] if resolved is not None else [])
    if resolved is not None:
        recorded |= verified_records(root, refs[1], comments)
    if pulls is not None:
        for ref in refs:
            recorded |= hand_merged_records(root, ref, comments, pulls)
    return [
        p
        for p in files
        if (m := FILE_RE.match(p.name))
        and m.group(1) in recorded
        and status_of(p.read_text(encoding="utf-8")) == "Proposed"
    ]


def pulls_arg(args: list[str]) -> str | None:
    """The value of `--pulls`, or None without the option; a CheckError naming it when empty."""
    if PULLS not in args:
        return None
    at = args.index(PULLS) + 1
    if at >= len(args) or args[at].startswith("--"):
        raise CheckError(BAD_PULLS)
    return args[at]


def adr_files(root: Path) -> list[Path]:
    """The decision files of docs/adr/, sorted, without the template."""
    adr_dir = root / "docs" / "adr"
    if not adr_dir.is_dir():
        return []
    return sorted(p for p in adr_dir.glob("*.md") if p.name != "TEMPLATE.md")


def terminal_failures(root: Path, mb: str, args: list[str]) -> list[str]:
    """SPEC-0041 rule 8, in a sidecar only (brief #1502): an ADR whose status line moves to
    `Accepted` needs an `Accept: <C> ADR-nnnn` line that `reviewers.terminal_confirmations`
    derives from `--comments FILE`, at a `<C>` of the head's history where the ADR equals its text
    apart from its status line; without `--comments` it fails (Q-1502-1 answer (a)). Team and
    solo mode take no such reading."""
    if personal_table(root) is None:
        return []
    from check_specs import in_history  # noqa: PLC0415 - the sidecar reading only
    from reviewers import (  # noqa: PLC0415
        SIDECAR_NO_COMMENTS,
        derived_only,
        solo_person,
        status_moved_only,
        terminal_shas,
    )

    given = "--comments" in args
    at = args.index("--comments") + 1 if given else 0
    if given and at >= len(args):
        raise CheckError("--comments needs a value")
    saved = (read_comments(args[at]) or []) if given else []
    derived = derived_only(saved, agent_apps(root), solo_person(root))
    problems: list[str] = []
    for path, state in sorted(changed_files(root, mb).items()):
        number = FILE_RE.match(path.removeprefix("docs/adr/"))
        if not path.startswith("docs/adr/") or not number or state not in ("A", "M"):
            continue
        new = show_work(root, path)
        old = show(root, mb, path)
        if new is None or status_of(new) != "Accepted" or (old and status_of(old) == "Accepted"):
            continue
        rid = f"ADR-{number.group(1)}"
        shas = terminal_shas(derived, rid)
        if not given:  # Q-1502-1 answer (a): refused, never skipped
            problems.append(f"{rid}: {SIDECAR_NO_COMMENTS}")
        elif not shas:
            problems.append(f"{rid}: SPEC-0041 rule 8: no Accept line of a terminal confirmation")
        elif not any(
            in_history(root, sha) and status_moved_only(show(root, sha, path) or "", new)
            for sha in shas
        ):
            problems.append(f"{rid}: SPEC-0041 rule 8: the ADR changed after the confirmed sha")
    return problems


def show_work(root: Path, path: str) -> str | None:
    try:
        return (root / path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def mark_removed(old: str, new: str) -> bool:
    """Whether NEW is the line OLD with one or more `(verify)` marks taken out, each with the one
    space before it, and nothing else changed or moved (brief #2692, ADR-1094)."""
    at = left = 0
    while left < len(old):
        mark = VERIFY_MARK.match(old, left)
        if mark and not new.startswith(mark.group(), at):
            left = mark.end()
        elif new[at : at + 1] == old[left]:
            at, left = at + 1, left + 1
        else:
            return False
    return at == len(new) and new != old


def decides_nothing(root: Path, mb: str, path: str) -> bool:
    """Whether the change of the ADR at PATH leaves its decision as it was: its Status line alone
    or, in a stack record, removed `(verify)` marks too (brief #2692, ADR-1094).
    `check_protected_changes.py` reads it as well, so such an edit is never the ADR of a protected
    change (principle 1)."""
    from gates.pins import RECORD  # noqa: PLC0415 - only a changed ADR needs it

    changed = changed_lines(root, mb, path)
    if all(ln[1:].startswith("- Status:") for ln in changed):
        return True
    if not RECORD.match(path):
        return False
    before = (show(root, mb, path) or "").split("\n")
    after = (show_work(root, path) or "").split("\n")
    pairs = [(a, b) for a, b in zip(before, after, strict=False) if a != b]
    # as many lines as before, and none that differs in its line ending alone
    if len(before) != len(after) or len(changed) != 2 * len(pairs):
        return False
    return all(
        (a.startswith("- Status:") and b.startswith("- Status:")) or mark_removed(a, b)
        for a, b in pairs
    )


def validate(name: str, text: str, known: set[str]) -> list[str]:
    problems: list[str] = []
    fm = FILE_RE.match(name)
    if not fm:
        return [f"{name}: file name must be NNNN-slug.md"]
    lines = text.splitlines()
    tm = TITLE_RE.match(lines[0]) if lines else None
    if not tm:
        problems.append(f"{name}: first line must be '# ADR-NNNN: Title'")
    elif tm.group(1) != fm.group(1):
        problems.append(f"{name}: title number differs from file number")
    fields = fields_of(text)
    for field in FIELDS:
        if not fields.get(field):
            problems.append(f"{name}: missing field '{field}'")
    if (
        fields.get("Status")
        and fields["Status"] not in STATUSES
        and not SUPERSEDED_BY.match(fields["Status"])
    ):
        problems.append(f"{name}: Status is not one of {', '.join(STATUSES)}")
    if fields.get("Date") and not DATE_RE.match(fields["Date"]):
        problems.append(f"{name}: Date must be YYYY-MM-DD")
    own = fm.group(1)
    if "Amends" in fields:
        parts = [PART_RE.match(v) for v in id_list(fields["Amends"])]
        if not parts or any(not p or p.group(1) not in known or p.group(1) == own for p in parts):
            problems.append(
                f"{name}: Amends must name existing ADRs as ADR-NNNN [(decision k)], not itself"
            )
    for field in ("Supersedes", "Withdraws"):
        if field in fields:
            ids = [AMENDS_RE.match(v) for v in id_list(fields[field])]
            if not ids or any(not i or i.group(1) not in known or i.group(1) == own for i in ids):
                problems.append(f"{name}: {field} must name existing ADRs as ADR-NNNN, not itself")
    if "Ends" in fields:
        ends = fields["Ends"]
        if not DATE_RE.match(ends) or (
            DATE_RE.match(fields.get("Date", "")) and ends < fields["Date"]
        ):
            problems.append(f"{name}: Ends must be a YYYY-MM-DD date not before Date")
    if "Root cause" in fields and not ISSUE_RE.match(fields["Root cause"]):
        problems.append(f"{name}: Root cause must name the brief as #n")
    for section in SECTIONS:
        if f"## {section}" not in lines:
            problems.append(f"{name}: missing section '## {section}'")
    return problems


AREA = "--area"
BAD_AREA = "--area names no requirement of docs/requirements.md; give one as REQ-nnn"


def requirement_titles(root: Path) -> dict[str, str]:
    """REQ-nnn -> its title ("" when it has none), each `### REQ-nnn` heading of
    docs/requirements.md read as `common.parse_requirements` reads it."""
    try:
        text = (root / "docs" / "requirements.md").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {}
    return {r["id"]: r["title"] or "" for r in parse_requirements(text)}


def index_lines(root: Path, area: str | None = None) -> list[str]:
    """ADR-0871 decision 2: the decisions in force by requirement, each with the part changes that
    name it, and the Proposed ones no Final record accepts last as `waiting`."""
    recs = records(root)
    recorded = accepted_by_final(root, "HEAD")
    titles = requirement_titles(root)

    def in_force(r: dict) -> bool:
        return r["status"] == "Accepted" or (r["status"] == "Proposed" and r["number"] in recorded)

    parts: dict[str, list[str]] = {}
    for r in filter(in_force, recs):  # a Rejected, Superseded or waiting ADR changes nothing
        for t, k in r["amends"]:
            parts.setdefault(t, []).append(f"{r['id']}" + (f" (decision {k})" if k else ""))
    areas = sorted({q for r in recs for q in r["requirements"]})
    lines: list[str] = []
    for req in [area] if area else areas:
        live, waiting = [], []
        for r in recs:
            if req not in r["requirements"]:
                continue
            if in_force(r):
                how = "Accepted" if r["status"] == "Accepted" else "accepted by record"
                live.append(f"  {r['id']} {r['title']} ({how})")
                live += [f"    changed in part by {p}" for p in parts.get(r["number"], [])]
            elif r["status"] == "Proposed":
                waiting.append(f"  {r['id']} {r['title']} (waiting)")
        if live or waiting or area:
            lines += [f"{req} {titles.get(req, '')}".rstrip(), *live, *waiting]
    return lines


def index(root: Path, args: list[str]) -> int:
    """`check_adrs.py --index [--area REQ-nnn]`: prints only, reads files and local git, exit 0."""
    area = None
    if AREA in args:
        at = args.index(AREA) + 1
        area = args[at] if at < len(args) else ""
        if area not in requirement_titles(root):
            print(f"FAIL {NAME}: {BAD_AREA}")
            return 2
    for line in index_lines(root, area):
        print(line)
    return 0


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    root = repo_root()
    files = adr_files(root)
    known = {m.group(1) for p in files if (m := FILE_RE.match(p.name))}
    args = sys.argv[1:] if argv is None else argv
    if "--record-ids" in args:
        return record_ids(root, list(args))
    if "--hand-merged" in args:
        return hand_merged_numbers(list(args))
    if "--index" in args:
        return index(root, args)
    if "--pending" in args:
        at = args.index("--comments") + 1 if "--comments" in args else None
        try:
            comments = read_comments(args[at] if at is not None and at < len(args) else None)
            base = base_arg(args)
            pulls = read_pulls(pulls_arg(args))
        except CheckError as err:
            print(f"FAIL {NAME}: {err}")
            return 1
        return pending(root, files, comments, base, pulls)
    problems: list[str] = []

    numbers: dict[str, str] = {}
    for p in files:
        m = FILE_RE.match(p.name)
        if m and m.group(1) in numbers:
            problems.append(f"{p.name}: number also used by {numbers[m.group(1)]}")
        elif m:
            numbers[m.group(1)] = p.name
        problems += validate(p.name, p.read_text(encoding="utf-8"), known)
    problems += mark_problems(records(root))

    base = resolve_base(root, base_arg(argv))
    if base is None:
        print(f"{NAME}: no base ref available outside CI; immutability check skipped")
        if personal_table(root) is not None:  # Q-1502-1 answer (a): a sidecar fails closed
            from reviewers import SIDECAR_NO_BASE  # noqa: PLC0415

            problems.append(SIDECAR_NO_BASE)
    else:
        mb = merge_base(root, base)
        recorded = accepted_by_final(root, mb)
        added: list[tuple[str, str]] = []
        for path, status in sorted(changed_files(root, mb).items()):
            if not path.startswith("docs/adr/") or path.endswith("/TEMPLATE.md"):
                continue
            old = show(root, mb, path)
            number = FILE_RE.match(path.rsplit("/", 1)[-1])
            final = bool(number) and number.group(1) in recorded  # rule 3a
            if status == "A" and old is None and number:
                added.append((number.group(1), show_work(root, path) or ""))
            if (
                status == "A"
                and old is None
                and (rec := record_of(path.rsplit("/", 1)[-1], show_work(root, path) or ""))
            ):
                problems += unmarked_changes(rec) + ruling_problems(rec)  # ADR-0871 (c), 4
            if old is None or (status_of(old) != "Accepted" and not final):
                continue
            if status == "D":
                problems.append(f"{path}: an Accepted ADR cannot be deleted")
            elif status == "M" and not decides_nothing(root, mb, path):
                problems.append(f"{path}: an Accepted ADR may change only its Status line")
        problems += terminal_failures(root, mb, args)
        if added:  # brief #2424, ADR-1018: the kit's signal registry, read by metrics alone
            from metrics import added_row_problems  # noqa: PLC0415

            problems += added_row_problems(root, added)
    for problem in problems:
        print(f"FAIL {NAME}: {problem}")
    if not problems:
        print(f"ok {NAME} ({len(files)} ADRs)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(run(NAME, main))
