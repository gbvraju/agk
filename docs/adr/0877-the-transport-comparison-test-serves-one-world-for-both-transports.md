# ADR-0877: The transport comparison test serves one world for both transports

- Status: Proposed
- Date: 2026-11-28
- Deciders: maintainers
- Related: ADR-0566, REQ-050, brief #2113, brief #2105, #2106, #2112
- Requirements: REQ-050

Protected classes: `tests/kit/`

## Context

`test_each_switched_command_prints_the_same_with_either_transport` called `served_now` inside its loop over the two
transports, so `budget.NOW` was read once per transport, a second or more apart. The `plan` case prints
`taken by builder-x until HH:MM UTC`, counted from `budget.NOW`, and `timed` masks only the plan's seconds. When
the two reads straddled a minute, the two runs printed different minutes and the test failed (#2109 at 5c7fbf77,
governance job 140988953876: `1 failed, 19819 passed`). Brief #2105 closed the 15-minute window and left the minute
window open.

## Decision

1. The comparison serves its world once, before the loop; each transport still starts cold (cache and `direct.log`
   removed). The docstring of `served_now` names both windows.
2. The test does not mask `until HH:MM UTC` (Q-1: no); one clock read keeps the comparison exact (principle 11).
3. A new test, `test_the_comparison_reads_the_clock_once_across_a_minute_boundary`, makes the clock read 13:00:59
   then 13:01:00; it fails when the clock is read per transport and passes now.

## Consequences

The comparison no longer depends on when the minute turns. No setting is read or added.

## Residual

None.
