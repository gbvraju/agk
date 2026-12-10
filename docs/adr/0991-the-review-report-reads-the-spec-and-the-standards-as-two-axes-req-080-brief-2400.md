# ADR-0991: The review report reads the spec and the standards as two axes, the product's standards first

- Status: Proposed
- Date: 2026-12-10
- Deciders: maintainers (the owner's yes on brief #2400, 2026-12-09T19:26Z)
- Related: ADR-0020, ADR-0817, SPEC-0003, SPEC-0073, amendment 306, REQ-013, REQ-080, brief #2400, backlog #1915 item 5, plan #661
- Requirements: REQ-080

Protected classes: `.claude/`, `skills/`, `scripts/agk/`, `tests/kit/`, `tests/kit_dev/`

## Context

SPEC-0073 rule 8 says the `review` skill's output reads the spec and the standards as two named axes, the product's own
coding-standards file first, and that `.claude/agents/conductor.md` is unchanged (`Q-S0073-1`). Today the reviewer writes
one list of findings, `review_context.py` shows no standards, and `check_review_report.py` resolves a citation only to a
spec rule, an ADR decision, a principle or a requirement's AC, so a finding that cites a standard is refused. A style
defect and a spec defect are either mixed in one list or cannot be reported at all.

## Decision

1. **The standards file.** The product's coding standards are the first of: `docs/standards.md`, the product's own file
   written by the person; then the entries of `config/standards.toml` for the stack the project chose
   (`check_playbooks.stack_entries`, ADR-0817, read through the kit root). `review_context.py` adds a last section,
   `Standards`, after SPEC-0003 rule 5's (a) to (h) so their order is unchanged. It holds whichever exists, under a
   `### <path>` heading, fenced and cut to `review_other_cap` like every other section, a cut setting `Truncated: yes`.
   With neither it reads `none yet` (`Q-H4-1`; the path waits for the maintainers' answer, see Residual).
2. **Two axes.** The reviewer's report has two headings, `Standards:` first, then `Spec:`, each with its own numbered
   `Where/Rule/Wrong/Fix` findings, or `none` on the heading's line when empty. The one `Verdict:` line stays first and
   is the worse of the two axes. A finding that is both is listed once, under `Spec:`. The reviewer's rule budget (579
   words, 12 rule lines) holds: the output paragraph is rewritten, not added to.
3. **The report check.** `check_review_report.py` reads both headings in either order. A `Standards:` finding's `Rule:`
   is `docs/standards.md section <heading>` or `config/standards.toml key <key>`, resolving to a heading or key that the
   context's `Standards` section shows; a `Spec:` finding keeps today's four citation forms; neither axis accepts the
   other's. A heading missing or written twice, or a finding before the headings, is refused naming the heading, never
   a value (principle 8). A one-list report is refused only with `--axes`, which the skill passes when the project's
   `.claude/agents/reviewer.md` writes the `Standards:` heading, so a project that pinned the old reviewer still passes.
   `personal.py change review` and the personal reviewer are unchanged: without `--axes` both shapes pass.
4. **What stays.** `.claude/agents/conductor.md` and its verdict shape are unchanged (`Q-S0073-1`). The skill stays
   experimental, advisory and never a gate; it shows the report and posts nothing. No new setting: `experimental_reviewer`
   still decides whether the skill runs.

## Consequences

A style defect is reported against a written standard and a spec defect against Approved text, in two lists that are
never mixed. A project with no standards file and no chosen stack sees `none yet` and an empty `Standards:` axis, as
before. A pinned old reviewer passes unchanged. The context grows by one section within the existing budget.

## Residual

- `Q-H4-1` (asked as `Q-2400-1`): answered by the maintainers on #2407 (2026-12-10T05:35Z): `docs/standards.md` first,
  then the stack's `config/standards.toml` entries, as decision 1 reads.
- `Q-2400-2`: answered by the maintainers on #2407 (2026-12-10T05:37Z): the pull request carries amendment 306, which
  proposes the standards axis in SPEC-0003 rules 9 to 11.
- `Q-2400-3`: the brief's "the skill's version line" names a line the skill does not have; read as `--axes`, passed
  when the installed reviewer writes the axes.
