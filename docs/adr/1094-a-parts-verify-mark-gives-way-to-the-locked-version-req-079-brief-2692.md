# ADR-1094: A part's (verify) mark gives way to the locked version (REQ-079)

- Status: Proposed
- Date: 2026-12-31
- Deciders: maintainers (brief #2692, filed on the owner's word of 2026-12-31T13:14Z: "yes"; Q-2692-1 answered "A" on
  2026-12-31T15:56Z)
- Related: brief #2692, SPEC-0072, SPEC-0021, ADR-0667, ADR-0672, ADR-1093, plan #661
- Requirements: REQ-079, REQ-076

Protected classes: `scripts/agk/`, `scripts/agk/gates/`, `skills/`, `tests/kit/`, `config/`

## Context

The stack skill marks each chosen part `(verify)`, since its version was only read that day. The foundation's lock then
settles the version, but no step removed the mark or reported it: `pins` drops it when it reads. Eight of nine
architecture reviews of the eval of 2026-12-31 deducted for marks that stood after the lock had checked the versions.

Removing the mark was also refused: `check_adrs.py` lets an Accepted ADR change only its Status line. The owner answered
Q-2692-1 with A: a line of an Accepted stack record may lose the mark, and nothing else of it may change.

## Decision

1. **The foundation is told.** `plan_intake.py` adds one item to the `Kind: foundation` brief: in the pull request that
   commits the lock, remove the mark in the stack record and replace it with the locked version in `docs/parts.md`. The
   stack skill says the mark lasts until that pull request.
2. **A mark left behind warns.** `pins.notes` prints one line per path class (`docs/adr/`, `docs/parts.md`) while a part a
   lock pins is still marked. It names no part and no version, and holds nothing. A part no lock pins, a runtime, an
   option not chosen and a project with no lock print none.
3. **In the parts record only the cells a lock settles count**: the part, its version and its licence, the three facts the
   stack skill marks. A mark on a health or an alternative cell is another fact, which no lock can check.
4. **`pins.py locked`** prints `<part> <version>` for each such part, so the builder copies the versions.
5. **The check of Accepted ADRs is changed, not weakened by silence (principle 11).** In `docs/adr/<n>-stack-options.md`
   alone, `check_adrs.py` accepts a line whose only change is one or more removed `(verify)` marks. A changed name,
   version or licence, an added, moved or deleted line, an added or moved mark and a changed line ending are refused as
   before. The versions stay true because `pins` fails a part whose version differs from the lock's.
6. **Such an edit covers no protected change.** `check_protected_changes.py` took any edit of an ADR beyond its Status line
   as the change's own ADR. The stack record names `agk.toml` and `config/` as its classes, so removing a mark would have
   covered a change of them. Both checks now read one function, `check_adrs.decides_nothing`.
7. **The personal floor prints warnings.** `personal.gates_step` printed only failures, so no warning reached a personal
   project. Its line now ends with each `warn` line of the runner; the result is unchanged.

## Consequences

A project whose lock is committed and whose record is still marked sees the warning from its next run, and its `pins` row
reads `pins: 1 warning (path class: docs/)`, not `ok pins`. Nothing fails. The eval counts only passed, failed and not run
gates, so a gate with a warning leaves `gates_passed`, as `parts` does already.

`check_adrs.py` does not ask whether a lock pins the part whose mark is removed: it reads the record alone. A mark
removed too early is seen in review. The warnings of `parts` now show in the personal floor too. No setting is added.

## Alternatives

- Clear the marks in the parts record only: rejected by the owner, the reviews deducted for the stack record.
- A new stack record that supersedes the old one: rejected, `pins` reads a stack only when there is exactly one record.
- Let the foundation rewrite the version in the stack record too: rejected, the choice the architect accepted stays locked.

## Residual

- 2026-12-31: `.claude/agents/reviewer.md` still says that an Accepted ADR changes only its Status; it is outside the brief
  (Q-2692-2, due 2027-03-31).
