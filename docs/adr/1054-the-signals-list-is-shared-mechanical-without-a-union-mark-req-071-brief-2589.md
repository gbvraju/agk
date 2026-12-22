# ADR-1054: The signals list is shared-mechanical without a union mark (REQ-071)

- Status: Proposed
- Date: 2026-12-22
- Deciders: maintainers (brief #2589, filed on the owner's word of 2026-12-22T13:54Z: "yes"; Q-2589-1 answered A by
  the maintainers on 2026-12-22, the owner's word of 2026-12-22T14:44Z: "Go with A")
- Related: brief #2589, brief #1717, brief #2424, ADR-1018, ADR-0084, SPEC-0034 rule 7a, plan #661
- Requirements: REQ-071

Protected classes: `scripts/agk/`, `tests/kit/`, `docs/`, `config/` (its signal row)

## Context

Every brief that adds an ADR must append a `[[signal]]` row to `config/signals.toml` (ADR-1018, checked through
`check_adrs.py`). `session.shared_patterns` read as shared-mechanical only `changelog.d/` and the `merge=union` files of
`.gitattributes`, so `session.py plan`, `next` and `claim` held every such brief behind any other open one: on
2026-12-22 seven briefs waited behind one for this file alone, and two open pull requests deadlocked (Q-2580-1,
Q-2576-1). The brief proposed a `merge=union` mark. Measured on the branch (Q-2589-1), a union merge of two appended
blocks keeps the lines both sides share (the blank line and `[[signal]]`) only once and fuses the two rows into one
block with repeated keys, which `tomllib` refuses.

## Decision

1. **A list in the code.** `session.SHARED_MECHANICAL` names `changelog.d/**` and `config/signals.toml` (through
   `metrics.SIGNALS_FILE`, the file's one name, so only `metrics` names it);
   `shared_patterns` returns it followed by the `merge=union` files of `.gitattributes`. Every reader of
   `shared_patterns` (the claim's `overlap`, the plan's `exempt`, the touch rules, `merge_set` and `plan_estimate`)
   leaves the file out of an overlap.
2. **No union mark.** `.gitattributes` does not name `config/signals.toml`. When two pull requests each append a row,
   the second one merges the default branch and keeps both rows, an appended line in a shared-mechanical file that
   session rule 15 lets a session resolve.
3. **A changed row still fails.** A duplicate `id` left by that merge is refused by `metrics.signal_rows`, so the
   registry check fails rather than a wrong row passing.
4. **The class stays closed.** `tests/kit/test_plan_exact_touches.py` asserts that each append-only registry of
   ADR-0084 and ADR-1018 matches a shared-mechanical pattern, and that the kit's attributes never mark the signals list
   `merge=union`.

## Consequences

Briefs whose only shared file is the signals list start side by side. The second of two such pull requests to merge
meets a conflict in that file and merges the default branch by hand, as on pull request #2578. A project without the
file is unchanged: the pattern matches nothing. The text of session rule 14 still names only the union files and
`changelog.d/`; it now also covers this list by this ADR (Q-2589-2).

## Alternatives

- Mark the file `merge=union` (the brief's first design): rejected, it fuses two appended rows into one invalid block
  (Q-2589-1).
- A `# <id>` comment line before each block, keeping the union mark: rejected, it changes the row format and the check
  that adds rows.
- A `[flow]` setting in `agk.toml` for the list: rejected, it adds a setting the brief says it does not add; the
  shared indexes of `[flow] shared_indexes` have a different meaning (light merges, SPEC-0050 rule 3).

## Residual

- 2026-12-22: measured after the merge by the next `session.py plan`: no line that waits for `config/signals.toml`.
