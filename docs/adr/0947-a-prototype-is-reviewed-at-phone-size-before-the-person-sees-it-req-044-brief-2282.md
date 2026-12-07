# ADR-0947: A prototype is reviewed at phone size before the person sees it (REQ-044)

- Status: Accepted
- Date: 2026-12-02
- Deciders: maintainers (the owner's word on brief #2282, 2026-12-01T21:36Z: "Yes, file the rich prototype review brief with amendment 289")
- Related: brief #2282, SPEC-0037 rules 7, 8 and 9, amendment 289, ADR-0944, ADR-0945, ADR-0905, ADR-0512, SPEC-0077, plan #661
- Requirements: REQ-044

Protected classes: `agk.toml`, `kit/`, `scripts/agk/`, `skills/`, `tests/kit/`, `tests/kit_dev/`

## Context

The owner rejected v1 of a new mobile project's prototype (2026-12-02 02:52 IST) as plain, with a poor click-through.
It had passed every check: SPEC-0037 rule 7 keeps the checks taste-free, and `design_render.py` writes screenshots that
nobody looks at before the person does.

## Decision

1. **The look checks.** `design_prototype_check.look_problems` (called by `check_design.py`) fails, as rule 7 naming the
   screen and never a value, in the latest version of a mobile project that is a phone version and is not signed off:
   a screen outside the phone frame (for a version that is not a framed one; `frame_problems` checks a framed one), a
   screen whose `main` holds only plain links (links without a class, headings and list or block wrappers, with no other
   text or element), a bottom tab without an icon (`svg`) and a placeholder name (`PLACEHOLDER_NAME`). The brief's other
   items were already on main: a control under 48 by 48 CSS px and more than five bottom tabs (`mobile_problems`) and a
   bracketed placeholder (`page_problems`). An older or a signed-off version is never failed by them (amendment 173's
   latest-version rule; a frozen version cannot change).
2. **The review shots.** `design.py screenshots --version v<n>` also writes, for `[delivery] work_type` `mobile` and
   `web-app` (`design_standard.review_sizes`), `screenshots/review-<page>-<width>-<mode>.png` of `index.html` and each
   page at 390 by 844 (and 1280 for a web app), screen only, in light and dark, and `screenshots/review.json`. With no
   headless browser, or with `render = false` in `[design]`, every entry reads `not run` and the review reads `not run`,
   never passed. Any other work type keeps today's screenshots.
3. **The review.** `kit/templates/design-review.md` is the six-item rubric (0 to 2 each, of 12, at most five findings).
   The design skill gives a fresh read-only reviewer only the review shots and the rubric, records the score with
   `design.py review --version v<n> --score <n>|not-run` (`design_review.py`, kit-only), which writes the version's
   README line `reviewed: <score>/12` (the writer starts it at `reviewed: not run`) and prints the next step: below the
   bar of 9 a new version, at most three rounds, then the best is shown with its findings. A signed-off version's line
   is refused (rule 9).
4. **The hand-over.** The skill hands a version over only with its `reviewed:` line, showing the person three phone
   screenshots in the chat with the path to open, and asks the one sign-off question; the sign-off stays the person's.
   The review is advice: never a check failure and never a sign-off (brief Q-1). In team mode it is advice to the spec
   approvers; personal mode runs the same in the sidecar; an imported version is reviewed as information only.

## Consequences

A plain or broken prototype is caught before the person sees it, at the cost of at most three review-tier calls per
version. Versions written before this build are not failed (only the latest unsigned one is checked); a latest version
still unsigned that has a link-only screen or an unframed screen now needs a new version.

## Residual

- 2026-12-02: SPEC-0037 rules 7 and 8 change by amendment 289, applied word for word by a later pull request.
- 2026-12-02: the bar of 9 of 12 is a start, measured on the next three live prototypes (brief Q-2).
- 2026-12-02: the imported version's review writes no line: its folder is frozen by its digest at import.
