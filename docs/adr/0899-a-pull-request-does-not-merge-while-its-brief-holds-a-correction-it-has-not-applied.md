# ADR-0899: A pull request does not merge while its brief holds a correction it has not applied

- Status: Accepted
- Date: 2026-11-29
- Deciders: maintainers
- Related: ADR-0570, ADR-0880, ADR-0895, SPEC-0059, REQ-066, brief #2173, #2153, #2154
- Requirements: REQ-066

Protected classes: `agk.toml`, `scripts/agk/`, `tests/kit/`

## Context

SPEC-0059 rule 7 calls a pull request complete only after it is compared with every `Correction:` on its brief.
A brief `Correction:` reaches a build only through the builder's `watch` (`session.correction_line`), and nothing
compares it at the merge: `merge_cleared.hold_list` reads no brief comment. On 2026-11-29 the owner posted a
`Correction:` on brief #2153 (comment 7251589835, 06:00:32Z) three minutes after its `Started:` (7251557435,
05:57:14Z); pull request #2154 posted `ready for review` without it and merged (09:45:43Z). Measured on main
e64c725: `merge_cleared.py` has no brief correction hold, and #2154's body does not name the comment.

## Decision

1. A pull request body may carry one line `Corrections applied: <comment id>[, <comment id>]`. `check_pr_body.py`
   checks its form only (one line, ids as digits, comma separated, none repeated), with no network, and fails a bad
   line with `SPEC-0059 rule 7: one 'Corrections applied:' line ... (setting: Corrections applied:)`, never an id.
   A correction the builder rules does not apply is named too, with its reason under `Decisions taken:`.
2. `merge_cleared.py`, among the holds of SPEC-0039 rule 5 after the `Fixes-failure:` hold, reads the comments of
   the brief that the body's `Brief: #n` names (GET through the shared reader, page by page, retried as every read)
   and holds when a comment whose first line starts `Correction:`, by a listed verdict author (`verdict_authors`,
   as the verdict is read), has an id above the brief's first `Started:` or `taken:` comment (every one when there
   is none) and is not named in the `Corrections applied:` line: `held: brief correction <id> not applied
   (SPEC-0059 rule 7)`. An unreadable thread holds: `held: the brief's comments cannot be read (SPEC-0059 rule 7)`.
   The hold is not owner-only; `--owner` does not lift it. A closed brief is read the same way. Because it runs on
   every merge, a correction posted after the head was cleared holds again until the body names it.
3. `prepush.py --body` makes the same comparison after `check_pr_body.py` passes, so a builder applies the
   correction before `ready`: `prepush: a brief correction <id> is not named in Corrections applied:`. In GitHub
   and local mode it reads the thread with `gh api` GETs for a GitHub origin (none without one); in personal mode
   (`forge = "files"`) it reads the sidecar's `forge/comments-<n>.json`, with no GitHub call. An unreadable thread
   fails the step naming the `Brief:` line.
4. Settings: with `auto_merge` false the hold line is printed for the person's merge; `review_mode` solo and team
   use `verdict_authors` alike; `execution = "local"` makes the same GETs. A correction on the pull request itself
   stays the builder's `watch` event (Q-2173-1: not held here).
5. The `[testing]` map of the kit's `agk.toml` names `tests/kit/test_merge_cleared_correction.py` beside the tests
   of `merge_cleared.py`, `prepush.py` and `check_pr_body.py`. No setting is added. The read budget of one cleared
   merge in `tests/kit/test_github_direct_transport.py` (`MERGE_READS`) rises from 9 to 10 for the one listing of
   the brief's thread, as brief #1709 raised it for the permission read.

## Consequences

A correction posted at any time before the merge is compared with the body, not left to a builder's watch. A merge
and a prepush with a `Brief: #n` line cost one listing of the brief's comments (one GET per 100 comments).

## Residual

- 2026-12-13: personal mode merges nothing through `merge_cleared.py` (SPEC-0041 rule 9), so only prepush reads the
  sidecar's thread there; a later brief can add the hold to a personal merge path if one is built.
