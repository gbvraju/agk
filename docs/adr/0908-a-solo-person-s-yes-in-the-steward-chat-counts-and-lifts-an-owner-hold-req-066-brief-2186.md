# ADR-0908: A solo person's yes in the steward chat counts, and lifts an owner hold (REQ-066)

- Status: Accepted
- Date: 2026-11-29
- Deciders: maintainers (the owner's direction on brief #2186, 2026-11-29, quoted below)
- Related: brief #2186, SPEC-0059 rules 5 and 11, SPEC-0062 rule 13, SPEC-0039 rule 5, ADR-0570, ADR-0704, ADR-0733,
  brief #1691, plan #661
- Amends: ADR-0704 (decision 1)
- Requirements: REQ-066

Protected classes: `scripts/agk/`, `.claude/`, `agk.toml`, `tests/kit/`

## Context

In solo mode the steward records the person's plain yes in the chat (`steward_owner.py ask --target`, then `approve`)
and, for an `Approve:` or `Confirmed:`, posts it only outside a cloud session: GitHub marks a cloud session's comment
with an app of `agent_apps`, and every approval reader counts such a comment for nothing (brief 242). So a solo person
working from the steward chat still pastes each approval on GitHub, and a release or protected-class hold waits for
`merge_cleared.py --pr <n> --owner`, which refuses to run inside an agent session. The owner's direction, quoted as
data from the steward chat (2026-11-29 IST): "user should easily work with AGK , user should not touch GitHub , GitHub
is only monitoring work".

## Decision

1. **The chat yes carries the asked head.** `ask --target pr:<n>` keeps the id of its posted `Question:` comment. For
   an approval form (`Approve: <head> SPEC-nnnn`, an `Approve: design|inventory|plan|scope` sign-off, the `Confirmed:`
   text and the new `Owner lift:`), `approve` writes the `Asked` line as
   `Asked (<UTC time>): "<question>" <link>#issuecomment-<id> <head>`. The `Maintainer answer:` forms are unchanged.
2. **It counts though app-marked** (`reviewers.chat_yes`). In solo mode with one person listed, a comment by that
   person that `as_posted` reads (`Owner said`, `Asked`, `Who: ProductOwner` last), with one such `Asked` line, and
   whose first line names that head and no other, counts in `approval_shas`, `confirmed_comments`, the design, plan and
   scope sign-offs, and so in `acceptance_heads`, though GitHub marks it with an agent app. Every other app-marked
   comment counts for nothing, as before; a review still counts for nothing while `agent_apps` is not empty; team mode,
   and solo mode with more than one person, read none. `posts_approval` no longer refuses a cloud session
   (`common.REMOTE_RUNTIME`), and `read_back` passes a chat yes.
3. **The owner lift.** `Owner lift: #<n> <head>` is a new line `approve` writes on the person's recorded yes, for the
   asked pull request and its asked head only. In `merge_cleared.py`'s holds, with the default branch's solo reading
   (`signers_of`: solo mode, one person, a well-formed `agent_apps`), such a comment in chat-yes form lifts a release
   or protected-class hold for that head, as `--owner` does; a licence widening and an outside author still wait for
   the owner's own command, and every other hold stands. The conductor then merges through `merge_cleared.py` with
   `auto_merge = true` (principle 2's one path); with `auto_merge` off, `approve` says once that the owner's own
   command still merges it.
4. **Who writes the lines.** The steward guard passes `Owner lift:` only as it passes an approval (from a file, the
   closing lines, solo mode with one person, never with `AGK_STEWARD_START=conductor`); the conductor guard refuses it
   by name as it refuses `Confirmed:`. A forged quote is the guard's form check only (SPEC-0059 rule 11): the quote
   carries the person's words and time for the trail.
5. **Local mode.** With `execution = "local"` and `auto_merge = true`, the conductor's `Auto merge:` line replaces the
   person's `Local merge:` line, as the auto-merge guide says; the local-mode guide says so for solo mode.
6. **Unchanged.** The age limit (`[flow] owner_wait_minutes`), the moved-head and condition refusals, `agent_apps` for
   every other comment, personal mode (printed only, session rule 37) and store signing (the owner's own act, Q-2186-2).
7. Path classes changed: `scripts/agk/` (`reviewers.py`, `steward_owner.py`, `merge_cleared.py`), `.claude/`
   (`hooks/steward_guard.py`, `hooks/conductor_guard.py`), `agk.toml` (the test map's new file) and `tests/kit/`
   (`test_steward_owner_chat_only.py`, `test_steward_owner_approve.py`).

## Consequences

A solo person approves, confirms and lets a held merge go from the steward chat alone, and GitHub shows the same lines
with the person's words and time. This changes who may lift an owner-only hold (principle 2, session rule 29, SPEC-0059
rule 11, SPEC-0062 rule 13's cloud sentence). The owner ruled it on #2195 (comment 7267001419), quoted as data:
"Maintainer answer: Q-2186-1 (a) a solo owner's chat yes may lift a release or protected hold, recorded in" (the
comment ends there). For SPEC-0062 rule 13's cloud sentence, the owner's answer (comment 7267007107), quoted as data:
"Maintainer answer: Q-2186-3 (a) ADR-0908 replaces SPEC-0062 rule 13's cloud sentence for solo mode until the spec is
amended". Any session under the
owner's account could still post a well-formed line by hand; the guards and the trail are what hold it, as for
`Confirmed:` today.

## Residual

- 2026-11-29: SPEC-0062 rule 13's cloud sentence still says `approve` prints an `Approve:` or `Confirmed:` to paste in
  a cloud session; this ADR replaces that reading for solo mode with one person (Q-2186-3 (a)), and the spec text
  waits for an amendment by its reviewers (principle 6). The steward turning `auto_merge` on at setup on the person's yes
  (brief answer 4) is not built here: `auto_merge` is read as it is.
