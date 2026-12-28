# ADR-1080: A builder's drafts of any name are moved aside before its start (REQ-057)

- Status: Proposed
- Date: 2026-12-28
- Deciders: maintainers (brief #2657, filed on the owner's word of 2026-12-28T12:18Z: "yes")
- Related: brief #2657, brief #2655, brief #2628 (ADR-1070), SPEC-0064 rule 4, SPEC-0050 rule 3, plan #661
- Amends: ADR-1070 (decision 1)
- Requirements: REQ-057

Protected classes: `scripts/agk/`, `tests/kit/`, `docs/`, `config/` (its signal row)

## Context

ADR-1070 moves a builder's own draft files out of its reused folder before a start, when they are the folder's only
changes. Its list named each draft with a dash and a suffix (`.pr-report-*.md`). On 2026-12-28 the folder of builder-b
held `.pr-body-live.md` and `.pr-report.md`; the second matched no entry, so nothing moved, the adapter refused the
folder, and the start of brief #2655 failed at 11:29 and 11:38 UTC until a person moved the files by hand (root cause
`leftover-names-fixed`).

## Decision

1. **Any draft name.** `LEFTOVERS` in `scripts/agk/launch.py` is `.pr-*.md`, `.pr-*.txt`, `.report*.md`, `.question*.md`
   and `.summary*.md`. This replaces the list of decision 1 of ADR-1070; the move, its folder, its message and both
   callers (`launch.start_with` and the watchdog's restart) are unchanged.
2. **The refusal is unchanged.** Only untracked files at the folder's top level count. A tracked file of such a name, a
   file in a sub-folder or any other change moves nothing, and the adapter refuses as before. `.prettierrc` and `.pr` are
   not drafts.
3. **The class stays closed.** A test reads the builder's and the steward's agent files, the builder's runtime prompt and
   the session forms guide, and asserts that every draft name in them, and the names brief #2657 records from the
   steward's notes, match `LEFTOVERS`.

## Consequences

A start in a folder that holds only drafts goes on without a person. A person's own untracked file whose name fits the
list, such as `.pr-notes.md` or `.reporting.md` at the top of a builder's folder, is moved too; it is kept in the git
directory, never deleted, and the start prompt names the folder.

## Alternatives

- Add `.pr-report.md` alone: rejected, the next new name would refuse a start again.
- Move every untracked file: rejected, a person's work in the folder must still stop the start (brief #2628 answer 2).

## Residual

- 2026-12-28: measured by the next start in a reused folder that holds only drafts (expected: no failed adapter line).
