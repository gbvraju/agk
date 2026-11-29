# ADR-0881: The record forms ship under config/forms/ and are read by the one resolver

- Status: Proposed
- Date: 2026-11-29
- Deciders: maintainers
- Related: SPEC-0001, SPEC-0074, SPEC-0076, ADR-0759, ADR-0810, ADR-0860, brief #2129, Q-2129-2
- Requirements: REQ-083

Protected classes: `scripts/agk/`, `config/`, `kit/`, `tests/kit/`, `tests/kit_dev/`, `agk.toml`

## Context

`parts_record.py` and `domain_model.py` read their forms (`parts.md` and the four `domain-*.md`) from
`kit/templates/` beside the script. `kit/manifest.json` shipped none of them, so in a project installed by `init.py`
`domain_model.py init --area billing` printed `refused: no domain model template (path class: kit/templates/)` and
`parts_record.py draft` refused the same way. The brief's answer 2 listed the five under `kit/templates/` in
`verbatim`. That collides with SPEC-0001 rule 7 (Approved): kit-only files, `kit/` among them, are never installed,
and `tests/kit_dev/test_kit_manifest.py` enforces the rule. The maintainers ruled on Q-2129-2 (#2132, 2026-11-29):
"(b) keep SPEC-0001 rule 7; move the five forms to config/forms/ (installed and in the plugin at the same path) and
read them with kit_root.kit_file".

## Decision

1. The five forms move from `kit/templates/` to `config/forms/`. `kit/manifest.json` lists them in `verbatim`, so
   the installed layout copies them as it copies any `config/` file. The plugin snapshot's `config/` prefix already
   carries them at the same path. SPEC-0001 rule 7 is unchanged: nothing under `kit/` is installed.
2. Both writers read a form through `kit_root.kit_file(root, "config/forms/<name>")`. In the installed layout that
   is the project's copy. With `[kit] layout = "plugin"` it is the plugin's copy, never the project's. When that
   path holds no form, they read the copy beside the script, which is the same file in a real install and the
   kit's own when a test's `--root` names a bare folder. A missing form still refuses, exit 1, now naming the path
   class `config/forms/`. A layout `kit_root` refuses is refused naming its setting.
3. `tests/kit_dev/test_kit_manifest.py` names the five in its `SINGLES` set, as it names every `config/` file it
   ships. The `[testing] map` entry of `agk.toml` follows the domain forms to their new path.
4. An edited project copy is treated by `upgrade` as any changed verbatim file.

## Consequences

An installed project drafts `docs/parts.md` and `docs/domain/` with the kit's forms, and the plugin layout and
personal mode read the plugin's copy. SPEC-0076 rule 7 and ADR-0810, ADR-0860, ADR-0864 and ADR-0867 still name
`kit/templates/` in their text. Their decisions are unchanged and only the path of the forms moves, so this ADR
leaves them as written.

## Residual

SPEC-0076 rule 7 names `kit/templates/parts.md`. A spec patch to name `config/forms/parts.md` is the reviewers' to
make (principle 6); proposed in #2132, 2026-11-29.
