# Proposed spec amendments 317 (SPEC-0011 rule 10; REQ-018)

Date: 2026-12-16 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Applied by
ADR-1010 (brief #2423), which stays `Proposed` for the maintainers' decision. The path:
`docs/specs/0011-inbox-and-report.md`. Brief #2423 reserved the number 317, and the owner approved it on the brief
("Maintainer answer: amendment 317 approved", 2026-12-10T10:50Z). The pull request applies the item to the spec word for
word.

The sentence (brief #2423): "A weekly product report or metrics body that would pass 60,000 characters is shortened by a
fixed rule: each Needs-you group shows its first 20 items and a count of the rest, and the metrics table keeps only its
core fields. Nothing is dropped from report.json or the command's own output."

## What is on the default branch today

Read on main at the brief's base (2026-12-10, db2f279e): `render_markdown` prints every item of every Needs-you group
through `group_lines`, and nothing measures the body. Product-report run 47914553233 (2026-12-07) wrote no issue: `gh
issue create` refused a body over 65,536 characters. In W48 `## Needs you` alone was 43,478 characters.

## Approach

Follows: SPEC-0011 rule 67, the structure comes first, so `report.json` keeps every item and the markdown alone shortens.
Lasting because: the limit is GitHub's, not a project's choice, and a body under it is byte for byte as before.
Rejected: a setting for the limit (GitHub's limit is fixed); posting the full list elsewhere (`Q-B26b-2`: `report.json` in the artifact holds it)

## Items

1. **Rule 10, Needs you, one sentence at the end of its bullet.** "When the rendered body would pass 60,000 characters, each group shows its first 20 items and one line `- and <k> more in report.json (artifact agk-facts-<week>)` ending with the link `<repo URL>/actions/workflows/product-report.yml`; when it would still pass, each group shows only its heading and that line; `report.json` always holds every item (amendment 317)."
   Class: behaviour

No other rule changes; SPEC-0011 rules 11, 12, 16, 41 and 67 are within.
