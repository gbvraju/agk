# ADR-0887: A brief that touches a file an Approved spec governs names that spec's rules

- Status: Accepted
- Date: 2026-11-29
- Deciders: maintainers
- Related: SPEC-0001, SPEC-0046, SPEC-0059, ADR-0828, ADR-0450, ADR-0326, REQ-066, brief #2143, brief #2129, brief #2136
- Requirements: REQ-066

Protected classes: `scripts/agk/`, `config/`, `tests/kit/` and `agk.toml`

## Context

The `Spec fit:` check (ADR-0828) asks a line only of an Approved spec the Answers name or whose `- Requirements:`
holds an `Advances:` id; it never reads `Touches:`. Brief #2129 changed `kit/manifest.json`, whose install sets
SPEC-0001 rules 6 to 8 govern, and brief #2136 changed `scripts/agk/failures.py`, whose `seen` SPEC-0046 rule 9
defines; both passed the check and both builds stopped for an owner ruling on 29 Nov. Matching every backquoted path
of every Approved rule against `Touches:` gives 47 to 67 hits per brief, too many to use.

## Decision

1. `config/spec-paths.txt` lists the files an Approved spec governs by name, one line `<path> SPEC-<nnnn> rules <list>`
   (the list in `RULE_LIST`'s form), `#` comments and blank lines ignored. The kit's copy holds the two files of the
   two misses (Q-2143-1): `kit/manifest.json SPEC-0001 rules 6, 7 and 8` and `scripts/agk/failures.py SPEC-0046
   rules 9, 12 and 15`.
2. In `check_brief.spec_fit_problems`, a `Touches:` entry equal to a listed path, or a glob that `fnmatch` matches
   to it, asks each listed rule in that spec's `Spec fit:` line: each rule left out, all of them without a line, is
   `spec fit: <path> is governed by SPEC-<nnnn> rule <r>; name it in Spec fit: (setting: config/spec-paths.txt)`.
   It warns before `[flow] brief_study_fails_from` and fails from it, as a missing line does. A listed spec that is
   not Approved is skipped; `Priority: 0` keeps its exemption; without `--root` nothing is read.
3. A malformed line, or one naming a spec or rule that does not exist, is refused with one line naming the line
   number and the setting, never its text, exit 2. No file, or an empty one, is today's behaviour.
4. The list is not installed (`kit/manifest.json` is unchanged): it names the kit's own specs, so it is a line of
   `config/kit-only.txt`, as `config/rule-plan.txt` is, and `tests/kit/test_parity.py` raises `KIT_ONLY_CEILING`
   from 13 to 14; `agk.toml` maps the list to `tests/kit/test_check_brief.py` in `[[testing.map]]`, as every data
   file under `config/` is mapped (`tests/kit/test_impact_data_files.py`). A project may write its own list for its own Approved specs; the check reads the file at `--root`,
   and a sidecar's brief check its sidecar root's, absent by default.
5. A miss seen on another governed file is closed by one more line of the list; no new code.

## Consequences

A brief that changes a governed file without naming its rules is warned, then failed, at filing instead of stopping a
build. Brief #2129's lines now warn three times naming SPEC-0001 rules 6, 7 and 8 (`tests/kit/test_check_brief.py`,
`test_req066_2143_*`).

## Residual

The list holds only the two files seen; other governed files are added as data when a miss is seen.
