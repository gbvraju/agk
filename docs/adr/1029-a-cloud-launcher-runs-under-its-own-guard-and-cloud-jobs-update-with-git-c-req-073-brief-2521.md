# ADR-1029: A cloud launcher runs under its own guard, and cloud jobs update their clone with `git -C`

- Status: Proposed
- Date: 2026-12-14
- Deciders: maintainers (brief #2521, filed on the owner's word in the steward chat, 2026-12-15 IST; amendment 328 approved by the owner on the brief, 2026-12-14T20:16Z)
- Related: ADR-1025, ADR-1026, ADR-1028, brief #2490, brief #2491, brief #2521, SPEC-0066 rule 5, SPEC-0064 rule 13, amendment 328, plan #661
- Requirements: REQ-073

Protected classes: `.claude/`, `kit/`, `scripts/agk/`, `docs/`, `tests/kit/`, `agk.toml`

## Context

The owner's first run of the guarded launcher (environment `AGK conductor`, `AGK_AGENT=conductor`) cloned, fetched and
proved its guard, then stopped: the conductor's guard refused `git checkout -q --detach origin/main` and
`doctor.py --paused` with "this command is not on the conductor's list", and no job fired. Two gaps: `cloud.py` placed
both launchers in the conductor's environment while the conductor's guard allows none of the launcher's steps but
`conductor.py sweep`; and a cloud shell returns to its working folder after each command, so the `cd <folder>` that
ADR-1025 decision 6 runs before the checkout is lost and the guard judges the checkout in the working folder.

## Decision

1. **A launcher role.** `AGK_AGENT=launcher` is a role of `.claude/hooks/plugin_hooks.py` (`ROLE_GUARDS`), with no
   agent file; its guard is `conductor_guard.py --launcher`, a mode of the conductor's guard so that the clone checks
   of ADR-1025 (`same_repo`, `runs_no_code`, `clone_allowed`) have one copy. It allows exactly these commands, each
   alone: `git clone [-q] [--depth <n>] https://github.com/<origin>[.git] <new folder>`; the two `git -C` forms of
   decision 2; `python3 <kit>/doctor.py --paused --ref origin/<default branch>`; `python3 <kit>/session.py plan`;
   `python3 <kit>/autopilot.py jobs --claim`; `python3 <kit>/session.py kind --brief <n>`; `python3
   <kit>/conductor.py sweep`; `date -u [+FORMAT]`; and `gh api --method POST repos/<origin>/issues/<n>/comments -f
   body=<line>`, the line exactly `Started: cb<brief>[<build>]r <UTC time> by the launcher (handover|silent)`. `<kit>`
   is the project's own `scripts/agk`, the plugin's folder in a clean project, or the `scripts/agk` of a clone that
   `same_repo` accepts, each script its regular file and never a link. Every other command, every write, edit and the
   PowerShell tool are refused with one line naming the setting `AGK_AGENT`. The canary names `launcher`.
2. **No `cd` across commands.** The conductor's guard (both roles) also allows `git -C <folder> fetch -q origin` and
   `git -C <folder> checkout -q --detach origin/<default branch>`, `<folder>` a clone that `same_repo` accepts; a
   `git -C` naming the project, a foreign clone or a clone that would run code of its own stays refused, and so does
   every other `git -C` form. The bare `cd <folder>`, `git fetch -q origin` and checkout of ADR-1025 stay allowed for
   the conductor on a laptop; the launcher gets only the `git -C` forms.
3. **The plan and the templates.** `cloud.py` gains the environment `AGK launcher` (`AGK_AGENT=launcher`,
   `AGK_PROJECT` as the others) and places both launcher tasks there. `launcher.txt` names the agent `launcher`, runs
   its update and scripts from `<folder>` (`/tmp/<repo>`) with no `cd`, expects `guard active: launcher` and gives the
   exact form of its `Started:` post; `conductor.txt` step 1 uses the `git -C` forms. `cloud.py check` reports a
   launcher task in another environment with its existing `role:` line, since the template's `Agent:` line now names
   `launcher`.
4. **Settings.** `execution`: `cloud.py plan` keeps refusing `local`. `[kit] layout = "plugin"`: the hook runs from
   the plugin and `<kit>` may be the plugin's folder. `review_mode`, `pr_mode`, `[autopilot]`, `[flow] max_builders`:
   not read by the guard. `paused = true`: `doctor.py --paused` is allowed, so a paused project fires nothing.
   `[personal] forge = "files"`: refused by `cloud.py` as today. No laptop session sets `AGK_AGENT=launcher`.
5. **Tests changed by this decision.** `tests/kit/test_cloud_plan.py` expects four environments and the launchers in
   `AGK launcher`; `tests/kit/test_runtime_templates.py` expects the launcher's canary to name `launcher` and the
   `git -C <folder>` forms in place of `cd` (its test of brief #2490 refused any `git -C`); `tests/kit/test_agent_named.py`
   no longer expects the launcher's first line to name `.claude/agents/conductor.md` and checks the launcher's own line. New:
   `tests/kit/test_launcher_guard.py`. `agk.toml` maps it to the guard, the hook and both templates.
6. SPEC-0066 rule 5 changes by amendment 328 (`docs/runs/proposed-spec-amendments-328.md`), applied word for word.

## Consequences

A cloud launcher in `AGK launcher` runs its steps under a guard that cannot edit, push or post anything but its
`Started:` lines, and a cloud conductor's update no longer depends on a `cd`. A launcher task left in `AGK conductor`
stops at its canary, as today, and `cloud.py check` names the move. The owner creates the fourth environment and moves
both launchers on the runtime's page.

## Residual

- 2026-12-14 (verify): the launcher's scripts run from the clone, but `repo_root()` reads the git top level of the
  shell's working folder, which in a cloud task is the task's own checkout of the repository; the owner's next run
  shows whether the two agree (due 2027-01-31).
- 2026-12-14 (verify, `Q-B39-2`): whether a cloud session with no connector has the tool that fires a scheduled task;
  the owner's next test run answers it (due 2027-01-31).
