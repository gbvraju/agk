# Proposed spec amendments 273 (SPEC-0074; REQ-081)

Date: 2026-12-01 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0934 (brief #2264), which stays `Proposed` for the maintainers' decision. The spec is in `docs/specs/` under number
0074 (rule 8). Brief #2264 reserved the number 273. This file proposes the line and does not edit the spec. A later pull
request applies it word for word.

The sentence (brief #2264): "Each option of a stack record gives its fit in words: the `Domain fit:` line says why the
option meets the domain's constraints, or the product's needs when no domain pack is set, and a bare `meets` on a new
record is reported, so the architect and a reviewer can see the reason."

## What is on the default branch today

Read on main at ab537f2 (2026-12-01): `scripts/agk/engines.py` reads the line as `Domain fit: meets` or
`Domain fit: cannot meet: <ids>` with no reason, and `stack-write` writes the slot only when `[domain] packs` is set.

## Approach

Follows: ADR-0811's one line after each option bullet, outside the line that `pins.OPTION` parses.
Lasting because: one pattern and one slot carry the reason for every project, and a test holds the skill to the form.
Rejected: a separate `Why:` line per option (a second line to parse and keep beside the fit line)

## Items

1. **SPEC-0074 rule 8, the fit line carries its reason.** Replace "one line `  Domain fit: <meets|cannot meet: <constraint
   ids>>`; an option that cannot meet a `hard` constraint is shown as such, never hidden or dropped." with "one line
   `  Domain fit: <meets|cannot meet: <constraint ids>> because <reason>`, the reason naming each constraint met in the
   person's words, and, with no pack set, the line after every option names the product's needs the option meets; an
   option that cannot meet a `hard` constraint is shown as such, never hidden or dropped."
   Class: behaviour

No other rule changes.
