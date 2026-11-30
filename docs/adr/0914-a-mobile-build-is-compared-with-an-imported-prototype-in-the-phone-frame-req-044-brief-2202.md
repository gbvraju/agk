# ADR-0914: A mobile build is compared with an imported prototype in the phone frame at its phone sizes (REQ-044)

- Status: Accepted
- Date: 2026-11-29
- Deciders: maintainers (the owner's word on brief #2202, 2026-11-29T18:49Z: "Yes, file all six with amendment 264")
- Related: brief #2202, brief #2183, ADR-0905, ADR-0450, ADR-0446, ADR-0449, ADR-0762, SPEC-0037 rule 11 (amendment 264), SPEC-0073 rules 1 and 2, plan #661
- Requirements: REQ-044

Protected classes: `scripts/agk/`, `tests/kit_dev/`

## Context

`design_compare.py --version i<n>` shot an imported page and the built screen at 1440 px wide, and a picture page at
its own pixel size as a window, with no phone frame and no device scale. In a mobile project the customer drew a phone
screen, so every build read `drift: pixels`: a phone screenshot from a phone is commonly 3 times its CSS size (1179 by
2556 for a 393 by 852 screen), and the built screen shot as a 1179 px window lays out as a desktop page (brief #2202,
root cause `imported-compare-web-only`). ADR-0905 left this open (its decision 6 and Residual; Q-2183-3, answered (a)).

## Decision

1. **The work type decides.** The comparison reads the work type as the prototype does,
   `playbook_format.declaration(root)[0] == design_standard.MOBILE_WORK_TYPE`. Any other work type, or none, keeps the
   comparison of ADR-0450 and ADR-0762 unchanged; the picture never decides.
2. **Pages in the frame.** In a mobile project an imported page (an HTML file) and the built screen are each shot
   inside `design_render.phone_wrapper` at every size of `design_standard.sizes("mobile")` in light mode, the imported
   one through the same files server (`FilesServer`, `design_render.proxied`), the built one offline; the pixels are
   compared per size within `pixel_tolerance`, a share per size, never summed. The visible text is compared once. The
   line stays one per screen and state, `match` or `drift: pixels, text`, with `; sizes: <w>x<h>, ...` naming each
   size that drifted.
3. **Phone pictures at their own scale.** A picture page whose width and height are a phone size times a whole scale
   of 1 to 4 (portrait only) is matched to that size: the built screen is shot in the frame at that size with
   `--force-device-scale-factor=<scale>` and no bezel, so the shot has the picture's own pixel size; the picture is
   shot as before, at its own size through the files server. A built shot that comes back at another size (a browser
   that ignores the flag) reads `pixels: not run`, never passed. Any other picture keeps its own-size shot; a PDF page
   keeps 1440 px.
4. **Never rewritten.** The frame page is written only into the comparison's temporary folder; nothing under
   `docs/design/imported/i<n>/` is written, and the files server still refuses every request outside `i<n>/files/`,
   so a framed page the server never served is refused (`NOT_SERVED`) as before.
5. **The frame without a bezel.** `design_render.phone_wrapper` takes a URL as well as a file, and a bezel width
   (default the 12 px of ADR-0905); with 0 it leaves out the bezel and the rounded corners. Every caller of ADR-0905
   is unchanged.
6. **The rule text** changes by amendment 264 (`docs/runs/proposed-spec-amendments-264.md`), applied on the
   reviewers' approval (principle 6).

## Consequences

A matching mobile build reads `match` against the customer's phone drawing, and a drift names the phone size it was
seen at. A mobile project's imported page costs three shots of each side in place of one. A test reads every window
size the comparison asks for in a mobile project and asserts it is a phone size (framed, or bare at a scale) or the
picture's own size, so no mobile comparison is left at the web width.

## Residual

- 2026-11-29: a kit-frozen phone version (`--version v<n>`) is still compared at the web breakpoints by
  `pixels_drift` (Q-2202-1); it waits for its own brief.
- 2026-11-29: `--force-device-scale-factor` was measured on the Chromium headless build of the cloud session (a
  393 by 852 window at scale 3 gives a 1179 by 2556 shot); other browsers `find_browser` may find are (verify).
