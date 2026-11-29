# ADR-0897: A new or adopted project holds its study and root-cause lines from its install day (REQ-037)

- Status: Proposed
- Date: 2026-11-29
- Deciders: maintainers (the owner's word on brief #2170, 2026-11-29T13:18Z, quoted below)
- Related: brief #2170, ADR-0757 (brief #1815), ADR-0893 (brief #2158), ADR-0870 (brief #2095), ADR-0880 (brief #2128),
  ADR-0683, SPEC-0030, SPEC-0001, plan #661
- Requirements: REQ-037
- Replaces: ADR-0757 decision 6, its Q-B2-2 reading, for `kit/templates/agk.toml` and `kit/templates/agk.adopt.toml`

Protected classes: `kit/`, `tests/kit/`, `tests/kit_dev/`

## Context

ADR-0757 decision 6 (Q-B2-2) left every template without `[flow] brief_study_fails_from`, so a project's briefs and
fix pull request bodies only warn on a missing study or root-cause line until its owner sets a day. The owner decided,
relayed by the steward (29 Nov, memory note on #1944), quoted as data: "root-cause study lines go on by default for
projects after the first accepted eval record; file that template brief then", and on brief #2170: "Yes, file the root
cause default brief". The trigger is met: `docs/runs/evals/2026-11-29.md` is the kit's first record, `- Status:
accepted` (#2169).

## Decision

1. `kit/templates/agk.toml` turns its commented `# [flow]` line into a live `[flow]` header with one key,
   `brief_study_fails_from = "{{date}}"`, rendered to the install day as `installed` is; the other `[flow]` keys stay
   commented under it, and the note above it says to uncomment a key, not the header.
2. `kit/templates/agk.adopt.toml` gains the same live `[flow]` table with the same key, before `[packs]`. Briefs and
   pull requests of the adopted history are judged by their own dates and keep warning.
3. `kit/templates/personal.toml` is unchanged (Q-2170-1): Q-B2-2 stands for a sidecar.
4. One day for every study line (Q-2170-2), as the kit itself has used since ADR-0893; no new key.
5. An existing project is not changed: `upgrade` writes no project `agk.toml`, and `adopt` keeps a differing
   `agk.toml` as a conflict, never rewriting it, so a project with its own `[flow]` keeps one table. It opts in by
   adding the line, with its own ADR.
6. Path classes changed: `kit/` (the two templates), `tests/kit/` (the tests of the default, and three tests that
   read the old "the template sets nothing" decision) and `tests/kit_dev/` (one test that found the flow block by the
   commented `# [flow]` line). No code, workflow, label or check changes.

## Consequences

A project installed after this change fails a brief filed on or after its install day without its study lines, and
refuses a fix pull request body without its `Fix type:` and `Root cause:` record, from its first day. The day is
inclusive. A `Priority: 0` brief keeps its hold to `Class:` and `Prior:` only. `review_mode`, `pr_mode`, `execution`
and the layout do not change the day. Local mode runs the same checks; personal mode is unchanged.

## Residual

- 2026-11-29: an adopted project whose existing `agk.toml` differs gets no day added by `adopt` (decision 5); the
  brief's answer 4 reading "adds the key only when absent" is not what adopt does, recorded as Q-2170-3.
