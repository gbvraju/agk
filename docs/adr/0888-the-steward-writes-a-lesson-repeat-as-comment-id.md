# ADR-0888: The steward writes a lesson's repeat and prevention as `comment <id>`

- Status: Accepted
- Date: 2026-11-29
- Deciders: maintainers
- Amends: ADR-0873 (decision 3)
- Related: SPEC-0059, SPEC-0042, REQ-066, brief #2144, brief #2098
- Requirements: REQ-066

Protected classes: `scripts/agk/` and `tests/kit/`

## Context

ADR-0873 (brief #2098) wrote a repeated lesson as `Lesson: repeat of <id>: ...`, an older lesson's prevention as
`Lesson: prevention of <id>` and, on the open brief, `Lesson repeat: <id> seen <n> times`. GitHub's comment ids are
now ten digits from 7, which the data guard's `INDIA` detector (SPEC-0042 rule 10) reads as a phone number unless a
word such as `comment` comes before it. So `steward.py record --kind Lesson --repeat <id>` was refused with `PHONE`
on the steward's own note. The tests passed because the fixture's ids were four digits.

## Decision

1. `steward.lesson` writes `repeat of comment <id>: <text>`, `prevention of comment <id>` and, on the open brief,
   `Lesson repeat: comment <id> seen <n> times`. This changes only the written form of ADR-0873 decision 3.
2. The readers `REPEAT` and `PREVENT_OF` accept `of <id>` and `of comment <id>`, so notes already written count as
   before, and a digest built from either form gives the same `seen`, `last` and `prevent`.
3. The data guard is unchanged and still scans the whole note; its id exemption is not widened (principle 11,
   Q-2144-1). A lesson text that holds a phone shape is still refused, naming `[guard]`.
4. A test builds every note `lesson` writes with an id in GitHub's present range and runs `guard.scan_text` on it,
   so a new note form with a bare id fails in the kit's tests.

## Consequences

Repeated lessons are recorded and counted again. No setting, call or comment count changes; personal mode writes the
same form to the sidecar memory.

## Residual

None.
