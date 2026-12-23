# The guard ladder

How a lesson becomes a rule and a rule becomes a check, by evidence and never by memory (brief #645, ADR-0309 Proposed;
brief #2585, ADR-1053 Proposed).

## Where lessons live

A lesson is a row of a catch log, `docs/runs/<name>-catches-<n>.md`: a table under `## The catches` with at least the
columns `#`, `Date`, `Kind`, `Cause` and `Guard`, and optionally `Cost`. The conductor catch log
(`docs/runs/conductor-catches-1.md`, ADR-0294) is the first on the ladder. A project's own conductor keeps its logs in the
same shape, with its own rows. A log without a Guard column, as the architect catch logs are today, is named and not read.

The steward keeps its own log, `docs/runs/steward-catches-1.md` (brief #2585, ADR-1053), with the kinds `answer-wrong`
(an owner override), `list-wrong`, `missed-question` and `review-repeat`. A `Lesson:` note that names a cause becomes a
row, counts and timings only, with the guard its `Prevent:` line names (`brief #<n>` is `pending #<n>`, a draft is
`pending (to be filed)`), else `lesson`; a lesson with no cause stays on the memory issue. In personal mode the log is
the sidecar's `docs/runs/steward/steward-catches-1.md` and stays out of the product.

## The ladder

Weakest first. A row's level is the strongest guard it holds.

| Level | Written in the Guard cell | Holds when |
| --- | --- | --- |
| `lesson` | `lesson`, `pending #<n>` or `pending (to be filed)` | nothing yet: it may be followed or not |
| `rule` | `` rule `<path>` `` | a line of that agent or guide file cites the row as `(row <n>)` |
| `test` | `` test `<path>` `` | a test fails the case |
| `check` | `` check `<path>` `` | a governance check or a command refuses the case |
| `workflow` | `` workflow `<path>` `` | CI or a scheduled job enforces it (on the owner's hold list) |

A guard may carry a note in parentheses after it; several guards are separated by `; `, strongest first.

## When a row is due to climb

Decided from the logs alone:

- A `lesson` is due to become a `rule` when another row has the same kind and cause (compared without case, spacing or a
  final period), or when its cost is one hour or more (`N h` or `N min`; an unknown cost never is).
- A `rule` is due to become a `test` or a `check` when a row of the same kind and cause is dated after it, or when it has
  stood 30 days. The row's date stands for the day its rule line was added: the row and its line land in one change.
- A `test` or a `check` is never due: a check becomes a `workflow` only with the owner's yes.

A due row is never promoted automatically: the pass names it, and a guard brief builds the guard. The conductor files
one with the row inside it (ADR-0294); with `[steward] ladder_auto_file = true` the steward files it (below).

## Repeated review findings

`python3 scripts/agk/lessons.py repeats --saved FILE` reads the comments `metrics.py --save-checklist` saved (local mode:
the sidecar's records), no network. In each `Verdict: fix list` by a listed verdict author it reads the `Checklist:`
section, from that line to the first blank line, and counts a name of `config/review-checklist.md` whose answer names a
`fix item`, once per pull request. A newer verdict on the same head replaces an older one; a `Correction:` that names
the head withdraws it. A name found on `[steward] repeat_after` pull requests or more (default 3) prints one ready row
`| <n> | <date> | review-repeat | <name> on <k> pull requests (<numbers>) | (unknown) | the review finds <name> again |
lesson |`, or `known <name>: <row>` once the log holds it.

## Filing the guard briefs

At each start the steward runs `metrics.py --save-checklist`, then `lessons.py repeats --saved FILE` and
`lessons.py plan --saved FILE` on the file it saved, and puts each `owner list:` line and each guard brief not filed on
its owner list. With `[steward] ladder_auto_file = true`
each row due to climb and each new repeat row prints `file <row> priority <p> guard <level>`: priority 1 when the row's
cost is one hour or more, else 2. A row whose priority is above `[steward] auto_file` prints `owner's word: <row>
priority <p> guard <level>` in its place: the steward drafts that brief and files it only on the owner's word. The two
kinds together are at most 3 a day (`later` for the rest), and the count line counts each apart (`file <n>; owner's
word <n>; later <n>; owner <n>; pending <n>`). With `auto_file` at 0, the default, every guard brief waits for the
owner's word, since every guard brief is priority 1 or 2. The steward writes each guard brief by the
brief practice, with the row inside it and one line `Guard-row: <row>` (`review-repeat:<name>` for a repeat), and files
it with `steward_owner.py file-brief --guard <row> [--saved FILE]`: at or below `[steward] auto_file` alone, above it
only on the owner's word (`--said FILE --at TIME`, which adds its `Owner said` line), as SPEC-0059 rules 6 and 12 say.
It refuses the brief while an open brief carries the same `Guard-row:` line (`pending #<n>`), after 3 guard briefs made
that UTC day, open or closed, when its priority is not the row's, when the row is not due, in a paused project, or when
it fails the brief check (then the row goes on the owner's list). The builder adds or updates the row in that guard's
pull request. With `false`, the default and the kit's templates, `plan` prints `owner list: <row> recommend <level>`
and nothing is filed.
A `test` or `check` row is never due, and a `workflow` guard stays the owner's (ADR-0309). In personal mode the guard
brief is printed for the developer to file.

| Setting | Values | Default |
| --- | --- | --- |
| `[steward] ladder_auto_file` | `true` or `false` | `false` |
| `[steward] repeat_after` | a whole number from 2 to 10, or `false` (no repeats listed) | `3` |

Any other value is refused naming `setting: steward.ladder_auto_file` or `setting: steward.repeat_after`, never the
value, and works as `false`.

`python3 scripts/agk/lessons.py quiet` keeps the class closed: with `ladder_auto_file = true`, each row due for more than
7 days (from 2026-12-22 at the earliest) whose guard cell holds no `pending #<n>` prints `quiet <row>` and exits 1.

## The pass

`python3 scripts/agk/lessons.py ladder [--root DIR] [--today YYYY-MM-DD]` reads the logs and the files their guards name,
and prints every row with its level, every row due to climb and the rule it meets (`due`), every row whose date the rules
cannot read (`undecided`), every guard whose file is missing or has no line citing the row (`missing`), every malformed
guard (`malformed`), every log not on the ladder, and one count line. It reads files only. It exits 1 on a `missing` or a
`malformed` line and 0 otherwise: the due list never blocks. The kit's suite runs it on this repository's own logs.

Running it weekly is a follow-up: carrying the due list in the drift audit needs a change of SPEC-0004.
