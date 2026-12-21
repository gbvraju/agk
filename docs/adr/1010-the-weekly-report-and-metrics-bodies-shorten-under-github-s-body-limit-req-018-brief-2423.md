# ADR-1010: The weekly product report and metrics bodies shorten by a fixed rule under GitHub's body limit

- Status: Proposed
- Date: 2026-12-16
- Deciders: maintainers (the owner's yes on the gap plan amendments, brief #2423, 2026-12-10T10:48Z)
- Related: ADR-0016, ADR-0029, ADR-1009, SPEC-0007, SPEC-0011, SPEC-0009, REQ-012, REQ-018, brief #2423, brief #1566, plan #661
- Requirements: REQ-012, REQ-018

Protected classes: `scripts/agk/`, `tests/kit/`, `config/`

## Context

Product-report run 47914553233 (2026-12-07) wrote no issue: `gh issue create` refused a body over GitHub's 65,536
characters, so week W49 has neither an issue nor an artifact. `render_markdown` prints every item of every Needs-you
group (SPEC-0011 rule 10, "all items"); in W48 that section alone was 43,478 characters. The metrics body prints one row
of 30 columns per record (SPEC-0007 rule 14), and W46 was 60,971 characters. Nothing measured either body.

## Decision

1. **One limit.** `product_report.py` and `metrics.py` each name `BODY_LIMIT = 60000` characters, a margin under
   GitHub's 65,536 for the title change and the flag lines. Each renders in full first; only a body over the limit is
   shortened, so a body under it is byte for byte as before and every golden holds.
2. **The product report (amendment 317).** Over the limit, each Needs-you group whose count is known shows its first
   `GROUP_SHOWN` (20) items in today's order and one line `- and <k> more in report.json (artifact agk-facts-<week>)`
   ending with the link `<repo URL>/actions/workflows/product-report.yml`; still over, each group shows its heading and
   that line. A group whose count is `unknown` is never shortened. `report.json` is unchanged and holds every item;
   `render_markdown` still takes the structure alone (rule 67), so the repository URL of the link is read from the
   group's own item links, which rule 11 builds from `repo`.
3. **Metrics (amendment 318).** Over the limit, the table keeps the column `number` and the core fields of rules 4, 6,
   7 and 9, one row per record, and the line `table: core fields only (body limit); metrics.py --today <date> prints
   every field` stands before the totals. `--print-body --full` (or `--full` alone, the body being the default mode)
   prints every column whatever the length; `--full` with another mode is a usage error.
4. **Still over.** Either script prints its body, one line on standard error naming the limit (`limit: BODY_LIMIT`,
   never the value) and exits 4. `product-report.yml` then writes nothing and fails red. `metrics.yml` still files the
   core-field body, whose own line says the table is shortened, when GitHub accepts it, then fails the job red
   (Q-2423-4).
5. **No setting.** GitHub's limit is not a project's choice. `execution = "local"`, `[kit] layout = "plugin"` and
   `[personal] forge = "files"` run no workflow; by hand the same rule applies. `--inbox` is not a body and is never
   shortened.
6. **Its signal row.** `config/signals.toml` gains the row `weekly-body-limit` of kind `none` (ADR-1018: a kit ADR
   without its signal row fails), so this decision also names `config/`.

## Consequences

The weekly report and metrics are written every week instead of failing on size; the full lists stay in `report.json`
and in `metrics.py --full`. A later section that pushes a generated oversized week past GitHub's limit fails a test
in `tests/kit/test_product_report.py` or `tests/kit/test_metrics.py`, not a Monday run.

## Residual

- Q-B26b-1 (2026-12-16): 20 items a group follows the brief's recommendation.
- Q-B26b-2 (2026-12-16): no new write for the full list; `report.json` in the artifact holds it.
- Q-2423-1 (2026-12-16): the metrics line says `metrics.py --today <date> prints every field`, word for word from
  amendment 318, while the full table needs `--full` on an oversized week; a later amendment may name `--full`.
- Q-2423-4 (2026-12-21): making `metrics.yml` write nothing on exit 4, as the brief's answer 4 says, needs a workflow
  change, which the brief excludes; for the maintainers to decide.
- GitHub counts the limit in characters `(verify)`; both scripts count Python characters (code points).
