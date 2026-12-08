# Proposed spec amendments 299 (SPEC-0059; REQ-066)

Date: 2026-12-08 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0972 (brief #2354), which stays `Proposed` for the maintainers' decision. The spec is in `docs/specs/` under number
0059. Brief #2354 reserved the number 299 (298 is on main), and the owner approved it on the brief ("Maintainer answer:
amendment 299 approved", 2026-12-08T05:10Z). This file proposes the line and does not edit the spec. A later pull request
applies it word for word.

The sentence (brief #2354): "No session but the steward's own scripts can post a comment that ends `Who: ProductOwner`: a
shared PreToolUse guard refuses that relayed owner form in a direct comment post from any session, and a builder, conductor
or reviewer role running the steward's relay or approve command."

## What is on the default branch today

Read on main at 170a5ed (2026-12-08): rule 11 guards the steward's own session only (`steward_guard.py`); every session
posts with one login, and a builder's direct comment post closing `Owner said`, `Asked` and `Who: ProductOwner` passed every
hook, while `reviewers.chat_yes`, `merge_cleared.py` and the eval-record accept read it as the owner's word (Q-2347-2).

## Approach

Follows: rule 11, the steward's limits are guarded by a hook; the relayed form is one of its forms, and every session can write it.
Lasting because: the shape is one function the readers share, so a reader and the guard cannot drift apart.
Rejected: a separate login for agent sessions (Q-1208a-3: the owner's cost and setup); refusing the main session's relay (Q-1208a-1: it stops the scheduled steward)

## Items

1. **SPEC-0059 rule 11, the relayed form.** A shared guard, run in every session, refuses a direct comment post whose last `Who:` line is `Who: ProductOwner` or whose first line starts `Owner lift:`, and refuses the steward's relay and approve commands in a builder, conductor or reviewer role. Rule 5's marker stays a differentiator: nothing refuses a post for a missing `Who:` line.
   Class: behaviour

No other rule changes; SPEC-0059 rule 5, SPEC-0062 rule 13 and SPEC-0001 rules 6, 7 and 8 are within.
