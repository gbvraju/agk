# Proposed spec amendments 297 (SPEC-0050; REQ-041)

Date: 2026-12-07 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0964 (brief #2330), which stays `Proposed` for the maintainers' decision. The spec is in `docs/specs/` under number
0050. Brief #2330 reserved the number 297, and the owner approved it on the brief ("Maintainer answer: amendment 297
approved", 2026-12-07T02:53Z). This file proposes the line and does not edit the spec. A later pull request applies it
word for word.

The sentence (brief #2330): "A pull request pushed by hand onto a finished brief can get its scan proof at once: a
builder takes it for the record only, which changes no file, so no other work's overlap holds it and the pull request
is its own."

## What is on the default branch today

Read on main at 93d9d8c5 (2026-12-07): rule 4 makes `session.py claim --brief N` apply the overlap judgement of
`next` and `plan` to every take, and session rule 35 lets a builder act only on work that `mine` prints `mine` for. A
re-prove that only records a head changes no file, yet #2327 (`Brief: #2043`, a closed brief) waited 1 h 44 min for
another brief's take to lapse (Q-2043-1), because the closed brief's `Touches:` list overlapped it.

## Approach

Follows: rule 2, overlap is about files two pieces of work change; a take that changes no file cannot overlap.
Lasting because: the take is bound to one head of one pull request, so it cannot grow into a build.
Rejected: an `Assign:` that overrides the overlap refusal (session rule 18 keeps the refusal binding for every build)

## Items

1. **SPEC-0050 rule 4, the record-only take.** `session.py claim --brief N --record-only --pr P` is not refused for overlap: it is accepted only for an open pull request P whose body names `Brief: #N` and whose head has no evidence record, posts `taken: <id> <day> record-only #P at <sha12>`, and lets its session record P's head and change no file; `mine` accepts it for that head only. Every other claim is refused for overlap as before.
   Class: behaviour

No other rule changes; SPEC-0034 rules 3 and 5 are within.
