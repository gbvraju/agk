# ADR-0930: In solo mode the steward runs the day-zero GitHub commands and sends the setup settings change on the one yes (REQ-072)

- Status: Accepted
- Date: 2026-11-30
- Deciders: maintainers (the owner's direction in the steward chat, 2026-11-30: "Yes, file the steward GitHub setup brief with amendments 269, 270 and 271")
- Related: brief #2250, brief #2249 (ADR-0929), SPEC-0065 rule 9, SPEC-0066 rules 4 and 8, SPEC-0059 rule 11, SPEC-0041 rule 1, amendments 269, 270 and 271, ADR-0664 (answer 3 superseded in part), ADR-0763, ADR-0920, plan #661
- Amends: ADR-0664 (decision 3)
- Requirements: REQ-072

Protected classes: `.claude/`, `scripts/agk/`, `skills/`, `agk.toml`, `tests/kit/`

## Context

Day zero printed seven GitHub commands and `setup.py settings --yes` printed four, each for the person to run
(ADR-0664 answer 3: "The person runs each one; the steward asks for the next step only after the person's run exited
0, and never runs them"). A business user cannot run them. The steward's guard read no `gh repo` verb, so a
`gh repo delete` or a visibility change passed unread, while day zero's `gh repo create --push` is a push to a new
repository's default branch, which SPEC-0059 rule 11 denies.

## Decision

1. One switch, `[steward] run_setup`, `true` or `false`, read by `config.steward_settings`: unset is `true` when
   `review_mode` is `"solo"` or unset (and with no `agk.toml`, day zero), `false` in team mode (Q-2250-1). Another
   value or type is refused: `the [steward] table is refused (setting: steward.run_setup)`.
2. With it on, the steward runs each day-zero step after the one GitHub yes, each on the previous exit 0; a failing
   `gh auth status` is the person's browser sign-in (`gh auth login --web`), which the steward never runs. This
   supersedes ADR-0664 answer 3's "never runs them"; with it off, answer 3 holds as written.
3. The guard allows `gh repo create <name> --private|--public --source . --remote origin --push` only in that exact
   form, only in a folder with no `origin` remote and one commit (read with `git remote` and `git rev-list --count
   HEAD`), and only with `run_setup` on (Q-2250-2). Any other create, and `delete`, `archive`, `unarchive`, `rename`
   and `edit --visibility`, are denied naming the path class `gh repo`; `gh repo edit --enable-issues` and the reads
   pass.
4. With it on, `setup.py settings --yes` (and `back --yes`) print `then the steward runs ...` and the steward runs
   the commit, `prepush.py --record`, the push of the new branch and the `open` line, each on exit 0; with it off, or
   a `[steward]` table that does not read, today's `then you run` line. It never merges, enables auto-merge or pushes
   the default branch.
5. A test runs every line `day_zero.py` and `setup.py settings` print through the guard in its stated state, and the
   create and the push in another, so a new printed line the guard does not judge fails on its own pull request.

## Consequences

A solo business user answers yes once instead of running eleven commands. Team mode keeps printed commands unless the
project sets `run_setup = true`. Personal mode is unchanged (no GitHub offer, no settings pull request). SPEC-0065
rule 9, SPEC-0066 rule 4 and SPEC-0059 rule 11 change by amendments 269, 270 and 271, applied on the spec approvers'
lines.

## Alternatives

- Allow any `gh repo create`: rejected, it could push existing history into a new repository.
- A yes per command: rejected, SPEC-0065 rule 5 asks for one yes to the plan.

## Residual

- 2026-11-30: the brief's `Measured: after` (a recorded solo run with a stub `gh`) is the tests' run of the guard over
  every printed line, not a steward session's transcript.
