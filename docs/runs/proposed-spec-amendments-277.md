# Proposed spec amendments 277 (SPEC-0059; REQ-073)

Date: 2026-12-02 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). It is
written for ADR-0940 (brief #2274), which stays `Proposed` for the maintainers' decision. The path is
`docs/specs/0059-a-steward-answers-what-the-evidence-settles-and-asks-the-owner-only-the-rest.md` (rule 11).
Amendments 275 and 276 are brief #2269's and brief #2274 reserves 277. This file proposes the lines and does not edit
the spec. They are applied word for word on a person's `Approve: SPEC-0059`; no session posts that line. The owner's
`Maintainer answer: amendment 277 approved` is on brief #2274.

## Why

When day zero's create made `origin` but its push was refused (a hidden email, a network drop), rule 11 denied the
retry as a push to the default branch, so the person typed it.

## Approach

Follows: rule 11's denial of a push to the default branch and its day-zero exception (amendment 271).
Lasting because: the guard allows only the exact form, read against the remote's branches and the local commit count.
Rejected: allowing any push to an empty repository (a second commit could carry unreviewed history)

## Items

1. **SPEC-0059 rule 11, the first push retried once.** After the day-zero exception of amendment 271, insert: "and,
   after that create, one `git push -u origin <default branch>` while `origin` has no branches and the local branch
   has exactly one commit, with `[steward] run_setup` on; every other push to the default branch is denied;".
   Class: behaviour
