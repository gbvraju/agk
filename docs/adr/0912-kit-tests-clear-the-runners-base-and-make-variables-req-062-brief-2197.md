# ADR-0912: Kit tests clear the runner's base and make variables (REQ-062)

- Status: Proposed
- Date: 2026-11-29
- Deciders: maintainers (the owner's word on brief #2197, 2026-11-29T18:49Z: "Yes, file all six with amendment 264")
- Related: brief #2197, ADR-0776, ADR-0699, ADR-0393, brief #914, plan #661
- Requirements: REQ-062

Protected classes: `tests/kit/`

## Context

The kit test process inherited the runner's `AGK_BASE`, `GITHUB_BASE_REF`, `CI`, `MAKEFLAGS` and `MAKELEVEL`, so
a test passed on the builder's machine and failed only in CI (#2121, #2122; root cause `runner-env-in-tests`).
Each was fixed in one test, and the class stayed open.

## Decision

1. `tests/kit/conftest.py`, in the `AGK_KIT_TESTS == "1"` branch beside the `GITHUB_ACTIONS` pop, pops
   `AGK_BASE`, `GITHUB_BASE_REF`, `CI`, `MAKEFLAGS`, `MAKELEVEL` and `MFLAGS` from `os.environ` at collection.
2. A test of a CI reading sets the variable itself with `monkeypatch.setenv`.
3. `Repo.run`'s filter and the two local fixes stay. `AGK_KIT_TESTS` unset collects nothing and pops nothing;
   `[testing] always_full`, `--base`, local and personal modes are unchanged.
4. Path class changed: `tests/kit/` (`conftest.py`, the new `test_conftest_env.py`). No workflow, label,
   ruleset or required-check change.

## Consequences

A kit test's result no longer depends on the runner's environment. A test that relied on a runner value now
sets it itself. `CI` is cleared in-process as `Repo.run` already did for subprocesses (`Q-2197-1`).

## Alternatives

- Another per-test filter: rejected, the class is seen twice and each filter covers one test.

## Residual

- 2026-11-29: none.
