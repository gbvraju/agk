---
name: accept
description: Write a problem's acceptance record from its discovery document (SPEC-0051) - print it with check_acceptance.py draft, split the goals only at the person's own words, name evidence that exists or leave a goal not met, run the check until it passes and open the pull request as proposed. The owner's yes is never the session's.
disable-model-invocation: true
argument-hint: "<slug of the discovery document>"
---
<!--
SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
SPDX-License-Identifier: LicenseRef-AGK-Proprietary
AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
-->

# /agk:accept

`/agk:accept <slug>` writes the acceptance record of one problem, `docs/acceptance/<slug>.md`, against the goals its
discovery document `docs/discovery/<slug>.md` recorded (SPEC-0051 rules 2 to 6, brief #2420, ADR-1005). A builder runs
it on an acceptance brief; the person may run it by hand.

## Steps

1. **Draft.** Run `python3 scripts/agk/check_acceptance.py draft <slug>`. It prints the record and writes nothing: the
   title, the `- Discovery:` and `- Success digest:` lines, `- Status: proposed` and one goal `G-1` quoting the whole
   `success` answer, `not met`. A `FAIL acceptance: rule <n>` line means there is nothing to accept yet (a missing or
   failing discovery document, or an open answer): stop and report it. When the record already exists, keep its goals
   and change only what the person asked.
2. **Save.** Save the output as `docs/acceptance/<slug>.md`.
3. **Goals.** Split `G-1` into `G-1` to `G-<n>` only where the person's own words split the answer, each goal a
   verbatim quote, in order, the quotes together making the whole answer (rule 2). Never add, drop or reword a goal.
4. **Evidence.** For each goal name evidence of rule 4 that exists on this tree, separated by `, `: a test of the
   `[testing]` map or under `tests/` as `test <path>::<name>`, or a run or demo record as `run docs/runs/<file>` or
   `demo docs/runs/<file>`. With none, leave the goal `not met`. A recording, a link or a statement is not evidence.
5. **Check.** Run `python3 scripts/agk/check_acceptance.py` until it prints `ok acceptance`; each failure names the
   rule and the file.
6. **Pull request.** Open it with the record at `- Status: proposed`, from the default branch, as any build.
7. **The yes.** The yes is the owner's, never the session's. In solo mode the steward asks one plain question with
   `python3 scripts/agk/steward_owner.py ask --target pr:<n> --qid <Q> --file <question> --line <line>`, the line being
   `Approve: acceptance <slug> <full head ID>`, and posts it on the person's recorded plain yes with `approve`; in team
   mode it is printed for the person, and in personal mode printed only. To the owner, say what was built and which
   goals are met, in their words; name no kit term.
8. **After the yes.** The last commit changes only the status line to `- Status: accepted` (rule 6).
