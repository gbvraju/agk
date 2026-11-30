# Proposed spec amendments 270 (SPEC-0066; REQ-072)

Date: 2026-11-30 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). It is
written for ADR-0930 (brief #2250), which stays `Proposed` for the maintainers' decision. The path is
`docs/specs/0066-plain-claude-opens-the-steward-and-every-session-the-kit-starts-names-its-role.md` (rule 4). Amendments up to
268 are on the default branch and brief #2250 reserves 269, 270 and 271, so this one is 270. This file proposes the
lines and does not edit the spec. They are applied word for word on a person's `Approve: SPEC-0066`; no session posts
that line. The owner's `Maintainer answer: amendment 270 approved` is on brief #2250.

## Why

Outside a project the day-zero commands of rule 8 were shown for the person to run, one by one, which a business user cannot do.

## Approach

Follows: rule 4's change only on the person's yes, and rule 8's day zero, unchanged.
Lasting because: a test runs every printed day-zero line through the steward's guard in its stated state.
Rejected: a yes per command (the one yes covers the steps)

## Items

1. **SPEC-0066 rule 4, outside a project.** After "every change (an `init`, an `adopt`, a clone) is the named skill run
   on the person's yes", insert: "and, with `[steward] run_setup` on, the day-zero commands of rule 8, which the steward
   runs itself after the person's one yes, each on the previous one's exit 0; the sign-ins stay the person's, in the
   browser".
   Class: behaviour
