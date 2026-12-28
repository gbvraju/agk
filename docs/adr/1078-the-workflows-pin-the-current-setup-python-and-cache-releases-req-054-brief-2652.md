# ADR-1078: The workflows pin the current setup-python and cache releases (REQ-054)

- Status: Proposed
- Date: 2026-12-28
- Deciders: maintainers (brief #2652, filed on the owner's word of 2026-12-28T05:18Z: "yes")
- Related: brief #2652, issue #2642, ADR-0171, ADR-0505, SPEC-0047 rules 1 and 8, SPEC-0054 rule 9, plan #661
- Requirements: REQ-054

Protected classes: `.github/`, `.agk/`, `tests/kit/`, `config/` (its signal row), `docs/`

## Context

The weekly scorecard of 2026-12-26 put `pins_oldest_gap_days` at 546, over its line of 180 (#2642).
`actions/setup-python` was pinned at v5.6.0 in nine places and `actions/cache` at v4.3.0 in two; the newest releases
are v7.1.0 and v5.1.0. No step moves an action pin when a release ships (root cause `pins-never-bumped`).

## Decision

1. **The pins.** Every `actions/setup-python` line of the workflows is pinned to commit
   `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` (v7.1.0) and every `actions/cache` line to commit
   `caa296126883cff596d87d8935842f9db880ef25` (v5.1.0). Both tags were read again on 2026-12-28 and named these commits.
   No other line of a workflow changes.
2. **How it lands.** The seven files are proposed whole under `.agk/workflow-proposals/`; the owner applies them with
   `/agk:workflow-apply <pr>` and merges (ADR-0505).
3. **The test.** One test in `tests/kit/test_workflow.py` reads every workflow, a waiting proposal standing for its
   file, and fails unless each of the two actions has one SHA and one release, of major v7 and v5. A later major changes
   the test with the pins.

## Consequences

Both actions are at their newest release, so neither adds to the pin gap. Five of the seven files (`agk-brief`,
`agk-route`, `governance`, `merger`, `proof`) are in `kit/manifest.json`, so a project that installs the kit gets the new
pins with its next upgrade. Both releases run on Node.js 24 and need Actions Runner v2.327.1 or later: GitHub's own
runners have it, a project with an older self-hosted runner must update it first. Local execution and personal mode run
no workflow and see no change.

## Alternatives

- Pin the newest release of the old majors: rejected, the gap is measured to the newest release.
- A bot that moves the pins: rejected here, the brief asks for the two pins; the weekly scorecard keeps watching them.

## Residual

- 2026-12-28: measured by the next weekly scorecard (expected: 0 days for both actions).
- 2026-12-28: `merger`, `agk-route`, `agk-brief`, `agk-tag` and `dependency-scan` run from the default branch or on a tag,
  so their first run on the new pins is after the merge (verify).
