# ADR-0931: One review protocol text, with numbered pointers in the other role files (REQ-037)

- Status: Accepted
- Date: 2026-11-30
- Deciders: maintainers (the owner's direction in the steward chat, 2026-11-30: "Yes, file the grounding 2026-11-30 brief with amendment 272"; `Maintainer answer: amendment 272 approved` on brief #2254)
- Related: brief #2254, SPEC-0023, SPEC-0039, amendment 272, ADR-0243, ADR-0271, ADR-0874, ADR-0875, brief #2094, brief #2099, plan #661
- Amends: ADR-0271
- Requirements: REQ-037

Protected classes: `.claude/`, `config/`, `tests/kit/`, `tests/kit_dev/`

## Context

The first grounding (`skills/ground/SKILL.md`, brief #2254) found the nine steps of the review protocol word for word
in four role files (`architect-review.md`, `architect.md`, `conductor.md`, `shadow.md`): 882 words of copies, kept
equal by tests because SPEC-0023 rule 1 asked for them. `config/core-rules.md` item 3 restated principle 1, and item 8
repeated item 6's and principle 8's "refusals name the setting, never the value". The conductor's never-list ended
"you never merge", against principle 2's one exception and the same file's merge step.

## Decision

1. The protocol's text stands once, in `.claude/agents/architect-review.md`. In the other three role files each of the
   nine steps between the protocol markers becomes `<n>. Merged into .claude/agents/architect-review.md <n>.`
   (ADR-0243's pointer form), keeping the markers and every number, so a tag such as `conductor.md 6` still resolves.
   Amendment 272 words SPEC-0023 rule 1 to match.
2. `config/core-rules.md` item 3 becomes `3. Merged into constitution/principles.md 1.`; this replaces the clause that
   ADR-0271 put on that page (principle 1 still carries it). Item 8 drops its last clause.
3. The conductor's never-list names principle 2's one merge (`auto_merge = true`, only through `merge_cleared.py`).
4. `config/rule-budget.txt` and the ceiling of `tests/kit/test_rule_budget.py` go down to the new counts (ADR-0874).
5. A kit test, `tests/kit/test_rule_copies.py`, reads every file of `[rules] files` and fails, naming both places, on a
   numbered rule of more than 12 words that stands word for word in two files outside the pointer form.

## Consequences

`rules.py consolidate --plan` reads 14880 words and 156 rules in force, from 15657 and 184. A change to one protocol
step changes one file. A role session reads the steps in the review agent's file, which every review role can read.

## Residual

- 2026-11-30: the check compares numbered rules only; a bullet copied between files is not caught.
- 2026-11-30: SPEC-0023 rule 1 keeps its old words until amendment 272 is applied to the spec by a later pull request.
