# ADR-0958: A finished brief GitHub already closed still loses its taken mark (REQ-041)

- Status: Proposed
- Date: 2026-12-03
- Deciders: maintainers (the owner's direction in the steward chat, 2026-12-03T04:23Z: "Yes, file the taken mark brief")
- Related: brief #2315, brief #2309 (ADR-0955), brief #2298, brief #302 (ADR-0178), SPEC-0050 rule 4, SPEC-0034 rule 5, plan #661
- Requirements: REQ-041

Protected classes: `scripts/agk/`, `tests/kit/`

## Context

Session rule 28 asks the last pull request of a brief for both `Finishes: #n` and `Closes #n`. GitHub's keyword closes
the brief when the pull request merges, before the router's `pull_request` run, and `route.finish_brief` returned for
every brief that was no longer open. ADR-0955 removed `agk:taken` only on the router's own close, so briefs #2298 and
#2309 stayed closed and labelled `agk:taken`, which misleads a person's label filter and `doctor.py`.

## Decision

1. **An already closed brief loses the mark.** When a merged pull request finishes a brief (`route.closing_brief`, the
   one parser) that is a closed issue labelled `agk-brief` and `agk:taken`, `finish_brief` sends the one label DELETE
   of ADR-0955 and nothing else: no comment and no close. An open brief behaves as before.
2. **Only the brief this pull request finishes.** The pull request is read again by GET as before; a closed brief of
   another number, a pull request closed without a merge, an issue not labelled `agk-brief` and a closed brief without
   the label get no write.
3. **Failure and dry run.** A failed DELETE prints one `note:` line and the run passes; a read-only token skips it
   (`skipped (read-only token)`); a dry run prints `#<b> would lose the label agk:taken` and writes nothing.
4. **Settings.** None read or added.

## Consequences

Both close paths, the router's own and GitHub's keyword, end with the brief unlabelled. One DELETE per merged
finishing pull request whose brief GitHub closed. No comment is added on a brief GitHub closed (`Q-2315-1`). No new
setting, label, check or workflow.

## Alternatives

- Drop `Closes #n` from session rule 28 so the router always closes: rejected, the keyword closes the brief even when
  Actions delivers no event, and the rule is outside this brief.
- Also post the `Finished by` comment on a brief GitHub closed: rejected for now (`Q-2315-1`, the conservative reading).

## Residual

- 2026-12-03: a merge made while Actions delivers no event still leaves the label; `survey` and `live_takes`
  (ADR-0955) already treat a finished brief as free, so the queue is not held.
