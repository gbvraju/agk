---
name: setup
description: Read this machine and this project, size the AI workforce from memory and cores, ask at most five plain questions, show the plan and the setup table, and on the person's yes install the missing tools, propose the project settings as one change for review and, on Windows with WSL 2 chosen, set up the WSL workforce through /agk:wsl's own script (agk setup); the status form changes nothing and shows the team, the restart form restarts only the roles this machine may run, the mobile form gets a mobile project's machine ready for device tests on the yes, and the back form removes only the scheduler tasks, emulators and profile line it added and prepares the reverse settings change. With `[steward] run_setup` on (unset: on in solo mode, off in team mode), the steward sends the settings change itself after the yes; it never merges, but a first install's one setup pull request on the person's recorded yes once its checks are green (`merge_cleared.py --setup`, brief #2269).
disable-model-invocation: true
argument-hint: "[status|restart|mobile|back]"
---
<!--
SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
SPDX-License-Identifier: LicenseRef-AGK-Proprietary
AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
-->

# /agk:setup

Run it from Claude Code in the project's folder (`claude "/agk:setup"`, or typed in a session). Five forms:
`/agk:setup` (read the machine and the project and show the plan), `/agk:setup status` (show the table and the team
again), `/agk:setup restart` (restart this machine's stopped roles), `/agk:setup mobile` (a mobile project's device
tools) and `/agk:setup back` (undo what it added). The work is one kit helper, `setup.py`, run from this plugin and
never installed into the project. It reads everything it can itself and asks nothing that it can read. A missing
tool shows as `waiting` with what to install, and step 5 installs it on the plan's yes. On Windows with WSL 2 chosen, step 7 sets the machine up through
`/agk:wsl`'s own script and helper, called unchanged, after the person's yes. The only project file it writes is the project-settings change of step 6, on a new branch, after the yes.

## /agk:setup status

1. Run the status form and show the table in plain words: each step `done`, `skipped`, `waiting` or `failed`, with its
   note. Change nothing.

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/setup.py" status
   ```

2. Show its `Team` lines as printed: who holds the conductor's lease, the live steward, each builder with its brief,
   the members listed, what waits on the owner and this machine's roles. It posts nothing.

## /agk:setup restart

1. When this machine's roles have stopped, show what would restart, changing nothing; it restarts exactly the roles
   the project allows here, so a builders-only machine stays builders-only:

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/setup.py" restart
   ```

2. Ask for one yes. On the yes, run it with `--yes`. It restarts the conductor itself (only on a machine allowed to
   run it); for the builders run `/agk:launch`, which shows its own plan and asks its own yes; for the steward show
   the person the printed command (`claude --agent steward`) to open it in a new terminal, since the steward is their
   own session.

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/setup.py" restart --yes
   ```

## /agk:setup

On a first run setup comes in two parts (brief #2277, ADR-0943, amendment 285): at the person's yes to the vision, the
project part only (`ask` and `plan` with `--part project`: the repository, the kit, where the work runs, solo or team,
autopilot); once the plan is approved, the machine part (`--part machine`: the tools, WSL, the engine, the scheduler, the
roles, a mobile project's device tools). Without `--part` both are shown, as when the person asks to set up first.

1. Read the questions the machine and the project leave open (at most five, often none):

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/setup.py" ask --json
   ```

   Ask each `text` exactly as given, one at a time, offering its `choices` with its `recommend` first. Say no setting,
   file or command name to the person. Ask nothing else.
2. Run the plan form with the answers, one `--answer <id>=<choice>` each, and show its plan (eight lines or fewer) and
   the table as printed. Its last line, `For the developer:`, names the settings for a developer; for a business user
   say only that the project's settings will be proposed for the owner to review.

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/setup.py" plan --answer where=local --answer team=solo
   ```

3. The `Roles here` line names this machine's roles and why. When the person wants fewer, run the plan again with
   `--roles <role,role>`; a role the project does not allow here is refused, and you say so in one line. The builders
   line names the figure, the limit that applied and why. When the person wants fewer builders, run the
   plan again with `--builders <n>`; a figure above the cap is refused, and you say so in one line.
4. For each `waiting` step, tell the person in one line what its note says. The proof steps are listed as not yet run: the
   plan runs none of them. In `/agk:setup status`, which runs them, name each `failed` proof step and suggest
   `/agk:doctor`.
5. When a tool row of the plan is `waiting`, read what the install form would do, changing nothing. When the
   project runs in CI mode (`execution = "hosted"`, the default, shown as `execution hosted` on the plan's `Project:`
   line), skip this step: CI mode installs nothing on this machine (SPEC-0065 rule 10).

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/setup.py" install --json
   ```

   Tell the person in one line what will be installed (its `waiting` rows), the size where the table gives one, and
   whether it needs administrator rights (sudo on Linux). The plan's one yes of step 6 covers it: ask no second yes.
   On that yes, run it before the settings form and show its table as printed:

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/setup.py" install --yes
   ```

   A tool already at its minimum is `skipped` and never reinstalled. A last line that starts `stop:` (no
   administrator right, winget missing or refused, a refused test download, or macOS) or a `failed` row: say in one
   plain sentence what it names and that nothing after it was installed, and go on with the settings. When Windows
   needs a restart after an install, say so and stop; the next `/agk:setup` reads the table again and resumes.
6. Ask for one yes to the plan. On anything but a yes, stop: nothing changes. On the yes, run the settings form with
   the same answers (and the same `--builders`, if lowered):

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/setup.py" settings --yes --answer where=local --answer team=solo
   ```

   It writes only the settings the project does not already hold, with the project's ADR, on a new branch, and prints
   the commands that save, check and send the change. With `[steward] run_setup` on (its line reads `then the steward
   runs`), run them yourself in order on the same yes, each only on the previous one's exit 0: the commit, `prepush.py
   --record`, the push of the new branch and the `open` line; a failed `prepush.py` stops before the push, naming the
   check. Then tell the person the change waits for their merge. With it off (`then you run`), show them for the person
   to run. When it says every setting already matches, or the answer was "for me only", there is nothing to send. You
   never merge, never enable auto-merge and never push the default branch, with the one exception below.

   **The GitHub jobs (brief #2414).** In local mode the settings may hold `actions` (which GitHub jobs run): `full`
   for a public repository, `events` for a private one, `off` for the clean layout. Explain it in one plain sentence.
   Setup then prints the switch, `local_mode.py actions <value>` and its `--write` form: show it for the person to run
   in their own terminal once the change is merged; it is never run by you (it refuses inside a session anyway).

   **The layout (brief #2268).** Before the first install, say the plan's `Layout:` line in your own words; `/agk:init`
   follows it, and the steward's guide (The layout) asks before an installed fallback. In the kit itself, the trial's
   acceptance is the person's plain yes, written with `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/rehearsal_accept.py"
   <date> --said <file of their words> --at <UTC time>`; any other reply writes nothing.

   **The first install (brief #2269).** When the default branch has no `agk.toml` yet, run this on the `agk/install`
   branch that holds `/agk:init`'s files (`git checkout -b agk/install` before `/agk:init` writes them): the settings
   go into that branch, its `git add` line names the install's own files only, and the `open` line titles the one pull request `Set up AGK: the
   workforce and your choices`. With `[steward] run_setup` on in solo mode, wait for its checks with `python3
   scripts/agk/session.py watch --pr <n> --until-event` (at most 9 minutes a round, never a tight loop), saying so in
   one line. When every check is green, ask: "Your setup change passed every check. Shall I add it to your project
   now? Yes (recommended) · not now". On the yes, with `[steward] approvals` unset or `"chat"`, record it with
   `steward_owner.py ask --target pr:<n> --line <file holding: Owner lift: #<n> <sha>>` and `approve`, then run

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/merge_cleared.py" --setup --pr <n> <sha>
   ```

   which merges only this first setup pull request, and only when every check is green (in local mode also the
   evidence record) and the yes names this head. Tell the person what its one line says: `merged` (done), `held:
   checks pending` (wait again), `held: <check> failed` (explain it plainly and stop), `held: checks missing (setting:
   Actions on the repository)` (tell them the one click that turns Actions on or approves the first run), `held: head
   moved` (ask again). On "not now", stop and say that `/agk:setup` asks again. With `approvals = "github"`, give the
   person the line `Owner lift: #<n> <sha>` to post on the pull request, and run the merge only after it is there. In
   team mode, with `run_setup` off or in personal mode, the person merges as before. Never run any other merge.
7. On Windows, when the person chose WSL 2 (`windows=wsl`) and the AI work runs on this machine or for them only, run
   the WSL form after the same yes, with the same answers. Podman is the engine unless the person chose Docker
   (`--answer engine=docker`). Show its lines as printed: `/agk:wsl`'s plan, the table and the status lines.

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/setup.py" wsl --yes --answer windows=wsl --answer where=local
   ```

   For each `waiting` step tell the person what its note says: the GitHub and Claude sign-ins are the normal sign-ins
   in the browser, where the note says: the `AGK shell (WSL)` tab once it shows, else a new tab after `wsl -d <distro>`.
   When `distro` offers the person's existing Ubuntu, ask which they want and pass `--answer distro=<name>`. When a
   step needs a restart of Windows or of Windows Terminal, say that this window closes and the person then types
   `claude --agent agk:steward` in the project folder, then hi; when the last line starts `stop:`, say so and stop;
   the next `/agk:setup` resumes. The `scheduler` row waits until the settings change of step 6 (the WSL launch
   adapter) is merged; then the next `/agk:setup` adds the one scheduler task through the same script. For me only, there is no scheduler task.

8. For the steward or a script, the same table is `--json`: `steps` (`step`, `result`, `note`), `pending`, `roles` and
   `builders`.

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/setup.py" plan --json
   ```

## /agk:setup mobile

For a mobile project (`[delivery] work_type = "mobile"`), the plan of step 2 above also lists the tools a device test
needs: a JDK, the Android command-line tools with `platform-tools`, `emulator` and one system image, Maestro, on macOS
Xcode's tools and, when the app builds iOS, a simulator runtime; one emulator (AVD) per Android emulator row of
`docs/test/device-matrix.md`, named `agk-<id>`; and the `AGK_TEST_ENV` line. Each is found first, and only what is
missing is `waiting`, with its size and time.

1. Show what the mobile form would do, changing nothing:

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/setup.py" mobile
   ```

2. Tell the person the sizes in one line (a system image is several GB). Ask for one yes. On anything but a yes, stop:
   nothing changes. On the yes:

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/setup.py" mobile --yes
   ```

   It installs the JDK by its package (winget on the Windows host, apt or dnf on Linux), the SDK packages by
   `sdkmanager`, creates the AVDs and starts none, and adds `AGK_TEST_ENV=emulator` (and `simulator` on macOS with an
   iOS runtime) to the person's own profile; `back` undoes the AVDs and that line. A row still `waiting` names a tool
   with no package here and how to get it: tell the person, and run `/agk:setup mobile` again after. When the licences
   of the Android SDK are not yet accepted, show the person `sdkmanager --licenses` to run themselves. Inside WSL, say
   that the device level runs from Windows; without hardware virtualisation, say that the emulator cannot start and
   the device level stays `not run`.

## /agk:setup back

1. Show what back would do, changing nothing: the scheduler tasks this command added on this machine, and whether
   there are project settings to reverse.

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/setup.py" back
   ```

2. Ask for one yes. On anything but a yes, stop: nothing changes. On the yes, run it with `--yes`:

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/setup.py" back --yes
   ```

   It removes only the scheduler tasks it recorded, by their names, and prepares the reverse of the settings it
   proposed that the project still holds, with the project's ADR, on a new branch; send the printed commands as step
   6 of `/agk:setup` sends them (yourself with `run_setup` on, else shown for the person to run). It never uninstalls a
   tool, never removes a worktree and never deletes data, and you never merge. A `failed` row names what to run again.

Never ask for, store or print a password or a sign-in secret; the command never shows a remote's or a proxy's
credentials.
