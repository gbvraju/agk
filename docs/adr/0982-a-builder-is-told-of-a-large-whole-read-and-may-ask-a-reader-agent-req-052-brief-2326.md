# ADR-0982: A builder is told of a large whole read and may ask a read-only reader agent (REQ-052)

- Status: Proposed
- Date: 2026-12-09
- Deciders: maintainers (the owner's word on brief #2326, 2026-12-06T12:18Z: "Yes, file the large reads brief with amendment 296"; the owner's Decision on the brief, 2026-12-09T05:09Z)
- Related: brief #2326, SPEC-0045 rules 1, 2, 3 and 6, amendment 296, ADR-0962, ADR-0874, ADR-0289, ADR-0612, plan #661
- Requirements: REQ-052

Protected classes: `scripts/agk/`, `tests/kit/`, `.claude/`, `agk.toml`, `kit/`, `config/`, `.claude-plugin/`

## Context

Build (a) of brief #2326 (ADR-0962, #2341) made each builder `Report:` carry a `Reads:` line: how much of its cache
reads come from files read whole over 350 lines. Brief #2326 reserved ADR-0962 for both builds, but ADR-0962 is now
accepted by a recorded `Final:` line, and `check_adrs.py` lets an accepted ADR change only its Status line, so build (b)
records its decisions here, at the next free number. The owner's Decision on the brief (2026-12-09T05:09Z) replaces
answer 3's week gate: build (b) lands now with the nudge off, and it is switched on only when a week of `Reads:`
figures shows a median at or above 15 percent (Q-1).

## Decision

1. **The setting (amendment 296).** `config.model_reader` reads `[models] reader = { nudge, lines }` with its defaults
   (`nudge = false`, `lines = 350`). Another key, a `nudge` that is not a boolean or a `lines` that is not a whole
   number from 100 to 20000 is refused by it and by `config.model_settings`, naming `setting: models.reader`, never
   the value. The kit's `agk.toml` and templates carry no `reader` key (Q-3). The proposed rule text is in
   `docs/runs/proposed-spec-amendments-296.md`.
2. **The reader agent.** `.claude/agents/reader.md`, installed (`kit/manifest.json`) and in the plugin
   (`.claude-plugin/plugin.json`), is read-only (`Read`, `Grep`, `Glob`), names no model (SPEC-0045 rule 3) and
   answers one question about named files in short bullets, each citing `path:line`. A builder calls it with the
   `Agent` tool on the model `AGK_MODEL_FAST` names: `launch.py` sets it from `[models.names] fast` and leaves it
   unset otherwise, so the reader runs on the builder's own model and saves only the context held (Q-2).
3. **The nudge, never a block.** `.claude/hooks/read_nudge.py` (standard library, no network) is registered after
   `data_guard.py` for `Read`, `Bash` and `PowerShell`, with no `onFailure` block; `plugin_hooks.py` runs it last, in
   process, for a project that does not register it itself. Only with `nudge = true`, only for `AGK_KIND` `build`,
   `small` or `mechanical`, and only for a whole read (a `Read` with no `offset` and no `limit`, or a print in the
   forms `usage.py --reads` counts) of a file of more than `lines` lines, it adds the context line `large read (<n>
   lines): ask the reader agent, or read only the lines you will change`. It never sets a permission decision, so it
   neither denies nor skips a prompt; input, a setting or a file it cannot read adds nothing. Reviews, design work,
   the conductor, the architect, the steward and a person (`AGK_KIND` unset) hear nothing (SPEC-0045 rules 1 and 6).
4. **The builder's text.** `.claude/agents/builder.md` says, within its rule budget, to ask the `reader` agent or read
   only the lines it changes, and always the exact lines before an edit; `kit/templates/runtime/builder.txt` names
   the `Reads:` line of the `Report:` (Q-2326-1).
5. **The rule budget.** The reader's page adds 89 words and no rule line, so `config/rule-budget.txt` gains its line
   and the ceiling of `tests/kit/test_rule_budget.py` rises from 14795 to 14884 words; `reader` joins `ONE_PAGE`.
   ADR-0874 decision 2 makes a rise the owner's.

## Consequences

With the nudge off, which is every project's state until it sets `nudge = true`, nothing a session sees changes; the
reader agent is there to call. `[caps]` and `[guard]` are unchanged: a delegated read's tokens count in the builder's
`Usage` through `--helpers`, and the data guard judges every read first. Nothing in CI, the conductor, the merger or
personal mode reads the setting.

## Residual

- 2026-12-09: that a PreToolUse hook's `additionalContext` reaches the model without a permission decision, and that
  hooks fire inside a subagent, are runtime facts not read from its documentation here `(verify)`; a runtime that
  drops the line loses only the nudge.
- 2026-12-09: the nudge counts a file's lines on disk, while `usage.py --reads` counts the lines a read returned; a
  `head` or `tail` with no count is nudged by the file's size, as answer 1 counts it as a whole print.
