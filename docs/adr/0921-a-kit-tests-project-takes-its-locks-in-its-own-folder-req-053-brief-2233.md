# ADR-0921: A kit test's project takes its locks in its own folder (REQ-053)

- Status: Accepted
- Date: 2026-11-30
- Deciders: maintainers (the owner's direction on found bug #2231, 2026-11-30: "New bug found and understand the bug , create the brief and close the bug")
- Related: brief #2233, found bug #2231, brief #2200, ADR-0910, brief #1971, ADR-0825, ADR-0650, plan #661
- Requirements: REQ-053

Protected classes: `tests/kit/`, `agk.toml`

## Context

`lock.py`'s `lock_folder` puts a lock in `tempfile.gettempdir()` unless `lock_dir` is set, and `Repo.run` in
`tests/kit/conftest.py` passed the host's environment to the script it starts. A test project's lock was the
host's lock, so a `prepush.py` started inside a test without `--no-lock` waited for the `heavy` lock that the outer
prepush holds while it runs the selection (ADR-0910), until `proof_timeout` (#2231, seen on #2208).

## Decision

1. `tests/kit/conftest.py` reads the host's `TMPDIR`, `TEMP`, `TMP`, `AGK_LOCK_TOKEN` and `AGK_LOCK_NAME` at
   import. `Repo.run` (through the new `Repo.env`) drops the two lock variables and sets the three temp variables to
   a `<test folder>.locks` folder beside the test's work tree, outside it, so the tree stays clean. A value a test
   sets itself (`monkeypatch.setenv`, or a keyword of `run`) is kept.
2. `tests/kit/test_run_folders.py`'s one call without `--no-lock` passes it, as its neighbours do.
3. The new `tests/kit/test_prepush_lock_isolation.py` runs every test file that names `prepush.py` as a string,
   two at a time, with a probe holding `heavy` in the host's temp folder and a 60-second limit per file, and fails
   naming any file that waits. It joins `[testing] whole_tests` in `agk.toml`, so it runs on every pull request,
   and the `lock.py` and `prepush.py` map entries, which name every test that names those scripts.
4. `lock.py`, `lock_dir`, `quick_selection` and `proof_timeout` are unchanged; no setting is added. No workflow,
   label, ruleset or required-check change.

## Consequences

A kit test never shares a lock with the run that started it, and a new prepush test that would wait on the host's
lock fails on its own pull request. Every pull request that is not documentation only runs the guard, about a minute
and a half of wall time on two CPUs.

## Alternatives

- Make `lock.py` read a test marker (Q-1 of the brief): rejected, the kit's lock is right for real projects and the
  shared state is the test harness's to isolate.
- Only the one-line fix: rejected, 22 test files start `prepush.py` and the class stays open.

## Residual

- 2026-11-30: a script a test starts with `subprocess` outside `Repo.run` keeps the host's folder; the guard catches
  it when that script is `prepush.py`.
