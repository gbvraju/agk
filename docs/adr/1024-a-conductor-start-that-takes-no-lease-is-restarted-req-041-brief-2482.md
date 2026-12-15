# ADR-1024: A conductor start that takes no lease is restarted within 15 minutes, from one printed rule

- Status: Proposed
- Date: 2026-12-13
- Deciders: maintainers (the owner's yes on brief #2482, 2026-12-11T11:42Z)
- Related: ADR-0368, ADR-0554, ADR-1014, SPEC-0034, REQ-041, brief #2482, plan #661
- Requirements: REQ-041

Protected classes: `scripts/agk/`, `.claude/`, `tests/kit/`, `docs/`, `config/`, `agk.toml`

## Context

On 2026-12-11 the cloud launcher posted `Started: conductor-long` on the plan issue at 09:44Z while the lease was free.
That session never took the lease and posted nothing. The next launcher run skipped a restart because its prompt holds
a 30-minute window in words, so the lease stayed free until 10:43Z, 59 minutes. `conductor.py lease --show` printed only
`lease: free`, which cannot tell a dead start from one in progress. The laptop's scripted pass has its own dead-start
rule (`job_running`, ADR-0554), but it is private to that pass and never printed (brief #2482).

## Decision

1. **The restart line.** When the lease is free, `lease --show` keeps its first line and prints a second line, read
   from the plan comments it already reads. The newest `Started: <session> ...` comment by a listed verdict author
   decides. `Started: cb...` and `Started: steward...` lines do not count, and the start's time is the earlier of its
   readable stamp and the comment's time. The line is `restart: due (no live start)` when there is no start, or when
   a `Conductor:` marker under any name is stamped at or after the start. It is
   `restart: wait <m> min (start <session> <UTC> has not taken the lease)` while the start is younger than
   `START_GRACE`, and `restart: due (start <session> <UTC> took no lease in <m> min)` after that. A start in the future
   reads as age 0. A held lease prints no `restart:` line, and the exit code stays 0.
2. **The grace.** `START_GRACE` is a constant of 15 minutes, `LEASE_MINUTES` plus 5 (Q-2482-1). No setting is added.
3. **Settings.** With `paused = true` on the default branch the line is `restart: none (agk paused)`. With `[flow]
   plan_issue` unset the output is only the off line, as before. An empty or template `verdict_authors` list counts
   no start. Nothing else is read.
4. **The take comes first.** `.claude/agents/conductor.md` names `lease --take <name>` as the first command in every
   mode, before the files a long session reads, so a live start shows within about a minute.
5. **The steward and the launcher.** The steward names a `restart: due (start ...` line and its time to the owner,
   sends no `Tell:` and fires nothing. `docs/guides/reference.md` gives a launcher the rule: restart on
   `restart: due`, never on a time window of its own. Changing the cloud launcher tasks is the owner's step (Q-2482-3).
6. **The signal.** `config/signals.toml` gets the row `conductor-restart-line`, kind `none`, because the line is printed and never posted (ADR-1018).
7. **Unchanged.** `job_running` and the plain `watchdog` stay as they are (Q-2482-2). `setup.py` reads only the first
   line of `lease --show`.

## Consequences

A dead conductor start is visible as `restart: due` 15 minutes after it was posted, from one tested rule. The cloud,
the steward and a person all read it, and no GitHub call is added. Once the owner changes the launchers, the worst
case falls from about 60 minutes to about 30. A slow start that takes the lease after the grace may meet a second
start; the lease refuses the second one (ADR-1014).

## Residual

- Q-2482-2 (2026-12-13): the laptop's plain 30-minute `watchdog` gives no grace to a start in flight; kept so, as
  `conductor_gate` keeps one conductor per machine.
- Q-2482-3 (2026-12-13): the cloud launcher tasks act on the line only after the owner changes their step 1a.
