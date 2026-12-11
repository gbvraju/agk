# ADR-0999: Requirement statuses follow their proof on a schedule (REQ-003, brief #2428)

- Status: Proposed
- Date: 2026-12-11
- Deciders: maintainers
- Related: ADR-0321, SPEC-0010, amendment 133, amendment 311, SPEC-0064, ADR-0854, ADR-0264, brief #2428, plan #661
- Requirements: REQ-003

Protected classes: `scripts/agk/`, `tests/kit/`, `kit/`, `agk.toml`, `.claude/`

## Context

`scripts/agk/req_status.py` (ADR-0321) reports and applies the status of each requirement from its proof, and nothing
runs it: no pass, sweep, workflow or skill. On main db2f279e REQ-009 to REQ-014 read `planned` while their builds and
proofs are recorded. ADR-0321 decision 3 gives the run to the conductor, in one pull request of its own, and calls it a
heavy step. SPEC-0010 rule 7 keeps a test run out of `make governance` (amendment 133 item 3), so governance is not the
place; the supervisor's pass (SPEC-0064) already runs steps once per default-branch tip (`pass_reprove`, ADR-0854).

## Decision

1. `req_status.py report --save` also writes one untracked file, `<git dir>/agk/req-status.json`: the UTC time, the HEAD
   it ran on, the ids of each outcome (`to-done`, `proof-fails`, `unknown`, `no-proof`) and the failing files of each
   `done` whose proof fails. It is for a whole run only: `apply` and `--req` refuse it.
2. A new setting, `[flow] status_hours`: 24 when unset, 0 off, a whole number up to 720; any other value is refused
   naming `flow.status_hours`.
3. `conductor.py watchdog --pass` gains `pass_status`, after the pass's sweep: unless the setting is 0, personal mode,
   no `[proof]` table, paused, a red-branch issue, a main folder not clean on the fetched default tip, a save on that tip,
   a save newer than `status_hours`, or a status run that still lives, it starts
   `lock.py run --name heavy -- <python> req_status.py report --save` detached and never waits; one
   `watchdog: status:` line either way. A tip that waits for a run makes a quiet pass a full one (`status_due`, local
   reads only).
4. `conductor.py sweep` reads the saved file, never a test: on the current tip, `STATUS-DUE:` with the `apply` command
   while no `Requirement status:` pull request is open, and `NEEDS-YOU:` for each `done` whose proof fails; with no save
   on the tip and none newer than `status_hours`, `STATUS-CHECK due` with the `report --save` command, for a conductor
   with no local pass.
5. `.claude/agents/conductor.md` gains one sentence: on `STATUS-DUE` the conductor opens the one status-only pull request;
   on `STATUS-CHECK due` it runs the command when idle; a builder runs neither (ADR-0321 decision 3 stands).
6. The kit's `[[testing.map]]` entries of `req_status.py`, `conductor.py` and `config.py` gain the tests of this build,
   and the template `agk.toml` names the setting in a comment.

## Consequences

A requirement's status follows its proof within `status_hours` of a new tip, through one pull request the conductor
opens; a `done` whose proof fails is shown to the owner and never demoted. A project with no `[proof]` table, personal
mode and `status_hours = 0` get no run and no line. The run costs no Actions minutes and no tokens; it holds the heavy
lock for one proof run per tip at most.

## Residual

- 2026-12-11: a status edit that disagrees with the proof is still not refused by a check (ADR-0321 Residual, due
  2026-12-31).
- 2026-12-11: the pid of a run is read back to tell whether it lives; an id reused after the run ended holds the next
  run until the process ends `(verify)` (due 2027-01-31).
