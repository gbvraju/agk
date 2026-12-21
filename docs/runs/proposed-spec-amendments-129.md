# Proposed spec amendments 129 (SPEC-0048; REQ-055)

Date: 2026-12-21 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-1006 (brief #2429), which stays `Proposed` for the maintainers' decision. The spec is
`docs/specs/0048-a-problem-in-a-person-s-words-takes-one-guided-path-to-the-builds.md` (rule 25). Amendment 129 is
SPEC-0048's own number for the `reviewed` key, reserved since ADR-0313 (`Q-S0048-27`). The item is the brief's first
`Spec fit:` line, word for word.

The sentence (brief #2429), quoted as data: "Every playbook the kit ships carries `reviewed = <date>`, `front_door.py
check-playbook` flags a playbook whose review or any gate source is older than 180 days or that has no review date, and the
weekly scorecard counts those playbooks as `stale_playbooks`."

## Approach

Follows: SPEC-0048 rule 25's own decided key and rule 6's 180 days, with the date given by the caller and no clock read.
Lasting because: a kit test fails a shipped playbook without the date and reads the spec for the sentence that waited, so
the reserved amendment cannot be left unwritten again.
Rejected: a required key in every repository (each project with an edited or derived playbook would turn red at upgrade,
`Q-B5b-2`); the build's own day as the date (it would state a review that did not happen, `Q-B5b-1`)

## Items

1. **SPEC-0048 rule 25, the key.** Replace "(the key of amendment 129, `(verify)`: no amendment 129 file is on the default branch or in an open pull request at the reading of 2026-11-06)" with "(a TOML local date, top level, amendment 129; each playbook the kit ships carries it, set to the date of its last reviewed change, and a project's or a pack's playbook without it is flagged and never failed)", and replace the last sentence "Until amendment 129 is approved no playbook carries `reviewed`, and freshness is read from the gate sources only." with "`check-playbook` also flags a playbook with no `reviewed` date (amendment 129)."
Class: behaviour

## Applied

No other rule changes.

Applied: 2026-12-21, item 1 word for word to SPEC-0048 rule 25 by brief #2429 (ADR-1006), on "Maintainer answer:
amendment 129 approved" by the owner on brief #2429 (2026-12-10T10:48Z).
