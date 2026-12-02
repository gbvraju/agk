---
name: design
description: List every screen and state of a product (the inventory), then write a prototype version of them to click through, from the kit's design standard and the theme, for the person to sign off by a line. Writes files; never commits.
disable-model-invocation: true
argument-hint: "prototype | inventory | import <folder>"
---
<!--
SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
SPDX-License-Identifier: LicenseRef-AGK-Proprietary
AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
-->

# /agk:design

`/agk:design inventory` lists every screen and state before anything is drawn; `/agk:design prototype` then draws them
as a prototype version to click through (SPEC-0037). `/agk:design <name>` no longer writes a mockup folder: `design.py
write` refuses, naming rule 12 and pointing to `/agk:design prototype`, and writes nothing. The existing folders of
`docs/design/mockups/` are only read and checked, as before.

**When to import and when to draw.** Import when the customer's prototype is the design: `/agk:design import <folder>`
keeps it unchanged as an imported version `i<n>` (SPEC-0037 rule 15). Draw when there is no prototype yet:
`/agk:design inventory`, then `/agk:design prototype`. A project may hold both kinds. What of a customer's prototype may
be committed is the person's call, made before the import: it may hold real names and data that no check can tell from
invented ones, so ask the person, and import only the folder they name.

An engine only drafts. If `[engines]` in `agk.toml` has a `design` key, it names a skill the session can see (`agk doctor`
reports it as present, absent or missing); use that skill to draft the brand record and the inventory's slots. If the key
is absent, use the kit's templates. Either way the text is written in the kit's shape and passes `check_design.py`.
An engine never decides, never approves, and never edits a protected file by itself: the owner gives every brand value and
its source, and a value the owner did not give stays in brackets.

**When the person names an app they like.** The grill asks a `web-app` or `mobile` project once, while no design is
signed off: "Is there an app or site whose feel you like, and what do you like about it?" An answer of none writes
nothing. Otherwise write `docs/design/inspirations.md` (in personal mode, the sidecar's design records), one `## ` section
per inspiration with `- Source:` (its name and, if given, ` — <https link>`), `- Liked:` (layout, navigation, density,
tone, motion or colour mood, in the person's words), `- Patterns:` (names of the design standard's patterns, such as
`map-with-bottom-sheet`, `live-status` or `list-and-detail`) and `- Not taken:` (logos, artwork, text, brand names,
markup), and play it back for the person's yes (brief #2181, ADR-0904). When no pattern fits, write
`- Patterns: ask: <what they like>` and ask the person which pattern is closest; never guess one. Two inspirations that
disagree, such as a dense one and a calm one, are put to the person as one choice. A screenshot the person shares stays
outside the repository unless they say it may be committed. `/agk:design inventory` then proposes one screen per
pattern, its `- Inspiration:` naming the section it follows, so the sign-off shows which screen follows which
inspiration. Nothing of the other app is copied: `check_design.py` fails a version holding a file the record names, the
`Source:` name on a page, or an `external.txt` link to its site. The record adds to the brand inputs and never replaces
the owner's own brand. An inspiration given after sign-off opens a new design version and never edits the signed one.

## /agk:design prototype

`/agk:design prototype` writes the next version folder `docs/design/prototype/v<n>/` (`v1`, `v2` and so on, never
overwritten) from the kit's design standard, `docs/design/theme.md` and the agreed `docs/design/inventory.md`, and from
nothing else: `index.html` (the flows and the start of each demo path), one page `<screen>--<state>.html` for each screen
and state, `standard.css`, `theme.css`, the kit's runtime `agk-prototype.js` unchanged, `demo.md` (one sentence for the
presenter per step) and `README.md`. Every page has a state bar of plain links to every state of its screen and plain
links to the screens it links to, so it works by clicking, opened from the files, with no build step and no server.

Before the first version, run the brand step (SPEC-0037 rule 2 by amendment 290; ADR-0951) unless `[design] brand_step
= false`. Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/design.py" brand` (with `--logo-file <file>` when the person
has a logo, which is copied unchanged and no concepts are drawn). It writes `docs/design/brand.md` and, under
`docs/design/brand/`, three logo concepts made only from the product's name and the kit's shapes, two or three theme
pairings (an accessible palette and a typeface pairing from the kit's open-licence fonts) as light and dark swatch cards,
and the tones: the voice of the words (friendly, professional or simple and local) and the look (calm, bold or playful).
Show the logos and the swatch cards to the person as preview cards in the chat, say that each logo concept is original,
made from the product's name and the kit's shapes only, with no trademark search, and say each `ask the person:` line.
Record the answer with `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/design.py" brand --choose --logo <wordmark|monogram|icon|own>
--pairing <n> --voice <voice> --look <look> --said "<the person's words>"`; the theme's logo, fonts, colours and preset
are then filled from it. With no reply the recommended pairing is used and reported as at risk until chosen. In team
mode the choice is a spec approver's.

Compose every screen by `${CLAUDE_PLUGIN_ROOT}/kit/templates/design-principles.md`: one main action per screen, the
8-point spacing grid, the type scale, colour roles and contrast, consistent components, the mobile patterns, the states
that guide the next step and the words in the chosen voice. Where a pinned pack's design skill is in use (SPEC-0077),
follow it as well, never weakening a kit check. A product whose inventory lists screens gets a framed prototype: `mobile`
the phone frame, every other work type the browser frame with the desktop, tablet and phone widths in the panel; a
product with no screens gets no prototype (its `Demo:` or `Walkthrough:` line).

1. Fetch the default branch and make sure the work tree is clean; if it is not, stop and say so. Create the branch from the
   default branch, and write the version; with `[plan] stage_pulls = "stage"` (ADR-0836) stay instead on the design pull
   request's branch, which holds the agreed inventory, and write the version there:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/design.py" prototype
```

   It refuses, naming rule 3, when the inventory's digest has no `inventory` row in `docs/design/signoffs.md` (the
   person's `Approve: inventory` line comes first). With no `docs/design/theme.md` it writes one on the standard from
   the kit's template, with the evidence line set to the version and its brand record filled from the discovery brand
   answer (`docs/discovery/*.md`) with each value's source; a brand colour too light or dark to read at 4.5:1 is
   written as a proposed shade. Say each `ask the person:` line it prints to the person as printed. An existing theme
   is never rewritten; an old-format theme is moved onto the standard, its five tokens kept in value and its brand
   record, source lines and evidence line carried over unchanged. For `mobile` or `web-app` do not run it: compose in
   step 2, which makes the theme the same way.
2. For `[delivery] work_type` `mobile` or `web-app`, compose the screens for the product (SPEC-0037 rules 4 and 6 by
   amendment 288; ADR-0946). First write `docs/design/fixtures.json`: the kit's groups extended with the product's
   nouns, units and amounts and sample text in each language in scope (`"languages": ["en", "te"]`), every value
   invented in the same shape as a real one, never the person's real words, town or counts, and never from
   `private/`, `reference/` or a real record; email addresses and links on `example.com`, `example.org` or
   `example.net`, phone numbers in the invented ranges. Then, as the design tier, for each screen and state of the
   inventory write its body into `docs/design/prototype/v<n>/screens/<screen>--<state>.html` (the next free version)
   using only the markup, classes and icon slots of `${CLAUDE_PLUGIN_ROOT}/kit/templates/design-patterns.md` and fixture
   slots such as `{{tanker.name}}`: no `style` attribute, no script, no event attribute, no class outside the
   standard and no reference outside the folder. Make it click through like the app: each tab, back control, primary
   button and list row is a plain link to the page of the screen it opens in the inventory's flow
   (`<screen>--<state>.html`); the presenter panel keeps the state switch and the demo path. A second language in
   scope for this milestone is a state of each screen (`- State te: yes` in the inventory), its body in that language;
   a later-milestone language is one sample screen marked as later. Then compose:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/design.py" prototype --compose
```

   It refuses a body outside the library naming the rule and the screen, and a fixture file that fails the data guard
   naming `docs/design/`; a state with no body keeps the pattern's page and is printed `not composed: <screen>/<state>`,
   which is reported, never passed. Any other work type keeps the step 1 pages. Do not edit the composed pages,
   `standard.css` or `agk-prototype.js`, and add no script; a signed-off version is never recomposed (a change is a new
   version). Fill the brand record from what the owner gave, and from nothing else; a value still unknown stays in
   brackets and is reported as at risk.
3. `screenshots/` in a version folder is written only by `design.py screenshots`, never by hand. Where a headless
   browser is found, `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/design.py" screenshots --version v<n>` writes one
   screenshot of each page at each breakpoint, in light and dark, and `screenshots/reflow.json` (`ok` or `sideways`);
   without one it says so and every entry reads `not run`, never passed.
4. For a `web-app` or `mobile` project, add the version's `## v<n>` section to `docs/design/usability.md` in the form of
   `${CLAUDE_PLUGIN_ROOT}/kit/templates/usability.md`: one `### <screen id>` per screen of the inventory, each of the ten
   heuristics `pass`, `finding: <text>` or `not applicable: <reason>`, judged on the pages (an imported version `i<n>`
   the same). Keep older sections as they are. The accessibility target is WCAG 2.2 level AA unless the discovery's
   `accessibility` answer names another standard. Check, and correct the theme or the record on a failure, at most
   three rounds, then stop and report:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/check_design.py"
```

   then run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/kit_root.py" governance` (in an installed project it runs `make -f agk.mk agk-governance`). Both must pass. `design: the theme is not approved yet` is information, not a failure.
5. Before the person sees the version, review its look (SPEC-0037 rule 8, amendment 289). Write the screenshots with
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/design.py" screenshots --version <version>`: for `mobile` and `web-app`
   they add the review shots, 390 by 844 (and 1280 for a web app), screen only, in light and dark. Start a fresh
   read-only reviewer agent (kind `review`) with only those `screenshots/review-*.png` and
   `${CLAUDE_PLUGIN_ROOT}/kit/templates/design-review.md`; it returns a score of 18 and at most five findings. Record it
   with `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/design.py" review --version <version> --score <score>` (or
   `--score not-run` when no browser or no model could run it), which writes the version's line `reviewed: <score>/18`
   or `reviewed: not run` and prints the next step. Below 13 of 18 write a new version from the findings (never an edit
   of a signed-off one) and review it again, at most three rounds; then show the best with its findings named. Never hand
   a version over without its `reviewed:` line. The review is advice: never a check failure and never a sign-off. In
   team mode it is advice to the spec approvers; in personal mode it runs the same in the sidecar; an imported version
   `i<n>` is reviewed as information only, and nothing is written into its frozen folder.
   Then show the person three phone screenshots in the chat (the first screen of the two main flows and one state),
   with the path of the version's `index.html` to open, and ask the one sign-off question in plain words. Say what the
   checks cannot check: that the brand values are the owner's and that the colours suit the product. Sign-off is the
   person's: a comment on the pull request whose first line is `Approve: design <version> <full head ID>`, from an
   account listed in `spec_approvers`. A session never posts that line and never approves a version itself; once
   signed off a version is frozen, and a change is a new version.
6. Print the next steps, with the requirement the design serves. A change of only `docs/design/` carries `Brief: none (design)`,
   which passes whether or not the repository has an open brief; add `--brief <n>` when the work answers one. The script prints
   the body as a file path and its text, only after the repository's own `check_pr_body.py` passed it; use the body unchanged.

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/engines.py" design-next-steps --req REQ-<n>
```

Do not commit or push, and do not open a pull request: the person or their session does.

## /agk:design import

`/agk:design import <folder>` copies the prototype a customer gave you into the next imported version
`docs/design/imported/i<n>/` (`i1`, `i2` and so on, never overwritten), byte for byte and whatever its file types, into
`files/`, and writes `manifest.json` (each file's path, size and SHA-256, the digest and the pages) and `external.txt`
(the external links its pages make, for the person to read; they block nothing). It reads files only and opens no page.

1. Before the import, ask the person which folder may be committed to the repository; import only that folder. Fetch
   the default branch, make sure the work tree is clean (stop and say so if it is not), create the branch from the
   default branch, and import:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/design.py" import <folder>
```

   It refuses, naming rule 15 and copying nothing, a symbolic link, a folder inside `docs/design/` and an empty folder.
2. Do not edit, rename or remove a file of `files/`, and copy nothing of it into the theme, the inventory, a fixture, a
   test or a kit version. The inventory is still made from the requirements and the specs alone; the person turns the
   prototype into requirements first.
3. Draft `docs/design/imported/i<n>/map.md` for the person: one row for each page of the manifest,
   `<file> -> <screen>/<state>` with a screen and state of the inventory, or `<file> -> out: <reason>`. The map is the
   person's work; the check judges it. Check, and correct the map on a failure, at most three rounds, then stop and
   report: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/check_design.py"`, then `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/kit_root.py" governance` (in an installed project it runs `make -f agk.mk agk-governance`).
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/doctor.py"` prints one `design import:` line per version with its manifest
   and map state, as information.
4. With no `docs/design/theme.md`, write the theme, which needs no inventory row:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/design.py" theme
```

   It writes the theme on the standard from the kit's template, its brand record filled from the discovery brand answer
   and its evidence line naming the imported version (the newest kit version when there is one). Say each
   `ask the person:` line it prints to the person as printed. It refuses an existing theme (rule 2) and a project with
   no version (rule 7), writing nothing, and reads nothing of `files/`.
5. Sign-off is the person's: `Approve: design i<n> <full head ID>` from an account listed in `spec_approvers`. A session
   never posts it. Once signed off the version is frozen; a corrected map or a new delivery is a new version, imported
   again. Do not commit or push, and do not open a pull request: the person or their session does.

## A UI build against its signed-off version

The builder of a UI brief (one with a `Screens:` line) compares each named screen and state with the signed-off version
before it marks its pull request ready (SPEC-0037 rule 11). It needs `render` in the `[design]` table of `agk.toml`, the
project's command that writes the built page of a screen and state into `AGK_DESIGN_OUT`:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/design_compare.py" --version v<n> --screens "<screen>/<state>, ..."
```

It prints `<screen>/<state> match` or `<screen>/<state> drift: structure, tokens, pixels` (the kinds found), ending
`; pixels: not run` without a headless browser, and exits 0 on drift: put each line in the pull request body as a
`Design match:` line and leave the judgement to the conductor. A build that changes no screen named by a `Screens:` line
runs none. The browser runs offline; an imported page is opened only through the script's own files server, and a line
may end `; external: <n> not loaded (...)` (copy it whole). An exit 1 naming `did not open the imported page` means the
browser showed an error page: report it, do not copy a `Design match:` line for it. An exit 1 that names the sandbox or root means the
machine's browser cannot start its sandbox: tell the person so in plain words and point to the guide section the message
names; never add `--no-sandbox` or wrap the browser for them.

## /agk:design inventory

`/agk:design inventory` lists every screen and state of the product before anything is drawn (SPEC-0037 rule 3), in
`docs/design/inventory.md`.

1. Fetch the default branch, make sure the work tree is clean (stop and say so if it is not), create the branch from the
   default branch, and write the skeleton; with `[plan] stage_pulls = "stage"` (ADR-0836) this branch is the design pull
   request's, which the prototype continues. The script reads `docs/requirements.md` and the `Requirements:` lines of
   `docs/specs/`, writes one section per requirement with its specs filled and every other slot empty, refuses when the
   file exists, and never fills a slot. On the path from an idea (no requirement from REQ-101 up yet, an Accepted
   `docs/adr/<n>-project-charter.md`) it also writes one `M<n>` section per charter milestone, whose `- Sources:` line
   names the charter and each discovery document with `Screens: yes` or `open` (amendment 217):

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/design.py" inventory
```

2. Fill the slots from the requirements and the specs (for an `M<n>` section, from the sources it names), and from
   nothing else; if `[engines]` in `agk.toml` has a `design`
   key, its skill may draft them, and the session writes them into the file's shape. Each requirement gets its screens or
   `no screen: <reason>`; each screen gets its own section with its flow, its pattern (one of the kit's design standard),
   the screens it links to and a `State` line for `default`, the six required states and any state a spec names, each
   `yes` or `n/a: <reason>`. Never leave a required state out, and never take a name or a text from `private/` or
   `reference/`.
3. Check, and correct the file on a failure, at most three rounds, then stop and report. The check, not the session,
   decides that the inventory is complete; it names the rule and the screen of each problem:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/check_design.py"
```

4. Leave the agreement to the person. The person agrees the inventory with a comment on its pull request whose first line
   is `Approve: inventory <full head ID>`, from an account listed in `spec_approvers`; a session never posts that line,
   and nothing is drawn before it is there. Do not commit or push, and do not open a pull request: the person or their
   session does.

## Next on the path from an idea

On the path from an idea (`docs/guides/planning.md`, "From an idea"): after `/agk:design inventory` is agreed, `/agk:design prototype`; after
the prototype is signed off, `/agk:stack`.
