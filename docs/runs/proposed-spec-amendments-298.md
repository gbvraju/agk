# Proposed spec amendments 298 (SPEC-0034; REQ-057)

Date: 2026-12-07 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0968 (brief #2337), which stays `Proposed` for the maintainers' decision. The spec is in `docs/specs/` under number
0034. Brief #2337 reserved the number 298 (296 is reserved by #2326, 297 is on main), and the owner approved it on the
brief ("Maintainer answer: amendment 298 approved", 2026-12-07T19:56Z). This file proposes the line and does not edit the
spec. A later pull request applies it word for word.

The sentence (brief #2337): "A builder that hands over blocked with no pull request no longer holds its brief's
`Touches:` overlap, so the record or brief it waits on is claimed at once, not after `[flow] claim_hours`; its own brief
stays taken."

## What is on the default branch today

Read on main at 2e1d6fc0 (2026-12-07): rule 3 makes the `Touches:` of every brief that is taken with no builder pull
request hold against every other brief, and rule 5 ends a take only by `released:`, a finishing merge or `[flow]
claim_hours`. cb2319 took #2319 at 12:14Z on 2026-12-06 and handed over blocked with no pull request the same minute;
the claim of #2043, the very record it waited on, was refused for overlap until the take lapsed (Q-2043-1).

## Approach

Follows: rule 3, overlap is about files that running work may change; a builder that stopped with no pull request changes none.
Lasting because: the restart posts a new take through the same overlap gate, so the brief holds its `Touches:` again the moment work can resume.
Rejected: freeing the blocked brief itself (Q-2337-3: it would be offered again and again); a shorter `claim_hours` (it ends every take sooner, not only the stopped one)

## Items

1. **SPEC-0034 rule 3, a blocked take.** A taken brief whose only live take is followed, on the brief, by its account's `Report: none handing over: blocked: <what>` and by no newer take holds no `Touches:` overlap; it stays taken and is not offered. A new take of it holds again. An open pull request holds as before.
   Class: behaviour

No other rule changes; SPEC-0034 rule 5 and SPEC-0050 rules 2 and 4 are within.
