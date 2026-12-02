# ADR-0942: In solo mode the steward sends each planning change and merges it on the person's chat yes once its checks are green (REQ-072)

- Status: Proposed
- Date: 2026-12-02
- Deciders: maintainers (the owner's direction in the steward chat, 2026-12-01T20:59Z: "Yes, file the steward hands brief with amendments 280 and 281")
- Related: brief #2276, brief #2269 (ADR-0937), brief #2186 (ADR-0908), brief #2229 (ADR-0920), brief #2250 (ADR-0930), SPEC-0039 rule 8, SPEC-0059 rules 2 and 11, SPEC-0062 rules 13 and 14, SPEC-0065, SPEC-0041 rule 1, amendments 280 and 281, plan #661
- Requirements: REQ-072

Protected classes: `constitution/`, `config/`, `scripts/agk/`, `.claude/`, `tests/kit/`, `agk.toml`

## Context

The first live run of a new project on 0.67.0 (solo, autopilot on) sent every planning change back to the person:
the steward said it was not allowed to merge, the person merged three pull requests on GitHub's website, and for the
vision and charter the steward printed four git commands for the person to type. The planning skills say "the person
or their session runs the commands the script prints", and nothing told the solo steward it is that session. During
planning no conductor runs (SPEC-0059 rule 2), so no one else merges a planning change; principle 2 allowed only the
conductor's merge and the setup form of brief #2269.

## Decision

1. **One setting.** `[steward] hands` is `"steward"` or `"person"`; unset, `"steward"` when `review_mode` is `"solo"`
   (or unset) and `"person"` in team mode; personal mode reads `"person"` whatever it holds. `config.steward_settings`
   reads it (`config.hands_of`); any other value is refused naming `steward.hands`, never the value. The "one person
   listed" part of the brief's default is checked where it matters, by the planning form itself (decision 2).
2. **The planning form.** `merge_cleared.py --planning --pr <n> <sha>` reads the default branch's `agk.toml` and
   `config/reviewers.yaml` and merges only when: the mode is solo, not personal, with `hands = "steward"`; no open
   `agk-conductor` issue, so `steward_evidence.stage_of` is before `build`; exactly one person is listed, the signed-in
   login; the pull request is open, not a draft, at `<sha>`; every changed file (and a renamed file's old name) lies
   under the planning paths (`constitution/vision.md`, `docs/adr/`, `docs/sources/`, `docs/discovery/`,
   `docs/research/`, `docs/design/`, `docs/specs/`, `docs/requirements.md`, `docs/plan/`, `docs/parts.md`,
   `docs/architecture.md`) and none is one of the kit's own (`verbatim`) files; a protected class (the vision under
   `constitution/`) has an ADR added or changed beside it (principle 1); every check is green and every required check
   reported; in local mode the evidence record passes; the person's recorded yes names this head (as the setup form
   reads it: the steward's `Owner lift:` post with `approvals = "chat"`, the person's own typed line with `"github"`);
   and the would-be merge succeeds. Otherwise one `held:` or `refused:` line names the rule, setting or path class and
   nothing merges; a yes for another head holds as `head moved`. It merges squash (`auto_merge_method` is validated,
   `auto_merge` is not read), pinned to the head, as the signed-in account, and posts one `Merged:` comment. That recorded
   yes is the protected-class lift, nothing weaker than brief #2186's `Owner lift:`.
3. **The guard.** `steward_guard.py` allows exactly `python3 <the kit's own merge_cleared.py> --planning --pr <n>
   <sha>` in solo mode with `hands = "steward"` (as `config.steward_settings` reads it in the working tree), beside
   brief #2269's `--setup`; every other merge form stays denied (a table test). A push of a named branch and `gh pr
   create` already pass; a push of `HEAD` or the default branch stays denied.
4. **The steward's role and guide.** `.claude/agents/steward.md` names `--planning` in its `Never.` line only (no
   `Planning hands.` sentence: `Q-2276-4` answer B); the `steward-first-run` guide gives the ask of answer 5 and the plain meaning of each held line. The skills' "the
   person or their session" line is unchanged.
5. **Principle 2.** Its second exception is rewritten to name both steward forms in one sentence, on the person's
   recorded yes for the head: the setup form with `run_setup` on and the planning form with `hands = "steward"`
   (`Q-2276-1`, read as ruled by the owner's filing yes). Session rule 2 is unchanged (decision 7).
6. **The test map.** `agk.toml`'s `[[testing.map]]` entries of `merge_cleared.py` and `steward_guard.py` name
   `tests/kit/test_merge_planning.py` (`agk.toml` is named for that alone).
7. **The rule budget.** Principle 2 grows by 17 words (one sentence for both forms instead of a third exception of 31)
   and the steward's role by 2 (`and \`--planning\`` in its `Never.` line); the ceiling in `tests/kit/test_rule_budget.py`
   rises by 19, from 14909 to 14928, and `config/rule-budget.txt` records the two files (`Q-2276-4` answer B, the
   owner, 2026-12-02 08:18 UTC: cut the role line and raise by 19). Session rule 2 gains no sentence: it never named the
   setup form either, and principle 2 holds both.

## Consequences

A solo business user answers one plain question per planning change instead of typing four git commands and merging
on GitHub's website; the merge still waits for every check, the evidence record in local mode and the person's yes
for that exact head. Team mode, `hands = "person"` and personal mode keep today's path. From the build stage the
conductor reviews and merges as before (`Q-2276-3`). SPEC-0039 rule 8 and SPEC-0059 rule 11 change by amendments 280
and 281, applied on the spec approvers' lines.

## Alternatives

- Let the steward run `--owner`: rejected, it is the owner's own merge and stays refused in any session.
- Merge building-stage pull requests the same way: rejected, a builder's code always gets the conductor's verdict.
- A third exception sentence in principle 2: rejected for one sentence naming both steward forms, 14 words shorter.

## Residual

- 2026-12-02: the brief's "one person listed" in the default of `hands` is not read by `config` (which reads
  `agk.toml` alone); the planning form holds on it instead, as the setup form does.
- 2026-12-02: the "would-be merge failing" case of answer 9 is the conflict hold of `would_be_merge` (`conflict
  (rule 5)`), the same line answer 7 names.
