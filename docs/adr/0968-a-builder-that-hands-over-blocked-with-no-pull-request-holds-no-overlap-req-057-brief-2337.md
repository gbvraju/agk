# ADR-0968: A builder that hands over blocked with no pull request holds no overlap (REQ-057)

- Status: Proposed
- Date: 2026-12-07
- Deciders: maintainers (the owner's word on brief #2337, 2026-12-07T19:54Z: "Yes, file F-st-agk-day-1206a with amendment 298")
- Related: brief #2337, SPEC-0034 rules 3 and 5, SPEC-0050 rules 2 and 4, amendment 298, ADR-0964, ADR-0922, ADR-0325, plan #661
- Requirements: REQ-057

Protected classes: `scripts/agk/`, `tests/kit/`, `agk.toml`, `docs/`

## Context

A take of a brief with no builder pull request holds the brief's whole `Touches:` list against every other claim
(`session.py` `survey`) until `released:`, a finishing merge or `[flow] claim_hours`. A builder that takes a brief and
at once posts `Report: none handing over: blocked: <what>` changes no file, yet holds that overlap for the whole window.
On 2026-12-06 cb2319 did so on #2319, and the claim of #2043, the eval record #2319 waited on, was refused as
`skip #2043: waits for #2319` until the take lapsed (Q-2043-1). ADR-0964 freed only the record-only re-prove.

## Decision

1. **A blocked take.** A live take of brief N is blocked when brief N has exactly one live take, a later comment on
   brief N by the same account has the first line `Report: none handing over: blocked: <what>`, no take was posted
   between the two, and no take is newer than that Report. `session.stopped_takes` and `session.blocked_take` read it
   from the comments the survey already holds; no new read.
2. **It holds no overlap.** `survey` keeps such a brief in `held` with no `Touches:`, so `overlap`, `claim_overlap`,
   `next` and `plan` (`session_plan.running_conflict`, the wave clash) judge no file of it. It still holds its brief:
   `judge` prints `taken by <session>` for another session, it is not offered, its reservation stands, it counts toward
   `[flow] max_builders` (Q-2337-2) and it lapses or is released as today (SPEC-0034 rule 5; amendment 298).
3. **The restart re-judges.** In `take` a blocked take is not the session's own, and `twice` reads no stopped take as
   another run: a restart of the same session name posts a new take (`retakes`) through the `gate`, so the overlap is
   judged afresh and the brief holds its `Touches:` again from that take.
4. **An open pull request still holds.** A brief named by an open pull request keeps its changed files and its
   `Touches:` (brief #2238) whatever its Report says; only the head `none` is read.
5. **Settings.** No new key. `pr_mode`, `review_mode`, `execution`, `[flow] claim_hours`, `claim_stale_hours`,
   `silent_minutes` (but answer 3), `max_builders`, `shared_indexes`, `assign` and `builder_start` read as today; an
   invalid `claim_hours` or `silent_minutes` is still refused naming the setting. Personal mode reads the sidecar's
   comments the same way.

## Consequences

The record or brief a blocked builder waits on is claimed at once instead of after up to `[flow] claim_hours`. Two live
takes, other handover reasons, a Report on a head, an older Report, another account's Report or a newer take hold as
today. One new test file, `tests/kit/test_session_blocked_take.py`, in the `session.py` entry of `[[testing.map]]`.

## Alternatives

- Free the blocked brief itself too: rejected (Q-2337-3), it would be offered again and again; the conductor restarts it.
- Shorten `[flow] claim_hours`: rejected, it ends every take sooner, not only a stopped one.

## Residual

- 2026-12-07: a blocked builder with no pull request still posts no `released:` (SPEC-0034 rule 5,
  `kit/templates/runtime/builder.txt` HANDING OVER); this ADR makes that release unnecessary for overlap, not for the
  brief.
