# Proposed spec amendments 326 (SPEC-0066 rule 5; REQ-073)

Date: 2026-12-12 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Applied by
ADR-1025 (brief #2490), which stays `Proposed` for the maintainers' decision. The path:
`docs/specs/0066-plain-claude-opens-the-steward-and-every-session-the-kit-starts-names-its-role.md`. Brief #2490
reserved the number 326; the owner's `Approve:` of the amendment is asked on the pull request. The pull request applies
both items to the spec word for word.

The sentence (brief #2490): "In a Claude cloud session the AGK plugin's hook finds the project and the role the session
runs as, from the cloud environment, and runs that role's guard; a canary command proves it in one call, so a cloud
conductor, steward or builder job is never unguarded."

## What is on the default branch today

Read on main at the brief's base (2026-12-12): `.claude/hooks/plugin_hooks.py` runs a role's guard only when the hook
input's `agent_type` names the role, which a cloud task's main session lacks, and skips the data guard, the relay guard
and the stop check for an installed project, whose `.claude/settings.json` a cloud session never loads. In this build's
own cloud session (a scheduled task, `CLAUDE_CODE_REMOTE=true`, Claude Code 2.1.346) the command `agk-guard-canary`
printed `command not found`: no hook ran at all.

## Approach

Follows: SPEC-0066 rule 5, `AGK_AGENT` names a session's role, and SPEC-0071 rule 4, the guards run from the plugin.
Lasting because: the role and the project are read from the environment the runtime gives the hook, which a command in the session cannot change, and one canary call proves it on every job.
Rejected: a new role variable (`AGK_AGENT` already has that meaning, `Q-S0066-4`); trusting the task text's first line (a prompt guards nothing)

## Items

1. **SPEC-0066 rule 5, how a cloud task names and proves its role.** Replace "The cloud task texts name their agent on
   their first line, and how a cloud task sets the agent of its session is a fact to confirm before build (a) lands
   (`Q-S0066-5`)." with "A cloud task runs in a cloud environment that sets `AGK_AGENT` to its role (and `AGK_PROJECT`
   when the workspace holds more than one clone); the plugin's hook runs that role's guard from the variable when the
   session has no agent type, and every cloud job's first step after its clone is the command `agk-guard-canary`,
   which the hook refuses naming the role: a job whose canary runs posts nothing and ends (amendment 326)."
   Class: behaviour
2. **Q-S0066-5, its reading replaced.** "Reading (amendment 326): a cloud task's role is its environment's
   `AGK_AGENT`, enforced by the plugin's hook and proven by the canary; whether the runtime also sets the main
   session's agent is recorded by the build that applies this amendment and changes no guard."
   Class: behaviour

## What the build recorded (item 2)

From this build's own cloud session, 2026-12-12: the organization's synced plugin folder held no plugin and the AGK
plugin's hook did not run, so whether the plugin's `"agent"` key applies to a cloud task's main session, and whether a
user-level `"agent"` setting written by an environment's setup script overrides it, could not be read from this run
`(verify)`. It changes no guard: the role guard follows `AGK_AGENT` whatever agent the main session runs as (`Q-B37-2`).

No other rule changes; SPEC-0066 rules 4 and 9 and SPEC-0071 rule 4 are within.
