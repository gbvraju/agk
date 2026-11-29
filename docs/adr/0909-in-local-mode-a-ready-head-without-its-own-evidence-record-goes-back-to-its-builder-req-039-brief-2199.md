# ADR-0909: In local mode a ready head without its own evidence record goes back to its builder (REQ-039)

- Status: Proposed
- Date: 2026-11-29
- Deciders: maintainers
- Related: ADR-0713, ADR-0513, ADR-0658, ADR-0327, brief #2199, brief #1713, brief #1212, plan #661
- Requirements: REQ-039

Protected classes this pull request changes: `scripts/agk/` (`route.py`), `kit/`
(`templates/runtime/builder.txt`) and `tests/kit/` (`test_route_local.py`, `test_autopilot_modes.py`, and `test_route.py`, whose brief #1568 local case now carries the record).
`agk.toml` is not changed: its `execution` setting is read as it is. `kit/hashes.json` is not edited by hand.

## Context

In local mode (`execution = "local"`, or the open `Local mode since` record issue) a cleared verdict
merges only with a `Local evidence:` line and an `Evidence check: agrees` for its head (SPEC-0039
rule 4). ADR-0713 put the record step in the builder prompt's LOCAL MODE paragraph, but the
small-machine test line, read first, named `prepush.py --quick --body <body file>` without
`--record`, and the router read the builder's evidence (`local_proof`) only when a required check
never reported. When CI does report, a green head whose ready `Report:` carries no record was
labelled `agk:review`: the conductor spent a review only to ask for the record (#2193, #2194,
#2175, #2180, #2182).

## Decision

1. In `route.base_state`, in local mode, a builder's ready head (a `READY_REPORT` form names it and
   no verdict names or covers it) is judged by its own record whether or not its checks reported:
   `local_proof` `failed` is `agk:ci-red`; not `ok` is `agk:build`. A head that a verdict names or
   covers is judged as before. A head whose required checks never reported is read as ADR-0513
   reads it.
2. In local mode a pull request body that carries `Secret-scan: deferred to CI` (ADR-0327) has no
   ready record, as the conductor's light re-prove already reads it: such a head is `agk:build`.
   Hosted mode reads that line as before.
3. The builder prompt says the record run once: the small-machine test line points to the LOCAL
   MODE run (`--record`) for local mode; EVENTS gains the `agk:build` step after a ready `Report:`
   in local mode (commit, run the record, post the `Report:` again with its `Evidence:` and
   `Local evidence:` lines); the `Secret-scan: deferred to CI` body line is for hosted mode only,
   so decision 2 never holds a builder that follows the prompt.
4. Hosted mode, `review_mode`, `[flow] auto_merge`, `pr_mode` and personal mode are unchanged; the
   merger still holds on `local_evidence`.

## Consequences

A local head reaches `agk:review` only with a record that names it, so the conductor reviews only
heads that can merge: one review round fewer per such head. A test feeds every form of
`READY_REPORTS` with green checks and no `Evidence:` line and asserts `agk:build`, so the class
stays closed. No label, workflow, check or comment is added.

## Residual

- 2026-11-29: Q-2199-1, whether `session.py` should also refuse a ready `Report:` without a record;
  read as no, measured on the next ten local heads.
