# ADR-0886: Every shipped kit script reads kit files through the one resolver, held by a guard

- Status: Accepted
- Date: 2026-11-29
- Deciders: maintainers
- Related: SPEC-0001, SPEC-0071, ADR-0759, ADR-0881, brief #2142, brief #2129, brief #2127, Q-2129-2
- Requirements: REQ-009

Protected classes: `scripts/agk/`, `kit/`, `config/`, `tests/kit/`, `tests/kit_dev/`, `agk.toml`

## Context

An installed project holds no `kit/` (SPEC-0001 rule 7). A shipped script (a `scripts/agk/` file of
`kit/manifest.json` `verbatim`) that builds a path to `kit/` from its own location
(`Path(__file__).resolve().parents[n] / "kit" / ...`) meets, in an installed project, a file the install never
copied. Brief #2129 (ADR-0881) fixed the two record readers; this ADR closes the class. Read on main of
2026-11-29, five shipped scripts still do it at six sites: `basics.py` (its forms and Python skeleton),
`doctor.py` (`kit/hashes.json` and, in a clean project, `kit/manifest.json`), `design_usability.py` (an unused
constant), `gates/glossary.py` and `gates/layers.py` (their record forms).

## Decision

1. A whole test, `tests/kit_dev/test_shipped_reads.py`, parses each shipped script and fails, naming the script
   and line, on a `/` join or `joinpath` whose left side starts at `__file__` (directly, through a name assigned
   from it in the module or the function, or through another kit module's constant one level away) and whose
   first added segment is `kit`. A kit-only script is not checked. There is no allow list. It is listed in
   `whole_tests` of `agk.toml`, so it runs on every pull request that is not documentation only.
2. A shipped script reads a kit file through `kit_root` (`kit_file`, or `plugin_root` for a file only the plugin
   holds), never beside itself. Forms an installed project needs move from `kit/templates/` to `config/forms/`,
   are listed in `verbatim` and are read with `kit_root.kit_file`, falling back to the copy beside the script
   (the same file in a real install), as ADR-0881 decided for the record forms: `basics.py`'s
   `project-settings-example.txt`, `project-readme.md`, `deploy.md` and `skeleton/python/`, `glossary.py`'s
   `glossary.md` and `layers.py`'s `architecture.md`. A missing form names the path class `config/forms/`.
   `basics.py` keeps its own copy of `init.py`'s `render` and `slug`, since `init.py` is kit-only.
3. `doctor.py` reads the plugin's `kit/manifest.json` through `kit_root.kit_file` in a clean project, and the
   plugin's `kit/hashes.json` through `kit_root.plugin_root` (a personal sidecar and a clean project run the
   plugin's copy; a sidecar has no `[kit] layout`, so `kit_file` would name its own path). Where no plugin is
   found each keeps its `cannot be checked` or `not checked` line. No setting is added; a refusal names the
   path class or the setting, never a value.
4. The `tests/kit/` readers of the moved forms follow them to `config/forms/`, and the personal-mode test's
   plugin copy carries `.claude-plugin/plugin.json` (the conductor's correction on #2150).

## Consequences

A new shipped script that reads the kit folder beside itself fails on its own pull request. An installed project
writes its foundation files, its glossary and its architecture record from its own `config/forms/`. SPEC-0072,
SPEC-0073 and ADR-0674 still name `kit/templates/` for these forms; their decisions are unchanged and only the
path moves, so this ADR leaves them as written.

## Residual

`design_usability.py` reads `kit/templates/usability.md` through `kit_root.kit_file`, which in the installed layout
is the project's `kit/` path that an install never copies; the guard does not see a resolved read, so that form's
move to `config/forms/` is left to its own brief.
