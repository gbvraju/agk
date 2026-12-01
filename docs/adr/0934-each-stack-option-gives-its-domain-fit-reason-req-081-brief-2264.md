# ADR-0934: Each stack option gives its domain fit in words, with or without a pack (REQ-081)

- Status: Proposed
- Date: 2026-12-01
- Deciders: maintainers (the owner's direction in the steward chat, 2026-12-01: "Yes, file the domain-fit brief")
- Related: brief #2264, SPEC-0074, SPEC-0072, amendment 273, ADR-0811, brief #1955, brief #2042, plan #661
- Amends: ADR-0811 (decision 4), ADR-0811 (decision 5)
- Requirements: REQ-081

Protected classes: `scripts/agk/`, `skills/`, `tests/kit/`, `tests/kit_dev/`, `agk.toml`

## Context

Six eval reviews of 2026-12-01 (four of them) named a stack record whose options show no reason for their fit: the
`Domain fit:` line of SPEC-0074 rule 8 allows only a bare `meets`, and `/agk:stack` writes no line at all when no domain
pack is set, so an option without packs carries trade-offs only. The rubric asks that the stack record shows each
option's domain fit (SPEC-0074 rule 17).

## Decision

1. The line after each `- Option <X> — ...` bullet is `  Domain fit: meets because <reason>` or
   `  Domain fit: cannot meet: <pack>.<constraint>, ... because <reason>`. The constraint ids are read before the first
   ` because `, so `cannot meet:` keeps its checks (unknown id, not `hard`). `<reason>` is 20 to 300 characters; outside
   that range `engines.py stack-check` fails naming SPEC-0074 rule 8.
2. `engines.py stack-write` writes the `Domain fit: TODO(architect)` slot after every option, with or without packs, and
   the skill fills it: with packs the reason names each constraint met; without packs it names the product's needs from
   the charter or the discovery document. Without packs `cannot meet:` fails (`setting: domain.packs`).
3. On a `Proposed` stack ADR, a bare `meets`, or a missing line when no pack is set, prints
   `warn engines: SPEC-0074 rule 8: option <X> gives no reason` or `... has no Domain fit line` and does not fail. With
   packs a missing line fails as before. An `Accepted` stack ADR is held as before and is never warned. With the
   `[domain]` table refused the fit is not run, as before.
4. Amendment 273 proposes SPEC-0074 rule 8's new line text; this ADR applies nothing to the spec, and the code accepts
   the old bare form as a warning until the amendment is approved.

## Consequences

Every option of a new stack record carries its reason, packs or none, so the architect and a reviewer can see why it
fits. Records in flight never turn red on upgrade: a Proposed one gets warnings, an Accepted one is held.

## Residual

- 2026-12-01: whether a bare `meets`, or a missing line without packs, later fails is the maintainers' (Q-2264-2); a
  later brief turns the warnings red by ADR once amendment 273 is applied.
- 2026-12-01: the reason's words are not judged against the charter or the packs; only its presence and length are.
