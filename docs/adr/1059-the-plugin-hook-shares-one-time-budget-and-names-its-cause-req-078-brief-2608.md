# ADR-1059: The plugin hook shares one time budget and names its cause (REQ-078)

- Status: Proposed
- Date: 2026-12-23
- Deciders: maintainers (brief #2608, filed on the owner's word of 2026-12-23T15:03Z: "Yes, file 1214b")
- Related: SPEC-0071, REQ-078, brief #2608, brief #2490, brief #2551, brief #1410, brief #1335, brief #2576, ADR-0612,
  ADR-1025, ADR-1037, ADR-0593, ADR-0565, ADR-1047, plan #661
- Requirements: REQ-078

Protected classes: `.claude/`, `tests/kit/`, `docs/`, `config/`

The `config/` change is this ADR's row in `config/signals.toml` (ADR-1018).

## Context

On 2026-12-14 a cloud conductor pass wrote two cleared verdicts and every comment POST was refused with
`plugin hooks: cannot-judge (hook input or guard): ask the person to run it`; nothing was posted. The plugin hook
(`.claude/hooks/plugin_hooks.py`) gave each guard a fixed 4 seconds (`GUARD_SECONDS`) and its git call 4 more, while
the cloud and a job (briefs #2490, #2551) run the data, relay and role guards, sometimes two role guards: 3 or 4 guards
plus the git call can pass the hook's registered `"timeout": 10` (`onFailure: block`). Five different causes gave the one
fixed line, and none was kept in the refusal log (ADR-0593). The conductor guard's verdict check reads GitHub through
`session.gh`, which waits out a rate limit (ADR-0565): inside the hook any such wait is a certain timeout.

## Decision

1. **One budget.** `HOOK_SECONDS = 9` (one under the registered 10, Q-1214b-1), measured with `time.monotonic` from the
   start of `main`, replaces `GUARD_SECONDS`. The `project_root` git call and each PreToolUse guard are given the time
   left; a guard that would start with under `LEAST_SECONDS` (1) left is denied at once as that guard's timeout. The
   order of the guards is unchanged; the Stop event keeps no limit.
2. **The line names its cause.** `DENY` keeps its words and names one cause:
   `plugin hooks: cannot-judge (<cause>): ask the person to run it`, the cause one of `<guard> timeout`, `<guard> crash`,
   `<guard> missing` (the guard's file name), `hook input`, `setting agk.toml` and `setting plugin settings`. No path,
   command, body or guard message is printed (principle 8).
3. **Each one is kept.** Every such denial is one line of the refusal log (`guard_logs.record_refusal`, hook
   `plugin hooks`, the cause as its reason), so `agk logs --refusals` and `agk status` count it. Once the hook has
   found the project (`AGK_PROJECT`, the git top level, or a cloud workspace's one clone), the line goes to that
   project's log; a denial made before the project is known keeps today's folder. A log that cannot be written, or
   no kit scripts beside the hook, changes nothing.
4. **No rate-limit wait in the hook.** The conductor guard's process sets `session.RATE_WAITS = 0` before any check runs,
   so a rate-limited read fails at once; when `session.LAST_ERROR` matches `session.RATE_LIMIT` the refusal is
   `conductor guard rule 6: the pull request cannot be read (rate limit)`, which the conductor quotes and retries after
   the reset. Every other caller of `session.gh` keeps its wait; `NETWORK_RETRIES` (about 1 s) is kept.
5. **The class stays closed.** A test reads every `deny` call of the hook and fails on one without a cause; another runs
   every combination of `CLAUDE_CODE_REMOTE`, `AGK_JOB_KIND`, the input's agent and `AGK_AGENT` on a fake clock and fails
   when one Bash call's git call and guards are given more than the plugin's registered timeout in total; a third fails
   when `HOOK_SECONDS` is not at least 1 below that timeout.

## Consequences

A cloud conductor's cleared verdict posts in its pass when its check fits 9 seconds, and a refusal names the guard and
cause and is counted. A person's laptop session gives its one plugin role guard up to 9 seconds instead of 4. A guard
killed at its timeout may leave a `gh` child running; the hook does not wait for it and the denial stands (verify:
whether a killed guard's `gh` child lives on in a cloud session). No new hook, setting, label or required check.

## Alternatives

- Raise the registered timeout: rejected, it leaves the per-guard limit untied to it and only moves the sum.
- Move the verdict check's GitHub reads out of the hook (a stamp from `check-verdict`): deferred (Q-1214b-2), reopened if
  a measured cloud check still passes 9 seconds.
- Keep `GUARD_SECONDS` and cap the number of guards: rejected, a job rightly runs the plugin's copies beside the role's.

## Residual

- 2026-12-23: the merger dispatch refusal of 2026-12-14 (Q-1214b-3) was not reproduced on this branch, which has no
  network; it is covered when it was the same fixed line, and is a question for the maintainers otherwise.
