# ADR-0962: A builder's report measures its large whole-file reads (REQ-052)

- Status: Proposed
- Date: 2026-12-07
- Deciders: maintainers (the owner's word on brief #2326, 2026-12-06T12:18Z: "Yes, file the large reads brief with amendment 296")
- Related: brief #2326, SPEC-0045, amendment 296, ADR-0874, ADR-0289, ADR-0419, ADR-0835, ADR-0121, plan #661
- Requirements: REQ-052

Protected classes: `scripts/agk/`, `tests/kit/`, `.claude/`, `agk.toml`; build (b) adds `kit/`, `config/` and
`.claude-plugin/`

## Context

A builder's tokens are mostly carried context: builder #2314 reported 9,890,894 tokens, 98.5 percent of them cache reads.
A file read whole stays in context and is read again from cache on every later turn, and 378 tracked files are over 350
lines, but nothing records how often a builder reads one whole or what that costs. Build (b) of brief #2326 (a read-only
reader agent and a nudge) is built only if a week of figures shows the share is high (brief #2326 answer 3), so the
figure comes first. This is build (a); it changes no rule of SPEC-0045.

## Decision

1. `usage.py --reads` prints one line from the transcripts `usage.py` already finds (with `--since` and `--helpers` as
   today): `Reads: <n> large of <m>; carried <t> tokens (<p>% of usage)`. `<m>` counts the file reads of the span: a
   `Read` call, or a Bash or PowerShell command that prints a file whole (`cat`, `type`, `Get-Content`, `gc`, `head`,
   `tail` with no count, and no pipe, redirect or here-document in the command). `<n>` counts those with no `offset` and
   no `limit` whose result is over `LARGE_LINES = 350` lines, a fixed measure so every project's figures compare. `<t>`
   sums each large read's result tokens (characters divided by 4) times the distinct assistant turns after its result in
   its own transcript, so a helper's reads count in the helper's span. `<p>` is `<t>` over the span's cache reads, to one
   decimal. With no figure it prints `Reads: not shown (<class>)` with the classes of `usage.py`, never 0. A line that is
   not JSON and a result with no text (an image) are skipped. It reads a tool call's name, id, `offset`, `limit` and
   `command` and its result's size, prints no transcript text, writes nothing, posts nothing and makes no network call.
2. The `Reads:` line is the second line of a builder's `Report:`; the first line is unchanged, so `metrics.REPORT_USAGE`
   and `usage_of` read it as today. `.claude/agents/builder.md` says so in its existing bullet on report lines, within its
   rule budget; session rule 17 is unchanged.
3. `metrics.reads_of(comments, login)` returns the share of each `Report:` comment that carries a `Usage:` figure, `None`
   for one without a `Reads:` line (`not-reported`, never 0). `metrics.py --usage-by-kind FACTS --reads` adds, under each
   kind with merged pull requests, `reads: <kind> <n> reports, median <p>%, top <p>% (<k> not-reported)`, reading each
   pull request's comments with one GET; without `--reads` its output is byte for byte as before.

## Decision of build (b)

The owner's Decision on brief #2326 (2026-12-09T05:09Z) replaces answer 3's week gate: build (b) is built now with the
nudge off, and is switched on only when a week of build (a)'s `Reads:` figures shows a median at or above 15 percent
(Q-1). Amendment 296 (`docs/runs/proposed-spec-amendments-296.md`) proposes SPEC-0045 rule 2's text.

4. `.claude/agents/reader.md` (installed and in the plugin) is read-only (`Read`, `Grep`, `Glob`), names no model
   (SPEC-0045 rule 3) and answers one question about named files in short bullets, each citing `path:line`. A builder
   calls it with the `Agent` tool on the model `AGK_MODEL_FAST` names: `launch.py` sets it from `[models.names] fast`
   and leaves it unset otherwise, so the reader runs on the builder's own model (Q-2).
5. `.claude/hooks/read_nudge.py` (standard library, no network) is registered after `data_guard.py` for `Read`, `Bash`
   and `PowerShell` with no `onFailure` block, and `plugin_hooks.py` runs it last in a clean project, in process. Only
   with `[models] reader = { nudge = true }`, only for `AGK_KIND` `build`, `small` or `mechanical`, and only for a
   whole read (a `Read` with no `offset` and no `limit`, or a print of `usage.py --reads`'s forms) of a file of more
   than `lines` lines, it adds the context line `large read (<n> lines): ask the reader agent, or read only the lines
   you will change`. It never sets a permission decision, so it neither denies nor skips a prompt, and it fails open.
   `.claude/agents/builder.md` says to read the exact lines before an edit; `kit/templates/runtime/builder.txt` names
   the `Reads:` line (Q-2326-1).
6. `config.model_reader` reads `[models] reader` with its defaults (`nudge = false`, `lines = 350`); another key, a
   `nudge` that is not a boolean or a `lines` that is not a whole number from 100 to 20000 is refused by it and by
   `config.model_settings`, naming `setting: models.reader`, never the value. The kit's `agk.toml` and templates carry
   no `reader` key (Q-3).
7. The reader's page adds 89 words and no rule line, so the rule budget's ceiling in `tests/kit/test_rule_budget.py`
   rises from 14795 to 14884 words (ADR-0874 decision 2: a rise is the owner's), and `reader` joins `ONE_PAGE`.

## Consequences

Each builder report shows how much of its context comes from large whole reads, and the weekly line per kind gives the
gate of brief #2326 answer 3 its figure. No setting is added, no check refuses a report, and nothing in CI, the conductor,
the merger or personal mode reads the new line.

## Residual

- 2026-12-07: the carried figure is an estimate (characters / 4, and a read is assumed held until the transcript ends,
  though the runtime may compact it away); the share can therefore pass 100 percent. It is a gate signal, not a bill.
- 2026-12-07: `kit/templates/runtime/builder.txt` (path class `kit/`, not named for build (a)) still names only the
  `Usage:` line; the role file carries the new line until build (b) or a follow-up adds it there (Q-2326-1). Build (b)
  adds it (2026-12-09).
- 2026-12-09: that a PreToolUse hook's `additionalContext` reaches the model, and that hooks fire inside a subagent,
  are runtime facts not read from its documentation here `(verify)`; a runtime that drops the line loses only the nudge.
