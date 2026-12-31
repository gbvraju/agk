# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""Fail when a protected path changes without an ADR in the same change set that names its class.

Brief #545 (ADR-0271): with the pull request body (`--body FILE`, or the file that `AGK_PR_BODY`
names), a change set that no ADR of its own covers also passes on one `Covered-by: ADR-nnnn` line
naming an ADR that is Accepted on the merge base, names every changed class, and has a
`Requirements:` entry that the body's `Advances:` line names. It never covers `constitution/`,
`.github/workflows/`, `config/reviewers.yaml`, the ruleset (`kit/templates/ruleset.json`) or
`.github/CODEOWNERS`. Messages name the rule or the class, never a value.

Brief #601 (ADR-0293): a `Covered-by:` ADR whose file still says `Proposed` counts as Accepted when
a SPEC-0021 rule 3a record of it on the merge base is verified by its Final comment among the
comments of `--comments FILE` (the workflow's `Record comments` step), or, without the option, of
the file `AGK_RECORD_COMMENTS` names (merge_cleared.py's after-merge run and prepush, amendment
122); without either, while such a record exists, the check fails closed and names the option.

Brief #924 (SPEC-0049 rule 13, ADR-0324): a change set that changes the `[caps]` table of
`agk.toml` against the merge base (added, removed or a value changed) also needs exactly one body
line `Caps-evidence: scorecard #<issue>:<YYYY-MM-DD> usage <S>/<M>/<L>`, each size
`<tokens P50>,<tokens P85>,<hours P50>,<hours P85>`; it is in addition to the ADR, never instead.
Only a table that sets numbers needs it: adding or removing a table holding `enabled = false`, or
removing the table so the kit's defaults apply, needs the ADR alone (amendment 316, brief #2459).

Brief #1189 (ADR-0505): a head that tracks a file under `.agk/workflow-proposals/` fails, whatever
ADR it carries, with `apply it with /agk:workflow-apply <pr>`, so a proposed workflow file never
reaches the default branch.

Brief #1600 (SPEC-0072 rule 7, ADR-0680): a change of a baseline file under
`config/agk-baseline/` that only lowers or removes lines is no protected change. A line that rises,
a new line, a new file or a deleted one fails naming the rule and the folder, never a file or a
count, unless an ADR of the change set names the file's path or the folder.
"""

from __future__ import annotations

import datetime
import os
import re
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from common import (
    REQ_ID,
    STATUS_LINE,
    CheckError,
    base_arg,
    base_context,
    changed_files,
    changed_lines,
    final_records,
    git,
    load_config,
    matches,
    read_list,
    repo_root,
    run,
    show,
    utf8_output,
)
from gates import baseline

NAME = "protected-changes"
LIST_PATH = "config/protected-paths.txt"
STATUS_ONLY_FILE = "docs/requirements.md"
COVERED_BY = "Covered-by:"
COVERED_FORM = re.compile(r"Covered-by: ADR-(\d{4})")
# Paths a `Covered-by:` line never covers: each needs an ADR in the same PR (ADR-0271).
OWN_ADR = (
    "constitution/",
    ".github/workflows/",
    "config/reviewers.yaml",
    "kit/templates/ruleset.json",
    ".github/CODEOWNERS",
)


PROPOSALS = ".agk/workflow-proposals/"  # a builder's proposed workflow files (ADR-0505)
PROPOSAL_RULE = (
    f"path class '{PROPOSALS}' is still on the head: a proposed workflow file never reaches the "
    "default branch; apply it with /agk:workflow-apply <pr>"
)


BASELINE_RULE = (
    "SPEC-0072 rule 7: a baseline line rose, was added or was removed without an ADR that names "
    f"it (path class: {baseline.CLASS})"
)


UNREADABLE_LIST = f"the protected path list cannot be read (path class {LIST_PATH.split('/')[0]}/)"


def project_list(root, ref: str | None = None) -> list[str]:
    """Brief #1829 answer 1: the project's own list, read from REF or the default branch, else
    the working tree, as `main` reads it; a CheckError naming the class when none can be read."""
    branch = load_config(root)["default_branch"]
    for rev in [r for r in (ref, f"origin/{branch}", branch) if r]:
        text = show(root, rev, LIST_PATH)
        if text is not None:
            return read_list(text)
    try:
        return read_list((root / LIST_PATH).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        raise CheckError(UNREADABLE_LIST) from None


def classes_met(root, paths: list[str], ref: str | None = None) -> list[str]:
    """Brief #1829: the classes a kit step's change of PATHS meets, as `main` counts them (the
    first list entry each path matches) and, for a baseline file, rule 7's folder."""
    entries, out = project_list(root, ref), []
    for path in paths:
        found = [e for e in entries if matches(path, e)][:1]
        found += [baseline.CLASS] if path.startswith(baseline.CLASS) else []
        out += [c for c in found if c not in out]
    return out


def step_classes(root, paths: list[str], ref: str | None = None) -> list[str]:
    """`classes_met` of PATHS, with a baseline file in an adopted project (`mode = "adopt"`),
    whose gates write one on the same branch (answer 1)."""
    adopt = load_config(root)["mode"] == "adopt"
    return classes_met(root, [*paths, *([baseline.CLASS] if adopt else [])], ref)


def backticked(classes: list[str]) -> str:
    return ", ".join(f"`{c}`" for c in classes) or "none"


def protected_line(root, paths: list[str]) -> str:
    """Brief #1829 answer 4: the line a kit step prints after writing PATHS, naming the classes
    of the project's list they meet, never a value."""
    try:
        classes = classes_met(root, paths)
    except CheckError as exc:
        return f"protected: not known: {exc}"
    return f"protected: {backticked(classes)} (name them in this change's ADR)"


def baseline_change(root, mb, path: str, status: str) -> str | None:
    """None for a path that is no baseline file; else "lower" when the change only lowers or
    removes lines, and "rise" for anything else (a new or deleted file is a rise)."""
    if not (path.startswith(baseline.CLASS) and path.endswith(".txt")):
        return None
    old = show(root, mb, path)
    if status != "M" or old is None or not (root / path).is_file():
        return "rise"
    before = baseline.parse(old)
    after = baseline.parse((root / path).read_text(encoding="utf-8"))
    return "rise" if any(n > before.get(p, 0) for p, n in after.items()) else "lower"


def baseline_problems(root, mb, changed: dict[str, str]) -> list[str]:
    """[] unless a baseline file rises and no ADR of the change set names it or the folder."""
    rises = [p for p, st in changed.items() if baseline_change(root, mb, p, st) == "rise"]
    adrs = [
        (root / p).read_text(encoding="utf-8")
        for p, st in sorted(changed.items())
        if is_adr(p, st) and (root / p).is_file()
    ]
    named = all(any(p in t or baseline.CLASS in t for t in adrs) for p in rises)
    return [] if named else [BASELINE_RULE]


def proposal_problems(root) -> list[str]:
    """[] unless the head tracks a file under the proposals folder (brief #1189, ADR-0505)."""
    tracked = git(root, "ls-files", "--", PROPOSALS).strip()
    return [PROPOSAL_RULE] if tracked else []


CONFIG = "agk.toml"
CAPS_EVIDENCE = "Caps-evidence:"
CAPS_RULE = "SPEC-0049 rule 13 (setting: caps)"
_TOKENS = r"(?:0|[1-9]\d*)"
_HOURS = r"(?:0|[1-9]\d*)(?:\.\d+)?"
_SIZE = rf"({_TOKENS}),({_TOKENS}),({_HOURS}),({_HOURS})"
CAPS_FORM = re.compile(
    rf"Caps-evidence: scorecard #[1-9]\d*:(\d{{4}}-\d{{2}}-\d{{2}}) usage {_SIZE}/{_SIZE}/{_SIZE}"
)
CAPS_SHAPE = (
    f"'{CAPS_EVIDENCE} scorecard #<issue>:<YYYY-MM-DD> usage <S>/<M>/<L>', each size "
    "'<tokens P50>,<tokens P85>,<hours P50>,<hours P85>' with P50 not above P85"
)


def caps_table(text: str | None) -> tuple[bool, object]:
    """(readable, the `[caps]` value or None) of one agk.toml text; no file reads as no table."""
    if text is None:
        return True, None
    try:
        return True, tomllib.loads(text).get("caps")
    except tomllib.TOMLDecodeError:
        return False, None


def caps_numbers(value: object) -> object:
    """The `[caps]` value with `enabled` left out: what rule 13's evidence is about."""
    if isinstance(value, dict):
        return {key: entry for key, entry in value.items() if key != "enabled"}
    return value


def caps_changed(root, mb, changed: dict[str, str]) -> bool:
    """Whether the change set sets `[caps]` numbers that differ from the merge base's; an
    unreadable new side counts, and a change that leaves no numbers (the off table or no table,
    so the defaults apply) does not (amendment 316 to rule 13)."""
    if CONFIG not in changed:
        return False
    path = root / CONFIG
    new = path.read_text(encoding="utf-8") if path.is_file() else None
    old_ok, old = caps_table(show(root, mb, CONFIG))
    new_ok, new_caps = caps_table(new)
    if not new_ok:
        return True
    numbers = caps_numbers(new_caps)
    if numbers is None or numbers == {}:
        return False
    return not old_ok or caps_numbers(old) != numbers


def caps_line_ok(line: str) -> bool:
    form = CAPS_FORM.fullmatch(line)
    if form is None:
        return False
    try:
        datetime.date.fromisoformat(form.group(1))
    except ValueError:
        return False
    nums = [float(x) for x in form.groups()[1:]]
    return all(nums[i] <= nums[i + 1] for i in range(0, len(nums), 2))


def caps_problems(root, mb, changed: dict[str, str], argv: list[str] | None) -> list[str]:
    """[] unless the `[caps]` table changes without exactly one well-formed line (rule 13)."""
    if not caps_changed(root, mb, changed):
        return []
    body = body_text(argv) or ""
    lines = [ln.rstrip() for ln in body.splitlines() if ln.startswith(CAPS_EVIDENCE)]
    if len(lines) != 1:
        return [
            f"{CAPS_RULE}: a change of the [caps] table needs exactly one '{CAPS_EVIDENCE}' "
            f"line, the body has {len(lines)}"
        ]
    if not caps_line_ok(lines[0]):
        return [f"{CAPS_RULE}: the '{CAPS_EVIDENCE}' line must be {CAPS_SHAPE}"]
    return []


def is_adr(path: str, status: str) -> bool:
    return (
        path.startswith("docs/adr/")
        and path.endswith(".md")
        and path != "docs/adr/TEMPLATE.md"
        and status in ("A", "M")
    )


def covering_adrs(root, mb, changed: dict[str, str], classes: list[str]) -> list[str]:
    """ADRs added or modified whose text names every changed class. An edit that decides nothing
    (Status only, or a stack record's removed mark: brief #2692, ADR-1094) covers nothing."""
    from check_adrs import decides_nothing  # noqa: PLC0415 - only a covered change needs it

    found = []
    for path, status in sorted(changed.items()):
        if not is_adr(path, status):
            continue
        if status == "M" and decides_nothing(root, mb, path):
            continue
        text = (root / path).read_text(encoding="utf-8")
        if all(entry in text for entry in classes):
            found.append(path)
    return found


def body_text(argv: list[str] | None) -> str | None:
    """The pull request body from `--body FILE` or the file `AGK_PR_BODY` names, else None."""
    args = list(sys.argv[1:] if argv is None else argv)
    path = None
    if "--body" in args:
        i = args.index("--body")
        if i + 1 >= len(args):
            raise CheckError("--body needs a value")
        path = args[i + 1]
    elif os.environ.get("AGK_PR_BODY"):
        path = os.environ["AGK_PR_BODY"]
    if path is None:
        return None
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise CheckError("cannot read the PR body file (option: --body or AGK_PR_BODY)") from exc


def first_field(text: str, label: str) -> str | None:
    for line in text.splitlines():
        if line.startswith(label):
            return line[len(label) :].strip()
    return None


def own_status(text: str) -> str | None:
    """The value of the ADR's own first `- Status:` line."""
    for line in text.splitlines():
        m = STATUS_LINE.match(line)
        if m:
            return m.group(1)
    return None


RECORD_COMMENTS = "AGK_RECORD_COMMENTS"  # the comments file without --comments (amendment 122)
NOT_ACCEPTED = f"the '{COVERED_BY}' ADR is not '- Status: Accepted' on the merge base"


def final_accept_problems(root, mb, number: str, comments_file: str | None) -> list[str]:
    """[] when a rule 3a record of ADR NUMBER in the merge base's history is verified by its Final
    comment in COMMENTS_FILE (brief #601, ADR-0293); else why the ADR does not count as Accepted.
    Without the file, while such a record exists, it fails closed and names the option. The
    readers are kit-only, so a project, which does not have them, keeps ADR-0271's rule."""
    try:
        import check_adrs  # noqa: PLC0415 - kit-only reader of the records
    except ImportError:
        return [NOT_ACCEPTED]
    if number not in final_records(root, mb):
        return [NOT_ACCEPTED]
    if comments_file is None:
        return [f"'{COVERED_BY}': {check_adrs.NO_COMMENTS}"]
    try:
        verified = check_adrs.verified_records(root, mb, check_adrs.read_comments(comments_file))
    except CheckError:
        return [NOT_ACCEPTED]
    return [] if number in verified else [NOT_ACCEPTED]


# The rules of the offline `Covered-by:` check (brief #2336, ADR-0967): each problem carries one,
# so the per-pull-request check keeps its messages and the drift audit names the rule.
RULE_FORM, RULE_OWN, RULE_FILE, RULE_DELETED = "form", "own-adr", "file", "deleted"
RULE_ACCEPTED, RULE_CLASS, RULE_REQUIREMENT = "accepted", "class", "requirement"


def covered_by_rule(
    root,
    base,
    text: str,
    changed: dict[str, str],
    classes: list[str],
    accepted,
    tie_required: bool = True,
) -> list[tuple[str, str, str | None]] | None:
    """Principle 1's `Covered-by:` line in TEXT (a pull request body or a commit message), judged
    offline at BASE (brief #2336, ADR-0967): None when TEXT has no such line; [] when it covers
    CLASSES; else (rule, message, class or None) for each problem. ACCEPTED(number) is the list of
    problems when the ADR's own status is not Accepted. The requirement tie needs an `Advances:`
    line of TEXT; without one it fails when TIE_REQUIRED, else it is not checked. Both
    `covered_by_problems` and `drift_audit.py` call it, so the two never disagree."""
    lines = [ln.strip() for ln in text.splitlines() if ln.startswith(COVERED_BY)]
    if not lines:
        return None
    if len(lines) != 1:
        return [
            (
                RULE_FORM,
                f"the body needs exactly one '{COVERED_BY}' line, it has {len(lines)}",
                None,
            )
        ]
    form = COVERED_FORM.fullmatch(lines[0])
    if not form:
        return [(RULE_FORM, f"the '{COVERED_BY}' line must be '{COVERED_BY} ADR-nnnn'", None)]
    problems: list[tuple[str, str, str | None]] = [
        (RULE_OWN, f"'{COVERED_BY}' never covers '{x}': it needs an ADR in the same PR", None)
        for x in OWN_ADR
        if any(matches(p, x) for p in changed)
    ]
    number = form.group(1)
    names = [
        n
        for n in git(root, "ls-tree", "--name-only", base, "docs/adr/").splitlines()
        if Path(n).name.startswith(f"{number}-") and n.endswith(".md")
    ]
    adr = show(root, base, names[0]) if len(names) == 1 else None
    if adr is None:
        message = f"the '{COVERED_BY}' ADR is not one file of docs/adr/ on the merge base"
        return [*problems, (RULE_FILE, message, None)]
    if changed.get(names[0]) == "D":
        message = f"the '{COVERED_BY}' ADR is deleted or renamed in the change set"
        problems.append((RULE_DELETED, message, None))
    if own_status(adr) != "Accepted":
        problems += [(RULE_ACCEPTED, m, None) for m in accepted(number)]
    for entry in classes:
        if f"`{entry}`" not in adr:
            message = (
                f"protected path class '{entry}' is not named in backticks "
                f"by the '{COVERED_BY}' ADR"
            )
            problems.append((RULE_CLASS, message, entry))
    advances = first_field(text, "Advances:")
    if advances is None and not tie_required:
        return problems
    reqs = set(REQ_ID.findall(first_field(adr, "- Requirements:") or ""))
    if not reqs & set(REQ_ID.findall(advances or "")):
        message = (
            f"no requirement of the '{COVERED_BY}' ADR's 'Requirements:' line is in 'Advances:'"
        )
        problems.append((RULE_REQUIREMENT, message, None))
    return problems


def covered_by_problems(
    root,
    mb,
    body: str | None,
    changed: dict[str, str],
    classes: list[str],
    comments_file: str | None = None,
) -> list[str] | None:
    """None when the body has no `Covered-by:` line; [] when it covers; else what is missing."""
    if body is None:
        return None
    found = covered_by_rule(
        root,
        mb,
        body,
        changed,
        classes,
        lambda number: final_accept_problems(root, mb, number, comments_file),
    )
    return None if found is None else [message for _, message, _ in found]


def comments_arg(argv: list[str] | None) -> str | None:
    """The file of `--comments FILE`: the Final comments of the base's records; without the
    option, the file that `AGK_RECORD_COMMENTS` names (the after-merge run of merge_cleared.py and
    prepush, amendment 122, brief #601); else None."""
    args = list(sys.argv[1:] if argv is None else argv)
    if "--comments" not in args:
        return os.environ.get(RECORD_COMMENTS) or None
    i = args.index("--comments")
    if i + 1 >= len(args):
        raise CheckError("--comments needs a value")
    return args[i + 1]


def pulls_arg(argv: list[str] | None) -> str | None:
    """The file of `--pulls FILE` (brief #1738), or None; a CheckError naming it when empty."""
    args = list(sys.argv[1:] if argv is None else argv)
    if "--pulls" not in args:
        return None
    i = args.index("--pulls")
    if i + 1 >= len(args):
        raise CheckError("--pulls needs a value")
    return args[i + 1]


def release_pull_request(
    root, mb, comments_file: str | None = None, body: str | None = None, pulls: str | None = None
) -> bool:
    """A valid release pull request of SPEC-0028 needs no ADR: it changes only the release files,
    and the release check passes, given the Final comments of COMMENTS_FILE (SPEC-0021 rule 3a;
    an unreadable file is no exemption). That check is kit-only, so a project, which does not
    have it, has no exemption. BODY and PULLS (`--pulls FILE`) let it verify the body's
    `Hand-merged:` lines (brief #1738, Q-1738-2); without them such a line is no exemption."""
    try:
        import check_adrs  # noqa: PLC0415 - kit-only reader of the comments
        import check_release  # noqa: PLC0415 - kit-only, absent from an installed copy
    except ImportError:
        return False
    try:
        comments = check_adrs.read_comments(comments_file)
    except CheckError:
        return False
    return check_release.valid_release(root, mb, comments, body, pulls)


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    root = repo_root()
    mb = base_context(root, NAME, base_arg(argv))
    if mb is None:
        return 0
    listing = show(root, mb, LIST_PATH)
    if listing is None:
        list_file = root / LIST_PATH
        if not list_file.is_file():
            raise CheckError(f"{LIST_PATH} is missing")
        listing = list_file.read_text(encoding="utf-8")
    entries = read_list(listing)
    changed = changed_files(root, mb)

    classes: list[str] = []
    for path, status in sorted(changed.items()):
        if baseline_change(root, mb, path, status) == "lower":
            continue  # a lowered baseline is no protected change (rule 7)
        for entry in entries:
            if not matches(path, entry):
                continue
            if path == STATUS_ONLY_FILE and status == "M":
                lines = changed_lines(root, mb, path)
                if lines and all(ln[1:].startswith("- Status:") for ln in lines):
                    break
            if entry not in classes:
                classes.append(entry)
            break

    always = caps_problems(root, mb, changed, argv) + proposal_problems(root)  # never covered
    always += baseline_problems(root, mb, changed)
    ok = None
    if not classes:
        ok = f"ok {NAME}"
    elif release_pull_request(root, mb, comments_arg(argv), body_text(argv), pulls_arg(argv)):
        ok = f"ok {NAME} (a release pull request)"
    elif covering_adrs(root, mb, changed, classes):
        ok = f"ok {NAME} (protected change covered by an ADR)"
    else:
        problems = covered_by_problems(
            root, mb, body_text(argv), changed, classes, comments_arg(argv)
        )
        if problems == []:
            ok = f"ok {NAME} (protected change covered by an Accepted ADR named in '{COVERED_BY}')"
    if ok is not None and not always:
        print(ok)
        return 0
    for problem in always:
        print(f"FAIL {NAME}: {problem}")
    if ok is not None:
        return 1
    for problem in problems or []:
        print(f"FAIL {NAME}: {problem}")
    for entry in classes:
        print(
            f"FAIL {NAME}: protected path class '{entry}' changed without an ADR that names it "
            "(added or modified, not a Status-only edit)"
        )
    return 1


if __name__ == "__main__":
    sys.exit(run(NAME, main))
