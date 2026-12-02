# ADR-0955: A brief a merged pull request finished holds no other brief, and the close removes its taken mark (REQ-041)

- Status: Proposed
- Date: 2026-12-02
- Deciders: maintainers (the owner's direction in the steward chat, 2026-12-02T18:49Z: "Yes, file the finished brief holds nothing brief")
- Related: brief #2309, brief #2238 (ADR-0924), brief #302 (ADR-0178), SPEC-0034 rule 5, plan #661
- Requirements: REQ-041

Protected classes: `scripts/agk/`, `tests/kit/`

## Context

On 2026-12-02 brief #2298 waited 39 minutes behind brief #2274, which the merge of #2306 had already closed. The
plan's survey reads a brief's state from GitHub's open-issue listing, which lagged the close by more than 20 minutes,
and `live_takes` kept #2274's take live for `claim_hours` after the merge, whether or not that merge finished the
brief. The router's `finish_brief` closed the brief and left its `agk:taken` label, which the free-slot count reads.

## Decision

1. **A finished brief holds nothing.** A take made before the merge of a pull request whose body finishes the brief
   (`route.closing_brief`: `Finishes: #n`, or `Closes #n` beside `Brief: #n`) is not live, and such a merged pull
   request keeps no take live. In the survey, a listed brief that a merged pull request of the survey's own
   pull-request read finished, with no open pull request naming it, goes into neither `held` nor `opened`, does not
   count as running in the free slots and is not offered (`finished by #<pr>`). No extra GitHub call. A merged
   `Brief: #n` with no `Finishes:` keeps the `claim_hours` window (SPEC-0034 rule 5).
2. **The merge removes the mark.** `finish_brief` removes `agk:taken` from the brief it closes, with one DELETE
   after the close, only when the brief carries it; a failed removal prints one `note:` line and the close stands.
   A dry run names the removal and writes nothing.
3. **Settings.** `[flow] claim_hours` and `max_builders` are unchanged and keep their refusals, which name the
   setting, never the value. No setting is added.
4. **Reopened briefs.** An open pull request naming a finished brief, or a take newer than its finishing merge, holds
   it again as before.

## Consequences

A brief is offered on the first plan pass after its blocker's finishing merge, whatever GitHub's listing shows. A
merge made while Actions delivers no event leaves the label, and answer 1 still frees the plan. A brief reopened
with neither a new take nor an open pull request is not offered while its finishing merge is in the survey's read
(`Q-2309-2`). No new setting, label, check or workflow.

## Alternatives

- Read each listed brief's issue again with GET: rejected, one call per brief per pass.
- Drop a finished brief whose merge is older than the survey's recent read (`Q-2309-1`): rejected, the recent read
  already covers `claim_hours`, the only window in which the hold happens.

## Residual

- 2026-12-02: a finished brief is seen only while its finishing merge is in the survey's own pull-request read; the
  plan's recent read covers `claim_hours`, the window in which the hold happens (`Q-2309-1`).
- 2026-12-02: a reopened brief with neither a new take nor an open pull request is not offered while its finishing
  merge is in that read (`Q-2309-2`).
