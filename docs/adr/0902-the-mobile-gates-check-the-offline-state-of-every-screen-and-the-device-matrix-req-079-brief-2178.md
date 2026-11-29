# ADR-0902: The mobile gates check the offline state of every screen and the device matrix (REQ-079)

- Status: Proposed
- Date: 2026-11-29
- Deciders: maintainers (the owner's yes on brief #2178, 2026-11-29T14:23Z)
- Related: brief #2178, ADR-0666 (brief #1586), ADR-0677 (brief #1597), ADR-0809, ADR-0337 (brief #721), SPEC-0038,
  SPEC-0037, SPEC-0072, plan #661
- Requirements: REQ-079
- Amends: ADR-0666 (decision 4)

Protected classes: `config/`, `scripts/agk/`, `agk.toml`, `tests/kit/`, `kit/`

## Context

SPEC-0038 rule 10 marks two mobile gates `check`: the device and simulator matrix lists the playbook's minimum
entries, and each screen of the inventory lists an `offline` state. ADR-0666 restated both as `judgement` with the
reason "No path is named ... yet", since no step could read a file; its decision 4 says a build that adds a step restates
the gate as `check` again, which this ADR does for the two mobile gates. The standard's states have no `offline`, so the
live mobile pilot's signed-off inventory deferred every offline state as `n/a ... drawn later` (#1770, 25 Nov), and
only a reviewer could catch it.

## Decision

1. With `[delivery] work_type = "mobile"`, `design_inventory.py` requires `- State offline: yes` on every screen and
   refuses `n/a` for it, naming the screen and the setting `work_type`. Other work types are unchanged, and a
   requirement read `no screen:` has no screen and so needs none. In `mode = "adopt"` the inventory check leaves the
   offline state to the gate below, whose baseline holds it.
2. The device matrix file is `docs/test/device-matrix.md`, a Markdown table whose first row is its header, one row
   per device: `| <id> | android or ios | <size or model> | <OS version> | emulator or simulator or device |`. An
   Android row is an emulator or a device, an iOS row a simulator or a device.
3. A new step `device-matrix` (`scripts/agk/gates/device_matrix.py`) fails a missing file, a row without five
   columns, an unknown platform or kind (naming the column), fewer than two Android rows of different sizes, and no
   iOS row while the project has an `ios/` folder. The minimum is the step's (Q-2178-1): the playbook format holds no
   number for it.
4. A new step `design` (`scripts/agk/gates/design.py`) runs the inventory's offline reader for the `offline-states`
   gate, and is not run while there is no inventory.
5. In `config/playbooks/mobile.toml` the `device-matrix` gate becomes `kind = "check"` with `step = "device-matrix"`
   and `offline-states` `kind = "check"` with `step = "design"`, their `reason` lines removed. `device-matrix-results`
   stays judgement, and `store-signing` stays judgement and the owner's.
6. Both steps give per-file counts, so an adopted project's first run writes `config/agk-baseline/device-matrix.txt`
   and `offline-states.txt` and is green (SPEC-0072 rule 7); a rise fails.
7. A failure names the rule, the path class and the column, never a screen, a device or a value (principle 8). The
   steps read only files of the tree the gates run on, offline.
8. Path classes changed: `config/` (the mobile playbook), `scripts/agk/` (the inventory check, the two steps, the
   runner's docstring), `tests/kit/` (the new tests, and the tests that held the two gates as judgement) and `kit/`
   (the two steps listed in `kit/manifest.json`), and `agk.toml` (its `testing.map` names the new test file for the
   changed code). No workflow, label or `required_checks` change.

## Consequences

A mobile project cannot sign off a screen whose offline state is deferred, and cannot defer its device list: both
are failures of the `governance` gates run, not a reviewer's memory. A web app is unchanged. The class stays closed:
a test fails while a gate of a screen work type is judgement with a "No path is named" reason.

## Residual

- 2026-11-29: Q-2178-1, whether a project raises the matrix minimum in its own playbook; until answered the step's
  minimum holds for every project.
- 2026-11-29: `device-matrix-results` gets its file from the local mobile testing brief.
