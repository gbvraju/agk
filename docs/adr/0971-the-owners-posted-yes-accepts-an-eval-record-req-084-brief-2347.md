# ADR-0971: The owner's posted yes on a record pull request accepts an eval record

- Status: Proposed
- Date: 2026-12-07
- Deciders: maintainers (the owner's yes on brief #2347, 2026-12-07T20:56Z)
- Related: ADR-0704, ADR-0847, ADR-0908, ADR-0920, ADR-0933, ADR-0970, SPEC-0062, SPEC-0077, REQ-084, brief #2347, plan #661
- Requirements: REQ-084

Protected classes: `scripts/agk/`, `tests/kit/`, `tests/kit_dev/`, `.claude/`, `docs/`

## Context

Release 0.68.0 waited about 68 hours on the owner's eval record. `eval_record.py accept` reads the owner's words only from a
local file (`--said`), so the owner had to run the evaluation and accept it at their own terminal. The steward can already pin
one pull request head and post an approval on the owner's plain yes (`steward_owner.py ask --target`, `approve`, ADR-0704,
ADR-0908), but no line form held an eval acceptance and the steward role named no step for a record's gate (ADR-0970).

## Decision

1. **The line.** `steward_owner.py` gains one approval form, `Accept: eval-record <YYYY-MM-DD> <the 40-character head>` (in
   `APPROVALS`, so its `Asked` line names the head). `line_form` refuses it when the head differs or when the tree has no
   `evals/rubric.toml` (`eval_record.applies`; `eval_record.py` is kit-only, so a project using AGK refuses it), naming
   `--line`. `approve` treats it as every approval: posted in solo mode with the chat chosen, printed to paste under
   `[steward] approvals = "github"` or for an `agent_apps` session, refused for the steward in team mode, refused on a moved head.
2. **Accept from the posted words.** `eval_record.py accept <date> --comment <id> [--by LOGIN]` reads that one comment with one
   GET (`repos/{repo}/issues/comments/{id}`). Its first line must be `Accept: eval-record <date> <head>` with the checkout's
   `HEAD`; its words and time are those of its one `Owner said (<at>): "<words>"` line. It counts in solo mode only as
   `reviewers.chat_yes` reads it, and in team mode only when posted by the `spec_approvers` login `--by` names, not through an
   agent app. Then `accept` runs as with `--said`: plain yes, no regression, today's rubric, one `Setup` entry,
   `- Status: accepted`, the `- Accepted:` line ending `(comment <id>)`. Any refusal changes no file and names `--comment`, the
   setting or the rule; `[personal]` is refused before any read. `--said` is unchanged; the two never go together.
3. **The steward's step.** `.claude/agents/steward.md` names the eval record's `Accept:` line as one more approval on the one
   path and forbids `eval_record.py accept`, in the same word count (the rule budget only goes down, ADR-0874); the step itself
   is in the reference guide: on a SHIP record pull request ask at once and `approve` on the yes; REVIEW and HOLD go to the
   owner's list with their reasons; the newest record only; never `accept`, merge or fire a task.
4. **The guide.** `docs/guides/reference.md` documents `--comment` and gives the text of the owner's own scheduled task, which
   the owner creates; the kit creates none and changes no workflow.

## Consequences

The owner's part of a SHIP record is one yes in the chat and one merge; the acceptance stays the owner's own plain yes for the
pinned head and is kept on the pull request. No setting, check, workflow or installed file other than `steward_owner.py` and
the steward role changes; projects are unaffected.

## Residual

- Q-1208b-1: whether a cloud scheduled task can run a whole evaluation is `(verify)`; the guide names the owner's machine.
- Q-1208b-3: the steward running `accept` itself needs an amendment to SPEC-0077 rule 10; not built.
- Q-2347-1: under `[steward] approvals = "github"` the person's own pasted line is not a chat yes and `--comment` refuses it;
  the person accepts with `--said` until the maintainers rule otherwise.
