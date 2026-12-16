# Proposed spec amendments 128 (SPEC-0004; REQ-054)

Date: 2026-12-16 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-1002 (brief #2419), which stays `Proposed` for the maintainers' decision. The spec is `docs/specs/0004-drift-audit.md`.
Amendment 128 is SPEC-0047's own number for this change (SPEC-0047 rule 6, `Q-S0047-5`, REQ-054 AC8). The items are the
brief's `Spec fit:` lines, word for word.

The sentence (brief #2419), quoted as data: "The weekly drift audit job runs the scorecard as a step that never blocks,
puts its weeks into the audit issue's body and has the file job open, comment on or close the `agk-scorecard` issues, so a
slipping number reaches a person and the conductor without anyone starting it."

## Approach

Follows: SPEC-0047 rules 5 to 7 (build (e)) and SPEC-0004's split of a report job that runs project code and reads with
no writing token from a file job that writes and runs no project code (ADR-0177), by a proposal the owner applies
(ADR-0505).
Lasting because: every decision stays in the tested script (`scorecard.py plan` and `splice`), the workflow only reads,
hands on and writes the plan's items, and the shape test pins the step's place, its `continue-on-error` and the
permissions, so a decided build left unwired fails a test.
Rejected: a third job that checks out and writes (a checkout with a writing token would undo SPEC-0004's split); running
`scorecard.py issues` in the file job (it needs the checkout and a writing token together)

## Items

1. **SPEC-0004 rule 2, read-only.** After "Its workflow has `permissions: contents: read` and `issues: write` and nothing else." insert "The scorecard of SPEC-0047 adds `actions: read` to the job that reads and its own writes of SPEC-0047 rule 5 to the `agk-scorecard` issues, made by the job that writes (amendment 128)."
Class: behaviour
2. **SPEC-0004 rule 3, deterministic first.** At the end insert "The scorecard step of SPEC-0047 rule 6 is not `drift_audit.py`: it runs `scorecard.py` in the same job, before any project command, and reads with `gh api --method GET` only (amendment 128)."
Class: behaviour
3. **SPEC-0004 rule 13, one issue per run.** After "it also reads with `gh issue list` to find the open audit issue." insert "The scorecard's writes are the creation, comment and closing of its own `agk-scorecard` issues through `gh api` (and its label), and its section stands last before the note of rule 23 (amendment 128)."
Class: behaviour
4. **SPEC-0004 rule 14, clean runs.** After "The audit never closes an issue." insert "A clean audit run still replaces the body of an open audit issue with the scorecard's section, so its weeks are kept (SPEC-0047 rule 7), and creates no audit issue; the scorecard closes only its own `agk-scorecard` issues (amendment 128)."
Class: behaviour
5. **SPEC-0004 rule 21, workflow shape tests.** Replace "`permissions` is exactly `contents: read` and `issues: write`" with "the reading job's permissions are exactly `contents: read`, `issues: read` and `actions: read`, and the writing job's `issues: write`", and after "(and `label create`)" insert ", and `gh api` on the repository's `issues` endpoints for the scorecard's writes only (amendment 128)".
Class: behaviour

## Applied

No other rule changes; SPEC-0004's `## Contexts` section gains the scorecard's lines.

Applied: 2026-12-16, items 1 to 5 word for word to SPEC-0004 rules 2, 3, 13, 14 and 21 by brief #2419 (ADR-1002), on
"Maintainer answer: amendment 128 approved" by the owner on brief #2419 (2026-12-10T10:49Z).
