# ADR-0965: The builder start text posts a refused evidence record and names its comment (REQ-039)

- Status: Proposed
- Date: 2026-12-07
- Deciders: maintainers (the owner's word on brief #2334, 2026-12-07T19:37Z: "Yes, file F-st-agk-day-1207b")
- Related: brief #2334, brief #2329, ADR-0963, ADR-0611, ADR-0605, SPEC-0032, plan #661
- Requirements: REQ-039

Protected classes: `kit/`, `tests/kit/`, `docs/`

## Context

ADR-0963 (brief #2329) gave a refused evidence note a channel: `evidence.py post --pr N --head SHA` posts the record on
the pull request as one `Evidence record:` comment, and the builder role file names that step. The start text builders
also read, `kit/templates/runtime/builder.txt` (ADR-0611), was left behind (Q-2329-1): its LOCAL MODE paragraph still asked
for the record pasted byte for byte in one fenced `json` block of the `Report:`, whether the note push passed or was
refused. On #2332 the combined push lost its connection and the builder pushed the branch and ran `post` on its own
judgement; the start text named neither step.

## Decision

1. The LOCAL MODE paragraph of `kit/templates/runtime/builder.txt` drops the pasted block. When the note landed, the
   `Report:` names the record id only. When it did not (the `NOTE_NOT_PUSHED` line, or a failed push, after which the
   builder pushes the branch alone first), the builder runs `python3 <kit>/evidence.py post --pr <n> --head <sha>` and
   names its comment id in the `Local evidence:` line as `record comment <id>`. The same sentence names the two lines
   `post` prints instead of posting: outside `execution = "local"` (`(setting: execution)`) and with
   `[personal] forge = "files"` (`(setting: personal.forge)`). Only when `post` itself fails does the `Report:` carry its
   exit line, and the copy of the record by hand stays the last fallback of `docs/guides/local-mode.md`.
2. The class stays closed: the test of ADR-0963 decision 4 in `tests/kit/test_evidence_post.py` also reads
   `kit/templates/runtime/*.txt`, sentence by sentence, and counts a record pasted byte for byte in a `Report:` as a hand
   copy, so no start text asks for one outside the named last fallback. `tests/kit/test_runtime_templates.py` (brief
   #1713 answer 1) asserts the post step and the comment id in place of the pasted block.

## Consequences

The role file and the start text give one instruction: no builder pastes a record into its `Report:`. Hosted mode is
unchanged (LOCAL MODE does not apply); personal mode posts nothing. `evidence.py` is unchanged.

## Residual

- 2026-12-07: `evidence.py push` still names no next step when the combined push fails outright (a lost connection); the
  start text now names it (push the branch alone, then `post`), the script does not (brief #2334 answer 5 asks only the
  text).
