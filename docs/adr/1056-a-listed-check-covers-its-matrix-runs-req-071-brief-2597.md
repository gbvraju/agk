# ADR-1056: A listed check covers its matrix runs (REQ-071)

- Status: Proposed
- Date: 2026-12-23
- Deciders: maintainers (brief #2597, filed on the owner's word of 2026-12-23T01:19Z: "yes")
- Related: brief #2597, brief #2437 (ADR-1015, pull request #2586), brief #1656 (ADR-0690), plan #661
- Requirements: REQ-071

Protected classes: `scripts/agk/`, `docs/`, `tests/kit/`, `config/` (its signal row)

## Context

Pull request #2586 (brief #2437, ADR-1015) moved the kit's full test run on a push to the default branch out of the job
`governance` into the matrix job `kit-suite`, which GitHub reports as four check runs, `kit-suite (1)` to
`kit-suite (4)`. `judged` in `scripts/agk/route.py` keeps only the runs whose name is in `required_checks` exactly, so a
red shard on the default branch is dropped, the branch reads green and no red-branch brief opens (root cause
`shard-unjudged`).

## Decision

1. **A listed name covers its matrix runs.** `judged` reads a run named `X (<anything>)` as a report of the listed name
   `X` (`listed_as`), for check runs and for status contexts alike. A name that only begins with `X` (`X-extra`, `X(1)`,
   `X ` with a trailing space) is another name and stays unjudged.
2. **Reported means any of its runs.** A listed matrix name counts as reported when its plain run or any of its matrix
   runs is present, so `wait` on a pull request waits for it exactly as before, and a failing shard makes the head or the
   branch red as a failing `governance` does.
3. **A skipped run is reported and not red.** On a pull request GitHub reports one run named `kit-suite` with the
   conclusion `skipped` (measured on pull request #2599's head, 2026-12-23); the router's labels read it as reported and
   not red, as before.
4. **The class stays closed.** `tests/kit/test_route_required.py` reads every job of `.github/workflows/governance.yml`
   that runs on a push to the default branch and asserts each is named in `required_checks` or exempt with a reason in
   the test.
5. **The checks list.** `required_checks` in `agk.toml` gains `kit-suite` once the merger's head check reads a skipped
   listed run as the maintainers rule (Q-2597-1; see Residual).

## Consequences

A red shard of the full run on the default branch raises the same alarm as a red `governance`. Every reader of `judged`
(the router's labels and branch state, `session.py`'s check state, `stalls.py`, the conductor's reads) sees the shards
of a listed matrix job. A project that lists no matrix job is unchanged.

## Alternatives

- List `kit-suite (1)` to `kit-suite (4)` by name: rejected, the list must change with the shard count, and a pull
  request would wait for four names that never run there.
- Match every name that begins with a listed name: rejected, `kit-suite-extra` would be judged.
- Match by the check suite or the workflow instead of the name: rejected, `required_checks` names checks, and the
  router reads names everywhere else.

## Residual

- 2026-12-23: `merge_cleared.py`'s `ci_evidence` reads a required name's latest run as red unless it ended `success`; a
  listed `kit-suite` has only a `skipped` run on a pull request head, so listing it would hold every merge as `a required
  check is red (rule 4)`. Asked as Q-2597-1 before `agk.toml` lists it.
- 2026-12-23: measured after the merge by the next red shard on the default branch: the red-branch brief opens.
