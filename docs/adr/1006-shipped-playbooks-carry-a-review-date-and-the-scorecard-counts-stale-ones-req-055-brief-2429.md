# ADR-1006: Shipped playbooks carry a review date and the scorecard counts the stale ones

- Status: Proposed
- Date: 2026-12-21
- Deciders: maintainers (the owner's `Maintainer answer: amendment 129 approved` and `Maintainer answer: amendment 313 approved` on brief #2429, 2026-12-10T10:48Z)
- Related: ADR-0311, ADR-0313, ADR-0314, ADR-0992, ADR-1002, SPEC-0047, SPEC-0048, REQ-054, REQ-055, brief #2429, plan #661
- Requirements: REQ-055, REQ-054

Protected classes: `config/`, `scripts/agk/`, `tests/kit/`, `docs/specs/`, `docs/runs/`

## Context

SPEC-0048 rule 25 decided that every playbook carries `reviewed = <date>` and left the key to amendment 129, a number
reserved since ADR-0313 and never written. So `playbook_format` refused the key, and freshness was read from the gate
sources only. No shipped playbook has a gate source, so `check-playbook` could flag none of the twelve: their age was
unread. `Q-S0048-28` left the weekly count to SPEC-0047's own amendment, which is 313.

## Decision

1. **The key.** `reviewed` is an optional top-level key of a playbook, a TOML local date. A string, a date-time or any
   other form is refused naming the key and the file, never the value.
2. **The shipped files.** Each of the twelve playbooks under `config/playbooks/` carries it after `title`, set to the date
   of its last change on the default branch before this one (`git log -1 --format=%cs`), a change that a review cleared
   (`Q-B5b-1`). A kit test fails a shipped playbook without it.
3. **One helper.** `playbook_format.freshness(path, today)` gives the first reason that holds: a gate source more than 180
   days old, no `reviewed` date, or a `reviewed` date more than 180 days before the date given. It reads no clock, and a
   later date is fresh. `FRESH_DAYS` moves there, and rule 6 of SPEC-0048 reads the same constant.
4. **The flag.** `front_door.py check-playbook` prints each reason as a `flag` line with exit 0. An old source or an old
   review fails when a design under `docs/design/architecture/` names the playbook. A missing date never fails, even
   then: amendment 129 says such a playbook "is flagged and never failed" (`Q-B5b-2`).
5. **The row.** `stale_playbooks` follows `stale_guides` in the scorecard: the playbooks in use whose `freshness` at the
   run date is not empty, each file once. A file that cannot be read counts; a refused list is `unknown`, never 0. Its
   line `[scorecard] stale_playbooks` is a whole number, default `0` (verify).
6. **The clean layout.** `playbook_format.playbooks` lists a clean project's own and pack files and leaves out the
   plugin's. The row reads `playbook_format.in_use`, which adds the plugin's files but for a name that the project or
   one of its packs holds, so a project behind on its plugin sees them age. `playbooks` is unchanged, because the
   governance checks call it.
7. **The literal-date test.** `tests/kit_dev/test_no_literal_dates.py` accepts a date in an installed playbook only as a
   whole `reviewed` line: its age is a flag and a count, and no test compares it with the day it runs.

## Consequences

A shipped playbook that nobody reviews for 180 days shows in the weekly scorecard and, past the line, opens one
`agk-scorecard` issue. The twelve dated files reach projects with `/agk:upgrade`. A project that edited or derived a
playbook gets the flag `no reviewed date` and no failure until it adds the line, and its scorecard counts that file. No
network call, workflow or billed job is added.

## Residual

- 2026-12-21: the default line `0` is a guess until SPEC-0047 build (f) measures four weeks (verify).
- 2026-12-21: nothing makes a later change of a shipped playbook move its `reviewed` date; the reviewer of that change
  sets it.
