# ADR-1083: A [data] table, and a data pattern catalogue checked inside the playbooks step (REQ-082)

- Status: Proposed
- Date: 2026-12-29
- Deciders: maintainers (brief #2667, filed on the owner's word of 2026-12-29T07:48Z: "yes")
- Related: brief #2667, SPEC-0075 (intake #1948), ADR-0858, ADR-0838, ADR-0839, ADR-0786, ADR-0527, plan #661
- Requirements: REQ-082

Protected classes: `scripts/agk/`, `config/`, `kit/`, `tests/kit/`, `tests/kit_dev/`

## Context

SPEC-0075 (Approved) rule 14 build (a) asks for the pattern catalogue of rule 3 with its check inside the `playbooks`
step, and the `[data]` table of rule 10. None of it existed: `[data]` was a table the kit did not read, and
`packs.KIT["data-patterns"]` was `None`, so no layer of that kind was read. ADR-0858 shipped the same form for `[parts]`.

## Decision

1. **The catalogue.** Twelve topics under `config/data-patterns/`, 30 patterns, each citing a public page that was opened
   on its access date. `kit/manifest.json` lists each in `verbatim`.
2. **The check.** `check_data_patterns.py` gives one line per problem, `rule 3: <path class>: <what> (key: <key>)`, never
   a value, for each case of rule 3. A `source` is a URL with its access date, or a title that holds a number with the
   same date. It imports the standard library, `common.py` and `guard.py`: rule 3 asks for the data guard's line scan, and
   the guard is that scan's one home (as in `check_packs.py`).
3. **The reading order.** `packs.KIT["data-patterns"]` is `config/data-patterns`: the kit's, then each pack's in use, then
   the project's own (`Q-DA-1`). An id repeated in a later layer fails, so no row is silently replaced.
4. **The table.** `config.data_settings` reads the four keys of rule 10. A `patterns` entry is the whole path
   `config/data-patterns/<topic>.toml` (`Q-2667-1`). A refused table is also a `rule 10:` line of the `playbooks` step, so
   the refusal exits 1 in governance and prepush, not only in `doctor.py`.
5. **Names two tables share.** `patterns` is also a `[guard]` key, and `review` a `[models]` and an `[engines]` key; a
   `[proof]` key is a name the project chooses. `config.SHARED_KEYS` names them, so `misplaced_settings` does not report
   a right setting as misplaced once `[data]` is a known table.

## Consequences

Every data pattern of the kit, a pack or a project is checked for its form, engines and dated source on every governance
run. With no `[data]` table and no project topic, every result is today's but one more `doctor.py` line. A `[data]` key
written by mistake in one of the four tables of decision 5 is not reported when that table reads the same name.

## Alternatives

- Let a project's pattern replace the kit's row of the same id: rejected, rule 3 fails an id used twice.
- Leave the refusal to `doctor.py` alone: rejected, a wrong `[data]` table would pass governance unseen.

## Residual

- 2026-12-29: `model`, `migrations` and `review` are read, refused and printed only; builds (d), (e) and (f) of SPEC-0075
  act on them (due 2027-03-31).
