# ADR-1014: The conductor lease names its session, every conductor takes it first and every start checks it

- Status: Proposed
- Date: 2026-12-10
- Deciders: maintainers (the owner's yes on brief #2439, 2026-12-10T10:48Z)
- Related: ADR-0368, ADR-0585, ADR-0592, ADR-0654, SPEC-0064, REQ-071, brief #2439, plan #661
- Requirements: REQ-071

Protected classes: `scripts/agk/`, `.claude/`, `tests/kit/`, `agk.toml`

## Context

On 2026-12-10 a second conductor, started under the same name as the first, ran beside it for about 19 minutes. The
lease on the plan issue was keyed by name only, so a second session under the held name took it as its own; under the
short-job cadence (ADR-0585) only the supervisor's pass took it, the role prompts only showed it, and
`launch.py role --role conductor` checked this machine (ADR-0592), never the lease (brief #2439).

## Decision

1. **The token.** A take writes a session token, 16 hex characters from `secrets.token_hex(8)`, made on the
   checkout's first take and kept in the lease mark as `<name> <token>`. The marker's first line becomes
   `Conductor: active <time> <name> since <time> token <token>`; the old line without a token still parses. A job that
   the supervisor's pass starts gets the pass's token in `AGK_LEASE_SESSION`, because it runs in its own worktree.
2. **The take.** While the lease is valid, `--take NAME` and `--release NAME` succeed only when the marker names NAME and
   carries this session's token; a marker without a token is this checkout's only when its mark names NAME, and the
   next renew writes the token. Otherwise exit 3 with `lease: held by <holder> in another session until <time>` (same
   name) or the old line (another name), each naming `plan_issue`. The stall relay and the 10-minute lapse are unchanged.
3. **First step.** `launch.CONDUCTOR_NOTE`, which `WATCHDOG_PROMPT`, `JOB_PROMPT` and the role start carry, and
   `.claude/agents/conductor.md` say: first run `python3 scripts/agk/conductor.py lease --take <name>`; on a refusal
   print `close-tab: <name>: another conductor holds the lease; this session ends` and end.
4. **Every start.** `launch.role_main` with `--role conductor` reads the holder (`common.conductor_lease_held`) after
   the machine and login checks; a valid lease of another session prints
   `stuck: conductor <session> not started (lease held by <holder> until <time>)` and starts nothing. A lease that
   cannot be read stops no start: the started conductor's first step takes it.
5. **Settings.** `[flow] plan_issue` unset: no lease, nothing of this ADR runs (Q-B33-1). Nothing else is read.

## Consequences

One conductor at a time across machines, cloud sessions and a person's own start. One GET and at most one marker edit
per conductor start. A cloud conductor has no mark, so it refuses while another session holds the lease. Two takes in
the same second can both succeed once; the loser ends at its next take (Q-B33-2). `tests/kit/test_conductor_lease_session.py`
pins the prompts, the role file and the start functions of `launch.py`, the class guard.

## Residual

- Q-B33-1 (2026-12-10): with `plan_issue` unset two machines can each run a conductor; kept so.
- Q-B33-2 (2026-12-10): no compare-and-swap on the marker edit; accepted.
