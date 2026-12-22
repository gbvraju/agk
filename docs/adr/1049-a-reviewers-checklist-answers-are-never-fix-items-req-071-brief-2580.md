# ADR-1049: A reviewer's checklist answers are never fix items (REQ-071)

- Status: Proposed
- Date: 2026-12-22
- Deciders: maintainers (brief #2580, filed on the owner's word of 2026-12-22T09:20Z: "yes")
- Related: brief #2580, brief 647, ADR-0310, pull request #2578, plan #661
- Requirements: REQ-071
- Amends: ADR-0310 (decision 2)

Protected classes: `scripts/agk/`, `docs/`, `tests/kit/`, `config/` (its signal row)

## Context

`common.fix_items` (brief 647, ADR-0310) reads every line of a `Verdict: fix list <sha>` comment that starts `<n>. ` at
the left margin as a fix item, and `check_final_clearance.py` fails each item with no `(rule: ...)` tag from the date in
`rule_tags_from`. The shape of a verdict (`.claude/agents/conductor.md`) puts a `Checklist:` section, one numbered answer
per question of `config/review-checklist.md`, before the findings. Those answers were read as untagged items, so on
pull request #2578 the clearance step failed on three reviews with every test passing, and no commit of the builder
could turn it green (root cause `checklist-as-items`).

## Decision

1. **The checklist is not read for items.** From a line that starts `Checklist:` up to the first blank line, a numbered
   line is a checklist answer, never a fix item; its indented lines stay in the checklist. A fix item after that blank
   line is read as before. This narrows the reading of ADR-0310 to the fix items; the tag rule itself is unchanged.
2. **One reader.** The change is in `fix_items` alone, so the clearance check, the conductor's sweep and fix-list lines,
   the merge script and the rules report all get the same reading.
3. **Nothing else changes.** A fix list with no `Checklist:` line reads as before; a comment whose first line is not
   `Verdict: fix list` still has no items; `rule_tags_from` still fails an untagged real item. No setting is added.
4. **The class stays closed.** `tests/kit/test_final_clearance.py` builds a verdict in the full order of the verdict
   shape, with numbered checklist answers, and asserts that `fix_items` returns only the fix items.

## Consequences

A pull request whose code is green is no longer held red by its own reviewer's checklist. A reviewer who writes a fix
item inside the checklist, before its blank line, has it ignored by the tag check and by every counter of items; the
verdict shape keeps the findings after the checklist.

## Alternatives

- Ask the reviewer to write checklist answers unnumbered: rejected, it leaves the check failing on any verdict that
  slips, and a builder cannot fix it.
- Tag each checklist answer `(rule: none)`: rejected, it marks answers as items and counts them in the sweep and the
  rules report.
- Read items only after the last section header: rejected, a verdict without a checklist would change its reading.

## Residual

- 2026-12-22: measured after the merge only by the next fix list with a checklist on a pull request; no signal line
  counts it.
