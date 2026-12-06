# ADR-0951: A person picks a logo, theme and tone, and every product with screens gets a framed prototype (REQ-044)

- Status: Accepted
- Date: 2026-12-02
- Deciders: maintainers (the owner's word on brief #2296, 2026-12-02T08:39Z: "Yes, file the rich prototype brand brief with amendments 290 and 291")
- Related: brief #2296, SPEC-0037 rules 1, 2, 4, 6 and 7, SPEC-0029 rule 6, amendments 290 and 291, ADR-0944, ADR-0945, ADR-0946, ADR-0947, SPEC-0048 rules 7 and 8, SPEC-0077 rule 9, plan #661
- Amends: ADR-0944 (decision 2), ADR-0945 (decision 1), ADR-0945 (decision 2), ADR-0945 (decision 3), ADR-0945 (decision 4), ADR-0947
- Requirements: REQ-044

Protected classes: `kit/`, `scripts/agk/`, `skills/`, `tests/kit/`

## Context

The first prototype of a live run (2026-12-02) had a placeholder logo, the system font, no tone and, for a product that
was not `mobile` or `web-app`, a page of links. The theme template's font line is `system-ui` and its logo line
`[logo file]`; nothing offered the person a logo, a typeface or a tone; the frame and the theme of briefs #2279 and #2280
reached only `mobile` and `web-app`; and the design skill named no design principles beyond the standard's tokens, the ten
heuristics and WCAG 2.2 AA.

## Decision

1. **Every product with screens.** A version whose inventory lists screens gets the presenter panel, the theme brief's
   palette and preset, and `icons.svg`, for every declared `[delivery] work_type` (a project with none keeps today's
   pages and theme). `mobile` keeps the phone frame; every other work type opens
   in the browser frame of `standard.css` (a window outline with an address bar drawn in CSS, no image), with a width
   switch in the panel (radio inputs, no script): desktop 1280, tablet 834 and phone 390 px. An inventory with no
   screens writes no prototype: `design.py prototype` writes nothing and prints `no prototype:` naming the product's
   `Demo:` or `Walkthrough:` line (SPEC-0048), exit 0. Composition (ADR-0946) stays for `mobile` and `web-app`.
2. **The brand kit.** `design.py brand` writes `docs/design/brand.md` and, under `docs/design/brand/`, three original
   logo concepts made only from the product's name (the discovery brand answer) and the kit's shapes (a wordmark, a
   monogram in a circle and an icon with the name, each an SVG of at most 2 KB with no image, font file or script),
   or, with `--logo-file`, the person's own SVG or PNG copied unchanged and no concepts; three pairings (a palette of
   `PALETTES` with a heading and a body font of the catalogue) as light and dark swatch cards; and the tones: the voice
   (`friendly`, `professional`, `simple and local`) and the look (`calm`, `bold`, `playful`, mapped to the presets
   `calm`, `office` and `ride`). With no product name it draws no concept and asks for the name. `brand --choose
   --logo --pairing --voice --look --said` records the four choices under `## Chosen`, each with `source: the person's
   choice, <date> ("<words>")`; a brand record holding a choice is never rewritten by `brand`. The choice fills only
   the theme lines that are still placeholders or the kit's default (logo, font, primary, the new voice line of
   amendment 291), the theme block's accent and font stacks, and the layout block's style and density; a value the
   person gave stays. With the kit written and no choice, the theme uses the recommended pairing and its font line's
   source stays `[the person's choice] (recommended until chosen)`, so it is reported as at risk.
3. **Fonts shipped, never fetched.** `kit/templates/design-fonts/` holds four families, each one `woff2` file of weight
   400 taken unchanged from the `@fontsource` npm packages, with its licence text beside it: Inter (a sans), Source Sans 3
   (a humanist sans), Source Serif 4 (a serif for headings) and Noto Sans Telugu (its Telugu subset). All four are under
   the SIL Open Font License 1.1 (brief Q-1; `Q-2296-1`). A version folder copies only the families its theme block
   names, and `theme.css` loads them by `@font-face` with a `url()` of the folder; a script a font lacks falls back to
   the system stack. A Telugu project (`"te"` in the languages of `docs/design/fixtures.json`) is offered only Noto Sans
   Telugu as the body font.
4. **The principles guide.** `kit/templates/design-principles.md` holds 50 numbered principles in ten groups, each
   naming its source in words and ending `Held by: check (<what>)` or `Held by: judgement`. The design skill tells the
   session to compose every screen by it and by a pinned pack's design skill where one is in use, never weakening a kit
   check.
5. **The review.** `kit/templates/design-review.md` gains three items: the brand and tone carried through; spacing,
   type and alignment by the guide; one clear main action at every breakpoint of the frame. The total is 18 and the
   bar 13 (`design_review.TOP`, `BAR`); a `reviewed: <n>/12` line written before is read scaled to 18.
6. **The setting.** `[design] brand_step` (true when unset): `false` makes `design.py brand` print that the step is off
   and keeps today's brand record; any other value is refused naming `design.brand_step`.
7. **The check.** `design_prototype_check.kit_problems` (per version) and `brand_problems` (once), called by
   `check_design.py`, fail: a version's `woff2` whose SHA-256 is not in `FONT_HASHES`; a logo SVG of the version or of
   `docs/design/brand/` that holds an image, a script, a font, a style element, a `data:` reference, an event attribute
   or an outside reference; a theme whose logo or font line is still a placeholder or the kit's default after the
   person's choice; and, in the latest kit version of a project whose `[delivery] work_type` is declared and not
   `mobile` and whose inventory lists screens, a page with no browser frame, naming the rule and the file.

## Consequences

A person picks a logo, colours, a typeface and a tone from previews before the first version, and every product with
screens is shown as a framed, branded app. A version before the latest is not checked for the frame, and the latest
version of a project that was written before this build fails until a new version is written; an existing theme keeps
every value the person gave.

## Residual

- 2026-12-02: SPEC-0037 rule 2 and SPEC-0029 rule 6 are changed by amendments 290 and 291, applied word for word by a
  later pull request.
- 2026-12-02: `kit/templates/licences.toml` governs a product's dependencies and does not list `OFL-1.1`; the fonts are
  kit files with their licence texts, as the icon set is. Whether the list gains `OFL-1.1` is the maintainers'
  (`Q-2296-1`).
- 2026-12-02: the kit runs no trademark search; each concept is made only from the product's name and the kit's shapes,
  the steward says so, and the person's choice is the approval (brief Q-2).
- 2026-12-02: in team mode the brand choices are a spec approver's; the kit records only the choice and its source.
