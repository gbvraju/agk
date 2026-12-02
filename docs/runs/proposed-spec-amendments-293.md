# Proposed spec amendments 293 (SPEC-0032; REQ-066)

Date: 2026-12-02 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0953 (brief #2298). The maintainers approved it on the brief ("Maintainer answer: amendment 293 approved",
2026-12-02). The spec is in `docs/specs/` under number 0032 (rule 2). Brief #2298 reserved the number 293. This file
proposes the lines and does not edit the spec. A later pull request applies them word for word.

The sentence (brief #2298): "The kit's own records and tools stay true: the setup plan lists every tool the checks
need, a planning or setup pull request is never labelled a build, no memory write lands while another steward runs, a
parked draft's numbers are checked at filing, and every owner question can be closed."

## What is on the default branch today

Read on main at 0a79d71 (2026-12-02): `scripts/agk/route.py` `base_state` returns `agk:build` for every draft, so a
person's settings pull request opened as a draft with `Brief: none` is labelled a build, and `agk:build` names the
actor `builder`; no builder owns a planning or setup change.

## Approach

Follows: SPEC-0032 rule 2's one ordered list of states, with the builder states kept for a builder's pull request.
Lasting because: `tests/kit/test_owner_park_flap.py` fails when a draft `Brief: none` change on a non-builder branch
takes `agk:build`, or a builder's draft stops taking it.
Rejected: a new label for a green planning change (`Q-2298-2`)

## Items

1. **SPEC-0032 rule 2, the state.** Add: "A pull request whose body has no `Brief: #<n>` line and whose head is not a
   builder's branch never takes a builder's state; green and with no approval naming its head, it takes
   `agk:approve`."
   Class: behaviour

No other rule changes.
