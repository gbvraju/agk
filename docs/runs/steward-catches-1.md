<!--
SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
SPDX-License-Identifier: LicenseRef-AGK-Proprietary
AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
-->
# Steward catches 1

The steward's lessons on the guard ladder (brief #2585, ADR-1053; the ladder: `docs/guides/guard-ladder.md`). Seeded on 2026-12-22 from the steward's `Lesson:` notes that name a cause, counts and timings only; a lesson with no cause stays on the memory issue. Each row's guard is the one its `Prevent:` line names, else `lesson`.

Kinds (fixed list): `answer-wrong` (an owner override), `list-wrong`, `missed-question`, `review-repeat`.

## The catches

| # | Date | Kind | What happened | Cost | Cause | Guard |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 2026-11-15 | list-wrong | the onboarding harvest counted 151 open questions; only 2 were live | (unknown) | harvested questions were not checked against open pull requests; the rest sat on closed ones | lesson |
| 2 | 2026-11-17 | list-wrong | earlier passes read a skill lookup's "no skill" as a missing skill | (unknown) | the lookup matches the table's stage name, not the skill's name | lesson |
| 3 | 2026-11-20 | answer-wrong | the steward's wait on another session's pull request parked it while its re-prove waited for review | (unknown) | a watch on one pull request applies the owner wait | lesson |
| 4 | 2026-11-20 | answer-wrong | a second pull request was parked by the steward's watch, a repeat of row 3 | (unknown) | a watch on one pull request applies the owner wait | lesson |
| 5 | 2026-11-21 | list-wrong | a triage note carried a time 13 minutes off | (unknown) | the time was typed from a guess, not taken from `date -u` | lesson |
| 6 | 2026-11-21 | list-wrong | two draft briefs carried wrong read times | (unknown) | the time was typed from a guess, not taken from `date -u` | lesson |
| 7 | 2026-11-21 | list-wrong | a push note, a tell and two drafts carried wrong times | (unknown) | the time was typed from a guess, not taken from `date -u` | lesson |
| 8 | 2026-11-21 | list-wrong | a tell carried a time 3 minutes off | (unknown) | the time was typed from a guess, not taken from `date -u` | lesson |
| 9 | 2026-11-21 | answer-wrong | a draft brief's edge-case answer was wrong, so the builder had to ask a question | (unknown) | the answer was written without reading the ADR that decides the case | lesson |
| 10 | 2026-11-21 | list-wrong | a filed brief reserved an ADR number already taken on main 4 minutes earlier | (unknown) | the free number came from an earlier read, not one made at filing time | lesson |
| 11 | 2026-11-22 | list-wrong | a triage note carried a time 8 minutes off | (unknown) | the time was typed from a guess, not taken from `date -u` | lesson |
| 12 | 2026-11-22 | list-wrong | a morning list asked for a decision the owner had posted 47 minutes earlier | (unknown) | the decisions issue was read only at start, not again before the list | lesson |
| 13 | 2026-11-22 | list-wrong | an owner list carried a draft as unfiled after it was filed and merged | (unknown) | the earlier list's items were copied without searching the issues by title | lesson |
| 14 | 2026-11-23 | missed-question | a run missed two tells addressed to it, one carrying an owner yes | (unknown) | the coordination issue was read for conductor lines only | lesson |
| 15 | 2026-11-25 | list-wrong | a correction to an owner list was itself wrong for four briefs | (unknown) | an earlier pull request's pattern was followed without re-reading the filed briefs' plan lines | lesson |
| 16 | 2026-11-25 | answer-wrong | a build brief broke its spec's import and path limits, costing a second owner round trip | (unknown) | the brief's answers were not read against the spec's limits before filing | lesson |
| 17 | 2026-11-27 | list-wrong | two lists asked for an amendment line whose number a second open pull request also used | (unknown) | the amendment files of the other open pull requests were not compared | lesson |
| 18 | 2026-11-27 | answer-wrong | a proposal missed tools already in the code; the owner had to ask for the code check | (unknown) | the proposal was written from measurements before the code was read | lesson |
| 19 | 2026-11-27 | list-wrong | the plan said a build still waited after the build before it merged, so nothing started | (unknown) | the plan reads which build merged from the pull request title only | lesson |
| 20 | 2026-11-29 | list-wrong | a template change passed its selected tests and turned main red | (unknown) | the end-to-end test reaches the template only through a fixture, so selection skipped it | pending #2147 |
| 21 | 2026-11-29 | list-wrong | new installed forms passed their selected tests and turned main red | (unknown) | the test that reads every installed file is not run on every pull request | pending #2161 |
| 22 | 2026-11-30 | answer-wrong | a prepush time-out was taken for a slow selection and a draft was written, then withdrawn | (unknown) | a test waited on the lock its own run held; the measure ran without that lock | pending #2233 |
| 23 | 2026-11-30 | list-wrong | a regression showed red only on the next pull request after the release tag | (unknown) | the test is gated on the release tag, so it skips until the owner tags | pending #2242 |
| 24 | 2026-12-06 | list-wrong | a morning list said a pull request had waited over 7 hours; it was about 2 | (unknown) | the wait was reckoned by hand, not computed from the two timestamps | pending (to be filed) |
| 25 | 2026-12-08 | answer-wrong | one combined filing line for six drafts counted as no yes, so the owner was asked again | (unknown) | the filing reader takes one name per line | check `scripts/agk/steward_owner.py` |
| 26 | 2026-12-11 | answer-wrong | four owner lift lines moved nothing and cost the owner four round trips | (unknown) | workflow-changing pull requests are left to the owner's hand merge, lift or not | pending (to be filed) |
| 27 | 2026-12-18 | missed-question | a blocked builder's question sat on the owner list across steward runs | 24 h | the steward read a technical route question as policy | pending (to be filed) |
