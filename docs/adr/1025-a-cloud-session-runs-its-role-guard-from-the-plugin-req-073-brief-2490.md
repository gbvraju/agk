# ADR-1025: A cloud session runs its role's guard from the plugin, proven by one canary command

- Status: Proposed
- Date: 2026-12-12
- Deciders: maintainers (brief #2490, filed on the owner's word in the steward chat, 2026-12-12; amendment 326 awaits the owner's `Approve:`)
- Related: ADR-0612, ADR-0662, ADR-0919, ADR-0972, brief #2490, brief #2218, SPEC-0066, SPEC-0071, amendment 326, plan #661
- Requirements: REQ-073

Protected classes: `.claude/`, `kit/`, `docs/`, `tests/kit/`, `agk.toml`

## Context

On 2026-12-11 every cloud review job stopped at the conductor's by-hand guard check, and a probe showed that no role
guard runs in a cloud session: its folder is a workspace of several clones with no project settings, so neither the
project's hooks nor an agent's frontmatter hook load, and a cloud task's main session has no `agent_type`. The plugin's
own hook (`.claude/hooks/plugin_hooks.py`, SPEC-0071 rule 4) is registered from `${CLAUDE_PLUGIN_ROOT}` and so is
independent of the folder, but it read the role only from `agent_type` and skipped every guard an installed project
registers. `AGK_AGENT` already names a session's role (ADR-0662, SPEC-0066 rule 5). This ADR also changes ADR-0612's
reading that a bare `agent_type` naming the project's own agent file is guarded by that file: in the cloud it is not.

## Decision

1. **The role.** `plugin_hooks.py` reads the role from the input's `agent_type` as today and also from `AGK_AGENT` in
   its own process environment: when the input names no agent, and always under `CLAUDE_CODE_REMOTE=true`, where a
   subagent stays under its session's role. `AGK_AGENT` holds one of `architect`, `architect-review`, `conductor`,
   `shadow`, `steward` (that role's guard) or `builder` (no role guard); any other value refuses every call with one
   line naming `AGK_AGENT`, never the value. When both name roles that differ, both guards run and a refusal ends
   `(roles: agent <a>, AGK_AGENT <b>)` (`Q-B37-1`). On a laptop an `agent_type` decides alone, as today.
2. **The project.** `AGK_PROJECT`, when set, is the project; it must be a git clone holding `agk.toml`, else every call
   is refused naming `AGK_PROJECT`. Otherwise the git top level of the folder, as today. Under
   `CLAUDE_CODE_REMOTE=true`, a folder that is no git repository and holds no `agk.toml` is a workspace: its one child
   clone holding `agk.toml` is the project; with none or several, a session that holds any role (the builder too,
   brief answers 6 and 8) is refused naming `AGK_PROJECT`, and a session with no role goes on unguarded by the
   project, as outside a project today. Under `CLAUDE_CODE_REMOTE=true` a session with a role whose folder's project
   holds no `agk.toml` is refused the same way, so a builder outside its project never loses the data and relay
   guards. On a laptop there is no workspace search, so the plugin's steward in an empty folder is unchanged
   (SPEC-0066 rule 4).
3. **Every guard from the plugin in the cloud.** Under `CLAUDE_CODE_REMOTE=true`, in an AGK project, the data guard,
   the relay guard, the large-read nudge, the stop check, the safety floor of ADR-0919 and the role guard of a bare
   project agent name all run from the plugin's copy, whatever `[kit] layout` says, since the cloud loads no project
   settings. A runtime that also loads them refuses a call twice, never allows one that either copy refuses.
4. **The canary.** A Bash or PowerShell command any part of which starts with `agk-guard-canary` is refused in every
   session with `guard active: <roles or none>, project <path or none>`. The three runtime templates run it right
   after the clone, before any other step; `command not found`, a run or another role ends the job with that one line
   and nothing posted (the conductor's step 4 is this check; a laptop keeps the guide's by-hand check). The steward's
   role file says the same for a cloud steward.
5. **Settings not read.** `execution`, `review_mode`, `pr_mode`, `[flow]`, `[autopilot]`, `paused` and
   `[personal] forge` are not read by the hook; a cloud session in personal mode is guarded the same way.
6. **The cloud job's clone and update** (`Q-2490-1` A, the owner's answer of 2026-12-12). `conductor_guard.py` (path
   class `.claude/`) allows exactly four more commands, each alone: `git clone [-q] [--depth <n>]
   https://github.com/<origin>[.git] <folder>` with <origin> the project's origin repository and <folder> a new
   absolute path outside the project; `git fetch -q origin`; `git checkout -q --detach origin/<default branch>` (the
   project's `default_branch`) in a clone of that origin; and `cd <folder>` into such a clone. The checkout and the
   `cd` are refused in the project folder and any folder inside it, and in a clone that would run code of its own: a
   `.git/hooks` file not ending `.sample`, a `.git/commondir`, a non-empty `.git/info/attributes`, or a git config
   with any key or section outside the allow-list of what `git clone` writes: `core.repositoryformatversion`,
   `core.filemode`, `core.bare`, `core.logallrefupdates`, `core.ignorecase`, `core.precomposeunicode`,
   `remote.origin.url`, `remote.origin.fetch`, `branch.<default branch>.remote` and `branch.<default branch>.merge`
   (the conductor's fix lists on 97514f44 and 484673a8; a filter, `uploadpack`, `insteadOf` or `sshCommand` would
   run a command on the checkout or the fetch). Every other clone,
   checkout, `pull`, `git -C` or `cd` form stays refused. `conductor.txt` and `launcher.txt` run them as separate
   commands before the canary.
7. `agk.toml`: `kit/templates/runtime/conductor.txt` and `launcher.txt` get `[[testing.map]]` entries naming
   `tests/kit/test_runtime_templates.py`.
8. SPEC-0066 rule 5 and the reading of `Q-S0066-5` change by amendment 326, applied word for word.

## Consequences

A cloud role job is guarded exactly as on a laptop once its environment sets `AGK_AGENT` (and `AGK_PROJECT` for a
workspace of several clones), and proves it in one call. Until the owner binds each cloud task to such an environment
(`Q-B37-3`, brief B), every cloud job stops at the canary, as the conductor's jobs stop at step 4 today: nothing is
weakened in between. A cloud conductor's subagents run under the conductor's guard as well as their own.

## Residual

- 2026-12-12 (verify): that a cloud environment's variables reach the plugin hook's process, and whether the plugin's
  `"agent"` key applies to a cloud task's main session; this build's cloud session had no AGK plugin enabled, so a run
  with the plugin and the variables set confirms both (due 2027-01-31).
- 2026-12-12: the brief's search of the workspace by the origin the task names is not built, since the hook cannot read
  which repository a task names; a workspace of several AGK clones needs `AGK_PROJECT` (due 2027-01-31).
