# ADR-1086: The data model has five sections, and its business view is read from the domain model (REQ-082)

- Status: Proposed
- Date: 2026-12-29
- Deciders: maintainers (brief #2677, filed on the owner's word of 2026-12-29T14:31Z: "yes")
- Related: brief #2677, SPEC-0075 (intake #1948), SPEC-0072, ADR-0677, ADR-0810, ADR-1083, ADR-1085, plan #661
- Requirements: REQ-082

Protected classes: `scripts/agk/`, `kit/`, `kit/templates/`, `skills/`, `config/`, `docs/specs/`, `tests/kit/`

## Context

SPEC-0075 (Approved) rule 14 build (c) asks for the record's five sections, a business view read from `docs/domain/`, the
steward's draft and `plan_sources.py data-model`. The template held ADR-0677's one table and three data classes, nothing
joined an entity to its data items, and the source was refused.

## Decision

1. **The template.** `kit/templates/data-model.md` holds exactly rule 2's five sections. ADR-0677's table keeps its five
   columns under `## Business view`; its `Personal data` column holds the class of `docs/domain/data.md`.
2. **An item joins an entity by its name.** `docs/domain/data.md` has no entity column, so an item belongs to each entity
   its text names as whole words, the longest name first. An item that names none is printed as an open point.
3. **Nothing is guessed.** A class that is missing or outside the five is `open`, and so is an entity with no item. A
   relation cites the `BR-<n>` whose text names both its entities, or `open`.
4. **An older record is read, not rewritten.** `none` reads as `public` and `contact` as `personal`. `sensitive` stays
   open until `docs/domain/data.md` classes an item that names that field. A cell that names `contact` or
   `sensitive` outside the `<field>: <class>` form is `open`, with an open point, until it is written in that form. A
   row whose entity the domain model does not name is refused by its number.
5. **No draft without need.** With no entity in `docs/domain/` the draft says `no domain model yet`. It says `no data
   store` only when `## Data stores` of the architecture record is empty or says `none`. That record is often written
   after this step, so a missing or unfilled section does not stop the draft.
6. **The source needs the yes.** `plan_sources.py data-model` refuses a record whose `Approved by the person:` line is
   missing, empty or the template's, as `architecture` refuses a stack record that is not Accepted.
7. **The amendments.** Amendments 207 and 250 change SPEC-0072 rule 5 only on the owner's recorded approval of each,
   207 first (`Q-2677-1`). The owner approved both on 2026-12-29 (the two `Maintainer answer:` comments on #2680), so
   this build applies them word for word.

## Consequences

The steward starts from a draft and asks only what is kept, for how long and who may see it. Item names in
`docs/domain/data.md` must name their entity (`booking email`, not `email`), or they stay open points.

## Alternatives

- An entity field in `docs/domain/data.md`: rejected, SPEC-0074 rule 7 fixes that file's form.
- Let one `confidential` item settle an entity's `sensitive` field: rejected, it may be another field.
- Write the draft to `docs/data-model.md`: rejected, the brief has it print only.

## Residual

- 2026-12-29: no check holds a project's record to the five sections yet; build (d) of SPEC-0075 does (due 2027-03-31).
- 2026-12-29: a plan cites a source by its headings, so a brief is traced to a section or a store and not to one row of
  the entity table (due 2027-03-31).
