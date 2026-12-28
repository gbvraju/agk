# ADR-1077: An over-cap report is final only while no ruling is newer (REQ-057)

- Status: Proposed
- Date: 2026-12-27
- Deciders: maintainers (brief #2650, filed on the owner's word of 2026-12-27T17:00Z: "yes")
- Related: brief #2650, brief #2645 (ADR-1075), brief #1389 (ADR-0586), ADR-0583, SPEC-0049 rule 10, SPEC-0064 rule 4,
  SPEC-0050 rule 3, plan #661
- Amends: ADR-1075 (decision 2)
- Requirements: REQ-057

Protected classes: `scripts/agk/`, `tests/kit/`, `docs/`, `config/` (its signal row)

## Context

On 2026-12-26 at 19:39 UTC a builder stopped at its cap on #2638 (`Report: aac32b57 over cap 12.2/12 hours`). The owner
ruled at 09:15 UTC the next day that the work goes on, and no builder ran until a person started one at about 14:35
UTC. The watchdog held an `over cap` report final for ever, whatever a person said after it (root cause
`over-cap-sticks`); ADR-1075 decision 2 had kept it so when it lifted the hand-over.

## Decision

1. **A ruling lifts an over-cap report.** It is final only while no ruling is newer. A ruling is a
   `Maintainer answer:` after it by an account of `verdict_authors` or `spec_approvers`, or a `Size:` line of the brief
   that now gives a cap at or above the figure the report names. This replaces decision 2 of ADR-1075; its other
   decisions stand.
2. **No other line is a ruling.** A `Verdict:`, a `Correction:`, an `Answer:` or a line by an account that is not listed
   leaves the report final.
3. **One rule for the size.** The watchdog reads it with `session.parked`, by which `session.py next` already offers the
   pull request again, for hours and for tokens. A report with no figure, or by another account than the pull request's
   author, is lifted by no size.
4. **One job per ruling.** The lifted builder is restarted as one `fix` job by the rules of any other event. A raised size
   has no comment and so no time: it is itself the event until the builder's next post, push or start.
5. **Closing the pull request is a ruling that starts nothing.** While the brief stays open, a builder whose own pull
   request was closed unmerged with an `over cap` report as its newest, posted after the builder's newest take, is final
   whatever the age of the take and whatever answer or size follows. A new take of the brief is new work and starts, as
   does a builder that never had a pull request.

No setting is added. The watchdog makes one GET of the brief per over-cap builder and pass, and only while no answer
lifted the report. For a builder with no open pull request it also reads the pull requests updated since its take, and
the comments of a closed one of its brief. A park, a closed brief, a job that failed twice and the room on the machine still hold the builder.

## Consequences

A ruled item resumes within one pass of the laptop's supervisor. An over-cap builder with no ruling waits as before.

## Alternatives

- Let any owed line lift it, as for a hand-over: rejected, the conductor's fix list would lift a cap only a person may
  lift (SPEC-0049 rule 10).
- Leave out a line by the builder's own login: rejected, in solo mode the owner and the builder share one account, so the
  owner's ruling on #2638 would not have counted.
- Wait for a verdict after a raised size: rejected, a draft gets none, so the item would be stranded again.

## Residual

- 2026-12-27: measured by the next ruled over-cap item (expected: a job within one pass of the ruling).
- Any `Maintainer answer:` after the report lifts it, whatever it says: an answer that means "stop" goes with closing or
  parking the pull request.
- In solo mode the kit cannot tell the owner's `Maintainer answer:` from one a session posted under the same account; the
  rule that no builder posts one is what holds it, as for `Confirmed:` (session rule 29).
- A closed pull request holds only its over-cap builder (decision 5). One closed after any other report, with its brief
  open and its take younger than `[flow] claim_hours`, is read as a builder with no pull request yet, as before.
