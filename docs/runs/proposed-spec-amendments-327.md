# Proposed spec amendments 327 (SPEC-0064 rule 2; REQ-071)

Date: 2026-12-17 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Applied by
ADR-1027 (brief #2492), which stays `Proposed` for the maintainers' decision. The path:
`docs/specs/0064-an-autopilot-supervisor-per-machine-runs-every-ai-session-as-a-short-job.md`. Brief #2492 reserved the
number 327, and the owner approved it on the pull request ("Maintainer answer: amendment 327 approved", #2542,
2026-12-17T10:42Z). The pull request applies the item to the spec word for word.

The sentence (brief #2492): "On a Windows laptop with WSL 2 the autopilot runs a supervisor on each side, one primary
and one standby with its own adapter; the standby takes over when the primary goes quiet, and one conductor runs across
both."

## What is on the default branch today

Read on main at the brief's base (2026-12-17): `launch.autopilot_adapter` reads one adapter, `wsl.py` reads two
supervisor tasks on as a fault, and `launch.live_conductors` sees only this side's job records. On 2026-12-12 the
owner's laptop conductor ran one pass and stopped with no supervisor standing by.

## Approach

Follows: SPEC-0064 rules 2 and 3, one supervisor that holds the waits and one job record per job.
Lasting because: each side keeps its own scheduler entry and adapter, and the shared heartbeat decides with no model and no GitHub call.
Rejected: two primaries guarded only by the GitHub lease (both would start builders and share one laptop's memory); a new setting for the takeover wait (three intervals is enough, `Q-2492-1`)

## Items

1. **SPEC-0064 rule 2, two sides of one laptop.** After "One supervisor per machine, with no model." add: "On a Windows machine with WSL 2, a supervisor may run on each side, with `[autopilot] primary` naming the one that works; the other stands by and works only while the primary's heartbeat is older than three intervals, and one conductor and one session of a name run across both sides (amendment 327)."
   Class: behaviour

No other rule changes; SPEC-0064 rules 3, 7 and 11 are within.
