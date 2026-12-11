# ADR-1009: The weekly readers keep a reserve of the hour's calls for governance and name a rate-limited read

- Status: Proposed
- Date: 2026-12-10
- Deciders: maintainers (the owner's yes on the gap plan, brief #2421, 2026-12-10T10:48Z)
- Related: ADR-0015, ADR-0833, SPEC-0007, SPEC-0011, SPEC-0009, REQ-012, REQ-018, brief #2421, brief #2012, plan #661
- Requirements: REQ-012, REQ-018

Protected classes: `.github/`, `scripts/agk/`, `tests/kit/`, `agk.toml`

## Context

The weekly metrics and product-report jobs start hours late and overlap (2026-11-30 and 2026-12-07). Their reader,
`metrics.Gh`, makes one `gh api` GET per read with no budget, so on 2026-12-07 product-report ran 60 minutes inside
`facts.py` and ended on "API rate limit exceeded for installation", and governance runs of #2251 and #2248 failed on
the same limit inside the window. `failure_class` read the status only in the form `(HTTP 403)`, so `gh`'s other form,
`HTTP 403: API rate limit exceeded ...`, was classed `failed` (metrics W49: `unknown: 46 (failed 46)`).

## Decision

1. **One at a time.** Both weekly workflows join one concurrency group, `agk-weekly-reads`, with
   `cancel-in-progress: false`, so the second waits for the first. The crons stay as SPEC-0007 and SPEC-0011 rule 15
   set them (`Q-B26a-2`). The builder commits both whole files as proposals under `.agk/workflow-proposals/` and the
   owner applies them with `/agk:workflow-apply <pr>` (ADR-0505 decisions 1 and 2; Q-2421-1).
2. **A reserve for governance.** `metrics.Gh` reads `GET rate_limit` (which GitHub does not count) before its first
   call and again every `RESERVE_EVERY` (50) calls, and counts down the core `remaining` between reads. At or below
   `RESERVE` (300, `Q-B26a-1`) it makes no further call: each read is None with the class `reserved`, unknown and
   never 0. An unreadable `rate_limit` is unlimited, as `hourly_room` reads it. `Metered` keeps its own section's
   budget and reads the same `rate_limit` answer, which costs no call.
3. **The class names the cause.** `failure_class` reads the status in both forms, `(HTTP nnn)` and `HTTP nnn:` at a
   line's start; a 403 that says rate limit, or a 429, is `rate-limited` in both. `Gh` adds the endpoint's kind:
   `runs`, `jobs`, `log`, `comments`, `commits` or `other`, so a line reads `unknown: 46 (rate-limited log 46)`.
4. **Where it shows.** The metrics body gains one line before the note,
   `reads: <n> made; reserved after <n> (rate_limit remaining <r>)`, only when the reserve stopped the reader; a clean
   week's body is byte for byte as before. The product report shows `unknown` as SPEC-0011 rule 12 has it.
5. **No new setting.** The reserve is a constant. `execution = "local"`, `[kit] layout = "plugin"` and
   `[personal] forge = "files"` run no workflow; by hand the reserve is measured against the person's token, and
   `--api-dir` makes no call, so the reserve is not read.

## Consequences

Governance keeps at least 300 calls of the hour whatever the weekly readers do, and an unread value says which read
failed and why. One free `rate_limit` GET per 50 calls. The goldens, read from saved files, are unchanged.

## Residual

- Q-2421-1 (2026-12-10): decision 1's two workflow files wait as proposals for the owner's
  `/agk:workflow-apply`, which moves them into `.github/workflows/` before the merge (ADR-0505 decision 4).
- Q-B26a-1 (2026-12-10): the reserve of 300 follows the brief's recommendation; the workflow token's hourly allowance
  is `(verify)`.
