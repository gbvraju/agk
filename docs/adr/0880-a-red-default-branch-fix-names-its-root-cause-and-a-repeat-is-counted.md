# ADR-0880: A red default branch fix names its root cause, and a repeat is counted

- Status: Proposed
- Date: 2026-11-29
- Deciders: maintainers
- Related: ADR-0870, ADR-0757, ADR-0877, SPEC-0046, SPEC-0059, SPEC-0032, REQ-053, REQ-066, brief #2128,
  brief #2105, brief #2113, brief #2123
- Requirements: REQ-053, REQ-066

Protected classes: `scripts/agk/`, `tests/kit/`

## Context

ADR-0870 asks a fix brief for `Fix type:` and `Root cause:` lines but exempts the router's red-branch brief, and the
fix record of SPEC-0046 rule 7 asks neither, so the fixes of red briefs #2105 and #2123 named no cause. Brief #2113
was the same test file red a second time and passed as a fresh `root`; its count was written by hand. The router's
red brief also failed `check_brief.py` rule 4 (no `Wave:` line) in a project with a plan issue (brief #2128).

## Decision

1. `check_pr_body.py`: a body with a `Fixes-failure:` line also carries one `Fix type:` and one `Root cause:` line
   of ADR-0870's form, read by `brief_study.root_cause_line_problems`, the one reading of the form. Each problem
   names the line (`setting: Fix type:`, `setting: Root cause:`), never its value. From `[flow]
   brief_study_fails_from` (judged by the UTC day of the check) they fail; before it, or with no day set, they are
   printed as `WARN pr-body:` lines and the check passes. A day outside its form keeps today's refusal naming the
   setting. A body without `Fixes-failure:` is checked as before.
2. `check_brief.py` rule 4 asks no `Wave:` line of a body that holds the router's pair `Advances: none` and
   `Priority: 0` (SPEC-0032 rule 7), as `Contexts:` already is not asked; `route.red_body` is unchanged.
3. `steward_daily.py`: the listing the daily already makes (`issues?state=all&since=`) reads from 14 days before the
   first day listed, so the merged pull requests of the window come with no new call. For each day listed, a key
   that the merged fix records (`Fixes-failure:` bodies) of the 14 days up to that day show in two or more pull
   requests, the newest merged that day, prints `Root cause recurred (<day>): <key> <n> times, newest #<pr>`. A key
   is the exact `Root cause:` cause key or an exact `tests/...py` path named on the `Reproduce:` line; one line per
   set of pull requests, the cause before a test file. A listing not read prints `unknown` when nothing else was
   found. The steward's `Recurred:` lines of ADR-0870 rule 5 are unchanged and come first.
4. `[failures] issues` stays off by default; the runbook's step 3 names it as the owner's switch (Q-2128-1).

## Consequences

A red fix names its cause, and a cause or test file that turns the branch red again within 14 days reaches the
owner's daily list without a hand count. The daily's one listing reads up to 14 more days, at most a few more pages
of the same call. No workflow, label, ruleset, required check or `governance_map.CHECKS` change; `kit/hashes.json`,
a release file, is left to the release. In personal mode the daily reads no listing, so the line stays `unknown`.

## Residual

- 2026-11-29: the brief names `docs/runbooks/` as a path class; it is not a class of `config/protected-paths.txt`,
  so this ADR names only the two protected classes the change touches.
