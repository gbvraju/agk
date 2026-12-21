# ADR-1044: The conductor's guard allows the two acceptance lists its role file orders

- Status: Proposed
- Date: 2026-12-21
- Deciders: maintainers (Q-2430-1 A on brief #2430, the owner's word of 2026-12-21T15:00Z: "yes")
- Related: ADR-0340, ADR-0631, ADR-1032, brief #2430, brief #2530, SPEC-0051 rules 8 and 12, plan #661
- Requirements: REQ-058

Protected classes: `.claude/`, `scripts/agk/`, `tests/kit/`, `config/` (its signal row)

## Context

Build (e) of SPEC-0051, decided by ADR-0340, gives the conductor's role file one sentence: on each pass it runs
`check_acceptance.py due` and `goals` and files one brief per line they print. The conductor's guard
(`.claude/hooks/conductor_guard.py`) refuses both with rule 6, and ADR-0340 does not name the guard. Merged that way,
the role file would order a refused command on each pass, the fault of ADR-1032, whose Context records two passes that
ended with no verdict. `tests/kit/test_role_commands.py` found it before the merge.

## Decision

1. **The two commands.** Without `--shadow`, `acceptance_allowed` allows exactly
   `python3|python scripts/agk/check_acceptance.py due` and `... goals`, each alone or with one `--issues <file>`.
   `<file>` is an existing regular file of a scratch directory, named by its absolute path with no link. The script is
   the project's own regular file, or the plugin's form in a clean project (`own_script`, ADR-0631).
2. **Everything else stays refused.** `--root`, `--comments`, `--queue`, the check with no command, `status`, `draft`,
   a file outside a scratch directory and a joined command are refused with rule 6. The shadow and the launcher gain
   neither command.
3. **The guide.** The Conductor commands section of `docs/guides/session-forms.md` names both, as it asks of a change
   to the guard's list.

## Consequences

The conductor can follow its acceptance rule. Both commands only read the project's files and the saved list: they
write nothing, use no network and print ids, never a quote. Filing stays the one brief creation the guard already
checks. No setting is read by the new forms. Projects that install the kit get them at their next upgrade.

## Alternatives

- A separate brief for the guard, with this one waiting on it: rejected by the answer; the two changes are one rule.
- The two commands without the role file's sentence: rejected, the acceptance loop would stay open.
- List the form as a known mismatch in `test_role_commands.py`: rejected, it hides the refusal and fixes nothing.

## Residual

- 2026-12-21: the conductor saves the open briefs with one GET of `per_page=100`, the most GitHub returns at once. With
  more than 100 open briefs the list is cut short, neither command notices, and a brief outside it is filed a second
  time.
