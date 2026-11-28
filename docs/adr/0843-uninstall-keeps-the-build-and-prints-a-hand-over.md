# ADR-0843: Uninstall keeps the build and tests working and prints a hand-over

- Status: Proposed
- Date: 2026-11-28
- Deciders: maintainers (brief #2039, unparked by the owner on 2026-11-28T16:29:47Z)
- Related: ADR-0203, ADR-0481, ADR-0604, ADR-0615, ADR-0786, SPEC-0071, SPEC-0001, SPEC-0008, brief #2039, plan #661
- Requirements: REQ-009

Protected classes: `scripts/agk/`, `skills/`, `tests/kit_dev/`, `agk.toml`

## Context

On 2026-11-27 an installed kit 0.56 project was removed by hand and handed to a team with a fresh history. The removal
left `project.mk` with nothing that loads it and `$(PY)` undefined, kept `pythonpath = ["scripts/agk"]`, offered the
documents the tests read for removal, never named the project's own test command, left the kit's names in the code and
printed an ADR skeleton for a history about to be replaced. The hand-over (backup, orphan commit, force-push, branch,
tag, run and cache clean-up) took about three hours by hand.

## Decision

1. **The build stays loadable.** When the plan deletes `agk.mk` and `project.mk` stays, `uninstall.py` writes `Makefile`
   (a new file when the plan deletes it, else an edit) with each `NAME ?= value` of `agk.mk` that the kept `project.mk` or
   `Makefile` uses and the `Makefile` does not define, then `include project.mk` when nothing loads it; a `project.mk`
   that includes `agk.mk` loses that line.
2. **pytest's settings.** `[tool.pytest.ini_options]` `pythonpath` and `testpaths` lose each entry naming a removed path
   (the key goes when empty), checked with `tomllib`; anything else lists the file as `changed`.
3. **The report's groups** are one ordered tuple, `uninstall.GROUPS` (`breaks`, `notes`, `keep`, `names`, `check`,
   `hand-over`), that `report` walks; a test keeps every printed group in it and in that order. All are read only:
   `breaks:` a kept line outside `docs/` and Markdown that runs or imports a removed path; `keep:` a record that a kept
   file outside `docs/` names by its path or folder; `names:` the kit's identifiers in kept code with a suggested name,
   never applied (`Q-UH-3`); `check:` the project's test command, printed, never run (`Q-UH-2`).
4. **`--handover`** prints no ADR skeleton (`Q-UH-1`) and instead, printed and never run, in order: stop the sessions,
   a mirror backup, the ruleset and `merge` environment (skipped in local mode), one fresh commit on `default_branch`
   pushed with `--force` after a `git status --short --ignored` review (the kit's `.gitignore` lines leave with the
   removal) and its log check, and one cleanup script in bash and PowerShell (other branches and tags in groups of
   20, workflow runs until a pass deletes none and caches except in local mode, the issues closed, then the labels
   deleted). An unreadable `agk.toml` is said, never read as the defaults. It is refused with `--pause`, in a
   personal sidecar (`personal`) and with a `default_branch` outside the branch form. `uninstall_handover.py` holds
   these helpers and is kit-only, as `uninstall.py`.
5. **The skill** runs the plugin's copy at any installed version and never upgrades the project first.

## Consequences

A removal builds and tests on its first run, and what will break is named before the person commits. The tool still
runs no `git push`, no `gh` and no network call, and changes no workflow, ruleset, required check, `agk.mk` or
`governance_map.CHECKS`.

## Residual

The renames of `names:` are reported, never applied; an apply form is a later brief if the owner asks (`Q-UH-3`). The
`breaks:` test is a pattern, not a parse: a kept line that runs a removed path in another form is a `notes:` line.
GitHub keeps old commits behind closed pull requests until its support purges them; the tool cannot change that.
