# ADR-1012: A new testing map entry goes into its own small file of one folder

- Status: Proposed
- Date: 2026-12-13
- Deciders: maintainers (amendment 320 approved on brief #2452, 2026-12-10T11:02Z)
- Related: ADR-0774, ADR-0509, ADR-0775, ADR-0777, ADR-0220, brief #2452, brief #1856, brief #1873, SPEC-0055, amendment 320, plan #661
- Requirements: REQ-062

Protected classes: `scripts/agk/`, `tests/kit/`, `agk.toml`

## Context

Every brief that adds a kit script, or adds a test to a script's entry, edits adjacent lines of the one
`[[testing.map]]` block of `agk.toml`, so two independent pull requests conflict when the second merges the default
branch. The brief's study (main db2f279e) counts 451 of 484 `agk.toml` diff hunks since 2026-11-18 inside the map and
39 re-prove fix items naming `agk.toml` after brief #1856. `agk.toml` is already a shared index, so a clean merge
re-proves light, but a conflict never does. `changelog.d/` (one file per brief) and brief #1873's shared reference
guide (ADR-0775) show the form that does not conflict.

## Decision

1. `[testing] map_dir` names a folder inside the repository. Each `*.toml` file directly in it holds `[[map]]` tables
   of the `[[testing.map]]` shape (`code`, `tests`). `common.config_source` returns, under `testing.map`, the inline
   entries and then each file's entries in file-name order (sorted in Python), so every reader of the map sees one
   union; the generated map keeps its union on top (SPEC-0055 rules 5 and 12). A folder not made yet is read as empty.
2. A bad value (absolute, `..`, a glob, empty, not a string) is refused
   `map_dir must be a folder path inside the repository (setting: testing.map_dir)`; a file that does not parse, or
   that holds another key than `map` or an entry key other than `code` and `tests`, is refused naming the file and
   `testing.map_dir`, never its text; `impact.check_map` checks each file entry as `testing.map_dir[<n>]`. In personal
   mode (`[personal] forge = "files"`) the key is refused naming `testing.map_dir` and `personal.forge`.
3. In the kit (`kit/agk-kit.mk`) with `map_dir` set and a base, `check_kit_tests.py` fails a `(code, test)` pair that
   the inline map gains over the base: `a new map entry or test goes into a file of testing.map_dir, not agk.toml
   (setting: testing.map_dir)`. A removal or a move into a map file passes. The inline entries stay where they are
   (`Q-B28-1`).
4. A change whose only map differences are files of `map_dir` selects the test files those entries added, removed or
   moved and `test_always_full_infra.py`, as ADR-0509 does for `agk.toml`.
5. `check_brief.py` rule 4c takes a `Touches:` or `Adds:` entry that names a file of `map_dir` (a glob of it or the
   folder included) in place of `agk.toml` for its map rules; with `map_dir` set its map messages add
   `or a file of testing.map_dir`. `whole_tests` stays in `agk.toml` (`Q-B28-2`), so a whole test still needs it.
6. The kit sets `map_dir = "tests/kit/testing-map"`; a brief writes its entries to `brief-<n>.toml` there.
7. SPEC-0055 rule 1 changes by amendment 320, applied word for word.

## Consequences

Two briefs that add map entries write two new files and merge cleanly. The selection reads the same entries as before
plus the files. A customer project sees no change until it sets the key; the template is unchanged (`Q-B28-3`). A
rename of a mapped kit script moves its inline entry into a map file, since a renamed inline pair is new.

## Residual

None.
