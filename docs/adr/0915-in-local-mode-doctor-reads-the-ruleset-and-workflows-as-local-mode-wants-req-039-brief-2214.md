# ADR-0915: In local mode doctor reads the ruleset and the workflows as local mode wants them (REQ-039)

- Status: Proposed
- Date: 2026-11-29
- Deciders: maintainers (the owner's word on brief #2214)
- Related: brief #2214, brief #1471 (ADR-0626, `local-mode-switch`), SPEC-0046, SPEC-0032, plan #661
- Requirements: REQ-039

Protected classes: `scripts/agk/`, `tests/kit/`

## Context

`docs/guides/local-mode.md` has the owner disable the workflows and drop the required checks of the ruleset. Two doctor
checks judge the hosted setup without reading `execution`, so a project switched exactly as the guide says fails them:
`required-check-governance` (the ruleset no longer requires `governance`) and `drift-workflow-state` (the drift audit is
disabled). `local-mode-switch` (ADR-0626) already judges the switch-over, so the two failures are false and hide a real
one among them.

## Decision

1. With `execution = "local"` in `agk.toml`, `required-check-governance` and `drift-workflow-state` print `ok (not
   applicable: execution is local; see local-mode-switch)`. `drift-workflow-state` then makes no read. Every other
   ruleset element (deletion, linear history, force push, pull request, bypass, up to date) is read as today.
2. `local-mode-switch` stays the one check of a local switch-over, unchanged; a local ruleset that still requires a
   check of `required_checks` warns there, as today.
3. Every other `execution` value (`hosted`, `hybrid`, `pool`, absent) reads both checks as today. No setting is added.
4. A test walks every doctor function that reads the ruleset or the workflows and asserts each reads `execution` or is
   listed as mode-neutral in the test, so a new hosted-only check cannot fail a local project unseen.

## Consequences

A switched local project's doctor shows no false failure. No new read, call, label, workflow or check; hosted projects
read exactly as before. `ruleset-up-to-date` is unchanged (Q-2214-1).

## Residual

- The kit's own repository sets `execution = "local"`: its next doctor run prints both lines `not applicable`; a
  `fail` on either there reopens this decision.
