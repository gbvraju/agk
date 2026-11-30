# ADR-0905: A mobile prototype is reviewed in phone frames with safe areas, bottom tabs and checked touch sizes (REQ-080)

- Status: Accepted
- Date: 2026-11-29
- Deciders: maintainers (the owner's word on brief #2183, 2026-11-29T14:50Z: "Yes")
- Related: brief #2183, SPEC-0037 rules 1, 4, 6 and 8, SPEC-0073 rules 1 and 2, ADR-0809, ADR-0861, ADR-0904, brief #2179, plan #661
- Requirements: REQ-080

Protected classes: `scripts/agk/`, `tests/kit/`, `kit/`

## Context

A mobile project's prototype was written, rendered and checked as a web page: the writer knew web pages only,
the renderer opened each page at the web breakpoints 360 to 1440 px with no device frame, and the check had no
touch-size, safe-area or tab-bar rule, so the person signed off a phone app as a web page (brief #2183, root
cause `web-only-prototype`; seen once, the 25 Nov mobile pilot #1770).

## Decision

1. **Phone sizes.** `design_standard.PHONE_SIZES` is `(360, 800, android)`, `(412, 915, android)` and
   `(393, 852, ios)` in CSS px, each rendered in light and dark; `design_standard.sizes(work_type)` gives them
   for `mobile` and the web breakpoints (`BREAKPOINTS` at 800 px high) for any other work type or none.
2. **The phone page.** With `[delivery] work_type = "mobile"`, `design.py prototype` writes `data-platform="mobile"`
   on the `html` element of each page and of `index.html`. The standard's stylesheet holds the phone rules
   under that attribute: the page at most 430 px wide and centred, its content clear of the safe areas (59 px
   at the top, the iOS status bar, the largest of the three, and 34 px at the bottom, the home indicator),
   every control at least 48 by 48 px, a list row at least 48 px high. A version is a phone version when its
   pages carry the mark; the mark, not the setting read later, decides how the version is rendered and checked,
   so a record never changes meaning when the setting changes.
3. **The phone frame.** `design.py screenshots --version` opens each page of a phone version in a phone frame:
   a wrapper, written outside the version, with the screen at its size, the status bar band and the home
   indicator drawn half-transparent over it so that content under them is seen, and a 12 px bezel. In the frame
   it measures, besides the sideways scroll, `touch` (`small` when a visible control is under the platform's
   touch size: 44 at the iOS size, 48 at the Android sizes) and `safe-area` (`under` when text or a control
   lies under the status bar with the page at its top, or under the home indicator with the page at its end).
   Each entry of `screenshots/reflow.json` for a phone version also holds `height`, `touch` and `safe-area`,
   each `not run` without a browser; a web version's entries keep their four keys.
4. **Phone patterns.** SPEC-0037 rule 1's library gains six patterns, after the eleven web ones, each with
   `default` and the six required states, on the standard's classes only: `bottom tab bar` (three tabs),
   `top app bar with back`, `bottom sheet`, `floating action`, `pull to refresh` and `offline banner`;
   `list and detail` (ADR-0904) is the seventh mobile pattern, and `design_standard.MOBILE_PATTERNS` names
   the seven. The stylesheet gains the classes `app-bar`, `tab-bar`, `tab`, `fab` and `refresh`.
5. **Checks.** For a declared `mobile` work type, `check_design.py` fails, through
   `design_prototype_check.mobile_problems`, as SPEC-0037 rule 7: a page of a phone version without the mark;
   a control whose size, read from its inline style and from the top-level rules of the version's two
   stylesheets whose selector is a tag, classes or a role (with or without the attribute ancestor), is under
   44 by 44 CSS px (named "at the iOS size") or under 48 by 48 ("at the Android sizes"); and a bottom tab bar of
   more than five tabs (`MAX_BOTTOM_TABS`). It fails, as rule 8, a `small` touch or an `under` safe-area entry of
   the reflow record, naming the size. A control is a `button`, `select`, `textarea`, an `input` other than a
   hidden one, an element of class `button`, `nav-link` or `tab`, or of role `button` or `tab`; a plain link in
   a sentence is not one (WCAG 2.2 SC 2.5.8's inline exception). Messages name the rule, the version and the
   screen, never the size found.
6. **What does not change.** Any other work type writes, renders and checks the prototype as before. A mobile
   project's latest version written before this change is not failed: it reads
   `design: <v> predates the phone frame; write a new version for phone sizes`, information only. An imported
   version (`i<n>`) is never rewritten and is not rendered by `screenshots --version`; `design_compare.py`
   keeps its web widths (decision recorded on the pull request). `[design]` settings are unchanged; personal,
   local and GitHub modes write the same files; with no browser the entries read `not run`, never passed.
7. Path classes changed: `scripts/agk/` (`design_standard.py`, `design_prototype.py`, `design_render.py`,
   `design_prototype_check.py`, `check_design.py`), `tests/kit/` (the new `test_design_mobile.py`, and the
   pattern count and docstring of `test_design_standard.py`) and `kit/` (the pattern library, the standard's
   stylesheet; `kit_hashes.py` leaves `kit/hashes.json` unchanged). No workflow, label, ruleset or required
   check changes.

## Consequences

A phone app's prototype is shown at phone sizes in a phone frame, with its tab bar, app bar and sheets in the
platforms' form, and the check fails small touch targets, overfull tab bars and content under the status bar or
home indicator before the person signs off. The phone padding uses the largest safe area for all three sizes,
so an Android page has more top space than its status bar needs. The static touch check reads simple selectors
only and does not compute the cascade's specificity; the frame's measurement is the exact one where a browser
runs. Native screenshots of the built app beside the prototype are later, with brief #2179 (`Q-2183-1`).

## Alternatives

- One stylesheet per platform, chosen by the size: rejected, since a version folder holds exactly `standard.css`
  and `theme.css` (SPEC-0037 rule 5) and the same page must pass at all three sizes.
- A frame page inside the version folder: rejected, since a frame is an `iframe`, which rule 5 forbids in a
  version, and a version's pages are checked against the inventory; the frame lives in the renderer's
  temporary wrapper, as the reflow wrapper does.
- The touch check only in the browser: rejected, since `check_design.py` runs with no browser in CI and
  governance; the static check catches an explicit small size, the frame measures the rest.

## Residual

- 2026-11-29: SPEC-0037 rule 1 does not yet name the six phone patterns, nor rule 8 the phone sizes and the
  frame; its reviewers patch the text (principle 6: agents propose patches).
- 2026-11-29: `design_compare.py` compares a build with a frozen version at the web widths; comparing a phone
  version in the frame is open.
