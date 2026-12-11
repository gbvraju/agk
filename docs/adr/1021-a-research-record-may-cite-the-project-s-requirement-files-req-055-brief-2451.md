# ADR-1021: A research record may cite the project's requirement files

- Status: Proposed
- Date: 2026-12-11
- Deciders: maintainers (the owner's answer to Q-1601-2 on #1644, 2026-11-21; amendment 325 approved on brief #2451, 2026-12-10)
- Related: ADR-0681, ADR-0702, brief #2451, brief #1601, SPEC-0048, SPEC-0072, amendment 325, plan #661
- Requirements: REQ-055, REQ-079

Protected classes: `scripts/agk/`, `tests/kit/`, `agk.toml`

## Context

SPEC-0072 rule 8 says that when the person says no to a web search, the steward drafts the project's playbook from the
requirements alone. ADR-0681's first residual (2026-11-21) records that this path could not draft: a derived playbook
is recognised only with a research record (SPEC-0048 rule 22), and rule 6 let an option be sourced only by a web
address. The owner answered `Q-1601-2` the same day (#1644, comment 7062670742): "a later brief lets the research record
cite the project's requirement files". This ADR records that answer and changes ADR-0681's reading of it, which
required a web-sourced record for a draft.

## Decision

1. A research record's option is sourced by either `- Source: <URL> (accessed YYYY-MM-DD)` or
   `- Source: <path> (read YYYY-MM-DD)`, where `<path>` is `docs/requirements.md` or `docs/discovery/<slug>.md`,
   relative, and a file that exists in the checkout (`front_door.FILE_SOURCE`). Any other line that starts
   `- Source:` and is not a web source fails `rule 6: <record>: line <n> is a file source outside the project's
   requirement files`, naming the rule, the record and the line, never a value.
2. A file source is dated by its read date and judged by the same 180-day freshness when a design cites the record.
3. A record whose sources are all file sources holds the line `- Search: declined`; without it the record fails, so
   a search the person allowed is never skipped silently. A record mixing both forms needs no such line.
4. `steward_owner.py draft` lists both forms under the drafted ADR's `## Sources`; a record with only file sources
   adds `- the project's requirements only (the person declined a web search)`.
5. `agk.toml`: `tests/kit/test_research_file_source.py` joins the `[[testing.map]]` entries of
   `scripts/agk/front_door.py` and `scripts/agk/steward_owner.py`.
6. SPEC-0048 rule 6 changes by amendment 325, applied word for word.

## Consequences

The no-search path of SPEC-0072 rule 8 can now draft a recognised project playbook. An existing web-sourced record is
unchanged. No check fetches anything; the file source is checked against the checkout only. ADR-0681's first residual
is closed by a row of the Closed table of `docs/runs/residuals.md`.

## Residual

None.
