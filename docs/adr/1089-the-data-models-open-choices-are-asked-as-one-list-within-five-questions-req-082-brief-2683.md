# ADR-1089: The data model's open choices are asked as one list, within five business questions (REQ-082)

- Status: Proposed
- Date: 2026-12-30
- Deciders: maintainers (brief #2683, filed on the owner's word of 2026-12-30T14:19Z: "yes")
- Related: brief #2683, SPEC-0075 (intake #1948), SPEC-0073, ADR-1083, ADR-1086, plan #661
- Requirements: REQ-082

Protected classes: `scripts/agk/`, `skills/`, `config/`, `tests/kit/`

## Context

SPEC-0075 (Approved) rule 15 allows at most five business questions in a planning conversation, each with a
recommendation and its source. The step of ADR-1086 asked each open choice alone, with no cap, and its draft gave no
recommendation. Brief #2683 reports that the reviews of the eval run of 2026-12-30 counted 16 and 19 questions.

## Decision

1. **Each open cell is an open point.** `draft --print` lists `how long is it kept?` and `who may see it?` for each
   entity whose cell is `open`, after the open points of the view.
2. **Each open point has a recommendation line**, `recommend: <value> (source: <where>)` or `recommend: none`. The first
   source that speaks wins: a business rule about the entity, in its own words; the one answer the record already gives
   for the same classes; the default of the entity's strictest class.
3. **The class defaults are a closed table in the script** (`CLASS_DEFAULTS`). The catalogue of ADR-1083 holds no default
   per class, and SPEC-0075 rule 3 fixes its keys. Each default is a plain sentence that rests on one named pattern, and
   it is printed only when the catalogue holds that pattern. "Everyone", for `public`, rests on the class itself.
4. **No period is made up.** The kit has no source for how long health, payment or confidential data is kept, so those
   print `none`. A missing class and a `sensitive` field print `none` too (rule 12).
5. **One question for the list.** The stack skill asks all recommended points with one `steward_owner.py ask`, where a
   plain yes accepts them all and any item can be changed by name. A point with no recommendation is asked alone.
6. **Five, counted.** The step counts the conversation's `Decision:` notes, one per question, says how many remain and
   never asks a sixth. The points left stay `open`, and a `Note:` lists them for the architect.

## Consequences

One question can settle most of the model. Each answer also gives the other entities of the same classes a
recommendation. A product with several entities of health, payment or confidential data may still reach five and leave
points open.

## Alternatives

- Add a default per class to `config/data-patterns/`: not taken here, rule 3 fails an unknown key and the brief does not
  touch that folder; asked in `Q-2683-1`.
- Recommend a common period, such as seven years for payments: rejected, no source of the kit names one.
- Have `ask` count and refuse a sixth question: not taken here, the brief puts the count in the step.

## Residual

- 2026-12-30: the cap and the count are the skill's text, held by a test of that text; no code refuses a sixth question.
  The next eval run shows whether the steward follows it (due 2027-03-31).
- 2026-12-30: a rule is matched by its words (`is kept`, `may be seen`), so one worded another way is not found and the
  next source is used (due 2027-03-31).
