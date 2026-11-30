# ADR-0920: A solo person chooses at setup to approve in the chat or on GitHub (REQ-069)

- Status: Proposed
- Date: 2026-11-30
- Deciders: maintainers (the owner's word on brief #2229, 2026-11-30T03:55:10Z: "Yes")
- Related: brief #2229, brief #2186, ADR-0908, SPEC-0062 rules 2, 11 and 13, SPEC-0059 rule 11, SPEC-0065 rule 9,
  plan #661
- Amends: ADR-0908 (decision 2)
- Requirements: REQ-069

Protected classes: `scripts/agk/`, `tests/kit/`

## Context

ADR-0908 made the solo steward's post of the person's recorded chat yes count in every solo project, with no setting.
The owner's direction, quoted as data from the steward chat (2026-11-30 IST): "we will ask user would you like to
approve from GitHub comments or you confirm in the chat , based on that user will choose".

## Decision

1. **The setting.** `[steward] approvals` in agk.toml, `"chat"` or `"github"`. `reviewers.chat_approvals` reads it
   from a parsed agk.toml; `reviewers.chat_yes` counts the steward's post only under `"chat"`, read from the default
   branch by `merge_cleared.signers_of` (`Signers.chat`, for the owner lift), from the steward's root by
   `steward_owner.chat_chosen`, and otherwise from the working directory's repository (`reviewers.chat_here`, as
   `solo_here`). Under `"github"` `posts_approval` is false, so `approve` prints the line to paste.
2. **Absent is `"chat"`** (Q-2229-1), the reading ADR-0908 merged, so a solo project set up before this build keeps
   working. Any other value, a non-string or a list is refused by `config.steward_settings` naming
   `steward.approvals`, never the value; the readers read it as `"github"` (fail closed).
3. **Asked at setup.** In solo mode `steward.py setup` asks `APPROVALS_QUESTION` after the alone-or-team answer; its
   `--approvals` answer becomes `Setup: approvals: chat|github because the person said "<words>"` and the install
   command ends `--solo --approvals chat|github`, which `init.py` (and `adopt.py`, which shares `setup_args`) writes
   as a `[steward]` table. Team mode never asks.
4. **Unchanged.** Team mode reads none (ADR-0908); personal mode prints only (session rule 37); a change later is a
   pull request with its ADR (SPEC-0065 rule 9). A yes posted after the setting moved to `"github"` counts for nothing.
5. Path classes changed: `scripts/agk/` (`reviewers.py`, `config.py`, `merge_cleared.py`, `steward.py`,
   `steward_owner.py`, `init.py`) and `tests/kit/` (`test_steward_owner_chat_only.py`, `test_steward_setup.py`,
   `test_doctor_misplaced_settings.py`, `test_steward_guard.py`, `test_amendment_class.py`: the new key's default).

## Consequences

The person decides how their approvals are made and the setup record shows the choice. Every reader of a steward
post goes through `chat_yes`, so a new reader cannot bypass the choice; a test reads them all under `"github"`.

## Alternatives

- A setting per approval form (spec, confirmation, lift): refused; the owner asked for one choice.

## Residual

- 2026-11-30: none.
