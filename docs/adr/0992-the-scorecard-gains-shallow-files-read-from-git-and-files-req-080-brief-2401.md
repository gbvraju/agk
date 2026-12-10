<!--
SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
SPDX-License-Identifier: LicenseRef-AGK-Proprietary
AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
-->
# ADR-0992: The scorecard gains shallow_files, read from git and files by its own reader

- Status: Proposed
- Date: 2026-12-10
- Deciders: maintainers (the owner's `Maintainer answer: amendment 239 approved` on brief #2401, 2026-12-09T19:30Z)
- Related: ADR-0311, ADR-0801, ADR-0386, ADR-0393, ADR-0847, SPEC-0047, SPEC-0073, REQ-080, brief #2401, brief #1933, backlog #1915, plan #661
- Requirements: REQ-080

Protected classes: `scripts/agk/`, `tests/kit/`, `kit/`, `agk.toml`, `docs/specs/`

## Context

`[quality] survey_days` (ADR-0801) shipped with no reader: `doctor.py` printed `survey 7 days` while nothing surveyed
anything. Amendment 239, approved by the owner on brief #2401, adds `shallow_files` to SPEC-0047 rule 1: the files
changed in the last `survey_days` days that fail the deletion test, read by their own reader, never by `survey.py`.

## Decision

1. **The reader.** `scripts/agk/shallow.py` (installed) reads `git log <default branch> --since --until --name-only`
   for the window ending at the run date, keeps the source files (`.py`, `.go`, JS and TS) that still exist, are not
   tests (`test_dirs`, `test_patterns`), are not a re-export module (`__init__.py`, `index.*`) and, when
   `project_lint_paths` is set, match it. A file fails the deletion test when exactly one non-test file imports it
   (`test_map.importers_of`) and that importer uses each of its public names exactly once: Python by AST (module-level
   names not starting `_`), JS and TS by their `export` lines, Go by file only (`Q-H5-2`). A file with no public
   name, or no importer, is not a candidate.
2. **The row.** `shallow_files` is the count, after `stale_guides` and before `goals_not_met` (`Q-H5-1`). Its line
   `[scorecard] shallow_files` is a whole number, default `0` (verify); another value is refused naming
   `scorecard.shallow_files`. `survey_days = 0` reads `not run: off`; a refused `[quality]` table, a shallow clone or
   a missing default branch reads `unknown`.
3. **The candidates.** A `Shallow candidates: <n>` note under the table, before the acceptance line, lists up to five
   paths, each with `python3 scripts/agk/steward_evidence.py triage --finding <finding file>`, or `review by hand` in
   personal mode. A path a `Decision:` memory entry names after `shallow rejected:` is left out (`Q-H5-3`: a memory
   entry, not an ADR per file). The scorecard posts nothing (SPEC-0047 rule 2).
4. **The spec.** SPEC-0047 rule 1 gains amendment 239's bullet word for word; rule 3's default list is unchanged, as the
   amendment says no other rule changes.

## Consequences

The `[quality] survey_days` setting now has a reader, and `doctor.py`'s `survey <n> days` line describes a survey that
runs. One `git log`, one tree listing and one AST pass per run; no network, no workflow, no new check.

## Residual

- The default line `0` is a guess until SPEC-0047 build (f) measures four weeks (verify).
