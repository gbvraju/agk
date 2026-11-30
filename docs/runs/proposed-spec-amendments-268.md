# Proposed spec amendments 268 (SPEC-0065; REQ-072)

Date: 2026-11-30 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). It is
written for ADR-0929 (brief #2249), which stays `Proposed` for the maintainers' decision. The path is
`docs/specs/0065-one-command-sets-up-any-machine-as-a-ready-correctly-sized-ai-workforce.md` (rule 8). Amendments up to
266 are on the default branch and brief #2249 reserves 268, so this one is 268. This file proposes the lines and does
not edit the spec. They are applied word for word on a person's `Approve: SPEC-0065`; no session posts that line. The
owner's `Maintainer answer: amendment 268 approved` is on brief #2249.

## Why

The install form of rule 7 was built but no step of the setup skill or the steward's day zero ran it, and day zero
offered GitHub before any tool was checked, so a first GitHub step failed on a machine without `gh`.

## Approach

Follows: rule 5's one yes to a plan that names each install, and rule 7's install form, unchanged.
Lasting because: a test holds every `--yes` form of the helper to a step of the setup skill that runs it.
Rejected: a second yes for the install (rule 5 asks for one)

## Items

1. **SPEC-0065 rule 8, the project.** Before "When the folder is not a clone", insert: "In a folder that is not a
   project yet, the tools of rule 7 are checked and, on the person's one yes, installed before the GitHub offer of day
   zero (SPEC-0066 rule 8), so its first step never fails on a missing tool; on macOS the steward names what to
   install by hand and waits."
   Class: behaviour
