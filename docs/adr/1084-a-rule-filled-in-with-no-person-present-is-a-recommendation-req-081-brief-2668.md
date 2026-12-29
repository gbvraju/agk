# ADR-1084: A business rule filled in with no person present is a recommendation (REQ-081)

- Status: Proposed
- Date: 2026-12-29
- Deciders: maintainers (brief #2668, filed on the owner's words of 2026-12-29T07:17Z and 07:48Z)
- Related: brief #2668, brief #1954, ADR-0810, SPEC-0074 rules 7 and 9, amendment 331, issue #2654, plan #661
- Amends: ADR-0810 (decision 1)
- Requirements: REQ-081

Protected classes: `scripts/agk/`, `tests/kit/`, `docs/specs/`, `docs/runs/`, `config/` (the rules template and its signal
row)

## Context

A line of `docs/domain/rules-<area>.md` names its source as `customer material`, `interview` or `code`. A rule that the
steward or the architect recommends while no person is present fits none of them, so it was filed as `interview`. The
booking-web evals of 2026-12-28 and 2026-12-29 scored `domain-rules` 4, down from 5 on 2026-12-06, and their reviewers
named the false source.

## Decision

1. **A fourth kind.** `SOURCES` in `scripts/agk/domain_model.py` gains `recommendation`: a rule written by the steward or
   the architect with no person's words behind it. It needs a place, as every source does.
2. **Never written confirmed.** `domain_model.py rule --source recommendation` without `--inferred` is refused, naming
   `--source`, and writes nothing. Only `confirm`, after the person's recorded yes (rule 9), makes it `confirmed`, and it
   keeps the source kind. The check accepts a `confirmed` recommendation, because the yes made it so.
3. **One list.** The parser, the writer and both refusals read `SOURCES`. A test compares it with the line form in
   SPEC-0074 rule 7 (amendment 331), in the shipped template `config/forms/domain-rules.md` and in the module's own text.
4. **Old rules stay.** A rule already filed as `interview` is not rewritten.

## Consequences

A reader can tell a rule that a person gave from one that the kit proposed, before and after the person's yes. The check
reads the file only: it cannot see whether a `confirmed` recommendation, or a line that a session typed by hand, has a
recorded yes behind it, as for every other kind today (`Q-D74D-1`). Nothing stops a session from still choosing
`interview` for its own recommendation; the template and the reference guide now tell it not to.

## Alternatives

- A new field that says who wrote the rule: rejected, it breaks every existing line.
- A third status, `recommended`: rejected, `inferred` already says that no person confirmed the rule.

## Residual

- 2026-12-29: measured by the next booking-web eval (expected: the `domain-rules` median is 5 again).
