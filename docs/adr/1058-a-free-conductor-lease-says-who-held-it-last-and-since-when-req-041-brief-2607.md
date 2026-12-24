# ADR-1058: A free conductor lease says who held it last and since when, so a stopped restarter shows

- Status: Proposed
- Date: 2026-12-23
- Deciders: maintainers (the owner's yes on brief #2607, 2026-12-23T15:03Z)
- Related: ADR-1024, ADR-1014, ADR-0368, ADR-0874, ADR-0582, SPEC-0034, REQ-041, brief #2607, brief #2482, plan #661
- Requirements: REQ-041

Protected classes: `scripts/agk/`, `.claude/`, `config/`, `tests/kit/`, `docs/`

## Context

From 19 to 21 December the steward's lists named a launcher as the conductor's restarter, although that launcher had
been off since 19 December. `conductor.py lease --show` printed only `lease: free` and `restart: due (no live start)`.
`restart_line` (ADR-1024) reads the newest `Conductor:` marker and drops its name and stamp, so a free lease never
said since when it had been free. The steward's role file had a rule only for `restart: due (start`, so on
`no live start` it fell back on what it remembered (brief #2607).

## Decision

1. **The last line.** With a free lease, `lease --show` keeps its first line `lease: free` and its second line (the
   `restart:` line of ADR-1024, or `restart: none (agk paused)`) and prints a third line from the marker
   `lease_holder` reads, through `last_line(comments, authors, now)`:
   `last: <name> released <UTC> (<m> min ago)` for a released marker, at its stamp;
   `last: <name> lapsed <UTC> (<m> min ago)` for an active marker whose `LEASE_MINUTES` ran out, at its stamp plus
   `LEASE_MINUTES`; and `last: none` when no listed verdict author wrote a marker. Minutes are whole, rounded down and
   never negative; a stamp of the right form that is no real time prints `last: <name> unreadable time`. A held lease
   prints one line, as before. No call, setting or constant is added.
2. **The steward.** The conductor paragraph of `.claude/agents/steward.md` gives a rule for every form
   `restart_line` returns: on `restart: due (start`, name that start and its time; on `restart: due (no live start)`,
   say since when from its `last:` line; on `restart: wait`, nothing yet; in each, name no restarter, no `Tell:`,
   fire nothing. The paragraph names no scheduled task.
3. **The class stays closed.** A test runs `lease --show` through a `gh` stub for every free state and asserts a
   `last:` line with a UTC stamp or `none`; a test reads the `restart:` forms from `restart_line`'s source and fails
   when the steward's paragraph names one of them nowhere.
4. **The room, a move (ADR-0874 decision 1).** The new rules leave the steward's role file 13 words over its budget
   line; the owner chose (Q-2607-1, answer A) to move 13 words out of `.claude/agents/conductor.md`. Its sentences
   are shortened with every rule kept, its `config/rule-budget.txt` line falls from 4604 to 4591 words, the
   steward's rises from 1067 to 1080, and neither total nor `CEILING` changes.
5. **Unchanged.** `setup.py` reads only the first line; a cloud launcher acts on the unchanged second line;
   `job_running`, `plan_issue`, `verdict_authors` and `paused` are read as before.

## Consequences

A conductor that nothing restarts shows on the first `lease --show`, with the last holder and since when, and the
steward names a restarter only from a printed line. The rule budget's totals stay as they were: the steward's new
sentence takes room the conductor's role file gave up (ADR-0874).

## Residual

- Q-2607-1 (2026-12-23): answered A by the owner (2026-12-23T18:06:41Z, "1A, 2A"): the 13 words move out of the
  conductor's role file (decision 4).
