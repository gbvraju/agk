---
name: review-pass
description: The conductor's one review pass. Reviews exactly the pull requests that session.py review-queue lists, posts at most one verdict per head, and ends with one line per pull request. Safe to run again and again, by hand or from a timed loop.
disable-model-invocation: true
---
<!--
SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
SPDX-License-Identifier: LicenseRef-AGK-Proprietary
AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
-->

# /agk:review-pass

`/agk:review-pass` is the conductor's own prompt for one pass over the queue. Run it in a conductor session
(`claude --agent conductor`, whose guard bounds what it can do), by hand or from the loop of `docs/guides/getting-started.md`.
A pass is safe to run again and again: it reviews only the pull requests that need a verdict, never twice on one head, and a
pass with nothing to do posts nothing. It never merges, never pushes and edits no file of the repository.

## The rules of a pass

A pull request needs a verdict when one of these holds, and the pass reviews no other:

- it is labelled `agk:review`;
- a `Question:`, `Report:`, `Correction:` or `Maintainer answer:` comment was created or **edited** after the last verdict;
- its head differs from the head the last verdict names, or it has no verdict yet;
- its checks are green while the router's label is still a stale `agk:ci-running`;
- it is a draft with a `Question:` comment created or **edited** after the last verdict (reason `question on a draft`):
  the builder waits on the answer, which needs no checks.

And never:

- **at most one verdict per head**: a verdict by a listed author that names the head, with none of those comments after it, means
  the pull request is skipped, whatever its label says;
- any other draft, or a pull request whose checks are still running (a required run queued or in progress, or a required status
  pending), is skipped whatever its label; the loop wakes again when that changes. Required checks that have not reported at
  all skip it under `agk:ci-running`; under any other label it is reviewed with the reason `checks not reported` (a project
  whose workflows are off), and the verdict clears nothing while CI is missing.

A builder that has no pull request waits too, and the pass answers it:

- a `Request: <session> ...` comment on the one open `agk-conductor` issue with no `Assign: <session> ...` line by a listed
  author after it: the builder finished its work, or is new, and waits for its next brief;
- a `Question:` comment on an open `agk-brief` issue that a session has taken (a live `taken:`) and that no open pull request
  names with `Brief: #<brief>`, created or **edited** after the brief's last comment by a listed author (a session's own
  `Question:`, `taken:`, `released:` and `taken over:` lines are no answer). A brief with an open pull request is left to that
  pull request's own rules.

`python3 scripts/agk/session.py review-queue` applies exactly these rules, read-only, and prints one line per pull request that
qualifies, `#<n> <head7> review: <why>`, then one line `request <session> (comment <id>) waiting <minutes>m` per waiting request
and one line `#<brief> question on a brief` per waiting question, or `empty`; with `--all` it also prints
`#<n> <head7> skip: <why>` for the other pull requests.

## The pass

1. **The queue.** Use the output of `python3 scripts/agk/session.py review-queue --all`. The loop runs it before it starts the
   pass and gives it to you after the command; use exactly that. In a session started by hand, the person runs it and pastes the
   output, because the conductor's guard runs no script outside the bounded run `(verify: Q-306-1 asks whether the guard should
   allow this one read-only command)`. Without the output, read the same facts with `gh api` GET (the open pull requests, the
   comments of each, the check runs of each head, the comments of the `agk-conductor` issue and of each taken brief) and apply the rules above yourself. When the queue is `empty` and has no skip
   lines, post nothing, run the re-plan of step 7 and end with the line `queue empty` followed by its `Start` and `waits for`
   lines: a merge that empties the queue is when briefs unblock.
2. **Order.** Review the `review` lines in `Depends-on` order: a pull request after the ones it names.
3. **Review each one** by the conductor's protocol and its pre-verdict steps (`.claude/agents/conductor.md`): CI first,
   mergeable, the reviewed sha is the head, real paths only, a cause only from a run. Answer every `Question:`, `Report:`,
   `Correction:` and `Maintainer answer:` that the reason names in the verdict itself. For a `question on a draft`, answer
   the question in a verdict on the draft's head whose numbered items are the answers, and do not review the draft's code:
   it is not finished, and its checks may still be running.
   **Write it short** (brief #1270, ADR-0537): the verdict lists only the failing and not-proven items, one line each, and one
   line `Passed: <n> rules` for the rest; its `Read:` line is the count, `Read: <n> files` (or `all`), never each file; a
   re-review verdict names only what changed since the last verdict on that pull request. Every line the merger and the router
   parse keeps its name and form: `Verdict:`, `Final:`, `Local evidence:`, `Evidence check:`, `Checklist:`,
   `Playbook evidence:` and `Approval:`.
   **Answer each request and each question on a brief**, after the pull requests, with no review:
   - a `request <session> ...` line: post one comment on the `agk-conductor` issue whose first line is
     `Assign: <session> #<brief>` (with ` build (<x>)` after a brief built in parts) when the start list of
     `python3 scripts/agk/session.py plan --json` names that session, with the brief it names for it, and otherwise
     `Assign: <session> none`. Nothing else goes in that comment;
   - a `#<brief> question on a brief` line: read the brief and its comments, and post one comment on that brief that
     answers the question, naming its `Q-…` id. When only a person can answer it, say so in that comment and add
     `NEEDS-YOU: #<brief> <what the person decides>`.
   Write each comment with `Write` into a file in your scratch directory and post it as in step 5, on that issue's number.
4. **Check again just before posting.** Read the pull request (`gh api repos/<owner>/<repo>/pulls/<n>`, a GET) and its newest
   comments. When the head is no longer the head you reviewed, or a verdict by a listed author that names this head was posted
   after the comment that made it qualify (another pass, or another conductor), post nothing and say so in the last lines. This
   keeps two passes, or two conductors, from posting two verdicts on one head.
5. **Post the verdict.** Write it with `Write` into a file in a scratch directory named `agk-conductor-<name>` directly in the
   system temp directory, and post it with exactly
   `gh api --method POST repos/<owner>/<repo>/issues/<n>/comments -F body=@<that file>`: no `--jq`, no other flag. On Windows
   write the path with forward slashes and a drive letter, for example
   `C:/Users/<user>/AppData/Local/Temp/agk-conductor-<n>/verdict.md`: in Git Bash an unquoted backslash path loses its
   backslashes before the guard reads it, and `/tmp` there is not the temp directory that Python reports, so the guard refuses
   both. When the guard refuses a correct verdict, quote its message in the last lines; never retry with another spelling of the
   command.
6. **A decision that belongs to a person.** When a pull request waits for something only a person gives (an `Approve:` of a
   spec, an ADR's decision, a question the rules do not answer, a merge), say it in one line
   `NEEDS-YOU: #<n> <what the person decides>`. Never write `Approve:` yourself and never merge.
7. **Re-plan.** After the verdicts, and also after a pass that posted nothing, run
   `python3 scripts/agk/session.py plan --json` (brief 331, ADR-0190). It reads GitHub and posts nothing; the pass posts
   nothing new either. From its output write, for the last lines, one line `Start <n>: <session> takes #<brief>, ...` (with
   `build (<x>)` after a brief built in parts), or `Start 0: <why>`, and one line `#<brief> waits for <what> (<why>)` for each
   of its waits, in the plan's own words. Then read the `[flow]` table of `agk.toml` for the two settings `auto_start` and
   `launch_adapter`:
   - **`auto_start` off** (the default, or `launch_adapter` unset) and the plan starts sessions: write the plan exactly as
     printed with `Write` into `plan.json` in your scratch directory and run
     `python3 scripts/agk/launch.py prompts --plan "<the scratch file>"`. Print its ready-to-paste prompts after the last lines, as
     `/agk:launch` does, for the person to start; nothing starts.
   - **`auto_start = true` and `launch_adapter` set**, in your checkout and on the default branch alike (run `git fetch origin`
     first: the guard reads both, and turning the setting off on the default branch stops the starts), and the plan starts
     sessions: write the plan the same way and run exactly
     `python3 scripts/agk/launch.py prompts --plan "<the scratch file>" --adapter "<launch_adapter>"`, with the adapter as written in
     `agk.toml`, quoted as one word. The guard allows that one command and no other adapter. Add each `started <session>
     #<brief>` line it prints to the last lines.
   The plan decides who starts: never more than the plan's capacity (`launch.py` refuses a plan whose start list is longer than
   its slots, and with an adapter a plan without its `capacity`, and starts no more than `[flow] max_builders`, printing
   `not started:` for the rest), never for a brief that is taken (the plan leaves those out), and never a session the plan does not name. Each
   started session takes its brief with its own `session.py claim`; that `taken:` claim, made by the started session itself,
   never by the conductor, is the record of the start, so post no `taken:` and run no `claim`. A refused adapter is reported,
   not retried: quote its `FAIL launch:` and `not started:` lines and add `NEEDS-YOU: the adapter refused <session>`; do not run
   the command again in this pass. When the plan starts nothing, run no `launch.py` at all.
8. **Move the labels in local mode.** In local mode (`execution = "local"` in `agk.toml`, or the one local-mode record issue
   open) the router's workflow does not run: run `python3 scripts/agk/route.py --all` once at the end of a pass that posted a
   verdict or found a new head, and once after each `merge_cleared.py` line (brief #1263, ADR-0534). A pass whose
   fingerprint is unchanged runs nothing, and in CI mode nothing is run: the guard refuses the command there. Its output
   lines (`#<n> <label>`) go in the last lines, after the pull request lines.
9. **The last lines.** End the pass with one line per pull request of the queue, review and skip lines alike:
   `#<n> <head7> <action>`, where the action is `verdict cleared (comment <id>)`, `verdict fix list (comment <id>)`,
   `verdict rejected (comment <id>)`, `skip: <why>` or `nothing posted: <why>`; then one line per request,
   `request <session> answered (comment <id>)`, and one per question on a brief, `#<brief> answered (comment <id>)`; then the `Start` and `waits for` lines of the
   re-plan and any `started` lines; then, in local mode, the router's lines of step 8; then the `NEEDS-YOU:` lines, if any. Nothing else follows, except the ready-to-paste
   prompts of a re-plan with `auto_start` off.

Fixed bugs (SPEC-0046 rule 8, brief #2247). After each merge whose body has `Fixes-failure: #<n>`, run
`python3 scripts/agk/failures.py close --issue <n>`, and `python3 scripts/agk/failures.py close` once per pass. It closes
an open `found-bug` issue only when its fix merged onto the default branch and each test the issue names passed alone
there; put its `failures: #<n> closed` and `stays open:` lines in the last lines, before the `NEEDS-YOU:` lines.

A pass keeps no state of its own: GitHub holds it (the heads, the labels, the comments), so the next pass reads it again.
