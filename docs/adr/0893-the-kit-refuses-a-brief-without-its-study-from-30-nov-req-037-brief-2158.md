# ADR-0893: The kit refuses a brief without its study lines from 30 Nov, not 14 Dec (REQ-037)

- Status: Proposed
- Date: 2026-11-29
- Deciders: maintainers (the owner's word, quoted below)
- Related: brief #2158, ADR-0757 (brief #1815), ADR-0870 (brief #2095), ADR-0880 (brief #2128), ADR-0871, SPEC-0030,
  plan #661
- Requirements: REQ-037
- Amends: ADR-0757 (decision 6)

Protected classes: `agk.toml`

## Context

ADR-0757 decision 6 set the kit's own `[flow] brief_study_fails_from` to `2026-12-14` (Q-B2-1) and let that day move
by the owner's word. Until then a brief filed without its study lines (`Impact:`, `Wiring:`, `Prior:`, `Class:`,
`Existing:`, `Fix type:`, `Root cause:`, the spec fit and the testing map) and a fix pull request body without its
root-cause record (ADR-0880) only warn. The owner, in the steward chat on 2026-11-29, quoted as data: "The root-cause
rules only warn - let's take this into immediate effect, no need to wait", and chose "Yes, from 30 Nov (Recommended)".

## Decision

1. The kit's own `agk.toml` sets `brief_study_fails_from = "2026-11-30"`, and its comment names brief #2158 and this
   ADR in place of "never before 2026-12-14". This replaces ADR-0757 decision 6's day; the rest of ADR-0757 stands.
2. The day is 30 Nov, not 29 Nov, because a brief is judged by its filing day: the seven briefs filed earlier on
   29 Nov without every study line keep warning, and nothing already filed turns invalid (Q-2158-1 holds 29 Nov
   open for the owner). A pull request body is judged by the day it is checked, so an open fix pull request without
   its record fails from 30 Nov.
3. `kit/templates/agk.toml`, `agk.adopt.toml` and `personal.toml` still set no day (Q-B2-2): a project or a sidecar
   warns until its owner sets its own day. A value outside the date form keeps the refusal that names the setting.
4. Path class changed: `agk.toml`. No code, test, workflow, label or check changes.

## Consequences

From 30 Nov the brief job labels a brief filed without its study lines `agk-brief-invalid`, and the body check
refuses a fix pull request without its `Fix type:` and `Root cause:` record, 14 days sooner than before. `Priority: 0`
briefs keep their hold to `Class:` and `Prior:` only. Local mode runs the same checks; personal mode is unchanged.

## Residual

- 2026-11-29: Q-2158-1, 29 Nov instead of 30 Nov, stays the owner's choice; this ADR takes 30 Nov.
