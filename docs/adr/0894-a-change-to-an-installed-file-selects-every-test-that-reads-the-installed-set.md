# ADR-0894: A change to an installed file selects every test that reads the installed set

- Status: Accepted
- Date: 2026-11-29
- Deciders: maintainers
- Amends: ADR-0892 (decision 3)
- Related: ADR-0359, ADR-0650, ADR-0879, ADR-0892, ADR-0220, REQ-016, brief #2161, #2121, #2147, #2155, #2157
- Requirements: REQ-016

Protected classes: `scripts/agk/`, `agk.toml`, `tests/kit/`, `tests/kit_dev/`

## Context

Three pull requests passed their selected runs and turned the default branch red on its full run (#2121, #2140 with
bug #2147, #2132 with bugs #2155 and #2156). Each failing test read the installed set through a helper of
`tests/kit_dev/conftest.py` (`manifest`, the install fixtures) and never named the changed path, so the name rule of
SPEC-0055 rule 6 (ADR-0359) could not see it. The fix so far was one test at a time in `whole_tests` (ADR-0892).

## Decision

1. `[testing] install_helpers` is a new optional key: a non-empty list of names (`[A-Za-z_][A-Za-z0-9_]*`). Any
   other value is refused `testing.install_helpers must be a non-empty list of names (setting: testing.install_helpers)`.
   Without the key the selection is as before.
2. With the key, a changed file is installed when `kit/manifest.json` lists it (`verbatim`, a `templates` value,
   `snapshot`, an entry ending `/` a folder) at the head, or at the base for a deleted file, or it lies under
   `kit/templates/` or `config/forms/`.
3. A change with an installed file selects, under every profile, each test file of the head that imports one of the
   names or takes one as a function argument (a fixture), read by `ast` without import or run, beside the selection
   of today; it prints `installed: <file> -> <k> readers`. A name in a string or a comment is not a use. Such a change
   is never documentation only. The readers count toward `full_when_share` as any selected file does.
4. The kit's `agk.toml` sets `install_helpers` to the seven helpers of `tests/kit_dev/conftest.py`; the templates set
   none. `tests/kit_dev/test_no_literal_dates.py` leaves `whole_tests` (changing decision 3 of ADR-0892): it imports
   `manifest`, so every installed change selects it.
5. A guard in `tests/kit_dev/test_intelligent_testing.py` replays #2140's and #2132's ranges and asserts the test that
   turned main red is selected as a reader, and asserts each `tests/kit_dev` file that uses a helper is a reader.

## Consequences

A red of this class is caught on the pull request. A change under `scripts/agk/` or another snapshot folder is an
installed change, so most kit pull requests run the readers (40 test files on main today) beside today's selection: more CI
minutes on those runs, no workflow change. A project that does not set the key sees no change.

## Residual

Q-2161-1: the full suite on every pull request (`pr_tests = "full"`) stays the owner's choice.
