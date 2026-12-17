# ADR-1027: A laptop with WSL runs a primary and a standby supervisor

- Status: Proposed
- Date: 2026-12-17
- Deciders: maintainers (the owner's direction in the steward chat, 2026-12-12; amendment 327 approved on #2542, 2026-12-17)
- Related: ADR-0587, ADR-0592, ADR-0606, ADR-0628, brief #2492, SPEC-0064, amendment 327, plan #661
- Requirements: REQ-071

Protected classes: `scripts/agk/`, `docs/`, `docs/specs/`, `tests/kit/`, `config/`

## Context

On 2026-12-12 the owner's laptop conductor ran one pass and stopped: no supervisor task was running, and nothing else
stood by. The laptop runs Windows and WSL 2. SPEC-0064 rule 2 says one supervisor per machine; the project holds one
adapter (ADR-0628), `wsl.py` reads two supervisor tasks on as a fault, and a WSL supervisor would start its jobs with
the Windows `.ps1` adapter. One side failing therefore stops the queue.

## Decision

1. **Two adapters, one per side.** The `[autopilot]` table takes `adapter_windows` and `adapter_wsl`, commands of the
   form of `adapter`. A supervisor's side is `wsl` under WSL (`WSL_DISTRO_NAME` set, or `/proc/version` names
   Microsoft `(verify)`), `windows` on win32, else none (`launch.supervisor_side`). Where the table sets either side
   key or `primary`, a side uses its own adapter, else `adapter`; a side with neither starts nothing, naming
   `autopilot.adapter_<side>`. Linux and macOS read `adapter` alone. `conductor.py watchdog` starts its jobs with that
   adapter.
2. **One primary, one standby.** `[autopilot] primary` is `wsl` or `windows`. Each `watchdog --pass` writes this side's
   heartbeat (side, UTC time, process id, the kit's version, its state) to `supervisor-<owner>-<repo>.json` in the
   shared folder: `agk` in the Windows user's local application folder, read in WSL through `cmd.exe` and `wslpath`
   `(verify: the interop path when Windows drives are mounted elsewhere)`. The primary works as before. The standby
   starts nothing while the primary passed within three times `interval_minutes`, printing `standby: <primary> live,
   last pass <n> min ago`; a time ahead of now is live. When the primary is quieter it works, printing `takeover:
   <primary> silent <n> min`, and yields at its first pass after the primary passes again, starting nothing more and
   never stopping a running job. With no heartbeat of the primary ever read, the standby waits one wait from its
   first pass and then works on every pass, keeping that start until a primary heartbeat is read; with the folder
   unreadable, the standby starts nothing and the primary works and says so (`launch.side_turn`,
   `launch.side_pass`).
3. **One conductor and one session of a name across both sides.** Each pass also writes this side's live job records
   to `jobs-<owner>-<repo>-<side>.json` in the shared folder. `conductor_gate` refuses with `watchdog: conductor
   <name> is running on the <side> side; nothing started`, and `launch.start_with` refuses a session of a name the
   other side runs (`launch: not started: session <name> is still running on the <side> side (one session per
   name)`). A mirror older than three intervals is stale and not read, since a silent side cannot remove it; the
   GitHub lease and the claim's `started twice` stay the rule between machines and the last guard on one laptop.
4. **Both tasks installed.** `agk autopilot on` on each side installs only its own task and leaves the other's.
   `wsl.py status` reads both tasks on as the expected state when both side adapters are set, and as today's fault
   otherwise. `wsl.py pr --to wsl` sets `adapter_wsl` and `primary = "wsl"` and keeps the Windows adapter as
   `adapter_windows`; `--to windows` on such a table sets `primary = "windows"`, disabling nothing.
5. **One status.** `agk status` and the conductor's sweep print one `supervisor:` line for both sides (`supervisor: wsl primary live (2 min);
   windows standby`, or `takeover`), names a side with no heartbeat as one whose task may be missing or disabled, and
   names an unreadable folder. With today's `[flow]` settings on a side of such a laptop it names `[autopilot]` as the
   way to run both.
6. **Settings.** `adapter_windows` and `adapter_wsl`: unset, `adapter` for that side; a non-string or empty value is
   refused naming its key, and so is a `.ps1` in `adapter_wsl`. `primary`: required once both side adapters are set;
   `wsl` or `windows`; another value, or a side with no adapter and no `adapter`, is refused naming
   `autopilot.primary`; unset with one side adapter or none, today's single supervisor. The takeover wait is three
   times `interval_minutes`, with no new setting. `daily_budget` is one budget for the laptop: each pass saves this
   side's tokens of the UTC day with its heartbeat, and a side counts its own spend and the other side's spend of the
   same day (`launch.other_side_spend`, `autopilot.day_spend`); a spend of this side that cannot be read stays
   `unknown`.
7. SPEC-0064 rule 2 changes by amendment 327, applied word for word. `tests/kit/testing-map/brief-2492.toml` maps
   `tests/kit/test_autopilot_settings.py` and `tests/kit/test_autopilot_wsl.py` to `scripts/agk/launch.py`, and
   `tests/kit/test_autopilot_wsl.py` to `scripts/agk/wsl.py` (ADR-1012); `agk.toml` itself is unchanged.
8. `config/signals.toml` gains the row `laptop-standby` of kind `none` (ADR-1018): the takeover line is a local
   supervisor's and nothing is posted to count.

## Consequences

One side's supervisor failing no longer stops the queue on a laptop with WSL: the standby takes over within three
intervals (15 minutes at the default 5). Windows only, WSL only, Linux, macOS, the cloud launcher tasks and personal
mode are unchanged. Each pass writes two small files to the shared folder; no GitHub call is added. Installing the two
tasks and choosing the primary on the owner's laptop stay the owner's (`Q-2492-3`).

## Residual

- 2026-12-17: `wsl_setup.ps1` still disables the older watchdog tasks when it moves a machine to WSL; it is outside
  this change and is left for a follow-up (`Q-2492-5`).
