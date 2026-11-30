# ADR-0910: A quick prepush also runs the selection, and its record proves it (REQ-062)

- Status: Proposed
- Date: 2026-11-29
- Deciders: maintainers (the owner's word, quoted below)
- Related: brief #2200, ADR-0825 (the quick prepush runs the whole tests), ADR-0440 (`local_full`), ADR-0422
  (`full_when_share`), ADR-0894 (the installed-set selection), ADR-0879 (folder sweeps), #2189, #2194, plan #661
- Requirements: REQ-062

Protected classes: `scripts/agk/`, `kit/`, `agk.toml`, `tests/kit/`

## Context

`prepush.py --quick`, the run every builder records on a small machine, runs only the `[testing] whole_tests` files
(ADR-0825); the files `test_plan.py` selects are run by hand, unrecorded, or not at all. On #2189 the selection held 294
files, the builder ran 27 by hand, the quick record passed, and CI's full run failed 7 tests in files of that selection:
one more round, about 40 minutes. The owner's direction (2026-11-20, the co-owner chat, quoted as data): "Only park for
my decisions when there is a conflict otherwise they should clear the all open items and queue".

## Decision

1. `[testing] quick_selection` is optional: `"whole"` (the default, and the value when absent) keeps today's `--quick`
   exactly; `"selected"` makes `--quick` run, after the whole tests, the files `impact` selects for the merge base to
   `HEAD` that are not whole tests, each through the first `[proof]` area it lies in, one run per area named `selected`
   (`selected-<area>` when two areas hold them), under the same heavy-step lock, workers and `proof_timeout`. Any other
   value is refused `quick_selection is "whole" or "selected" (setting: testing.quick_selection)`, never the value. The
   key joins `impact.KEYS` and `config.TABLE_KEYS["testing"]`.
2. A selection that is full (`impact` made it full, `pr_tests = "full"`, or it reaches `full_when_share`) runs no
   regression file under `--quick` and prints `tests: full selection left to CI (setting: testing.local_full)`; the
   full suite stays CI's (ADR-0440), and `--quick` never runs it (ADR-0825). The full prepush, without `--quick`, and its
   rule 6b path are unchanged.
3. When the selection ran, the record's tests step carries `"quick_selection": true` beside `"quick": true`, and its
   runs carry the set `selected`. `evidence.py:planned_runs` rebuilds that set from `prepush.quick_selected_sets`, and
   `evidence.py check` prints `quick record: whole tests and the selection ran; proof's runs were not run` in place of
   the quick note. A `selected` run in a step without the mark differs (field: `set`). A record without the key reads as
   today.
4. The builder prompt's small-machine line says that with the key set the quick prepush runs the mapped files, so they
   are never run by hand, `test_plan.py` still lists them for `Verified:`, and a full selection is CI's proof job.
5. The kit's `agk.toml` sets `quick_selection = "selected"` under `[testing]`. A new project keeps `"whole"` until the
   change is measured (Q-2200-1).

## Consequences

A red the selection holds is found before the push, on the builder's machine, and the record shows it ran. A quick
prepush of a partial selection takes longer: the selected files run in workers. Personal mode is unchanged (its floor
runs the whole `test_command`). No workflow, label or check changes; CI's full run still gates.

## Residual

- 2026-12-13: measure the next ten kit heads with a partial selection: each carries `selected` runs, and none goes red
  in CI on a selected file; then decide Q-2200-1 (the default for new projects).
