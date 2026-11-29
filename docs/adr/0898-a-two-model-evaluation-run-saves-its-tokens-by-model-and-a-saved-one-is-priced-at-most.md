# ADR-0898: A two-model evaluation run saves its tokens by model and a saved one is priced at most

- Status: Proposed
- Date: 2026-11-29
- Deciders: maintainers (the owner's yes on brief #2172, 2026-11-29T13:42Z; his `Correction:` on brief #2153)
- Related: ADR-0846, ADR-0847, ADR-0891, ADR-0896, SPEC-0077, REQ-084, brief #2153, brief #2172, plan #661
- Requirements: REQ-084
- Amends: ADR-0891

Protected classes: `agk.toml`, `scripts/agk/`, `tests/kit_dev/`

## Context

The owner's runs name two models, `claude-haiku-5-5` and `claude-opus-5-5`, and the accepted record of 2026-11-29 says
`Cost per accepted feature: unknown`. `eval_run.py cost_of` summed every reply's tokens into one `cost` table, and `priced`
(ADR-0891 decision 2) priced only a run of exactly one model, so a two-model run could never be priced. The kit's `agk.toml` had no
row for `claude-haiku-5-5`: ADR-0891 decision 1 gave no row to a model priced by prompt length, and the provider prices Claude
Haiku 5.5 higher for a prompt over 100,000 tokens.

## Decision

1. **Tokens by model.** `cost_of` also saves `cost.by_model`, one table per model id with its `input`, `output`, `cache_write`
   and `cache_read` sums (a figure not read is `unknown`); the totals of `cost` are unchanged. `record_problems` accepts the key
   and refuses a row out of that form naming `cost.by_model`.
2. **Exact price.** A complete run saved `not priced` with `by_model` is priced by `metrics.usd_of` per model and summed; a
   model with no row, or a kind not an integer, leaves it `unknown`.
3. **A ceiling for older runs.** A complete run of two or more models without `by_model`, each model with a row, is priced from
   its summed tokens at the highest price of each kind among its rows, and the median reads `cost per accepted feature at most
   <x> usd (priced at median)`; a mix with exact runs reads `at most`. The figure is never written into a run file. A one-model
   run keeps ADR-0891's exact pricing.
4. **The Haiku row.** The kit's `agk.toml` gains `[cost.prices.claude-haiku-5-5]` at the provider's prices for prompts over
   100,000 tokens, read on 2026-11-29 from the page the table's comment names, because the saved sums do not split a run by prompt
   length; a cost that includes Haiku tokens is then never under-stated (verify). This replaces ADR-0891 decision 1's "a model
   priced by prompt length has no row" for this one model. As the maintainer's answer to `Q-2172-1` rules, any cost per accepted
   feature whose runs name such a model (`eval_run.AT_MOST`) reads `at most`, whether it was priced when saved or at the median.
5. **The record writer follows.** `eval_record.py write` prices through the same function as `median` (`feature_costs`), so a
   new record shows the cost or the `at most` cost; an accepted record is never rewritten.
6. **Closed.** `tests/kit_dev/test_eval_run.py` and `tests/kit_dev/test_eval_record.py` run `median` and `write` over two-model
   runs with and without `by_model` and assert an exact figure and `at most`.

## Consequences

The owner's saved runs get an `at most` cost without being repeated; a new run gets an exact one where every model has a row. A
Haiku figure is an upper bound while its row holds the long-prompt price, and says so with `at most`. No check, CI job, workflow or installed file changes.

## Residual

- 2026-12-13: the owner confirms the Haiku row's prices against the provider's page (verify); the long-prompt reading and the
  `at most` label are ruled (`Q-2172-1`, answered 2026-11-29T14:13Z).
