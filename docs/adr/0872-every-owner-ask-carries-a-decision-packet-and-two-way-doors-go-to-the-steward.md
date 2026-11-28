# ADR-0872: Every owner ask carries a decision packet; two-way doors of an owner-approved policy go to the steward

- Status: Proposed
- Date: 2026-11-28
- Deciders: maintainers
- Related: ADR-0559, ADR-0558, ADR-0594, ADR-0561, ADR-0727, ADR-0582, ADR-0747, ADR-0560, ADR-0583, SPEC-0059,
  SPEC-0062, REQ-066, brief #2097
- Requirements: REQ-066

Protected classes: `scripts/agk/`, `.claude/`, `tests/kit/`

## Context

The decision review counted 216 owner asks since 20 November: none states its cost or whether it can be undone, 17
name an alternative, and 79 answers came within 60 seconds of the one before (brief #2097). The conductor's
`Owner needed:` was checked only by `conductor.py check-verdict --pr`, never by its guard, and the steward's owner
question was one sentence. The owner agreed in the steward chat on 2026-11-28 that every ask carries what the owner
needs to decide and that easy-to-undo kinds the owner names leave the owner's list.

## Decision

1. An owner ask keeps its first line (SPEC-0059 rule 5's sentence, or the conductor's `Owner needed:` line) and
   carries the decision packet as its own lines after it, up to the first blank line: `Changes:`, `Affects:`,
   `Why now:` (a measured fact or one https link, and `cause:`), `A (recommended):`, `B (industry standard):`,
   `C (patch):`, `Do nothing:`, `Cost:` (`time`, `tokens` and `CI minutes`, each a number with its unit or
   `unknown`), `Undo: one-way|two-way <class>: <why or how>`, `If no answer:`, then the line or lines to paste.
   `steward_owner.packet_problem` (text only, no network) refuses a missing, empty or malformed part naming the part,
   never its text; each part is one line of at most 100 characters with no kit term once its one link is masked; a
   fenced or quoted packet is not the ask's own; zero-width characters read as nothing (ADR-0727).
2. Scope: in the kit (`brief_study.is_kit`) `Affects:` names the kit and projects; in a project a part naming the kit
   is refused `a kit finding goes to the kit: steward_owner.py defect (setting: Affects:)` (ADR-0594).
3. Refused before it posts: `steward_owner.py ask` and `ask --target` take `--packet FILE` and refuse without it or
   with a problem (exit 2, nothing recorded or posted); the `Question: Q-<id> for the maintainers:` post and the
   `Owner question:` entry carry the packet after the sentence. `conductor.line_problem` reads an `Owner needed:`
   with it, `full_problem` runs it before any read and, on an issue that is not a pull request (one read of the
   issue), the text check only; `conductor_guard.FORM_LINES` gains `Owner needed:`; the steward guard denies a
   direct maintainers question with a packet problem. `ask` posts and records only the checked block, refuses a
   `--packet` file with lines after a blank line, and requires its lines to paste to be the ask's own closing
   lines (`Maintainer answer: <Q> ...` for `ask`, exactly `--line` for `ask --target`); a part given twice is
   refused. `steward_owner.py packet FILE` prints `packet: ok` or each problem; `--template` prints the parts.
4. Doors: `ONE_WAY` (approval, protected, policy, redesign, cost, business, scope, date, signoff, reverses: the owner
   classes and five more) and `TWO_WAY` (technical, wording, order, default) are fixed in code, once, in
   `steward_evidence` beside `OWNER_CLASSES`, and read by `steward_owner`; the policy classes are `TWO_WAY` without
   `technical`. The owner's policy is
   `config/decision-doors.txt`, lines `two-way: <class> because <reason>` with classes from `TWO_WAY` only, read by
   `steward_owner.decision_doors` from the default branch as last fetched (`common.show`), never the working tree;
   one bad line refuses the whole policy. `steward_evidence.settle` answers `wording`, `order` or `default` only when
   the policy names it, keeps every stage rule, and says `owner: the decision policy is refused (setting:
   config/decision-doors.txt)` for a refused one; an answer of a `TWO_WAY` class says `Undo: two-way <class>:
   overrule with Maintainer answer: <Q> <your answer>`. A packet marked two-way for a policy class is refused as an
   owner ask, and a one-way class marked two-way is refused naming `Undo:`. This build writes no policy file.
5. The daily list (SPEC-0059 rule 13) marks each two-way steward answer with how to overrule it and adds per day
   `Asks with a packet (<day>): <n> of <m>`, `Fast answers (<day>): <n> of <m> within 60 seconds of the one before`
   over the owner's `Maintainer answer:`, `Approve:` and `Correction:` comments, and at 3 or more one warning line;
   `unknown` when the comments are unread. It blocks nothing.

## Consequences

The owner sees cost, undo and options before saying yes; each ask costs one text check and the conductor guard one
read to tell a pull request from an issue. No workflow, label, ruleset, required check, `agk.mk` or
`governance_map.CHECKS` change, and no agent-file rule line (the refusal and `packet --template` teach the form).
`kit/hashes.json`, a release file, is left to the release.

## Residual

- 2026-11-28: the chat form is the sentence and the ten parts; the lines to paste are GitHub's forms (SPEC-0062 rule 5)
  and stay out of it, so the paste line's Q id never trips the voice check.
