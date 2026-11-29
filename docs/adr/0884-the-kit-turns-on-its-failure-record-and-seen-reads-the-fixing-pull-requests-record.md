# ADR-0884: The kit turns on its failure record, and `seen` reads the fixing pull request's record

- Status: Proposed
- Date: 2026-11-29
- Deciders: maintainers
- Related: ADR-0303, SPEC-0046, REQ-053, brief #2136, Q-2136-1, #2105, #2106, #2112, #2113, #2115
- Requirements: REQ-053

Protected classes: `agk.toml`, `scripts/agk/`, `tests/kit/`

## Context

The kit's `agk.toml` had no `[failures]` table, so `failures.py issue-body` and `run` printed or refused with
`setting: failures.issues`, and step 3 of `docs/runbooks/red-default-branch.md` ("when `[failures] issues` is on") was
skipped (#2106: "Runbook step 3 not run"). The same test file was red twice on 28 Nov (#2105, then #2112 and #2113) and
the repeat was matched by hand. Measured on main 94c858b (Q-2136-1): `seen` is not gated by the setting and needs
`--signature`; it found nothing because #2112, the closed `found-bug` issue, holds no fix record in its own body: the
record is only in the merged pull request that names it with `Fixes-failure:` (#2106 for #2105, #2115 for #2112).

## Decision

1. The kit's own `agk.toml` gains `[failures]` with `issues = true`, `artifacts = false` and `artifact_paths = []`
   (SPEC-0046 rule 2, `Q-S0046-11`). The default for projects stays off and the template is unchanged (Q-1 of the brief).
2. `failures.py seen` keeps its command, `--signature` required (SPEC-0046 rule 9). A closed `found-bug` issue whose
   own body holds no fix record takes the record of the newest merged pull request whose body has
   `Fixes-failure: #<issue>`, and it matches as the same test only when that record's `Symptom:` names the test as one
   whole word: the id itself or its last part (the name after `::`; a file id is its path), quotes and punctuation
   around the word aside. Nothing else in the issue's body is read for a match (Q-2136-1: no text search).
3. The order and the limit of rule 9 are unchanged: the exact signature first, then the same test, newest first,
   at most three lines. An issue's own record is read before a pull request's.
4. `seen` also reads the issues titled exactly `The default branch is red` (`session.RED_TITLE`), open or closed,
   opened in the last 14 days, with one more listing call (`issues?state=all&since=`), as decision 2 reads a
   `found-bug` issue: by its record, from its body or from the fixing pull request. This changes SPEC-0046 rule 9,
   which named the closed `found-bug` issues only, by the owner's ruling (Q-2136-1 (a), comment 7250283464).
5. A red issue of that window with no fix record, in its body or in a pull request, prints
   `seen: #<n> (no fix record)` after the `seen before:` lines, newest first, at most three (brief answer 4).

## Consequences

A builder on a red default branch of the kit now runs runbook step 3. A found bug closed by hand, whose fix record
names its test, is found as seen before. `failures.py run` and `issue-body` act in the kit as SPEC-0046 describes for a
project that turns the setting on. A new `found-bug` issue opened by `run` carries the same lines. A record whose `Symptom:` names no test (as #2115's) still matches nothing.

On main of 2026-11-29, `seen` with the 28 Nov test id names #2105, fixed by #2106. A record-less red issue, such as one
closed by a re-run, is still listed as having no record.

## Residual

None.
