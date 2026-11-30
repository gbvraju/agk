# ADR-0927: A found-bug issue becomes its brief by priority, so a bug keeps one issue (REQ-053)

- Status: Proposed
- Date: 2026-11-30
- Deciders: maintainers (the owner's direction in the steward chat, 2026-11-30: "Yes, file the found-bug lifecycle brief with amendments 265 and 266")
- Related: brief #2245, found-bug #2241, brief #2242, pull request #2243, SPEC-0046, SPEC-0059, amendments 265 and 266, brief #626, brief #1052, brief #1715, brief #276, plan #661
- Requirements: REQ-053

Protected classes: `scripts/agk/`, `.claude/`, `config/`, `agk.toml`, `tests/kit/`

## Context

On 30 Nov one bug had two issues: the conductor filed found-bug #2241 and, a minute later, brief #2242 `The default
branch is red`, whose answer 4 only pointed back at #2241. The fix named #2241 with `Fixes-failure:`, the router
closed #2242, and #2241 stayed open until the steward closed it by hand. A found-bug issue has no brief form, and no
role could add `agk-brief` to an existing issue, so every bug that is built gets a second issue.

## Decision

1. A bug has one issue for its whole life, labelled `found-bug` from the start. Session rule 34 asks for one
   `Test: <id>` line per failing test beside the evidence and how to reproduce it, and says that a bug keeps one
   issue from report to fix, which `steward_owner.py promote` makes the brief; a steward or the conductor writes
   the brief sections into that same body. Rule 34 keeps its word count, so the rule budget (ADR-0874) is unchanged.
2. `steward_owner.py promote --issue N [--said FILE --at TIME] [--by LOGIN]` is the one promotion path. It reads
   issue N (open, labelled `found-bug`, not a pull request), runs the brief check on its body (`brief_refusal`, the
   check `file-brief` runs) and, when it passes, adds `agk-brief` with one label write, keeping `found-bug`, and
   records one `Decision: #N promoted: <why>`. The body is never edited. A body that fails prints the check's line
   and writes nothing.
3. The gate is `file-brief`'s: `Priority:` at or below `[steward] auto_file` alone; above it, or with a `Spec fit:`
   change, only on the owner's named yes `Yes, file the found-bug <N> brief[ with amendment(s) <m>]`, read by
   `named_amendments` with the name `found-bug <N>`, which must name every amendment the body changes; a plain yes is
   not enough. Team mode needs a spec approver's `--by`; a yes older than four times `[flow] owner_wait_minutes` is
   refused; each amendment approval is posted (solo) or printed (team) as `file-brief` does. Personal mode is
   refused naming `[personal] forge`; a steward the supervisor started promotes nothing.
4. `session.py next` (with and without `--take`) and `plan` skip a brief labelled `agk-brief-invalid`. A `Fix: #<N>`
   line by a listed verdict author on the router's red-branch alarm names its fix as `fix brief filed: #<N>` does,
   and `next` then skips the alarm (`skip #<alarm>: is fixed by #<N>`), so a builder takes only the promoted issue.
5. With `execution = "local"` no issue workflow re-checks a body edited after promotion, so `session.py claim`
   reads the issue (one extra read, local only) and, for one labelled `found-bug`, runs the brief check on its body
   and refuses naming the check (`skip #<n>: the brief check refuses its body: ... (setting: check_brief.py)`). Any
   other execution reads nothing more, so the hosted read count is unchanged.
6. The conductor's guard admits `python3 scripts/agk/steward_owner.py promote --issue <n>` (optionally `--said
   <scratch file> --at <UTC time>`) and an issue creation labelled `found-bug` whose body is a scratch file. The
   steward's guard already lets a `python3` command run and keeps denying every direct label write; its docstring
   names `promote`. Every other label write and issue edit stays denied in both.

## Consequences

A red branch's fix starts from the issue that already holds the evidence; one body, one record, one close. A promotion
costs one label write and one memory note. The router's own red-branch alarm is unchanged and still closes on green.

## Alternatives

- Let the conductor and the steward add any label: rejected, it opens every label write to both roles.
- File the brief and close the found-bug issue: rejected, the record and its `Fixes-failure:` link would be split.

## Residual

- 2026-11-30: local mode is read as `execution = "local"`; a hosted project whose Actions are blocked (the local-mode
  record issue) still waits for the issue workflow's `agk-brief-invalid` label before `next` and `plan` skip an edited
  body, and `claim` does not re-check it there.
- 2026-11-30: the steward role file's sentence on labels is the sibling found-bug close brief's.
