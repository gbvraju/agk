# ADR-1097: The scope review also checks the problem, success number, non-goals, threat list and cost (REQ-080)

- Status: Proposed
- Date: 2027-01-01
- Deciders: maintainers (brief #2698, filed on the owner's word of 2027-01-01T07:21Z: "yes")
- Related: brief #2698, SPEC-0073, SPEC-0077, ADR-0517, ADR-0846, plan #661
- Requirements: REQ-080

Protected classes: `skills/`, `tests/kit/`, `config/`

## Context

SPEC-0073 rule 16 measures that "the independent product review finds no missing problem statement, success number,
non-goal, threat list or cost", and the evaluation rubric scores the threat list and the cost. The one review that runs
in a fresh session, `/agk:scope-review` (ADR-0517), compared sources with requirements and briefs only. In the
evaluation of kit 5f5e8fb1, all 9 threats reviews deducted for it: no step of the kit performed the measured goal.

## Decision

1. **Step 5a, the product review.** The skill reads the discovery records, `docs/architecture.md` and the Accepted stack
   record, and marks each of the five items `present (<location>)` or `missing`. It never copies a value.
2. **The report.** A `## Product review` section of five lines stands before `## Conflicts`, and the count line ends
   `, <m> of 5 missing`.
3. **Before the design.** A threat list or a cost not found while the architecture record or an Accepted stack record does
   not exist reads `not yet: no design` and is not counted as missing. One that is found is present.
4. **Edge cases.** A success number marked as a recommendation reads `present (recommendation) (<location>)`. With more
   than one discovery record each is read, on one line per item, and the item is missing when any record lacks it.
5. **Not triaged.** The five lines are not findings of step 2, whose outcomes are requirements and briefs. The person
   settles a missing item in its own record.
6. **The class stays closed.** A test reads the five items from the spec and the rubric's "independent review" criteria
   from `evals/rubric.toml`, and fails when the step names fewer, or when such a criterion has a form it cannot read.

## Consequences

The approver sees in one report whether the five items are recorded. The review stays advisory (ADR-0517): no check reads
the report, and the gate stays the `Approve: plan` line. No setting is added.

## Alternatives

- A second fresh-session skill for the product review: rejected, one more session to run per plan for five lines.
- Removing the rubric's criterion: rejected, it would weaken the measure, not meet it.

## Residual

- 2027-01-01: no evaluation has run on this text yet; the threats reasons of the next one show whether it is enough.
- 2027-01-01: a plan reviewed before its design reads `not yet: no design`, and nothing runs the review again after it.
