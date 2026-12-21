<!--
SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
SPDX-License-Identifier: LicenseRef-AGK-Proprietary
AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
-->
# Session forms

The command forms and lists that session rules 10, 18 and 32 of `config/session-rules.md` and the conductor's no-edit
rule (`.claude/agents/conductor.md`) point at (ADR-0957, brief #2318). Every must and never stays in its rule; this page
holds only the forms a session needs when it acts, as the rules carried them before. A rule that points here names the
section.

## Watch

Session rule 10. A short job refreshes the working summary: `session.py summary` refuses a summary missing a fixed
section. `watch` prints its event and exits, so each event is one wake: a verdict that names the head, a merge, a
close, a conflict, an `agk:` label change or, with `--session`, a new message.

## Taking work

Session rule 18. With `assign = "next"` in the `[flow]` table of `agk.toml` (the default), `session.py after
--session ID` is `next --take`, which takes the next brief. With `assign = "conductor"` it prints the issue to ask on,
the session posts `Request: <id> finished #<brief>` or `Request: <id> new` there, runs `session.py watch --assign ID
--until-event` in the background and nothing else.

## Messages

Session rule 32. A session reads its messages with `python3 scripts/agk/session.py inbox --session ID` (GET only),
which prints the `Tell:` lines for it by a listed verdict author posted since its last `Request:` or since the inbox
last printed one, oldest first, or `no message`; `session.py watch --assign ID` also prints each new one while it
waits, and `session.py after --session ID` first prints the unread ones, as `inbox` does, with the same mark.

## Conductor commands

The conductor's no-edit rule. The guard of `.claude/agents/conductor.md` refuses every write outside a scratch
directory, `docs/` included, and every command that is not a read, the two queue commands, `session.py plan --json`,
`session.py plan --what-if` and the re-plan's `launch.py prompts`, `session.py tell`, `session.py tidy --apply`,
`route.py --all` in local mode, `evidence.py check`, `conductor.py reprove`, `check_acceptance.py due` and `goals`
(alone or with `--issues <file>`, a file of a scratch directory; ADR-1044), the one comment POST, brief creation or
the bounded run. A change to the guard's command list (`.claude/hooks/conductor_guard.py`) changes this section in the
same pull request.
