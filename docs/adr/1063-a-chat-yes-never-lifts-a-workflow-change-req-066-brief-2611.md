# ADR-1063: A chat yes never lifts a workflow change (REQ-066)

- Status: Proposed
- Date: 2026-12-23
- Deciders: maintainers (brief #2611, filed on the owner's word of 2026-12-23T15:03Z: "Yes, file 1211a")
- Related: brief #2611, brief #2186 (ADR-0908), brief #2446, brief #2229 (ADR-0920), ADR-0505, ADR-0570, SPEC-0039
  rule 5, SPEC-0062 rule 13, plan #661
- Amends: ADR-0908 (decision 3)
- Requirements: REQ-066

Protected classes: `scripts/agk/`, `tests/kit/`, `docs/`, `config/` (its signal row)

## Context

ADR-0908 lets the owner's yes in the steward chat lift every release or protected-class hold. On 2026-12-11 the owner
gave four such yeses, on #2442, #2443, #2455 and #2461. Each changed `.github/workflows/`, which GitHub refuses to merge
with a token that lacks the workflow permission (verify), so none of the four could finish. The ask never read what the
pull request changes, and the merge judged it separately (root cause `lift-path-split`).

## Decision

1. **One list.** `CHAT_UNLIFTED` in `scripts/agk/common.py` names the protected classes a chat yes never lifts, today
   `.github/workflows/` alone. `chat_unlifted` reads it over a pull request's files, a renamed file's old name too. The
   ask and the merge both use it.
2. **The ask is refused.** `steward_owner.py ask --target pr:<n>` with an `Owner lift:` line reads the pull request's
   files once. When they change a listed class it records and posts nothing, and prints the refusal and two `route:`
   lines: `merge_cleared.py --pr <n> --owner` and `/agk:workflow-apply <n>`. Files that cannot be read refuse the ask,
   naming `--target`.
3. **The merge holds.** A posted `Owner lift:` no longer clears the hold `protected class .github/workflows/ (rule 5)`,
   also when the same pull request changes another protected class or the version. `--owner` lifts it as before.
4. **Two cases still ask.** The install pull request (branch `agk/install`), which `merge_cleared.py --setup` merges with
   the person's own credentials, and a pull request that holds only a workflow proposal, whose ask prints one `note:`.
5. **The class stays closed.** A test asserts that both paths use the one list and that each entry is in the merge's
   `PROTECTED`.

## Consequences

The owner is asked for a chat yes only where it can finish the merge. A workflow change always takes the owner's own
command, in solo and in team mode. A lift ask costs one more file listing. An `Owner lift:` already posted on a workflow
change stops clearing it.

## Alternatives

- Refuse only at the ask: rejected, a lift posted earlier or typed by the owner would still send the merger to a merge
  GitHub refuses.
- Give the merger's token the workflow permission: rejected, a workflow change stays a person's merge.

## Residual

- 2026-12-23: measured by the lifts posted on workflow pull requests in the two weeks after the merge (expected 0).
