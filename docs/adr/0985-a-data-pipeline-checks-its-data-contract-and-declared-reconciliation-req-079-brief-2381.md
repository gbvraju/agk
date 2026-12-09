# ADR-0985: A data pipeline checks its data contract and declared reconciliation

- Status: Proposed
- Date: 2026-12-09
- Deciders: maintainers (the owner's yes on brief #2381, 2026-12-09T10:45Z)
- Related: ADR-0666, ADR-0677, ADR-0717, ADR-0978, ADR-0980, SPEC-0038, SPEC-0072, SPEC-0075, SPEC-0077, REQ-079, brief #2381, brief #2365, plan #661
- Requirements: REQ-079

Protected classes: `config/`, `scripts/agk/`, `tests/kit/`, `kit/`, `agk.toml`, `docs/`

## Context

`data-pipeline` was held 4 below the depth floor (ADR-0980): no `[architecture]`, and the spec `check` items
`data-contract` and `reconciliation-declared` (SPEC-0038 rule 10) shipped as `judgement` because no path was named for the
contract or its reconciliation (ADR-0666). ADR-0677 already puts a file contract as JSON Schema under `contracts/`.

## Decision

1. **The paths.** A data contract is one JSON Schema file (`*.json`) per table or stream: sources under
   `contracts/data/source/`, targets under `contracts/data/target/`. The reconciliation is the contract file's top-level
   `x-reconciliation` list. A change of these names is an ADR (Q-pf-b-3).
2. **One step, two gates.** `scripts/agk/gates/data_contract.py`, step `data-contract`, `BY_GATE = True` (ADR-0978). For
   `data-contract` it fails a side with no file; a file that does not parse or is not an object with a non-empty
   `properties`; a property with no `type`; a file no `[testing] map` entry of `agk.toml` covers by its `code`. For
   `reconciliation-declared` it fails a side with no file and every contract file of either side whose `x-reconciliation`
   does not hold both `row-count` and `checksum` (Q-pf-b-1). `$ref` is not resolved; YAML and files outside both sides
   are not read. Not run before `docs/architecture.md` exists; `counts` gives failures per file (a missing side counts
   on its folder). A failure names the rule, the side and the key, never a field, table or file (principle 8).
3. **The playbook.** Both gates become `kind = "check"`, `step = "data-contract"`, with no `reason`. `[architecture]`
   holds, in this order, `extract` (`job/extract/**`), `transform` (`job/transform/**`), `load` (`job/load/**`),
   `contracts` (`contracts/data/**`) and `jobs` (`job/**`, the schedule and run entry the skeleton writes), listed last
   because the first matching layer wins; `jobs` may depend on each of the three code layers. The layers sit inside the
   skeleton's `job/` package (`scripts/agk/basics.py`), as api-service's and web-app's do in theirs, so a fresh
   foundation and existing projects keep their shape (Q-2381-1, reading (b)). `[testing] map` maps each layer path to
   `tests/pipeline/<layer>/**` and `contracts/data/**` to `tests/contract/data/**`; `always_full = ["contracts/data/**"]`.
   The `contracts` layer is there because the playbook check refuses a map code in no layer, as api-service holds its
   contracts.
4. **The ratchet.** The data-pipeline line leaves `config/agk-baseline/playbook-floor.txt`; a later rise fails naming the
   item.

## Consequences

A data-pipeline project's contract and declared reconciliation are checked on every pull request after its
foundation. Whether a recorded run matches stays the judgement `reconciliation-matches`. No new setting, so no new
refusal; no workflow change.

## Residual

- Q-2381-1: answered on brief #2381 (2026-12-09T13:01Z): reading (b), the layers inside `job/`.
- Q-pf-b-2: SPEC-0075 rule 8's `contract` profile is SPEC-0075 build (h), not this step.
