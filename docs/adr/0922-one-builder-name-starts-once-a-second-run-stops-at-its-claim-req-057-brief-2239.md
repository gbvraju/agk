# ADR-0922: One builder name starts once: a second run of the same name stops at its claim (REQ-057)

- Status: Proposed
- Date: 2026-11-30
- Deciders: maintainers (the owner's direction in the steward chat, 2026-11-30: "Yes, file F-st-agk-day-1130a")
- Related: brief #2239, brief #2225, pull request #2226, brief #1355, brief #1391 (ADR-0589), brief #669 (ADR-0322), SPEC-0034, SPEC-0050, plan #661
- Requirements: REQ-057

Protected classes: `scripts/agk/`, `kit/`, `tests/kit/`

## Context

A take carries only the session's name. `session.take` read a live take of the same name as this session's own, so
on 30 Nov two runs of `cb2225`, started by the launcher and by the conductor within a minute, both passed `claim`
and both built brief #2225; the second reserved ADR-0919 in its local text, which another brief held, and its push
was refused (#2226). `launch.py start_with` refuses a second start only on one machine, and `autopilot.py holder`
only on the scripted `jobs --claim` path.

## Decision

1. Each take names its run: `taken: <session> <date>[ build (<x>)] run <mark>[ retakes][ reserves ...]`. The mark
   is a random hex token of 12 characters, made once per brief and build and kept in `<git dir>/agk/run-<n>[-<x>]`
   of the clone (`git rev-parse --git-dir`, so per worktree), never tracked or pushed. `TAKE` reads the mark as
   optional, so every older take still parses.
2. In `take`, the one function `claim` and `next --take` run, the holder of a brief and build is the run of the
   oldest marked live take of the same session and build younger than `[flow] silent_minutes` (a whole number, 1
   or more, default 30); a newer take of another run never refuses it. When the holder's mark differs from this
   clone's, the claim is refused: `skip #<n>: started twice: <session> already holds this brief from another run
   (setting: [flow] silent_minutes)`, exit 1, nothing posted. The same mark passes without a post, as before. A take
   older than the window lets the claim post a new take with its own mark and ` retakes`, the sweep's `SILENT`
   restart (ADR-0322). A value of the setting outside its form is refused by the existing reader, naming the
   setting and never the value.
3. A take without a mark never refuses (Q-2239-1), and a clone outside a git work tree posts an unmarked take as
   before. A take of another build is not judged against this one. When two runs of one name post within the same
   window, the run whose take is newer stops with `lost the take to <session>`, and the older run's later claims
   pass.
4. `kit/templates/runtime/builder.txt`: on `skip #<N>: started twice`, the builder builds nothing, posts
   `Report: none handing over: to <session>` on the brief and ends, so session rule 17 holds.

## Consequences

A second run of one name stops in seconds at its claim, on every start path, because every builder claims. Each
take comment carries one more word. A clone whose mark file is lost and claims again within the window is refused
until the window passes.

## Residual

- 2026-11-30: the launcher and conductor prompt paths are not required to use `autopilot.py jobs --claim`
  (Q-2239-2); measure after this lands.
