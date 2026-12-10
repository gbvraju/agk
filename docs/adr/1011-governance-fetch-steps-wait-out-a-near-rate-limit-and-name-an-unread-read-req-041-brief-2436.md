# ADR-1011: Governance fetch steps wait out a near rate limit and name an unread read

- Status: Proposed
- Date: 2026-12-10
- Deciders: maintainers (the owner's yes on brief #2436, 2026-12-10T10:48Z)
- Related: SPEC-0034, SPEC-0001, SPEC-0025, REQ-041, brief #2436, brief #282, brief #263, plan #661
- Requirements: REQ-041

Protected classes: `.github/`, `scripts/agk/`, `kit/`, `tests/kit/`, `tests/kit_dev/`, `agk.toml`

## Context

On #2248 and #2251 (2026-11-30) the governance job's GitHub reads hit the installation's rate limit: the open briefs read
failed the job with no named cause, and the Depends-on states read fell back to `merged: false`, so `check_pr_mode`
printed `#2245 is not merged` for a brief closed as completed. Sessions already wait out a rate limit (`session.py`,
session rule 21); no workflow step did.

## Decision

1. **One fetch helper.** `scripts/agk/gh_get.py ENDPOINT --out FILE [--paginate] [--jq EXPR] [--fallback TEXT]
   [--fail-unread]` (installed) runs one `gh api --method GET`. On a rate limit (`rate limit` or `HTTP 429` in what `gh`
   prints) it reads the free `rate_limit`; a reset at most `MAX_WAIT` (600 s, `Q-B27-1`) away is slept to plus one
   second and the read retried, at most `RATE_WAITS` (5) times. A secondary limit (the core limit not spent) waits
   60 s doubled per try within the same bound. Past that, or on another failure, FILE holds `{"unread": "<class>"}`,
   the class `rate-limited` (with `"resets": "HH:MM UTC"`), `refused` (an HTTP 4xx) or `failed`, never a partial page
   list; it prints `unread: <class> <endpoint kind>` and exits 0 (1 with `--fail-unread`). `--fallback TEXT` writes
   TEXT instead of the record for a step whose empty fallback is read as unknown by design. It is a fetch step, never
   a check: no check, `make governance` or `prepush.py` calls it.
2. **The workflow's fetch steps use it.** `Open briefs`, `PR states and open pull requests` (an unread state is
   `{"number": n, "unread": ...}`), `PR comments` (with `--fail-unread` for `comments.json` and `reviews.json`), and
   the empty-fallback reads (`pull.json`, `runs.json`, `jobs.json`, `parent-runs.json`, `approval-runs.json`) with
   their fallback kept. `Record comments` is unchanged.
   The builder writes the changed workflow as `.agk/workflow-proposals/governance.yml` (ADR-0505 decision 1,
   Q-2436-1); the owner applied it by hand into `.github/workflows/governance.yml` (Q-2436-2), which the tests read.
3. **The checks name the cause.** `check_pr_mode`: an `unread` state fails rule 5 as `state not read (<cause>);
   re-run governance`, and in strict mode an `unread` open pull requests file fails rule 6 the same way.
   `check_pr_body`: an `unread` briefs copy fails rule 9 as `the open briefs could not be read (<cause>); re-run
   governance`; a missing or unparsable copy keeps today's reading.
4. **The class stays closed.** `tests/kit/test_gh_get.py` fails when a `governance.yml` `gh api` read writes a value
   on failure (`|| echo`, `|| :`) instead of going through the helper.

## Consequences

A run that meets a near reset is green a few minutes later instead of red; one that cannot wait names the rate limit
and its reset. No new setting, schedule or network call in a check; one free `rate_limit` read per limited call.

## Residual

- Q-B27-1: the wait bound is 10 minutes, the brief's recommendation.
- Q-B27-2: `conductor.py rerun` re-running a named rate-limited run is a later brief.
- How `gh` prints a secondary limit's `retry-after` (verify): without headers the helper uses the doubling wait.
