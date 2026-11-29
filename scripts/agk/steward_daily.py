# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The steward's measured quality: the daily list, the override share and its warning, and the
fresh re-check of a requirement answer (SPEC-0059 rules 3 and 13; brief #1323, ADR-0560).

Usage: python3 scripts/agk/steward_daily.py daily
       python3 scripts/agk/steward_daily.py bundle --question FILE

`daily` runs after `steward.py start`, from its cache of the memory issue. At the first start of a
UTC day it posts one comment `Daily: <date>` on the memory issue, covering each day since the last
list (Q-S0059-9: no scheduler; the days missed are listed): each steward `Answer:` with its comment
id and evidence, each pass's calls and tokens from its `Ended:` marker, each brief filed without an
`Owner said` line with its priority, the owner questions asked and answered, the override share and
any warning. It reads the repository's comments once with `since=` (seven days before the first day
listed) and the issues once; a figure it cannot read is `unknown`, never 0. Each new override (the
owner's `Maintainer answer:` that changes a steward answer, or the owner's `Correction:` naming its
Q id: no `Who:` line or `Who: ProductOwner`, never a role's; one per answer, brief #1716) is
posted first as one `Override: Q-<id> class <class>: ...` entry. Two overrides of one class within
seven days are a warning, lifted by a later `Decision:` that names `class <class>`. In personal mode
the list is printed and kept in the sidecar's memory file, and nothing is posted. `bundle` prints
what the fresh reviewer agent is given (ADR-0430's form): the question and the cited evidence only,
never the steward's answer. The list ends with the decision lines of brief #2096 (ADR-0871), read
from files: the waiting Proposed ADRs and the standing rulings that end, ended or have no end date.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from common import (  # noqa: E402
    OUTSIDE_PROJECT,
    WHO_FOOTER,
    WHO_LINE,
    CheckError,
    personal_table,
    repo_root,
    utf8_output,
)

WHO = "Who: AGK steward"
MAX_DAYS = 14
WINDOW = timedelta(days=7)
DAILY = re.compile(r"^Daily: (\d{4}-\d{2}-\d{2})")
ANSWER = re.compile(r"^Answer: (Q-[\w-]+) (.*?)(?: \(evidence: (.*)\))?$")
CLASS = re.compile(r"^Class: (\S+)", re.M)
OWNER = re.compile(r"^(?:Maintainer answer: (Q-[\w-]+) (.*)|Correction:.*)$")
QID = re.compile(r"\bQ-[\w-]+\b")
ENDED = re.compile(r"^Ended: steward (\S+)(?: calls (.+?); tokens (.+))?$")
OVERRIDE = re.compile(r"^Override: (Q-[\w-]+) class (\S+):")
PRIORITY = re.compile(r"^Priority: ([0-3])\s*$", re.M)
OWNER_SAID = re.compile(r"^Owner said \(", re.M)
OWNER_WHO = "Who: ProductOwner"  # a relayed owner decision (SPEC-0059 rule 5)
COMMENTS = "repos/{owner}/{repo}/issues/comments?per_page=100&since={since}&page={page}"
WEEKLY = re.compile(r"<!-- agk-metrics (\d{4}-W\d{2}) -->")
UNUSED = re.compile(r"^unused: (\S+) \((.+?)\): ", re.M)
RECURRED = re.compile(r"^Recurred: (\d+) times; newest #(\d+)")  # brief #2095 (ADR-0870)
TWO_WAY_MARK = "two-way; overrule with Maintainer answer: {} <your answer>"  # brief #2097
ANSWER_FIRST = ("Maintainer answer:", "Approve:", "Correction:")
FAST = timedelta(seconds=60)
LISTED = "repos/{owner}/{repo}/issues?state=all&per_page=100&since={since}&page={page}"


def first(body: str) -> str:
    return (body or "").strip().splitlines()[0] if (body or "").strip() else ""


def day_of(item: dict) -> str:
    return str(item.get("created_at", ""))[:10]


def norm(text: str) -> str:
    return " ".join(str(text).casefold().strip().rstrip(".").split())


def days_to_list(memory: list[dict], today: date) -> list[date]:
    """The days since the last `Daily:` list, oldest first; none when today's is posted."""
    dated = [date.fromisoformat(m[1]) for c in memory if (m := DAILY.match(first(c["body"])))]
    last = max(dated, default=None)
    if last is not None and last >= today:
        return []
    start = max(last or today - timedelta(days=1), today - timedelta(days=MAX_DAYS))
    return [start + timedelta(days=n) for n in range((today - start).days)]


def steward_answers(comments: list[dict]) -> list[dict]:
    out = []
    for item in comments:
        found = ANSWER.match(first(item["body"]))
        if found and WHO in item["body"]:
            cls = CLASS.search(item["body"])
            number = str(item.get("issue_url", "")).rsplit("/", 1)[-1]
            out.append(
                {
                    "id": item["id"],
                    "qid": found[1],
                    "answer": found[2],
                    "evidence": found[3] or "not shown",
                    "cls": cls[1] if cls else "unknown",
                    "number": number,
                    "created_at": item["created_at"],
                    "two_way": "Undo: two-way" in item["body"],
                }
            )
    return out


def owners(body: str) -> bool:
    """Brief #1716: the owner's own comment (no `Who:` line, SPEC-0059 rule 5) or a relayed owner
    decision (`Who: ProductOwner`); the last `Who:` line is read: a role's is never the owner's."""
    text = WHO_FOOTER.sub("", (body or "").replace("\r\n", "\n"))
    marks = [x.strip() for x in text.splitlines() if WHO_LINE.fullmatch(x.strip())]
    return not marks or marks[-1] == OWNER_WHO


def overrides(comments: list[dict], answers: list[dict]) -> list[dict]:
    """Rule 13: the owner's answer that changes a steward answer, or the owner's correction naming
    it; each steward answer (the newest for its Q id before the comment) is overridden once."""
    out, done = [], set()
    for item in sorted(comments, key=lambda x: str(x.get("created_at", ""))):
        found = OWNER.match(first(item["body"]))
        if not found or not owners(item["body"]):
            continue
        qids = [found[1]] if found[1] else QID.findall(first(item["body"]))
        before = [a for a in answers if a["qid"] in qids and a["created_at"] < item["created_at"]]
        for ans in before[-1:] if found[1] else before:
            if ans["id"] in done or (found[1] and norm(found[2]) == norm(ans["answer"])):
                continue
            done.add(ans["id"])
            out.append({"qid": ans["qid"], "cls": ans["cls"], "id": item["id"], "of": ans})
            out[-1]["created_at"] = item["created_at"]
            break
    return out


def warned(memory: list[dict], now: datetime) -> set[str]:
    """Rule 3: two overrides of one class within seven days, until a `Decision:` names the class."""
    since = (now - WINDOW).strftime("%Y-%m-%dT%H:%M:%SZ")
    times: dict[str, list[str]] = {}
    for item in memory:
        found = OVERRIDE.match(first(item["body"]))
        if found and item["created_at"] >= since:
            times.setdefault(found[2], []).append(item["created_at"])
    out = set()
    for cls, seen in times.items():
        if len(seen) < 2:
            continue
        second = sorted(seen)[1]
        lifted = any(
            first(c["body"]).startswith("Decision:")
            and f"class {cls}" in c["body"]
            and c["created_at"] > second
            for c in memory
        )
        if not lifted:
            out.add(cls)
    return out


def unused_lines(issues: list[dict] | None) -> list[str]:
    """Brief #2054 answer 4: a `Built but unused:` line per `unused:` line of the newest weekly
    metrics issue (of its week, the lowest number: the one `metrics.choose_action` updates)."""
    weekly = [
        (m[1], -int(i["number"]), i)
        for i in issues or []
        if (m := WEEKLY.search(i.get("body") or ""))
    ]
    if not weekly:
        return ["Built but unused: unknown"]
    week, _, issue = max(weekly, key=lambda x: x[:2])
    found = UNUSED.findall(issue.get("body") or "")
    return [f"Built but unused: {rid} ({feature})" for rid, feature in found] or [
        f"Built but unused: none (agk metrics {week})"
    ]


REPEAT_DAYS = 14  # brief #2128 answer 3 (ADR-0880): a cause seen again within this many days
TEST_FILE = re.compile(r"(?<![\w/.-])(tests/[\w./-]+?\.py)\b")


def fix_keys(body: str) -> list[str]:
    """The exact keys of a merged fix record: its `Root cause:` key, then each test file its
    `Reproduce:` line names; none without a `Fixes-failure:` line."""
    from brief_study import fix_of  # ADR-0870's one reading of the line

    lines = [x.rstrip() for x in body.splitlines()]
    if not any(x.startswith("Fixes-failure:") for x in lines):
        return []
    cause = fix_of(body)[1]
    files = [f for x in lines if x.startswith("Reproduce:") for f in TEST_FILE.findall(x)]
    return list(dict.fromkeys([*([cause] if cause else []), *files]))


def repeat_lines(pulls: list[dict] | tuple | None, day: str) -> list[str] | None:
    """Brief #2128 answer 3: one line per key that the merged fixes of the `REPEAT_DAYS` days up
    to DAY show twice or more, the newest merged on DAY; one line per set of pull requests, the
    cause before a test file. None when the pull requests could not be read."""
    if pulls is None:
        return None
    start = (date.fromisoformat(day) - timedelta(days=REPEAT_DAYS - 1)).isoformat()
    seen: dict[str, list[tuple[str, int]]] = {}
    for item in pulls:
        when = str((item.get("pull_request") or {}).get("merged_at") or "")[:10]
        if start <= when <= day:
            for key in fix_keys(str(item.get("body") or "")):
                seen.setdefault(key, []).append((when, int(item["number"])))
    out, told = [], set()
    for key, fixes in seen.items():
        numbers = frozenset(n for _, n in fixes)
        newest = max(fixes)
        if len(numbers) > 1 and newest[0] == day and numbers not in told:
            told.add(numbers)
            out.append(
                f"Root cause recurred ({day}): {key} {len(numbers)} times, newest #{newest[1]}"
            )
    return out


def recurred_lines(
    comments: list[dict] | None, day: str, pulls: list[dict] | tuple | None = ()
) -> list[str]:
    """Brief #2095 answer 5: one line per steward `Recurred:` comment of DAY, then brief #2128's
    repeats of the merged fixes (PULLS, None when not read), `none` or `unknown` when the
    comments, or the pull requests with nothing else found, could not be read."""
    if comments is None:
        return [f"Root cause recurred ({day}): unknown"]
    repeats = repeat_lines(pulls, day)
    found = [
        (str(c.get("issue_url", "")).rsplit("/", 1)[-1], m)
        for c in comments
        if day_of(c) == day and WHO in (c.get("body") or "")
        if (m := RECURRED.match(first(c.get("body") or "")))
    ]
    lines = [
        f"Root cause recurred ({day}): #{number} {m[1]} times, newest #{m[2]}"
        for number, m in found
    ] + (repeats or [])
    if not lines and repeats is None:
        return [f"Root cause recurred ({day}): unknown"]
    return lines or [f"Root cause recurred ({day}): none"]


def ask_lines(comments: list[dict] | None, day: str) -> list[str]:
    """Brief #2097 answer 5: the owner asks of DAY that carry their packet (the conductor's
    `Owner needed:` and the steward's maintainers questions), and the owner's answers that came
    within 60 seconds of the one before; a figure not read is `unknown`. It blocks nothing."""
    if comments is None:
        return [f"Asks with a packet ({day}): unknown", f"Fast answers ({day}): unknown"]
    from session import for_the_maintainers  # the router's reading of an owner question
    from steward_owner import packet_problem

    asks = [
        c for c in comments if day_of(c) == day
        if first(c.get("body") or "").startswith("Owner needed:")
        or (for_the_maintainers(first(c.get("body") or "")) and WHO in c["body"])
    ]  # fmt: skip
    packed = sum(1 for c in asks if packet_problem(c["body"], None) is None)
    said = sorted(
        (str(c.get("created_at", "")), day_of(c)) for c in comments
        if first(c.get("body") or "").startswith(ANSWER_FIRST) and owners(c.get("body") or "")
    )  # fmt: skip
    when = [datetime.fromisoformat(t.replace("Z", "+00:00")) for t, _ in said]
    mine = [i for i, (_, d) in enumerate(said) if d == day]
    fast = sum(1 for i in mine if i and when[i] - when[i - 1] <= FAST)
    out = [
        f"Asks with a packet ({day}): {packed} of {len(asks)}",
        f"Fast answers ({day}): {fast} of {len(mine)} within 60 seconds of the one before",
    ]
    if fast >= 3:
        out.append(f"Warning: answers came seconds apart on {day}: a sign of too many asks at once")
    return out


WAITING_DAYS = 7  # brief #2096 answer 3: a Proposed ADR older than this waits on the owner
WAITING_SHOWN = 5
INDEX_HINT = "check_adrs.py --index"  # where the rest of the waiting decisions are read
ENDING_DAYS = 7  # a ruling is named from this many days before its `Ends:`


def installed(root: Path) -> list[str] | None:
    """The paths `kit/manifest.json` installs, or None outside the kit (a project)."""
    try:
        data = json.loads((root / "kit" / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    paths: list[str] = []
    for key in ("verbatim", "experimental", "rendered", "templates"):
        value = data.get(key)
        paths += [str(v) for v in (value if isinstance(value, (list, dict)) else [])]
    templates = data.get("templates")
    if isinstance(templates, dict):  # the sources under kit/templates/ are installed too
        paths += [str(v) for v in templates.values() if isinstance(v, str)]
    return paths


def impact(rec: dict, paths: list[str] | None) -> str:
    """` (impact: ...)`-style text for REC in the kit, "" in a project."""
    if paths is None:
        return ""
    hit = any(p == c or p.startswith(c) for c in rec["classes"] for p in paths)
    return "kit and projects" if hit else "kit only"


def decision_lines(root: Path, today: date) -> list[str]:
    """Brief #2096 answers 3 and 4 (ADR-0871): the Proposed ADRs that no Final record accepts and
    whose `Date:` is more than seven days old, the five oldest with a mechanical recommendation
    then `and <n> more` (an ADR with no or a bad date is counted there), and each standing ruling
    that ends within seven days, has ended or has no end date. Files and local git only."""
    from check_adrs import DATE_RE, STANDING_RE, records  # noqa: PLC0415
    from common import accepted_by_final  # noqa: PLC0415

    recs = records(root)
    recorded = accepted_by_final(root, "HEAD")
    paths = installed(root)
    waiting, undated = [], 0
    for r in recs:
        if r["status"] != "Proposed" or r["number"] in recorded:
            continue
        if not DATE_RE.match(r["date"]):
            undated += 1
            continue
        try:
            age = (today - date.fromisoformat(r["date"])).days
        except ValueError:
            undated += 1
            continue
        if age > WAITING_DAYS:
            waiting.append((r["date"], r["number"], age, r))
    waiting.sort(key=lambda w: w[:2])
    lines = []
    for _, number, age, r in waiting[:WAITING_SHOWN]:
        later = next((x["id"] for x in recs if number in x["supersedes"]), None)
        rec = (
            f"mark it Superseded by {later}"
            if later
            else "accept: it is on the default branch and in use"
        )
        part = impact(r, paths)
        lines.append(
            f"Waiting decision: {r['id']} ({age} days{'; impact: ' + part if part else ''}): "
            f"recommend {rec}"
        )
    more = len(waiting[WAITING_SHOWN:]) + undated
    if more:
        lines.append(f"and {more} more: {INDEX_HINT}")
    day = today.isoformat()
    for r in recs:
        live = r["status"] == "Accepted" or (r["status"] == "Proposed" and r["number"] in recorded)
        if not live or not STANDING_RE.search(f"{r['title']} {r['deciders']}"):
            continue
        part = impact(r, paths)
        tail = f" (impact: {part})" if part else ""
        cause = f" (root cause {r['root_cause']})" if r["root_cause"] else ""
        ends = r["ends"] if r["ends"] and DATE_RE.match(r["ends"]) else None
        if ends is None:
            lines.append(f"Ruling: {r['id']} has no end date{tail}")
        elif ends < day:
            lines.append(
                f"Ruling expired: {r['id']} on {ends}: renew by a new ADR or let it lapse"
                f"{cause}{tail}"
            )
        elif (date.fromisoformat(ends) - today).days <= ENDING_DAYS:
            lines.append(f"Ruling: {r['id']} ends {ends}{cause}{tail}")
    return lines


def daily_text(
    today: date,
    days: list[date],
    comments: list[dict] | None,
    memory: list[dict],
    issues: list[dict] | None,
    root: Path | None = None,
    pulls: list[dict] | tuple | None = (),
) -> str:
    """The `Daily:` comment; `comments` or `issues` None when they could not be read. With ROOT,
    the decision lines of brief #2096, read from files, follow the unused lines. PULLS are the
    listing's pull requests (brief #2128), None when not read."""
    lines = [f"Daily: {today.isoformat()}"]
    if days and days[0] < today - timedelta(days=1):
        lines.append(f"Days listed: {', '.join(d.isoformat() for d in days)} (missed lists)")
    answers = steward_answers(comments) if comments is not None else None
    found = overrides(comments, answers) if comments is not None and answers is not None else None
    for day in (d.isoformat() for d in days):
        mine = [a for a in answers if day_of(a) == day] if answers is not None else None
        lines.append(f"Answers ({day}): {'unknown' if mine is None else len(mine)}")
        lines += [
            f"- {a['qid']} {a['answer']} (comment {a['id']} on #{a['number']}; evidence: "
            f"{a['evidence']})" + (f"; {TWO_WAY_MARK.format(a['qid'])}" if a["two_way"] else "")
            for a in mine or []
        ]
        lines.append(f"Passes ({day}):")
        for item in memory:
            if day_of(item) == day and (m := ENDED.match(first(item["body"]))):
                lines.append(
                    f"- steward {m[1]}: calls {m[2] or 'not shown'}; tokens {m[3] or 'not shown'}"
                )
        cut = sum(
            1 for m in memory if day_of(m) == day and first(m["body"]).startswith("Shortened:")
        )
        lines.append(f"Replies shortened ({day}): {cut}")
        filed = None
        if issues is not None:
            filed = [
                i
                for i in issues
                if day_of(i) == day
                and WHO in (i.get("body") or "")
                and not OWNER_SAID.search(i.get("body") or "")
            ]
        lines.append(
            f"Filed without the owner's word ({day}): {'unknown' if filed is None else len(filed)}"
        )
        for i in filed or []:
            prio = PRIORITY.search(i.get("body") or "")
            lines.append(f"- #{i['number']} priority {prio[1] if prio else 'not shown'}")
        asked = sum(
            1 for m in memory if day_of(m) == day and first(m["body"]).startswith("Owner question:")
        )
        done = sum(
            1 for m in memory if day_of(m) == day and first(m["body"]).startswith("Decision:")
        )
        lines.append(f"Owner questions ({day}): asked {asked}; answered {done}")
        over = [o for o in found if day_of(o) == day] if found is not None else None
        share = "unknown" if over is None or mine is None else f"{len(over)}/{len(mine)}"
        lines.append(f"Override share ({day}): {share}")
        lines += recurred_lines(comments, day, pulls)
        lines += ask_lines(comments, day)
    for cls in sorted(warned(memory, datetime.combine(today, datetime.min.time(), UTC))):
        lines.append(
            f"Warning: class {cls} overridden twice in seven days; it goes to the owner until a "
            "`Decision:` says otherwise"
        )
    lines += unused_lines(issues)
    if root is not None:
        lines += decision_lines(root, today)
    lines.append("Reads: since= (the cached readers of #1251 and #1262 are not used)")
    return "\n".join(lines) + f"\n\n{WHO}\n"


def read_all(gh, template: str, since: str) -> list[dict] | None:
    out, page = [], 1
    while True:
        items = gh("GET", template.format(owner="{owner}", repo="{repo}", since=since, page=page))
        if items is None:
            return None
        out += list(items)
        if len(items) < 100:
            return out
        page += 1


def post_daily(cache: dict, gh, now: datetime, root: Path | None = None) -> tuple[int, list[str]]:
    """Post the new `Override:` entries and today's `Daily:` on the memory issue of the cache."""
    from steward import Unreadable, post

    today = now.date()
    days = days_to_list(cache["comments"], today)
    if not days:
        return 0, [f"daily: already posted for {today.isoformat()}"]
    since = f"{(days[0] - WINDOW).isoformat()}T00:00:00Z"
    comments = read_all(gh, COMMENTS, since)
    listed = days[0] - timedelta(days=REPEAT_DAYS)  # brief #2128: the merged fixes, same call
    issues = read_all(gh, LISTED, f"{listed.isoformat()}T00:00:00Z")
    if issues is not None:  # brief #2098 answer 9 (Q-2098-2): a lesson's brief, with no new call
        cache["issues_read"] = {
            str(i["number"]): "not an issue" if "pull_request" in i else i.get("state", "")
            for i in issues
        }
    pulls = None if issues is None else [i for i in issues if "pull_request" in i]
    issues = None if issues is None else [i for i in issues if "pull_request" not in i]
    if comments is not None:
        read = [*cache["comments"], *comments]  # a rolled-over memory issue's entries too
        recorded = {m[1] for c in read if (m := OVERRIDE.match(first(c["body"])))}
        for item in overrides(comments, steward_answers(comments)):
            if item["qid"] not in recorded:
                recorded.add(item["qid"])
                post(
                    gh,
                    cache,
                    f"Override: {item['qid']} class {item['cls']}: owner comment {item['id']} "
                    f"changed steward answer {item['of']['id']}",
                )
    text = daily_text(today, days, comments, cache["comments"], issues, root=root, pulls=pulls)
    try:
        post(gh, cache, text.removesuffix(f"\n\n{WHO}\n"))
    except Unreadable:
        return 4, ["error: comments cannot be written"]
    return 0, [text.splitlines()[0]]


def recheck_bundle(question: dict) -> str:
    """Rule 13, ADR-0430's form: the question and the cited evidence only."""
    from steward_evidence import SOURCES

    lines = [
        f"Question: {question['id']} {question.get('text', '')}".rstrip(),
        "Evidence (read each place; state your own answer in one line):",
    ]
    for item in question.get("findings", []):
        src = SOURCES[item["source"] - 1] if item.get("source") in range(1, 6) else "unknown"
        lines.append(f"- {src} {item.get('place', '')} (rule: {item.get('rule', '')})")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    parser = argparse.ArgumentParser(prog="steward_daily.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("daily")
    sub.add_parser("bundle").add_argument("--question", type=Path, required=True)
    opts = parser.parse_args(argv)
    try:
        root = repo_root()
    except CheckError:
        print(OUTSIDE_PROJECT)
        return 3
    now = datetime.now(UTC)
    if opts.command == "bundle":
        print(recheck_bundle(json.loads(opts.question.read_text(encoding="utf-8"))))
        return 0
    from steward import (
        Unreadable,
        gh_api,
        load_cache,
        memory_issue,
        personal_append,
        personal_entries,
        save_cache,
    )

    if personal_table(root) is not None:
        memory = personal_entries(root)
        days = days_to_list(memory, now.date())
        if not days:
            print(f"daily: already posted for {now.date().isoformat()}")
            return 0
        text = daily_text(now.date(), days, None, memory, None, root=root)
        personal_append(root, text.removesuffix(f"\n\n{WHO}\n"))
        print(text)
        return 0
    cache = load_cache(root)
    try:
        if "issue" not in cache:
            memory_issue(gh_api, root, cache)
        code, lines = post_daily(cache, gh_api, now, root)
    except Unreadable as exc:
        print(f"error: {exc} cannot be read", file=sys.stderr)
        return 4
    save_cache(root, cache)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
