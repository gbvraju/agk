<!--
SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
SPDX-License-Identifier: LicenseRef-AGK-Proprietary
AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
-->
# Session forms

The command forms and lists that session rules 10, 18 and 32 of `config/session-rules.md`, the conductor's no-edit
rule (`.claude/agents/conductor.md`) and a builder's start texts point at (ADR-0957, brief #2318; ADR-1046, brief
#2569). Every must and never stays in its rule; this page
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
(alone or with `--issues <file>`, a file of a scratch directory; ADR-1044), `check_brief.py "<file>" --root .` (a file
of a scratch directory), `checklist.py` and `metrics.py --save-checklist`, each with no other option (ADR-1068), the
one comment POST, brief creation or the bounded run. A change to the guard's command list
(`.claude/hooks/conductor_guard.py`) changes this section in the same pull request.

## Builder command forms

Session rules 7, 21 and 31 and the builder's start texts (ADR-1046, brief #2569). A builder job nobody watches runs
only what `.claude/settings.json` allows; any other form waits for an approval nobody gives. Run each command alone: no
inline script, no redirect and no variable assignment in front.

- Open the draft pull request (session rule 7), a POST to `pulls` only:
  `gh api repos/{owner}/{repo}/pulls -f draft=true -f head=<branch> -f base=<default branch> -F title=@<title file> -F body=@<body file>`.
  The title is read from a file, as the body is (brief #2610, ADR-1061), so no free text is on the line and a title
  that holds the word `merge` never meets the deny entry that keeps merges out of sessions. Write the title file with
  the file tool beside the body file: one line, with no newline at its end (verify: how GitHub stores a title's
  trailing newline, Q-1221cm-1). The line still holds the head, the base and the two file paths, so none of them may
  hold the word: the kit's own names (`claude/brief-<n>`, `agk-<session>`) never do; a scratch folder, a
  `[tidy] branch_prefix` or a `default_branch` that holds it leaves the form refused.
- Merge the default branch with no option between `merge` and the branch: `git merge origin/<default branch>`.
- Read a pull request by a field that does not hold the word `merge`:
  `gh api repos/{owner}/{repo}/pulls/<n> --jq .head.sha`, or `--jq .body`. A read that names such a field
  (`mergeable_state`, `merged`) stays refused by the deny entry that keeps merges out of sessions; leave it out.
- Run the tests of a change, the kit's selected-test form, `<kit tests>` being the kit's own test folder:
  `python3 -m pytest -c <kit tests>/pytest.ini -q <files>`.
- Write a draft (a body, a summary, a report) with the file tool, inside the worktree or under `/tmp/agk-<name>/`,
  never with a shell redirect.

A form outside this list may still wait for an approval: a builder that meets one names it in its `Report:` or
`Question:` and ends, as before. A rule that orders a builder a new form allows it in `.claude/settings.json` in the
same pull request; the kit's role-commands test fails until it does.
