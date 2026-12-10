# Proposed spec amendments 287 (SPEC-0037; REQ-044)

Date: 2026-12-01 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0945 (brief #2280). The maintainers approved it on the brief ("Maintainer answer: amendment 287 approved",
2026-12-01). The spec is in `docs/specs/` under number 0037 (rule 1). Brief #2280 reserved the number 287. This file
proposes the lines and does not edit the spec. A later pull request applies them word for word.

The sentence (brief #2280): "A prototype wears a real theme: an inlined open-licence icon set, a palette the person picks
from two or three swatches when no brand colour was given, and the style of the inspiration they chose, so the screens
look like a finished app within the standard's tokens."

## What is on the default branch today

Read on main at bfe2b57b (2026-12-01): the kit ships no icon set, so the bottom tab bar of
`kit/templates/design-patterns.md` carries words only; `scripts/agk/design_brand.py` `theme_block` keeps the standard's
accent when the discovery brand answer gives no colour, without asking; nothing reads the inspiration answer into the
theme.

## Approach

Follows: rule 2's theme and layout blocks, SPEC-0037 rule 5's copied, hashed kit file, and ADR-0770's contrast shading.
Lasting because: `check_design.py` fails a phone version whose tabs or primary actions carry no icon of the kit's file,
and a changed icon file by its hash.
Rejected: text glyphs or emoji as icons (they differ per device and carry no contrast token)

## Items

1. **SPEC-0037 rule 1, the default UX standard.** After "the pattern library" insert: ", one open-licence icon set of
   inline SVG symbols (`kit/templates/design-icons.svg`, copied unchanged into each version folder and loaded only as a
   file of that folder), three style presets (`ride`, `office` and `calm`) that set only layout-block tokens of rule 2,
   and a table of accessible accent palettes from which, when the person gave no brand colour, two or three are offered
   to the person as a choice before the first version".
   Class: behaviour

No other rule changes.

Item 1 replaced by amendment 307 (2026-12-10, from `date -u`, brief #2415, `Q-2284-1`): it is never applied.
