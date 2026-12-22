# ADR-1048: A kit test fixes the day it names and never reads the clock at import (REQ-071)

- Status: Proposed
- Date: 2026-12-22
- Deciders: maintainers (brief #2577, filed on the owner's word of 2026-12-22T04:30Z and 05:08Z: "yes")
- Related: brief #2577, brief #2346, ADR-0970, SPEC-0064 rule 5, plan #661
- Requirements: REQ-071

Protected classes: `scripts/agk/`, `tests/kit/`, `tests/kit_dev/`, `docs/`, `config/` (its signal row)

## Context

The `governance full` run of main 843483c3 (run 50927258872) started at 2026-12-21T23:39Z and ended after midnight UTC.
`tests/kit_dev/test_eval_run_all.py` fixed `DAY` from the clock when the file was collected, and `eval_run.py all`
read the clock again when it named the record, so four tests compared `Gate: SHIP 2026-12-22` with
`Gate: SHIP 2026-12-21`; main stayed red until the job was rerun. The same class, a test that reads the clock at
import, was found in five other kit test files.

## Decision

1. **One day function.** `eval_run.today()` is the one read of the day that `all` names, as `date -u`;
   `all_command` calls it.
2. **The tests fix it.** The stub fixture of `tests/kit_dev/test_eval_run_all.py` sets `eval_run.today` to an invented
   day, `DAY`, and every assertion compares that day. No assertion is weakened. One test runs `all` with the script's
   clock at 00:00:30Z of the day after `DAY` and gets the same gate, record and accept line.
3. **The class stays closed.** `tests/kit/test_clock_reads.py` lists every read of `datetime.now`, `datetime.utcnow`,
   `datetime.today`, `date.today` or `time.time` that runs at import in `tests/kit` and `tests/kit_dev` (module and
   class bodies, default values and decorators; not function bodies) and fails on any read its known list does not
   name. The known list holds the five reads found when the check was added, by path and call; it only shrinks, and
   an entry no longer found fails too.

## Consequences

A hosted run or a prepush that crosses midnight UTC gives the same results as one that does not, for the eval tests.
A test that wants the real clock reads it inside the test. The five known reads stay until a brief fixes their files;
no kit setting is added and no product code changes.

## Alternatives

- Read `DAY` inside each test from the real clock: rejected, the script reads the clock again later, so a run across
  midnight can still compare two days.
- Pass the day as an option of `all`: rejected, it adds an option the person never needs.
- Fix the five other files in this change: left out, they are outside the brief's `Touches:`.

## Residual

- 2026-12-22: measured by governance runs that cross midnight UTC: none red for a day read twice.
