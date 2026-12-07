# ADR-0969: The steward's refresh prints each owner wait in minutes from the API times (REQ-066)

- Status: Proposed
- Date: 2026-12-07
- Deciders: maintainers (the owner's word on brief #2338, 2026-12-07T19:54Z: "Yes, file F-st-agk-day-1207a")
- Related: brief #2338, SPEC-0059 rules 9, 10, 14 and 18, ADR-0708, ADR-0543, ADR-0557, brief #1702, brief #1282, brief #1733, plan #661
- Requirements: REQ-066

Protected classes: `scripts/agk/`, `tests/kit/`, `.claude/`, `docs/`

## Context

`steward.py refresh` (brief #1702, ADR-0708) prints the head and labels of an open pull request that moved, and no time.
The morning list of 7 Dec (comment 7463987587 on #2317) said #2328 had waited on the owner's merge "for over 7 hours";
its cleared verdict (comment 7462108177) was 125 minutes old. The wait was reckoned by eye from an IST clock.

## Decision

1. **The line.** After its pull request lines, `refresh` prints, every refresh, one line per open pull request
   labelled `agk:owner-merge` or `agk:parked`, oldest wait first:
   `waiting #<n> <owner-merge|parked> <m> min since <UTC time> (<verdict|park> comment <id>)`, `<m>` the whole minutes
   from the comment's `created_at` to now, rounded down. Both labels print `parked`. The start of `owner-merge` is the
   newest `Verdict: cleared <sha>` (` (conductor fallback)` read as the same) by a listed verdict author whose sha the
   head starts with; of `parked` the newest open `Parked-by: wait` as `session.own_park` reads it. With no such comment
   the line is `waiting #<n> <kind> unknown (no <verdict|park> comment)`, never 0 and never a guess from the label. A
   `Correction:` is not read (Q-1207a-2); a person's own park has no comment and reads `unknown`, with no events call
   (Q-1207a-3).
2. **The call budget.** The cache keeps `waiting: {number: [head12, labels, start, comment id]}`; a pull request's
   comments are read (every page) only when its head or labels moved or it is new to the list. A quiet refresh stays at
   three calls (brief #1702). A failed read prints `waiting #<n> <kind> unknown (unreadable)`, keeps the old entry and
   exits 0. A pull request that leaves both labels loses its line and its entry.
3. **The setting.** `[flow] owner_wait_minutes`, read through `config.owner_wait_settings` as is (30 when unset), marks
   a wait at or above it ` (past owner wait)`; 0 marks every wait. A refused value prints the one line
   `waiting: not shown (setting: flow.<key>)` in place of the waiting lines, naming the key the reader refuses, never
   the value; the other lines print and the exit stays 0. A time after now prints `0 min`, marked ` (future time)`. No
   new key.
4. **The class stays closed.** The steward's role file says a wait told to the owner is the `waiting` line of
   `steward.py refresh`, quoted, never reckoned by hand; a test reads the role file and the `ground` skill.
5. **Modes.** GitHub and local mode read the same pull request comments, since a local-mode verdict is a pull request
   comment too (Q-1207a-1); personal mode reads no pull request and prints no line (SPEC-0059 rule 14). Solo and team
   alike; the listed verdict authors come from `config/reviewers.yaml`.

## Consequences

The owner's list quotes a wait read from the API times with the comment it was read from. One paged GET per waiting
pull request whose line moved; none on a quiet refresh. No workflow, ruleset, label or required check changes.

## Alternatives

- Read the label event's time for a person's own park: one events call per such pull request; rejected for the
  call budget (Q-1207a-3).
- Print waits from `measures.py owner_wait`: a daily sum after the fact, not a live line per pull request.

## Residual

- 2026-12-07: `owner_wait_settings` refuses a malformed `owner_rest_hours` or `owner_utc_offset` too, so such a value
  also hides the waiting lines, naming that key (the reader is reused as is, as the brief asks).
