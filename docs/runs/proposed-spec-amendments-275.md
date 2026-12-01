# Proposed spec amendments 275 (SPEC-0039; REQ-072)

Date: 2026-12-01 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). It is
written for ADR-0937 (brief #2269), which stays `Proposed` for the maintainers' decision. The path is
`docs/specs/0039-the-conductor-merges-a-cleared-pull-request-through-one-guarded-command.md` (rule 8). Amendment 273 is
on the default branch, 274 is left to the sibling brief and brief #2269 reserves 275 and 276, so this one is 275. This
file proposes the lines and does not edit the spec. They are applied word for word on a person's `Approve: SPEC-0039`;
no session posts that line. The owner's `Maintainer answer: amendment 275 approved` is on brief #2269.

## Why

On a first install the default branch has no `config/reviewers.yaml` and no conductor runs yet, and `--owner` is
refused in a session, so only the person's own merge button on GitHub could merge the first setup pull request.

## Approach

Follows: rule 8's one guarded command and its re-checks; the chat yes of brief #2186 (ADR-0908).
Lasting because: the setup form merges only while the default branch holds no `agk.toml`, so it closes itself after
the first install.
Rejected: letting the steward run `--owner` (the owner's own merge, refused in any session).

## Items

1. **SPEC-0039 rule 8, the exceptions to session rule 2.** After "Only the conductor role may merge, and only through
   `merge_cleared.py`." insert: "The second exception: in solo mode with `[steward] run_setup` on, the steward may run
   `merge_cleared.py --setup --pr <n> <sha>` on the person's recorded chat yes for that head, which merges only a first
   install's setup pull request whose every check is green (and, in local mode, whose evidence record passes), and
   nothing else."
   Class: behaviour
