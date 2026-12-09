# Proposed spec amendments 296 (SPEC-0045; REQ-052)

Date: 2026-12-09 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0962 (brief #2326 build (b)), which stays `Proposed` for the maintainers' decision. The spec is in `docs/specs/`
under number 0045. Brief #2326 reserved the number 296, and the owner approved it on the brief ("Maintainer answer:
amendment 296 approved", 2026-12-06T12:18Z). This file proposes the line and does not edit the spec. A later pull
request applies it word for word.

The sentence (brief #2326): "A builder's report says how much of its tokens came from reading large files whole; when a
week of reports shows that share is high, builders can hand such reads to a fast-tier reader agent and keep only its
answer, while reviews still read everything in full."

## What is on the default branch today

Read on main at 14693f1 (2026-12-09): rule 2 accepts in `[models]` only the five kinds, `names`, `providers`, `routes`,
`prices` and `conductor`, and refuses any other key naming `setting: models.<key>`. Build (a) (#2341) added the
`Reads:` figure; the owner's Decision on the brief (2026-12-09T05:09Z) lets build (b) land now with the nudge off.

## Approach

Follows: rule 1, no review, design session or required reading changes; rule 3, the reader agent names no model.
Lasting because: the nudge only adds context and never denies, and it is off until the owner turns it on.
Rejected: a hook that blocks whole reads of large files (it would remove a reading rule 1 keeps).

## Items

1. **SPEC-0045 rule 2, the reader key.** Beside `names`, `providers`, `routes`, `prices` and `conductor`, `[models]` accepts `reader = { nudge = <true|false>, lines = <100..20000> }`: with `nudge = true` a `build`, `small` or `mechanical` session is told, never stopped, when it reads a file of more than `lines` lines whole, and may ask a read-only reader agent instead, on the `fast` tier's model where `[models.names]` names one; rules 1 and 6 hold: no review, design session or required reading changes.
   Class: behaviour

No other rule changes; SPEC-0042 rules 2 and 3 and SPEC-0049 rules 4 and 5 are within.
