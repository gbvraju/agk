# ADR-0957: Three session rules and the conductor's no-edit rule send their forms to one installed guide (REQ-037)

- Status: Proposed
- Date: 2026-12-03
- Deciders: maintainers (the owner's direction in the steward chat, 2026-12-03T18:27Z: "Yes, file the grounding batch 1 brief")
- Related: brief #2318, brief #2254 (ADR-0931), brief #2099, brief #384 (ADR-0243), brief #1382, SPEC-0064 rule 4, SPEC-0050 rule 4, SPEC-0030 rule 1, plan #661
- Requirements: REQ-037

Protected classes: `config/`, `.claude/`, `kit/`, `tests/kit/`, `tests/kit_dev/`, `agk.toml`

## Context

The grounding of brief #2254 left sixteen long rules as "keep now, shorten later". Session rules 10, 18 and 32 and the
conductor's no-edit rule carry command forms and lists a session needs only when it acts, beside the musts every
session reads at start. `docs/guides/reference.md` is not installed into a project or a plugin release, so a rule that
pointed there would name a file the project lacks (`Q-2318-1`).

## Decision

1. **One installed guide.** `docs/guides/session-forms.md` holds the moved words as they read before, in four
   sections: Watch, Taking work, Messages and Conductor commands. It is in `kit/manifest.json` `verbatim` and
   `snapshot` and in `kit/templates/gitattributes` (`text eol=lf`), so an installed project and a plugin release carry
   it.
2. **The rules keep their musts.** Rule 10 drops the summary refusal and the list of events; rule 18 drops the default
   `assign = "next"`, the `Request:` forms and the wait command; rule 32 drops how the inbox reads and marks messages;
   the conductor's no-edit rule drops the guard's command list. Each ends with a pointer naming the guide and a section.
   Every must, never and rule number stays.
3. **Left as they are.** Rule 33 (a safety rule held byte for byte), the first sentence of rule 18 (session rule 5 merged
   word for word, ADR-0243) and its build sentence (REQ-050) are unchanged (`Q-2318-2`).
4. **The budget goes down.** `config/rule-budget.txt` reads `config/session-rules.md 3500 38` and
   `.claude/agents/conductor.md 4607 37`, and the ceiling of `tests/kit/test_rule_budget.py` falls from 14928 to
   14795 words, 194 rule lines.
5. **Tests.** `tests/kit/test_rule_guide_pointers.py` holds that each shortened rule points at a section that exists,
   that the guide is installed, that the Conductor commands section holds the list word for word and that each script
   command on it is one the conductor guard names, and that the held rules are unchanged. The two pins of
   `tests/kit/test_flow_rules.py` and `tests/kit/test_conductor_guard.py` read the moved phrases from the guide.
   The new test is in the `[[testing.map]]` entries of `scripts/agk/route.py` and `scripts/agk/session.py` in
   `agk.toml`, because it names both scripts.
6. **Settings.** None read or added: `[flow] assign`, `max_builders`, `claim_hours`, `execution`, `review_mode`,
   `pr_mode` and `paused` behave as before.

## Consequences

About 130 fewer words in the rules every session reads at start; the forms sit in one place. A later change to the
guard's command list changes the guide's Conductor commands section in the same pull request. The next batches add
their sections to this guide.

## Alternatives

- Point at `docs/guides/reference.md`: rejected, it is not installed with the kit (`Q-2318-1`).
- Also cut rule 33 and the merged sentence of rule 18: rejected here, each is held word for word by an Accepted
  decision (`Q-2318-2`).

## Residual

- 2026-12-03: the conductor guard has no single machine-readable command list; the pointer test checks each script
  command the guide names against the guard's source text, and the guide's list against the role file's former list.
