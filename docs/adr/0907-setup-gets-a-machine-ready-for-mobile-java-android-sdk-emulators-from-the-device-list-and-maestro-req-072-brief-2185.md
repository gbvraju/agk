# ADR-0907: Setup gets a machine ready for mobile: Java, the Android SDK, emulators from the device list and Maestro (REQ-072)

- Status: Accepted
- Date: 2026-11-29
- Deciders: maintainers (the owner's direction on brief #2185, 2026-11-29, quoted below)
- Related: brief #2185, SPEC-0065 rules 2 and 7, SPEC-0055 rule 4, ADR-0618, ADR-0620, ADR-0622, ADR-0624, brief #2178,
  brief #2179, plan #661
- Requirements: REQ-072

Protected classes: `scripts/agk/`, `skills/`, `agk.toml`, `tests/kit/`

## Context

`/agk:setup` knows desktop tools only: `MINIMUM` and `WINGET` in `scripts/agk/setup.py` name no JDK, Android SDK,
emulator or flow tool, so a mobile project's device level (SPEC-0055 rule 4, `env = ["emulator"]`) always reads
`not run`. SPEC-0055 rule 4 keeps the test run itself from installing anything; SPEC-0065 rule 2 lets the setup skill
do machine work after the person's plain yes. The owner's direction, quoted as data from the steward chat
(2026-11-29 IST): "Setup local emulators if not available".

## Decision

1. **A mobile part of the plan.** With `[delivery] work_type = "mobile"` in `agk.toml`, `setup.py plan` and
   `status` add one row per tool: a JDK of at least 17 `(verify)`, the Android command-line tools, the SDK packages
   `platform-tools`, `emulator` and one system image `(verify)`, Maestro, and on macOS Xcode's command-line tools
   and, when the project has an `ios/` folder, an iOS simulator runtime. Any other work type adds none.
2. **Found first.** Each is read before anything is planned (`java -version`, `sdkmanager --list_installed`,
   `emulator -list-avds`, `maestro --version`, `xcode-select -p`, `xcrun simctl list runtimes`); an SDK under
   `ANDROID_HOME`, `ANDROID_SDK_ROOT` or Android Studio's own folder is reused. Only what is missing is `waiting`,
   each with its size and time `(verify)`, and the plan says the total download.
3. **Emulators from the device list.** One AVD row per Android `emulator` row of `docs/test/device-matrix.md` (brief
   #2178's table, read as data), named `agk-<id>`; none is started.
4. **The new `mobile` form, after the yes.** `setup.py mobile --yes` installs the JDK by its package (winget on the
   Windows host, apt or dnf on Linux), the SDK packages by `sdkmanager`, creates the AVDs by `avdmanager` and adds
   `AGK_TEST_ENV=emulator` (with `simulator` on macOS with an iOS runtime) to the person's own profile
   (`~/.profile`, `~/.zprofile` on macOS, the user environment by `setx` on Windows). Without `--yes` it runs
   nothing. A tool with no package route here (the Android command-line tools, Maestro, Xcode's tools, the iOS
   runtime, a JDK on macOS) stays `waiting` and names how to get it (`Q-2185-2`). A failure stops the run there.
5. **Undo.** What the form made is recorded in `<git dir>/agk/setup.json` (`avds`, `profile`, `packages`);
   `setup.py back --yes` deletes those AVDs and removes the profile line, and lists the SDK packages for the person
   to remove, never removing them.
6. **Where it cannot run.** Inside WSL the plan says the device level runs from Windows and plans nothing else;
   on Linux without KVM it makes no AVD and says the device level stays `not run`; with less than 8 GB free disk
   `(verify)` it says so and installs nothing.
7. **The class stays closed.** `ENV_STEPS` maps each test environment name (`emulator`, `simulator`) to the setup
   step that provides it, and a test fails when a playbook, a kit template or the foundation names an `env` that
   map lacks.
8. **A change to SPEC-0065 rule 7's list of installs** (Q-2185-4). For a mobile project, setup also installs a JDK,
   the Android SDK packages by the command-line tools' `sdkmanager` and an emulator image, after the person's yes;
   rule 7's list (Python, Node.js, git, GitHub CLI, Claude Code, PowerShell 7 and the container engine) gains these
   for that work type only. The maintainer's answer on #2188 (comment 7258606683), quoted as data: "Maintainer
   answer: Q-2185-4 (a) accept the mobile installs, recorded in ADR-0907 as a change to SPEC-0065 rule 7".
9. Path classes changed: `scripts/agk/` (`setup.py`), `skills/` (`skills/setup/SKILL.md`), `agk.toml` (the
   test map's new file) and `tests/kit/` (`test_setup_mobile.py`).

## Consequences

A mobile project's machine can run its device level the same day, and `back` undoes what setup made. The tools with
no package route here still need the person's own step; a later brief can add a checked download for them. The
Android SDK licences are the person's to accept (`sdkmanager --licenses`); setup never accepts them for the person.

## Residual

- 2026-11-29: the Android command-line tools, Maestro, Xcode's tools, the iOS runtime and a JDK on macOS have no
  package route here and stay `waiting` with how to get them (Q-2185-2, Q-2185-3); the sizes, the system image, the
  JDK packages and the AVD hardware profiles are marked `(verify)`.
