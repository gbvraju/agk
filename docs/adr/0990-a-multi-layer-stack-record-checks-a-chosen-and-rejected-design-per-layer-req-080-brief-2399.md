# ADR-0990: A multi-layer stack record checks a chosen and a rejected design per layer

- Status: Proposed
- Date: 2026-12-09
- Deciders: maintainers (the owner's yes on brief #2399, 2026-12-09T19:26Z)
- Related: ADR-0666, ADR-0801, ADR-0808, SPEC-0072, SPEC-0073, REQ-080, brief #2399, brief #1952, plan #661
- Requirements: REQ-080

Protected classes: `scripts/agk/`, `tests/kit/`, `tests/kit_dev/`, `kit/`, `agk.toml`, `docs/`

## Context

SPEC-0073 rule 8 has the stack skill compare `[quality] designs` interface designs for each layer when the composed
`[architecture]` has more than the single default layer `src`, and keep the rejected design in the stack ADR's
`## Designs compared` section (brief #1952, ADR-0808). The section and the skill wording shipped, but no script reads the
section: `engines.py stack-check` is outside governance and never read it, so a three-layer record with no comparison
passes every pull request. The rule was asked, never checked.

## Decision

1. **The step.** `scripts/agk/gates/designs.py`, step `designs`, the second of `run_gates.py`'s `QUALITY_STEPS` (after
   `glossary`), so it runs in governance, local evidence and personal mode with no workflow change. It reads the newest
   `docs/adr/<n>-stack-options.md` by number, the composed layers (`layers.architecture`) and
   `config.quality_settings(root)["designs"]`. With more than one layer, or one other than `src`, the section holds one
   line per layer, `- <layer> layer: chosen: <design>; rejected: <design> (<why>)`, or with `designs = 1`
   `- <layer> layer: chosen: <design>; one design (designs = 1)`. It fails: no section; a layer with no line; a bullet
   not in the form; with `designs = 2` a rejected design empty or the same as the chosen (its `(<why>)` aside); a line
   naming a layer the playbook lacks, or a layer twice. With `src` alone, or no layers, a section holding a line fails.
   Lines are matched by layer name, in any order; an indented line continues its bullet; CRLF reads as lines.
2. **When it runs.** Where a work type is declared or a stack record exists, so the kit's own output is unchanged. No
   record prints `not run designs: no stack options yet`. An Accepted record is a note until its next edit sets it back
   to Proposed (Q-2399-2, brief answers 2 and 7), the hold amendment 236 gives `QUALITY_SECTIONS`, so existing projects
   pass unchanged and a layer added after acceptance fails only on that edit. A Proposed record is always checked.
3. **The skill.** `engines.py stack-check` adds the same failures, so the person sees them before the pull request;
   with a refused `[quality]` table it prints `not run engines-stack designs: <refusal>`, as it does for the domain
   fit, and governance's step fails on it. `stack_problems` is otherwise unchanged.
4. **Refusals.** Each failure names `SPEC-0073 rule 8`, the path class `docs/adr/` and the key, `quality.designs` (the
   section and the line's form) or `architecture.layers` (a layer missing, unknown or twice), never a layer, design or
   file (principle 8). A refused `[quality]` table fails with `config.quality_settings`' own refusal, naming its key.

## Consequences

Every multi-layer project records a rejected interface design per layer, checked on every pull request. No new setting,
no new run, no workflow change. Whether the rejected design was a real alternative stays the reviewer's judgement.

## Residual

- Q-2399-1: a check, not a judgement: a missing line is a file fact.
- Q-2399-2: an Accepted record is a note until its next edit.
