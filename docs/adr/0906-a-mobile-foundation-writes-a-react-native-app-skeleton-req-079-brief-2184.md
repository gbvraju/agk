# ADR-0906: A mobile foundation writes a React Native app skeleton with strict TypeScript and React rules (REQ-079)

- Status: Proposed
- Date: 2026-11-29
- Deciders: maintainers (the owner's yes on brief #2184, 2026-11-29T14:50Z)
- Related: brief #2184, ADR-0674 (brief #1594), ADR-0817, ADR-0886, ADR-0900 (brief #2176), ADR-0902, SPEC-0072,
  SPEC-0076, plan #661
- Requirements: REQ-079
- Amends: ADR-0674 (decision 1), ADR-0817 (decision 1)

Protected classes: `scripts/agk/`, `config/`, `kit/`, `tests/kit/`, `tests/kit_dev/`

## Context

ADR-0674 gave the foundation's basics three shapes, all on the Python stack, so `basics.py write` in a project
declaring `[delivery] work_type = "mobile"` printed `not written: basics: no skeleton for this work type yet`, and
since ADR-0900 makes `node` the mobile stack, the first feature of a phone app started from an empty tree. The node
floor of `config/standards.toml` (ADR-0817) holds `eslint:recommended` only, with no React or React Native rule.

## Decision

1. `basics.py` gains the shape `app` for `mobile` on the `node` stack. It writes, from
   `config/forms/skeleton/react-native/`, an Expo-managed React Native app in TypeScript (Q-2184-1): `App.tsx` with a
   bottom tab per screen of the signed inventory (its digest has an `inventory` row), one Home screen without one;
   per screen `src/screens/<Name>Screen.tsx`, a stub that renders each drawn state with `offline` always among them
   (ADR-0902), and `src/screens/__tests__/<Name>Screen.test.tsx`, one passing test file; `src/OfflineBanner.tsx`;
   `app.json` (the project's name only); a strict `tsconfig.json` with `allowUnreachableCode` off, which the
   floor's `no-unreachable` row needs under typescript-eslint; `eslint.config.mjs`, the flat config ESLint 9 and
   later read, holding the recommended floor and the React rules; `.prettierrc`; `jest.config.js` (`jest-expo`).
2. A standards entry's `rules` takes an optional `work_types` table, a work type of `playbook_format.WORK_TYPES`
   to the codes it adds. The node entry adds, for `mobile`, `react-hooks/rules-of-hooks`,
   `react-hooks/exhaustive-deps` and `react-native/no-inline-styles`. `node_pack.floor` holds them for that work
   type alone, and a playbook entry that replaces the node entry may not drop them (`check_playbooks._codes`). A
   `work_types` of another form is refused as a `rules` table out of the format, naming the key.
3. The packages the skeleton imports are rows of the parts record, not of `basics.py` (Q-2184-2): SPEC-0076 rule 5
   keeps versions out of the catalogue and rule 8 writes `package.json` from the confirmed record through
   `engines.py stack-files`. `write` prints one `next:` line naming each skeleton package that `docs/parts.md`
   names in no row. `config/parts/node.toml` gains five sourced, dated `alternative` rows, each with no version:
   `react-native` and `expo` (`ui-components`), `@react-navigation/native` (`routing`), `jest`
   (`unit-tests`) and `@testing-library/react-native` (`e2e-tests`).
4. Settings: `mode = "adopt"` and a personal sidecar (`[personal]`) write nothing and propose each missing part
   as one plain question; an existing file is kept; another stack, or a Flutter tree (`pubspec.yaml`), gets
   `not written: basics: no skeleton for this stack yet (setting: stack record)`.
5. The class stays closed: `basics.NO_SKELETON` names each work type with no shape, and a test asserts that every
   work type with a `config/stack-defaults.toml` row is in `SHAPES` or `NO_SKELETON`, and that the two cover
   `WORK_TYPES` without overlap.
6. Path classes changed: `scripts/agk/` (`basics.py`, `gates/node_pack.py`, `playbook_format.py`,
   `check_playbooks.py`), `config/` (the forms, `standards.toml`, `parts/node.toml`), `kit/` (the forms listed
   in `kit/manifest.json`), `tests/kit/` and `tests/kit_dev/` (the manifest test's list of installed single files).
   No workflow, label or check change; no network in any check.

## Consequences

A mobile project's foundation starts from an app that type-checks, lints, formats and passes its tests with the kit's
own node pack, and the React rules are a floor a project config cannot drop. A web app and a Python project are
unchanged.

## Residual

- 2026-11-29: Q-2184-1, Expo-managed or bare React Native; read as Expo-managed, bare stays the person's choice in the
  stack record.
- 2026-11-29: Q-2184-2, whether the skeleton writes the parts record and the build file itself; read as SPEC-0076 rules 5
  and 8 say, so the record holds the versions and `stack-files` writes `package.json`.
- 2026-11-29: the device's network state behind the offline banner needs a part of its own; until a later brief, `App.tsx`
  holds it in one marked line.
