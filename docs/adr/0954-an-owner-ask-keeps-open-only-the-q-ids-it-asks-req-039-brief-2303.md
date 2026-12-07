# ADR-0954: An owner ask keeps open only the Q ids it asks, never one it cites (REQ-039)

- Status: Accepted
- Date: 2026-12-02
- Deciders: maintainers (the owner's direction in the steward chat, 2026-12-02T12:27Z: "Yes, file the F-st-agk-day-1202c brief")
- Related: brief #2303, brief #1968 (ADR-0815), brief #1616 (ADR-0685), brief #2137 (ADR-0885), brief #1784 (ADR-0747), plan #661
- Requirements: REQ-039

Protected classes: `scripts/agk/`, `tests/kit/`, `agk.toml`

## Context

On 2 December #2289 stayed parked after the owner answered the only Q id its `Owner needed:` asked. The ask's last
paragraph cited an earlier answer on another pull request ("as with your answer on Q-2269-3"), and
`session.open_owner_items` kept every Q id of the ask's body open (ADR-0815 decision 1, "first line and body"). An id
answered before the ask, or elsewhere, is never answered after it, so the ask could not close until the owner posted
the same answer again.

## Decision

1. **The ask's ids.** `session.asked_ids` reads an ask's open ids from its first line, its `Maintainer answer: Q-<id>`
   closing lines (ADR-0747, also in backticks) and its body lines that begin with a Q id (ADR-0815's listed
   questions, also after a bullet). A Q id inside a sentence is a citation: it opens nothing and keeps nothing open.
   ADR-0815 is otherwise unchanged: the ask closes with the answer to its last open id and its offered approvals.
2. **A citation still closes.** ADR-0685 holds: an answer to a cited id closes an ask that has no open id of its own;
   it never closes an ask whose own ids are still open.
3. **The keys are unchanged.** An ask is keyed by its first-line id while that id's maintainers question is open,
   else `owner-needed`, as before; an ask whose first line names no Q id and whose closing line names one keeps the
   `owner-needed` key with that id as its open id. A cited id still open keeps its own `Question:` item.
4. **Every reader.** The router's unpark (`route.owner_unpark`), the steward's `park`, the conductor's owner pass
   and `watch` all reach `open_owner_items` through `session.owner_apply`; one test runs the router and the steward
   over the same citing ask. No setting is added; `[flow] owner_wait_minutes`, `owner_rest_hours`,
   `[steward] settle_amendments`, `review_mode`, `execution` and `pr_mode` read as before. Personal mode parks nothing.

## Consequences

A pull request parked for the owner unparks on the owner's answer to the ask's own ids, whatever earlier answers the
ask mentions. The test map in `agk.toml` names the new test file for `session.py`, `route.py` and
`steward_owner.py`. No new setting, label, check or workflow.

## Alternatives

- First line and closing lines only (the brief's literal answer 1): rejected, it would stop ADR-0815's listed
  questions (`Q-1954-A: the home?`) opening their ids and change that Accepted decision (`Q-2303-2`).
- Drop body ids entirely, also for closing: rejected, it reverses ADR-0685's edge 5.

## Residual

- 2026-12-02: a citation written as its own line that begins with a Q id still reads as an asked question
  (`Q-2303-2`).
