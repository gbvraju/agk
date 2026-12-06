# ADR-0950: A role's path forms are quoted, so the guarded merge's tests pass when the temp folder's path has a space (REQ-046)

- Status: Accepted
- Date: 2026-12-02
- Deciders: maintainers (the owner's direction in the steward chat, 2026-12-02T05:08Z: "Yes")
- Related: brief #2288, brief #1540, brief #1797, brief #2053 (ADR-0851), SPEC-0039 rule 6, plan #661
- Requirements: REQ-046

Protected classes: `.claude/`, `skills/`, `tests/kit/`, `tests/kit_dev/`

## Context

The owner's guarded merge of #2270 on Windows 11, with a user folder whose name has a space, was held: the pre-merge
tests failed. On Linux with `TMPDIR` set to a folder with a space, `tests/kit/test_role_commands.py` gives 10 failures,
each `refused by conductor guard rule 6` (one by the architect's rule 9). The guards read words with `shlex`, as
bash does; the role files showed path placeholders unquoted and the test's `fill` put the path in raw, so one path
became two words. The guards were right: an unquoted path with a space is two words to the shell too.

## Decision

1. **Quoted forms.** Every path placeholder of a command a guarded role's files show (`<file>`, `<that file>`,
   `<the scratch file>`, `<scratch directory>`, `FILE`, `<s>`) and the adapter (`<launch_adapter>`) is written inside
   double quotes, in `.claude/agents/conductor.md`, `.claude/agents/architect-review.md`, `.claude/agents/steward.md`
   and `skills/review-pass/SKILL.md`; `docs/guides/local-mode.md` says a path is always quoted. The guards are
   unchanged.
2. **The tests fill as a person types.** `fill` writes the path as typed inside the form's own quotes (the adapter
   too), so a form that drops its quotes splits the path under a spaced temp folder and fails.
3. **A spaced temp folder in the tests.** `tests/kit/test_role_paths_spaced.py` moves the temp folder to one whose name
   has a space and a non-ASCII letter and proves: each judged form passes its guard; an unquoted path form is refused
   naming the guard rule, never the path; in local mode the evidence check passes and the plugin layout decides every
   form as the installed one; and every judged form of a guarded role shows its paths quoted, so a new unquoted form
   fails on its own pull request.
4. **One known case.** The architect guard reads the review bundle's `>` target only written plainly (rule 9,
   `PLAIN_PATH`), so that form is refused under a spaced temp folder, quoted or not. It is listed by name in `PLAIN`
   of `tests/kit/test_role_commands.py`, whose test asserts its refusal by rule under a spaced folder, and waits for a
   guard change (Q-2288-1).

## Consequences

An owner whose temp folder has a space runs the guarded merge's role-form tests green, but for the bundle form of
decision 4 under such a folder. The forms a builder runs, judged by `.claude/settings.json` patterns, never split and
are unchanged. No setting is added; `[testing] pre_merge_tests`, `execution`, `[kit] layout`, `review_mode` and
`pr_mode` read as before.

## Residual

- 2026-12-02: the other Windows failures of the owner's run (111 failed, 53 errors) wait for their `FAILED` lines
  (Q-2288-2, brief Q-1).
- 2026-12-02: the bundle's quoted `>` target in the architect guard (Q-2288-1).
