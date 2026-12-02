# Proposed spec amendments 291 (SPEC-0029; REQ-044)

Date: 2026-12-02 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0951 (brief #2296). The maintainers approved it on the brief ("Maintainer answer: amendment 291 approved",
2026-12-02). The spec is in `docs/specs/` under number 0029 (rule 6). Brief #2296 reserved the number 291. This file
proposes the lines and does not edit the spec. A later pull request applies them word for word.

The sentence (brief #2296): "Before the first prototype the person picks a logo, a theme and a tone from a few previews,
every product with screens gets the same framed, themed prototype, and the steward designs each screen by a checked guide
of established design principles, so a prototype reads like an expert designer's work."

## What is on the default branch today

Read on main at 9508c801 (2026-12-02): SPEC-0029 rule 6 writes the mockup with the "system font" and a brand record
with a source line per value; no record holds the voice of the words on the screens.

## Approach

Follows: SPEC-0029 rule 6's brand record with a source line per value, and amendment 290's brand step.
Lasting because: the brand record's lines are filled from `docs/design/brand.md`, and `check_design.py` fails a theme
that keeps a placeholder logo or font after the person chose.
Rejected: a tone guessed from the discovery answers (the voice is the person's choice)

## Items

1. **SPEC-0029 rule 6, the design.** Replace "system font" with "the chosen catalogue font, or the system font when no
   brand step ran," and after "the brand record with a source line per value" insert ", including the voice of the words
   on the screens".
   Class: behaviour

No other rule changes.
