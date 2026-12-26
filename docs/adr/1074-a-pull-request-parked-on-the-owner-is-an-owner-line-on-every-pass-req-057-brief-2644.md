# ADR-1074: A pull request parked on the owner is an owner line on every pass (REQ-057)

- Status: Proposed
- Date: 2026-12-26
- Deciders: maintainers (brief #2644, filed on the owner's word of 2026-12-26T13:39Z: "yes")
- Related: brief #2644, brief #1282 (ADR-0543), brief #2630 (ADR-1071), SPEC-0050 rule 3, SPEC-0059 rule 10,
  SPEC-0064 rule 12, plan #661
- Requirements: REQ-057

Protected classes: `scripts/agk/`, `tests/kit/`, `docs/`, `config/` (its signal row)

## Context

Pull request #2638 was parked on a question for the owner (`Parked-by: wait Q-2637-1`) at 07:05 UTC on 2026-12-26.
Until the owner was asked at about 07:40 UTC, every `autopilot.py status` printed `owner: none` and `quiet:
supervisor: no brief is ready and nothing waits on AGK`. The status and the supervisor's stop rule read only the
sweep's `NEEDS-YOU:` lines, and the sweep said a park once, as `PARKED #<n> <key>` (root cause `park-not-needs-you`).

## Decision

1. **A line on every pass.** `conductor.py sweep` prints `NEEDS-YOU: pull request #<n> waits for <key>` for each open
   pull request whose own park (`session.own_park`) is unanswered, on every pass, the one that parks it included. The
   once-only `PARKED #<n> <key>` line stays as it is.
2. **A person's own hold.** `agk:parked` with no `Parked-by:` comment prints `NEEDS-YOU: pull request #<n> parked by a
   person`. A park with a newer `Unparked-by:` prints nothing.
3. **Every wait label has its words.** `OWNER_WAITING` maps each label that means a wait on the owner to what the
   line says: `agk:question` an answer, `agk:approve` an approval, `agk:owner-merge` the owner's merge. A label cannot
   join it without words, and a test holds it equal to the router's `OWNER_STATES`.
4. **Nothing hidden by a failure.** Comments that cannot be read fail the sweep as before, so the status says `owner:
   unknown`. A refused owner-wait setting parks nothing, and the waits that are already there still print.

No setting is added, `autopilot.py` is unchanged, and the sweep reads no GitHub list it did not read before.

## Consequences

The owner sees a parked question at the next status, and the supervisor's stop rule says `every remaining item waits
on the owner` instead of `nothing waits on AGK`. A wait shows from the moment its label is set, before
`owner_wait_minutes` parks it.

## Alternatives

- Read the `PARKED` lines in `autopilot.py`: rejected, they are printed once per park, and the stop rule would still
  miss them.
- Print `PARKED` on every pass: rejected, the conductor's report lists a park once by ADR-0543.

## Residual

- 2026-12-26: measured by the next parked question (expected: an `owner:` line at every status until it is answered).
- A person who puts `agk:parked` back by hand on a pull request the kit parked and unparked before gets no line: the
  brief says an answered park prints nothing.
