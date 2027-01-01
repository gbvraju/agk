# ADR-1096: The grill records who chose to pass its budget, and stops with nobody present (REQ-080)

- Status: Proposed
- Date: 2027-01-01
- Deciders: maintainers (brief #2697, filed on the owner's word of 2027-01-01T07:21Z: "yes")
- Related: brief #2697, SPEC-0073, ADR-0802, ADR-0803, ADR-0941, amendment 278, plan #661
- Requirements: REQ-080

Protected classes: `scripts/agk/`, `skills/`, `tests/kit/`, `config/`

## Context

At the depth's budget (5, 12, 20) the grill asks the person whether to go on or to stop (ADR-0941 decision 1). Only a stop
left a trace, as the items kept open. In the evaluation of 2026-12-31, 6 of 9 scope and domain-rules reviews deducted for
a grill that ran past its budget with no record of who chose it; in one, the builder chose for the person.

## Decision

1. **The choice is a row.** `grill.py record --id checkpoint --choice go-on|stop --who WHO` appends `{id, choice, who,
   asked, at}`: `asked` is how many items had an answer then. The skill runs it before the next question.
2. **The row has its own list, `checkpoints`,** beside `grill`, as the pre-mortem's `risks` have theirs (ADR-0803). Every
   reader of `grill` takes each row as a grill item, and `front_door.py discovery-write` refuses one that is not.
3. **The settled line says it.** Once questions were asked past the budget, `settled <s>/<t>` ends with
   `; past budget: go on (<who>)` or `; past budget: no recorded choice`. Rule 7's readiness line keeps its form. A go on
   covers the questions asked before it and after it, until a stop; the last row decides what follows it.
4. **An item a stop keeps open was not asked.** Recorded `--open` after the stop, it counts in `questions <asked>/<budget>`
   as before, but it calls for no choice. An item answered after the stop does.
5. **With nobody present the grill stops.** The skill records `--choice stop --who "nobody present"` and keeps each item
   left open. A go on by `nobody present` is refused (setting: --who), since no one gave that yes.

## Consequences

A grill past its budget shows who chose it. An answers file written before this, past its budget, reads `no recorded
choice`, which is true. The exit code of `ready` is unchanged: the choice is shown, not gated. No setting is added.

## Alternatives

- The row in the `grill` list: rejected, the discovery record would refuse the file (decision 2).
- A third phrase for a stop: rejected, the brief names two, and the items kept open already show the stop.
- Refusing an answer past the budget with no choice: rejected, an answer the person gave would be lost.

## Residual

- 2027-01-01: the script cannot tell a question asked after a stop and answered "not known yet" from an item the stop kept
  open, and it cannot verify WHO. Review sees both.
- 2027-01-01: the discovery document carries rule 7's readiness line only, so the choice stays in the answers file and in
  what `ready` prints; carrying it into the document would change rule 7's form.
