# ADR-0871: A decision that replaces another marks it, an index shows the decisions in force, and rulings end

- Status: Proposed
- Date: 2026-11-28
- Deciders: maintainers
- Related: ADR-0583, ADR-0824, ADR-0813, ADR-0852, ADR-0560, ADR-0310, ADR-0760, ADR-0778, ADR-0299, SPEC-0021,
  SPEC-0003, SPEC-0004, SPEC-0059, REQ-004, brief #2096
- Requirements: REQ-004

Protected classes: `scripts/agk/`, `tests/kit/`, `kit/`, `config/`, `docs/adr/`

## Context

Of 830 ADRs on main at 11b3213 one says `Superseded` and 116 name a change verb beside another ADR without marking it, so a
reader who wants what is decided about one area reads every file (brief #2096). Standing rulings carry no end date:
ADR-0583's ruling 2 let the rule files grow from 4,239 to 11,693 words in a month. 43 Proposed ADRs older than seven
days reach no one, and no amendment says which approach it follows. The owner agreed the six steps in the steward
chat on 2026-11-28.

## Decision

1. An ADR that replaces another whole carries `- Supersedes: ADR-nnnn[, ADR-nnnn]`; one that changes part of
   another carries `- Amends: ADR-nnnn (decision <k>)[, ...]`, the old one-id form still valid; `- Withdraws:` reads
   as `Supersedes`. Each ADR that `Supersedes` or `Withdraws` names says `- Status: Superseded by ADR-<new>` in the
   same pull request, a Status-line change only (SPEC-0021 rule 3a holds). `check_adrs.py` fails, naming the rule
   and the two ids: (a) a target that does not say `Superseded by` the naming ADR; (b) a `Superseded by ADR-n` that
   ADR-n does not name; (c) an ADR added against the merge base whose `## Decision` names another ADR after a change
   verb (`amend`, `supersede`, `replace`, `change`, `withdraw`, `narrow`, `widen`, `override`; `no`, `not` or
   `nothing` inside the phrase is no change) with no field naming it. A missing target, a self-reference, a second
   superseder and an `Amends` written after the supersession (the amending ADR numbered after the ADR that
   superseded its target) are refused naming the field; an older `Amends` of a since-replaced ADR stays valid. (a) and (b) read the tree; (c) needs
   a base. `status_of` reads the long form as `Superseded`, so every reader of the status word is unchanged.
2. `check_adrs.py --index [--area REQ-nnn]` prints, per `Requirements:` id with its title from
   `docs/requirements.md`, each ADR in force (`Accepted` or `accepted by record`), the `Amends` parts that name it,
   and Proposed ones without a record last as `waiting`; Superseded and Rejected ones are left out. It prints only,
   exits 0 and refuses an unknown `--area` naming the option. The builder's runtime file reads it before an ADR.
3. `steward_daily.decision_lines(root, today)` adds to `Daily:` a `Waiting decision:` line for each Proposed ADR that
   no Final record accepts and whose `Date:` is more than 7 days old, the five oldest then `and <n> more`, each with a
   mechanical recommendation and, in the kit, its impact (`kit and projects` when a protected class holds a file
   `kit/manifest.json` installs or one of its `kit/templates/` sources, else `kit only`).
4. An ADR added against the base whose title or `Deciders:` names a standing ruling carries `- Ends: YYYY-MM-DD`, not
   before its `Date:`, and `- Root cause: #n`. `rules.ruling_in_force` reads a ruling as in force when its file is
   Accepted or a Final record accepts it, no Accepted ADR withdraws or supersedes it, and its `Ends:` is not past;
   `size_withdrawn` and `imports_withdrawn` call it. The daily list names a ruling ending within seven days, an
   expired one and one with no end date.
5. Each amendment file numbered from `FIRST_APPROACH` holds `## Approach` with `Follows:`, `Lasting because:` and at
   least one `Rejected: <option> (<why>)`; `check_amendments.added_problems` fails a missing one naming the file, the
   line and ADR-0871. A brief's quoted items are not asked for it.
6. `config/signals.toml` gains the `decision-lines` row, and the builder's runtime file lets a builder mark an
   earlier ADR `Superseded by` only when its brief names that ADR as replaced.

## Consequences

A replaced decision cannot stay in force unmarked, and the check runs in every mode; agents read one printed index
per area. The older 116 ADRs are not rewritten (Q-S2-4). No workflow, label, ruleset, required check, `agk.toml` or
`governance_map.CHECKS` change; `kit/hashes.json` is left to the release.

## Residual

- 2026-11-28: a part change does not mark the earlier file, which needs an amendment to SPEC-0021 rule 3a (Q-S2-1).
- 2026-11-28: ADR-0583 keeps no end date until the owner renews it by a new ADR; the daily list says so each day.
