# ADR-1032: The conductor's guard allows the read-only lens commands its role file requires

- Status: Proposed
- Date: 2026-12-16
- Deciders: maintainers (brief #2530, filed on the owner's word in the steward chat, 2026-12-16T18:09Z)
- Related: ADR-0583, ADR-0631, ADR-0747, ADR-0749, ADR-0824, ADR-0851, ADR-1029, brief #1784, brief #1788, brief #2530, SPEC-0030 rule 6, plan #661
- Requirements: REQ-037

Protected classes: `.claude/`, `tests/kit/`, `agk.toml`, `config/`

## Context

The conductor's role file (`.claude/agents/conductor.md`) makes the size lens line only what `rules.py size --pr <n>`
prints (brief #1788, ADR-0749), an owner ask end with what `session.py ask-lines --pr <n>` prints (ADR-0747), and a new
kit script's imports only what `rules.py imports <script>` prints (ADR-0824). Its guard
(`.claude/hooks/conductor_guard.py`) was never taught any of the three, and it refuses `git remote get-url origin`,
which the conductor runs to name its repository. On 2026-12-16 two review passes on the owner's laptop took the lease,
hit `rules.py size --pr 2527` refused by guard rule 6, and released it at 17:43Z with no verdict on any pull request in
the queue.

## Decision

1. **The lens commands.** Without `--shadow`, `lens_allowed` allows exactly these commands, each alone:
   `python3|python scripts/agk/rules.py size --pr <n>`, `... rules.py imports scripts/agk/<name>.py` and
   `... session.py ask-lines --pr <n>`. `<n>` is the merge form's number (one to ten digits, no leading zero) and
   `<name>` is lower-case letters, digits and `_`. The script must be the project's own regular file, or the plugin's
   form in a clean project (`own_script`, ADR-0631). `--repo`, `--api`, a second `--pr`, another command of
   `rules.py` (`budget`, `consolidate`, `dropped`), any other `session.py` command and a path outside `scripts/agk/`
   stay refused with rule 6.
2. **The origin read.** Without `--shadow`, exactly `git remote get-url origin` is allowed. Every other `git remote`
   form (`add`, `set-url`, `remove`, `get-url --push`, another remote) stays refused. The shadow does not gain it, and
   the launcher's own list (ADR-1029) gains none of these forms.
3. **The class stays closed.** `tests/kit/test_conductor_guard_commands.py` reads the role file, fills the
   placeholders of every backticked `python3 scripts/agk/<script>.py ...` form and of the three lens lines (written
   there without the prefix) with invented values, and asserts the guard allows each one. The exceptions are the forms
   gated on a setting or run by someone else, each listed in the test with its gate. A `[[testing.map]]` entry for
   `.claude/agents/conductor.md` selects that test when the role file changes, so a role rule that names a command its
   guard refuses fails the pull request that writes it. The ADR carries its own row in `config/signals.toml` (ADR-1018),
   `kind = "none"`.

## Consequences

A review pass reaches its size line and its verdict again. The four new forms only read: `rules.py size` and
`session.py ask-lines` make GET calls, `rules.py imports` parses one file, and `git remote get-url` reads the git
config. No setting is read by the new forms: `review_mode`, `pr_mode`, `[flow] auto_merge`, `execution`, `[personal]`
and `[kit] layout` keep their effects on the other forms. A pause still ends the pass before any lens command. Projects
that install the kit get the same forms at their next upgrade.

## Residual

- 2026-12-16: `check_brief.py "FILE"` and `checklist.py` appear in the role file but the guard does not allow them.
  The test lists them as gated (the guard runs the brief check on the filing POST itself; the role file runs the
  checklist "once your guard allows both"). Whether either should be allowed is a separate brief (due 2027-01-31).
