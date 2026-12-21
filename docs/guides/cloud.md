<!--
SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
SPDX-License-Identifier: LicenseRef-AGK-Proprietary
AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
-->
# Running AGK in the cloud, from a phone

The loop of a project in hosted mode can run with no machine of its own: four cloud environments, five scheduled tasks
and the steward's chat. One command prints how it is wired and one command checks it (brief #2491, ADR-1026). The
clean (plugin) layout and the installed layout are wired the same way; the AGK plugin is enabled on every task.

## The plan

    python3 scripts/agk/cloud.py plan [--json] [--task NAME] [--tasks FILE]

From `agk.toml` and the runtime templates (`kit/templates/runtime/`) it prints:

- **Four environments**, `AGK steward`, `AGK conductor`, `AGK builder` and `AGK launcher` (brief #2521, ADR-1029),
  each with `AGK_AGENT=<role>` (the role the plugin's guard runs, ADR-1025) and `AGK_PROJECT=<the clone path>`, the folder
  the setup script below makes `(verify: the home folder of a cloud session, Q-2491-3)`.
- **One setup script** for the four: the project's clone at the folder `AGK_PROJECT` names, skipped when it is there
  (brief #2545, ADR-1035; a scheduled task's attached repository is not cloned there), then one line that fetches it and
  checks out `origin/<default branch>` (brief #2552, ADR-1039), then gitleaks at the version and checksum the governance workflow pins
  (`.github/workflows/governance.yml`), then `pip install -r config/ci-tools.txt`, so no task text downloads a tool.
- **The tasks**: `AGK launcher :11` and `AGK launcher :41` (the supervisor, mid tier, in `AGK launcher`, whose guard allows only the launcher's own steps),
  `AGK conductor` (the review job, strongest), `AGK builder strongest` and `AGK builder mid` (in `AGK builder`), and
  the steward's own scheduled task beside the owner's chat, both in `AGK steward`.
- One line naming what the launcher's script reads at run time (`[autopilot]`, `[flow] max_builders`), the approvers
  in team mode (from `config/reviewers.yaml`; the installed `@REPLACE-ME` there is refused naming the file), and
  `paused: the launcher fires nothing` while `paused = true`.

`--task "<name>"` prints that task's text, filled with the repository, the default branch and the plan issue
(`plan issue: none` when `[flow] plan_issue` is unset: the conductor's owner asks then go on the pull request only).
Its first line, `Source: kit/templates/runtime/<file> on <branch> <sha> (template <seal>), filled for ...`, is what
the check compares with the default branch's template.

The launcher names each task it fires by name, `"AGK conductor"`, `"AGK builder strongest"` and `"AGK builder mid"`,
with the id in brackets. Create those three tasks first, save the task list, then

    python3 scripts/agk/cloud.py ids --tasks FILE
    python3 scripts/agk/cloud.py plan --task "AGK launcher :11" --tasks FILE

print the ids and the launcher's text with them filled in. A renamed or re-created task is then caught by the check,
never fired blind.

## Where a job's scripts find the project

A cloud session starts in a folder that is no repository, and its guard refuses a `cd` into the project. So the conductor
and launcher texts name each kit script in full, `python3 <AGK_PROJECT>/scripts/agk/<script>` (or the plugin's form in a
clean project), and a script run from outside every repository takes the clone `AGK_PROJECT` names as its project (brief
#2545, ADR-1035). The variable must name, in full, a git clone holding `agk.toml`, and no link; anything else is refused
with `(setting: AGK_PROJECT)`. Inside a repository the working folder wins and the variable is never read, so a laptop is
unchanged.

That clone is the only one a cloud job uses (brief #2552, ADR-1039). The setup script runs for each session, before the
agent and its guard start, and brings the clone to the newest `origin/<default branch>`, so the job runs the kit of the
default branch and sees a pause set there. The conductor and launcher texts make no second clone and update none (the
guard refuses an update of the project's folder); the builder still works in its own worktree. Three cases stop a job:

- the fetch or the checkout fails at setup: the script stops there and the session does not start;
- the clone holds a local change that is in the way: the checkout refuses it and the setup stops; reset the environment;
- `<AGK_PROJECT>/.git` is missing: the setup script did not run, and the job ends with one line naming `AGK_PROJECT`.

After an upgrade of the kit, paste the new setup script into the four environments and the new task texts of
`cloud.py plan`; `cloud.py check` names each one that is stale.

## The launcher's guard and the cloud update

A cloud shell returns to its working folder after each command, so a `cd` is not kept (brief #2521, ADR-1029). The guard
still allows a job to clone the project's own repository outside the project and to update that clone with `git -C
<folder> fetch -q origin` and `git -C <folder> checkout -q --detach origin/<default branch>`, where it runs no code of its
own; a `git -C` naming any other folder is refused. The task texts no longer use these forms (brief #2552). On a laptop
`cd <folder>` and the bare forms stay allowed.

`AGK_AGENT=launcher` is the launcher's own role. Its guard allows exactly these commands, each a command of its
own: the clone and the two `git -C` forms; `agk-guard-canary` (refused with `guard active: launcher, project <path>`);
`python3 <kit>/doctor.py --paused --ref origin/<default branch>`, `python3 <kit>/session.py plan`,
`python3 <kit>/autopilot.py jobs --claim`, `python3 <kit>/session.py kind --brief <n>` and
`python3 <kit>/conductor.py sweep`, `<kit>` the project's `scripts/agk` (the text's form since brief
#2545), the clone's, or the plugin's folder in a clean project; `date -u`; and the one `Started:` comment of its safety net, `gh api --method POST
repos/<owner>/<repo>/issues/<pr>/comments -f "body=Started: cb<brief>r <UTC time> by the launcher (handover)"` (or
`(silent)`). Every other command, write and edit is refused naming the setting `AGK_AGENT`. Firing the conductor and
builder tasks is a tool of the runtime, not a command, and is not judged by the guard.

A launcher task left in `AGK conductor` replies `guard active: conductor, ...` and fires nothing; `cloud.py check`
names it with a `role:` line. The owner creates `AGK launcher` and moves both launcher tasks into it; the old unguarded
tasks of the default environment can then be retired.

## The check

    python3 scripts/agk/cloud.py check --tasks FILE

`FILE` is the account's task list as the runtime's task list prints it, saved as JSON `(verify: the runtime's form,
Q-2491-1)`, optionally with an `environments` list of the environments, their variables and each one's pasted setup script
as `setup_script` `(verify: the runtime's form, Q-2552-1)`. The script makes no network
call. Only tasks whose text names this repository are judged. One line per finding:

| Line | Means |
| --- | --- |
| `missing: <id or "name"> named by <task>` | a text fires a task that does not exist |
| `disabled: <id or "name"> named by <task>` | a text fires a task that is disabled |
| `no environment: <task>` | a role task bound to no environment, or to one not in the list |
| `no role: <environment> of <task> sets no AGK_AGENT` | its environment names no role, so no guard runs |
| `role: <task> is <role>; ...` | its environment names another role |
| `stale: <task> from <sha>; refresh: ...` | its text was filled from an older template; the line refreshes it |
| `stale: <task> holds a clone step; refresh: ...` | its text still makes a second clone |
| `stale: setup script of <environment> ...; refresh: ...` | its setup script lacks the line that refreshes the clone |
| `old: <task> ...` | a disabled AGK task older than 14 days, offered for deletion, never deleted |
| `duplicate: <a> and <b>` | two enabled tasks of one job, tier, environment and schedule |

It ends `cloud: ok` (exit 0) or `cloud: <n> findings` (exit 1); a list that cannot be read is exit 2 naming `--tasks`.
Without an `environments` list it says `AGK_AGENT not judged, nor the setup script`; an environment saved without its
setup script is named on a `setup script: not in the saved list` line.

## The steward

The owner says it in plain words ("set up the cloud", "the conductor is not firing"). The steward saves the task list
and runs `cloud.py check --tasks <saved list>`, says each finding in one plain line with its fix, and offers the fix. A
failed `agk-guard-canary` in a job (a job ending with `command not found` or another role) is reported the same way:
its environment's `AGK_AGENT` is the fix. The steward creates, changes or deletes a task only on
the owner's yes in that chat, quoting it, and never from a scheduled run; an `old:` task is never deleted without that yes. The script itself
creates, changes, fires and deletes no task.

## What the owner does by hand

- **A workflow change.** `merge_cleared.py --owner` from a session in `AGK steward` is refused by the steward's guard.
  From a phone the owner runs it in a cloud session of his own with no `AGK_AGENT` (no role guard, as on his laptop):
  `python3 scripts/agk/merge_cleared.py --pr <n> --owner` `(Q-B38-2: the brief's recommendation, open)`.
- **Creating the environments and tasks** in the runtime, from the plan, or saying yes to the steward doing it.

## What stays a laptop's

Nothing, for a project in hosted mode. `execution = "local"` keeps its evidence on a machine, so `cloud.py plan` refuses
it naming `execution` (`Q-B38-3`); `check` still reads a saved list. Personal mode (`[personal] forge = "files"`) has no
forge to run a loop on and is refused naming `personal.forge`.

## The residual

Every cloud session acts as the owner's GitHub login: the role guards (`AGK_AGENT`) and the repository's rulesets are the
boundary, not the account.
