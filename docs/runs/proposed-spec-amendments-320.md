# Proposed spec amendments 320 (SPEC-0055 rule 1; REQ-062)

Date: 2026-12-13 (from `date -u`). Approved specs change only through a proposal like this one (principle 6). Applied by
ADR-1012 (brief #2452), which stays `Proposed` for the maintainers' decision. The path:
`docs/specs/0055-the-right-tests-for-each-stack-run-at-the-right-time-by-a-map-that-learns.md`. Brief #2452 reserved the
number 320, and the owner approved it on the brief ("Maintainer answer: amendment 320 approved", 2026-12-10T11:02Z). The
pull request applies the item to the spec word for word.

The sentence (brief #2452): "A new testing map entry goes into its own small file of one folder, one file per brief,
read beside the agk.toml map, so two independent briefs never edit the same agk.toml lines and never meet in a merge of
the default branch."

## What is on the default branch today

Read on main at the brief's base (2026-12-13): `common.config_source` reads `[testing] map` from `agk.toml` alone, and
every new entry is written into its one `[[testing.map]]` block, so two briefs that add entries edit adjacent lines and
their merges conflict (451 of 484 `agk.toml` hunks since 2026-11-18 lie in the map, the brief's study).

## Approach

Follows: `changelog.d/`, one file per brief, and brief #1873's shared index (ADR-0775).
Lasting because: a map file is a new file of one brief, so it is never in two diffs, and the kit's inline map can no longer grow.
Rejected: moving the 233 inline entries now (`Q-B28-1`); map files for `whole_tests` and `pre_merge_tests` (`Q-B28-2`)

## Items

1. **SPEC-0055 rule 1, where the curated map is held.** After "a curated map (the `[[testing.map]]` entries of `agk.toml`, written by hand)" insert ", together with the `[[map]]` entries of the TOML files of the folder that `[testing] map_dir` names, read in file-name order after the inline entries, one file per brief so that two briefs never edit the same lines (amendment 320)". Add to its `- AGK itself:` line: "it sets `map_dir = "tests/kit/testing-map"`, and a new entry goes into a file of that folder, never into `agk.toml`."
   Class: behaviour

No other rule changes; SPEC-0055 rules 5, 6 and 12 and SPEC-0044 rule 1 are within.
