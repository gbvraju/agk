# SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
# SPDX-License-Identifier: LicenseRef-AGK-Proprietary
# AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's
# written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
"""The steward's evidence rule, answer form, stage and triage (SPEC-0059 rules 2, 3, 4, 6, 7, 9, 12
and 19; brief #1321, ADR-0558).

Usage: python3 scripts/agk/steward_evidence.py stage [--date YYYY-MM-DD]
       python3 scripts/agk/steward_evidence.py settle --question FILE [--stage STAGE]
       python3 scripts/agk/steward_evidence.py answer --question FILE --number N [--recheck FILE]
       python3 scripts/agk/steward_evidence.py triage --finding FILE
       python3 scripts/agk/steward_evidence.py skill --step STEP
       python3 scripts/agk/steward_evidence.py root-cause --brief FILE [--redesign FILE]
                                              [--date YYYY-MM-DD] [--triage TRIAGE]

The steward reads the sources; this script applies the rule to what it read. A question file is
JSON: `id` (Q-...), `class` (one of CLASSES), optional `changes` (of scope, date, cost, signoff),
`reverses` (true when the answer reverses an owner decision), `findings` (each `source` 1 to 5 of
rule 3's order, `answer`, `place`, `rule`) and `ranking` (`source` and `place` of an earlier
decision that ranks disagreeing sources). `stage` prints the stage in the owner's words, read from
the files and one GET of the open `agk-conductor` issue (never in personal mode). `settle` prints
the `Answer:` comment (exit 0) or `owner: <reason>` with the recommendation and any `Gap:` to record
(exit 3); `answer` posts that one comment on issue or pull request N, and nothing when the question
goes to the owner. A requirement answer is posted only when the fresh reviewer's answer
(`--recheck`, JSON `answer`; build (d), ADR-0560) agrees; otherwise both go to the owner, as does a
class the owner overrode twice in seven days (`steward_daily.py`). `triage` judges one finding
(JSON: `id`, `triage`, `why`, `text`, optional `cause` and `reproduced`): exit 0 with `file`,
`draft` or `ask` and its `Triage:` entry, 2 when refused, naming the setting or list, never the
value. `skill` prints the step's skill from the agent file's table, or `no skill:` and one kit brief
to file (exit 3). `root-cause` (brief #2095, ADR-0870) prints the owner's decision packet of a
redesign (exit 3): the cause, the stage, the release (the earliest open milestone dated on or
after the day), the recommendation by stage, the cost, reversibility and impact; `no packet`,
`recurrence: #n` or `kit defect:` otherwise (exit 0). Exit 4: GitHub unread.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import UTC, date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # isolated mode (-I) leaves it off

from common import (  # noqa: E402
    OUTSIDE_PROJECT,
    CheckError,
    personal_table,
    read_list,
    repo_root,
    utf8_output,
)

SOURCES = (
    "owner decision",
    "Approved spec or requirement",
    "signed-off prototype",
    "source document",
    "AGK rule or code",
)
OWNER_CLASSES = frozenset({"business", "scope", "date", "cost", "signoff"})
# brief #2097 (ADR-0872): the one-way and two-way doors, fixed in code; the policy only narrows
# TWO_WAY, and `technical` is answered from evidence without it (SPEC-0059 rule 3)
ONE_WAY = OWNER_CLASSES | {"approval", "protected", "policy", "redesign", "reverses"}
TWO_WAY = frozenset({"technical", "wording", "order", "default"})
POLICY_CLASSES = TWO_WAY - {"technical"}
DOORS = "config/decision-doors.txt"  # read by steward_owner.decision_doors
CLASSES = OWNER_CLASSES | TWO_WAY | {"requirement"}
STAGES = (
    "start",
    "vision and discovery",
    "scope",
    "prototype and design",
    "stack and technical design",
    "plan",
    "build",
)
# The pull request each stage before `build` is in with `[plan] stage_pulls = "stage"` (brief #2021,
# ADR-0836): four, each merged before the next starts; `build` has its own pull requests.
STAGE_PULLS = {
    "start": "discovery",
    "vision and discovery": "discovery",
    "scope": "discovery",
    "prototype and design": "design",
    "stack and technical design": "technical design",
    "plan": "plan",
    "build": None,
}
TRIAGES = ("kit brief", "kit correction", "kit question", "project brief", "owner question")
MODES = re.compile(r"^Modes: github \S.*; local \S.*; personal \S", re.M)
OWNER_LINE = re.compile(r'^Owner said \(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?Z\): ".+"', re.M)
PRIORITY = re.compile(r"^Priority: ([0-3])\s*$", re.M)
CONDUCTOR = "repos/{owner}/{repo}/issues?labels=agk-conductor&state=open&per_page=1"
AGENT = Path(".claude") / "agents" / "steward.md"
WHO = "Who: AGK steward"


def building(stage: str) -> bool:
    return stage == "build"


def stage_of(root: Path, today: date, conductor_open: bool) -> str:
    """Rule 2, Q-S0059-10: the newest stage whose record is on disk; build once a conductor runs."""
    from front_door import phase_of

    exists = lambda rel: (root / rel).is_file()  # noqa: E731
    if conductor_open:
        return "build"
    if exists("docs/plan/milestones.md") or exists("docs/plan/scope-lock.md"):
        return "plan"
    if any((root / "docs" / "adr").glob("*-stack-options.md")):
        return "stack and technical design"
    names = sorted(p.stem for p in (root / "docs" / "discovery").glob("*.md"))
    if any(phase_of(root, n, today).startswith(("phase 4", "phase 5")) for n in names):
        return "prototype and design"
    if exists("docs/plan/scope.md"):
        return "scope"
    return "vision and discovery" if names else "start"


def checked(question: object) -> dict:
    """The question file's fields, refused naming the field, never the value."""
    if not isinstance(question, dict) or not re.fullmatch(r"Q-[\w-]+", str(question.get("id"))):
        raise CheckError("the question is refused (field: id)")
    if question.get("class") not in CLASSES:
        raise CheckError("the question is refused (field: class)")
    for item in question.get("findings", []):
        if not (
            isinstance(item, dict) and item.get("source") in range(1, 6) and item.get("answer")
        ):
            raise CheckError("the question is refused (field: findings)")
    return question


def one_line(text: object) -> str:
    return " ".join(str(text).split())


def settle(
    question: dict,
    stage: str,
    recheck: dict | None = None,
    warned: frozenset | set = frozenset(),
    doors: tuple = (frozenset(), False),
) -> dict:
    """Rule 3: the first source that answers wins; its negative cases and authority by stage.
    DOORS is `steward_owner.decision_doors`: a policy class is the steward's only when it names
    it (brief #2097 answer 4)."""
    question = checked(question)
    qid, cls, findings = question["id"], question["class"], question.get("findings", [])
    findings = sorted(findings, key=lambda f: f["source"])
    answers = {one_line(f["answer"]) for f in findings}
    out = {"to": "owner", "line": None, "recommendation": None, "evidence": None, "gap": False}
    out["class"], out["qid"] = cls, qid
    ranking = question.get("ranking")
    if len(answers) > 1 and isinstance(ranking, dict):
        findings = [f for f in findings if f["source"] == ranking.get("source")]
    win = findings[0] if findings and len({one_line(f["answer"]) for f in findings}) == 1 else None
    if win:
        place = f"{SOURCES[win['source'] - 1]} {one_line(win.get('place', ''))}"
        if len(answers) > 1:
            place += f"; ranking {one_line((ranking or {}).get('place', ''))}"
        out["evidence"] = place
        out["recommendation"] = one_line(win["answer"])
    requirement = cls == "requirement" or (win is not None and win["source"] in (2, 3, 4))
    if cls in OWNER_CLASSES or set(question.get("changes", [])) & OWNER_CLASSES:
        reason = "it changes scope, a date, a cost or what the customer signs off"
    elif question.get("reverses"):
        reason = "it reverses an earlier owner decision"
    elif cls in POLICY_CLASSES and doors[1]:
        reason = f"the decision policy is refused (setting: {DOORS})"
    elif cls in POLICY_CLASSES and cls not in doors[0]:
        reason = f"the decision policy does not name this class two-way (setting: {DOORS})"
    elif cls in warned:
        reason = "the owner overrode this class twice in seven days (rule 3)"
    elif building(stage) and cls == "requirement" and not any(f["source"] < 5 for f in findings):
        reason, out["gap"] = "a planning gap: nothing the plan decided names it", True
        out["record"] = f"Gap: {qid} {reason} (stage: {stage})"
    elif win is None:
        reason = "sources disagree with no ranking" if answers else "no source answers it"
    elif requirement and not building(stage):
        reason = "a requirement question in planning goes to the owner"
    elif requirement and not (second := (recheck or {}).get("answer")):
        reason = "a requirement answer needs the fresh re-check (rule 13)"
    elif requirement and norm(second) != norm(win["answer"]):
        reason = (
            f"the re-check disagrees: steward {one_line(win['answer'])}; "
            f"re-check {one_line(second)}"
        )
    else:
        out["to"], reason = "answer", f"settled by source {win['source']} of rule 3"
        out["line"] = (
            f"Answer: {qid} {out['recommendation']} (evidence: {place}; "
            f"rule: {one_line(win.get('rule', ''))})"
        )
    out["reason"] = reason
    return out


def norm(text: object) -> str:
    return one_line(text).casefold().rstrip(".")


def answer_body(found: dict) -> str:
    undo = ""
    if found["class"] in TWO_WAY:  # brief #2097 answer 4: how the owner overrules it
        qid = found.get("qid") or "Q-<id>"
        how = f"overrule with Maintainer answer: {qid} <your answer>"
        undo = f"Undo: two-way {found['class']}: {how}\n"
    return f"{found['line']}\nClass: {found['class']}\n{undo}\n{WHO}\n"


def owner_lines(found: dict) -> list[str]:
    lines = [f"owner: {found['reason']}"]
    if found["recommendation"]:
        lines.append(f"recommendation: {found['recommendation']} (evidence: {found['evidence']})")
    return lines + ([f"record: {found['record']}"] if found["gap"] else [])


def conductor_open(root: Path, gh) -> bool:
    if personal_table(root) is not None:
        return False
    listed = gh("GET", CONDUCTOR)
    if listed is None:
        from steward import Unreadable

        raise Unreadable("issues")
    return bool(listed)


def answer(
    root: Path, question: dict, number: int, gh, today: date, recheck: dict | None = None
) -> tuple[int, list[str]]:
    """Rules 4, 13 and 18: one comment, only for a question the steward may answer."""
    from steward import load_cache
    from steward_daily import warned
    from steward_owner import decision_doors

    now = datetime.combine(today, datetime.min.time(), UTC)
    classes = warned(load_cache(root).get("comments", []), now)  # the start's cache: no call
    stage = stage_of(root, today, conductor_open(root, gh))
    found = settle(question, stage, recheck, classes, decision_doors(root))
    if found["to"] != "answer":
        return 3, owner_lines(found)
    posted = gh(
        "POST", f"repos/{{owner}}/{{repo}}/issues/{number}/comments", {"body": answer_body(found)}
    )
    return (
        (0, [found["line"]]) if posted is not None else (4, ["error: comments cannot be written"])
    )


def neutral(text: str, root: Path) -> str | None:
    """check_neutrality.py's list on a text: the token's number, never its value; fail closed."""
    try:
        tokens = [t.lower() for t in read_list((root / "config/neutrality.txt").read_text("utf-8"))]
    except (OSError, UnicodeDecodeError):
        return "config/neutrality.txt cannot be read"
    hits = [n for n, t in enumerate(tokens, 1) if t in text.lower()]
    return f"token #{hits[0]} of config/neutrality.txt" if hits else None


def triage(item: dict, root: Path) -> dict:
    """Rules 6, 7 and 12: one triage per finding, and a filing only when every check passes."""
    from check_brief import brief_result

    from config import steward_settings

    choice, text = item.get("triage"), str(item.get("text", ""))
    entry = f"Triage: {item.get('id')} {choice}: {one_line(item.get('why', ''))}"
    refused = lambda why: {"action": "refused", "lines": [f"refused: {why}"], "entry": None}  # noqa: E731
    if choice not in TRIAGES:
        return refused("not one triage of rule 6 (setting: the triage)")
    if choice == "owner question":
        return {"action": "ask", "lines": ["ask: the owner, in one plain sentence"], "entry": entry}
    if not MODES.search(text):
        return refused(
            "no `Modes: github <effect>; local <effect>; personal <effect>` line (rule 7)"
        )
    if item.get("cause") and not str(item.get("reproduced", "")).strip():
        return refused("the cause is not reproduced on the default branch (rule 7)")
    lines = [x.rstrip() for x in text.splitlines()]
    if (
        item.get("cause")
        and choice.endswith("brief")
        and not all(any(x.startswith(k) for x in lines) for k in ("Fix type:", "Root cause:"))
    ):  # brief #2095 answer 6
        return refused("a fix brief names its root cause (rule 7; setting: Root cause:)")
    kit = choice.startswith("kit")
    warnings: list[str] = []
    if choice.endswith("brief"):
        try:
            # brief #1813 answer 1: the study too, but a kit brief in a project has no kit tree
            whole = not kit or (root / "kit" / "manifest.json").is_file()
            problems, warnings = brief_result(text, root if whole else None)
        except CheckError as exc:
            problems, warnings = [str(exc)], []
        if problems:
            return refused(f"check_brief: {problems[0]}")
    if hit := neutral(text, root):
        return refused(f"check_neutrality: {hit}")
    warned = [f"warning: {w}" for w in warnings]
    priority = PRIORITY.search(text) if choice.endswith("brief") else None
    auto = steward_settings(root)["auto_file"]
    within = priority and auto is not False and int(priority[1]) <= auto
    if not within and not OWNER_LINE.search(text):
        return refused(
            "filing needs the owner's word above [steward] auto_file (setting: steward.auto_file)"
        )
    if kit and not (root / "kit" / "manifest.json").is_file():
        line = "draft: for the owner; nothing goes to the kit from a project before build (e)"
        return {"action": "draft", "lines": [line, *warned], "entry": entry}
    return {
        "action": "file",
        "lines": [f"file: {choice} (skill: `brief` or `issue`)", *warned],
        "entry": entry,
    }


MILESTONES = "repos/{owner}/{repo}/milestones?state=open&per_page=100"
EXPECTED = re.compile(r"^Expected: (\S.*)$", re.M)
REVERSIBLE = (
    "reversible: a parked brief is unparked by removing its Parked: line or label;"
    " the redesign removes the patch"
)


def release_of(root: Path, gh, today: date) -> str | None:
    """Answer 3: `<milestone> <date>` of the earliest open milestone dated on or after TODAY,
    among `[plan] active_milestones` when set; None when none is dated; `unknown` unread.
    In personal mode the `Target:` lines of `docs/plan/milestones.md`, with no GET."""
    from common import plan_settings

    active = plan_settings(root).get("active_milestones")
    if personal_table(root) is not None:
        from plan_intake import plan_milestones

        try:
            text = (root / "docs" / "plan" / "milestones.md").read_text("utf-8")
        except (OSError, UnicodeDecodeError):
            text = ""
        dated = [(m["target"], m["title"]) for m in plan_milestones(text) if m["target"]]
    else:
        listed = gh("GET", MILESTONES)
        if listed is None:
            return "unknown"
        dated = [
            (str(m["due_on"])[:10], str(m.get("title")))
            for m in listed
            if isinstance(m, dict) and m.get("due_on")
        ]
    dated = [d for d in dated if d[0] >= today.isoformat() and (not active or d[1] in active)]
    return f"{min(dated)[1]} {min(dated)[0]}" if dated else None


def recommend(stage: str, release: str | None) -> tuple[str, str]:
    """Answer 4 (Q-RC-2): before build or with no dated release, the redesign; in build with a
    dated release, the patch with the root-cause brief parked; milestones unread, the owner."""
    if release == "unknown":
        return "the owner decides", "the milestones cannot be read: redesign now or patch now"
    if not building(stage):
        return "redesign now", f"before go-live the redesign costs least (stage: {stage})"
    if release is None:
        return "redesign now", "no release is dated"
    milestone = release.rsplit(" ", 1)[0]
    return (
        f"patch now; root-cause brief parked until after {milestone}",
        f"a release is planned ({release}); the redesign follows it",
    )


def root_cause(
    root: Path, body: str, redesign: str | None, gh, today: date, briefs: list, choice=None
) -> tuple[int, list[str]]:
    """Answer 3: the packet of a redesign for the owner (exit 3), else one line (exit 0)."""
    from brief_study import fix_of, is_kit, open_causes

    kind, cause, _ = fix_of(body)
    kit = is_kit(root)
    if str(choice or "").startswith("kit") and not kit:
        return 0, ["kit defect: the cause is the kit's (steward_owner.py defect)"]
    if kind == "root":
        return 0, ["no packet: the root-cause fix fits one brief"]
    held = sorted(n for n, key in open_causes(briefs).items() if key == cause)
    if held:
        return 0, [f"recurrence: #{held[0]}: file the patch with Root-cause: #{held[0]}"]
    stage = stage_of(root, today, conductor_open(root, gh))
    release = release_of(root, gh, today)
    advice, why = recommend(stage, release)
    redesign = redesign if redesign is not None else body if kind == "redesign" else None
    patch = body if kind == "patch" else None
    cost = [
        f"{name} {m[1].strip() if (m := EXPECTED.search(text or '')) else 'not stated'}"
        for name, text in (("patch", patch), ("redesign", redesign))
    ]
    impact = (
        "impact: kit the kit's own scripts and rules; projects each project at its next kit update"
        if kit
        else "impact: this project only; the kit is unchanged"
    )
    return 3, [
        f"cause: {cause or 'not stated'}",
        "open root-cause brief: none",
        f"stage: {stage}",
        f"release: {release or 'none dated'}",
        f"recommend: {advice}",
        f"why: {why}",
        f"cost: {'; '.join(cost)}",
        REVERSIBLE,
        impact,
    ]


def agent_text(root: Path, env: dict | None = None) -> str:
    """The role file: the project's own, else in a clean project the plugin's (brief #1667,
    ADR-0694); neither is one refusal naming the path class; `kit_root.Refused` names a setting."""
    import kit_root

    places = [root / AGENT]
    if kit_root.layout(root) == "plugin":
        places.append(kit_root.plugin_root(root, env) / AGENT)
    for place in places:
        try:
            return place.read_text("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
    raise CheckError("the steward's role file cannot be read (path class: .claude/agents/)")


def pull_line(root: Path, stage: str) -> str:
    """Brief #2021 (ADR-0836): which pull request the stage is in, by `[plan] stage_pulls`."""
    from config import stage_pulls

    pull = STAGE_PULLS[stage]
    if pull is None:
        return "pull request: the build's own"
    if stage_pulls(root) == "step":
        return "pull request: one per step (plan.stage_pulls: step)"
    return f"pull request: {pull} (plan.stage_pulls: stage)"


def skills(root: Path, env: dict | None = None) -> dict[str, str]:
    """Rule 19: the stage-to-skill table of the agent file, the one copy."""
    rows = re.findall(r"^\| ([^|`][^|]*?) \| (`[^|]+?) \|$", agent_text(root, env), re.M)
    return {step: skill for step, skill in rows}


def skill_line(root: Path, step: str, env: dict | None = None) -> str:
    table = skills(root, env)
    found = table.get(step) or next((s for k, s in table.items() if step in k.split(" and ")), None)
    if found:
        return f"skill: {found}"
    return f"no skill: do `{step}` once by hand and triage one kit brief for the missing skill"


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    parser = argparse.ArgumentParser(
        prog="steward_evidence.py", description=__doc__.split("\n\n")[0]
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("stage").add_argument("--date")
    settle_p = sub.add_parser("settle")
    settle_p.add_argument("--question", type=Path, required=True)
    settle_p.add_argument("--stage", choices=STAGES)
    answer_p = sub.add_parser("answer")
    answer_p.add_argument("--question", type=Path, required=True)
    answer_p.add_argument("--number", type=int, required=True)
    answer_p.add_argument("--recheck", type=Path)
    sub.add_parser("triage").add_argument("--finding", type=Path, required=True)
    sub.add_parser("skill").add_argument("--step", required=True)
    cause_p = sub.add_parser("root-cause")
    cause_p.add_argument("--brief", type=Path, required=True)
    cause_p.add_argument("--redesign", type=Path)
    cause_p.add_argument("--date")
    cause_p.add_argument("--triage", choices=TRIAGES)
    opts = parser.parse_args(argv)
    from kit_root import Refused
    from steward import Unreadable, gh_api

    try:
        root = repo_root()
    except CheckError:
        print(OUTSIDE_PROJECT)
        return 3
    today = datetime.now(UTC).date()
    try:
        if opts.command == "skill":
            line = skill_line(root, opts.step)
            print(line)
            return 3 if line.startswith("no skill") else 0
        if opts.command == "stage":
            when = date.fromisoformat(opts.date) if opts.date else today
            stage = stage_of(root, when, conductor_open(root, gh_api))
            print(f"stage: {stage}\n{pull_line(root, stage)}")
            return 0
        if opts.command == "root-cause":
            from plan_names import cached_issues

            when = date.fromisoformat(opts.date) if opts.date else today
            redesign = opts.redesign.read_text("utf-8") if opts.redesign else None
            code, lines = root_cause(
                root, opts.brief.read_text("utf-8"), redesign, gh_api, when,
                cached_issues(root), opts.triage,
            )  # fmt: skip
            print("\n".join(lines))
            return code
        if opts.command == "triage":
            found = triage(json.loads(opts.finding.read_text(encoding="utf-8")), root)
            print(
                "\n".join(
                    found["lines"] + ([f"record: {found['entry']}"] if found["entry"] else [])
                )
            )
            return 2 if found["action"] == "refused" else 0
        question = json.loads(opts.question.read_text(encoding="utf-8"))
        if opts.command == "answer":
            recheck = json.loads(opts.recheck.read_text("utf-8")) if opts.recheck else None
            code, lines = answer(root, question, opts.number, gh_api, today, recheck)
            print("\n".join(lines))
            return code
        stage = opts.stage or stage_of(root, today, conductor_open(root, gh_api))
        from steward_owner import decision_doors

        found = settle(question, stage, doors=decision_doors(root))
        print(answer_body(found) if found["to"] == "answer" else "\n".join(owner_lines(found)))
        return 0 if found["to"] == "answer" else 3
    except Unreadable as exc:
        print(f"error: {exc} cannot be read", file=sys.stderr)
        return 4
    except (CheckError, OSError, ValueError, Refused) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
