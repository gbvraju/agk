# ADR-0917: A person installs straight into local mode, and the switch opens its record (REQ-069)

- Status: Accepted
- Date: 2026-11-29
- Deciders: maintainers (the owner's word on brief #2216, 2026-11-29T22:45:33Z: "Yes")
- Related: brief #2216, ADR-0213, ADR-0421, ADR-0626, ADR-0696, brief #371, brief #982, SPEC-0062 rule 11, SPEC-0071 rule 5
- Requirements: REQ-069

Protected classes: `scripts/agk/`, `kit/`, `tests/kit/`, `tests/kit_dev/`

## Context

Every install started hosted: `init.py` had no setting for `execution` and printed the ruleset with the required
check `governance` for every installed project. `local_mode.py enter --write` with active workflows disabled them and
printed `next: open the record issue`; only the path where every workflow was already off (brief #982) opened it, and
the guarded merge holds every merge with `no record issue (rule 7)` until one is open.

## Decision

1. `init.py` takes `--execution local|hosted` beside `--solo`. `local` turns the template's
   `# execution = "hosted"` comment into the top-level line `execution = "local"` (above every table, as the clean
   layout already does) and prints `kit/templates/branch-rules-local.txt`, today's ruleset with no required status
   check, and the next step `python3 scripts/agk/local_mode.py enter --write`, without the `/agk:ruleset` line
   (`ruleset.py` applies the hosted rules; `Q-2216-1`). Any other word is refused naming `execution`; absent or
   `hosted`, the install is as today. `--execution hosted` with `--layout plugin` is refused, as the clean layout runs
   only in local mode (SPEC-0071 rule 5). On an existing `agk.toml` the flag is a conflict, as every setup flag is.
2. `local_mode.py enter --write` with active workflows disables them and then opens the record issue
   `Local mode since <today>` through `open_record`, the one function `adopt_off` now also calls: none when one is
   open, `refused record: HTTP <code>` and exit 3 on a refused post, exit 4 when the open issues cannot be read. A
   refused disable opens no record (a workflow still on is not local mode). The dry run prints the `POST` call.
   The record body, shared by both paths, reads `the workflows are off for local mode` (it said `already off`).
3. `docs/guides/local-mode.md` steps 1 and 2 and `docs/guides/getting-started.md` step 3 say what the commands do;
   a test reads each step of the guide's Enter section that names `enter --write` and checks the command's output.
4. Path classes changed: `scripts/agk/` (`init.py`, `local_mode.py`), `kit/` (`templates/branch-rules-local.txt`),
   `tests/kit/` (`test_local_mode.py`), `tests/kit_dev/` (`test_init.py`); and the
   unprotected `docs/guides/`. No workflow, label, ruleset or required-check change.

## Consequences

A local install is one command and one switch; the first merge reads the record the switch opened. Hosted installs,
`review_mode`, `--solo` and the clean layout's rules are unchanged. brief #982's rule that `enter` opens the record only
when every workflow was already off is widened to every `enter --write` that leaves no workflow active.

## Alternatives

- Let `ruleset.py` apply the local ruleset: not taken (`Q-2216-1`); it is a class the owner merges by hand.
- A second record body for the switch: not taken; one body true for both paths keeps one form.

## Residual

- 2026-11-29: none.
