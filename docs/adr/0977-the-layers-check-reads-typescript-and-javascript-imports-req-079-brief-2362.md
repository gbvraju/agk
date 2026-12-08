# ADR-0977: The layers check reads TypeScript and JavaScript imports

- Status: Proposed
- Date: 2026-12-08
- Deciders: maintainers (the owner's yes on brief #2362, 2026-12-08T09:38Z)
- Related: ADR-0668, ADR-0680, ADR-0739, ADR-0767, SPEC-0072, REQ-079, brief #2362, plan #661
- Requirements: REQ-079

Protected classes: `scripts/agk/`, `tests/kit/`, `agk.toml`, `docs/`

## Context

The `layers` step (ADR-0668) reads Python only: with an Accepted stack record whose runtime is `node`, it printed
`not run: no reader for node` (brief #1588 `Q-1`). Every web and mobile product the kit's playbooks shape chooses the Node
stack, so the `[architecture]` directions of `web-app.toml`, and of any mobile layer set, were never checked.

## Decision

1. **The reader.** For a `node` runtime, `scripts/agk/gates/layers.py` reads each `.ts`, `.tsx`, `.js`, `.jsx`, `.mjs` and
   `.cjs` file of a layer (the Node pack's suffixes), less hidden folders, `node_modules/` and the Node pack's build folders.
   It drops comments and template strings, then collects with fixed, statement-anchored patterns the literal specifier of
   `import ... from`, `import "x"`, `export ... from`, `require("x")` and `import("x")`; `import type` counts as an import.
   Standard library only: no JavaScript parser, no Node, no network.
2. **Resolution.** A relative specifier resolves against the file's folder; the target's layer is that of the first of the
   path, the path with each suffix, or its `index` file that a layer's glob matches. A specifier that matches a
   `compilerOptions.paths` alias (one `*`, the longest prefix first) of the root `tsconfig.json`, read through the Node
   pack's reader with its `extends` chain and `baseUrl`, resolves through the first target that names an existing file. Any
   other specifier is a package: in no layer, never a finding. A direction with no `allow` entry fails as for Python, naming
   both layers and the glob, never a file.
3. **Unread is not a pass.** A `require()` or `import()` whose argument is not one literal string, and an alias whose
   targets name no file, fail as `an unread import` in the file's layer; an undecodable file fails as an unread file.
4. **Unchanged.** A `python` runtime reads as before; adopt counts per file and ratchets (SPEC-0072 rule 7); `--draft` now
   also prints the Node import directions. No new key, so no new refusal.

## Consequences

A Node project's `run_gates.py` and prepush check its layer directions, where they printed `not run`. A project whose code
crosses a layer today fails at once, or, adopted, starts on its baseline. A regular expression literal holding a quote can
hide an import from the reader; that is a known limit of a pattern reader.

## Residual

- Q-1208g-1: a monorepo with several `tsconfig.json`: only the root config's aliases are read; an alias that only a deeper
  config declares reads as a package (it cannot be told from one), not as an unread import.
