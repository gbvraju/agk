# ADR-1072: A closed brief is never restarted, and a take no live builder works on is released (REQ-057)

- Status: Proposed
- Date: 2026-12-25
- Deciders: maintainers (brief #2634, filed on the owner's word of 2026-12-25T20:11Z: "yes")
- Related: brief #2634, brief #1355 (ADR-0568), brief #1389 (ADR-0586), brief #2628 (ADR-1070), brief #2309 (ADR-0955),
  brief #2337 (ADR-0968), ADR-0529, SPEC-0050 rule 4, SPEC-0064 rule 9, plan #661
- Requirements: REQ-057

Protected classes: `scripts/agk/`, `tests/kit/`, `docs/`, `config/` (its signal row)

## Context

On 2026-12-25 brief #2616 merged and closed at 17:37 UTC. `conductor.py watchdog` then restarted its ended builder on it
with the prompt "the brief is already yours, no pull request yet": `builder_facts` looks for the builder's pull request
among the open ones only, so a merged one reads as none yet, and nothing read whether the brief was closed. The same
builder name had taken #2617 at 17:41. No process worked on it, and the take held it for about 2.5 hours, until a person
looked. #2630 was held the same way earlier that day (root cause `closed-brief-restart`).

## Decision

1. **A closed brief is left.** For each recorded builder that is not live, `watch_builders` reads its brief's issue once.
   A closed brief, merged or not planned, gives `left (brief closed)` before any other reason, with or without an open
   pull request; no resume prompt is written and nothing starts. A read that fails is not closed: the restart goes on as
   before.
2. **Its record is dropped.** When its process has ended, the builder's process record, its exit file and what
   `builders.json` kept of it are removed, so its folder is free. A process that is still there keeps its record and is
   not stopped.
3. **A dead take is released.** In the same pass, for each recorded builder with no process, the watchdog reads the open
   briefs labelled `agk:taken` that no open pull request names, and posts `released: <name>` (with its `build (<x>)`) for
   each live take of that name on a brief other than the recorded one. It then removes the label `agk:taken` when no other
   live take is left. The queue reads the brief as free from then on.
4. **What is kept.** A take is not released while any of these holds:
   - it is younger than one pass: `[autopilot] interval_minutes`, and at least the 10 minutes of the installed pass;
   - the builder's folder showed a sign of work (ADR-0568 decision 2) within that time, as a session a person started by
     hand does, which writes no record; or the other side of a laptop runs a job of that name;
   - the builder waits for an answer: its blocked hand-over (ADR-0968), or a `Question:` newer than the take;
   - another account posted it, since a release counts only from the take's own account;
   - a read or the post failed.
   In every case but the waits for an answer and another account's take, the finished builder's record stays too, so the
   next pass knows the name and tries again.
5. **The class stays closed.** A test runs `watch_builders` with a closed brief for an ended and an idle builder, with and
   without an open pull request, and for each state of its last job, and asserts that none starts a session.

No setting is added or changed.

## Consequences

A finished brief costs no builder run, and a brief held by a dead take is ready again within a pass or two. The cost is one
issue read per restart candidate and, while a recorded builder has no process, one listing and the comments of the taken
briefs without a pull request (answered by the read cache when unchanged). A builder of the same name on another machine
is not visible here: past the first pass its take is protected only by its open pull request or its question.

## Alternatives

- Read the closed pull requests to find the merged one: rejected, more reads, and a brief closed as not planned has none.
- Read the brief in `builder_facts` for every record: rejected, a live builder would cost a read on every pass.
- Let the take lapse after `[flow] claim_hours`: rejected, that is the wait this brief removes.
- Drop the record at once and release a young take never: rejected, no later pass would know the name.

## Residual

- 2026-12-25: measured by the next merge while a builder is ended (expected: `left (brief closed)`, no start, and any dead
  take of that name freed within a pass or two).
