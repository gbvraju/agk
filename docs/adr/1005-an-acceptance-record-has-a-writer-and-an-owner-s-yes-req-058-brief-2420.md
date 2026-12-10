# ADR-1005: An acceptance record has a writer and an owner's yes

- Status: Proposed
- Date: 2026-12-10
- Deciders: maintainers (the owner's `Maintainer answer: amendment 312 approved` on brief #2420, 2026-12-10T10:49Z)
- Related: ADR-0340, ADR-0908, ADR-0703, SPEC-0051, SPEC-0062, SPEC-0032, REQ-058, brief #2420, brief #903, plan #661
- Requirements: REQ-058

Protected classes: `scripts/agk/`, `tests/kit/`, `tests/kit_dev/`, `skills/`, `.claude/`, `agk.toml`, `docs/specs/`, `docs/runs/`

## Context

SPEC-0051's check of an acceptance record (`check_acceptance.py`, builds (b) to (d) merged) is fed by nothing: no
command prints a record, no skill writes one, the steward's `ask` and `approve` refuse `Approve: acceptance <slug>
<sha>` (`steward_owner.py` `PRINTED`), and `reviewers.acceptance_heads` counts in solo mode only a person's
`Confirmed:` comment, not the solo steward's post of a recorded chat yes (ADR-0908) that counts for every other
approval. ADR-0340 keeps `skills/` out of SPEC-0051's builds, so a skill needs this ADR.

## Decision

1. **The draft.** `check_acceptance.py draft <slug> [--root DIR]` prints, writing nothing, rule 3's record for a
   discovery document: its title, the `Discovery:` and `Success digest:` lines, `- Status: proposed` and one goal
   `G-1` quoting the whole `success` answer, `not met`. It refuses, naming the rule and the file and never a value, a
   slug that is not one, a discovery document that is missing or fails its own check, and an open answer (rule 2).
2. **The skill.** `skills/accept/SKILL.md` (`disable-model-invocation: true`) runs `draft`, saves the record, splits
   goals only at the person's own words, names existing evidence or leaves `not met`, runs the check to `ok`, and opens
   the pull request with `- Status: proposed`; the yes is the owner's, and the status-only commit follows it.
3. **The ask.** The steward's sign-off form gains `acceptance`, so `ask --target pr:<n> --line FILE` pins the head and
   `approve` posts, prints or hands the line over as for every sign-off. `.claude/agents/steward.md`'s table gains one
   row, `acceptance of a product` -> `accept`, within its rule budget.
4. **The solo yes.** In solo mode `acceptance_heads` also counts a comment that `as_posted` reads and `chat_yes`
   accepts, whose first line names the slug and whose `Asked` line names the same head; a `Confirmed:` comment counts
   as before. Team mode, `agent_apps` and `spec_approvers` read as before.
5. **The spec.** Amendment 312's two items are applied word for word to SPEC-0051 rule 6; item 1's reader (an
   accepted record unchanged since the merge base) is the next brief's. SPEC-0051 gains a `## Contexts` section that
   restates its rules (amendment 142).

## Consequences

A builder or the person can write a record from one command, the owner's one-line yes has an ask path in every mode,
and solo projects have one approval path. A test holds that every `Approve:` form a check reads is a form the
steward's `line_form` accepts. No workflow, no network, no new check.

## Residual

- 2026-12-10: until the next brief's merge-base reader lands, an `accepted` record fails `check_acceptance.py` in a
  later run without the comments of its own pull request (due 2026-12-31).
