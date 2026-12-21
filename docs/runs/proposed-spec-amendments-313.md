# Proposed spec amendments 313 (SPEC-0047; REQ-054)

Date: 2026-12-21 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-1006 (brief #2429), which stays `Proposed` for the maintainers' decision. The spec is
`docs/specs/0047-every-repository-has-one-weekly-scorecard-of-numbers-with-thresholds-and-trends.md` (rules 1 and 3).
SPEC-0048 left this count to SPEC-0047's own amendment (`Q-S0048-28`). The items are the brief's second `Spec fit:` line,
word for word.

The sentence (brief #2429), quoted as data: "Every playbook the kit ships carries `reviewed = <date>`, `front_door.py
check-playbook` flags a playbook whose review or any gate source is older than 180 days or that has no review date, and the
weekly scorecard counts those playbooks as `stale_playbooks`."

## Approach

Follows: amendment 239, the last row added to rule 1 by its own amendment, and the freshness rows of rule 8.
Lasting because: the row and `check-playbook` call one helper (`playbook_format.freshness`), so the count and the flag
cannot drift apart.
Rejected: reading the flag lines that `front_door.py` prints (a wording change would change the number)

## Items

1. **SPEC-0047 rule 1, one row.** After the `stale_guides` bullet insert "- `stale_playbooks`: the playbooks in use (`playbook_format.playbooks`) that `front_door.py check-playbook` flags at the run date: a `reviewed` date or a gate source more than 180 days old, or no `reviewed` date (SPEC-0048 rule 25), read from files only; a list that cannot be read is `unknown` (amendment 313)."
Class: behaviour
2. **SPEC-0047 rule 3, its default.** After "and `stale_guides = 0`" insert ", `stale_playbooks = 0` (amendment 313)".
Class: behaviour

## Applied

No other rule changes.

Applied: 2026-12-21, items 1 and 2 word for word to SPEC-0047 rules 1 and 3 by brief #2429 (ADR-1006), on "Maintainer
answer: amendment 313 approved" by the owner on brief #2429 (2026-12-10T10:48Z).
