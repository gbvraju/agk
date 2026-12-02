# Proposed spec amendments 285 (SPEC-0065; REQ-073)

Date: 2026-12-02 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0943 (brief #2277), which stays `Proposed` for the maintainers' decision. The spec is in `docs/specs/` under number
0065. Brief #2277 reserved the number 285, and the owner approved it on the brief ("Maintainer answer: amendment 285
approved", 2026-12-01T20:59Z). This file proposes the lines and does not edit the spec. A later pull request applies them
word for word.

The sentence (brief #2277): "After a new idea the steward goes straight to discovery and the vision, needing only Claude;
the repository and the kit come with the person's yes to the vision, in one setup change, and the machine setup waits
until the plan is approved and building is about to start."

## What is on the default branch today

Read on main at 0dbdad3 (2026-12-02): `scripts/agk/setup.py` `plan_lines` plans the machine and the project as one step,
and the first-run guide runs it whole right after the idea.

## Approach

Follows: rule 8's project part and rule 7's machine part, already separate steps of `setup.py`; `--part` only chooses
which the plan shows and asks.
Lasting because: each part is asked when it is first needed, and no `--part` keeps today's whole plan.
Rejected: a second command for the machine (two names for one setup)

## Items

1. **SPEC-0065 rules 2 and 8, setup in two parts.** The project part (rule 8's repository, kit and project settings)
   runs at the person's yes to the vision; the machine part (tools, WSL, the engine, the scheduler, the roles of rule
   14, a mobile project's device tools) runs once the plan is approved, before the first build; `setup.py plan --part
   project|machine` shows one part, and no `--part` shows both.
   Class: behaviour

No other rule changes; rules 7 and 10 are within.
