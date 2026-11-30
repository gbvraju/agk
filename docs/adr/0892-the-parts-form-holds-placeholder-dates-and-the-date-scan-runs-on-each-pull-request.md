# ADR-0892: The parts form holds placeholder dates and the date scan runs on each pull request

- Status: Accepted
- Date: 2026-11-29
- Deciders: maintainers
- Related: ADR-0112, ADR-0881, ADR-0650, REQ-050, brief #2157, #2155, #2156
- Requirements: REQ-050

Protected classes: `config/`, `tests/kit/`, `agk.toml`

## Context

Brief #2129 (ADR-0881) moved the parts form to `config/forms/parts.md`, which `kit/manifest.json` installs verbatim.
Its example row held two literal dates, so `tests/kit_dev/test_no_literal_dates.py` (ADR-0112) fails on the default
branch. The pull request runs did not select that test: it is not in `[testing] whole_tests`.

## Decision

1. The example row of `config/forms/parts.md` writes its dates as `YYYY-MM-DD`, the placeholder the date scan
   of ADR-0112 already lets through; the row's other words stay the same.
2. `parts_record.py` keeps reading the form through `kit_root.kit_file` (ADR-0881). A test of
   `tests/kit/test_parts_record.py` asserts the form's example row holds placeholder dates only; tests of a written
   record keep their own invented dates.
3. `tests/kit_dev/test_no_literal_dates.py` joins `[testing] whole_tests` in `agk.toml` with its `# whole:` comment,
   and a test of `tests/kit/test_check_kit_tests.py` asserts it is listed (marker REQ-050).
4. No setting changes: `[parts]` keeps its meaning, the date scan and its allowed forms stay as they are, and no
   exemption is added (Q-2157-1: `config/forms/` is not exempted).

## Consequences

The default branch's date scan passes again, and a pull request that adds or moves a file into the installed set
runs the scan before it merges.

## Residual

None.
