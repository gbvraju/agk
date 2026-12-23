# ADR-1053: The steward's lessons and the review's repeated findings join the guard ladder, and the steward files each due row's guard brief (REQ-037)

- Status: Proposed
- Date: 2026-12-22
- Deciders: maintainers (brief #2585, filed on the owner's word of 2026-12-22T10:10Z: "Yes")
- Related: brief #2585, brief #645 (ADR-0309), brief #604 (ADR-0294), brief #2580 (ADR-1049), SPEC-0059 rule 12,
  SPEC-0030 rule 4, plan #661
- Requirements: REQ-037
- Amends: ADR-0309

Protected classes: `scripts/agk/`, `.claude/`, `docs/`, `agk.toml`, `config/`, `tests/kit/`

## Context

`lessons.py ladder` (ADR-0309) reads every `docs/runs/*-catches-*.md` and lists the rows due to climb, and never
promotes one: the conductor files the guard brief (ADR-0294). On 2026-12-22 it printed `due 5` (conductor rows 2, 7, 8,
9 and 11, each a `rule` that has stood 30 days) and no brief had been filed for them since 2026-11-13. The conductor
writes no project file, so a due row waits for a person no list reaches. The steward's lessons live only on its memory
issue (`steward.py start`: 29 lessons name no prevention), and a finding the review repeats on pull request after pull
request is counted nowhere (root cause `quiet-ladder`).

## Decision

1. **The steward log.** `docs/runs/steward-catches-1.md` is a catch log in the ladder's shape (`#`, `Date`, `Kind`,
   `What happened`, `Cost`, `Cause`, `Guard`), kinds `answer-wrong`, `list-wrong`, `missed-question` and
   `review-repeat`. It is seeded from the steward's `Lesson:` notes that name a cause, counts and timings only, each with
   the guard its `Prevent:` line names (`brief #<n>` is `pending #<n>`, a draft `pending (to be filed)`, a done check its
   file), else `lesson`. A lesson with no cause stays on the memory issue. In personal mode the log is the sidecar's
   `docs/runs/steward/`, which the ladder also reads.
2. **Repeated findings.** `lessons.py repeats --saved FILE` reads the comments `metrics.py --save-checklist` saved, no
   network. In each `Verdict: fix list` by a listed verdict author it reads the `Checklist:` section as
   `common.fix_items` bounds it (ADR-1049) and counts a name of `config/review-checklist.md` whose answer names a
   `fix item`, once per pull request. A newer verdict on the same head replaces an older one; a `Correction:` that names
   the head withdraws it. A name at or past `repeat_after` prints one ready row
   `review-repeat | <name> on <n> pull requests (<numbers>) | ... | lesson`, or `known` once the log holds it.
3. **The steward files the guard brief.** `lessons.py plan` lists the guard briefs to file today. With
   `[steward] ladder_auto_file = true`, each row due to climb and each new repeat row is written as a guard brief by the
   brief practice, with its row and one `Guard-row: <row>` line, and filed by `steward_owner.py file-brief --guard <row>`
   with the label `agk-brief`: at or below `auto_file` alone, above it only on the owner's word with its `Owner said`
   line, as SPEC-0059 rules 6 and 12 say. It is refused while an open brief carries the same `Guard-row:` line
   (`pending #<n>`), after 3 guard briefs made that UTC day whatever their state, when its `Priority:` is not the row's
   (1 when its cost is one hour or more, else 2), when the row is not due, in a paused project, and when it fails the
   brief check (the row then goes on the owner's list). A guard brief that changes a spec rule still needs the person's
   yes. The builder adds the row in that guard's pull request. With `false`, the default and the kit's templates, the
   rows go on the owner's list with the guard recommended.
4. **Settings.** `[steward] ladder_auto_file`: `true` or `false` (default). `[steward] repeat_after`: a whole number from
   2 to 10 (default 3) or `false`. Any other value is refused naming `setting: steward.ladder_auto_file` or
   `setting: steward.repeat_after`, never the value, and works as `false`; the rest of the `[steward]` table still reads.
   This repository's `agk.toml` sets `ladder_auto_file = true` (the owner's yes in brief #2585).
5. **Unchanged.** No row is promoted by a command; a `test` or `check` row is never due and a `workflow` guard stays the
   owner's (ADR-0309). No gate moves.
6. **The class stays closed.** `lessons.py quiet` fails, with `ladder_auto_file = true`, each row due for more than 7
   days (from 2026-12-22 at the earliest) whose guard cell holds no `pending #<n>`; the tests assert it on invented logs
   and that every log the ladder takes rows from has its Guard column.

## Consequences

A due row turns into a drafted guard brief within a day of the steward's start, at most 3 a day, each built, reviewed
and merged like any other brief once filed. At or below `[steward] auto_file` the steward files it alone; above it, only
on the owner's word, and `lessons.py plan` prints that row as `owner's word:`, counted apart from `file`. With
`auto_file` at 0, as in this repository, every guard brief (priority 1 or 2) waits for that word. The steward's lessons and the review's repeated findings are on the same ladder as the
conductor's. A row's `pending #<n>` reaches the default branch only when its guard's pull request merges, so `quiet` is
not run by the kit's suite on this repository's own logs (Q-2585-2).

## Alternatives

- A new tool that turns each kept correction into a rule every session reads (the outside idea, data only): rejected by
  the owner's "1", feed the existing ladder.
- Let the conductor file the guard briefs: rejected, it writes no project file and no list reaches a person.
- Count every checklist name a fix list answers: rejected, every verdict answers every question, so every name would
  repeat; only an answer that names a fix item is a finding (Q-2585-1).

## Residual

- 2026-12-22: measured by the `lessons.py ladder` count line (rows due, rows climbed per 30 days from the merge); no
  signal line counts it yet.
