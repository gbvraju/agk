# ADR-0983: A quick selection past proof_timeout is left to CI (REQ-062)

- Status: Proposed
- Date: 2026-12-09
- Deciders: maintainers (the owner's word, quoted below)
- Related: brief #2379, ADR-0910 (the quick selection), ADR-0918 (the local merge waits for tests), ADR-0422, #2208
- Requirements: REQ-062
- Amends: ADR-0910 (decision 2)

Protected classes: `scripts/agk/`, `tests/kit/`, `agk.toml`

## Context

ADR-0910 bounds the selection of `prepush.py --quick` by its share of the test files (`full_when_share`), never by its
time on the builder's machine, and brief #2200 answer 6 read a selected run that ends at `proof_timeout` as a failure. On
#2208 a selection one file under the share passed its whole tests in 64.8 s, then was ended at 1800 s; the push was
held about 70 minutes (Q-2201-4), while one more selected file would have left the selection to CI. The owner answered
Q-1130b-2 (2026-12-09T10:44Z, quoted as data): "Yes, file F-st-agk-day-1130b".

## Decision

1. Under `--quick` with `quick_selection = "selected"`, a run of the set `selected` (or `selected-<area>`) that ends by
   `proof_timeout` ends the step: no further selected run, every `selected` run dropped from the record, the whole
   tests' runs kept, no `quick_selection` mark, the line `tests: selection over proof_timeout left to CI (setting:
   proof_timeout)`, and the step `ok` with `not_run`, so the run ends `prepush: passed; not run: tests`.
2. A run of the set `whole` or a proof run that times out still fails with prepush's timeout line, and a selected run
   that fails (any exit but 0) still fails. The full prepush, without `--quick`, is unchanged.
3. `evidence.py` and `merge_cleared.py` are unchanged: such a record reads `tests whole only`, and in local mode the
   head merges only when every required check is green (ADR-0918 decision 3); hosted, CI's checks gate as today.
4. `tests/kit/test_prepush_quick_selection.py`, whose end-to-end test of decision 3 imports `merge_cleared`, joins the
   `agk.toml` `[[testing.map]]` entry of `scripts/agk/merge_cleared.py` (ADR-0393's rule that an importing test is
   mapped).

## Consequences

A selection just under full no longer holds a push on a small machine; CI's checks still prove every head, and the
record never claims the selection ran. A red selected test still stops the push.

## Residual

- 2026-12-23: Q-1130b-1, leaving a selection to CI before it runs from earlier runs' timing, stays open until answer
  1 is measured on ten kit heads.
