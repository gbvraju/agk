# ADR-0964: A record-only take gives a hand-pushed head its scan proof, never held by overlap (REQ-041)

- Status: Proposed
- Date: 2026-12-07
- Deciders: maintainers (the owner's word on brief #2330, 2026-12-07T02:52Z: "Yes, file the hand-pushed record brief with amendment 297")
- Related: brief #2330, SPEC-0050 rule 4, SPEC-0034 rules 3 and 5, amendment 297, ADR-0229, ADR-0601, ADR-0854, ADR-0830, ADR-0725, plan #661
- Requirements: REQ-041

Protected classes: `scripts/agk/`, `.claude/`, `tests/kit/`, `agk.toml`

## Context

A pull request pushed by hand onto a finished brief (#2327, `Brief: #2043`) has no builder the kit accepts: `mine`
knows only full takes of a brief, and `claim` judges every take for overlap by the brief's `Touches:` list. Its re-prove,
which changes no file and pushes no commit, waited 1 h 44 min for another brief's take to lapse (Q-2043-1). Where
gitleaks is installed `conductor.py reprove --record` records such a head with no builder; elsewhere a builder is started
and refused. Seen on #2169, #2261 and #2327.

## Decision

1. **The take.** `session.py claim --session ID --brief N --record-only --pr P` posts one comment on brief N, open or
   closed: `taken: <id> <day> record-only #P at <sha12>`. It is accepted only when P is open, its body names
   `Brief: #N` and the conductor's check cannot read a record of P's head (the shared evidence folder, then the head's
   note on origin, as `evidence.py` reads them). It skips the overlap judgement and the reservation and adds no label;
   this is the one change to SPEC-0050 rule 4 (amendment 297).
2. **Refusals.** Another brief's pull request, a closed one, one with no `Brief:` line, or a head with a record:
   `skip #N: record-only needs an open pull request of this brief with no record (option: --record-only)`, exit 1. A
   live full take of the brief: `skip #N: belongs to <session>`, since that builder records its own head. Another
   session's older live record-only take of the same head: `belongs to <session>` before the post, and `lost the take to
   <session>` when two posts race (the oldest wins). Any `execution` but `local`: `skip #N: CI is the evidence
   (setting: execution)`. Each posts nothing. `--record-only` comes with `--pr` and never with `--build` (usage, exit 2).
3. **`mine`.** `mine --session ID --pr P` prints `mine (record only at <sha12>)` while the session holds the oldest live
   record-only take of P's current head. A head that moved, a closed P, the brief itself (`--brief N`), a released take
   or one older than `[flow] claim_hours` read as today: `not mine: ...`.
4. **No commit.** The take writes `<git dir>/agk/record-only` (`<P> <sha12>`), as the run mark of ADR-0922 lives
   there; `push-check` prints `refused: a record-only take pushes no new commit (option: --record-only)`, exit 1, while
   HEAD is not that head. A full `claim` removes the file. `builder.md`: under a record-only take a builder runs
   `prepush.py --record`, `evidence.py push`, posts its `Report:` and stops. `conductor.md`: only on `NO_GITLEAKS` or
   `NOT_CARRIED` from its own `reprove --record` does the conductor start such a builder, never a full claim.
5. **What it holds.** The comment never matches the full take's pattern, so it adds no `Touches:` overlap, holds no
   build and reserves no number; P itself counts as running work (SPEC-0034 rule 3) and toward `[flow] max_builders` as
   today. It lapses as any take (SPEC-0034 rule 5). No new key or setting.

## Consequences

A hand-pushed head of a finished brief gets a builder at once; the same prepush, secret scan and evidence check run.
One `taken: ... record-only` comment per such head; no label, check, workflow or ruleset change. Two POST sites of
`session.py` are now takes (`test_session.py` counts them).

## Alternatives

- Give the conductor a machine with gitleaks so `reprove --record` needs no builder: the cheaper fix, the owner's open
  item (Q-1 of the brief); this ADR stays the fallback when it cannot.
- Let an `Assign:` override the overlap: rejected, session rule 18 keeps the refusal binding for every build.

## Residual

- 2026-12-07: personal mode (`[personal] forge = "files"`) takes this path as it takes every claim; no separate print
  is added (Q-2330-2).
