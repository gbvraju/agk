# ADR-1051: A reviewer pass is allowed the reads and the bounded run its role names

- Status: Proposed
- Date: 2026-12-22
- Deciders: maintainers (brief #2582, filed on the owner's word in the steward chat, 2026-12-22)
- Related: ADR-0851, ADR-1037, ADR-1046, brief #2569, brief #2582, plan #661
- Requirements: REQ-071

Protected classes: `.claude/`, `docs/`, `tests/kit/`, `config/`

## Context

On 2026-12-22 three reviewer passes in a row on #2578, started by the watchdog on the owner's WSL 2 laptop, wrote
under `Not proven:` that they could not read the failing job's log, its annotations or the head's check runs, nor run
`git worktree add` for the bounded run, each refused for approval; a fourth pass stopped on a quoted comments address.
The conductor's guard allows these reads, but a job started with `-p` has no one to approve, so a command that no
`allow` entry of the settings matches is refused. ADR-1046 closed the same class for a builder's forms.

## Decision

1. **The forms.** `.claude/agents/conductor.md` names each read once, unquoted, with `--method GET` last: the pull
   request (`gh api repos/{owner}/{repo}/pulls/<n> --method GET`), the head's check runs
   (`.../commits/<sha>/check-runs --method GET`), a check run's annotations
   (`.../check-runs/<check run id>/annotations --method GET`) and a job's record
   (`.../actions/jobs/<job id> --method GET`), whose step with the conclusion `failure` is the failing step; and the
   bounded run's `git worktree add <scratch> <sha>` and `git worktree remove --force <scratch>`. The job's raw log
   (`.../actions/jobs/<job id>/logs`) is not named: `gh api` refuses to print a response with terminal escape
   sequences, which a job log carries (measured on #2594, fix list 7967830662: exit 1), while the job's record names
   the step (the same pass named step 39 from it).
2. **The allow list.** `.claude/settings.json` allows exactly those forms:
   `Bash(gh api repos/*/pulls/* --method GET)`, `Bash(gh api repos/*/commits/*/check-runs --method GET)`,
   `Bash(gh api repos/*/check-runs/*/annotations --method GET)`, `Bash(gh api repos/*/actions/jobs/* --method GET)`,
   `Bash(git worktree add */agk-conductor-* *)` and `Bash(git worktree remove --force */agk-conductor-*)`. Each read
   entry ends in `--method GET`, so a `*` that spans words cannot end the command in a write: `gh api` keeps the last
   method flag given (`-X` is its short form). Measured by the steward on the owner's laptop, 2026-12-22 22:38Z
   (Q-2582-3, comment 7975671833 on #2594): `GH_DEBUG=api gh api repos/octocat/agk-no-such-repo/issues/1 -X PATCH --method GET`
   sent `> GET /repos/octocat/agk-no-such-repo/issues/1 HTTP/1.1` and got `HTTP/2.0 404`; with gh 2.89.0,
   `--method GET -X PATCH` sends `PATCH` (comment 7971065084), so the last flag wins.
   Each worktree entry names the kit's scratch prefix, and the conductor's guard still refuses any other folder and a
   sha on no branch of `origin`. No deny entry changes; `merge`, `PUT` and `DELETE` stay denied and win.
3. **The class stays closed.** `tests/kit/test_role_commands.py` reads every read `gh api` and `git worktree` span of
   the conductor role's files (its agent file and the `review-pass` skill) and fails when one is in no `allow` entry
   or is held by a `deny` or `ask` entry; a known gap is a strict expected failure by its file and line. Invented write
   forms (`-X PATCH`, `-f`, `--method POST`) and a worktree outside a scratch folder must match no entry.

## Consequences

An unattended reviewer pass reads the failing job's steps and annotations and runs its bounded check, so it names
the failing step itself; it does not read the job's raw log, which `gh api` will not print. The settings file is deny-protected from every session (ADR-1037 decision 4), so its six allow
lines of decision 2 are written by a person in this pull request. Hosted runs start no session and are unchanged. The
comment and brief POSTs the role names are writes and stay outside this decision.

## Residual

- 2026-12-22: the `review-pass` skill's plain pull request read (`gh api repos/<owner>/<repo>/pulls/<n>`, no
  `--method GET`) matches none of the new entries; `skills/` is not in brief #2582's `Touches:`, so it stays a strict
  expected failure (Q-2582-1) until a brief changes it.
