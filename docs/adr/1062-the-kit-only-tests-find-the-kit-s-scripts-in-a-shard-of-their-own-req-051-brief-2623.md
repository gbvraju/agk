# ADR-1062: The kit-only tests find the kit's scripts in a shard of their own (REQ-051)

- Status: Proposed
- Date: 2026-12-23
- Deciders: maintainers (brief #2623, the router's red-branch issue of 454374a2)
- Related: ADR-1015, brief #2437, brief #2610, #2619
- Requirements: REQ-051

Protected classes: `tests/kit_dev/`, `config/`

## Context

The default branch is red at 454374a2: `kit-suite (4)` fails at collection, `tests/kit_dev/test_check_tag.py` line 18
`import kit_hashes` raising `ModuleNotFoundError` (job 158810411899). A `kit-suite` shard runs one pytest call per
folder (ADR-1015), and only `tests/kit/conftest.py` puts `scripts/agk` on the import path; `tests/kit_dev/conftest.py`
adds `tests/kit` only. A `tests/kit_dev` file that imports a kit script at its top therefore collects only when some
earlier file of the same call has put the path there. #2619 added tests to `tests/kit/test_role_commands.py`, the
size-balanced split moved, and shard 4's `tests/kit_dev` call now collects three such files first:
`test_check_tag.py`, `test_kit_hashes_rows.py` and `test_tag_pack.py`. A rerun fails the same way.

## Decision

1. **The folder's conftest puts the scripts on the path.** `tests/kit_dev/conftest.py` inserts
   `scripts/agk` at the front of `sys.path`, as `tests/kit/conftest.py` does, so a `tests/kit_dev` file collects with
   no `tests/kit` file and in any order. No test file and no assertion changes.
2. **The class stays closed.** `tests/kit_dev/test_kit_dev_collect_alone.py` collects every `tests/kit_dev/test_*.py`
   in a pytest process of its own and fails naming each file that does not collect, so no shard split can hide a
   missing import path again.
3. **A signal of none.** `config/signals.toml` gets one row of kind `none` for this ADR: the sign is the push run's
   `kit-suite` shards green.

## Consequences

The default branch turns green on this merge, and a later shard split cannot turn it red by the same cause. Nothing a
project runs changes: `tests/kit_dev/` is the kit repository's own tests and is not installed.

## Residual

- 2026-12-23: the ADR number was not reserved for brief #2623; 1062 is the next free number `session.py ids` printed,
  and a renumber, if another pull request takes it first, is mechanical (session rule 15; Q-2623-1).
