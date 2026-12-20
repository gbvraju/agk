# ADR-1039: The cloud setup script refreshes the one clone, and the cloud jobs make no second

- Status: Proposed
- Date: 2026-12-20
- Deciders: maintainers (brief #2552, filed on the owner's "yes, file the cloud setup brief", 2026-12-18T21:10Z)
- Related: ADR-1025, ADR-1026, ADR-1029, ADR-1035, brief #2490, brief #2521, brief #2545, SPEC-0066 rule 5, plan #661
- Amends: ADR-1035 (decision 6), ADR-1029 (decision 3)
- Requirements: REQ-073

Protected classes: `scripts/agk/`, `kit/`, `docs/`, `tests/kit/`, `config/`

## Context

ADR-1035 made the setup script clone the project at `AGK_PROJECT` and skip a clone that exists. In the first cloud
conductor run after it, that clone stayed two commits behind the default branch, and the guard refuses to update the
project's folder. The conductor and launcher texts still told the job to make a second checkout; that clone failed in both
runs. In the second run the owner had added a fetch and checkout line to the setup script by hand, and the clone was at the
default branch: the setup script runs for each session.

## Decision

1. **The refresh line.** Right after its clone line, `cloud.py plan`'s setup script prints `git -C <clone> fetch -q origin
   && git -C <clone> checkout -q --detach origin/<default branch>`, `<clone>` the value it gives `AGK_PROJECT` and the
   branch the `default_branch` setting. A failed fetch or a local change in the way stops the script, so the session does
   not start on an old kit.
2. **One clone in the job.** `conductor.txt` and `launcher.txt` read and run from `<AGK_PROJECT>`; their clone, fetch and
   checkout steps and the launcher's `FOLDER` line go. This replaces, for the texts, decision 6 of ADR-1035 (their clone
   and update do not change) and the update steps ADR-1029 gave them. `builder.txt` names the same clone and keeps its
   worktree and push steps. A missing `<AGK_PROJECT>/.git` ends each job with one line naming the setting `AGK_PROJECT`.
3. **The check.** `cloud.py check` names as `stale:` a role task's text that holds a `git clone` step, and an environment of
   this project whose saved `setup_script` lacks the exact refresh line. An environment saved without its setup script is
   named as not judged. No line prints a value.
4. **The class stays closed.** A test reads every runtime text and fails on a step that makes or updates a clone.

No guard changes: the setup script runs before the agent, and the guard keeps the clone forms it allows. `execution =
"local"` and `[personal] forge = "files"` are refused as before, and both `[kit] layout` values get the refresh line.

## Consequences

Each cloud session starts on the default branch's kit, so a pause set there is seen, and no job fails on a second clone.
The owner pastes the new setup script into the four environments and the new task texts; `cloud.py check` names what is
left. This closes `Q-C2-1` of ADR-1035 for a project that has pasted the new script.

## Residual

- 2026-12-20 (verify, `Q-2552-1`): the key `setup_script` of a saved environment is this kit's name for it; the runtime's own
  form was not read. Until it is confirmed the check says `not judged` where the key is absent (due 2027-01-31).
- 2026-12-20 (verify, `Q-1219b-1`): why the second clone failed is not known. No job makes one now; the owner checks the
  environment's variables for a `GIT_DIR` or `GIT_WORK_TREE` (due 2027-01-31).
