# ADR-1031: A watchdog pass starts a waiting review and never keeps an idle lease (REQ-071)

- Status: Proposed
- Date: 2026-12-21
- Deciders: maintainers (brief #2526, filed on the owner's word of 2026-12-15T12:41Z: "Yes")
- Related: brief #2526, brief #2482, brief #2444, ADR-0554, ADR-0589, ADR-1014, SPEC-0064 rules 10 and 13, plan #661
- Requirements: REQ-071

Protected classes: `scripts/agk/`, `tests/kit/`, `docs/`, `config/` (its signal row)

## Context

On 2026-12-15 five pull requests each had a `Report: ... ready for review` newer than every verdict. A laptop's
scheduled pass (`conductor.py watchdog --pass`) took the conductor lease three times, started nothing and held the lease
for its ten minutes each time: a pull request waiting for a verdict was none of the pass's reasons, and nothing in the
pass released a lease it took. `autopilot.py next` then found the lease held, and `autopilot.py status` said
`quiet: no brief is ready` while `autopilot.py jobs` listed a review job. The rule for a due review lived only in
`autopilot.pick`.

## Decision

1. **One review rule.** `conductor.review_due(pulls, comments)` returns the open non-draft pull requests whose newest
   `Report:` is newer than every `Verdict:`, `Correction:`, `Answer:` or `Maintainer answer:` line, oldest `Report:`
   first; a `Report:` in the same second as a verdict is not due. `autopilot.pick` calls it and still takes the lowest
   number, as before. `conductor.review_records` reads its input: the files forge's records in personal mode, else the
   open pull requests and one comments read per open non-draft pull request.
2. **The pass starts a review.** A pass that is past its quiet check adds the reason
   `a pull request waits for a verdict (#<n>, <k> waiting)` when `review_due` is not empty and `[autopilot] mode`
   allows a `review` job (`autopilot.job_allowed`; a review is an owner job, so `assist` and a reached `daily_budget`
   still start it, `off` does not). The job is the pass's conductor job, through the same adapter and gates. A failed
   read gives no review reason, prints `watchdog: no review reason: <what>` and leaves the other reasons standing.
3. **The lease is never kept idle.** A pass that took the lease and starts no conductor job, on any path, releases it
   (`lease --release <name>`) after the plan steps that run under it and prints
   `watchdog: lease released (no job started)`; a refused release, or one whose read fails (`CheckError`), is printed as
   `watchdog: lease not released: <why>` and changes no exit. A pass that starts a conductor job keeps the lease for
   it. A pass also keeps it, printing `watchdog: lease kept: conductor <name> still runs on this machine`, while a
   conductor of its own name runs here: a job of an earlier pass shares the pass's lease token (`AGK_LEASE_SESSION`), so
   `owns` cannot tell the two apart, and a release would free the lease that job relies on.
4. **Status names the review.** `autopilot.py status` prints `review: #<n> waits for a verdict (<k> waiting)` after the
   `queue:` line when a review is due, and then no `quiet: no brief is ready` line; while paused it prints no review
   line, and a read that fails prints `review: unknown (<what>)` without changing the exit.

No setting is added.

## Consequences

A waiting review starts at the next scheduled pass, and a laptop's pass no longer holds the lease against the cloud's
conductor. A pass past its quiet check makes one comments read per open non-draft pull request; a quiet pass makes no
more reads than before.

## Alternatives

- Skip the lease when the pass will start nothing (Q-B30-2): rejected, the plan body is written only under the lease
  (brief #2444 answer 5), so the pass takes, writes and then releases.
- Read only the comments changed since the last pass (`since=`, Q-B30-1): rejected for this build, an older `Report:`
  outside the window would be missed; the quiet check already keeps a quiet queue's reads as before.
- Gate every conductor reason by `[autopilot] mode`: rejected, it changes what the other reasons start today; only the
  new review reason is gated.

## Residual

- 2026-12-21: with `[flow] plan_issue` unset `conductor.py watchdog` ends before the pass, as before, so the review
  reason starts no job there; brief #2526 answer 5 says it still starts one (Q-2526-1).
