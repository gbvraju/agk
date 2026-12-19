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
   input's `cwd`. Every other prompt, a file outside, a file in `.git`, a folder that is no git tree and any error get
   no output: the prompt stands, and print mode denies it. It reads no setting and no role.
2. **Two registrations.** `.claude-plugin/plugin.json` runs it as `plugin_hooks.py permission`, since ADR-0641 decision
   3 lets the plugin run no other hook command; `.claude/settings.json` runs the project's copy with `python3 -I`, so a
   module written beside it is never imported.
3. **No edit asks.** Every `Edit(...)` entry leaves `permissions.ask`; its two `Bash(...)` entries stay. A protected
   path is held where it was already decided: at the merge, by its ADR, the checks and the verdict.
4. **A job never changes its own rules.** `permissions.deny` gains `Edit(...)` and `Write(...)` of the two
   settings files. The plugin's PreToolUse step refuses a job those files and the project's `permission_answer.py`,
   naming the path class `settings`; the hook never allows them. A job is a session with `AGK_JOB_KIND` set, in print
   mode (`CLAUDE_CODE_ENTRYPOINT` starts with `sdk`: measured, undocumented, verify) or in the cloud.
5. **The guard copies, with the plugin only.** In a job of a project that has the plugin, the plugin's data, relay and
   role guards run beside the project's copies; a refusal from either blocks the call. The stop check and the read nudge
   are no guard of a call and keep one copy. The kit's own repository uses no plugin: nothing here protects it.
6. **The guards are not the boundary.** `scripts/agk/` and `.claude/hooks/` (but `permission_answer.py`) stay editable
   for unattended builders, with no prompt and no refusal. Q-2551-2: "Should unattended builders be allowed to edit the
   safety-check code in their own working copies?" The owner answered "A" (2026-12-19T20:25Z, comment 7874148020), where
   A was "Yes"; a change to those files still needs the owner to approve the merge. The owner's direction of 2026-12-18,
   which the first version of this record cited, was not recorded word for word. In the
   kit's own repository the guards always run from the worktree's copies and are defence in depth: a builder already
   runs the code it writes (the tests, the prepush). The boundary is (a) the `permissions` deny and allow rules, whose
   two files are deny-protected; (b) the Bash allow list, since print mode refuses everything else and
   `permission_answer.py` never approves Bash; (c) GitHub, where the default branch changes only through a pull request
   with the required CI, the protected-path ADR (`.claude/` and `scripts/agk/` are protected classes) and the
   conductor's verdict.
7. **Tests changed by this decision.** `tests/kit/test_stop_hook.py` required an `Edit(...)` ask entry for every
   protected path and no `Edit(` deny entry; it now requires no edit ask and a deny of the two settings
   files alone. New: `tests/kit/test_permission_answer.py`.

## Consequences

An unattended builder writes its files and opens its pull request. An interactive session is no longer asked before an
edit of a protected path inside its worktree, in solo and team mode alike (the owner's word of 2026-12-19, 01:05 IST).
A brief that changes a settings file or `permission_answer.py` is built by a person (Q-1219a-2). An installed project
gets this with `/agk:upgrade`, a clean project with the plugin.

## Residual

- 2026-12-18: the refusal of decision 4 for `permission_answer.py` is the plugin's; without the plugin the hook gives no
  answer for its own file, so print mode refuses it.
- 2026-12-18: the deny entries cover the edit tools and the Bash file commands Claude Code recognises. The allow list
  runs `python3 scripts/agk/*`, code a builder may edit, so a script could still write a settings file; (c) holds then.
- 2026-12-18: Claude Code 2.1.353 warns at each start that the two `Write(...)` deny entries match nothing (an
  `Edit(...)` rule covers every edit tool). They stay, as the brief asks; a later change may remove them.
- 2026-12-18: how Claude Code combines several `PermissionRequest` answers is not documented (verify).
- 2026-12-18: SPEC-0005's threat line and its copy in the reference guide called the settings edit an `ask` rule; the
  guide is corrected here, the spec's line is left to its owners (Q-2551-1).
