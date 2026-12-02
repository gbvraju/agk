# ADR-0948: A not-blocking question no longer labels its cleared pull request as an owner ask (REQ-039)

- Status: Proposed
- Date: 2026-12-02
- Deciders: maintainers (the owner's word on 2026-11-20 02:17 IST: "Only park for my decisions when there is a conflict otherwise they should clear the all open items and queue")
- Related: brief #2286, SPEC-0032 rule 2, SPEC-0039 rule 5, ADR-0747 (brief #1784), ADR-0483 (brief #1134), ADR-0788 (brief #1901), plan #661
- Requirements: REQ-039

Protected classes: `scripts/agk/`, `tests/kit/`, `agk.toml`

## Context

Brief #1784 (ADR-0747) taught the owner wait that a `Question: Q-… for the maintainers (not blocking): …`, which the
newest verdict on the head calls `does not block` on its `Answers:` line, does not wait on the owner (`nb:<Q-id>`). The
router's `owner_ask` never read that agreement, so it still labelled the pull request `agk:question`, and
`merge_cleared.py` held a cleared head on that label (`owner ask (rule 5)`), `--owner` included. #2284 waited so on
2026-12-02 from 03:47Z until the owner answered at 04:29Z.

## Decision

1. `route.owner_ask` keeps, per Q id, whether its newest `for_maintainers` first line is in the not-blocking form, and
   drops each such id from its open questions when `session.agreed_not_blocking` agrees for the newest trusted verdict
   and the head (with the facts' `carried`, `session.carried_check` of the checkout, as the owner wait passes it). A
   not-blocking question alone gives no `agk:question`; the label falls to the next state as today.
2. The question stays open for the owner: `session.py ask-lines`, the steward's list and the person's queue still show
   it as `nb:<Q-id>`, and an answer closes it as today. No agreement, an unreadable verdict, a verdict on an older head
   that `carried` does not carry, a later plain repost of the id, a plain question beside it or an open `Owner needed:`
   keep `agk:question` (fail closed).
3. The merger keeps reading the label (Q-2286-1, the brief's reading): the router stays the one writer of the owner
   state. No setting is added or changed.
4. The new test file joins the `[[testing.map]]` entries of `route.py`, `session.py` and `merge_cleared.py` in
   `agk.toml`, so a change to any of them runs it.

## Consequences

A cleared head whose only open question is for a later build merges at once (with `[flow] auto_merge = true`, or on the
owner's `--owner` run), and the owner wait, the label and the merger read one function.

## Residual

- 2026-12-02: whether the merger itself should read the agreement rather than the label is Q-2286-1; the brief's reading (no) is taken.
