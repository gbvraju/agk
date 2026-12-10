# ADR-0993: The brief check holds Evidence on a main sha, the three answers and the redesign line

- Status: Proposed
- Date: 2026-12-09
- Deciders: maintainers (the owner's yes on brief #2402 and amendment 305, 2026-12-09T19:26Z)
- Related: ADR-0870, ADR-0757, ADR-0880, ADR-0752, SPEC-0030, SPEC-0059, SPEC-0046, REQ-037, REQ-066, brief #2402, brief #2095, brief #1815, plan #661
- Requirements: REQ-037, REQ-066

Protected classes: `scripts/agk/`, `tests/kit/`, `tests/kit_dev/`, `.claude/`, `agk.toml`

## Context

The brief-writing rules (an Evidence line traced on a main sha, every setting a user can put, edge cases and tests first)
were held only by habit and by the steward's skill outside the repository: 96% of kit briefs since 2026-11-24 follow them,
and #2242 and #2315 did not. All 100 fix briefs in that span say `Fix type: root`, while four areas were fixed five times
or more under new cause keys, because `brief_study.root_cause_open_problems` matches a key exactly (brief #2402).

## Decision

1. **Evidence.** A brief whose `Advances:` names a requirement has exactly one line starting `Evidence (traced on main
   <sha>` (7 to 40 hex digits), followed by at least one `- ` bullet naming a path with a `/`; else `study: no Evidence
   line traced on a main sha (setting: Evidence:)` or the bullet line.
2. **Three answers.** Its Answers hold one numbered item each titled `Settings`, `Edge cases` and `Tests first` (bold,
   any case, the closing period optional); each one missing or doubled is a line naming its title as the setting.
3. **Repeat fixes** (`Q-H6-1`). A `Fix type: root` brief whose `Root cause:` `before:` names two or more distinct `#n` or
   `ADR-nnnn` references is `redesign` or carries one `Not a redesign: <why>` of eight words or more.
4. **Who is exempt.** A brief whose `Advances:` names no requirement (the router's red briefs and their pair, `none`;
   intakes, `new`) and a release (its `Touches:` names `CHANGELOG.md`) keep today's form. A grounding brief has no
   marker in its body and is held (Q-2402-2).
5. **When it fails.** `brief_study.practice_result` warns, and fails for a brief filed (else judged today) on or after
   `[flow] brief_practice_fails_from`: a TOML date or `"YYYY-MM-DD"`; another form is refused naming
   `flow.brief_practice_fails_from`; unset, it only warns (Q-2402-1). The kit's `agk.toml` sets `2026-12-17`.
6. **Where it is read.** `check_brief.brief_result` (the CLI, the event check, plan publish, the steward's filing and
   triage) applies it after the study lines; `brief_study.study_failures` adds its failures to `session.py plan`'s
   MALFORMED line, read where `[flow] brief_study_fails_from` is set.
7. **The rule in the repository.** `.claude/agents/steward.md`'s filing line says to trace the code for every setting's
   impact (`check_brief.py`), within its rule budget (1067 words, 0 rules), two restated clauses cut for it.

## Consequences

Every kit brief is traced on a sha with its settings, edges and tests, and a third fix of one area is routed to the owner
as a redesign through `steward_evidence.py root-cause` as today. No new comment, label, workflow or network call. The
day-in-the-past guard (`test_brief_refuse_day.py`) sets the new day too, so no test root reads the kit's day.

## Residual

- Q-2402-1: unset only warns; the brief said unset fails from a default day, which would fail every test root (81 tests
  measured) and every project that never set it.
- Q-2402-2: a grounding brief is held to the form; the brief exempted it, but no line marks one.
- SPEC-0030 rule 4's text is applied word for word by a later pull request (amendment 305).
