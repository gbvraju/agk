# ADR-0970: Each eval record carries a SHIP, REVIEW or HOLD gate, skips an unchanged kit and checks its tools first

- Status: Proposed
- Date: 2026-12-07
- Deciders: maintainers (the owner's yes on brief #2346, 2026-12-07T20:56Z)
- Related: ADR-0846, ADR-0847, ADR-0896, ADR-0898, ADR-0933, ADR-0960, SPEC-0077, REQ-084, brief #2346, plan #661
- Requirements: REQ-084

Protected classes: `scripts/agk/`, `tests/kit_dev/`, `docs/`

## Context

Release 0.68.0 waited about 68 hours for the owner to run and read an eval record by hand. A record says only its
regression lines: it gives no verdict on whether it is ready, cannot tell a fall in every run from a fall in one, still
compares with the last accepted record after the rubric changed (the 2026-12-04 run), spends a whole evaluation (about
102 usd on 2026-12-06) on a kit that has not changed, and finds a missing gitleaks only when a build fails.

## Decision

1. **The gate.** `eval_record.record_gate(root, record, runs)` gives each record written by `write` one
   `- Gate: SHIP`, `- Gate: REVIEW (<reasons>)` or `- Gate: HOLD (<reasons>)` line, and `- Consistency:`, both before
   `- Regressions:` and both fields of `parse` (never regression lines). HOLD: a regression of `compare`, each named
   with the product, the layer, the score, the three runs, their spread and `in all three runs` or
   `mixed runs: re-run with --fresh`; it is never accepted (SPEC-0077 rule 10, unchanged). REVIEW: no regression but
   missing or invalid evidence: the first record, a last accepted record on another rubric digest
   (`rubric changed since <date>`), an incomplete product, a cost per accepted feature `unknown`, or an objective figure
   `unknown`. SHIP: none of these. A REVIEW record is still accepted on the owner's plain yes, as today.
2. **Consistency.** pass@3 counts a product's acceptance ids (from `evals/<id>/product.toml`) accepted in at least one
   complete run, pass^3 those accepted in all three; the change from the last accepted record is shown when it has the
   field. A pass^3 change never makes HOLD by itself (Q-1208a-2).
3. **Spread.** `all` prints each slice whose runs differ with `spread <max-min>`, and the largest spread per layer over
   the last accepted record's run cells. `tolerance` is unchanged; the line is the maintainers' evidence (Q-S0077-13).
4. **`--if-changed`.** `all ... --if-changed` prints `unchanged: the record of <date> holds kit <sha8>; no run` and
   exits 0, before the yes is read, when a record names the same `- Kit: <version> at <sha>` as `kit_of()`; an accepted
   record of today on another kit is refused naming the path class `docs/runs/evals/` (exit 1); a proposed one is
   replaced. Without the flag `all` is unchanged.
5. **`preflight`.** `eval_run.py preflight --adapter COMMAND --out DIR` reads files and `PATH` only and prints one line
   per missing need (setting `CI`, option `--adapter`, tool `gitleaks`, path class the kit's work tree), exit 1, else
   warnings (setting `models.names.strongest`, setting `cost.prices`) and
   `ready: <n> products, adapter, gitleaks, strongest <model>, prices`. `all` runs the same checks before the yes and
   before any session, and stops on a missing need.
6. **The output.** `all` prints `Gate: <SHIP|REVIEW|HOLD> <date> <reasons>` after the medians, reasons and spread; the
   `Summary:` and `accept:` lines follow on SHIP and REVIEW, the `regression:` and `re-run:` lines on HOLD; an
   incomplete product writes no record and prints `Gate: REVIEW <date> (incomplete: <product> at <stage>)`. It still
   never accepts and makes no GitHub call.

## Consequences

A scheduled run leaves a record with its verdict and reasons, or starts nothing on an unchanged kit; missing evidence is
never SHIP. Records written before this ADR read as before. No check, CI job, workflow, rubric key or installed file
changes; `eval_run.py` and `eval_record.py` stay kit-only.

## Residual

- Q-1208a-1: accepting a SHIP record without the owner's yes needs an amendment to SPEC-0077 rule 10; not built.
- Q-1208a-3: a money cap per evaluation; not built (`--minutes` bounds each session).
