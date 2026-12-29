# ADR-1082: The solution record names the accepted stack, and a stale stack line fails (REQ-079)

- Status: Proposed
- Date: 2026-12-29
- Deciders: maintainers (brief #2665, filed on the owner's word of 2026-12-29T07:08Z: "yes")
- Related: brief #2665, brief #2366 (ADR-0981), ADR-0251, ADR-0316, SPEC-0072 rule 8, plan #661
- Amends: ADR-0981 (decision 1), ADR-0981 (decision 3)
- Requirements: REQ-079

Protected classes: `scripts/agk/`, `skills/`, `tests/kit/`, `docs/`, `config/` (its signal row)

## Context

ADR-0981 drafts `docs/solution.md` before the stack options are written, so its `## Stack` says `not chosen yet`.
Nothing wrote the record again once a stack record was Accepted, and the check read the section's presence only. The
booking-web evals of 2026-12-28 and 2026-12-29 marked the architecture down for the stale line (root cause
`solution-stack-stale`). The draft also read the Accepted stack records from the lowest number, so with two of them it
named the older one, while the other readers of the stack record (`plan_sources.py`, `gates/designs.py`) take the
highest number.

## Decision

1. **A refresh.** `solution.py refresh` rewrites only a stale `## Stack` to `- ADR-<n>` of the Accepted
   `docs/adr/<n>-stack-options.md`, and keeps every other byte, line ends included. With no record, with no Accepted
   stack record or with a section already right it writes nothing, so the record's digest stays. A record without the
   section is refused.
2. **A finding.** While a stack record is Accepted, `solution.findings` fails a `## Stack` that says `not chosen yet`,
   names another ADR or names none, as `rule 8: docs/solution.md: <what> (section: Stack)`, never the number. A note
   beside the right number passes. With no Accepted stack record nothing changes.
3. **The newest record.** Of two Accepted stack records the highest number counts, in the draft, the check and the
   refresh.
4. **The stack skill runs it.** After the acceptance and on the same branch, the skill runs `refresh` and commits
   `docs/solution.md` alone when it was written. `stack-accept` still makes its two commits (SPEC-0029 rule 5).

## Consequences

A record that falls behind the accepted stack is red in governance and prepush, before its pull request lands. A project
whose record is already behind fails once after its upgrade, until one `refresh`. A refresh that writes changes the
digest, so the standard's yes is asked again (ADR-0981 decision 4).

## Alternatives

- `stack-accept` refreshes the record itself: rejected, SPEC-0029 rule 5 fixes its two commits, and an acceptance made
  by hand would still leave the record behind.
- Draft the record after the choice: rejected, the record informs the options (ADR-0981 decision 5).
- The finding alone, the line edited by hand: rejected, the brief asks for a command that touches one section only.

## Residual

- 2026-12-29: measured by the next booking-web eval (expected: architecture median 6, was 5).
