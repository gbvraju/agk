# ADR-1050: A `gh api` address with a `.` or `..` segment is refused (REQ-071)

- Status: Proposed
- Date: 2026-12-22
- Deciders: maintainers (brief #2581, filed on the owner's word of 2026-12-22T09:20Z: "yes")
- Related: brief #2581, brief #531, pull request #2578, plan #661
- Requirements: REQ-071

Protected classes: `.claude/hooks/`, `docs/`, `tests/kit/`, `config/` (its signal row)

## Context

`gh_api_allowed` in `.claude/hooks/architect_guard.py` is the one judge of a `gh api` command for the architect's, the
reviewer's and the conductor's guards (brief #531). It reads the method, the fields and that the address starts
`repos/`, and nothing else of the address. The allow entries of the settings files are globs, and a `*` there also
matches a `..` segment; GitHub resolves `repos/o/r/commits/x/../../check-runs/1/annotations` to an address that no entry
names. A reviewer pass on pull request #2578 reached such an address and reported it itself (root cause
`dotdot-address`).

## Decision

1. **The judge refuses a dot segment.** `gh_api_allowed` refuses an address with a whole `.` or `..` segment before its
   query string, in plain form or percent-encoded (`%2e`, `%2E`; a `%2f` is read as `/`). The architect's and the
   reviewer's guards refuse it with one line, `architect guard rule 9: a gh api address has a . or .. segment`.
2. **One judge.** The conductor's guard refuses it through the same function, with its own rule 6 line; no other guard
   changes.
3. **What still passes.** A `..` in a query value (after `?`) or in a `--jq` filter is not a segment; a name with dots
   (`a..b`, `v1.2`, `.github`) is not a whole `.` or `..` segment; a leading `/` is read as before.
4. **No setting.** No setting is added and no allow entry changes.
5. **The class stays closed.** `tests/kit/test_architect_guard.py` runs the architect's and the conductor's guards on the
   same `..` address and asserts that both refuse it and that both use the one judge.

## Consequences

A session's `gh api` reads stay inside the addresses its owner allowed, whatever the shape of the glob that matched. A
read that needs a parent address names it directly.

## Alternatives

- Narrow every allow entry of the settings files: rejected, a glob still matches `..`, and each new entry would need it.
- Resolve the `..` and judge the resolved address: rejected, the session's allow list matched the unresolved text, and
  a refusal is the plainer rule.
- Refuse any `.` in the address: rejected, it refuses real names such as `v1.2` and `.github`.

## Residual

- 2026-12-22: measured after the merge only by the guard's refusal line in the refusals log; no signal line counts it.
