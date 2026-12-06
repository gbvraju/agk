# ADR-0943: After a new idea the steward goes straight to the vision, and setup waits until it is needed (REQ-073)

- Status: Accepted
- Date: 2026-12-02
- Deciders: maintainers (the owner's word on brief #2277, 2026-12-01T20:59Z: "Yes, file the idea first brief with amendments 284 and 285")
- Related: brief #2277, SPEC-0066, SPEC-0065, amendment 284, amendment 285, ADR-0664, ADR-0624, ADR-0930, ADR-0938, plan #661
- Requirements: REQ-073

Protected classes: `scripts/agk/`, `skills/`, `tests/kit/`

## Context

On the owner's live first run of 2 Dec the person spent about 70 minutes on setup (the GitHub commands, `/agk:init`,
the setup questions, WSL, containers and three setup pull requests) before the first vision question. The first-run
guide offered GitHub and the whole of SPEC-0065 right after the idea because the `vision` skill needed an installed
repository. The machine is first needed by the builders and the conductor, after the plan is approved.

## Decision

1. **The vision before the repository.** `day_zero.py draft` makes a draft folder in the person's Claude folder
   (`agk-day-zero/<folder hash>-draft`), never inside the opened folder (refused naming `--root`), with the kit's
   playbooks, so `engines.py vision-write|vision-check --root <draft>` and `grill.py questions|record|ready --root
   <draft>` run there. The person's yes to the vision is kept as the day-zero answer `vision-yes`, with its UTC time.
2. **The repository at the vision yes.** `day_zero.py offer` prints `offer: vision` for a folder that is not a
   repository until `vision-yes` (or `setup-first`, the person's wish to set up first) is kept, then `offer: github` as
   before. `day_zero.py write --draft <draft>` carries `constitution/vision.md`, `docs/adr/*-project-charter.md` and
   `docs/discovery/*.md` into the setup change beside `docs/sources/day-zero.md`, only once `vision-yes` is kept
   (refused naming `vision-yes`, nothing written), never over an existing file.
3. **Setup in two parts.** `setup.py plan` and `ask` take `--part project` (the `clone` and `kit` rows, the project and
   team lines; where the work runs, solo or team, autopilot) or `--part machine` (the tools, WSL, the engine, the
   mobile and proof rows, sizing and roles; the engine and Windows questions); no `--part` shows both, as before.
4. **The machine waits for the plan.** `steward.py start` prints `setup: machine waits for the approved plan` until
   `docs/plan/baseline.json` exists (the approved plan, as `plan_status.py` reads it); not in personal mode, nor with
   `[steward] setup_first = true`. The line comes after the others and does not hold the onboarding question back.
5. **`[steward] setup_first`**, a switch, `false` unset; another value is refused naming `steward.setup_first`.
6. The first-run guide, the `vision`, `start` and `setup` skills say the new order. Amendments 284 (SPEC-0066 rule 8)
   and 285 (SPEC-0065 rules 2 and 8) propose the spec lines; this ADR applies nothing to the specs.

## Consequences

A person reaches the vision within minutes of the idea, and the machine is set up once, when building is about to
start. A folder that is already a repository, personal mode and `execution = "hosted"` behave as before.

## Residual

- 2026-12-02: the charter's number is the draft's; when the installed project already holds that ADR number, `write`
  refuses rather than overwrite, and the steward renumbers it in the setup change (a later brief may automate it).
- 2026-12-02: `agk.toml`'s `[[testing.map]]` does not yet name the two new test files (the brief's `Touches:` does not
  name `agk.toml`); CI's proof runs them in full.
