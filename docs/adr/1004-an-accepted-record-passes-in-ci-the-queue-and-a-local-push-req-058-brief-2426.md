# ADR-1004: An accepted acceptance record passes in CI, the queue, the default branch and a local push

- Status: Proposed
- Date: 2026-12-16
- Deciders: maintainers (the owner's "Yes, file the gap plan brief", 2026-12-10T10:48Z, quoted in brief #2426)
- Related: ADR-0340, ADR-0381, ADR-0505, ADR-0973, ADR-1005, SPEC-0051, SPEC-0032, REQ-058, brief #2426, brief #2420, brief #2411, plan #661
- Requirements: REQ-058

Protected classes: `.github/`, `scripts/agk/`, `tests/kit/`, `agk.toml`, `config/`

## Context

`check_acceptance.py` fails every `accepted` record when no comments are read, and the governance step runs it with no
option (ADR-0381), as `agk.mk` does. So the first accepted record would turn every later governance run red, on every pull
request and on the default branch: a check whose pass condition can never hold after a merge. SPEC-0051 rule 6, as
amendment 312 says it (brief #2420), needs the yes only for an `accepted` record that is new or changed against the merge
base. Rule 12 build (c) leaves the workflow line that passes the saved comments to its own ADR and the owner's quoted yes
(ADR-0340); this is that ADR. A workflow change always writes its own ADR (session rule 36).

## Decision

1. **The base.** For an `accepted` record with no yes read, `check_acceptance.py` reads the record at the merge base with
   the default branch (`common.resolve_base`, `common.merge_base`, `git show`). A record whose text there is the same
   passes with no yes. A record that is new or changed needs the yes as before. When no base resolves outside CI the yes
   is still needed (fail closed); a missing merge base is the existing refusal.
2. **The comments.** `--comments FILE` as before; without it, a non-empty `AGK_PR_COMMENTS` names the file, which must be a
   regular file and not a link, parsed as `--comments` is. Any other file fails with `the comments file cannot be read
   (setting: AGK_PR_COMMENTS)`. The option wins over the variable. `agk.mk` and `kit_root.py governance` stay unchanged and
   pass the variable through.
3. **The queue.** `--queue` checks every rule but the yes, which the pull request's own run read, as
   `check_protected_changes` is skipped on `merge_group`. `--queue` with `--comments` is a usage error, and `status` and
   `draft` take neither. `status` reads no yes and no base.
4. **The workflow.** The `check_acceptance` step of `.github/workflows/governance.yml` reads `EVENT`: `pull_request` passes
   `--comments "$RUNNER_TEMP/comments.json"` (saved by the `PR comments` step), `merge_group` passes `--queue`, any other
   event passes nothing. The builder proposes the whole file at `.agk/workflow-proposals/governance.yml` and the owner
   applies it with `/agk:workflow-apply <pr>` (ADR-0505). The step stays in the `governance` job, so the `AGK_ACTIONS`
   gate (brief #2411) covers it.
5. **Before a local push.** `prepush.py --pr-comments FILE` takes the pull request's comments, saved with one
   `gh api --paginate --slurp --method GET repos/{owner}/{repo}/issues/<n>/comments`, and sets `AGK_PR_COMMENTS` to the
   file's absolute path for its governance run only. A file `given_comments` refuses (not a regular file, a link, not a
   JSON list) stops the run with `prepush: the option is refused (option: --pr-comments)`. The heavy queue keeps the option.
6. **The test map.** The new test, `tests/kit/test_acceptance_comments.py`, is mapped to both scripts in
   `tests/kit/testing-map/brief-2426.toml` (ADR-1012), not in the inline map of `agk.toml`.
7. **The signal.** `config/signals.toml` gains the row ADR-1018 asks for: `accepted-records`, kind `none`: the check's
   `ok` line is the same with or without this change. `agk.toml` itself is not changed.

## Consequences

An accepted record stays green after its merge, on the default branch and in the queue, and a changed one needs a new
yes. Personal mode passes the sidecar's `forge/comments-<n>.json` to `--pr-comments` as it would a saved GitHub list
(`Q-B7c-1`'s reading). Until the owner applies the proposal, the installed step still runs with no option, and the
proposal file on the head fails `check_protected_changes` by design (ADR-0505).

## Residual

- 2026-12-16: the `accept` skill (`skills/accept/SKILL.md`, a class this ADR does not name) does not yet name
  `--pr-comments` for the status-only commit; brief #2426 answer 5 leaves it to the skill's own change.
