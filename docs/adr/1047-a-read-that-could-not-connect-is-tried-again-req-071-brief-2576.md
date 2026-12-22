# ADR-1047: A read that could not connect is tried again

- Status: Proposed
- Date: 2026-12-22
- Deciders: maintainers (brief #2576, filed on the owner's word in the steward chat, 2026-12-22)
- Related: brief #210 (answer 6), brief #1251 (ADR-0548), brief #1335 (ADR-0565), plan #661
- Requirements: REQ-071

Protected classes: `scripts/agk/`, `tests/kit/`, `config/`, `docs/`

## Context

On 2026-12-22 two reviewer passes on the owner's WSL 2 laptop reviewed nothing: `conductor.py lease --take` failed
with `the comments of #661 cannot be read`, and one pass could not release its lease either. GitHub reads from that
laptop fail on and off with `dial tcp ...:443: i/o timeout`. `session.gh`, the one `gh api` call of the kit's reads,
retried only a rate limit, and `session.pages` fails a whole list when any one page is not a list, so one timed-out
page among the 15 of #661 failed the lease.

## Decision

1. **The retry.** `session.gh` tries a GET again when it got no answer from GitHub: `gh` failed, printed no HTTP
   status, and its error is one of the network messages of `common.UNREACHABLE` (a timeout, a refused or reset
   connection, a name that does not resolve). It tries at most `NETWORK_RETRIES = 2` more times, `NETWORK_WAIT = 0.5`
   seconds apart, so a read that keeps failing gains about one second and ends as before, `None` with the last error
   in `LAST_ERROR`. A page of `session.pages` therefore fails only when its last try fails.
2. **What is not retried.** A write (`POST`, `PATCH`, `PUT`, `DELETE`) is never sent twice: one that timed out may
   have landed. An HTTP answer (a 404, a 403, any `(HTTP nnn)`) is GitHub's own and reads as `None` at once. A rate
   limit keeps its own wait (brief #210 answer 6, ADR-0565).
3. **No setting.** The two numbers are constants beside `PAGE` in `session.py`.
4. **The class stays closed.** `tests/kit/test_session_reads.py` names every kit function that builds a `gh api`
   command itself rather than reading through `session.gh`; a new one fails the test until it is named there.

## Consequences

Every kit command that reads through `session.gh` (the conductor, the supervisor's pass, the steward's reads, the
router in hosted runs) reads through one passing timeout. A good read makes no extra call; a failing one makes at most
two more GETs. The waits are not counted as rate-limit waits in the call record (ADR-0776). The functions named in the
test keep their own transport, retry or write path, unchanged.

## Residual

- 2026-12-22: the brief names `docs/` among this ADR's classes; `docs/` is not a protected class
  (`config/protected-paths.txt` names `docs/requirements.md` alone), and `config/` is added for the signal row.
