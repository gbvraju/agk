# ADR-0904: A person's inspirations become the design intent, with nothing copied (REQ-080)

- Status: Accepted
- Date: 2026-11-29
- Deciders: maintainers (the owner's word on brief #2181, 2026-11-29T14:50Z: "Yes")
- Related: brief #2181, SPEC-0037 rules 1, 3, 4 and 15 (rule 1's pattern list grows by decision 4), SPEC-0073 rule 1, ADR-0809 (brief #1953), plan #661
- Requirements: REQ-080

Protected classes: `scripts/agk/`, `skills/`, `tests/kit/`, `tests/kit_dev/`, `kit/`, `config/`, `agk.toml`

## Context

A person can say "an app like Uber", but no stage asked for or recorded it: the grill had no question, the
design writer no input and the standard no mobile pattern such an answer could map to, so the inventory and
the prototype could not follow the person's intent (brief #2181, root cause `inspiration-not-read`). The
customer's own prototype is imported byte for byte (SPEC-0037 rule 15); another company's app must never be
copied, so the import is not its door.

## Decision

1. **The question.** `config/playbooks/web-app.toml` and `mobile.toml` gain one grill item, `inspiration`
   (`light`, not critical): "Is there an app or site whose feel you like, and what do you like about it?", the
   brief's two sentences made one question, since every discovery text ends with `?` (SPEC-0048 rule 4).
   Other work types do not ask. `grill.py questions` leaves it out once `docs/design/signoffs.md` holds a
   `design` row, so an adopted project asks only while no design is signed off. An answer of none is kept as
   the person's words and writes no record.
2. **The record.** `docs/design/inspirations.md`, one `## ` section per inspiration with `- Source:` (a name
   and, if given, ` — <https link>`), `- Liked:`, `- Patterns:` (the standard's pattern names, or their slugs
   with `-` for each space; or `ask: <words>` when none fits) and `- Not taken:`. The new installed module
   `scripts/agk/design_inspiration.py` reads it; `check_design.py` fails a malformed section naming
   `inspiration <n>` and the field, never a value, and an `ask:` section prints
   `design: inspiration <n>: ask the person for the closest pattern`, information only. The steward writes the
   record and plays it back for the person's yes (`skills/design/SKILL.md`).
3. **The intent reaches the design.** `design.py inventory` writes, in a new skeleton, one screen per pattern
   of a sound record, in order and once each, its `- Pattern:` filled and its new optional field
   `- Inspiration: inspiration <n>` naming the section it follows; every other slot stays empty for the
   person. A malformed record is refused, writing nothing. `design.py prototype` draws the screens from the
   pattern library as for any screen.
4. **Mobile patterns.** SPEC-0037 rule 1's library gains seven patterns, each with `default` and the six
   required states, using only classes of the standard: `map with bottom sheet`, `live status`,
   `list and detail`, `booking steps`, `chat`, `feed` and `checkout and payment` (a name of one word `checkout`
   would read as a git checkout to `test_windows_checkout.py`). `design-standard.css` gains the classes
   `map-sheet`, `map-area`, `sheet`, `messages` and `message`, on the standard's tokens only.
5. **Nothing copied.** `check_design.py` fails a kit version (`rule 5`) or an imported version (`rule 15`)
   holding an image or font file a section names, a page holding a section's `Source:` name, or an
   `external.txt` link to the host of its `Source:` link, naming the version and the section's number.
6. **Settings.** `[delivery] work_type` decides only whether the question is asked (through the playbook);
   `[design]` settings are unchanged and the record never replaces the owner's brand; personal mode reads the
   record under its own root, as every design record.
7. Path classes changed: `scripts/agk/` (the new module, `grill.py`, `design.py`, `check_design.py`,
   `design_standard.py`, `design_inventory.py`), `skills/` (`design`), `tests/kit/` (the new tests and the
   pattern count of `test_design_standard.py` and the playbook entry count of `test_pack_playbook_source.py`),
   `tests/kit_dev/` (`test_engines_discovery.py` leaves grill items out of the discovery ids, as `engines.py`
   does), `kit/` (the pattern library, the standard's stylesheet, the
   manifest), `config/` (the two playbooks) and `agk.toml` (one `[[testing.map]]` entry for the new
   module). No workflow, label or required check changes.

## Consequences

A project that names an app it likes gets a screen list and a prototype built from the patterns of that app's
feel, and the design check stops any of the app's names, files or links from entering a version. A person's
screenshots stay outside the repository unless they say otherwise (Q-2181-1). An existing inventory gains no
inspiration screens on its own: the proposal is written in a new skeleton only, and an inspiration given after
sign-off opens a new design version.

## Alternatives

- Import the inspiration through `design.py import`: refused, because the import copies files byte for byte.
- Ask the question for every work type: refused by the brief, since a work type without screens has no design.

## Residual

- 2026-11-29: SPEC-0037 rule 1 still lists eleven patterns; its reviewers patch the text to name the seven
  mobile patterns of decision 4 (principle 6: agents propose patches).
- 2026-11-29: an inventory written before a record gains no proposed screen on its own; whether `inventory`
  should append them to an unsigned inventory is open.
