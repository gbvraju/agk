# Proposed spec amendments 295 (SPEC-0073; REQ-084)

Date: 2026-12-04 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0960 (brief #2321), which stays `Proposed` for the maintainers' decision. The spec is in `docs/specs/` under number
0073. Brief #2321 reserved the number 295, and the owner approved it on the brief ("Maintainer answer: amendment 295
approved", 2026-12-04T12:36Z). This file proposes the line and does not edit the spec. A later pull request applies it
with amendment 278, word for word, on the owner's `Approve: SPEC-0073`.

The sentence (brief #2321): "The evaluation rubric's scope line reads the grill as amendment 278 made it: 12 questions
are a checkpoint the person may pass and only a choice item carries a recommendation, so the eval stops marking down a
grill that works as approved, and the owner re-runs the 0.68.0 eval."

## What is on the default branch today

Read on main at 17a26c98 (2026-12-04): SPEC-0073 rule 16 still reads "at most 12 grill questions, each with a
recommendation". Amendment 278 items 2 and 3 make the depth's figure a checkpoint the person may pass and give a
recommendation only to an item marked `ask = "choice"`, so that clause contradicts the approved grill, and
`evals/rubric.toml`'s scope line, which cites it, scored payments-api scope 3 in all three runs of the 2026-12-04 eval.

## Approach

Follows: amendment 278: the checkpoint is the depth's own (rule 11), and only a choice carries a recommendation (rule 5).
Lasting because: the measured goal names the depth's checkpoint, never a figure, so a later depth change does not leave
rule 16 behind.
Rejected: keeping "at most 12" and raising the eval's tolerance (principle 11: a check is never weakened to go green)

## Items

1. **SPEC-0073 rule 16, the measured goal.** "at most 12 grill questions, each with a recommendation" reads "the grill stops at the depth's checkpoint (12 questions at `standard`) unless the person chooses to go on, and each choice item that reaches the person carries a recommendation".
   Class: behaviour

No other rule changes; rules 5, 6 and 11 are within.
