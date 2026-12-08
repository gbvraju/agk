# ADR-0979: A mobile voice-notes reference product with on-device summary joins the evaluation set

- Status: Proposed
- Date: 2026-12-08
- Deciders: maintainers (the owner's yes on brief #2364, 2026-12-08T09:38Z)
- Related: ADR-0846, ADR-0970, ADR-0971, ADR-0975, SPEC-0077, REQ-084, brief #2364, plan #661
- Requirements: REQ-084

Protected classes: `evals/`, `scripts/agk/`, `tests/kit/`, `tests/kit_dev/`, `agk.toml`, `docs/`

## Context

The evaluation set held a web product (`booking-web`) and an API product (`payments-api`), so no scored run ever
measured a mobile build or a gen AI feature (SPEC-0077 rule 9), and `eval_run.PRODUCT` held one `work_type` and no
`modules`, so a product could not name the capability modules that ADR-0975 made a project setting.

## Decision

1. **The product.** `evals/voice-notes-mobile/product.toml`, invented (`example.com`): a field technician records a visit
   note by voice; the app transcribes and summarises it on the phone with no network and syncs when online.
   `work_type = "mobile"`, `modules = ["ai-feature", "voice-agent"]`, `domain = "field-service"`, six acceptance criteria
   (AC1 to AC6 of the brief) and the answers `placement`, `oldest_phone` and `stack_choice` of brief #2364 answer 3. The
   model and its version are chosen and pinned in the run from the publisher's current source (SPEC-0077 rule 7), never
   named in the file.
2. **Modules in the format.** `eval_run.PRODUCT` gains the optional key `modules`, a list of the kit's playbook stems
   (`config/playbooks/*.toml`), checked as `work_type` is: a value that is not a list of strings is refused as `a value
   of the wrong type`, a name outside the stems as `a value outside its list`, each naming `modules`, never the value.
3. **The run's settings.** `eval_run.declare_delivery` appends `[delivery] work_type` and `modules` (`[]` when the
   product names none) to the run's sidecar `agk.toml` right after the sidecar is made, and commits it, so each session
   builds to the product's composed playbooks (ADR-0975).
4. **Compared with none, and said.** `eval_record.write` keeps its one `- Compared with:` line (the last accepted record,
   or `none (first record)`) and adds one `- Compared with: none for <product id>` line for each product of the record
   that the last accepted record does not hold, so the first record with this product states
   `Compared with: none for voice-notes-mobile` and never compares it silently; `parse` reads the first line as before.
5. **Unchanged.** `evals/rubric.toml` `scale` and `tolerance`; no project setting; `evals/` is never installed; no CI,
   check or gate runs it.

## Consequences

Every evaluation runs three products, about 80 more minutes and 21 USD per three-run evaluation (the 2026-12-06 medians
per product), and every release and pack promotion is measured on a mobile and gen AI product too. Runs have no device
or simulator, so device results are recorded `not-run`, never a pass. The tests that count products or adapter calls
(`tests/kit_dev/test_eval_run.py`, `tests/kit_dev/test_eval_run_all.py`) count three products.

## Residual

- `Q-1208h-1` (2026-12-08): the owner may choose to run this product on its own schedule instead of in every evaluation.
- `kit/hashes.json` is left to the maintainers' release step (session rule 14).
