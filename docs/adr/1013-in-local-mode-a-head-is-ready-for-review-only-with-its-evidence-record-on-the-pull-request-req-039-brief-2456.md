# ADR-1013: In local mode a head is ready for review only with its evidence record on the pull request (REQ-039)

- Status: Proposed
- Date: 2026-12-11
- Deciders: maintainers
- Related: brief #2456, ADR-0909 (brief #2199, the router's ready test this replaces), ADR-0471 (an owner ask first, kept), ADR-0963 (brief #2329, the record comment), ADR-0536, ADR-0605 (the shared record and its note), ADR-0531 (the stop hook), brief #1713, brief #2334, plan #661
- Requirements: REQ-039

Protected classes this pull request changes: `scripts/agk/` (`route.py`, `session.py`, `prepush.py`), `.claude/`
(`hooks/stop_check.py`), `tests/kit/` (`test_ready_record.py`, and the record comment in the local cases of
`test_route_local.py`, `test_route_latest.py` and `test_route.py`) and `agk.toml` (the `[[testing.map]]` lines only).
`kit/hashes.json` is not edited by hand.

## Context

In three weeks 425 fix items said "no evidence record for this head". The router read readiness from the `Evidence:`
line of the builder's ready `Report:` (`route.local_proof`, ADR-0909); the conductor's `evidence.py check` reads the
record from the shared folder, the note or the `Evidence record:` comment; the review queue (`session.review_line`)
read neither, so a head the router labelled `agk:build` (#2403), or whose label an owner ask set first (#2406), was
still reviewed only to ask for the record. Prepush recorded only on request.

## Decision

1. `route.ready_record(f, head)` is the one reading: `failed` when the newest `Report:` of the pull request's author on
   the head names a failed step; `ok` when a comment by that author or an `agent_apps` app holds
   `Evidence record: <head> <sha256>` with a fenced schema 1 record of that digest for exactly the head, or when a
   verdict author's `Report:` on the head carries `Local evidence: <head> Evidence check: agrees` (the conductor's own
   re-prove or evidence record); else `none`. An `Evidence:` line in a report is a pointer, never the proof.
   `route.local_proof` returns it, so the router's `agk:build` for a ready local head means "no record comment".
2. `route.base_state` keeps ADR-0471's order: an open owner ask labels `agk:question` first.
3. In local mode (`route.record_open`) `session.review_line` skips a non-draft pull request whose head no verdict
   names, a ready `Report:` of its author names, and `ready_record` is not `ok`, with
   `no evidence record for this head (the builder posts it)`; a builder `Question:` after that report keeps it listed
   as `question only; no evidence record for this head`. An unreadable comments page is listed with
   `comments unreadable`, never skipped. Hosted mode is unchanged.
4. With `execution = "local"` and no `[personal]` table, `prepush.py` without `--record` records as `--record auto`
   and prints `after the push: python3 scripts/agk/evidence.py post --pr <n> --head <head>`. `--record FILE` and the
   other modes are unchanged.
5. The stop hook, in local mode outside personal mode, after a green governance run, blocks once when the author's
   ready `Report:` names the checkout's HEAD and `ready_record` is `none`, naming `evidence.py post`; with
   `stop_hook_active` it allows the stop, and a read that fails allows it with one line.
6. The builder's start text (`session.PROMPT_TAIL`) asks for the post before the ready `Report:`.

## Consequences

The router, the queue and the hook read readiness one way, and a test asserts each caller uses `ready_record`, so a
fourth reader cannot depart. No review is spent on a local head without its record. The hook adds one GET of the
comments in local mode (and, without `execution = "local"`, the router's one search for the record issue). No label,
comment kind, workflow or check is added.

## Residual

- 2026-12-11: Q-2456-1, the brief's Q-B29-1 (the record comment as the only proof), read as its recommendation (yes).
- 2026-12-11: Q-2456-2, the brief's Q-B29-2 (a builder's question on a head without its record is answered, not
  reviewed), read as its recommendation (keep).
