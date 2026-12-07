# ADR-0960: The eval rubric's scope line reads the grill as amendment 278 made it (REQ-084)

- Status: Accepted
- Date: 2026-12-04
- Deciders: maintainers (the owner's word on brief #2321, 2026-12-04T11:19Z: "Yes, file the eval rubric scope brief with amendment 295")
- Related: brief #2321, SPEC-0073, SPEC-0077, amendment 278, amendment 295, ADR-0941, ADR-0846, ADR-0847, ADR-0933, brief #2319, plan #661
- Requirements: REQ-084

Protected classes: `evals/`, `docs/runs/`, `tests/kit_dev/`

## Context

Amendment 278 (ADR-0941, approved 2026-12-01) made the grill's depth figure a checkpoint the person may pass and gave a
recommendation only to an item marked `ask = "choice"`. The rubric's scope line still read "At most 12 grill questions
reached the person, each with a recommendation." (`SPEC-0073 rule 16`, whose first clause 278 left in place). The
owner's eval of 2026-12-04 scored payments-api scope 3 in all three runs, each for "questions 16/12" and "accepted
recommendations 0": a grill working as approved, marked down by a stale line. Its other three regressions (booking-web
usability, payments-api threats and data) name a different fault in each run: run-to-run spread, not one cause.
`eval_record.py accept` refused the record (SPEC-0077 rule 10).

## Decision

1. The scope layer's second criterion reads "The grill stopped at the depth's checkpoint unless the person chose to go
   on, each choice item that reached the person carried a recommendation, and no fact item was recorded by a yes to
   one.", source `SPEC-0073 rule 16`. It names no figure, so a product is scored at its own depth. Every other
   criterion, `format`, `scale` and `tolerance = 0` are unchanged: no tolerance is raised and no check is weakened
   (principle 11); the line measures what the approved rule asks.
2. Amendment 295 (`docs/runs/proposed-spec-amendments-295.md`) proposes rule 16's matching text; it is applied with 278
   on the owner's `Approve: SPEC-0073` in a later docs pull request. This ADR applies nothing to the spec.
3. The class stays closed: `tests/kit_dev/test_eval_run.py::test_ac7_no_criterion_scores_a_grill_checkpoint_as_a_cap`
   reads `grill.py`'s `BUDGET` figures and fails when any rubric criterion names one as a limit ("at most <n> grill
   questions"). A later change of the grill's rules changes this line in the same pull request.

## Consequences

The rubric's digest changes, so the proposed record of 2026-12-04 cannot be accepted; the owner re-runs the eval on his
machine with `eval_run.py all ... --fresh`, and the corrected line is compared with the 2026-12-01 median of 5. A scope
median still below 5 is a real regression, triaged as a brief, never met by a raised tolerance. Customer projects see no
change: the rubric is kit-only and never installed; CI never runs an eval.

## Residual

- 2026-12-04: a layer whose criteria change is still compared with a median scored on the old criteria
  (`eval_record.compare`, SPEC-0077 rule 10); left for a separate brief (the brief's `Q-3`).
- 2026-12-04: the domain-rules line's "within the grill's budget" (SPEC-0074 rule 17, not amended) is unchanged here and
  named in the release's known open items (the brief's `Q-2`).
