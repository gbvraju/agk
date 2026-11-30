# ADR-0913: In local mode a light re-prove keeps its clearing without gitleaks: the secret scan carries from the old head's record

- Status: Proposed
- Date: 2026-11-29
- Deciders: maintainers
- Related: SPEC-0050, SPEC-0039, ADR-0818, ADR-0495, ADR-0830, ADR-0718, ADR-0725, ADR-0713, ADR-0306, ADR-0327, brief #2201, plan #661
- Requirements: REQ-057

Protected classes: `scripts/agk/`, `config/`, `agk.toml`, `tests/kit/`

## Context

The conductor's light re-prove (SPEC-0050 rule 7a) makes a merge commit that adds only the default branch's commits,
and in local mode it records that head with the head's own quick prepush (ADR-0818 decision 1). Without gitleaks in
the conductor's session that record cannot be made (`Local evidence: none (gitleaks is not installed ...)`), so the
cleared pull request goes back to a builder (ADR-0818 decision 4, ADR-0725). On #2175 that round trip took 51 minutes
(17:15Z to 17:48Z on 2026-11-29) for a merge that `session_plan.light_merge` already proves adds nothing of its own.

## Decision

1. **The carried scan.** `prepush.py --carry-scan <old head>` (a 40-hex commit, else refused naming the option):
   when gitleaks is absent and the body does not declare `Secret-scan: deferred to CI`, the `secret-scan` step passes
   only when the old head's record in the clone's shared evidence folder agrees as it stands (schema 1, its head, a
   clean tree, a passed result, no failed step), its `secret-scan` step ran gitleaks (never a deferral), and
   `session_plan.light_merge(old, HEAD, <base>, <shared_indexes of agk.toml at the base>)` is true. The step is then
   recorded with argv `["carried", <old head>, <old record sha12>]` and the line `secret-scan: carried from record
   <sha12> of <old12> (light merge: only the default branch's commits, SPEC-0050 rule 7a)`. Any other case is
   today's FAIL; with gitleaks present the option is ignored and gitleaks runs.
2. **Chains.** An old record whose own scan was carried carries on only when the record it names is in the folder
   with the named digest, each link is a light merge, and the chain ends in a gitleaks scan within
   `CARRY_DEPTH` (8, `merge_cleared.CARRY_DEPTH`) light merges.
3. **The record step uses it.** `conductor.py reprove --apply` in local mode, without gitleaks, runs the head's own
   prepush with `--carry-scan <the pull request's previous head>` when that head has a record in the shared folder
   (ADR-0818 decision 1 otherwise unchanged); the `Local evidence:` line ends `(secret scan carried)`. No old record,
   a deferral body, a failed carried scan or any other failure of ADR-0818 decision 4 is that decision's `none` and
   exit 3. The evidence-only record (ADR-0854) passes no old head and is unchanged.
4. **The check reads it.** `evidence.py check` accepts a carried `secret-scan` unit only on the same proof (decisions 1
   and 2, against the record's base) and lists it as not repeatable; otherwise it differs with `not what prepush
   runs: secret-scan (field: carry)`.
5. **The merge still needs GitHub.** In local mode `merge_cleared.py` holds a head whose record carries its scan (its
   shared record's argv, or a `Local evidence:` line naming it that ends `(secret scan carried)`) until every required
   check is green on GitHub for that head (`ci_evidence`), the governance `Secret scan` step included. With Actions
   blocked such a head waits, as a deferred scan waits (ADR-0327).
6. **Settings.** `hosted`, `hybrid` or `pool` with no record issue: no record step, unchanged. Another `execution`
   value, `paused = true`, `forge = "files"`, `pr_mode`, `auto_merge`, `merge_queue`, `[flow] max_behind_merges` and
   `conductor_lapse_minutes`: unchanged. `[flow] shared_indexes` still decides light against full; a bad value is
   refused naming `flow.shared_indexes`. No new key.
7. **Session rule 31** gains the carried case as one clause beside the declared deferral ("or the conductor's
   light re-prove record passes `--carry-scan <old head>`"), 11 words. The rule budget does not rise (ADR-0874,
   owner's answer Q-2201-3 (b), 2026-11-30): session rule 33 gives up 11 words of its reason ("so that it reads the
   default branch and not its own branch, which may predate a pause" becomes "its branch may predate a pause"), so
   `config/rule-budget.txt` (`config/session-rules.md 3605`) and the ceiling of `tests/kit/test_rule_budget.py`
   (15657 words, 194 lines) stay as they are.

## Consequences

A light merge in a local-mode session without gitleaks keeps its clearing: the conductor posts an agreeing record and
the merge follows the checks, with no builder start and no fix list. The pull request's own commits keep the scan
recorded on the old head; the default branch's commits passed their own scans; CI's `Secret scan` must still pass
before the merge. No workflow, label, ruleset or required check changes.

## Residual

- 2026-11-29: a builder's own merge of main does not carry (`Q-2201-2`); builder sessions have gitleaks since
  2026-11-20.
- 2026-11-29: the old record "agrees" here means it agrees as it stands; the carried check does not re-run the old
  head's evidence check, whose verdict on the old head the conductor already gave.
