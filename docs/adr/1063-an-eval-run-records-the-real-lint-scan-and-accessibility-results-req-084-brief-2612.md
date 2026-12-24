# ADR-1063: An eval run records the real lint, secret-scan and accessibility results of its product (REQ-084)

- Status: Proposed
- Date: 2026-12-23
- Deciders: maintainers (brief #2612, filed on the owner's word of 2026-12-23T15:03Z: "Yes, file 1223b-step0")
- Related: SPEC-0077, REQ-084, brief #2612, brief #2042, brief #2263, brief #2346, brief #2364, ADR-0846, ADR-0933, ADR-0970, ADR-0979, plan #661
- Requirements: REQ-084

Protected classes: `scripts/agk/`, `tests/kit_dev/`, `docs/`, `config/`

The `config/` change is this ADR's row in `config/signals.toml` (ADR-1018).

## Context

SPEC-0077 rule 9 lists lint, the secret scan and the accessibility check among a run's objective results. `objective` of
`scripts/agk/eval_run.py` fixed all three to `not-run`, so all six runs of the 2026-12-06 record say so and the reviewer
scores the `code` and `usability` layers without them. The kit already has each runner. Three facts of the code decide
how they are called:

1. Personal mode keeps the stack record in the sidecar's `docs/adr/`. The gates' tree of ADR-0933 holds the product's
   head with the sidecar's `agk.toml` and `config/` only, so no standards pack is ever on in it.
2. The node pack runs the eslint of the tree's own `node_modules`, which git does not keep, so an archived tree has none.
3. `personal.scan_step` says only whether the scan passed; the count is in the output of `prepush.secret_scan`, which it
   wraps.

A product added after the last record (`evals/voice-notes-mobile/`) is also in no record, and nothing says so.

## Decision

1. **The words.** `lint`, `scan` and `accessibility` are each `passed` or `failed` with a number beside it in
   `<key>_findings`, `not-run (<setting, path class or tool>)`, or `unknown` when the runner cannot read (which makes the
   record's gate REVIEW, ADR-0970). None is a review layer, so `compare` never judges them.
2. **Lint.** The standards pack that is on runs on a tree of its own, `cache/eval-lint`: the gates' tree, and, only where
   it has none, the sidecar's `docs/adr/`, the kit's playbooks and `config/standards.toml`, and a link to the product's
   `node_modules`. The gates' tree and counts are unchanged. `lint_findings` counts the broken rules per path class, as
   the pack prints them; findings held on a baseline pass with the baseline's count. No pack is
   `not-run (setting: standards)`, no file in scope `not-run (setting: project_lint_paths)`, and a missing or broken tool
   `not-run (tool: <name>)`.
3. **The secret scan.** The floor's gitleaks call runs over every commit of the head (Q-1223b-2), from an empty commit
   outside the history, since the call leaves its base out. A failure with no count is `unknown`, never a finding.
4. **Accessibility.** `design_prototype_check.access_problems` reads each page of the newest
   `docs/design/prototype/v<n>/`, the product's head tree first, then the sidecar (Q-1223b-1), for the work types with
   screens (`design_usability.SCREEN_WORK_TYPES`).
5. **Unscored products.** `eval_run.py preflight`, and `all` before the yes, print one `warning:` line for each product of
   `evals/` that no accepted record scores.

## Consequences

The reviewer sees real results, and the next record shows them. Each run adds one gitleaks scan, one lint run and one read
of the prototype's pages: no model call, no network, no GitHub call. The scores of `code` and `usability` may move either
way in the next record, since the reviewer now reads evidence it did not have. `eval_run.py` stays kit-only.

## Alternatives

- Read the lint rows of the gates' own run, as brief #2612 proposes: rejected, those rows hold no pack in personal mode
  (fact 1), so lint would stay `not-run` in every run.
- Lay the stack record over the gates' tree too: not done here, it would change what the gate counts of every record mean;
  it is asked as Q-2612-1.

## Residual

- 2026-12-23: the fresh record of all three products runs after the merge on the owner's yes, in its own pull request.
- 2026-12-23: Q-2612-1, whether the gates' tree also gets the sidecar's stack record, so that the pins, licences and bill
  steps run in an evaluation.
