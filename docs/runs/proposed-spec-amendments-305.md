# Proposed spec amendments 305 (SPEC-0030; REQ-037, REQ-066)

Date: 2026-12-09 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0993 (brief #2402), which stays `Proposed` for the maintainers' decision. The spec is in `docs/specs/` under number
0030. Brief #2402 reserved the number 305 (304 is the newest on main), and the owner approved it on the brief ("Maintainer
answer: amendment 305 approved", 2026-12-09T19:31Z). This file proposes the line and does not edit the spec. A later pull
request applies it word for word.

The sentence (brief #2402): "The brief check holds the brief-writing rules a kit brief already follows by habit: an
Evidence line with a main sha, Settings, Edge cases and Tests first answers, and a fix whose `before:` names two or more
earlier fixes is a redesign or says why not."

## What is on the default branch today

Read on main at 741b040 (2026-12-09): `check_brief.brief_result` reads no Evidence line, main sha or Settings, Edge cases
or Tests first answer, and `brief_study.root_cause_open_problems` matches a cause key exactly, so a third fix of one
area under a new key is filed as `root`.

## Approach

Follows: SPEC-0030 rule 4 (the shape of a brief) and brief #1815's fails-from day.
Lasting because: the rules are read from the brief's own lines, never from a cause key or an area name, so a new key or
a new area is held at birth.
Rejected: matching causes by area (the areas are named differently each time; the `before:` count needs no list)

## Items

1. **SPEC-0030 rule 4, the shape of a brief.** After "and exactly one line `Size: S`, `Size: M` or `Size: L`." insert "A brief whose `Advances:` names a requirement also has one line starting `Evidence (traced on main <sha>` followed by bullets naming files, and Answers items titled `Settings`, `Edge cases` and `Tests first`; a fix brief whose `Root cause:` line names two or more earlier fixes under `before:` is `Fix type: redesign` or carries one line `Not a redesign: <why>` (amendment 305)."
   Class: behaviour

No other rule changes; SPEC-0059 rules 6 and 7 and SPEC-0046 rule 9 are within.
