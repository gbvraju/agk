# ADR-1067: Every builder start is judged by what it sends (REQ-071)

- Status: Proposed
- Date: 2026-12-25
- Deciders: maintainers (brief #2616, filed on the owner's word of 2026-12-23T16:00Z: "Yes, file
  role-gaps-build-start-line")
- Related: brief #2616, brief #2053 (ADR-0851), brief #2057 (ADR-0855), ADR-0586, ADR-0584, ADR-0662, Q-2057-5,
  SPEC-0064 rule 4, plan #661
- Requirements: REQ-071

Protected classes: `tests/kit/`, `kit/`, `config/`, `agk.toml`, `docs/`

## Context

Brief #2053 (ADR-0851) added a test that every builder start a supervisor makes says it is one short job, and listed
three starts that did not as strict expected failures: `build-job-line` (`autopilot.py next`), `adapter-start-line`
(`launch.py prompts --adapter`) and `launcher-build-line` (launcher step 4). Brief #2057 (ADR-0855) then made
`launch.start_with` add the job line of the start's kind (`with_job`) to every adapter start, which fixed the first two
at run time, but the test judged a start by the names in its source (`FIX_JOB`, `prompt_for`), not by what it sends, so
both stayed strict expected failures. Launcher step 4 still fired its build with no short-job words, and session rule
10 named only `conductor.py watchdog --pass` as a short-job start, while an adapter start is told it is one by its
prompt and its `AGK_JOB_KIND` (root cause `start-line-by-name`).

## Decision

1. **One table.** `STARTS` in `tests/kit/test_role_commands.py` replaces `START_PATHS` and `carries`: one row per
   start (the autopilot's build and fix, the watchdog's resume, `launch.py prompts` and `prompts --resume` with and
   without an adapter, `prompts --job` and `prompts --resume --job`, and launcher steps 4, 5 and 6), each with the job
   line it sends once, its `AGK_JOB_KIND` and the rule that names it a short job. Each code row runs the real start
   with a stub adapter that records stdin and the environment; a person's start sends no job line.
2. **The launcher's build says it.** Launcher step 4's fired text ends `One short job: build it to tests green and
   ready for review, push, post Report and end.`, as step 5 says it for a fix.
3. **Rule 10 names the adapter start.** Session rule 10 keeps its opening words and adds that a builder an adapter
   starts (`AGK_JOB_KIND`: `autopilot.py next`, `launch.py prompts --adapter`) is the same short job, since the
   supervisor resumes its record; a conductor's cloud builder keeps the wait, as the owner answered Q-2057-5. Words
   cut from rule 10's own text pay for it, so `config/session-rules.md` stays at 3499 words in `config/rule-budget.txt`.
4. **The class stays closed.** A test fails on a call of `prompt_for`, `resume_for` or `start_with` in `scripts/agk/`,
   or a `job:` step of the launcher, that `STARTS` does not name; another asserts that each supervised row is named by
   rule 10 or by builder.txt's SHORT JOBS, and each person row by neither.
5. The three expected failures are removed; the testing map names `tests/kit/test_role_commands.py` for the launcher
   text, the session rules and the rule budget, in a file of `[testing] map_dir`
   (`tests/kit/testing-map/brief-2616.toml`), since the inline map of `agk.toml` may not grow.

No setting is added or changed and no script changes.

## Consequences

A builder the launcher or an adapter starts ends at its `Report:` by its text as well as its kind, and a start whose
text, rule 10 and the template disagree fails a test. A cloud launcher task saved before this change keeps its old step
4 text until `python3 scripts/agk/cloud.py plan` is run and the task is saved again (Q-2616-3).

## Alternatives

- Keep the name-based measure and teach it `with_job` and `BUILD_JOB`: rejected, a renamed helper would hide the same
  class again.
- Add a sentence to rule 10 without cutting words: rejected, the rule budget may only go down.

## Residual

- 2026-12-25: measured by the v1 run (expected: the autopilot's and the launcher's builders post one `Report:` per job,
  and `tests/kit/test_role_commands.py` keeps no start-line expected failure).
- A cloud builder a conductor starts by a runtime tool keeps LIFETIME (Q-2057-5); making it a short job stays the
  later brief ADR-0855's Residual names.
