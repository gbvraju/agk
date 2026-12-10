# ADR-1022: The steward lists its unread Tells at start and refresh

- Status: Proposed
- Date: 2026-12-10
- Deciders: maintainers (the owner's yes on brief #2447, 2026-12-10T10:48Z; the conductor's answer to Q-2447-1)
- Related: ADR-0953, ADR-0823, brief #2447, brief #1970, brief #327, SPEC-0059, plan #661
- Requirements: REQ-066

Protected classes: `scripts/agk/`, `tests/kit/`, `agk.toml`

## Context

The steward's lesson 7115942189 (2026-11-23): a run read the `agk-conductor` issue only for conductor lines and
missed two `Tell:` messages addressed to its session; the next list named neither. `steward.py start` and `refresh`
read the memory and the waiting rows but never the session's inbox, which `session.unread_comments` and
`session.move_mark` already serve (brief #327), and which the conductor's sweep prints, moving the mark only after
printing (brief #1970, ADR-0823). The decision is ADR-0953's live-run rule for the steward's start; this ADR exists
because the build also changes `agk.toml`, a class ADR-0953 does not name (session rule 36).

## Decision

1. `steward.py start` and `steward.py refresh`, when they end with code 0, print one line per unread
   `Tell: <session> ...` by a listed author on the open `agk-conductor` issue, oldest first, as
   `tell: comment <id>: <line>`, and move the session's inbox mark only after the lines are printed.
2. An issue listing or comment read that fails prints `tell: unknown (the conductor issue cannot be read)` and moves
   no mark; no open `agk-conductor` issue prints nothing; `[personal] forge = "files"` reads nothing and prints
   `tell: none (setting: personal.forge)`.
3. `agk.toml`: `tests/kit/test_steward_tells.py` joins the `[[testing.map]]` entries of `scripts/agk/steward.py` and
   `scripts/agk/session.py`, and `testing.whole_tests` as the guard that the steward role's start and refresh
   commands read its Tells.

## Consequences

One more paged GET of the conductor issue per steward start and refresh; no write. A Tell is data (session rule 38)
and never an approval. A new clone lists the Tells since the session's last `Request:`, as `inbox` does.

## Residual

None.
