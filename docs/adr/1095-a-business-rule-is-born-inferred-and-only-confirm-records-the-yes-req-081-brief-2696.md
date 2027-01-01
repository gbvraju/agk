# ADR-1095: A business rule is born inferred and only confirm records the person's yes (REQ-081)

- Status: Proposed
- Date: 2027-01-01
- Deciders: maintainers (brief #2696, filed on the owner's word of 2027-01-01T07:21Z: "yes")
- Related: brief #2696, brief #1954, brief #2668, ADR-0810, SPEC-0074 rules 7 and 9, issue #2654, plan #661
- Amends: ADR-1084 (decision 2)
- Requirements: REQ-081

Protected classes: `scripts/agk/`, `tests/kit/`, `config/` (its signal row)

## Context

`domain_model.py rule` wrote `confirmed` for every source but `recommendation` unless `--inferred` was given. A rule read
from the product file, an interview or code therefore claimed a person's yes the moment it was written, and `confirm`, the
one command that stands for that yes (SPEC-0074 rule 9), was skipped. In the eval of kit 5f5e8fb1, 6 of 9 `domain-rules`
reviews deducted for it. ADR-1084 had closed the same fault for recommendations only.

## Decision

1. **Born inferred.** `domain_model.py rule` writes `inferred` for every source. `--inferred` stays accepted and changes
   nothing, so a caller that passes it keeps working.
2. **A recommendation is no longer refused without `--inferred`.** ADR-1084 decision 2 refused it so that it was never
   written `confirmed`. Decision 1 gives that for every source, so the refusal would only ask for an option that changes
   nothing. The rest of that decision stays: only `confirm` makes a recommendation `confirmed`, and it keeps the source.
3. **One path to `confirmed`.** `confirm`, run after the person's recorded yes, is the only command that writes the word. A
   test runs every other command and reads the module's code, so a new command cannot record a yes by default.
4. **Old rules stay.** No file of a project is rewritten, and `findings` is unchanged.

## Consequences

A rule that the customer's own material states also waits for the yes, with its source named. The steward's harvest reads
an `inferred` rule as an owner question and a `confirmed` one as a decision, so a project written from this version on
shows more questions, at most five at a time as before, until the person answers.

The command cannot see the recorded yes: `confirm` trusts the session that runs it, and a line typed by hand is checked for
its form only, as before.

## Alternatives

- Keep the refusal of a recommendation without `--inferred`: rejected, the option would change nothing for three sources
  and block the fourth.
- Drop `--inferred`: rejected, a skill or a session that passes it would fail.
- Turn old `confirmed` rules back to `inferred`: rejected by the brief, some of them have a real yes behind them.

## Residual

- 2027-01-01: measured by the next eval of the three products (expected: no `domain-rules` review names a rule confirmed
  with no yes).
