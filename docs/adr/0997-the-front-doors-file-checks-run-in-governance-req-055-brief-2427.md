# ADR-0997: The front door's file checks run in every governance run

- Status: Proposed
- Date: 2026-12-10
- Deciders: maintainers (the owner's yes on brief #2427, 2026-12-10T10:48Z)
- Related: ADR-0314, ADR-0531, ADR-0596, ADR-0611, ADR-0186, ADR-0505, SPEC-0048, SPEC-0071, brief #2427, brief #687, plan #661
- Requirements: REQ-055

Protected classes: `agk.mk`, `agk.toml`, `scripts/agk/`, `.claude/`, `tests/kit/`, `tests/kit_dev/`, `.github/`

## Context

SPEC-0048 rule 13 says the checks of the spec run in the local governance run as every other check does, and its
`## Contexts` names `make governance`. Build (d) (brief #687) shipped `front_door.py check-discovery`,
`check-research` and `check-design`, but no governance run called them: the `agk-governance` recipe, its map
`governance_map.CHECKS` (which the stop hook and the clean-layout gate run) and the governance workflow held 18
commands and none of them. A malformed discovery document, research record or design, or a research record a design
cites that turned stale (rule 6: a source read more than 180 days before the date), merged unchecked. ADR-0314
decision 8 keeps `agk.mk` and workflows out of SPEC-0048's builds, and ADR-0531 does not name `.github/`, so this
change has its own ADR.

## Decision

1. **The recipe.** `agk-governance` runs, after `check_acceptance.py` and before `check_plan.py`,
   `front_door.py check-discovery`, `front_door.py check-research --date $$(date -u +%F)` and
   `front_door.py check-design --date $$(date -u +%F)`, each over its whole folder.
2. **The map and its date.** `governance_map.CHECKS` holds the same three in the same place, ids `discovery`,
   `research` and `solution-design`, the dated two with the argument `{date}` where the recipe has
   `$$(date -u +%F)`. `governance_map.argv(command, today)` replaces each `{date}` argument by `today` and changes
   nothing else. `kit_root.run_checks` and the stop hook's `run_commands` read the UTC date once per run
   (`governance_map.today_utc`, the value `date -u +%F` prints) and pass it: the runner reads the clock, the check
   never does (rule 6).
3. **The inputs.** `docs/discovery/` selects `discovery` too; `docs/research/` and `docs/design/` select `research`
   and `solution-design`, so the stop hook in `changed` mode runs them for those paths.
4. **The workflow, by proposal.** The governance workflow gains three steps after `check_acceptance`,
   `front_door_discovery`, `front_door_research` and `front_door_design`, each skipped on an edited description like
   the other check steps, the dated two with `--date "$(date -u +%F)"`. The builder proposes the whole file at
   `.agk/workflow-proposals/governance.yml` and the owner applies it with `/agk:workflow-apply` (ADR-0505).
5. **The test map.** The kit's `agk.toml` `[[testing.map]]` entries of `governance_map.py` and `kit_root.py` gain the
   test files that now exercise them, and the stop hook gets its own entry; nothing else in `agk.toml` changes.
6. **The workflow's own tests.** `tests/kit/test_workflow.py`, `tests/kit/test_ci_saving.py` and
   `tests/kit_dev/test_init.py`, which read the governance workflow's steps, count the three new steps. `test_init.py`
   runs each step without a shell, so it puts the run's UTC date where the step has `"$(date -u +%F)"`, as the
   runner's shell does (the conductor's fix list on #2442).
7. **The class stays closed.** A kit test holds that every `front_door.py` subcommand that takes only files and a date
   (`check-discovery`, `check-research`, `check-design`) is in `CHECKS`.

No new setting. `paused`, `[flow] stop_check`, `[kit] layout`, `execution`, `[personal]`, `[quality]` and
`[delivery]` act on the three as on every other governance command.

## Consequences

A malformed front-door file, or a stale cited research record, fails before merge in every mode, naming the rule and
the file. A project with none of the three folders prints three `ok front-door: no ...` lines and passes; a run costs
about 0.3 s more. Because freshness is measured against the run's date, a cited record can turn the default branch red
with no commit (Q-2427-1 below); the fix is a pull request that reads the sources again. Hosted CI runs the steps only
after the owner applies the proposal; until then the proposal fails `check_protected_changes` on the head, so it never
reaches the default branch unapplied.

## Residual

- Q-2427-1 (2026-12-10): a cited record turning stale by the date alone reddens the default branch; kept as SPEC-0048
  rule 6 reads, with no grace period, unless that rule is amended.
- Q-2427-2 (2026-12-10): the stop hook and the clean-layout gate compute the UTC date in Python rather than calling
  `date -u`; the value is the same and the runner, not the check, reads it.
- Q-2427-3 (2026-12-10): `front_door.py check-playbook --date` (rule 25) gets no governance line;
  `check_playbooks.py` already runs and the class guard names only the three file checks.
