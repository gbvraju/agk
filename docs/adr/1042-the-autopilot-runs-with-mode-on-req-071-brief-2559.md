# ADR-1042: The autopilot runs with mode on

- Status: Proposed
- Date: 2026-12-22
- Deciders: maintainers (brief #2559, filed on the owner's word in the steward chat, 2026-12-19, and the owner's yes of 2026-12-20)
- Related: ADR-0439, ADR-0587, ADR-1027, ADR-1034, brief #2492, brief #2550, plan #661
- Requirements: REQ-071

Protected classes: `agk.toml`, `config/`

## Context

The owner asked to switch the autopilot to on. The `[autopilot]` table of `agk.toml` names the adapters and `primary`
and no `mode`, which `config.autopilot_settings` reads as `assist`: `autopilot.py jobs` and `next` then let a build
through only on the owner's yes (`mode_allows`, asked by `job_allowed`). The builder starts of the conductor do not read
`mode`: `[flow] auto_start = true` (ADR-0439) with `launch_adapter` already starts builders here without a yes, so the
setting said less than this machine does.

## Decision

Set `mode = "on"` in the `[autopilot]` table of `agk.toml`, so both sides of the owner's laptop (ADR-1027) read the same
value and `autopilot.py status` prints `mode on`. `auto_start` stays `true`; `daily_budget` stays unset (no limit);
`max_builders`, `auto_merge`, `primary` and the adapters are unchanged. One signal row of kind `none` records the
feature. No kit script, template or test changes; projects that install the kit are unchanged.

## Consequences

- `autopilot.py jobs` and `next` start builds without a yes for each, as the conductor's starts already do.
- Another value of `mode` is refused naming the setting (`setting: autopilot.mode`), as before.
- A checkout behind the default branch keeps its older value until it is updated.

## Residual

- 2026-12-22: going back to `mode = "assist"` does not by itself stop builds while `[flow] auto_start` is `true`: the
  conductor's start (`conductor.configured_start_adapter`) never reads `mode`. That gap is recorded here and not fixed
  by this decision.
