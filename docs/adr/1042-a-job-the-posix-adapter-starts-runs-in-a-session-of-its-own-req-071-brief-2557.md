# ADR-1042: A job the POSIX adapter starts runs in a session of its own

- Status: Proposed
- Date: 2026-12-20
- Deciders: maintainers (brief #2557, filed on the owner's "yes" in the steward chat, 2026-12-20)
- Related: ADR-0606, ADR-0662, ADR-1027, ADR-1034, SPEC-0064 rule 5, plan #661
- Requirements: REQ-071

Protected classes: `scripts/`, `kit/`, `docs/`, `tests/kit/`, `config/`

## Context

Inside WSL the scheduled pass is `wsl.exe ... bash -lc "... conductor.py watchdog --pass"` (ADR-0606). It starts a job as
its last step and ends, and WSL then hangs up the processes of that session. `scripts/start-session-local.sh` started the
job with `nohup ... &` in the same session. On the owner's laptop all 13 conductor jobs started from 2026-12-19T20:47Z to
2026-12-20T06:31Z ended within 3 seconds; the one exit record kept says 129, which is 128 + SIGHUP. `nohup` ignores the
signal only until a program sets a handler of its own; that claude does is inferred from that exit code.

## Decision

1. **A session of its own.** The adapter's background start runs the wrapper with `setsid nohup`, in
   `scripts/start-session-local.sh` and its template, which stay identical. `lock.py` and `conductor.py` already start
   their background jobs this way (`start_new_session`).
2. **No `setsid`.** Where the program is missing (macOS by default) the job starts with `nohup` alone, as before.
3. **Unchanged.** The record files, the GNOME Terminal tab, the Windows adapter, every setting and the schedule.

## Consequences

A review or build that a scheduled pass starts in WSL runs to its end. Such a job no longer ends with the terminal that
started it; `.agk-session-pid` names the process to stop, as before.

## Residual

- 2026-12-20: shown with a stand-in for claude that handles SIGHUP, started through `wsl.exe`; the owner's first
  scheduled pass after the merge confirms it with claude itself (due 2027-03-31).
- 2026-12-20: whether a job on macOS outlives a crontab pass was not tried (due 2027-03-31).
