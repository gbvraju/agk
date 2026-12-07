# ADR-0963: A refused evidence note is posted on the pull request and checked there (REQ-039)

- Status: Proposed
- Date: 2026-12-07
- Deciders: maintainers (the owner's word on brief #2329, 2026-12-07T02:52Z: "Yes, file the scan proof brief")
- Related: brief #2329, SPEC-0032, SPEC-0056, ADR-0605, ADR-0536, ADR-0656, ADR-0854, plan #661
- Requirements: REQ-039

Protected classes: `scripts/agk/`, `.claude/`, `docs/`, `tests/kit/`, `agk.toml`

## Context

In local mode the builder's evidence record reaches the conductor through the clone's shared folder (ADR-0536) or a git
note of the head that `evidence.py push` sends with the branch (ADR-0605). A cloud session may push only the branch its
runtime gives it (session rule 22), so its notes ref is refused every time; `push` printed the refused-note line and the
record was pasted into the `Report:` and saved and checked by hand by the conductor (#2327, #2328; 199 pull requests
match "note was refused" on 2026-12-07).

## Decision

1. `evidence.py post --pr N --head SHA [--session ID]` posts the shared record of SHA as one comment on pull request N:
   the first line `Evidence record: <40-hex head> <sha256 of the record bytes>`, the record's bytes unchanged in one
   fenced `json` block, then `Who: <session>`. It refuses a record that is not schema 1, whose `head` is not SHA, of more
   than 60000 bytes or with a field the secret guard flags (exit 2, naming the field or option, never a value). It posts
   nothing outside `execution = "local"` (one line naming `execution`) or in personal mode (one line naming
   `personal.forge`). The refused-note line of `push` names this step; the copy by hand stays only as the last fallback.
2. `evidence.py check --head SHA --pr N`, when the shared folder and the note have no record of the head, reads the pull
   request's comments (GET pages of 100) and takes the newest `Evidence record:` comment for exactly that head whose
   author is the pull request's author or which GitHub marks as posted through an `agent_apps` app, whose block's sha256
   is the one of its first line and which holds one schema 1 record. It prints `evidence: record read from the pull
   request (comment <id>)` and checks those bytes exactly as a record file: evidence to re-check, never a pass. With none
   left it exits 3 naming `--pr`. Without `--pr` nothing changes.
3. The conductor's local-mode step and its guard take `--pr <n>` once (`.claude/hooks/conductor_guard.py`); the line
   `push` prints on a refused note names the `post` step, and the local-mode guide names both. The builder role file
   gains no line: the rule budget only goes down (ADR-0874), and the printed line is where a builder meets the step. `merge_cleared.py` is
   unchanged: it reads the verdict's lines.
4. The class stays closed: `tests/kit/test_evidence_post.py` fails when a role file or the local-mode guide tells anyone to
   copy a record by hand outside the named last fallback.

## Consequences

A cloud builder's record reaches the conductor with no hand step, through a channel any session can write: one comment per
head whose note was refused. Hosted CI and personal mode are unchanged. The record has three checked channels: the shared
folder, the note and the pull request comment, read in that order.

## Residual

- 2026-12-07: every session here posts under the owner's login, so the author check cannot tell a builder's comment from
  another session's; the digest and the re-run of governance and a sample hold either way (brief #2329 Q-1).
- 2026-12-07: `kit/templates/runtime/builder.txt` (path class `kit/`, not named by the brief) still asks for the record
  byte for byte in the ready `Report:`; left for a follow-up (Q-2329-1).
