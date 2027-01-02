# ADR-1100: The eval's scope line accepts the critical-only choice with nobody present (REQ-080)

- Status: Proposed
- Date: 2027-01-02
- Deciders: maintainers (brief #2706, filed on the owner's word of 2027-01-02T04:39Z: "yes")
- Related: brief #2706, brief #2702, SPEC-0073 rules 5, 12, 14 and 16, SPEC-0077 rule 9, ADR-0960, ADR-0970, ADR-1098, amendment 333, plan #661
- Requirements: REQ-080

Protected classes: `evals/`, `tests/kit/`, `tests/kit_dev/`, `config/` (its signal row)

## Context

Amendment 333 (ADR-1098) lets the grill go on past its checkpoint with nobody present, for the open critical items only,
each settled as an assumption with its test. The rubric's scope line still accepted a go on only when the person chose
it, so a grader could mark the approved behaviour as a fault (Q-2702-1). The owner answered that question: change that
one line before the next evaluation.

## Decision

1. **The line.** The scope layer's second criterion reads "The grill stopped at the depth's checkpoint unless the person
   chose to go on or, with nobody present, went on for the open critical items only, each recorded as a marked assumption
   with its test (SPEC-0073 rules 5 and 14, amendment 333); each choice item that reached the person carried a
   recommendation, and no fact item was recorded by a yes to one." Its source stays `SPEC-0073 rule 16`. A checkpoint the
   person answered is judged as before, and a go on past the critical items with nobody present is still a fault.
2. **Nothing else in the rubric changes**: no other criterion, layer, `scale` or `tolerance`.
3. **One older test reads around the citation.** ADR-0960's test refuses any digit in this line, so that no question
   figure becomes a limit. The line now cites rule numbers. The test removes that one exact citation and refuses every
   other digit as before.
4. **Closed.** `tests/kit/test_eval_rubric_scope.py` reads from SPEC-0073 rule 5 how far the grill goes on with nobody
   present and how it settles each item, and fails when a criterion that cites SPEC-0073 and scores the checkpoint does
   not say the same. A later amendment of that sentence fails it until the line follows.

## Consequences

The rubric's digest changes. The next eval record is compared with one scored on the old line, and its `Gate:` line says
so with no new code: `rubric changed since <date>` (ADR-0970). The scope score of a run with nobody present may rise with
no change in the product. Projects see no change: the rubric is never installed.

## Alternatives

- Leave the line and tell the reviewer in the prompt: rejected, the line would still contradict the rule it grades.
- Drop the citation from the line to keep ADR-0960's test as it was: rejected, the brief gives the wording.

## Residual

- 2027-01-02: the closing test covers the checkpoint choice only; another SPEC-0073 rule a criterion restates is not
  compared with its text.
- 2027-01-02: whether graders accept the choice is read in the scope reasons of the next evaluation (due 2027-03-31).
