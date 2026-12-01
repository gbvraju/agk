# ADR-0928: A fixed found-bug issue closes on its own tests passing alone on the default branch (REQ-053)

- Status: Accepted
- Date: 2026-11-30
- Deciders: maintainers (the owner's direction in the steward chat, 2026-11-30: "Yes, file the found-bug close brief with amendment 267")
- Related: brief #2247, found-bug #2241, pull request #2243, brief #2245, ADR-0927, SPEC-0046, SPEC-0059, SPEC-0041, amendment 267, brief #626, ADR-0303, brief #888, plan #661
- Requirements: REQ-053

Protected classes: `scripts/agk/`, `.claude/`, `config/`, `tests/kit/`, `skills/`

## Context

Found bug #2241 stayed open after its fix #2243 merged, until the steward closed it by hand. SPEC-0046 rule 8 has the
full default-branch run close a fixed issue, but no workflow calls `failures.py`; the one closing path,
`failures.py run`, is a person's stand-in run, refused inside an agent session, and matches an issue only by one
`Failure-signature:` and one `Test:` line, which a session's found-bug issue (session rule 34) does not carry.

## Decision

1. `python3 scripts/agk/failures.py close [--issue N]` closes an open `found-bug` issue (all of them, or issue N)
   through the existing `close_issue` (the record appended, the evidence comments deleted, closed as completed) only
   when: the newest merged pull request whose body has the whole line `Fixes-failure: #N` and whose merge commit is an
   ancestor of HEAD is not reverted there (`This reverts commit <sha>` after it); and each id of the issue's
   `Test: <id>` lines, or of the `- <id>` lines under `Test ids:` (the form of #2241), run alone after a fetch of the
   tags, appears as passed in that run's own JUnit report, never skipped or absent. Otherwise it prints one line per
   issue, `failures: #N stays open: <why>`, and writes nothing. A `step:` id is closed only by the full run.
2. A test runs alone by `project_tests.alone_command` on `project_tests`, or on its last simple command after `;`
   (the kit's own command installs its tools first), with its own `--junit-xml` in a temporary folder; for another
   runner, by the one proof level that has a `rerun` command with `{id}`, reading that level's report. A test is
   matched in the report by its name (the id's last part, with or without parameters), since pytest leaves the
   classname empty for a file outside the rootdir. Each run is bounded by `proof_timeout` (`not finished`).
3. It refuses, naming the setting or rule 12's condition, in a sidecar (`personal.forge`) and on a dirty tree or a
   HEAD other than the default branch's fetched head; with `[failures] issues` off it prints
   `failures: close is off (setting: failures.issues)` and calls nothing. It is allowed inside an agent session: it
   runs only the issue's named tests and writes only to that issue.
4. The conductor runs `close --issue N` after each merge whose body has `Fixes-failure: #N` and `close` once per
   pass; its guard admits exactly those two forms of the project's own `failures.py`. The steward runs `close` at each
   start; its guard already lets a `python3` command run. `.claude/agents/conductor.md` asks for one `Test: <id>` line
   per failing test in a found-bug issue the conductor files.
5. `close_issue` deletes an evidence folder only for a valid signature, so an issue with none never removes the
   whole `.agk-failures/` folder.

## Consequences

A fixed bug's issue closes at the next conductor pass or steward start, and only on its own tests passing. Cost: one
alone run per test id of each issue with a merged fix; GETs of the issue list and the closed pull requests.

## Alternatives

- Close on the red-branch checks turning green: rejected (Q-2247-1); #2241's tests were skipped, green, for days.
- Build SPEC-0046 build (e), the workflow step: not here (Q-2247-2); a workflow change is the owner's.

## Residual

- 2026-11-30: with several proof levels having a `rerun` command, `close` cannot tell which runs an id and leaves
  the issue open (`no way to run a test alone (setting: project_tests)`).
- 2026-11-30: the rule budget (ADR-0874) only goes down, so the conductor's how-to went to the review-pass skill's
  `Fixed bugs` paragraph, and its local-mode labels line points at skill step 8, which already holds that detail; the
  conductor line falls 4877 to 4873 and the steward line rises 1060 to 1062 as a move (ADR-0874), the totals falling.
