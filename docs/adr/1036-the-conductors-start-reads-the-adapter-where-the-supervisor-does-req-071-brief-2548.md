# ADR-1036: The conductor's start reads the adapter where the supervisor does

- Status: Proposed
- Date: 2026-12-22
- Deciders: maintainers (brief #2548, filed by the conductor on the owner's "yes", 2026-12-18)
- Related: ADR-0190, ADR-0628, ADR-1027, ADR-1034, brief #331, brief #1480, brief #2215, brief #2492, plan #661
- Requirements: REQ-071

Protected classes: `scripts/agk/`, `.claude/`, `agk.toml`, `tests/kit/`, `tests/kit_dev/`, `config/`

## Context

The kit read the session adapter from two keys that disagree. The supervisor (`launch.autopilot_adapter`) and
`/agk:wsl` read `[autopilot] adapter` once that table exists (ADR-0628), and on a laptop with two sides the side's own
adapter first (ADR-1027). The conductor's start, its guard (`conductor_guard.configured_adapter`), the re-plan's adapter
(`conductor.configured_start_adapter`), the watchdog's and the reviewer start's gate, the steward's hand-over to the
supervisor, three doctor checks, the shared-clone check and the upgrade's agent check read `[flow] launch_adapter`
alone. `/agk:wsl` removes that key when it writes `[autopilot] adapter` (brief #2215), so after the move the conductor's
adapter start had no adapter and its own guard refused the form. ADR-1034 kept `[flow] launch_adapter` in this
repository, set to the WSL adapter, only to keep the conductor's start working.

## Decision

1. **One reading.** `launch.start_adapter(root, ref=None)` gives the start adapter by the supervisor's rule, in the
   checkout or, with REF, at that commit: with an `[autopilot]` table its `adapter`, the side's `adapter_<side>` first
   where the table sets a side key or `primary` and the machine has a side, never `[flow] launch_adapter`; without
   the table `[flow] launch_adapter`, kept for projects not yet moved (`Q-C3-1`). `launch.autopilot_adapter` and
   `launch.side_adapter` read through the same rule (`launch.adapter_of`), and `config.autopilot_of` validates a
   settings table read at a ref as `config.autopilot_settings` validates the checkout's. A value of the wrong kind is
   refused naming the setting, never the value. `launch.start_settings(root, ref=None)` is `auto_start` of `[flow]`,
   read as before, with that adapter and the setting it is read from, so an `[autopilot]` table in one place only
   never agrees with the other place, even where the two hold the same command (answer 5).
2. **The guard and the re-plan.** `conductor_guard.configured_adapter` and `conductor.configured_start_adapter` read
   `start_settings` in place of `launch_settings`, their rule unchanged: the same adapter and `auto_start = true` in the
   checkout and at `origin/<default branch>`, else None; the guard allows exactly that one adapter, as one word. The
   watchdog's gate, the reviewer start's gate and adapter, `steward_owner.py ready --start`, the doctor's adapter,
   model-names and WSL checks, `common.clone_shared_by` and `upgrade.agent_refusal` read the same adapter. Their
   messages are unchanged.
3. **The class stays closed.** `tests/kit/test_start_adapter_reader.py` fails on any place in `scripts/agk/` or
   `.claude/hooks/` that reads `launch_adapter` as a key or uses the adapter half of `launch_settings`, outside
   `launch.launch_settings` itself and `wsl.adapter_value` (the writer's reading of a settings text by the same rule,
   unchanged); it joins `[testing] whole_tests`, and `tests/kit/testing-map/brief-2548.toml` maps it to `launch.py`,
   `conductor.py` and the conductor guard.
4. **This repository.** The `[flow] launch_adapter` line of `agk.toml` and its comment's sentence are removed; the
   conductor's start reads `[autopilot] adapter` (or `adapter_wsl` on the WSL side). This answers ADR-1034's sentence
   that the key is kept because the conductor's start reads only it. `tests/kit/test_role_commands.py` fills the
   `<launch_adapter>` of a role form from `[autopilot] adapter` and gains the cases of answer 2;
   `tests/kit_dev/test_windows_launcher.py` pins this checkout's start adapter as `[autopilot] adapter`, and the
   tests that stubbed `launch_settings` for the steward's and the watchdog's start stub `start_settings`.
5. `config/signals.toml` gains the row `start-adapter-one-reader` of kind `none` (ADR-1018).

## Consequences

A project moved to WSL by `/agk:wsl` keeps the conductor's adapter start, its watchdog and its reviewer start, and
needs no copy of the adapter in `[flow] launch_adapter`. A project without an `[autopilot]` table reads as before. A
project whose checkout and default branch differ in having the table starts nothing until the two agree, as with any
other difference. `[personal] forge = "files"` starts no conductor and is unchanged; the hosted repository starts
builders by name and reads no adapter.

## Residual

- 2026-12-22: the doctor's adapter messages still name `[flow] launch_adapter` where an `[autopilot]` table holds the
  adapter (`Q-2548-1`).
- 2026-12-22: dropping `[flow] launch_adapter` where no `[autopilot]` table exists is left for a release brief that
  names the release (`Q-C3-1`).
