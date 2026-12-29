# ADR-1087: An eval run keeps its temporary files in its scratch folder and removes them (REQ-084)

- Status: Proposed
- Date: 2026-12-29
- Deciders: maintainers (brief #2678, filed on the owner's word of 2026-12-29T14:31Z: "yes")
- Related: brief #2678, SPEC-0077, ADR-0846, ADR-0896, ADR-1063, plan #661
- Requirements: REQ-084

Protected classes: `scripts/agk/`, `tests/kit/`, `config/` (its signal row)

## Context

SPEC-0077 (Approved) rule 9 runs each reference product in a scratch repository. `eval_run.py` gave a run's sessions
their own `AGK_HOME` and GitHub folder there, but left them the machine's temporary folder. The payments product's own
tests make a PostgreSQL database in that folder: after two evaluations 47 of them, about 62 MB each, had filled the
person's `/tmp` and stopped the builders.

## Decision

1. **The folder.** A run's temporary folder is `tmp` in its scratch folder. `session_env` names it in `TMPDIR`, `TMP` and
   `TEMP`, the names `common.TEMP_VARS` already lists.
2. **The kit's own part.** The objective checks run the product's test command from the kit's process, not from a
   session. `own_temp` therefore sets the same three names, and Python's own temporary folder, in that process from the
   build session to the end of the review, and puts the machine's values back.
3. **The removal.** The folder is removed in a `finally`, so also after a failed build, a run stopped by its minutes and
   an error. The product, the sidecar and the review folder stay.
4. **A program left running.** The kit stops no program it did not start. When the removal leaves files, one line on
   standard error gives their count and the path class, never a name.

## Consequences

An evaluation uses the disk that `--out` is on, not the machine's temporary folder, and gives the space back after each
run. A file a session leaves in its temporary folder can no longer be read after the run. No setting is added.

## Alternatives

- Remove `payments-pg-*` from the machine's folder: rejected, it knows one product's names and could remove a person's
  files.
- Set the folder for the sessions only: rejected, the product's tests also run from the objective checks.
- Stop the programs left running: rejected by the brief, the kit did not start them.

## Residual

- 2026-12-29: a product whose tests open a Unix socket in the temporary folder may meet the system's limit on a socket's
  path length (about 100 characters) when `--out` is a long path; a short `--out` avoids it (due 2027-03-31).
- 2026-12-29: that Windows reads `TMP` and `TEMP` is taken from the brief and was not run there (verify) (due 2027-03-31).
