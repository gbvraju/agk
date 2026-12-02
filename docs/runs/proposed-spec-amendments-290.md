# Proposed spec amendments 290 (SPEC-0037; REQ-044)

Date: 2026-12-02 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0951 (brief #2296). The maintainers approved it on the brief ("Maintainer answer: amendment 290 approved",
2026-12-02). The spec is in `docs/specs/` under number 0037 (rule 2). Brief #2296 reserved the number 290. This file
proposes the lines and does not edit the spec. A later pull request applies them word for word.

The sentence (brief #2296): "Before the first prototype the person picks a logo, a theme and a tone from a few previews,
every product with screens gets the same framed, themed prototype, and the steward designs each screen by a checked guide
of established design principles, so a prototype reads like an expert designer's work."

## What is on the default branch today

Read on main at 9508c801 (2026-12-02): `kit/templates/design-theme.md` holds the font line `system-ui` (the kit's
default) and the logo line `[logo file]`, a placeholder; `scripts/agk/design_brand.py` `brand` reads a name, a colour
and a font from the discovery brand answer and nothing offers the person a logo, a typeface or a tone.

## Approach

Follows: rule 2's theme block (the font stacks and the logo), ADR-0945's palette table and presets, and SPEC-0037 rule 5's
copied, hashed kit file.
Lasting because: `check_design.py` fails a version whose font file is not a catalogue file by hash, whose logo SVG embeds
an image, a font or a script, or whose theme keeps a placeholder logo or font after the person chose.
Rejected: fonts fetched from a web font service at view time (a request leaves the folder and the prototype breaks offline)

## Items

1. **SPEC-0037 rule 2, what a project overrides.** After "(density `compact`, `comfortable` or `spacious`, and alignment
   `start` or `centre`)" insert: "; its logo, font stacks and preset are filled from `docs/design/brand.md`, the person's
   choice of a logo (their own file or one of three original concepts made from the product's name and the kit's shapes),
   a theme pairing of an accessible palette and a typeface from the kit's catalogue of open-licence fonts shipped as
   files, and a tone of the words and the look, each with its source line".
   Class: behaviour

No other rule changes.
