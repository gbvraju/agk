# Proposed spec amendments 300 (SPEC-0038; REQ-079)

Date: 2026-12-08 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0974 (brief #2359), which stays `Proposed` for the maintainers' decision. The spec is in `docs/specs/` under number
0038. Brief #2359 reserved the number 300 (299 is reserved by #2354 and on main), and the owner approved it on the brief
("Maintainer answer: amendment 300 approved", 2026-12-08T09:39Z). This file proposes the line and does not edit the spec. A
later pull request applies it word for word.

The sentence (brief #2359): "One reusable `ai-feature` module holds every gen AI feature to the same gates, on the phone, in
the cloud or both: where the model runs and why, pinned model and prompt versions, a versioned test set with a numeric
quality bar, latency, cost and on-device budgets, and the fallbacks."

## What is on the default branch today

Read on main at 6277ad7 (2026-12-08): rule 1's fixed list holds ten work types and no capability for gen AI; the only gen AI
gates of rule 10 are in rag-app and voice-agent, built as judgements with no step, and no gate records where a model runs,
an on-device budget, a fallback or what leaves the device.

## Approach

Follows: SPEC-0048 rule 23, a module is a shipped playbook another playbook names; SPEC-0074 rule 4, one composition.
Lasting because: one module and one step serve any product shape, so a new use case adds no playbook (SPEC-0077 rule 2).
Rejected: a gen AI playbook per use case (the class that left the gates in two playbooks); a kit model list (SPEC-0077 rule 7: a version is read when chosen)

## Items

1. **SPEC-0038 rules 1 and 10, the `ai-feature` capability.** `ai-feature` joins the work types as a capability module for any gen AI feature, on the device, in the cloud or both. Its gates: the AI record (check), the person's yes on placement and data leaving the device (judgement), the quality bar and budgets met (judgement), and the fallbacks tested (check).
   Class: behaviour

No other rule changes; SPEC-0048 rule 23, SPEC-0072 rules 3 and 7, SPEC-0073 rule 6, SPEC-0074 rules 3, 4 and 9, SPEC-0077
rules 2, 5 and 7 and SPEC-0001 rules 6, 7 and 8 are within.
