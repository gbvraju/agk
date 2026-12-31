# ADR-1093: The gates read the sidecar's records on one tree and the eval names each gate (REQ-079)

- Status: Proposed
- Date: 2026-12-31
- Deciders: maintainers (brief #2691, filed on the owner's word of 2026-12-31T13:14Z: "yes")
- Related: brief #2691, SPEC-0072, SPEC-0054, SPEC-0077, ADR-0681, ADR-0933, ADR-1092, plan #661
- Requirements: REQ-079, REQ-048

Protected classes: `scripts/agk/`, `tests/kit/`, `tests/kit_dev/`, `config/`

## Context

Personal mode keeps a product's records in the sidecar. ADR-1092 laid only the sidecar's `agk.toml` and `config/` over the
head tree and left the records as a residual, so `pins`, `parts`, `licences`, `bom`, `data-model` and `designs` printed
`no stack chosen` or the like, or did not apply. The eval built a tree of its own, which was no repository, so `pins`
found no tracked lock even with the records there. It kept three counts, so a reviewer could not tell which gate failed.

## Decision

1. **The records over the tree.** `personal.lay_settings` also lays the paths of `personal.RECORDS`, each file only where
   the tree has none of that path, so the product's own record wins. A tree with its own `agk.toml` keeps its own records
   and gets nothing of the sidecar, as for the settings.
2. **The list is what the gates read.** Beside the brief's paths it holds `docs/domain`, `docs/glossary.md`, `docs/ai`,
   `docs/test`, `docs/discovery`, where the `architecture-record` step reads the quoted needs answer, and `docs/research`
   and `docs/runs`, which the check of a project's own playbook reads. Briefs and specs are read by no gate and stay out.
   A test compares the list with the paths the gate modules name.
3. **One tree for both.** `personal.gate_tree` makes the tree: the head archive, the settings and records over it, one
   commit of its own. The floor and `eval_run.gates_of` both use it. The eval's `head_tree` still serves the lint and
   accessibility reads.
4. **Gates named.** `gates_of` adds `gates_rows`, one line per gate that failed or did not run, in the runner's words,
   which hold no value. It is in the reviewer's `objective.json` only. A run's record holds numbers and words, so it
   leaves the rows out, as it does `stand_in`.

## Consequences

A personal project's floor and gate can fail on findings they never reported: a version that drifted from the stack
record, a licence outside the list, a data model that lacks a section. With `mode = "adopt"` the records lie over the
merge base's tree too, so what already fails there is held and a new finding fails.

The eval's gate counts are not comparable with those of earlier records. A sidecar with no work type now scores the
default playbook's checks in the eval, as its floor does, with `tests-first: no work type` named. A product with no
commit reads `unknown`.

No setting is added. GitHub and local mode are unchanged: their records are in the repository.

## Alternatives

- Lay the whole `docs/` of the sidecar: rejected, briefs and specs are the method's own and no gate reads them.
- Skip a folder the product already has: rejected, a product with any `docs/adr/` of its own would lose the stack record.
- Keep `gates_rows` in the run's record: rejected, its check refuses a list and the eval table has one cell per value.

## Residual

- 2026-12-31: a product and a sidecar that each hold a stack record under different file names give two records, and
  `pins` then reads no stack as chosen, as in a repository that holds two (due 2027-03-31).
