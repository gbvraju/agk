# ADR-0874: The rule budget only goes down and each role keeps one short page

- Status: Proposed
- Date: 2026-11-28
- Deciders: maintainers (the owner's yes on brief #2099, 2026-11-28T06:05:33Z)
- Related: ADR-0310, ADR-0583, ADR-0404, ADR-0243, ADR-0846, ADR-0851, ADR-0852, ADR-0875, SPEC-0030, SPEC-0047, SPEC-0077, REQ-037, brief #2099, brief #2094, brief #666, plan #661
- Requirements: REQ-037

Protected classes: `scripts/agk/`, `.claude/`, `config/`, `skills/`, `tests/kit/`, `agk.toml`

## Context

ADR-0310 (brief #647) set a rule budget that only shrinks. ADR-0583 ruling 2 (2026-11-16) let an instruction file grow
ten percent per pull request with no new rule line and no owner question. Since then `config/rule-budget.txt` changed
in 19 commits, from 13,987 to 15,691 words and from 187 to 194 rule lines, and the conductor's fixed cap of
`tests/kit/test_conductor_playbook_evidence.py`, whose message says "the budget only goes down (brief #666)", was
raised five times under ruling 2. The owner's direction (the steward chat, 2026-11-28 IST, quoted as data): "Yeah ,
agree with you , make sure how effectively we can read this memory to avoid costing , quality and speed without
drift"; the owner's yes on the brief (2026-11-28T06:05:33Z): "Yes".

## Decision

1. **Ruling 2 of ADR-0583 ends.** Ruling 1 (size) and ADR-0583 decision 3 stand unchanged. This ADR carries no
   `- Withdraws: ADR-0583` line, because `rules.size_withdrawn` reads that line as the end of both rulings
   (`Q-S5-2`). `rules.budget_ruling` takes the totals of the rule budget before and after the pull request and
   returns a line only for a move: one file's line rises while neither total rises (the words left another instruction
   file in the same pull request), as `Rule budget: <file> <old> to <new> words, moved (ADR-0874)`. Every other rise
   returns None, so the conductor posts `Owner needed:` as ADR-0583 decision 3 says. The conductor's Rule budget
   sentence is replaced by that shorter one.
2. **The budget only goes down.** `tests/kit/test_rule_budget.py` holds `CEILING`, the total words and rule lines of
   `rules.py budget` on the head that last changed it, and fails when the totals rise above it ("the budget only goes
   down (ADR-0874)") or fall below it ("lower the ceiling in the same pull request"), as `budget_problems` treats a
   file's line (`rules.ceiling_problems`). Each cut lowers it; raising it is a change to `tests/kit/` with an ADR,
   which the owner decides (principle 11). The conductor's cap is set to its file's new count.
3. **A new prose rule replaces one.** Under the ceiling a rule line is added only when another is retired in the same
   pull request; a rule a check enforces adds no rule text: the check's refusal names the rule and its ADR records it.
   The steward runs `/agk:ground` before any pull request would raise a line (ADR-0875).
4. **One short page per role.** Each `.claude/agents/<role>.md` keeps its front matter, one purpose paragraph, its
   judgement rules and, where it has steps, a step-to-skill table; a step's detail moves into the skill loaded at that
   step. A page is at most 600 words, as `rules.py budget` counts them (`Q-S5-3`). `ONE_PAGE` in
   `tests/kit/test_rule_budget.py` names the roles already on one page (builder, drift-auditor, personal-reviewer,
   reviewer) and fails when one goes over; each cut adds its role. Words moved into a skill or a guide are counted
   apart and never counted as removed (`Q-S5-4`).
5. **The first cut** is the steward's one `/agk:ground` run on the kit after this merges, aiming at instruction files of
   at most 7,845 words and 97 rule lines by 2026-12-28, its packet one owner question, and the cuts as their own briefs,
   one per file group, each lowering `CEILING` (`Q-S5-1`). A rule that is used and cannot be checked stays.
6. **Drift cases become tests.** `skills/ground/SKILL.md` gains one step: each drift case the grounding finds becomes,
   in the same cut pull request, a consistency case of `tests/kit/test_role_commands.py` or, in the kit, one
   `evals/rubric.toml` criterion with `source = "ADR-<the cut's ADR>"`; a project's case becomes a test of its own.
7. **The signal of use** is `rule-diet-cut` in `config/signals.toml` (`kind = "commit"`, pattern `(?i)rule diet cut`).

In a project, `config/rule-budget.txt` and the ceiling test are not installed (`config/kit-only.txt`); the installed
`rules.py` and `conductor.md` carry the stricter ruling at the next upgrade, and a project's owner may keep ruling 2
for its own files by its own ADR, which its conductor reads as an owner ruling (`Q-S5-5`).

Protected path classes changed: `scripts/agk/` (`rules.py`), `.claude/` (`agents/conductor.md`), `config/`
(`rule-budget.txt`, `signals.toml`), `skills/` (`ground/SKILL.md`) and `tests/kit/` (`test_standing_rulings.py`,
`test_rule_budget.py`, `test_conductor_playbook_evidence.py`, `test_ground_skill.py`, `test_metrics_signals.py`).
`agk.toml` is named by the brief's reservation; this pull request leaves it unchanged, as the changed tests already
sit in its `[[testing.map]]` entries.

## Consequences

The totals of the rule text can rise only by an ADR that changes `CEILING`; every other rise fails
`tests/kit/test_rule_budget.py`, and no kit script returns a standing-ruling line for a rise of the totals. A move
between instruction files needs no owner question. Raises that ruling 2 cleared are now owner questions.

## Residual

- 2026-11-28: the cut itself (answer 5) is later briefs, each `Depends-on` brief #2099 (`Q-S5-1`).
- 2026-11-28: skills are outside `[rules] files`; whether they join the budget is the owner's later decision (`Q-S5-4`).
