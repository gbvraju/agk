# ADR-1075: A hand-over is final only while no newer answer is owed (REQ-057)

- Status: Proposed
- Date: 2026-12-26
- Deciders: maintainers (brief #2645, filed on the owner's word of 2026-12-26T13:39Z: "yes")
- Related: brief #2645, brief #1355 (ADR-0568), brief #1389 (ADR-0586), brief #2337 (ADR-0968), brief #2628
  (ADR-1070), brief #2634 (ADR-1072), SPEC-0064 rule 4, SPEC-0059 rule 10, SPEC-0050 rule 3, plan #661
- Requirements: REQ-057

Protected classes: `scripts/agk/`, `tests/kit/`, `docs/`, `config/` (its signal row)

## Context

On 2026-12-26 a builder posted `Report: 699de24 handing over: blocked: Q-2637-1` on #2638 at 06:28 UTC. The owner
answered at 07:50 UTC, and no builder ran until a person started one at 13:40 UTC. The watchdog read the newest
`Report:` alone: a hand-over was `left (final report)` for ever, before anything newer was looked at (root cause
`final-report-sticks`).

A builder that hands over before it has a pull request does so on its brief. There its take also ages out after
`[flow] claim_hours`, so a late answer found no session; and until then the hand-over was not read, so the blocked
builder was restarted each hour with no answer.

## Decision

1. **An owed line lifts a hand-over.** A `Report: <head> handing over: <reason>` is final only while no owed line
   (`Verdict:`, `Correction:`, `Answer:` or `Maintainer answer:`, as `owed_of` reads them) is newer. With a newer one
   the ended builder is restarted as one `fix` job by the rules that serve any other event: a park, a closed brief, a
   job that failed twice and the room on the machine still hold it.
2. **`over cap` stays final** whatever follows: the pull request then waits for a person (session rule 32).
3. **One list of forms.** `FINAL_FORMS` holds the endings a `Report:` may have, and a test asserts that each form but
   `over cap` is lifted, so a new wording cannot strand an answered item.
4. **The same on a brief.** With no pull request, the newest blocked hand-over of the take on the brief is final until
   an owed line there is newer, and the age of that take counts from the answer. A builder that blocks again after its
   answer waits for the next one. A newer take by another session ends this.
5. **Only a listed account lifts a hand-over.** The repository may be public, so on a handed-over item, and on the
   brief, an owed line counts only by an account of `verdict_authors` or `spec_approvers`; anyone else's starts no job.

No setting is added, `claim_hours` keeps its meaning for a builder that went silent, and no new call is made.

## Consequences

An answered question resumes within one pass of the laptop's supervisor. A builder blocked before its first push waits
for its answer instead of being restarted each hour.

## Alternatives

- Let the supervisor act on the `run: session.py resume --pr <n>` line of an unpark: rejected, an unpark by the steward
  or the router prints none on the laptop.
- Drop `final` altogether: rejected, a builder that handed over with nothing owed would restart on a label alone.
- A longer `claim_hours`: rejected, it would hold the brief of a silent builder longer.

## Residual

- 2026-12-26: measured by the next answered hand-over (expected: a job within one pass of the answer).
- `handing over: to <session>` is lifted as every hand-over is (the brief's answer 6), so a verdict after it may start
  both named sessions where both have a record on one machine; the builder's start text stops the second one
  (Q-2645-1).
- A pull request whose newest `Report:` is not a hand-over still counts an answer by any account, as before this change,
  and that newest `Report:` is itself read from any account.
