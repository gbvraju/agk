# ADR-1068: The conductor's guard admits the brief check and the checklist its role file orders (REQ-071)

- Status: Proposed
- Date: 2026-12-25
- Deciders: maintainers (brief #2617, filed on the owner's word of 2026-12-23T16:00Z: "Yes, file
  role-gaps-conductor-commands")
- Related: brief #2617, brief #2053 (ADR-0851, `Q-P0B-1`), brief #853 (ADR-0387, `Q-853-1`), brief #799 (ADR-0374),
  ADR-0631, ADR-1032, ADR-1044, SPEC-0064 rule 4, plan #661
- Requirements: REQ-071

Protected classes: `.claude/`, `config/`, `tests/kit/`, `kit/`, `docs/`

## Context

The conductor's role file ordered four commands its own guard refused: `check_brief.py` on a saved brief, `checklist.py`
and `metrics.py --save-checklist` at the end of each hourly report, and `merge_cleared.py --status`. Each stood as a
strict expected failure of `tests/kit/test_role_commands.py`, and two of them again as an open gap in a second hand list
of `tests/kit/test_conductor_guard_commands.py`. A failing brief was refused at its filing with no finding, no hourly
report carried the nine lines, and the status order repeated what the merger job and the sweep already do (root cause
`guard-order-gap`: an order added with no guard rule admitting it).

## Decision

1. **Three forms.** Without `--shadow`, `report_allowed` admits exactly these, with `python3` or `python`, each alone:
   `scripts/agk/check_brief.py <file> --root <dir>`, `<file>` a regular file of a scratch directory (`brief_text`) and
   `<dir>` the project folder itself, never a link; `scripts/agk/checklist.py`; and
   `scripts/agk/metrics.py --save-checklist`. The script is the project's own regular file or the plugin's form
   (`own_script`, ADR-0631).
2. **Everything else stays refused** with rule 6: any other option of the three scripts, another order of the options,
   a file outside a scratch directory, a link, another root and a joined command. The shadow and the launcher gain none.
3. **One order dropped.** The role file no longer orders `merge_cleared.py --status`: the merger job sets
   `agk/verdict` and the sweep refreshes it. The guard admits no status write. The hedge "once your guard allows both"
   goes, and the brief check is ordered with `--root .`.
4. **The class stays closed.** A test fails when `EXPECTED` holds a form its guard refuses, when an entry of `GATED`
   names neither a setting the kit reads nor another actor, or when a role file hedges an order on its guard.
5. **The budget goes down.** `.claude/agents/conductor.md` loses 17 words; its line, the `ceiling` and the newest
   `raised` row of `config/rule-budget.txt` are lowered by as many.

No setting is added, and none is read by the three forms.

## Consequences

The conductor sees a brief's findings before it files the brief, and can end its hourly report with the nine lines. The
brief check and the checklist write nothing and use no network. The save reads GitHub with GET only and writes one file,
`agk-checklist.json`, in the git common directory; it reads each pull request closed in the last seven days, so on a busy
repository it takes minutes and many reads. In local mode nothing is lost with the status order, since
`merge_cleared.py` sets no status there. Projects that install the kit get the forms at their next upgrade.

## Alternatives

- Admit `merge_cleared.py --status` too: rejected, a second writer of a status two jobs already keep.
- Admit `check_brief.py` without `--root`: rejected, it is a weaker check than the one the filing applies (`Q-rgc-1`).
- Print the findings in the guard's refusal of the filing: rejected, a refusal names the rule, never a value.

## Residual

- 2026-12-25: the cost of an hourly save on a repository with many pull requests is with the maintainers
  (`Q-2617-1`); a cheaper save or a longer interval is a later brief.
