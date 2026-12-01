# ADR-0944: A mobile prototype opens as a phone on its first screen, with the demo controls beside it (REQ-044)

- Status: Proposed
- Date: 2026-12-01
- Deciders: maintainers (the owner's word on brief #2279, 2026-12-01T21:36Z: "Yes, file the rich prototype frame brief with amendment 286")
- Related: brief #2279, SPEC-0037 rules 4, 5 and 7, amendment 286, ADR-0905, brief #2183, plan #661
- Amends: ADR-0905 (decision 2)
- Requirements: REQ-044

Protected classes: `kit/`, `scripts/agk/`, `tests/kit/`

## Context

The owner opened v1 of a new mobile project's prototype (2026-12-02 02:52 IST) and rejected it: `index.html` was a
full-width page of plain flow and state links, and nothing looked like a phone or an app. SPEC-0037 rule 4 makes the first
view a list of flows and puts the state bar inside every screen; ADR-0905 gave a mobile page only a narrow column.

## Decision

1. **The frame.** For `[delivery] work_type = "mobile"` every page of a version is drawn in one neutral phone outline of
   `standard.css`: 390 x 844 CSS px with rounded corners, a status bar (9:41, signal and battery drawn in CSS, no image,
   no brand) and the home indicator, the content inside ADR-0905's safe areas (now on `.phone-screen`, not `body`).
   Below 600 px the frame drops away and the screen fills the viewport. 600 px, not the brief's 480, because SPEC-0037
   rule 1 allows only the standard's five breakpoints in its media queries.
2. **The first screen.** For `mobile` and `web-app`, `index.html` is the page of the first screen of the first flow
   (its `default` state, else its first) with the panel; `web-app` draws no frame (`.app-screen`). Any other work type
   keeps today's link-list index and pages.
3. **The presenter panel.** An `aside` marked `data-presenter`, outside the app's screen, beside the frame from 900 px
   and above it below: the page's name, the state switch (`#states`), the demo step's previous and next links and
   sentence, every flow folded in a `details` with its demo start and every screen's states, and the keys. "All flows"
   leaves the screen. The panel is hidden when the address names `#screen` (CSS `:target`); `design_render.py` opens
   each page at `#screen`, so the reflow record and the screenshots are of the screen alone.
4. **The runtime.** `agk-prototype.js` (version 2) adds the key h, which hides or shows the panel; nothing else changes
   (no request, no storage, no data change). Its hash is added to `RUNTIME_HASHES` beside the old one.
5. **The check.** A phone version of a mobile project whose runtime is the new one is a framed version;
   `design_prototype_check.frame_problems` (called by `check_design.py`) fails, as rule 4 naming the screen, a page
   (`index.html` too) that is not a screen inside the phone frame and an app screen that holds the state switch. A
   version with the old runtime keeps its pages and checks.

## Consequences

A person opening a mobile prototype sees the product as a phone on its first screen, and the demo controls stay out of
the app's design. Versions written before this build are unchanged and still pass.

## Residual

- 2026-12-01: SPEC-0037 rule 4's text is changed by amendment 286, applied word for word by a later pull request.
- 2026-12-01: other work types keep the link-list index; whether they gain the panel is the maintainers' (Q-2279-2).
