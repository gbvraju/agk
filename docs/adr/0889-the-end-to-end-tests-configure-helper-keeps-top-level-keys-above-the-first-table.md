# ADR-0889: The end-to-end test's configure helper keeps top-level keys above the first table

- Status: Proposed
- Date: 2026-11-29
- Deciders: maintainers
- Related: ADR-0883, REQ-050, brief #2148, #2147
- Requirements: REQ-050

Protected classes: `tests/kit_dev/`

## Context

`configure` in `tests/kit_dev/test_end_to_end.py` appended a missing key at the end of `agk.toml`. Since ADR-0883
the template ends inside `[domain]`, so the Go layout case's `test_dirs` was read as `domain.test_dirs` and the
default branch's governance failed (#2147).

## Decision

1. `configure` replaces a top-level `key = ...` line that sits before the first `[table]` line, as before.
2. A key it adds is inserted before the first table line; a file with no table appends at the end.
3. A key set inside a table is never matched as a top-level key.
4. Tests of `configure` read the result with `tomllib` (marker REQ-050). No setting of the kit, no template and no
   other check changes.

## Consequences

The Go layout case reads `test_dirs` at the top level again and the default branch's governance is green.

## Residual

None.
