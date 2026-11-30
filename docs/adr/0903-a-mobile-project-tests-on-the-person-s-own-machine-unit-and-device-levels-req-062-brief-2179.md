# ADR-0903: A mobile project tests on the person's own machine: unit and device levels, results per device (REQ-062)

- Status: Accepted
- Date: 2026-11-29
- Deciders: maintainers (the owner's yes on brief #2179, 2026-11-29T14:23Z)
- Related: brief #2179, brief #2178 (ADR-0902), brief #2184 (ADR-0906), ADR-0666, ADR-0674, ADR-0359, SPEC-0055,
  SPEC-0072, SPEC-0001, plan #661
- Requirements: REQ-062
- Amends: ADR-0902 (decision 5)

Protected classes: `scripts/agk/`, `config/`, `kit/`, `agk.toml`, `tests/kit/`

## Context

SPEC-0055 rules 3 and 4 give a `[proof]` area levels with an `env` that the machine names in `AGK_TEST_ENV`, and a
level whose environment is absent is `not run`, never passed. No foundation writes such levels for a mobile project:
`basics.py write` writes the React Native skeleton (ADR-0906) and its Jest tests, but no `[proof]` area runs them,
and nothing runs the app on the devices of `docs/test/device-matrix.md` (ADR-0902). The mobile playbook's
`device-matrix-results` gate stayed judgement because no file held the results, so the 25 Nov mobile pilot (#1770)
ran no device test before a merge.

## Decision

1. For `[delivery] work_type = "mobile"` on the `node` stack, `basics.py write` appends to `agk.toml`, only when no
   `[proof.app]` exists, a `[proof.app]` area (`dirs = ["src"]`, the Jest test patterns), its `unit` level
   (`npx jest {files}`, every event, `junit` set) and its `device` level (`python3 scripts/agk/device_run.py --
   <the flow tool's command>`, `env = ["emulator"]`, `main`, `nightly` and `release`). A write prints `protected:
   \`agk.toml\``, so the foundation's change carries an ADR naming it. An existing `[proof.app]` is never rewritten:
   the levels are proposed as one plain question, as in `mode = "adopt"` and in a personal sidecar, where nothing is
   written into the product.
2. SPEC-0055 rule 3's level keys are kept as approved (`Q-2179-4`, the maintainer's answer (b)): no level key is
   added, and the device level's own `command` names the flow tool after `--`. That flow command holds `{device}`
   and `{out}`; any other form is refused naming `proof.app.levels.device.command`, never the value. The foundation
   writes `maestro test .maestro/ --device {device} --format junit --output {out}`, which is also `device_run.py`'s
   default without `--` (`Q-2179-1` as read); the project may name Detox or its own runner there.
3. `scripts/agk/device_run.py` (installed) reads the matrix; for each row whose kind (`emulator`, `simulator` or
   `device`) `AGK_TEST_ENV` names it runs the flow command with the row's id, without a shell, and writes
   `docs/test/device-results.md`: the head, the UTC time, the matrix's sha256 and one row per matrix row, `pass`,
   `fail` or `not run (env <name>)`. It prints `evidence: docs/test/device-results.md sha256 <digest>`. It exits 0
   with no fail and at least one pass, 1 on a fail or a refusal, and 3 when no row ran. It starts no emulator and
   installs nothing (SPEC-0055 rule 4; `Q-2179-2` answered: the person installs both, by the setup plan). A flow
   command that reads `.maestro/` with no file there fails `no flows (setting: [proof.app.levels.device] command)`.
4. `device-matrix-results` becomes `kind = "check"` with `step = "device-results"`
   (`scripts/agk/gates/device_results.py`): with a matrix, it fails a missing results file or a matrix row with no
   result, a results file whose matrix digest is not the matrix's (older than the matrix), and a `fail` row; a `not
   run` row is a note, and fails only on a release run (the `version` of `agk.toml` differs from the base's). It counts
   per file, so an adopted project's first run holds it on its baseline. ADR-0902 decision 5 kept it judgement until
   this file existed.
5. A test keeps the class closed: every work type whose playbook has a device gate has a foundation entry
   (`basics.DEVICE_LEVELS`) that writes a device level.
6. Path classes changed: `scripts/agk/` (`basics.py`, `doctor.py`, `run_gates.py`'s docstring, the new `device_run.py` and
   `gates/device_results.py`), `config/` (the mobile playbook), `kit/` (`kit/manifest.json`), `agk.toml` (its
   `testing.map` names the new tests) and `tests/kit/` (the new tests, the mobile gate fixtures and the step
   governance case of the new `agk.toml` writer). No workflow, no label and no `required_checks` change.

## Consequences

A mobile project's foundation leaves it with a unit level that runs on every change and a device level that runs on
each matrix device where an emulator is named, and its results file is the evidence a gate reads, not a reviewer's
memory. A machine without an emulator records `not run`, never a pass.

## Residual

- 2026-11-29: `Q-2179-3`: the local run before the merge that runs the `main` levels (SPEC-0055 rule 10, build (g),
  in `merge_cleared.py`) is not on the default branch, and `prepush.py` runs only `pr` levels, so answer 3's run is
  not built here; until it is, the device level runs where the project's own `main`, `nightly` and `release` runs
  start it, or by hand.
