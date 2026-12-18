# ADR-1037: An edit inside the worktree needs no prompt, and a job never changes its own rules

- Status: Proposed
- Date: 2026-12-18
- Deciders: maintainers (brief #2551, filed on the owner's word in the steward chat, 2026-12-18T20:41:42Z)
- Related: ADR-0612, ADR-0641, ADR-0919, ADR-1025, ADR-1030, brief #2218, brief #2490, brief #2545, plan #661
- Requirements: REQ-071

Protected classes: `.claude/`, `.claude-plugin/`, `tests/kit/`, `kit/`, `config/`

## Context

Eight unattended builder runs of brief #2545 wrote no file: `permissions.ask` held 17 `Edit(...)` entries and nobody
answered the prompt. Reproduced on 2026-12-18 with Claude Code 2.1.353 in an invented repository: `claude -p` with one
`Edit(/kit/**)` ask entry was denied its `Write`. An `allow` rule does not lift an `ask` rule, and no mode does.

## Decision

1. **The answer.** `.claude/hooks/permission_answer.py` answers the `PermissionRequest` event: `allow` for `Edit`,
   `Write`, `MultiEdit` and `NotebookEdit` when the file, links and `..` resolved, is inside the git top level of the
   input's `cwd`. Every other prompt, a file outside, a file in `.git`, a file under `.claude/hooks/`, a folder that is
   no git tree and any error get no output: the prompt stands, and print mode denies it. It reads no setting and no
   role. `.claude/hooks/` is left out (conductor note, before review) because without the plugin a job runs the guard
   copies of its worktree, so an approved edit there would weaken its own guards.
2. **Two registrations.** `.claude-plugin/plugin.json` runs it as `plugin_hooks.py permission`, since ADR-0641 decision
   3 lets the plugin run no other hook command; `.claude/settings.json` runs the project's copy with `python3 -I`, so a
   module written beside it is never imported.
3. **No edit asks.** Every `Edit(...)` entry leaves `permissions.ask`; its two `Bash(...)` entries stay. A protected
   path is held where it was already decided: at the merge, by its ADR, the checks and the verdict.
4. **A job never changes its own rules.** `permissions.deny` gains `Edit(...)` of the two settings files. The plugin's
   PreToolUse step refuses a job those files and the project's `permission_answer.py`, naming the path class
   `settings`; the hook never allows them. A job is a session with `AGK_JOB_KIND` set, in print mode
   (`CLAUDE_CODE_ENTRYPOINT` starts with `sdk`: measured, undocumented, verify) or in the cloud.
5. **The guard copies.** In a job the plugin's data, relay and role guards run beside the project's copies; a refusal
   from either blocks the call. The stop check and the read nudge are no guard of a call and keep one copy.
6. **Tests changed by this decision.** `tests/kit/test_stop_hook.py` required an `Edit(...)` ask entry for every
   protected path and no `Edit(` deny entry; it now requires the opposite of both. New: `tests/kit/test_permission_answer.py`.

## Consequences

An unattended builder writes its files and opens its pull request. An interactive session is no longer asked before an
edit of a protected path inside its worktree, in solo and team mode alike (the owner's word of 2026-12-19, 01:05 IST).
A brief that changes a settings file or any file under `.claude/hooks/` is built by a person (Q-1219a-2). An installed project
gets this with `/agk:upgrade`, a clean project with the plugin.

## Residual

- 2026-12-18: decisions 4 (the PreToolUse step) and 5 need the plugin on the machine. Without it a job runs only the
  project's copies; the deny entries and the hook's silence on `.claude/hooks/` still hold.
- 2026-12-18: the guards import modules of `scripts/agk/`, whose edits are approved: without the plugin a job can
  still change a guard through them (Q-2551-2).
- 2026-12-18: the deny entries cover the edit tools and the Bash file commands Claude Code recognises; another Bash
  command can still write such a file.
- 2026-12-18: how Claude Code combines several `PermissionRequest` answers is not documented (verify).
- 2026-12-18: SPEC-0005's threat line and its copy in the reference guide called the settings edit an `ask` rule; the
  guide is corrected here, the spec's line is left to its owners (Q-2551-1).
