# ADR-0945: A prototype wears a real theme: icons, a chosen palette and a style preset (REQ-044)

- Status: Accepted
- Date: 2026-12-01
- Deciders: maintainers (the owner's word on brief #2280, 2026-12-01T21:36Z: "Yes, file the rich prototype theme brief with amendment 287")
- Related: brief #2280, SPEC-0037 rules 1, 2 and 7, amendment 287, ADR-0944, ADR-0905, ADR-0904, brief #1840, plan #661
- Requirements: REQ-044

Protected classes: `kit/`, `scripts/agk/`, `tests/kit/`

## Context

The owner rejected v1 of a new mobile project's prototype (2026-12-02 02:52 IST) as plain: the kit ships no icon set,
so tabs and buttons carry words only; with no brand colour `design_brand.theme_block` keeps the standard's accent
without asking; and the person's inspiration answer ("simple tabs at the bottom and big, clear buttons, like the ride
apps") changed nothing on the screens.

## Decision

1. **The icon set.** The kit ships `kit/templates/design-icons.svg`: 62 outline icons as `<symbol>` elements, drawn
   with `stroke="currentColor"` so an icon takes the text colour and its contrast follows the tokens. They are the
   icons of lucide-static 0.460.0 under the ISC licence (on the kit's licence list, `kit/templates/licences.toml`),
   whose notice is `kit/templates/design-icons-LICENSE.txt` beside it (brief Q-1). For `[delivery] work_type`
   `mobile` and `web-app`, `design.py prototype` copies it unchanged into the version folder as `icons.svg`, and a
   page uses an icon only by `<svg class="icon" aria-hidden="true"><use href="icons.svg#name"></use></svg>`.
2. **The patterns use them.** The tabs of the bottom tab bar and every primary action (`button-primary`) of the
   pattern library carry an icon, chosen by the action's word. The standard gains the `.icon` class, a tab of icon
   above label, and, on a phone page, list rows as cards on the surface colour with the first elevation and
   full-width primary actions. For any other work type the writer removes the icon markup, so those pages are today's.
3. **The palettes.** `design_brand.PALETTES` is a table of accessible accents, each with a light and a dark shade
   that pass every accent pair of the standard (4.5:1 for text, 3:1 for UI parts). For `mobile` and `web-app`, with no
   brand colour, `design_brand.palette_ask()` offers the first three in plain words (the first recommended), and
   `design.py palettes` prints them with their shades for the swatches. Until the person chooses, the theme uses the
   recommended palette and its primary line stays a placeholder, so it is reported as at risk. The choice is passed as
   `--palette <name>` to `design.py prototype` or `design.py theme`, which write the palette's shades into the theme
   block and the brand record line `- primary: <light shade> — source: the person's choice, <date> (palette <name>)`.
   An unknown name is refused naming the setting `--palette`. A brand colour the person gave is used as today.
4. **The presets.** The theme's layout block may hold `- style: ride|office|calm`
   (`design_standard.PRESETS`), which sets the density beside it (`ride` comfortable, `office` compact, `calm`
   spacious) and the `data-style` attribute of each page; the standard's `[data-style]` rules set only its radius
   tokens (`design_standard.PRESET_TOKENS`), so a preset changes nothing rule 2 does not already leave to the layout.
   The new theme's preset comes from `docs/design/inspirations.md`: liked words of calm or space give `calm`; else a
   mobile or ride pattern, or the word ride, gives `ride`; else `office`. With no record there is no style line. An
   unknown style fails the theme check naming the layout block, never the value.
5. **The check.** `design_prototype_check.icon_problems` (called by `check_design.py`) fails, as rule 1, a version's
   `icons.svg` whose SHA-256 is not in `ICON_HASHES`, and, in a phone version that holds `icons.svg`, a tab or a
   primary action with no `use` naming a `<symbol id>` of that file, naming the screen. A `use` reference outside the folder fails as a link (rule 7).

## Consequences

A business user opening a mobile or web-app prototype sees an app with icons, the colour they picked and the feel of
the app they named. Versions written before this build hold no `icons.svg` and pass as before; other work types keep
today's theme and pages. An existing theme is never rewritten.

## Residual

- 2026-12-01: SPEC-0037 rule 1's text is changed by amendment 287, applied word for word by a later pull request.
- 2026-12-01: in team mode the palette choice is a spec approver's; the kit records only the choice and its source.
