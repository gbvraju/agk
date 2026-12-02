# Proposed spec amendments 292 (SPEC-0066; REQ-073)

Date: 2026-12-02 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Written for
ADR-0952 (brief #2297). The maintainers approved it on the brief ("Maintainer answer: amendment 292 approved",
2026-12-02). The spec is in `docs/specs/` under number 0066 (rule 3). Brief #2297 reserved the number 292. This file
proposes the lines and does not edit the spec. A later pull request applies them word for word.

The sentence (brief #2297): "In a project the steward keeps a business user's chat plain and steady: it updates a clean
folder on its own, says each step in one plain line, stays open while the person is there, names one working copy,
tidies its helper folders and shows a kit fault in the chat."

## What is on the default branch today

Read on main at 39d4d2b4 (2026-12-02): `scripts/agk/common.py` `branch_check` returns one `branch:` line whenever the
default branch is behind `origin`, and `steward.py start` stops on it; the fix runs only on the person's yes, so a
clean folder behind by the person's own merge stops each time.

## Approach

Follows: SPEC-0066 rule 3's own split (a clean folder may go on; anything else stops), with a fast-forward added.
Lasting because: `tests/kit/test_first_open.py` fails when a clean behind folder stops for a yes or a dirty, other-branch
or diverged one changes.
Rejected: updating any branch the steward made (a branch the person may still be working on; `Q-2297-1`)

## Items

1. **SPEC-0066 rule 3, the main folder behind `origin`.** Replace "it stops with one line and the fix, `git switch
   <default branch> && git pull --ff-only`, which it runs only on the person's yes and only when the folder has no
   uncommitted change" with "on the default branch with no uncommitted change and a fast-forward, it updates on its own
   and says so in one line; on another branch, with uncommitted changes or without a fast-forward, it stops with one
   line and the fix, which it runs only on the person's yes".
   Class: behaviour

No other rule changes.
