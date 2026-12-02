# Proposed spec amendments 281 (SPEC-0059; REQ-072)

Date: 2026-12-02 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). It is
written for ADR-0942 (brief #2276), which stays `Proposed` for the maintainers' decision. The path is
`docs/specs/0059-a-steward-answers-what-the-evidence-settles-and-asks-the-owner-only-the-rest.md` (rule 11). Brief
#2276 reserves 280 and 281, so this one is 281. This file proposes the lines and does not edit the spec. They are
applied word for word on a person's `Approve: SPEC-0059`; no session posts that line. The owner's `Maintainer answer:
amendment 281 approved` is on brief #2276.

## Why

Rule 11 denies the steward every merge but the setup form, so the planning form of SPEC-0039 rule 8 (amendment 280)
and the steward's own push of a planning branch need their named place here.

## Approach

Follows: rule 11's limits and the setup form of amendment 276.
Lasting because: the guard allows only the exact planning form and a named-branch push, and a table test denies every
other merge form.
Rejected: `merge_cleared.py` in any form for the steward (it would open every merge path)

## Items

1. **SPEC-0059 rule 11, the steward's limits.** After the setup form of amendment 276 insert: "and the planning form
   of SPEC-0039 rule 8's third exception, `merge_cleared.py --planning --pr <n> <sha>`, in solo mode with `[steward]
   hands = \"steward\"` before the build stage, after the person's recorded yes; a push of its own named branch and a
   ready pull request for a planning change, never the default branch or `HEAD`".
   Class: behaviour
