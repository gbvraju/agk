---
name: stack
description: Write one Proposed ADR that sets out two or three stacks as options, with trade-offs and the practices each brings, for the architect to accept one. Writes one file; never commits.
disable-model-invocation: true
argument-hint: ""
---
<!--
SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
SPDX-License-Identifier: LicenseRef-AGK-Proprietary
AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
-->

# /agk:stack

`/agk:stack` writes one Proposed ADR, `docs/adr/<adr>-stack-options.md`, in which two or three stacks are options. The architect accepts
one; the ADR then locks it. Run it after the owner approved the vision.

An engine only drafts. If `[engines]` in `agk.toml` has a `stack` key, it names a skill the session can see (`agk doctor` reports it
as present, absent or missing); use that skill to draft the options. If the key is absent, use the kit's template. Either way the text
is written through the kit's template and passes the kit's check. An engine never decides, never approves, and never edits a protected
file by itself; it does not accept an option. The stack ADR is a new file under `docs/adr/`, which is not changed by an engine's draft
anywhere else.

1. Fetch the default branch and make sure the work tree is clean; if it is not, stop and say so. Read the next free ADR number, create
   the branch from the default branch, and write the skeleton:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/engines.py" stack-ids
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/engines.py" stack-write
```

   Before the options, with a declared work type, draft the solution record (SPEC-0072 rule 8 by amendment 304) from the
   grill's answers file, unless `docs/solution.md` already exists; it maps the shape, capabilities, domain and each
   critical answer to a shipped part, or marks it `gap` for a recommendation from `steward_owner.py research` on the
   person's permission, and the standard's one yes confirms it:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/solution.py" draft --answers ANSWERS
```

   With a declared work type (`work_type` in the `[delivery]` table of `agk.toml`, the owner's line), `stack-write` reads that
   type's shipped playbook (`config/playbooks/<work type>.toml`) and writes into the skeleton one **Practices** bullet per gate
   of the playbook, `- <id>: check (step: <step>)` or `- <id>: judgement`, each marked `(playbook <work type>)`, and the
   playbook's `[testing]` profile, `always_full` paths and `map` suggestions into the parenthesis of `test selection`, once per
   option. They are proposals, never a vendor choice: the architect chooses as today, and a project adds a gate of its own as
   one more practice bullet, never by editing the playbook. `stack-write` refuses a declaration whose playbook is missing or
   fails `check_playbooks.py`, naming the setting and never its value, and writes nothing. Without a declaration the skeleton
   is the template as before.

   Option A is the kit's recommended stack for the declared shape (`config/stack-defaults.toml`, the maintainers' rows; the
   `default` row without a declaration), marked `(recommended)` with its four effects and a `Why:`; when the committed tree
   already holds one other stack, Option A keeps that stack instead, never a rewrite (brief #1591, ADR-0671).

2. Fill the skeleton from the vision and the charter, and from nothing the owner did not give. In the Decision: **Options** has two or
   three bullets `- Option A — <name>. Trade-offs: Cost: <plain phrase>; Build speed: <plain phrase>; Security: <plain phrase>;
   Uptime: <plain phrase>. Parts: <name> <exact version> <licence id>, ... External services: <service>, <service>. Practices:
   <practice>, <practice>.`, where `Parts:` names the runtime, the framework and the database engine only, libraries going to the parts record
   `docs/parts.md` chosen per need after the stack is accepted (amendment 258), each with the latest stable version read that day and its SPDX licence id, marked `(verify)` until the
   foundation's pull request, where the lock settles it: that pull request removes the mark of each part its lock pins, changes no
   version of the accepted record, and copies from `pins.py locked`; the four effects in
   words a business person reads, and one option, the default unless the needs in the charter or the discovery document rule
   it out, carries `(recommended)` after its name and `Why: <the need it meets>.` after its trade-offs; an option whose stack
   has no standards pack yet says "code checks for this choice come later" in its `Build speed:` or `Security:` phrase;
   where `External services:` names, once and before `Practices:`, each service outside the product that the option relies on
   (identity, email, storage, queues or schedulers, payments, and so on), and is left out when the option relies on none;
   **Practices** has one bullet for every practice any option names, `- <practice>: check (step: <the governance step the adopting
   build adds>)` when a check can verify it (pinned actions, least privilege, security headers, a host-boundary test), or
   `- <practice>: judgement` when it is recorded judgement only, and keeps the template's `local profile` bullet; it keeps the
   template's `fast tests` and `test selection` bullets too, and writes in the parenthesis of `test selection`, for each option,
   the `[testing]` profile and the `always_full` paths of `agk.toml` it proposes (`docs/guides/testing.md`), keeping or
   amending the playbook's proposals where the skeleton holds them; **Chosen** stays `none yet`. With or without `[domain] packs` in `agk.toml`, each option bullet is followed by one
   indented line, never a bullet, filling the `Domain fit: TODO(architect)` slot: `  Domain fit: meets because <reason>` or
   `  Domain fit: cannot meet: <pack>.<constraint>, ... because <reason>`, naming each `hard` constraint of the composed
   packs the option cannot meet (SPEC-0074 rule 8, amendment 273); `<reason>` is 20 to 300 characters in the person's
   words and names each constraint met or, with no pack set, the needs from the charter or the discovery document that the
   option meets (the class size, one writer, the waiting list); with no pack set never write `cannot meet:`; an option that
   cannot meet one is kept and shown, never dropped, and may still be chosen on the person's yes; a pack's `[[references]]` are offered as
   options with their source, never imposed. On the prototype path (or any
   project with an inventory) the Context holds a `Screens to build` line; fill each option's `Build speed:` phrase with how it
   builds those screens (server-rendered pages, a client framework, a component library), from the inventory and the signed-off
   version, and from nothing the owner did not give, and keep the line in the Context. Never set `Status: Accepted` and never name an option as chosen: that is the
   architect's, in a later change. When `[architecture] layers` in `agk.toml` has more than the single default layer `src`,
   compare `[quality] designs` interface designs for each layer (two by default; with `designs = 1`, write one design and
   say so): keep the chosen one in the option and the rejected one in the `## Designs compared` section after
   `## Decision`, one line `- <layer> layer: chosen: <design>; rejected: <design> (<why>)` each, outside the `- Option`
   bullets; with the single default layer `src` (or no `[architecture] layers`) leave that section empty. When the
   `quality-settings` line of `python3 scripts/agk/doctor.py` refuses the `[quality]` table (`setting: quality.designs`),
   stop on that line (amendment 236, SPEC-0072 rule 5).
3. Check, and correct the file on a failure, at most three rounds, then stop and report:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/engines.py" stack-check
```

   then run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/kit_root.py" governance` (in an installed project it runs `make -f agk.mk agk-governance`). Both must pass.
4. Then say what the check cannot check: that the options are the right ones and that the trade-offs are true. Say each `note:`
   line `stack-check` printed: a part whose licence is not on the project's allowed list (`config/licences.toml`, else the
   kit's default list) is chosen only with a project ADR that widens that list, the one way for any tool's licence (the
   `licences` step fails on it after the lock otherwise), and an option that `cannot be accepted` names the refusal
   `stack-accept` would give, to be fixed in the record first. Each practice marked
   `check` is added as a governance step by the build that adopts the stack, not by this command. Then say how an option is
   accepted after the architect's choice: by one ordinary commit that sets `Status: Accepted` and
   `Chosen: Option <X> — <one-line reason>` together (the line reads `3. **Chosen**: Option <X> — <one-line reason>`), and nothing
   else. It is not a `Final:` commit: a `Final:` commit may change only status lines, and while the ADR is Proposed the check
   refuses any `Chosen` but `none yet`, so only the two lines together pass. `stack-check` accepts the pair. With
   `[plan] stage_pulls = "stage"` the commit follows on the same branch as the options, in the technical design pull
   request (ADR-0836), which `stack-accept` allows: it needs a branch that is not the default branch, not the record
   merged; with `"step"` (the default) the record is merged first and the commit goes in its own pull request. The
   expected verdict is a plain `Verdict: cleared <sha>`. The build which accepts the stack also
   copies the chosen option's `[testing]` values, as the ADR's `test selection` practice gives them, into the `[testing]` table
   of `agk.toml` in the same pull request as the ADR, by a second ordinary commit that changes nothing else, so one ADR sets
   them; the record's `Protected classes:` line, which `stack-write` writes, names `agk.toml` (and, in an adopted project,
   `config/` and `config/agk-baseline/`), so the accepting pull request passes `protected-changes`; after the second
   commit, `stack-check` prints whether the copy matches, in one information line that never fails it. Print the text below for the person, with the ADR number and
   the file name filled in:

   The person accepts with one plain yes to the steward's question (in team mode, a spec approver's yes); they type no line.
   The accepting change is then made in one step by a builder's session from a mechanical brief:
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/engines.py" stack-accept --option <X> --reason "<one-line reason>"` on a fresh
   branch makes exactly the two commits above and nothing else, and refuses, writing nothing, an option the record does
   not hold or a record that is not Proposed or does not pass `stack-check`. A Proposed record written before its
   `Protected classes:` line, or one missing a class, gets that one line in the first commit (`added:`). It then runs
   `protected-changes` against the default branch and prints its line; in an adopted project it prints
   `next: run_gates.py --root . writes config/agk-baseline/ for the new gates; commit it in this pull request`. A
   hand-written ADR that supersedes the stack names its own classes. Where no builder runs, the prompt below does the
   same by hand.

   After the acceptance, on the same branch, refresh the solution record (brief #2665, ADR-1082): it was drafted before the
   choice, and governance fails a record whose `## Stack` does not name the Accepted stack record. The command rewrites
   that section only; when it prints `wrote`, commit `docs/solution.md` alone in one more ordinary commit of the same pull
   request, and the standard's yes is asked again, since the record it confirmed changed; when it prints `unchanged`, there
   is nothing to commit:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/solution.py" refresh
```

   The prompt for the accepting change:

```
Accept option <X> of the stack ADR ADR-<n> (docs/adr/<n>-stack-options.md). With [plan] stage_pulls = "stage", on the technical
design pull request's branch, which holds the record; with "step" (the default), from a fresh default branch, on a new branch. Change
only two lines of that file in one ordinary commit: "- Status: Proposed" becomes "- Status: Accepted", and "3. **Chosen**: none
yet" becomes "3. **Chosen**: Option <X> — <one-line reason>". Then, in a second ordinary commit, copy the [testing] values
that the ADR's test selection practice gives for option <X> into the [testing] table of agk.toml. Then run
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/solution.py" refresh` and, when it prints `wrote`, commit docs/solution.md alone in
a third ordinary commit. Run engines.py stack-check and
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/kit_root.py" governance` (in an installed project it runs
`make -f agk.mk agk-governance`); both must pass. Then run engines.py stack-next-steps and open one pull request with the
body it prints, unchanged. None of these commits is a Final commit, and they change nothing else.
```

   The body of its pull request is never written by hand: after the accepting commit, the session runs
   `stack-next-steps` again on that branch, and it prints the commit, the push and a body whose `Advances:`, `Build-state row:`
   and `Summary:` lines passed the repository's body check (the Summary cut to 120 characters at a word boundary).

   In a project not adopted, on the accepting branch and on every branch until the foundation, governance prints
   `not run pins: no foundation yet` while no lock is committed and the build file declares no dependency; the
   foundation's first dependency, the lock the stack's own tool makes or `docs/architecture.md` ends it, and
   `engines.py stack-files` alone does not (brief #1909).

   On that accepting branch `stack-next-steps` prints one extra step after the body: the default local-profile requirement, a
   ready-to-run `/agk:spec "<sentence>"` made from `kit/templates/local-profile.md` and filled in with the accepted option's
   `External services:` (the whole product on one machine with one command, a stand-in for each external service chosen by a
   setting, invented data seeded on start, a startup guard that refuses it outside the local environment). It is an offer:
   nothing is written until a person runs it. A spec approver (`spec_approvers` in `config/reviewers.yaml`) accepts it with the
   `Approve:` line of the intake; or a maintainer declines it with one line in the Residual of the stack ADR,
   `local profile: declined, <reason of at least 20 characters> (YYYY-MM-DD)`. While neither is done, `stack-check` prints the
   information line `local profile: not decided`, never a failure. Pass the extra step on to the person unchanged.

5. Last, print the next steps of this pull request, the Proposed ADR. Add `--brief <n>` when the work answers a brief, or `--brief none`
   when the person says the repository has no open brief. The script prints the body as a file path and its text, only after the
   repository's own `check_pr_body.py` passed it, and refuses rather than print a body that fails. Use the body unchanged.

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/engines.py" stack-next-steps --brief <n|none>
```

Do not commit or push, and do not open a pull request: the person or their session does.

The product's one architecture record (amendment 205): when the foundation builds it, `python3 scripts/agk/gates/layers.py
--write-record` writes `docs/architecture.md` with the accepted option's `External services:` under `## Outside services`
and in the `## Diagram` (a fenced Mermaid or text block; no image); the foundation fills `## Context`, `## Parts`,
`## Data stores` and `## Needs` from the merged discovery, the numbers quoted from the needs answer only. A project's own
`stack` or `vision` engine fills the same sections. A front-door design under `docs/design/architecture/` carries one line
`Architecture: docs/architecture.md` and adds only what its problem changes.

The data model, once an option is accepted and before the planning sources (SPEC-0075 rule 5, brief #2677): the steward
drafts its first two sections. The command reads `docs/domain/` and writes nothing; when it prints `no domain model yet`
or `no data store`, stop here and ask nothing:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/agk/data_model_view.py" draft --print
```

Put the two printed sections in `docs/data-model.md`, in the form of `kit/templates/data-model.md`; a record that exists
changes only on the person's yes. Ask the person only the business choices still `open`: what is kept, for how long,
who may see it, and whether a field printed as `sensitive` is health, payment or confidential. The draft prints each under
`Open points` with `recommend: <value> (source: <where>)` or `recommend: none`; a point about a file's form is yours to fix,
not a question. With no open point, ask nothing. A planning conversation asks at most five business questions, the ones
asked before this step included (SPEC-0075 rule 15, brief #2683):

1. Count the `Decision:` notes of this conversation, one per question asked: `steward.py refresh --session <id> --since <the
   time of your Started: note>` lists them (in personal mode it lists every note: count those after your `Started:` note).
   Say in each question how many remain after it.
2. Show in the chat every point that has a recommendation, with its source and its reason (why it fits this product), in plain
   words (SPEC-0075 rule 5). Then ask them all in one question,
   with one `steward_owner.py ask`: a plain yes accepts them all, and the person can change any item by its name. Group the
   items that share a recommendation; when the line would pass 500 characters, give their number and point to the list shown.
   On a no to the whole list, ask its items in turn, within the limit.
3. Then ask each point with `recommend: none` as its own plain question, the ones that hold personal, health or payment data
   first. `ask` needs a recommendation: give your own with its reason, and say that it is yours and has no source.
   After each answer run the draft again: an answer gives the other entities of the same class a recommendation, and those go
   together in the next question.
4. When five are asked, stop and never ask a sixth. The points left stay `open` in the record, and one `Note:`
   (`steward.py record`) lists them as open points for the architect.

Use no engineering word. After each question record one `Decision:` note, for a no too, that names each choice and its source
(`steward.py record`), write the answers in the entities' rows (a class with `domain_model.py classify`), and put the date and
the words of the last yes on the `Approved by the person:` line. In team mode the same list and question go to a
`spec_approvers` login (SPEC-0073 rule 12); in personal mode nothing is posted. Leave the keys and a relation that cites no
rule `open`: they are the architect's, who writes the other three sections in the `contract` brief.

Next on the path from an idea (`docs/guides/planning.md`, "From an idea"): once an option is accepted, the planning sources:
`python3 scripts/agk/design_import.py source --version v<n> --slug <slug>`, `python3 scripts/agk/plan_sources.py vision`,
`python3 scripts/agk/plan_sources.py architecture` and, once the person approved the data model,
`python3 scripts/agk/plan_sources.py data-model`, then `/agk:plan-intake <path outside docs/>`.
