# ADR-0901: A stack option's part with a multi-word name reads whole (REQ-083)

- Status: Accepted
- Date: 2026-11-29
- Deciders: maintainers
- Related: SPEC-0076 rule 5, SPEC-0029 rule 5, ADR-0672, ADR-0744, ADR-0771, brief #2177, brief #1592, brief #1778, brief #1843, plan #661
- Requirements: REQ-083
- Amends: ADR-0771 (decision 3)

Protected classes: `scripts/agk/`, `tests/kit/`

## Context

`scripts/agk/gates/pins.py` `option_parts` split each part of an option's `Parts:` on spaces and took the first word
as the name, the second as the version and the rest as the licence. The live mobile pilot of 25 Nov (#1770, PB-06)
wrote `React Native 0.88.1 MIT`, which read as the name `React`, the version `Native` and the licence `0.88.1 MIT`, so
the stack record failed rule 5 until it was rewritten as a package name. Every reader of the record (`pick`, `chosen`,
`engines.py` `parts_problems`, `runtime_notes`, `licence_notes`, the sbom, layers and the tests floor) shares that one
reading. The root cause is `first-word-part-name`.

## Decision

1. A part's name is every word up to the first word after the name's first word that starts with a digit, or with `v`
   and a digit (`VERSION_WORD`); that word is the version and the words after it are the licence, kept whole
   (`Apache License 2.0`). `React Native 0.88.1 MIT` reads `React Native`, `0.88.1`, `MIT`; `Ruby on Rails 7.2 MIT`
   reads `Ruby on Rails`, `7.2`, `MIT`; `Python 3.13` reads `python`, `3.13`.
2. A part with no such word keeps the reading before this record: its first word is the name, its second the version
   and the rest the licence, so `examplelib ^1.2 MIT` still fails rule 5 on its range.
3. A name of one word (`react-native`, `@react-native/core`) reads as before. The whole name, case-folded, goes through
   `RUNTIME_NAMES` unchanged; no spelling is added, so `Node JS 22.11.0` is now the two-word name `Node JS`, kept as
   written and no runtime. This amends ADR-0771 decision 3, whose test read it as the name `node` with the version
   `JS`; the record that wrote it failed rule 5 then and names no runtime now.
4. A kit test reads every option of the stack record forms under `config/forms/`, the template
   `kit/templates/stack-adr.md` and the kit's own stack records, and fails when a name holds a version word after its
   first word or a multi-word name has no version word as its version, so a new form cannot bring the split back.
5. No setting is read. `[parts] record` and rule 5 are unchanged; GitHub, local and personal modes read the same record
   the same way.

## Consequences

A mobile or other stack record that names a multi-word framework passes the pins check and rule 5 as written. A record
that wrote a two-word runtime spelling (`Node JS`) no longer selects the node runtime; it named no exact version for
its first part before and was refused by rule 5, so no Accepted record is expected to depend on it.

## Residual

- 2026-11-29: whether two-word runtime spellings (`Node JS`) join `RUNTIME_NAMES` is open as `Q-2177-1`, for its own
  brief.
