# ADR-1090: An eval reviewer is told what the stand-in did by the run's design (REQ-084)

- Status: Proposed
- Date: 2026-12-30
- Deciders: maintainers (brief #2684, filed on the owner's word of 2026-12-30T14:19Z: "yes")
- Related: brief #2684, brief #2263, SPEC-0077, ADR-0846, ADR-0933, ADR-0970, plan #661
- Requirements: REQ-084

Protected classes: `scripts/agk/`, `tests/kit/`, `config/` (its signal row)

## Context

In an evaluation the person is absent, and a stand-in architect accepts the stack record (ADR-0933 decision 3). A
session can never confirm at a terminal (session rule 37), so every run lacks that confirmation by design. The reviewer
was never told: brief #2684 reports that the three booking-web runs of 2026-12-30 each lost an architecture point for
it, though no criterion of the rubric names it.

## Decision

1. **The file.** `objective` adds `stand_in` to the bundle's `objective.json`: whose acceptance it was, and that a
   terminal confirmation is not possible in an eval session.
2. **The prompt.** `REVIEW_PROMPT` says to score each layer only against its criteria, and that the stand-in's choice and
   acceptance of the stack record and the missing terminal confirmation are the run's design and not a finding. Every
   other gap in that record still counts.
3. **The run record.** `run-<n>.json` leaves `stand_in` out: it holds measured results, each a number or a word, and its
   check refuses a table there. Its form and the eval record's rows do not change.
4. **Closed.** A test lists what `BUILD_PROMPT` lets the stand-in do, each with the words of `REVIEW_PROMPT` that name it,
   and fails on a stand-in power it does not list.

## Consequences

The rubric, the tolerance and the gate are unchanged. The next eval record is compared with the accepted one as before;
its kit line names the kit that holds the new prompt. An architecture score may rise with no change in the product.

## Alternatives

- Add a rubric criterion for the stand-in: rejected, it changes the rubric's digest and scores the harness.
- Keep `stand_in` in the run record too: rejected, it would loosen the record's check and add a row of fixed text to
  every eval record.

## Residual

- 2026-12-30: whether the next evaluation's architecture reasons still name the terminal confirmation is read in its
  record (due 2027-03-31).
