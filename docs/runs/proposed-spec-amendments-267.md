# Proposed spec amendments 267 (SPEC-0046; REQ-053)

Date: 2026-11-30 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). It is
written for ADR-0928 (brief #2247), which stays `Proposed` for the maintainers' decision. The path is
`docs/specs/0046-a-failing-test-opens-one-bug-issue-and-its-fix-leaves-a-record.md` (rule 8). Amendments up to 266
are proposed or on the default branch, and no open brief or pull request reserves 267 but brief #2247, so this one is
267. This file proposes the lines and does not edit the spec. They are applied word for word on a person's
`Approve: SPEC-0046`; no session posts that line. The owner's `Maintainer answer: amendment 267 approved` is on brief
#2247.

## Why

Rule 8's close was never built into a workflow, and the stand-in run of rule 12 is a person's and reads only the
workflow's body form, so a fixed found-bug issue filed by a session never closed (#2241).

## Approach

Follows: rule 8's own conditions (the merged fix's record, the issue's test run and passed), checked by one command.
Lasting because: every role that sees a merge runs the same command, and it reads every filing form.
Rejected: closing on green checks alone (a skipped test is green).

## Items

1. **SPEC-0046 rule 8, closing on green.** After "When no merged pull request names the issue, the issue stays open
   and the run says so in one line of its log (`Q-S0046-8`)." insert: "In every mode `failures.py close` also closes
   an open failure issue, run by the conductor after a merge whose `Fixes-failure:` names the issue and once per
   pass, and by the steward at its start: only when that pull request's merge commit is on the default branch and
   each test the issue names on a `Test:` line, run alone on the fetched head of the default branch, passed in that
   run's own report, never skipped. It posts and deletes as this rule says and is allowed inside an agent session; a
   `step:` issue is closed only by the full run."
   Class: behaviour
