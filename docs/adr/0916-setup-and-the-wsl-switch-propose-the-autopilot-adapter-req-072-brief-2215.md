# ADR-0916: Setup and the WSL switch propose the adapter as `[autopilot] adapter` (REQ-072)

- Status: Proposed
- Date: 2026-11-29
- Deciders: maintainers (the owner's word on brief #2215, 2026-11-29T22:45:33Z: "Yes")
- Related: brief #2215, brief #1480, ADR-0628, brief #1390, ADR-0587, brief #1376, ADR-0577, SPEC-0065 rule 9, plan #661
- Requirements: REQ-072, REQ-050

Protected classes: `scripts/agk/`, `tests/kit/`, `docs/guides/`

## Context

Brief #1480 (ADR-0628) made `[autopilot] adapter` the adapter key, and `config.legacy_autopilot` (brief #1390,
ADR-0587) counts `[flow] launch_adapter` as a replaced setting that doctor's `autopilot-settings` check fails on.
`setup.py proposals` and `wsl.py set_adapter` were not moved, so a project set up by the kit's own commands failed
that check on its first run (root cause `setup-proposes-replaced-key`).

## Decision

1. `wsl.adapter_value` reads the adapter as `launch.autopilot_adapter` does: with an `[autopilot]` table its
   `adapter`, never `[flow] launch_adapter`; without one, `[flow] launch_adapter`. `adapter_kind` and setup use it.
2. `setup.py proposals` proposes `("autopilot", "adapter", <the kit's adapter>)` where it proposed
   `("flow", "launch_adapter", ...)`, only when the adapter the kit reads differs, and `("autopilot", "mode",
   "assist")` with it when the project has no `[autopilot]` table (the person's `autopilot` answer when given).
   A project that holds either key keeps it; a hosted or personal project gets nothing (rule 16, unchanged).
3. `wsl.py set_adapter` writes `adapter` in the `[autopilot]` table and removes a `[flow] launch_adapter` line in
   the same change; the project's ADR text, the plan lines, the body and the refusal name the new key
   (`autopilot.adapter`).
4. A test runs every proposal setup makes, and the switch's output, through `config.legacy_autopilot`, so a
   proposal of a replaced setting cannot return.
5. SPEC-0065 rule 9 names `launch_adapter` among the proposed settings; the rule also names `[autopilot]`, and
   `[autopilot] adapter` is its replacement (Q-2215-1, within). The next amendment of rule 9 names the new key.
6. Path classes changed: `scripts/agk/` (`setup.py`, `wsl.py`), `tests/kit/` (`test_setup_settings.py`, `test_setup_linux.py`,
   `test_wsl_setup.py`), `docs/guides/` (`local-mode.md`). No workflow, label, ruleset or required-check change.

## Consequences

A project set up by `/agk:setup` or moved by `/agk:wsl` has no `autopilot-settings` failure from the adapter key.
A table created by `/agk:wsl` alone has no `mode` line, so it reads `assist`, the table's default (ADR-0587), and
the project's `[flow] auto_start` is no longer read, as with any `[autopilot]` table.

## Alternatives

- Keep proposing `[flow] launch_adapter` and relax doctor: rejected, it keeps a replaced key alive (principle 11).

## Residual

- 2026-11-29: `common.clone_shared_by` still names only `[flow] launch_adapter` (setup's `execution = "local"`
  still marks the clone shared); outside this brief.
