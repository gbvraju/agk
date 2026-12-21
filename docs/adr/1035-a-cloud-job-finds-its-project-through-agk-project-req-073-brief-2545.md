# ADR-1035: A cloud job finds its project through `AGK_PROJECT`, and the setup script makes that clone

- Status: Proposed
- Date: 2026-12-18
- Deciders: maintainers (brief #2545, filed on the owner's "yes" in the steward chat, 2026-12-17T17:54Z)
- Related: ADR-1025, ADR-1026, ADR-1029, ADR-0613, brief #2490, brief #2491, brief #2521, SPEC-0066 rule 5, plan #661
- Requirements: REQ-073

Protected classes: `scripts/agk/`, `kit/`, `docs/`, `tests/kit/`, `config/`

## Context

The first guarded runs of the cloud conductor stopped before the lease. A cloud session starts in `/home/user`, which is
no repository, and its guard refuses a `cd` into the project. `common.repo_root()` read only the working folder, so every
script stopped at "not inside a git repository"; and nothing made the clone that `AGK_PROJECT` names until the owner added
a line to the setup script by hand. Two of the launcher's four scripts, `doctor.py --paused` and `autopilot.py jobs`, do
not call `repo_root()`: they read the working folder themselves and would have stopped the launcher next.

## Decision

1. **The fallback root.** `repo_root()` runs `git rev-parse --show-toplevel` first, as before. Only when that fails, no
   folder at or above the working folder holds a `.git`, and `AGK_PROJECT` is set, does it return the folder the variable
   names. That folder must be named in full, be no link, and be a git clone holding `agk.toml`; otherwise the script is
   refused with `(setting: AGK_PROJECT)` and never the value. Unset or empty, the refusal is today's. Inside a repository,
   one git cannot read included, the variable is never read, so a laptop is unchanged.
2. **The scripts that read the working folder.** `doctor.py` with no `ROOT` and `autopilot.py` with no `--root` take their
   root from `common.work_root()`: the working folder as before, or the same fallback.
3. **The plugin's pin follows the root.** In a clean project the start check of ADR-0613 also runs against the fallback
   project, so a script run from outside is not excused from `plugin_version`.
4. **The test is a copy.** The hook's `agk_clone` stays as it is. `common.py` holds its own copy because a hook must run
   when `scripts/agk` cannot be imported; the copy is stricter by two refusals (a link, a relative path).
5. **The setup script makes the clone.** `cloud.py plan` prints `[ -d <clone>/.git ] || git clone -q
   https://github.com/<owner>/<repo> <clone>` before every other step, `<clone>` the value it gives `AGK_PROJECT`.
6. **The texts.** `conductor.txt` and `launcher.txt` define `<kit>` once, as `<AGK_PROJECT>/scripts/agk` or the plugin's
   form, and `cloud.py plan` fills the folder. Their clone, canary and `git -C` update do not change. The builder's text
   does not change (Q-C2-2).
7. **The class stays closed.** Tests read every runtime text but the builder's and refuse a kit script named outside
   `AGK_PROJECT`, refuse a plan whose setup script makes no clone there, and run each script of the launcher's text from
   outside a repository.

No guard changes: the conductor's and the launcher's guards already accept the project's own scripts by full path.
`execution`, `pr_mode`, `review_mode`, `default_branch`, `paused` and `[personal] forge` keep their effects, and
`AGK_AGENT` is not read by the fallback.

## Consequences

A guarded cloud conductor reaches its lease and the launcher its pass, from the session's own folder. The owner pastes the
new setup script and the conductor and launcher texts from `cloud.py plan`; `cloud.py check` names a text that is stale.
The launcher now runs the scripts of the project's clone and no longer those of its own `/tmp` clone.

## Residual

- 2026-12-18 (verify, `Q-C2-1`): the clone at `AGK_PROJECT` is as new as the last setup run, and the guard refuses to fetch
  it. `doctor.py --paused --ref origin/<default branch>` reads that clone's ref, so if the setup script does not run for
  each session the launcher can miss a pause set since. The maintainers decide before the launcher is turned on (due
  2027-01-31).
- 2026-12-18: `merge_cleared.py` and the laptop-only `launch.py` still read the working folder. The cloud conductor
  dispatches `merger.yml` and runs neither (due 2027-01-31).
- 2026-12-18: `[flow] github_transport = "direct"` is read at or above the working folder, so a script run from outside
  uses the default, `gh` (due 2027-01-31).
