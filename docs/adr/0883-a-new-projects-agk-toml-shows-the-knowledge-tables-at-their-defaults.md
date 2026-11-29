# ADR-0883: A new project's agk.toml shows the knowledge tables at their defaults

- Status: Proposed
- Date: 2026-11-29
- Deciders: maintainers
- Related: SPEC-0074, SPEC-0076, SPEC-0077, ADR-0804, ADR-0838, ADR-0858, REQ-084, brief #2135
- Requirements: REQ-084

Protected classes: `kit/`, `scripts/agk/`, `tests/kit/`, `tests/kit_dev/`

## Context

The `[packs]` (SPEC-0077 rule 12), `[parts]` (SPEC-0076 rule 9) and `[domain]` (SPEC-0074 rule 12) tables are
built and read by `config.py` (`packs_settings`, `parts_settings`, `domain_settings`), each with defaults that
apply when the table is absent. Neither `kit/templates/agk.toml` nor `kit/templates/agk.adopt.toml` names them, live
or commented, so a project does not know the features exist. The owner asked for them in the template at their
defaults (brief #2135).

## Decision

1. Both templates end with the three tables live, each value equal to its reader's default (`PACKS_DEFAULTS`,
   `PARTS_DEFAULTS`, `DOMAIN_DEFAULTS`), and each key with one comment line naming what its other values do and
   `docs/guides/reference.md`. A new project therefore reads exactly what it reads today.
2. The tables stand after every commented block and before the `[kit]` table that the clean layout appends last.
3. `upgrade` adds no table to a project's own `agk.toml` (its template notes read only the top-level keys). For a
   project whose `agk.toml` lacks one of the three, `doctor.py` prints one line
   `note: knowledge tables absent: <the absent ones> (defaults apply)`, never a warning and with no exit code: in the
   text before the work-type line, in the JSON under its own key `knowledge`, so the `skills` lines are unchanged.
4. `[parts] record` stays `optional` in the template (brief #2135 `Q-1`): `required` would hold a plan until a
   parts record exists.
5. Personal mode's sidecar is written from `kit/templates/personal.toml`, not from these templates; it is left as
   it is (Q-2135-1).

## Consequences

The template's last table is now `[domain]`, so a top-level line appended at the end of a new project's `agk.toml`
would land in it; a top-level key goes before any `[table]`, as `docs/guides/reference.md` already says for `paused`
(the two experimental-reviewer test helpers write their key at the top). Three tests that pin `doctor.py`'s whole output on a
fixture without the tables now expect the note.

A project sees the knowledge features and switches one on with one edit. The kit's own `agk.toml` keeps no table
(`test_ac5_the_kit_itself_has_no_packs_table`), so its own `doctor.py` run prints the note.

## Residual

- (2026-11-29) Whether the personal-mode sidecar template `kit/templates/personal.toml` carries the three tables is open
  (Q-2135-1): `personal_state.py` appends `plugin_version` after `[personal]`, the last table, so a table after it
  would take that key.
