# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""config/reviewers.yaml: schema check and CODEOWNERS rendering (stdlib only).

Parses only the restricted YAML subset the file uses: `key: scalar`, top-level `classes:` and
`teams:` mappings, and one flow mapping per entry line,
e.g. `name: {paths: [a, b], approvers: [t]}`.
"""

from __future__ import annotations

import re
import sys
from datetime import datetime
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from common import (
    STATUS_LINE,
    WHO_FOOTER,
    WHO_LINE,
    CheckError,
    config_source,
    load_config,
    read_list,
    repo_root,
    review_mode,
    run,
    utf8_output,
    without_who,
)

NAME = "reviewers"
CONFIG = "config/reviewers.yaml"
PROTECTED_LIST = "config/protected-paths.txt"
CODEOWNERS = ".github/CODEOWNERS"
BLOCK_BEGIN = "# >>> agk\n"
BLOCK_END = "# <<< agk\n"
HANDLE_RE = re.compile(r"^@[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)?$")
NAME_RE = re.compile(r"^[a-z][a-z0-9_-]*$")
USER_RE = re.compile(r"^@?[A-Za-z0-9_.-]+$")
VERDICTS = "verdict_authors"
APPROVERS = "spec_approvers"
CONDUCTORS = "conductor_accounts"  # SPEC-0039 rule 3: the optional second account (brief #528)
APPROVE = re.compile(r"Approve: ([0-9a-f]{7,40}) (SPEC-\d{4})")
APPROVE_SHORT = re.compile(r"Approve: (SPEC-\d{4})")  # SPEC-0032 rule 5: pinned by the runs
APPROVE_ACCEPTANCE = re.compile(  # SPEC-0051 rule 6: the owner's yes on an acceptance record
    r"Approve: acceptance ([a-z0-9]+(?:-[a-z0-9]+)*) ([0-9a-f]{40})"
)
APPROVE_INVENTORY = re.compile(r"Approve: inventory ([0-9a-f]{40})")  # SPEC-0037 rule 3
# SPEC-0037 rule 9; a kit version v<n> or an imported version i<n> (amendment 161 item 4, ADR-0449)
APPROVE_DESIGN = re.compile(r"Approve: design ([vi][1-9]\d*) ([0-9a-f]{40})")
APPROVE_PLAN = re.compile(r"Approve: plan ([0-9a-f]{40})")  # SPEC-0043 rule 8 (brief #1078)
APPROVE_SCOPE = re.compile(r"Approve: scope (SC-[1-9]\d*) ([0-9a-f]{40})")  # rule 22 (brief #1095)
CONFIRMED = re.compile(r"Confirmed: ([0-9a-f]{40})")  # brief 277: the full head ID
CONFIRMED_VERDICT = re.compile(r"Verdict: (?:cleared|fix list|rejected) ([0-9a-f]{40})")
CONFIRMED_BY = re.compile(
    r"confirmed by @?([A-Za-z0-9_.-]+) in a session at \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ"
)
SHOWN = "Shown:"
# Brief #1691 (amendment 194 item 5, ADR-0704): the closing lines of an approval the solo steward
# posts on the person's recorded yes (`steward_owner.py approve`).
OWNER_QUOTE = re.compile(r'Owner said \(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?Z\): ".+"')
ASKED_QUOTE = re.compile(
    r'Asked \(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?Z\): ".+"(?: \S+)?(?: [0-9a-f]{40})?'
)
# Brief #2186 (ADR-0908): the `Asked` line of a chat yes names the ask's comment and the asked head.
CHAT_ASKED = re.compile(
    r'Asked \(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?Z\): ".+" \S+#issuecomment-\d+ ([0-9a-f]{40})'
)
OWNER_LIFT = re.compile(r"Owner lift: #(\d+) ([0-9a-f]{40})")  # brief #2186 answer 3
HEAD_ID = re.compile(r"\b[0-9a-f]{40}\b")
OWNER_WHO = "Who: ProductOwner"
SOLO_SETTING = "(setting: review_mode in agk.toml)"
PLACEHOLDER = "replace-me"  # the installed handle `@REPLACE-ME`: a login a stranger could own


class ReviewerError(CheckError):
    pass


def strip_comment(line: str) -> str:
    quote = ""
    for i, ch in enumerate(line):
        if quote:
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch == "#":
            return line[:i]
    return line


class Flow:
    """Recursive-descent parser for flow mappings, lists and scalars."""

    def __init__(self, text: str) -> None:
        self.s = text
        self.i = 0

    def ws(self) -> None:
        while self.i < len(self.s) and self.s[self.i] in " \t":
            self.i += 1

    def value(self):
        self.ws()
        if self.i >= len(self.s):
            raise ReviewerError("unexpected end of value")
        ch = self.s[self.i]
        if ch == "{":
            return self.mapping()
        if ch == "[":
            return self.sequence()
        return self.scalar()

    def mapping(self) -> dict:
        self.i += 1
        out: dict = {}
        self.ws()
        if self.s[self.i : self.i + 1] == "}":
            self.i += 1
            return out
        while True:
            key = self.scalar(stop=":")
            self.ws()
            if self.s[self.i : self.i + 1] != ":":
                raise ReviewerError("expected ':' in mapping")
            self.i += 1
            out[key] = self.value()
            self.ws()
            ch = self.s[self.i : self.i + 1]
            self.i += 1
            if ch == "}":
                return out
            if ch != ",":
                raise ReviewerError("expected ',' or '}' in mapping")

    def sequence(self) -> list:
        self.i += 1
        out: list = []
        self.ws()
        if self.s[self.i : self.i + 1] == "]":
            self.i += 1
            return out
        while True:
            out.append(self.value())
            self.ws()
            ch = self.s[self.i : self.i + 1]
            self.i += 1
            if ch == "]":
                return out
            if ch != ",":
                raise ReviewerError("expected ',' or ']' in list")

    def scalar(self, stop: str = "") -> str:
        self.ws()
        if self.i < len(self.s) and self.s[self.i] in "\"'":
            q = self.s[self.i]
            end = self.s.find(q, self.i + 1)
            if end < 0:
                raise ReviewerError("unterminated quote")
            val = self.s[self.i + 1 : end]
            self.i = end + 1
            return val
        start = self.i
        while self.i < len(self.s) and self.s[self.i] not in ",]}" + stop:
            self.i += 1
        val = self.s[start : self.i].strip()
        if not val:
            raise ReviewerError("empty value")
        return val


def top_list(key: str, text: str) -> list:
    """A top-level flow list (`verdict_authors`); the message names the key, never a value."""
    try:
        flow = Flow(text)
        value = flow.value()
        flow.ws()
        if flow.i != len(flow.s) or not isinstance(value, list):
            raise ReviewerError("trailing text")
    except (ReviewerError, IndexError):
        raise ReviewerError(f"{key} is not a valid list") from None
    return value


def authors_of(data: dict) -> list[str]:
    """The listed verdict authors, lower case without `@` (SPEC-0021 rule 5): the list, else the
    user handle of the team `maintainers`; a team handle (`@org/slug`) lists nobody, and the
    installed placeholder `@REPLACE-ME` is never listed."""
    listed = data.get(VERDICTS)
    if listed is None:
        team = (data.get("teams") or {}).get("maintainers")
        handle = team.get("github_team") if isinstance(team, dict) else None
        listed = [handle] if isinstance(handle, str) else []
    if not isinstance(listed, list) or not all(
        isinstance(a, str) and USER_RE.match(a) for a in listed
    ):
        return []
    names = [a.lstrip("@").lower() for a in listed]
    return [n for n in names if n != PLACEHOLDER]


def approvers_of(data: dict) -> list[str]:
    """The people who may approve a spec (SPEC-0032 rule 5), lower case without `@`: the list
    `spec_approvers` of user handles; absent, empty, a team handle or anything else lists nobody,
    and the installed placeholder `@REPLACE-ME` is never listed."""
    listed = data.get(APPROVERS)
    if not isinstance(listed, list) or not all(
        isinstance(a, str) and USER_RE.match(a) for a in listed
    ):
        return []
    names = [a.lstrip("@").lower() for a in listed]
    return [n for n in names if n != PLACEHOLDER]


def conductors_of(data: dict) -> list[str]:
    """The optional `conductor_accounts` (SPEC-0039 rule 3), lower case without `@`: absent or
    empty lists nobody (one account, the default). A value that is not a list of user handles, the
    placeholder `@REPLACE-ME` or an account also in `spec_approvers` is refused, naming the setting
    and never a value (Q-S0039-10)."""
    listed = data.get(CONDUCTORS)
    setting = f"(setting: {CONDUCTORS} in {CONFIG})"
    if listed is None:
        return []
    if not isinstance(listed, list) or not all(
        isinstance(a, str) and USER_RE.match(a) for a in listed
    ):
        raise ReviewerError(f"{CONDUCTORS} must be a list of user handles {setting}")
    names = [a.lstrip("@").lower() for a in listed]
    if PLACEHOLDER in names:
        raise ReviewerError(f"{CONDUCTORS} lists the installed placeholder {setting}")
    if set(names) & set(approvers_of(data)):
        raise ReviewerError(f"{CONDUCTORS} lists an account that is a spec approver {setting}")
    return names


def trusted_verdict_authors(data: dict, pull_author: str = "") -> list[str]:
    """The logins whose `Verdict:` counts in a merge path (brief #1709, ADR-0711): the
    `conductor_accounts` when set, else the listed verdict authors (`authors_of`) without the pull
    request's own author PULL_AUTHOR when two or more are listed (SPEC-0025 rule 4). Empty means
    nobody, never anyone; a bad `conductor_accounts` is refused as `conductors_of` refuses it."""
    conductors = conductors_of(data)
    if conductors:
        return conductors
    listed = authors_of(data)
    me = pull_author.lstrip("@").lower()
    if me and len(set(listed)) >= 2:
        return [a for a in listed if a != me]
    return listed


def spec_approvers(root) -> list[str]:
    """The listed spec approvers of the repository at `root`; unreadable means nobody."""
    try:
        return approvers_of(parse((root / CONFIG).read_text(encoding="utf-8")))
    except (OSError, UnicodeDecodeError, CheckError):
        return []


def login_of(item: dict) -> str:
    user = item.get("user")
    login = user.get("login") if isinstance(user, dict) else None
    return login.lower() if isinstance(login, str) else ""


def via_agent(item: dict, agent_apps: tuple[str, ...] | list[str]) -> bool:
    """True when GitHub records that the comment was posted through a listed agent app.

    The field `performed_via_github_app` is set by GitHub when an app posts; an agent that posts
    through the app can neither remove nor forge it (brief 242)."""
    app = item.get("performed_via_github_app")
    slug = app.get("slug") if isinstance(app, dict) else None
    return isinstance(slug, str) and slug.lower() in {a.lower() for a in agent_apps}


def chat_approvals(data) -> bool:
    """Brief #2229 answer 1 (ADR-0920): whether the agk.toml DATA lets the steward's chat post
    count, `[steward] approvals = "chat"` or the key absent (Q-2229-1); `"github"`, any other value
    or a malformed table reads as `"github"` (fails closed)."""
    table = data.get("steward", {}) if isinstance(data, dict) else None
    return isinstance(table, dict) and table.get("approvals", "chat") == "chat"


@lru_cache(maxsize=1)
def chat_here() -> bool:
    """`chat_approvals` of the repository of the working directory, read once, as `solo_here`;
    False when it cannot be read."""
    try:
        return chat_approvals(config_source(repo_root()))
    except Exception:  # noqa: BLE001 - an unreadable setting counts no steward approval
        return False


def owner_closing(body) -> bool:
    """BODY's last line, read as posted (CRLF as LF, the runtime's footer dropped), is exactly
    `Who: ProductOwner`: the relayed owner marker the approval readers trust (brief #2354)."""
    text = WHO_FOOTER.sub("", str(body or "").replace("\r\n", "\n")).rstrip()
    lines = text.splitlines()
    return bool(lines) and lines[-1].strip() == OWNER_WHO


def relayed_form(body) -> bool:
    """Brief #2354 answer 1 (ADR-0972): BODY is the relayed owner form, the one shape the shared
    relay guard refuses outside the steward's scripts: it closes `Who: ProductOwner`
    (`owner_closing`) or its first line opens `Owner lift:`. Shared with the readers so the guard
    and `chat_yes`, `as_posted` never disagree on the shape."""
    lines = str(body or "").replace("\r\n", "\n").strip().splitlines()
    return owner_closing(body) or (bool(lines) and lines[0].strip().startswith("Owner lift:"))


def chat_yes(item, solo: bool | None, people, chat: bool | None = None) -> bool:
    """Brief #2186 answer 2 (ADR-0908): ITEM is the solo steward's post of the person's recorded
    chat yes, which counts though GitHub marks it with an agent app. In solo mode (SOLO as the
    caller read it, else `solo_here`) with one person in PEOPLE, a comment by that person read by
    `as_posted` (`Owner said`, `Asked` and `Who: ProductOwner`), with one `Asked` line naming the
    ask's comment and a head, and whose first line names that head and no other. Any other
    app-marked comment counts for nothing, as before; team mode reads none. Brief #2229 (ADR-0920):
    none counts unless the person chose the chat (CHAT as the caller read it, else `chat_here`)."""
    if not (chat_here() if chat is None else chat):
        return False
    allowed = {str(a).lstrip("@").lower() for a in people}
    if not isinstance(item, dict) or len(allowed) != 1 or login_of(item) not in allowed:
        return False
    if not (solo_here() if solo is None else solo):
        return False
    posted = as_posted(item, True)
    if not owner_closing(item.get("body")) or posted is None or posted is item:
        return False
    lines = [x.strip() for x in str(posted.get("body") or "").splitlines()]
    asked = [m[1] for x in lines if (m := CHAT_ASKED.fullmatch(x))]
    named = set(HEAD_ID.findall(lines[0])) if lines else set()
    return len(asked) == 1 and named == {asked[0]}


def by_person(item, agent_apps, solo: bool | None, people) -> bool:
    """Not posted through an app of `agent_apps`, or the solo steward's chat yes (`chat_yes`)."""
    return not via_agent(item, agent_apps) or chat_yes(item, solo, people)


@lru_cache(maxsize=1)
def solo_here() -> bool:
    """True when the repository of the working directory has `review_mode = "solo"`, read once;
    False in team mode or when it cannot be read (fails closed; SPEC-0062 rule 15)."""
    try:
        return review_mode(repo_root()) == "solo"
    except Exception:  # noqa: BLE001 - an unreadable mode counts no steward approval
        return False


def as_posted(item, solo: bool | None = None):
    """ITEM read as posted, for the approval readers (brief #1691, ADR-0704): CRLF read as LF and
    the runtime's footer and the last `Who:` line dropped (`common.without_who`). None when it
    approves nothing: a `Who:` line other than `Who: ProductOwner` (any `Who: AGK…`), that line
    without both an `Owner said` and an `Asked` line, or that line outside solo mode (SPEC-0062
    rule 15: SOLO as the caller read it, else `solo_here`). A comment with no `Who:` line, the
    person's own typed one, is read as today; anything that is not a dict is passed through."""
    if not isinstance(item, dict):
        return item
    text = WHO_FOOTER.sub("", str(item.get("body") or "").replace("\r\n", "\n"))
    lines = text.rstrip().splitlines()
    if not lines or not WHO_LINE.fullmatch(lines[-1].strip()):
        return item
    body = without_who(text)
    while (shorter := without_who(body)) != body:  # two `Who:` lines: the last one is read
        body = shorter
    rest = [x.strip() for x in body.splitlines()]
    if not owner_closing(text) or not any(OWNER_QUOTE.fullmatch(x) for x in rest):
        return None
    if not any(ASKED_QUOTE.fullmatch(x) for x in rest):
        return None
    if not (solo_here() if solo is None else solo):
        return None
    return {**item, "body": body}


def as_posted_all(items: list[dict], solo: bool | None = None) -> list[dict]:
    """ITEMS read by `as_posted`, without those that approve nothing."""
    return [x for x in (as_posted(item, solo) for item in items) if x is not None]


def first_line(item: dict) -> str:
    lines = str(item.get("body") or "").splitlines()
    return lines[0].strip() if lines else ""


def moment(value) -> datetime | None:
    """A GitHub timestamp such as `2026-10-25T12:00:00Z`, else None."""
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def head_before_comment(runs: list[dict], comment: dict) -> str | None:
    """The `head_sha` of the latest `pull_request` run created before the comment, else None.

    Both times are set by GitHub when the event happens, so unlike a commit date they are not the
    author's to choose (SPEC-0032 rule 5, build (g); the verdict on 077895f)."""
    at = moment(comment.get("created_at"))
    best: tuple[datetime, str] | None = None
    for item in runs:
        if not isinstance(item, dict) or item.get("event") != "pull_request":
            continue
        made, sha = moment(item.get("created_at")), item.get("head_sha")
        if at and made and made < at and isinstance(sha, str) and sha:
            if best is None or made > best[0]:
                best = (made, sha)
    return best[1] if best else None


def specs_named_approved(comments: list[dict], approvers: list[str]) -> set[str]:
    """The specs a first line `Approve: [<sha> ]SPEC-<n>` of a comment by an account in APPROVERS
    names, at any sha (brief #797 answer 4): an approval was given, whichever text it pinned."""
    allowed = {a.lstrip("@").lower() for a in approvers}
    found = set()
    for item in comments:
        if login_of(item) not in allowed:
            continue
        line = first_line(item)
        match = APPROVE.fullmatch(line)
        short = APPROVE_SHORT.fullmatch(line)
        if match:
            found.add(match.group(2))
        elif short:
            found.add(short.group(1))
    return found


def approval_shas(
    comments: list[dict],
    reviews: list[dict],
    approvers: list[str],
    runs: list[dict] | None = None,
    flipped: tuple[str, ...] | set[str] = (),
    agent_apps: tuple[str, ...] | list[str] = (),
    solo: bool | None = None,
) -> dict[str, list[str]]:
    """spec -> the shas of the texts that a listed approver approved (SPEC-0032 rule 5).

    A first line `Approve: <sha> SPEC-<n>` of a comment or a review body approves the text at the
    sha. A first line `Approve: SPEC-<n>` of a comment approves the text at the `head_sha` of the
    latest `pull_request` run of `runs` created before the comment; with no such run it counts for
    nothing. A review in
    state `APPROVED` approves, at its own `commit_id`, the spec its first line `Approve: SPEC-<n>`
    names, else the one spec in `flipped` when there is exactly one. Any other account, line or
    form counts for nothing.

    Brief 242: a comment posted through an app of `agent_apps` never counts as a person's approval,
    with one account or several; a review record shows no app, so while `agent_apps` is not empty
    a review counts for nothing (Q-242-1)."""
    allowed = {a.lstrip("@").lower() for a in approvers}
    found: dict[str, list[str]] = {}

    def add(spec: str, sha: str | None) -> None:
        if sha:
            found.setdefault(spec, []).append(sha)

    for kind, items in (("comment", comments), ("review", reviews)):
        for raw in items:
            item = as_posted(raw, solo)
            if item is None or not isinstance(item, dict) or login_of(item) not in allowed:
                continue
            if agent_apps and kind == "review":
                continue
            if agent_apps and not by_person(raw, agent_apps, solo, allowed):
                continue
            line = first_line(item)
            long = APPROVE.fullmatch(line)
            if long:
                add(long.group(2), long.group(1))
                continue
            named = APPROVE_SHORT.fullmatch(line)
            if kind == "comment":
                if named:
                    add(named.group(1), head_before_comment(runs or [], item))
            elif item.get("state") == "APPROVED":
                commit = item.get("commit_id")
                only = next(iter(flipped)) if len(flipped) == 1 else None
                spec = named.group(1) if named else only
                if spec and isinstance(commit, str):
                    add(spec, commit)
    return found


def person_approvals(
    comments: list[dict],
    reviews: list[dict],
    approvers: list[str],
    flipped: tuple[str, ...] | set[str] = (),
    agent_apps: tuple[str, ...] | list[str] = (),
    solo: bool | None = None,
) -> set[str]:
    """The specs a listed approver approved in a comment or a review (SPEC-0032 rule 5)."""
    allowed = {a.lstrip("@").lower() for a in approvers}
    found = set(approval_shas(comments, reviews, approvers, [], flipped, agent_apps, solo))
    for item in as_posted_all(comments, solo):  # a short line is pinned later, by check_specs' runs
        named = APPROVE_SHORT.fullmatch(first_line(item))
        if named and login_of(item) in allowed and not via_agent(item, agent_apps):
            found.add(named.group(1))  # a short line names no head: never a chat yes
    return found


def confirmed_comments(
    comments: list[dict],
    agent_apps: tuple[str, ...] | list[str] = (),
    person: str | None = None,
    heads: set[str] | None = None,
    runs: list[dict] | None = None,
) -> list[dict]:
    """The comments with what each solo confirmation stands for added after them (brief 277).

    `person` is the one listed person of solo mode (`solo_person`); without one nothing is a
    confirmation, so team mode, and solo mode with nobody or more than one person listed, read none.
    A confirmation is a comment by that person whose lines are `Confirmed: <40-hex sha>`, then
    `Verdict: cleared|fix list|rejected <the same sha>`, then any lines (`Final:` lines, findings,
    `Approve: SPEC-nnnn`, `Approve: design|inventory|plan|scope`), then `Shown:` and exactly
    three lines (the summary the person was shown),
    and last `confirmed by <login> in a session at <YYYY-MM-DDTHH:MM:SSZ>`, where the login is the
    comment's author. The sha must be a head the reader names: one of `heads` when given (the
    router: the head, or the parent of a head that may be its Final commit), and, when `runs` is
    given, the head GitHub shows for the comment's time, by the rule of a team `Approve: SPEC-nnnn`
    line (`head_before_comment`). It adds, as the same author at the same time, one comment holding
    the verdict (its lines up to `Shown:`) and, for each `Approve: SPEC-nnnn` line, one comment
    `Approve: <sha> SPEC-nnnn`, and each `Approve: design|inventory|plan|scope` line that names the
    confirmed sha as its own comment (brief #459; `plan`, brief #1078; `scope`, brief #1095). A
    comment posted through an app of `agent_apps`, or of any other shape, adds nothing (answers 2,
    3 and 7; the verdicts on f58803a and 1ae4fd4). Only the person posts a confirmation; a session
    never does (session rule 29), but the solo steward on the person's recorded yes, whose body is
    read by `as_posted` and whose `Owner said` and `Asked` lines are not counted (brief #1691)."""
    if not person:
        return list(comments)
    found: list[dict] = []
    for item in comments:
        found.append(item)
        if not isinstance(item, dict) or not by_person(item, agent_apps, True, [person]):
            continue
        if login_of(item) != person.lstrip("@").lower():
            continue
        posted = as_posted(item, True)  # brief #1691: a person is named only in solo mode
        if posted is None:
            continue
        lines = [
            x
            for x in str(posted.get("body") or "").strip().splitlines()
            if not OWNER_QUOTE.fullmatch(x.strip()) and not ASKED_QUOTE.fullmatch(x.strip())
        ]
        if len(lines) < 7:
            continue
        sha = CONFIRMED.fullmatch(lines[0].strip())
        named = CONFIRMED_VERDICT.fullmatch(lines[1].strip())
        signed = CONFIRMED_BY.fullmatch(lines[-1].strip())
        if not sha or not named or not signed or named.group(1) != sha.group(1):
            continue
        if signed.group(1).lower() != login_of(item) or lines[-5].strip() != SHOWN:
            continue
        if any(not x.strip() for x in lines[-4:-1]) or SHOWN in (x.strip() for x in lines[1:-5]):
            continue
        if heads is not None and sha.group(1) not in heads:
            continue
        if runs is not None and head_before_comment(runs, item) != sha.group(1):
            continue
        verdict = lines[1:-5]
        found.append({**item, "body": "\n".join(verdict).strip() + "\n"})
        for line in verdict:
            approve = APPROVE_SHORT.fullmatch(line.strip())
            if approve:
                found.append({**item, "body": f"Approve: {sha.group(1)} {approve.group(1)}"})
            design = APPROVE_DESIGN.fullmatch(line.strip())
            inventory = APPROVE_INVENTORY.fullmatch(line.strip())
            plan = APPROVE_PLAN.fullmatch(line.strip())
            scope = APPROVE_SCOPE.fullmatch(line.strip())
            if (design and design[2] == sha[1]) or (inventory and inventory[1] == sha[1]):
                found.append({**item, "body": line.strip()})
            elif (plan and plan[1] == sha[1]) or (scope and scope[2] == sha[1]):
                found.append({**item, "body": line.strip()})
    return found


TERMINAL_BY = re.compile(  # SPEC-0041 rule 8: never `CONFIRMED_BY`, so neither reads the other
    r"confirmed by @?([A-Za-z0-9_.-]+) at a terminal at \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ"
)
TERMINAL_VERDICT = re.compile(r"Verdict: cleared ([0-9a-f]{40})")
RECORD = re.compile(r"Record: (SPEC-\d{4}|ADR-\d{4}|REQ-\d{3})")
TERMINAL_WORD = {"SPEC": "Approve", "ADR": "Accept", "REQ": "Confirm"}
SIDECAR_NO_COMMENTS = (  # Q-1502-1 answer (a): in a sidecar a status move is refused, never skipped
    "SPEC-0041 rule 15: no comments file; in a sidecar only a terminal confirmation sets it "
    "(option: --comments)"
)
SIDECAR_NO_BASE = (
    "SPEC-0041 rule 15: no base ref; in a sidecar a status change cannot go unchecked "
    "(option: --base)"
)
TERMINAL_LINES = 9  # Confirmed, Verdict, Record, the kind's line, Shown: and three, the signature


def terminal_confirmations(
    comments: list[dict], agent_apps: tuple[str, ...] | list[str], person: str | None
) -> list[dict]:
    """The comments with what each terminal confirmation stands for added after it (SPEC-0041
    rule 8, brief #1502). A terminal confirmation is a comment by PERSON, the one listed person,
    not posted through an app of `agent_apps`, of exactly these lines: `Confirmed: <C>` (40 hex),
    `Verdict: cleared <C>`, `Record: <id>`, then `Approve: SPEC-nnnn`, `Accept: ADR-nnnn` or
    `Confirm: REQ-nnn` naming the same id, `Shown:` and three lines, and last
    `confirmed by <login> at a terminal at <YYYY-MM-DDTHH:MM:SSZ>` with the comment's author. It
    adds, as the same author at the same time, `Approve: <C> SPEC-nnnn`, `Accept: <C> ADR-nnnn` or
    `Confirm: <C> REQ-nnn`. `confirmed_comments` is unchanged and reads none of these."""
    found: list[dict] = []
    for item in comments:
        found.append(item)
        if not person or not isinstance(item, dict) or via_agent(item, agent_apps):
            continue
        if login_of(item) != person.lstrip("@").lower():
            continue
        lines = [x.strip() for x in str(item.get("body") or "").strip().splitlines()]
        if len(lines) != TERMINAL_LINES or lines[4] != SHOWN or not all(lines[5:8]):
            continue
        sha, named = CONFIRMED.fullmatch(lines[0]), TERMINAL_VERDICT.fullmatch(lines[1])
        record, signed = RECORD.fullmatch(lines[2]), TERMINAL_BY.fullmatch(lines[8])
        if not sha or not named or not record or not signed or named[1] != sha[1]:
            continue
        rid = record[1]
        word = TERMINAL_WORD[rid.split("-")[0]]
        if lines[3] != f"{word}: {rid}" or signed[1].lower() != login_of(item):
            continue
        found.append({**item, "body": f"{word}: {sha[1]} {rid}"})
    return found


def terminal_shas(derived: list[dict], rid: str) -> list[str]:
    """The `<C>` of each derived line `<word>: <C> <rid>` among DERIVED (terminal_confirmations)."""
    word = TERMINAL_WORD[rid.split("-")[0]]
    line = re.compile(rf"{word}: ([0-9a-f]{{40}}) {re.escape(rid)}")
    return [m[1] for item in derived if (m := line.fullmatch(first_line(item)))]


def derived_only(comments: list[dict], agent_apps, person: str | None) -> list[dict]:
    """Only the lines `terminal_confirmations` derived: in a sidecar a plain comment approves
    nothing, whoever wrote it (brief #1502 answer 3: the readers accept only that confirmation)."""
    seen = {id(item) for item in comments}
    return [x for x in terminal_confirmations(comments, agent_apps, person) if id(x) not in seen]


def status_moved_only(old: str, new: str) -> bool:
    """NEW is OLD apart from the text of its first `- Status:` line (line endings count)."""
    before, after = old.splitlines(keepends=True), new.splitlines(keepends=True)
    if len(before) != len(after):
        return False
    first = next((i for i, a in enumerate(before) if STATUS_LINE.match(a.rstrip("\r\n"))), None)
    differ = [i for i, (a, b) in enumerate(zip(before, after, strict=True)) if a != b]
    if not differ or first is None:
        return not differ
    return differ == [first] and STATUS_LINE.match(after[first].rstrip("\r\n")) is not None


def design_approvals(
    items: list[dict],
    approvers: list[str],
    agent_apps: tuple[str, ...] | list[str] = (),
    solo: bool | None = None,
) -> set[tuple[str, str, str]]:
    """The (`inventory`, `-`, head) and (`design`, version, head) a listed approver gave by the
    first line `Approve: inventory <full head ID>` or `Approve: design v<n>|i<n> <full head ID>`,
    never through an app of `agent_apps` (SPEC-0037 rules 3 and 9). Pass
    `confirmed_comments` output so a solo confirmation counts too."""
    allowed = {a.lstrip("@").lower() for a in approvers}
    found: set[tuple[str, str, str]] = set()
    for item in items:
        if as_posted(item, solo) is None or login_of(item) not in allowed:
            continue
        if not by_person(item, agent_apps, solo, allowed):
            continue
        line = first_line(as_posted(item, solo))
        if named := APPROVE_INVENTORY.fullmatch(line):
            found.add(("inventory", "-", named[1]))
        elif named := APPROVE_DESIGN.fullmatch(line):
            found.add(("design", named[1], named[2]))
    return found


def plan_approvals(
    items: list[dict],
    approvers: list[str],
    agent_apps: tuple[str, ...] | list[str] = (),
    solo: bool | None = None,
) -> set[str]:
    """The full head IDs of a plan's pull request that a listed approver confirmed by the first
    line `Approve: plan <full head ID>`, never through an app of `agent_apps` (SPEC-0043 rule 8,
    the rules of a design sign-off). Pass `confirmed_comments` output so that, in solo mode, the
    line counts inside the person's whole `Confirmed:` comment too."""
    allowed = {a.lstrip("@").lower() for a in approvers}
    return {
        named[1]
        for item in items
        if (posted := as_posted(item, solo)) is not None and login_of(item) in allowed
        if by_person(item, agent_apps, solo, allowed)
        if (named := APPROVE_PLAN.fullmatch(first_line(posted)))
    }


def scope_approvals(
    items: list[dict],
    approvers: list[str],
    agent_apps: tuple[str, ...] | list[str] = (),
    solo: bool | None = None,
) -> set[tuple[str, str]]:
    """The (`SC-<n>`, full head ID) pairs a listed approver approved by the first line `Approve:
    scope SC-<n> <full head ID>`, never through an app of `agent_apps` (SPEC-0043 rule 22,
    `Q-S0043-7`, under the rules of rule 8). Pass `confirmed_comments` output so that, in solo
    mode, the line counts inside the person's whole `Confirmed:` comment too."""
    allowed = {a.lstrip("@").lower() for a in approvers}
    return {
        (named[1], named[2])
        for item in items
        if (posted := as_posted(item, solo)) is not None and login_of(item) in allowed
        if by_person(item, agent_apps, solo, allowed)
        if (named := APPROVE_SCOPE.fullmatch(first_line(posted)))
    }


def acceptance_heads(
    comments: list[dict],
    approvers: list[str],
    slug: str,
    agent_apps: tuple[str, ...] | list[str] = (),
    person: str | None = None,
    solo: bool = False,
) -> set[str]:
    """The full head IDs at which an account of `approvers` accepted the record `slug` (SPEC-0051
    rule 6). The first line `Approve: acceptance <slug> <full head ID>` of a comment counts, never
    one posted through an app of `agent_apps`. With `solo` the line counts inside a whole
    `Confirmed:` comment of `person`, naming the confirmed head, or as the first line of the solo
    steward's post of the person's recorded chat yes (`chat_yes`, whose `Asked` line names the
    same head; amendment 312 item 2, brief #2420, ADR-1005); without a person nothing does."""
    allowed = {a.lstrip("@").lower() for a in approvers}
    found: set[str] = set()
    if not solo:
        for item in comments:
            named = APPROVE_ACCEPTANCE.fullmatch(first_line(item))
            if named and named[1] == slug and login_of(item) in allowed:
                if not via_agent(item, agent_apps):
                    found.add(named[2])
        return found
    if not person:
        return found
    for item in comments:
        posted = as_posted(item, True)
        if not isinstance(posted, dict) or posted is item:
            continue
        named = APPROVE_ACCEPTANCE.fullmatch(first_line(posted))
        if named and named[1] == slug and chat_yes(item, True, approvers):
            found.add(named[2])
    own = {id(c) for c in comments}
    for item in confirmed_comments(comments, agent_apps, person):
        confirmed = CONFIRMED_VERDICT.fullmatch(first_line(item))
        if id(item) in own or not confirmed or login_of(item) not in allowed:
            continue
        for line in str(item.get("body")).splitlines():
            named = APPROVE_ACCEPTANCE.fullmatch(line.strip())
            if named and named[1] == slug and named[2] == confirmed[1]:
                found.add(named[2])
    return found


def solo_person(root) -> str | None:
    """The one listed person in solo mode (brief 277), else None: team mode, nobody listed or more
    than one person in `verdict_authors` and `spec_approvers` together."""
    if review_mode(root) != "solo":
        return None
    try:
        data = parse((root / CONFIG).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, CheckError):
        return None
    people = set(authors_of(data)) | set(approvers_of(data))
    return people.pop() if len(people) == 1 else None


def solo_problems(data: dict, mode: str) -> list[str]:
    """Solo mode needs exactly one person in `verdict_authors` and `spec_approvers` together
    (brief 277 answer 1 and its field note); the message names the setting, never a handle."""
    if mode != "solo":
        return []
    people = set(authors_of(data)) | set(approvers_of(data))
    if not people:
        return [
            f"solo mode needs one listed person in {VERDICTS}, and nobody is listed {SOLO_SETTING}"
        ]
    if len(people) > 1:
        return [
            f"solo mode allows one person in {VERDICTS} and {APPROVERS} together, and more than "
            f"one is listed: use team mode {SOLO_SETTING}"
        ]
    return []


def verdict_authors(root) -> list[str]:
    """The listed verdict authors of the repository at `root`; unreadable means nobody."""
    try:
        return authors_of(parse((root / CONFIG).read_text(encoding="utf-8")))
    except (OSError, UnicodeDecodeError, CheckError):
        return []


def parse(text: str) -> dict:
    data: dict = {}
    section: dict | None = None
    for raw in text.splitlines():
        line = strip_comment(raw).rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        body = line.strip()
        key, sep, rest = body.partition(":")
        if not sep:
            raise ReviewerError("line without ':'")
        rest = rest.strip()
        if indent == 0:
            if rest:
                if rest[0] == "[":
                    data[key] = top_list(key, rest)
                elif rest[0] == "{":
                    raise ReviewerError("top-level keys take scalar values")
                else:
                    data[key] = rest
                section = None
            else:
                section = data.setdefault(key, {})
        else:
            if section is None:
                raise ReviewerError("indented line outside a mapping")
            flow = Flow(rest)
            section[key] = flow.value()
            flow.ws()
            if flow.i != len(flow.s):
                raise ReviewerError("trailing text after value")
    return data


TOP_KEYS = ("version", "classes", "teams", VERDICTS, APPROVERS, CONDUCTORS)


def misplaced(data: dict) -> list[str]:
    """A top-level key indented under a mapping (brief #263 item 9: the pilot's `spec_approvers`
    under `teams:`). The parser reads it as a team or a class, whose own checks would then name the
    wrong cause; this names the key and the reason. Each found key is taken out of its mapping."""
    problems = []
    for section in ("classes", "teams"):
        mapping = data.get(section)
        if not isinstance(mapping, dict):
            continue
        for key in [k for k in mapping if k in TOP_KEYS]:
            del mapping[key]
            problems.append(
                f"{key} is indented under {section}: it is a top-level key, "
                "so write it at the start of its line"
            )
    return problems


def validate(data: dict, protected_list: str) -> list[str]:
    problems: list[str] = misplaced(data)
    if data.get("version") != "1":
        problems.append("version must be 1")
    classes = data.get("classes")
    teams = data.get("teams")
    if not isinstance(classes, dict) or not classes:
        problems.append("classes must be a non-empty mapping")
        classes = {}
    if not isinstance(teams, dict) or not teams:
        problems.append("teams must be a non-empty mapping")
        teams = {}
    for tname, team in teams.items():
        if not NAME_RE.match(tname):
            problems.append(f"team '{tname}': name must be lowercase letters, digits, - or _")
        handle = team.get("github_team") if isinstance(team, dict) else None
        if not isinstance(handle, str) or not HANDLE_RE.match(handle):
            problems.append(f"team '{tname}': github_team must be an @handle or @org/team")
    for cname, cls in classes.items():
        if not isinstance(cls, dict):
            problems.append(f"class '{cname}': must be a mapping")
            continue
        paths = cls.get("paths")
        if not isinstance(paths, list) or not paths or not all(isinstance(p, str) for p in paths):
            problems.append(f"class '{cname}': paths must be a non-empty list")
        approvers = cls.get("approvers")
        if not isinstance(approvers, list) or not approvers:
            problems.append(f"class '{cname}': approvers must be a non-empty list")
            continue
        for a in approvers:
            if a not in teams:
                problems.append(f"class '{cname}': approvers must name teams defined in 'teams'")
                break
    prot = classes.get("protected")
    if isinstance(prot, dict) and isinstance(prot.get("paths"), list):
        if sorted(prot["paths"]) != sorted(read_list(protected_list)):
            problems.append(f"class 'protected' differs from {PROTECTED_LIST}")
    elif "protected" not in classes:
        problems.append("class 'protected' is required")
    return problems


def author_problems(data: dict) -> list[str]:
    """SPEC-0021 rule 6: a list that is not user handles, or nobody listed; names the setting."""
    problems: list[str] = []
    listed = data.get(VERDICTS)
    if listed is not None and not (
        isinstance(listed, list) and all(isinstance(a, str) and USER_RE.match(a) for a in listed)
    ):
        problems.append(f"{VERDICTS} must be a list of user handles")
    if not authors_of(data):
        problems.append(f"no listed verdict author: set {VERDICTS} (SPEC-0021)")
    return problems


def extract_block(text: str) -> str:
    """The text between the agk markers of a project CODEOWNERS; the rest of the file is ignored."""
    if text.count(BLOCK_BEGIN) != 1 or text.count(BLOCK_END) != 1:
        raise CheckError(f"{CODEOWNERS} has a broken or duplicated agk block")
    start = text.index(BLOCK_BEGIN) + len(BLOCK_BEGIN)
    end = text.index(BLOCK_END)
    if end < start:
        raise CheckError(f"{CODEOWNERS} has a broken or duplicated agk block")
    return text[start:end]


def placeholder_only(line: str) -> bool:
    """A plain rule line (`path owner...`, not a comment) whose owners are all the installed
    placeholder `@REPLACE-ME` (brief #1223 answer 3)."""
    words = strip_owners_comment(line).split()
    return len(words) >= 2 and all(w.lstrip("@").lower() == PLACEHOLDER for w in words[1:])


def strip_owners_comment(line: str) -> str:
    """A CODEOWNERS line without its comment: `#` starts one at the line start or after a space."""
    if line.lstrip().startswith("#"):
        return ""
    return re.split(r"\s#", line, maxsplit=1)[0]


def drop_placeholder_lines(text: str) -> str:
    """The text without its placeholder-only rule lines; every other line is kept as it is."""
    return "".join(
        line for line in text.splitlines(keepends=True) if not placeholder_only(line.rstrip("\r\n"))
    )


def write_codeowners(root, rendered: str, adopt_mode: bool) -> str:
    """Write CODEOWNERS (in adopt mode only the marked block) and say what changed. In adopt mode
    the plain lines outside the block that name only the placeholder owner are removed, since they
    name an owner nobody holds and would own each path the block leaves out (brief #1223)."""
    path = root / CODEOWNERS
    existing = path.read_text(encoding="utf-8") if path.is_file() else None
    if not adopt_mode or existing is None:
        new, what = rendered, CODEOWNERS
    elif BLOCK_BEGIN in existing or BLOCK_END in existing:
        extract_block(existing)  # refuses a broken or duplicated block
        start = existing.index(BLOCK_BEGIN) + len(BLOCK_BEGIN)
        end = existing.index(BLOCK_END)
        before = drop_placeholder_lines(existing[: start - len(BLOCK_BEGIN)]) + BLOCK_BEGIN
        after = BLOCK_END + drop_placeholder_lines(existing[end + len(BLOCK_END) :])
        new, what = before + rendered + after, f"agk block of {CODEOWNERS}"
    else:
        existing_kept = drop_placeholder_lines(existing)
        sep = "" if existing_kept == "" or existing_kept.endswith("\n") else "\n"
        new = existing_kept + sep + BLOCK_BEGIN + rendered + BLOCK_END
        what = f"agk block of {CODEOWNERS}"
    if existing == new:
        return f"unchanged {what}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(new, encoding="utf-8")
    return f"wrote {what}"


def render_codeowners(data: dict) -> str:
    owned: dict[str, str] = {}
    for cls in data["classes"].values():
        owners = " ".join(data["teams"][a]["github_team"] for a in cls["approvers"])
        for path in cls["paths"]:
            owned[path] = owners  # a path in two classes: the later class wins
    entries = sorted(owned.items(), key=lambda e: (e[0].rstrip("/").count("/"), len(e[0])))
    lines = [
        "# Generated by scripts/agk/reviewers.py --codeowners from config/reviewers.yaml.",
        "# Later lines win: broad paths first, narrow paths last.",
    ]
    lines += [f"/{path} {owners}" for path, owners in entries]
    return "\n".join(lines) + "\n"


def approver_problems(data: dict) -> list[str]:
    """SPEC-0032 rule 5: a `spec_approvers` that is not a list of user handles; absent or empty is
    allowed (nobody may approve a spec), but a list of nothing but the installed placeholder is the
    step of the guide not yet done (brief #254); the message names the setting, never a handle."""
    listed = data.get(APPROVERS)
    if listed is not None and not (
        isinstance(listed, list) and all(isinstance(a, str) and USER_RE.match(a) for a in listed)
    ):
        return [f"{APPROVERS} must be a list of user handles"]
    if listed and not approvers_of(data):
        return [
            f"{APPROVERS} lists only the placeholder: "
            "put the handle of the person who approves specs there (SPEC-0032)"
        ]
    return []


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    argv = list(sys.argv[1:] if argv is None else argv)
    modes = (["--check"], ["--codeowners"], ["--codeowners", "--write"], ["--check-codeowners"])
    if argv not in modes:
        raise CheckError(
            "usage: reviewers.py --check | --codeowners [--write] | --check-codeowners"
        )
    write = "--write" in argv
    argv = [a for a in argv if a != "--write"]
    root = repo_root()
    try:
        data = parse((root / CONFIG).read_text(encoding="utf-8"))
        protected = (root / PROTECTED_LIST).read_text(encoding="utf-8")
    except OSError as exc:
        raise CheckError(f"cannot read {CONFIG} or {PROTECTED_LIST}") from exc
    problems = validate(data, protected)
    if argv[0] == "--check":
        problems += author_problems(data) + approver_problems(data)
        try:
            problems += solo_problems(data, review_mode(root))
        except CheckError as exc:
            problems.append(str(exc))
        for problem in problems:
            print(f"FAIL {NAME}: {problem}")
        if not problems:
            print(f"ok {NAME}")
        return 1 if problems else 0
    if problems:
        raise CheckError(f"{CONFIG} is invalid: {'; '.join(problems)}")
    rendered = render_codeowners(data)
    if argv[0] == "--codeowners":
        if write:
            print(write_codeowners(root, rendered, load_config(root)["mode"] == "adopt"))
        else:
            sys.stdout.write(rendered)
        return 0
    try:
        committed = (root / CODEOWNERS).read_text(encoding="utf-8")
    except OSError as exc:
        raise CheckError(f"{CODEOWNERS} is missing; render it with --codeowners") from exc
    if BLOCK_BEGIN in committed or BLOCK_END in committed:
        committed = extract_block(committed)
    if committed != rendered:
        raise CheckError(f"{CODEOWNERS} differs from the rendering of {CONFIG}; re-render it")
    print(f"ok {NAME} ({CODEOWNERS} matches)")
    return 0


if __name__ == "__main__":
    sys.exit(run(NAME, main))
