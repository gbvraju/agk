# ADR-0939: The Windows and WSL first run passes on a working machine and names only what it checked (REQ-072)

- Status: Accepted
- Date: 2026-12-02
- Deciders: maintainers (the owner's direction in the steward chat, 2026-12-02 IST: "You can fold it into first-run fixes")
- Related: brief #2273, kit defect #2271, ADR-0577 (the WSL setup), brief #1379 (the engine check), SPEC-0065 rules 7, 10, 11 and 12, SPEC-0066 rule 10, SPEC-0041 rule 1, plan #661
- Requirements: REQ-072

Protected classes: `scripts/agk/`, `skills/`, `agk.toml`, `tests/kit/`

## Context

The first live run of 2 December (Windows 11, WSL, Ubuntu 24.04, Podman 4.9.3) reported the container check failed
on a working machine (podman-compose 1.0.6 exits 255 after a container that exited 0, #2271), left the person to
install podman-compose with their Linux password, installed a second Ubuntu beside theirs without a word, and named
Windows Terminal tabs and Docker Desktop without saying what it had read and where.

## Decision

1. **The container check reads the container.** `has_engine_check` runs the compose service under the project name
   `agkcheck`; when the helper's own exit is not 0 it reads the service container's status from the engine
   (`ps -a`, the `com.docker.compose.project` label) and passes on `Exited (0)`. No container, or another exit,
   fails with the existing note; `down` always runs.
2. **The compose helper comes with the engine.** `set_podman` installs `podman-compose` beside `podman` in the same
   root `apt-get` step; `has_podman` needs both.
3. **An existing Ubuntu is offered first.** With no `-Distro` given and the default not present, an existing
   `Ubuntu`, `Ubuntu-24.04` or `Ubuntu-22.04` whose `/etc/os-release` says 22.04 or 24.04 is offered in one line;
   nothing is installed until the person names one with `-Distro` (`--answer distro=<name>` through `/agk:setup`).
   A WSL 1 one is converted only when the person picks it, by the existing `wsl2` step (`Q-2273-1`).
4. **Tabs only once they show.** Windows Terminal's settings files are read for the three AGK profile names
   (`Q-2273-2`, verify); a note names "the AGK shell (WSL) tab" only when they are found, otherwise "a new terminal
   tab after you type `wsl -d <distro>`", in PowerShell and in the Linux scripts (`AGK_SHELL`). A fragment folder that
   cannot be written gives one line and fails nothing.
5. **A restart says the window closes,** and how to come back (`claude --agent agk:steward`, then hi).
6. **What stays with the person.** The autopilot question says the design and plan approvals stay with the person.
7. **Each check names its side.** `setup.py plan`'s tool line and `wsl.py`'s engine line say `on Windows`,
   `in Linux (<distro>)` or `on this machine`; every Docker Desktop line names Windows.
8. **`-WslMemoryGB` below 6 is refused**, naming the setting; the `.wslconfig` note says the limit applies to every
   Linux on this computer.
9. **The test map.** `agk.toml`'s `[[testing.map]]` entry of `setup.py` names `tests/kit/test_wsl_setup.py`
   (`agk.toml` is named for that alone).

## Consequences

A working machine passes the first run, the person types no Linux password for the helper, keeps one Ubuntu when
theirs fits, and reads only tabs and tools that were checked where they were checked. No new setting, label, check
or workflow; the `distro` answer is one more `--answer` key that only carries the person's pick.

## Alternatives

- Use `up --exit-code-from check` alone: rejected, podman-compose 1.0.6's own exit is what misled the run.
- Reuse the person's Ubuntu without asking: rejected, it changes their system's packages without their word.

## Residual

- 2026-12-02: the label podman-compose 1.0.6 sets and the place Windows Terminal lists fragment profiles are
  marked (verify); where the tabs cannot be read the fallback line is given, never a claim.
- 2026-12-02: the PowerShell parts are tested as text here (no `pwsh` on the runner); the Linux check runs under
  bash with stub engines.
