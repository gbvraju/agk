# Proposed spec amendments 329 (SPEC-0047 rule 1; REQ-054)

Date: 2026-12-28 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-1079 (brief #2655), which stays `Proposed` for the maintainers' decision. The path:
`docs/specs/0047-every-repository-has-one-weekly-scorecard-of-numbers-with-thresholds-and-trends.md`. Brief #2655 reserved
the number 329. The pull request applies the item to the spec word for word, and it waits for the maintainers' approval.

The sentence (brief #2655), quoted as data: "The scorecard counts a guide as stale when a command or option it shows no
longer exists in the script it names, not merely when that script changed after the guide."

## What is on the default branch today

Read on main at the brief's base (5e12c792): `scorecard.stale_guides` compares the last commit time of each guide with
those of the scripts it names, so 17 guides count while their commands may all be right (#2643).

## Approach

Follows: SPEC-0047 rule 1's `stale_guides` row and `Q-S0047-19`, with the same backticked script names.
Lasting because: the row reads what a guide says, so a script that changes daily no longer makes it stale.
Rejected: refreshing the guides once (they are stale again at the next script change); a higher line (the count would still say nothing about a guide)

## Items

1. **SPEC-0047 rule 1, the `stale_guides` row.** Replace "whose last change on the default branch is older than the last change of a script they name (`Q-S0047-19`)" with "with a backticked command that names a script of `scripts/agk/` and shows a sub-command word or a `--option` that the script's source on the default branch, with the `scripts/agk/` modules it imports, does not hold as a quoted string; placeholders and option values are not read (`Q-S0047-19`, amendment 329)".
Class: behaviour

No other rule changes; SPEC-0047 rules 2, 4 and 5 are within.
