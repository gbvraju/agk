# ADR-0995: Setup and upgrade propose the actions default for a person to confirm and print the switch (REQ-039)

- Status: Proposed
- Date: 2026-12-11
- Deciders: maintainers (ADR-0653 decision 6 and amendment 190 build (e), approved by the owner on #1565; the owner's word on brief #2414, 2026-12-10: "Yes , file it")
- Related: brief #2414, brief #1555, ADR-0653, ADR-0614, ADR-0237, SPEC-0032 rules 1, 8 and 15, SPEC-0065 rules 7, 9 and 16, SPEC-0071 rules 5 and 8, `Q-1555e-1`, `Q-1555e-2`, plan #661
- Requirements: REQ-039

Protected classes: `scripts/agk/`, `skills/`, `tests/kit/`, `tests/kit_dev/`, `agk.toml`

## Context

ADR-0653 decision 6 says setup and `/agk:upgrade` propose the `actions` default for a person to confirm: `full` for a
public repository, `events` for a private one and `off` for a clean-layout project, and that nothing switches on its
own. On main at 73e1b49 neither proposes it: `setup.py proposals` holds no `actions`, `upgrade.py` says nothing of it
and the clean move writes no `actions` line. ADR-0653 names no `skills/` class, so this build writes its own ADR. `tests/kit_dev/test_upgrade.py`'s test of the clean
move expects the new top-level `actions = "off"` (the conductor's fix list on #2478).

## Decision

1. **Setup.** With `execution = "local"` (set, or proposed in the same run), no `actions` key and no personal mode,
   `setup.py` proposes `actions` in its one settings change with the project's ADR: `off` when the layout is clean
   (`[kit] layout = "plugin"`, or the plan's clean layout), else `events` for a private repository and `full` for a
   public one, from one `gh_get("repos/<owner>/<repo>")` (its `private` field; a saved `--github` answer when given).
   With the visibility unreadable it proposes none and says so in one line. CI mode and personal mode propose none.
   A set value is never proposed again.
2. **The switch, printed.** After the settings, setup prints, never runs, `python3 scripts/agk/local_mode.py actions
   <value>` and its `--write` form for the person's own terminal once the change is merged; the plan's developer line
   names the proposal and the switch. `setup.py back` reverses `actions` with the other settings and prints
   `local_mode.py actions full`.
3. **Upgrade stays offline (`Q-1555e-1`).** `upgrade.py`, on a dry run and a write, prints one line: with
   `execution = "local"` and no `actions`, that it is unset and `doctor.py` shows the proposal; with `actions` set, the
   switch. It writes nothing for it. `skills/upgrade/SKILL.md` runs `doctor.py` after the gate and shows its
   `actions-setting` line.
4. **Doctor.** `actions-setting`, with `execution = "local"` and no key, adds the proposal by the same rule
   (`config.actions_default`) from the repository read the doctor already makes, never a new read, and says nothing
   switches when the visibility changes.
5. **The clean move.** `upgrade.py --clean-repo` writes `actions = "off"` as a top-level line before the first table,
   replacing an `actions` line already there, and its report names it; `[kit]` stays last.
6. **Within the specs (`Q-1555e-2`).** SPEC-0065 rule 9's list and SPEC-0071 rule 8's list say what is proposed or
   written, not "only"; SPEC-0032 rule 15 (amendment 190) names the default setup and upgrade propose.

## Consequences

- A private local project is offered `events`, a public one `full` and a clean one `off`, each only on the person's
  yes; nothing changes without it, and no session runs the switch.
- Setup makes one more GET in local mode; upgrade and the doctor make none.

## Residual

- 2026-12-11: the proposal is not re-offered when a repository's visibility changes later; doctor says so (ADR-0653
  decision 6). None due.
