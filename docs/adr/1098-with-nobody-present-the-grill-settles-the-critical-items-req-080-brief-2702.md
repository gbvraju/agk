# ADR-1098: With nobody present the grill goes on for the open critical items only (REQ-080)

- Status: Proposed
- Date: 2027-01-01
- Deciders: maintainers (brief #2702, filed on the owner's word of 2027-01-01T22:20Z: "yes")
- Related: brief #2702, brief #2697, SPEC-0073 rules 5, 12 and 14, ADR-0802, ADR-0941, ADR-1096, amendment 278, amendment 333, plan #661
- Requirements: REQ-080

Protected classes: `scripts/agk/`, `skills/`, `tests/kit/`, `config/`, `docs/specs/`, `docs/runs/`

## Context

ADR-1096 decision 5 made the grill stop at its checkpoint when nobody is present, so that no record states a yes nobody
gave. The checkpoint's own question recommends going on while a critical item is open. In the evaluation of 2027-01-01
(kit 8db102b1) the stop left critical items open before the design: the payments product's scope fell from 5 to 3 and its
problem from 6 to 4, with no success number.

## Decision

1. **A third choice, `critical-only`.** `grill.py record --id checkpoint --choice critical-only --who WHO` records a go
   on for the open critical items only. `nobody present` may give it: it settles items as assumptions and states no yes.
   A `go-on` by `nobody present` is still refused.
2. **The skill takes it with nobody present and a critical item open.** Each open critical item, one recorded open
   earlier included, is settled `--assumption` with its test, never `--stated`; each non-critical one left is `--open`.
   It lists them with `questions --depth deep`: `ready` counts the critical items of every depth, and a domain may hold
   one above the grill's own depth. With no critical item open the grill stops, as in ADR-1096. This replaces the rest of its decision 5.
3. **A fact is assumed from what was read.** Most critical items are facts, which print no recommendation (amendment
   279). The skill takes the answer its sources best support, worded as an assumption. One with nothing to test is
   recorded `--open` and stays a `D-<n>` point.
4. **The settled line.** Past the budget it ends `; past budget: critical items only (<who>)`. The choice covers critical
   items alone: a non-critical one answered past the budget, with no go on before it, still reads `no recorded choice`.
   The last row wins, so a person who answers later decides what follows.
5. **SPEC-0073 rules 5, 12 and 14 change** by amendment 333 (`docs/runs/proposed-spec-amendments-333.md`), applied word
   for word, with their two lines under Tests. Rule 5 gains one exception to "nothing is marked settled by evidence in
   planning without the person's yes"; rules 12 and 14 point to it. In team mode it holds too: the posted question stays
   open, and the first answer by a reviewer of the item's area replaces the assumption.

## Consequences

With nobody present every critical item with something to test reaches the design settled, and each settled so is marked an
assumption with a test. An assumption counts as settled (SPEC-0073 rule 6), so such an item no longer holds the design,
although no person has answered it. A few more rows are written. The exit code of `ready`, rule 7's line and the settings
are unchanged.

## Alternatives

- Allowing `go-on` by nobody present: rejected, it records a yes nobody gave and asks the non-critical items too.
- Accepting the risk of each open critical item: rejected, a risk is accepted by a person's yes (SPEC-0073 rule 6).
- Leaving a critical fact open because it has no recommendation: rejected, `success` is one, and it is what was missing.

## Residual

- 2027-01-01: the script cannot tell an assumption the sources support from a guess. Its status and its test show it, and
  review sees both.
- 2027-01-01: the evaluation's rubric still says the grill stops at the checkpoint unless the person chose to go on
  (`evals/rubric.toml`), which a grader may hold against this choice. Changing it is left to the maintainers (Q-2702-1).
