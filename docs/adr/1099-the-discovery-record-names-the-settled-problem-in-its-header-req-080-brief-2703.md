# ADR-1099: The discovery record names the settled problem in its header (REQ-080)

- Status: Proposed
- Date: 2027-01-01
- Deciders: maintainers (brief #2703, filed on the owner's word of 2027-01-01T22:20Z: "yes")
- Related: brief #2703, SPEC-0048 rule 5, SPEC-0073 rule 7, ADR-0803, amendment 332, Q-2703-1, plan #661
- Requirements: REQ-080

Protected classes: `scripts/agk/`, `tests/kit/`, `docs/specs/`, `docs/runs/`, `config/` (its signal row)

## Context

The `- Problem:` line of a discovery record quotes the person's opening words, which are often an idea. The problem the
grill settles was written only as an `A-<n>` line of `## Assumptions`. In the evaluation of kit 8db102b1, 2 of 3
booking-web problem reviews deducted because the field named Problem held the idea.

## Decision

1. **One line.** When the grill's `problem` item is `stated` or `assumption`, `front_door.py discovery-write` writes
   `- Problem statement: "<claim>" (A-<n>)` right after the quoted words, which stay as they are, under their digest.
2. **One source.** The claim and the number are read from the written `A-<n>` line itself, never from the answers file a
   second time.
3. **The check.** `check-discovery` fails a line that is out of form, repeated, or whose number or claim is not that of
   the settled `problem` item. An open item is not settled, so a line that points at one fails.
4. **The line is optional.** With no grill, or with the item open, only risk-accepted or without a claim, no line is
   written. A record without the line is no finding, so every record written before this passes.
5. **Only the header is read.** The same words inside the quoted idea or a quoted answer are the person's, and are data.
6. **The class.** A test reads the rubric's list of what the discovery record states and fails when a critical grill item
   on it has no line outside `## Assumptions`. `non-goals` is such an item today and is the one named exception.

## Consequences

A reader finds the problem at the top, beside the words it came from. The claim stands twice in the record, and the check
keeps the two the same. `status` and the design's hold do not read the line.

## Alternatives

- Replace the quoted words with the settled problem: rejected, rule 5 keeps the person's words unchanged.
- Point at `A-<n>` with no claim: rejected, the reader would still have to go and look for the problem.
- Fail a record with a settled problem and no line: rejected, records written before this would fail.

## Residual

- 2027-01-01: `non-goals` still stands only in `## Assumptions`. Amendment 332 covers the problem alone, so a line for it
  waits for an answer to Q-2703-1.
- 2027-01-01: that the line ends the deductions is expected, not measured; the next evaluation shows it.
