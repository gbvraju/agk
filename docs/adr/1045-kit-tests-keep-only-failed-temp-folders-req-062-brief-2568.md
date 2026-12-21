# ADR-1045: Kit tests keep only failed tests' temporary folders (REQ-062)

- Status: Proposed
- Date: 2026-12-21
- Deciders: maintainers (brief #2568, filed on the owner's word of 2026-12-21T18:05Z and 18:30Z: "yes")
- Related: brief #2568, brief #2554, brief #2233, brief #2563, ADR-0921, ADR-1040, ADR-1043, plan #661
- Requirements: REQ-062

Protected classes: `tests/kit/`, `agk.toml`, `config/` (its signal row)

## Context

Pytest keeps every test's `tmp_path` folder for the last three runs (its defaults `tmp_path_retention_count = 3` and
`tmp_path_retention_policy = all`), and `tests/kit/pytest.ini` set neither. One quick prepush of the kit with 12 workers
left about 4.3 GB, so on a machine whose `/tmp` is a 4.9 GB tmpfs the second run filled it: on 2026-12-20 and again on
2026-12-21 builders' prepush runs stopped for a full temporary folder (root cause `tmp-path-kept`). Builders the steward
starts set `TMPDIR` to the main disk; the scheduled jobs inherit `/tmp`.

## Decision

1. **Only failed tests' folders, of the newest run.** `tests/kit/pytest.ini` sets `tmp_path_retention_policy = failed`
   and `tmp_path_retention_count = 1`. Pytest removes the `tmp_path` folder of each test that passed and keeps the
   folders of failed tests of the newest run only, for reading a failure.
2. **Nothing else changes.** No kit setting is added; the handling of `TMPDIR` and `TEMP_VARS` of
   `tests/kit/conftest.py` (ADR-0921) are unchanged. Every command that runs the kit's tests (`project_tests`,
   `parallel_command`, the selected-test `command` and `coverage` in `agk.toml`) passes `-c tests/kit/pytest.ini`, so
   prepush, CI and a person's run all get it.
3. **The class stays closed.** `tests/kit/test_pytest_retention.py` asserts both options, runs a passing and a failing
   test under the settings and fails on a command of `agk.toml` that runs pytest without `-c tests/kit/pytest.ini`. It
   joins `[testing] whole_tests`.

## Consequences

A kit run leaves only failed tests' folders of one run, so a small temporary folder stays free between runs. The same
tests run; a failed test's folder is still kept. No kit script, workflow, label or required check changes.

## Alternatives

- Set `TMPDIR` to the main disk for every scheduled job: rejected, it moves the growth to another disk and leaves a
  person's run unbounded.
- Delete `/tmp/pytest-of-*` in `prepush.py`: rejected, a direct run of the tests would still fill the folder, and a
  failed test's folder would be lost.
- `tmp_path_retention_policy = none`: rejected, a failed test's folder is the evidence for reading a failure.

## Residual

- 2026-12-21: measured after the change only by the next scheduled builder run on the owner's laptop (`df -h /tmp`);
  no signal line counts it.
