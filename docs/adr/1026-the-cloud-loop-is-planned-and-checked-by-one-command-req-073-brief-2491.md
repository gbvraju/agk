# ADR-1026: The cloud loop is planned and checked by one command, so a task that points at nothing is found

- Status: Proposed
- Date: 2026-12-13
- Deciders: maintainers (brief #2491, filed on the owner's word in the steward chat, 2026-12-12)
- Related: ADR-0477, ADR-1025, brief #2490, brief #2491, SPEC-0064 rule 13, SPEC-0066 rule 5, SPEC-0001 rules 6 to 8, plan #661
- Requirements: REQ-073

Protected classes: `scripts/agk/`, `.claude/`, `kit/`, `docs/`, `tests/kit/`, `agk.toml`

## Context

On 2026-12-11 the launcher and builder tasks were switched to the kit's short-job templates by hand, and for fifteen
minutes the launchers fired a conductor task that no longer existed; nothing in the kit checks that a task a launcher
text fires exists or is enabled. The runtime templates (`kit/templates/runtime/`, ADR-0477) are filled and pasted by
hand, the cloud setup script lives in no kit file, and ADR-1025 makes a cloud session's role come from its environment's
`AGK_AGENT`, so a task bound to the wrong environment runs unguarded.

## Decision

1. **The plan.** New `scripts/agk/cloud.py plan [--json] [--task NAME] [--tasks FILE]` prints, from `agk.toml` and the
   runtime templates (through `kit_root.kit_file`: the project's copy installed, the plugin's in a clean project), three environments `AGK steward`,
   `AGK conductor` and `AGK builder`, each with `AGK_AGENT=<role>` and `AGK_PROJECT=<clone path>`; one setup script
   they share, gitleaks at the version and SHA-256 that `.github/workflows/governance.yml` pins (the one pin, read,
   never copied into a task text: `Q-B38-1`), then `config/ci-tools.txt`; and the tasks `AGK launcher :11`,
   `AGK launcher :41`, `AGK conductor`, `AGK builder strongest` and `AGK builder mid` with their environment, tier,
   schedule and the AGK plugin, plus the steward's own task and the owner's chat in `AGK steward`. `--task` prints a
   task's text filled with the repository (from origin), `default_branch` and `[flow] plan_issue` (`none` when unset),
   headed by `Source: kit/templates/runtime/<file> on <branch> <sha> (template <seal>), filled for <repo> on <date>`,
   the seal being the first 12 hex digits of the template's SHA-256.
2. **Tasks by name.** The launcher's placeholders are filled with the fired task's name and its id in brackets; the id
   comes only from a saved task list (`cloud.py ids --tasks FILE`, or `plan --tasks FILE`). `launcher.txt` names no
   literal id, and on a refused or unknown id fires nothing more and replies `missing: <name>`.
3. **The check.** `cloud.py check --tasks FILE` reads a saved task list (JSON: a list, or an object whose `data`,
   `triggers` or `tasks` is the list, optionally with `environments`; `(verify: the runtime's form, Q-2491-1)`), makes
   no network call and judges only tasks whose text names this repository. Its lines: `missing:` and `disabled:` for a
   task id or `"AGK ..."` name an enabled text fires; `no environment:`, `no role:` (an environment with no
   `AGK_AGENT`) and `role:` (another role) for a role task (an `Agent:` or `Source:` line); `stale:` when the seal
   differs from the template's, or, with no seal, when git shows the template changed after the `Source:` sha (no
   `Source:` line is `stale: <task> from unknown`), with the one command that refreshes it; `old:` for a disabled
   task named `AGK...` whose last update is more than 14 days old, never deleted; `duplicate:` for two enabled tasks of
   one template or role, tier, environment and schedule. Then `cloud: ok` (exit 0) or `cloud: <n> findings` (exit 1);
   an unreadable list or one not in that form is exit 2 naming `--tasks`.
4. **Settings.** `execution = "local"` is refused by `plan` naming `execution` (`Q-B38-3`); `check` still runs, since
   it only reads a saved list (the brief's `Measured:` line runs it on this repository, which is in local mode).
   `[personal] forge = "files"` is refused by both naming `personal.forge`. In team mode `plan` lists the reviewer
   accounts of `config/reviewers.yaml` and refuses the installed placeholder naming that file; solo adds no task.
   `paused = true` adds `paused: the launcher fires nothing`; `[autopilot]` and `[flow] max_builders` are named in one
   line as the launcher's run-time settings. `[kit] layout` changes only the printed command form.
5. **The script changes nothing.** It creates, changes, fires and deletes no task. The steward's role file
   (`.claude/agents/steward.md`) sends the cloud loop to `docs/guides/cloud.md` and changes a task only on the owner's
   yes in the chat, quoted, never in a scheduled run; the guide's steward section runs the check, says each finding in
   one plain line with its fix, and reports a failed `agk-guard-canary` in a job the same way. The role file keeps
   its word budget of `config/rule-budget.txt` by shortening four lines without changing a rule.
6. **The guide and the wiring.** New `docs/guides/cloud.md`; `docs/guides/reference.md` names the command;
   `kit/templates/runtime/README.md` points to it; `kit/manifest.json` installs `scripts/agk/cloud.py` (the guide stays kit-side, as `reference.md` does);
   `agk.toml` maps `scripts/agk/cloud.py`, the guide, `launcher.txt` and the runtime README to their tests.

## Consequences

A task a launcher fires that is missing, disabled or bound to an environment without a role is one finding of one
command, read by the steward from a phone. Templates stay uninstalled (ADR-0477): an installed project's `cloud.py`
reads them from the project if present, else refuses naming `kit/templates/runtime` (`Q-2491-2`).

## Residual

- 2026-12-13 (verify): the runtime's saved task list form and whether it holds environment variables (`Q-2491-1`), and
  the folder a cloud session clones into (`Q-2491-3`); due 2027-01-31.
- Cloud loop: `cloud.py plan` prints the three cloud environments, their shared setup script and the five tasks with
  their texts filled and sealed; `cloud.py check --tasks FILE` finds a fired task that is missing or disabled, a role
  task without a role environment, a stale text, an old disabled task and a duplicate, from a saved list, with no
  network call; the launcher fires tasks by name and id from that list (brief #2491, ADR-1026, Q-B38-1, Q-B38-3)
