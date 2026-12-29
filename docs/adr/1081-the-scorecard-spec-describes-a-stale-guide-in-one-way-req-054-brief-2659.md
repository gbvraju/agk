# ADR-1081: The scorecard spec describes a stale guide in one way (REQ-054)

- Status: Proposed
- Date: 2026-12-28
- Deciders: maintainers (brief #2659, filed on the owner's word of 2026-12-28T16:23Z: "yes")
- Related: brief #2659, brief #2655 (ADR-1079), SPEC-0047 rules 1 and 8, Q-S0047-19, amendment 330, plan #661
- Requirements: REQ-054

Protected classes: `docs/specs/`, `docs/runs/`, `tests/kit/`, `config/` (its signal row)

## Context

Amendment 329 (ADR-1079) changed the `stale_guides` row of SPEC-0047 rule 1 from commit times to the commands a guide
shows. Its text covered rule 1 only, so the rule 8 line of the spec's Tests section and the reading of `Q-S0047-19` kept
the old meaning and contradicted the rule (Q-2655-3, root cause `spec-drift-329`).

## Decision

1. **One meaning.** Amendment 330 puts the meaning of rule 1 into the test line and into the reading, word for word as
   brief #2659 quotes it. `scripts/agk/scorecard.py` and its behaviour do not change.
2. **The history stays.** The ruling's file `docs/runs/decisions/2026-11-06-q-s0047-19.md` is not edited. A new row,
   `docs/runs/decisions/2026-12-28-amendment-330.md`, records the changed reading and points back to it.
3. **The three places stay together.** A test reads the spec, refuses the two old phrases, and asserts that the row, the
   test line and the reading each name a sub-command word or a `--option`.

## Consequences

The spec says one thing about stale guides, and it is what the code does. The test compares a shared phrase, not the
whole meaning: a later change that keeps the phrase and alters the rest of one place still needs a reviewer to see it.

## Alternatives

- Leave the two passages: rejected, a later builder could follow them and bring the commit times back.
- Edit the ruling's decision file: rejected, a decision row is a record of what was ruled on its day.

## Residual

- none
