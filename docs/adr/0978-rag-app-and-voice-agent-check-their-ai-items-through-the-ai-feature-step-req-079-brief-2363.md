# ADR-0978: rag-app and voice-agent check their AI items through the one ai-feature step

- Status: Proposed
- Date: 2026-12-08
- Deciders: maintainers (the owner's yes on brief #2363, 2026-12-08T09:38Z)
- Related: ADR-0666, ADR-0974, SPEC-0038, SPEC-0048, SPEC-0072, REQ-079, brief #2359, brief #2363, plan #661
- Requirements: REQ-079

Protected classes: `config/`, `scripts/agk/`, `tests/kit/`, `agk.toml`, `docs/`

## Context

ADR-0974 added the `ai-feature` step, which reads `docs/ai/features.md` for every gen AI feature, and left rag-app and
voice-agent unchanged (Q-1208c-2). Their AI gates stayed judgements with a reason (ADR-0666), though SPEC-0038 rule 10
marks them `check`: rag-app's `evaluation-set`, `quality-bars` and `version-pinning`, voice-agent's `latency-budget` and
`asr-tts-evaluation-set`. SPEC-0048 rule 23 refuses a module that names modules, so neither playbook can take
`ai-feature` as a module while both are used as modules themselves.

## Decision

1. **Same reader.** The five gates become `kind = "check"`, `step = "ai-feature"`, and lose their `reason`. Their `-met`
   gates, rag-app's `privacy-review` and voice-agent's `barge-in-fallback-scenarios` are unchanged.
2. **One table, by gate id.** A step module with `BY_GATE = True` gets the gate id from `run_gates.py` as `gate=` in
   `check` and `counts`. `ai_feature.GATES` names the keys each gate reads in every section: `evaluation-set` and
   `asr-tts-evaluation-set` the `Evaluation set` (the file exists and has a `version:` line), `quality-bars` the
   `Quality bar` (a number), `version-pinning` the `Model` and `Prompt` (exact versions), `latency-budget` the
   `Latency p95 ms` (a number). `quality-bars` also needs, across the record, a bar whose metric names `retrieval` and
   one whose metric names `answer`; `asr-tts-evaluation-set` needs its sets to hold the words `speech-recognition` and
   `speech-output`. `ai-record`, and any id the table does not hold, reads the whole record as before.
3. **Failures.** A missing, empty or unread record fails each gate as `ai-record` does; a line a gate reads that is
   absent fails `a feature section lacks a line this gate reads`; a missing part or item kind fails naming
   `Quality bar <part>` or `Evaluation set <kind>`. Each names the rule, the path class and the key, never a value.
   `not run` before `docs/architecture.md`, and the adopt baseline and ratchet per gate id, are as ADR-0974.

No new `agk.toml` key and no workflow change; the kit's own `agk.toml` gains the new test in three `[testing] map` entries.

## Consequences

A rag-app or voice-agent project, or one naming either as a module, cannot merge a missing bar, pin, budget or set item:
`run_gates.py` fails, naming the gate and the key. A project naming both `rag-app` and `ai-feature` runs each gate once
by its id, on the one record; a missing `Model` then prints under `ai-record` and under `version-pinning`.

## Residual

- Q-2363-1 and Q-2363-2 on the pull request: the record forms chosen for the two parts of `quality-bars` and the two
  item kinds of `asr-tts-evaluation-set`.
- `kit/hashes.json` is left to the maintainers' release step (session rule 14).
