# ADR-0885: The conductor withdraws an owner ask it posted with one line

- Status: Proposed
- Date: 2026-11-29
- Deciders: maintainers
- Related: SPEC-0059, ADR-0497, ADR-0722, ADR-0723, ADR-0815, ADR-0874, REQ-039, brief #2137, brief #1168, #2109
- Requirements: REQ-039

Protected classes: `scripts/agk/`, `.claude/` and `tests/kit/`

## Context

Brief #1168 (ADR-0497) made only the owner's answer close an `Owner needed:`. On #2109 the conductor asked for a
re-run (comment 7239990441), the builder's next head was green, and the conductor posted a free-text `Note:` that
the ask was withdrawn (7240355812). Nothing reads that note: `route.owner_ask` kept `agk:question`, and
`session.open_owner_items` kept the `owner-needed` item, so the owner wait (SPEC-0059 rule 10) parked the pull
request 23 seconds later, until the owner answered.

## Decision

1. A comment whose first line is `Owner ask withdrawn: <comment id>: <reason>` (`session.OWNER_WITHDRAWN`, imported
   by `route.py`) withdraws one ask. It counts only when its author is a listed verdict author and the author of
   the `Owner needed:` with that comment id, posted earlier. An ask by another author, an unknown id, a line posted
   before the ask, a line with no reason and any other text (the `Note:` of #2109 included, Q-2137-1) close nothing.
2. In the router the withdrawn ask closes alone: the approvals only it offered leave with it and none is given, a
   merge ask can be withdrawn the same way, and a builder's maintainers question stays open. Other open asks, and
   any `Owner needed:` posted after the withdrawal, stay open.
3. In the owner wait the withdrawal closes the item while the withdrawn ask is the newest ask of its key; an ask
   keyed by an open Q id leaves that question open. The approval ask (`agk:approve`) is withdrawn the same way; an
   amendment or spec approval is never given by it, and the label-only `approve` park still needs the owner.
4. A park whose item a withdrawal closed is lifted with one `Unparked-by: withdrawn <comment id>`, the withdrawal's
   id; `UNPARKED_BY` reads that form.
5. The conductor guard allows the line as any comment; it is not a form line. The conductor's role file names it in
   its owner-ask sentence; a redundant clause of the tidy sentence is cut, so `.claude/agents/conductor.md` stays at
   4877 words and 37 rule lines (ADR-0874).
6. `review_mode`, `spec_approvers` and `[flow] owner_wait_minutes` keep their meaning; a withdrawn ask ends the wait
   at once.

## Consequences

A pull request whose ask no longer applies stops waiting on the owner as soon as the conductor withdraws it. The
#2109 sequence gives no label and no park (`tests/kit/test_route_owner_ask.py`, `test_2137_*`).

## Residual

None.
