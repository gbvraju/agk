# ADR-1030: An unattended conductor on a laptop never stops for a permission prompt

- Status: Proposed
- Date: 2026-12-17
- Deciders: maintainers (brief #2525, filed on the owner's word in the steward chat, 2026-12-15T12:41Z)
- Related: ADR-0612, ADR-1018, brief #2218, brief #1410, brief #2525, SPEC-0064 rules 5 and 11, plan #661
- Requirements: REQ-071

Protected classes: `.claude/`, `scripts/agk/`, `tests/kit/`, `config/`, `docs/`

## Context

From 14 Dec evening to 15 Dec 17:35 IST no conductor on the owner's Windows laptop posted a verdict. A `claude -p`
conductor stopped three times: a `.claude/settings.local.json` with one stray character after its last brace loaded
none of its rules and was copied into every worktree; the pause check of session rule 33 had no allow rule; and the
`Write` of each comment body into the scratch folder had none either. The conductor's guard allowed both; only the
permission rules were missing. A post of a body file never written got the generic "not on the conductor's list".

## Decision

1. **The pause check.** `.claude/settings.json` allows
   `Bash(gh api -H "Accept: application/vnd.github.raw" repos/*/contents/agk.toml)` (verify: a `*` inside a Bash
   rule). The conductor's guard is unchanged and still allows only the GET.
2. **The scratch folder.** `common.scratch_rules()` gives the `Edit(...)` and `Write(...)` allow rules of
   `<temp folder>/agk-*/**`, the temp folder read with `os.path.realpath(tempfile.gettempdir())`, as the guard reads
   it, in Claude Code's absolute form `//<path>` (a Windows drive as `//c/...`, verify) (Q-2525-1).
   `common.merge_scratch_rules` adds the missing ones to the checkout's `.claude/settings.local.json`, keeping every
   other key and rule, with a trailing newline, through a temporary file and a replace; it prints
   `local rules: added <n> (scratch folder)` or `local rules: present`. `launch.py role` runs it before the adapter
   (its line on stderr, so the one `started`/`stuck` line on stdout is unchanged) and `autopilot.py on` before its
   checks. The guard still refuses a write outside a scratch directory.
3. **A file that does not load.** `common.settings_problems` reads `.claude/settings.json` and
   `.claude/settings.local.json`; `autopilot.py`'s machine checks print
   `warn: <file> does not load: line <l> column <c> (setting: <file>)` for each, or `ok: the settings files load`.
   A link, a folder, bad bytes, a value that is not an object or an `allow` that is not a list is named the same way.
   The merge writes nothing to such a file and repairs nothing (Q-2525-2); the start goes ahead. A write that fails
   (a read-only folder, a full disk, a file held open) removes its temporary file and prints
   `warn: .claude/settings.local.json cannot be written (setting: .claude/settings.local.json)`; the start goes ahead. An absent or empty
   file, a file with no `permissions` key and a file with a BOM get the rules.
4. **A missing body file.** In `conductor_guard.decide`, a `POST` whose `-F body=@<path>` is absolute and inside a
   scratch directory but no regular file gets `conductor guard rule 6: the comment's body file does not exist; write it
   with the Write tool first`, naming no path. Every other refusal stays as it was.
5. **Settings.** `execution` local or hosted, `[personal] forge = "files"` (the sidecar's own file) and
   `[kit] layout = "plugin"` (the rules `local_rules` wrote are kept) all get the same merge; `paused = true`: the
   supervisor starts nothing, so nothing is written. No new setting.
6. **The class stays closed.** A test reads the lease take and the pause check that `.claude/agents/conductor.md`
   names first and asserts each matches an allow rule of `.claude/settings.json`.
7. **Tests changed by this decision.** `tests/kit/test_autopilot_settings.py`: its test that `autopilot.py on` edits
   no tracked file gives its project the `.gitignore` line every kit project has, since `on` now writes the
   uncommitted `.claude/settings.local.json` (ADR-0612 decision 4). New cases there and in
   `tests/kit/test_conductor_guard.py`. `config/signals.toml` gains the row of ADR-1018.

## Consequences

An unattended conductor on a laptop reaches its first verdict. A customer project gets decisions 1, 3 and 4 with
`/agk:upgrade` and decision 2 at its next start. Cloud sessions run in their own permission mode and are unaffected.

## Residual

- 2026-12-17: the `*` of decision 1 matches any text in Claude Code (verify); the guard keeps a conductor to the GET, and
  the project's deny rules refuse `PUT`, as for the other `gh api repos/*` rules of a builder.
- 2026-12-17: `launch.py`'s builder starts (`start_with`) do not merge; a builder's own runtime asks as before.
