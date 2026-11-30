# ADR-0911: A brief that adds to a list an Approved rule holds names that rule

- Status: Accepted
- Date: 2026-11-29
- Deciders: maintainers
- Related: SPEC-0055, SPEC-0059, SPEC-0065, ADR-0887, ADR-0828, ADR-0450, REQ-066, brief #2198, brief #2179, brief #2185
- Requirements: REQ-066

Protected classes: `scripts/agk/`, `config/` and `tests/kit/`

## Context

ADR-0887's governed-file list asks a rule only of a file a brief's `Touches:` names. Brief #2185 touched
`scripts/agk/setup.py`, whose `MINIMUM` table is SPEC-0065 rule 7's one list of installs, and the list did not name
it; brief #2179's Answers added the key `[proof.app.levels.device] flows`, which SPEC-0055 rule 3's list of a level's
keys (`common.LEVEL_KEYS`) does not hold, and no check reads a setting key. Both stopped for an owner ruling mid-build
on 29 Nov (Q-2185-4, Q-2179-4).

## Decision

1. The kit's `config/spec-paths.txt` gains `scripts/agk/setup.py SPEC-0065 rule 7`, read as ADR-0887 decides.
2. The list reads one more line form, `[<table glob>] SPEC-<nnnn> rule <n> keys <k>, <k>, ...`, and the kit's copy
   gains `[proof.*.levels.*] SPEC-0055 rule 3 keys command, when, env, dirs, patterns, cwd, junit, rerun`.
   `check_brief.spec_paths_and_keys` returns these as a second list (`spec_paths` keeps its return).
3. In `governed_problems`, each backquoted `` `[<table>] <key>` `` of the Answers (`answers_text`) whose table the
   glob matches (`fnmatch`) and whose key the line does not list gives one `spec fit: a setting the Answers add is not
   a key SPEC-<nnnn> rule <n> lists; change rule <n> by amendment (setting: config/spec-paths.txt)`, naming the rule
   and the file, never the key, unless that spec's `Spec fit:` line states the rule as `change by amendment <m>`. It
   warns before `[flow] brief_study_fails_from` and fails from it; `Priority: 0` keeps its exemption.
4. A `keys` line with no key, one naming a rule its spec lacks, or a second `keys` line for one table glob is refused
   naming its line number and the setting, exit 2. A key in prose, a table no line matches, and a removed or renamed
   key (Q-2198-1, brief's reading) are not read.
5. A kit test asserts the `[proof.*.levels.*]` keys equal `common.LEVEL_KEYS`, so a key added in the code without its
   line fails the kit's own tests.

## Consequences

Briefs #2179's and #2185's lines now warn, and fail from the check day, naming SPEC-0055 rule 3 and SPEC-0065 rule 7
(`tests/kit/test_check_brief.py`, `test_req066_2198_*`).

## Residual

Only an added key is checked; other lists inside rules are added as lines when a miss is seen.
