# ADR-1018: A kit ADR added without its signal row fails, and the missing rows are printed as a draft

- Status: Proposed
- Date: 2026-12-14
- Deciders: maintainers (brief #2424, filed on the owner's word in the steward chat, 2026-12-10T10:48Z)
- Related: ADR-0852, ADR-0871, ADR-0873, ADR-0874, ADR-0875, SPEC-0007, REQ-012, brief #2424, plan #661
- Requirements: REQ-012
- Amends: ADR-0852 (decision 3), ADR-0852 (decision 6)

Protected classes: `scripts/agk/`, `tests/kit/`, `config/`, `agk.toml`

## Context

ADR-0852 says that each later build that ships a feature adds its row to `config/signals.toml`, and that a decision
dated on or after the registry's `from` with no row is listed every week. Its decision 3 adds no failure and its
decision 6 only warns on a brief's `Measured:` line, so nothing fails the pull request that adds an ADR with no row: the
weekly list of decisions with no row grew to 142 ADRs while the registry held 11 rows. `check_adrs.py` already compares
the tree with the merge base and runs in governance and in `prepush.py`.

## Decision

1. **The rule.** When `config/signals.toml` exists at the root and a base resolves, `check_adrs.py` reads each ADR the
   pull request adds against the merge base whose `Date:` is on or after the registry's `from`, and fails one line per
   ADR that no row names as its `feature` (`ADR-<nnnn>`): `FAIL adrs: ADR-<nnnn> has no row in config/signals.toml
   (ADR-1018; setting: config/signals.toml)`. A registry that `metrics.signal_rows` refuses fails once, naming the field
   and never its value. The registry is still read by `metrics.py` alone (`metrics.added_row_problems`). With no
   registry, in every project, personal mode and the clean layout, nothing is read. This amends ADR-0852 decision 3:
   a missing row now fails the pull request that adds the ADR, not only the weekly list.
2. **The draft rows.** `metrics.py --signals --draft` prints one TOML `[[signal]]` block per ADR the weekly list names,
   with `id` (the slug of its title, at most 40 characters), `feature`, `since` (its `Date:`), `kind = "none"` and
   `reason = "(verify) for the builder to state"`, and writes nothing. `signal_rows` refuses a `reason` containing
   `(verify)`, so a pasted draft never passes as it is; the builder states the reason or a real kind.
3. **What a row may say.** Unchanged from ADR-0852 decision 1: a decision of a process, text or test is `none` with its
   reason. This amends ADR-0852 decision 6 only in that the row, not the brief's `Measured:` line, is what a pull
   request is held to; the brief warning stays.
4. **The class stays closed.** `tests/kit/test_signal_rows_required.py` pins the rule in a fixture repository and joins
   `[testing] whole_tests`; this ADR carries its own row, `kind = "none"`.

## Consequences

A kit build that adds an ADR adds one row; an owner's ADR needs its row too. Open pull requests that add an ADR fail at
their next governance run until they add theirs (`Q-B31e-1`, accepted in the brief). The 142 ADRs already merged with no
row are still listed weekly and cleared by their own brief; this rule reads only added ADRs. Projects that install the
kit are not affected: `config/signals.toml` is kit-only.

## Residual

- 2026-12-14: the backlog of rows for ADRs merged before this rule stays with its own brief (B31-6).
