# ADR-0936: The rehearsal record is written and accepted on the owner's yes, and setup names the layout (REQ-078)

- Status: Accepted
- Date: 2026-12-02
- Deciders: maintainers (the owner's direction in the steward chat, 2026-12-01T19:32Z: "Yes, file the clean layout brief")
- Related: brief #2268, brief #1459 (ADR-0617), brief #1603 (ADR-0683), brief #1456 (ADR-0614), brief #2243, brief #2043 (ADR-0847), plan #661
- Requirements: REQ-078

Protected classes: `scripts/agk/`, `skills/`, `tests/kit/`, `tests/kit_dev/`, `agk.toml`

## Context

On 2 December the owner's first real product got the installed layout (254 files, 142 kit scripts, 8 workflows)
without a word from the steward. The clean layout of SPEC-0071 is held by the rehearsal proof of rule 11, and
`rehearsal.py check` (ADR-0617) reads a record that no command writes and no step accepts, so `init --layout plugin`
(ADR-0683) refuses for ever and the steward falls back to the installed layout silently.

## Decision

1. **The record is written, never typed.** `rehearsal.py record --installed FILE --clean FILE` reads two run
   summaries (JSON: `dates`, `briefs` and the four figures of rule 11 by name) and writes the `### Rehearsal record`
   table into SPEC-0071's Proof section. It refuses, naming the figure and never a value, a summary with a missing
   figure or dates, or with briefs that are not the same five as the other run's; it refuses to rewrite an accepted
   record; it never writes an `Accepted:` line. A clean figure worse by more than 10% is written, and `check` fails it.
2. **The acceptance is the person's yes** (`Q-2268-1`). `rehearsal_accept.py <YYYY-MM-DD> --said FILE --at <UTC time>
   [--by LOGIN]` writes `Accepted: <date> by the maintainers` only when the record passes `check` but for its
   acceptance and the words are a plain yes (in team mode a `spec_approvers` login), through the same
   `steward_owner.yes_of` and `steward_voice.is_yes` that `eval_record.py accept` uses (ADR-0847), and records one
   `Setup` entry; any other reply writes nothing. It is its own script, not a `rehearsal.py` form as the brief
   names it, because `init.py` imports `rehearsal.py` and that import must stay on the standard library (REQ-009,
   `tests/kit_dev/test_init.py`).
3. **The layout is chosen and said.** `setup.py plan` prints one `Layout:` line, and `--json` a `layout` object:
   `clean` for a project already clean (`[kit] layout = "plugin"`) or a new local project once the proof is held;
   `installed (CI mode keeps the kit in the repository)` for `hosted`, `hybrid` or `pool`; `installed (the clean
   layout waits for its trial)` while the proof is not held; `installed (moving the AI team's files out is offered)`
   for an installed local project once held; `personal (...)` in personal mode. The `Also:` facts join the
   `This machine:` line so the plan keeps at most eight lines (SPEC-0065 rule 5).
4. **Never a silent fallback.** `skills/init/SKILL.md` passes `--layout plugin` exactly when the line says clean;
   the steward's guide asks before an installed fallback, and offers an installed local project the move
   (`upgrade.py --clean-repo --write`, its pull request never merged by the steward) once, then at most once in
   seven days.
5. **The class stays closed.** A kit test fails when a module whose reader gates a capability on a proof or an
   acceptance (`rehearsal.proof_held`, `eval_record.accepted`) has no command that writes that record.

## Consequences

The rehearsal itself (two sample projects, the same five briefs) is run after the merge, on the owner's yes, from
the runbook `docs/runs/clean-rehearsal.md`. Until it is recorded and accepted every new product stays installed, and
the steward says so and asks first. The test map in `agk.toml` names the new test file and `rehearsal_accept.py`, and
`tests/kit_dev/test_kit_manifest.py` lists `rehearsal_accept.py` with the plugin-only scripts beside `rehearsal.py`. No workflow, ruleset or
required check changes; no new setting.

## Alternatives

- Reuse the 25 Nov clean pilots' figures (`Q-2268-2`): rejected, rule 11 needs the same five briefs run both ways.
- A ninth plan line: rejected, SPEC-0065 rule 5 caps the plan at eight lines.

## Residual

- 2026-12-02: the plugin folder the steward runs inside WSL is the one in that shell (verify) (due 2027-01-31).
