# Proposed spec amendments 318 (SPEC-0007 rule 14; REQ-012)

Date: 2026-12-16 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Applied by
ADR-1010 (brief #2423), which stays `Proposed` for the maintainers' decision. The path: `docs/specs/0007-metrics.md`.
Brief #2423 reserved the number 318, and the owner approved it on the brief ("Maintainer answer: amendment 318
approved", 2026-12-10T10:50Z). The pull request applies the item to the spec word for word.

The sentence (brief #2423): "A weekly product report or metrics body that would pass 60,000 characters is shortened by a
fixed rule: each Needs-you group shows its first 20 items and a count of the rest, and the metrics table keeps only its
core fields. Nothing is dropped from report.json or the command's own output."

## What is on the default branch today

Read on main at the brief's base (2026-12-10, db2f279e): `metrics.render` prints one row of 30 columns per record, about
350 characters each, so a 181-row week is over 63,000 characters before its totals. The `agk-metrics` issue of W46
(#1427) was 60,971 characters.

## Approach

Follows: SPEC-0007 rule 14 and REQ-012 AC1, whose four core fields are the ones kept.
Lasting because: a row of five short cells stays far under the limit for any week the kit expects, and `--full` prints every field.
Rejected: dropping rows (every record stays one row); a setting for the limit (GitHub's limit is fixed)

## Items

1. **Rule 14, body shape, one sentence at the end.** "When the body would pass 60,000 characters, the table keeps the column `number` and the core fields of rules 4, 6, 7 and 9, one row per record, and one line `table: core fields only (body limit); metrics.py --today <date> prints every field` stands before the totals; `--print-body --full` prints every field (amendment 318)."
   Class: behaviour

No other rule changes; SPEC-0007 rules 10, 16 and 21 are within.
