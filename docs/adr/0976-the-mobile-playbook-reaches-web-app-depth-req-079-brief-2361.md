# ADR-0976: The mobile playbook reaches web-app depth: lanes, four layers, a test map and drawn permission states

- Status: Proposed
- Date: 2026-12-08
- Deciders: maintainers (the owner's yes on brief #2361, 2026-12-08T09:38Z)
- Related: ADR-0902, ADR-0906, ADR-0665, ADR-0668, SPEC-0038, SPEC-0037, SPEC-0072, SPEC-0077, REQ-079, brief #2361, brief #2178, plan #661
- Requirements: REQ-079

Protected classes: `config/`, `scripts/agk/`, `tests/kit/`, `agk.toml`, `docs/`

## Context

`config/playbooks/mobile.toml` was shipped with its gates only: one phase `build`, no lane, `[testing] map = []` and no
`[architecture]`, while `web-app.toml` carries five phases with two parallel lanes and four layers with their allowed
directions (SPEC-0072 rules 2 and 5). A mobile build therefore got no layer check and no test map. The inventory reads a
screen's offline state (brief #2178, ADR-0902), but no field names a phone permission (microphone, camera, location,
notifications) or the screen the person sees after denying it, the first screen a voice app needs.

## Decision

1. **Phases and lanes.** `foundation`, `screens`, then `ui` and `services` in two parallel lanes, then `device`;
   `[split] brief_order = ["foundation", "screens", "ui", "services", "device"]`, the lanes ordered after `screens` and
   `device` after both.
2. **Layers.** `ui` (`app/**`, `src/ui/**`), `features` (`src/features/**`), `data` (`src/data/**`), `platform`
   (`src/platform/**`: native modules and device services); `allow`: `ui` to `features`, `features` to `data` and
   `platform`, `data` to `platform`. Each layer path is one code of a suggested `[testing] map` (`profile = "balanced"`,
   `always_full = ["src/platform/**"]`), as `playbook_format.py` requires. The layers are paths; the stack record still
   chooses the stack (SPEC-0072, SPEC-0077 rule 7).
3. **Permission states.** A screen of the inventory may carry `- Permission <name>: <purpose>`. With `[delivery] work_type
   = "mobile"`, `design_inventory.permission_problems(root)` fails a permission with no purpose (empty or `n/a`), a name
   that is not a lower-case slug, and a screen that asks one with no `- State denied: yes` (`n/a` refused: the person can
   always deny). `check_design.py`'s inventory check runs it beside the offline check, and a new mobile gate
   `permission-states` (`check`) runs it as its own step `permission-states`, counted per file, so `mode = "adopt"` holds
   it on the baseline and then ratchets (SPEC-0072 rule 7). A refusal names the rule and the screen (inventory check) or the
   rule and the path class `docs/design/` (gate), never a permission or a value.

SPEC-0038 rule 10 gains the mobile shape and the `permission-states` check by amendment 302. No new key, no workflow change.

## Consequences

A mobile project composes five phases, two lanes, four layers and a map, so the `layers` step and the test plan read its
code. A screen that asks a permission and draws no denied state fails before it is built; a project that asks none
passes. Other work types are unchanged.

## Residual

- Q-1208f-1: a Dart (Flutter), Swift or Kotlin standards pack is not part of this build; packs come by SPEC-0077.
- Q-1208f-2: the layer paths are the common React Native and Expo shape; another shape changes them in its own pack.
- Q-2361-1: the brief named the gate's step `design`; the runner runs a step once per gate that names it, so a shared step
  would report each failure under both gates. The gate has its own step; the inventory check runs both readers.
