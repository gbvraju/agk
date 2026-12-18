# ADR-1034: The workforce runs in WSL 2

- Status: Proposed
- Date: 2026-12-17
- Deciders: maintainers
- Related: ADR-1027, brief #2492, brief #2215
- Requirements: REQ-001

Protected classes: `agk.toml`, `config/`, `tests/kit_dev/`, `tests/kit/`

## Context

The person ran `/agk:wsl`: the sessions of this machine now run inside WSL 2, on the Linux disk, where the Windows-only failures (console encoding, CRLF line endings, PowerShell lines) do not arise. The adapter is read from `agk.toml` in the checkout and on the default branch alike, so the change comes by pull request with this ADR.

## Decision

Set `adapter = "bash scripts/start-session-local.sh"` in the `[autopilot]` table of `agk.toml`, the kit's WSL adapter, the key the kit reads: `[autopilot] adapter`. The table also keeps the Windows adapter as `adapter_windows`, sets `adapter_wsl` and `primary = "wsl"` (brief #2492). `[flow] launch_adapter` is kept, set to the WSL adapter, because the conductor's start reads only that key. The adapter is this repository's own script, so `scripts/start-session-local.sh` is added as a copy of `kit/templates/start-session-local.sh`, the twin of `scripts/start-session-windows.ps1`. The test that pinned this checkout's `[flow] launch_adapter` (tests/kit_dev/test_windows_launcher.py) now reads the Windows adapter from `[autopilot] adapter_windows`. `tests/kit/test_role_commands.py` now judges the `--adapter` forms in a temporary project whose checkout and `origin/main` agree, because the guard allows only an adapter both hold, so in this repository's own checkout the test was red on every pull request that changes `launch_adapter`. Nothing else changes.

## Consequences

- The conductor and the watchdog start sessions through the WSL adapter.
- After the merge, `/agk:wsl` moves the watchdog task; the other task is disabled, never deleted.

## Residual

- 2026-12-17: none; the maintainers review the change before the merge.
