# ADR-0918: In local mode a head merges only on evidence whose tests ran (REQ-046)

- Status: Proposed
- Date: 2026-11-30
- Deciders: maintainers (the owner's yes on brief #2217, 2026-11-29T22:45:33Z: "Yes")
- Related: brief #2217, SPEC-0039 rule 4, SPEC-0055 rule 6, brief #1971, ADR-0825, brief #2200, ADR-0910, brief #2201, ADR-0913, plan #661
- Requirements: REQ-046

Protected classes: `scripts/agk/`, `kit/`, `tests/kit/`, `agk.toml`

## Context

`prepush.py --quick` skips its tests step in a project with no `[testing]` table (`--quick: no [testing] table`),
and `evidence.py check` printed `Evidence check: agrees, ...` for that record without saying the tests step ran
nothing. `merge_cleared.local_evidence` merges a local head on that line alone (SPEC-0039 rule 4), so in a solo
local project a change merged with zero tests run (reproduced by the steward on 2026-11-29 and by this build's
first test).

## Decision

1. `prepush.py --record` writes, on a skipped tests step, one field `skipped` naming the reason class: `no
   [testing] table`, `whole_tests not set`, `docs only`, `no whole test selected`, `no test plan` or `other`.
   Nothing else in the record changes.
2. `evidence.py check` puts one field after `governance <outcome>` in the `Evidence check:` line:
   `tests ran` (a tests step with runs, or a quick record whose selection ran, brief #2200), `tests whole only` (a
   quick record that ran the whole tests and no selection), `docs only` (a skipped step where `impact` reads the
   change as documentation only, read in the worktree of the head, never taken from the record), or `tests skipped
   (<class>)`: the recorded class, `nothing to run` for a step with no run, `no tests step` without one and `no
   reason recorded` for an older record. `tests not checked` stands where the worktree was not made (the check
   already differs). A light re-prove whose carried scan holds (ADR-0913) shows the old head's field when its own
   step ran no test. `--json` carries it as `tests`.
3. In local mode `merge_cleared.local_evidence` holds `held: tests not run for this head (rule 4)` when the quoted
   line says `tests skipped`, and on `tests whole only` unless every test file of the `[proof]` areas on the merge
   clone is listed in `[testing] whole_tests` (Q-2217-1). A line without the field reads as before: only an
   evidence check older than this change writes one, and a new head needs a new check. Hosted mode is unchanged,
   and a lapse merge, which also needs every required check green on GitHub, skips this hold. Q-2217-3, the owner's answer (a)
   (2026-11-30T07:27:31Z, "green required checks on GitHub count as the tests in local mode, recorded in ADR-0918"):
   in local mode a head whose required checks all reported green on GitHub (`ci_evidence`) counts its tests as
   run, so neither hold applies to it; a red, pending or missing check, or no required check at all, leaves
   the hold in place.
4. The builder's runtime text and the conductor's light re-prove run the full `prepush.py --record` (no
   `--quick`) in local mode when the project has no `[testing]` table, so their record passes decision 3.
5. `agk.toml`'s `[[testing.map]]` entry for `scripts/agk/merge_cleared.py` names `tests/kit/test_evidence.py`,
   which now imports it. No setting, workflow, label, ruleset or required check is added or changed.

## Consequences

A local project without a `[testing]` table runs its full tests once per head, as CI did before. A local head
merges only when the line shows its tests ran or the change is documentation only. The verdict line gains one field.

## Residual

None.
