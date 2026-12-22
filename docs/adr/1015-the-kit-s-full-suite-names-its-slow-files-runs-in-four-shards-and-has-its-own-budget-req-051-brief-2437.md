# ADR-1015: The kit's full suite names its slow files, runs in four shards and has its own budget

- Status: Proposed
- Date: 2026-12-22
- Deciders: maintainers (the owner's yes on brief #2437, 2026-12-10T10:48Z)
- Related: SPEC-0044, SPEC-0055, REQ-051, brief #2437, ADR-0220, ADR-0232, ADR-0305, ADR-0328, ADR-0505, plan #661
- Requirements: REQ-051

Protected classes: `scripts/agk/`, `kit/`, `agk.toml`, `tests/kit/`, `config/`

The proposed workflow file `.agk/workflow-proposals/governance.yml` is a proposal the owner applies to
`.github/workflows/governance.yml` (ADR-0505); the `config/` change is the ADR's row in `config/signals.toml` (ADR-1018).

## Context

The weekly metrics of W49 (#2343) said `full suite: median 1439s; budget_seconds 300; 45 runs; slowest: unknown;
workers: unknown`. The kit's only full run is the governance push run on the default branch (median 1424 s over 12 runs,
1199 to 2230 s). The budget of 300 s is the projects' default (ADR-0220), which the kit never set for itself; the kit's
command printed no durations table and, with `-q`, xdist prints no workers line, so the line could name neither. Four
workers are already on (ADR-0305); more speed needs more runners.

## Decision

1. **Slow files.** The kit's command (`AGK_KIT_SUITE`, `kit/agk-kit.mk`) adds `--durations=0 --durations-min=0.5`.
   `metrics.timing_of_log` adds `(tests of <s> s or more)` after the slowest list when the printed command carries
   `--durations-min=<s>`.
2. **Workers.** `metrics.timing_of_log` reads the workers from the printed pytest command's `-n <k>` when the log has no
   `<n> workers [<m> items]` line.
3. **Shards.** `project_tests.shard_files(files, index, count, size)` sorts the files by path, gives them longest-first
   by size (bytes) to the shard with the least total, ties by index, so the same files and count give the same shards on
   every machine. `kit/agk-kit.mk` reads `AGK_SHARD=<i>/<n>` (whole numbers, 1 <= i <= n <= 16): a full run then runs
   only shard i's test files, one pytest call per folder (`tests/kit`, then `tests/kit_dev`, each with its own
   conftest), a failed call still running the next, after the line `tests: shard <i> of <n>, <k> test files`. A
   malformed value fails the target with `tests: AGK_SHARD is <i>/<n> with 1 <= i <= n <= 16 (setting: AGK_SHARD)`.
   Without it the run is today's. A selected run (a pull request) ignores a valid value.
4. **The workflow proposal.** `.agk/workflow-proposals/governance.yml` is the whole governance workflow with, on a push,
   the step `Tests of the checks` skipped where `kit/agk-kit.mk` exists and a job `kit-suite` (matrix `shard: [1, 2, 3,
   4]`, `fail-fast: false`, the `AGK_ACTIONS` and paused conditions of the job `governance`) whose step `Kit suite
   shard` runs `AGK_SHARD="$SHARD/4" make -f agk.mk agk-test`. Its steps have names no step of the job `governance`
   has, so the tests that read that job's steps by name read the same steps. Pull requests and the merge queue are
   unchanged. In a project the job's steps after the checkout are skipped and `Tests of the checks` runs on a push as
   before. The owner applies it with `/agk:workflow-apply` (Q-2437-1).
5. **Metrics read the shards.** `metrics.push_test_step`: a push run with `kit-suite` jobs counts its longest shard's
   `Kit suite shard` step as the run's seconds; one shard unread makes the run `unknown`; all shards skipped is a run
   that did not run tests. A run with no shard job is read as before (`pr_test_step`).
6. **The kit's budget.** `agk.toml` `[testing] budget_seconds = 600`: four shards of about 1424 s of four-worker work
   each, plus set-up, leave about 400 to 550 s (Q-B30-1). `impact.DEFAULT_BUDGET` (300) and the template are unchanged.

## Consequences

The push run's tests fall from about 24 minutes to the longest shard once the proposal is applied; no test is removed
or skipped; the weekly line names the slowest files and the workers, so an over-budget week has its input. About six
more runner minutes per push for the shards' set-up. A project keeps its 300 s default and its own command; a project's
push run gains four `kit-suite` jobs that only check out (Q-2437-2).

## Residual

- Q-B30-1: 600 s now, measured; lowered by ADR once the slow files are sped up.
- Q-B30-2: no `[testing] shards` setting for projects now.
- Q-B30-3: four shards.
- Q-2437-2: the four short `kit-suite` jobs of a project's push run (no kit file: checkout only); a job-level condition
  cannot read a file (verify).
