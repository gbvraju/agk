# Proposed spec amendments 324 (SPEC-0004; REQ-011)

Date: 2026-12-10 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-1017 (brief #2450), which stays `Proposed` for the maintainers' decision. The spec is `docs/specs/0004-drift-audit.md`.
The items are the brief's `Spec fit:` lines, word for word.

The sentence (brief #2450), quoted as data: "The weekly drift audit gets the Final record comments its release exemption
needs, so a valid release commit is no longer reported every week as a protected change without an ADR (D1); the workflow
change is proposed for the owner to apply (amendment 324, ADR-1017)."

## Items

1. **Rule 6, one sentence at its end.** "The workflow gives `--comments` the Final record comments that `drift_audit.py --print-record-ids` names for the release commits of the window, each read with one `GET` of `issues/comments/<id>` and left out when it cannot be read (amendment 324)."
Class: behaviour
2. **Rule 21, the verbs.** After "the only `gh` verbs are `issue list` (read-only), `issue create` and `issue edit` (and `label create`)" insert ", and `gh api --method GET` of `issues/comments/<id>` in the one step that reads rule 6's record comments, with the token only in that step (amendment 324)".
Class: behaviour

## Applied

No other rule changes; SPEC-0004 gains a `## Contexts` section that restates its rules, as `check_specs.py` asks of an
amended Approved spec (amendment 142).

Applied: 2026-12-10, items 1 and 2 word for word to SPEC-0004 rules 6 and 21 by brief #2450 (ADR-1017), on "Maintainer
answer: amendment 324 approved" by the owner on brief #2450 (2026-12-10T11:00Z).
