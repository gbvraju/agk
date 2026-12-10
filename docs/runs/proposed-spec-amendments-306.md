# Proposed spec amendments 306 (SPEC-0003; REQ-013, REQ-080)

Date: 2026-12-10 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0991 (brief #2400), which stays `Proposed` for the maintainers' decision. The spec is
`docs/specs/0003-reviewer-agent.md`. The maintainers gave the number 306 on pull request #2407 ("Maintainer answer:
Q-2400-2 (b) carry amendment 306 for SPEC-0003 rules 9 to 11", 2026-12-10T05:37Z). This file proposes the lines and does
not edit the spec. A later pull request applies them word for word.

The sentence (brief #2400): "The review skill's report reads the spec and the standards as two named axes, the product's
coding standards first, and the report check accepts a finding that cites a standards file, so a style defect and a spec
defect are never mixed in one list."

## What is on the default branch today

Read on main at 3f7f4f7 (2026-12-10): SPEC-0003 rule 9 names four citation forms (a spec rule, an ADR decision, a
principle, a requirement's AC), rule 10 has `check_review_report.py` resolve only those, and rule 11 limits the review to
"only rules stated in Approved text". SPEC-0073 rule 8 (Approved) asks the `review` skill's output to read the spec and
the standards as two named axes, the product's own coding-standards file first, so the two specs disagree on whether a
standards finding is valid.

## Approach

Follows: SPEC-0073 rule 8 and `Q-S0073-1` (the conductor is unchanged), and the maintainers' answer to `Q-2400-1`
(`docs/standards.md` first, then the chosen stack's `config/standards.toml` entries).
Lasting because: a standards finding cites a heading or a key the context shows, so the check resolves it as it resolves
a spec rule, and an opinion with no written standard behind it still has nothing to cite.
Rejected: one list with a fifth citation form (it mixes style and spec defects, which SPEC-0073 rule 8 rules out)

## Items

1. **SPEC-0003 rule 9, findings.** After "and one sentence stating the smallest fix." insert "A report reads two axes, the
   heading `Standards:` and then `Spec:`, each with its own numbered findings or `none`; a `Standards:` finding cites a
   heading (`docs/standards.md section <heading>`) or a key (`config/standards.toml key <key>`) of the context's
   `Standards` section, the context's last section after (h); a `Spec:` finding cites as above; a finding that is both is
   listed once, under `Spec:`, and the verdict is the worse of the two axes (amendment 306)."
   Class: behaviour
2. **SPEC-0003 rule 10, report validator.** After "and the report states whether the context was truncated." insert "With
   `--axes` it also requires each heading once, a `Standards:` finding resolving to a heading or key that the context's
   `Standards` section shows and a `Spec:` finding to a rule, decision, principle or AC; without it a one-list report
   still passes, so a pinned older reviewer is unchanged (amendment 306)."
   Class: behaviour
3. **SPEC-0003 rule 11, scope of the review.** Replace "Only rules stated in Approved text:" with "Only rules stated in
   Approved text and, on the `Standards:` axis, the rules of the context's `Standards` section (amendment 306):".
   Class: behaviour

No other rule changes; SPEC-0003 rule 5's (a) to (h) keep their order, `.claude/agents/conductor.md` is unchanged
(`Q-S0073-1`) and the review stays advisory and never a gate.
