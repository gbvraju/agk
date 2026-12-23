# ADR-1056: A listed check covers its matrix runs (REQ-071)

- Status: Proposed
- Date: 2026-12-23
- Deciders: maintainers (brief #2597, filed on the owner's word of 2026-12-23T01:19Z: "yes")
- Related: brief #2597, brief #2437 (ADR-1015, pull request #2586), brief #1656 (ADR-0690), plan #661, Q-2597-1
  (the owner's answer A on pull request #2602, 2026-12-23T10:21Z)
- Requirements: REQ-071

Protected classes: `scripts/agk/`, `agk.toml`, `docs/`, `tests/kit/`, `config/` (its signal row)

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
5. **The checks list.** `required_checks` in `agk.toml` gains `kit-suite`, and its comment says that a listed name also
   covers its matrix runs.
6. **The merger reads a skipped required job as not red beside a green one** (Q-2597-1, the owner's answer A).
   `ci_evidence` in `scripts/agk/merge_cleared.py` reads a required name whose reports on the head are all check runs
   that ended `skipped` as not red, as `setup_checks` already does, but only while another required name ended `success`
   on that head. With Actions off every name is skipped and the hold `a required check is red (rule 4)` stays; a
   success of a check that is not required frees nothing; a skipped run beside a red status of the same name stays red.
7. **Local mode's catch-up reads the matrix runs too.** `catch_up` in `scripts/agk/local_mode.py` groups the runs of
   the head under their listed name by `listed_as`: a listed matrix name is caught up when all its latest runs ended,
   and red when any of them is red, so listing `kit-suite` never leaves `leave` at `not run yet`.

## Consequences

A red shard of the full run on the default branch raises the same alarm as a red `governance`. Every reader of `judged`
(the router's labels and branch state, `session.py`'s check state, `stalls.py`, the conductor's reads) sees the shards
of a listed matrix job. A pull request whose push-only `kit-suite` is skipped still merges once `proof` and
`governance` are green. A project that lists no matrix job, and has no skipped required job, is unchanged.

## Alternatives

- List `kit-suite (1)` to `kit-suite (4)` by name: rejected, the list must change with the shard count, and a pull
  request would wait for four names that never run there.
- Match every name that begins with a listed name: rejected, `kit-suite-extra` would be judged.
- Match by the check suite or the workflow instead of the name: rejected, `required_checks` names checks, and the
  router reads names everywhere else.
- For the merger (Q-2597-1): read any skipped required job as passing, as GitHub does (B), rejected by the owner, since
  with Actions off every job is skipped and a merge would pass; leave out only a skipped matrix name (C), rejected, a
  patch for one job.

## Residual

- 2026-12-23: measured after the merge by the next red shard on the default branch: the red-branch brief opens.
