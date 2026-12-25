# ADR-1066: A top-level setting written inside a table is reported, and the clean-project role test runs in local mode

- Status: Proposed
- Date: 2026-12-25
- Deciders: maintainers (brief #2615, filed on the owner's word in the steward chat, 2026-12-23T16:00Z)
- Related: ADR-0527, ADR-0851, ADR-0631, ADR-0534, ADR-0786, brief #2053, brief #1245, brief #2615, plan #661
- Requirements: REQ-071, REQ-039
- Amends: ADR-0527 (the keys the `misplaced-settings` check names)

Protected classes: `scripts/agk/`, `tests/kit/`, `docs/`

## Context

TOML reads every key written after a table header as a key of that table. A clean project's agk.toml ends with
`[kit]` (`init.py`, `upgrade.py`), so a person who appends `execution = "local"` at its end writes `[kit] execution`:
the kit reads no top-level `execution`, the project is hosted, and every local-mode form of the conductor is refused
naming `setting: execution`. The doctor's `misplaced-settings` check (ADR-0527) names only the keys of a table
(`config.TABLE_KEYS`) found in the wrong place, so this mistake passed it silently.

The role-commands test of brief #2053 (ADR-0851) made the same mistake in its `layouts` fixture: its clean project
wrote `[kit]` first, so it compared a hosted clean project with a local installed one, and three strict expected
failures (`Q-2053-1`) stood for the conductor's `route.py --all` and `evidence.py check`. The guard was never the cause:
`own_script` admits the plugin form of both (ADR-0631).

## Decision

1. **The check.** `config.misplaced_settings` also returns `(key, table, ("top level",))` for a top-level setting of the
   kit (`TOP_KEYS` or `DEFAULT_CONFIG`) found inside a table with a `TABLE_KEYS` row that does not name it. The doctor
   words that home as `<key> is in [<table>], it belongs at the top level`, naming the key and the table, never a value.
   The line keeps the check's kind (`fail`, severity `warn`), as the other misplaced keys (`Q-rgp-1`, most conservative
   reading).
2. **What stays unreported.** A key named both at the top level and in that table's row; a key of a table without a
   `TABLE_KEYS` row (`OTHER_TABLES`, for example `[autopilot] mode`), which is judged by name only, as before. An inline
   `kit = { ... }` or a dotted `kit.execution` is the same table to TOML and is reported the same.
3. **The fixture.** The `layouts` fixture writes the clean project's agk.toml with `[kit]` last, as `init.py` and
   `upgrade.py` do; the three `Q-2053-1` entries leave `EXPECTED`, and the plugin comparison runs in local mode.
4. **The class stays closed.** `make_project` of `tests/kit/test_role_commands.py` fails when a top-level setting lands
   inside a table by decision 1, so no test project reads a setting as its default by table order.

## Consequences

The doctor names a misplaced `execution`, `actions`, `pr_mode` and the other top-level settings beside the refusal they
cause. No guard, role file, skill or workflow changes. The strict expected failures of the role-commands test drop by
three. The guard of decision 4 also found `review_mode = "team"` appended inside `[flow]` in
`test_review_mode_and_forge_change_no_decision`; that test now writes it at the top level.

## Residual

- 2026-12-25: ADR-0851 is not edited; this ADR closes its `Q-2053-1` (`Q-rgp-2`, most conservative reading).
