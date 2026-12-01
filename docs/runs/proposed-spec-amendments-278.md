# Proposed spec amendments 278 (SPEC-0073; REQ-080)

Date: 2026-12-01 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0941 (brief #2275), which stays `Proposed` for the maintainers' decision. The spec is in `docs/specs/` under number
0073. Brief #2275 reserved the number 278, and the owner approved it on the brief ("Maintainer answer: amendment 278
approved", 2026-12-01T20:49Z). This file proposes the lines and does not edit the spec. A later pull request applies them
word for word.

The sentence (brief #2275): "Discovery grills until the product is clear, not to a fixed count: it asks each fact open
and never records a guess as the person's answer, helps the person decide each choice with plain trade-offs, and the
vision keeps every stated answer in place unless the person moves it."

## What is on the default branch today

Read on main at 233bb4b (2026-12-01): `scripts/agk/grill.py` `BUDGET = {"light": 5, "standard": 12, "deep": 20}` ends
the grill once that many items are asked (only a regulated pack's critical items are printed past it), and `questions`
prints a `Recommended:` line for every item, facts included.

## Approach

Follows: the grill's own record of ADR-0802: the budget's figure stays, read as a checkpoint, and the facts are marked
in the playbook entry that already holds `depth` and `critical`.
Lasting because: the person, not a count, ends discovery, and no guess can be recorded as their fact by a check that
refuses it.
Rejected: raising the budgets (still a count that ends the grill whatever is unclear)

## Items

1. **SPEC-0073 rule 6, readiness.** Replace "or when the depth's question budget (rule 11) is spent" with "or when the
   person chooses to stop at the depth's checkpoint (rule 11), every item still unsettled then becoming a `D-<n>` open
   point".
   Class: behaviour
2. **SPEC-0073 rule 11, the depth table.** The cell "budget 5 / 12 / 20 questions" reads "checkpoint at 5 / 12 / 20
   questions".
   Class: behaviour
3. **SPEC-0073 rule 5, facts.** Rule 5 gains: "A grill item marked `ask = "fact"` is asked open and is never recorded
   by a yes to a recommendation; a recommendation is given only for an item marked `ask = "choice"`."
   Class: behaviour
4. **SPEC-0073 rule 14, the edge case.** "Over the budget: the grill stops, lists what it did not ask as open points and
   says so in one line" reads "At the checkpoint: the person chooses to go on or to stop; on stop, what was not asked is
   listed as open points in one line".
   Class: behaviour
5. **SPEC-0073 rule 16, the measured goal.** "at least half answered by the person's yes to a recommendation" reads "no
   fact item recorded by a yes to a recommendation".
   Class: behaviour

No other rule changes; rule 15 is within.
