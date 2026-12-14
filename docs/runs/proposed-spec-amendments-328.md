# Proposed spec amendments 328 (SPEC-0066 rule 5; REQ-073)

Date: 2026-12-14 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Applied by
ADR-1029 (brief #2521), which stays `Proposed` for the maintainers' decision. The path:
`docs/specs/0066-plain-claude-opens-the-steward-and-every-session-the-kit-starts-names-its-role.md`. Brief #2521
reserved the number 328, and the owner approved it on the brief ("Maintainer answer: amendment 328 approved",
2026-12-14T20:16Z). The pull request applies the item to the spec word for word.

The sentence (brief #2521): "A cloud launcher job runs its own steps under a launcher guard, and every cloud job updates
its checkout with commands that do not depend on a `cd` that the shell does not keep, so the loop runs in its guarded
environments."

## What is on the default branch today

Read on main at the brief's base (04e355f1): `scripts/agk/cloud.py` places both launcher tasks in the `AGK conductor`
environment, whose conductor guard allows none of the launcher's steps but `conductor.py sweep`, and the launcher and
conductor templates run `cd <folder>` and then the checkout as separate commands, which a cloud shell does not keep, so
the guard judges the checkout in the shell's working folder and refuses it.

## Approach

Follows: SPEC-0066 rule 5 (a cloud task's role is its environment's `AGK_AGENT`, amendment 326) and SPEC-0064 rule 13
(the launcher is the supervisor in CI mode).
Lasting because: the launcher gets the one role it lacked, with an allow list of exactly its own steps, and the update
names its folder in each command, so nothing depends on shell state the runtime does not keep.
Rejected: the launcher in `AGK builder` (no role guard, so it could edit and push, `Q-B39-1`); widening the conductor's list (the conductor would gain the supervisor's claims)

## Items

1. **Rule 5, cloud roles, one sentence after "(amendment 326)".** "A cloud launcher task, the supervisor of SPEC-0064
   rule 13, runs in an environment that sets `AGK_AGENT=launcher`, whose guard allows only the launcher's own steps; a
   cloud job updates its clone with `git -C <folder>` forms, never with a `cd` that the cloud shell does not keep
   (amendment 328)."
   Class: behaviour

No other rule changes; SPEC-0064 rule 13 is within.
