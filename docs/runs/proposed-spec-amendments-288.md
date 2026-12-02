# Proposed spec amendments 288 (SPEC-0037; REQ-044)

Date: 2026-12-02 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0946 (brief #2281). The maintainers approved it on the brief ("Maintainer answer: amendment 288 approved",
2026-12-01). The spec is in `docs/specs/` under number 0037 (rules 4 and 6). Brief #2281 reserved the number 288. This
file proposes the lines and does not edit the spec. A later pull request applies them word for word.

The sentence (brief #2281): "The steward composes each prototype screen from the kit's patterns with invented content
that fits the product, in its languages, and the screens click through like the app: tabs, back, buttons and list rows
open the next screen."

## What is on the default branch today

Read on main at 953af99 (2026-12-02): `scripts/agk/design_prototype.py` `page` fills the pattern's block into one shell
per screen and state from `kit/templates/design-prototype/fixtures.json` alone, and `skills/design/SKILL.md` step 2
says "Do not edit the pages". Rule 4 makes the version "from the standard, the theme and the approved inventory, and
from nothing else".

## Approach

Follows: rule 1's pattern library as the only markup, rule 5's runtime unchanged and rule 9's freeze.
Lasting because: `check_design.py` fails a composed version whose screen is plain links or whose flow is walkable only
from the panel, and the data guard runs on the project's fixture file at write and in the check.
Rejected: free-form screens by the model (the checks could no longer hold the standard's markup).

## Items

1. **SPEC-0037 rule 4 and rule 6, composition and product content.** In rule 4 replace "from the standard, the theme
   and the approved inventory, and from nothing else" with "from the standard, the theme, the approved inventory, the
   screen bodies the design session composes from the pattern library's markup and classes only (no `style` attribute,
   no script, no external reference), and the project's invented fixture file". In rule 6 after the first sentence
   insert: "A project may add `docs/design/fixtures.json`, the kit's set extended with the product's nouns, units,
   amounts and sample text in its languages, every value invented and passed by the data guard."
   Class: behaviour

No other rule changes.
