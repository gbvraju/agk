# Proposed spec amendments 331 (SPEC-0074 rule 7; REQ-081)

Date: 2026-12-29 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-1084 (brief #2668), which stays `Proposed` for the maintainers' decision. The path:
`docs/specs/0074-the-day-1-quality-path-knows-the-customer-s-domain.md`. Brief #2668 reserved the number 331. The pull
request applies the item to the spec word for word, and it waits for the maintainers' approval.

The sentence (brief #2668), quoted as data: "A business rule the steward or the architect fills in with no person present
is recorded with the source kind recommendation and stays inferred until the person's recorded yes, instead of being filed
as an interview."

## What is on the default branch today

Read on main at the brief's base (f5475924): rule 7 gives a business rule three source kinds, `customer material`,
`interview` and `code`, and `domain_model.py` refuses any other. A rule recommended with no person present can only be
filed as one of them, and the evals of 2026-12-28 and 2026-12-29 found such rules filed as `interview`.

## Approach

Follows: SPEC-0074 rule 7's line form and rule 9's confirmation, with one more word in the list of kinds.
Lasting because: the parser, the writer and the refusal read one constant, and a test compares it with the spec's line.
Rejected: a fifth field for who wrote the rule (every existing line would break); a third status beside `confirmed` and `inferred` (the status is right today, the source is not)

## Items

1. **SPEC-0074 rule 7, the business rule line.** Replace "source: <customer material|interview|code>, <where>" with "source: <customer material|interview|code|recommendation>, <where> (`recommendation`: written by the steward or the architect with no person's words behind it, always `inferred` until the person's recorded yes)".
Class: behaviour

No other rule changes; SPEC-0074 rules 8, 9 and 10 are within.
