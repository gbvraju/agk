# ADR-0941: Discovery grills until the product is clear, asks each fact open and keeps every stated answer (REQ-080)

- Status: Proposed
- Date: 2026-12-01
- Deciders: maintainers (the owner's word on brief #2275, 2026-12-01T20:49Z: "Yes, file the clear discovery brief with amendments 278 and 279")
- Related: brief #2275, SPEC-0073, SPEC-0038, amendment 278, amendment 279, ADR-0801, ADR-0802, ADR-0582, ADR-0664, plan #661
- Requirements: REQ-080

Protected classes: `scripts/agk/`, `config/`, `skills/`, `tests/kit/`

## Context

On the owner's live first run of 2 Dec the grill announced a count ("up to nine short questions") and stopped there, two
facts about the person's own business were recorded by a yes to the steward's guess, and the charter moved two stated
day-zero answers to milestone 3 without asking. `grill.py` ends at the depth's question budget, prints a recommendation
for every item, facts included, and nothing ties the charter to `docs/sources/day-zero.md`.

## Decision

1. **Ready, not a count.** The depth's budget (5, 12, 20) becomes a checkpoint: once the answers file holds that many
   asked items, `grill.py questions` prints `CHECKPOINT: <n> still open` first and still prints every unasked item
   (and `PAST_BUDGET` when a regulated pack's critical item is among them, SPEC-0074 rule 6). The person chooses to go
   on or to stop; on stop, each item left is recorded `--open`. `grill.py ready` prints `settled <s>/<t>` for the
   depth's items (stated, an assumption with its test, open, or an accepted risk) beside the critical count, and exits
   1 while a critical item is unsettled with no accepted risk, as before.
2. **Facts are asked open.** A grill item of a playbook may carry `ask`, `"fact"` or `"choice"`, default `"fact"`; the
   playbook check refuses another value, or `ask` on an entry that is not a grill item, naming `ask`. The seed items
   `guardrails`, `non-goals`, `riskiest`, `pre-mortem`, `stop` and `first-slice` are choices; the others, a pack's
   items and `success` are facts. `questions` prints `Recommended: <steward fills>` for a choice and an `Ask open:` line
   for a fact; `record --accepted` on a fact is refused with `rule 5: a fact is the person's own words (setting: ask)`.
3. **The write-up keeps every stated answer.** `engines.py vision-check` reads each `## <id>` of
   `docs/sources/day-zero.md` and needs one `Placed: <id> M<n>` or `Placed: <id> out` line in the newest
   `docs/adr/<n>-project-charter.md`; a placement later than M1, or out, carries `Owner said (<UTC>): "<words>"` on that
   line. It fails naming rule 4 and the file, never a value. No day-zero file, or no charter, checks nothing new.
4. The grill and vision skills say how: facts open with at most one example, choices with plain trade-offs and one
   recommendation, the checkpoint question, and the "What you told me and where it lands" play-back with one yes.
5. Amendments 278 (SPEC-0073 rules 5, 6, 11, 14 and 16) and 279 (SPEC-0038 rule 2) propose the spec lines; this ADR
   applies nothing to the specs.

## Consequences

No guess is recorded as the person's fact, a grill never ends on a count without the person's answer, and every stated
day-zero answer reaches the milestones unchanged or moved only on the person's words. A charter written before this,
with no day-zero file, passes as today.

## Residual

- 2026-12-01: whether `vision-check` also holds the grill's stated answers (not only day zero's) is left for a later
  brief; this one holds day zero's, as answer 4 names.
- 2026-12-01: the readiness exit stays on the critical count only; `settled` is shown, not gated.
