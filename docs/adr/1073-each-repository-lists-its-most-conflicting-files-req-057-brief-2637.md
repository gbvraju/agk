# ADR-1073: Each repository lists its most-conflicting files (REQ-057)

- Status: Proposed
- Date: 2026-12-26
- Deciders: maintainers (brief #2637, filed on the owner's word of 2026-12-26T05:16Z: "yeah, fild by investigating the
  other most conflict files")
- Related: brief #2637, ADR-0084, ADR-0495 (brief #1163), ADR-0775, ADR-1018, ADR-1054 (brief #2589), SPEC-0050 rule 3,
  plan #661
- Requirements: REQ-057

Protected classes: `scripts/agk/`, `tests/kit/`, `kit/` (the manifest line), `docs/`, `config/` (its signal row)

## Context

Every new ADR appends one `[[signal]]` row to `config/signals.toml` (ADR-1018). Replaying the merge commits of the
`claude/` branches of the last 26 days with `git merge-tree` gives 65 conflicted merges out of 128, 60 of them in that
file, and #2636 waited about 7.5 hours on one. No command showed a repository, AGK's own or a project's, which of its
files conflict, so a union line was chosen without a measure.

The brief also asked for `config/signals.toml merge=union` in `.gitattributes` and the file in `[flow] shared_indexes`.
The builder's fixture shows that git's union merge drops the shared `[[signal]]` line of two appended rows and leaves one
table with every key twice, which `tomllib` refuses, while `git merge-tree` reports the merge clean: the reason ADR-1054
kept the file out of `.gitattributes`. The maintainers answered Q-2637-1 A on 2026-12-26: this change ships the conflict
list only, the signals file keeps ADR-1054's handling, and brief #2646 carries the remedy.

## Decision

1. **The command.** `python3 scripts/agk/conflict_files.py [--days N] [--prefix P]` replays each merge commit of the
   last N days (30 by default) that a session branch reaches (local and `origin` branches starting P, `claude/` by
   default) with `git merge-tree --write-tree --name-only` on its first two parents. It prints
   `conflict_files: <m> merges in <N> days, <c> conflicted, <u> unknown`, then `<count> <path> unioned: yes|no shared
   index: yes|no` per conflicting file, most first, then by path. `unioned` is the file's `merge` attribute as
   `git check-attr` reads it now; `shared index` is whether `[flow] shared_indexes` lists it.
2. **Edge cases.** No merge prints `no merges in N days`. A replay that fails is counted as unknown, with a line
   `<u> unknown (the replay failed)`, never dropped. A bad option or a day count below 1 exits 2 with the usage line; an
   invalid `[flow] shared_indexes` exits 1 naming the setting.
3. **Every repository.** The script is installed (`kit/manifest.json`) and read-only: it writes nothing, posts nothing
   and makes no network call. The project template's `.gitattributes` is unchanged.

No setting is added or changed.

## Consequences

A project, and AGK itself, can see its own conflict list before it chooses a union line or a shared index. The replay
uses the attributes of the working tree, so it shows what would conflict now, not what conflicted then.

## Alternatives

- Count the conflicts from the `conflict needs a person` comments: rejected, it misses the conflicts a builder resolved.
- Read GitHub's mergeable state: rejected, a network call, and it ignores `.gitattributes`.

## Residual

- Two appended rows of `config/signals.toml` still conflict: Q-2637-1 was answered A on 2026-12-26, so the file keeps
  ADR-1054's handling (the builder merges the default branch and keeps both rows) until brief #2646 brings the remedy.
