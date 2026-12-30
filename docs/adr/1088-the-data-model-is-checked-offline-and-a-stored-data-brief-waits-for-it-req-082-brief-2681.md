# ADR-1088: The data model is checked offline, and a stored-data brief waits for its physical part (REQ-082)

- Status: Proposed
- Date: 2026-12-29
- Deciders: maintainers (brief #2681, filed on the owner's word of 2026-12-29T18:33Z: "yes")
- Related: brief #2681, SPEC-0075 (intake #1948), ADR-0677, ADR-1083, ADR-1085, ADR-1086, plan #661
- Requirements: REQ-082

Protected classes: `scripts/agk/`, `scripts/agk/gates/`, `kit/`, `config/`, `tests/kit/`, `tests/kit_dev/`

## Context

SPEC-0075 (Approved) rule 14 build (d) asks for the check of rule 7 and the hold of rule 16. Until now nothing read
`docs/data-model.md` beyond the fact that it exists, and `[data] model` changed no result.

## Decision

1. **The step.** `scripts/agk/gates/data_model.py` is the `data-model` step of `run_gates.py`, run where a work type is
   declared. Under `required` its findings fail; under `optional` they are warnings; `off` is not run. A pilot reads
   `required` as `optional` (`Q-S0075-9`).
2. **A closed table of lines.** Every line the step can print is a row of `LINES`, a fixed text and a path class, so no
   finding can carry an entity, a field or a value of the project.
3. **Not run is never `ok`.** No record, no store named yet, `none` as the store, and an engine with no profile each say
   so. The first three stop the step; the last leaves out only that store's form.
4. **The profile decides the form.** The step reads the ids of the profile's `physical` rows and has one reader per id;
   an id with no reader is a warning, so a later profile cannot pass unread.
5. **Several stores.** The stack record gives one family, that of its first engine. With two or more stores, a store has a
   family only when its own `## Data stores` line names an engine of the stack; otherwise its form is not run.
6. **What counts as covered.** A stored entity is any entity of `docs/domain/entities.md`. A data class is covered by a
   `## Lifecycle` line whose label names it and that says something. An index cites a main query by its id, or a quality
   scenario by its attribute or its constraint. Whether a statement is right stays the reviewer's (build (e)).
7. **The yes.** The `Approved by the person:` line carries the SHA-256 of `## Business view` without that line.
   `gates/data_model.py --digest` prints it.
8. **The hold.** `check_plan.data_model_problems` holds a `Kind: back-end` brief, and any brief whose text names a stored
   entity, until every named store has its `### <store>` subsection. The `contract` and `data-model` briefs write the
   model, so they are not held.
9. **An older record warns.** A record in ADR-0677's one-table form warns once per missing section and never fails
   (rule 11), under `required` too (`Q-2681-2`).
10. **The gate-runner map test reads the joined map.** `tests/kit_dev/test_gate_runner_map.py` read only the inline map of
    `agk.toml`, where governance no longer lets a new entry go. Its rule is unchanged.

## Consequences

By default a project sees warnings only. Under `required`, once `docs/architecture.md` names a store, the gate run and
the plan check stay red until the physical model is written, even for a brief that depends on the `contract` brief
(`Q-2681-1`).

## Alternatives

- Let a `Depends-on:` the `contract` brief release the hold: not taken here, brief #2681 and rule 16 say `fails`; asked in
  `Q-2681-1`.
- Print the entity or the rule a finding is about: rejected, principle 8.
- Read every store by the stack's first engine: rejected, a second store would be read by a guessed profile.

## Residual

- 2026-12-29: `kit/templates/data-model.md` and the stack skill do not name the digest yet; the step's own line and the
  planning guide do (due 2027-03-31).
- 2026-12-29: an adopted project has no baseline for this step until build (i) of SPEC-0075 (due 2027-03-31).
