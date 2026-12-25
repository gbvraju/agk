# ADR-1070: A builder's own leftovers never hold its restart (REQ-057)

- Status: Proposed
- Date: 2026-12-25
- Deciders: maintainers (brief #2628, filed on the owner's word of 2026-12-25T09:20Z: "yes")
- Related: brief #2628, brief #1740 (ADR-0725), brief #1355 (ADR-0568), ADR-0622, ADR-0577, brief #2600, SPEC-0050
  rule 6, plan #661
- Requirements: REQ-057

Protected classes: `scripts/agk/`, `tests/kit/`, `docs/`, `config/` (its signal row)

## Context

On 2026-12-24 a merge put #2620 and #2622 in re-prove (`agk:conflict`). The same check refused new briefs' starts in
reused folders: on 2026-12-25 every builder folder but one held leftovers, and briefs #2615 to #2617, ready since
2026-12-23, were never started. ADR-0725 sends such a head back to its builder,
and `conductor.py watchdog` restarts it through the adapter. The POSIX adapter (`scripts/start-session-local.sh`)
reuses a builder's folder only when `git status --porcelain --untracked-files=all` is empty. A builder that ended had left
its own draft files there (`.pr-body-live.md`, `.report-<n>.md`), so every restart failed. `watch_builders` turned the
failure into `held (the adapter failed)`, shown only as a `NEEDS-YOU:` line of the sweep. Four builders were held and
the re-prove waited about 14 hours, until a person looked (root cause `restart-dirty-folder`).

## Decision

1. **The builder's own drafts move aside.** `LEFTOVERS` in `scripts/agk/launch.py`, which `scripts/agk/conductor.py`
   reads as its own `LEFTOVERS`, names the draft files the kit's builder writes at its folder's top level:
   `.pr-body-*.md`, `.pr-title-*.txt`, `.pr-report-*.md`, `.pr-summary-*.md`, `.report-*.md`, `.question-*.md`,
   `.summary-*.md`. Before any start in a reused builder folder, and only when those files are the folder's only
   changes, they move to a new folder `<git dir>/agk/leftovers/<session>/<UTC second>` (a second move in the same
   second gets `-2`, `-3`, ...): the watchdog moves them before it restarts an ended builder for its pull request, and
   `launch.start_with` before every adapter call, so a new brief's start in a reused folder (from the watchdog, the
   autopilot or `launch.py prompts --adapter`) gets the same move. The start prompt names that folder, so the next job
   can read its draft.
2. **The check is unchanged.** Any other change, tracked or untracked, moves nothing; the adapter refuses as before and
   the builder is held. A running builder is never touched. Both adapters (WSL 2 and Windows) get the same clean folder,
   since the move is in the watchdog.
3. **A held start is retried.** A hold for `the adapter failed` keeps when it failed and whether the folder was dirty.
   The next pass does not call the adapter while the folder still has changes; it starts the job at the first pass that
   finds the folder clean, and after a failure with a clean folder at most once per hour.
4. **The owner is told once.** When the next pass finds the hold still there, the watchdog prints one plain sentence,
   `watchdog: owner: builder <name> could not restart for pull request #<n> because its folder holds changes the kit
   did not make; once that folder is clean the next pass restarts it.`, once per hold. The `NEEDS-YOU:` line stays.
5. **The class stays closed.** A test reads the builder's agent, its runtime prompt, the start texts of `launch.py` and
   the builder command forms, and asserts that every draft file name they tell a builder to write is in `LEFTOVERS`.

No setting is added or changed: `[flow] auto_start`, `[flow] launch_adapter` and the autopilot mode keep their meaning.

## Consequences

A re-prove on the laptop restarts its builder within one pass, and a new brief starts in a reused folder that holds only
the last job's drafts. A builder's drafts are kept, never deleted, in the git
directory, where they are not tracked and grow by one small folder per restart. A person's own file in a builder's
folder still stops the restart, and the owner hears of it once.

## Alternatives

- Relax the adapter's clean-folder check, or add the draft names to `.gitignore`: rejected, the brief keeps the check
  unchanged, and an ignored file would be lost to `git clean` and hidden from a person.
- Delete the drafts: rejected, a draft body is the next job's starting point.
- Retry every pass: rejected, a dirty folder fails the same way each time.

## Residual

- 2026-12-25: measured by the next re-prove on the laptop (expected: its builder restarts within one pass, with no
  `held (the adapter failed)` line).
- The prompts do not yet name the draft files a builder writes; the test of decision 5 guards the names they add.
