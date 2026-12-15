# ADR-0994: Every kit workflow job reads the actions variable in its condition

- Status: Proposed
- Date: 2026-12-13
- Deciders: maintainers (the owner's yes on brief #2411, 2026-12-10T06:16Z; build (b) approved on #1565)
- Related: ADR-0653, ADR-0654, ADR-0505, ADR-0997, ADR-1008, SPEC-0032, SPEC-0071, brief #2411, brief #2410, #1555, plan #661
- Requirements: REQ-039

Protected classes: `.github/`, `tests/kit/`, `tests/kit_dev/`, `agk.toml`, `config/`

## Context

ADR-0653 makes which GitHub jobs run one setting: the repository variable `AGK_ACTIONS` (`full`, `events`, `off`),
and decision 8 leaves build (b), the workflows, to its own pull request that the owner merges by hand (session
rule 30). Before this change no kit workflow read the variable (`grep -c AGK_ACTIONS .github/workflows/*.yml` gave 0
in each of the 9 files), so a value set by build (a) or (c) changed nothing a workflow started. A disabled workflow
(`local_mode.py`) is all or nothing, and an enabled one billed every job. ADR-0654 already gates the merger's comment
job on `AGK_MERGER`; this ADR names `.github/` because session rule 36 makes every workflow change carry its own ADR.

## Decision

1. **`off`.** Every job of the 10 kit workflows (`agk-brief`, `agk-route`, `agk-tag`, `dependency-scan`,
   `drift-audit` `report` and `file`, `governance`, `merger` `merger`, `sweep-gate` and `sweep`, `metrics`,
   `product-report`, `proof`) has `vars.AGK_ACTIONS != 'off'` as the first term of its job `if:`. The dependency scan
   (brief #2434, ADR-1008) reached main after brief #2411 traced nine; decision 7 covers it too.
2. **`events`.** The second term is `vars.AGK_ACTIONS != 'events'`, except in the router's `agk-route` job and the
   merger's `merger` job, where it is `(vars.AGK_ACTIONS != 'events' || github.event_name == 'issue_comment')`: under
   `events` only a comment that today's condition names starts either of them. The merger's `sweep-gate` and `sweep`
   (schedule and dispatch) take the plain `events` term.
3. **Today's condition, word for word.** The `if:` is `${{ <gate> && (<the condition the job had>) }}`; a job that had
   none (`agk-tag`, the drift audit's `file`) gets `${{ <gate> }}`, placed after its `needs:`. No other line of a
   workflow changes, so the `startsWith` lists that brief #1554's trigger tests read stay whole.
4. **Values.** Unset or `full`: every job as before. Any other value (a typo) reads as `full`, since each term compares
   one fixed string; `doctor.py`'s `actions-setting` row (build (a)) names the variable. `AGK_MERGER = off` still keeps
   the merger's comment and schedule jobs off under every value (ADR-0653 decision 7). `paused`, `required_checks` and
   the upgrade's rewrite of the router's `workflow_run` list are unchanged.
5. **What a value never does.** No job posts a status or a check run in place of one that did not run (principles 2
   and 11). A job skipped by its `if:` on an enabled workflow shows `skipped`; build (c) disables the workflows a
   value turns off.
6. **How it lands.** The builder commits each whole file at `.agk/workflow-proposals/<name>.yml` and never edits
   `.github/workflows/` (ADR-0505); the owner applies them with `/agk:workflow-apply <pr>` and merges by hand.
7. **The class stays closed.** `tests/kit/test_actions_gates.py` reads every job of every kit workflow (the proposal
   while one waits, else the installed file) and fails a job without its gate; it joins `[testing] whole_tests`, and
   `tests/kit/testing-map/brief-2411.toml` (a file of `testing.map_dir`) maps `.github/workflows/*.yml` to it, and `config/signals.toml` gives ADR-0994 its row (kind `none`: a skipped job leaves nothing to count). `test_route_triggers.py` and `test_merger_trigger.py`
   assert brief #1554's trigger sets under each value; `test_ci_saving.py` and `test_drift_workflow.py`, which pinned the
   proof and drift-audit conditions as whole strings, read the condition after the gate, and
   `tests/kit_dev/test_dependency_scan_workflow.py` accepts the gate before the scan's default-branch condition.

## Consequences

With the variable unset nothing changes, in the kit or in a project that gets the files with `/agk:upgrade`. Under
`events` a push, a pull request, a finished run or a schedule starts no kit job; labels wait for the conductor's
`route.py --all` and a button merge starts no router `closed` job (build (d) closes the brief). Under `off` nothing
starts, a hand `workflow_dispatch` included, until the owner sets `full`. A project that edited a kit workflow stops
the upgrade as today. Until the owner applies the proposals, `check_protected_changes.py` fails the head that still
tracks them, so they never reach the default branch unapplied.

## Residual

- Q-1555b-1 (2026-12-13): a job skipped by its `if:` reports a check run of conclusion `skipped`, which GitHub may count
  as passing a required check (verify) and `route.latest_runs` keeps when it is the only run; unchanged here, since
  build (c) disables the workflows a value turns off and doctor fails one enabled against the value.
- Q-2411-2 (2026-12-13): GitHub's expression operators compare strings ignoring case (verify), so `Off` or `EVENTS` act
  as `off` and `events`, not as `full` as brief #2411 answer 5 reads; the test evaluator does not model case and
  leaves those values out.
- Q-2411-3 (2026-12-13): a job reads the variable when the job is evaluated, so a value changed while a run is queued
  applies to the jobs not yet started (verify).
- Q-2411-4 (2026-12-14): the dependency scan workflow (brief #2434) came from main after the owner applied the nine
  proposals; its gate is one more proposal for the owner to apply, as decision 6 reads.
