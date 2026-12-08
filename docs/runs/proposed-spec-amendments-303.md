# Proposed spec amendments 303 (SPEC-0072; REQ-079)

Date: 2026-12-08 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0980 (brief #2365), which stays `Proposed` for the maintainers' decision. The spec is in `docs/specs/` under number
0072. Brief #2365 reserved the number 303 (302 is the newest on main), and the owner approved it on the brief ("Maintainer
answer: amendment 303 approved", 2026-12-08T09:43Z). This file proposes the line and does not edit the spec. A later pull
request applies it word for word.

The sentence (brief #2365): "Every shipped playbook meets a checked depth floor for its role: a product shape carries
web-app's depth (foundation, three or more phases, mapped layers with directions, a step for each check gate), a
capability a step for each check gate, so a thin kind cannot ship again."

## What is on the default branch today

Read on main at 91f4e90 (2026-12-08): `check_playbooks.py` checks a playbook's form, its composition and that no layer
weakens a gate; nothing checks depth. Six shipped product playbooks are below web-app's depth (`api-service`,
`cloud-migration`, `data-pipeline`, `mcp-server`, `multi-agent`, `rag-app`), and six gates the spec marks `check` ship as
`judgement` with no check failing.

## Approach

Follows: SPEC-0072 rule 7, the baseline that only falls, applied to a playbook's own depth.
Lasting because: the floor is on the files and the role, never on a stack or a value, so a new kind meets it at birth.
Rejected: padding the thin playbooks to pass (a padded file hides the gap; each gets its own root brief)

## Items

1. **SPEC-0072 rule 2, the depth floor.** Every playbook names its `role`: a `shape` carries a foundation and three or more phases, two or more layers with directions each mapped to tests, and a step for every check gate; a `capability` carries a step for every check gate and its discovery. A shipped playbook below its floor is held on a baseline that only falls, each closed by its own brief.
   Class: behaviour

No other rule changes; SPEC-0072 rules 3 and 7, SPEC-0038 rule 10, SPEC-0048 rules 21 and 23 and SPEC-0077 rule 5 are within.
