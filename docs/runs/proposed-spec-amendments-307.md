# Proposed spec amendments 307 (SPEC-0037; REQ-044)

Date: 2026-12-10 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0996 (brief #2415). The maintainers approved it on the brief ("Maintainer answer: amendment 307 approved",
2026-12-10T09:41Z). The spec is `docs/specs/0037-a-project-s-design-phase-delivers-a-click-through-prototype.md`. Brief
#2415 reserved the number 307. Its items stand in place of amendment 287 item 1, which is not applied (`Q-2284-1`).

The sentence (brief #2415): "Each prototype page carries inline a copy of every icon symbol it uses, taken from its
version's `icons.svg`, so a page opened straight from its folder draws its icons, and `check_design.py` fails an inline
symbol that differs from the version's icon set."

## What is on the default branch today

Read on main at db2f279 (2026-12-10): pages use an icon by `<use href="icons.svg#name">`, which Chromium draws blank
from a page opened as a file (`Q-2280-3`); SPEC-0037 rule 1 has no icon sentence, since amendment 287 is approved and
not applied.

## Approach

Follows: SPEC-0037 rule 4 (a prototype works opened from its files, with no server) and rule 5's copied, hashed kit file.
Lasting because: `check_design.py` fails a page icon with no inline symbol and an inline symbol that differs from the
version's `icons.svg`, so a page never again needs a file outside itself to draw a part of its screen.
Rejected: a local server for the demo (rule 4 asks for none); icons as data URIs in the stylesheet (they cannot take the text colour)

## Items

1. **SPEC-0037 rule 1, the default UX standard.** After "the pattern library" insert: ", one open-licence icon set of
   inline SVG symbols (`kit/templates/design-icons.svg`, copied unchanged into each version folder, from which each page
   carries inline a copy of each symbol it uses, so that a page opened from its files draws its icons), three style
   presets (`ride`, `office` and `calm`) that set only layout-block tokens of rule 2, and a table of accessible accent
   palettes from which, when the person gave no brand colour, two or three are offered to the person as a choice before
   the first version". This item stands in place of amendment 287 item 1, which is not applied.
   Class: behaviour
2. **SPEC-0037 rule 7, the design checks.** After "a script that is not the runtime of rule 5;" insert " an icon of a
   page with no inline symbol in that page, or an inline symbol that differs from the symbol of the same name in the
   version's `icons.svg`;".
   Class: behaviour

No other rule changes.

Applied (2026-12-10, from `date -u`), brief #2415: items 1 (to rule 1) and 2 (to rule 7) applied to
`docs/specs/0037-a-project-s-design-phase-delivers-a-click-through-prototype.md` word for word, on the maintainer's
answer on #2415 ("Maintainer answer: amendment 307 approved", 2026-12-10T09:41Z).
