# ADR-1057: An inner kit test run is never a shard, and the shards have the history (REQ-051)

- Status: Proposed
- Date: 2026-12-23
- Deciders: maintainers (brief #2600, filed on the owner's word of 2026-12-23T06:17Z: "yes")
- Related: SPEC-0044, REQ-051, brief #2600, brief #2437, brief #1032, ADR-1015, ADR-0505, ADR-1043, plan #661
- Requirements: REQ-051
- Amends: ADR-1015 (the job `kit-suite`'s checkout)

Protected classes: `tests/kit/`, `.github/workflows/`, `.agk/workflow-proposals/`, `docs/`, `config/`

The `.github/workflows/` change is one setting of the job `kit-suite` in `.github/workflows/governance.yml`, proposed as
the whole file at `.agk/workflow-proposals/governance.yml` for the owner's `/agk:workflow-apply` (ADR-0505); no session
changes `.github/workflows/`. The `config/` change is this ADR's row in `config/signals.toml` (ADR-1018).

## Context

The first push run of the job `kit-suite` (brief #2437, ADR-1015) on main e2a87343 failed in all four shards while the
job `governance` passed on the same commit. Two causes, found only in the shards:

1. **History.** The job's `actions/checkout` sets no `fetch-depth`, so it fetches one commit; the job `governance` sets
   `fetch-depth: 0`. The tests that read an older release or the kit's hashes from the history fail
   (`tests/kit_dev/test_uninstall.py`, `tests/kit_dev/test_kit_hashes.py`).
2. **The shard setting leaks.** The shard runs `AGK_SHARD="$SHARD/4" make -f agk.mk agk-test`, and `kit/agk-kit.mk`
   reads `AGK_SHARD` from the environment. Two test helpers start an inner `agk-test` run with the caller's environment
   less a list of names that leaves `AGK_SHARD` out (`run` of `tests/kit/test_kit_suite_selection.py`, `run_suite` of
   `tests/kit/test_kit_suite_workers.py`), so the inner run is a shard too and runs one test file or none.

## Decision

1. **The helpers drop the shard.** Both helpers add `AGK_SHARD` to the names they drop before an inner `agk-test` run,
   beside `AGK_TEST_WORKERS` (brief #1032). An inner run is never a shard of the outer job; a test that means to run one
   shard sets `AGK_SHARD` itself after the drop, as `make_test` of `tests/kit/test_kit_suite_shards.py` does.
2. **The shards check out the whole history.** The job `kit-suite`'s checkout sets `fetch-depth: 0`, as the job
   `governance` does. It is proposed as a file and applied by the owner; governance fails while the proposal is on the
   head (ADR-0505), so it never reaches the default branch unapplied.
3. **The class stays closed.** `tests/kit/test_kit_suite_shards.py` reads every function of `tests/kit/` and
   `tests/kit_dev/` that runs `agk.mk`'s `agk-test` (not as a dry run) and fails on one that names no `AGK_SHARD` in a
   list of names, unless it is listed in `NO_KIT_MAKEFILE` with its reason (a project tree, with no `kit/agk-kit.mk`, reads
   no shard). It also reads every workflow job that runs `make -f agk.mk agk-test` (a proposal on the branch standing for
   its workflow) and fails on one whose checkout lacks `fetch-depth: 0`.

## Consequences

The push run's four shards run the same tests as one full run and tell the truth again. A local `make agk-test` without
`AGK_SHARD` is unchanged; with it set, the inner runs of the kit's own tests stay whole. The history adds seconds to each
shard's checkout and no runner minutes of note. On a shallow clone elsewhere the history tests fail as before, naming the
history. No kit script, setting, label or required check changes.

## Alternatives

- Clear `AGK_SHARD` for every kit test in the machine pin (`tests/kit/machine_pin.py`, ADR-1043): rejected for this
  change, the brief names the two helpers and the drop list is where each helper already states what it keeps out; the
  class test catches a new helper either way.
- Mark the history tests to skip on a shallow clone: rejected, it would hide the shards' missing history (principle 11).
- Run the shards without workers or as one job: rejected, it undoes ADR-1015's push-run time.

## Residual

- 2026-12-23: the class test reads Python helpers only; a shell or makefile that starts `agk-test` inside a test is not
  read. None exists on this branch's base.
