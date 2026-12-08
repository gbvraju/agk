# ADR-0981: Before the foundation, one solution record maps every critical need to a part or a sourced recommendation

- Status: Proposed
- Date: 2026-12-08
- Deciders: maintainers (the owner's yes on brief #2366, 2026-12-08T09:38Z)
- Related: ADR-0681, ADR-0975, ADR-0980, SPEC-0072, SPEC-0073, SPEC-0074, SPEC-0077, SPEC-0048, REQ-079, brief #2366, brief #2360, plan #661
- Requirements: REQ-079

Protected classes: `scripts/agk/`, `config/`, `skills/`, `tests/kit/`, `tests/kit_dev/`, `agk.toml`, `docs/`, `kit/`

## Context

The analysis that turned "a mobile app that records voice and summarises it" into a shape, two capabilities, a domain
and a stack was done by hand in chat. SPEC-0072 rule 8's standard screen shows one composed playbook's gates and layers;
it names no capability, no domain pack and no need that no shipped part covers. `config/forms/` holds the architecture,
parts and domain forms, and no form joins them into one solution view.

## Decision

1. **The record.** `docs/solution.md`, from the form `config/forms/solution.md`, is written by `python3
   scripts/agk/solution.py draft --answers FILE` from the grill's answers and `agk.toml`: `Grill:` the answers file,
   `Critical:` the answered critical grill ids (the record carries them, since the grill keeps its answers file outside
   the repository),
   `## Shape` (`[delivery] work_type` and the first answer of its own grill items), `## Capabilities` (each of
   `[delivery] modules` and its answered items), `## Domain` (each of `[domain] packs`), `## Stack` (the Accepted stack
   record's ADR, else `not chosen yet`) and `## Needs`: one row per answered critical grill item naming every part whose
   grill holds it, in composition order (`shipped <playbook>`, `domain <slug>`; `pack <id>` of `[packs] use` by hand),
   the first winning, or `gap`. The draft refuses a project with no work type and never overwrites without `--replace`.
2. **A gap is an expert recommendation, sourced.** A `gap` row (a `--gap` id, or a need no part holds) carries
   `Options:` (two or more, `;` apart), `Trade-offs:`, `Source: <URL> (accessed YYYY-MM-DD)` from `steward_owner.py
   research` on the person's permission, and `Recommendation: ... (verify)`; never from model memory (SPEC-0077 rule 7).
   It becomes a derived gate (SPEC-0048 rule 22) or a kit brief offered to the owner.
3. **The check.** `solution.py check`, files only, and `check_playbooks.findings` beside the domain check (the
   `playbooks` step of governance and prepush, no workflow change), fail a missing record while the foundation is
   pending (a declared work type, a planned brief file `Kind: foundation` under `docs/plan/briefs/` and no
   `docs/architecture.md` yet), a missing section, a missing `Critical:` line or an id on it
   that is not a critical grill item of the composed playbook, a critical answer with no row (the ids of `Critical:`
   and of a committed `Grill:` file inside the project; a path outside the checkout is never read), a part not shipped, installed or declared, and a gap with fewer than two options or no dated
   source; each line `rule 8: docs/solution.md: <what> (section: <section>)`, never a value.
4. **Shown and confirmed.** `steward_owner.standard_screen` adds, in solo mode, at most two plain lines of 100
   characters or fewer (the product in words, and how many needs have no ready part) and, in team mode, the record's
   rows; the one yes of rule 8 confirms the record with the standard, and in team mode only a spec approver's yes
   counts, as today. The yes's `Setup: standard: confirmed` entry ends ` (solution <digest>)`, the first 16 hex digits
   of the record's SHA-256; `confirmed` holds only while one such entry names the record's current digest, so a record
   edited after the yes asks the yes again, as the inventory sign-off names its head, and the check still passes.
5. **Installed.** `solution.py` and the form are installed verbatim (`kit/manifest.json`); the `stack` skill drafts the
   record before the options.

SPEC-0072 rule 8 gains the record by amendment 304.

## Consequences

A combined product's needs are analysed by one drafted, checked and confirmed record, not by hand. A project that already
has its architecture record, or has planned no foundation brief yet, needs no new file; one that writes a record is held to it. No new `agk.toml` key.

## Residual

- Q-1208j-1: in team mode the steward drafts a gap's recommendation and a spec approver's yes confirms it.
- Q-1208j-2: the record links to the architecture record's `## Quality scenarios`; it does not replace them.
- Q-2366-1: "once `[delivery] work_type` is set and before the foundation brief merges" is read from files as a
  declared work type, a planned `Kind: foundation` brief file and no `docs/architecture.md`; a project with that
  record (an adopted one, answer 5's baseline) or with no planned foundation brief is not held to a record.
- Q-2366-2: answered by the conductor's verdict on e6ca6a6 (answer 7 is part of the approved brief): decision 4's digest.
