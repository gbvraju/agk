# ADR-0882: A skill's command lines are run against the scripts' parsers

- Status: Accepted
- Date: 2026-11-29
- Deciders: maintainers
- Related: SPEC-0059, ADR-0875, ADR-0872, REQ-037, brief #2130, brief #2094, brief #2097
- Requirements: REQ-037

Protected classes: `skills/`, `tests/kit/`

## Context

`skills/ground/SKILL.md` (brief #2094, ADR-0875) asked the owner with `steward_owner.py ask --qid Q-GROUND --file
PACKET.md`. Brief #2097 (ADR-0872) merged after it and made `ask` refuse an ask without `--packet`; the script also
refuses a Q id without a number and an ask without `--on` or `--target`. The skill's test checked only that the
steward's guard allows each line, never that the script accepts its arguments, so the step was broken unseen
(root cause `skill-lines-untested`).

## Decision

1. Step 4 of the grounding skill asks as the script takes it: `ask --qid Q-<grounding issue>-<n> --on <grounding pull
   request> --file ASK.md --packet PACKET.md`, the question in `ASK.md` and its decision packet in `PACKET.md`.
2. `tests/kit/test_ground_skill.py` takes each `steward_owner.py` line of the skill, replaces its placeholders with
   invented values from one table and runs `steward_owner.main` on it with a recorded `gh` double (no network):
   every line must parse (no usage error), and the ask must run to its post with an invented packet, with no refusal.
   A placeholder the table does not hold fails the test, naming it.
3. No setting is added; `review_mode`, `[kit] layout` and `[steward] auto_file` keep their meaning.

## Consequences

A later change of `steward_owner.py`'s form that the grounding skill does not follow turns the skill's test red in
the same pull request.

## Residual

Only the grounding skill's `steward_owner.py` lines are run (brief #2130 Q-1). The other skills' command lines, and
the grounding skill's lines of other scripts, are still checked by the guard's prefix alone; a later sweep may run
them the same way.
