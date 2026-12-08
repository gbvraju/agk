# Proposed spec amendments 302 (SPEC-0038; REQ-079)

Date: 2026-12-08 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0976 (brief #2361), which stays `Proposed` for the maintainers' decision. The spec is in `docs/specs/` under number
0038. Brief #2361 reserved the number 302 (299 is the newest on main), and the owner approved it on the brief ("Maintainer
answer: amendment 302 approved", 2026-12-08T09:40Z). This file proposes the line and does not edit the spec. A later pull
request applies it word for word.

The sentence (brief #2361): "The mobile playbook reaches the web-app's depth: foundation, screens, then UI and services in
two lanes, then device runs; four layers with allowed directions; a test map; and a check that every phone permission the
app asks for has its purpose and a drawn denied state."

## What is on the default branch today

Read on main at 6277ad7 (2026-12-08): rule 10 gives mobile its gates only; `config/playbooks/mobile.toml` has one phase
`build`, no lane, `[testing] map = []` and no `[architecture]`, and a screen that asks the microphone with no denied state
passes the inventory check.

## Approach

Follows: SPEC-0072 rules 2 and 5, the parts web-app already carries, plus the mobile-only permission states.
Lasting because: the layers are paths and the stack record still chooses the stack, so no stack is fixed here.
Rejected: a Dart, Swift or Kotlin standards pack in the core (Q-1208f-1: packs come by SPEC-0077).

## Items

1. **SPEC-0038 rule 10, mobile.** The mobile playbook carries phases `foundation`, `screens`, lanes `ui` and `services`, then `device`; layers `ui`, `features`, `data` and `platform` with their allowed directions; and a `permission-states` check: every phone permission a screen asks for names its purpose and has a drawn denied state.
   Class: behaviour

No other rule changes; SPEC-0037 rule 3, SPEC-0072 rules 2, 5, 6 and 7 and SPEC-0077 rule 7 are within.
