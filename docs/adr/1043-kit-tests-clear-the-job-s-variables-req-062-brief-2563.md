# ADR-1043: Kit tests clear the job's variables (REQ-062)

- Status: Proposed
- Date: 2026-12-21
- Deciders: maintainers (brief #2563, filed on the owner's word of 2026-12-21T05:17Z: "yes")
- Related: brief #2563, brief #2554, ADR-0912, ADR-0921, ADR-0662, ADR-1040, plan #661
- Requirements: REQ-062
- Amends: ADR-1040 (decision 1)

Protected classes: `tests/kit/`, `config/` (its signal row)

## Context

A launcher names each job's role, session, work item and tier in the job's environment. The machine pin of ADR-1040
cleared the machine's variables but not these, so a kit test inherited the role of the job that ran it: inside a builder
job `packs.py` refused, as it should, and 14 tests failed that pass in a person's shell (root cause `job-vars-in-tests`).

## Decision

1. **The pin clears the job's variables too.** `VARIABLES` of `tests/kit/machine_pin.py` also names every variable
   `launch.py`, `conductor.py` and `start-session-local.sh` set on a job: `AGK_AGENT`, `AGK_ROLE`, `AGK_SESSION`,
   `AGK_BRIEF`, `AGK_BUILD`, `AGK_PR`, `AGK_SHA`, `AGK_KIND`, `AGK_JOB_KIND`, `AGK_ITEM`, `AGK_HEAD`, `AGK_TIER`,
   `AGK_EFFORT`, `AGK_MODEL`, `AGK_MODEL_FAST`, `AGK_FALLBACK`, `AGK_SHOW_JOBS`, `AGK_STEWARD_START` and
   `CLAUDE_CODE_ENABLE_AWAY_SUMMARY`. The Python children of a test inherit the cleared environment.
2. **None of them is kept.** No test reads one from outside; a test that needs a role or a session sets it itself. The
   lock's token and name are not a launcher's: `tests/kit/conftest.py` keeps them, as ADR-0921 decided.
3. **The class stays closed.** `tests/kit/test_machine_pin.py` reads the names from the three launchers and fails on one
   that is neither cleared nor named, with its reason, in its `KEPT_JOB_VARIABLES`.

## Consequences

A kit test gives the same result inside a builder, conductor, reviewer or steward job as in a person's shell. No kit
script, setting, workflow, label or required check changes: `packs.py` still refuses a builder.

## Alternatives

- Clear only `AGK_AGENT` and `AGK_ROLE`: rejected, the next test that reads another one reopens the class.
- Clear every variable that starts `AGK_`: rejected, it drops the lock token and `AGK_KIT_TESTS`, which the run needs.
- Unset the variables in `prepush.py`: rejected, a direct run of the tests in a job would still fail.

## Residual

- 2026-12-21: the class test reads the three launchers brief #2563 names; `start-session-windows.ps1` is not read.
