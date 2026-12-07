# ADR-0967: The drift audit reads the Covered-by line of the squash message (REQ-011)

- Status: Proposed
- Date: 2026-12-07
- Deciders: maintainers (the owner's word on brief #2336, 2026-12-07T19:54Z: "Yes, file F-st-agk-day-1205a")
- Related: brief #2336, SPEC-0004 rule 6, ADR-0271, ADR-0291, ADR-0293, ADR-0134, plan #661
- Requirements: REQ-011

Protected classes: `scripts/agk/`, `tests/kit/`

## Context

Principle 1 lets a build cover a protected change with one `Covered-by: ADR-nnnn` line (ADR-0271). The line lives in
the pull request body, which the per-pull-request check reads; `merge_cleared.py` wrote a squash message of its record
lines and `Merged-by: merge_cleared.py` only, so the line never reached the history. The weekly drift audit reads
history alone, without a network, and counted only an ADR file of the commit: the 2026-12-05 run (#150) reported 10 D1
findings on five commits, each covered by a valid line, two of them releases (the release exemption needs
`--comments`, which the workflow does not pass).

## Decision

1. `merge_cleared.py` writes the cleared body's one `Covered-by: ADR-nnnn` line, unchanged, into its squash message
   before the first `Merged-by:` line, on every merge path (the normal merge, `--owner`, `--setup`, `--planning`).
   A body without the line, with two, or with a malformed one adds nothing.
2. The offline part of the line's rule is one function, `check_protected_changes.covered_by_rule`: one line of the
   form, no changed path of a class the line never covers, the ADR one file of `docs/adr/` on the base and not deleted,
   Accepted there or by the caller's acceptance test, every class named in backticks, and the requirement tie with an
   `Advances:` line. `covered_by_problems` calls it with its messages unchanged; `drift_audit.py` calls it on the
   commit message at the commit's parent, with `common.accepted_by_final` on the parent as the acceptance test.
3. The audit checks the requirement tie only when the commit message holds an `Advances:` line (Q-1205a-1). A commit
   with an ADR of its own that names every class stays covered as before; a commit whose line fails keeps one D1 finding
   per class, whose sentence names the failed rule, never the ADR or a requirement.
4. Releases pass through their `Covered-by:` line; the release exemption still reads `--comments` and stays
   fail-closed without them. No workflow changes (Q-1205a-3).

## Consequences

Merges made after this change carry the line, and the audit no longer reports a covered change or a release as D1; the
audit and the per-pull-request check share one rule, so they cannot disagree again. Commits merged before it carry no
line and stay reported until they leave the seven-day window. Hand merges and merge-queue merges count only when their
squash message holds the line (Q-1205a-2).

## Residual

- 2026-12-07: a hand merge or a merge-queue merge writes a squash message the kit does not write; making GitHub copy the body
  into it is a repository setting, the owner's hand step (Q-1205a-2).
- 2026-12-07: `.github/workflows/drift-audit.yml` passes no `--comments`, so the release exemption never applies on hosted
  runs; adding it is the owner's hand step, only if wanted (Q-1205a-3).
