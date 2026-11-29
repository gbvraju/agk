# ADR-0896: A stopped evaluation resumes and keeps its complete runs

- Status: Proposed
- Date: 2026-11-29
- Deciders: maintainers (the owner's yes on brief #2164, 2026-11-29T07:18Z)
- Related: ADR-0846, ADR-0891, SPEC-0077, REQ-084, brief #2164, plan #661
- Requirements: REQ-084

Protected classes: `scripts/agk/`, `tests/kit_dev/`

## Context

`eval_run.py run` writes `run-<n>.json` after each of its three runs, but refuses an `--out` that already holds the
product and always runs 1 to 3; `run_one` makes `scratch-<n>` with `mkdir(parents=True)`, which fails on a folder a
stopped run left. A run takes up to `--minutes` (240 by default) a session, so a machine that stops after run 1 loses
hours of complete work: on 2026-11-29 the owner's laptop restarted with booking-web at one complete run of three.

## Decision

1. **`--resume`.** `run --resume` (a flag, given at most once) allows an `--out` that holds the product. For each run
   `n`, a `run-<n>.json` is kept, printed `run <n>: kept`, when it reads as JSON, `record_problems` finds nothing, its
   `status` is `complete`, its `kit.sha` is the kit's sha now and its `models` pass `tier_ok` against
   `[models.names] strongest`. Every other run is run again after its leftover `scratch-<n>` folder is removed:
   a missing or `incomplete` run silently, another sha printed `run <n>: another kit, run again`, another tier model
   `run <n>: another tier model, run again`, and a file that is not a record `run <n>: unreadable, run again`, the old
   file kept beside it as `run-<n>.json.old`.
2. **Never a guess.** A kit sha of `unknown` (git could not read it) matches no record, so every run is run again.
3. **As today.** Without `--resume` the refusal stays and names `--resume`. Every other option, the CI refusal, the
   yes rule and the team `review_mode` rule are unchanged; `--at` is the resume's own time; a kept run keeps its saved
   cost and a run made again is priced now. All three kept: nothing runs, `ok eval: <product>: 3 runs kept`.
4. **The adapter.** A complete run made by another adapter is kept: the record does not hold the adapter, and the tier
   check stands for the model (`Q-2164-1`).
5. **Closed.** `tests/kit_dev/test_eval_run.py` stops the loop at run 2 (a stub adapter that kills its parent) and
   resumes it, asserting run 1 is kept byte for byte and runs 2 and 3 run, so a change that loses kept runs fails.

## Consequences

A stopped evaluation loses only its unfinished run. No check, CI job, workflow or installed file changes; `eval_run.py`
stays kit-only.

## Residual

- 2026-12-13: the owner resumes the stopped booking-web evaluation with `--resume` and confirms run 1 is kept.
