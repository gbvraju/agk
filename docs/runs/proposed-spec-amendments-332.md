# Proposed spec amendments 332 (SPEC-0048 rule 5; REQ-080)

Date: 2027-01-01 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-1099 (brief #2703), which stays `Proposed` for the maintainers' decision. The path:
`docs/specs/0048-a-problem-in-a-person-s-words-takes-one-guided-path-to-the-builds.md`. Brief #2703 reserved the number
332. The pull request applies the item to the spec word for word, and it waits for the maintainers' approval.

The sentence (brief #2703), quoted as data: "The discovery record names the problem itself: once the grill settles its
problem item, discovery-write adds a Problem statement line under the quoted idea, pointing at that assumption."

## What is on the default branch today

Read on main at the brief's base (8db102b1): `front_door.py discovery-write` writes `- Problem:` with the link or `vision`
and quotes the person's opening words, often an idea. The problem the grill settles is only an `A-<n>` line of
`## Assumptions`, and 2 of 3 booking-web problem reviews of that kit deducted for it.

## Approach

Follows: SPEC-0048 rule 5's header lines and SPEC-0073 rule 7's `A-<n>` lines, which keep their forms.
Lasting because: the line is written from the assumption's own line and checked against it, so the two cannot part unseen.
Rejected: replacing the quoted words with the settled problem (rule 5 keeps them unchanged, under their digest); renaming `- Problem:` (every record written before would fail its check)

## Items

1. **SPEC-0048 rule 5, the Problem statement line.** After "with the problem quoted between two markers with its SHA-256 digest, unchanged;" add "after the quoted problem, where the grill's `problem` item is `stated` or `assumption`, a `- Problem statement: "<claim>" (A-<n>)` line gives the claim of that item's `A-<n>` line; the check fails the line when the number or the claim differs (amendment 332);".
Class: behaviour

No other rule changes; SPEC-0073 rule 7 is within.
