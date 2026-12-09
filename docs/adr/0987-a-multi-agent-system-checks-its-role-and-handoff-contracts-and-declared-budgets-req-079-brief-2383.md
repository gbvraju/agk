# ADR-0987: A multi-agent system checks its role and handoff contracts and declared budgets

- Status: Proposed
- Date: 2026-12-09
- Deciders: maintainers (the owner's yes on brief #2383, 2026-12-09T10:45Z)
- Related: ADR-0365, ADR-0666, ADR-0677, ADR-0974, ADR-0978, ADR-0980, ADR-0986, SPEC-0038, SPEC-0072, SPEC-0077, REQ-079, brief #2383, brief #2365, plan #661
- Requirements: REQ-079

Protected classes: `config/`, `scripts/agk/`, `tests/kit/`, `kit/`, `agk.toml`, `docs/`

## Context

`multi-agent` was held 5 below the depth floor (ADR-0980): one phase, no `[architecture]`, and the spec `check` items
`role-handoff-contracts` and `cost-latency-budgets` (SPEC-0038 rule 10) shipped as `judgement` because no path was named
for the contracts or the budgets (ADR-0666). ADR-0677 already puts a file contract as JSON under `contracts/`, and the
`ai-feature` step already reads `Latency p95 ms` and `Cost per call usd` of `docs/ai/features.md` as numbers (ADR-0974),
one step serving several gates by id (ADR-0978).

## Decision

1. **The paths.** A role contract is one JSON file per role under `contracts/agents/roles/`: an object with `name`, an
   object `inputSchema` and an object `outputSchema`. A handoff contract is one JSON file per handoff under
   `contracts/agents/handoffs/`: an object with `from` and `to`, each the `name` of a role file, and an object
   `payloadSchema` (Q-pf-d-2). A change of these names is an ADR.
2. **The contracts step.** `scripts/agk/gates/agent_contracts.py`, step `agent-contracts`, the step of
   `role-handoff-contracts`. It fails a role folder with no file; two or more role files and no handoff file; a file that
   does not parse as a JSON object (every file under a folder is read, never skipped); a file lacking a key; a handoff
   whose `from` or `to` names no role; a second role file with a `name` already seen; a file no `[testing] map` entry of
   `agk.toml` covers by its `code` with a non-empty `tests`. A single role needs no handoff, a handoff back to the same
   role is allowed, and a role named by no handoff passes: reach is read in the trace-based evaluation (Q-pf-d-3). Not
   run before `docs/architecture.md` exists; `counts` gives failures per file (a folder failing as a whole counts on the
   folder). A failure names the rule, the path class (`contracts/agents/roles/` or `contracts/agents/handoffs/`) and the
   key, never a role or file (principle 8).
3. **The budgets.** `cost-latency-budgets` runs the `ai-feature` step, whose `GATES` table gains
   `"cost-latency-budgets": ("Latency p95 ms", "Cost per call usd")`: every feature section of `docs/ai/features.md` (one
   per role that calls a model) declares both, per call, as numbers; a role that pays no call declares `0` (Q-pf-d-1).
   The row is read only for this gate id, so voice-agent's `latency-budget` and the whole-record `ai-record` are
   unchanged. Whether a recorded run meets the budgets stays the judgement `cost-latency-budgets-met`.
4. **The playbook.** Both gates become `kind = "check"` with their steps and no `reason`; `trace-based-evaluation` stays a
   judgement. Three phases, `contract`, `agent` (after `contract`) and `orchestration` (after `agent`), `brief_order =
   ["foundation", "contract", "agent", "orchestration"]`, no lane (roles share the handoff contracts). `[architecture]`
   holds `contracts` (`contracts/agents/**`), `orchestration` (`src/orchestration/**`), `agents` (`src/agents/**`) and
   `tools` (`src/tools/**`); `orchestration` may depend on `agents`, `agents` on `tools`. `[testing] map` maps
   `contracts/agents/**` to `tests/contract/agents/**` and each `src/<layer>/**` to `tests/<layer>/**`; `always_full =
   ["contracts/agents/**"]`. multi-agent has no skeleton (`scripts/agk/basics.py` `NO_SKELETON`).
5. **The ratchet.** The multi-agent line leaves `config/agk-baseline/playbook-floor.txt`, which is left empty; a later rise
   fails naming the item.

## Consequences

A multi-agent project's role and handoff contracts, their tests and its declared per-call cost and latency budgets are
checked on every pull request after its foundation. No new setting, so no new refusal; no workflow change.

## Residual

- Q-pf-d-1: budgets are per model call in the AI feature record; a run's total stays the `-met` judgement.
