# Proposed spec amendments 311 (SPEC-0010; REQ-003)

Date: 2026-12-11 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0999 (brief #2428), which stays `Proposed` for the maintainers' decision. The path: `docs/specs/0010-proof-checks.md`
(rule 7, new rules 26 to 28 under a new heading, and the `## Tests` section). Brief #2428 reserved amendment 311; the
maintainers answered "amendment 311 approved" on the brief (2026-12-10). The pull request of brief #2428 applies the
lines below word for word and waits for a person's `Approve: <head> SPEC-0010`; no session posts it.

The sentence (brief #2428): "The supervisor's pass runs `req_status.py report --save` in the background on each new
default-branch tip, at most every `[flow] status_hours`, and the sweep prints the promotions due and the done requirements
whose proof fails, so the conductor opens the one status-only pull request."

## What is on the default branch today

`scripts/agk/req_status.py` (brief #668, ADR-0321 Accepted) has `report` and `apply`, and nothing runs it: no pass, sweep,
workflow or skill. Amendment 133 (2026-11-06), which states its rules 26 and 27, was never applied: the spec's rules end
at 25.

## The amendments

1. **Rules 26 and 27 (new), amendment 133 items 1 and 2.** Added after rule 25 under a new heading
   `### (c) Status by evidence`, the text of `docs/runs/proposed-spec-amendments-133.md` items 1 and 2, word for word,
   numbered 26 and 27.
   Class: behaviour
2. **Rule 28 (new), when it runs.** "28. **When it runs.** The supervisor's pass (SPEC-0064) runs
   `req_status.py report --save` in the background under the heavy lock, on each new default-branch tip that the main
   folder holds, at most once every `[flow] status_hours` (24 when unset, 0 off, a whole number up to 720); `--save`
   writes only an untracked file in the git directory. `conductor.py sweep` reads that file and prints `STATUS-DUE:` with
   the `apply` command while no `Requirement status:` pull request is open, `NEEDS-YOU:` for each `done` whose proof
   fails, and `STATUS-CHECK due` when no run is newer than the setting; the conductor opens the one status-only pull
   request of rule 27. It never runs in `make governance` (rule 7)."
   Class: behaviour
3. **The `## Tests` section, one line added.** "- Rules 26 to 28: `report`, `--save` and `apply` on a fixture with a
   fake runner; the pass's start once per tip and its skips; the sweep's three lines; the setting's refusals; REQ-003
   AC4."
   Class: behaviour
4. **Rule 7, one sentence at the end.** "`req_status.py` (rules 26 to 28) is not run by `make governance` either, for
   the same reason; rule 28 says when it runs."
   Class: behaviour

## Not in this amendment

Amendment 133 item 3 stands: the weekly report and `check_requirements.py` are unchanged, and a status edit that
disagrees with the proof is still not refused by a check (ADR-0321 Residual). A `done` whose proof fails is shown, never
demoted.
