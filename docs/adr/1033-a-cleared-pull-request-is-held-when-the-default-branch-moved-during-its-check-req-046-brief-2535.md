# ADR-1033: A cleared pull request is held when the default branch moved during its check

- Status: Proposed
- Date: 2026-12-16
- Deciders: maintainers (brief #2535, filed by the conductor on the owner's direction "file a brief for #2529", 2026-12-16)
- Related: ADR-0570, ADR-0417, ADR-0387, ADR-0856, ADR-1018, brief #610, brief #1358, brief #643, found-bug #2529, brief #2524, SPEC-0039 rule 6, plan #661
- Requirements: REQ-046

Protected classes: `scripts/agk/`, `tests/kit/`, `docs/`, `config/`

## Context

On 2026-12-16 #2522 merged at 12:22:48Z, 53 seconds after #2507 and 4 minutes 16 seconds after #2518, whose ADR-1018
requires every added ADR to have a row in `config/signals.toml`. #2522 added ADR-1029 with no row, and main went red
(#2524): `make governance AGK_BASE=b33f2544` on cdedc7bb exits 2 at `FAIL adrs: ADR-1029 has no row in
config/signals.toml`. The guarded merge (`merge_cleared.py`) checks the would-be merge before it merges (brief #610,
amendment 123): `merge_check` fetches the default branch once, builds the merge on that commit and runs governance and
the pre-merge tests on it for minutes. Then `merge_pull` makes the one `PUT .../merge`, pinned to the head only, and
GitHub merges onto whatever the branch is by then. The lock of rule 9 (`merge_lock`) is a folder of the local checkout,
so the CI merger and a laptop conductor do not share it (`Q-S0039-2`). The kept result of `merge_check_once` is not the
cause: its key holds the default branch's commit, so a result from before a move is never reused.

## Decision

1. **The re-read.** `merge_check` and `merge_check_once` say, through their `seen` list, the default branch's commit
   the would-be merge was built on (for a kept result, the commit it was judged on). After a green check and before
   `merge_pull`, and before `enqueue` in queue mode, `outcome` calls `moved_hold`, which calls `base_moved(repo,
   branch, checked)`: one GET `repos/{owner}/{repo}/git/ref/heads/<default branch>` through the shared reader. When
   the branch's current commit differs from the checked one, nothing is merged or queued and the command prints
   `merge-cleared #<n> <sha12>: held: default branch moved during the check (rule 6)`, exit 3. A read that fails, an
   answer with no commit, or a commit that is not 40 lowercase hex holds as `GitHub cannot be reached for the merge
   (rule 6)`, exit 3; it is never read as unchanged. A check that names no commit holds the same way.
2. **No second run in the same call.** The command does not run the check again after a move: one run per call keeps
   the heavy lock's wait and the run time as today. The next review pass, which lists the head as `cleared, not
   merged`, checks it again on the new branch; in GitHub mode the merger's sweep does the same.
3. **Every path through `outcome`.** The conductor's merge, the owner's merge (`--owner`, on a fresh or a kept
   result), the merge after a conductor lapse (`conductor_lapse_minutes`) and the merge queue (`[flow] merge_queue =
   true`) all get the re-read. With `[flow] auto_merge` off nothing merges and the re-read never runs. `execution`,
   `pr_mode`, `review_mode`, `paused` and `[kit] layout = "plugin"` are not read by it.
4. **The setup and planning merges are unchanged.** `setup_outcome` and `planning_outcome` build the would-be merge
   only to find a conflict (`git merge-tree`, no governance run) and judge the head by its own CI checks, so no
   check of minutes stands between their fetch and their merge call; they get no re-read.
5. **The class stays closed.** `tests/kit/test_merge_cleared_moved.py` drives the conductor, owner, lapse and queue
   paths with a moved branch and asserts no merge or queue call, and reads `merge_cleared.py` to assert that every
   function that runs a would-be-merge check and then calls `merge_pull` or `enqueue` calls the re-read first. A later
   merge path without it fails the kit suite. The fake `gh` of `tests/kit/test_merge_cleared_verdict.py` answers the
   new GET with the test remote's own branch, as GitHub would. Two tests change with this decision: the read budget
   of one cleared merge (`MERGE_READS` in `tests/kit/test_github_direct_transport.py`) goes from 10 to 11 for the one
   GET, and `tests/kit/test_metrics_signals.py` counts the shipped rows dated inside its window as `new`, as it already
   counts them as `declared`, since this ADR's row is the first such row.
6. `docs/guides/auto-merge.md` names the new hold. `config/signals.toml` gets the row ADR-1018 requires: the merger's
   `merger: ... held: default branch moved during the check` comment.

## Consequences

A pull request is merged only onto the default branch commit its governance run saw, but for the seconds between the
re-read and the merge call. A branch that moves during a check costs that pull request one more pass instead of a red
default branch that stops every merge. Each guarded merge makes one more REST read.

## Residual

- 2026-12-16: the window between the re-read and the merge call (seconds) stays open. Two ways to close it are the
  owner's to choose (brief #2535 Question 1): a lock every merger shares, such as a lease on the plan issue, by a later
  brief; or the default branch's ruleset setting "Require branches to be up to date before merging" (the owner's change
  of a ruleset, never a session's; ADR-0387 proposed it and is not Accepted). The brief recommends the setting, with this
  hold kept.
