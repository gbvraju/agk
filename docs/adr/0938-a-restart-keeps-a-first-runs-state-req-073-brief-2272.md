# ADR-0938: A restart keeps a first run's state: the answers ride in the setup change and every start reads what is waiting (REQ-073)

- Status: Proposed
- Date: 2026-12-02
- Deciders: maintainers (the owner's direction in the steward chat, 2026-12-01T20:31Z: "Yes, file the first-run state brief")
- Related: brief #2272, brief #1584 (ADR-0664), SPEC-0065 (ADR-0624), brief #2229 (ADR-0920), brief #2269 (ADR-0937), SPEC-0066 rule 8, SPEC-0065 rules 5, 7 and 13, SPEC-0062 rule 13, SPEC-0041 rule 1, plan #661
- Requirements: REQ-073

Protected classes: `scripts/agk/`, `.claude/`, `docs/guides/`, `agk.toml`, `tests/kit/`

## Context

The first live run of 2 December (plugin 0.67.0, solo, local, WSL) lost its state at each restart: the steward
greeted a project whose discovery was done as day 0, asked the container engine again, deleted the kept day-zero
answers while the change holding them was unmerged, and refused the person's first yes because the approval question
had not been posted. Each fact lived only in the conversation or in a file deleted too early.

## Decision

1. **The answers ride in the setup change.** `day_zero.py write --root <branch folder>` writes
   `docs/sources/day-zero.md` into the setup change and no longer deletes the kept file: it marks it `written` with
   the branch (`git symbolic-ref --short HEAD`).
2. **Kept until the merge.** `day_zero.py tidy --root DIR` deletes a kept file only when it is marked `written` and
   the page is on `origin/<default branch>`; it does not compare words (`Q-2272-1`: the merged page is the record).
   A change closed without merging leaves the file; a later `keep` clears the mark.
3. **The setup record.** `<git dir>/agk/setup.json` gains `answers` (each `--answer` choice, only `ask`'s values,
   never a secret) and `waiting` (each step left `waiting` or `failed`, with its note), kept by `plan`, `status`,
   `settings`, `wsl` and `install`. A later run reads `answers` first and `ask` leaves an answered question out; a
   step a run covers and finds met leaves `waiting`. An unreadable record is read as none and never overwritten.
   It stays per clone (`Q-2272-2`): a second machine is asked again.
4. **Every start reads them first.** `steward.py start` runs `tidy`, then prints `day-zero: kept <n> answers
   (written: <branch>|not yet)` and one `setup: waiting <step>[: <note>]` line before its other lines, or `setup:
   record unreadable (setting: setup.json)`; while any is printed, SPEC-0062 rule 4's onboarding question is held
   back until the person confirms the playback. Personal mode prints the same lines and posts nothing.
5. **The ask comes first.** The first-run guide (steps 8 and 9) posts `steward_owner.py ask --target` as soon as
   the checks are green, before asking the person, and never asks for a yes that `approve` would refuse. The role
   file says `ask --target` comes first and sends `day-zero:` and `setup:` lines to the guide; it stays at its rule
   budget (1065 words, ADR-0874) by dropping two descriptive words-runs that `steward.py` documents itself.
6. **The test map.** `agk.toml`'s `[[testing.map]]` entries of `steward.py`, `day_zero.py` and `setup.py` name the two
   new test files (`agk.toml` is named for that alone).

## Consequences

A restart resumes where the person was. The setup change gains one page, reviewed with it. The kept file lives a
little longer in the person's Claude folder, until the merge. No new setting, label, check or workflow.

## Alternatives

- Keep the answers only in the project: rejected, nothing is in the project before the setup change merges.
- Ask the setup questions again at each start: rejected, it is the repeat the live run showed.

## Residual

- 2026-12-02: in personal mode there is no `origin`, so `tidy` deletes nothing there; the kept file stays beside
  the person's Claude folder as before (the conservative reading).
- 2026-12-02: `steward_owner.py approve` is unchanged; answer 5 is the order of the steward's own steps.
