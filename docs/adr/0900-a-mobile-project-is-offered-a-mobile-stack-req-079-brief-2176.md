# ADR-0900: A mobile project is offered a mobile stack, not a Python web server (REQ-079)

- Status: Proposed
- Date: 2026-11-29
- Deciders: maintainers (the owner's word on brief #2176, 2026-11-29T14:23Z: "Yes")
- Related: brief #2176, ADR-0671 (brief #1591), ADR-0817 (brief #1974), ADR-0666, SPEC-0072, SPEC-0057, SPEC-0077,
  #1770 (PB-06), plan #661
- Requirements: REQ-079

Protected classes: `config/`, `tests/kit/`

## Context

ADR-0671 decision 3 made `config/stack-defaults.toml` hold one `[[default]]` row per shape and proposed three rows,
`default`, `web-app` and `data-pipeline`; its residual left the other shapes of `playbook_format.WORK_TYPES` on the
`default` row "until a maintainer adds theirs". On main at c9abd2e4 the file has no `mobile` row
(`grep -c 'work_type = "mobile"' config/stack-defaults.toml`: 0), so `engines.py stack-write` in a project declaring
`[delivery] work_type = "mobile"` writes Option A as `python-pyproject`, "one small Python application with a file
database, on one machine". The live mobile pilot of 25 Nov (#1770, PB-06) met exactly that for an offline phone app,
and the owner chose React Native by hand. The `node` stack already has a standards entry (ADR-0817) and a parts
catalogue (`config/parts/node.toml`); the kit has neither for Dart.

## Decision

1. `config/stack-defaults.toml` gains one row, `work_type = "mobile"`, `stack = "node"`: one React Native app in
   TypeScript for Android and iOS, its data kept on the phone and working offline, with the four effects and a reason
   in the file's plain voice. This adds a row to ADR-0671 decision 3; its other rows are unchanged.
2. The row's `build_speed` keeps the phrase "code checks for this choice come later", as every row does and
   `test_every_default_row_names_a_known_stack_and_shape` asks (ADR-0671 decision 4); whether that phrase still holds
   for a stack with a standards entry is Q-2176-2, left to the maintainers.
3. Nothing else changes: `engines.py recommended_option` already takes the row of the declared work type, a pack's or
   the project's own `mobile` row replaces the kit's (`packs.files`, SPEC-0077 rule 5), a committed tree with another
   stack is kept (SPEC-0057, so a Flutter tree stays `dart-pub`), and an existing stack record is not rewritten.
4. The class stays closed: a test asserts that every work type of `design_usability.SCREEN_WORK_TYPES` has a row, so
   a new screen work type without a stack row fails.
5. Path classes changed: `config/` (the row) and `tests/kit/` (the tests). No code, workflow, label or check changes.

## Consequences

A project that declares `mobile` and has no stack yet is offered React Native with TypeScript as Option A; every other
work type is offered what it was before. GitHub, local and personal modes, solo or team, write the same proposal.

## Residual

- Q-2176-1: Flutter instead of React Native; read as React Native, since the kit has Node standards and parts and none
  for Dart (due 2026-12-31).
- Q-2176-2: the "code checks for this choice come later" phrase on rows whose stack has a standards entry (due
  2026-12-31).
