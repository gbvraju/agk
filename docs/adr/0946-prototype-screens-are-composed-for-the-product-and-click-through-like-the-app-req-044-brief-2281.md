# ADR-0946: Prototype screens are composed for the product and click through like the app (REQ-044)

- Status: Proposed
- Date: 2026-12-02
- Deciders: maintainers (the owner's word on brief #2281, 2026-12-01T21:36Z: "Yes, file the rich prototype screens brief with amendment 288"; "Maintainer answer: amendment 288 approved", 2026-12-01)
- Related: brief #2281, SPEC-0037 rules 4, 5, 6, 7 and 9, amendment 288, ADR-0944, ADR-0945, ADR-0947, ADR-0905, plan #661
- Requirements: REQ-044

Protected classes: `kit/`, `scripts/agk/`, `skills/`, `tests/kit/`

## Context

The owner judged v1 of a new mobile project's prototype plain, with a click-through that was "worst" (2026-12-02 02:52
IST). SPEC-0037 rule 4 made every page the pattern's fixed block inside the kit's shell, filled from one generic fixture
set (rule 6), and the design skill forbade editing the pages, so no screen showed the product, its nouns or its
language, and screens were reached through the state links and "All flows" rather than the app's own controls.

## Decision

1. **Composition from the patterns.** For `[delivery] work_type` `mobile` and `web-app` the design session writes each
   screen's body into `docs/design/prototype/v<n>/screens/<screen>--<state>.html` from the markup and classes of
   `kit/templates/design-patterns.md`, and `design.py prototype --compose` (`design_prototype.compose`) wraps each body
   in the kit's page shell, frame and presenter panel in place of the pattern's block, with no generic list of links to
   other screens. It composes only the newest version folder that holds `screens/` alone; a written or signed-off
   version is refused (rule 9). A body with a `style` attribute, a class outside the standard (the library's classes
   and the stylesheet's), a script, style, link or frame element, an event attribute or a reference outside the folder
   is refused as rule 4 naming the screen, before anything is written. A state with no body keeps the pattern's page and
   is printed `not composed: <screen>/<state>`. Any other work type is refused naming `[delivery] work_type` and keeps
   today's pages through `design.py prototype`.
2. **Product content, still invented.** A project may add `docs/design/fixtures.json`, the kit's groups extended with
   the product's nouns, units, amounts and sample text; its slots fill pages beside the kit's set. The data guard
   (`design_prototype_check.fixture_problems`, at write and in `check_design.py`) fails, as rule 6 naming the path class
   `docs/design/` and never the value: an email address or link host off `example.com`, `example.org` or
   `example.net`; a phone number outside the invented ranges (North America's 555-0100 to 555-0199 and the UK's drama
   ranges); and a value of six characters or more found in a file under `private/` or `reference/`. A value of a file
   that passes is allowed on a page by rule 7's data check.
3. **Click-through like the app.** The body's tabs, back control, primary buttons and list rows are plain links to the
   page of the screen they open. `design_prototype_check.compose_problems` fails, as rule 7 naming the screen, in a
   composed version (one holding `screens/`): a composed screen whose main content is only plain links, and a flow whose
   next screen the previous screen's entry page links to only from the presenter panel. The runtime is unchanged.
4. **Languages.** A second language in scope is a state of each screen in the inventory (`- State te: yes`); a state
   named in the fixture file's `languages` list is written with that `lang`, switched from the panel's state bar.

## Consequences

A business user sees the product's own screens, content and language and walks each flow through the app's controls.
Composition costs one design-tier call per version. The old path stays for every other work type, and versions written
before this build are not failed (only a version with `screens/` is a composed one).

## Residual

- 2026-12-02: SPEC-0037 rules 4 and 6 change by amendment 288, applied word for word by a later pull request.
- 2026-12-02: the invented phone ranges hold no range for India; a product there shows the kit's ranges (brief Q-2).
- 2026-12-02: the cost per version is to be measured on the next live run (the brief's `(verify)`).
