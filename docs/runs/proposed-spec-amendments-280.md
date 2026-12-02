# Proposed spec amendments 280 (SPEC-0039; REQ-072)

Date: 2026-12-02 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). It is
written for ADR-0942 (brief #2276), which stays `Proposed` for the maintainers' decision. The path is
`docs/specs/0039-the-conductor-merges-a-cleared-pull-request-through-one-guarded-command.md` (rule 8). Amendments 278
and 279 are approved on brief #2275 and brief #2276 reserves 280 and 281, so this one is 280. This file proposes the
lines and does not edit the spec. They are applied word for word on a person's `Approve: SPEC-0039`; no session posts
that line. The owner's `Maintainer answer: amendment 280 approved` is on brief #2276.

## Why

During planning no conductor runs, so each planning change in solo mode waited for the person's merge button on
GitHub's website, which the first live run of a new project showed a business user should not need.

## Approach

Follows: rule 8's one guarded command and its re-checks; the setup form of amendment 275; the chat yes of brief #2186.
Lasting because: the planning form merges only before the build stage and only files under the planning paths, so
from the build stage the conductor's verdict stays the one path.
Rejected: the steward runs `--owner` (the owner's own merge, refused in any session); building-stage pull requests
merged the same way (a builder's code always gets the conductor's verdict, `Q-2276-3`)

## Items

1. **SPEC-0039 rule 8, the exceptions to session rule 2.** After the second exception (brief #2269's setup form)
   insert: "The third exception: in solo mode with `[steward] hands = \"steward\"`, before the build stage, the
   steward may run `merge_cleared.py --planning --pr <n> <sha>` on the person's recorded chat yes for that head, which
   merges only a pull request whose every file lies under the planning paths, whose every check is green (and, in
   local mode, whose evidence record passes), and nothing else; a protected class still needs its ADR in the same
   pull request."
   Class: behaviour
