# ADR-1007: Build caps are on by default

- Status: Proposed
- Date: 2026-12-10
- Deciders: maintainers (the owner's `Maintainer answer: amendment 316 approved` on brief #2459, 2026-12-10T11:08Z)
- Related: ADR-0324, SPEC-0049, REQ-056, brief #2459, brief #714, brief #924, plan #661
- Requirements: REQ-056

Protected classes: `scripts/agk/`, `tests/kit/`, `kit/`, `agk.toml`

## Context

SPEC-0049's caps are built (builds (b) to (e) first part) and do nothing: `config.caps_settings` returns None without
a `[caps]` table, `caps.over_lines` then prints no line, and no `agk.toml` has the table. Rule 14's measured table cannot
be filled under rule 13, because almost no builder reports a token figure yet. Decision 2 of ADR-0324 ("without the
table nothing is capped, and the kit ships no numbers") is what keeps every cap off.

## Decision

1. **The defaults.** `config.DEFAULT_CAPS` holds one `{tokens, hours}` cap per size, the owner's values of `Q-B9-1`:
   S 50,000,000 tokens and 4 hours, M 150,000,000 and 12, L 300,000,000 and 24. `caps_settings` returns a copy of
   them when `agk.toml` has no `caps` key. A full table replaces them whole; a table missing a size is refused as before.
2. **The off switch.** A `[caps]` table holding only `enabled = false` returns None, so nothing is capped. `enabled =
   true` beside the three sizes means the table. A non-boolean `enabled`, `enabled = false` beside a size and `enabled
   = true` alone are refused naming `caps.enabled`, never a value.
3. **Evidence only for numbers.** `check_protected_changes.py` asks the `Caps-evidence:` line only when the new
   `[caps]` table, with `enabled` left out, holds sizes that differ from the merge base's (or a side cannot be read).
   Adding or removing an off-only table, or removing the table so the defaults apply, needs only this kind of ADR.
4. **The template.** `kit/templates/agk.toml` gains a commented `[caps]` paragraph with the default values and the
   `enabled = false` line; nothing is uncommented, and this repository's `agk.toml` sets no table.
5. **The spec.** Amendment 316 is applied word for word to SPEC-0049 rules 2, 13 and 14, `Q-S0049-1`, `Q-S0049-2` and
   the Tests section, and SPEC-0049 gains a `## Contexts` section that restates its rules (amendment 142). Decision 2
   of ADR-0324 is superseded in part by decisions 1 and 2 here; the rest of ADR-0324
   stands.

## Consequences

The conductor's sweep and the supervisor's pass now print `OVER` and `UNKNOWN` lines for open builder pull requests in
every project that sets nothing, and the conductor acts on them as SPEC-0049 rules 8 to 10 say. While builders report
no token figure, nearly every open builder pull request prints `UNKNOWN #<brief> tokens #<pr>`; only the hours cap
stops a build. A cap moves no gate and no merge (rule 15). `tests/kit/test_caps_defaults.py` fails if a later change
makes the defaults None again. No workflow, no network, no new check.

## Residual

- 2026-12-10: rule 14's measured table for this repository stays open until each size has five merged builds with a
  readable token figure in four weeks (B26c fills `Usage:`) (due 2027-02-28).
