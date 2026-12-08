# ADR-0974: One ai-feature module holds every gen AI feature to the same gates

- Status: Proposed
- Date: 2026-12-08
- Deciders: maintainers (the owner's yes on brief #2359, 2026-12-08T09:38Z; amendment 300 approved 09:39Z)
- Related: ADR-0666, ADR-0682, ADR-0717, ADR-0902, SPEC-0038, SPEC-0048, SPEC-0072, SPEC-0073, SPEC-0074, SPEC-0077, REQ-079, brief #2359, plan #661
- Requirements: REQ-079

Protected classes: `config/`, `scripts/agk/`, `kit/`, `tests/kit/`, `tests/kit_dev/`, `agk.toml`, `docs/`

## Context

The kit's gen AI gates were written into two use-case playbooks: `rag-app.toml` (an evaluation set, quality bars, version
pinning) and `voice-agent.toml` (a latency budget, an ASR/TTS set), each a `judgement` with no step, though SPEC-0038 rule
10 marks parts of them `check`. A summary, a classifier or an on-device model in any other product shape had no gate. No
gate anywhere recorded where a model runs, an on-device size or memory budget, an offline or low-memory fallback, or what
data leaves the device. SPEC-0048 rule 23 already lets any playbook take a shipped playbook's gates whole as a module.

## Decision

1. **The module.** `config/playbooks/ai-feature.toml`, format 1, `work_type = "ai-feature"`, joins
   `playbook_format.WORK_TYPES`: declarable alone (Q-1208c-1, answered yes) and mainly named in `modules`. Phases
   `choose`, `evaluate`, `build`; `brief_order = ["foundation", "choose", "evaluate", "build"]`. It pins no model list
   (SPEC-0077 rule 7): the record asks for the choice and its pin. `basics.NO_SKELETON` names it: the product's own work
   type writes the skeleton.
2. **The record.** `docs/ai/features.md`, one `## <feature id>` section per feature: `Placement` (`on-device`, `cloud`,
   `hybrid`), `Reason`, `Model` and `Prompt` with exact versions, `Evaluation set`, `Quality bar: <metric> >= <number>`,
   `Latency p95 ms`, `Cost per call usd` (cloud, hybrid), `Model size MB` and `Peak memory MB` (on-device, hybrid), one
   `Fallback: <case> -> <behaviour>` for each of `offline`, `model-unavailable`, `low-memory`, `timeout`, `unsafe-output`
   (`not applicable: <reason>` allowed), and `Leaves the device`.
3. **The steps.** `scripts/agk/gates/ai_feature.py` (step `ai-feature`, gate `ai-record`) fails a missing or empty record,
   a missing line, a placement outside the three, a value that is not a number, a version that is not exact (`latest`,
   `*`, a range, a bare major), an evaluation set that is missing or has no `version:` line, a fallback case not listed
   and a key twice in one section (two features). `scripts/agk/gates/ai_fallbacks.py` (step `ai-fallbacks`, gate
   `fallbacks-tested`) fails when no `[testing] map` glob names a file under `<first test_dirs entry>/ai/`. Both are not
   run before `docs/architecture.md` exists, give `counts` for the adopt baseline (SPEC-0072 rule 7), read files only and
   name the rule, the path class and the key, never a value.
4. **The gates.** `ai-record` and `fallbacks-tested` (check); `placement-confirmed`, `quality-bar-met` and `budgets-met`
   (judgement: the person's decision, and the recorded runs on the set and on the oldest device of the matrix).
5. **Discovery.** Five grill items (SPEC-0073) in the one interview, each critical but the cost question.

The work-type lists that must name every kind take it: `basics.NO_SKELETON`, `no_signal` of
`config/stack-signals.toml` (a tree cannot show an AI feature), the verbatim list of `tests/kit_dev/test_kit_manifest.py`
and the tests that count the shipped playbooks.

No new `agk.toml` key; the one refusal of a setting is the existing `test_dirs` one. SPEC-0038 rules 1 and 10 gain the
module by amendment 300; `rag-app.toml` and `voice-agent.toml` are unchanged (Q-1208c-2).

## Consequences

A product that names the module cannot merge a gen AI feature without a pinned model, a numeric bar, budgets and
fallbacks: `run_gates.py` fails, naming the key. The brief puts both check gates on one step; they are two steps here, so
each failure prints once under its own gate (Decisions taken on the pull request). A pack may add gates but never weaken
these (SPEC-0077 rule 5).

## Residual

- Q-1208c-2: rag-app and voice-agent keep their judgement gates until brief F-st-agk-day-1208e reuses this step.
- `kit/hashes.json` is left to the maintainers' release step (session rule 14).
