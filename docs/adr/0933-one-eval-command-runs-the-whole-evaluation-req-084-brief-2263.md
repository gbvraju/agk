# ADR-0933: One eval command runs the whole evaluation and keeps the reviewer's reasons

- Status: Proposed
- Date: 2026-12-01
- Deciders: maintainers (the owner's yes on brief #2263, 2026-12-01T12:33Z)
- Related: ADR-0846, ADR-0847, ADR-0896, SPEC-0077, SPEC-0072, REQ-084, brief #2263, plan #661
- Requirements: REQ-084

Protected classes: `scripts/agk/`, `evals/`, `tests/kit_dev/`, `agk.toml`

## Context

The 0.67.0 eval record took nine hand commands, one hand delete of a regressed record and a hand copy of a run folder.
Every architecture reason of the six runs of 2026-12-01 marks the layer down for an open stack ADR (`Chosen: none yet`)
and nothing merged: the run stood in for the person's answers but not for the architect's stack choice, the gate or the
merge, so the rubric's first architecture criterion (SPEC-0072 rule 13) could not be met inside a run. `objective()`
ran the gates on the product tree, which in personal mode holds no settings, and recorded three zeros; `read_review()`
dropped each layer's reason.

## Decision

1. **`eval_run.py all`.** `all --adapter COMMAND --said FILE --at <UTC> --out DIR [--by LOGIN] [--minutes N]
   [--products ID,...] [--fresh]` checks the yes once, runs each product (every folder of `evals/`, or the listed ones)
   in name order as `run --resume` does, prints `median DIR`, and, when every product has three complete runs, calls
   `eval_record.write` unchanged and prints its line and, last, the one `eval_record.py accept` command for the person.
   It never accepts and makes no GitHub call. An incomplete product writes no record.
2. **A regressed record is replaced, never accepted.** On regressions `all` prints each one and a `re-run:` line with
   `--products <the regressed products> --fresh`. `--fresh` (only with `--products`) moves the listed products'
   `run-<n>.json` to `run-<n>.json.old` and replaces today's record only while it is `- Status: proposed`; an accepted
   record is refused naming the path class `docs/runs/evals/`.
3. **The stand-in architect.** Each product file's `[answers]` names `stack_choice`; `BUILD_PROMPT` has the stand-in
   accept the stack ADR in its own change before any build, then build each brief on its own branch from the scratch
   product's `main`, foundation first, each done only after `personal.py gate --approve` passes and the branch is
   merged into the scratch `main`. These steps hold for the scratch product and sidecar only (Q-2263-1).
4. **The gates read the sidecar.** `objective()` runs `run_gates.results` on the product's head tree with the sidecar's
   `agk.toml` and `config/` laid over it; a playbook that cannot be read, or no gate at all, records
   `gates: "not-run (setting: <the setting>)"` or `"not-run (path class: <class>)"`, never three zeros.
5. **The reasons are kept.** A run record may carry `reasons`, one string per layer; a record without it still reads and
   resumes. `all` prints, for each layer whose median fell from the last accepted record or is a product's lowest, the
   three reasons, each cut to 300 characters. `median` and the record are unchanged (Q-2263-2: still comparable).
6. **Closed.** A test fails when a rubric criterion names a step (`merged`, `architect`) that `BUILD_PROMPT` does not
   ask for, so a criterion the harness cannot meet is caught when it is written.
7. **The map.** `tests/kit_dev/test_eval_run_all.py` runs the gate runner, so `agk.toml` names it in the `testing.map`
   entries of the gate steps, `eval_run.py`, `eval_record.py` and `evals/**`; no other key of `agk.toml` changes.

## Consequences

One command writes the record and prints the accept command; a regressed product is re-run without hand deletes. No
check, CI job, workflow or installed file changes; `eval_run.py` stays kit-only.

## Residual

- 2026-12-15: the owner runs `eval_run.py all` once and reads whether the architecture reasons still name an open
  architect marker or an unmerged foundation.
