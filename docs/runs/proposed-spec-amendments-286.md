# Proposed spec amendments 286 (SPEC-0037; REQ-044)

Date: 2026-12-01 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0944 (brief #2279). The maintainers approved it on the brief ("Maintainer answer: amendment 286 approved",
2026-12-01). The spec is in `docs/specs/` under number 0037 (rule 4). Brief #2279 reserved the number 286. This file
proposes the lines and does not edit the spec. A later pull request applies them word for word.

The sentence (brief #2279): "A mobile prototype opens as a phone at phone size on the first screen of its first flow, with
a presenter panel beside the phone that holds the flows and the state switch, so a business user sees an app, not a list
of links."

## What is on the default branch today

Read on main at 233bb4bf (2026-12-01): `scripts/agk/design_prototype.py` `index` writes `index.html` as a list of flows and
state links, and `page` puts the state bar and "All flows" inside the app's own screen; a mobile page has only a
narrow column, with no device outline or status bar.

## Approach

Follows: ADR-0905's phone page (`data-platform="mobile"`, the safe areas) and SPEC-0037 rule 5's one runtime.
Lasting because: the first view is the product's own first screen, and `check_design.py` fails a framed version whose
first view is not, so no later change brings back a link list.
Rejected: a separate presenter page (a second entry point; the screens would still carry the demo controls)

## Items

1. **SPEC-0037 rule 4, the click-through prototype.** Replace "`index.html` (the flows and the start of each demo
   path)" with "`index.html` (for a mobile product, the first screen of the first flow inside the phone frame of the
   standard; for a web product, that screen at its breakpoint), with a presenter panel outside the screen that holds
   the flows, the start of each demo path and the state switch". Replace "Every page carries a state bar: one plain
   link to the page of each state of the same screen" with "Every page carries, in its presenter panel outside the
   app's screen, one plain link to the page of each state of the same screen".
   Class: behaviour

No other rule changes.
