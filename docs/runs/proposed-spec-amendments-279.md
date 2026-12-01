# Proposed spec amendments 279 (SPEC-0038; REQ-080)

Date: 2026-12-01 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0941 (brief #2275), which stays `Proposed` for the maintainers' decision. The spec is in `docs/specs/` under number
0038. Brief #2275 reserved the number 279, and the owner approved it on the brief ("Maintainer answer: amendment 279
approved", 2026-12-01T20:49Z). This file proposes the line and does not edit the spec. A later pull request applies it
word for word.

## What is on the default branch today

Read on main at 233bb4b (2026-12-01): `scripts/agk/playbook_format.py` `GRILL_KEYS = ("depth", "critical")`; no key
tells a fact from a choice.

## Approach

Follows: SPEC-0038 rule 2's optional keys of a `[[discovery]]` entry, checked by `playbook_format.py` beside `depth`
and `critical`.
Lasting because: one key on the entry the grill already reads, with a default that asks open.
Rejected: a list of fact ids in the grill script (a second place to keep beside the playbook)

## Items

1. **SPEC-0038 rule 2, the discovery entry's keys.** A grill entry (`depth`, `critical`) may carry `ask`, `"fact"` or
   `"choice"`, default `"fact"`; the playbook check refuses another value naming `ask`.
   Class: behaviour

No other rule changes.
