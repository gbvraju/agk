# ADR-0980: Every shipped playbook meets a checked depth floor for its role

- Status: Proposed
- Date: 2026-12-08
- Deciders: maintainers (the owner's yes on brief #2365, 2026-12-08T09:38Z)
- Related: ADR-0665, ADR-0666, ADR-0680, ADR-0976, ADR-0978, SPEC-0072, SPEC-0038, SPEC-0048, SPEC-0077, REQ-079, brief #2365, brief #2361, brief #2363, plan #661
- Requirements: REQ-079

Protected classes: `scripts/agk/`, `config/`, `tests/kit/`, `tests/kit_dev/`, `agk.toml`, `docs/`, `kit/`

## Context

A playbook's depth was a reviewer's reading. `mobile` shipped with one phase, no layers and an empty test map, and spec
`check` items shipped as `judgement` in `rag-app` and `voice-agent`, each found by reading SPEC-0038 rule 10 by hand.
`check_playbooks.py` checks a playbook's form and that no layer weakens a gate, never its depth.

## Decision

1. **A role per playbook.** `config/playbook-roles.toml` names the role of every shipped playbook: `shape` for a product
   kind, `capability` for a module (`ai-feature`, `voice-agent`), `base` (`default`, `pilot`) exempt. A playbook's own
   optional `role` key wins; another value is refused as `rule 1: <file>: the role is refused (key: role)`, never the
   value. The table gives the role in the kit (it has `kit/manifest.json`) and of a pack's playbook; there a shipped
   playbook with no role fails. A project's verbatim copy of a shipped playbook is held by the kit's own governance.
2. **The floor of a shape.** `[split] brief_order` starts `foundation`; three or more phases; two or more layers and at
   least one `allow`; every layer path a `[testing] map` code; every check gate's `step` in the registry form with its
   module under `scripts/agk/gates/`; no `judgement` gate whose id is in `config/check-gates.txt` (the ids SPEC-0038
   rule 10 marks `check`). **The floor of a capability:** the steps, and three or more `[[discovery]]` items.
3. **Held, then ratcheted.** Each playbook below its floor counts its missing items; `config/agk-baseline/playbook-floor.txt`
   holds the kit's counts today, and only a rise fails, naming each item (a gate by its id, a kit name). The plain
   `check_playbooks.py`, the `playbooks` step of `make governance` and the `governance` job, runs it with no workflow
   change; `--floor` lists each with its count. An adopted project's first run writes its own baseline. A raised line
   is a protected change by the existing baseline rule of `check_protected_changes.py`.

`config/playbook-roles.toml` and `config/check-gates.txt` are installed verbatim (`kit/manifest.json`), as the parity
check requires of a file an installed script reads. SPEC-0072 rule 2 gains the floor by amendment 303.

## Consequences

Six shipped playbooks are held today (`api-service` 1, `cloud-migration` 2, `data-pipeline` 4, `mcp-server` 5,
`multi-agent` 5, `rag-app` 1); each count only falls as its own brief closes it. A new kind starts at web-app's depth.
No playbook is padded to pass.

## Residual

- Q-1208i-1: `rag-app` is a `shape`; a product that only adds retrieval takes `ai-feature` as its capability.
- Q-1208i-2: the numbers are web-app's shape at its minimum; a change is an ADR.
- Q-2365-1: a capability's floor does not read `config/check-gates.txt` (answer 3 names steps and discovery only), so
  `voice-agent`'s `barge-in-fallback-scenarios`, a spec `check` shipped as `judgement`, is not counted.
