# Proposed spec amendments 276 (SPEC-0059; REQ-072)

Date: 2026-12-01 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). It is
written for ADR-0937 (brief #2269), which stays `Proposed` for the maintainers' decision. The path is
`docs/specs/0059-a-steward-answers-what-the-evidence-settles-and-asks-the-owner-only-the-rest.md` (rule 11). Brief
#2269 reserves 275 and 276, so this one is 276. This file proposes the lines and does not edit the spec. They are
applied word for word on a person's `Approve: SPEC-0059`; no session posts that line. The owner's `Maintainer answer:
amendment 276 approved` is on brief #2269.

## Why

Rule 11 denies the steward every merge, so the setup form of SPEC-0039 rule 8 (amendment 275) needs its one named
exception here.

## Approach

Follows: rule 11's limits and its one day-zero exception (amendment 271).
Lasting because: the guard allows only the exact setup form, and a table test denies every other merge form.
Rejected: `merge_cleared.py` in any form for the steward (it would open every merge path)

## Items

1. **SPEC-0059 rule 11, the steward's limits.** After "a merge, `merge_cleared.py`, auto-merge" insert: "(except the
   setup form of SPEC-0039 rule 8's second exception, `merge_cleared.py --setup --pr <n> <sha>`, in solo mode with
   `[steward] run_setup` on, after the person's recorded yes)".
   Class: behaviour
