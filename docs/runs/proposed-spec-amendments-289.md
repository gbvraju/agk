# Proposed spec amendments 289 (SPEC-0037; REQ-044)

Date: 2026-12-02 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0947 (brief #2282). The maintainers approved it on the brief ("Maintainer answer: amendment 289 approved",
2026-12-01). The spec is in `docs/specs/` under number 0037 (rules 7 and 8). Brief #2282 reserved the number 289. This
file proposes the lines and does not edit the spec. A later pull request applies them word for word.

The sentence (brief #2282): "Before the person sees a prototype, its phone-size screenshots pass the design checks and a
fresh reviewer's short visual rubric, and the steward shows the person the screenshots in the chat with the link, so a
plain or broken prototype never reaches them."

## What is on the default branch today

Read on main at d1c211e8 (2026-12-02): `scripts/agk/design_prototype_check.py` already fails, in a phone version, a
control under 48 by 48 CSS px (`mobile_problems`), a bottom tab bar of more than five tabs (`mobile_problems`), a framed
page outside the phone frame (`frame_problems`, ADR-0944) and a placeholder in square brackets (`page_problems`).
`scripts/agk/design_render.py` `reflow` writes a screenshot of each page at each size, which nobody reviews before the
person sees the version.

## Approach

Follows: SPEC-0077's rubric of evaluations (a fixed rubric scored by a fresh reader) and rule 9's sign-off, which stays
the person's.
Lasting because: the design skill hands a version to the person only with a `reviewed:` line in its README, and a test
fails when the hand-over step loses it.
Rejected: a check that scores the look (taste would then fail a build, which rule 7 forbids)

## Items

1. **SPEC-0037 rules 7 and 8, the checks and the screenshots.** In rule 7 add to the list: "a mobile screen outside the
   phone frame, a screen whose main content is only a list of plain links, a tab bar of more than five tabs or without
   icons, a control smaller than 48 by 48 px on a phone page". In rule 8 add: "The screenshots include the phone size,
   390 by 844, in light and dark. Before the person sees a version, a fresh read-only reviewer scores its phone
   screenshots against `kit/templates/design-review.md`; a score below the bar leads to a new version, at most three
   rounds. The review is advice, never a check failure and never a sign-off."
   Class: behaviour

No other rule changes.
