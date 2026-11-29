# ADR-0879: A test that sweeps a folder of kit scripts is selected by a change of any script there

- Status: Proposed
- Date: 2026-11-29
- Deciders: maintainers
- Related: SPEC-0055, ADR-0853, ADR-0220, ADR-0239, ADR-0393, ADR-0650, brief #2127, #2123, #2121
- Requirements: REQ-016

Protected classes: `scripts/agk/`, `tests/kit_dev/`, `agk.toml`

## Context

#2121 (brief #2039) merged green on a selected run (`62 test files`), and the default branch's full run then failed
`tests/kit/test_over_cap_builder.py` (#2123). That test reads `SCRIPTS.glob("*.py")` over `scripts/agk/` and names no
script by its exact path. Under `balanced` a covered file adds only the tests that name its exact path (ADR-0853
decision 1), so a test that reads every file of a folder was never selected by a change of one of them.
`python3 scripts/agk/test_plan.py --base 11b3213d --head c3a80f7b` showed the 62 files without it. Of the kit's
691 test files, 55 glob `*.py` and name `scripts/agk`. On main, a change of the covered `stalls.py` selected 6 of them.

## Decision

1. A sweep is a test file whose text holds a `glob` or `rglob` call with a quoted pattern that holds `*` and ends
   `.py`, and that names the folder as a path word (a literal or a join of quoted literals). `impact.sweeps` reads
   them in one `git cat-file --batch` at the head, and only when a change touches a sweep folder.
2. The sweep folders are `SWEEP_FOLDERS` in `impact.py`: `scripts/agk` and `scripts/agk/gates`. Under every profile
   but `thorough` (already full), and with no `always_full` hit, a changed `.py` file directly in one of these folders
   (added, edited or deleted) selects each sweep of that folder. The test prints
   `file: <test> (sweeps the folder of <file>)`. The step only adds tests. ADR-0853 still holds for exact paths.
3. A guard in `tests/kit_dev/test_intelligent_testing.py` reads every kit test file with a copy of the selection's
   pattern (`SWEEP_CALL`), so it finds the same sweeps the selection reads. It fails,
   naming each test file, when a one-script change of `scripts/agk/stalls.py` does not select a sweep of
   `scripts/agk`. A planted sweep that the selection misses (with `SWEEP_FOLDERS` emptied) is named.
4. The `agk.toml` comment on `pr_tests` now says what this repository's pull requests run: a selection, the sweeps
   and `whole_tests`. Main and a release run the full suite.
5. No setting is added. `pr_tests = "full"` is unchanged. A project without a `[testing]` table selects as before.
   A value outside a setting's form keeps today's refusal, which names the setting.

## Consequences

A change of one kit script now selects about 49 more test files than on main. The selection of 11b3213d..c3a80f7b
grows from 62 to 104 files and holds `test_over_cap_builder.py`. A change that touches no sweep folder selects as
before. A new sweep test is selected from its first commit. The guard names a sweep that the pattern finds and the selection
does not select (a folder dropped from `SWEEP_FOLDERS`, a broken step). A sweep written another way is missed by both
(Residual).
Adding a sweep folder changes this check and takes an ADR (principle 11).

## Residual

A sweep over `docs/` or another folder that is not a kit script folder is out of scope. A folder listed by
`iterdir`, `listdir`, `os.walk` or a bare `"*"` glob is not read as a sweep: these list temporary fixture folders in
more than 100 kit tests, and reading them would select most of the suite. A sweep of `scripts/agk` with `rglob` is
not selected by a change under `scripts/agk/gates/` unless it also names `scripts/agk/gates`. A test that names
`scripts/agk` and globs `*.py` in another folder is selected too: an over-selection, never a miss.
