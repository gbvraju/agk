# Proposed spec amendments 271 (SPEC-0059; REQ-072)

Date: 2026-11-30 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). It is
written for ADR-0930 (brief #2250), which stays `Proposed` for the maintainers' decision. The path is
`docs/specs/0059-a-steward-answers-what-the-evidence-settles-and-asks-the-owner-only-the-rest.md` (rule 11). Amendments up to
268 are on the default branch and brief #2250 reserves 269, 270 and 271, so this one is 271. This file proposes the
lines and does not edit the spec. They are applied word for word on a person's `Approve: SPEC-0059`; no session posts
that line. The owner's `Maintainer answer: amendment 271 approved` is on brief #2250.

## Why

Day zero's `gh repo create --push` is a push to the new repository's default branch, which rule 11 denies, and the guard read no `gh repo` verb, so a delete or a visibility change passed unread.

## Approach

Follows: rule 11's denial of a push to the default branch, a force push and a tag, unchanged for every other push.
Lasting because: the guard allows only the exact day-zero form, read against the folder's remotes and commit count.
Rejected: allowing any `gh repo create` (it could push history into a new repository)

## Items

1. **SPEC-0059 rule 11, the steward's limits.** After "a merge, `merge_cleared.py`, auto-merge, a push to the default
   branch, a force push, a tag;" insert: "the one exception is day zero's `gh repo create <name> --private|--public
   --source . --remote origin --push` into a repository that has no commits yet (no `origin` remote, one local commit);
   any other `gh repo create`, and `gh repo delete`, `archive`, `rename` and a visibility change, are denied;".
   Class: behaviour
