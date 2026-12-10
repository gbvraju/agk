# ADR-0996: Each prototype page carries its icons inline, so a page opened from its folder draws them (REQ-044)

- Status: Proposed
- Date: 2026-12-10
- Deciders: maintainers (the owner's word on brief #2415, 2026-12-10T09:38Z: "Yes, file the prototype icons brief with amendment 307"; the maintainer's answer to `Q-2280-3` on #2284)
- Related: brief #2415, ADR-0945, ADR-0951, ADR-0946, SPEC-0037 rules 1, 4 and 7, amendments 287 and 307, `Q-2280-3`, plan #661
- Requirements: REQ-044
- Amends: ADR-0945 (decision 1), ADR-0945 (decision 5)

Protected classes: `kit/`, `scripts/agk/`, `tests/kit/`, `agk.toml`

## Context

ADR-0945 had each page use an icon only by `<use href="icons.svg#name">`. Chromium refuses that external reference
from a page opened as a file (`file://`), so every icon of a prototype opened from its folder is drawn blank, while
the same version served over HTTP draws them (`Q-2280-3`, both checked by screenshot). SPEC-0037 rule 4 asks that the
prototype work opened from the files, with no build step and no server.

## Decision

1. **The page form.** Every icon of a page is `<svg class="icon" aria-hidden="true"><use href="#icon-<name>"></use></svg>`,
   and each page that uses an icon holds once, right after the opening of its body, `<svg aria-hidden="true" hidden>`
   with one `<symbol>` per name it uses, copied from the version's `icons.svg` byte for byte except its `id`, which gains
   the prefix `icon-` (the pattern library uses `filter`, `mail` and `message` as field ids). `icons.svg` is still
   copied unchanged into the version, as the source each copy is checked against; `kit/templates/design-icons.svg`
   and its pinned hash are unchanged.
2. **The writer.** `design_prototype.inline_icons` rewrites each page after it is filled, for every declared work type
   with screens: each `icons.svg#<name>` or `#icon-<name>` becomes `#icon-<name>` and the block is added; a page with
   no icon gets none. A composed body may hold either form. An undeclared work type keeps pages with no icon markup
   (`ICON_MARKUP` matches both forms). It refuses, naming the screen and nothing written, a page whose own markup has
   an id starting `icon-` (`rule 4: <screen>: an id is also an icon's`) and an icon the set lacks.
3. **The templates.** `kit/templates/design-patterns.md` uses `#icon-<name>`; the comment of
   `kit/templates/design-standard.css` names the page form.
4. **The check.** `design_prototype_check.inline_problems` (through `icon_problems`, called by `check_design.py`)
   fails, in a version holding `icons.svg`, a `#icon-<name>` with no inline symbol in its page (`rule 1: <version>/<screen>:
   an icon has no symbol in the page`) and an inline symbol that differs, but for its id and line ends, from the symbol
   of the same name in `icons.svg` or appears twice (`... an icon is not the version's icon set`), naming the screen,
   never a value. A `use` of `icons.svg#<name>` passes as before (`Q-2284-2`); the hash check of `icons.svg` and the
   tab and primary action checks stay, and accept either form.
5. **The spec.** Amendment 307 stands in place of amendment 287 item 1, which is never applied; this pull request
   applies 307's items to SPEC-0037 rules 1 and 7 word for word (`Q-2284-1`).

## Consequences

A prototype opened from its folder shows its icons in Chromium-based browsers; versions written before keep passing,
and a signed-off version is never rewritten. Each page grows by the symbols it uses (a few lines). No new setting,
label, workflow or network call.

## Residual

- 2026-12-10: Firefox and Safari drawing inline symbols from a page opened as a file is `(verify)` by screenshot.
- 2026-12-10: the icon set's own comment still names the old form; changing it would be a new release of the set.
