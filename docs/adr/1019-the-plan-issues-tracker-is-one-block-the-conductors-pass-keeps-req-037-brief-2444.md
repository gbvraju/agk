# ADR-1019: The plan issue's tracker is one block the conductor's pass keeps

- Status: Proposed
- Date: 2026-12-10
- Deciders: maintainers (the owner's yes on brief #2444, 2026-12-10T10:48Z)
- Related: ADR-0330, ADR-0466, SPEC-0030, SPEC-0064, REQ-037, brief #2444, plan #661
- Requirements: REQ-037

Protected classes: `scripts/agk/`, `tests/kit/`, `agk.toml`

## Context

Plan #661 says the conductor updates its body as builds merge (one `merged #N` line per build) and that a milestone slips
only with a line saying why. No script wrote the body: on main db2f279e it held no `merged #` line and no slip line while
eight milestones were complete and one was past due with work open (brief #2444). A rule held only in an issue's text
that no code keeps.

## Decision

1. **The block.** `conductor.py plan-body` builds one block between `<!-- agk-plan-tracker -->` and
   `<!-- /agk-plan-tracker -->`: a heading with its UTC time, then per milestone (`GET milestones?state=all`; due-date
   order, undated last, then number) `- <title>: <closed> of <total> closed; due <date>` or `no due date`, followed by
   `  - #<brief> merged #<pr>` for each merged pull request whose `Brief: #n` names an issue of the milestone and
   `  - #<n> not planned` for a brief closed as not planned. Without `--write` it prints the block.
2. **Its own record.** It reads the closed pull requests updated since the block's time (every page on a first run, a
   removed block or `--since-start`, shown as `reads: <n>`), the open issues of the milestones and the closed ones
   updated since that time, and keeps every earlier line of the block.
3. **Slips.** A milestone past its due date (UTC) with open issues gets `  - slipped: <n> open since <due>; why: <text>`.
   The script never writes the reason: a new slip says `not stated` and an existing text is kept word for word;
   `plan-body --why NAME FILE`, a person's command, sets that one reason (Q-B32-2).
4. **Complete.** An open milestone with no open issue and one or more closed gets `  - complete: ready to close`.
   `plan-body --close-complete` closes each one; it is a person's command and the pass never closes a milestone
   (Q-B32-1).
5. **The write.** `--write` edits the body (`PATCH issues/<plan>`) only when the block changed, its time line aside,
   keeping the text outside the markers byte for byte (no markers: appended after a blank line). A body whose
   `updated_at` changed between two reads is left for the next pass; one marker edited by hand writes nothing. Near the
   65536-character limit a complete milestone's lines fold into `  - <n> merged (listed in the closed milestone)`;
   above it nothing is written and `plan-body: the body would pass the limit` is printed.
6. **When.** `watchdog_pass` runs `plan-body --write` after it takes the lease, only while this machine's name holds it,
   at most once an hour (the pass state's `plan_at`). `[flow] plan_issue` unset: nothing is read
   (`plan-body: no plan issue (setting: flow.plan_issue)`); `[personal] forge = "files"`: `plan-body: not run (setting:
   personal.forge)`.

## Consequences

The plan says, from merged evidence, which builds landed, which milestone slipped and which is ready to close. One
milestones read, two issue-list reads, one to two closed pull request pages, two reads of the plan issue and at most one
body edit per hour from the lease holder. No new comment, label, workflow or billed job; the owner's text outside the
markers is never touched. `tests/kit/test_plan_body.py` is a whole test that pins the pass's call, the class guard.
`tests/kit/test_steward_memory_digest.py`'s guard of the scripts that reach the steward's memory issue names `conductor.py`
with what it edits (the plan issue's marked block and a milestone's state); every other script stays as it was.

## Residual

- Q-B32-1 (2026-12-10): whether the pass should close a complete milestone itself; this build does not.
- Q-B32-2 (2026-12-10): the steward asking the owner for a slip's reason is the steward's list, not this script.
