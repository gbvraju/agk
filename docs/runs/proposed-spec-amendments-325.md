# Proposed spec amendments 325 (SPEC-0048 rule 6; REQ-055, REQ-079)

Date: 2026-12-11 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Applied by
ADR-1021 (brief #2451), which stays `Proposed` for the maintainers' decision. The path:
`docs/specs/0048-a-problem-in-a-person-s-words-takes-one-guided-path-to-the-builds.md`. Brief #2451 reserved the number
325, and the owner approved it on the brief ("Maintainer answer: amendment 325 approved", 2026-12-10T11:01Z). The pull
request applies the item to the spec word for word.

The sentence (brief #2451): "A research record may cite the project's own requirement files as an option's source,
`- Source: <path> (read YYYY-MM-DD)`, so the steward's no-search path drafts a project playbook from the requirements
alone, as SPEC-0072 rule 8 says and the owner answered (amendment 325)."

## What is on the default branch today

Read on main at the brief's base (2026-12-11): `front_door.py` accepts only `- Source: <URL> (accessed YYYY-MM-DD)`,
so a record whose options cite only `docs/requirements.md` fails `check-research`, and `steward_owner.py draft` refuses
the no-search path of SPEC-0072 rule 8. The owner answered `Q-1601-2` on #1644 (comment 7062670742, 2026-11-21): a later
brief lets the research record cite the project's requirement files.

## Approach

Follows: SPEC-0072 rule 8, the steward drafts from the requirements alone when the person says no to a web search.
Lasting because: the form names the two files the kit itself writes and checks, never a value, and both forms share one freshness rule.
Rejected: a wider list of project documents (they enter through discovery, `Q-B35d-1`); skipping the record when no search ran (the derived playbook is recognised only with its record)

## Items

1. **SPEC-0048 rule 6, the source line.** After "for every option at least one source line `- Source: <URL> (accessed YYYY-MM-DD)`" insert ", or `- Source: <path> (read YYYY-MM-DD)` naming the project's `docs/requirements.md` or a `docs/discovery/<slug>.md` that exists, judged by the same 180-day freshness from its read date; a record whose sources are all of the second form also holds the line `- Search: declined`, the person's no to a web search (SPEC-0072 rule 8, amendment 325)".
   Class: behaviour

No other rule changes; SPEC-0048 rules 5 and 22 and SPEC-0072 rule 8 are within.
