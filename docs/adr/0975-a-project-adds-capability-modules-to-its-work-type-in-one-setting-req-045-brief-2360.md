# ADR-0975: A project adds capability modules to its work type in one setting

- Status: Proposed
- Date: 2026-12-08
- Deciders: maintainers (the owner's yes on brief #2360, 2026-12-08T09:38Z; amendment 301 approved 09:39Z)
- Related: ADR-0312, ADR-0790, ADR-0804, ADR-0974, SPEC-0038, SPEC-0048, SPEC-0072, SPEC-0074, REQ-045, brief #2360, plan #661
- Requirements: REQ-045

Protected classes: `scripts/agk/`, `kit/`, `tests/kit/`, `agk.toml`, `docs/`

## Context

Only a playbook file could name modules (SPEC-0048 rule 23), and `[delivery]` held `work_type` alone, so a project that
combines two shipped kinds, a mobile app that records voice and summarises it, had to write a derived playbook and its
research record (SPEC-0048 rule 22) for that one use case.

## Decision

1. **The setting.** `[delivery] modules`, a list of shipped playbook names (`playbook_format.WORK_TYPES` with a file on
   disk), default `[]`, read by `playbook_format.declared_modules(root)`, listed in `config.TABLE_KEYS` and written
   commented in `kit/templates/agk.toml` beside `work_type`. It lands like `work_type`: with an ADR, on the owner's choice.
2. **One composition.** For the declared playbook only, `check_playbooks._layers` is `default`, the playbook's own
   `modules`, each declared module not already taken, the pack layers beneath, then the playbook; `check_domains.compose`
   adds the domain packs after, as before. Each gate and evidence item keeps its first place and a later layer never
   weakens it (SPEC-0038 rule 4). Every other playbook checked composes as before.
3. **Discovery.** `grill._own` appends each declared module's grill items after the work type's, an id held earlier kept
   at its first place, when the playbook read is the declared one. A module brings no phases, split or lanes
   (`Q-1208d-2`).
4. **Refusals.** A list that is not a list of strings, a repeat, the work type itself, a name not shipped (`default`
   among them), a module that names modules, and `modules` with no `work_type`: `playbook_format.declaration` returns no
   work type and `rule 5: agk.toml: the [delivery] table is refused (setting: delivery.modules)`, never the value, so
   `check_playbooks.py`, `doctor.py` and every reader of the declaration fail closed.
5. **Shown.** `doctor.py` prints `modules: <names>` right under the work type line, nothing when the list is empty.

## Consequences

A mixed product declares its capabilities in one line with no derived playbook; every gate of each module applies through
`run_gates.py` and the stack skeleton, which read the same composition. A module removed later stops applying; its baseline
lines leave by the ratchet as today. `uninstall.py` removes the key with the table through `config.TABLE_KEYS`.

## Residual

- `Q-1208d-3`: the steward proposing modules from the person's words is a follow-up brief.
- SPEC-0038 rule 5 changes by amendment 301, applied word for word by a later pull request.
- `kit/hashes.json` is left to the maintainers' release step (session rule 14).
