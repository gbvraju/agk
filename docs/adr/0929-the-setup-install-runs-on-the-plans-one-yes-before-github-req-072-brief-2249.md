# ADR-0929: The setup install runs on the plan's one yes, before GitHub, and the plan lists every tool it installs (REQ-072)

- Status: Proposed
- Date: 2026-11-30
- Deciders: maintainers (the owner's direction in the steward chat, 2026-11-30: "Yes, file the steward setup tools brief with amendment 268")
- Related: brief #2249, SPEC-0065 (rules 5, 7, 8 and 10), SPEC-0066 rule 8, SPEC-0041 rule 1, amendment 268, ADR-0620, ADR-0622, ADR-0664, amendment 196, brief #1320, brief #1584, plan #661
- Requirements: REQ-072

Protected classes: `scripts/agk/`, `skills/`, `tests/kit/`

## Context

`setup.py install` was built under SPEC-0065 rule 7 (winget on native Windows, apt or dnf with `setup_linux.sh` on
Linux, one line on macOS), but no step of the setup skill or the steward's first-run guide ran it. The plan's tool
rows came from a list kept apart from the install form's, so `plan` showed no `gitleaks` row while `install` listed it
`waiting`. On day zero the steward offered GitHub before any tool was checked, so on a machine without `gh` the first
GitHub step failed.

## Decision

1. The plan's tool rows are the install form's tools on that platform: `python`, `git`, `gh`, `claude`, `node` and
   `gitleaks` everywhere, and `pwsh` and `wt` on native Windows; the engine keeps its own row. gitleaks is read by
   `gitleaks version`. A tool at or above its `MINIMUM` floor is `skipped`, else `waiting` with its floor, and the
   `to install:` part of the `Tools:` line names it. A test holds the two lists equal per platform.
2. In `/agk:setup` a new step 5, after the waiting steps are told and before the settings, runs `setup.py install
   --json` (no change), tells the person in one line what will be installed, its size and whether it needs
   administrator rights, and on the plan's same one yes runs `install --yes`. No second yes is asked (Q-2249-1).
   In CI mode (`execution = "hosted"`, the default, as the plan's `Project:` line shows it) the step is skipped
   (SPEC-0065 rule 10); the install form itself is unchanged in every setting.
3. In the first-run guide's Day zero, a new step 4 before the GitHub offer runs `install --json`, asks once when tools
   are `waiting` and runs `install --yes` on the yes. A `stop:` line (macOS among them, Q-2249-2), a `failed` row or a
   no ends the path with one plain sentence; the GitHub offer comes only when `gh` and `git` are `skipped` or `done`.
4. A test reads every form whose branch of `setup.main` reads `--yes` and fails when the setup skill has no
   `setup.py <form> --yes` step for it, so a built form with no caller fails on its own pull request.

## Consequences

A business user's first GitHub step no longer stops on a missing tool, and the plan names every install before the
yes, as SPEC-0065 rule 5 asks. On native Windows the plan gains the `pwsh` and `wt` rows the install form already had.
SPEC-0065 rule 8 changes by amendment 268, applied on the spec approver's line.

## Alternatives

- A second yes for the install: rejected, rule 5 asks for one yes to a plan that names each install.
- Install from the guide only: rejected, `/agk:setup` in an existing project would keep the uncalled form.

## Residual

- 2026-11-30: the day-zero step's recorded run on a stub machine (the brief's `Measured: after`) is the tests' stub,
  not a steward session's transcript.
