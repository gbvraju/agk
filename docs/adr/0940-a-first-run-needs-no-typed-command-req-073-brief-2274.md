# ADR-0940: A first run needs no typed command: the start line where plain claude misses, a private-email first push retried once, and the setup skills run on one yes (REQ-073)

- Status: Accepted
- Date: 2026-12-02
- Deciders: maintainers (the owner's direction in the steward chat, 2026-12-01T20:31Z: "Yes, file the first-run start brief with amendment 277")
- Related: brief #2274, SPEC-0066 rules 4, 8 and 10 (brief #1583, ADR-0663), brief #1584 (ADR-0664), brief #2250 (ADR-0930, amendment 271), brief #2229 (ADR-0920), SPEC-0062 rule 6, SPEC-0041 rule 1, SPEC-0059 rule 11 (amendment 277), plan #661
- Requirements: REQ-073

Protected classes: `.claude/`, `.claude-plugin/`, `scripts/agk/`, `docs/guides/`, `agk.toml`, `tests/kit/`

## Context

The first live run of 2 December (Windows 11, Claude Code 2.1.302, plugin 0.67.0, solo) handed the person seven
commands: plain `claude` in an empty folder answered as ordinary Claude, the steward's read of its own guide in the
plugin folder raised a read question, the first push was refused because the account hides its email (GH007), the
guard then refused the retry of that push, and the person typed `/agk:init`, `/agk:wsl` twice and `/agk:vision`
because those skills carry `disable-model-invocation`.

## Decision

1. **The start line.** SPEC-0066 rule 4's `(verify)` that a plugin's `settings.json` agent key applies to every
   session is recorded as not met on Claude Code 2.1.302. Rule 10's fallback is the start line on every surface until
   a run shows otherwise: the plugin's description, the first-run guide's opening and the role file name `claude
   --agent agk:steward`, "then type hi". No `help` skill exists yet, so the line is not in one (brief named it).
2. **No read outside the folder.** `steward.py first-run` prints, after its `first-run: <step>` line, the guide's
   text for that step (its `## First steps` item and the `Every step` one, with `## Day zero` after `greet` and
   `greeted`). The guide's first paragraph is split into one item per step for that.
3. **A private first commit.** `day_zero.py commands` has eight steps: step 4 is `git config user.email
   <id>+<login>@users.noreply.github.com`, read from `gh api user` after step 1's sign-in, before the first commit,
   always (`Q-2274-2`). `--keep-email` drops it (seven steps). A `gh api user` that fails stops with one line, exit
   1, nothing committed. The last line names the setup skill's project part, not a slash command.
4. **One retry of the first push** (SPEC-0059 rule 11 by amendment 277). The guard allows exactly `git push -u origin
   <default branch>` when the local branch has one commit, `git ls-remote --heads origin` prints nothing and
   `[steward] run_setup` is on. `ls-remote` is the guard's one read that asks the remote; it has 2.5 seconds and
   fails closed. Every other push to the default branch stays denied; with `run_setup` off the denial names it.
5. **The setup skills on one yes** (`Q-2274-1`). The skills keep `disable-model-invocation`; the role file and the
   guide say that with `run_setup` on the steward reads the skill's own file and runs its commands in its order on
   the person's one yes, and never asks the person to type a slash command (a sign-in or `sudo` line is theirs). The
   role file stays at its rule budget (1067 words).
6. **The class stays closed.** `tests/kit/test_first_run_start.py` reads every line `day_zero.py commands` prints and
   the first-run text, and fails on one that tells the person to type a slash or git command.

## Consequences

A business user's first run needs the start line, the browser sign-ins and the yeses. The email is private by
default. One remote read is added to the guard, only for that exact push. No new setting, label, check or workflow.

## Alternatives

- Drop `disable-model-invocation` from the setup skills: rejected (`Q-2274-1`): any session could start them.
- Read only local refs for the retry: rejected, a branch pushed by someone else since is not seen locally.

## Residual

- 2026-12-02: `setup.py`'s own lines still name `/agk:setup` as the step to run again; the guide has the steward
  say them in plain words. Moving them is left to a later brief (`Q-2274-3`).
