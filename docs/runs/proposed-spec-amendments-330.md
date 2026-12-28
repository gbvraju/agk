# Proposed spec amendments 330 (SPEC-0047 Tests rule 8 and Q-S0047-19; REQ-054)

Date: 2026-12-28 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-1081 (brief #2659), which stays `Proposed` for the maintainers' decision. The path:
`docs/specs/0047-every-repository-has-one-weekly-scorecard-of-numbers-with-thresholds-and-trends.md`. Brief #2659 reserved
the number 330. The pull request applies both items to the spec word for word, and it waits for the maintainers' approval.

The sentence (brief #2659), quoted as data: "The scorecard spec describes a stale guide in one way everywhere: by the
commands it shows, as amendment 329 set, in its test list and in its `Q-S0047-19` reading too."

## What is on the default branch today

Read on main at the brief's base (4d5e7e32): rule 1's `stale_guides` row reads the commands a guide shows (amendment
329), but the rule 8 line of the Tests section and the reading of `Q-S0047-19` still compare commit times. The code and
its tests already follow rule 1 (#2656).

## Approach

Follows: SPEC-0047 rule 1's `stale_guides` row as amendment 329 set it, in the same words.
Lasting because: a test reads the row, the test line and the reading, and fails when one of them stops naming the commands.
Rejected: leaving the two passages (the spec contradicts itself); editing the ruling's decision file (it is history)

## Items

1. **SPEC-0047 Tests, the rule 8 line.** Replace "a guide older than a script it names counts, and one newer does not" with "a guide showing a sub-command word or a `--option` its script no longer holds counts, and one whose shown commands all exist does not, whatever their commit times (amendment 329)".
Class: behaviour
2. **SPEC-0047 Q-S0047-19, the reading.** Replace "stale when the script's last commit on the default branch is newer than the guide's (rule 1)" with "stale when a sub-command word or a `--option` it shows after that name is not held by the script's source on the default branch, with the `scripts/agk/` modules it imports; placeholders and option values are not read (rule 1, amendment 329)".
Class: behaviour

No other rule changes; SPEC-0047 rules 2, 4 and 5 are within.
