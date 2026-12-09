# ADR-0986: An MCP server checks each tool contract and its declared scopes

- Status: Proposed
- Date: 2026-12-09
- Deciders: maintainers (the owner's yes on brief #2382, 2026-12-09T10:45Z)
- Related: ADR-0352, ADR-0666, ADR-0677, ADR-0717, ADR-0978, ADR-0980, ADR-0985, SPEC-0038, SPEC-0072, SPEC-0077, REQ-079, brief #2382, brief #2365, plan #661
- Requirements: REQ-079

Protected classes: `config/`, `scripts/agk/`, `tests/kit/`, `kit/`, `agk.toml`, `docs/`

## Context

`mcp-server` was held 5 below the depth floor (ADR-0980): one phase, no `[architecture]`, and the spec `check` items
`tool-schema-contract-tests` and `permission-scopes` (SPEC-0038 rule 10) shipped as `judgement` because no path was named
for the tool files (ADR-0666). ADR-0677 already puts a file contract as JSON under `contracts/`.

## Decision

1. **The path.** A tool contract is one JSON file per tool under `contracts/tools/`: an object with `name`, `description`
   and an object `inputSchema`, the shape of a tool's definition in the protocol (verify, Q-pf-c-1), `outputSchema`
   optional, and a top-level `x-scopes` list. A tool that needs no permission declares `["none"]`, alone (Q-pf-c-2). A
   change of these names is an ADR.
2. **One step, two gates.** `scripts/agk/gates/tool_contracts.py`, step `tool-contracts`, `BY_GATE = True` (ADR-0978).
   For `tool-schema-contract-tests` it fails a folder with no file; a file that does not parse as a JSON object (every
   file under the folder is read, never skipped); a file lacking one of the three keys; a second file with a `name`
   already seen; a file no `[testing] map` entry of `agk.toml` covers by its `code` with a non-empty `tests`. For
   `permission-scopes` it fails a folder with no file; an `x-scopes` that is not a non-empty list of non-empty strings or
   holds `none` beside another scope; and a wildcard (`*` anywhere in an entry). Not run before `docs/architecture.md`
   exists; `counts` gives failures per file (an empty folder counts on the folder). A failure names the rule, the path
   class `contracts/tools/` and the key, never a tool, scope or file (principle 8).
3. **The playbook.** Both gates become `kind = "check"`, `step = "tool-contracts"`, with no `reason`. Three phases,
   `contract`, `tool` (after `contract`) and `join` (after `tool`), `brief_order = ["foundation", "contract", "tool",
   "join"]`, no lane (tools share the server's registration). `[architecture]` holds `contracts` (`contracts/tools/**`),
   `server` (`src/server/**`), `tools` (`src/tools/**`) and `adapters` (`src/adapters/**`); `server` may depend on
   `tools`, `tools` on `adapters` (Q-pf-c-3). `[testing] map` maps `contracts/tools/**` to `tests/contract/tools/**` and
   each `src/<layer>/**` to `tests/<layer>/**`; `always_full = ["contracts/tools/**"]`. mcp-server has no skeleton
   (`scripts/agk/basics.py` `NO_SKELETON`), so no skeleton folder constrains the paths.
4. **The ratchet.** The mcp-server line leaves `config/agk-baseline/playbook-floor.txt`; a later rise fails naming the
   item.

## Consequences

An MCP server project's tool contracts, their tests and their declared scopes are checked on every pull request after
its foundation. The prompt-injection set stays the `injection-set` step. No new setting, so no new refusal; no workflow
change.

## Residual

- Q-pf-c-1: the three keys follow the protocol's tool definition as read when built (verify).
