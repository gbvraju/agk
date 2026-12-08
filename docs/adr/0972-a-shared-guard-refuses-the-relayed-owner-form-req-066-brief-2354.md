# ADR-0972: A shared guard refuses the relayed owner form outside the steward's scripts

- Status: Proposed
- Date: 2026-12-08
- Deciders: maintainers (the owner's yes on brief #2354, 2026-12-08T05:09Z)
- Related: ADR-0612, ADR-0704, ADR-0908, ADR-0920, ADR-0971, SPEC-0059, SPEC-0062, REQ-066, brief #2354, plan #661
- Requirements: REQ-066

Protected classes: `.claude/`, `kit/`, `scripts/agk/`, `tests/kit/`, `agk.toml`, `docs/`

## Context

The readers of the relayed owner form take a comment that closes `Who: ProductOwner`, or opens `Owner lift:`, as the owner's
word: `reviewers.chat_yes` and `as_posted` (an approval), `merge_cleared.py` (a release or protected-class lift),
`check_amendments.py`, `steward_daily.py` and the eval-record accept of ADR-0971. Every AGK session posts with the same login,
so the login does not tell the steward's post from a builder's or the conductor's. Only `steward_guard.py` knows the form, and
only in the steward's own session; a builder's direct `gh api` post of it passed every hook (Q-2347-2).

## Decision

1. **The shape, shared.** `reviewers.relayed_form(body)`: the last line, read as posted (CRLF as LF, the runtime's footer
   dropped, `owner_closing`), is exactly `Who: ProductOwner`, or the first line opens `Owner lift:`. `chat_yes` and
   `as_posted` read the closing line through `owner_closing`, so the guard and the readers never disagree.
2. **The guard.** `.claude/hooks/relay_guard.py`, a PreToolUse hook that `.claude/settings.json` runs for `Bash` and
   `PowerShell` in every session, `onFailure: block`. It denies (a) in every session, a comment post whose body is the form:
   `gh api` on an issue comment, pull request comment or review endpoint (`-f`, `-F`, `-F body=@<file>`, `--input <file>`;
   a GraphQL mutation holding either marker), `gh issue comment`, `gh pr comment`, `gh pr review`, and a `curl` with data to
   such an endpoint, also inside `bash -c`, `sh -c` or `eval`; (b) when `agent_type` names `builder`, `conductor`,
   `shadow`, `architect`, `architect-review` or `reviewer` in any spelling, a run of `steward_owner.py relay` or
   `approve`. A main session and `steward` pass (b). It fails closed (`cannot-judge`) on a body on stdin, built by the
   shell or in a file it cannot read, a command it cannot split, and unreadable input. Each denial names the rule and the
   class `relayed owner form`, never the body.
3. **The plugin layout.** `plugin_hooks.py` runs it for a project that does not register it itself (`project_runs_own`), as
   the data guard; `kit/manifest.json` copies it verbatim to a project.
4. **The steward's path stays open.** `steward_owner.py relay`, `approve` and `ask`, and `steward_evidence.py answer`,
   build the body inside the script, so the hook sees only the command. `steward_guard.py` is unchanged.

No new key and no new refusal of a setting; SPEC-0059 rule 11 gains the shared guard by amendment 299, and rule 5's marker
stays a differentiator (nothing refuses a missing `Who:` line).

## Consequences

No builder, conductor or reviewer session can post a comment the readers take as the owner's relayed word. A session that
quotes the form in a comment keeps it off the closing line. A body piped on stdin or built by `$(...)` on a comment
endpoint is denied in every session; a body file is the one form that is read. CI runs no hook, and the readers are unchanged.

## Residual

- Q-1208a-1: a main session (no `agent_type`) still runs relay and approve, as the scheduled steward does.
- Q-1208a-2: `kit/hashes.json` is left to the maintainers' release step (session rule 14).
- Q-1208a-3: a separate account or app for agent sessions, the deeper fix, is the owner's to decide.
