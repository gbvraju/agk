# ADR-1017: The drift audit reads the record comments of the window's releases

- Status: Proposed
- Date: 2026-12-10
- Deciders: maintainers (the owner's `Maintainer answer: amendment 324 approved` on brief #2450, 2026-12-10T11:00Z)
- Related: ADR-0291, ADR-0012, ADR-0505, ADR-0480, ADR-0501, ADR-0177, SPEC-0004, REQ-011, brief #2450, plan #661
- Requirements: REQ-011

Protected classes: `scripts/agk/`, `tests/kit/`, `agk.toml`, `.github/`

## Context

D1 of the weekly drift audit exempts a valid release commit (amendment 121, ADR-0291), but only with the Final comments
of the parent's records (SPEC-0021 rule 3a; without them, no exemption). The workflow never passed `--comments`, so
every release was a D1 finding every week: drift audit #150 had six of its ten D1 findings from two release commits,
and on main db2f279 release 93d9d8c5 gives three. The option existed with no caller that passed it.

## Decision

1. **The ids.** `drift_audit.py --print-record-ids [--today D] [--branch B]` prints, one a line in id order, the Final
   comment id of every record (`common.final_records`) at the parent of each first-parent commit of the window whose
   release part `Releases.part` finds (it raises `version` in `agk.toml`): the records `check_release.valid_release`
   verifies there. Git and files only. An installed copy, which has no `check_release`, prints nothing and exits 0.
2. **The workflow, by proposal.** `.agk/workflow-proposals/drift-audit.yml` (ADR-0505) is the whole proposed
   `drift-audit.yml`: in the report job, after the checkout, a step with no token runs decision 1 into
   `$RUNNER_TEMP/record-ids.txt`; then a step with `GH_TOKEN`, which runs no script of the repository, reads each id
   with `gh api --method GET "repos/$REPO/issues/comments/$id"`, at most 8 at a time, joined in id order (ADR-0480), a
   comment that cannot be read left out (fail closed); the audit step passes `--comments` to the report and to
   `--print-action`, and takes its date from the first step, so both read one day. Permissions are unchanged. The owner
   applies it with `/agk:workflow-apply <pr>`; the build never edits `.github/`.
3. **The spec.** Amendment 324 adds one sentence to SPEC-0004 rule 6 and the one `GET` to rule 21's verbs, word for
   word; the spec gains a `## Contexts` section (amendment 142).
4. **The class stays closed.** `tests/kit/test_drift_release_comments.py` fails when the audit step of the workflow (the
   proposal while it exists) does not pass `--comments` while the script reads it; `test_drift_workflow.py` reads the
   proposal while it exists, so rule 21's shape is checked on the file the owner will apply.

## Consequences

A valid release stops being a D1 finding, so D1 names only real misses. On main the record ids of a release's parent
are every record in its history (576 on 2026-12-10), so a release week reads that many comments, 8 at a time; a week
without a release reads none. A project's installed copy names no id, so its steps read nothing and its D1 is unchanged.

## Residual

- 2026-12-10: the ids are every record of the parent's history, not only those whose ADR the release flips, so a release
  week makes several hundred GETs; narrowing them to the flipped ADRs is left to a later brief (due 2027-03-31).
