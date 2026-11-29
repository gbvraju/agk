# ADR-0891: The kit prices its own evaluation runs and the median prices a saved run

- Status: Proposed
- Date: 2026-11-29
- Deciders: maintainers (the owner's yes on brief #2153, 2026-11-29T05:54Z)
- Related: ADR-0544, ADR-0846, ADR-0847, SPEC-0077, REQ-084, brief #2153, plan #661
- Requirements: REQ-084
- Amends: ADR-0846 (decision 4)

Protected classes: `agk.toml`, `scripts/agk/`, `tests/kit_dev/`

## Context

SPEC-0077 rule 9 asks the evaluation for a cost per accepted feature. On main at 09e8b1e4 the kit's own `agk.toml` had no
`[cost]` table, so `eval_run.py run` saved `usd = "not priced (setting: cost.prices)"` in every record (`cost_of`), and
`median` took only the saved `usd`, so all three payments-api runs printed `cost per accepted feature unknown` although
each record kept its token sums by kind and its `models`. ADR-0544 decision 5 says the kit ships no price; it is about the
project's `agk.toml` (`kit/templates/agk.toml`), and the kit's own `agk.toml` is never installed.

## Decision

1. **The kit prices its own runs.** The kit's `agk.toml` gains one `[cost.prices.<model>]` row (`input`, `output`,
   `cache_write`, `cache_read`, USD per million tokens) per current model id with one published price, read on the build
   day from the provider's pricing page, which a comment names with the read date; `cache_write` is the 5-minute write
   price (verify). A model priced by prompt length has no row. `kit/templates/agk.toml` gains none (ADR-0544 holds for
   projects).
2. **The median prices a saved run.** `eval_run.py median` reads `metrics.cost_prices` of the kit once; a malformed table
   or a negative price is refused naming `cost.prices` or `cost.prices.<kind>`, never the value, exit 2. A complete run
   whose `usd` is `not priced (setting: cost.prices)`, whose `models` holds exactly one model with a row and whose four
   token kinds are integers is priced by `metrics.usd_of` from its saved sums for the report only; no record file is
   rewritten. The line then reads `<product> cost per accepted feature <x> usd (priced at median)`.
3. **Never a guess.** Two or more models, a model with no row or a kind `unknown` stay `unknown`, never 0. A run priced
   when saved keeps its `usd`; a mix gives one median over all three runs, marked.
4. **Closed.** `tests/kit_dev/test_eval_run.py` runs `median` over unpriced records with a priced row and asserts a
   number, so a change that drops the pricing fails the kit's tests.
5. **Wiring.** The kit's `[testing]` map entry for `scripts/agk/metrics.py` names `tests/kit_dev/test_eval_run.py`,
   which now imports it (`tests/kit/test_always_full_infra.py`).

## Consequences

The three saved payments-api runs get a cost without being repeated. `eval_record.py write` still takes the saved `usd`
only; a record written from unpriced runs shows the cost as before until it does the same (brief #2153 names only
`median`). No check, CI job, workflow or installed file changes.

## Residual

- 2026-12-13: the owner confirms the model ids his saved runs name and the prices (`Q-2153-1`); a row for any other id
  is added by a pull request with an ADR.
