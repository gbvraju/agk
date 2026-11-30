# ADR-0924: An open pull request's brief keeps its `Touches:` in the overlap judgement (REQ-057)

- Status: Proposed
- Date: 2026-11-30
- Deciders: maintainers (the owner's direction in the steward chat, 2026-11-30: "Yes, file the claim-overlap brief")
- Related: brief #2238, brief #2199, brief #2200, pull requests #2205 and #2209, SPEC-0050, brief #1432, brief #1435, plan #661
- Requirements: REQ-057

Protected classes: `scripts/agk/`, `tests/kit/`

## Context

`session.py survey` put a taken brief's `Touches:` in `held` only while no open pull request named it. Once its
builder opened the pull request, `running_conflict`, `overlap` and the sweep's `holders` judged that work by the
pull request's changed files alone. A builder's first pushes carry only tests, so on 29 Nov brief #2200 started and
was claimed beside #2199 on `kit/templates/runtime/builder.txt`, and #2209 met a conflict that needed a person
(#2205 and #2209). SPEC-0050 rule 2 names both sources, a taken brief's `Touches:` and an open builder pull
request's changed files; the code dropped the first once the second existed.

## Decision

1. `survey` keeps, beside `held`, a list `opened` of (brief number, `Touches:` entries) for each brief with a live
   take that an open builder pull request names. `held`, and so the capacity count, is unchanged: the open pull
   request is counted once.
2. `session_plan.opened_clash` judges one open builder pull request by its brief's entries through `clash`, with the
   `exempt` list (`[flow] shared_indexes` and the shared-mechanical files). `running_conflict` (used by `next`,
   `next --take`, `plan` and `claim`), the sweep's `holders` and `hold_pairs` call it after the pull request's
   changed files, so a wait that the files already give keeps today's line, and a wait from the brief's entries
   reads `waits for #<brief> (both touch <file>)`, the line of a taken brief. `session.py overlap` (the `ready`
   count of `demand`) reads `opened` beside `held` with its own matcher.
3. `dependency_wait` applies as today: a holder that depends on the brief lets it start ahead.
4. A pull request with no `Brief:` line, or whose brief has no live take or is closed, holds by its files only. A
   brief built in parts holds its whole `Touches:` while any build's pull request is open (Q-2238-1). No setting is
   added and no setting's reading changes; SPEC-0050 is unchanged (Q-2238-2).

## Consequences

A second brief on a file that running work will change waits for that work to merge instead of meeting a conflict
that needs a person and a re-prove. A brief whose `Touches:` is wider than its pull request turns out to be holds
more until it merges. No GitHub read is added: the brief bodies are in the listing `survey` already reads.

## Alternatives

- Append the open pull request's brief to `held`: rejected, the capacity count (`running_builders + held`) would
  count it twice.
- Judge only by files and ask builders to push the changed files first: rejected, it leaves the class open.

## Residual

- 2026-11-30: `session.py overlap` still uses its prefix matcher for both lists, broader than `clash`; it only counts
  the briefs a launcher may start and never refuses a claim.
