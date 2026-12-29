# ADR-1085: The store family is read from the accepted stack through a closed engine table (REQ-082)

- Status: Proposed
- Date: 2026-12-29
- Deciders: maintainers (brief #2673, filed on the owner's word of 2026-12-29T11:29Z: "yes")
- Related: brief #2673, SPEC-0075 (intake #1948), ADR-1083, ADR-0672, ADR-0800, ADR-0901, plan #661
- Requirements: REQ-082

Protected classes: `scripts/agk/`, `config/`, `kit/`, `tests/kit/`, `tests/kit_dev/`

## Context

SPEC-0075 (Approved) rule 14 build (b) asks for the engine profiles of rule 4, `relational` first, and for the table that
gives a store's family from the accepted stack option's `Parts:`. Neither existed: ADR-1083 shipped the six family names
only, with nothing behind them, and no file named a database engine.

## Decision

1. **The profile.** `config/data-engines/relational.toml` holds four row lists: `physical` (what a store's part of the
   model holds), `types`, `constraints` and `migrations`. Each row has an `id`, a `text` and a dated public `source`. A
   constraint says `held = "store"` or `held = "test"`; a migration names its `statement`.
2. **The table.** `config/data-engines/engines.toml` maps an engine's name to its family, compared in any case. Its six
   rows are relational only, so no row points at a profile that does not exist yet (`Q-DB-1`).
3. **The reader.** `data_engines.family(root)` gives the family of the first part with a row, `not known yet` when no part
   has one, and `none` with no work type or no Accepted record. It reads `pins.chosen_parts` and not `pins.chosen`, as the
   brief wrote: `chosen` gives nothing for an option with two runtimes, or with a runtime the pins step does not read, and
   such a project would have been told it has no store.
4. **The check.** `check_data_patterns.findings` takes the engine folder from its caller and gives one `rule 4:` line per
   problem. `check_playbooks.py` resolves the folder, so the check still imports only `common.py` and `guard.py`.
5. **The kit's folder only.** A project's own profile is not read yet: rule 11 has the steward offer one from cited
   research, in a later build. No setting names an engine; an `engine` key in `[data]` stays refused.

## Consequences

Later builds of SPEC-0075 can ask one function which profile a project's store follows. `not known yet` also covers a
stack option that lists no database at all, because nothing in a `Parts:` line says which part is a database. An engine
written another way than its row, such as `Postgres`, is `not known yet` too.

## Alternatives

- Common spellings in the table: rejected for now, the brief gives six names and a missing row is safe.
- Guess the family from a part of a name: rejected, rule 4 forbids a guess.
- A list of words that mark a part as a database: rejected, it would be a second table to keep in step.

## Residual

- 2026-12-29: nothing calls the reader outside its own command yet; builds (c) and (d) of SPEC-0075 do (due 2027-03-31).
- 2026-12-29: the other five profiles and their engines are build (h) of SPEC-0075 (due 2027-03-31).
