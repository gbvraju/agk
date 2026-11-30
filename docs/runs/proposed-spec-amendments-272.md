# Proposed spec amendments 272 (SPEC-0023; REQ-037)

Date: 2026-11-30 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0931 (brief #2254), which stays `Proposed` for the maintainers' decision. The path:
`docs/specs/0023-the-architect-role-reviews-every-pull-request-by-one-written.md` (rule 1). Brief #2254 reserved the
number 272, and the owner approved it on the brief (`Maintainer answer: amendment 272 approved`). This file proposes
the line and does not edit the spec. A later pull request applies it word for word.

The sentence (brief #2254): "The first grounding of the rule set keeps the review protocol once, in the review agent's
file, with numbered pointers in the three other role files, drops two repeated core lines and fixes the conductor's one
rule that contradicts principle 2, changing no behaviour."

## What is on the default branch today

Read on main at 9489e75 (2026-11-30): the nine protocol steps stand word for word in `.claude/agents/architect-review.md`,
`architect.md`, `conductor.md` and `shadow.md` (294 words each), and tests compare the copies.

## Approach

Follows: ADR-0243's pointer form (`<n>. Merged into <file> <n>.`), so every step keeps its number and a tag on it
still resolves.
Lasting because: one text in one file cannot drift, and `tests/kit/test_rule_copies.py` fails on a new copy.
Rejected: a new shared protocol file (it would need `[rules] files` and the plugin manifest to change)

## Items

1. **SPEC-0023 rule 1, one protocol.** Replace "Both files carry the nine steps of rule 3, in that order, word for word
   the same text; a test compares the two texts." with "The review agent's file carries the nine steps of rule 3, in
   that order; the deciding architect's, the conductor's and the shadow's files point at each step by its number; a
   test holds the pointers."
   Class: correction

No other rule changes.
