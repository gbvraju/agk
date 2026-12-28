# ADR-1079: The scorecard counts a guide stale by the commands it shows (REQ-054)

- Status: Proposed
- Date: 2026-12-28
- Deciders: maintainers (brief #2655, filed on the owner's words of 2026-12-28T11:03Z and 11:13Z)
- Related: brief #2655, issue #2643, ADR-0311, ADR-0992, ADR-1006, SPEC-0047 rules 1 to 5, amendment 329, plan #661
- Requirements: REQ-054

Protected classes: `scripts/agk/`, `tests/kit/`, `docs/specs/`, `docs/runs/`, `config/` (its signal row)

## Context

`stale_guides` counted a guide when a script it names had a newer last commit (`Q-S0047-19`). `session.py` and
`conductor.py` change most days, so a guide that names either was stale within a day whatever it said: 17 guides in the
week ending 2026-12-26 (#2643), against a line of 0 that could not hold.

## Decision

1. **What counts.** A guide under `docs/guides/` counts, once, when a backticked span names a script of `scripts/agk/` and
   shows after the name a sub-command word or a `--option` that the script's source on the default branch does not hold
   as a quoted string. The source is the script and the `scripts/agk/` modules it imports itself, one level.
2. **What is read.** The sub-command word is a lower-case word right after the script's name. Options are read up to the
   next script name, a shell operator or a bare `--`. Placeholders and option values are not read.
3. **A script that is gone.** A span that writes the path `scripts/agk/<name>.py` of a script that is not on the default
   branch counts its guide. A bare `<name>.py` that is no kit script does not, because it may be a project's own file.
4. **Unknown.** A guide or a script that cannot be read, no default branch and a shallow clone give `unknown`, never 0.
5. **What to fix.** The table that `scorecard.py` prints has one note per stale guide below it,
   `Stale guide: <path> (<script> <word>, ...)`. The issues of SPEC-0047 rule 5 keep numbers only.

The row's name, its place, its setting and its default line of 0 do not change.

## Consequences

A guide stays fresh while the commands it shows exist, however often the scripts change. On the kit's own guides at this
change the count is 0. The reader does not see a wrong sentence, a removed option value or a command in an indented or
fenced block. A word that the script holds as a quoted string for another reason hides a removed one, and a word that a
script builds without quoting it is counted; the note names it, so a person can tell.

## Alternatives

- Refresh the 17 guides once: rejected by the owner's choice of the measure change; they would be stale again in a day.
- Run each script's `--help`: rejected, the weekly read would execute every script a guide names.

## Residual

- 2026-12-28: measured by the next weekly scorecard (expected: `stale_guides` 0, and #2643 closes after two such weeks).
