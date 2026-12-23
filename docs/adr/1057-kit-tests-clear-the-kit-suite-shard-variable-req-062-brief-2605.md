# ADR-1057: Kit tests clear the kit-suite shard variable (REQ-062)

- Status: Proposed
- Date: 2026-12-23
- Deciders: maintainers (the router's red-branch brief #2605, head fd445ecb, check `kit-suite (1)`)
- Related: brief #2605, ADR-0912 (brief #2197), ADR-1015 (brief #2437, pull request #2586), ADR-1056 (brief #2597)
- Requirements: REQ-062
- Amends: ADR-0912

Protected classes: `tests/kit/`, `docs/` (this record), `config/` (its signal row)

## Context

Pull request #2586 (ADR-1015) runs the kit's full suite on a push to the default branch as `AGK_SHARD=<i>/4 make -f
agk.mk agk-test`. The kit test process kept `AGK_SHARD`, so each test of `tests/kit/test_kit_suite_selection.py` that
runs its fixture's own `make agk-test` ran one shard of that fixture instead of its full suite, and seven tests failed
in `kit-suite (1)` on fd445ecb once ADR-1056 made a red shard visible. It is ADR-0912's class (root cause
`runner-env-in-tests`): a runner variable that reaches a kit test.

## Decision

1. `tests/kit/conftest.py` pops `AGK_SHARD` at collection in the one loop that pops ADR-0912's names, in the
   `AGK_KIT_TESTS == "1"` branch. A test of sharding sets it itself, as `tests/kit/test_kit_suite_shards.py` already
   does in its child's environment.
2. `tests/kit/test_conftest_env.py` reads the job `kit-suite` of `.github/workflows/governance.yml` and asserts that
   each `AGK_*` variable it sets (an `env:` key or an assignment on a `run:` line) is in that loop, so the next such
   variable fails on its own pull request and not on the default branch.
3. Nothing else changes: ADR-0912's names, `Repo.run`'s filter, the per-test `drop` tuples, `tests/kit_dev/`, the
   workflow and the shard count stay as they are.
4. Path classes changed: `tests/kit/` (`conftest.py`, `test_conftest_env.py`), `docs/` (this record) and `config/`
   (the signal row `kit-tests-clear-shard-variable` in `config/signals.toml`, `kind = "none"`, ADR-1018). No
   workflow, label, ruleset or required-check change.

## Consequences

A kit test's `make agk-test` runs its full fixture suite in every shard, and `kit-suite (1)` passes again. A variable
the `kit-suite` job adds later must join the loop in the same pull request.

## Alternatives

- Add `AGK_SHARD` to the `drop` tuple of `test_kit_suite_selection.py` alone: rejected, a per-test filter, which
  ADR-0912 rejected for this class.
- Unset `AGK_SHARD` in `kit/agk-kit.mk` before pytest: rejected, it changes an installed file for a test-only leak.

## Residual

- 2026-12-23: measured after the merge by the next push run on the default branch: `kit-suite (1)` passes.
