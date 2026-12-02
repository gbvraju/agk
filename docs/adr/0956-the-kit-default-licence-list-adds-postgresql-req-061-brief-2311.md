# ADR-0956: The kit's default allowed-licence list adds PostgreSQL (REQ-061)

- Status: Proposed
- Date: 2026-12-02
- Deciders: maintainers
- Related: SPEC-0054 rule 4, ADR-0754, ADR-0748, ADR-0676, amendment 206, brief #2311, brief #1811, Q-2264-3, plan #661
- Amends: ADR-0754
- Requirements: REQ-061

Protected classes this pull request changes: `scripts/agk/` (`gates/licences.py`), `kit/` (`templates/licences.toml`)
and `tests/kit/` (`test_product_deps.py`). `kit/hashes.json` is not edited by hand.

## Context

On main at 0a79d719 (2026-12-02) the kit's default list, `DEFAULT` in `scripts/agk/gates/licences.py` and `allowed` of
`kit/templates/licences.toml`, held the eleven ids of ADR-0754. `licences.passes('PostgreSQL', licences.DEFAULT)` printed
`False`, so a project whose stack uses PostgreSQL got the off-list note and failed the `licences` gate until it wrote its
own ADR (seen as `Q-2264-3` on pull request #2267). The owner answered yes in the steward chat on 2026-12-02 (brief
#2311, quoted there as data).

## Decision

1. `DEFAULT` and the template hold the same twelve ids: the eleven of ADR-0754 and `PostgreSQL`, in its SPDX case. The
   PostgreSQL Licence is permissive, of the MIT and BSD family, with no copyleft (verify: the SPDX list's `PostgreSQL`
   entry, OSI approved; not fetched by any check).
2. A project's own `config/licences.toml`, when it is a file, is read exactly as before; nothing rewrites, merges or
   notes it, and `upgrade.py` does not touch it. A project that copied an older list keeps failing `PostgreSQL` until it
   adds the id by its own ADR (principle 11).
3. This widens ADR-0754's list for the default only. ADR-0754's text is not edited. No spec amendment: SPEC-0054's
   proposed rule 4 names the file, not its ids. No new setting.
4. The guard is a test: `test_the_template_is_the_built_in_list` pins the twelve ids and the template's equality with
   `DEFAULT`; `PostgreSQL`, `postgresql` and `PostgreSQL AND MIT` pass the gate with no project list; `PostgreSQL+`,
   `PostgreSQL WITH x`, `PHP-3.01` and `NCSA` stay off; a project list of the eleven ids still fails `PostgreSQL`.

## Consequences

A new project with a PostgreSQL-licensed part passes the `licences` step with no project ADR. A project that already has
a `config/licences.toml` gets the same result as before. GitHub, local (`prepush.py`, `make governance`) and personal
modes run the same reader; no workflow, setting or required check changes.

## Residual

- 2026-12-02: `Q-2311-1`: no other database licence is added here; each other id is its own answer.
