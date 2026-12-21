# ADR-1040: Kit tests run on a pinned machine (REQ-062)

- Status: Proposed
- Date: 2026-12-20
- Deciders: maintainers (brief #2554, filed on the owner's word of 2026-12-19T17:33:00Z: "yes , file briefs for open bugs")
- Related: brief #2554, found bug #2553, ADR-0912, ADR-0921, ADR-1027, ADR-0592, ADR-0606, brief #1680, plan #661
- Requirements: REQ-062

Protected classes: `scripts/agk/`, `agk.toml`, `tests/kit/`, `tests/kit_dev/`, `config/` (its signal row)

## Context

The kit test fixtures pinned the runner's variables, the temp folder and the locks, but not the machine's WSL side,
process table or git line ends. In WSL 2 beside a live conductor 41 kit tests failed on the default branch too (#2553),
so `prepush.py --quick` could not pass there (root cause `machine-reads-in-tests`).

## Decision

1. **One machine pin.** `tests/kit/machine_pin.py`, called by both conftests, pins the test process and every Python
   child it starts: `WSL_DISTRO_NAME` and `WSL_INTEROP` are removed; `PROC_VERSION` of `launch`, `autopilot` and
   `doctor` is a plain Linux kernel text; `launch.command_lines` and `launch.process_table` answer an empty table when
   they would run the real `ps`; `launch.SHARED` is emptied before each test. A test's own value or `run` double wins.
2. **Children through one `sitecustomize`.** A temp folder on `PYTHONPATH` holds it, with an import hook that pins the
   three scripts once they load (Q-2553-1). The clock of brief #1680 moves into it, inert until a test asks.
3. **Line ends.** `GIT_CONFIG_GLOBAL` names a file that includes what git would have read and then sets
   `core.autocrlf = false`. A repository's own value or a `-c` still wins.
4. **Two kit scripts.** `doctor.inside_wsl` reads a module constant `PROC_VERSION` at call time. `other_side_jobs` and
   `other_side_spend` of `launch.py` read `[autopilot] primary` before any git or Windows call. Results are unchanged.
5. **Windows.** `supervisor_side` says `windows` on win32 before it reads anything, so there a call that names no
   platform is answered as Linux in the tests.
6. **The supervisor's lease token.** `AGK_LEASE_SESSION` is removed too: a job the supervisor starts inherits it, and it
   outranks the mark a lease test writes (4 more failures, measured in such a job).
7. **The class stays closed.** `tests/kit/test_machine_pin.py` fails on a read of the side or the process table in
   `scripts/agk/` outside the pinned readers, and on a test file that goes round the pin. It joins
   `[testing] whole_tests`.

## Consequences

A kit test's result no longer depends on the machine's side, processes or line ends. A WSL or Windows laptop without
`primary` makes no `git remote get-url`, `cmd.exe` or `wslpath` call at a builder start. No setting, workflow, label,
ruleset or required-check change; installed projects hold none of these fixtures.

## Alternatives

- Pin in process only and call `conductor.main` in the sweep tests: rejected, every later child test reopens the class.
- `core.autocrlf` through `GIT_CONFIG_COUNT`: rejected, it overrides a test's own repository value.
- A test-only setting in the kit scripts: rejected, the shared state is the test harness's to isolate.

## Residual

- 2026-12-20: a script run by its name (`python doctor.py`) reads its own copy in `__main__`, and a child with `-I`, `-E`
  or a replaced `PYTHONPATH` has no pin; the class test names the known ways round.
- 2026-12-20: the Windows pin is tested with a double, not run on Windows (verify).
