# ADR-0919: A clean project keeps the kit's safety floor in every session (REQ-078)

- Status: Proposed
- Date: 2026-11-30
- Deciders: maintainers (the owner's word on brief #2218, 2026-11-29T22:45:33Z: "Yes")
- Related: brief #2218, ADR-0612, brief #1454, SPEC-0071 rules 2, 4 and 5
- Requirements: REQ-078

Protected classes: `.claude/`, `scripts/agk/`, `kit/`, `tests/kit/`, `tests/kit_dev/`

## Context

An installed project gets the kit's deny list (`git push --force`, `git reset --hard`, `gh pr merge` and the rest) from
its own `.claude/settings.json`; a clean project (`[kit] layout = "plugin"`) has no such file. ADR-0612 decision 4 puts
the plugin's permission rules in the uncommitted `.claude/settings.local.json`, but only `upgrade.py --clean-repo`
wrote it, never `init.py --layout plugin`, and a builder's worktree never has an uncommitted file. The plugin's hook ran
the data guard and a guarded role's guard, so with no agent, or as `agk:builder`, a force push, a history reset and a
direct merge passed it (exit 0, measured in a scratch clean project, 2026-11-30).

## Decision

1. In a clean project `plugin_hooks.py pre` refuses a Bash or PowerShell command any part of which (split at `&&`,
   `||`, `;`, `|`, `&` and new lines, spaces collapsed) matches a `Bash(...)` entry of the deny list of the plugin's own
   `.claude/settings.json`, read from the plugin and never from a copy (`:*` a prefix, `*` any text). It does so for
   every session, with or without an agent, before any guard runs. The refusal names the class (`git history`,
   `direct merge`, else `deny list`) and the path class `.claude/`, never the command. The conductor's
   `merge_cleared.py` matches no deny entry, so it passes with no exception in the hook (an exception by name would let
   `gh pr merge 3 # merge_cleared.py` through); a test runs each allow entry of the settings through the floor. An
   `agk.toml` or a plugin settings file that cannot be read fails closed with the fixed `DENY` line for these two tools.
2. An installed project, the kit's own tree and a project with no `agk.toml` keep their own `.claude/settings.json`:
   the hook adds no floor there, so nothing runs twice.
3. `local_rules` moves from `upgrade.py` to `common.py` (one form, ADR-0612 decision 4); `init.py --layout plugin`
   writes `.claude/settings.local.json` from it after the install, keeping a person's own file as the migration does,
   and a dry run writes nothing. `init.py` keeps its no-process imports.
4. Both launch adapters (`start-session-local.sh`, `start-session-windows.ps1`) copy the main folder's
   `.claude/settings.local.json` into the builder's worktree when there is one, and name it in the worktree's exclude
   file so a reused worktree stays clean.
5. A test runs a sample of each `Bash(...)` deny entry through the hook for a clean fixture, so a new deny rule holds in
   both layouts from one list. No setting is added; `[flow] auto_merge` keeps `merge_cleared.py` the one merge path.
6. Path classes changed: `.claude/` (`hooks/plugin_hooks.py`), `scripts/agk/` (`init.py`, `common.py`, `upgrade.py`),
   `kit/` (`templates/start-session-local.sh`, `templates/start-session-windows.ps1`), `tests/kit/`
   (`test_plugin_hooks.py`, `test_autopilot_adapters.py`), `tests/kit_dev/` (`test_init.py`). No workflow, label,
   ruleset or required-check change.

## Consequences

A fresh clean project refuses a force push or a direct merge in every session, whether or not a builder reads the
uncommitted file (`Q-2218-1`). A deny entry other than `Bash(...)` (the `Read(...)` and `mcp__...` entries) is not
checked by this floor: the data guard holds the secret reads, and the MCP tools are outside the plugin hook's matcher.

## Alternatives

- Keep the floor only in `.claude/settings.local.json`: not taken; a worktree never has it (the brief's evidence).
- A second deny list in the hook: not taken; one list in `.claude/settings.json` keeps both layouts equal.

## Residual

- 2026-11-30: the MCP deny entries of a clean project rest on the runtime reading `.claude/settings.local.json`
  (`Q-2218-1`, verify).
