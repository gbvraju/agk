# ADR-1052: A file a session writes is checked at the write, by the one-file checks its path needs (REQ-007)

- Status: Proposed
- Date: 2026-12-23
- Deciders: maintainers (brief #2584, filed on the owner's word of 2026-12-22T10:10Z: "Yes")
- Related: brief #2584, brief #1254, ADR-0531, plan #661
- Requirements: REQ-007

Protected classes: `.claude/`, `scripts/agk/`, `config/`, `tests/kit/`, `kit/` (the manifest entry and the line-ending
template of the new hook)

## Context

The per-file governance checks, `neutrality` and `licence-notice`, run only when a session stops (`stop_check.py`,
brief #1254, ADR-0531), at push (`prepush.py`) and in CI. A wording or header slip written early in a session shows up
only after every later write, or after a red CI run. Both checks walk every tracked file and take no single file.

## Decision

1. **A write hook.** `.claude/hooks/write_check.py` runs on `PostToolUse` for `Edit|Write|MultiEdit|NotebookEdit`. It
   reads the written path from `tool_input.file_path`, or `tool_input.notebook_path` for a notebook (verify: the field
   names of the hook input), and runs the one-file mode of each check in its `ONE_FILE` map with the hook's Python, in
   the checkout. A finding goes back to the session as `hookSpecificOutput.additionalContext` with exit code 0
   (verify: the PostToolUse feedback form), naming the check, the file and its path class, never a value.
2. **Two one-file modes.** `check_neutrality.py --file PATH` and `check_licence_notice.py --file PATH` apply the rules
   of the whole-tree runs to one file, tracked or not. A file the tree run does not read passes with no output. The
   project's `LICENSE-AGK` is a property of the tree and stays with the tree run.
3. **The setting.** `[flow] write_check` is `"on"` (the default) or `"off"`. Any other value, and `"off"` in solo review
   mode, is refused naming `setting: flow.write_check`, never the value; a refused value works as `"on"`.
   `stop_check`, `review_mode`, `execution` and `pr_mode` keep their meaning.
4. **Edge cases.** A path outside the checkout, a deleted file, a binary file, a file under `docs/adr/` and
   `config/neutrality.txt` are skipped with no output. The hook always exits 0, so it never blocks a tool call; each
   check runs under a 4-second timeout, so both stay within the hook's 10 seconds; it reads no network and keeps no
   cache.
5. **Installed.** The hook is a verbatim file of `kit/manifest.json` and is wired in `.claude/settings.json`, which
   installs it in a project; personal mode runs it in the sidecar's checkout, which holds the sidecar's lists. Hosted
   CI is unchanged.
6. **The class stays closed.** The hook names each check of `governance_map.ALWAYS` either in `ONE_FILE` or in
   `WHOLE_TREE` with the reason it reads more than one file; `tests/kit/test_write_check.py` fails when a check of
   `ALWAYS` is in neither, so a new per-file check gets its one-file mode.

## Consequences

A builder sees a listed word or a missing header at the write that made it. Every whole-tree check still runs at stop,
push and CI, so no gate moves. Each write costs two short child processes.

## Alternatives

- Run the whole `stop_check` selection after each write: rejected, the whole-tree checks read the diff and take seconds.
- Block the write: rejected, a `PostToolUse` hook runs after the tool, and the brief asks for feedback, not a gate.
- Cache the result per file: rejected by the brief; two writes run twice.

## Residual

- 2026-12-23: measured by the count of governance reds for `neutrality` or `licence-notice` on pull requests for 14
  days before and after the merge; no signal line counts it yet.
- The clean-project plugin layout (`.claude-plugin/plugin.json`, `plugin_hooks.py`) has no `PostToolUse` entry; the
  brief does not name it (Q-2584-2).
