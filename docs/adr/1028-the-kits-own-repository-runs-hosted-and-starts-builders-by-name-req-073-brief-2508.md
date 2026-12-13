# ADR-1028: The kit's own repository runs hosted and starts builders by name, so the cloud loop is never held by a dead slot

- Status: Proposed
- Date: 2026-12-13
- Deciders: maintainers (brief #2508, filed on the owner's word in the steward chat, 2026-12-14 IST)
- Related: ADR-0626, ADR-0402, ADR-0237, ADR-1026, brief #1471, brief #776, brief #2491, brief #2508, SPEC-0064 rule 13, SPEC-0034 rule 1, plan #661
- Requirements: REQ-073

Protected classes: `agk.toml`, `docs/`, `tests/kit/`, `tests/kit_dev/`

## Context

The kit's own repository runs its loop in cloud sessions (SPEC-0064 rule 13: the launcher is the supervisor), but keeps
two settings made for a laptop: `execution = "local"` (brief #1471, ADR-0626, so that the repository could go private)
and `[flow] builder_start = "assign"` (brief #776, ADR-0402, for slot tasks). On 2026-12-13 five briefs were held for
24 hours by `Assign:` lines to slots that no task runs, and `autopilot.py jobs` printed `jobs: none`; `cloud.py plan`
refuses a local-mode project naming `execution` (ADR-1026, `Q-B38-3`); and #2502 waited three hours for a local record
that a cloud container does not keep. The repository is still public, all nine workflows are active and the ruleset
`Main` already requires `governance` and `proof`.

## Decision

1. **Hosted.** This repository's `agk.toml` sets `execution = "hosted"`: CI's `proof` and `governance` are the gate
   again, `cloud.py plan` prints the plan, verdicts name CI and a body carries `Secret-scan: deferred to CI`.
   `required_checks`, `auto_merge`, `auto_merge_method` and every other key stay as they are; no workflow or ruleset
   changes.
2. **Builders start by name.** `[flow] builder_start = "start"`: no `Assign:` line holds a brief, the plan's `start`
   list feeds `autopilot.py jobs`, and `doctor.py`'s `slot-schedule` check reads nothing. `assign = "next"`,
   `auto_start` and `launch_adapter` stay (`Q-B39-1`).
3. **The guide.** `docs/guides/local-mode.md`, "A kit's own repository goes private", says that this repository went
   back to hosted on this brief and why; the rest of the section stays as the way back.
4. **The class stays closed.** `tests/kit/test_cloud_plan.py` reads this repository's own `agk.toml` and asserts that
   `cloud.py plan` does not refuse it, that `builder_start` is not `assign`, that the slot-schedule check passes with no
   read, and that a pending `Assign:` line leaves its brief in the plan; each message names brief #2508.
5. **The tests that pinned the old values follow.** The tests that read this repository's `execution` or
   `builder_start` (`test_kit_repo_local_mode.py`, `test_merger_lapse.py`, `test_plan_holders.py`,
   `tests/kit_dev/test_local_permissions.py`) assert the new values, and `test_role_commands.py` judges the forms a role
   runs in local mode only (`route.py --all`, `evidence.py check`) in a local-mode project, as its own test of the
   execution setting already does; no guard changes.

## Consequences

The launcher's builds and the conductor's merges no longer wait on slot tasks or local records; a public repository's
Actions minutes are not billed. Customer projects are unchanged: this is the kit's own repository's `agk.toml`. Going
private later takes `local_mode.py enter` again, and the cloud loop would then need its own answer (`Q-B38-3`,
`Q-B39-2`).

## Residual

- 2026-12-13: `Q-B39-1` (`auto_start` and the Windows `launch_adapter` kept for the owner's laptop) and `Q-B39-2` (the
  owner's direction of 2026-11-17 to go private) stay open with the brief's recommendations; the steward refreshes the
  cloud tasks from `cloud.py plan` on the owner's yes after the merge.
