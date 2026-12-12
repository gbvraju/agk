# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""PR body must carry `Advances: REQ-nnn` and a dated `Build-state row:` (file or stdin).

An optional `Behaviour:` line must be exactly `Behaviour: unchanged` (SPEC-0010 rule 18).

`--draft true` (the workflow passes the draft flag of the pull request) skips the check until
the pull request is marked ready for review (SPEC-0033 rule 2); any other value checks as before.

SPEC-0034 rule 9: `--issues FILE` is a saved copy of the repository's issues (a JSON list, as
`gh api repos/OWNER/REPO/issues` returns it); when it holds an issue labelled `agk-brief` (a pull
request does not count, and neither does the router's red-branch issue, `session.is_red`, brief
#263 answer 4) the body needs `Brief: #n`, or `Brief: none (design)` for a change of
`docs/design/`, or `Brief: none (spec)` for a change of `docs/specs/` or `docs/requirements.md`
(brief #273), each with at most `docs/adr/`, `docs/runs/proposed-spec-amendments-*.md` and
`docs/runs/decisions-log.md` beside it and no other path: the changed files are read with git
from the base (`AGK_BASE`, as the other checks) to the work tree, and a base that does not
resolve fails the form. A body
whose `Build-state row:` sets a requirement to `done` needs `Closes #n`. SPEC-0036 rule 1: every
body that is not a draft has exactly one line `Summary: <one sentence>` of 1 to 120 characters, and
the message says which case found (missing, repeated with the count, empty, or too long with its
length; brief #237). Brief #302 (ADR-0178): an optional line `Finishes: #n` says the pull request
is the last of brief #n, and is accepted only once and only beside `Brief: #n` naming the same
number. SPEC-0046 rule 7 (build (c)): a body with a `Fixes-failure: #<issue>` line carries it once
and the four fix record lines `Symptom:`, `Cause:`, `Reproduce:` and `Fixed-by:`, each exactly once,
of 1 to 300 characters and with no finding of the data guard's built-in detectors
(`guard.scan_text`); a body without it is checked as before. Brief #2162 (ADR-0895): the line never
names the body's `Brief: #n` or `Finishes: #n` but the router's red-branch issue of the saved copy
(`--issues`; with none it warns); the issue's kind is read only by the merge
(`merge_cleared.py`), never here (no network). Brief #2128 (ADR-0880): a body with the fix record
also carries one `Fix type:` and one `Root cause:` of ADR-0870's form; they fail from `[flow]
brief_study_fails_from` and are printed as `WARN` lines before it. Brief #2173 (ADR-0899): an
optional line `Corrections applied: <comment id>[, <comment id>]` names the brief corrections the
pull request applied, ids as digits, each once; its form only is checked here, and the merge
(`merge_cleared.py`) and `prepush.py --body` compare it with the brief's thread
(`unapplied_correction`). Messages name the rule, never a value or a word of the body. Files and
git only."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from common import (
    BEHAVIOUR_UNCHANGED,
    REQ_ID,
    CheckError,
    behaviour_lines,
    changed_files,
    finishes_problem,
    merge_base,
    repo_root,
    resolve_base,
    run,
    unread_cause,
    utf8_output,
)

NAME = "pr-body"
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
USAGE = "usage: check_pr_body.py [--draft VALUE] [--issues FILE] [FILE|-]"
LINK = re.compile(r"#\d+")
DONE = re.compile(r"\bREQ-\d{3}\s+done\b", re.IGNORECASE)
SUMMARY = "Summary:"
SUMMARY_MAX = 120
FIXES = "Fixes-failure:"
RECORD = ("Symptom:", "Cause:", "Reproduce:", "Fixed-by:")
RECORD_MAX = 300
NONE_FORMS = {
    "none (design)": ("docs/design/",),
    "none (spec)": ("docs/specs/", "docs/requirements.md"),
}
# Documents either form may also carry (the verdict on Q-273-1); never code.
NONE_SHARED = (
    "docs/adr/",
    "docs/runs/proposed-spec-amendments-*.md",
    "docs/runs/decisions-log.md",
    "docs/runs/decisions/",
)
NONE_RULE = (
    "rule 9: 'Brief: none (design)' is for a change of docs/design/, and 'Brief: none (spec)' "
    "for a "
    "change of docs/specs/ or docs/requirements.md, each with at most docs/adr/, "
    "docs/runs/proposed-spec-amendments-*.md, docs/runs/decisions-log.md and docs/runs/decisions/ "
    "beside (path classes)"
)


def field(text: str, label: str) -> str | None:
    for line in text.splitlines():
        if line.startswith(label):
            return line[len(label) :].strip()
    return None


def has_brief(path: str) -> bool:
    """Whether the saved copy lists an `agk-brief` issue; an unreadable copy lists none.

    The router's red-branch issue (`session.is_red`) is not a brief for rule 9 (brief #263
    answer 4): while the default branch is red it is open with the label, and a project with no
    other brief would need a `Brief:` line that no body it prints carries."""
    from session import is_red  # here: session imports check_specs, which imports this module

    try:
        with open(path, encoding="utf-8") as fh:
            issues = json.load(fh)
    except (OSError, ValueError):
        return False
    return isinstance(issues, list) and any(
        isinstance(i, dict)
        and "pull_request" not in i
        and not is_red(i)
        and any(isinstance(x, dict) and x.get("name") == "agk-brief" for x in i.get("labels") or [])
        for i in issues
    )


def briefs_unread(path: str) -> str | None:
    """The cause when the saved copy is an `unread` record of `gh_get.py` (brief #2436, ADR-1011);
    a missing or unparsable copy keeps the reading of `has_brief`."""
    try:
        with open(path, encoding="utf-8") as fh:
            return unread_cause(json.load(fh))
    except (OSError, ValueError):
        return None


def path_in(path: str, entries: tuple[str, ...]) -> bool:
    """An entry ending `/` is a prefix, one with `*` a pattern within one folder, else a file."""
    for entry in entries:
        if entry.endswith("/") and path.startswith(entry):
            return True
        if "*" in entry and re.fullmatch("[^/]*".join(map(re.escape, entry.split("*"))), path):
            return True
        if path == entry:
            return True
    return False


def none_form_fits(form: str, changed: dict[str, str]) -> bool:
    """Whether a changed path is the form's own, and every other one is a shared document."""
    own = NONE_FORMS[form]
    return any(path_in(p, own) for p in changed) and all(
        path_in(p, own + NONE_SHARED) for p in changed
    )


def changed_now() -> dict[str, str] | None:
    """The changed files from the base to the work tree, or None when they cannot be read."""
    try:
        root = repo_root()
        base = resolve_base(root)
        return None if base is None else changed_files(root, merge_base(root, base))
    except CheckError:
        return None


def brief_problem(brief: str | None) -> str | None:
    if brief in NONE_FORMS:
        changed = changed_now()
        return None if changed is not None and none_form_fits(brief, changed) else NONE_RULE
    if brief is None or not re.fullmatch(LINK, brief):
        return "rule 9: 'Brief: #n' line is required (the repository has a brief)"
    return None


def summary_problem(summaries: list[str]) -> str | None:
    """What is wrong with the `Summary:` lines (SPEC-0036 rule 1): the case and a count, no text."""
    rule = "SPEC-0036 rule 1: "
    if not summaries:
        return rule + "the 'Summary:' line is missing"
    if len(summaries) > 1:
        return rule + f"there are {len(summaries)} 'Summary:' lines; exactly one is required"
    if not summaries[0]:
        return rule + "the 'Summary:' line is empty"
    if len(summaries[0]) > SUMMARY_MAX:
        return (
            rule
            + f"the text after 'Summary:' is {len(summaries[0])} characters; at most {SUMMARY_MAX}"
        )
    return None


def lines_of(text: str, label: str) -> list[str]:
    return [x[len(label) :].strip() for x in text.splitlines() if x.startswith(label)]


def fix_record_problems(text: str) -> list[str]:
    """SPEC-0046 rule 7: the fix record's shape; each message names the line, never its value."""
    fixes = lines_of(text, FIXES)
    if not fixes:
        return []
    from guard import scan_text  # here: only a body with a fix record needs the detectors

    rule = "SPEC-0046 rule 7: "
    problems = []
    if len(fixes) > 1:
        problems.append(rule + f"there are {len(fixes)} '{FIXES}' lines; exactly one is required")
    elif not re.fullmatch(LINK, fixes[0]):
        problems.append(rule + f"the '{FIXES}' line must name one issue as '#<issue>'")
    for label in RECORD:
        values = lines_of(text, label)
        if not values:
            problems.append(rule + f"the '{label}' line is missing")
        elif len(values) > 1:
            count = len(values)
            problems.append(rule + f"there are {count} '{label}' lines; repeated, one is required")
        elif not values[0]:
            problems.append(rule + f"the '{label}' line is empty")
        elif len(values[0]) > RECORD_MAX:
            problems.append(
                rule + f"the '{label}' line is too long: {len(values[0])} characters; "
                f"at most {RECORD_MAX}"
            )
        elif findings := scan_text(values[0]):
            problems.append(
                rule + f"the '{label}' line has {len(findings)} data guard finding(s) "
                f"({', '.join(sorted({f.kind for f in findings}))})"
            )
    return problems


FIX_BRIEF = (
    "SPEC-0046 rule 7: Fixes-failure names the brief; name the failure issue "
    "(setting: Fixes-failure:)"
)


def red_numbers(path: str | None) -> set[str] | None:
    """`#n` of each issue titled `The default branch is red` in the saved copy (`--issues`); None
    when no copy is given or it cannot be read."""
    from session import RED_TITLE  # here: session imports check_specs, which imports this module

    if not path:
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            issues = json.load(fh)
    except (OSError, ValueError):
        return None
    if not isinstance(issues, list):
        return None
    return {
        f"#{i.get('number')}"
        for i in issues
        if isinstance(i, dict) and "pull_request" not in i and i.get("title") == RED_TITLE
    }


def fix_brief_problem(text: str, issues: str | None) -> tuple[str | None, bool]:
    """Brief #2162 answer 1 (ADR-0895): (message, fails) when the one `Fixes-failure: #n` is the
    body's `Brief:` or `Finishes:`. The router's red-branch issue is both brief and failure issue
    (merge_cleared.red_fix, brief #610), so it passes; with no saved copy to tell, it warns."""
    fixes = lines_of(text, FIXES)
    if len(fixes) != 1 or fixes[0] not in {field(text, "Brief:"), field(text, "Finishes:")}:
        return None, False
    reds = red_numbers(issues)
    if reds is None:
        return FIX_BRIEF, False
    return (None, False) if fixes[0] in reds else (FIX_BRIEF, True)


APPLIED = "Corrections applied:"
APPLIED_BAD = (
    "SPEC-0059 rule 7: one 'Corrections applied:' line of comment ids as digits, each once, "
    "comma separated (setting: Corrections applied:)"
)
APPLIED_IDS = re.compile(r"\d+(?:, ?\d+)*")
STARTS = ("Started:", "taken:")


def applied_ids(text: str) -> list[str] | None:
    """Brief #2173 answer 1 (ADR-0899): the ids of the one whole `Corrections applied:` line, []
    with none; None when the line repeats, is empty, is not digits or repeats an id."""
    found = lines_of(text, APPLIED)
    if not found:
        return []
    if len(found) > 1 or not APPLIED_IDS.fullmatch(found[0]):
        return None
    ids = [i.strip() for i in found[0].split(",")]
    return ids if len(set(ids)) == len(ids) else None


def unapplied_correction(comments: list, text: str, authors: list[str] | None) -> int | None:
    """Brief #2173 answer 2 (SPEC-0059 rule 7): the id of the first `Correction:` on a brief's
    COMMENTS by a listed author in AUTHORS, newer than the first `Started:` or `taken:` comment
    (every one when there is none), that TEXT's `Corrections applied:` line does not name."""
    names = {a.lstrip("@").lower() for a in authors or []}
    done = set(applied_ids(text) or [])
    said = []
    for item in (c for c in comments if isinstance(c, dict)):
        lines = str(item.get("body") or "").strip().splitlines()
        user = item.get("user")
        who = str(user.get("login") or "") if isinstance(user, dict) else ""
        cid = item.get("id")
        if isinstance(cid, int) and not isinstance(cid, bool):
            said.append((cid, lines[0].strip() if lines else "", who))
    said.sort()
    floor = next((cid for cid, first, _ in said if first.startswith(STARTS)), -1)
    for cid, first, who in said:
        if first.startswith("Correction:") and cid > floor and who.lower() in names:
            if str(cid) not in done:
                return cid
    return None


def root_cause_record_problems(text: str) -> tuple[list[str], bool]:
    """Brief #2128 answer 1 (ADR-0880): a body with a fix record carries one `Fix type:` and one
    `Root cause:` of ADR-0870's form; (problems, enforced): they fail from `[flow]
    brief_study_fails_from` (today, UTC), else warn. Each names the line, never its value."""
    if not lines_of(text, FIXES):
        return [], False
    from datetime import UTC, datetime

    from brief_study import enforced, root_cause_line_problems  # session imports this module

    try:
        root = repo_root()
    except CheckError:
        root = None
    found = root_cause_line_problems(text.splitlines(), root or Path("."))
    rule = "SPEC-0046 rule 7: "
    problems = [rule + p.removeprefix("study: ") for p in found]
    today = datetime.now(UTC).date().isoformat()
    return problems, root is not None and bool(problems) and enforced(root, today)


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = list(sys.argv[1:] if argv is None else argv)
    options: dict[str, str] = {}
    while args[:1] in (["--draft"], ["--issues"]):
        if len(args) < 2:
            raise CheckError(USAGE)
        options[args[0]], args = args[1], args[2:]
    if options.get("--draft") == "true":
        print("skipped (draft pull request)")
        return 0
    if len(args) > 1:
        raise CheckError(USAGE)
    try:
        if not args or args[0] == "-":
            text = sys.stdin.buffer.read().decode("utf-8")
        else:
            with open(args[0], encoding="utf-8") as fh:
                text = fh.read()
    except OSError as exc:
        raise CheckError("cannot read the PR body file") from exc
    problems = []
    advances = field(text, "Advances:")
    if advances is None or not REQ_ID.search(advances):
        problems.append("'Advances:' line with at least one REQ-nnn is required")
    row = field(text, "Build-state row:")
    if not row or not DATE.search(row):
        problems.append("'Build-state row:' line with a YYYY-MM-DD date is required")
    summaries = [x[len(SUMMARY) :].strip() for x in text.splitlines() if x.startswith(SUMMARY)]
    if problem := summary_problem(summaries):
        problems.append(problem)
    if "--issues" in options and (cause := briefs_unread(options["--issues"])):
        problems.append(f"rule 9: the open briefs could not be read ({cause}); re-run governance")
    elif "--issues" in options and has_brief(options["--issues"]):
        if problem := brief_problem(field(text, "Brief:")):
            problems.append(problem)
    if row and DONE.search(row):
        closes = field(text, "Closes")
        if closes is None or not re.fullmatch(LINK, closes):
            problems.append("rule 9: 'Closes #n' line is required (a requirement is set to done)")
    if problem := finishes_problem(text):
        problems.append(problem)
    problems.extend(fix_record_problems(text))
    named, named_fails = fix_brief_problem(text, options.get("--issues"))
    if named and named_fails:
        problems.append(named)
    elif named:
        print(f"WARN {NAME}: {named}")
    if applied_ids(text) is None:
        problems.append(APPLIED_BAD)
    causes, fails = root_cause_record_problems(text)
    problems.extend(causes if fails else [])
    for warning in [] if fails else causes:
        print(f"WARN {NAME}: {warning}")
    if any(line != BEHAVIOUR_UNCHANGED for line in behaviour_lines(text)):
        problems.append("'Behaviour:' must be 'unchanged'")
    for problem in problems:
        print(f"FAIL {NAME}: {problem}")
    if not problems:
        print(f"ok {NAME}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(run(NAME, main))
