# Proposed spec amendments 269 (SPEC-0065; REQ-072)

Date: 2026-11-30 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). It is
written for ADR-0930 (brief #2250), which stays `Proposed` for the maintainers' decision. The path is
`docs/specs/0065-one-command-sets-up-any-machine-as-a-ready-correctly-sized-ai-workforce.md` (rule 9). Amendments up to
268 are on the default branch and brief #2250 reserves 269, 270 and 271, so this one is 269. This file proposes the
lines and does not edit the spec. They are applied word for word on a person's `Approve: SPEC-0065`; no session posts
that line. The owner's `Maintainer answer: amendment 269 approved` is on brief #2250.

## Why

The settings change of rule 9 was saved, checked and pushed only by the person from printed commands, which a business user cannot run.

## Approach

Follows: rule 5's one yes to the plan, and rule 9's change on a new branch with the project's ADR, unchanged.
Lasting because: a test runs every printed settings line through the steward's guard.
Rejected: a second yes for the push (rule 5 asks for one)

## Items

1. **SPEC-0065 rule 9, who sends the change.** Replace "which the person commits, checks with `prepush.py --record` and
   pushes from the printed commands" with "which the steward commits, checks with `prepush.py --record` and pushes from
   the printed commands after the plan's one yes when `[steward] run_setup` is on (unset: on in solo mode, off in team
   mode), and the person otherwise".
   Class: behaviour
