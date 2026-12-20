# ADR-1041: Prepush and the evidence check read only the record comments a check reads, and retry a lost connection

- Status: Proposed
- Date: 2026-12-20
- Deciders: maintainers (brief #2555, filed on the owner's word of 2026-12-19T17:33:00Z)
- Related: ADR-0293, ADR-0501, ADR-0693, SPEC-0021, SPEC-0032, brief #601, brief #1181, brief #1650, issue #2549, plan #661
- Requirements: REQ-039
- Amends: ADR-0693 (decision 1)

Protected classes: `scripts/agk/`, `tests/kit/`, `kit/`, `config/` (its row in `config/signals.toml`, ADR-1018)

## Context

For a body with a `Covered-by:` line, `prepush.fetch_record_comments` read the Final comment of every SPEC-0021 rule 3a
record on the base, one GET after the other, and gave up at the first that failed. On main 9c4661e0 that was 640 GETs a
run, and one `i/o timeout` failed governance (found-bug #2549). The governance workflow has read only the comments a
check needs since ADR-0501; prepush and the evidence check, which shares prepush's function (ADR-0693), never took that.

## Decision

1. **The same ids as the workflow.** `fetch_record_comments` takes the text of the body and reads the ids of
   `check_adrs.needed_ids`: those of each ADR a `Covered-by:` line names, every record's for a release pull request,
   else none, and then no call is made. This amends ADR-0693 decision 1, which read each record on the base.
2. **The head's own checkout.** The evidence check reads the ids in its worktree of the head, not in the clone it was
   started from, whose branch and version may be others.
3. **What cannot be read narrows nothing.** With no merge base, or a setting that cannot be read, every id is read
   (ADR-0501 decision 2).
4. **No release check, no release.** `needed_ids` takes a missing `check_release.py`, which is kit-only, as no release
   pull request, as `check_protected_changes.release_pull_request` does.
5. **A bounded retry.** A GET is tried at most three times, after waits of 1 s and 2 s, and only when `gh` fails with an
   error of `common.UNREACHABLE` (moved from `session.py`) or runs past 60 s. An answer of GitHub (a 403, a 404, a rate
   limit, a JSON that is no object) is never asked for again.
6. **Still fail closed.** A comment that cannot be read fails governance with the unchanged `NO_RECORD_COMMENTS` line;
   no partial file is written. Nothing is cached (ADR-0693 decision 3). No setting is added.

## Consequences

A `Covered-by:` run makes one GET or none; a release pull request reads every record, as before. One lost connection no
longer fails governance. The workflow and `merge_cleared.py` are unchanged. A test compares prepush's ids with those
`check_adrs.py --record-ids --body` prints, so the two reads cannot drift apart. Tests:
`tests/kit/test_prepush_record_comments.py`, `tests/kit/test_rule3a_record_comments.py`, `tests/kit/test_evidence.py`.

## Residual

- 2026-12-20: the workflow also reads the Final of each `Hand-merged:` line (`check_adrs.record_ids`); prepush, which
  gives the checks no `--pulls`, does not, as before.
- 2026-12-20: `NO_RECORD_COMMENTS` names the option `--comments`, which `prepush.py` does not take (Q-2549-1).
