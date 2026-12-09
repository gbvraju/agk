# ADR-0988: A builder writes tests that test by five rules and a refactor step

- Status: Proposed
- Date: 2026-12-09
- Deciders: maintainers (the owner's yes on brief #2397, 2026-12-09T19:26Z)
- Related: ADR-0801, ADR-0812, ADR-0330, SPEC-0073, SPEC-0041, SPEC-0071, REQ-080, brief #2397, backlog #1915, plan #661
- Requirements: REQ-080

Protected classes: `docs/guides/`, `scripts/agk/`, `config/`, `kit/`, `tests/kit/`, `tests/kit_dev/`, `docs/`

## Context

SPEC-0073 rule 8 ("Build and review: tests that test") and build (h) were never built. The kit proves that tests exist
and come first, but never says what a good test is: `docs/guides/testing.md` covers only selection, the builder prompt
says only "Tests first", and checklist item 3 asks coverage, not design. Of the 1385 `monkeypatch.setattr(` calls in
the kit's own tests about 970 replace kit internals (brief #2397, measured on 890f1f9f).

## Decision

1. **The rules.** `docs/guides/testing.md` gains `## Writing a test` before `## The table`, five numbered rules: one
   behaviour per test, named by it; the expected value from the spec, brief or requirement, never from running the code;
   only system boundaries replaced (network, forge, subprocess, clock, file system outside `tmp_path`, randomness), an
   injected boundary still a boundary; the public interface as the test surface; end-to-end last.
2. **The refactor step.** `## Refactor on green`: an optional `refactor:` commit after green changes no test file and no
   behaviour, and the selected tests re-run with `prepush.py` before the next push. Session rule 7 is unchanged; a machine
   check of the step is brief H2.
3. **Where the guide is read** (`Q-H1-1`). The guide joins `kit/manifest.json` `verbatim`, so an installed project holds
   the text the review reads; its hash row comes with the next release (session rule 14). The clean layout reads it
   through the plugin root, as SPEC-0073 rule 8 allows: SPEC-0071 rule 2's kept files are unchanged (Q-2397-1).
4. **The builder prompt.** `session.py prompt`'s "Tests first" sentence names both sections; `BUILDER_RULES` is unchanged.
5. **Checklist item 3.** Reworded within its 16 words to ask for mocked internals and derived expected values;
   `config/rule-budget.txt` is unchanged (306 words, 12 rules).
6. **The personal re-pin.** `personal_state.PLUGIN_SCHEMA` becomes 2 and `MIGRATIONS[1]` is `repin`: each pinned file whose
   sidecar copy matches a digest of any release in `kit/hashes.json` and differs from the kit's text is re-copied; a copy
   that matches no release is kept with one printed line naming its path class; the sidecar's `plugin_version` becomes
   the plugin's, so `doctor.py` compares against the row of the copies it now holds (Q-2397-2). A new sidecar starts at
   schema 2 (`kit/templates/personal.toml`).
7. **No check of the rules** (`Q-H1-2`). They are a guide and a checklist question; no script counts replacements.

## Consequences

Every builder reads the five rules and every review asks whether internals were replaced. No new setting, refusal, run,
comment, label or workflow. A sidecar on schema 1 takes the new checklist on its next `personal.py upgrade`.

## Residual

- Q-2397-1: the clean layout cites the guide through the plugin root instead of keeping a copy.
- Q-2397-2: the re-pin records the plugin version, which the brief did not name.
- The refactor step's machine check, the review skill's two axes and the survey metric are build (h)'s later parts.
