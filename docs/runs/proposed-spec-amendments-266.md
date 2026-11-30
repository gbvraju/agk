# Proposed spec amendments 266 (SPEC-0059; REQ-053)

Date: 2026-11-30 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). It is
written for ADR-0927 (brief #2245), which stays `Proposed` for the maintainers' decision. The path is
`docs/specs/0059-a-steward-answers-what-the-evidence-settles-and-asks-the-owner-only-the-rest.md` (rule 11).
Amendments up to 265 are proposed or on the default branch, and no open brief or pull request reserves 266 but brief
#2245, so this one is 266. This file proposes the lines and does not edit the spec. They are applied word for word on
a person's `Approve: SPEC-0059`; no session posts that line. The owner's `Maintainer answer: amendment 266 approved`
is on brief #2245.

## Why

Amendment 265 lets a steward promote a found-bug issue in place; rule 11 lists the labels the steward's guard lets it
write, and `agk-brief` is there only through `file-brief`.

## Approach

Follows: rule 11's own form for `agk-brief`, written only by a command after rule 6's checks pass.
Lasting because: the guard keeps denying every direct label write; the command is the one route.
Rejected: letting the steward write `agk-brief` directly on any issue (the check would be skipped)

## Items

1. **SPEC-0059 rule 11, the steward's limits.** To the labels the guard lets the steward write, add: "and
   `agk-brief` on an open `found-bug` issue, only through `steward_owner.py promote` after `check_brief.py` passes."
   Class: behaviour
