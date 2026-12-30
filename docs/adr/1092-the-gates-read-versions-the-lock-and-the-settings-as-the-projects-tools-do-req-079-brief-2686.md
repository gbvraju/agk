# ADR-1092: The gates read versions, the lock and the settings as the project's own tools do (REQ-079)

- Status: Proposed
- Date: 2026-12-30
- Deciders: maintainers (brief #2686, filed on the owner's word of 2026-12-30T14:19Z: "yes")
- Related: brief #2686, SPEC-0072, SPEC-0054, ADR-0681, ADR-0742, ADR-0865, plan #661
- Requirements: REQ-079, REQ-048

Protected classes: `scripts/agk/`, `scripts/agk/gates/`, `tests/kit/`, `config/`

## Context

Three readings failed sound projects or checked nothing. `pins` compared versions as text, so `0.170` in the build file
failed against `0.170.0` in the lock. The `uv` reader listed the project's own `[[package]]`, so `licences` reported it
as a package with an unknown licence. The personal floor ran the gate runner on the head tree alone, and in personal
mode the settings are in the sidecar, so it reported `gates ok (0 check gates)`.

The build found a fourth cause under the third: the head tree is written in the sidecar's ignored `cache/`, inside the
sidecar's repository. A step that asks git (`pins` for the tracked files, `secrets`, `bom` for `HEAD`) read the sidecar's
repository, not the tree, so with the settings laid over it `pins` missed a `uv.lock` and `secrets` read no file.

## Decision

1. **Versions by number.** `pins.same_version` compares two versions of numbers and dots with trailing zeros dropped. Any
   other version (`1.2.0rc1`, `1.0.post1`) is compared as written. Both compares of the step use it.
2. **The project's own entry.** `pins.locked` leaves out a `uv` package whose source is `virtual` or `editable` at `.`. A
   local package at another path stays. A test holds one rooted lock per reader, so a new reader must say how its format
   names the project.
3. **Settings over the head tree.** `personal.gates_step` lays the sidecar's `agk.toml` and `config/` over the tree. A tree
   with its own `agk.toml` keeps its own settings and gets nothing of the sidecar. In an installed layout with no
   playbooks or `config/standards.toml`, the tree gets this kit's, as the eval's lint step does, since a sidecar holds no
   copy; a clean layout reads the plugin's.
4. **The tree is its own repository.** `gates_step` makes it a git repository with one commit of all its files. A calling
   hook's git variables are left out for the whole gate run, so the clone is never written.
5. **In `mode = "adopt"` the base's findings are the baseline.** The tree is new on every run, so a baseline written from
   the head would hold each new finding. The gates run on the merge base's tree first; a baseline it writes is used where
   the head tree has none, and a committed one wins. SPEC-0072 rule 7 then holds: what exists is held, a new finding fails.
   Only this mode needs a base: `gates_step` without one is refused there (setting: mode), never held as a first run.

## Consequences

In `mode = "adopt"` the personal floor runs the gates twice. A gate that first applies on the head (its record is added by
the change) has no base baseline, so its findings are held as an adopted project's first run holds them.

A personal project's floor and gate can now fail on findings they never reported, a committed secret file first. A
sidecar with no `[delivery] work_type` runs the default playbook's checks. No setting is added, and the runner, the CI
job and `prepush` are unchanged but for decisions 1 and 2.

## Alternatives

- Compare by PEP 440 in full: rejected, the brief keeps a version with letters as written, and npm has other rules.
- Hide the sidecar's repository from git instead of decision 4: rejected, `bom` needs a commit to read.
- Write the first baseline into the sidecar instead of decision 5: rejected, the floor would change the person's
  committed records.
- Lay the sidecar's stack record over the tree too: not in the brief; the answer to Q-2686-1 keeps it out and
  leaves it to a separate brief, for the personal gate and the eval's objective together.

## Residual

- 2026-12-30: in personal mode the stack record is in the sidecar's `docs/adr/`, so `pins`, `bom` and `licences` print
  `not run` or do not apply there until a separate brief lays the record over the tree (due 2027-03-31).
- 2026-12-30: `scripts/agk/gates/parts.py` still compares the parts record's versions as text; it is outside the brief
  (due 2027-03-31).
