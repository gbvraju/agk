# ADR-0878: The over-cap check reads a kit script's own commands and exempts the printed hand-over

- Status: Accepted
- Date: 2026-11-28
- Deciders: maintainers
- Related: SPEC-0049, ADR-0366, ADR-0843, REQ-056, REQ-009, brief #2123, brief #2039, #2121
- Requirements: REQ-056

Protected classes: `tests/kit/`

## Context

`test_ac4_no_kit_command_closes_a_pull_request_deletes_a_branch_or_releases_on_a_stop` (REQ-056 AC4, SPEC-0049 rules
8 to 10) searched the text of every `scripts/agk/*.py` for `push[^\n]*--delete`. #2121 (brief #2039 answer 6,
ADR-0843) added `uninstall_handover.py`, which prints, and never runs, a cleanup script for the person ending a
project: it deletes every remote branch but the default one with `git push origin --delete`. The search matched that
printed text and the default branch went red at c3a80f7 (governance job 141067184949: `1 failed, 19884 passed`).
SPEC-0049's AC4 line says no command of the kit deletes a branch on a stop; a printed line that a person runs is not
a command the kit runs.

## Decision

1. The AC4 check reads a kit script's own commands. One named set, `PRINTED_ONLY`, holds the scripts that only print
   a person-run script; today it is `uninstall_handover.py` alone.
2. A file in `PRINTED_ONLY` is exempt from the `push ... --delete` pattern only, and in its place must pass
   `starts_no_process`: its syntax tree imports none of `subprocess`, `os`, `pty`, `multiprocessing`, `asyncio` and
   `shutil`, takes from a kit module (a file of `scripts/agk/`) only UPPER_CASE constants and never the module
   itself (a kit module may start a process: `launch.py` imports `subprocess`), and names none of `eval`, `exec`
   and `__import__`. Every file in the set must exist and pass.
3. The other two AC4 assertions (no `released:` after `over cap`, no `DELETE` of `git/refs/heads`) still read every
   file, the exempt one included. Every other script keeps the pattern.
4. The printed script is not reworded to dodge the pattern (a `:refs/heads/<name>` refspec deletes the same branches
   and would hide it from the check).
5. Tests of the check: eight texts (two of them kit-module imports) that could start a process are refused, plain text with pure imports passes.

## Consequences

The hand-over keeps printing what brief #2039 asks for, and the default branch is green. Adding a file to
`PRINTED_ONLY` is a change of this check and takes an ADR (principle 11).

## Residual

A kit module's constant is read when it is imported, so importing it runs that module's top level; `launch.py`'s top
level defines names and starts nothing. A constant that is a callable object in disguise is not caught.
