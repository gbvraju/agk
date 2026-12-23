# ADR-1065: A raise of the rule budget is recorded until a cut pays it back, and the start says when grounding is due

- Status: Proposed
- Date: 2026-12-23
- Deciders: maintainers (brief #2614, filed on the owner's word in the steward chat, 2026-12-23T15:03Z)
- Related: ADR-0874, ADR-0875, ADR-0310, ADR-0931, ADR-0937, ADR-0942, ADR-0957, ADR-0982, SPEC-0030, brief #2614, plan #661
- Requirements: REQ-037
- Amends: ADR-0874 (decision 2)

Protected classes: `scripts/agk/`, `config/`, `skills/`, `tests/kit/`, `docs/`

## Context

ADR-0874 decision 2 made the rule budget only go down: `CEILING`, a constant of `tests/kit/test_rule_budget.py`, equals
the totals, a cut lowers it, and a raise needs an ADR the owner decides. The raise left no trace beyond a comment that
the next change replaced. Grounding batch 1 (brief #2318, ADR-0957) cut the totals to 14795 words; brief #2326
(ADR-0982) raised them to 14884, and two small cuts left 14878. So 83 of the words that batch cut are spent again and
no file says so. `/agk:ground` is to run monthly and before any raise (ADR-0875), but nothing kept the date of the
last run and nothing said that one was due.

## Decision

1. **Reserved rows.** `config/rule-budget.txt` holds, beside its file rows:
   - `ceiling <words> <rule lines>`: the totals, moved from the test's constant, so there is one source.
   - `low <words> <rule lines>`: the lowest totals reached, seeded `14795 194` from brief #2318.
   - `raised <words> <rule lines> ADR-<nnnn>`, none or more, newest last: what a raise above the low mark spent and the
     ADR that allowed it, seeded `83 0 ADR-0982` (its 89 words less the 6 cut since).
   - `grounded <YYYY-MM-DD> #<brief>`: the last `/agk:ground` run, seeded `2026-11-30 #2254`.

   `rules.read_baseline` returns the file rows alone, so `budget_problems` and the scorecard read them as before.
2. **The rule.** `rules.ceiling_problems` reads the ceiling from the file and keeps its two failures. It also fails when
   the ceiling less the low mark is not the sum of the `raised` rows, words and rule lines each: over it, "a raise above
   the low mark names its ADR (setting: raised)"; under it, a cut lowers or removes the newest `raised` row first. It
   fails when the totals are below `low`, when a `raised` row names an ADR that is not in `docs/adr/`, and when
   `ceiling` or `low` is missing. A malformed or repeated reserved row fails naming its word and line, never its value.
3. **A raise stays the owner's.** ADR-0874 decision 2 stands on who decides a raise. It is amended on where the ceiling
   is held, and in that an approved raise adds its `raised` row in the same pull request. A move between files changes
   no total and needs no row.
4. **The due line.** `ground: due (<n> words raised; grounded <date>)` is printed while a `raised` row stands, or when
   `grounded` is absent, in the future or over 30 days old; raised rule lines are named after the words when there are
   any. `rules.py budget` ends with it and `steward.py start` prints it, in personal mode too, from the file with no
   call. The 30 days are a constant beside the skill's "monthly", not a setting. Nothing is scheduled.
5. **The class stays closed.** A test asserts on each head that the ceiling less the low mark is the sum of the
   `raised` rows and that the test file holds neither number itself.

## Consequences

Words above the low mark are a named debt in one file, and the steward sees it at each start until a cut pays it back.
On the day this lands the line is due, for the 83 words. `config/rule-budget.txt` is kit-only (`config/kit-only.txt`):
the installed `rules.py` and `steward.py` find no file in a project and print nothing new.

## Residual

- 2026-12-23: the check reads one head. A pull request that raised `low` and removed a `raised` row together would
  pass it; that edit to a protected path is for its review to refuse.
- 2026-12-23: a grounding whose sort is empty opens no pull request (`skills/ground/SKILL.md` step 3), so it does not
  move `grounded` (`Q-2614-1`).
