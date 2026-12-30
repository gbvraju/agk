# Planning: from a prototype and documents to an approved plan in GitHub

This page shows how a project's own documents and a customer's prototype become a plan: a scope, milestones,
requirements, one Draft spec per feature area and one brief per piece of work, every line traced to the place in a source
it came from, and then, after your approval, milestones and brief issues in GitHub. It follows SPEC-0043 (REQ-050) with
amendment 163 and SPEC-0037 rule 15 (REQ-044). One recorded walk on an invented project runs every step below end to end:
`docs/runs/plan-walk-2026-11-12.md` (brief #1079, ADR-0460).

## Honest limits

Read these first.

- Estimates are ranges from this project's own history, not promises; AGK drafts from the sources and the person owns
  scope. AGK proposes; you decide what is in and out, and every file it renders is yours to edit.
- The estimator, the milestone status, the baseline with its scope changes and the ceremonies (SPEC-0043 builds (e) to
  (h)) read the project's own history. Until it has enough there is no estimate: the first iterations are
  uncalibrated, and a milestone's `Target:` is your own date or `(verify)`.
- AGK never contacts the customer, and it never reads a source the person did not provide. Never forward a source AGK
  should not read: you choose which documents and which prototype folder go into the repository, and you clean them first.
  The data guard finds secrets and personal data by pattern only, so what it cannot tell from invented text is your call.
- No command here creates anything on GitHub. `publish` prints `gh api` commands; you run them with your own `gh`.

## The path

Run each command from the repository root. `$AGK` is the plugin root (`${CLAUDE_PLUGIN_ROOT}` in a session) or the kit
checkout; the other scripts are installed under `scripts/agk/`.

1. **Import the prototype** (SPEC-0037 rule 15). `/agk:design import <folder>` runs
   `python3 "$AGK/scripts/agk/design.py" import <folder>`, which copies the customer's prototype byte for byte into the next
   imported version `docs/design/imported/i<n>/` with its manifest, and opens no page. You write (the skill drafts)
   `docs/design/imported/i<n>/map.md`: one row per page, `<file> -> <screen>/<state>` with a screen and state of
   `docs/design/inventory.md`, or `<file> -> out: <reason>`. Every state the inventory marks `yes` must be covered by a
   row or a kit version.
   On a new project, with no product requirement in `docs/requirements.md` yet, the inventory may come from the import:
   `python3 "$AGK/scripts/agk/design.py" inventory` writes one screen section per page of the newest imported version,
   its `- Sources:` naming the page; fill its slots from that page and nothing else, and map each page to its screen.
   A map that marks every page `out` while the inventory has no screen is refused (amendment 219, brief #1779).
   Of the kit versions `docs/design/prototype/v<n>/`, only the latest must cover the inventory: a signed-off older
   version that predates a screen added later is not failed for it (brief #1208, ADR-0512).
2. **Turn the prototype into a source** (SPEC-0043 rule 2a).
   `python3 scripts/agk/design_import.py source --version i<n> --slug <slug>` writes once
   `docs/sources/<slug>-prototype-i<n>.md`: a `Kind: design` source with one `## <screen>/<state>` heading per mapped row
   and under it the page's visible text (all text outside `script`, `style` and `template` elements, in document order,
   with the names and placeholders of fields), or `picture: <file>` for a picture page. It refuses a version whose import
   or map check fails, and an existing file. Read the file before anything else reads it: it carries the customer's text.
3. **Add your documents** under `docs/sources/`, one Markdown or text file each, converted and cleaned by you, each
   starting with `Source:`, `Kind:` (`sow`, `brd`, `prd`, `design`, `charter`, `openspec` or `other`), `Version:` and `Date:` and a
   blank line (rule 1). `python3 scripts/agk/check_plan.py` checks the headers and prints `ok plan (no plan)` while there
   is no `docs/plan/`.
4. **Draft the proposals.** `/agk:plan-intake <path outside docs/>` first runs `python3 scripts/agk/plan_intake.py states`:
   the data guard scans every source before any line is read (exit 2 when the guard is not installed, exit 1 on a finding,
   naming the file, the kind and the place, never the text), and each line it prints is a state the inventory gives as
   `yes` that the prototype source does not show, which becomes an open question. The skill then reads the sources and
   writes one proposals file: scope, milestones, requirements, feature areas, briefs and conflicts, every item citing a
   location (`<file>:<line>` or `<file>#<heading>`). A point no source settles is an open question marked `(verify)`,
   never a made-up value. With a work type set, the plan starts with one foundation brief in `M1` that every other
   `M1` brief depends on (SPEC-0072 rule 4); with none, no foundation brief is proposed until the work type is set.
5. **Validate.** `python3 scripts/agk/plan_intake.py validate --proposals FILE` prints `ok proposals` or one line per
   problem, naming the rule and the item's key, never its text. A size, a range or a date that no cited location states
   is refused as an open question. Above `[plan] max_questions` of `agk.toml` (60 by default) it also prints
   `warning: <n> open questions`: questions of one kind about one feature area count as one, and a cross-reference that
   names no source heading is a note on its requirement, never a question.
6. **Render, once.** `python3 scripts/agk/plan_intake.py render --proposals FILE` (the plugin's copy works the same)
   prints the conflicts and then the open questions for you, and writes, as new files only, `docs/plan/scope.md`,
   `docs/plan/milestones.md`, `docs/plan/requirements-proposed.md`, one Draft spec per feature area under `docs/specs/`
   and one brief per brief under `docs/plan/briefs/M<n>/`. From then on these files are yours. The requirements enter
   `docs/requirements.md` through your own intake pull request, and you replace each brief's `Advances:` key with its
   `REQ-n` number. Once they are in, run `python3 "$AGK/scripts/agk/design.py" inventory` once: it keeps every line of
   `docs/design/inventory.md` and adds a section for each new requirement, so you fill only the new `- Screens:` slots,
   which the requirements' `Source:` lines point at; the kit's own requirements already read
   `no screen: a rule of the kit`.
   After a fix to the proposals, `render --proposals FILE --again` runs a second pass: it rewrites only the files the
   last render wrote that nobody has edited since (it keeps their digests in `docs/plan/render-digests.json`), creates
   the new ones, and leaves each file you edited as it is, naming it; a feature area's Draft spec is written once.
7. **Trace and count.** `python3 scripts/agk/check_plan.py --trace` prints one row per source location: the requirement,
   the spec rule, the brief, the merged pull request (with `--facts FILE` and `--numbers FILE`) and the test, `none` where
   a link is missing. It ends with the coverage line, `ok plan: <a> of <b> in-scope source lines have a requirement, ...`.
   Each heading of a prototype source counts as one in-scope location, so `<a> of <b>` shows every mapped screen and
   state has a requirement. The trace is printed, never committed. The kit's own requirements (REQ-001 to REQ-099 of
   `docs/requirements.md`) have no project source, so the check, the trace and the counts leave them out unless one
   carries a `Source:` line. Each open question and unsettled conflict is also in the `Questions for business` section
   of `docs/plan/scope.md`, with the keys of the requirements and briefs it blocks on its `Blocks:` line, which you may
   edit.
8. **Review the scope, then approve.** Before the approval, run `/agk:scope-review <report path outside docs/>` in a
   fresh session (ADR-0517): without reading `docs/plan/scope.md`, `docs/plan/prototype-coverage.md` or a planning
   report, it compares every source and imported prototype version with `docs/requirements.md` and the briefs, and
   writes one report of what nothing covers and of each conflict, changing no file. Read it; when you ask, its second
   step triages each finding (covered, gap, out of scope or decision) into `docs/plan/scope-triage.md`, and you bring
   each gap into the plan before approving. Then, on the plan's pull request, an account listed in `spec_approvers` of `config/reviewers.yaml` posts
   `Approve: plan <full head ID>`. A session never posts it; in solo mode it is part of your `Confirmed:` comment.
9. **Publish.** Save the pull request's comments as a file and run
   `python3 scripts/agk/plan_intake.py publish --comments FILE --head SHA [--numbers FILE]`. Without the approval it exits
   2. It prints one `gh api` command per milestone, then per brief in dependency order, and runs none. A brief waits until
   `--numbers` (a JSON object from key to number, which you save from the commands you ran) names its milestone and every
   brief it depends on, so each `Depends-on:` names `#<n>`. Run `publish` again after each round until nothing is
   withheld. Before the briefs it prints one issue command per question of that section, labelled
   `agk-business-question` and never `agk-brief`, and each brief a question blocks waits for its number and then names it
   with `Blocked-by: #<n>`, so `session.py plan` holds it as `waits for question #<n>` until business answers in the
   issue and closes it (ADR-0508). In personal mode it writes the questions and the briefs through the file forge
   instead. Once nothing is withheld, run
   `/agk:board --yes` on your own machine: it makes the plan's GitHub Project board once and adds every brief with its
   milestone, size and expected hours, and each later run adds only the new ones (ADR-0506). Each brief issue shows a
   `Persona: <key> <name>` line, the persona of the requirement it advances, and the board is one business can sign
   off from (ADR-0507):
   - **The template board, made once.** In GitHub, make one Project (your template) with three views: `Sign-off`, a
     board grouped by Status; `Questions`, a table filtered to `Card kind` Question; and `Roadmap`, a roadmap by
     Milestone. Then put its `<owner>/<number>` in `[plan] board_template` of `agk.toml` (or pass `--template
     OWNER/NUMBER`): each project's first `/agk:board --yes` copies it, with its views and columns. Without a template
     the command creates an empty board and prints the three views to make once.
   - **The fields.** The command adds `Persona`, `Requirement` (the `REQ-n` numbers), `Screens` and `Sign-off` (Pending,
     Signed off, Changes asked) when the board lacks them, fills them on each new card from the brief issue and sets
     `Sign-off` to Pending; it never changes a value a person set. Once a question is there it also adds `Card kind`
     (Work, Question), which marks each card; GitHub's own `Type` field is never created or written, and an older
     board's own `Type` field of Work and Question is kept.
   - **How business signs off.** The business reader opens a card, reads its `What`, `Acceptance`, persona and screens
     in plain words, and sets `Sign-off` to Signed off, or to Changes asked with a comment on the issue. An open
     question is an issue of its own, so it shows in the `Questions` view.
   - **The formal gate.** The board's `Sign-off` is a reading aid, not a record: the plan's gate stays the owner's
     `Approve: plan <full head ID>` line of step 8.

   **Dependency first, cycles to the owner.** Under the overlap rule a brief waits for running work that touches its
   files, but never for work that waits on it: when a taken brief or its open pull request carries `Depends-on: #n`
   (directly or down a chain of open briefs), brief #n starts ahead of it, and `plan`, `next` and `claim` print
   `#n starts ahead of #h, which depends on it (overlap on <file> ignored)`. Every other overlapping holder still holds
   it. When #n also waits on the holder, the plan prints `CYCLE: #a and #b wait on each other (Depends-on); the owner
   chooses which goes first`, starts neither, and `plan --json` lists it under `cycles` with the one `Owner needed:`
   line that names the `Depends-on:` lines to remove (brief #1432, ADR-0600).

10. **Lock the scope for business.** `/agk:scope-lock` writes `docs/plan/scope-lock.md` from the plan in plain words for
   readers who are not technical: per milestone the screens it makes work, what a person can do there, its dates and
   estimated hours; the go-live date; what comes after go-live; what is not included, and why; the decisions; the
   questions with the date each is needed by; and the risks with their answers (brief #1219, ADR-0518). It prints the
   text of a scope lock issue in the same words and creates no issue; a PDF is optional, printed with a browser you
   already have. While the file exists, `check_plan.py` fails each of its lines that holds a requirement number, a file
   path, a brief key or a builder or pull request figure, naming the line, never the text.

## From an idea

A project that starts from an idea, with no customer prototype, reaches the same published plan: its vision, its charter,
its signed-off kit design and its accepted stack become the planning sources (SPEC-0043 rules 2a and 2b as amendment 174
proposes; brief #1216, ADR-0515). With `stage_pulls = "stage"` in the `[plan]` table of `agk.toml`, which you set by hand for
now (the steward's setup asking for it is a later step), the steps below go in four pull requests, one per stage, each on its own
branch from the default branch and merged by you before the next stage starts (brief #2021, ADR-0836). Every check runs
on each push of a stage, and each approval names its head and is tied to its own record's digest, so a later push in the
same pull request never voids an earlier approval of another record; a fix to an approved record asks its approval
again. Absent, the setting is `"step"`: each step is its own pull request, as before, so an upgrade changes nothing.

- **Discovery pull request.** The day-zero record, the grill record, the domain confirmation, the vision and the
  charter ADR (step 1).
- **Design pull request.** The inventory, then the prototype, the usability record and the glossary (steps 2 and 3):
  `Approve: inventory <full head ID>` on the head that adds the inventory, `Approve: design v<n> <full head ID>` on a
  later head, and each sign-off row in a commit that changes only `docs/design/signoffs.md`.
- **Technical design pull request.** The stack options ADR, then, after the architect's choice, the accepting commits
  of `stack-accept` on the same branch; the domain model, the data model and the parts list where their specs are
  built; and the three planning sources (steps 4 to 6).
- **Plan pull request.** The proposals, the scope review report, `Approve: plan <full head ID>`, the publish and the
  scope lock (steps 7 to 13). The board (step 14) runs on your own machine.

1. **Vision and charter.** `/agk:start "<problem statement>"` or `/agk:vision "<idea>"` writes `constitution/vision.md`
   and the charter ADR `docs/adr/<n>-project-charter.md`; you review and merge it, and the charter ADR is Accepted.
2. **Design inventory.** `/agk:design inventory` lists every screen and state; you agree it with
   `Approve: inventory <full head ID>`.
3. **Prototype and sign-off.** `/agk:design prototype` draws the kit version `docs/design/prototype/v<n>/`; you sign it
   off with `Approve: design v<n> <full head ID>`, and its `design` row is appended to `docs/design/signoffs.md`.
4. **Stack and architect.** `/agk:stack` writes the stack ADR `docs/adr/<n>-stack-options.md` with its options; the
   architect accepts one option, which sets the ADR `Accepted`.
4a. **The parts list.** The steward asks your research permission (`steward_owner.py research`), reads each
   candidate library's health on a yes, and runs `python3 scripts/agk/parts_record.py draft --proposal <file outside
   docs/>`, which writes `docs/parts.md` once: one row per need with its reason, the alternatives, the licence and the
   dated health, only candidates that meet the `[parts]` floor kept. You are asked only about a paid licence, a
   licence off your list, an outside service that costs money or sends data out, and a need with no healthy part;
   the architect reviews the rest and sets `Confirmed by: <who> (<date>)` (SPEC-0076 rules 3 and 7).
4b. **The data model.** For a product that keeps data, the steward runs `python3 scripts/agk/data_model_view.py draft
   --print`, which reads `docs/domain/` and prints the first two sections of `docs/data-model.md`. You are asked only what
   is kept, for how long and who may see it: one question lists every choice that has a recommendation, with its reason, and a plain yes
   accepts them all; the others are asked one at a time, never past five business questions in the conversation, and what
   is left stays `open` for the architect (ADR-1089). Your yes goes on its `Approved by the person:` line, with the digest that `python3 scripts/agk/gates/data_model.py --digest` prints, so a later change to that
   section asks you again. The architect writes the other three sections in the `contract` brief (SPEC-0075 rule 5).
5. **The design source.** `python3 scripts/agk/design_import.py source --version v<n> --slug <slug>` writes once
   `docs/sources/<slug>-prototype-v<n>.md`, one `## <screen>/<state>` heading per page `<screen>--<state>.html` with its
   visible text. It refuses a version that is not signed off with the digest its folder has now.
6. **The vision and architecture sources.** `python3 scripts/agk/plan_sources.py vision` writes once
   `docs/sources/vision.md` (`Kind: charter`) from the vision and the Accepted charter ADR, and
   `python3 scripts/agk/plan_sources.py architecture` writes once `docs/sources/architecture.md` (`Kind: other`) from
   the Accepted stack ADR, each text unchanged with every heading kept, and `python3 scripts/agk/plan_sources.py parts`
   writes once `docs/sources/parts.md` from the confirmed parts record. For a product that keeps data,
   `python3 scripts/agk/plan_sources.py data-model` writes once `docs/sources/data-model.md` from the approved data
   model. Each refuses an ADR that is not Accepted, a parts record not confirmed, a data model without the person's
   yes, and an existing file. Commit the sources in one pull request (with `"stage"`, the technical design pull request).
7. **Draft the proposals.** `/agk:plan-intake <path outside docs/>`, as in step 4 of the path above.
8. **Validate.** `python3 scripts/agk/plan_intake.py validate --proposals FILE`, as in step 5.
9. **Render.** `python3 scripts/agk/plan_intake.py render --proposals FILE`, as in step 6.
10. **Trace.** `python3 scripts/agk/check_plan.py --trace`, as in step 7.
11. **Review the scope, then approve.** First run `/agk:scope-review <report path outside docs/>` in a fresh session
    and read its report (ADR-0517); then an account of `spec_approvers` posts `Approve: plan <full head ID>`, as in
    step 8.
12. **Publish.** `python3 scripts/agk/plan_intake.py publish --comments FILE --head SHA [--numbers FILE]`, as in step 9.
13. **Lock the scope for business.** `/agk:scope-lock` writes `docs/plan/scope-lock.md`, as in step 10 (brief #1219).
14. **Board.** `/agk:board --yes` on your own machine, as in step 9.

## From a prototype and an OpenSpec file

When the customer gives a click-through prototype and an OpenSpec functional file (capabilities, each `Requirement:` with
its `SHALL` text and each `Scenario:` with its `GIVEN`, `WHEN`, `THEN` and `AND` steps, in one Markdown file or as an
`openspec/` folder with `specs/` and `changes/`), the file's own requirements and scenarios become the plan's, read by a
script and never rewritten by a model (SPEC-0043 amendment 166, ADR-0472, ADR-0473, ADR-0474).

A customer's file is processed only where the customer's contract allows it, and never enters the kit's repository. It
goes into the customer project's own `docs/sources/` (in personal mode, the private state), and every example and test of
the kit uses invented files only.

0. **Capture a prototype drawn by script.** When the prototype is one HTML file whose screens a script draws, an import
   of it holds one page, its map one row and its source almost no screen text, so it cannot be compared with the plan.
   First capture each screen and each state as its own HTML file, named `<screen>--<state>.html`, with any headless
   browser you have (the kit installs none), and import that folder instead; `/agk:design import` prints a `notice:`
   line when a version has one page drawn by script (brief #1204, ADR-0511). The plan is approved only after the trace
   of step 6 has run with the prototype source, so its `unmatched screen:` lines are read before the approval, not
   after.
1. **Import the prototype** with `/agk:design import <folder>`, write its map, and turn it into a source with
   `python3 scripts/agk/design_import.py source --version i<n> --slug <slug>`, as in steps 1 and 2 above.
2. **Import the OpenSpec file.** `python3 scripts/agk/plan_intake.py openspec-import <file or folder> --slug <slug>`
   runs the data guard over every file first, then copies each one unchanged under its `Kind: openspec` header into
   `docs/sources/openspec-<slug>/`, never over an existing folder.
3. **Read it.** `python3 scripts/agk/plan_intake.py openspec --slug <slug> --out FILE` (with `FILE` outside `docs/`)
   writes the partial proposals file: one area per capability, one requirement per `Requirement:` heading with its text
   exactly, one acceptance line per scenario ending with its location, persona candidates, and an open question for each
   point the file leaves open, such as a requirement without a scenario or an open change.
4. **Complete the draft.** `/agk:plan-intake <FILE>` starts from that file and adds only milestones, briefs, sizes and
   screens; it never rewrites a requirement the file defines.
5. **Validate and render** with `python3 scripts/agk/plan_intake.py validate --proposals FILE` and
   `python3 scripts/agk/plan_intake.py render --proposals FILE`, as in steps 5 and 6 above.
6. **Trace and count.** `python3 scripts/agk/check_plan.py --trace` adds, after the first count of the coverage line,
   `<a> of <b> scenarios have an acceptance line and <c> a test`: `<c>` counts a scenario whose acceptance line is
   criterion n of a requirement `REQ-nnn` that a test marks `REQ-nnn ACn`, and reads `and a test: not read` without
   `--facts FILE`. With the prototype source it prints, before the coverage line, one `unmatched scenario: <location>`
   line per scenario whose steps name no screen of the map and one `unmatched screen: <screen>` line per screen that no
   scenario names; with `--trace` it also prints one `info plan: scenario <location>: ...` line per scenario, naming the
   screens and states it is matched to. These lines are information, not failures: read each one with the person before
   the plan is confirmed.
7. **Approve and publish.** First run `/agk:scope-review` in a fresh session and read its report, as in step 8
   above; then the approver posts `Approve: plan <full head ID>`, and
   `python3 scripts/agk/plan_intake.py publish --comments FILE --head SHA [--numbers FILE]` prints the commands, as in
   steps 8 and 9 above.

## Sprints and ceremonies

Once the plan has its baseline (`docs/plan/baseline.json`), it runs in iterations of `[plan] iteration_days` working days,
Monday to Friday (10 by default, a whole number from 1 to 30), numbered from 1 from the baseline's date (SPEC-0043 rules 23
and 24). Four commands print the text of each ceremony from the facts (`facts.py --weeks N`); you paste it, post it or save
it under `docs/plan/iterations/<n>/`. AGK runs no meeting, posts nothing and files nothing.

- `python3 scripts/agk/plan_ceremony.py planning --facts FILE` proposes the open briefs for the next iteration, in
  milestone, then `Depends-on`, then priority order, up to the measured capacity (the P50 of briefs closed per past
  iteration), or `capacity unknown` while uncalibrated, with the estimator's forecast. You accept or change the list.
- `python3 scripts/agk/plan_ceremony.py daily --facts FILE --stalls FILE` prints at most ten lines: what finished since
  the previous working day, what is in progress, and what is blocked and why, from a saved `stalls.py --json` output.
- `python3 scripts/agk/plan_ceremony.py review --facts FILE --matches FILE` lists, per milestone touched in the iteration,
  its exit criterion with the merged pull requests, requirements done and proof, or `no evidence yet`; the signed-off
  design version; and each `Demo:` screen and state with the `Design match:` line of a merged pull request and the persona
  whose story it completes. `--matches` is a JSON file you save: pull request number to its `Design match:` lines.
- `python3 scripts/agk/plan_ceremony.py retro --facts FILE --stalls FILE` prints measured facts only (estimates within
  range by size, median waits, rework, stalls by kind) and at most three candidate briefs, printed for you and never filed.

Estimates are ranges from this project's own history, not promises; AGK drafts from the sources and the person owns scope.
The first iterations are uncalibrated, AGK never contacts the customer, and it never reads a source you did not provide.

## New paths have one owner

A path a brief adds (`Adds:`) belongs to that brief from filing until it merges or closes (brief #1425, ADR-0598). Before
filing a batch, name every new folder with `python3 scripts/agk/plan_names.py batch FILE` (one base per line, by the
convention `<feature>-m<milestone>-<part>`, never a counter such as `gaps1`), and check each saved brief with
`python3 scripts/agk/check_brief.py FILE --root .`: an entry that another open brief or pull request already adds, or that
differs from one only in case, is refused with a free name. The `brief` skill (`/agk:brief`) takes the same step: it runs
`plan_names.py batch` before any `Adds:` line names a new path (brief #1442, ADR-0603). A fix that renames a folder proposes only a name from
`plan_names.py next --base <path>`, written `rename <old> to <new>`; `conductor.py check-verdict` refuses a held one
with the holder and a free name (brief #1441). `plan_names.py impact <path>` lists who renames it, matching whole path
segments only (the steward edits a brief not yet taken; a taken one gets a fix list, and its builder renames on its
branch). The plan lists two older briefs that already
clash as `CLASH:` and starts neither until one is renamed; nothing renames a merged path.

## When a step refuses

Every refusal names the rule and the file, the item's key or the setting, never a value. Fix the source, the map or the
proposals file and run the step again; never edit a check to make it pass. `docs/guides/reference.md` lists each command
with its options.
