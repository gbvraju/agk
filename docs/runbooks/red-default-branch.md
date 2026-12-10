<!--
SPDX-FileCopyrightText: 2026 Balavardhi Raju Gangula
SPDX-License-Identifier: LicenseRef-AGK-Proprietary
AGK is built and owned by Balavardhi Raju Gangula. Use only in the repository named in the owner's written grant; no use in any other repository without the owner's permission. See LICENSE-AGK.
-->
# The default branch is red

## When this applies

The required checks of the default branch's head fail, and the one issue titled `The default branch is red` is open.

## Who acts

The router opens the issue. A builder takes its brief. A person acts only when no builder is running or the fix needs a decision.

## Steps

1. Read the issue: it names the failing check, the head and the run. Start from that, not from a guess at the cause.
2. Stop other merges. They are already held: [merge_cleared.py](../../scripts/agk/merge_cleared.py) refuses while the head is red, so start none by hand.
3. When `[failures] issues` is on in `agk.toml` (the owner's switch; off by default), look for a known fix, with the signature and test of the failure:

   ```
   python3 scripts/agk/failures.py seen --signature <sig> --test <id>
   ```

   This repository has it on. It reads the found bugs and the issues of this page from the last 14 days. An issue
   whose record is only in the pull request that names it with `Fixes-failure:` is found when that record's `Symptom:`
   names the test. A red issue with no record is listed as `seen: #<n> (no fix record)`.

4. Fix it by one pull request that carries its fix record with one `Fix type:` and one `Root cause:` line (ADR-0870's form), which [check_pr_body.py](../../scripts/agk/check_pr_body.py) checks. The steward's daily list counts a cause or a `Reproduce:` test file that a merged fix of the last 14 days already named.
   Its `Fixes-failure: #<n>` names the open `found-bug` issue of the failure, never the brief; the merge holds any other number. One failure has one such issue: the conductor closes a second one as a duplicate with the comment `Duplicate of #<first>` and lists it once in its report.
5. Let the merge of that fix turn the head green.

## Over when

The router has closed the issue, and `session.py next` no longer prints `default branch red`.

## By mode

- GitHub: as above.
- Local: there is no router, so a person holds the merges, and the one run that stands in for CI (SPEC-0046 rule 12), once built, reports the head in place of CI.
- `actions = "full"` (or absent): the router raises the issue and closes the brief after every merge.
- `actions = "events"`: the supervisor's pass (`conductor.py watchdog --pass`, with `[autopilot]` on) raises or closes the issue and closes the brief after a person's merge; without a supervisor, run `python3 scripts/agk/failures.py run --on default` after each merge.
- `actions = "off"`: the same as `events`: the supervisor's pass raises or closes the issue and closes the brief; without a supervisor, run `python3 scripts/agk/failures.py run --on default` after each merge.
- Personal: red is the failed floor run on the clone. There is no issue and no router, and a session pushes nothing.
