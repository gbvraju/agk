# Proposed spec amendments 301 (SPEC-0038; REQ-045)

Date: 2026-12-08 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0975 (brief #2360), which stays `Proposed` for the maintainers' decision. The spec is in `docs/specs/` under number
0038. Brief #2360 reserved the number 301 (300 is on main, by #2359), and the owner approved it on the brief
("Maintainer answer: amendment 301 approved", 2026-12-08T09:39Z). This file proposes the line and does not edit the spec. A
later pull request applies it word for word.

The sentence (brief #2360): "A project adds capability modules to its work type in one setting, `[delivery] modules`, so a
mobile app that records voice and summarises it is `mobile` plus `ai-feature` and `voice-agent`, with no derived playbook
and no playbook written for that one use case."

## What is on the default branch today

Read on main at e03c146 (2026-12-08): `[delivery]` holds `work_type` alone and refuses any other key; only a playbook file
names `modules` (SPEC-0048 rule 23), so combining two shipped kinds needs a derived playbook and a research record
(SPEC-0048 rule 22).

## Approach

Follows: SPEC-0048 rule 23, a module is a shipped playbook; SPEC-0074 rule 4, one composition; `[domain] packs`, a
project-level list.
Lasting because: any combination of shipped kinds is one line, so a new use case adds no playbook.
Rejected: a derived playbook per combination (the class this closes); a module's phases and split (`Q-1208d-2`: the work
type keeps its own).

## Items

1. **SPEC-0038 rule 5, declared modules.** `[delivery] modules` lists shipped playbooks whose gates, evidence and discovery items compose after the work type's own modules, each once at its first place, never weakening a gate; it needs a `work_type`.
   Class: behaviour

No other rule changes; SPEC-0038 rule 3, SPEC-0048 rules 22 and 23, SPEC-0072 rule 7 and SPEC-0074 rule 4 are within.
