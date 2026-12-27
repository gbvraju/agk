# ADR-1076: Each decision's signal row is a file of its own (REQ-057)

- Status: Proposed
- Date: 2026-12-26
- Deciders: maintainers (brief #2646, filed on the owner's word of 2026-12-26T13:39Z: "yes"; Q-2637-1 answered A by
  the owner on 2026-12-26T07:50Z)
- Related: brief #2646, brief #2637, brief #2054 (ADR-0852), brief #2424 (ADR-1018), brief #2589 (ADR-1054),
  SPEC-0050 rule 3, SPEC-0047 rule 1, plan #661
- Amends: ADR-0852 (decision 1), ADR-1018 (decision 1), ADR-1018 (decision 2), ADR-1054 (decision 1)
- Requirements: REQ-057

Protected classes: `config/`, `scripts/agk/`, `tests/kit/`, `tests/kit_dev/` (the test of decision 6), `docs/`

## Context

ADR-1018 asks every kit pull request that adds an ADR for a `[[signal]]` row, and all rows sat at the end of
`config/signals.toml`. Any two such pull requests therefore conflicted. The brief measured 60 of 65 conflicted merges
of the session branches between 2026-12-01 and 2026-12-26 in that one file (root cause `signals-append-conflict`). Each
one cost a builder round and a full re-prove. ADR-1054 let the briefs start side by side, but the merge still
conflicted, and a `merge=union` mark fuses two appended blocks into one that `tomllib` refuses (Q-2589-1).

## Decision

1. **One file per row.** A row lives in `config/signals.d/`, one `[[signal]]` per file. The file is named by the row's
   `feature`: `ADR-1076` is `1076.toml`, and `brief #1163` is `brief-1163.toml`. `config/signals.toml` keeps its header
   and `from`. The 207 rows it held move once, unchanged.
2. **One reader.** `metrics.signal_texts` reads the header file and every `config/signals.d/*.toml` in name order, and
   `metrics.signal_rows` checks them as one list. The row check of `check_adrs.py`, the weekly report and
   `metrics.py --signals --draft` all read through them. With neither the file nor the folder, as in every project,
   nothing is read; an empty folder is an empty list.
3. **What is refused.** A file with no row or more than one, a file whose name does not match its row's `feature`, and
   an `id` used twice are refused, each naming the file as well as the field.
4. **The messages name the file to add.** The missing-row failure says
   `ADR-<nnnn> has no row in config/signals.d/<nnnn>.toml`, and the draft prints that name above each block.
5. **The plan leaves both out.** `session.SHARED_MECHANICAL` names the folder beside the file, so neither holds a brief.
   The file stays because briefs filed before this change name it in their `Touches:`.
6. **A renumbered ADR takes its row along.** `intake.py renumber` renames the row's file with the ADR.
7. **The class stays closed.** One test asserts that the shipped header file holds no row. Another adds two ADRs and
   asserts that `check_adrs.py` sends their rows to two different files, whatever registry asks for them.

## Consequences

Two pull requests that each add a decision no longer touch the same file, so merging the default branch does not
conflict on a signal row. The weekly report lists the rows in the order of their file names, not of their arrival; the
rows and their counts are the same.

A pull request that was open before this change and appended its row to `config/signals.toml` conflicts there once more.
Its builder moves the row to a file of its own.

## Alternatives

- A `merge=union` mark: rejected, it fuses two rows into one invalid block (Q-2589-1).
- A merge driver of the kit's own: rejected, each clone must be configured for it and GitHub's merge does not run it.
- Refusing any row in the header file in the reader: rejected, the brief lists the refused cases and this is not one of
  them; the test of decision 7 covers the kit's own file.

## Residual

- 2026-12-26: measured by the next two pull requests that both add a decision (expected: 0 conflicts on signal rows).
