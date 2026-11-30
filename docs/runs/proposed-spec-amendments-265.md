# Proposed spec amendments 265 (SPEC-0046; REQ-053)

Date: 2026-11-30 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). It is
written for ADR-0927 (brief #2245), which stays `Proposed` for the maintainers' decision. The path is
`docs/specs/0046-a-failing-test-opens-one-bug-issue-and-its-fix-leaves-a-record.md` (rule 4). Amendments up to 264
are on the default branch, and no open brief or pull request reserves 265 but brief #2245, so this one is 265. This
file proposes the lines and does not edit the spec. They are applied word for word on a person's `Approve:
SPEC-0046`; no session posts that line. The owner's `Maintainer answer: amendment 265 approved` is on brief #2245.

## Why

One bug had two issues on 30 Nov (#2241 and #2242): a failure issue has no brief form and no role may label it a
brief, so every bug that is built gets a second issue and the fix closes the wrong one.

## Approach

Follows: `steward_owner.py file-brief`'s gate (`[steward] auto_file` and the owner's named yes), so promotion is
filing by another route.
Lasting because: the issue keeps `found-bug` while it gains `agk-brief`, so `Fixes-failure:` and the merge hold read
it unchanged.
Rejected: a second brief that points back at the failure issue (two bodies tell one story)

## Items

1. **SPEC-0046 rule 4, the label.** After "A failure issue is labelled `found-bug` (session rule 34), never
   `agk-brief`," insert: "until a steward or the conductor promotes it: once its body also carries the sections of a
   brief and passes `check_brief.py`, `steward_owner.py promote` adds `agk-brief` and keeps `found-bug`, at or below
   `[steward] auto_file` alone and above it on the owner's named yes; a red default branch is promoted at once. A bug
   has one issue from report to fix; no second brief is filed beside it. `Q-S0046-10` reads the same for an issue not
   yet promoted."
   Class: behaviour
