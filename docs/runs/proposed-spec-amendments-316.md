# Proposed spec amendments 316 (SPEC-0049; REQ-056)

Date: 2026-12-10 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-1007 (brief #2459), which stays `Proposed` for the maintainers' decision. The path:
`docs/specs/0049-a-build-has-a-token-and-time-cap-by-its-size-and-an-overrun.md` (rules 2, 13 and 14, `Q-S0049-1`,
`Q-S0049-2` and the Tests section). Brief #2459 reserved the number 316 and applies it word for word, on the owner's
`Maintainer answer: amendment 316 approved` (2026-12-10T11:08Z); no session posts it.

The sentence (brief #2459), quoted as data: "A builder pull request has a token and an hours cap by its brief's size even
when the project sets no `[caps]` table: the kit's default caps apply, `[caps] enabled = false` turns them off, and the
change is written into SPEC-0049 by amendment 316 with ADR-1007."

## What is on the default branch today

Read on main at 1c58aab (2026-12-10): `config.caps_settings` returns None when `agk.toml` has no `caps` key, so
`caps.over_lines` returns no line, and neither this repository's `agk.toml` nor `kit/templates/agk.toml` has the table.
Every build of SPEC-0049 is merged and none of them marks a build.

## Approach

Follows: SPEC-0049 rule 3 (a guess never stops a build early: the `L` cap for an unreadable size) and rule 15 (a cap
moves no gate), with the owner's default values of `Q-B9-1` on brief #2459.
Lasting because: `tests/kit/test_caps_defaults.py` fails when a sweep with no table prints no `OVER` line for a build
past its default cap, so the caps can no longer be built and left switched off.
Rejected: waiting for rule 14's measured table (no week reports token figures yet); a per-size merge of a partial table with the defaults (a table would no longer say what it caps)

## Items

1. **Rule 2, the cap table, two sentences replaced.** "Without the table no build has a cap and the sweep marks nothing
   over, so a project that sets nothing sees no change (`Q-S0049-1`)." becomes "Without the table each size has the
   kit's default cap (`config.DEFAULT_CAPS`), and a table holding only `enabled = false` turns every cap off; `enabled`
   in any other form or place is refused naming `caps.enabled` (amendment 316)." and "The kit ships no default values
   (`Q-S0049-2`)." becomes "The kit ships one default cap per size, chosen by the owner and retuned only by rule 13."
   Class: behaviour
2. **Rule 13, one sentence at the end.** "A change that only adds or removes a table holding `enabled = false`, or
   removes the table so the defaults apply, needs no `Caps-evidence:` line."
   Class: behaviour
3. **Rule 14, one sentence at the end.** "Until each size has five merged builds with a readable token figure in four
   weeks, this repository runs on the kit's default caps."
   Class: behaviour
4. **Q-S0049-1 and Q-S0049-2, their readings replaced.** "Reading (amendment 316): the kit's default caps apply without
   the table, and `enabled = false` turns them off." and "Reading (amendment 316): the kit ships the defaults the owner
   chose; a project's own numbers come by rule 13."
   Class: behaviour
5. **The Tests section, rule 2's line, one clause added.** "; no table gives the default caps and an `enabled = false`
   table gives no cap, and `enabled` in another form is refused naming `caps.enabled`".
   Class: behaviour

No other rule changes.

Applied: 2026-12-10, items 1 to 5 word for word to SPEC-0049 by brief #2459 (ADR-1007), on "Maintainer answer:
amendment 316 approved" by the owner on brief #2459 (2026-12-10T11:08Z).
