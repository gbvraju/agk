# ADR-0989: A refactor commit that changes a test file is refused

- Status: Proposed
- Date: 2026-12-09
- Deciders: maintainers (the owner's yes on brief #2398, 2026-12-09T19:26Z)
- Related: ADR-0988, ADR-0186, SPEC-0073, SPEC-0010, SPEC-0041, REQ-080, brief #2398, brief #2397, backlog #1915, plan #661
- Requirements: REQ-080

Protected classes: `scripts/agk/`, `tests/kit/`, `agk.toml`, `docs/`

## Context

SPEC-0073 rule 8 says that after green a `refactor:` commit changes no test and re-runs the selected tests. ADR-0988
put the step in `docs/guides/testing.md` and left its machine check to this build. No script reads a commit subject
for it: proof compares trees, so a refactor that edits a test to pass is indistinguishable from a feature.

## Decision

1. **The check.** `proof.refactor_problems(root, base, head)` reads `git log --no-merges base..head`, takes each
   commit whose subject starts `refactor:` or `refactor(<scope>):` after optional spaces (case-sensitive, `Q-H2-1`),
   lists its changed files with `git diff-tree --no-commit-id --name-only -r`, and returns one problem when any is a
   test file: `SPEC-0073 rule 8: a refactor commit changes a test file (path class: tests)`, never a file or a sha.
   A test file is one of `proof.is_test_file` under `test_dirs`/`test_patterns` or any `[proof]` area's own
   `dirs`/`patterns`; a caller may pass its own classifier. A base that does not resolve prints
   `refactor: not run: no base` and passes. A merge commit is skipped; a rename touches a test and fails.
2. **Where it runs.** `proof.prove` runs it before any run and before the `Behaviour: unchanged` skip: a problem is
   `not-proven (refactor-test)`, the message on stderr, so `--json` output stays one object. `prepush.py` runs it at
   the start of its tests step, before the selected run: a problem fails the step. `personal.proof_step`
   (`[personal] level` `tests-first` and above) runs it with the sidecar's test classifier. No new step name, setting,
   refusal of a setting, required check, workflow or make recipe.
3. **The test map.** `tests/kit/test_refactor_commit.py` joins the `[[testing.map]]` rows of `proof.py` and
   `prepush.py` in `agk.toml`.
4. **What it does not do.** It does not prove "no behaviour change" (checklist `process-order`, the reviewer's) and
   does not require a refactor commit.

## Consequences

A refactor that edits tests to pass is refused before push, in the proof job and in the personal gate. A project that
never writes `refactor:` subjects sees no change.

## Residual

- Q-2398-1: a `refactor:` commit that changes a data fixture under `tests/` that is not named like a test passes, as
  `is_test_file` says; the brief expected it to fail.
- Q-2398-2: the governance workflow has no proof step, so the check runs in the proof job (`proof.yml`), not in
  `governance.yml`.
