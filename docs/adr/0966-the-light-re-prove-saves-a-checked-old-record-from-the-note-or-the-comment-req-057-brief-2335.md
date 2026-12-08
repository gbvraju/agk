# ADR-0966: The light re-prove saves a checked old record from the note or the comment (REQ-057)

- Status: Proposed
- Date: 2026-12-07
- Deciders: maintainers (the owner's word on brief #2335, 2026-12-07T19:54Z: "Yes, file F-st-agk-day-1202b")
- Related: brief #2335, brief #2201, brief #2329, brief #2330, ADR-0913, ADR-0963, ADR-0964, ADR-0605, ADR-0536, ADR-0542, ADR-0550, ADR-0818, ADR-0918, SPEC-0050, SPEC-0032, plan #661
- Requirements: REQ-057

Protected classes: `scripts/agk/`, `tests/kit/`, `docs/`

## Context

Without gitleaks, the conductor's light re-prove in local mode carries the old head's secret scan (ADR-0913) only when
the old head's record is in the clone's shared evidence folder: `conductor.py` `record_in`, `prepush.py` `scan_of` and
`evidence.py` `carried_holds` and `tests_in` read that folder alone. Since ADR-0963 the record has three checked channels
(the folder, the note of the head, the newest trusted `Evidence record:` comment), which `evidence.py check --pr` reads in
that order. A cloud builder's note is always refused, so its record lives only in a comment, and the light re-prove of its
head ended `Local evidence: none (gitleaks is not installed (tool: gitleaks))` (#2292, comment 7339158878), handing the
head to a record-only builder (ADR-0964), a second session for a head whose only change is the default branch's commits.

## Decision

1. `evidence.py save --head SHA --pr N --body FILE` runs only when the shared folder has no record of SHA. It reads the
   record as `check --pr` reads it (the note, then the newest trusted `Evidence record:` comment of exactly that head),
   checks those bytes as `check` does (governance with the body, a sample) and only when the check agrees writes the same
   bytes to `<git common dir>/agk-evidence/<SHA>.json`, never over a file already there (it prints that the folder
   already holds the record, naming `--head`, exit 0). It prints `evidence: record saved from <the note of the head|the
   pull request (comment <id>)>, record <sha12>`, exit 0; a check that differs saves nothing (exit 1); no record
   anywhere is the exit 3 of `check` naming `--pr`; a folder that cannot be written names `--record` (exit 3).
2. In `conductor.py` `record_in`, when the scan is carried and the folder lacks the old record, the conductor runs its own
   `evidence.py save --head <old> --pr <n> --body <file>` from the checkout of the default branch before the carry. On a
   save the light re-prove goes on as before, the old record now in the folder for `prepush.py --carry-scan`,
   `carried_holds` and the merger, and the `Local evidence:` line ends `(secret scan carried) (old record saved from
   <channel>)`. The saved digest must equal the save's own `Evidence check:` line's and the saved file's, or the file is
   removed and the line is `none (evidence differs)`. No record anywhere keeps today's line and the record-only builder
   of ADR-0964; any other failure is `none (the old head's record cannot be saved: <option or setting>)` and the
   record-only builder follows.
3. `merge_cleared.py` reads a carried head's `Local evidence:` line as ending `(secret scan carried)` or that followed by
   exactly `(old record saved from <channel>)`, so the merger's carried-head hold (every required check green on GitHub)
   stays for a head whose old record was saved.
4. What stays: `prepush.py` gains no forge call and no reader (`scan_of` reads the folder as before). With gitleaks
   installed, or outside `execution = "local"`, nothing is saved. In personal mode (`forge = "files"`, top level or in
   `[personal]`) `save` reads the folder and the note only and prints one line naming `personal.forge` where it would read
   a comment; the conductor's `reprove` already refuses personal mode. `agent_apps` is read as `pr_record` reads it (a
   malformed list is refused naming the setting); no new key.

## Consequences

A light re-prove of a cloud builder's head carries its scan in the conductor's run; no record-only builder session is
started for it. The old record passes the same check before it is used, and one reader order (folder, note, comment)
serves both the check and the carry. The cost is one extra `evidence.py` check of the old head per such re-prove.
Hosted mode is unchanged.

## Alternatives

- Teach `prepush.py` `scan_of` to read the note and the comment: rejected, prepush makes no forge call by design.
- Keep the record-only builder (ADR-0964) for this case: rejected, ADR-0964 Alternatives already names the conductor-side
  save as the cheaper path.

## Residual

- 2026-12-07: an old record that itself carried a scan still reads its chain's older records from the folder only; a
  missing link is today's `NOT_CARRIED` and the record-only builder (brief #2335 edge 6).
