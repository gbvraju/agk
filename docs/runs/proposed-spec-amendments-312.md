# Proposed spec amendments 312 (SPEC-0051; REQ-058)

Date: 2026-12-10 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-1005 (brief #2420), which stays `Proposed` for the maintainers' decision. The path:
`docs/specs/0051-a-product-is-accepted-against-its-goals-by-evidence.md` (rule 6). Brief #2420 applies it word for word, on the owner's
`Maintainer answer: amendment 312 approved`; no session posts it.

The sentence (brief #2420), quoted as data: "A builder writes a problem's acceptance record with the `accept` skill from `check_acceptance.py draft`, and the steward asks the owner the one plain question and, on a recorded yes in solo mode, posts `Approve: acceptance <slug> <head>`, which the check then counts."

## Approach

Follows: ADR-0908 and session rule 29's aside (the solo steward's post of a recorded chat yes counts for every other
approval), SPEC-0062 rule 13 and SPEC-0051 rules 3 and 6.
Lasting because: a solo project then has one approval path for every line, and an accepted record's yes is read once,
on the pull request that accepted it, not again on every later run.
Rejected: a second, acceptance-only confirmation for solo projects (two paths for one person's yes)

## Items

1. **SPEC-0051 rule 6, the check on later runs.** After "passes an `accepted` record only when a yes names a head at
   which the record equals its text apart from that line." insert "An `accepted` record whose text equals its text at
   the merge base with the default branch needs no yes in that run, since its yes was read when it was accepted; one
   that is new or changed against that base needs one (amendment 312)."
   Class: behaviour
2. **SPEC-0051 rule 6, the solo yes.** After "which a session prints and never posts (`Q-S0051-6`)." insert "In solo
   mode with one person, the steward's post of the person's recorded chat yes (session rule 29's aside, SPEC-0062 rule
   13) counts as that person's line, as it does for every other approval (amendment 312)."
   Class: behaviour

No other rule changes. Item 1's reader is built by the brief after #2420 (the accepted record in CI and on the default
branch); item 2's by brief #2420.

Applied: 2026-12-10, items 1 and 2 word for word to SPEC-0051 rule 6 by brief #2420 (ADR-1005), on "Maintainer
answer: amendment 312 approved" by the owner on brief #2420 (2026-12-10T10:49Z).
