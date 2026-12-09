# ADR-0984: api-service, rag-app and cloud-migration reach the playbook depth floor

- Status: Proposed
- Date: 2026-12-09
- Deciders: maintainers (the owner's yes on brief #2380, 2026-12-09T10:45Z)
- Related: ADR-0259, ADR-0315, ADR-0338, ADR-0668, ADR-0682, ADR-0980, SPEC-0038, SPEC-0072, SPEC-0077, REQ-079, brief #2380, brief #2365, plan #661
- Requirements: REQ-079

Protected classes: `config/`, `tests/kit/`, `docs/`

## Context

ADR-0980 held six shipped playbooks below the depth floor on `config/agk-baseline/playbook-floor.txt`. Three of them miss
data only: `api-service` has an empty phase list under its four-kind split, `rag-app` has four layers and no allowed
direction (so the `layers` step fails its own phase order: `answers/` may not import `retrieval/`), and `cloud-migration`
has no `[architecture]` and an empty `[testing] map`.

## Decision

1. **api-service phases.** `contract` (order 1), `back-end` (order 2, after `contract`) and `join` (order 3, after
   `back-end`): the kinds of `brief_order` after `foundation`, in the order `depends_on` already gives. No lane.
2. **rag-app directions.** `allow` holds `retrieval` to `corpus`, `answers` to `retrieval`, `evaluation` to `retrieval` and
   `evaluation` to `answers`: the phase order and nothing more. `corpus` imports no layer and no layer imports
   `evaluation`; every other crossing still fails. No gate changes, so this weakens no check (Q-pf-a-1).
3. **cloud-migration layers.** `modules` (`infra/modules/**`), `environments` (`infra/environments/**`) and `migration`
   (`migration/**`, the data-move and cut-over scripts), with `environments` to `modules` the one direction; `[testing] map`
   maps each layer path to `tests/<the same path>`. `profile` and `always_full` are unchanged. A project with another
   shape changes the paths in its own pack, never weakening a gate (Q-pf-a-2).
4. **The ratchet.** The three lines leave `config/agk-baseline/playbook-floor.txt`; a later rise of any of the three
   fails naming the item (ADR-0980 decision 3).

## Consequences

The floor holds two playbooks (`mcp-server`, `multi-agent`). A rag-app project's answers may call its retrieval; a
cloud-migration project with `project_lint_paths` unset now lints `infra/` and `migration/` (SPEC-0072 rule 6), and a
stack with no import reader reports `not run layers`, never `ok`. A project's own `[testing] map` is never written over.
No new setting, so no new refusal; no workflow change.

## Residual

- Q-pf-a-1 and Q-pf-a-2: read as the brief states; a maintainer may change either reading by ADR.
